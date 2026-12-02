import argparse
import sys
from collections.abc import Sequence

from chess_tutor.config import ConfigError, load_settings
from chess_tutor.db import connect, migrate

HOST = "127.0.0.1"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="chess-tutor")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="start the local web server")
    serve.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    sub.add_parser("init-db", help="create and migrate the database")
    return parser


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

    import uvicorn

    from chess_tutor.api.app import create_app

    uvicorn.run(create_app(settings), host=HOST, port=args.port)
    return 0
