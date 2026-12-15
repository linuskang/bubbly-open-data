# City of Darwin

`addedBy: City of Darwin`

Last updated on Bubbly: **15/12/2026**

- Map page: https://www.darwin.nt.gov.au/community/about-darwin/getting-around/water-bubblers
- GeoJSON API: `https://services6.arcgis.com/tVfesLETUHNU9Vna/arcgis/rest/services/Water_bubbler/FeatureServer/8/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`

## 1. Convert GeoJSON to JSON

Run this from the `City of Darwin` directory:

```powershell
python convert_geojson.py
```

The script automatically detects the latest `opendata-<DATE>.geojson` file
(or uses `--date <DATE>`) and flattens each GeoJSON feature's `properties` with
`lat`/`lng` from `geometry.coordinates` into `opendata-<DATE>.json` (skipping
features without valid Point coordinates).

## 2. Generate add and delete files

Run this from the `City of Darwin` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name` from `asset_name`, `description` from
`asset_sub_type` (normalizing truncated `"Drinking Fountain and Dog Drin"` to
`"Drinking Fountain and Dog Drinker"`), and `lat`/`lng` from the converted
coordinates.

Matching only considers existing records with `addedBy: "City of Darwin"`
(any other records are left untouched) and uses exact coordinates, same-park
records within 20 metres, or any record within 3 metres. Small coordinate shifts
(<= 20 metres) with no name/description change are ignored. Matched records with
custom user edits (`amenities` other than `{}`, `image`, or
`updatedAt != createdAt`) are preserved untouched. All other name/description
updates and same-park relocations (20–50 metres) are synced via `delete` + `add`
while preserving `image`, `amenities`, `region`, and `createdAt`. All generated
`add` records are set to `approved: true` (with default `amenities: "{}"` and
`region: null`).

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Darwin` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
