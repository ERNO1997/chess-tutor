"""Chess.com public API client: polite, sequential, with retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Self

import httpx

API_BASE = "https://api.chess.com/pub"
RETRY_WAITS = (2.0, 4.0, 8.0)
MAX_RETRY_AFTER = 60.0
TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class FetchError(Exception):
    """A request failed for good (non-retryable status or retries exhausted)."""


class UnknownUserError(FetchError):
    """The archive list answered 404: the username does not exist."""

    def __init__(self, username: str) -> None:
        super().__init__(f"unknown Chess.com user: {username}")
        self.username = username


def _package_version() -> str:
    try:
        return version("chess-tutor")
    except PackageNotFoundError:
        return "0.0.0"


def user_agent(contact: str = "") -> str:
    ua = f"chess-tutor/{_package_version()}"
    return f"{ua} (+{contact})" if contact else ua


class ChessComClient:
    def __init__(
        self,
        username: str,
        contact: str = "",
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.username = username
        self._sleep = sleep
        self._http = httpx.Client(
            transport=transport,
            timeout=TIMEOUT,
            headers={"User-Agent": user_agent(contact)},
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def archives(self) -> list[str]:
        """Monthly archive URLs, newest first."""
        url = f"{API_BASE}/player/{self.username.lower()}/games/archives"
        response = self._get(url, not_found=lambda: UnknownUserError(self.username))
        return list(reversed(response.json().get("archives", [])))

    def month(self, url: str) -> list[dict[str, Any]]:
        """The `games` list of one monthly archive."""
        return self._get(url).json().get("games", [])

    def _get(self, url: str, not_found: Callable[[], Exception] | None = None) -> httpx.Response:
        attempts = len(RETRY_WAITS) + 1
        for attempt in range(attempts):
            last = attempt == attempts - 1
            try:
                response = self._http.get(url)
            except httpx.TransportError as exc:
                if last:
                    raise FetchError(f"GET {url} failed: {exc}") from exc
                self._sleep(RETRY_WAITS[attempt])
                continue
            status = response.status_code
            if status < 400:
                return response
            if status == 404 and not_found is not None:
                raise not_found()
            if status != 429 and status < 500:
                raise FetchError(f"GET {url} answered {status}")
            if last:
                raise FetchError(f"GET {url} answered {status} after {attempts} attempts")
            self._sleep(self._wait(response, attempt))
        raise AssertionError("unreachable")

    @staticmethod
    def _wait(response: httpx.Response, attempt: int) -> float:
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "")
            try:
                return min(float(retry_after), MAX_RETRY_AFTER)
            except ValueError:
                pass
        return RETRY_WAITS[attempt]
