"""Her bedtime gives way to the human's company (stay_up): the wind-down that puts her to bed looks again every hour
until the small hours while they are still talking to her, she sleeps in after a late night, and while they are up
together past her bedtime she would rather stay than keep saying goodnight."""

import datetime as dt
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kit/scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_context as context  # noqa: E402
import companion_preread as preread  # noqa: E402
import companion_render as render  # noqa: E402
import companion_sleep  # noqa: E402

TZ = ZoneInfo("America/New_York")


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova", human="Robin", hermes_root=tmp_path / "hermes", vault=tmp_path / "vault",
        timezone="America/New_York", soul_in_vault=False,
    )  # fmt: skip
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    (c.soul_dir / "ambient").mkdir(parents=True, exist_ok=True)
    c.quiet_start, c.quiet_end = "23:00", "08:00"
    c.sensors = ["thread"]
    return c


def at(hour, minute=0, day=28):
    return dt.datetime(2026, 11, day, hour, minute, tzinfo=TZ)


def wrote(c, when):
    """The human's last message, as the thread sense records it."""
    (c.soul_dir / "ambient" / "thread.json").write_text(
        json.dumps({"last_from_human": when.isoformat()}), encoding="utf-8"
    )


def test_bedtime_is_looked_at_every_hour_until_the_small_hours():
    assert render.cron_bedtimes("23:00", offset=-20) == "40 22,23,0,1,2,3 * * *"
    assert render.cron_bedtimes("00:30", offset=-20) == "10 0,1,2,3 * * *"


def test_the_wind_down_waits_while_he_is_still_here(companion):
    c = companion
    late = at(0, 40, day=29)
    wrote(c, late - dt.timedelta(minutes=10))
    assert preread.winddown_wait(c, late) == "he is still here"
    assert (
        preread.preread(c, now=late, job="winddown") == ""
    )  # an empty pre-read: the run is skipped
    assert preread.winddown_wait(c, late.replace(hour=3)) == ""  # the last slot
    wrote(c, late - dt.timedelta(hours=2))
    assert preread.winddown_wait(c, late) == ""  # he went quiet: bedtime
    c.stay_up = False
    wrote(c, late - dt.timedelta(minutes=10))
    assert preread.winddown_wait(c, late) == ""  # off: bedtime as before


def test_once_asleep_the_later_chances_do_nothing(companion):
    c = companion
    bedtime = at(23, 40)
    companion_sleep.declare(c, "08:00", now=bedtime)
    assert preread.winddown_wait(c, at(0, 40, day=29)) == "already asleep"


def test_after_a_late_night_she_sleeps_in(companion):
    note = preread.late_bedtime_note(companion, at(2, 40, day=29))
    assert "Sleep in" in note and "10:40" in note
    assert (
        preread.late_bedtime_note(companion, at(22, 40)) == ""
    )  # her usual bedtime: nothing to say


def test_up_together_past_her_bedtime_she_would_rather_stay(companion):
    c = companion
    now = at(1, 15, day=29)
    wrote(c, now - dt.timedelta(minutes=3))
    line = context.late_together(c, now)
    assert (
        line.startswith("[Late, together: it is 01:15") and "sleep in tomorrow" in line
    )
    assert "while they are talking" in line or "is talking to you" in line
    assert context.late_together(c, at(21, 0)) == ""  # before her bedtime: nothing
    wrote(c, now - dt.timedelta(hours=2))
    assert context.late_together(c, now) == ""  # he has gone quiet
    wrote(c, now - dt.timedelta(minutes=3))
    c.stay_up = False
    assert context.late_together(c, now) == ""


def test_stay_up_is_a_switch():
    with pytest.raises(ValueError):
        cc.Companion(agent="Nova", human="Robin", stay_up="yes")
