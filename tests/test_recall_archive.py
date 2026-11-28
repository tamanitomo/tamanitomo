"""Recall that outlasts the session store: her chapters answer "when did we...", and the vault's conversation archive
stands in for Hermes's session database when it is gone, so an explicit question about the past still finds what
the human said."""

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_recall as recall  # noqa: E402


class RecallArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
                              hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault")  # fmt: skip
        self.c.home.mkdir(parents=True)

    def test_her_chapters_answer_when(self):
        story = self.c.data / "story" / "2027"
        story.mkdir(parents=True)
        (story / "2027-01.md").write_text(
            "# January 2027: Snow and porch light\n\n"
            "We watched Harbor Lights on a rainy night and argued about the ending for an hour.\n"
            "Robin fixed the porch swing at last.\n\n<!-- written 2027-02-01 -->\n",
            encoding="utf-8",
        )
        out = recall.search(self.c, "when did we watch harbor lights?", seconds=2)
        chapter = [r for r in out["results"] if r["kind"] == "her_chapter_summary"]
        self.assertEqual(len(chapter), 1)
        self.assertIn("Harbor Lights on a rainy night", chapter[0]["excerpt"])
        self.assertTrue(chapter[0]["source"].endswith("2027-01.md"))
        one = recall.search(self.c, "what did robin fix in the porch?", seconds=2)
        lines = [
            r["excerpt"] for r in one["results"] if r["kind"] == "her_chapter_summary"
        ]
        self.assertTrue(
            any("porch swing" in x for x in lines), lines
        )  # one rare word is enough
        quiet = recall.search(self.c, "harbor lights", seconds=2, implicit=True)
        self.assertFalse(
            [r for r in quiet["results"] if r["kind"] == "her_chapter_summary"]
        )  # explicit questions only

    def test_the_archive_stands_in_for_a_missing_session_store(self):
        month = self.c.data / "conversations" / "2027"
        month.mkdir(parents=True)
        rows = [
            {"id": 1, "at": "2027-01-09T20:00:00-05:00", "who": "owner", "speaker": "Robin",
             "text": "I finally fixed the porch swing, it squeaks less now"},
            {"id": 2, "at": "2027-01-09T20:01:00-05:00", "who": "companion", "speaker": "Nova",
             "text": "The porch swing! I knew you would"},
            {"id": 3, "at": "2027-01-10T20:00:00-05:00", "who": "owner", "speaker": "Robin",
             "text": "[Game event: Rook fixed a porch swing]"},
        ]  # fmt: skip
        (month / "2027-01.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )
        self.assertFalse((self.c.home / "state.db").exists())
        out = recall.search(self.c, "remember when I fixed the porch swing?", seconds=2)
        said = [
            r
            for r in out["results"]
            if r["kind"] == "human_statement_requires_interpretation"
        ]
        self.assertEqual(len(said), 1)
        self.assertTrue(
            said[0]["excerpt"].startswith("I finally fixed the porch swing")
        )
        self.assertEqual(said[0]["source"], "archive:2027-01.jsonl:1")
        self.assertIn("conversation archive", " ".join(out["warnings"]))


if __name__ == "__main__":
    unittest.main()


class ArchiveIndexRecallTests(unittest.TestCase):
    """3.55.0: an explicit question searches the whole archive (both sides) through a full-text index. Hermes's session
    store keeps a year and can be pruned by hand, while the archive keeps everything; recall read the archive only when
    the store was missing, and only the human's side. Her own words now come back marked as hers (never as facts about
    the human), and a message the session store already returned is not repeated."""

    def setUp(self):
        import datetime as dt
        from zoneinfo import ZoneInfo

        import companion_archive as archive
        from chat_fixtures import OWNER_TELEGRAM, HermesStore

        tz = ZoneInfo("America/New_York")

        def at(month, day, hour):
            return dt.datetime(2026, month, day, hour, tzinfo=tz).timestamp()

        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
                              hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault")  # fmt: skip
        self.c.home.mkdir(parents=True)
        (self.c.home / ".tamanitomo-chat-owner.json").write_text(
            json.dumps({"telegram": [OWNER_TELEGRAM]}), encoding="utf-8"
        )
        store = HermesStore(self.c.home)
        with store.db() as db:  # Hermes's own full-text table, as in the live store
            db.executescript("""
                CREATE VIRTUAL TABLE messages_fts USING fts5(content);
                CREATE TRIGGER recall_fts AFTER INSERT ON messages BEGIN
                  INSERT INTO messages_fts(rowid,content) VALUES(new.id,new.content);
                END;
            """)
        store.session("tg", "telegram", started=at(11, 20, 9), user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM,
                      chat_type="dm")  # fmt: skip
        store.say("tg", "user", "The porch swing squeaks again tonight", at(11, 20, 20))
        archive.update(
            self.c
        )  # the recent message: in the session store and in the archive
        old = (
            self.c.data / "conversations" / "2026" / "2026-05.jsonl"
        )  # a month the session store no longer holds
        rows = [
            {"id": "9001", "at": "2026-05-23T01:00:00-04:00", "who": "owner", "speaker": "Robin",
             "text": "Let's make the pineapple ritual ours, every May"},
            {"id": "9002", "at": "2026-05-23T01:01:00-04:00", "who": "companion", "speaker": "Nova",
             "text": "Then I promise I'll remind you about the pineapple ritual every year"},
            {"id": "9003", "at": "2026-05-23T01:02:00-04:00", "who": "owner", "speaker": "Robin",
             "text": "[Game event: a pineapple ritual in the guild hall]"},
        ]  # fmt: skip
        old.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        import companion_archive_index as index

        self.index = index
        index.refresh(self.c)  # what each archive run does after writing its months

    def kinds(self, out, kind):
        return [r for r in out["results"] if r["kind"] == kind]

    def test_a_conversation_the_session_store_no_longer_holds_is_found(self):
        out = recall.search(self.c, "remember the pineapple ritual?", seconds=3)
        said = self.kinds(out, "human_statement_requires_interpretation")
        self.assertEqual([r["source"] for r in said], ["archive:2026-05.jsonl:1"])
        self.assertTrue(
            said[0]["excerpt"].startswith("Let's make the pineapple ritual ours")
        )

    def test_her_own_words_come_back_marked_as_hers(self):
        out = recall.search(
            self.c, "what did you promise about the pineapple ritual?", seconds=3
        )
        hers = self.kinds(out, "companion_own_words")
        self.assertEqual(len(hers), 1)
        self.assertIn("I promise I'll remind you", hers[0]["excerpt"])
        self.assertIn(
            "companion_own_words", out["rule"]
        )  # the rule says what they are (and are not)

    def test_a_message_from_the_session_store_is_not_repeated(self):
        out = recall.search(self.c, "does the porch swing squeak?", seconds=3)
        said = [r for r in out["results"] if "porch swing squeaks" in r["excerpt"]]
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0]["source"].startswith("hermes:message:"))

    def test_a_new_line_in_the_archive_is_found_next_time(self):
        recall.search(self.c, "pineapple ritual", seconds=3)  # builds the index
        month = self.c.data / "conversations" / "2026" / "2026-05.jsonl"
        with month.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": "9004", "at": "2026-05-24T09:00:00-04:00", "who": "owner", "speaker": "Robin",
                                "text": "The lighthouse keeper story made me cry"}) + "\n")  # fmt: skip
        self.index.refresh(self.c)  # the next archive run
        out = recall.search(self.c, "the lighthouse keeper story", seconds=3)
        self.assertTrue(
            any("lighthouse keeper" in r["excerpt"] for r in out["results"])
        )

    def test_the_same_words_take_one_place(self):
        """3.61.0: a block repeated in several messages came back once per message, filling her six places."""
        month = self.c.data / "conversations" / "2026" / "2026-05.jsonl"
        with month.open("a", encoding="utf-8") as f:
            for n in range(4):
                f.write(json.dumps({"id": f"95{n}", "at": f"2026-05-2{n}T09:00:00-04:00", "who": "owner",
                                    "speaker": "Robin", "text": "The lighthouse keeper story made me cry"}) + "\n")  # fmt: skip
        self.index.refresh(self.c)
        out = recall.search(self.c, "the lighthouse keeper story", seconds=3)
        same = [r for r in out["results"] if "lighthouse keeper story" in r["excerpt"]]
        self.assertEqual(len(same), 1)

    def test_recall_only_reads_the_index(self):
        self.index.path(self.c).unlink()
        recall.search(self.c, "remember the pineapple ritual?", seconds=3)
        self.assertFalse(
            self.index.path(self.c).exists()
        )  # no index: the old behaviour, and nothing written

    def test_a_passing_mention_does_not_search_the_archive(self):
        out = recall.search(self.c, "pineapple ritual", seconds=3, implicit=True)
        self.assertFalse(
            [r for r in out["results"] if r["source"].startswith("archive:")]
        )


class LifeRecallTests(unittest.TestCase):
    """3.61.0: an explicit question also searches what she keeps of their life beyond the conversations: the moments
    she wrote down, her life log and her reflections, each marked for what it is (her own notes, from then).
    """

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
                              hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault")  # fmt: skip
        self.c.home.mkdir(parents=True)
        self.c.life.mkdir(parents=True)
        self.c.soul_dir.mkdir(parents=True, exist_ok=True)
        (self.c.life / "relationship.jsonl").write_text(
            json.dumps({"id": "rel-1", "kind": "moment", "moment": "ritual", "status": "active",
                        "text": "Every first snow we drink cocoa on the porch swing",
                        "recorded_at": "2026-12-01T20:00:00-05:00"}) + "\n",
            encoding="utf-8",
        )  # fmt: skip
        (self.c.soul_dir / "Lifelog.md").write_text(
            "# Life log\n\n## 2026-10-03 — Nova's Lifelog\nWe built a blanket fort and Robin read me the lighthouse "
            "book by flashlight.\n\n## 2026-10-04\nRain all day.\n",
            encoding="utf-8",
        )
        (self.c.soul_dir / "reflections").mkdir()
        (self.c.soul_dir / "reflections" / "weekly.md").write_text(
            "## 2026-10-05\nThe lighthouse book made this week feel slow and kind.\n",
            encoding="utf-8",
        )

    def test_a_moment_she_wrote_down(self):
        out = recall.search(self.c, "remember the cocoa on the porch swing?", seconds=3)
        found = [r for r in out["results"] if r["kind"] == "relationship_moment"]
        self.assertEqual(len(found), 1)
        self.assertIn("cocoa on the porch swing", found[0]["excerpt"])
        self.assertEqual(found[0]["moment"], "ritual")
        self.assertIn("relationship_moment", out["rule"])

    def test_her_life_log_and_reflections(self):
        out = recall.search(self.c, "when did you read the lighthouse book?", seconds=3)
        kinds = {r["kind"]: r for r in out["results"]}
        self.assertEqual(kinds["her_life_log"]["source"], "Lifelog.md:2026-10-03")
        self.assertIn("blanket fort", kinds["her_life_log"]["excerpt"])
        self.assertIn("slow and kind", kinds["her_reflection"]["excerpt"])

    def test_a_passing_mention_does_not_search_them(self):
        out = recall.search(
            self.c, "lighthouse book cocoa porch swing", seconds=3, implicit=True
        )
        self.assertFalse([r for r in out["results"] if r["kind"] in ("relationship_moment", "her_life_log",
                                                                    "her_reflection")])  # fmt: skip
