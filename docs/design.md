# Director's cut: start with a decision, not a file

The decision is simple: **given a finite area of shade panels and a winter sunlight limit, which openings should be included in an estimate?** A designer explores alternatives, an estimator gets quantities with source IDs, and a reviewer can identify what was studied. The information they need should remain useful outside the authoring tool.

## What each part owns

| Part | Responsibility | What passes across the boundary |
| --- | --- | --- |
| Revit + Autodesk Forma | Author and publish the project record | An authorized AEC Data Model GraphQL lookup returns selected element fields at a pinned version |
| IFC → OpenUSD | Local geometry snapshot and identity map | Metre-scale mesh paths, source IFC GUIDs, native Revit tags and explicit transforms |
| Python + ERA5 | Estimate direct-sun exposure and select a feasible panel scope | Panel coordinates, window-level results, and quantities |
| Three.js | Deliver visual exploration in the browser | A local glTF snapshot once, then new proposals as JSON; no Kit streaming |
| NVIDIA Omniverse Kit | Inspect the source and proposal together in native OpenUSD | A separate proposal layer, linked to source window prims; no source edits |
| Overture + Natural Earth | Show a real district and locational context | A separate map, not a surveyed BIM placement or a solar obstruction input |

This is a lightweight linked twin prototype. Autodesk contributes typed element data and version context, not a claim to solve the entire ontology. IFC IDs and window tags provide cross-tool identity for the studied snapshot. USD describes the scene; it does not turn a graphical layer into an approved construction record.

## Three deliberate choices

1. **Separate lookup from rendering.** Look up a property without downloading the model. Load a known 3D snapshot for interactive exploration. Do not confuse these two data paths.
2. **Separate proposals from the baseline.** New panels live in a USD layer and CSV, not in the approved Revit model. A panel carries the source window's GUID, native tag and USD relationship. A browser overlay uses the same scenario calculation.
3. **Separate estimates from claims.** Windows contain modeled aperture envelopes. For each, we compare 24 shade options and no change. We select a feasible schedule using 2023 weather, then independently score that schedule on weather from 2024. Noon geometry and reanalysis are not building telemetry or field validation.

## Where would this live in production?

The natural fit is between design option review and estimating: publish through the team's existing common data environment; open a permissioned browser portal with the approved revision selected; hand its CSV into estimating. An approved and installed scope belongs in the owner's asset or handover workflow, not in the experimental overlay. No customer portal, automated write-back, installed asset tracking or public hosted deployment is implemented here.

A production distribution should retain the project's own identity and permission rules, provide signed and scoped access to revision-specific derivatives, and expose clear stale-result and failure states. Record source revision, input checksums, solver build, weather window, approvals and coordinate transformation alongside the result. Reconcile CRS, units, true north, height datum and project-specific survey tolerances before registering any project to a map. ISO 19650 is about how the team governs information; software does not confer compliance on an unmanaged process.

The prototype pins a version but does **not** refresh local geometry on republish. A production design could use Autodesk's [Diff API](https://aps.autodesk.com/en/docs/aecdatamodel/v1/tutorials/diff_api/diff_api_tutorial/) to identify candidate changes, then [query element geometry](https://aps.autodesk.com/en/docs/aecdatamodel/v1/reference/queries/geometrydatabyelements) where available. The app would still need to patch its local derivative, handle additions, deletions and changed host apertures, and rerun the budget-constrained selection. Verify movement without a parameter change and catch dependent elements before relying on incremental updates. When scope is uncertain, mark the result stale and regenerate instead of displaying false precision.

The goal is to keep the record where it is governed and move just enough data for the next decision.
