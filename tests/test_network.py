"""Internet connection lost: downloads wait for it instead of failing."""

import socket
import threading
import time

import pytest
import requests

from src import throttle
from src.downloader import download_utils


class _Log:  # pylint: disable=too-few-public-methods
    def __init__(self):
        self.events = []

    def update_log(self, event, details):
        self.events.append((event, details))


class _Response:  # pylint: disable=too-few-public-methods
    headers = {"content-length": "3"}
    _content = b""

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):  # pylint: disable=unused-argument
        yield b"abc"


class _FlakySession:  # pylint: disable=too-few-public-methods
    """Fails with a connection error until 'online' becomes True."""

    def __init__(self, state):
        self.state = state
        self.calls = 0

    def get(self, *_args, **_kwargs):
        self.calls += 1
        if not self.state["online"]:
            raise requests.ConnectionError("network is unreachable")
        return _Response()


@pytest.fixture(name="state")
def fixture_state(monkeypatch):
    state = {"online": True}
    monkeypatch.setattr(throttle, "internet_available", lambda timeout=3.0: state["online"])
    monkeypatch.setattr(throttle, "NETWORK_CHECK_INTERVAL", 0.05)
    yield state
    throttle._online.set()  # pylint: disable=protected-access


def test_outage_waits_and_does_not_use_up_the_attempts(state):
    state["online"] = False
    session = _FlakySession(state)
    events = []
    throttle.add_network_listener(events.append)
    before = throttle.network_outages()
    threading.Timer(0.3, lambda: state.update(online=True)).start()
    started = time.monotonic()
    response = download_utils._fetch_with_retries_single(  # pylint: disable=protected-access
        session, "https://example.org/x.jpg", _Log(), retries=1)
    assert response is not None and response._content == b"abc"  # pylint: disable=protected-access
    assert time.monotonic() - started >= 0.25
    assert throttle.network_outages() == before + 1
    assert events[-2:] == [False, True]
    assert throttle.is_online()


def test_real_error_with_internet_working_is_not_an_outage(state):
    assert state["online"]
    before = throttle.network_outages()
    assert throttle.wait_if_offline(requests.ConnectionError("refused")) is False
    assert throttle.network_outages() == before


def test_gallery_is_checked_again_after_an_outage(monkeypatch):
    from src.downloader.album_downloader import AlbumDownloader

    album = AlbumDownloader.__new__(AlbumDownloader)
    album.clean_album_name = album.album_name = "A"
    album.live_manager = _Log()
    album._processed_images_lock = threading.Lock()  # pylint: disable=protected-access
    album._processed_images_count = 7  # pylint: disable=protected-access
    passes = []
    outages = {"n": 0}
    monkeypatch.setattr(throttle, "network_outages", lambda: outages["n"])

    def download_pages():
        passes.append(len(passes))
        if len(passes) == 1:
            outages["n"] += 1  # the connection dropped during the first pass
            return ["https://e-hentai.org/s/abc/1-5"]
        return []

    album._download_pages = download_pages  # pylint: disable=protected-access
    album._skip_if_archived = lambda: False  # pylint: disable=protected-access
    album._complete_album = lambda failed: failed  # pylint: disable=protected-access
    assert not album.download_album()
    assert passes == [0, 1]
    assert any(event == "Connection check" for event, _ in album.live_manager.events)


@pytest.mark.parametrize("message, reason, gone", [
    ("HTTPSConnectionPool(host='x', port=443): Max retries exceeded (Caused by NameResolutionError(...))",
     "domain name not found (DNS)", True),
    ("Failed to establish a new connection: [Errno 111] Connection refused", "connection refused", True),
    ("Connection to x timed out. (connect timeout=30)", "connection timed out", False),
    ("Failed to establish a new connection: [Errno 101] Network is unreachable", "network unreachable", False),
])
def test_connection_errors_are_described(message, reason, gone):
    assert throttle.describe_connection_error(requests.ConnectionError(message)) == (reason, gone)


def test_no_ipv6_route_means_ipv4_only(monkeypatch):
    import urllib3.util.connection as urllib3_connection

    monkeypatch.setattr(urllib3_connection, "HAS_IPV6", True)
    monkeypatch.setattr(urllib3_connection, "_ehd_has_ipv6", True, raising=False)
    monkeypatch.setattr(throttle, "ipv6_route_available", lambda: False)
    assert throttle.configure_ip_family() is False
    assert urllib3_connection.allowed_gai_family() == socket.AF_INET
    monkeypatch.setattr(throttle, "ipv6_route_available", lambda: True)
    assert throttle.configure_ip_family() is True
    assert urllib3_connection.allowed_gai_family() == socket.AF_UNSPEC


def test_system_without_ipv6_is_never_switched_on(monkeypatch):
    import urllib3.util.connection as urllib3_connection

    monkeypatch.setattr(urllib3_connection, "HAS_IPV6", False)
    monkeypatch.setattr(urllib3_connection, "_ehd_has_ipv6", False, raising=False)
    monkeypatch.setattr(throttle, "ipv6_route_available", lambda: True)
    assert throttle.configure_ip_family() is False


def test_hitomi_timeout_waits_and_tries_again(monkeypatch, state):
    from src import hitomi

    assert state["online"]
    waits = []
    monkeypatch.setattr(throttle, "sleep", waits.append)
    monkeypatch.setattr(throttle, "wait_turn", lambda site=None: None)
    monkeypatch.setattr(throttle, "wait_while_banned", lambda site=None: None)
    monkeypatch.setattr(hitomi, "_wait_data_slot", lambda: None)

    class _Ok:  # pylint: disable=too-few-public-methods
        status_code = 200

    answers = iter([requests.ConnectTimeout("Connection to ltn.x timed out. (connect timeout=30)"), _Ok()])

    def fake_get(*_args, **_kwargs):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    session = requests.Session()
    monkeypatch.setattr(session, "get", fake_get)
    assert hitomi.fetch(session, "https://ltn.x/galleries/1.js").status_code == 200
    assert waits == [15]  # NETWORK_RETRY_DELAYS[0], not the short 2-4 s backoff


def test_hitomi_gives_up_with_a_readable_reason(monkeypatch, state):
    from src import hitomi

    assert state["online"]
    monkeypatch.setattr(throttle, "sleep", lambda seconds: None)
    monkeypatch.setattr(throttle, "wait_turn", lambda site=None: None)
    monkeypatch.setattr(throttle, "wait_while_banned", lambda site=None: None)
    monkeypatch.setattr(hitomi, "_wait_data_slot", lambda: None)
    session = requests.Session()

    def fake_get(*_args, **_kwargs):
        raise requests.ConnectionError("[Errno 101] Network is unreachable")

    monkeypatch.setattr(session, "get", fake_get)
    with pytest.raises(RuntimeError, match="connection problem: network unreachable$"):
        hitomi.fetch(session, "https://ltn.x/galleries/1.js")


def test_short_problem_for_network_failures():
    from src.cli.downloader import short_problem

    assert short_problem("Error reading hitomi gallery 1: Error fetching x: connection problem: "
                         "connection timed out") == "site not reachable (network)"
    assert short_problem("Reason: gallery 1 does not exist or was removed from hitomi (HTTP 404).") \
        == "gallery removed or unavailable"
