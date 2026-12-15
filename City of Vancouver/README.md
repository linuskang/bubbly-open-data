# City of Vancouver

`addedBy: City of Vancouver`

Last updated on Bubbly: **15/12/2026**

## 1. Convert KML to JSON

Run this from the `City of Vancouver` directory:

```powershell
python convert_kml.py
```

The script automatically detects the latest `opendata-<DATE>.KML` (or `.kml`)
file (or uses `--date <DATE>`), strips the `"Fountain location:"` /
`"Bottle Filling Station location:"` prefixes from `<name>`, extracts
`maintainer` from `<address>`, `image` from `<description>`'s
`background-image:url(...)`, and `lat`/`lng` from `<Point><coordinates>`,
writing `opendata-<DATE>.json`.

## 2. Generate add and delete files

Run this from the `City of Vancouver` directory:

```powershell
python generate_migration.py
```

The script automatically detects the latest `bubbly-existing-<DATE>.json` file
(or uses `--date <DATE>`), prompts for the starting integer ID (or uses
`--start-id <N>`), and compares it with `opendata-<DATE>.json`, writing:

- `add-<DATE>.json` for new or updated source records (with consecutive integer IDs).
- `delete-<DATE>.json` for removed or replaced existing records.

Each source record maps `name`, `maintainer` (`Engineering` or `Parks`),
`image` (when present), `lat`/`lng`, `description` (`Phone: 3-1-1 or 604-873-7000\nSource: City of Vancouver`),
`region: "Vancouver, BC"`, `amenities: "{}"`, and `approved: true`.

Matching only considers existing records with `addedBy: "City of Vancouver"`
(any other records are left untouched) and uses exact coordinates, same-park
records within 20 metres, or any record within 3 metres. Small coordinate shifts
(<= 20 metres) with no name/maintainer change are ignored. Matched records with
custom user edits (`amenities` other than `{}` or `updatedAt != createdAt`) are
preserved untouched. All other name/maintainer updates and same-park relocations
(20–50 metres) are synced via `delete` + `add` while preserving `image`,
`amenities`, `region`, and `createdAt`.

## 3. Apply migration to PostgreSQL

Configure `DATABASE_URL` (and optionally `TARGET_TABLE`) in the root `.env`
file, then run from the `City of Vancouver` directory:

```powershell
python apply_migration.py
```

The script automatically detects the latest `delete-<DATE>.json` and
`add-<DATE>.json` files (or uses `--date <DATE>`), defaults to a dry run
(rolls back after verifying), and executes deletes, inserts, and `id` sequence
sync inside a single transaction. Optional flags: `--date <DATE>`,
`--table <TABLE>`, `--dry-run`, `--commit`, `--yes`.
