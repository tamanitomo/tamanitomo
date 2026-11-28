"""A samey week is said once, in words, from the places she recorded: never the
sentences, never a number, and not while she is unwell."""

import datetime as dt
import json
from unittest.mock import patch

import pytest

import companion_config as cc
import companion_needs as needs
import companion_places as places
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
        quiet_start="23:00",
        quiet_end="07:00",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    (c.life / "episodes").mkdir(parents=True)
    c.save()
    return c


def live(c, days, away=None, words="at home"):
    """`days` days of hourly records, 08:00-22:00 awake and asleep after, at home
    except where `away` {(days ago, hour): place id} says otherwise."""
    away = away or {}
    for back in range(days, -1, -1):
        date = (NOW - dt.timedelta(days=back)).date()
        rows = []
        for hour in range(8, 24):
            at = dt.datetime.combine(date, dt.time(hour), tzinfo=UTC)
            if at > NOW:
                break
            state = {
                "place": away.get((back, hour), "home"),
                "location": words,
                "asleep": hour >= 23,
            }
            rows.append(
                {
                    "kind": "imagined_episode",
                    "recorded_at": at.isoformat(),
                    "state": state,
                }
            )
        (c.life / "episodes" / f"{date}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )


def ordinary():
    return patch.object(
        needs,
        "luck",
        side_effect=lambda c, day: {
            "day": day.isoformat(),
            "kind": "ordinary",
            "roll": 10,
        },
    )


CAFE = places.slug("the Corner Cafe")


def test_a_week_at_home_is_said_in_words(companion):
    places.add(
        companion, {"name": "the Corner Cafe", "description": "a small cafe"}, NOW
    )
    live(companion, 7, away={(2, 10): CAFE, (2, 11): CAFE})
    with ordinary():
        line = preread.lately_line(companion, NOW)
        ideas = preread.day_ideas(companion, NOW)
    assert line.startswith("[Lately: nearly all of your waking hours this past week")
    assert "you went out to the Corner Cafe" in line
    assert "%" not in line and "0." not in line
    assert line in ideas


def test_a_week_out_and_about_says_nothing(companion):
    spots = ["a", "b", "c", "d"]
    away = {(n, h): spots[n % 4] for n in range(7) for h in range(9, 17)}
    live(companion, 7, away=away)
    with ordinary():
        assert preread.lately_line(companion, NOW) == ""


def test_the_words_decide_nothing(companion):
    places.add(
        companion, {"name": "the Corner Cafe", "description": "a small cafe"}, NOW
    )
    away = {(n, h): CAFE for n in range(7) for h in range(9, 18)}
    live(companion, 7, away=away, words="home, in the kitchen")
    with ordinary():
        week = preread.lately(companion, NOW)
    assert week["home"] < 0.5
    assert week["out"] == [CAFE]


def test_not_while_she_is_unwell(companion):
    live(companion, 7)
    cold = {
        "kind": "unlucky",
        "what": "caught a cold",
        "days": 3,
        "roll": 2,
        "effect": {"energy_start": -0.25},
        "means": "",
        "day": NOW.date().isoformat(),
    }
    with patch.object(needs, "luck", return_value=cold):
        assert preread.lately_line(companion, NOW) == ""


def test_too_little_on_record_to_say(companion):
    live(companion, 0)
    with ordinary():
        assert preread.lately(companion, NOW) is None
        assert preread.lately_line(companion, NOW) == ""


def test_a_week_out_but_only_to_one_place_says_that_instead(companion):
    places.add(
        companion, {"name": "the Corner Cafe", "description": "a small cafe"}, NOW
    )
    away = {(n, h): CAFE for n in range(7) for h in range(9, 18)}
    live(companion, 7, away=away)
    with ordinary():
        line = preread.lately_line(companion, NOW)
    assert "this past week took you out only to the Corner Cafe" in line
    assert "at home" not in line


def test_a_good_night_is_not_a_reason_to_stay_in(companion):
    live(companion, 7)
    slept = {
        "kind": "lucky",
        "what": "slept wonderfully",
        "days": 1,
        "roll": 1,
        "effect": {"energy_start": 1.0},
        "means": "",
        "day": NOW.date().isoformat(),
    }
    with patch.object(needs, "luck", return_value=slept):
        assert preread.lately_line(companion, NOW).startswith("[Lately:")


def test_trouble_here_never_costs_the_pre_read(companion):
    live(companion, 7)
    with ordinary(), patch.object(preread, "lately", side_effect=RuntimeError("boom")):
        assert preread.lately_line(companion, NOW) == ""
        assert "[Ideas for today" in preread.day_ideas(companion, NOW)
