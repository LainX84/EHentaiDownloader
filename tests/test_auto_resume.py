"""Web engine: a batch cut off by a container restart starts again by itself."""

import json
import time

import pytest

from src import config, file_utils
from src.web import engine as engine_mod

LINK = "https://e-hentai.org/g/1234567/abcdef1234/"


@pytest.fixture(name="make_engine")
def _make_engine(tmp_path, monkeypatch):
    """Build an Engine on a temporary config folder; start_batch only records its calls."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "URLS_FILE", str(tmp_path / "URLs.txt"))
    monkeypatch.setattr(config, "FAILED_URLS_FILE", str(tmp_path / "failed_downloads.txt"))
    monkeypatch.setattr(config, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(config, "SESSION_LOG", str(tmp_path / "session.log"))
    monkeypatch.setattr(file_utils, "SESSION_LOG", str(tmp_path / "session.log"))
    monkeypatch.setattr(engine_mod, "AUTO_RESUME_DELAY", 0.05)
    calls = []
    monkeypatch.setattr(engine_mod.Engine, "start_batch",
                        lambda self, remove_duplicates=False, auto=False: calls.append(auto))

    def build(settings: dict, links: str = LINK + "\n"):
        (tmp_path / "settings.json").write_text(json.dumps({"check_updates": False, **settings}),
                                                encoding="utf-8")
        (tmp_path / "URLs.txt").write_text(links, encoding="utf-8")
        eng = engine_mod.Engine(tmp_path, tmp_path)
        time.sleep(0.3)  # timer + dispatcher
        return eng, calls

    return build


def test_interrupted_batch_resumes(make_engine):
    eng, calls = make_engine({"batch_running": True})
    assert calls == [True]
    assert eng.settings["auto_resume_count"] == 1


def test_no_resume_without_interrupted_batch(make_engine):
    _, calls = make_engine({"batch_running": False})
    assert not calls


def test_no_resume_with_empty_list(make_engine):
    eng, calls = make_engine({"batch_running": True}, links="")
    assert not calls
    assert eng.settings["batch_running"] is False


def test_gives_up_after_too_many_restarts(make_engine):
    eng, calls = make_engine({"batch_running": True, "auto_resume_count": engine_mod.AUTO_RESUME_MAX})
    assert not calls
    assert eng.settings["batch_running"] is False
    assert eng.settings["auto_resume_count"] == 0
