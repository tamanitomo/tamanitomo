"""Her private notebook of wishes and frictions, and a light invitation to set a few
facts of her past before her birthday."""

import datetime as dt
import json
import pathlib

import pytest

import companion_canon as canon
import companion_config as cc
import companion_life as life
import companion_preread as preread
import companion_story as story
import companion_wishes as wishes

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC)
ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
        birthdate="2001-11-12",
        relationship_started="2026-05-02",
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.soul_dir.mkdir(parents=True, exist_ok=True)
    c.save()
    return c


# --- wishes -------------------------------------------------------------------
def test_a_wish_and_a_friction_are_kept_and_closed(companion):
    a = wishes.add(companion, "wish", "a window seat somewhere with a view", NOW)
    b = wishes.add(companion, "friction", "the kettle takes forever", NOW)
    assert a["written"] and b["written"]
    assert (
        wishes.add(companion, "wish", "A window seat somewhere with a view", NOW)[
            "already"
        ]
        == a["entry"]["id"]
    )
    wishes.close(companion, b["entry"]["id"], "done", "new kettle", NOW)
    assert [r["id"] for r in wishes.entries(companion)] == [a["entry"]["id"]]
    rows = [
        json.loads(x)
        for x in wishes.path_for(companion).read_text(encoding="utf-8").splitlines()
    ]
    assert {r["kind"] for r in rows} == {"wish", "friction", "wish_update"}
    with pytest.raises(ValueError):
        wishes.add(companion, "complaint", "x", NOW)


def test_the_notebook_is_in_the_window_preread_only(companion):
    wishes.add(companion, "wish", "a window seat somewhere with a view", NOW)
    assert "window seat" in preread.preread(companion, NOW, job="window")
    assert "window seat" not in preread.preread(companion, NOW, job="autonomy")
    assert "window seat" not in preread.preread(companion, NOW, job="pulse")


def test_the_notebook_never_reaches_chat_context():
    source = (ROOT / "kit/scripts/companion_context.py").read_text(encoding="utf-8")
    assert "companion_wishes" not in source


# --- backstory ----------------------------------------------------------------
def test_the_invitation_runs_from_three_weeks_to_ten_days_before(companion):
    line = story.backstory_invitation(companion, NOW, "window")  # 19 days out
    assert "before May 2026" in line and "companion_canon.py" in line
    assert "real ones are not" in line
    assert story.backstory_invitation(companion, NOW, "autonomy") == ""
    assert story.backstory_invitation(companion, NOW, "pulse") == ""
    late = NOW + dt.timedelta(days=10)  # 9 days out
    assert story.backstory_invitation(companion, late, "window") == ""
    early = NOW - dt.timedelta(days=5)  # 24 days out
    assert story.backstory_invitation(companion, early, "window") == ""


def test_the_invitation_stops_once_a_handful_are_set(companion):
    for i, topic in enumerate(("hometown", "family", "school", "first job", "a pet")):
        canon.add(companion, {"topic": topic, "statement": f"fact {i}"}, NOW)
        if i == 0:
            assert "hometown" in story.backstory_invitation(companion, NOW, "window")
    assert story.backstory_invitation(companion, NOW, "window") == ""


def test_a_broken_invitation_costs_only_its_line(companion, monkeypatch):
    monkeypatch.setattr(story, "backstory_invitation", lambda *a, **k: 1 / 0)
    assert "[Local time:" in preread.preread(companion, NOW, job="window")
