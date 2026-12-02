import httpx
import pytest

from chess_tutor.sync.client import ChessComClient, FetchError, UnknownUserError

ARCHIVES = "https://api.chess.com/pub/player/me/games/archives"
MONTH = "https://api.chess.com/pub/player/me/games/2026/12"


def make_client(responses, contact=""):
    """Client whose transport answers from `responses` in order and records requests."""
    seen, waits = [], []
    queue = list(responses)

    def handler(request):
        seen.append(request)
        return queue.pop(0)

    client = ChessComClient(
        "Me", contact, transport=httpx.MockTransport(handler), sleep=waits.append
    )
    return client, seen, waits


def ok(json):
    return httpx.Response(200, json=json)


def test_user_agent_with_contact():
    client, seen, _ = make_client([ok({"games": []})], contact="me@example.com")
    client.month(MONTH)
    assert seen[0].headers["User-Agent"] == "chess-tutor/0.1.0 (+me@example.com)"


def test_user_agent_without_contact():
    client, seen, _ = make_client([ok({"games": []})])
    client.month(MONTH)
    assert seen[0].headers["User-Agent"] == "chess-tutor/0.1.0"


def test_archives_newest_first():
    urls = [f"https://api.chess.com/pub/player/me/games/2026/{m}" for m in ("10", "11", "12")]
    client, seen, _ = make_client([ok({"archives": urls})])
    assert client.archives() == list(reversed(urls))
    assert str(seen[0].url) == ARCHIVES


def test_month_returns_games():
    client, _, _ = make_client([ok({"games": [{"uuid": "a"}]})])
    assert client.month(MONTH) == [{"uuid": "a"}]


def test_archive_404_is_unknown_user():
    client, _, waits = make_client([httpx.Response(404)])
    with pytest.raises(UnknownUserError, match="unknown Chess.com user: Me"):
        client.archives()
    assert waits == []


def test_429_then_200_waits_once():
    client, _, waits = make_client([httpx.Response(429), ok({"games": [{"uuid": "a"}]})])
    assert client.month(MONTH) == [{"uuid": "a"}]
    assert waits == [2]


def test_503_four_times_raises_after_backoff():
    client, seen, waits = make_client([httpx.Response(503)] * 4)
    with pytest.raises(FetchError):
        client.month(MONTH)
    assert len(seen) == 4
    assert waits == [2, 4, 8]


def test_retry_after_is_honoured():
    client, _, waits = make_client(
        [httpx.Response(429, headers={"Retry-After": "5"}), ok({"games": []})]
    )
    client.month(MONTH)
    assert waits == [5]


def test_retry_after_is_capped():
    client, _, waits = make_client(
        [httpx.Response(429, headers={"Retry-After": "600"}), ok({"games": []})]
    )
    client.month(MONTH)
    assert waits == [60]


def test_transport_error_is_retried():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("timeout", request=request)
        return ok({"games": []})

    waits = []
    client = ChessComClient("me", transport=httpx.MockTransport(handler), sleep=waits.append)
    assert client.month(MONTH) == []
    assert waits == [2]


def test_400_is_not_retried():
    client, seen, waits = make_client([httpx.Response(400)])
    with pytest.raises(FetchError):
        client.month(MONTH)
    assert len(seen) == 1
    assert waits == []
