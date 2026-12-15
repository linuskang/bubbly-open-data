import argparse
import json
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DIRECTORY = Path(__file__).resolve().parent

ARCGIS_LAYERS = [
    (
        "Drinking_Fountains_View",
        "https://services1.arcgis.com/NHqdsnvwfSTg42I8/arcgis/rest/services/Drinking_Fountains_View/FeatureServer/0",
    ),
    (
        "Water_Fountain_Locations_view",
        "https://services1.arcgis.com/NHqdsnvwfSTg42I8/arcgis/rest/services/Water_Fountain_Locations_view/FeatureServer/0",
    ),
]


def fetch_json(url: str) -> Dict[str, Any]:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_attachment_map(base_url: str) -> Dict[int, str]:
    data = fetch_json(f"{base_url}/queryAttachments?definitionExpression=1%3D1&f=json")
    image_by_object_id: Dict[int, str] = {}
    for group in data.get("attachmentGroups", []):
        parent_id = group.get("parentObjectId")
        infos = group.get("attachmentInfos") or []
        if parent_id is None or not infos:
            continue
        attachment_id = infos[0].get("id")
        if attachment_id is not None:
            image_by_object_id[int(parent_id)] = (
                f"{base_url}/{parent_id}/attachments/{attachment_id}"
            )
    return image_by_object_id


def normalize_feature(
    feature: Dict[str, Any],
    layer_name: str,
    image_by_object_id: Dict[int, str],
) -> Optional[Dict[str, Any]]:
    geometry = feature.get("geometry") or {}
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        return None
    lon, lat = coords[0], coords[1]
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return None

    props = dict(feature.get("properties") or {})
    object_id = props.get("OBJECTID")
    image_url = (
        image_by_object_id.get(int(object_id))
        if object_id is not None
        else None
    )

    props["_layer"] = layer_name
    props["image"] = image_url
    props["lat"] = float(lat)
    props["lng"] = float(lon)
    return props


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch City of Hobart ArcGIS drinking fountain GeoJSON layers + "
            "attachment image URLs and write flat opendata-<DATE>.json."
        )
    )
    parser.add_argument(
        "--date",
        default=datetime.now().strftime("%d%m%Y"),
        help="Date suffix (DDMMYYYY) for output files. Defaults to today.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    date_tag = args.date

    all_features: List[Dict[str, Any]] = []
    flat_records: List[Dict[str, Any]] = []
    skipped = 0
    with_images = 0

    for layer_name, base_url in ARCGIS_LAYERS:
        geojson = fetch_json(
            f"{base_url}/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
        )
        image_map = build_attachment_map(base_url)

        layer_count = 0
        for feature in geojson.get("features", []):
            props = normalize_feature(feature, layer_name, image_map)
            if props is None:
                skipped += 1
                continue

            enriched_feature = dict(feature)
            enriched_feature["properties"] = props
            all_features.append(enriched_feature)
            flat_records.append(props)
            layer_count += 1
            if props.get("image"):
                with_images += 1

        print(
            f"Fetched {layer_name}: {layer_count} features "
            f"({len(image_map)} with attachment images)"
        )

    geojson_out = DIRECTORY / f"opendata-{date_tag}.geojson"
    json_out = DIRECTORY / f"opendata-{date_tag}.json"

    geojson_out.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": all_features},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    json_out.write_text(
        json.dumps(flat_records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Wrote {len(flat_records)} records ({with_images} with images) "
        f"-> {json_out.name}"
    )
    if skipped:
        print(f"Skipped {skipped} features without valid Point coordinates.")


if __name__ == "__main__":
    main()
