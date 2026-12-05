# Airfield Weather Feed Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans
> to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for
> tracking.

**Goal:** Retain available METAR and TAF reports at active route endpoints
within the existing station payload budget.

**Architecture:** A pure bounded-selection function prioritizes nearby endpoint
stations, then fills the remaining byte budget using the existing geographic
spread. The weather service receives the selected route endpoints and refreshes
station products when they change.

**Tech Stack:** Python, pytest, FastAPI.

**Spec:** `docs/superpowers/specs/2026-12-05-airfield-weather-feed-design.md`

## Global Constraints

- Preserve the 1 MiB immutable product limit and honest partial coverage counts.
- Use Overview's ordinary or simulation route selection and 10 km endpoint
  radius.
- Do not treat missing reports as clear weather.

## Review Focus

- Both endpoints survive trimming when their reports are present.
- Missing or distant endpoint reports do not select unrelated stations.
- Global reports retain geographic spread and the same byte cap.
- A route change refreshes METAR and TAF when endpoint weather is enabled.
- No active route and disabled endpoint controls retain existing behavior.

## Task 1: Preserve endpoint reports in bounded station snapshots

- [x] Add a failing test for endpoint stations beyond the ordinary cutoff.
- [x] Add a pure station-selection helper and use it from the weather runtime.
- [x] Run focused weather runtime tests.

## Task 2: Feed active route endpoints into the runtime

- [x] Add a failing test that route changes refresh retained station reports.
- [x] Pass the selected route's named endpoints, or route line endpoints, from
      startup into the weather service.
- [x] Run the 352-test aviation weather and route advisory group plus lint.
- [x] Commit the initial fix. The repository-wide 4,874-test run exceeded its
      10-minute limit in unrelated integration tests; rely on exact-head CI for
      its full result.

## Task 3: Review and integrate

- [x] Review the branch diff and verification evidence. A reviewer found an
      out-of-order route lookup race; a failing concurrency test and ordering
      guard addressed it.
- [ ] Push the feature branch, open a PR against dev, satisfy required checks,
      and merge.
- [ ] Remove the merged worktree, local and remote feature branches, and
      task-owned temporary resources.
