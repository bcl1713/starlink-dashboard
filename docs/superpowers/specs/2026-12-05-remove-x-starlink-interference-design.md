# Remove X-band/Starlink interference planning

## Intent

X-band and Starlink may operate simultaneously. The normal 135°–225° aft
azimuth cone was a Starlink-preference restriction, not an antenna dead zone.
Planning, live displays, advisories, and customer outputs must stop presenting
that cone as an X-band limitation. A plan should use X whenever its independent
capability is usable, including during a Starshield PoP transition.

## Goals

- Remove the aft-cone restriction from new and recomputed legacy timelines,
  optimizer costs, X outage and backup-gap totals, active-link state, POIs,
  operator events, call continuity, and customer briefings.
- Preserve independent X restrictions: minimum elevation, AR forward-sector
  rules and manual AR tracks, X satellite transition buffers, explicit outages,
  and transport disablement.
- Preserve Starshield's default availability and transition advisories. A full
  transition window is a planned call outage only where no usable Ka or X
  alternative exists.
- Keep stored missions and older snapshots readable. Recomputed plans use the
  new rule; historical captured evidence retains its identity but must not be
  presented as current interference guidance.
- Update current documentation and focused tests that encode interference.

## Constraints and non-goals

- Do not add acknowledgement gates, confidence disclaimers, or planning controls
  to Overview. It remains a brief customer-facing map.
- Do not conflate the retired aft cone with AR or elevation geometry, or infer
  an outage from unknown PoP or handover timing.
- Do not perform a breaking migration of persisted mission fields or public
  payloads solely to remove the old policy name. Old values may remain accepted
  for compatibility; newly calculated results must have no interference effect.
- Do not alter unrelated transport availability or Starshield link preferences.

## Approaches

1. **Selected: compatibility-preserving removal.** Stop producing or applying
   aft-cone restrictions, retire their UI and export wording, and tolerate old
   fields and captures. This changes behavior without requiring stored mission
   migration. Compatibility adapters should distinguish historical evidence
   from live/current decisions.
2. **Rejected: remove every old field immediately.** Rename/delete policy and
   cone fields throughout storage and APIs. This makes the schema smaller but
   risks breaking saved missions and downstream consumers.

## Design

1. In the shared planner, exclude `x_aft_cone` from raw constraints and remove
   the `prefer_starshield:x_aft_cone` shutdown. Optimize against independent X
   loss only. Maintain existing response shape as needed; `physical_x_state`
   and `policy_x_state` become equal for new calculations.
2. In legacy timeline generation, stop generating the aft-cone event or warning
   boundary. Keep elevation, AR, manual AR, and transition events. Update the
   X warning POI clear text so it names only restrictions still modeled.
3. In the live X link, derive warning from real X capability/constraints, not
   aft azimuth. Keep link geometry and selection visible when X and Starshield
   run together. Update Overview's brief link/advisory presentation and operator
   events accordingly.
4. In PoP continuity, treat independently usable X as an ordinary alternative.
   Retire newly generated concurrency-only fallback classification and
   restriction events. Keep parsing old payload variants where needed, but do
   not elevate their retired conflict evidence into a current warning.
5. Remove X/Starshield conflict rows and conflict styling from current briefing
   generation. Retain genuine X outage, AR, elevation, and handoff reporting.
   Rebuild prepared exports when inputs or rules change so stale rendered
   interference guidance is not reused.
6. Revise current operator and mission planning documentation. Historical
   design records remain historical.

## Verification

Focused backend tests cover aft-cone-only routes, X plus Starshield
simultaneous availability, a PoP transition protected by X, and independent
elevation/AR/handoff failures. Frontend tests cover the Overview link, map
advisories, planning review, and customer briefing. Run bounded test and lint
commands, then the repository's isolated production-path browser acceptance
before requesting review. Stop and verify task-owned processes and containers
after checks.
