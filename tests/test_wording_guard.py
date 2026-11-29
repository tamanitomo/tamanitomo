"""Her record is her day in her own words. A write that carries the tools' wording (a
usual time called an anchor, a record id, a field name) is asked about once at the
command line and kept on the next try; anywhere else it is kept with a note. The
check never costs the record: a fault in it, or no way to remember asking, and the
write goes through."""

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import pytest

import companion_config as cc
import companion_presence as presence

ROOT = Path(__file__).resolve().parents[1]
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 21, 18, 0, tzinfo=UTC)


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
    presence.update_wardrobe(
        c, [{"id": "tee", "description": "green tee", "use": "everyday"}]
    )
    return c


def begin(c, at=NOW, activity="stirring a pot of soup", text="Onions first."):
    return presence.update(
        c,
        {
            "previous_id": None,
            "outfit": ["tee"],
            "location": "the kitchen",
            "activity": activity,
            "mood": "content",
            "text": text,
            "activity_change": "transition",
        },
        at,
    )


LATER = NOW + dt.timedelta(minutes=20)
TOLD = "Chess anchor next; the clock wound and white to move."


def test_the_command_line_asks_once_with_the_plain_word(companion):
    begin(companion)
    with pytest.raises(ValueError) as refused:
        presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    message = str(refused.value)
    assert '"anchor"' in message and "dinner, the swim" in message
    assert "run it again unchanged and it is kept" in message
    assert presence.current(companion)["text"] == "Onions first."


def test_sending_it_again_keeps_it_with_a_note(companion):
    begin(companion)
    with pytest.raises(ValueError):
        presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    kept = presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    assert kept["written"] is True
    assert presence.current(companion)["text"] == TOLD
    assert '"anchor"' in kept["wording"] and "Kept as written" in kept["wording"]


def test_put_plainly_it_is_kept_without_a_note(companion):
    begin(companion)
    with pytest.raises(ValueError):
        presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    plain = presence.continue_scene(
        companion, "Pieces out and the clock wound.", now=LATER, ask_wording=True
    )
    assert plain["written"] is True and "wording" not in plain


def test_a_moment_is_never_asked_about_twice(companion):
    # A run that gave up after being asked leaves the moment where it was; the next
    # run from it must not lose its write as well, whatever it says.
    begin(companion)
    with pytest.raises(ValueError):
        presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    other = presence.continue_scene(
        companion,
        "That tick is over; the soup simmers on.",
        now=LATER + dt.timedelta(minutes=15),
        ask_wording=True,
    )
    assert other["written"] is True and '"That tick"' in other["wording"]


def test_a_new_moment_is_asked_about_afresh(companion):
    begin(companion)
    with pytest.raises(ValueError):
        presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    with pytest.raises(ValueError, match="routine window"):
        presence.continue_scene(
            companion,
            "Chess problems while the routine window lasts.",
            now=LATER + dt.timedelta(minutes=15),
            ask_wording=True,
        )


def test_any_other_caller_only_gets_the_note(companion):
    begin(companion)
    kept = presence.continue_scene(companion, TOLD, now=LATER)
    assert kept["written"] is True and '"anchor"' in kept["wording"]
    checked = presence.check(
        companion,
        {
            "previous_id": presence.current(companion)["id"],
            "outfit": ["tee"],
            "location": "the kitchen",
            "activity": "stirring a pot of soup",
            "mood": "content",
            "text": "Lunch is weekly-2 today.",
            "activity_change": "continue",
        },
        LATER + dt.timedelta(minutes=15),
    )
    assert checked["valid"] and '"weekly-2"' in checked["wording"]
    assert not (companion.life / presence.WORDING_FILE).exists()


def test_what_she_carries_is_not_held_against_her(companion):
    # A record written before this check carries the word in its activity; carrying
    # it on is not saying it again.
    begin(companion, activity="potting herbs until the noon anchor")
    carried = presence.continue_scene(
        companion, "Watering the basil.", now=LATER, ask_wording=True
    )
    assert carried["written"] is True and "wording" not in carried
    with pytest.raises(ValueError, match="wind-down gate"):
        presence.transition_scene(
            companion,
            "washing up",
            "Through the wind-down gate and into the kitchen.",
            "Plates.",
            now=LATER + dt.timedelta(minutes=15),
            ask_wording=True,
        )


def test_everyday_words_are_hers():
    for text in (
        "Out through the garden gate.",
        "The trawler dropped anchor off the headland.",
        "Anchored to the table by a jigsaw.",
        "Only the tick of the kitchen clock.",
    ):
        assert presence.tool_words(text) == [], text
    assert [w for w, _ in presence.tool_words(TOLD)] == ["anchor"]


def test_no_way_to_remember_asking_means_no_refusal(companion):
    begin(companion)
    (companion.life / presence.WORDING_FILE).mkdir()
    kept = presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    assert kept["written"] is True and '"anchor"' in kept["wording"]


def test_a_broken_check_never_costs_the_record(companion, monkeypatch):
    begin(companion)
    monkeypatch.setattr(presence, "_TOOL_WORDING", None)
    kept = presence.continue_scene(companion, TOLD, now=LATER, ask_wording=True)
    assert kept["written"] is True and "wording" not in kept

    def boom(*_a, **_k):
        raise RuntimeError("broken")

    monkeypatch.setattr(presence, "_wording", boom)
    again = presence.continue_scene(
        companion, TOLD + " Still.", now=LATER + dt.timedelta(minutes=15)
    )
    assert again["written"] is True


def test_the_pulse_command_asks_then_keeps(companion):
    begin(companion, at=dt.datetime.now(UTC) - dt.timedelta(minutes=10))
    base = [
        sys.executable,
        str(ROOT / "kit/scripts/companion_presence.py"),
        "--home",
        str(companion.home),
        "continue",
        "--text",
        TOLD,
    ]
    first = subprocess.run(base, capture_output=True, text=True, encoding="utf-8")
    assert first.returncode == 1 and '\\"anchor\\"' in first.stderr
    second = subprocess.run(base, capture_output=True, text=True, encoding="utf-8")
    assert second.returncode == 0, second.stderr
    assert '"anchor"' in json.loads(second.stdout)["wording"]
