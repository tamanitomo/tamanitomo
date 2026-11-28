"""A photo is lit by today's real sun: a November evening after sunset is dark, a
grey day is soft light. Without the weather file, the clock's table answers."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_portrait as portrait

NOV = dt.datetime(2026, 11, 28, 18, 0, tzinfo=dt.timezone.utc)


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
    return c


def weather(c, checked, sunrise="06:41 AM", sunset="05:08 PM", description="Sunny"):
    folder = c.soul_dir / "ambient"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "weather.json").write_text(
        json.dumps(
            {
                "sunrise": sunrise,
                "sunset": sunset,
                "description": description,
                "checked_at": checked.isoformat(),
            }
        ),
        encoding="utf-8",
    )


def test_after_a_november_sunset_it_is_dark(companion):
    weather(companion, NOV.replace(hour=13))
    assert portrait.lighting_guess(companion, "the kitchen", NOV) == (
        "warm indoor lamplight"
    )
    assert "golden" not in portrait.lighting_guess(companion, "the street", NOV)


def test_the_hour_before_sunset_is_golden(companion):
    weather(companion, NOV.replace(hour=13))
    assert portrait.lighting_guess(
        companion, "the park", NOV.replace(hour=16, minute=20)
    ) == ("golden hour, low sun")
    assert (
        portrait.lighting_guess(companion, "the park", NOV.replace(hour=17, minute=10))
        == "blue hour dusk"
    )


def test_a_grey_day_is_soft_light(companion):
    weather(companion, NOV.replace(hour=13), description="Light rain shower")
    assert portrait.lighting_guess(companion, "the park", NOV.replace(hour=12)) == (
        "soft overcast daylight"
    )


def test_without_todays_weather_the_clock_answers(companion):
    weather(companion, NOV - dt.timedelta(days=1))
    assert portrait.lighting_guess(companion, "the park", NOV) == (
        "warm late afternoon light"
    )
    (companion.soul_dir / "ambient" / "weather.json").write_text("{", encoding="utf-8")
    assert portrait.lighting_guess(companion, "the park", NOV) == (
        "warm late afternoon light"
    )
