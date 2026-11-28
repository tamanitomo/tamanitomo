"""His standing rules reach her newest first: each is shortened before any is left
out, and when some must be, the newest stay and the rest are counted."""

import datetime as dt

import pytest

import companion_config as cc
import companion_notes as notes

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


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
    for n in range(40):
        notes.add_standing(
            c,
            {
                "instruction": f"Rule {n:02d}: when Robin asks about the garden shed, "
                + "keep the answer practical and short, with the steps in order. " * 3,
                "evidence": f"Robin said so on day {n}",
            },
            NOW - dt.timedelta(days=40 - n),
        )
    notes.add_standing(
        c,
        {
            "instruction": 'Do not call Robin "sprout"; Robin dislikes the nickname.',
            "evidence": "Robin, today",
        },
        NOW,
    )
    return c


def test_a_chat_budget_carries_every_rule_newest_first(companion):
    text = notes.render_standing(companion, 6000)
    assert text.startswith('- Do not call Robin "sprout"')
    assert all(f"Rule {n:02d}" in text for n in range(40))
    assert len(text) <= 6000


def test_a_tiny_budget_keeps_the_newest_and_counts_the_rest(companion):
    text = notes.render_standing(companion, 500)
    assert 'Do not call Robin "sprout"' in text and "Rule 39" in text
    assert "Rule 00" not in text
    assert "more, older — companion_notes.py standing]" in text
    assert len(text) <= 500
