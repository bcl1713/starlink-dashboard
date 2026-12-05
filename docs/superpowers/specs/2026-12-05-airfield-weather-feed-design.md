# Airfield weather feed retention

## Intent

An enabled departure or arrival weather switch should show a current nearby
METAR and TAF when the AWC cache contains one. The KNTD–KADW route currently
shows zero METARs and only the KADW TAF because the bounded global station
snapshot discards the other reports before the browser filters endpoints.

## Design

Keep the existing 1 MiB station payload budget and geographic distribution for
global weather. When reducing a station collection, retain the nearest report
within 10 km of each active route endpoint before filling the remaining budget
with geographically distributed reports. Use the same ordinary or simulation
route selection as Overview. A route change triggers a fresh station snapshot
when either endpoint switch is enabled. Missing reports remain unknown weather.

## Approaches

- **Chosen:** Prioritize endpoint reports within the existing bounded snapshot.
  This preserves the current frontend contract and payload budget.
- Increase the payload cap to include more global stations. This raises transfer
  and rendering costs and can fail again as the source grows.
- Add separate per-airfield provider requests. This adds a second acquisition
  path and more provider traffic for data already in the AWC cache.

## Verification

Test bounded selection with KNTD and KADW style stations outside the ordinary
geographic cutoff, route-change refresh behavior, and existing geographic
distribution and weather settings behavior.
