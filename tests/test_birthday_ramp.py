"""Her birthday as the days before it go: a fact from three weeks out in the runs that
choose what she does, an invitation to say once what she would like from two weeks,
and on the day every run and turn knows."""

import datetime as dt

import pytest

import companion_config as cc
import companion_context as context
import companion_outbox as outbox
import companion_preread as preread
import companion_story as story

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 11, 2, 12, 0, tzinfo=UTC)  # ten days before the 12th


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
        birthdate="2001-11-12",
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    return c


def test_ten_days_out_the_window_knows_and_the_pulse_does_not(companion):
    window = preread.preread(companion, NOW, job="window")
    assert (
        "[Your birthday is in 10 days, on Thursday 12 November. You turn 25." in window
    )
    assert "say it once and plainly; that is not fishing" in window
    assert "Your birthday is in" not in preread.preread(companion, NOW, job="pulse")


def test_a_month_out_nothing_is_said(companion):
    early = NOW - dt.timedelta(days=12)  # 22 days before
    assert story.own_occasion(companion, early, "window") == ""
    assert "Your birthday" in story.own_occasion(
        companion, early + dt.timedelta(days=1), "autonomy"
    )


def test_once_she_has_mentioned_it_she_is_not_invited_again(companion):
    entry = outbox.queue(
        companion,
        {
            "body": "Small thing: for my birthday I'd love a good umbrella, nothing fancy."
        },
        NOW - dt.timedelta(days=1),
    )["entry"]
    outbox.mark(companion, entry["id"], "sent", now=NOW - dt.timedelta(days=1))
    line = story.own_occasion(companion, NOW, "window")
    assert "You mentioned it to Robin on Sun 01 Nov." in line
    assert "say it once" not in line


def test_on_the_day_every_run_and_the_chat_know(companion):
    day = dt.datetime(2026, 11, 12, 9, 0, tzinfo=UTC)
    for job in ("pulse", "wake", "autonomy", "window"):
        assert "[It is your birthday. You are 25 today." in preread.preread(
            companion, day, job=job
        )
    chat = context.build(companion, {"extra": {"platform": "telegram"}}, day)
    assert "It is your birthday" in chat and "not a thing to fish for" in chat
