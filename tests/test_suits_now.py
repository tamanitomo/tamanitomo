"""Dressed for it: when it is cold or wet and nothing warm is on, a short list of
clean pieces that suit the weather; silent otherwise, and never the run."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_lifestyle as lifestyle

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 11, 20, 15, 0, tzinfo=UTC)
CLOSET = [
    {
        "id": "crop",
        "category": "day",
        "covers": "top",
        "description": "ribbed crop top",
    },
    {
        "id": "hotpants",
        "category": "day",
        "covers": "bottom",
        "description": "booty shorts",
    },
    {
        "id": "sweater",
        "category": "day",
        "covers": "top",
        "description": "cable sweater",
    },
    {
        "id": "flannel",
        "category": "day",
        "covers": "top",
        "description": "flannel shirt",
    },
    {
        "id": "jeans",
        "category": "day",
        "covers": "bottom",
        "description": "straight jeans",
    },
    {
        "id": "puffer",
        "category": "outerwear",
        "covers": "top",
        "description": "puffer jacket",
    },
    {
        "id": "mac",
        "category": "outerwear",
        "covers": "top",
        "description": "rain jacket",
    },
    {
        "id": "boots",
        "category": "footwear",
        "covers": "none",
        "description": "ankle boots",
    },
    {
        "id": "suit",
        "category": "active",
        "covers": "full",
        "description": "wool-trim swimsuit",
    },
]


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


def weather(c, feels, desc="sunny", age=0):
    folder = c.soul_dir / "ambient"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "weather.json").write_text(
        json.dumps(
            {
                "temp_c": str(feels + 3),
                "description": desc,
                "checked_at": (NOW - dt.timedelta(hours=age)).isoformat(),
            }
        ),
        encoding="utf-8",
    )
    (folder / "weather.md").write_text(
        f"Robinton: {desc}, {feels + 3}°C (feels like {feels}°C).\nToday 5-12°C.\n",
        encoding="utf-8",
    )


def scene(outfit, place="out", activity="walking to the shops"):
    return {
        "state": {
            "outfit": [{"id": i} for i in outfit],
            "place": place,
            "activity": activity,
        }
    }


def test_a_crop_top_at_nine_degrees_gets_the_warm_shortlist(companion):
    weather(companion, 9)
    text = lifestyle.suits_now(companion, NOW, scene(["crop", "hotpants"]), CLOSET, {})
    assert text.startswith("Suits the weather now (for where you are; feels like 9°C")
    for ident in ("puffer", "sweater", "jeans", "boots"):
        assert ident in text
    assert "suit" not in text.split(":", 1)[1].replace("Suits", "")
    assert "crop" not in text and "hotpants" not in text


def test_silent_when_warm_or_dressed_or_stale(companion):
    weather(companion, 20)
    assert lifestyle.suits_now(companion, NOW, scene(["crop"]), CLOSET, {}) == ""
    weather(companion, 9)
    assert (
        lifestyle.suits_now(companion, NOW, scene(["sweater", "jeans"]), CLOSET, {})
        == ""
    )
    weather(companion, 9, age=5)
    assert lifestyle.suits_now(companion, NOW, scene(["crop"]), CLOSET, {}) == ""


def test_rain_brings_the_rain_jacket_and_dirty_pieces_stay_out(companion):
    weather(companion, 17, desc="light rain")
    text = lifestyle.suits_now(
        companion,
        NOW,
        scene(["crop"], place="home"),
        CLOSET,
        {"clothes": {"sweater": "dirty"}},
    )
    assert "for going out" in text and "wet" in text and "mac" in text
    assert "sweater" not in text


def test_no_weather_file_is_silent_and_render_survives(companion, monkeypatch):
    assert lifestyle.suits_now(companion, NOW, scene(["crop"]), CLOSET, {}) == ""
    monkeypatch.setattr(lifestyle, "suits_now", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(lifestyle, "enabled", lambda c: True)
    import companion_presence

    monkeypatch.setattr(companion_presence, "wardrobe", lambda c: {"items": CLOSET})
    text = lifestyle.render(companion, NOW, scene(["crop"]))
    assert "Laundry" in text or "LAUNDRY" in text
