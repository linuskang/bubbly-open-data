# City of Hobart

`addedBy: City of Hobart`

Last updated on Bubbly: **15/12/2026**

- `Drinking_Fountains_View`: `https://services1.arcgis.com/NHqdsnvwfSTg42I8/arcgis/rest/services/Drinking_Fountains_View/FeatureServer/0`
- `Water_Fountain_Locations_view`: `https://services1.arcgis.com/NHqdsnvwfSTg42I8/arcgis/rest/services/Water_Fountain_Locations_view/FeatureServer/0`

## 1. Fetch GeoJSON + attachment images & convert to JSON

Run this from the `City of Hobart` directory:

```powershell
python convert_geojson.py
```

The script queries both ArcGIS FeatureServer layers and their
`queryAttachments` endpoints, links each feature's `OBJECTID` to its direct
attachment image URL
(`.../FeatureServer/0/<parentObjectId>/attachments/<attachmentId>`), and writes
`opendata-<DATE>.geojson` and flat `opendata-<DATE>.json` (use `--date <DATE>`
to override today's date).

## 2. Generate add and delete files

Run this from the `City of Hobart` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Field mapping:
- `Drinking_Fountains_View`: `name` ← `Description`, `description` ← `Drinking_Fountain_Type`.
- `Water_Fountain_Locations_view`: `name` ← `Name`, `description` ← `<Location>; Height: <Height_Dimension>; Water Filter: <Water_Filter>`.
- Both layers: `image` ← ArcGIS attachment URL (when present), `region: "Hobart"`, `amenities: "{}"`, `approved: true`.

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Hobart` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
