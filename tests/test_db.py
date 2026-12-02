import shutil
import sqlite3
from importlib import resources

import pytest

from chess_tutor.db import MigrationError, connect, migrate, schema_version

TABLES = {"games", "moves", "tags", "puzzles", "notes", "jobs", "cache", "archives"}
LATEST = 2
NEW_GAME_COLUMNS = {"color", "my_rating", "opp_rating", "opening_eco", "played_at"}
NEW_MOVE_COLUMNS = {
    "eval_before_cp",
    "eval_after_cp",
    "best_move",
    "class",
    "phase",
    "gap_to_2nd_cp",
    "time_spent_ms",
}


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
    assert migrate(conn) == LATEST
    assert schema_version(conn) == LATEST
    assert TABLES <= _tables(conn)
    conn.close()


def test_migrate_rerun_is_noop(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    migrate(conn)
    conn.execute("INSERT INTO games (id) VALUES ('g1')")
    assert migrate(conn) == LATEST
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


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def test_fresh_db_has_import_columns_archives_and_job_progress(tmp_path):
    conn = connect(tmp_path / "app.sqlite")
    migrate(conn)
    assert NEW_GAME_COLUMNS <= _columns(conn, "games")
    assert NEW_MOVE_COLUMNS <= _columns(conn, "moves")
    assert "progress" in _columns(conn, "jobs")
    assert _columns(conn, "archives") == {"url", "year_month", "fetched_at", "game_count"}
    pk = [r["name"] for r in conn.execute("PRAGMA table_info(archives)") if r["pk"]]
    assert pk == ["url"]
    conn.close()


def test_upgrade_from_version_1_keeps_rows_with_null_new_columns(tmp_path):
    real = resources.files("chess_tutor") / "migrations"
    v1 = tmp_path / "v1"
    v1.mkdir()
    with resources.as_file(real / "0001_init.sql") as src:
        shutil.copy(src, v1 / "0001_init.sql")

    conn = connect(tmp_path / "app.sqlite")
    assert migrate(conn, v1) == 1
    conn.execute("INSERT INTO games (id, white) VALUES ('g1', 'alice')")
    conn.execute("INSERT INTO moves (game_id, ply, san) VALUES ('g1', 1, 'e4')")
    conn.execute("INSERT INTO moves (game_id, ply, san) VALUES ('g1', 2, 'e5')")
    conn.execute("INSERT INTO jobs (kind, status) VALUES ('sync', 'done')")
    conn.commit()

    assert migrate(conn, real) == LATEST
    game = conn.execute("SELECT * FROM games WHERE id = 'g1'").fetchone()
    assert game["white"] == "alice"
    assert all(game[c] is None for c in NEW_GAME_COLUMNS)
    moves = conn.execute("SELECT * FROM moves WHERE game_id = 'g1' ORDER BY ply").fetchall()
    assert [m["san"] for m in moves] == ["e4", "e5"]
    assert all(m[c] is None for m in moves for c in NEW_MOVE_COLUMNS)
    assert conn.execute("SELECT progress FROM jobs").fetchone()["progress"] is None
    conn.close()
