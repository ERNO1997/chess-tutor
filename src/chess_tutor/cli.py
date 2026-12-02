import argparse
import sys
from collections.abc import Sequence

from chess_tutor.config import ConfigError, Settings, load_settings
from chess_tutor.db import connect, migrate
from chess_tutor.sync.client import ChessComClient, UnknownUserError
from chess_tutor.sync.importer import SyncProgress, run_sync

HOST = "127.0.0.1"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="chess-tutor")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="start the local web server")
    serve.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    sub.add_parser("init-db", help="create and migrate the database")
    sub.add_parser("sync", help="import your Chess.com games into the database")
    return parser


def make_client(settings: Settings) -> ChessComClient:
    """Build the Chess.com client for `sync`; tests replace this."""
    return ChessComClient(settings.username, contact=settings.contact)


def _print_month(progress: SyncProgress) -> None:
    if progress.failed:
        print(f"{progress.year_month}: failed", flush=True)
    else:
        print(f"{progress.year_month}: {progress.month_games_new} new games", flush=True)


def _sync(settings: Settings) -> int:
    if not settings.username:
        print(
            "error: no username configured; set `username` in config.toml or CHESS_TUTOR_USERNAME",
            file=sys.stderr,
        )
        return 1
    conn = connect(settings.db_path)
    try:
        migrate(conn)
        client = make_client(settings)
        try:
            result = run_sync(conn, client, settings.username, on_progress=_print_month)
        except UnknownUserError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        finally:
            close = getattr(client, "close", None)
            if close is not None:
                close()
    finally:
        conn.close()
    print(
        f"synced {result.months_done} of {result.months_total} months, {result.games_new} new games"
    )
    if result.failed_months:
        print(f"error: failed months: {', '.join(result.failed_months)}", file=sys.stderr)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.command == "init-db":
        conn = connect(settings.db_path)
        try:
            print(f"schema version {migrate(conn)}")
        finally:
            conn.close()
        return 0

    if args.command == "sync":
        return _sync(settings)

    import uvicorn

    from chess_tutor.api.app import create_app

    uvicorn.run(create_app(settings), host=HOST, port=args.port)
    return 0
