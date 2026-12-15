import argparse
import getpass
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import psycopg
from psycopg import sql


DIRECTORY = Path(__file__).resolve().parent
ROOT_DIR = DIRECTORY.parent
ADD_PREFIX = "add-"
DELETE_PREFIX = "delete-"

EXPECTED_COLUMNS = [
    "addedBy",
    "amenities",
    "approved",
    "description",
    "id",
    "image",
    "lat",
    "lng",
    "maintainer",
    "name",
    "region",
    "createdAt",
    "updatedAt",
]


def load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def parse_date_sort_key(date_tag: str) -> Tuple[int, Any]:
    try:
        return (1, datetime.strptime(date_tag, "%d%m%Y"))
    except ValueError:
        return (0, date_tag)


def resolve_date_tag(directory: Path, requested_date: Optional[str]) -> str:
    if requested_date:
        return requested_date

    date_tags = set()
    for prefix in (ADD_PREFIX, DELETE_PREFIX):
        for path in directory.glob(f"{prefix}*.json"):
            stem = path.stem
            if stem.startswith(prefix):
                date_tag = stem[len(prefix) :]
                if date_tag:
                    date_tags.add(date_tag)

    if not date_tags:
        raise FileNotFoundError(
            f"No {ADD_PREFIX}*.json or {DELETE_PREFIX}*.json files found in {directory}"
        )

    return sorted(date_tags, key=parse_date_sort_key)[-1]


def load_records(path: Path) -> List[Dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError(f"{path.name} must contain a JSON array")
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"{path.name} item at index {idx} must be a JSON object")
    return data


def resolve_table_parts(cli_table: Optional[str]) -> List[str]:
    raw = (cli_table or os.environ.get("TARGET_TABLE", "")).strip()
    while not raw:
        raw = input("Target table name (e.g. Bubbler or public.Bubbler): ").strip()
    parts = [part.strip().strip('"') for part in raw.split(".") if part.strip()]
    if not parts or len(parts) > 2:
        raise ValueError(f"Invalid table name: {raw!r}")
    return parts


def get_database_url() -> str:
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    while True:
        url = getpass.getpass("PostgreSQL connection URL (input hidden): ").strip()
        if url:
            return url
        print("Connection URL is required.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Apply Australian Capital Territory delete-<DATE>.json and add-<DATE>.json "
            "migrations to PostgreSQL."
        )
    )
    parser.add_argument(
        "--date",
        help="Date suffix (DDMMYYYY). Defaults to the latest add-/delete- JSON date.",
    )
    parser.add_argument(
        "--table",
        help="Target table name (e.g. Bubbler or public.Bubbler). Defaults to TARGET_TABLE in .env.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Execute inside a transaction and roll back.",
    )
    mode.add_argument(
        "--commit",
        action="store_true",
        help="Commit changes to the database (still asks for confirmation unless --yes).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the confirmation prompt when committing.",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(DIRECTORY / ".env")
    load_dotenv(ROOT_DIR / ".env")

    args = parse_args()
    date_tag = resolve_date_tag(DIRECTORY, args.date)

    delete_file = DIRECTORY / f"{DELETE_PREFIX}{date_tag}.json"
    add_file = DIRECTORY / f"{ADD_PREFIX}{date_tag}.json"

    if not delete_file.is_file() and not add_file.is_file():
        raise FileNotFoundError(
            f"Neither {delete_file.name} nor {add_file.name} found in {DIRECTORY}"
        )

    deletes = load_records(delete_file) if delete_file.is_file() else []
    adds = load_records(add_file) if add_file.is_file() else []

    delete_ids = [r["id"] for r in deletes]
    add_columns = list(adds[0].keys()) if adds else EXPECTED_COLUMNS

    table_parts = resolve_table_parts(args.table)
    table_display = ".".join(f'"{p}"' for p in table_parts)

    if args.dry_run:
        dry_run = True
    elif args.commit:
        dry_run = False
    else:
        ans = input("Dry run (verify in transaction, then roll back)? [Y/n]: ").strip().lower()
        dry_run = ans not in ("n", "no")

    print()
    print(f"Date tag : {date_tag}")
    print(f"Table    : {table_display}")
    print(f"Delete   : {len(delete_ids)} rows ({delete_file.name if delete_file.is_file() else 'not found'})")
    print(f"Add      : {len(adds)} rows ({add_file.name if add_file.is_file() else 'not found'})")
    print(f"Mode     : {'DRY RUN (rollback)' if dry_run else 'LIVE COMMIT'}")

    if not dry_run and not args.yes:
        confirm = input("\nType 'yes' to commit these changes: ").strip().lower()
        if confirm != "yes":
            print("Aborted.")
            return 0

    db_url = get_database_url()
    table_id = sql.Identifier(*table_parts)

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            if delete_ids:
                delete_stmt = sql.SQL("DELETE FROM {} WHERE {} = ANY(%s)").format(
                    table_id, sql.Identifier("id")
                )
                cur.execute(delete_stmt, (delete_ids,))
                print(f"Deleted {cur.rowcount} / {len(delete_ids)} rows.")
                if cur.rowcount != len(delete_ids):
                    print(
                        f"Warning: expected to delete {len(delete_ids)} rows, "
                        f"but matched {cur.rowcount}."
                    )

            if adds:
                col_ids = sql.SQL(", ").join(sql.Identifier(c) for c in add_columns)
                placeholders = sql.SQL(", ").join(sql.Placeholder(c) for c in add_columns)
                insert_stmt = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    table_id, col_ids, placeholders
                )
                cur.executemany(insert_stmt, adds)
                print(f"Inserted {len(adds)} rows.")

                if "id" in add_columns:
                    quoted_table = table_id.as_string(conn)
                    cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (quoted_table,))
                    row = cur.fetchone()
                    seq = row[0] if row else None
                    if seq:
                        cur.execute(
                            sql.SQL(
                                "SELECT setval(%s, COALESCE((SELECT MAX({}) FROM {}), 1), true)"
                            ).format(sql.Identifier("id"), table_id),
                            (seq,),
                        )
                        new_val = cur.fetchone()[0]
                        print(f"Synced sequence {seq} to {new_val}.")

        if dry_run:
            conn.rollback()
            print("\nDry run complete — all changes rolled back.")
        else:
            conn.commit()
            print("\nMigration committed successfully.")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    except Exception as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        sys.exit(1)
