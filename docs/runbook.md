# Reproduce the study

## 1. Prerequisites

Use Windows x64, CPython 3.12 (tested on 3.12.13), Node.js 22 (tested on 22.23.2), and a browser with WebGL 2. The browser path requires no GPU server, Autodesk account, or Omniverse. Allow several minutes to convert and precompute, plus a few hundred MB for dependencies and assets.

Download the architectural archive from the [BIM4LCA publisher](https://www.nordicsustainableconstruction.com/knowledge/2024/august/bim4lca-files). Inspect the archive and extract only the relevant permit-design IFC into sources/:
- Concrete (required): ARK_NordicLCA_Office_Concrete_BuildingPermit_Revit.ifc
- Timber (optional): ARK_NordicLCA_Office_Timber_BuildingPermit_Revit.ifc

## 2. Build the browser study

Run from PowerShell at the repository root. Stop on any nonzero exit code.

~~~powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --require-hashes --only-binary=:all: -r requirements-windows-py312.txt
& $py -m pip check
npm --prefix web ci --ignore-scripts
& $py sources/prepare_inputs.py
$ifc = "sources/ARK_NordicLCA_Office_Concrete_BuildingPermit_Revit.ifc"
& $py geometry/convert_ifc.py $ifc geometry/Nordic-Concrete.usdc --variant concrete
& $py geometry/frame_stage.py geometry/Nordic-Concrete.usdc
& $py facade/extract.py
& $py facade/orient_exterior.py
& $py facade/precompute_building.py
& $py web/export_model.py
& $py web/serve.py
~~~

Open [the local studio](http://127.0.0.1:8107/), compare 269 and 861 sq ft, click a window, then download a CSV or USD overlay. Use /?reel=1 for the optional client-side capture, which downloads via the browser and does not write to the server. Rebuild in a fresh checkout if changing geometry sources or compiler versions. The converter treats an existing geometry manifest as a no-op; do not mix independent snapshots.

### Optional: mapped district

Follow the [official Overture data download guidance](https://docs.overturemaps.org/getting-data/duckdb/) and use release 2026-11-18.0. Export feature collections into web/: preserve top-level feature IDs, geometry and source properties (height, num_floors, class, subtype, names, sources, is_underground where available).

| Theme/type | Bounds (west, south, east, north) | Output |
| --- | --- | --- |
| buildings/building | 25.076, 60.463, 25.114, 60.487 | area-overture.geojson |
| transportation/segment | 25.073, 60.454, 25.118, 60.488 | area-roads.geojson |
| base/water | 25.063, 60.44, 25.119, 60.488 | area-water.geojson |
| base/land_cover | 25.073, 60.454, 25.118, 60.488 | area-green.geojson |

A download command targeting the latest release is suitable only if that release matches. Overture retains public snapshots for a limited period; exact replay later needs license-aware retention. Then run `web/make_district.py` and optionally `web/export_district_usd.py` with the locked Python, and open /?tour=1. The city is not a survey registration or an input to the solver.

### Optional: verify published Autodesk metadata

Create a native APS app with redirect URI `http://localhost:8765/oauth/callback` and the appropriate read permissions. Publish the matching concrete architectural RVT to your authorized Forma hub and wait for indexing. The project must expose one uniquely matching publisher RVT filename. Confirm the local IFC and published file come from the same issue; version number alone does not establish that. Check Autodesk licensing and API usage terms for your account.

~~~powershell
$env:NORDIC_APS_CLIENT_ID = "<your native app client ID>"
$env:NORDIC_APS_PROJECT_ID = "<your Forma project ID as returned by the API>"
$env:NORDIC_APS_MODEL_REVISION = "<matching published version number>"
$env:NORDIC_APS_REGION = "US"
& $py bridge/build_evidence.py
& $py bridge/serve.py
~~~

Authenticate in the opened browser. Tokens are held in memory. Choose Verify in Autodesk on a source window. The service fails closed on mismatched identity, denied access, or auth expiry. Do not commit raw Autodesk responses.

### Optional: native NVIDIA Omniverse comparison

Supply your own compatible Kit editor app (demo: Kit 110.4.1, RTX 2080). The app needs the viewport and USD dependencies of the checked-in Kit extensions. No Kit runtime or proprietary extension cache is included. Pass absolute paths to the launch script:

~~~powershell
.\kit\Start-FacadeKit.ps1 -KitExe <kit.exe> -BaseApp <editor-app.kit> -ExtensionCache <extscache>
~~~

Use -SelfTest to additionally exercise the façade extension. For the optional timber inspector, verify both source IFCs with `sources/prepare_inputs.py --timber --verify-only`, convert and frame `geometry/Nordic-Timber.usdc` with `--variant timber`, then use `kit/Start-NordicKit.ps1` with the same path arguments.

## 3. Verify

~~~powershell
& $py -m unittest discover -s tests -v
& $py web/verify.py
& $py web/verify_replay.py
~~~

Use the solar chart tabs for summer or winter. Hover over the comparison or move the date slider to read both modeled values in kBtu. To check the actual seasonal HTTP series and its consistency with the daily replay, run web/verify_timeseries.py with the same Python and port. CSV includes explicitly labeled SI and US columns; OpenUSD and the physics engine remain SI. The first test needs a Git checkout, but no generated or private assets. The others check the running server against the prepared design and weather. Add --require-live only to test a freshly authenticated bridge against the matching Forma revision. The observed 738-byte GraphQL response is not a promised payload size. Both server and tests support an alternate --port.
