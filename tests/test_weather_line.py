"""The weather where she lives reaches her scheduled runs, from the file the senses
job writes; when it is missing, stale or odd the pre-read goes on without it."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_preread as preread

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)
WEATHER = (
    "Harbour Town: sunny, 12°C (feels like 7°C), humidity 66%.\n"
    "Today 5–13°C. Sunrise 06:41 AM, sunset 05:08 PM.\n"
    "Tomorrow 4–12°C, overcast, chance of rain up to 45%.\n"
)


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


def senses(c, checked, text=WEATHER):
    folder = c.soul_dir / "ambient"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "weather.md").write_text(text, encoding="utf-8")
    (folder / "weather.json").write_text(
        json.dumps({"checked_at": checked.isoformat(), "temp_c": "14"}),
        encoding="utf-8",
    )


def test_the_pulse_knows_the_weather(companion):
    senses(companion, NOW - dt.timedelta(minutes=10))
    text = preread.preread(companion, NOW, job="pulse")
    assert "[Outside where you live: Harbour Town: sunny, 12°C (feels like 7°C)" in text
    line = preread.weather_line(companion, NOW, "pulse")
    assert line in text and "Today 5–13°C" in line and "Tomorrow" not in line


def test_the_wind_down_also_hears_tomorrow(companion):
    senses(companion, NOW - dt.timedelta(minutes=10))
    assert "Tomorrow 4–12°C" in preread.weather_line(companion, NOW, "winddown")


def test_stale_missing_or_odd_says_nothing(companion):
    assert preread.weather_line(companion, NOW, "pulse") == ""
    assert "[Local time:" in preread.preread(companion, NOW, job="pulse")
    senses(companion, NOW - dt.timedelta(hours=5))
    assert preread.weather_line(companion, NOW, "pulse") == ""
    (companion.soul_dir / "ambient" / "weather.json").write_text(
        "[1, 2", encoding="utf-8"
    )
    assert preread.weather_line(companion, NOW, "pulse") == ""
