# Nordic Office Retrofit Twin

**Which windows should we shade first?** This prototype compares exterior shade options for a public Nordic office design. Change the panel area budget in a browser, see which windows are selected, and export quantities for an estimator to price. The study is not an energy savings forecast, engineering approval, or a record of an occupied building.

| Panel limit | Windows selected | Actual panel area | Summer direct sun blocked at openings |
| --- | ---: | ---: | ---: |
| 269 sq ft | 27 | 268 sq ft | 16,695 kBtu |
| 861 sq ft | 88 | 860 sq ft | 53,868 kBtu |

US display values are rounded; the original worked cases are exactly 25 and 80 m² in the solver. Both examples use a 20% maximum modeled winter direct-sun reduction in the 2023 selection data. Summer results in the table are scored separately on 2024 weather. Area is a design constraint, not a price; blocked incident solar energy is not avoided heating, cooling, or electricity.

The 78.3 MB concrete Revit file was published to Forma. A verified lookup of one window returned a 738-byte GraphQL **response body**. The separate viewer geometry was prepared once from public IFC. The payload comparison is not a bill, a network benchmark, or a claim that the viewer never downloads geometry.

## Run it

1. Get the source IFC from the publisher and install the locked dependencies.
2. Verify the input and generate the OpenUSD, weather, and viewer files locally.
3. Start the loopback app, change the panel limit, and download the CSV or OpenUSD proposal.

[Exact setup commands](docs/runbook.md) · [Design and decisions](docs/design.md) · [Data provenance and rights](docs/data.md) · [Security and release controls](SECURITY.md)

The app is a Windows-tested single-user workstation prototype. The browser study does not require Autodesk sign-in or Omniverse. Optional Autodesk credentials stay with the read-only local bridge; optional Omniverse Kit opens the native stage on a workstation GPU. Don't expose either loopback service on a network.

## Repository map

- [sources/](sources/) verifies input and fetches public weather and globe data.
- [geometry/](geometry/) converts IFC to OpenUSD and retains source IDs.
- [facade/](facade/) calculates window exposure, generates candidates, and selects a feasible schedule.
- [web/](web/) serves the browser study, daily summer/winter comparison, hourly weather replay, exports, map context, and walkthrough recorder.
- [bridge/](bridge/) fetches selected published Autodesk records; it does not write into Forma.
- [kit/](kit/) contains original Omniverse Kit extensions for local evaluation.
- [tests/](tests/) contains offline checks; the runbook also describes full local smoke tests.

This is a personal experiment on public input data, not a client project or employer endorsement.
