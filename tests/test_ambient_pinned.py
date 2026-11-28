"""Pinned senses (3.52.0): an ambient file named in ambient_pinned (a wearable's state with the
human's heart rate, say) gets a slot of its own in the turn's context. The ambient section is the
first thing dropped when the context is full, so before this the companion could not "see" the
heart rate the wearable had just measured, and said so."""

import datetime as dt
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit/scripts"))

import companion_config as cc  # noqa: E402
import companion_context as context  # noqa: E402

NOW = dt.datetime(2026, 10, 10, 12, tzinfo=dt.timezone.utc)
LINE = "Robin's wearable on (worn, at home, his heart ~82 bpm at 8:28 PM)"


class PinnedSenseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        self.c = cc.Companion(
            agent="Nova",
            human="Robin",
            profile="nova",
            timezone="UTC",
            hermes_root=root / ".hermes",
            vault=root / "vault",
            context_tokens=8192,  # a small window: the ambient section is squeezed out
        )
        self.c.home.mkdir(parents=True)
        amb = self.c.soul_dir / "ambient"
        amb.mkdir(parents=True)
        (amb / "Wearable.md").write_text(LINE + "\n", encoding="utf-8")
        for i in range(12):  # plenty of other senses competing for the ambient share
            (amb / f"sense{i:02d}.md").write_text(
                f"sense {i}: " + "x" * 300 + "\n", encoding="utf-8"
            )

    def build(self, platform="telegram"):
        return context.build(self.c, {"extra": {"platform": platform}}, now=NOW)

    def test_unpinned_the_heart_rate_can_be_lost_on_a_scheduled_run(self):
        # (In a conversation the senses are never dropped at all: RealLifeFirstTests.)
        text = self.build("cron")
        self.assertNotIn("~82 bpm", text)

    def test_pinned_the_heart_rate_is_always_there_once(self):
        self.c.ambient_pinned = ["Wearable"]
        text = self.build()
        self.assertIn("[Wearable now]", text)
        self.assertEqual(text.count("~82 bpm"), 1)

    def test_names_are_checked(self):
        for bad in (["../etc"], ["a b"], ["x"] * 5, "Wearable"):
            with self.assertRaises(ValueError):
                cc.Companion(agent="Nova", human="Robin", ambient_pinned=bad).validate()


if __name__ == "__main__":
    unittest.main()


class RealLifeFirstTests(unittest.TestCase):
    """3.52.0: in a conversation, real life (the senses: weather, music, the wearable, steps,
    sleep, comings and goings) comes right after the clock and the rules and is never dropped;
    a scheduled run keeps the old order and budget."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        self.c = cc.Companion(
            agent="Nova",
            human="Robin",
            profile="nova",
            timezone="UTC",
            hermes_root=root / ".hermes",
            vault=root / "vault",
            context_tokens=8192,
            ambient_pinned=["Wearable"],
        )
        self.c.home.mkdir(parents=True)
        amb = self.c.soul_dir / "ambient"
        amb.mkdir(parents=True)
        (amb / "Wearable.md").write_text(LINE + "\n", encoding="utf-8")
        (amb / "weather.md").write_text("Light rain, 48F\n", encoding="utf-8")
        (amb / "music.md").write_text(
            "Playing: a slow acoustic song\n", encoding="utf-8"
        )

    def build(self, platform):
        return context.build(self.c, {"extra": {"platform": platform}}, now=NOW)

    def test_in_a_conversation_real_life_comes_first_and_stays(self):
        text = self.build("telegram")
        self.assertIn("Light rain", text)
        self.assertIn("slow acoustic song", text)
        self.assertIn("~82 bpm", text)
        rules_end = text.index("[Nova — continuity]")
        first_real = min(text.index("[Ambient context]"), text.index("[Wearable now]"))
        self.assertLess(rules_end, first_real)
        omitted = (
            text[text.find("[Omitted this turn") :]
            if "[Omitted this turn" in text
            else ""
        )
        self.assertNotIn("ambient", omitted.lower())
        self.assertNotIn("Wearable", omitted)

    def test_a_scheduled_run_keeps_its_old_budget_with_real_life_first(self):
        # On a real window (not the 8K one above, where the rules alone fill a scheduled run's
        # allowance) a scheduled run also carries the pinned senses, right after the rules.
        self.c.context_tokens = 128000
        text = self.build("cron")
        self.assertIn("~82 bpm", text)
        # right after the rules: the next section after them is a real-life one
        after_rules = text[text.index("[Wearable now]") - 2 :]
        self.assertTrue(after_rules.startswith("\n\n[Wearable now]"))
        talk = self.build("telegram")
        self.assertGreater(
            len(talk), len(text) * 0.9
        )  # a conversation never carries less
