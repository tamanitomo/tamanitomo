"""His phrases that keep coming back are offered once to the check-in as possible
running jokes: never a pet name, never one he has a rule about, never one kept."""

import datetime as dt

import pytest

import companion_checkin as checkin
import companion_config as cc
import companion_notes as notes

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 5, 20, 0, tzinfo=UTC)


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
    c.human_dir.mkdir(parents=True, exist_ok=True)
    c.save()
    return c


def said(text, days_ago, who="them"):
    return {"who": who, "at": NOW - dt.timedelta(days=days_ago, hours=1), "text": text}


THREAD = [
    said("That soup was absolute goblin fuel, honestly", 6),
    said("ok more goblin fuel tonight then", 1),
    said("night night honey bun", 5),
    said("sleep well honey bun", 1),
    said("captain ivo strikes again", 9),
    said("captain ivo strikes again lol", 8),
    said("I'm sorry, I'm glad you're feeling better", 4),
    said("I'm glad you're feeling better today", 2),
    said("goblin fuel goblin fuel", 0, who="you"),
    said("the phone firmware needs the update", 3),
    said("phone firmware is flashing now", 1),
]


def test_a_phrase_on_two_days_is_offered_and_filler_is_not(companion):
    found = dict(notes.his_phrases(companion, NOW, THREAD))
    assert "goblin fuel" in found
    assert len(found["goblin fuel"]) == 2
    assert not any("feeling better" in p or "glad" in p for p in found)
    assert not any("firmware" in p for p in found)


def test_pet_names_stale_phrases_and_her_own_words_are_not_offered(companion):
    found = dict(notes.his_phrases(companion, NOW, THREAD))
    assert not any("honey" in p for p in found)
    assert not any("captain" in p for p in found)  # last said 8 days ago


def test_kept_or_ruled_phrases_are_not_offered_again(companion):
    notes.add_moment(
        companion, {"moment": "joke", "text": "Goblin fuel: what Robin calls soup"}, NOW
    )
    assert "goblin fuel" not in dict(notes.his_phrases(companion, NOW, THREAD))
    rows = THREAD + [said("such a sleepy otter", 3), said("you sleepy otter", 0)]
    assert "sleepy otter" in dict(notes.his_phrases(companion, NOW, rows))
    notes.add_standing(
        companion,
        {
            "instruction": 'Robin does not like being called "sleepy otter"',
            "evidence": "Robin, 2026-12-01",
        },
        NOW,
    )
    assert "sleepy otter" not in dict(notes.his_phrases(companion, NOW, rows))


def test_the_line_and_its_guard(companion, monkeypatch):
    line = notes.phrases_line(companion, NOW, THREAD)
    assert '"goblin fuel"' in line and '"moment":"joke"' in line
    monkeypatch.setattr(notes, "his_phrases", lambda *a, **k: 1 / 0)
    assert notes.phrases_line(companion, NOW, THREAD) == ""


def test_the_checkin_preread_carries_it(companion, monkeypatch):
    import companion_thread

    monkeypatch.setattr(
        companion_thread, "since", lambda c, a, n=None, limit=200: THREAD
    )
    text = checkin.preread(companion, NOW)
    assert '"goblin fuel"' in text
    monkeypatch.setattr(notes, "phrases_line", lambda *a, **k: 1 / 0)
    assert "[Local time:" in checkin.preread(companion, NOW)
