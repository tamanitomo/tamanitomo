"""A callback she has already raised waits for his turn instead of being offered as
ready to raise on every run for three days."""

import datetime as dt
import sqlite3

import pytest

import companion_config as cc
import companion_loops as loops
import companion_outbox as outbox
import companion_thread as thread

UTC = dt.timezone.utc
DAY = dt.datetime(2026, 10, 20, tzinfo=UTC)  # a Tuesday
READY = "[CARING CALLBACKS READY TO RAISE]"
WAITING = "[CALLBACKS YOU HAVE ALREADY RAISED]"


def at(hour, minute=0, day=0):
    return DAY + dt.timedelta(days=day, hours=hour, minutes=minute)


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
    db = sqlite3.connect(c.home / "state.db")
    db.executescript(
        "CREATE TABLE sessions(id TEXT, source TEXT, profile_name TEXT);"
        "CREATE TABLE messages(id INTEGER, session_id TEXT, role TEXT, content TEXT,"
        " timestamp REAL, active INTEGER, compacted INTEGER, _compressed_summary INTEGER);"
    )
    db.execute("INSERT INTO sessions VALUES ('chat','telegram','')")
    db.commit()
    db.close()
    loops.add(
        c,
        {
            "id": "table",
            "title": "Ask how Robin's pottery class firing went",
            "detail": "The class fired its pots at two; Robin meant to rest afterwards "
            "and has said nothing yet about the bowls or the teacher.",
            "gentle_use": "Ask about the bowls and whether the glaze held. Keep it light.",
            "follow_up_at": at(19).isoformat(),
        },
        at(13),
    )
    return c


def sent(c, body, when):
    entry = outbox.queue(c, {"body": body}, when)["entry"]
    outbox.mark(c, entry["id"], "sent", now=when)


def human(c, text, when, n=[0]):
    n[0] += 1
    db = sqlite3.connect(c.home / "state.db")
    db.execute(
        "INSERT INTO messages VALUES(?,?,?,?,?,1,0,0)",
        (n[0], "chat", "user", text, when.timestamp()),
    )
    db.commit()
    db.close()
    thread._recent_rows.clear()


RAISE = (
    "Still wondering about your pottery class. Did the glaze hold in the firing, and "
    "how did the bowls come out? Tell me about it once you have rested."
)


def test_not_raised_it_is_ready(companion):
    shown = loops.render(companion, now=at(19, 30))
    assert READY in shown and "pottery class firing" in shown
    assert WAITING not in shown


def test_raised_with_no_reply_waits_for_his_turn(companion):
    sent(companion, RAISE, at(19, 42))
    shown = loops.render(companion, now=at(11, day=1))
    assert READY not in shown
    assert WAITING in shown and "You raised this Tue 19:42" in shown
    assert "has not written since" in shown


def test_a_raise_shortly_before_it_came_due_counts(companion):
    sent(companion, RAISE, at(16, 30))
    shown = loops.render(companion, now=at(20))
    assert READY not in shown and "You raised this Tue 16:30" in shown


def test_the_conversation_that_made_it_is_not_a_raise(companion):
    sent(
        companion,
        "Go rest. The pottery and the glaze can wait until after the class.",
        at(13, 30),
    )
    shown = loops.render(companion, now=at(19, 30))
    assert READY in shown and WAITING not in shown


def test_when_he_has_written_since_she_is_asked_whether_it_was_answered(companion):
    sent(companion, RAISE, at(19, 42))
    human(companion, "home now, so tired", at(20, 30))
    shown = loops.render(companion, now=at(21))
    assert READY not in shown
    assert "has written since" in shown and "close it" in shown


def test_a_day_without_word_gives_her_one_more_try(companion):
    sent(companion, RAISE, at(19, 42))
    shown = loops.render(companion, now=at(20, day=1))
    assert READY in shown and "Once more at most, or let it go." in shown


def test_twice_with_no_answer_it_rests(companion):
    sent(companion, RAISE, at(19, 42))
    sent(
        companion,
        "Morning! Still curious about the pottery class: did the glaze hold, and which "
        "bowl came out best? No rush at all.",
        at(20, day=1),
    )
    shown = loops.render(companion, now=at(21, day=2))
    assert READY not in shown and "raised this 2 times" in shown


def test_an_unrelated_message_is_not_a_raise(companion):
    sent(
        companion,
        "Caught the early ferry and watched the gulls the whole way over. Worth it.",
        at(19, 42),
    )
    shown = loops.render(companion, now=at(21))
    assert READY in shown and WAITING not in shown


def test_a_broken_outbox_leaves_it_ready(companion, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("unreadable")

    monkeypatch.setattr(loops, "_raised", boom)
    shown = loops.render(companion, now=at(19, 30))
    assert READY in shown and "pottery class firing" in shown


def test_asked_twice_and_he_wrote_since_it_is_not_asked_a_third_time(companion):
    sent(companion, RAISE, at(19, 42))
    human(companion, "so tired", at(20, 30))
    sent(
        companion,
        "Morning! Still curious about the pottery class: did the glaze hold, and which "
        "bowl came out best? No rush at all.",
        at(11, day=1),
    )
    human(companion, "look what came in the post", at(11, 30, day=1))
    shown = loops.render(companion, now=at(12, day=1))
    assert READY not in shown
    assert "raised this 2 times" in shown and "let it rest" in shown
