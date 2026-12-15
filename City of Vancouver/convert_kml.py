import argparse
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent
KML_PREFIX = "opendata-"
KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}


def parse_date_sort_key(date_tag: str) -> Tuple[int, Any]:
    try:
        return (1, datetime.strptime(date_tag, "%d%m%Y"))
    except ValueError:
        return (0, date_tag)


def find_kml_files(directory: Path) -> List[Path]:
    return [
        path
        for path in directory.iterdir()
        if path.is_file()
        and path.name.startswith(KML_PREFIX)
        and path.suffix.lower() == ".kml"
    ]


def resolve_kml_file(directory: Path, requested_date: Optional[str]) -> Tuple[str, Path]:
    if requested_date:
        for ext in (".KML", ".kml"):
            candidate = directory / f"{KML_PREFIX}{requested_date}{ext}"
            if candidate.is_file():
                return requested_date, candidate
        raise FileNotFoundError(
            f"No {KML_PREFIX}{requested_date}.kml/.KML file found in {directory}"
        )

    candidates = []
    for path in find_kml_files(directory):
        date_tag = path.stem[len(KML_PREFIX) :]
        if date_tag:
            candidates.append((parse_date_sort_key(date_tag), date_tag, path))

    if not candidates:
        raise FileNotFoundError(f"No {KML_PREFIX}*.kml/*.KML file found in {directory}")

    candidates.sort(key=lambda item: item[0])
    _, date_tag, path = candidates[-1]
    return date_tag, path


def clean_kml_name(raw: Optional[str]) -> str:
    collapsed = re.sub(r"\s+", " ", raw or "").strip()
    return re.sub(
        r"^(?:Bottle Filling Station location|Fountain location)\s*:?\s*(?:\d+\s*:\s*)?",
        "",
        collapsed,
        flags=re.IGNORECASE,
    ).strip()


def extract_image_url(description_html: Optional[str]) -> Optional[str]:
    if not description_html:
        return None
    match = re.search(r"background-image\s*:\s*url\('([^']+)'", description_html)
    if match:
        url = match.group(1).strip()
        return url if url else None
    return None


def convert_kml(kml_path: Path) -> Tuple[List[Dict[str, Any]], int]:
    tree = ET.parse(kml_path)
    placemarks = tree.findall(".//kml:Placemark", KML_NS)

    records: List[Dict[str, Any]] = []
    skipped = 0
    for pm in placemarks:
        coords_text = (
            pm.findtext(".//kml:Point/kml:coordinates", "", KML_NS) or ""
        ).strip()
        parts = [part.strip() for part in coords_text.split(",") if part.strip()]
        if len(parts) < 2:
            skipped += 1
            continue
        try:
            lng = float(parts[0])
            lat = float(parts[1])
        except ValueError:
            skipped += 1
            continue

        raw_name = pm.findtext("kml:name", "", KML_NS)
        maintainer = (pm.findtext("kml:address", "", KML_NS) or "").strip()
        desc_html = pm.findtext("kml:description", "", KML_NS) or ""

        records.append(
            {
                "placemark_id": (pm.get("id") or "").strip(),
                "name": clean_kml_name(raw_name),
                "raw_name": raw_name,
                "maintainer": maintainer,
                "image": extract_image_url(desc_html),
                "lat": lat,
                "lng": lng,
            }
        )

    return records, skipped


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert City of Vancouver opendata-<DATE>.KML into opendata-<DATE>.json."
    )
    parser.add_argument(
        "--date",
        help="Date suffix (DDMMYYYY). Defaults to the latest opendata-*.KML file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag, input_file = resolve_kml_file(DIRECTORY, args.date)
    output_file = DIRECTORY / f"{KML_PREFIX}{date_tag}.json"

    records, skipped = convert_kml(input_file)
    output_file.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Converted {input_file.name} -> {output_file.name} ({len(records)} records)")
    if skipped:
        print(f"Skipped {skipped} placemarks without valid Point coordinates.")


if __name__ == "__main__":
    main()
