"""The conversation archive: every conversation with the human, by month, as plain files in the vault.

Only conversations with them (never a scheduled job), only their words (a game's context block stays out), each
message once, under its own day, and a run with nothing new writes nothing.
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

import companion_archive as archive  # noqa: E402
import companion_config as cc  # noqa: E402
from chat_fixtures import OWNER_TELEGRAM, HermesStore  # noqa: E402

TZ = ZoneInfo("America/New_York")


def at(month, day, hour, minute=0):
    return dt.datetime(2026, month, day, hour, minute, tzinfo=TZ).timestamp()


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        (self.c.home / ".tamanitomo-chat-owner.json").write_text(
            json.dumps({"telegram": [OWNER_TELEGRAM]}), encoding="utf-8"
        )
        self.store = HermesStore(self.c.home)
        owner = dict(user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM, chat_type="dm")
        self.store.session("tg", "telegram", started=at(1, 30, 9), **owner)
        self.store.session("job", "cron", started=at(1, 30, 9))
        self.store.say(
            "tg", "user", "Morning! The snow finally stopped", at(1, 31, 8, 5)
        )
        self.store.say("tg", "assistant", "Snow day pancakes?", at(1, 31, 8, 6))
        self.store.say(
            "job", "user", "[Scheduled run] check the weather", at(1, 31, 8, 10)
        )
        self.store.say("tg", "user", "[Game, added automatically by the game add-on]\nRobin: level 3\n[/Game]\n\nRace you!",
                       at(2, 1, 21, 30))  # fmt: skip

    def months(self):
        return sorted(
            p.name for p in (self.c.data / "conversations" / "2026").iterdir()
        )

    def test_conversations_land_by_month_and_day(self):
        out = archive.update(self.c)
        self.assertEqual((out["copied"], out["months"]), (3, ["2026-01", "2026-02"]))
        self.assertEqual(
            self.months(),
            ["2026-01.jsonl", "2026-01.md", "2026-02.jsonl", "2026-02.md"],
        )
        january = (self.c.data / "conversations/2026/2026-01.md").read_text(
            encoding="utf-8"
        )
        self.assertTrue(january.startswith("# Conversations, January 2026\n"))
        self.assertIn("## Saturday 31 January", january)
        self.assertIn(
            "**08:05 · Telegram · Robin:** Morning! The snow finally stopped", january
        )
        self.assertIn("**08:06 · Telegram · Nova:** Snow day pancakes?", january)
        self.assertNotIn("Scheduled run", january)  # a job is not a conversation
        rows = [
            json.loads(line)
            for line in (self.c.data / "conversations/2026/2026-02.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        self.assertEqual(
            rows[0]["text"], "Race you!"
        )  # the words, not the game's context
        self.assertEqual((rows[0]["speaker"], rows[0]["who"]), ("Robin", "owner"))

    def test_each_message_once_and_new_ones_under_their_day(self):
        archive.update(self.c)
        self.assertEqual(archive.update(self.c)["copied"], 0)
        before = (self.c.data / "conversations/2026/2026-02.md").read_text(
            encoding="utf-8"
        )
        self.store.say("tg", "assistant", "You're on!", at(2, 1, 21, 31))
        self.store.say("tg", "user", "Good night", at(2, 2, 23, 0))
        self.assertEqual(archive.update(self.c)["copied"], 2)
        after = (self.c.data / "conversations/2026/2026-02.md").read_text(
            encoding="utf-8"
        )
        self.assertTrue(after.startswith(before))  # append-only
        self.assertEqual(
            after.count("## Sunday 1 February"), 1
        )  # the day it was already under
        self.assertIn("## Monday 2 February", after)
        lines = (
            (self.c.data / "conversations/2026/2026-02.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        self.assertEqual(len(lines), 3)

    def test_a_reply_that_was_only_silence_is_not_kept(self):
        self.store.say(
            "tg", "user", "[Game event: Robin just reached level 4]", at(2, 3, 20, 0)
        )
        self.store.say("tg", "assistant", "[SILENT]", at(2, 3, 20, 0))
        self.store.say("tg", "assistant", "NO_REPLY", at(2, 3, 20, 1))
        self.store.say(
            "tg", "assistant", "[silent] but this one has words", at(2, 3, 20, 2)
        )
        archive.update(self.c)
        february = (self.c.data / "conversations/2026/2026-02.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "Robin:** [Game event: Robin just reached level 4]", february
        )  # a game note, kept as one
        self.assertNotIn("Nova:** [SILENT]", february)
        self.assertNotIn("NO_REPLY", february)
        self.assertIn("Nova:** [silent] but this one has words", february)

    def test_silence_markers(self):
        import companion_transcript as transcript

        for said in (
            "[SILENT]",
            "silent",
            "[ SILENT ]",
            "NO_REPLY",
            "no reply.",
            "[\u200bSILENT]",
        ):
            self.assertTrue(transcript.silent(said), said)
        for said in ("[SILENT] nothing new", "Silently, yes", "", None, "ok"):
            self.assertFalse(transcript.silent(said), said)

    def test_no_history_yet_is_not_an_error(self):
        empty = cc.Companion(
            agent="Nova",
            human="Robin",
            hermes_root=self.tmp / "none",
            vault=self.tmp / "v2",
        )
        empty.home.mkdir(parents=True)
        self.assertEqual(archive.update(empty)["copied"], 0)


if __name__ == "__main__":
    unittest.main()


class LegacyBackfillTests(unittest.TestCase):
    """3.53.0: conversations from before Hermes recorded a chat's type or the sender's id (or from a channel no longer
    read) were never archived, so the archive began months after the relationship did. A session the owner names in
    owner_legacy_sessions is accepted, and `backfill` copies it into its months in time order, marked legacy.
    """

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        (self.c.home / ".tamanitomo-chat-owner.json").write_text(
            json.dumps({"telegram": [OWNER_TELEGRAM]}), encoding="utf-8"
        )
        self.store = HermesStore(self.c.home)
        owner = dict(user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM, chat_type="dm")
        # a verified May conversation, already archivable
        self.store.session("tg-may", "telegram", started=at(5, 23, 10), **owner)
        self.store.say("tg-may", "user", "Good morning, Nova", at(5, 24, 9))
        # an old-style May session: no chat type, no user, no sender ids
        self.store.session("old", "telegram", started=at(5, 23, 0))
        self.store.say(
            "old",
            "user",
            "Hi, are you there?",
            at(5, 23, 0, 57),
            platform_message_id=None,
        )
        self.store.say("old", "assistant", "I'm here. Hi, Robin.", at(5, 23, 0, 58))
        self.store.say(
            "old",
            "user",
            "Tell me about yourself",
            at(5, 24, 21),
            platform_message_id=None,
        )
        self.store.say(
            "old",
            "user",
            "[CONTEXT COMPACTION] earlier turns summarised",
            at(5, 24, 22),
            platform_message_id=None,
        )
        # a July thread on a channel no longer read
        self.store.session("dc", "discord", started=at(7, 4, 20))
        self.store.say(
            "dc",
            "user",
            "Fireworks are starting",
            at(7, 4, 21),
            platform_message_id=None,
        )

    def read(self, month):
        path = self.c.data / "conversations" / "2026" / f"{month}.jsonl"
        return (
            [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            if path.exists()
            else []
        )

    def test_old_sessions_are_left_out_until_the_owner_names_them(self):
        archive.update(self.c)
        self.assertEqual(
            [r["text"] for r in self.read("2026-05")], ["Good morning, Nova"]
        )
        self.assertEqual(archive.backfill(self.c)["copied"], 0)  # nothing named yet

    def test_backfill_puts_them_in_their_months_in_time_order_and_once(self):
        archive.update(self.c)
        before = (
            (self.c.data / "conversations/2026/2026-05.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        self.c.owner_legacy_sessions = ["old", "dc"]
        out = archive.backfill(self.c)
        self.assertEqual((out["copied"], out["months"]), (4, ["2026-05", "2026-07"]))
        may = self.read("2026-05")
        self.assertEqual(
            [r["text"] for r in may],
            [
                "Hi, are you there?",
                "I'm here. Hi, Robin.",
                "Good morning, Nova",
                "Tell me about yourself",
            ],
        )
        self.assertEqual(
            [r.get("legacy", False) for r in may], [True, True, False, True]
        )
        after = (
            (self.c.data / "conversations/2026/2026-05.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        self.assertTrue(
            all(line in after for line in before)
        )  # what was there stays as it was
        july = self.read("2026-07")
        self.assertEqual((july[0]["channel"], july[0]["speaker"]), ("Discord", "Robin"))
        md = (self.c.data / "conversations/2026/2026-05.md").read_text(encoding="utf-8")
        self.assertTrue(md.startswith("# Conversations, May 2026\n"))
        self.assertLess(md.index("Hi, are you there?"), md.index("Good morning, Nova"))
        # the system's line in the old session is not archived as Robin's words
        self.assertNotIn("CONTEXT COMPACTION", "".join(r["text"] for r in may))
        self.assertEqual(
            archive.backfill(self.c)["copied"], 0
        )  # a second run adds nothing
        archive.update(self.c)
        self.assertEqual(
            len(self.read("2026-05")), 4
        )  # the regular run does not copy them again

    def test_session_ids_are_checked(self):
        for bad in (["x'; DROP TABLE messages; --"], ["a b"], "old"):
            with self.assertRaises(ValueError):
                cc.Companion(
                    agent="Nova", human="Robin", owner_legacy_sessions=bad
                ).validate()
