# AGENTS.md — Bubbly Open Data Migration Guide

This repository manages open-data drinking fountain / bubbler datasets for Bubbly and syncs them into PostgreSQL. Each council/region has its own directory with datasource-specific scripts.

## Standard Directory Layout

Each datasource directory (e.g. `City of Melbourne/`, `City of Perth/`) contains:

- `.gitignore` — ignores `*.json`, `*.geojson`, `*.csv`, `__pycache__` (as applicable).
- `README.md` — documents the datasource URL, field mapping, and `python` commands.
- `bubbly-existing-<DDMMYYYY>.json` — snapshot of existing Bubbly DB rows (can be `[]` or 0-byte if it's a brand-new datasource).
- `opendata-<DDMMYYYY>.(json|geojson|csv)` — raw export from the council/government open data portal.
- `convert_geojson.py` or `convert_csv.py` *(when source isn't already a flat JSON array)* — converts `opendata-<DATE>.(geojson|csv)` → `opendata-<DATE>.json`.
- `generate_migration.py` — compares `bubbly-existing-<DATE>.json` vs `opendata-<DATE>.json` and outputs `add-<DATE>.json` and `delete-<DATE>.json`.
- `apply_migration.py` — applies `delete-<DATE>.json` and `add-<DATE>.json` to PostgreSQL in a single transaction.

## Environment & PostgreSQL (`apply_migration.py`)

- Root `.env` (gitignored) holds:
  - `DATABASE_URL` — Postgres connection string (`postgresql://...`).
  - `TARGET_TABLE` *(optional)* — default table name (e.g. `Bubbler` or `public.Bubbler`).
- Driver: `psycopg` (v3) is installed in Python.
- `apply_migration.py`:
  - Checks `<datasource>/.env` then root `.env`.
  - Auto-detects the latest `add-<DATE>.json` and `delete-<DATE>.json` (or `--date <DDMMYYYY>`).
  - Defaults to **dry run** (executes inside a transaction and rolls back). Live commit requires `--commit` (with `yes` confirmation) or answering `n` at the prompt.
  - Double-quotes identifiers (`"addedBy"`, `"createdAt"`, `"updatedAt"`, etc.) and syncs the `id` serial sequence (`pg_get_serial_sequence` + `setval`) after inserting explicit IDs.

## Bubbly Record Schema (`EXPECTED_KEYS`)

Every record in `add-<DATE>.json` and `delete-<DATE>.json` must have these exact keys:

```json
[
  "addedBy", "amenities", "approved", "description", "id", "image",
  "lat", "lng", "maintainer", "name", "region", "createdAt", "updatedAt"
]
```

- **Timestamps**: Formatted as UTC `"%Y-%m-%d %H:%M:%S.%f"[:-3] + "+00"` (e.g. `"2026-12-15 04:55:21.123+00"`). New records set both `createdAt` and `updatedAt` to now; updated/relocated records preserve `createdAt` from the existing record and update `updatedAt`.
- **Official government entities**: Always set `"approved": true` on all generated `add` records.
- **Amenities**: Postgres array literal string (`"{}"` by default, or datasource-specific like `"{drinking_fountain}"` or `"{wheelchair}"`).

## Matching & Merge Rules (`generate_migration.py`)

1. **Provider isolation**: Filter `bubbly-existing-<DATE>.json` to `record.get("addedBy") == SOURCE_PROVIDER` so user-submitted or other-provider records are never touched.
2. **Spatial grid matching (`find_matches`)**:
   - Priority 0: `< 0.02m` (exact coordinates)
   - Priority 1: same normalized park/name and `<= 20m`
   - Priority 2: any record `<= 3m`
3. **Custom user edits (`is_custom_edited`)**:
   - Preserved untouched if `amenities` differs from the datasource's baseline default(s), `image is not None`, or `updatedAt != createdAt`.
   - *Important*: If a datasource uses a non-`{}` baseline (e.g. Melbourne `"{drinking_fountain}"`, Sydney `"{wheelchair}"`), include that baseline in `is_custom_edited` so normal records aren't misclassified as user-edited.
4. **Metadata updates & relocations**:
   - Matched unedited records with `name`/`description` (or `amenities` if source-driven) changes → `delete` + `add` (preserving `image`, `amenities`, `region`, `createdAt`).
   - Unmatched same-name records within `20m–50m` → relocation via `delete` + `add`.
   - Remaining unmatched source records → `add`; remaining unmatched existing records → `delete`.
5. **Validation**: Verify `add` and `delete` schemas match `EXPECTED_KEYS` and `add` IDs are consecutive integers starting from `--start-id`.

## Checklist When Onboarding a New Datasource

1. **Inspect existing & open data**:
   - Check `bubbly-existing-<DATE>.json` (create `[]` if missing; handle 0-byte files gracefully in `load_records`).
   - Verify coordinates match existing records (distance buckets `< 0.05m` / `< 3m`) and reverse-engineer how `name`, `description`, `amenities`, `maintainer`, and `region` were mapped previously.
   - Check for non-bubbler assets (filter out if needed, like Perth), `null` geometries (skip cleanly, like Darwin), projected coordinates (convert EPSG:3857 → WGS84, like Adelaide), or truncated strings (normalize, like Darwin).
2. **Create converter (if needed)**:
   - `convert_geojson.py` for `.geojson` (`FeatureCollection` → flat JSON array with `lat`/`lng`).
   - `convert_csv.py` for `.csv` (skip blank rows, convert coordinates if projected).
3. **Create `generate_migration.py`, `apply_migration.py`, `.gitignore`, `README.md`**:
   - Use `python` (not `py`) in `README.md` examples.
   - Syntax-check with `python -m py_compile` and run a dry match check to verify counts before handing off.

## Configured Datasources

| Directory | Source Format | `addedBy` | `maintainer` | `region` | Baseline `amenities` |
|---|---|---|---|---|---|
| `Brisbane City Council` | JSON | `Brisbane City Council` | `Brisbane City Council` | `"Brisbane"` | `"{}"` |
| `City of Melbourne` | JSON | `City of Melbourne` | `City of Melbourne` | `null` | `"{drinking_fountain}"` |
| `City of Casey` | JSON | `City of Casey` | `City of Casey` | `null` | `"{}"` |
| `City of Ballarat` | JSON | `City of Ballarat` | `City of Ballarat` | `null` | `"{}"` |
| `Australian Capital Territory` | GeoJSON → JSON | `Australian Capital Territory` | `ACT` | `"Australian Capital Territory"` | `"{}"` |
| `City of Adelaide` | CSV (EPSG:3857) → JSON | `City of Adelaide` | `City of Adelaide` | `"Adelaide"` | `"{}"` |
| `City of Sydney` | GeoJSON → JSON | `City of Sydney` | `City of Sydney` | `null` | `"{}"` / `"{wheelchair}"` |
| `City of Darwin` | GeoJSON → JSON | `City of Darwin` | `City of Darwin` | `null` | `"{}"` |
| `City of Perth` | GeoJSON (filtered `DRINK_*`) → JSON | `City of Perth` | `City of Perth` | `"Perth"` | `"{}"` |
