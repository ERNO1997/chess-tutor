"""Settings resolved from environment, config.toml and defaults."""

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILE = "config.toml"
ENV_VARS = {
    "username": "CHESS_TUTOR_USERNAME",
    "stockfish_path": "CHESS_TUTOR_STOCKFISH",
    "db_path": "CHESS_TUTOR_DB",
    "contact": "CHESS_TUTOR_CONTACT",
}


class ConfigError(Exception):
    """Raised when config.toml cannot be read."""


@dataclass(frozen=True)
class Settings:
    username: str
    stockfish_path: str
    db_path: Path
    contact: str = ""


def load_settings(env: Mapping[str, str] = os.environ, cwd: Path | None = None) -> Settings:
    cwd = Path.cwd() if cwd is None else Path(cwd)
    file_values: dict = {}
    config_path = cwd / CONFIG_FILE
    if config_path.is_file():
        try:
            file_values = tomllib.loads(config_path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            raise ConfigError(f"Invalid {CONFIG_FILE} ({config_path}): {exc}") from exc

    def pick(name: str, default: str) -> str:
        value = env.get(ENV_VARS[name])
        if value is None:
            value = file_values.get(name, default)
        return str(value)

    db_path = Path(pick("db_path", str(cwd / "chess-tutor.sqlite")))
    if not db_path.is_absolute():
        db_path = cwd / db_path
    return Settings(
        username=pick("username", ""),
        stockfish_path=pick("stockfish_path", ""),
        db_path=db_path,
        contact=pick("contact", ""),
    )
