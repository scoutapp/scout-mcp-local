"""
Comprehensive test suite for Scout APM Python SDK

This has been auto-generated and will be manually reviewed and edited.
"""

import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import httpx
import pytest

from scout_mcp.scout_api import (
    Duration,
    ScoutAPMAPIError,
    ScoutAPMAsync,
    ScoutAPMAuthError,
    ScoutAPMError,
    make_duration,
)


class TestScoutAPMBase:
    """Test base functionality shared by all Scout APM clients."""

    def test_init_default_values(self):
        """Test initialization with default values."""
        client = ScoutAPMAsync("test_key")
        assert client.api_key == "test_key"
        assert client.base_url == "https://scoutapm.com/api"

    def test_init_custom_values(self):
        """Test initialization with custom values."""
        client = ScoutAPMAsync("test_key", base_url="https://custom.url")
        assert client.api_key == "test_key"
        assert client.base_url == "https://custom.url"

    def test_get_url(self):
        """Test URL construction."""
        client = ScoutAPMAsync("test_key")
        assert client._get_url("apps") == "https://scoutapm.com/api/v0/apps"
        assert client._get_url("/apps") == "https://scoutapm.com/api/v0/apps"
        assert (
            client._get_url("apps/123/metrics")
            == "https://scoutapm.com/api/v0/apps/123/metrics"
        )

    def test_get_auth_headers_header_method(self):
        """Test auth headers for header method."""
        client = ScoutAPMAsync("test_key")
        headers = client._get_auth_headers()
        assert headers == {"X-SCOUT-API": "test_key"}

    def test_validate_metric_params_valid(self):
        """Test metric parameter validation with valid inputs."""
        client = ScoutAPMAsync("test_key")
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        # Should not raise
        client._validate_metric_params("response_time", duration)

    def test_validate_metric_params_invalid_metric(self):
        """Test metric parameter validation with invalid metric."""
        client = ScoutAPMAsync("test_key")
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        with pytest.raises(ValueError, match="Invalid metric_type"):
            client._validate_metric_params("invalid_metric", duration)

    def test_validate_time_range_valid(self):
        """Test time range validation with valid range."""
        client = ScoutAPMAsync("test_key")
        duration = Duration(
            start=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end=datetime(2024, 1, 2, tzinfo=timezone.utc),
        )
        # Should not raise
        client._validate_time_range(duration)

    def test_validate_time_range_start_after_end(self):
        """Test time range validation with start after end."""
        client = ScoutAPMAsync("test_key")
        duration = Duration(
            start=datetime(2024, 1, 2, tzinfo=timezone.utc),
            end=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        with pytest.raises(ValueError, match="from_time must be before to_time"):
            client._validate_time_range(duration)

    def test_validate_time_range_too_long(self):
        """Test time range validation with range too long."""
        client = ScoutAPMAsync("test_key")
        duration = Duration(
            start=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end=datetime(2024, 1, 16, tzinfo=timezone.utc),  # 15 days
        )
        with pytest.raises(ValueError, match="Time range cannot exceed 2 weeks"):
            client._validate_time_range(duration)

    def test_format_time(self):
        """Test time formatting."""
        from scout_mcp.scout_api import _format_time

        dt = datetime(2024, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        formatted = _format_time(dt)
        assert formatted == "2024-01-01T12:30:45Z"

    def test_parse_time(self):
        """Test time parsing."""
        from scout_mcp.scout_api import _parse_time

        parsed = _parse_time("2024-01-01T12:30:45Z")
        expected = datetime(2024, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        assert parsed == expected

    def test_handle_response_errors_success(self):
        """Test response error handling with successful response."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": "success"}

        result = client._handle_response_errors(mock_response)
        assert result == {"data": "success"}

    def test_handle_response_errors_invalid_json(self):
        """Test response error handling with invalid JSON."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
        mock_response.text = "invalid json"

        with pytest.raises(ScoutAPMAPIError, match="Invalid JSON response"):
            client._handle_response_errors(mock_response)

    def test_handle_response_errors_401_auth_error(self):
        """Test response error handling with 401 auth error."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 401
        mock_response.json.return_value = {"error": "Unauthorized"}

        with pytest.raises(ScoutAPMAuthError, match="Authentication failed"):
            client._handle_response_errors(mock_response)

    def test_handle_response_errors_400_with_message(self):
        """Test response error handling with 400 and message."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 400
        mock_response.json.return_value = {
            "header": {"status": {"message": "Bad request"}}
        }

        with pytest.raises(ScoutAPMAPIError, match="Bad request"):
            client._handle_response_errors(mock_response)

    def test_handle_response_errors_scout_error_format(self):
        """Test response error handling with Scout-specific error format."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "header": {"status": {"code": 404, "message": "Not found"}}
        }

        with pytest.raises(ScoutAPMAPIError, match="Not found"):
            client._handle_response_errors(mock_response)

    def test_handle_response_errors_504_empty_body(self):
        """504 with empty body should surface the status, not 'Invalid JSON'."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 504
        mock_response.reason_phrase = "Gateway Timeout"
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
        mock_response.text = ""

        with pytest.raises(ScoutAPMAPIError) as exc_info:
            client._handle_response_errors(mock_response)

        message = str(exc_info.value)
        assert "504" in message
        assert "Gateway Timeout" in message
        assert "<empty>" in message
        assert "Invalid JSON" not in message
        assert exc_info.value.status_code == 504

    def test_handle_response_errors_502_html_body_truncated(self):
        """502 with a long HTML body should surface 502 and truncate body."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 502
        mock_response.reason_phrase = "Bad Gateway"
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
        long_html = "<html>" + ("x" * 2000) + "</html>"
        mock_response.text = long_html

        with pytest.raises(ScoutAPMAPIError) as exc_info:
            client._handle_response_errors(mock_response)

        message = str(exc_info.value)
        assert "502" in message
        assert "Bad Gateway" in message
        # Body should be truncated to 500 chars; full 2000-char body must not appear.
        assert long_html not in message
        assert exc_info.value.status_code == 502

    def test_handle_response_errors_401_still_raises_auth_error(self):
        """Regression: 401 must raise ScoutAPMAuthError even with empty body."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 401
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
        mock_response.text = ""

        with pytest.raises(ScoutAPMAuthError, match="Authentication failed"):
            client._handle_response_errors(mock_response)

    def test_handle_response_errors_200_valid_json_passthrough(self):
        """Regression: 200 with valid JSON returns the parsed payload unchanged."""
        client = ScoutAPMAsync("test_key")
        mock_response = Mock()
        mock_response.status_code = 200
        payload = {"results": {"apps": [{"id": 1, "name": "test"}]}}
        mock_response.json.return_value = payload

        result = client._handle_response_errors(mock_response)
        assert result == payload


class TestScoutAPMAsync:
    """Test asynchronous Scout APM client."""

    @pytest.fixture
    def client(self):
        """Create a test client."""
        return ScoutAPMAsync("test_key")

    @pytest.fixture
    def mock_response_success(self):
        """Create a mock successful response."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": {"apps": [{"id": 1, "name": "Test App"}]}
        }
        return mock_response

    @pytest.mark.asyncio
    async def test_aclose(self):
        """Test manual close."""
        client = ScoutAPMAsync("test_key")
        c = client.get_client()
        with patch.object(c, "aclose") as mock_close:
            await client.aclose()
            mock_close.assert_called_once()

    @pytest.mark.asyncio
    async def test_make_request_success(self, client, mock_response_success):
        """Test successful API request."""
        c = client.get_client()
        with patch.object(
            c, "request", return_value=mock_response_success
        ) as mock_request:
            result = await client._make_request("GET", "apps")

            mock_request.assert_called_once_with(
                method="GET",
                url="https://scoutapm.com/api/v0/apps",
                params=None,
                json=None,
            )
            assert result == {"results": {"apps": [{"id": 1, "name": "Test App"}]}}

    @pytest.mark.asyncio
    async def test_make_request_network_error(self, client):
        """Test API request with network error."""
        c = client.get_client()  # Ensure client is initialized
        with patch.object(
            c, "request", side_effect=httpx.RequestError("Network error")
        ):
            with pytest.raises(ScoutAPMAPIError, match="Network error"):
                await client._make_request("GET", "apps")

    @pytest.mark.asyncio
    async def test_get_apps(self, client):
        """Test get_apps method."""
        mock_response = {
            "results": {
                "apps": [{"id": 1, "name": "App 1"}, {"id": 2, "name": "App 2"}]
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            apps = await client.get_apps()

            mock_request.assert_called_once_with("GET", "apps")
            assert apps == [{"id": 1, "name": "App 1"}, {"id": 2, "name": "App 2"}]

    @pytest.mark.asyncio
    async def test_get_apps_empty_results(self, client):
        """Test get_apps with empty results."""
        mock_response = {"results": {}}

        with patch.object(client, "_make_request", return_value=mock_response):
            apps = await client.get_apps()
            assert apps == []

    @pytest.mark.asyncio
    async def test_get_app(self, client):
        """Test get_app method."""
        mock_response = {"results": {"app": {"id": 1, "name": "Test App"}}}

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            app = await client.get_app(1)

            mock_request.assert_called_once_with("GET", "apps/1")
            assert app == {"id": 1, "name": "Test App"}

    @pytest.mark.asyncio
    async def test_get_metrics(self, client):
        """Test get_metrics method."""
        mock_response = {
            "results": {"availableMetrics": ["response_time", "throughput"]}
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            metrics = await client.get_metrics(1)

            mock_request.assert_called_once_with("GET", "apps/1/metrics")
            assert metrics == ["response_time", "throughput"]

    @pytest.mark.asyncio
    async def test_get_metric_data(self, client):
        """Test get_metric_data method."""
        mock_response = {"results": {"series": {"response_time": [1.0, 2.0, 3.0]}}}
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            data = await client.get_metric_data(1, "response_time", duration)

            mock_request.assert_called_once_with(
                "GET",
                "apps/1/metrics/response_time",
                params={"from": "2024-01-01T00:00:00Z", "to": "2024-01-02T00:00:00Z"},
            )
            assert data == {"response_time": [1.0, 2.0, 3.0]}

    @pytest.mark.asyncio
    async def test_get_endpoints(self, client):
        """Test get_endpoints method."""
        mock_response = {
            "results": [
                {"id": "endpoint1", "name": "GET /users"},
                {"id": "endpoint2", "name": "POST /users"},
            ]
        }
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            endpoints = await client.get_endpoints(1, duration)

            assert len(mock_request.call_args_list) == 1
            assert endpoints == [
                {"id": "endpoint1", "name": "GET /users"},
                {"id": "endpoint2", "name": "POST /users"},
            ]

    @pytest.mark.asyncio
    async def test_get_endpoint_metric(self, client):
        """Test get_endpoint_metric method."""
        mock_response = {"results": {"series": {"response_time": [1.0, 2.0, 3.0]}}}
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            data = await client.get_endpoint_metric(
                1,
                "endpoint1",
                "response_time",
                duration,
            )

            mock_request.assert_called_once_with(
                "GET",
                "apps/1/endpoints/endpoint1/metrics/response_time",
                params={"from": "2024-01-01T00:00:00Z", "to": "2024-01-02T00:00:00Z"},
            )
            assert data == [1.0, 2.0, 3.0]

    @pytest.mark.asyncio
    async def test_get_endpoint_traces(self, client):
        """Test get_endpoint_traces method."""
        mock_response = {"results": {"traces": [{"id": 1, "duration": 100}]}}
        duration = make_duration("2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z")

        # Mock datetime.now to return a fixed time for testing
        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            # Configure the mock to behave like the real datetime module
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with patch.object(
                client, "_make_request", return_value=mock_response
            ) as mock_request:
                traces = await client.get_endpoint_traces(1, "endpoint1", duration)

                mock_request.assert_called_once_with(
                    "GET",
                    "apps/1/endpoints/endpoint1/traces",
                    params={
                        "from": "2024-01-07T00:00:00Z",
                        "to": "2024-01-07T12:00:00Z",
                    },
                )
                assert traces == [{"id": 1, "duration": 100}]

    @pytest.mark.asyncio
    async def test_get_endpoint_traces_too_old(self, client):
        """Test get_endpoint_traces with date too old."""
        duration = make_duration("2023-12-31T00:00:00Z", "2024-01-01T00:00:00Z")
        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            # Configure the mock to behave like the real datetime module
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with pytest.raises(
                ValueError, match="from_time cannot be older than 7 days"
            ):
                await client.get_endpoint_traces(1, "endpoint1", duration)

    @pytest.mark.asyncio
    async def test_get_trace(self, client):
        """Test get_trace method."""
        mock_response = {"results": {"trace": {"id": 1, "spans": []}}}

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            trace = await client.get_trace(1, 123)

            mock_request.assert_called_once_with("GET", "apps/1/traces/123")
            assert trace == {"id": 1, "spans": []}

    @pytest.mark.asyncio
    async def test_get_error_groupss(self, client):
        """Test get_errors method."""
        mock_response = {"results": {"error_groups": [{"id": 1, "message": "Error"}]}}
        duration = make_duration("2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z")

        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            # Configure the mock to behave like the real datetime module
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with patch.object(
                client, "_make_request", return_value=mock_response
            ) as mock_request:
                errors = await client.get_error_groups(1, duration)

                mock_request.assert_called_once_with(
                    "GET",
                    "apps/1/error_groups",
                    params={
                        "from": "2024-01-07T00:00:00Z",
                        "to": "2024-01-07T12:00:00Z",
                    },
                )
                assert errors == [{"id": 1, "message": "Error"}]

    @pytest.mark.asyncio
    async def test_get_error_groups_with_endpoint(self, client):
        """Test get_errors method with endpoint filter."""
        mock_response = {"results": {"error_groups": []}}
        duration = make_duration("2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z")

        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            # Configure the mock to behave like the real datetime module
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with patch.object(
                client, "_make_request", return_value=mock_response
            ) as mock_request:
                res = await client.get_error_groups(
                    1,
                    duration,
                    endpoint="GET /users",
                )
                assert res == []

                mock_request.assert_called_once_with(
                    "GET",
                    "apps/1/error_groups",
                    params={
                        "from": "2024-01-07T00:00:00Z",
                        "to": "2024-01-07T12:00:00Z",
                        "endpoint": "GET /users",
                    },
                )

    @pytest.mark.asyncio
    async def test_get_error_group(self, client):
        """Test get_error method."""
        mock_response = {
            "results": {"error_group": {"id": 1, "message": "Error details"}}
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            error = await client.get_error_group(1, 123)

            mock_request.assert_called_once_with("GET", "apps/1/error_groups/123")
            assert error == {"id": 1, "message": "Error details"}

    @pytest.mark.asyncio
    async def test_get_error_group_errors(self, client):
        """Test get_error_problems method."""
        mock_response = {
            "results": {"errors": [{"id": 1, "occurred_at": "2024-01-01"}]}
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            problems = await client.get_error_group_errors(1, 123)

            mock_request.assert_called_once_with(
                "GET", "apps/1/error_groups/123/errors"
            )
            assert problems == [{"id": 1, "occurred_at": "2024-01-01"}]

    @pytest.mark.asyncio
    async def test_get_insights(self, client):
        """Test get_insights method."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "insights": {
                    "n_plus_one": {"count": 5, "new_count": 2, "items": []},
                    "memory_bloat": {"count": 3, "new_count": 1, "items": []},
                    "slow_query": {"count": 8, "new_count": 4, "items": []},
                },
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insights(1)

            mock_request.assert_called_once_with("GET", "apps/1/insights", params=None)
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insights_with_limit(self, client):
        """Test get_insights method with limit parameter."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "insights": {
                    "n_plus_one": {"count": 5, "new_count": 2, "items": []},
                    "memory_bloat": {"count": 3, "new_count": 1, "items": []},
                    "slow_query": {"count": 8, "new_count": 4, "items": []},
                },
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insights(1, limit=10)

            mock_request.assert_called_once_with(
                "GET", "apps/1/insights", params={"limit": 10}
            )
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insight_by_type_n_plus_one(self, client):
        """Test get_insight_by_type method with n_plus_one type."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "total_count": 5,
                "insight_type": "n_plus_one",
                "new_count": 2,
                "items": [
                    {"id": 1, "name": "User.posts query", "count": 15},
                    {"id": 2, "name": "Post.comments query", "count": 8},
                ],
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insight_by_type(1, "n_plus_one")

            mock_request.assert_called_once_with(
                "GET", "apps/1/insights/n_plus_one", params=None
            )
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insight_by_type_memory_bloat(self, client):
        """Test get_insight_by_type method with memory_bloat type."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "total_count": 3,
                "insight_type": "memory_bloat",
                "new_count": 1,
                "items": [
                    {
                        "id": 1,
                        "endpoint": "UsersController#show",
                        "allocations": 1000000,
                    }
                ],
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insight_by_type(1, "memory_bloat")

            mock_request.assert_called_once_with(
                "GET", "apps/1/insights/memory_bloat", params=None
            )
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insight_by_type_slow_query(self, client):
        """Test get_insight_by_type method with slow_query type."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "total_count": 8,
                "insight_type": "slow_query",
                "new_count": 4,
                "items": [
                    {"id": 1, "query": "SELECT * FROM users WHERE...", "duration": 2.5},
                    {"id": 2, "query": "SELECT * FROM posts WHERE...", "duration": 3.2},
                ],
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insight_by_type(1, "slow_query")

            mock_request.assert_called_once_with(
                "GET", "apps/1/insights/slow_query", params=None
            )
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insight_by_type_with_limit(self, client):
        """Test get_insight_by_type method with limit parameter."""
        mock_response = {
            "results": {
                "timeframe": {
                    "start_time": "2024-01-01T00:00:00Z",
                    "end_time": "2024-01-02T00:00:00Z",
                    "duration_minutes": 1440,
                },
                "total_count": 5,
                "insight_type": "n_plus_one",
                "new_count": 2,
                "items": [{"id": 1, "name": "User.posts query", "count": 15}],
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            insights = await client.get_insight_by_type(1, "n_plus_one", limit=5)

            mock_request.assert_called_once_with(
                "GET", "apps/1/insights/n_plus_one", params={"limit": 5}
            )
            assert insights == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_insight_by_type_invalid_type(self, client):
        """Test get_insight_by_type method with invalid type."""
        with pytest.raises(ValueError, match="Invalid insight_type"):
            await client.get_insight_by_type(1, "invalid_type")

    @pytest.mark.asyncio
    async def test_get_jobs(self, client):
        """Test get_jobs method."""
        mock_response = {
            "results": [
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
        }
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            jobs = await client.get_jobs(1, duration)

            mock_request.assert_called_once_with(
                "GET",
                "apps/1/jobs",
                params={"from": "2024-01-01T00:00:00Z", "to": "2024-01-02T00:00:00Z"},
            )
            assert len(jobs) == 1
            assert jobs[0]["full_name"] == "EmailJob"

    @pytest.mark.asyncio
    async def test_get_job_metrics(self, client):
        """Test get_job_metrics method."""
        mock_response = {
            "results": {
                "availableMetrics": [
                    "throughput",
                    "execution_time",
                    "latency",
                    "errors",
                    "allocations",
                ]
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            metrics = await client.get_job_metrics(1, "RW1haWxKb2I=")

            mock_request.assert_called_once_with(
                "GET", "apps/1/jobs/RW1haWxKb2I=/metrics"
            )
            assert "throughput" in metrics
            assert "execution_time" in metrics

    @pytest.mark.asyncio
    async def test_get_job_metric(self, client):
        """Test get_job_metric method."""
        mock_response = {
            "results": {
                "series": {"execution_time": [[1704067200, 250], [1704070800, 300]]}
            }
        }
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            data = await client.get_job_metric(
                1, "RW1haWxKb2I=", "execution_time", duration
            )

            mock_request.assert_called_once_with(
                "GET",
                "apps/1/jobs/RW1haWxKb2I=/metrics/execution_time",
                params={"from": "2024-01-01T00:00:00Z", "to": "2024-01-02T00:00:00Z"},
            )
            assert data == [[1704067200, 250], [1704070800, 300]]

    @pytest.mark.asyncio
    async def test_get_job_metric_invalid_metric(self, client):
        """Test get_job_metric with invalid metric type."""
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        with pytest.raises(ValueError, match="Invalid metric_type"):
            await client.get_job_metric(1, "RW1haWxKb2I=", "apdex", duration)

    @pytest.mark.asyncio
    async def test_get_job_traces(self, client):
        """Test get_job_traces method."""
        mock_response = {
            "results": {
                "traces": [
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
            }
        }
        duration = make_duration("2024-01-07T00:00:00Z", "2024-01-07T12:00:00Z")

        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with patch.object(
                client, "_make_request", return_value=mock_response
            ) as mock_request:
                traces = await client.get_job_traces(1, "RW1haWxKb2I=", duration)

                mock_request.assert_called_once_with(
                    "GET",
                    "apps/1/jobs/RW1haWxKb2I=/traces",
                    params={
                        "from": "2024-01-07T00:00:00Z",
                        "to": "2024-01-07T12:00:00Z",
                    },
                )
                assert len(traces) == 1
                assert traces[0]["name"] == "EmailJob"

    @pytest.mark.asyncio
    async def test_get_job_traces_too_old(self, client):
        """Test get_job_traces with date too old."""
        duration = make_duration("2023-12-31T00:00:00Z", "2024-01-01T00:00:00Z")
        fixed_now = datetime(2024, 1, 8, tzinfo=timezone.utc)
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            mock_datetime.now.return_value = fixed_now
            mock_datetime.fromisoformat = datetime.fromisoformat
            mock_datetime.side_effect = lambda *args, **kw: datetime(*args, **kw)

            with pytest.raises(
                ValueError, match="from_time cannot be older than 7 days"
            ):
                await client.get_job_traces(1, "RW1haWxKb2I=", duration)


class TestAnomalyEvents:
    """Test anomaly events methods."""

    @pytest.fixture
    def client(self):
        return ScoutAPMAsync("test_key")

    @pytest.mark.asyncio
    async def test_get_anomaly_events_basic(self, client):
        """Test get_anomaly_events with no optional filters."""
        mock_response = {
            "results": {
                "anomaly_events": [
                    {
                        "id": 1,
                        "metric": "response_time",
                        "endpoint": "UsersController#index",
                        "direction": "up",
                        "severity": "high",
                        "open": True,
                    }
                ]
            }
        }
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            events = await client.get_anomaly_events(1, duration)

            mock_request.assert_called_once_with(
                "GET",
                "apps/1/anomaly_events",
                params={
                    "from": "2024-01-01T00:00:00Z",
                    "to": "2024-01-02T00:00:00Z",
                },
            )
            assert len(events) == 1
            assert events[0]["metric"] == "response_time"

    @pytest.mark.asyncio
    async def test_get_anomaly_events_with_filters(self, client):
        """Test get_anomaly_events with all optional filters."""
        mock_response = {"results": {"anomaly_events": []}}
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            result = await client.get_anomaly_events(
                1,
                duration,
                state="open",
                metric="response_time",
                endpoint="UsersController#index",
            )
            assert result == []
            mock_request.assert_called_once_with(
                "GET",
                "apps/1/anomaly_events",
                params={
                    "from": "2024-01-01T00:00:00Z",
                    "to": "2024-01-02T00:00:00Z",
                    "state": "open",
                    "metric": "response_time",
                    "endpoint": "UsersController#index",
                },
            )

    @pytest.mark.asyncio
    async def test_get_anomaly_events_invalid_state(self, client):
        """Invalid state should raise ValueError."""
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        with pytest.raises(ValueError, match="Invalid state"):
            await client.get_anomaly_events(1, duration, state="bogus")

    @pytest.mark.asyncio
    async def test_get_anomaly_events_invalid_metric(self, client):
        """Invalid metric should raise ValueError."""
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        with pytest.raises(ValueError, match="Invalid metric"):
            await client.get_anomaly_events(1, duration, metric="apdex")

    @pytest.mark.asyncio
    async def test_get_anomaly_events_empty_results(self, client):
        """Test get_anomaly_events with empty results."""
        duration = make_duration("2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z")
        with patch.object(client, "_make_request", return_value={"results": {}}):
            events = await client.get_anomaly_events(1, duration)
            assert events == []

    @pytest.mark.asyncio
    async def test_get_anomaly_event(self, client):
        """Test get_anomaly_event method."""
        mock_response = {
            "results": {
                "anomaly_event": {
                    "id": 42,
                    "metric": "response_time",
                    "endpoint": "UsersController#index",
                    "smart_monitor": {
                        "id": 7,
                        "name": "Users index latency",
                        "kind": "response_time",
                        "severity_threshold": 4.0,
                        "duration_minutes": 1,
                    },
                    "deploy": {
                        "id": 99,
                        "sha": "abc123",
                        "deployed_at": "2024-01-01T00:00:00Z",
                    },
                }
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            event = await client.get_anomaly_event(1, 42)

            mock_request.assert_called_once_with(
                "GET", "apps/1/anomaly_events/42"
            )
            assert event["id"] == 42
            assert event["smart_monitor"]["name"] == "Users index latency"
            assert event["deploy"]["sha"] == "abc123"

    @pytest.mark.asyncio
    async def test_get_anomaly_event_empty_results(self, client):
        """Test get_anomaly_event with empty results."""
        with patch.object(client, "_make_request", return_value={"results": {}}):
            event = await client.get_anomaly_event(1, 42)
            assert event == {}


ALERT = {
    "id": 123,
    "org_id": 1,
    "app_id": 42,
    "app_name": "my-app",
    "org_name": "Example Org",
    "alert_condition_id": 7,
    "url": "https://scoutapm.com/apps/42?alert_id=123",
    "kind": "closable",
    "open": False,
    "started_at": "2026-12-10T14:00:00Z",
    "continued_at": "2026-12-10T14:09:00Z",
    "closed_at": "2026-12-10T14:10:00Z",
    "description": "UsersController#index response_time_95th >= 500ms",
    "metric": "UsersController#index response_time_95th",
    "threshold": ">= 500ms",
}


class TestAlerts:
    """Test alerts methods."""

    @pytest.fixture
    def client(self):
        return ScoutAPMAsync("test_key")

    @pytest.fixture(autouse=True)
    def fixed_now(self):
        with patch("scout_mcp.scout_api.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(
                2026, 12, 17, 18, 0, tzinfo=timezone.utc
            )
            mock_datetime.fromisoformat = datetime.fromisoformat
            yield

    @pytest.mark.asyncio
    async def test_get_alerts_window(self, client):
        """A from/to window is sent as from and to, and the full result returned."""
        mock_response = {
            "results": {
                "alerts": [ALERT],
                "count": 1,
                "total_count": 1,
                "has_more": False,
                "as_of": "2026-12-17T18:00:00Z",
            }
        }
        duration = make_duration("2026-12-10T00:00:00Z", "2026-12-11T00:00:00Z")

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            result = await client.get_alerts(duration=duration)

            mock_request.assert_called_once_with(
                "GET",
                "alerts",
                params={
                    "from": "2026-12-10T00:00:00Z",
                    "to": "2026-12-11T00:00:00Z",
                },
            )
            assert result == mock_response["results"]

    @pytest.mark.asyncio
    async def test_get_alerts_since(self, client):
        """since is sent on its own, without from/to."""
        mock_response = {"results": {"alerts": [], "as_of": "2026-12-17T18:00:00Z"}}
        since = datetime(2026, 12, 17, 17, 0, tzinfo=timezone.utc)

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            result = await client.get_alerts(since=since)

            mock_request.assert_called_once_with(
                "GET", "alerts", params={"since": "2026-12-17T17:00:00Z"}
            )
            assert result["as_of"] == "2026-12-17T18:00:00Z"

    @pytest.mark.asyncio
    async def test_get_alerts_with_filters(self, client):
        """state, app_id, limit and offset are passed through, including 0."""
        since = datetime(2026, 12, 17, 17, 0, tzinfo=timezone.utc)

        with patch.object(
            client, "_make_request", return_value={"results": {}}
        ) as mock_request:
            await client.get_alerts(
                since=since, state="open", app_id=42, limit=50, offset=0
            )

            mock_request.assert_called_once_with(
                "GET",
                "alerts",
                params={
                    "since": "2026-12-17T17:00:00Z",
                    "state": "open",
                    "app_id": 42,
                    "limit": 50,
                    "offset": 0,
                },
            )

    @pytest.mark.asyncio
    async def test_get_alerts_requires_a_time_mode(self, client):
        with pytest.raises(ValueError, match="Provide either"):
            await client.get_alerts()

    @pytest.mark.asyncio
    async def test_get_alerts_rejects_both_time_modes(self, client):
        duration = make_duration("2026-12-10T00:00:00Z", "2026-12-11T00:00:00Z")
        since = datetime(2026, 12, 17, 17, 0, tzinfo=timezone.utc)
        with pytest.raises(ValueError, match="not both"):
            await client.get_alerts(duration=duration, since=since)

    @pytest.mark.asyncio
    async def test_get_alerts_from_after_to(self, client):
        duration = make_duration("2026-12-11T00:00:00Z", "2026-12-10T00:00:00Z")
        with pytest.raises(ValueError, match="from must be before to"):
            await client.get_alerts(duration=duration)

    @pytest.mark.asyncio
    async def test_get_alerts_allows_window_over_two_weeks(self, client):
        """Unlike metrics, alert windows are limited only by the 30-day lookback."""
        duration = make_duration("2026-11-20T00:00:00Z", "2026-12-17T00:00:00Z")
        with patch.object(client, "_make_request", return_value={"results": {}}):
            assert await client.get_alerts(duration=duration) == {}

    @pytest.mark.asyncio
    async def test_get_alerts_from_too_old(self, client):
        duration = make_duration("2026-11-17T00:00:00Z", "2026-11-18T00:00:00Z")
        with pytest.raises(ValueError, match="from cannot be older than 30 days"):
            await client.get_alerts(duration=duration)

    @pytest.mark.asyncio
    async def test_get_alerts_since_too_old(self, client):
        since = datetime(2026, 11, 17, 0, 0, tzinfo=timezone.utc)
        with pytest.raises(ValueError, match="since cannot be older than 30 days"):
            await client.get_alerts(since=since)

    @pytest.mark.asyncio
    async def test_get_alerts_invalid_state(self, client):
        since = datetime(2026, 12, 17, 17, 0, tzinfo=timezone.utc)
        with pytest.raises(ValueError, match="Invalid state"):
            await client.get_alerts(since=since, state="bogus")

    @pytest.mark.asyncio
    async def test_get_alert(self, client):
        """Test get_alert method."""
        mock_response = {
            "results": {
                "alert": {
                    **ALERT,
                    "alert_condition": {
                        "id": 7,
                        "kind": "endpoint",
                        "metric": "response_time_95th",
                        "operator": ">=",
                        "threshold": 500,
                        "duration_minutes": 5,
                        "endpoint": "UsersController#index",
                        "enabled": True,
                    },
                    "events": [
                        {
                            "kind": "open",
                            "how_closed": None,
                            "created_at": "2026-12-10T14:05:00Z",
                        },
                        {
                            "kind": "close",
                            "how_closed": "condition_reverted",
                            "created_at": "2026-12-10T14:11:00Z",
                        },
                    ],
                }
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            alert = await client.get_alert(123)

            mock_request.assert_called_once_with("GET", "alerts/123")
            assert alert["id"] == 123
            assert alert["alert_condition"]["threshold"] == 500
            assert [e["kind"] for e in alert["events"]] == ["open", "close"]

    @pytest.mark.asyncio
    async def test_get_alert_empty_results(self, client):
        with patch.object(client, "_make_request", return_value={"results": {}}):
            assert await client.get_alert(123) == {}


class TestGetUsage:
    """Test get_usage method."""

    @pytest.fixture
    def client(self):
        return ScoutAPMAsync("test_key")

    @pytest.mark.asyncio
    async def test_get_usage_basic(self, client):
        """Test get_usage returns results."""
        mock_response = {
            "results": {
                "billing_period": {
                    "start": "2024-01-01T00:00:00Z",
                    "end": "2024-02-01T00:00:00Z",
                },
                "pricing_style": "per transaction",
                "apm": {"total_transactions": 500000},
            }
        }

        with patch.object(
            client, "_make_request", return_value=mock_response
        ) as mock_request:
            result = await client.get_usage()

            mock_request.assert_called_once_with("GET", "usage")
            assert result["billing_period"]["start"] == "2024-01-01T00:00:00Z"
            assert result["apm"]["total_transactions"] == 500000

    @pytest.mark.asyncio
    async def test_get_usage_with_limit(self, client):
        """Test get_usage includes limit when present."""
        mock_response = {
            "results": {
                "billing_period": {
                    "start": "2024-01-01T00:00:00Z",
                    "end": "2024-02-01T00:00:00Z",
                },
                "pricing_style": "per transaction",
                "apm": {"total_transactions": 500000, "limit": 1000000},
            }
        }

        with patch.object(client, "_make_request", return_value=mock_response):
            result = await client.get_usage()
            assert result["apm"]["limit"] == 1000000

    @pytest.mark.asyncio
    async def test_get_usage_per_node(self, client):
        """Test get_usage includes nodes for per-node pricing."""
        mock_response = {
            "results": {
                "billing_period": {
                    "start": "2024-01-01T00:00:00Z",
                    "end": "2024-02-01T00:00:00Z",
                },
                "pricing_style": "per node",
                "apm": {"total_transactions": 200000},
                "nodes": {"active_count": 5},
            }
        }

        with patch.object(client, "_make_request", return_value=mock_response):
            result = await client.get_usage()
            assert result["nodes"]["active_count"] == 5

    @pytest.mark.asyncio
    async def test_get_usage_with_errors_and_logs(self, client):
        """Test get_usage includes errors and logs when present."""
        mock_response = {
            "results": {
                "billing_period": {
                    "start": "2024-01-01T00:00:00Z",
                    "end": "2024-02-01T00:00:00Z",
                },
                "pricing_style": "per transaction",
                "apm": {"total_transactions": 100000},
                "errors": {"count": 150, "limit": 1000},
                "logs": {"bytes_used": 1073741824, "limit_bytes": 10737418240},
            }
        }

        with patch.object(client, "_make_request", return_value=mock_response):
            result = await client.get_usage()
            assert result["errors"]["count"] == 150
            assert result["logs"]["bytes_used"] == 1073741824

    @pytest.mark.asyncio
    async def test_get_usage_empty_results(self, client):
        """Test get_usage with empty results."""
        with patch.object(client, "_make_request", return_value={"results": {}}):
            result = await client.get_usage()
            assert result == {}


class TestExceptions:
    """Test custom exceptions."""

    def test_scout_apm_error(self):
        """Test base ScoutAPMError."""
        error = ScoutAPMError("Test error")
        assert str(error) == "Test error"
        assert isinstance(error, Exception)

    def test_scout_apm_auth_error(self):
        """Test ScoutAPMAuthError inheritance."""
        error = ScoutAPMAuthError("Auth error")
        assert str(error) == "Auth error"
        assert isinstance(error, ScoutAPMError)

    def test_scout_apm_api_error_basic(self):
        """Test basic ScoutAPMAPIError."""
        error = ScoutAPMAPIError("API error")
        assert str(error) == "API error"
        assert error.status_code is None
        assert error.response_data is None

    def test_scout_apm_api_error_full(self):
        """Test ScoutAPMAPIError with all parameters."""
        response_data = {"error": "details"}
        error = ScoutAPMAPIError("API error", 400, response_data)
        assert str(error) == "API error"
        assert error.status_code == 400
        assert error.response_data == response_data
