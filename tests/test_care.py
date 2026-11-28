"""Clothes and care follow what was recorded: stepping out of the shower is the
shower, and a coat or cardigan is not washed after one wear."""

import datetime as dt
import json
from unittest.mock import patch

import pytest

import companion_config as cc
import companion_lifestyle as lifestyle

UTC = dt.timezone.utc
EVENING = dt.datetime(2026, 10, 19, 20, 30, tzinfo=UTC)
CLOSET = [
    {"id": "tee", "category": "day", "covers": "top"},
    {"id": "jeans", "category": "day", "covers": "bottom"},
    {"id": "spare-tee", "category": "day", "covers": "top"},
    {"id": "cardigan", "category": "outerwear", "covers": "top"},
    {"id": "sneakers", "category": "footwear", "covers": "none"},
    {"id": "pajamas", "category": "sleep", "covers": "full"},
]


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
    (c.life / "routine.json").write_text(
        json.dumps({"kind": "imagined_routine", "lifestyle": {"enabled": True}}),
        encoding="utf-8",
    )
    return c


def record(at, outfit, clothes, shower_at=None, activity="at home"):
    return {
        "recorded_at": at.isoformat(),
        "state": {
            "outfit": [{"id": i} for i in outfit],
            "activity": activity,
            "started_at": at.isoformat(),
            "lifestyle": {
                "clothes": clothes,
                "teeth_at": at.isoformat(),
                "shower_at": shower_at,
                "laundry": None,
                "wearing_since": {i: at.isoformat() for i in outfit},
            },
        },
    }


def evolve(c, previous, outfit, at, **data):
    data.setdefault("activity", "the next thing")
    data.setdefault("activity_change", "transition")
    with patch("companion_life.routine", return_value={"active_suggestions": []}):
        return lifestyle.evolve(c, data, outfit, previous, CLOSET, at)


def in_the_shower(at):
    clothes = {"tee": "dirty", "jeans": "dirty", "pajamas": "clean"}
    return record(at, ["bathing"], clothes, activity="evening shower")


def test_stepping_out_of_the_shower_is_the_shower(companion):
    out = EVENING + dt.timedelta(minutes=20)
    dried = evolve(companion, in_the_shower(EVENING), ["towel"], out)
    assert dried["shower_at"] == out.isoformat()
    # ...so the clean pajamas are hers ten minutes later, with no shower action.
    later = record(out, ["towel"], dried["clothes"], shower_at=dried["shower_at"])
    dressed = evolve(companion, later, ["pajamas"], out + dt.timedelta(minutes=10))
    assert dressed["clothes"]["pajamas"] == "wearing"


def test_a_shower_action_on_the_way_out_costs_no_more_minutes(companion):
    out = EVENING + dt.timedelta(minutes=3)
    done = evolve(
        companion,
        in_the_shower(EVENING),
        ["towel"],
        out,
        care_actions=[{"kind": "shower", "items": []}],
    )
    assert done["shower_at"] == out.isoformat()


def test_without_a_recorded_shower_pajamas_still_wait_for_one(companion):
    clothes = {"tee": "wearing", "jeans": "wearing", "pajamas": "clean"}
    previous = record(EVENING, ["tee", "jeans"], clothes)
    with pytest.raises(ValueError, match="shower before changing into pajamas"):
        evolve(companion, previous, ["pajamas"], EVENING + dt.timedelta(minutes=30))


def test_a_cardigan_and_shoes_are_not_washed_after_one_wear(companion):
    clothes = {
        "tee": "wearing",
        "jeans": "wearing",
        "cardigan": "wearing",
        "sneakers": "wearing",
        "spare-tee": "clean",
    }
    previous = record(EVENING, ["tee", "jeans", "cardigan", "sneakers"], clothes)
    home = evolve(
        companion, previous, ["spare-tee", "jeans"], EVENING + dt.timedelta(hours=1)
    )
    assert home["clothes"]["cardigan"] == "clean"
    assert home["clothes"]["sneakers"] == "clean"
    assert home["clothes"]["tee"] == "dirty"
    # ...and the cardigan goes straight back on.
    again = record(
        EVENING + dt.timedelta(hours=1), ["spare-tee", "jeans"], home["clothes"]
    )
    out = evolve(
        companion,
        again,
        ["spare-tee", "jeans", "cardigan"],
        EVENING + dt.timedelta(hours=2),
    )
    assert out["clothes"]["cardigan"] == "wearing"
