import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent
GEOJSON_PREFIX = "opendata-"
GEOJSON_GLOB = f"{GEOJSON_PREFIX}*.geojson"


def parse_date_sort_key(date_tag: str) -> Tuple[int, Any]:
    try:
        return (1, datetime.strptime(date_tag, "%d%m%Y"))
    except ValueError:
        return (0, date_tag)


def resolve_date_tag(directory: Path, requested_date: Optional[str]) -> str:
    if requested_date:
        return requested_date

    matches = []
    for path in directory.glob(GEOJSON_GLOB):
        stem = path.stem
        if stem.startswith(GEOJSON_PREFIX):
            date_tag = stem[len(GEOJSON_PREFIX) :]
            if date_tag:
                matches.append(date_tag)

    if not matches:
        raise FileNotFoundError(
            f"No {GEOJSON_GLOB} file found in {directory}"
        )

    matches.sort(key=parse_date_sort_key)
    return matches[-1]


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
        description="Convert opendata-<DATE>.geojson into flat opendata-<DATE>.json."
    )
    parser.add_argument(
        "--date",
        help="Date suffix (DDMMYYYY). Defaults to the latest opendata-*.geojson file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag = resolve_date_tag(DIRECTORY, args.date)
    input_file = DIRECTORY / f"{GEOJSON_PREFIX}{date_tag}.geojson"
    output_file = DIRECTORY / f"{GEOJSON_PREFIX}{date_tag}.json"

    with input_file.open(encoding="utf-8") as file:
        geojson_data = json.load(file)

    records, skipped = convert_features(geojson_data)
    output_file.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Converted {input_file.name} -> {output_file.name} ({len(records)} records)")
    if skipped:
        print(f"Skipped {skipped} features without valid Point coordinates.")


if __name__ == "__main__":
    main()
