# Sunshine Coast Council

`addedBy: Sunshine Coast Council`

Last updated on Bubbly: **15/12/2026**

- ArcGIS GeoJSON (`FeatureTypeCode='WO02'`):
  `https://geopublic.scc.qld.gov.au/arcgis/rest/services/Structure/Structure_SCRC/MapServer/1/query?where=FeatureTypeCode%3D%27WO02%27&outFields=*&outSR=4326&f=geojson`

## 1. Fetch GeoJSON & convert to JSON

Run this from the `Sunshine Coast Council` directory:

```powershell
python convert_geojson.py
```

The script fetches all `WO02` (Drinking Fountain) features from the Sunshine
Coast ArcGIS service and writes `opendata-<DATE>.geojson` and flat
`opendata-<DATE>.json` (use `--local` to convert an existing local
`opendata-<DATE>.geojson`, or `--date <DATE>` to override today's date).

## 2. Generate add and delete files

Run this from the `Sunshine Coast Council` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name` from `site_name`, `description` from
`Drinking Fountain` + `AssetSecondaryType` + `Location` + `Locality`, `lat`/`lng`
from the converted coordinates, and `amenities` from `AssetSecondaryType`
(`{dog_bowl}` for `Dog Bowl`, `{bottle_refill}` for `Bottle Refill Station`,
`{}` otherwise — `Tap` is excluded). All generated `add` records are set to
`approved: true` with `region: "Sunshine Coast"`.

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `Sunshine Coast Council` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
