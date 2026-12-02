"""Time Stockfish on recent rapid games to pick a node limit.

Run with: nice -n 10 uv run python explore/engine-benchmark/bench.py
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sqlite3
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import chess
import chess.engine

from chess_tutor.config import load_settings
from chess_tutor.db import connect, migrate

HERE = Path(__file__).resolve().parent
RESULTS_PATH = HERE / "results.jsonl"
MATE_CLAMP_CP = 1000
WARMUP_POSITIONS = 10
CONFIRM_OVER_S = 5 * 60
AGREEMENT_MIN = 0.90
BUDGET_S = 20 * 60
BUDGET_WORKERS = 4
PROJECTION_WORKERS = (1, 2, 4)
WINDOW_DAYS = 30


@dataclass
class Game:
    id: str
    fens: list[str]


@dataclass
class PositionResult:
    fen: str
    best_move: str | None
    score_1st: int | None
    score_2nd: int | None
    nodes: int
    seconds: float


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--games", type=int, default=5, help="number of recent rapid games (default 5)")
    p.add_argument(
        "--nodes",
        default="100000,250000,500000,1000000",
        help="comma-separated node limits (default 100000,250000,500000,1000000)",
    )
    p.add_argument("--workers", type=int, default=2, help="engine processes (default 2)")
    p.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    p.add_argument(
        "--report", action="store_true", help="print the report from results.jsonl and exit"
    )
    args = p.parse_args(argv)
    try:
        args.nodes = sorted({int(n) for n in args.nodes.split(",") if n.strip()})
    except ValueError:
        p.error("--nodes must be comma-separated integers")
    if not args.nodes:
        p.error("--nodes is empty")
    if args.games < 1 or args.workers < 1:
        p.error("--games and --workers must be at least 1")
    return args


def load_games(conn: sqlite3.Connection, limit: int) -> list[Game]:
    rows = conn.execute(
        "SELECT id FROM games WHERE time_class = 'rapid' "
        "ORDER BY COALESCE(played_at, end_time) DESC LIMIT ?",
        (limit,),
    ).fetchall()
    games = []
    for row in rows:
        fens = [
            r["fen_before"]
            for r in conn.execute(
                "SELECT fen_before FROM moves WHERE game_id = ? AND ply > 10 "
                "AND fen_before IS NOT NULL ORDER BY ply",
                (row["id"],),
            )
        ]
        games.append(Game(row["id"], fens))
    return games


def check_stockfish(path: str) -> str | None:
    if not path:
        return "error: stockfish_path is empty; set it in config.toml or CHESS_TUTOR_STOCKFISH"
    if not (os.path.isfile(path) and os.access(path, os.X_OK)):
        return f"error: stockfish_path {path!r} is not an executable file"
    return None


def _cp(score: chess.engine.PovScore | None) -> int | None:
    if score is None:
        return None
    cp = score.relative.score(mate_score=MATE_CLAMP_CP)
    return max(-MATE_CLAMP_CP, min(MATE_CLAMP_CP, cp))


class EnginePool:
    """One Stockfish process per worker; positions are split across workers."""

    def __init__(self, path: str, workers: int) -> None:
        self.engines: list[chess.engine.SimpleEngine] = []
        try:
            for _ in range(workers):
                # own process group: Ctrl-C reaches only the script, which then quits the engines
                engine = chess.engine.SimpleEngine.popen_uci(path, setpgrp=True)
                engine.configure({"Threads": 1, "Hash": 64})
                self.engines.append(engine)
        except Exception:
            self.close()
            raise
        self.executor = ThreadPoolExecutor(max_workers=workers)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if getattr(self, "executor", None) is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)
        for engine in self.engines:
            with contextlib.suppress(
                chess.engine.EngineError, chess.engine.EngineTerminatedError, TimeoutError, OSError
            ):
                engine.quit()
        self.engines = []

    @staticmethod
    def _analyse_one(engine: chess.engine.SimpleEngine, fen: str, nodes: int) -> PositionResult:
        board = chess.Board(fen)
        start = time.perf_counter()
        infos = engine.analyse(board, chess.engine.Limit(nodes=nodes), multipv=2)
        seconds = time.perf_counter() - start
        first = infos[0] if infos else {}
        second = infos[1] if len(infos) > 1 else {}
        pv = first.get("pv") or []
        return PositionResult(
            fen=fen,
            best_move=pv[0].uci() if pv else None,
            score_1st=_cp(first.get("score")),
            score_2nd=_cp(second.get("score")),
            nodes=int(first.get("nodes") or 0),
            seconds=seconds,
        )

    def analyse(self, fens: list[str], nodes: int) -> list[PositionResult]:
        """Analyse positions at Limit(nodes=N), in input order."""
        n = len(self.engines)
        chunks = [list(range(i, len(fens), n)) for i in range(n)]

        def work(worker: int) -> list[tuple[int, PositionResult]]:
            engine = self.engines[worker]
            return [(i, self._analyse_one(engine, fens[i], nodes)) for i in chunks[worker]]

        results: list[PositionResult | None] = [None] * len(fens)
        for part in self.executor.map(work, range(n)):
            for i, r in part:
                results[i] = r
        return results  # type: ignore[return-value]


def nice_hint() -> None:
    try:
        niceness = os.getpriority(os.PRIO_PROCESS, 0)
    except (AttributeError, OSError):
        return
    if niceness <= 0:
        print(
            "hint: not niced; to keep the machine usable run\n"
            "  nice -n 10 uv run python explore/engine-benchmark/bench.py"
        )


def fmt_duration(seconds: float) -> str:
    m, s = divmod(round(seconds), 60)
    return f"{m}m{s:02d}s" if m else f"{s}s"


def project_seconds(games: list[Game], node_limits: list[int], nps: float, workers: int) -> float:
    """Wall time for all games at all N, given per-engine nodes/s."""
    positions = sum(len(g.fens) for g in games)
    return positions * sum(node_limits) / nps / workers


def warm_up(pool: EnginePool, games: list[Game], largest: int) -> float:
    """Analyse a few positions at the largest N; return measured nodes/s per engine."""
    fens = [f for g in games for f in g.fens][:WARMUP_POSITIONS]
    print(f"warm-up: {len(fens)} positions at {largest:,} nodes ...", flush=True)
    results = pool.analyse(fens, largest)
    total_nodes = sum(r.nodes or largest for r in results)
    total_s = sum(r.seconds for r in results)
    nps = total_nodes / total_s if total_s > 0 else float("inf")
    print(f"warm-up: {nps:,.0f} nodes/s per engine")
    return nps


def confirm(
    games: list[Game], node_limits: list[int], nps: float, workers: int, assume_yes: bool
) -> tuple[list[Game], list[int]] | None:
    """Print the projection and ask; return the (possibly reduced) plan or None to quit."""
    while True:
        positions = sum(len(g.fens) for g in games)
        est = project_seconds(games, node_limits, nps, workers)
        limits = ", ".join(f"{n:,}" for n in node_limits)
        print(
            f"plan: {len(games)} games, {positions} positions, N = {limits}, "
            f"{workers} workers -> projected {fmt_duration(est)}"
        )
        if assume_yes:
            return games, node_limits
        options = "[c]ontinue, [q]uit"
        if est > CONFIRM_OVER_S:
            print(f"this is over {fmt_duration(CONFIRM_OVER_S)}.")
            if len(games) > 3:
                options = "[3] games only, " + options
            if len(node_limits) > 1:
                options = f"[s]kip {node_limits[-1]:,}, " + options
        try:
            answer = input(f"{options}? ").strip().lower()
        except EOFError:
            answer = "q"
        if answer in ("c", ""):
            return games, node_limits
        if answer == "q":
            return None
        if answer == "3" and len(games) > 3:
            games = games[:3]
        elif answer == "s" and len(node_limits) > 1:
            node_limits = node_limits[:-1]
        else:
            print("unknown answer")


def run(pool: EnginePool, games: list[Game], node_limits: list[int]) -> None:
    """Analyse every game at every N; one JSON line per game and N in RESULTS_PATH.

    The file is started afresh for each run and flushed after every line, so an
    interrupted run leaves complete lines for what finished.
    """
    with RESULTS_PATH.open("w", encoding="utf-8") as out:
        for game in games:
            for nodes in node_limits:
                start = time.perf_counter()
                results = pool.analyse(game.fens, nodes)
                seconds = time.perf_counter() - start
                engine_seconds = sum(r.seconds for r in results)
                record = {
                    "game_id": game.id,
                    "nodes": nodes,
                    "positions": len(results),
                    "seconds": round(seconds, 3),
                    "engine_seconds": round(engine_seconds, 3),
                    "workers": len(pool.engines),
                    "results": [
                        {
                            "fen": r.fen,
                            "best_move": r.best_move,
                            "score_1st": r.score_1st,
                            "score_2nd": r.score_2nd,
                            "nodes": r.nodes,
                            "seconds": round(r.seconds, 4),
                        }
                        for r in results
                    ],
                }
                out.write(json.dumps(record) + "\n")
                out.flush()
                per_pos = engine_seconds / len(results) if results else 0.0
                print(
                    f"game {game.id}  N={nodes:>9,}  {len(results)} positions  "
                    f"{seconds:7.1f}s  ({per_pos:.3f} s/position per engine)",
                    flush=True,
                )


@dataclass
class NodeStats:
    nodes: int
    games: int
    positions: int
    s_per_position: float
    s_per_game: float
    agreement: float | None
    median_gap_diff: float | None


def load_results(path: Path) -> dict[tuple[str, int], dict]:
    """Records keyed by (game id, N); a truncated last line is skipped."""
    records: dict[tuple[str, int], dict] = {}
    if not path.exists():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        records[(rec["game_id"], rec["nodes"])] = rec
    return records


def _gap(pos: dict) -> int | None:
    if pos["score_1st"] is None or pos["score_2nd"] is None:
        return None
    return pos["score_1st"] - pos["score_2nd"]


def node_stats(records: dict[tuple[str, int], dict]) -> list[NodeStats]:
    """Per N: timing (single-engine seconds) and agreement with the largest N."""
    node_limits = sorted({n for _, n in records})
    ref_n = node_limits[-1]
    stats = []
    for n in node_limits:
        recs = [r for (_, rn), r in records.items() if rn == n]
        positions = sum(r["positions"] for r in recs)
        engine_s = sum(r["engine_seconds"] for r in recs)
        agree = compared = 0
        gap_diffs: list[int] = []
        for r in recs:
            ref = records.get((r["game_id"], ref_n))
            if ref is None:
                continue
            for pos, ref_pos in zip(r["results"], ref["results"], strict=False):
                if pos["fen"] != ref_pos["fen"]:
                    continue
                compared += 1
                agree += pos["best_move"] == ref_pos["best_move"]
                g, rg = _gap(pos), _gap(ref_pos)
                if g is not None and rg is not None:
                    gap_diffs.append(abs(g - rg))
        stats.append(
            NodeStats(
                nodes=n,
                games=len(recs),
                positions=positions,
                s_per_position=engine_s / positions if positions else 0.0,
                s_per_game=engine_s / len(recs) if recs else 0.0,
                agreement=agree / compared if compared else None,
                median_gap_diff=statistics.median(gap_diffs) if gap_diffs else None,
            )
        )
    return stats


def recent_rapid_games(days: int = WINDOW_DAYS) -> int | None:
    """Rapid games played in the last `days` days, or None when the database is unavailable."""
    try:
        settings = load_settings()
        conn = connect(settings.db_path)
    except Exception as exc:  # noqa: BLE001 - the report still works without it
        print(f"note: no projection, cannot open the database ({exc})", file=sys.stderr)
        return None
    try:
        migrate(conn)
        row = conn.execute(
            "SELECT COUNT(*) FROM games WHERE time_class = 'rapid' AND "
            "substr(COALESCE(played_at, datetime(end_time, 'unixepoch')), 1, 10) "
            ">= date('now', ?)",
            (f"-{days} days",),
        ).fetchone()
        return int(row[0])
    finally:
        conn.close()


def suggestion(stats: list[NodeStats], recent: int) -> str:
    """Smallest N with enough agreement whose last-month projection fits the budget."""
    ref_n = stats[-1].nodes
    good = [s for s in stats if s.nodes == ref_n or (s.agreement or 0.0) >= AGREEMENT_MIN]
    for s in good:
        if recent * s.s_per_game / BUDGET_WORKERS <= BUDGET_S:
            return (
                f"suggestion: N={s.nodes:,} (agreement {_pct(s.agreement)} vs {ref_n:,}, "
                f"last {WINDOW_DAYS} days in {fmt_duration(recent * s.s_per_game / BUDGET_WORKERS)} "
                f"at {BUDGET_WORKERS} workers)"
            )
    s = good[0]
    per_day = recent / WINDOW_DAYS
    days = (
        int(BUDGET_S * BUDGET_WORKERS / (s.s_per_game * per_day)) if per_day and s.s_per_game else 0
    )
    return (
        f"suggestion: no N fits {fmt_duration(BUDGET_S)} for the last {WINDOW_DAYS} days at "
        f"{BUDGET_WORKERS} workers; use N={s.nodes:,} with a narrower first batch "
        f"(last {max(days, 1)} days)"
    )


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x * 100:.0f}%"


def report(path: Path = RESULTS_PATH) -> int:
    records = load_results(path)
    if not records:
        print(f"error: no results in {path}; run the benchmark first", file=sys.stderr)
        return 1
    stats = node_stats(records)
    ref_n = stats[-1].nodes
    print(f"\nresults: {path} (reference N={ref_n:,})")
    print(
        f"{'N':>10}  {'games':>5}  {'positions':>9}  {'s/position':>10}  {'s/game':>8}  "
        f"{'agree':>6}  {'median gap diff':>15}"
    )
    for s in stats:
        gap = "-" if s.median_gap_diff is None else f"{s.median_gap_diff:.0f} cp"
        print(
            f"{s.nodes:>10,}  {s.games:>5}  {s.positions:>9}  {s.s_per_position:>10.3f}  "
            f"{s.s_per_game:>7.1f}s  {_pct(s.agreement):>6}  {gap:>15}"
        )
    print("(seconds are single-engine time; agreement and gap are against the reference N)")

    recent = recent_rapid_games()
    if recent is None:
        return 0
    print(f"\nprojection: {recent} rapid games in the last {WINDOW_DAYS} days")
    print(
        f"{'N':>10}  "
        + "  ".join(f"{f'{w} worker' + ('s' if w > 1 else ''):>10}" for w in PROJECTION_WORKERS)
    )
    for s in stats:
        cells = "  ".join(
            f"{fmt_duration(recent * s.s_per_game / w):>10}" for w in PROJECTION_WORKERS
        )
        print(f"{s.nodes:>10,}  {cells}")
    print()
    if recent == 0:
        print(f"suggestion: none, no rapid games in the last {WINDOW_DAYS} days to project")
    else:
        print(suggestion(stats, recent))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.report:
        return report()

    settings = load_settings()
    conn = connect(settings.db_path)
    try:
        migrate(conn)
        games = [g for g in load_games(conn, args.games) if g.fens]
    finally:
        conn.close()
    if not games:
        print(
            "error: no rapid games in the database; run `chess-tutor sync` first", file=sys.stderr
        )
        return 1
    if len(games) < args.games:
        print(f"note: only {len(games)} rapid games found (asked for {args.games})")

    error = check_stockfish(settings.stockfish_path)
    if error:
        print(error, file=sys.stderr)
        return 1

    nice_hint()
    with EnginePool(settings.stockfish_path, args.workers) as pool:
        nps = warm_up(pool, games, args.nodes[-1])
        plan = confirm(games, args.nodes, nps, args.workers, args.yes)
        if plan is None:
            print("stopped")
            return 0
        games, node_limits = plan
        try:
            run(pool, games, node_limits)
        except KeyboardInterrupt:
            print("\ninterrupted; stopping the engines, keeping the finished results")
    return report()


if __name__ == "__main__":
    sys.exit(main())
