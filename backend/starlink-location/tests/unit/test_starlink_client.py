"""Unit tests for StarlinkClient wrapper.

Tests cover connection management, telemetry collection, and error handling
using mocked gRPC responses.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.live.client import StarlinkClient
from app.models.telemetry import (
    TelemetryData,
)


class TestStarlinkClientInitialization:
    """Test StarlinkClient initialization and configuration."""

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_init_default_target(self, mock_context_class):
        """Test initialization with default target."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient(connect_immediately=True)
        assert client.target == "192.168.100.1:9200"
        assert client.timeout == pytest.approx(5.0)
        assert client.context is mock_context
        assert client.is_connected() is True

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_init_custom_target(self, mock_context_class):
        """Test initialization with custom target."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient(target="192.168.1.100:9200")
        assert client.target == "192.168.1.100:9200"

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_init_custom_timeout(self, mock_context_class):
        """Test initialization with custom timeout."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient(timeout=10.0)
        assert client.timeout == pytest.approx(10.0)

    def test_init_invalid_target_no_port(self):
        """Test initialization fails with invalid target format."""
        with pytest.raises(ValueError, match="Invalid target format"):
            StarlinkClient(target="192.168.100.1")

    def test_init_invalid_target_empty(self):
        """Test initialization fails with empty target."""
        with pytest.raises(ValueError, match="Invalid target format"):
            StarlinkClient(target="")

    def test_init_invalid_timeout_zero(self):
        """Test initialization fails with zero timeout."""
        with pytest.raises(ValueError, match="Timeout must be positive"):
            StarlinkClient(timeout=0.0)

    def test_init_invalid_timeout_negative(self):
        """Test initialization fails with negative timeout."""
        with pytest.raises(ValueError, match="Timeout must be positive"):
            StarlinkClient(timeout=-1.0)


class TestStarlinkClientConnection:
    """Test connection management."""

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_connect_success(self, mock_context_class):
        """Test successful connection."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient()
        result = client.connect()

        assert result is True
        assert client.is_connected() is True
        assert client.context is mock_context
        mock_context_class.assert_called_once()

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_connect_already_connected(self, mock_context_class):
        """Test connect() returns True if already connected."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient()
        client.connect()
        mock_context_class.reset_mock()

        # Second connect should return True without creating new context
        result = client.connect()

        assert result is True
        mock_context_class.assert_not_called()

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_connect_grpc_error(self, mock_context_class):
        """Test connection failure with gRPC error."""
        import starlink_grpc

        mock_context_class.side_effect = starlink_grpc.GrpcError("Connection failed")

        # With connect_immediately=True, error is raised during init
        with pytest.raises(starlink_grpc.GrpcError):
            client = StarlinkClient(connect_immediately=True)

        # With connect_immediately=False, error is raised during connect()
        mock_context_class.side_effect = starlink_grpc.GrpcError("Connection failed")
        client = StarlinkClient(connect_immediately=False)
        result = client.connect()

        assert result is False
        assert client.is_connected() is False
        assert client.context is None

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_disconnect_success(self, mock_context_class):
        """Test successful disconnection."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        client = StarlinkClient()
        client.connect()
        client.disconnect()

        assert client.is_connected() is False
        assert client.context is None
        mock_context.close.assert_called_once()

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_disconnect_not_connected(self, mock_context_class):
        """Test disconnect when not connected."""
        client = StarlinkClient()
        # Should not raise exception
        client.disconnect()

        assert client.is_connected() is False
        assert client.context is None

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_disconnect_close_error(self, mock_context_class):
        """Test disconnect handles close errors gracefully."""
        mock_context = MagicMock()
        mock_context.close.side_effect = RuntimeError("Close failed")
        mock_context_class.return_value = mock_context

        client = StarlinkClient()
        client.connect()
        # Should not raise exception
        client.disconnect()

        assert client.is_connected() is False
        assert client.context is None


class TestStarlinkClientConnectionTest:
    """Test connection test method."""

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_test_connection_success(self, mock_context_class, mock_status):
        """Test successful connection test."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.return_value = ({"uptime": 1000}, {}, {})

        client = StarlinkClient()
        result = client.test_connection()

        assert result is True
        mock_status.assert_called_once()

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_test_connection_grpc_error(self, mock_context_class, mock_status):
        """Test connection test fails with gRPC error."""
        import starlink_grpc

        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.side_effect = starlink_grpc.GrpcError("Connection failed")

        client = StarlinkClient()
        result = client.test_connection()

        assert result is False
        assert client.is_connected() is False

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_test_connection_unexpected_error(self, mock_context_class, mock_status):
        """Test connection test handles unexpected errors."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.side_effect = ValueError("Unexpected error")

        client = StarlinkClient()
        result = client.test_connection()

        assert result is False


class TestStarlinkClientStatusData:
    """Test status data retrieval."""

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_status_data_success(self, mock_context_class, mock_status):
        """Test successful status data retrieval."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        status_dict = {"uptime": 1000, "pop_ping_latency_ms": 50.0}
        obstruction_dict = {"fraction_obstructed": 0.1}
        alert_dict = {}

        mock_status.return_value = (status_dict, obstruction_dict, alert_dict)

        client = StarlinkClient()
        status, obstruction, alerts = client.get_status_data()

        assert status == status_dict
        assert obstruction == obstruction_dict
        assert alerts == alert_dict

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_status_data_auto_connect(self, mock_context_class, mock_status):
        """Test status data retrieval auto-connects if needed."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.return_value = ({}, {}, {})

        client = StarlinkClient()
        assert client.context is None

        client.get_status_data()

        assert client.context is mock_context
        mock_context_class.assert_called_once()

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_status_data_grpc_error(self, mock_context_class, mock_status):
        """Test status data retrieval fails gracefully."""
        import starlink_grpc

        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.side_effect = starlink_grpc.GrpcError("API error")

        client = StarlinkClient()
        with pytest.raises(starlink_grpc.GrpcError):
            client.get_status_data()


class TestStarlinkClientLocationData:
    """Test location data retrieval."""

    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_location_data_success(self, mock_context_class, mock_location):
        """Test successful location data retrieval."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        location_dict = {
            "latitude": 40.7128,
            "longitude": -74.0060,
            "altitude": 100.0,
        }
        mock_location.return_value = location_dict

        client = StarlinkClient()
        location = client.get_location_data()

        assert location == location_dict

    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_location_data_auto_connect(self, mock_context_class, mock_location):
        """Test location data retrieval auto-connects if needed."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_location.return_value = {}

        client = StarlinkClient()
        client.get_location_data()

        mock_context_class.assert_called_once()


class TestStarlinkClientHistoryStats:
    """Test history statistics retrieval."""

    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_history_stats_success(self, mock_context_class, mock_history):
        """Test successful history stats retrieval."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        mock_history.return_value = ({}, {}, {}, {}, {}, {}, {})

        client = StarlinkClient()
        result = client.get_history_stats()

        assert len(result) == 7
        mock_history.assert_called_once_with(parse_samples=-1, context=mock_context)

    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_history_stats_custom_samples(self, mock_context_class, mock_history):
        """Test history stats with custom sample count."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_history.return_value = ({}, {}, {}, {}, {}, {}, {})

        client = StarlinkClient()
        client.get_history_stats(parse_samples=50)

        mock_history.assert_called_once_with(parse_samples=50, context=mock_context)


class TestStarlinkClientTelemetry:
    """Test comprehensive telemetry retrieval."""

    @pytest.mark.parametrize(
        "software_update_groups",
        [(), ({"software_update_progress": 0.5},)],
        ids=["legacy", "with-software-update"],
    )
    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_telemetry_success(
        self,
        mock_context_class,
        mock_status,
        mock_location,
        mock_history,
        software_update_groups,
    ):
        """Test successful comprehensive telemetry retrieval."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        # Mock status data
        status_dict = {
            "uptime": 3600.0,
            "pop_ping_latency_ms": 50.0,
            "downlink_throughput_bps": 100e6,  # 100 Mbps
            "uplink_throughput_bps": 20e6,  # 20 Mbps
            "pop_ping_drop_rate": 0.01,  # 1%
            "temperature_c": 35.0,
            "fraction_obstructed": 0.15,
        }
        obstruction_dict = {
            "wedges_fraction_obstructed[]": [None] * 12,
            "raw_wedges_fraction_obstructed[]": [None] * 12,
            "valid_s": None,
        }
        alert_dict = {}
        mock_status.return_value = (
            status_dict,
            obstruction_dict,
            alert_dict,
            *software_update_groups,
        )

        # Mock location data
        location_dict = {
            "latitude": 40.7128,
            "longitude": -74.0060,
            "altitude": 100.0,
        }
        mock_location.return_value = location_dict

        # Mock history stats
        mock_history.return_value = ({}, {}, {}, {}, {}, {}, {})

        client = StarlinkClient()
        telemetry = client.get_telemetry()

        assert isinstance(telemetry, TelemetryData)
        assert telemetry.position.latitude == pytest.approx(40.7128)
        assert telemetry.position.longitude == pytest.approx(-74.0060)
        # Altitude is converted from meters to feet (100m * 3.28084 = 328.084 ft)
        assert telemetry.position.altitude == pytest.approx(328.084)
        assert telemetry.network.latency_ms == pytest.approx(50.0)
        assert telemetry.network.throughput_down_mbps == pytest.approx(100.0)
        assert telemetry.network.throughput_up_mbps == pytest.approx(20.0)
        assert telemetry.network.packet_loss_percent == pytest.approx(1.0)
        assert telemetry.obstruction.obstruction_percent == pytest.approx(15.0)
        assert telemetry.environmental.uptime_seconds == pytest.approx(3600.0)
        assert telemetry.environmental.temperature_celsius == pytest.approx(35.0)

    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_telemetry_missing_gps(
        self,
        mock_context_class,
        mock_status,
        mock_location,
        mock_history,
    ):
        """Test telemetry retrieval with missing GPS data."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        status_dict = {
            "uptime": 3600.0,
            "pop_ping_latency_ms": 50.0,
            "downlink_throughput_bps": 100e6,
            "uplink_throughput_bps": 20e6,
            "pop_ping_drop_rate": 0.01,
        }
        mock_status.return_value = (status_dict, {}, {})

        # Location returns None for GPS
        location_dict = {"latitude": None, "longitude": None, "altitude": 0.0}
        mock_location.return_value = location_dict

        mock_history.return_value = ({}, {}, {}, {}, {}, {}, {})

        client = StarlinkClient()
        telemetry = client.get_telemetry()

        assert telemetry.position.latitude == pytest.approx(0.0)
        assert telemetry.position.longitude == pytest.approx(0.0)

    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_telemetry_grpc_error(
        self,
        mock_context_class,
        mock_status,
        mock_location,
        mock_history,
    ):
        """Test telemetry retrieval fails gracefully on gRPC error."""
        import starlink_grpc

        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_status.side_effect = starlink_grpc.GrpcError("API error")

        client = StarlinkClient()
        with pytest.raises(starlink_grpc.GrpcError):
            client.get_telemetry()

    @patch("app.live.client.starlink_grpc.history_stats")
    @patch("app.live.client.starlink_grpc.location_data")
    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_telemetry_missing_keys(
        self,
        mock_context_class,
        mock_status,
        mock_location,
        mock_history,
    ):
        """Test telemetry retrieval handles missing keys gracefully."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        # Minimal status dict missing expected keys
        status_dict = {}
        mock_status.return_value = (status_dict, {}, {})
        location_dict = {
            "latitude": 40.7128,
            "longitude": -74.0060,
            "altitude": 100.0,
        }
        mock_location.return_value = location_dict
        mock_history.return_value = ({}, {}, {}, {}, {}, {}, {})

        client = StarlinkClient()
        telemetry = client.get_telemetry()

        # Should use defaults when keys are missing
        assert telemetry.network.latency_ms == pytest.approx(0.0)
        assert telemetry.network.throughput_down_mbps == pytest.approx(0.0)


# Literal source/normalized values catch wrong units and per-field coupling.
METRIC_SOURCES = [
    ("latency_ms", "pop_ping_latency_ms", 50, 50.0),
    ("throughput_down_mbps", "downlink_throughput_bps", 100e6, 100.0),
    ("throughput_up_mbps", "uplink_throughput_bps", 20e6, 20.0),
    ("packet_loss_percent", "pop_ping_drop_rate", 0.01, 1.0),
    ("obstruction_percent", "fraction_obstructed", 0.15, 15.0),
]


@pytest.fixture
def observation_source():
    """Mock only dish I/O, leaving telemetry extraction real."""
    status = {
        "uptime": 3600.0,
        "pop_ping_latency_ms": 50,
        "downlink_throughput_bps": 100e6,
        "uplink_throughput_bps": 20e6,
        "pop_ping_drop_rate": 0.01,
        "fraction_obstructed": 0.15,
    }
    obstruction = {"valid_s": None}
    with (
        patch("app.live.client.starlink_grpc.ChannelContext"),
        patch(
            "app.live.client.starlink_grpc.status_data",
            return_value=(status, obstruction, {}),
        ),
        patch(
            "app.live.client.starlink_grpc.location_data",
            return_value={
                "latitude": 40.7128,
                "longitude": -74.006,
                "altitude": 100,
            },
        ),
        patch(
            "app.live.client.starlink_grpc.history_stats",
            return_value=({}, {}, {}, {}, {}, {}, {}),
        ),
    ):
        yield StarlinkClient(), status, obstruction


def metric_value(telemetry, metric):
    container = (
        telemetry.obstruction if metric == "obstruction_percent" else telemetry.network
    )
    return getattr(container, metric)


@pytest.mark.parametrize("metric,key,source,expected", METRIC_SOURCES)
@pytest.mark.parametrize("zero", [0, 0.0])
def test_measured_zero_is_available(
    observation_source, metric, key, source, expected, zero
):
    client, status, _ = observation_source
    status[key] = zero
    telemetry = client.get_telemetry()
    assert metric_value(telemetry, metric) == 0.0
    assert getattr(telemetry.metric_availability, metric) is True


@pytest.mark.parametrize("metric,key,source,expected", METRIC_SOURCES)
@pytest.mark.parametrize(
    "invalid",
    [
        "missing",
        None,
        "bad",
        "12.5",
        True,
        False,
        float("nan"),
        float("inf"),
        -float("inf"),
    ],
)
def test_partial_loss_and_next_batch_recovery(
    observation_source, metric, key, source, expected, invalid
):
    client, status, _ = observation_source
    if invalid == "missing":
        del status[key]
    else:
        status[key] = invalid
    telemetry = client.get_telemetry()
    assert metric_value(telemetry, metric) == 0.0
    assert getattr(telemetry.metric_availability, metric) is False
    for other, _, _, other_expected in METRIC_SOURCES:
        if other != metric:
            assert getattr(telemetry.metric_availability, other) is True
            assert metric_value(telemetry, other) == pytest.approx(other_expected)
    status[key] = source
    recovered = client.get_telemetry()
    assert getattr(recovered.metric_availability, metric) is True
    assert metric_value(recovered, metric) == pytest.approx(expected)
    assert getattr(telemetry.metric_availability, metric) is False


@pytest.mark.parametrize("primary", ["missing", None, "bad", True, float("nan")])
def test_obstruction_fallback_only_when_primary_absent(observation_source, primary):
    client, status, obstruction = observation_source
    obstruction["fraction_obstructed"] = 0.25
    if primary == "missing":
        del status["fraction_obstructed"]
    else:
        status["fraction_obstructed"] = primary
    telemetry = client.get_telemetry()
    assert telemetry.metric_availability.obstruction_percent is (primary == "missing")
    assert telemetry.obstruction.obstruction_percent == (
        25.0 if primary == "missing" else 0.0
    )


@pytest.mark.parametrize("valid_s", [None, 0, 100])
def test_obstruction_detail_completeness_does_not_veto_status_fraction(
    observation_source, valid_s
):
    client, _, obstruction = observation_source
    obstruction["valid_s"] = valid_s
    telemetry = client.get_telemetry()
    assert telemetry.metric_availability.obstruction_percent is True
    assert telemetry.obstruction.obstruction_percent == pytest.approx(15.0)


@pytest.mark.parametrize(
    "metric,key",
    [
        ("packet_loss_percent", "pop_ping_drop_rate"),
        ("obstruction_percent", "fraction_obstructed"),
    ],
)
def test_scaled_nonfinite_value_is_unavailable(observation_source, metric, key):
    client, status, _ = observation_source
    status[key] = 1e308
    telemetry = client.get_telemetry()
    assert getattr(telemetry.metric_availability, metric) is False
    assert metric_value(telemetry, metric) == 0.0


class TestStarlinkClientGPSConfig:
    """Test GPS configuration methods."""

    @pytest.mark.parametrize(
        "software_update_groups",
        [(), ({"software_update_progress": 0.5},)],
        ids=["legacy", "with-software-update"],
    )
    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_gps_config_success(
        self, mock_context_class, mock_status, software_update_groups
    ):
        """Test successful GPS config retrieval."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        status_dict = {
            "gps_enabled": True,
            "gps_ready": True,
            "gps_sats": 12,
        }
        mock_status.return_value = (status_dict, {}, {}, *software_update_groups)

        client = StarlinkClient()
        config = client.get_gps_config()

        assert config["enabled"] is True
        assert config["ready"] is True
        assert config["satellites"] == 12

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_get_gps_config_defaults(self, mock_context_class, mock_status):
        """Test GPS config retrieval with missing fields uses defaults."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        status_dict = {}  # Empty status
        mock_status.return_value = (status_dict, {}, {})

        client = StarlinkClient()
        config = client.get_gps_config()

        assert config["enabled"] is False
        assert config["ready"] is False
        assert config["satellites"] == 0

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.set_gps_config")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_set_gps_config_enable(self, mock_context_class, mock_set_gps, mock_status):
        """Test enabling GPS config."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_set_gps.return_value = True

        status_dict = {
            "gps_enabled": True,
            "gps_ready": True,
            "gps_sats": 10,
        }
        mock_status.return_value = (status_dict, {}, {})

        client = StarlinkClient()
        config = client.set_gps_config(enable=True)

        mock_set_gps.assert_called_once_with(enable=True, context=mock_context)
        assert config["enabled"] is True

    @patch("app.live.client.starlink_grpc.status_data")
    @patch("app.live.client.starlink_grpc.set_gps_config")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_set_gps_config_disable(
        self, mock_context_class, mock_set_gps, mock_status
    ):
        """Test disabling GPS config."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_set_gps.return_value = False

        status_dict = {
            "gps_enabled": False,
            "gps_ready": False,
            "gps_sats": 0,
        }
        mock_status.return_value = (status_dict, {}, {})

        client = StarlinkClient()
        config = client.set_gps_config(enable=False)

        mock_set_gps.assert_called_once_with(enable=False, context=mock_context)
        assert config["enabled"] is False

    @patch("app.live.client.starlink_grpc.set_gps_config")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_set_gps_config_permission_denied(self, mock_context_class, mock_set_gps):
        """Test GPS config change denied raises PermissionError."""
        import starlink_grpc

        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_set_gps.side_effect = starlink_grpc.GrpcError("PERMISSION_DENIED")

        client = StarlinkClient()
        with pytest.raises(
            PermissionError, match="GPS configuration change not permitted"
        ):
            client.set_gps_config(enable=True)

    @patch("app.live.client.starlink_grpc.set_gps_config")
    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_set_gps_config_grpc_error(self, mock_context_class, mock_set_gps):
        """Test GPS config change fails with other gRPC error."""
        import starlink_grpc

        mock_context = MagicMock()
        mock_context_class.return_value = mock_context
        mock_set_gps.side_effect = starlink_grpc.GrpcError("Connection failed")

        client = StarlinkClient()
        with pytest.raises(starlink_grpc.GrpcError):
            client.set_gps_config(enable=True)


class TestStarlinkClientContextManager:
    """Test context manager functionality."""

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_context_manager_success(self, mock_context_class):
        """Test context manager usage."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        with StarlinkClient() as client:
            assert client.is_connected() is True

        assert client.is_connected() is False
        mock_context.close.assert_called_once()

    @patch("app.live.client.starlink_grpc.ChannelContext")
    def test_context_manager_with_exception(self, mock_context_class):
        """Test context manager cleans up on exception."""
        mock_context = MagicMock()
        mock_context_class.return_value = mock_context

        try:
            with StarlinkClient() as client:
                assert client.is_connected() is True
                raise ValueError("Test error")
        except ValueError:
            pass

        assert client.is_connected() is False
        mock_context.close.assert_called_once()


@pytest.mark.parametrize(
    ("latitude", "longitude", "valid"),
    [
        (0, 0, True),
        (None, 10, False),
        (10, None, False),
        (91, 0, False),
        (0, 181, False),
        (float("nan"), 0, False),
        (True, 0, False),
    ],
)
def test_position_provenance_is_separate_from_network_collection(
    observation_source, latitude, longitude, valid
):
    client, _, _ = observation_source
    with patch(
        "app.live.client.starlink_grpc.location_data",
        return_value={"latitude": latitude, "longitude": longitude, "altitude": 100},
    ):
        telemetry = client.get_telemetry()
    assert (telemetry.position.observed_at is not None) is valid
    assert telemetry.metric_availability.latency_ms is True
    if valid:
        assert telemetry.position.observed_at <= telemetry.timestamp
        assert telemetry.position.latitude == 0
        assert telemetry.position.longitude == 0
