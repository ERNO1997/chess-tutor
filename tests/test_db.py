import sqlite3

import pytest

from chess_tutor.db import MigrationError, connect, migrate, schema_version

TABLES = {"games", "moves", "tags", "puzzles", "notes", "jobs", "cache"}


def test_connect_creates_file_and_parent_dir(tmp_path):
    path = tmp_path / "nested" / "dir" / "app.sqlite"
    conn = connect(path)
    conn.close()
    assert path.is_file()


def test_connect_enables_foreign_keys_and_wal(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    conn.close()


def test_foreign_key_violation_is_rejected(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    migrate(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO moves (game_id, ply, san) VALUES ('missing', 1, 'e4')")
    conn.close()


def _tables(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {row["name"] for row in rows}


def test_migrate_fresh_db_reaches_latest_with_all_tables(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    assert schema_version(conn) == 0
    assert migrate(conn) == 1
    assert schema_version(conn) == 1
    assert TABLES <= _tables(conn)
    conn.close()


def test_migrate_rerun_is_noop(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    migrate(conn)
    conn.execute("INSERT INTO games (id) VALUES ('g1')")
    assert migrate(conn) == 1
    assert conn.execute("SELECT COUNT(*) FROM games").fetchone()[0] == 1
    conn.close()


def test_failing_migration_rolls_back_and_keeps_version(tmp_path):
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    (migrations / "0001_ok.sql").write_text("CREATE TABLE a (id INTEGER);")
    (migrations / "0002_bad.sql").write_text(
        "CREATE TABLE b (id INTEGER);\nINSERT INTO missing_table VALUES (1);"
    )
    conn = connect(tmp_path / "app.sqlite")
    with pytest.raises(MigrationError, match="0002_bad.sql"):
        migrate(conn, migrations)
    assert schema_version(conn) == 1
    tables = _tables(conn)
    assert "a" in tables
    assert "b" not in tables
    conn.close()
