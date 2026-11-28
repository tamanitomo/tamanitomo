"""Her prompts state what to do rather than the temptation to avoid: a prohibition
("don't manufacture an event") taught every plain act to read as one resisted."""

import pathlib

import companion_day
import companion_render

CRON = pathlib.Path(__file__).resolve().parents[1] / "kit/templates/cron"


def test_no_loaded_prohibitions_in_the_jobs_that_live_her_day():
    for name in ("pulse", "autonomy", "daily", "weekly", "wake", "window", "winddown"):
        text = (CRON / f"{name}.md.tmpl").read_text(encoding="utf-8").casefold()
        for word in ("manufactur", "perform distress", "sand your feelings"):
            assert word not in text, (name, word)
    assert "manufacture" not in companion_day.GUIDANCE


def test_her_voice_rule_says_what_she_did():
    assert "not what you did it instead of" in companion_render.VOICE_RULE
    assert "do not score yourself for resting" in companion_render.VOICE_RULE


def test_the_autonomy_log_is_dated():
    text = (CRON / "autonomy.md.tmpl").read_text(encoding="utf-8")
    assert "under a `## YYYY-MM-DD` heading for today" in text


def test_a_good_morning_is_not_a_form():
    text = (CRON / "wake.md.tmpl").read_text(encoding="utf-8")
    assert "how you slept, what today holds" not in text
    assert "need not be how you slept" in text
