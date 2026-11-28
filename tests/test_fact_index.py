"""Her facts stay quick to recall at twenty-five years (3.64.0).

Automatic recall runs on every turn, so it read the whole facts ledger only up to 2 MB and switched itself off past
that: about four years at the pace of a first six months. Every ledger write now keeps a small index of the active
facts and what was retired; recall reads it whenever it matches the ledger, so the ledger's size no longer matters,
and falls back to the ledger as before when it does not.
"""

import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_recall as recall  # noqa: E402
import companion_self as slf  # noqa: E402

NOW = dt.datetime(2026, 11, 28, 12, tzinfo=dt.timezone.utc)
BOUND = "fact ledger exceeds the automatic callback scan bound"


class FactIndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        self.root = self.c.human_dir

    def fact(self, statement="Robin restores old lighthouse lamps in his garage"):
        return slf.record_fact(self.root, statement, "he said so", NOW)

    def index(self):
        return json.loads((self.root / slf.ACTIVE_INDEX).read_text(encoding="utf-8"))

    def test_every_write_keeps_the_index(self):
        self.fact()
        self.assertEqual(
            [f["statement"] for f in self.index()["facts"]],
            [f["statement"] for f in slf.facts(self.root, now=NOW)],
        )
        ignored = (self.root / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(slf.ACTIVE_INDEX, ignored)  # a cache: backed up, not versioned

    def test_a_big_ledger_no_longer_switches_the_callbacks_off(self):
        self.fact()
        with mock.patch.object(
            recall, "CALLBACK_FACT_BYTES", 10
        ):  # the ledger is far past the bound
            out = recall.search(
                self.c, "the lighthouse lamps in the garage", implicit=True, now=NOW
            )
        self.assertNotIn(BOUND, out["warnings"])
        self.assertTrue(
            any(
                r["kind"] == "human_fact" and "lighthouse" in r["excerpt"]
                for r in out["results"]
            ),
            out,
        )

    def test_a_stale_index_is_not_trusted(self):
        self.fact()
        with (self.root / "facts.jsonl").open("a", encoding="utf-8") as f:
            f.write("\n")  # the ledger changed behind the index's back
        with mock.patch.object(recall, "CALLBACK_FACT_BYTES", 10):
            out = recall.search(
                self.c, "the lighthouse lamps in the garage", implicit=True, now=NOW
            )
        self.assertIn(
            BOUND, out["warnings"]
        )  # as before: the bound applies to the ledger itself

    def test_a_retracted_fact_stays_retired(self):
        fid = self.fact()["entry"]["id"]
        slf.retract_fact(self.root, fid, "he sold the workshop", NOW)
        self.assertEqual(self.index()["facts"], [])
        self.assertTrue(
            any("lighthouse" in r["statement"] for r in self.index()["retired"])
        )

    def test_recall_reads_the_index_without_writing(self):
        self.fact()
        before = (self.root / slf.ACTIVE_INDEX).stat().st_mtime_ns
        recall.search(
            self.c, "the lighthouse lamps in the garage", implicit=True, now=NOW
        )
        self.assertEqual((self.root / slf.ACTIVE_INDEX).stat().st_mtime_ns, before)


if __name__ == "__main__":
    unittest.main()
