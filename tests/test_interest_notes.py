"""Her own notes on her interests carry the day she wrote them and stop steering
after a week; a closed one is not offered as continuing."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_life as life
import companion_preread as preread

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    return c


def note(c, title, text, days_ago=None):
    idea = {"title": title, "note": text}
    if days_ago is not None:
        idea["noted_on"] = (NOW - dt.timedelta(days=days_ago)).date().isoformat()
    return life.add_idea(c.life, idea)["id"]


def test_a_fresh_note_shows_with_its_day(companion):
    ident = note(companion, "Pressed flowers", "two more sheets this week", 1)
    text = preread.day_ideas(companion, NOW)
    assert (
        f"- {ident}: Pressed flowers — two more sheets this week (noted Mon 19 Oct)"
        in text
    )


def test_an_old_or_undated_note_shows_the_title_alone(companion):
    old = note(companion, "The lighthouse book", "not bought yet; do not pretend", 8)
    undated = note(companion, "Sourdough starter", "feed it at nine")
    text = preread.day_ideas(companion, NOW)
    assert f"- {old}: The lighthouse book\n" in text + "\n"
    assert "not bought yet" not in text
    assert f"- {undated}: Sourdough starter" in text and "feed it at nine" not in text


def test_a_closed_interest_is_not_continuing(companion):
    closed = note(
        companion, "Autumn colour study", "Closed: proof checked, stays as it is", 1
    )
    kept = note(companion, "Night sky sketches", "the moon at ten", 0)
    text = preread.day_ideas(companion, NOW)
    assert closed not in text
    assert kept in text


def test_the_command_dates_a_note(companion, tmp_path):
    life.add_idea(
        companion.life,
        {"title": "Kite", "note": "buy string", "noted_on": "2026-10-19"},
    )
    saved = json.loads((companion.life / life.IDEAS_FILE).read_text(encoding="utf-8"))[
        "added"
    ][-1]
    assert saved["noted_on"] == "2026-10-19"
    life.add_idea(companion.life, {"title": "Kite"})
    saved = json.loads((companion.life / life.IDEAS_FILE).read_text(encoding="utf-8"))[
        "added"
    ][-1]
    assert "noted_on" not in saved


def test_a_closed_idea_is_not_offered_as_todays_idea(companion):
    closed = note(companion, "Autumn colour study", "Closed: proof checked", 1)
    assert closed not in {x["id"] for x in life.palette(companion.life)}
    note(companion, "Autumn colour study", "a second study, in winter light", 0)
    assert closed in {x["id"] for x in life.palette(companion.life)}
