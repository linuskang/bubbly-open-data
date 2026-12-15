# Townsville City Council

`addedBy: Townsville City Council`

Last updated on Bubbly: **15/12/2026**

## 1. Convert GeoJSON to JSON

Run this from the `Townsville City Council` directory:

```powershell
python convert_geojson.py
```

The script automatically detects the latest `opendata-<DATE>.geojson` file
(or uses `--date <DATE>`) and flattens each GeoJSON feature's `properties` with
`lat`/`lng` from `geometry.coordinates` into `opendata-<DATE>.json`.

## 2. Generate add and delete files

Run this from the `Townsville City Council` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name` from `LOCATION_NAME`, `description` from
`DESCRIPTION`, `lat`/`lng` from the converted coordinates, and builds
`amenities` from `DESCRIPTION` (`dog_bowl` for dog bowl/drinker/tap,
`bottle_refill` for refill/bottle, `wheelchair` if disabled/accessible;
standalone `tap` is excluded). All generated `add` records are set to
`approved: true` with `region: "Townsville"`.

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `Townsville City Council` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
