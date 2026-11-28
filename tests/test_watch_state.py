"""The health watch's check on the present (3.59.0): a loop that runs but writes nothing is a stuck day.

The present is confirmed by a model now and then (the pulse, the autonomy loop). When it goes unconfirmed the watch
used to stay quiet whenever one of those jobs reported "ok" within the hour, so a job that ran but never confirmed
anything kept it quiet for good. A healthy quiet stretch (her night, an unchanged fingerprint) is still not a fault;
a whole day without a confirmation is, whatever the jobs report.
"""

import datetime as dt
import pathlib
import sys
import tempfile
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_presence as presence  # noqa: E402
import companion_watch as watch  # noqa: E402

TZ = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 11, 27, 22, 0, tzinfo=TZ)


class StuckDayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip

    def state(self, confirmed_hours_ago, pulse_status="ok", pulse_minutes_ago=10):
        anchor = {
            "recorded_at": (NOW - dt.timedelta(hours=confirmed_hours_ago)).isoformat()
        }
        jobs = {
            "Nova companion pulse": {
                "enabled": True,
                "last_status": pulse_status,
                "last_run_at": (
                    NOW - dt.timedelta(minutes=pulse_minutes_ago)
                ).isoformat(),
            }
        }
        with (
            mock.patch.object(
                presence, "current", return_value={"activity": "reading"}
            ),
            mock.patch.object(presence, "last_confirmed", return_value=anchor),
        ):
            return watch.check_state(self.c, NOW, jobs)

    def test_a_quiet_stretch_with_a_healthy_loop_is_not_a_fault(self):
        self.assertEqual(self.state(5), [])

    def test_a_whole_day_unconfirmed_is_reported_though_the_loop_says_ok(self):
        found = self.state(30)
        self.assertEqual(len(found), 1)
        self.assertIn("30 hours", found[0])
        self.assertIn("writes nothing", found[0])

    def test_a_failing_loop_is_still_reported_as_before(self):
        found = self.state(5, pulse_status="error")
        self.assertEqual(len(found), 1)
        self.assertIn("no healthy refresh loop", found[0])


if __name__ == "__main__":
    unittest.main()
