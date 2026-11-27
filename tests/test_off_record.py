"""Off the record: a stretch of the conversation held outside the session store (a local plugin answering privately
writes ambient/off-record.json: times and counts, never words) still counts as the two of them talking, so the
silence she senses is the real one and a late night together keeps her up."""

import datetime as dt
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kit/scripts"), str(ROOT), str(ROOT / "tests")]

import companion_config as cc  # noqa: E402
import companion_dispatch as dispatch  # noqa: E402
import companion_thread as thread  # noqa: E402
from chat_fixtures import OWNER_TELEGRAM, HermesStore  # noqa: E402

TZ = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 11, 28, 23, 50, tzinfo=TZ)


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
        hermes_root=tmp_path / ".hermes", vault=tmp_path / "vault", soul_in_vault=False,
    )  # fmt: skip
    c.home.mkdir(parents=True)
    (c.home / ".tamanitomo-chat-owner.json").write_text(
        json.dumps({"telegram": [OWNER_TELEGRAM]}), encoding="utf-8"
    )
    (c.soul_dir / "ambient").mkdir(parents=True, exist_ok=True)
    store = HermesStore(c.home)
    owner = dict(user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM, chat_type="dm")
    store.session(
        "tg", "telegram", started=(NOW - dt.timedelta(hours=3)).timestamp(), **owner
    )
    store.say(
        "tg",
        "user",
        "Finally home. Long day.",
        (NOW - dt.timedelta(minutes=95)).timestamp(),
    )
    store.say(
        "tg",
        "assistant",
        "Come here, you.",
        (NOW - dt.timedelta(minutes=94)).timestamp(),
    )
    return c


def private(c, start, end=None, said=None, wrote=None):
    def iso(minutes_ago):
        return (
            (NOW - dt.timedelta(minutes=minutes_ago)).isoformat()
            if minutes_ago is not None
            else None
        )

    (c.soul_dir / "ambient" / "off-record.json").write_text(json.dumps({"stretches": [{
        "id": "s1", "start": iso(start), "end": iso(end), "last_from_human": iso(said), "last_from_agent": iso(wrote),
        "from_human": 9, "from_agent": 9,
    }]}), encoding="utf-8")  # fmt: skip


def test_without_a_stretch_the_thread_is_the_session_store(companion):
    data = thread.read(companion, NOW)
    assert data["hours_since_human"] == pytest.approx(95 / 60, abs=0.05)
    assert data["off_record"] is None
    assert "off the record" not in thread.render(companion, data)


def test_an_open_stretch_is_the_latest_talk(companion):
    private(companion, start=90, said=2, wrote=1)
    data = thread.read(companion, NOW)
    assert data["last_from_human"] == (NOW - dt.timedelta(minutes=2)).isoformat()
    assert data["last_from_agent"] == (NOW - dt.timedelta(minutes=1)).isoformat()
    assert data["previous_from_human"] == (NOW - dt.timedelta(minutes=95)).isoformat()
    assert data["off_record"] == {
        "start": (NOW - dt.timedelta(minutes=90)).isoformat(timespec="minutes"),
        "end": None,
    }
    assert (
        "You and Robin have been together off the record since 22:20."
        in thread.render(companion, data)
    )


def test_an_ended_stretch_is_named_with_its_times(companion):
    private(companion, start=90, end=20, said=24, wrote=20)
    text = thread.render(companion, thread.read(companion, NOW))
    assert "Off the record, you and Robin were together 22:20–23:30." in text
    assert "Last message from Robin: 24 minutes ago." in text


def test_yesterdays_stretch_is_history_not_the_thread(companion):
    private(companion, start=60 * 30, end=60 * 29, said=60 * 29, wrote=60 * 29)
    data = thread.read(companion, NOW)
    assert data["off_record"] is None
    assert data["hours_since_human"] == pytest.approx(
        95 / 60, abs=0.05
    )  # the store's message is newer


def test_junk_and_future_times_are_ignored(companion):
    (companion.soul_dir / "ambient" / "off-record.json").write_text(
        "not json", encoding="utf-8"
    )
    assert thread.read(companion, NOW)["off_record"] is None
    private(
        companion, start=-30, said=-30, wrote=-30
    )  # half an hour from now: a clock gone wrong
    data = thread.read(companion, NOW)
    assert data["off_record"] is None and data["hours_since_human"] == pytest.approx(
        95 / 60, abs=0.05
    )


def test_recently_active_counts_a_stretch_the_sensor_has_not_seen(companion):
    (companion.soul_dir / "ambient" / "thread.json").write_text(
        json.dumps({"last_from_human": (NOW - dt.timedelta(minutes=95)).isoformat()}),
        encoding="utf-8",
    )
    assert not dispatch.recently_active(companion, NOW, minutes=30)
    private(companion, start=90, said=4, wrote=3)
    assert dispatch.recently_active(companion, NOW, minutes=30)
    (companion.soul_dir / "ambient" / "thread.json").unlink()
    assert dispatch.recently_active(
        companion, NOW, minutes=30
    )  # the stretch alone is enough


def test_nothing_unprompted_interrupts_an_open_stretch(companion):
    entry = {
        "id": "m1",
        "target": "telegram",
        "content": "text",
        "text": "How did it go at the shop?",
    }
    private(companion, start=40, said=3, wrote=2)
    held = dispatch.verdict(companion, entry, NOW)
    assert held["action"] == "hold" and "off the record" in held["reason"]
    urgent = dispatch.verdict(companion, {**entry, "priority": "high"}, NOW)
    assert "off the record" not in (urgent.get("reason") or "")  # urgent still goes
    private(companion, start=40, end=1, said=3, wrote=2)  # over: the usual rules again
    assert "off the record" not in (
        dispatch.verdict(companion, entry, NOW).get("reason") or ""
    )
    private(
        companion, start=60 * 5, said=60 * 4, wrote=60 * 4
    )  # left open but long quiet: not a conversation now
    assert "off the record" not in (
        dispatch.verdict(companion, entry, NOW).get("reason") or ""
    )
