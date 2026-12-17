import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from . import scout_api

log = logging.getLogger(__name__)

mcp = FastMCP("scout-apm-local")

api_client = scout_api.ScoutAPMAsync()


def format_time_series_for_js(data: dict[str, list]) -> str:
    """Format time series data for JavaScript visualization."""
    js_data = {}
    for metric, series in data.items():
        js_data[metric] = [
            {"timestamp": timestamp, "value": value} for timestamp, value in series
        ]
    return json.dumps(js_data, indent=2)


def calculate_percentage_change(old_value: float, new_value: float) -> float:
    """Calculate percentage change between two values."""
    if old_value == 0:
        return 100.0 if new_value > 0 else 0.0
    return ((new_value - old_value) / old_value) * 100


@mcp.resource("scoutapm://metrics")
def list_available_metrics() -> set[str]:
    """List all available metrics for the Scout APM API."""
    return scout_api.VALID_METRICS


def _load_setup_instructions(framework: str) -> str:
    """Internal helper to load setup instructions for a framework.

    Args:
        framework: The framework or library name (e.g., "fastapi", "django", "celery")

    Returns:
        Setup instructions markdown content or error message with available frameworks.
    """
    templates_dir = Path(__file__).parent / "config_resources"
    template_path = templates_dir / f"{framework.lower()}.md"

    if template_path.exists():
        return template_path.read_text()
    else:
        available = [
            f.stem for f in templates_dir.iterdir() if f.is_file() and f.suffix == ".md"
        ]
        available_list = ", ".join(sorted(available))
        return (
            f"Configuration not found for: {framework}\n\n"
            f"Available frameworks: {available_list}"
        )


@mcp.resource("scoutapm://config-resources/{library_name}")
def config_resource_handler(library_name: str) -> str:
    """Resource handler: Get Scout APM setup instructions for a library/framework.

    This provides official, tested configuration instructions.

    Supported frameworks:
    - Web: bottle, dash, django, falcon, fastapi, flask, hug, rails, starlette
    - Background Jobs: celery, dramatiq, huey, rq
    - Database: sqlalchemy
    """
    return _load_setup_instructions(library_name)


@mcp.resource("scoutapm://config-resources/list")
def list_config_resources() -> dict[str, str]:
    """List all available Scout APM configuration templates.

    Returns a dictionary mapping library/framework names to their resource URIs.
    Use this to discover what configuration guides are available before fetching
    a specific one with scoutapm://config-resources/{library_name}.
    """
    templates_dir = Path(__file__).parent / "config_resources"
    templates = {}

    if templates_dir.exists():
        for template_file in templates_dir.iterdir():
            if template_file.is_file() and template_file.suffix == ".md":
                library_name = template_file.stem
                templates[library_name] = f"scoutapm://config-resources/{library_name}"

    return templates


@mcp.tool(name="get_scout_setup_instructions")
def get_scout_setup_instructions(framework: str) -> str:
    """Get step-by-step instructions to instrument Scout APM in a framework.

    Always use this tool first when asked to setup/instrument/configure
    Scout APM in an application. This provides official, tested configuration
    instructions that should be followed exactly.

    Supported frameworks:
    - Web: bottle, dash, django, falcon, fastapi, flask, hug, rails, starlette
    - Background Jobs: celery, dramatiq, huey, rq
    - Database: sqlalchemy

    Args:
        framework: The framework or library name (e.g., "fastapi", "django", "celery")

    Returns:
        Complete setup instructions including installation, configuration, and examples.
    """
    return _load_setup_instructions(framework)


@mcp.tool(name="list_apps")
async def list_scout_apps(active_since: str | None = None) -> list[dict[str, Any]]:
    """
    List available Scout APM applications. Provide an optional `active_since` ISO 8601
    to filter to only apps that have reported data since that time. Defaults to the
    metric retention period of thirty days.

    Args:
        active_since (str): ISO 8601 datetime string to filter apps active since that
                            time.
    """
    active_time = (
        scout_api._parse_time(active_since)
        if active_since
        else datetime.now(tz=timezone.utc) - timedelta(days=30)
    )

    def parse_reported_at(reported_at: str) -> datetime:
        parsed = (
            scout_api._parse_time(reported_at)
            if reported_at
            else datetime.min.replace(tzinfo=timezone.utc)
        )
        return parsed

    try:
        async with api_client as scout_client:
            apps = await scout_client.get_apps()

        filtered = [
            app
            for app in apps
            if parse_reported_at(app["last_reported_at"]) >= active_time
        ]
        return filtered
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_app_metrics")
async def get_app_metric(
    app_id: int, metric: str, from_: str, to: str
) -> dict[str, Any]:
    """Get individual metric data for a specific application.

    Args:
        app_id (int): The ID of the Scout APM application.
        metric (str): The metric to retrieve (e.g., "response_time", "throughput").
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.

    """
    if metric not in scout_api.VALID_METRICS:
        return {
            "error": f"Invalid metric '{metric}'. "
            f"Valid metrics are: {', '.join(scout_api.VALID_METRICS)}"
        }
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            data = await scout_client.get_metric_data(app_id, metric, duration)
    except scout_api.ScoutAPMError as e:
        return {"error": str(e)}

    if metric not in data or not data[metric]:
        return {"error": f"No data available for metric {metric}"}

    series = data[metric]
    return {
        "app_id": app_id,
        "metric": metric,
        "duration": f"{from_} to {to}",
        "data_points": len(series),
        "series": series,
    }


@mcp.tool(name="get_app_endpoints")
async def get_app_endpoints(app_id: int, from_: str, to: str) -> list[dict[str, Any]]:
    """
    Get all endpoints for a specific application. Also gets aggregated performance
    metrics withing the window of "from_" to "to". Useful for identifying high
    throughput, high latency or high error rate endpoints accross the application with a
    single call.

    These endpoints can be used in other tools to fetch endpoint-specific metrics,
    traces or errors.

    Args:
        app_id (int): The ID of the Scout APM application.
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            endpoints = await scout_client.get_endpoints(app_id, duration)
            for e in endpoints:
                e["endpoint_id"] = scout_api.get_endpoint_id(e)
        return endpoints
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_app_jobs")
async def get_app_jobs(app_id: int, from_: str, to: str) -> list[dict[str, Any]]:
    """
    Get all background jobs for a specific application. Also gets aggregated performance
    metrics within the window of "from_" to "to". Useful for identifying high
    throughput, high latency or high error rate jobs across the application with a
    single call.

    Each job includes: full_name, name, queue, job_id, throughput, execution_time,
    time_consumed, latency.

    Args:
        app_id (int): The ID of the Scout APM application.
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            jobs = await scout_client.get_jobs(app_id, duration)
        return jobs
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_job_metrics")
async def get_job_metric(
    app_id: int, job_id: str, metric: str, from_: str, to: str
) -> dict[str, Any]:
    """
    Get a single timeseries metric for a specific background job in an application.

    Valid job metrics: throughput, execution_time, latency, errors, allocations.

    Args:
        app_id (int): The ID of the Scout APM application.
        job_id (str): The Base64-encoded job ID.
        metric (str): The metric to retrieve (e.g., "execution_time", "throughput").
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    if metric not in scout_api.VALID_JOB_METRICS:
        return {
            "error": f"Invalid metric '{metric}'. "
            f"Valid job metrics are: {', '.join(scout_api.VALID_JOB_METRICS)}"
        }
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            data = await scout_client.get_job_metric(
                app_id, job_id, metric, duration
            )
    except Exception as e:
        return {"error": str(e)}

    if not data:
        return {
            "error": f"No data available for job {job_id} and metric {metric}"
        }

    return {
        "app_id": app_id,
        "job_id": job_id,
        "metric": metric,
        "duration": f"{from_} to {to}",
        "data_points": len(data),
        "series": data,
    }


@mcp.tool(name="get_app_job_traces")
async def get_app_job_traces(
    app_id: int, from_: str, to: str, job_id: str
) -> list[dict[str, Any]]:
    """
    Get recent traces for an app filtered to a specific background job.

    Each trace includes: id, time, duration, name, queue, metric_name, context.

    Args:
        app_id (int): The ID of the Scout APM application.
        job_id (str): The Base64-encoded job ID.
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            traces = await scout_client.get_job_traces(
                app_id, job_id, duration
            )
        return traces
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_endpoint_metrics")
async def get_endpoint_metric(
    app_id: int, endpoint: str, metric: str, from_: str, to: str
) -> dict[str, Any]:
    """
    Get a single timeseries metric for a specific endpoint in an application.

    Args:
        app_id (int): The ID of the Scout APM application.
        endpoint (str): The endpoint path (e.g., "/users", "/orders").
        metric (str): The metric to retrieve (e.g., "response_time", "throughput").
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            data = await scout_client.get_endpoint_metric(
                app_id, endpoint, metric, duration
            )
    except Exception as e:
        return {"error": str(e)}

    if metric not in data or not data[metric]:
        return {
            "error": f"No data available for endpoint {endpoint} and metric {metric}"
        }

    series = data[metric]
    return {
        "app_id": app_id,
        "endpoint": endpoint,
        "metric": metric,
        "duration": f"{from_} to {to}",
        "data_points": len(series),
        "series": series,
    }


@mcp.tool(name="get_app_endpoint_traces")
async def get_app_endpoint_traces(
    app_id: int, from_: str, to: str, endpoint_id: str
) -> list[dict[str, Any]]:
    """
    Get recent traces for an app filtered to a specific endpoint.

    Args:
        app_id (int): The ID of the Scout APM application.
        endpoint_id (str): The ID of the endpoint to filter traces.
        from_ (str): The start datetime in ISO 8601 format.
        to (str): The end datetime in ISO 8601 format.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            traces = await scout_client.get_endpoint_traces(
                app_id, endpoint_id, duration
            )
        return traces
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_app_trace")
async def get_app_trace(app_id: int, trace_id: int) -> dict[str, Any]:
    """
    Get an individual trace with all spans.

    Args:
        app_id (int): The ID of the Scout APM application.
        trace_id (int): The ID of the trace to retrieve.
    """
    try:
        async with api_client as scout_client:
            trace = await scout_client.get_trace(app_id, trace_id)
        return trace
    except scout_api.ScoutAPMError as e:
        return {"error": str(e)}


@mcp.tool(name="get_app_error_groups")
async def get_app_error_groups(
    app_id: int,
    from_: str,
    to: str,
    endpoint_id: str | None = None,
    error_group_id: str | None = None,
) -> list[dict[str, Any]] | dict[str, Any]:
    """
    Get recent error_groups for an app, optionally filtered to a specific endpoint or
    group.

    Args:
        app_id (int): The ID of the Scout APM application.
        endpoint_id (str | None): The ID of the endpoint to filter errors. If None,
                                  fetches all errors for the app.
        error_group_id (str | None): The ID of the error group to filter errors.
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            if error_group_id:
                errors = await scout_client.get_error_group(app_id, error_group_id)
                errors = [errors] if errors else []
            else:
                errors = await scout_client.get_error_groups(
                    app_id, duration, endpoint_id
                )
        return errors
    except scout_api.ScoutAPMError as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_app_anomaly_events")
async def get_app_anomaly_events(
    app_id: int,
    from_: str,
    to: str,
    state: str | None = None,
    metric: str | None = None,
    endpoint: str | None = None,
) -> list[dict[str, Any]]:
    """
    List anomaly events for a Scout APM application within a timeframe.

    Anomaly events flag statistically significant deviations in a metric (e.g.
    response time spike, throughput drop) detected against a learned baseline.

    Args:
        app_id: The ID of the Scout APM application.
        from_: Start datetime in ISO 8601 format.
        to: End datetime in ISO 8601 format.
        state: Filter by state - "open", "closed", or "all".
        metric: Filter by metric (e.g. response_time, throughput, error_rate).
        endpoint: Filter by endpoint (controller path).
    """
    try:
        duration = scout_api.make_duration(from_, to)
        async with api_client as scout_client:
            return await scout_client.get_anomaly_events(
                app_id,
                duration,
                state=state,
                metric=metric,
                endpoint=endpoint,
            )
    except (scout_api.ScoutAPMError, ValueError) as e:
        return [{"error": str(e)}]


@mcp.tool(name="get_app_anomaly_event")
async def get_app_anomaly_event(
    app_id: int, anomaly_event_id: int
) -> dict[str, Any]:
    """Get a single anomaly event by ID, with smart_monitor and deploy context."""
    try:
        async with api_client as scout_client:
            return await scout_client.get_anomaly_event(app_id, anomaly_event_id)
    except scout_api.ScoutAPMError as e:
        return {"error": str(e)}


@mcp.tool(name="get_alerts")
async def get_alerts(
    from_: str | None = None,
    to: str | None = None,
    since: str | None = None,
    state: str | None = None,
    app_id: int | None = None,
    limit: int | None = None,
    offset: int | None = None,
) -> dict[str, Any]:
    """
    List threshold alerts across every app in the organization for this API key.

    A threshold alert fires when an app breaches one of its alert conditions (e.g.
    an endpoint's 95th percentile response time >= 500ms for 5 minutes). Each alert
    has its app, open/closed state, started/continued/closed times, a description
    of the metric and threshold, and a link to the alert in Scout.

    Use exactly one time mode:
    - Window: pass `from_` and `to` to get alerts that were open at any point in
      that window, including ones that started before it or were still open after.
    - Polling: pass `since` to get alerts that opened or closed at or after that
      time. Every response has an `as_of` timestamp; pass it as `since` on the next
      call to get only what changed. When paging a poll, keep the first page's
      `as_of`, and leave `state` as "all": with a state filter, an alert that
      changes state mid-paging can be skipped.
    The API currently allows `from_` and `since` up to 30 days ago.

    Each alert comes back in its current state, not as an event. Treat results as
    snapshots and update by `id`: an alert can appear in more than one poll, and
    one that opens and closes between two polls appears once, already closed
    (`started_at` and `closed_at` still give its times).

    To list every alert open right now, however long ago it opened, pass
    `state="open"` with a `from_`/`to` window ending now (e.g. the last minute).
    This also works as a periodic full resync for a poller.

    Results are paginated with `limit` (1-100, default 100) and `offset` (default
    0). The response has `count` (alerts in this page), `total_count` and
    `has_more`; while `has_more` is true, call again with `offset` + `count`.

    Use get_alert for an alert's condition settings and open/close history.

    Args:
        from_: Window start, ISO 8601. Requires `to`; don't combine with `since`.
        to: Window end, ISO 8601. Requires `from_`; don't combine with `since`.
        since: ISO 8601. Alerts that opened or closed at or after this time.
        state: "open", "closed", or "all" (default).
        app_id: Only return alerts for this app.
        limit: Page size, 1-100 (default 100).
        offset: Number of alerts to skip (default 0).
    """
    from_, to, since = from_ or None, to or None, since or None
    try:
        if (from_ is None) != (to is None):
            raise ValueError("from_ and to must be provided together")
        duration = scout_api.make_duration(from_, to) if from_ and to else None
        since_time = scout_api._parse_time(since) if since else None
        async with api_client as scout_client:
            return await scout_client.get_alerts(
                duration=duration,
                since=since_time,
                state=state,
                app_id=app_id,
                limit=limit,
                offset=offset,
            )
    except (scout_api.ScoutAPMError, ValueError) as e:
        return {"error": str(e)}


@mcp.tool(name="get_alert")
async def get_alert(alert_id: int) -> dict[str, Any]:
    """
    Get a single threshold alert by ID (from get_alerts), with its alert condition
    (metric, operator, threshold, duration, endpoint, enabled) and its open/close
    event history.

    Args:
        alert_id: The ID of the alert.
    """
    try:
        async with api_client as scout_client:
            return await scout_client.get_alert(alert_id)
    except scout_api.ScoutAPMError as e:
        return {"error": str(e)}


@mcp.tool(name="get_usage")
async def get_usage() -> str:
    """
    Get usage and billing data for the current billing period.

    Returns billing period dates, pricing style, APM transaction counts (with limit
    if applicable), node counts (for per-node pricing), error counts (if error
    monitoring is enabled), and log bytes used (if logs integration is enabled).
    """
    try:
        async with api_client as scout_client:
            data = await scout_client.get_usage()
    except scout_api.ScoutAPMError as e:
        return f"Error: {e}"

    lines = []

    billing = data.get("billing_period", {})
    start = billing.get("start", "unknown")
    end = billing.get("end", "unknown")
    lines.append(f"Billing period: {start} to {end}")
    lines.append(f"Pricing: {data.get('pricing_style', 'unknown')}")

    apm = data.get("apm", {})
    if apm:
        total = apm.get("total_transactions", 0)
        limit = apm.get("limit")
        if limit is not None:
            lines.append(f"APM transactions: {total:,} / {limit:,}")
        else:
            lines.append(f"APM transactions: {total:,} (unlimited)")

    nodes = data.get("nodes")
    if nodes is not None:
        lines.append(f"Active nodes: {nodes.get('active_count', 0)}")

    errors = data.get("errors")
    if errors is not None:
        count = errors.get("count", 0)
        limit = errors.get("limit")
        if limit is not None:
            lines.append(f"Errors: {count:,} / {limit:,}")
        else:
            lines.append(f"Errors: {count:,}")

    logs = data.get("logs")
    if logs is not None:
        bytes_used = logs.get("bytes_used", 0)
        limit_bytes = logs.get("limit_bytes")
        gb_used = bytes_used / 1_073_741_824
        if limit_bytes is not None:
            gb_limit = limit_bytes / 1_073_741_824
            lines.append(f"Logs: {gb_used:.2f} GB / {gb_limit:.2f} GB")
        else:
            lines.append(f"Logs: {gb_used:.2f} GB")

    return "\n".join(lines)


@mcp.tool(name="get_app_insights")
async def get_app_insights(
    app_id: int, insight_type: str | None = None, limit: int | None = None
) -> dict[str, Any]:
    """
    Get or generate all insights for an application (cached for 5 minutes).

    Returns performance insights including N+1 queries, memory bloat, and slow queries.
    Each insight type includes count, new_count, and items array with specific details.
    If insight_type is provided, only that type will be returned.

    Args:
        app_id (int): The ID of the Scout APM application.
        insight_type: (str | None): Type of insight to filter (n_plus_one, memory_bloat,
                                    slow_query) If None (the default), all types will
                                    be returned.
        limit (int | None): Maximum number of items per insight type (default: 20).
    """
    try:
        async with api_client as scout_client:
            if insight_type is None:
                insights = await scout_client.get_insights(app_id, limit)
            else:
                insights = await scout_client.get_insight_by_type(
                    app_id, insight_type, limit
                )
        return insights
    except scout_api.ScoutAPMError as e:
        return {"error": str(e)}
