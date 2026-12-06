# Mission Planning Overview & Workflow

## Overview

The Starlink mission communication planner helps flight crews and mission
planners predict how well aircraft can communicate during flight. It accounts
for satellite coverage, antenna pointing constraints, and air-refueling windows
to show exactly when communication will be **nominal** (all systems working),
**degraded** (one system down), or **critical** (two+ systems down).

**Three Independent Communication Systems:**

- **X-Band:** Military satellite system with elevation and AAR pointing
  restrictions and manual handoff points
- **Ka (CommKa):** Commercial satellite constellation with automated coverage
  transitions
- **Ku (StarShield):** LEO constellation backup system, always available unless
  manually flagged out

The planner runs in your browser. Mission export prepares a snapshot package
with data and customer briefing artifacts; see [exports](outputs.md).

---

## Getting Started

### Access the Planner

1. Open the configured frontend origin (development default
   <http://localhost:5173>).
2. Open **Missions** and create a mission, then add its legs. Alternatively use
   [Create from itinerary](../itinerary-planning.md) for PDF/KML generation.
3. Open the leg editor to review route, transports and timeline preview.

### Requirements

- Valid KML route file (provided by flight planning)
- Route must have at least 2 waypoints
- Basic information: mission name, planned duration

### What You'll Need to Know

- **Route file:** KML format with LineString geometry (standard flight planning
  output)
- **Transports:** Which satellites your aircraft can reach (pre-configured for
  your platform)
- **AAR windows:** If refueling, specify start/end waypoints on your route
- **X transitions:** Manual coordination points where X-Band satellite handoff
  occurs

In simulation and the active X-band link display, the current satellite changes
when the aircraft reaches or passes the transition's projected position along
the route. The 200 km geographic zone provides advance notice and a pending
satellite; leaving that zone is not required to commit the change. If the first
observation is already past a transition, the display catches up to its target.
A committed change does not revert when position jitter crosses back over the
transition. Only fresh, verified position observations can update the handoff;
missing or stale GPS preserves the last committed satellite.

---

## Step-by-Step Workflow

### Deterministic V2 Activation Acceptance Journey

Use this five-step path to verify the deployed V2 mission workflow without
introducing sample data into the running service:

1. From **Missions**, select **Create Mission**. A successful create opens the
   new mission's detail page.
2. On Mission Detail, select **Add Leg** and complete the leg details.
3. On the leg detail page, deliberately select and upload
   [`v2-activation-route.kml`](../acceptance-assets/v2-activation-route.kml).
   This small, sanitized file is a deterministic acceptance/operator sample; it
   is documentation-only and is not deployed in `/data` or selected
   automatically.
4. Return to Mission Detail and select **Activate** for the uploaded leg.
   Activation is a POST-only V2 operation:
   `POST /api/v2/missions/{mission_id}/legs/{leg_id}/activate`.
5. Open **Overview** and confirm the active leg is represented there.

The supplied asset includes fixed endpoint timing metadata because activation
computes a timeline. Use Point placemark descriptions in the supported form:
`Time Over Waypoint: YYYY-MM-DD HH:MM:SSZ`. KML can be parseable without that
metadata, but a route without valid timeline timing is not activation-ready.

The retired v1 mission endpoints are not a fallback for this flow and
return 404. Use the V2 UI and V2 API only.

### Step 1: Upload Your Route

1. Click **Upload Route**
2. Select your KML file (cross-country, international, etc.)
3. System validates:
   - File has valid XML structure
   - Contains at least one LineString (continuous path)
   - Coordinates are valid lat/lon pairs
4. Click **Confirm** - your route appears on a mini-map

**Example route files:**

- `cross-country.kml` - 100+ waypoints, ~3,944 km
- `simple-circular.kml` - Short test route, ~50 km

---

### Step 2: Configure Communication Systems

The system auto-configures three transports. You specify:

#### X-Band Configuration

- **Initial Satellite:** X-1 or X-2 (which satellite starts active)
- **Transitions:** Manual handoff points
  - Click **Add Transition**
  - Enter **Latitude/Longitude** (exact handoff location)
  - Select **Target Satellite** (X-1 or X-2)
  - System automatically adds ±15 minute degradation buffers

#### Ka Configuration

- **Initial Coverage:** Automatically shows AOR/POR/IOR regions
- **Outages:** Optional - add time windows when Ka is unavailable
- **Coverage Gaps:** System detects automatically (no action needed)

#### Ku Configuration

- **Status:** Always nominal unless flagged
- **Outages:** Optional manual blocks only

---

### Step 3: Define AAR Windows (if applicable)

Air-to-Air Refueling blocks X-Band if the satellite is within plus or minus 45
degrees of the AAR heading.

1. Click **Add AAR Window**
2. Select **Start Waypoint** and **End Waypoint** on your route
3. System marks waypoint range as X-Band DEGRADED as applicable
4. Ka and Ku remain nominal throughout

---

### Step 4: Review Timeline & Export

If a Manual AR track is selected to estimate a route replacement, review the
[Manual AR Derived-Route Estimates](./manual-ar-derived-route-estimates.md)
before relying on the preview or exported timing. The source KML remains the
planned reference; a feasible replacement is an explicitly labelled estimate.

The system computes a **timeline** showing communication status across your
entire route:

- **Green (Nominal):** All 3 systems active
- **Yellow (Degraded):** 1 system down (X-Band transition, Ka gap, AAR window)
- **Red (Critical):** 2+ systems down simultaneously (rare, but alerts you to
  risk)

#### Real-Time Timeline Preview

The preview refreshes automatically after you change satellite transitions,
outages, or AAR windows. There is no save-first detour; the planner waits for a
short pause in typing, recalculates, and updates both the route overlay and the
timeline table. The Unsaved badge appears whenever the preview is ahead of the
saved leg.

The preview shows three things at once:

- The segment table, with status, timing, transport state, and reason codes
- The color-coded route overlay, where green means nominal, yellow means
  degraded, and red means critical
- A clear saved-versus-preview distinction so you can experiment without
  accidentally overwriting the official leg

Use the preview to answer three questions before you save:

1. Did the change shift any segments from green to yellow or red?
2. Do the reasons column and transport states explain the impact clearly?
3. Is the route still acceptable enough to persist, or should you keep
   experimenting?

For very long routes, the table renders only what is visible so the UI remains
responsive.

#### Example iterative workflow

- Start with an initial X-Band transition and one AAR window.
- Move the transition a little farther from the current waypoint.
- Check whether the yellow segment shrinks or whether the change simply moves
  the risk elsewhere.
- Adjust the AAR window only if the preview shows an avoidable overlap.
- Save once the preview matches the operational intent.

#### Best practices

- Treat the preview as the working draft and the saved leg as the official
  record.
- Make one change at a time if you need to understand why a segment changed
  color.
- Keep the Unsaved badge visible in your head, if not on the screen; it is the
  system trying to prevent future embarrassment.
- Review the route overlay and the table together, because the map shows where a
  problem lives and the table explains why it lives there.
- If the preview looks wrong, change the configuration again rather than saving
  and hoping the universe will improve on its own. It rarely does.

#### Preview screenshots

![Timeline preview table showing Unsaved state and segment breakdown](../../assets/timeline-preview-table.png)

![Color-coded route preview with green, yellow, and red segments](../../assets/timeline-preview-map.png)

#### Export Options

**CSV Format** (Data Integration)

- Flat structure: one row per timeline segment
- Columns: Start Time, End Time, Status, Duration, X-Band State, Ka State, Ku
  State
- Use for: Software integrations, spreadsheet analysis
- Example:
  `2025-03-15T12:00:00Z,2025-03-15T12:15:00Z,DEGRADED,900,DEGRADED,NOMINAL,NOMINAL`

**Excel Format** (Team Briefing)

- Multi-sheet workbook with color coding
- Sheet 1: Timeline summary (color-coded green/yellow/red)
- Sheet 2: Detailed segment breakdown
- Sheet 3: Statistics (total nominal time, risk windows, system status)
- Use for: Mission planning meetings, crew briefings

**PDF Format** (Stakeholder Brief)

- Professional layout with:
  - Route map with color-coded segments
  - Timeline chart (x-axis = time, y-axis = systems)
  - Summary statistics and risk assessment
  - System behavior table
- Use for: Customer delivery, regulatory filing, senior review
