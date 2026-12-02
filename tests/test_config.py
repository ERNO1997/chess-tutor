import shutil
from pathlib import Path

import pytest

from chess_tutor.config import ConfigError, load_settings

ROOT = Path(__file__).resolve().parent.parent


def test_defaults_without_file(tmp_settings):
    cwd, env = tmp_settings
    s = load_settings(env, cwd)
    assert s.username == ""
    assert s.stockfish_path == ""
    assert s.contact == ""
    assert s.db_path == cwd / "chess-tutor.sqlite"


def test_env_overrides_file(tmp_settings):
    cwd, env = tmp_settings
    (cwd / "config.toml").write_text('username = "alice"\n')
    env["CHESS_TUTOR_USERNAME"] = "bob"
    assert load_settings(env, cwd).username == "bob"


def test_file_only(tmp_settings):
    cwd, env = tmp_settings
    (cwd / "config.toml").write_text('stockfish_path = "/opt/sf"\n')
    assert load_settings(env, cwd).stockfish_path == "/opt/sf"


def test_malformed_toml(tmp_settings):
    cwd, env = tmp_settings
    (cwd / "config.toml").write_text("username = = oops")
    with pytest.raises(ConfigError, match="config.toml"):
        load_settings(env, cwd)


def test_example_file_loads(tmp_settings):
    cwd, env = tmp_settings
    shutil.copy(ROOT / "config.example.toml", cwd / "config.toml")
    s = load_settings(env, cwd)
    assert s.db_path == cwd / "chess-tutor.sqlite"
    assert s.contact == ""


def test_contact_env_overrides_file(tmp_settings):
    cwd, env = tmp_settings
    (cwd / "config.toml").write_text('contact = "a@example.com"\n')
    assert load_settings(env, cwd).contact == "a@example.com"
    env["CHESS_TUTOR_CONTACT"] = "b@example.com"
    assert load_settings(env, cwd).contact == "b@example.com"
