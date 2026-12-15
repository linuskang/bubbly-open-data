import argparse
import json
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent
GEOJSON_URL = (
    "https://geopublic.scc.qld.gov.au/arcgis/rest/services/Structure/"
    "Structure_SCRC/MapServer/1/query"
    "?where=FeatureTypeCode%3D%27WO02%27&outFields=*&outSR=4326&f=geojson"
)


def fetch_geojson(url: str) -> Dict[str, Any]:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def convert_features(geojson_data: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    features = geojson_data.get("features")
    if not isinstance(features, list):
        raise ValueError("GeoJSON must contain a 'features' array")

    records: List[Dict[str, Any]] = []
    skipped = 0
    for feature in features:
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates")
        if not isinstance(coords, list) or len(coords) < 2:
            skipped += 1
            continue
        lon, lat = coords[0], coords[1]
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            skipped += 1
            continue

        props = dict(feature.get("properties") or {})
        props["lat"] = float(lat)
        props["lng"] = float(lon)
        records.append(props)

    return records, skipped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch Sunshine Coast Council WO02 (Drinking Fountain) GeoJSON "
            "and convert to flat opendata-<DATE>.json."
        )
    )
    parser.add_argument(
        "--date",
        default=datetime.now().strftime("%d%m%Y"),
        help="Date suffix (DDMMYYYY). Defaults to today.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Read existing local opendata-<DATE>.geojson instead of fetching.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag = args.date
    geojson_file = DIRECTORY / f"opendata-{date_tag}.geojson"
    json_file = DIRECTORY / f"opendata-{date_tag}.json"

    if args.local:
        geojson_data = json.loads(geojson_file.read_text(encoding="utf-8"))
    else:
        geojson_data = fetch_geojson(GEOJSON_URL)
        geojson_file.write_text(
            json.dumps(geojson_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    records, skipped = convert_features(geojson_data)
    json_file.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {len(records)} records -> {json_file.name}")
    if skipped:
        print(f"Skipped {skipped} features without valid Point coordinates.")


if __name__ == "__main__":
    main()
