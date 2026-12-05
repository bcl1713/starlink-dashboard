"""Unit tests for satellite communication constraint rules engine."""

from datetime import datetime, timedelta, timezone

import pytest

from app.mission.models import Transport
from app.satellites.rules import ConstraintConfig, EventType, MissionEvent, RuleEngine


class TestMissionEvent:
    """Test mission event objects."""

    def test_event_creation(self):
        """Test creating a mission event."""
        now = datetime.now(timezone.utc)
        event = MissionEvent(
            timestamp=now,
            event_type=EventType.X_TRANSITION_START,
            transport=Transport.X,
            affected_transport=Transport.X,
            reason="X transition to X-1",
        )

        assert event.timestamp == now
        assert event.event_type == EventType.X_TRANSITION_START
        assert event.transport == Transport.X
        assert event.severity == "warning"

    def test_event_sorting(self):
        """Test sorting events by timestamp."""
        base_time = datetime.now(timezone.utc)

        event1 = MissionEvent(
            timestamp=base_time + timedelta(hours=1),
            event_type=EventType.X_TRANSITION_START,
            transport=Transport.X,
        )

        event2 = MissionEvent(
            timestamp=base_time,
            event_type=EventType.TAKEOFF_BUFFER,
            transport=Transport.X,
        )

        events = [event1, event2]
        sorted_events = sorted(events)

        assert sorted_events[0].timestamp == base_time
        assert sorted_events[1].timestamp == base_time + timedelta(hours=1)


class TestConstraintConfig:
    """Test constraint configuration."""

    def test_default_config(self):
        """Test default constraint values."""
        config = ConstraintConfig()

        assert config.normal_azimuth_min == 135.0
        assert config.normal_azimuth_max == 225.0
        assert config.aar_azimuth_min == 315.0
        assert config.aar_azimuth_max == 45.0
        assert config.transition_buffer_minutes == 15

    def test_custom_config(self):
        """Test custom constraint configuration."""
        config = ConstraintConfig(
            normal_azimuth_min=120.0,
            transition_buffer_minutes=20,
        )

        assert config.normal_azimuth_min == 120.0
        assert config.transition_buffer_minutes == 20


class TestRuleEngine:
    """Test rule evaluation engine."""

    def test_engine_initialization(self):
        """Test creating rule engine."""
        engine = RuleEngine()

        assert len(engine.events) == 0
        assert engine.config is not None

    def test_engine_with_custom_config(self):
        """Test rule engine with custom configuration."""
        config = ConstraintConfig(transition_buffer_minutes=20)
        engine = RuleEngine(config=config)

        assert engine.config.transition_buffer_minutes == 20

    def test_evaluate_x_azimuth_evaluation(self):
        """Test azimuth evaluation returns valid geometry."""
        engine = RuleEngine()

        # Aircraft at various positions relative to satellite
        is_violation, azimuth, debug = engine.evaluate_x_azimuth_window(
            aircraft_lat=45.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
        )

        # Should return valid boolean and azimuth
        assert isinstance(is_violation, bool)
        assert 0 <= azimuth < 360
        assert "absolute_azimuth_degrees" in debug
        assert "elevation_degrees" in debug

    def test_evaluate_x_azimuth_violation(self):
        """Test azimuth evaluation when violation occurs."""
        engine = RuleEngine()

        # This test is approximate; actual violation depends on exact geometry
        # At high northern latitude with satellite at different longitude
        is_violation, azimuth, debug = engine.evaluate_x_azimuth_window(
            aircraft_lat=85.0,  # High latitude
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            is_aar_mode=False,
        )

        # Verify we get numeric results
        assert isinstance(is_violation, bool)
        assert 0 <= azimuth < 360
        assert "absolute_azimuth_degrees" in debug
        assert "elevation_degrees" in debug

    def test_add_x_transition_events(self):
        """Test adding X transition degrade events."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)

        engine.add_x_transition_events(now, "X-1", is_aar_mode=False)

        assert len(engine.events) == 2

        # Check event types
        event_types = {e.event_type for e in engine.events}
        assert EventType.X_TRANSITION_START in event_types
        assert EventType.X_TRANSITION_END in event_types

        # Check timestamps (should be ±15 min)
        sorted_events = sorted(engine.events)
        time_diff = sorted_events[1].timestamp - sorted_events[0].timestamp
        assert time_diff == timedelta(minutes=30)

    def test_add_ka_coverage_events(self):
        """Test adding Ka coverage entry/exit events."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)
        end = now + timedelta(hours=1)

        engine.add_ka_coverage_events(now, end, "POR")

        assert len(engine.events) == 2

        # Check event types
        event_types = {e.event_type for e in engine.events}
        assert EventType.KA_COVERAGE_ENTRY in event_types
        assert EventType.KA_COVERAGE_EXIT in event_types

    def test_add_manual_outage_events(self):
        """Test adding manual outage window events."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)
        end = now + timedelta(hours=2)

        engine.add_manual_outage_events(now, end, Transport.KA, "Scheduled maintenance")

        assert len(engine.events) == 2

        # Check event types
        event_types = {e.event_type for e in engine.events}
        assert EventType.KA_OUTAGE_START in event_types
        assert EventType.KA_OUTAGE_END in event_types

    def test_add_takeoff_landing_buffers(self):
        """Test adding takeoff and landing buffer events."""
        engine = RuleEngine()
        departure = datetime.now(timezone.utc)
        landing = departure + timedelta(hours=10)

        engine.add_takeoff_landing_buffers(departure, landing)

        # Should have 12 events (start/end for each buffer across 3 transports)
        assert len(engine.events) == 12

        takeoff_events = [
            e for e in engine.events if e.event_type == EventType.TAKEOFF_BUFFER
        ]
        landing_events = [
            e for e in engine.events if e.event_type == EventType.LANDING_BUFFER
        ]

        assert len(takeoff_events) == 6
        assert len(landing_events) == 6
        assert {e.transport for e in takeoff_events} == {
            Transport.X,
            Transport.KA,
            Transport.KU,
        }
        assert {e.transport for e in landing_events} == {
            Transport.X,
            Transport.KA,
            Transport.KU,
        }
        assert any("Safety-of-Flight" in e.reason for e in takeoff_events)
        assert any("Safety-of-Flight" in e.reason for e in landing_events)

        takeoff_start = min(e.timestamp for e in takeoff_events)
        takeoff_end = max(e.timestamp for e in takeoff_events)
        landing_start = min(e.timestamp for e in landing_events)
        landing_end = max(e.timestamp for e in landing_events)
        assert takeoff_end - takeoff_start == timedelta(minutes=15)
        assert landing_end - landing_start == timedelta(minutes=15)

    def test_add_aar_window_events(self):
        """Test adding AAR window events."""
        engine = RuleEngine()
        start = datetime.now(timezone.utc) + timedelta(hours=2)
        end = start + timedelta(minutes=45)

        engine.add_aar_window_events(start, end, "AAR-1")

        assert len(engine.events) == 2

        event_types = {e.event_type for e in engine.events}
        assert EventType.AAR_WINDOW in event_types
        reasons = {e.reason for e in engine.events}
        assert reasons == {"AAR Start", "AAR End"}

    def test_get_sorted_events(self):
        """Test getting events in sorted order."""
        engine = RuleEngine()
        base_time = datetime.now(timezone.utc)

        # Add events out of order
        engine.add_aar_window_events(
            base_time + timedelta(hours=2), base_time + timedelta(hours=3)
        )
        engine.add_takeoff_landing_buffers(base_time, base_time + timedelta(hours=10))

        sorted_events = engine.get_sorted_events()

        # Verify sorted by timestamp
        for i in range(len(sorted_events) - 1):
            assert sorted_events[i].timestamp <= sorted_events[i + 1].timestamp

    def test_generate_advisories(self):
        """Test generating human-readable advisories."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)

        engine.add_x_transition_events(now + timedelta(hours=2), "X-1")

        advisories = engine.generate_advisories()

        # Should have at least one advisory about X transition
        assert len(advisories) > 0
        assert any("X" in adv for adv in advisories)

    def test_clear_events(self):
        """Test clearing all events."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)

        engine.add_x_transition_events(now, "X-1")
        assert len(engine.events) > 0

        engine.clear_events()
        assert len(engine.events) == 0

    def test_multiple_transport_events(self):
        """Test engine with events from multiple transports."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)

        engine.add_x_transition_events(now, "X-1")
        engine.add_ka_coverage_events(
            now + timedelta(hours=1), now + timedelta(hours=2), "POR"
        )
        engine.add_manual_outage_events(
            now + timedelta(hours=3),
            now + timedelta(hours=4),
            Transport.KU,
            "Ku maintenance",
        )

        assert len(engine.events) == 6

        # Verify transport distribution
        x_events = [e for e in engine.events if e.transport == Transport.X]
        ka_events = [e for e in engine.events if e.transport == Transport.KA]
        ku_events = [e for e in engine.events if e.transport == Transport.KU]

        assert len(x_events) == 2
        assert len(ka_events) == 2
        assert len(ku_events) == 2

    def test_event_severity_levels(self):
        """Test that events have appropriate severity levels."""
        engine = RuleEngine()
        now = datetime.now(timezone.utc)

        engine.add_takeoff_landing_buffers(now, now + timedelta(hours=10))
        events = engine.get_sorted_events()

        landing_events = [e for e in events if e.event_type == EventType.LANDING_BUFFER]
        assert any(e.severity == "safety" for e in landing_events)
        assert any(e.severity == "info" for e in landing_events)

    def test_buffer_configuration_affects_timing(self):
        """Test that buffer configuration changes event timing."""
        config1 = ConstraintConfig(transition_buffer_minutes=15)
        engine1 = RuleEngine(config=config1)

        config2 = ConstraintConfig(transition_buffer_minutes=20)
        engine2 = RuleEngine(config=config2)

        now = datetime.now(timezone.utc)

        engine1.add_x_transition_events(now, "X-1")
        engine2.add_x_transition_events(now, "X-1")

        events1 = engine1.get_sorted_events()
        events2 = engine2.get_sorted_events()

        # Calculate time differences
        time_diff1 = events1[1].timestamp - events1[0].timestamp
        time_diff2 = events2[1].timestamp - events2[0].timestamp

        # Different configurations should produce different timings
        assert time_diff1 == timedelta(minutes=30)  # ±15
        assert time_diff2 == timedelta(minutes=40)  # ±20
        assert time_diff1 != time_diff2

    def test_aar_mode_flag(self):
        """Test that AAR mode flag is properly handled."""
        engine = RuleEngine()

        # Both should complete without error
        # (actual violation depends on geometry)
        is_violation1, az1, _ = engine.evaluate_x_azimuth_window(
            aircraft_lat=30.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            is_aar_mode=False,  # Normal ops
        )

        is_violation2, az2, _ = engine.evaluate_x_azimuth_window(
            aircraft_lat=30.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            is_aar_mode=True,  # AAR mode
        )

        # Both should return valid results
        assert isinstance(is_violation1, bool)
        assert isinstance(is_violation2, bool)
        assert 0 <= az1 < 360
        assert 0 <= az2 < 360

    def test_heading_relative_azimuth(self, monkeypatch):
        """Heading should act as 0° reference for azimuth checks."""
        engine = RuleEngine()

        monkeypatch.setattr(
            "app.satellites.rules.look_angles",
            lambda *args, **kwargs: (200.0, 45.0),
        )

        is_violation, relative, debug = engine.evaluate_x_azimuth_window(
            aircraft_lat=0.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            heading_deg=20.0,
            is_aar_mode=False,
        )

        assert is_violation is False  # The retired aft cone does not restrict X.
        assert relative == pytest.approx(180.0)
        assert pytest.approx(200.0, rel=1e-3) == debug["absolute_azimuth_degrees"]

    def test_forward_cone_only_in_aar_mode(self, monkeypatch):
        """Forward cone limits apply exclusively during AAR windows."""
        engine = RuleEngine()

        monkeypatch.setattr(
            "app.satellites.rules.look_angles",
            lambda *args, **kwargs: (350.0, 45.0),
        )

        # Outside AAR window this relative azimuth should be allowed
        normal_violation, rel_normal, _ = engine.evaluate_x_azimuth_window(
            aircraft_lat=0.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            heading_deg=0.0,
            is_aar_mode=False,
        )

        aar_violation, rel_aar, _ = engine.evaluate_x_azimuth_window(
            aircraft_lat=0.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            heading_deg=0.0,
            is_aar_mode=True,
        )

        assert rel_normal == pytest.approx(350.0)
        assert rel_aar == pytest.approx(350.0)
        assert normal_violation is False
        assert aar_violation is True

    def test_elevation_violation_metadata(self, monkeypatch):
        """Low elevation violations should be flagged separately."""
        engine = RuleEngine()

        monkeypatch.setattr(
            "app.satellites.rules.look_angles",
            lambda *args, **kwargs: (110.0, -2.5),
        )

        is_violation, _, debug = engine.evaluate_x_azimuth_window(
            aircraft_lat=0.0,
            aircraft_lon=0.0,
            aircraft_alt=0.0,
            satellite_lon=0.0,
            timestamp=datetime.now(timezone.utc),
            is_aar_mode=False,
        )

        assert is_violation is True
        assert debug["violation_reason"] == "elevation"
        assert debug["elevation_below_min"] is True

    @pytest.mark.parametrize("is_aar_mode", [False, True], ids=["normal", "aar"])
    @pytest.mark.parametrize(
        "elevation, expected_violation",
        [(5.0, True), (9.999, True), (10.0, False), (10.001, False)],
    )
    def test_x_elevation_minimum_boundary(
        self, monkeypatch, is_aar_mode, elevation, expected_violation
    ):
        """Both modes reject positive elevations below 10°, inclusively allowing 10°."""
        # Isolate the elevation boundary with an azimuth outside both cones.
        monkeypatch.setattr(
            "app.satellites.rules.look_angles", lambda *args: (90.0, elevation)
        )
        violation, azimuth, debug = RuleEngine().evaluate_x_azimuth_window(
            0.0,
            0.0,
            0.0,
            72.0,
            timestamp=datetime(2035, 3, 1, tzinfo=timezone.utc),
            heading_deg=0.0,
            is_aar_mode=is_aar_mode,
        )

        assert violation is expected_violation
        assert azimuth == 90.0
        assert debug["elevation_degrees"] == elevation
        assert debug["min_elevation_degrees"] == 10.0
        assert debug["elevation_below_min"] is expected_violation
        assert debug.get("violation_reason") == (
            "elevation" if expected_violation else None
        )

    @pytest.mark.parametrize("is_aar_mode", [False, True], ids=["normal", "aar"])
    def test_x_low_elevation_real_geometry(self, is_aar_mode):
        """An invented equatorial aircraft cannot use a satellite 72° east."""
        violation, azimuth, debug = RuleEngine().evaluate_x_azimuth_window(
            0.0,
            0.0,
            0.0,
            72.0,
            timestamp=datetime(2035, 3, 1, tzinfo=timezone.utc),
            heading_deg=0.0,
            is_aar_mode=is_aar_mode,
        )

        assert azimuth == pytest.approx(90.0)
        assert debug["elevation_degrees"] == pytest.approx(9.4177, abs=0.0001)
        assert violation is True
        assert debug["violation_reason"] == "elevation"
        assert debug["elevation_below_min"] is True
        assert debug["min_elevation_degrees"] == 10.0

    @pytest.mark.parametrize("is_aar_mode", [False, True], ids=["normal", "aar"])
    @pytest.mark.parametrize(
        "minimum, expected_violation", [(0.0, False), (15.0, True)]
    )
    def test_x_explicit_elevation_override(
        self, is_aar_mode, minimum, expected_violation
    ):
        """Explicit minima can still allow or reject the same real geometry."""
        engine = RuleEngine(ConstraintConfig(elevation_min_degrees=minimum))
        violation, _, debug = engine.evaluate_x_azimuth_window(
            0.0,
            0.0,
            0.0,
            72.0,
            timestamp=datetime(2035, 3, 1, tzinfo=timezone.utc),
            heading_deg=0.0,
            is_aar_mode=is_aar_mode,
        )

        assert violation is expected_violation
        assert debug["min_elevation_degrees"] == minimum
        assert debug["elevation_below_min"] is expected_violation

    @pytest.mark.parametrize("is_aar_mode, azimuth", [(False, 180.0), (True, 0.0)])
    def test_x_minimum_elevation_still_enforces_azimuth_cones(
        self, monkeypatch, is_aar_mode, azimuth
    ):
        """Meeting the elevation minimum does not bypass heading-relative cones."""
        monkeypatch.setattr(
            "app.satellites.rules.look_angles", lambda *args: (azimuth + 20.0, 10.0)
        )
        violation, relative, debug = RuleEngine().evaluate_x_azimuth_window(
            0.0,
            0.0,
            0.0,
            72.0,
            timestamp=datetime(2035, 3, 1, tzinfo=timezone.utc),
            heading_deg=20.0,
            is_aar_mode=is_aar_mode,
        )

        assert violation is is_aar_mode
        assert relative == azimuth
        assert debug["elevation_below_min"] is False
        assert debug.get("violation_reason") == ("azimuth" if is_aar_mode else None)
