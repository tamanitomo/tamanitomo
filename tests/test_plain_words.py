"""What a scheduled run reads about her routine is in her own terms: the tools' word for
a usual time ("anchor"), step names ("gates") and "tick" are not in the prose it is
given, because a run that narrates its choice writes back what it read."""

import datetime as dt
import json
import re

import pytest

import companion_config as cc
import companion_day
import companion_life as life
import companion_preread as preread
import companion_presence as presence

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 21, 18, 40, tzinfo=UTC)
ROUTINE = {
    "kind": "imagined_routine",
    "lifestyle": {"enabled": True},
    "guidance": (
        "Keep the anchors loose. Between two anchors, anything goes; a routine "
        "anchor is a suggestion."
    ),
    "weekly": [],
    "daily": [
        {"start": "12:00", "end": "13:00", "activity": "lunch", "setting": "home"},
        {"start": "18:30", "end": "20:00", "activity": "dinner", "setting": "home"},
    ],
}
# The command's own flag and the record's own key are allowed: they are typed, not told.
TOOL_TOKENS = re.compile(
    r"--anchor\b|routine_choice\.anchor|\{anchor:|\"anchor\"|anchor: its", re.I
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
    (c.life / "routine.json").write_text(json.dumps(ROUTINE), encoding="utf-8")
    life.add_commitment(
        c.life,
        {
            "day": "wednesday",
            "start": "19:00",
            "end": "21:00",
            "activity": "choir practice",
            "setting": "the church hall",
        },
    )
    presence.update_wardrobe(
        c, [{"id": "tee", "description": "green tee", "use": "everyday"}]
    )
    presence.update(
        c,
        {
            "previous_id": None,
            "outfit": ["tee"],
            "location": "the kitchen at home",
            "activity": "cooking dinner",
            "mood": "content",
            "text": "Onions first.",
            "activity_change": "transition",
            "setting": "private",
            "routine_choice": {
                "anchor": "daily-1",
                "decision": "follow",
                "reason": "it is dinner time",
            },
        },
        NOW - dt.timedelta(minutes=5),
    )
    return c


def told(text):
    return TOOL_TOKENS.sub("", text)


def test_the_pulse_is_told_her_routine_in_plain_words(companion):
    text = told(preread.preread(companion, NOW, job="pulse"))
    assert "dinner" in text and preread.ROUTINE_HEADING in text
    assert not re.search(r"\banchors?\b", text, re.I), re.findall(
        r".{0,40}\banchors?\b.{0,20}", text, re.I
    )
    assert not re.search(r"\bgates?\b", text, re.I)
    assert not re.search(r"\btick\b", text, re.I)


def test_her_routine_files_own_guidance_is_put_plainly(companion):
    text = preread.preread(companion, NOW, job="pulse")
    assert "Keep the usual times loose. Between two usual times, anything goes" in text
    assert "a usual time is a suggestion" in text


def test_the_lighter_runs_are_told_in_plain_words_too(companion):
    for job in ("autonomy", "window"):
        text = told(preread.preread(companion, NOW, job=job))
        assert not re.search(r"\banchors?\b", text, re.I), job


def test_the_day_continuity_lines_say_what_she_usually_does(companion):
    state = presence.current(companion)["state"]
    lines = companion_day.render(state, NOW) + companion_day.GUIDANCE
    assert "what you usually do later" in lines
    assert not re.search(r"\banchors?\b|\bgates\b|\btick\b", lines, re.I)
