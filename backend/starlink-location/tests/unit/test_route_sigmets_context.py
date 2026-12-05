"""The selected immutable route, rather than a replay clock, owns identity."""

import importlib
import threading
from contextlib import contextmanager
from types import SimpleNamespace as NS

import pytest

from app.models.route import ParsedRoute, RouteMetadata, RoutePoint, RouteWaypoint


def module():
    return importlib.import_module("app.services.aviation_weather.route_context")


def route(name="Route A", lon=10):
    return ParsedRoute(
        metadata=RouteMetadata(name=name, file_path="fixture.kml", point_count=2),
        points=[
            RoutePoint(longitude=0, latitude=0),
            RoutePoint(longitude=lon, latitude=20),
        ],
    )


def manager(value):
    return NS(
        get_active_route_id=lambda: "route-a" if value else None,
        get_active_route=lambda: value,
    )


@pytest.mark.parametrize(
    "args,want",
    [
        (
            ("ordinary", "route-a", None, None, [[0.0, 0.0], [10.0, 20.0]]),
            "81b5005f4d0711b931d6b0853b6fc923729764774718cd3f1ec3a582b64534a7",
        ),
        (
            (
                "simulation",
                "røute",
                "runtime-1",
                "run-1",
                [[-180.0, -90.0], [180.0, 90.0]],
            ),
            "ebb5168797fc4f6cd95dab3937a549ec1cf6ebd7acf6978f07c3ba90df3da05c",
        ),
    ],
)
def test_cross_language_pinned_digest(args, want):
    assert module().route_context_key(*args) == want


@pytest.mark.parametrize(
    "length,want",
    [
        (129, "1cf1f14db6f2ccbab6fe6369c2ae67e841487e3132937ad66d54b1f2184eae84"),
        (256, "462d97e780aee3c97127ed4cff77e80436d656f18465c0c26e84bceb905e6f99"),
    ],
)
def test_astral_identifiers_match_browser_code_point_boundary(length, want):
    assert (
        module().route_context_key(
            "ordinary", "🚀" * length, None, None, [[0, 0], [10, 20]]
        )
        == want
    )
    assert module().route_context_key(
        "simulation", "r", "🚀" * length, "🚀" * length, [[0, 0], [10, 20]]
    )


@pytest.mark.parametrize(
    "args",
    [
        ("ordinary", "🚀" * 257, None, None),
        ("simulation", "r", "🚀" * 257, "run"),
        ("simulation", "r", "runtime", "🚀" * 257),
    ],
)
def test_rejects_257_code_points_in_each_identifier(args):
    with pytest.raises(ValueError):
        module().route_context_key(*args, [])


def test_zero_rename_and_ticking_do_not_change_identity():
    key = module().route_context_key
    assert key("ordinary", "route-a", None, None, [[0.0, -0.0], [10.0, 20.0]]) == key(
        "ordinary", "route-a", None, None, [[-0.0, 0.0], [10.0, 20.0]]
    )
    value = route()
    first = module().select_route_context(manager(value), None)
    value.metadata.name = "Renamed"
    value.points[1].altitude = 9000
    assert (
        module().select_route_context(manager(value), None).context_key
        == first.context_key
    )
    value.points.reverse()
    assert (
        module().select_route_context(manager(value), None).context_key
        != first.context_key
    )


@pytest.mark.parametrize(
    "points",
    [
        None,
        [[0.0, float("inf")]],
        [[181.0, 0.0]],
        [[0.0, 91.0]],
        [[True, 0.0]],
        [[0.0, 0.0]] * 20001,
    ],
)
def test_invalid_or_excessive_key_input_is_rejected(points):
    with pytest.raises(ValueError):
        module().route_context_key("ordinary", "route-a", None, None, points)


@pytest.mark.parametrize(
    "state", ["running", "completed", "cancelled", "failed", "idle"]
)
def test_only_current_selected_replay_artifacts_are_used(state):
    replay = route("Replay", 30)
    plan = NS(route_id="replay-route", artifacts=NS(route=replay))
    status = NS(
        state=state,
        runtime_id="runtime-1",
        run=NS(run_id="run-1", route_id="replay-route"),
    )
    service = NS(status=lambda: status, runtime=NS(selected_plan=lambda: plan))
    selected = module().select_route_context(manager(route()), service)
    assert selected.source == (
        "simulation" if state in ["running", "completed"] else "ordinary"
    )
    if selected.source == "simulation":
        assert selected.points[-1] == [30.0, 20.0]
        assert selected.runtime_id == "runtime-1" and selected.run_id == "run-1"
        original = selected.context_key
        status.run.run_id = "run-2"
        assert (
            module().select_route_context(manager(route()), service).context_key
            != original
        )
        status.run.route_id = "other-route"
        assert (
            module().select_route_context(manager(route()), service).source
            == "ordinary"
        )


def test_no_route_returns_none():
    assert module().select_route_context(manager(None), None) is None


def test_airfield_points_match_overview_named_waypoints_and_fallback():
    value = route()
    assert module().airfield_points(
        module().select_route_context(manager(value), None)
    ) == ((0.0, 0.0), (10.0, 20.0))
    value.waypoints = [
        RouteWaypoint(order=0, role="arrival", longitude=11, latitude=21),
        RouteWaypoint(order=1, role="departure", longitude=1, latitude=2),
    ]
    assert module().airfield_points(
        module().select_route_context(manager(value), None)
    ) == ((1.0, 2.0), (11.0, 21.0))
    assert module().airfield_points(None) == (None, None)


def test_copy_is_locked_but_hashing_allows_concurrent_route_edit(monkeypatch):
    value = route()
    lock = threading.RLock()
    held = False

    @contextmanager
    def gate():
        nonlocal held
        with lock:
            held = True
            yield
            held = False

    original = module().route_context_key

    def hash_after_edit(*args):
        assert not held
        with lock:
            value.points[-1].longitude = 70
        return original(*args)

    monkeypatch.setattr(module(), "get_active_leg_lock", lambda: gate())
    monkeypatch.setattr(module(), "route_context_key", hash_after_edit)

    def active():
        assert held
        return value

    selected = module().select_route_context(
        NS(get_active_route_id=lambda: "route-a", get_active_route=active), None
    )
    assert selected.points[-1] == [10.0, 20.0]
    assert value.points[-1].longitude == 70
