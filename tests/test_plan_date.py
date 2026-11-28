"""Tomorrow is the day after the one she is living, not the calendar's: a plan made
after midnight, before she has slept, is for the day that has already begun."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_life as life
import companion_sleep as sleep

UTC = dt.timezone.utc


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
    return c


def at(day, hour, minute=0):
    return dt.datetime(2026, 10, day, hour, minute, tzinfo=UTC)


def declare(c, start, until):
    sleep.path(c).write_text(
        json.dumps({"from": start.isoformat(), "until": until.isoformat()}),
        encoding="utf-8",
    )


def test_an_evening_plan_is_for_tomorrow(companion):
    assert life.planning_for(companion, at(19, 22, 40)) == dt.date(2026, 10, 20)


def test_a_plan_made_after_midnight_is_for_the_day_already_begun(companion):
    assert life.life_day(companion, at(20, 0, 30)) == dt.date(2026, 10, 19)
    assert life.planning_for(companion, at(20, 0, 30)) == dt.date(2026, 10, 20)


def test_asleep_the_night_belongs_to_the_day_she_went_to_bed_on(companion):
    declare(companion, at(20, 0, 50), at(20, 8))
    assert life.planning_for(companion, at(20, 2)) == dt.date(2026, 10, 20)


def test_once_she_is_up_tomorrow_moves_on(companion):
    declare(companion, at(20, 0, 50), at(20, 8))
    assert life.planning_for(companion, at(20, 9)) == dt.date(2026, 10, 21)


ROUTINE = {
    "kind": "imagined_routine",
    "weekly": [],
    "daily": [
        {"start": "08:00", "end": "09:00", "activity": "breakfast", "setting": "home"},
        {
            "start": "23:00",
            "end": "23:59",
            "activity": "reading in bed",
            "setting": "home",
        },
    ],
}


def plan_for(c, day):
    (c.life / "routine.json").write_text(json.dumps(ROUTINE), encoding="utf-8")
    (c.life / "tomorrow.json").write_text(
        json.dumps(
            {
                "date": day.isoformat(),
                "intent": "An early swim",
                "anchors": [
                    {"start": "07:30", "end": "08:30", "activity": "rowing"},
                    {"start": "23:30", "end": "23:59", "activity": "late tea"},
                ],
            }
        ),
        encoding="utf-8",
    )


def activities(routine):
    rows = routine["active_suggestions"] + routine["later_today"]
    return [row["activity"] for row in rows]


def test_tonight_runs_tonights_routine_not_tomorrows_plan(companion):
    plan_for(companion, dt.date(2026, 10, 20))
    tonight = life.routine(companion.life, at(19, 23, 10), "Nova")
    assert "reading in bed" in activities(tonight)
    assert "late tea" not in activities(tonight)
    morning = life.routine(companion.life, at(20, 7, 0), "Nova")
    assert "rowing" in activities(morning)


def test_the_plan_on_file_says_whose_day_it_is(companion):
    import companion_active

    plan_for(companion, dt.date(2026, 10, 20))
    tonight = companion_active.intended_plan(companion, at(19, 23, 10))
    assert "**Plan for tomorrow** (2026-10-20): An early swim" in tonight
    morning = companion_active.intended_plan(companion, at(20, 7, 0))
    assert "**Intended day**: An early swim" in morning
