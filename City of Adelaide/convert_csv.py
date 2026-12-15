import argparse
import csv
import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent
CSV_PREFIX = "opendata-"
CSV_GLOB = f"{CSV_PREFIX}*.csv"
WEB_MERCATOR_RADIUS = 6_378_137.0
POINT_RE = re.compile(
    r"^POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)$",
    re.IGNORECASE,
)


def parse_date_sort_key(date_tag: str) -> Tuple[int, Any]:
    try:
        return (1, datetime.strptime(date_tag, "%d%m%Y"))
    except ValueError:
        return (0, date_tag)


def resolve_date_tag(directory: Path, requested_date: Optional[str]) -> str:
    if requested_date:
        return requested_date

    matches = []
    for path in directory.glob(CSV_GLOB):
        stem = path.stem
        if stem.startswith(CSV_PREFIX):
            date_tag = stem[len(CSV_PREFIX) :]
            if date_tag:
                matches.append(date_tag)

    if not matches:
        raise FileNotFoundError(f"No {CSV_GLOB} file found in {directory}")

    matches.sort(key=parse_date_sort_key)
    return matches[-1]


def web_mercator_to_wgs84(x: float, y: float) -> Tuple[float, float]:
    lng = math.degrees(x / WEB_MERCATOR_RADIUS)
    lat = math.degrees(
        2.0 * math.atan(math.exp(y / WEB_MERCATOR_RADIUS)) - math.pi / 2.0
    )
    return lat, lng


def convert_csv_rows(csv_path: Path) -> Tuple[List[Dict[str, Any]], int]:
    records: List[Dict[str, Any]] = []
    skipped = 0

    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            if not any((value or "").strip() for value in row.values()):
                skipped += 1
                continue

            geom = (row.get("Geometry") or "").strip()
            match = POINT_RE.match(geom)
            if not match:
                skipped += 1
                continue

            x = float(match.group(1))
            y = float(match.group(2))
            lat, lng = web_mercator_to_wgs84(x, y)

            cleaned = {
                key: (value.strip() if isinstance(value, str) else value)
                for key, value in row.items()
            }
            cleaned["lat"] = lat
            cleaned["lng"] = lng
            records.append(cleaned)

    return records, skipped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert City of Adelaide opendata-<DATE>.csv into opendata-<DATE>.json."
    )
    parser.add_argument(
        "--date",
        help="Date suffix (DDMMYYYY). Defaults to the latest opendata-*.csv file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag = resolve_date_tag(DIRECTORY, args.date)
    input_file = DIRECTORY / f"{CSV_PREFIX}{date_tag}.csv"
    output_file = DIRECTORY / f"{CSV_PREFIX}{date_tag}.json"

    records, skipped = convert_csv_rows(input_file)
    output_file.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Converted {input_file.name} -> {output_file.name} ({len(records)} records)")
    if skipped:
        print(f"Skipped {skipped} empty or invalid rows.")


if __name__ == "__main__":
    main()
