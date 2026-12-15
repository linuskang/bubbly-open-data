# City of Adelaide

`addedBy: City of Adelaide`

Last updated on Bubbly: **15/12/2026**

https://data.sa.gov.au/data/dataset/drinking-fountains

## 1. Convert CSV to JSON

Run this from the `City of Adelaide` directory:

```powershell
python convert_csv.py
```

The script automatically detects the latest `opendata-<DATE>.csv` file (or uses
`--date <DATE>`), skips empty rows, converts `Geometry` (`POINT (x y)` in
EPSG:3857 Web Mercator) into WGS84 `lat`/`lng`, and writes `opendata-<DATE>.json`.

## 2. Generate add and delete files

Run this from the `City of Adelaide` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name` from `Roadname and Road ID`, `description` from
`FountainType`, and `lat`/`lng` from the converted coordinates.

Matching only considers existing records with `addedBy: "City of Adelaide"`
(any other records are left untouched) and uses exact coordinates, same-park
records within 20 metres, or any record within 3 metres. Small coordinate shifts
(<= 20 metres) with no name/description change are ignored. Matched records with
custom user edits (`amenities` other than `{}`, `image`, or `updatedAt != createdAt`)
are preserved untouched. All other name/description updates and same-park
relocations (20–50 metres) are synced via `delete` + `add` while preserving
`image`, `amenities`, `region`, and `createdAt`. All generated `add` records are
set to `approved: true` (with default `amenities: "{}"` and `region: "Adelaide"`).

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Adelaide` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
