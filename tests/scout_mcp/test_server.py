from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from scout_mcp import scout_api, server
from scout_mcp.scout_api import ScoutAPMAuthError


def test_server():
    assert server.mcp


class TestGetAppMetric:
    @pytest.mark.asyncio
    async def test_get_app_metric_success(self):
        mock_data = {"response_time": [[1704067200, 250], [1704070800, 300]]}

        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_metric_data",
            new_callable=AsyncMock,
            return_value=mock_data,
        ) as mock_method:
            result = await server.get_app_metric(
                1, "response_time",
                "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
            )

            # Verify Duration was constructed and passed (not raw strings)
            args = mock_method.call_args.args
            assert args[0] == 1
            assert args[1] == "response_time"
            assert isinstance(args[2], scout_api.Duration)

            assert result["app_id"] == 1
            assert result["metric"] == "response_time"
            assert result["data_points"] == 2
            assert result["series"] == mock_data["response_time"]

    @pytest.mark.asyncio
    async def test_get_app_metric_invalid_metric(self):
        result = await server.get_app_metric(
            1, "not_a_metric",
            "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
        )
        assert "error" in result
        assert "Invalid metric" in result["error"]

    @pytest.mark.asyncio
    async def test_get_app_metric_no_data(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_metric_data",
            new_callable=AsyncMock,
            return_value={},
        ):
            result = await server.get_app_metric(
                1, "response_time",
                "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
            )
            assert "error" in result
            assert "No data available" in result["error"]

    @pytest.mark.asyncio
    async def test_get_app_metric_api_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_metric_data",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_app_metric(
                1, "response_time",
                "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
            )
            assert result["error"] == "API error"


class TestGetAppJobs:
    @pytest.mark.asyncio
    async def test_get_app_jobs_success(self):
        mock_jobs = [
            {
                "full_name": "EmailJob",
                "name": "EmailJob",
                "queue": "default",
                "job_id": "RW1haWxKb2I=",
                "throughput": 100,
                "execution_time": 250,
                "time_consumed": 25000,
                "latency": 50,
            },
        ]

        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_jobs",
            new_callable=AsyncMock,
            return_value=mock_jobs,
        ):
            result = await server.get_app_jobs(
                1, "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z"
            )
            assert len(result) == 1
            assert result[0]["full_name"] == "EmailJob"

    @pytest.mark.asyncio
    async def test_get_app_jobs_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_jobs",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_app_jobs(
                1, "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z"
            )
            assert result[0]["error"] == "API error"


class TestGetJobMetrics:
    @pytest.mark.asyncio
    async def test_get_job_metric_success(self):
        mock_data = [[1704067200, 250], [1704070800, 300]]

        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_job_metric",
            new_callable=AsyncMock,
            return_value=mock_data,
        ):
            result = await server.get_job_metric(
                1, "RW1haWxKb2I=", "execution_time",
                "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
            )
            assert result["metric"] == "execution_time"
            assert result["data_points"] == 2
            assert result["series"] == mock_data

    @pytest.mark.asyncio
    async def test_get_job_metric_invalid_metric(self):
        result = await server.get_job_metric(
            1, "RW1haWxKb2I=", "apdex",
            "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
        )
        assert "error" in result
        assert "Invalid metric" in result["error"]

    @pytest.mark.asyncio
    async def test_get_job_metric_no_data(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_job_metric",
            new_callable=AsyncMock,
            return_value=[],
        ):
            result = await server.get_job_metric(
                1, "RW1haWxKb2I=", "execution_time",
                "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z",
            )
            assert "error" in result
            assert "No data available" in result["error"]


class TestGetAppJobTraces:
    @pytest.mark.asyncio
    async def test_get_app_job_traces_success(self):
        mock_traces = [
            {
                "id": 1,
                "time": "2024-01-07T10:00:00Z",
                "duration": 500,
                "name": "EmailJob",
                "queue": "default",
                "metric_name": "Job/EmailJob",
                "context": {},
            }
        ]

        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_job_traces",
            new_callable=AsyncMock,
            return_value=mock_traces,
        ):
            result = await server.get_app_job_traces(
                1, "2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z", "RW1haWxKb2I=",
            )
            assert len(result) == 1
            assert result[0]["name"] == "EmailJob"

    @pytest.mark.asyncio
    async def test_get_app_job_traces_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_job_traces",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_app_job_traces(
                1, "2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z", "RW1haWxKb2I=",
            )
            assert result[0]["error"] == "API error"


class TestGetAppAnomalyEvents:
    @pytest.mark.asyncio
    async def test_get_app_anomaly_events_success(self):
        mock_events = [
            {
                "id": 1,
                "metric": "response_time",
                "endpoint": "UsersController#index",
                "direction": "up",
                "severity": "high",
                "open": True,
            }
        ]

        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_anomaly_events",
            new_callable=AsyncMock,
            return_value=mock_events,
        ) as mock_method:
            result = await server.get_app_anomaly_events(
                1, "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z"
            )

            assert len(result) == 1
            assert result[0]["metric"] == "response_time"
            # Confirm a Duration object was constructed and passed
            args, kwargs = mock_method.call_args
            assert args[0] == 1
            assert isinstance(args[1], scout_api.Duration)

    @pytest.mark.asyncio
    async def test_get_app_anomaly_events_with_filters(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_anomaly_events",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_method:
            await server.get_app_anomaly_events(
                1,
                "2024-01-01T00:00:00Z",
                "2024-01-02T00:00:00Z",
                state="open",
                metric="response_time",
                endpoint="UsersController#index",
            )
            kwargs = mock_method.call_args.kwargs
            assert kwargs["state"] == "open"
            assert kwargs["metric"] == "response_time"
            assert kwargs["endpoint"] == "UsersController#index"

    @pytest.mark.asyncio
    async def test_get_app_anomaly_events_api_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_anomaly_events",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_app_anomaly_events(
                1, "2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z"
            )
            assert result[0]["error"] == "API error"

    @pytest.mark.asyncio
    async def test_get_app_anomaly_events_invalid_state(self):
        result = await server.get_app_anomaly_events(
            1,
            "2024-01-01T00:00:00Z",
            "2024-01-02T00:00:00Z",
            state="bogus",
        )
        assert "error" in result[0]
        assert "Invalid state" in result[0]["error"]


class TestGetAppAnomalyEvent:
    @pytest.mark.asyncio
    async def test_get_app_anomaly_event_success(self):
        mock_event = {
            "id": 42,
            "metric": "response_time",
            "smart_monitor": {
                "id": 7, "name": "Users latency", "kind": "response_time",
                "severity_threshold": 4.0, "duration_minutes": 1,
            },
            "deploy": {
                "id": 99, "sha": "abc123", "deployed_at": "2024-01-01T00:00:00Z",
            },
        }
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_anomaly_event",
            new_callable=AsyncMock,
            return_value=mock_event,
        ):
            result = await server.get_app_anomaly_event(1, 42)
            assert result["id"] == 42
            assert result["smart_monitor"]["name"] == "Users latency"

    @pytest.mark.asyncio
    async def test_get_app_anomaly_event_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_anomaly_event",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_app_anomaly_event(1, 42)
            assert result["error"] == "API error"


class TestGetAlerts:
    @pytest.mark.asyncio
    async def test_get_alerts_window(self):
        mock_result = {
            "alerts": [{"id": 123, "app_name": "my-app", "open": False}],
            "count": 1,
            "total_count": 1,
            "has_more": False,
            "as_of": "2026-12-17T18:00:00Z",
        }
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alerts",
            new_callable=AsyncMock,
            return_value=mock_result,
        ) as mock_method:
            result = await server.get_alerts(
                from_="2026-12-10T00:00:00Z", to="2026-12-11T00:00:00Z"
            )

            assert result == mock_result
            kwargs = mock_method.call_args.kwargs
            assert isinstance(kwargs["duration"], scout_api.Duration)
            assert kwargs["since"] is None

    @pytest.mark.asyncio
    async def test_get_alerts_since(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alerts",
            new_callable=AsyncMock,
            return_value={"alerts": []},
        ) as mock_method:
            await server.get_alerts(since="2026-12-17T17:00:00Z")

            kwargs = mock_method.call_args.kwargs
            assert kwargs["duration"] is None
            assert kwargs["since"] == datetime(
                2026, 12, 17, 17, 0, tzinfo=timezone.utc
            )

    @pytest.mark.asyncio
    async def test_get_alerts_with_filters(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alerts",
            new_callable=AsyncMock,
            return_value={"alerts": []},
        ) as mock_method:
            await server.get_alerts(
                since="2026-12-17T17:00:00Z",
                state="open",
                app_id=42,
                limit=10,
                offset=20,
            )

            kwargs = mock_method.call_args.kwargs
            assert kwargs["state"] == "open"
            assert kwargs["app_id"] == 42
            assert kwargs["limit"] == 10
            assert kwargs["offset"] == 20

    @pytest.mark.asyncio
    async def test_get_alerts_empty_strings_are_omitted(self):
        """An empty since alongside a window is treated as not given."""
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alerts",
            new_callable=AsyncMock,
            return_value={"alerts": []},
        ) as mock_method:
            result = await server.get_alerts(
                from_="2026-12-10T00:00:00Z", to="2026-12-11T00:00:00Z", since=""
            )

            assert "error" not in result
            assert mock_method.call_args.kwargs["since"] is None

    @pytest.mark.asyncio
    async def test_get_alerts_rejects_both_time_modes(self):
        result = await server.get_alerts(
            from_="2026-12-10T00:00:00Z",
            to="2026-12-11T00:00:00Z",
            since="2026-12-17T17:00:00Z",
        )
        assert "not both" in result["error"]

    @pytest.mark.asyncio
    async def test_get_alerts_requires_a_time_mode(self):
        result = await server.get_alerts()
        assert "Provide either" in result["error"]

    @pytest.mark.asyncio
    async def test_get_alerts_from_without_to(self):
        result = await server.get_alerts(from_="2026-12-10T00:00:00Z")
        assert result["error"] == "from_ and to must be provided together"

    @pytest.mark.asyncio
    async def test_get_alerts_invalid_time(self):
        result = await server.get_alerts(since="yesterday")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_alerts_api_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alerts",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("API error"),
        ):
            result = await server.get_alerts(since="2026-12-17T17:00:00Z")
            assert result["error"] == "API error"


class TestGetAlert:
    @pytest.mark.asyncio
    async def test_get_alert_success(self):
        mock_alert = {
            "id": 123,
            "app_name": "my-app",
            "alert_condition": {"id": 7, "metric": "response_time_95th"},
            "events": [{"kind": "open", "how_closed": None}],
        }
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alert",
            new_callable=AsyncMock,
            return_value=mock_alert,
        ) as mock_method:
            result = await server.get_alert(123)
            assert result == mock_alert
            mock_method.assert_called_once_with(123)

    @pytest.mark.asyncio
    async def test_get_alert_error(self):
        with patch.object(
            scout_api.ScoutAPMAsync,
            "get_alert",
            new_callable=AsyncMock,
            side_effect=scout_api.ScoutAPMAPIError("Record Not Found", 404),
        ):
            result = await server.get_alert(999)
            assert result["error"] == "Record Not Found"


class TestGetUsageTool:
    """Tests for the get_usage MCP tool."""

    @pytest.mark.asyncio
    async def test_basic_per_transaction(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per transaction",
            "apm": {"total_transactions": 500000},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "2024-01-01T00:00:00Z" in result
        assert "per transaction" in result
        assert "500,000" in result
        assert "unlimited" in result

    @pytest.mark.asyncio
    async def test_apm_with_limit(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per transaction",
            "apm": {"total_transactions": 500000, "limit": 1000000},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "500,000 / 1,000,000" in result

    @pytest.mark.asyncio
    async def test_per_node_pricing_shows_nodes(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per node",
            "apm": {"total_transactions": 200000},
            "nodes": {"active_count": 5},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "Active nodes: 5" in result

    @pytest.mark.asyncio
    async def test_errors_section_when_present(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per transaction",
            "apm": {"total_transactions": 100000},
            "errors": {"count": 150, "limit": 1000},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "150 / 1,000" in result

    @pytest.mark.asyncio
    async def test_errors_section_absent_when_not_present(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per transaction",
            "apm": {"total_transactions": 100000},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "Errors" not in result

    @pytest.mark.asyncio
    async def test_logs_section_when_present(self):
        usage_data = {
            "billing_period": {
                "start": "2024-01-01T00:00:00Z",
                "end": "2024-02-01T00:00:00Z",
            },
            "pricing_style": "per transaction",
            "apm": {"total_transactions": 100000},
            "logs": {"bytes_used": 1073741824, "limit_bytes": 10737418240},
        }
        with patch.object(
            server.api_client, "get_usage", new=AsyncMock(return_value=usage_data)
        ):
            result = await server.get_usage()

        assert "1.00 GB / 10.00 GB" in result

    @pytest.mark.asyncio
    async def test_api_error_returns_error_string(self):
        with patch.object(
            server.api_client,
            "get_usage",
            new=AsyncMock(side_effect=ScoutAPMAuthError("Authentication failed")),
        ):
            result = await server.get_usage()

        assert "Error:" in result
        assert "Authentication failed" in result
