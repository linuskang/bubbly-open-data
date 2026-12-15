import argparse
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent
EXISTING_PREFIX = "bubbly-existing-"
EXISTING_GLOB = f"{EXISTING_PREFIX}*.json"
SOURCE_PROVIDER = "Sunshine Coast Council"
DEFAULT_AMENITIES = "{}"
BASELINE_AMENITY_ITEMS = {"dog_bowl", "bottle_refill"}
DEFAULT_APPROVED = True
DEFAULT_REGION = "Sunshine Coast"

EARTH_RADIUS_METERS = 6_371_000
GRID_CELL_DEGREES = 0.0001
SAME_PARK_MATCH_METERS = 20
CLOSE_MATCH_METERS = 3
RELOCATION_MATCH_METERS = 50

EXPECTED_KEYS = [
    "addedBy",
    "amenities",
    "approved",
    "description",
    "id",
    "image",
    "lat",
    "lng",
    "maintainer",
    "name",
    "region",
    "createdAt",
    "updatedAt",
]


def parse_date_sort_key(date_tag: str) -> Tuple[int, Any]:
    try:
        return (1, datetime.strptime(date_tag, "%d%m%Y"))
    except ValueError:
        return (0, date_tag)


def resolve_date_tag(directory: Path, requested_date: Optional[str]) -> str:
    if requested_date:
        return requested_date

    matches = []
    for path in directory.glob(EXISTING_GLOB):
        stem = path.stem
        if stem.startswith(EXISTING_PREFIX):
            date_tag = stem[len(EXISTING_PREFIX) :]
            if date_tag:
                matches.append(date_tag)

    if not matches:
        raise FileNotFoundError(
            f"No {EXISTING_GLOB} file found in {directory}"
        )

    matches.sort(key=parse_date_sort_key)
    return matches[-1]


def load_records(path: Path) -> List[Dict[str, Any]]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    records = json.loads(raw)
    if not isinstance(records, list):
        raise ValueError(f"{path.name} must contain a JSON array")
    return records


def normalize_name(value: Optional[str]) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", (value or "").upper()).strip()


def has_valid_coordinates(lat: Any, lon: Any) -> bool:
    return isinstance(lat, (int, float)) and isinstance(lon, (int, float))


def get_source_coords(source: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    lat = source.get("lat")
    lon = source.get("lng")
    if has_valid_coordinates(lat, lon):
        return float(lat), float(lon)
    return None, None


def get_source_name(source: Dict[str, Any]) -> str:
    return (source.get("site_name") or source.get("Location") or "").strip()


def get_source_description(source: Dict[str, Any]) -> Optional[str]:
    parts = ["Drinking Fountain"]
    secondary = (source.get("AssetSecondaryType") or "").strip()
    if secondary and secondary not in ("Not Applicable", "Unknown"):
        parts.append(secondary)
    location = (source.get("Location") or "").strip()
    site_name = (source.get("site_name") or "").strip()
    if location and location != site_name:
        parts.append(location)
    locality = (source.get("Locality") or "").strip()
    if locality:
        parts.append(locality)
    return "; ".join(parts)


def get_source_amenities(source: Dict[str, Any]) -> str:
    secondary = (source.get("AssetSecondaryType") or "").strip()
    items: List[str] = []
    if secondary == "Dog Bowl":
        items.append("dog_bowl")
    elif secondary == "Bottle Refill Station":
        items.append("bottle_refill")
    return "{" + ",".join(items) + "}"


def distance_meters(
    lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float
) -> float:
    radians = math.pi / 180
    lat1 = lat1_deg * radians
    lat2 = lat2_deg * radians
    delta_lat = (lat2_deg - lat1_deg) * radians
    delta_lon = (lon2_deg - lon1_deg) * radians
    haversine = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.asin(
        math.sqrt(min(1.0, haversine))
    )


def coordinate_cell(latitude: float, longitude: float) -> Tuple[int, int]:
    return (
        math.floor(latitude / GRID_CELL_DEGREES),
        math.floor(longitude / GRID_CELL_DEGREES),
    )


def grid_search_radii(latitude: float) -> Tuple[int, int]:
    max_meters = max(SAME_PARK_MATCH_METERS, CLOSE_MATCH_METERS)
    meters_per_deg_lat = EARTH_RADIUS_METERS * math.pi / 180
    meters_per_deg_lon = max(
        1.0, meters_per_deg_lat * math.cos(math.radians(latitude))
    )
    radius_lat = (
        math.ceil((max_meters / meters_per_deg_lat) / GRID_CELL_DEGREES) + 1
    )
    radius_lon = (
        math.ceil((max_meters / meters_per_deg_lon) / GRID_CELL_DEGREES) + 1
    )
    return radius_lat, radius_lon


def find_matches(
    existing: List[Dict[str, Any]], source_records: List[Dict[str, Any]]
) -> List[Tuple[int, int]]:
    existing_by_cell = defaultdict(list)
    for existing_index, record in enumerate(existing):
        if not has_valid_coordinates(record.get("lat"), record.get("lng")):
            continue
        cell = coordinate_cell(record["lat"], record["lng"])
        existing_by_cell[cell].append(existing_index)

    candidates = []
    for source_index, source in enumerate(source_records):
        src_lat, src_lon = get_source_coords(source)
        if src_lat is None or src_lon is None:
            continue
        cell_lat, cell_lon = coordinate_cell(src_lat, src_lon)
        radius_lat, radius_lon = grid_search_radii(src_lat)
        source_name = normalize_name(get_source_name(source))

        for offset_lat in range(-radius_lat, radius_lat + 1):
            for offset_lon in range(-radius_lon, radius_lon + 1):
                cell = (cell_lat + offset_lat, cell_lon + offset_lon)
                for existing_index in existing_by_cell.get(cell, []):
                    record = existing[existing_index]
                    meters = distance_meters(
                        record["lat"], record["lng"], src_lat, src_lon
                    )
                    same_park = (
                        bool(source_name)
                        and normalize_name(record.get("name")) == source_name
                    )

                    if meters < 0.02:
                        priority = 0
                    elif same_park and meters <= SAME_PARK_MATCH_METERS:
                        priority = 1
                    elif meters <= CLOSE_MATCH_METERS:
                        priority = 2
                    else:
                        continue

                    candidates.append(
                        (priority, meters, source_index, existing_index)
                    )

    candidates.sort()
    matched_source = set()
    matched_existing = set()
    matched_pairs: List[Tuple[int, int]] = []
    for _, _, source_index, existing_index in candidates:
        if (
            source_index not in matched_source
            and existing_index not in matched_existing
        ):
            matched_source.add(source_index)
            matched_existing.add(existing_index)
            matched_pairs.append((source_index, existing_index))

    return matched_pairs


def is_custom_edited(record: Dict[str, Any]) -> bool:
    amenities = (record.get("amenities") or DEFAULT_AMENITIES).strip()
    if amenities not in ("", DEFAULT_AMENITIES):
        inner = amenities.strip("{}")
        items = {item.strip() for item in inner.split(",") if item.strip()}
        if not items.issubset(BASELINE_AMENITY_ITEMS):
            return True
    if record.get("image") is not None:
        return True
    if (
        record.get("createdAt")
        and record.get("updatedAt")
        and record["createdAt"] != record["updatedAt"]
    ):
        return True
    return False


def has_metadata_change(
    existing_record: Dict[str, Any], source_record: Dict[str, Any]
) -> bool:
    existing_name = (existing_record.get("name") or "").strip()
    source_name = get_source_name(source_record)
    raw_desc = existing_record.get("description")
    existing_desc = raw_desc.strip() if isinstance(raw_desc, str) else None
    if existing_desc == "":
        existing_desc = None
    source_desc = get_source_description(source_record)
    existing_am = (existing_record.get("amenities") or DEFAULT_AMENITIES).strip()
    source_am = get_source_amenities(source_record)
    return (
        existing_name != source_name
        or existing_desc != source_desc
        or existing_am != source_am
    )


def find_relocations(
    existing: List[Dict[str, Any]],
    source_records: List[Dict[str, Any]],
    unmatched_existing_indices: List[int],
    unmatched_source_indices: List[int],
) -> List[Tuple[int, int, float]]:
    candidates = []
    for source_index in unmatched_source_indices:
        source = source_records[source_index]
        src_lat, src_lon = get_source_coords(source)
        if src_lat is None or src_lon is None:
            continue
        source_name = normalize_name(get_source_name(source))
        if not source_name:
            continue
        for existing_index in unmatched_existing_indices:
            record = existing[existing_index]
            if not has_valid_coordinates(record.get("lat"), record.get("lng")):
                continue
            if normalize_name(record.get("name")) != source_name:
                continue
            meters = distance_meters(
                record["lat"], record["lng"], src_lat, src_lon
            )
            if meters <= RELOCATION_MATCH_METERS:
                candidates.append((meters, source_index, existing_index))

    candidates.sort()
    matched_source = set()
    matched_existing = set()
    relocations: List[Tuple[int, int, float]] = []
    for meters, source_index, existing_index in candidates:
        if (
            source_index not in matched_source
            and existing_index not in matched_existing
        ):
            matched_source.add(source_index)
            matched_existing.add(existing_index)
            relocations.append((source_index, existing_index, meters))

    return relocations


def make_add_record(
    source: Dict[str, Any],
    record_id: int,
    timestamp: str,
    existing_record: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    src_lat, src_lon = get_source_coords(source)
    return {
        "addedBy": SOURCE_PROVIDER,
        "amenities": get_source_amenities(source),
        "approved": DEFAULT_APPROVED,
        "description": get_source_description(source),
        "id": record_id,
        "image": existing_record.get("image") if existing_record else None,
        "lat": src_lat,
        "lng": src_lon,
        "maintainer": SOURCE_PROVIDER,
        "name": get_source_name(source),
        "region": (
            existing_record.get("region") or DEFAULT_REGION
            if existing_record
            else DEFAULT_REGION
        ),
        "createdAt": (
            existing_record.get("createdAt") or timestamp
            if existing_record
            else timestamp
        ),
        "updatedAt": timestamp,
    }


def prompt_start_id() -> int:
    while True:
        raw = input("Where do you want the ID integers to start? ").strip()
        try:
            return int(raw)
        except ValueError:
            print("Please enter a valid integer.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare bubbly-existing-<DATE>.json against opendata-<DATE>.json "
            "and generate add-<DATE>.json and delete-<DATE>.json."
        )
    )
    parser.add_argument(
        "--date",
        help=(
            "Date suffix used in filenames (e.g. 15122026). "
            "Defaults to the latest bubbly-existing-*.json file in this folder."
        ),
    )
    parser.add_argument(
        "--start-id",
        type=int,
        help="Starting integer ID for new records. Prompts if omitted.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag = resolve_date_tag(DIRECTORY, args.date)
    start_id = args.start_id if args.start_id is not None else prompt_start_id()
    existing_file = DIRECTORY / f"{EXISTING_PREFIX}{date_tag}.json"
    opendata_file = DIRECTORY / f"opendata-{date_tag}.json"
    add_file = DIRECTORY / f"add-{date_tag}.json"
    delete_file = DIRECTORY / f"delete-{date_tag}.json"

    all_existing = load_records(existing_file)
    existing = [
        record
        for record in all_existing
        if record.get("addedBy") == SOURCE_PROVIDER
    ]
    skipped_non_provider = len(all_existing) - len(existing)
    source_records = load_records(opendata_file)
    matched_pairs = find_matches(existing, source_records)

    unchanged_source = set()
    unchanged_existing = set()
    preserved_custom: List[Tuple[int, int]] = []
    replaced_pairs: List[Tuple[int, int]] = []
    for source_index, existing_index in matched_pairs:
        existing_record = existing[existing_index]
        source_record = source_records[source_index]
        if is_custom_edited(existing_record):
            unchanged_source.add(source_index)
            unchanged_existing.add(existing_index)
            preserved_custom.append((source_index, existing_index))
        elif has_metadata_change(existing_record, source_record):
            replaced_pairs.append((source_index, existing_index))
        else:
            unchanged_source.add(source_index)
            unchanged_existing.add(existing_index)

    matched_source_all = {s for s, _ in matched_pairs}
    matched_existing_all = {e for _, e in matched_pairs}
    unmatched_source_indices = [
        i for i in range(len(source_records)) if i not in matched_source_all
    ]
    unmatched_existing_indices = [
        i for i in range(len(existing)) if i not in matched_existing_all
    ]
    relocations = find_relocations(
        existing,
        source_records,
        unmatched_existing_indices,
        unmatched_source_indices,
    )

    carryover_by_source = {
        source_index: existing[existing_index]
        for source_index, existing_index in replaced_pairs
    }
    for source_index, existing_index, _ in relocations:
        carryover_by_source[source_index] = existing[existing_index]

    replaced_source = {source_index for source_index, _ in replaced_pairs}
    replaced_existing = {existing_index for _, existing_index in replaced_pairs}

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S.%f"
    )[:-3] + "+00"

    records_to_add = [
        (index, source)
        for index, source in enumerate(source_records)
        if index not in unchanged_source
        and get_source_coords(source)[0] is not None
    ]
    additions = [
        make_add_record(
            source,
            start_id + offset,
            timestamp,
            existing_record=carryover_by_source.get(source_index),
        )
        for offset, (source_index, source) in enumerate(records_to_add)
    ]
    deletions = [
        record
        for index, record in enumerate(existing)
        if index not in unchanged_existing
    ]

    add_file.write_text(
        json.dumps(additions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    delete_file.write_text(
        json.dumps(deletions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    add_check = load_records(add_file)
    delete_check = load_records(delete_file)
    expected_keys = list(existing[0]) if existing else EXPECTED_KEYS
    if any(list(record) != expected_keys for record in add_check):
        raise ValueError("Generated add records do not match the existing schema")
    if any(list(record) != expected_keys for record in delete_check):
        raise ValueError("Generated delete records do not match the existing schema")
    expected_ids = list(range(start_id, start_id + len(add_check)))
    if [record["id"] for record in add_check] != expected_ids:
        raise ValueError("Generated add IDs are not consecutive integers")

    print()
    print(f"Date tag: {date_tag}")
    print(f"Starting ID: {start_id}")
    print(f"Existing file: {existing_file.name} ({len(existing)} {SOURCE_PROVIDER} records)")
    if skipped_non_provider:
        print(
            f"Skipped non-{SOURCE_PROVIDER} existing records (untouched): "
            f"{skipped_non_provider}"
        )
    print(f"Open data file: {opendata_file.name} ({len(source_records)} records)")
    print(f"Matched unchanged: {len(unchanged_source) - len(preserved_custom)}")
    print(f"Matched with custom edits (preserved): {len(preserved_custom)}")
    for _, existing_index in preserved_custom:
        record = existing[existing_index]
        print(
            f"  * {record['id']} | {record['name']} | "
            f"{record['description']} | amenities={record['amenities']}"
        )
    print(
        f"Matched with name/description/amenities updates (delete + add): "
        f"{len(replaced_pairs)}"
    )
    for source_index, existing_index in replaced_pairs:
        old = existing[existing_index]
        new = source_records[source_index]
        print(
            f"  ~ {old['id']} | {old['name']} / {old['description']} -> "
            f"{get_source_name(new)} / {get_source_description(new)}"
        )
    if relocations:
        print(
            f"Relocated within same park ({SAME_PARK_MATCH_METERS}m-{RELOCATION_MATCH_METERS}m, "
            f"delete + add preserving image/createdAt): {len(relocations)}"
        )
        for source_index, existing_index, meters in relocations:
            old = existing[existing_index]
            new = source_records[source_index]
            print(
                f"  -> {old['id']} ({meters:.1f}m) | {old['name']} / "
                f"{old['description']} -> {get_source_description(new)}"
            )

    new_only_count = len(records_to_add) - len(replaced_source) - len(relocations)
    removed_only_count = len(deletions) - len(replaced_existing) - len(relocations)
    print(
        f"Records to add ({add_file.name}): {len(add_check)} "
        f"({new_only_count} new + {len(replaced_source)} updated + {len(relocations)} relocated)"
    )
    for record in add_check[:20]:
        print(
            f"  + {record['id']} | {record['name']} | "
            f"{record['amenities']} | {record['lat']}, {record['lng']}"
        )
    if len(add_check) > 20:
        print(f"  ... and {len(add_check) - 20} more")
    print(
        f"Records to delete ({delete_file.name}): {len(delete_check)} "
        f"({removed_only_count} removed + {len(replaced_existing)} updated + {len(relocations)} relocated)"
    )
    for record in delete_check[:20]:
        print(f"  - {record['id']} | {record['name']}")
    if len(delete_check) > 20:
        print(f"  ... and {len(delete_check) - 20} more")
    print(
        f"Expected record count after applying both files: "
        f"{len(existing) + len(add_check) - len(delete_check)}"
    )


if __name__ == "__main__":
    main()
