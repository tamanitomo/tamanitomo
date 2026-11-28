"""Hermes's own notices are not either of their words: a failed turn's closing line
is left out of her side of the thread, a background-process note is not the human
writing, and when her last reply never arrived she is told so once."""

import datetime as dt
import sqlite3

import pytest

import companion_active as active
import companion_config as cc
import companion_context as context
import companion_thread as thread

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)
FAILED = "This turn did not complete. Some actions may already have run; verify their effects before resending."


@pytest.fixture(params=["with_display_kind", "older_store"])
def companion(tmp_path, request):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "home",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    kind = ", display_kind TEXT" if request.param == "with_display_kind" else ""
    db = sqlite3.connect(c.home / "state.db")
    db.executescript(
        "CREATE TABLE sessions(id TEXT, source TEXT, profile_name TEXT);"
        "CREATE TABLE messages(id INTEGER, session_id TEXT, role TEXT, content TEXT,"
        f" timestamp REAL, active INTEGER, compacted INTEGER, _compressed_summary INTEGER{kind});"
    )
    db.execute("INSERT INTO sessions VALUES ('chat','telegram','')")
    db.commit()
    db.close()
    c.kinds = bool(kind)
    return c


def say(c, n, role, text, minutes_ago, kind=None):
    db = sqlite3.connect(c.home / "state.db")
    at = (NOW - dt.timedelta(minutes=minutes_ago)).timestamp()
    if c.kinds:
        db.execute(
            "INSERT INTO messages VALUES(?,?,?,?,?,1,0,0,?)",
            (n, "chat", role, text, at, kind),
        )
    else:
        db.execute(
            "INSERT INTO messages VALUES(?,?,?,?,?,1,0,0)", (n, "chat", role, text, at)
        )
    db.commit()
    db.close()
    thread._recent_rows.clear()
    thread._activity_cache.clear()


def test_a_failed_turn_is_not_her_reply(companion):
    say(companion, 1, "user", "Did the parcel come?", 30)
    say(companion, 2, "assistant", "It did, on the step.", 29)
    say(companion, 3, "user", "And the other one?", 10)
    say(companion, 4, "assistant", FAILED, 9, "failed_turn")
    data = thread.read(companion, NOW)
    texts = [row["text"] for row in data["tail"]]
    assert FAILED not in texts and texts[-1] == "And the other one?"
    assert data["last_from_agent"].startswith("2026-10-20T11:31")
    assert data["last_reply_failed"].startswith("2026-10-20T11:51")
    assert [
        r["text"] for r in thread.since(companion, NOW - dt.timedelta(hours=1), NOW)
    ] == [
        "Did the parcel come?",
        "It did, on the step.",
        "And the other one?",
    ]
    # Her side of the rhythm counts one reply, not the notice.
    assert [r[0] for r in thread.activity(companion, NOW)].count("assistant") == 1


def test_she_is_told_her_reply_did_not_arrive(companion):
    say(companion, 1, "user", "Did the parcel come?", 30)
    say(companion, 2, "assistant", FAILED, 29, "failed_turn")
    data = thread.read(companion, NOW)
    line = thread.failed_reply_line(companion, data)
    assert "did not get through" in line and "11:31" in line
    assert line in thread.render(companion, data)
    assert line in active.recent_conversation(companion, NOW)
    body = context.build(companion, {"extra": {"platform": "telegram"}}, NOW)
    assert "did not get through" in body


def test_once_she_has_written_since_it_is_not_mentioned(companion):
    say(companion, 1, "user", "Did the parcel come?", 30)
    say(companion, 2, "assistant", FAILED, 29, "failed_turn")
    say(companion, 3, "assistant", "Sorry, that went wrong: yes, it came.", 20)
    data = thread.read(companion, NOW)
    assert data["last_reply_failed"] is None
    assert thread.failed_reply_line(companion, data) == ""


def test_a_process_note_is_not_the_human_writing(companion):
    if not companion.kinds:
        pytest.skip("an older store has no display kinds")
    say(companion, 1, "user", "Night!", 300)
    say(
        companion,
        2,
        "user",
        "[IMPORTANT: Background process done (exit code 0).]",
        5,
        "internal_notification",
    )
    data = thread.read(companion, NOW)
    assert data["hours_since_human"] == 5.0
    assert "Background process" not in str(data["tail"])
