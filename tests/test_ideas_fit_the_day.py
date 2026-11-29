"""Today's ideas fit how today is: on a low-energy day nothing effortful is offered;
in rain or cold nothing plainly outdoors unless she is dressed for it, while ideas
made for that weather stay. The weather and the dressed-for-it reading are the ones
"Suits the weather now" uses; anything unknown offers ideas as before."""

import datetime as dt
import json
from unittest.mock import patch

import pytest

import companion_config as cc
import companion_life as life
import companion_needs
import companion_preread as preread
import companion_presence as presence

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 11, 18, 14, 0, tzinfo=UTC)
ALL = 500  # more than the palette holds: every idea that fits is returned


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
    presence.update_wardrobe(
        c,
        [
            {"id": "tee", "description": "thin cotton tee", "use": "everyday"},
            {"id": "mac", "description": "rain jacket", "use": "wet days"},
            {"id": "jumper", "description": "wool sweater", "use": "cold days"},
        ],
    )
    return c


def wear(c, outfit):
    presence.update(
        c,
        {
            "previous_id": (presence.current(c) or {}).get("id"),
            "outfit": outfit,
            "location": "the front room",
            "activity": "tidying the shelves",
            "mood": "fine",
            "text": "Books back in order.",
            "transition": "Got up to tidy.",
            "activity_change": "transition",
        },
        NOW - dt.timedelta(minutes=30),
    )


def weather(c, feels, desc):
    folder = c.soul_dir / "ambient"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "weather.json").write_text(
        json.dumps(
            {
                "temp_c": str(feels + 2),
                "description": desc,
                "checked_at": NOW.isoformat(),
            }
        ),
        encoding="utf-8",
    )
    (folder / "weather.md").write_text(
        f"Robinton: {desc}, {feels + 2}°C (feels like {feels}°C).\nToday 3-9°C.\n",
        encoding="utf-8",
    )


def offered(c, **conditions):
    return {
        x["id"]: x
        for x in life.suggest(c.life, NOW.date(), ALL, NOW, conditions=conditions)[
            "suggestions"
        ]
    }


def outdoors(c, ids):
    rows = {x["id"]: x for x in life.palette(c.life)}
    return {
        i
        for i in ids
        if rows[i].get("setting") in life.OUTDOOR_SETTINGS
        or set(rows[i].get("tags") or []) & life.OUTDOOR_TAGS
    }


def test_a_low_energy_day_offers_nothing_effortful(companion):
    usual = offered(companion)
    tired = offered(companion, low_energy=True)
    effort = {x["id"]: x.get("energy") for x in life.palette(companion.life)}
    assert any(effort[i] == "high" for i in usual)
    assert tired and not any(effort[i] == "high" for i in tired)
    assert set(tired) < set(usual)


def test_rain_keeps_plain_outdoor_ideas_away_unless_dressed_for_it(companion):
    wet = offered(companion, wet=True, cool=True)
    assert "long-river-walk" not in wet and "sunrise-walk" not in wet
    assert "rain-walk" in wet, "made for the weather"
    assert outdoors(companion, wet) <= {
        "rain-walk",
        "coast-day",
        "cold-morning-run",
        "frost-walk",
    }
    dressed = offered(companion, wet=True, cool=True, dressed=True)
    assert "long-river-walk" in dressed and "sunrise-walk" in dressed


def test_cold_keeps_the_ideas_made_for_it(companion):
    cold = offered(companion, cold=True, cool=True)
    assert "frost-walk" in cold and "holiday-lights" in cold
    assert "long-river-walk" not in cold and "swim-outdoors" not in cold
    dressed = offered(companion, cold=True, cool=True, dressed=True)
    assert "long-river-walk" in dressed and "swim-outdoors" not in dressed


def test_todays_ideas_follow_the_weather_and_what_she_has_on(companion):
    weather(companion, 4, "light rain")
    wear(companion, ["tee"])
    assert preread.idea_conditions(companion, NOW) == {
        "wet": True,
        "cold": True,
        "cool": True,
        "dressed": False,
    }
    text = preread.day_ideas(companion, NOW)
    assert "nothing plainly outdoors unless you dress for it" in text
    known = {x["id"] for x in life.palette(companion.life)}
    shown = {ln[2:].split(":")[0] for ln in text.splitlines() if ln.startswith("- ")}
    assert shown & known
    assert outdoors(companion, shown & known) <= {
        "rain-walk",
        "coast-day",
        "cold-morning-run",
        "frost-walk",
    }
    wear(companion, ["mac", "jumper"])
    assert preread.idea_conditions(companion, NOW)["dressed"] is True


def test_a_tired_day_is_said_with_the_ideas(companion):
    low = {
        "needs": {"energy": {"level": 0.2, "low": True}},
        "luck": {"kind": "ordinary"},
        "going_on": [],
    }
    with patch.object(companion_needs, "compute", return_value=low):
        assert preread.idea_conditions(companion, NOW) == {"low_energy": True}
        text = preread.day_ideas(companion, NOW)
    assert "you are low on energy, so nothing effortful" in text


def test_a_fault_reading_today_offers_the_ideas_as_before(companion, monkeypatch):
    usual = preread.day_ideas(companion, NOW)

    def boom(*_a, **_k):
        raise RuntimeError("broken")

    monkeypatch.setattr(preread, "idea_conditions", boom)
    assert preread.day_ideas(companion, NOW) == usual
    assert "[Ideas for today" in usual
