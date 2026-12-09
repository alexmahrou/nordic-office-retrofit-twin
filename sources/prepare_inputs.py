"""Verify public IFC inputs and fetch public weather and globe data; never uploads."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
IFC = {
    "Concrete": "bc3bd3366a3c413ce74840300a590f59102b740118ef37898e906253b6b7c08d",
    "Timber": "df2abffbce24e40af83c7fecaccd6ccf0e8c18aa0e9ab1c4f635b25d1fcb02f5",
}
WEATHER = "https://archive-api.open-meteo.com/v1/archive"
LAND = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_land.geojson"


def get_json(url, max_bytes=2_000_000):
    with urlopen(url, timeout=45) as response:
        body = response.read(max_bytes + 1)
    if len(body) > max_bytes:
        raise ValueError("Input exceeded size bound.")
    return json.loads(body)


def safe_write(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def check_ifc(variant):
    filename = f"ARK_NordicLCA_Office_{variant}_BuildingPermit_Revit.ifc"
    path = ROOT / "sources" / filename
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != IFC[variant]:
        raise ValueError(f"{filename}: source SHA-256 does not match the studied IFC.")
    print("Verified publisher IFC:", filename, actual)


def prepare_public_inputs():
    for year in (2023, 2024):
        query = urlencode(dict(latitude=60.47472, longitude=25.09493, start_date=f"{year}-01-02",
                               end_date=f"{year}-12-31", hourly="direct_normal_irradiance",
                               models="era5", timezone="GMT"))
        data = get_json(WEATHER + "?" + query)
        hourly = data["hourly"]
        times, dni = hourly["time"], hourly["direct_normal_irradiance"]
        if (len(times) != len(dni) or times[0] != f"{year}-01-02T00:00"
                or times[-1] != f"{year}-12-31T23:00"):
            raise ValueError(f"{year}: unexpected weather coverage.")
        safe_write(ROOT / "facade" / f"era5-{year}.json", data)
    data = get_json(LAND, 3_000_000)
    if data["type"] != "FeatureCollection" or len(data["features"]) < 100:
        raise ValueError("Natural Earth input does not match expected format.")
    safe_write(ROOT / "web" / "world.geojson", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--timber", action="store_true", help="Also verify optional timber IFC.")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    check_ifc("Concrete")
    if args.timber:
        check_ifc("Timber")
    if not args.verify_only:
        prepare_public_inputs()
