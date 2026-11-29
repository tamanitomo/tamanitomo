"""Every extra a pre-read gained in 3.66 is a section, never the run: a pre-read that
fails is a job that is skipped, so each helper is made to fail and the pre-read must
still come out whole for every job that uses it."""

import datetime as dt

import pytest

import companion_arcs
import companion_config as cc
import companion_grain
import companion_life
import companion_loops
import companion_places
import companion_preread as preread
import companion_story
import companion_thread

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)
HELPERS = [
    (companion_arcs, "render"),
    (companion_places, "visits"),
    (companion_places, "_here"),
    (companion_loops, "_raised"),
    (companion_loops, "_her_words"),
    (preread, "interest_lines"),
    (companion_thread, "failed_reply_line"),
    (companion_life, "people_due"),
    (companion_story, "own_occasion"),
    (preread, "morning_line"),
    (companion_grain, "today"),
    (companion_grain, "lines"),
    (companion_grain, "dip"),
    (companion_grain, "session"),
    (preread, "stretch_line"),
    (preread, "idea_conditions"),
]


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
    companion_arcs.start(c, "Learning the wheel", "A pottery course.", now=NOW)
    companion_places.add(c, {"name": "Gym", "description": "Basement gym."}, NOW)
    companion_life.add_idea(c.life, {"title": "Kites", "note": "buy string"})
    companion_loops.add(
        c,
        {"title": "Ask about the kite", "gentle_use": "lightly", "follow_up_at": "+1h"},
        NOW - dt.timedelta(hours=3),
    )
    return c


@pytest.mark.parametrize("module,name", HELPERS, ids=[n for _, n in HELPERS])
@pytest.mark.parametrize("job", ["pulse", "wake", "autonomy", "window"])
def test_a_failing_helper_costs_only_its_line(
    companion, monkeypatch, module, name, job
):
    def boom(*_a, **_k):
        raise RuntimeError(f"{name} broke")

    monkeypatch.setattr(module, name, boom)
    text = preread.preread(companion, NOW, job=job)
    assert text.startswith("[Pre-read") and "[Local time:" in text


def test_the_scheduled_block_survives_a_broken_place_count(companion, monkeypatch):
    monkeypatch.setattr(companion_places, "visits", lambda *a, **k: 1 / 0)
    assert "[place-gym-" in companion_story.scheduled(companion, now=NOW)
