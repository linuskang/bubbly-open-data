# City of Gold Coast

`addedBy: City of Gold Coast`

Last updated on Bubbly: **15/12/2026**

## 1. Convert GeoJSON to JSON

Run this from the `City of Gold Coast` directory:

```powershell
python convert_geojson.py
```

The script automatically detects the latest `opendata-<DATE>.geojson` file
(or uses `--date <DATE>`) and flattens each GeoJSON feature's `properties` with
`lat`/`lng` from `geometry.coordinates` into `opendata-<DATE>.json`.

## 2. Generate add and delete files

Run this from the `City of Gold Coast` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name` from `FUNCTIONAL_LOC`, `description` from
`GIS_DESCRIPTION`, `lat`/`lng` from the converted coordinates, and builds
`amenities` from:
- `dog_bowl` (`DOG_BOWL == "Y"` or `"DOG"` in `GIS_DESCRIPTION`)
- `wheelchair` (`EQUITABLE_ACCESS == "Y"` or `"DISABLED"` in `GIS_DESCRIPTION`)
- `bottle_refill` (`REFILL`/`FILLING`/`HYDRATION` in `GIS_DESCRIPTION`)
- *(Note: `TAP` is intentionally excluded.)*

Matching only considers existing records with `addedBy: "City of Gold Coast"`
(any other records are left untouched) and uses exact coordinates, same-park
records within 20 metres, or any record within 3 metres. Small coordinate shifts
(<= 20 metres) with no name/description/amenities change are ignored. Matched
records with custom user edits (`amenities` containing non-baseline items,
`image`, or `updatedAt != createdAt`) are preserved untouched. All other
name/description/amenities updates and same-park relocations (20–50 metres) are
synced via `delete` + `add` while preserving `image`, `region`, and
`createdAt`. All generated `add` records are set to `approved: true` (with
`region: "Gold Coast"`).

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Gold Coast` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
