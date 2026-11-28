"""The health watch notices when the companion stops learning about the human (3.57.0).

A companion could learn steadily for a month and then almost stop (a refusal bug, fixed in 3.51.1, was one cause),
and nothing said so. Now two weeks of conversations with no new fact is reported; a steady learner,
a quiet stretch with no conversations, and a new companion are left alone, and a retraction is not learning.
"""

import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_watch as watch  # noqa: E402

TZ = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 11, 27, 22, 0, tzinfo=TZ)


class LearningWatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        self.c.human_dir.mkdir(parents=True)

    def facts(self, *days_ago, kind="human_fact"):
        with (self.c.human_dir / "facts.jsonl").open("a", encoding="utf-8") as f:
            for n, d in enumerate(days_ago):
                at = NOW - dt.timedelta(days=d)
                f.write(json.dumps({"id": f"f-{kind}-{d}-{n}", "kind": kind, "statement": "x",
                                    "recorded_at": at.isoformat()}) + "\n")  # fmt: skip

    def talked(self, *days_ago):
        for d in days_ago:
            at = NOW - dt.timedelta(days=d)
            path = self.c.data / "conversations" / f"{at:%Y}" / f"{at:%Y-%m}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"id": str(d), "at": at.isoformat(), "who": "owner", "speaker": "Robin",
                                    "text": "hi"}) + "\n")  # fmt: skip

    def test_two_weeks_of_talking_without_a_new_fact_is_reported(self):
        self.facts(*range(60, 20, -2))  # twenty facts, the newest 22 days ago
        self.talked(1, 3, 5, 8, 12, 30)  # across a month boundary
        found = watch.check_learning(self.c, NOW)
        self.assertEqual(len(found), 1)
        self.assertIn("22 days", found[0])
        self.assertIn("Robin", found[0])
        self.assertIn(
            "5 of them", found[0]
        )  # the day 30 days ago was before the last fact

    def test_a_steady_learner_is_left_alone(self):
        self.facts(*range(60, 20, -2))
        self.facts(3)
        self.talked(1, 3)
        self.assertEqual(watch.check_learning(self.c, NOW), [])

    def test_no_conversations_no_alarm(self):
        self.facts(*range(60, 20, -2))
        self.talked(40)
        self.assertEqual(watch.check_learning(self.c, NOW), [])

    def test_a_new_companion_is_not_nagged(self):
        self.facts(20, 21)
        self.talked(1, 2, 3)
        self.assertEqual(watch.check_learning(self.c, NOW), [])

    def test_a_retraction_is_not_learning(self):
        self.facts(*range(60, 20, -2))
        self.facts(2, kind="human_fact_retraction")
        self.talked(1, 4, 6)
        self.assertEqual(len(watch.check_learning(self.c, NOW)), 1)

    def test_it_runs_with_the_other_checks(self):
        self.facts(*range(60, 20, -2))
        self.talked(1, 3, 5)
        self.assertTrue(
            any("new fact about Robin" in p for p in watch.problems(self.c, NOW))
        )


if __name__ == "__main__":
    unittest.main()
