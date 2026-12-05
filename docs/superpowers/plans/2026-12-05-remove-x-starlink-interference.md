# Remove X-band/Starlink Interference Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the obsolete X-band/Starlink aft-cone restriction throughout planning and customer-facing results while retaining independent X constraints and saved-mission compatibility.

**Architecture:** Make the shared planner and legacy timeline stop generating interference evidence. Then make live and customer projections ignore historical interference-only evidence while preserving old payload parsing. Verify that X independently protects Starshield transition windows.

**Tech Stack:** Python 3.11/FastAPI/Pydantic/pytest; React/TypeScript/Vitest; existing HTML/PDF briefing renderer.

**Spec:** `docs/superpowers/specs/2026-12-05-remove-x-starlink-interference-design.md`

## Global Constraints

- The normal 135°–225° aft cone was solely a Starlink-preference restriction.
- Keep 10° minimum elevation, AR forward-sector restrictions, manual AR tracks, X satellite transition buffers, explicit outages, and transport disablement.
- Keep Starshield assumed available unless explicitly disabled or marked down; unknown PoP and handover timing do not create outages.
- Keep old stored fields and payloads readable; current calculations and displays must not apply the retired restriction.
- Keep Overview a brief customer-facing map; do not add diagnostic panels, planning controls, or acknowledgement gates.
- Run bounded checks and clean up task-owned runtime resources.

## Review Focus

1. Aft-cone-only route with usable Starshield: X stays available and outage cost is zero (Task 1).
2. Aft-cone route with Starshield disabled: X still stays available; no conditional release logic survives (Task 1).
3. Aft cone overlapping an AR or elevation restriction: only the independent restriction affects X (Task 2).
4. Saved legacy planning intervals carrying `x_aft_cone`: recomputation and current briefings do not revive the conflict (Tasks 2 and 4).
5. PoP window with X as sole alternative: no planned call outage or special fallback label (Task 3).

---

### Task 1: Shared planner and optimizer

**Files:**
- Modify: `backend/starlink-location/app/mission/planning/evaluate.py`
- Modify: `backend/starlink-location/app/mission/planning/optimizer.py` only if the revised evaluation does not already make its cost correct
- Test: `backend/starlink-location/tests/planning/test_policy.py`
- Test: `backend/starlink-location/tests/planning/test_optimizer.py`

**Interfaces:** `evaluate_context(inputs: PlanningInputs, draft: PlanningDraft, context: EvaluationContext) -> PlanningEvaluation` must produce no `x_aft_cone`, `prefer_starshield:x_aft_cone`, or `X-Ku Conflict`. Its `policy_x_state` equals `physical_x_state` for newly evaluated intervals. Keep existing models and accepted `planning_policy` value.

- [ ] Add tests for the two Review Focus aft-cone cases, including outage seconds, backup gaps, interval states/reasons, and an optimizer result that no longer swaps solely to avoid the cone.
- [ ] Run focused tests with `timeout --kill-after=10s 10m uv run --with-requirements requirements.txt pytest -q tests/planning/test_policy.py tests/planning/test_optimizer.py` from `backend/starlink-location`; confirm the new assertions fail.
- [ ] Remove the aft-cone check and Starshield-conditioned shutdown in `evaluate.py`; retain elevation, AR, overlay, and swap-buffer calculations. Remove stale conflict metadata generation while preserving response shape needed by stored plans.
- [ ] Run the same focused command; confirm it passes and inspect failures in other policy tests before committing.
- [ ] Commit the planner change and its tests.

### Task 2: Legacy timeline, POIs, and live X link

**Files:**
- Modify: `backend/starlink-location/app/mission/timeline_builder/events.py`
- Modify: `backend/starlink-location/app/mission/timeline_builder/pois.py`
- Modify: `backend/starlink-location/app/services/active_x_link.py`
- Modify: `backend/starlink-location/app/satellites/rules.py` only to retire normal-cone use while retaining accepted config fields
- Modify: `frontend/mission-planner/src/pages/OverviewPage.tsx`, `OverviewMapStatus.tsx`, `OverviewMapDiagnostics.tsx` as needed for the revised live warning meaning
- Test: existing `tests/unit/test_active_x_link.py`, timeline/POI tests, and Overview page/map tests

**Interfaces:** Legacy `apply_x_azimuth_events(...)` emits elevation and AR constraints without aft-cone events; `build_active_x_link(...)` preserves the current payload shape but does not turn aft azimuth into `state='warning'` or suppress an otherwise usable link.

- [ ] Add tests for aft cone alone and aft cone overlapping elevation/AR; assert POI boundaries/reasons contain only live constraints. Add live-link tests with Starshield both usable and disabled. Add Overview assertions for a normal simultaneous X/Starshield link.
- [ ] Run those focused backend and frontend tests with a 10-minute `timeout --kill-after=10s`; confirm the new assertions fail.
- [ ] Remove legacy interference event/POI generation and live aft-cone warning calculation. Update remaining POI clear text and Overview wording so it does not claim a forbidden aft azimuth rule. Preserve link geometry, AR, elevation, and active transport state handling.
- [ ] Run the same focused tests; confirm they pass.
- [ ] Commit the timeline/live display change and tests.

### Task 3: Call continuity and operator advisories

**Files:**
- Modify: `backend/starlink-location/app/mission/pop_continuity.py`
- Modify: `backend/starlink-location/app/services/pop/continuity.py`
- Modify: `backend/starlink-location/app/operator/restriction_windows.py`
- Modify: `backend/starlink-location/app/operator/event_projection.py`
- Modify: `frontend/mission-planner/src/components/timeline/PopForecastPanel.tsx` and related projection only if they still display retired classification from current results
- Test: `backend/starlink-location/tests/unit/test_pop_continuity.py`, `test_mission_pop_continuity.py`, `tests/operator/test_event_projection.py`, `frontend/mission-planner/src/components/timeline/PopForecastPanel.test.tsx`

**Interfaces:** Current capability spans carry X availability independent of Starshield. `project_call_continuity(...)` classifies a transition with X available as `advisory`, not `x_fallback`, and records zero transition outage seconds. Existing `x_fallback` payloads remain parseable.

- [ ] Add the Review Focus PoP-window test and a saved legacy interval test; assert no newly emitted `x_concurrency_only` restriction or operator title. Preserve outage when elevation/AR independently removes X and Ka is unavailable.
- [ ] Run focused tests with bounded commands; confirm the new assertions fail.
- [ ] Change capability extraction and classification to use X physical usability. Stop producing concurrency-only operator events. Keep compatibility parsing of old fields without promoting them to current advisories.
- [ ] Run focused tests; confirm they pass.
- [ ] Commit continuity/operator changes and tests.

### Task 4: Customer briefings, docs, and acceptance

**Files:**
- Modify: `backend/starlink-location/app/mission/exporter/customer_projection.py`, `customer_view.py`, `customer_document.py`, `transport_utils.py`, `__main__.py` where conflict-only presentation remains
- Modify: `frontend/mission-planner/src/mission-export/briefing/*` and timeline/planning review wording where conflict-only presentation remains
- Modify: `docs/features/mission-planning.md`, `docs/missions/planning/systems.md`, and other current guidance found by a final targeted search
- Test: focused `backend/starlink-location/tests/unit/test_customer_*.py` and frontend briefing/planning tests

**Interfaces:** Current customer briefings do not report X/Starshield conflict or color an aft-cone-only X interval as down/warning. Historical snapshots remain loadable. Prepared export identity must change when new rules replace old rendered guidance; use the existing identity/version mechanism rather than clearing shared caches.

- [ ] Add tests for fresh and legacy-captured aft-cone-only intervals: X Up, no conflict row/legend, and regenerated export content. Keep separate tests for true X outage and AR/elevation loss.
- [ ] Run focused customer/briefing tests with bounded commands; confirm new assertions fail.
- [ ] Remove conflict-only presentation, update cache identity if required, and revise current docs and planning review labels. Keep historical records readable and unrelated prediction wording intact.
- [ ] Run focused tests; confirm they pass. Run applicable bounded backend/frontend suites and lint. Then run the repository's isolated production-path browser acceptance at exact branch SHA, capture evidence, and verify task-owned processes, listeners, Compose resources, and disposable volumes are gone.
- [ ] Commit the final changes; push `fix/remove-x-starlink-interference` and open a PR against `dev`. Keep its worktree while the PR is open.
