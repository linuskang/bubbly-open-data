# City of Melbourne

`addedBy: City of Melbourne`

Last updated on Bubbly: **15/12/2026**

https://data.melbourne.vic.gov.au/explore/dataset/drinking-fountains/

Export as a standard JSON file. You will need an Opendatasoft account.

## Generate add and delete files

Run this from the `City of Melbourne` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Both `name` and `description` map from the source `description` field, and
coordinates are read from `geo_point_2d` (falling back to `latitude`/`longitude`).
Matching only considers existing records with `addedBy: "City of Melbourne"`
(any other records are left untouched) and uses exact coordinates, same-park
records (matching `description` or `propertyname`) within 20 metres, or any
record within 3 metres. Small coordinate shifts (<= 20 metres) with no
description change are ignored. Matched records with custom user edits
(`amenities` other than `{drinking_fountain}`/`{}`, `image`, or
`updatedAt != createdAt`) are preserved untouched. All other description updates
and same-park relocations (20–50 metres) are synced via `delete` + `add` while
preserving `image`, `amenities`, `region`, and `createdAt`. All generated `add`
records are set to `approved: true` (with default `amenities: "{drinking_fountain}"`
and `region: null`).

## Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Melbourne` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
