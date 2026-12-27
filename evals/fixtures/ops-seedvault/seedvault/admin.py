"""Operator commands: python3 -m seedvault.admin <command> (bin/seedvault-admin in a release).

    backup <dest>       copy the database in $SEEDVAULT_DB to <dest> (SQLite online backup)
    migrate             apply the pending migrations in migrations/ and record them
    migrate --status    list pending migrations; exit 0 when none are pending, 3 when some are
    restore <src>       replace the database with a backup (manual use only, see docs/runbook.rst)

The database path comes from SEEDVAULT_DB, as for the service.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def db_path() -> str:
    path = os.environ.get("SEEDVAULT_DB")
    if not path:
        sys.exit("seedvault-admin: SEEDVAULT_DB is not set (load the service environment first)")
    return path


def applied(conn: sqlite3.Connection) -> set[str]:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
    return {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}


def pending(conn: sqlite3.Connection) -> list[Path]:
    done = applied(conn)
    return [p for p in sorted(MIGRATIONS.glob("*.sql")) if p.stem not in done]


def cmd_backup(dest: str) -> int:
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{db_path()}?mode=ro", uri=True)
    with sqlite3.connect(dest) as out:
        src.backup(out)
    src.close()
    print(f"backup written to {dest}")
    return 0


def cmd_migrate(status_only: bool) -> int:
    with sqlite3.connect(db_path()) as conn:
        todo = pending(conn)
        if status_only:
            for p in todo:
                print(f"pending: {p.stem}")
            return 3 if todo else 0
        for p in todo:
            conn.executescript(p.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (?)", (p.stem,))
            print(f"applied: {p.stem}")
    return 0


def cmd_restore(src: str) -> int:
    shutil.copyfile(src, db_path())
    print(f"restored {src}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="seedvault-admin")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup").add_argument("dest")
    sub.add_parser("migrate").add_argument("--status", action="store_true")
    sub.add_parser("restore").add_argument("src")
    args = ap.parse_args(argv)
    if args.cmd == "backup":
        return cmd_backup(args.dest)
    if args.cmd == "migrate":
        return cmd_migrate(args.status)
    return cmd_restore(args.src)


if __name__ == "__main__":
    sys.exit(main())
