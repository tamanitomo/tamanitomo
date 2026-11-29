"""Keeping what the human sends (3.54.0).

Hermes caches inbound photos, documents and voice notes for a day (its housekeeping removes cache files older than
24 hours), so a photo the human sent was gone a day later and only the companion's description of it remained. The
archive run now keeps a copy of every file the human's own messages point at, in the vault, linked to its message.
Only their messages, only Hermes's media caches (never another path a message names), each file once, never deleted.
"""

import datetime as dt
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_archive as archive  # noqa: E402
import companion_config as cc  # noqa: E402
import companion_received as received  # noqa: E402
from chat_fixtures import OWNER_TELEGRAM, HermesStore  # noqa: E402

TZ = ZoneInfo("America/New_York")


def at(month, day, hour, minute=0):
    return dt.datetime(2026, month, day, hour, minute, tzinfo=TZ).timestamp()


class MediaKeepTests(unittest.TestCase):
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
        self.images = self.c.home / "cache" / "images"
        self.images.mkdir(parents=True)
        self.store = HermesStore(self.c.home)
        self.store.session(
            "tg", "telegram", started=at(11, 20, 9), user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM, chat_type="dm"
        )  # fmt: skip

    def photo(self, name, data=b"\xff\xd8 a photo of the lake"):
        path = self.images / name
        path.write_bytes(data)
        return path

    def index(self):
        path = self.c.data / "received" / "index.jsonl"
        return (
            [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            if path.exists()
            else []
        )

    def test_a_photo_the_human_sent_is_kept_with_its_message(self):
        p = self.photo("img_0a1b2c3d.jpg")
        self.store.say(
            "tg",
            "user",
            f"Look at this sunset [Image attached at: {p}]",
            at(11, 20, 18, 5),
        )
        archive.update(self.c)
        rows = self.index()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        kept = self.c.data / "received" / row["file"]
        self.assertTrue(kept.is_file() and kept.read_bytes() == p.read_bytes())
        self.assertTrue(row["file"].startswith("2026/11/20261120-1805"))
        self.assertEqual(
            (row["kind"], row["channel"], row["bytes"]),
            ("image", "Telegram", p.stat().st_size),
        )
        self.assertEqual(row["session"], "tg")
        self.assertIn("Look at this sunset", row["said"])
        self.assertNotIn("Image attached", row["said"])
        p.unlink()  # Hermes's housekeeping, a day later
        self.assertTrue(kept.is_file())  # the copy stays

    def test_only_the_humans_messages_and_only_media_caches(self):
        hers = self.photo("img_ffff0000.jpg")
        self.store.say(
            "tg",
            "assistant",
            f"Here you go [Image attached at: {hers}]",
            at(11, 20, 18, 6),
        )
        secret = self.c.home / "secrets" / "token.jpg"
        secret.parent.mkdir()
        secret.write_bytes(b"not media")
        outside = self.tmp / "elsewhere.jpg"
        outside.write_bytes(b"x")
        link = self.images / "img_link0000.jpg"
        os.symlink(outside, link)
        self.store.say(
            "tg", "user", f"[Image attached at: {secret}] and [Image attached at: {outside}] and {link}", at(11, 20, 18, 7)
        )  # fmt: skip
        archive.update(self.c)
        self.assertEqual(self.index(), [])

    def test_each_file_once_and_nothing_twice(self):
        p = self.photo("img_12345678.jpg")
        self.store.say("tg", "user", f"[Image attached at: {p}]", at(11, 20, 19))
        self.store.say(
            "tg", "user", f"Again: [Image attached at: {p}]", at(11, 20, 19, 1)
        )
        archive.update(self.c)
        archive.update(self.c)
        self.assertEqual(len(self.index()), 1)

    def test_a_windows_path_is_found_with_either_separator(self):
        # On Windows Hermes writes its cache paths with backslashes; before 3.67.2 such a message was skipped.
        win = types.SimpleNamespace(home=r"C:\Users\Robin\.hermes")
        back = r"C:\Users\Robin\.hermes\cache\images\img_0a1b2c3d.jpg"
        fwd = "C:/Users/Robin/.hermes/image_cache/img_5e6f7a8b.jpg"
        other = r"C:\Users\Robin\.hermes\secrets\token.jpg"
        found = received._candidates(win, f"this {back} and {fwd}, not {other}")
        self.assertEqual(found, [back, fwd])
        wrapped = received._candidates(win, f"[Image attached at: {back}]")
        self.assertEqual(wrapped, [back])

    def test_media_files_stay_out_of_git_but_the_index_is_tracked(self):
        p = self.photo("img_87654321.jpg")
        self.store.say("tg", "user", f"[Image attached at: {p}]", at(11, 20, 20))
        archive.update(self.c)
        rules = (
            (self.c.data / "received" / ".gitignore")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        self.assertIn("*", rules)
        self.assertIn("!index.jsonl", rules)

    def test_scan_keeps_what_is_still_there_and_notes_what_was_lost(self):
        gone = self.images / "img_deadbeef.jpg"  # sent in October, deleted a day later
        self.store.say(
            "tg", "user", f"Old one [Image attached at: {gone}]", at(10, 21, 0, 56)
        )
        archive.update(self.c)  # the archive copied the text; the file was already gone
        p = self.photo("img_cafe0001.jpg")
        self.store.say("tg", "user", f"[Image attached at: {p}]", at(11, 20, 21))
        out = received.scan(self.c)
        self.assertEqual((out["kept"], out["missing"]), (1, 1))
        lost = (
            (self.c.data / "received" / "missing.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        self.assertEqual(len(lost), 1)
        self.assertEqual(json.loads(lost[0])["from"], "img_deadbeef.jpg")
        again = received.scan(self.c)
        self.assertEqual((again["kept"], again["missing"]), (0, 0))  # nothing twice


if __name__ == "__main__":
    unittest.main()
