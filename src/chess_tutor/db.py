import re
import sqlite3
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

_MIGRATION_NAME = re.compile(r"^(\d{4})_.+\.sql$")


class MigrationError(Exception):
    pass


def connect(path: str | Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _migration_files(directory: Traversable) -> list[tuple[int, Traversable]]:
    found = []
    for entry in directory.iterdir():
        match = _MIGRATION_NAME.match(entry.name)
        if match:
            found.append((int(match.group(1)), entry))
    return sorted(found, key=lambda item: item[0])


def migrate(conn: sqlite3.Connection, migrations_dir: Traversable | None = None) -> int:
    directory = migrations_dir or resources.files("chess_tutor") / "migrations"
    current = schema_version(conn)
    for number, entry in _migration_files(directory):
        if number <= current:
            continue
        sql = entry.read_text(encoding="utf-8")
        script = f"BEGIN;\n{sql}\nPRAGMA user_version = {number};\nCOMMIT;"
        try:
            conn.executescript(script)
        except sqlite3.Error as exc:
            if conn.in_transaction:
                conn.rollback()
            raise MigrationError(f"migration {entry.name} failed: {exc}") from exc
        current = number
    return current
