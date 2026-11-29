"""A long stretch shows time passing: past an hour and a half at the same thing the
pre-read says how long she has been at it and asks for one concrete change, never a
switch; a moment with no estimate is asked for one, and `continue` can give it; a
mood unchanged for hours is named. An ordinary moment is looked at again after two
hours, not three."""

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

import companion_config as cc
import companion_day
import companion_preread as preread
import companion_presence as presence

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
START = dt.datetime(2026, 10, 21, 12, 0, tzinfo=UTC)


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        quiet_start="23:00",
        quiet_end="07:00",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    presence.update_wardrobe(
        c, [{"id": "tee", "description": "green tee", "use": "everyday"}]
    )
    return c


def begin(c, at=START, mood="content", activity="gluing a model ship"):
    presence.update(
        c,
        {
            "previous_id": (presence.current(c) or {}).get("id"),
            "outfit": ["tee"],
            "location": "the desk at home",
            "activity": activity,
            "mood": mood,
            "text": "Hull first.",
            "transition": "Cleared the desk.",
            "activity_change": "transition",
        },
        at,
    )


def later(minutes):
    return START + dt.timedelta(minutes=minutes)


def test_a_long_moment_says_how_long_and_asks_for_one_change(companion):
    begin(companion)
    assert "At this for" not in preread.stretch_line(companion, later(60))
    line = preread.stretch_line(companion, later(100))
    assert "At this for 1 h 40 min now (since 12:00)" in line
    assert "let one concrete thing be different" in line
    assert "how far along it is, the light, a stretch, a refill, or stopping" in line
    assert "Staying with it is fine." in line
    assert line in preread.preread(companion, later(100), job="pulse")
    assert line in preread.preread(companion, later(100), job="autonomy")


def test_a_moment_without_an_estimate_is_asked_for_one(companion):
    begin(companion)
    assert "--duration N" in preread.stretch_line(companion, later(100))
    presence.continue_scene(companion, "Mast on.", now=later(100), more=30)
    state = presence.current(companion)["state"]
    assert state["duration_minutes"] == 130
    assert "--duration N" not in preread.stretch_line(companion, later(105))


def test_the_command_line_takes_how_much_longer(companion):
    began = dt.datetime.now(UTC) - dt.timedelta(minutes=100)
    begin(companion, at=began)
    done = subprocess.run(
        [
            sys.executable,
            str(ROOT / "kit/scripts/companion_presence.py"),
            "--home",
            str(companion.home),
            "continue",
            "--text",
            "Rigging next.",
            "--duration",
            "30",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["written"] is True
    assert 129 <= presence.current(companion)["state"]["duration_minutes"] <= 131


def test_a_mood_that_has_not_moved_for_hours_is_named(companion):
    begin(companion)
    begin(companion, at=later(120), activity="sanding the deck")
    assert preread.stretch_line(companion, later(150)) == ""
    line = preread.stretch_line(companion, later(190))
    assert "Your mood has read the same since 12:00" in line
    assert "At this for" not in line
    begin(companion, at=later(200), mood="pleased with the hull")
    assert preread.stretch_line(companion, later(210)) == ""


def test_asleep_is_left_alone(companion):
    begin(companion)
    presence.continue_scene(companion, "Dozed off.", asleep=True, now=later(30))
    assert preread.stretch_line(companion, later(300)) == ""


def test_an_ordinary_moment_is_looked_at_after_two_hours(companion):
    begin(companion)
    first = preread.fingerprint(companion, later(10))
    assert first == preread.fingerprint(companion, later(110))
    assert first != preread.fingerprint(companion, later(125))
    told = companion_day.render(presence.current(companion)["state"], later(125))
    assert "RUNNING LONG: 125 minutes in, with no estimate" in told
    assert "carry on and say how much longer" in told
