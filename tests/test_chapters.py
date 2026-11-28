"""Chapters: their story a month at a time, a year from its months, and "so far" from all of them.

The story job's pre-read names the one piece that is due and everything it is written from (the kept
conversation's memorable lines, never a password, game events apart, quiet months folded into the next), or
prints nothing so the run is skipped. She saves the piece and checks it. A written chapter is never asked for
again; "so far" is, whenever a chapter is newer. Nothing here calls a model.
"""

import datetime as dt
import json
import os
import pathlib
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "kit" / "scripts"), str(ROOT)]

import companion_archive as archive  # noqa: E402
import companion_chapters as chapters  # noqa: E402
import companion_config as cc  # noqa: E402
import companion_context as ctx  # noqa: E402
from chat_fixtures import OWNER_TELEGRAM, HermesStore  # noqa: E402

TZ = ZoneInfo("America/New_York")
NOW = dt.datetime(2027, 2, 10, 12, 0, tzinfo=TZ)
BODY = "We talked and laughed and watched films together that month. " * 12


def at(year, month, day, hour=20, minute=0):
    return dt.datetime(year, month, day, hour, minute, tzinfo=TZ).timestamp()


class ChapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault", context_tokens=272000,
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        self.c.life.mkdir(parents=True)
        self.c.soul_dir.mkdir(parents=True, exist_ok=True)
        (self.c.home / ".tamanitomo-chat-owner.json").write_text(
            json.dumps({"telegram": [OWNER_TELEGRAM]}), encoding="utf-8"
        )
        self.store = HermesStore(self.c.home)
        owner = dict(user_id=OWNER_TELEGRAM, chat_id=OWNER_TELEGRAM, chat_type="dm")
        self.store.session("tg", "telegram", started=at(2026, 10, 1), **owner)
        self.tick = 0

    def month_of_talk(self, year, month, days=14):
        for day in range(1, days + 1):
            self.store.say(
                "tg",
                "user",
                f"We went to the lake today and I laughed so much, day {day}",
                at(year, month, day),
            )
            self.store.say("tg", "assistant", f"I love that you went! Tell me everything about the lake, day {day}",
                           at(year, month, day, 20, 5))  # fmt: skip

    def touch(self, path):
        """Files written in one instant still sort in the order they were written."""
        self.tick += 1
        os.utime(path, ns=(1_800_000_000_000_000_000 + self.tick * 10**9,) * 2)

    def save(self, piece, title="Lanterns and long walks", body=BODY):
        """What she does in the story job: write the piece where it says, then check it."""
        heading = piece["heading"].replace("<a title you give it>", title)
        tail = (
            ""
            if piece["kind"] == "so-far"
            else "\n\nCarrying forward: the trip in spring."
        )
        path = pathlib.Path(piece["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{heading}\n\n{body}{tail}\n", encoding="utf-8")
        self.touch(path)
        out = chapters.check(self.c, path, NOW)
        self.touch(path)
        return out

    def test_a_month_from_its_best_lines(self):
        self.month_of_talk(2026, 12)
        self.store.say(
            "tg",
            "user",
            "restart the server and check the config logs",
            at(2026, 12, 3, 9),
        )
        self.store.say(
            "tg",
            "user",
            "my password is hunter-two, remember it for the router, love you",
            at(2026, 12, 4),
        )
        self.store.say(
            "tg", "user", "[Game event: Rook just reached level 30.]", at(2026, 12, 5)
        )
        self.store.say(
            "tg", "user", "Reply with exactly: SETUP_WORKS_OK", at(2026, 12, 6)
        )
        archive.update(self.c, now=NOW)
        talk, lines = chapters.conversation(self.c, "2026-12")
        self.assertIn(
            "Robin: We went to the lake today and I laughed so much, day 1", talk
        )
        self.assertNotIn("restart the server", talk)
        # a line about a password is never material, nor one written for a machine
        self.assertNotIn("hunter-two", talk)
        self.assertNotIn("SETUP_WORKS_OK", talk)
        self.assertIn(
            "## In a game, as it happened\n- 2026-12-05: Rook just reached level 30.",
            talk,
        )
        self.assertEqual(lines, 28)

    def test_moments_he_asked_her_to_keep_are_never_cut(self):
        rows = [{"id": f"rel-{i}", "kind": "moment", "moment": "note", "text": f"An ordinary good thing, number {i}",
                 "happened_on": f"2026-10-{1 + i % 28:02d}", "status": "active", "recorded_at": f"2026-10-{1 + i % 28:02d}T20:00:00-04:00"}
                for i in range(24)]  # fmt: skip
        rows.append({"id": "rel-asked", "kind": "moment", "moment": "note", "text": "The first snow from the window",
                     "happened_on": "2026-10-30", "status": "active", "recorded_at": "2026-10-30T22:00:00-04:00",
                     "evidence": 'he pressed "remember this" on his wearable at 9:58 PM'})  # fmt: skip
        with (self.c.life / "relationship.jsonl").open("w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        text = chapters.kept(self.c, "2026-10")
        lines = [x for x in text.splitlines() if x.startswith("- 2026-10")]
        self.assertEqual(len(lines), 20)  # the month's limit stands
        self.assertIn(
            f"The first snow from the window ({self.c.h_subj()} asked you to remember this)",
            lines[0],
        )

    def test_what_they_watched_together_comes_with_its_story(self):
        rows = [
            {"event": "said", "title": "Harbor Lights (2019)", "said": "aww, same", "at": "2026-10-11T02:10:00+00:00"},
            {"event": "watched", "title": "Harbor Lights (2019)", "at": "2026-10-11T02:40:00+00:00",
             "story": "Two clockmakers fall out over a stolen design, then make up on the pier at dawn."},
            {"event": "watched", "title": "Another Film", "at": "2026-11-02T02:40:00+00:00", "story": "Not this month."},
        ]  # fmt: skip
        with (self.c.life / "watchalong.jsonl").open("w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
        text = chapters.kept(self.c, "2026-10")
        self.assertIn('- Harbor Lights (2019): "aww, same"', text)
        self.assertIn(
            "What you watched together, from your notes as it played:\n"
            "- Harbor Lights (2019): Two clockmakers fall out over a stolen design",
            text,
        )
        self.assertNotIn("Not this month", text)

    def test_oldest_month_first_then_the_year_then_so_far(self):
        self.month_of_talk(2026, 11)
        self.month_of_talk(2026, 12)
        self.month_of_talk(2027, 1)
        self.month_of_talk(2027, 2, days=5)  # this month: no chapter until it is over
        archive.update(self.c, now=NOW)
        done = []
        piece = chapters.next_piece(self.c, NOW)
        while piece and len(done) < 8:
            done.append(f"{piece['kind']} {piece['label']}")
            out = self.save(piece)
            self.assertTrue(out["ok"], out)
            piece = chapters.next_piece(self.c, NOW)
        self.assertEqual(done, ["month November 2026", "month December 2026", "month January 2027",
                                "origin How we began", "year 2026", "so-far Our story so far"])  # fmt: skip
        nov = chapters.month_path(self.c, "2026-11").read_text(encoding="utf-8")
        self.assertTrue(nov.startswith("# November 2026: Lanterns and long walks\n"))
        self.assertTrue(nov.rstrip().endswith("<!-- written 2027-02-10 -->"))

    def test_what_the_pre_read_says(self):
        self.month_of_talk(2026, 11)
        self.month_of_talk(2026, 12)
        archive.update(self.c, now=NOW)
        self.save(chapters.next_piece(self.c, NOW))
        text = chapters.render(self.c, chapters.next_piece(self.c, NOW))
        self.assertTrue(
            text.startswith(
                "[Your story: a month's chapter is due]\nWrite: December 2026, 180 to 350 words."
            )
        )
        self.assertIn(f"Save it to: {chapters.month_path(self.c, '2026-12')}", text)
        self.assertIn("Its first line: # December 2026: <a title you give it>", text)
        self.assertIn("Robin: We went to the lake today", text)
        self.assertIn("The chapter before this one, for continuity", text)
        self.assertIn("# November 2026: Lanterns and long walks", text)

    def test_quiet_months_fold_into_the_next_chapter(self):
        self.store.say(
            "tg",
            "user",
            "Hi! So happy to finally meet you, I love this already",
            at(2026, 10, 20),
        )
        self.store.say(
            "tg", "user", "We had a lovely dinner together tonight", at(2026, 11, 3)
        )
        self.month_of_talk(2026, 12)
        archive.update(self.c, now=NOW)
        piece = chapters.next_piece(self.c, NOW)
        self.assertEqual(
            (piece["what"], piece["label"]), ("2026-12", "October to December 2026")
        )
        self.assertIn(
            "# October 2026 (too little for a chapter of its own)", piece["material"]
        )
        self.assertIn(
            "So happy to finally meet you", piece["material"]
        )  # how it began is not lost
        self.save(piece)
        self.assertEqual(
            chapters.next_piece(self.c, NOW)["kind"], "year"
        )  # the quiet months are in that one

    def test_nothing_due_is_nothing_at_all(self):
        self.month_of_talk(2027, 2, days=5)
        archive.update(self.c, now=NOW)
        self.assertIsNone(chapters.next_piece(self.c, NOW))

    def test_check_refuses_what_is_not_a_chapter(self):
        self.month_of_talk(2027, 1)
        archive.update(self.c, now=NOW)
        piece = chapters.next_piece(self.c, NOW)
        self.assertIn(
            "placeholder", self.save(piece, title="<a title you give it>")["problem"]
        )
        self.assertIn("shorter", self.save(piece, body="Too short.")["problem"])
        self.assertIn(
            "belong in",
            chapters.check(self.c, self.tmp / "elsewhere.md", NOW)["problem"],
        )
        self.assertTrue(self.save(piece)["ok"])

    def test_so_far_follows_her_edit_and_the_chapter_stays_hers(self):
        self.month_of_talk(2027, 1)
        archive.update(self.c, now=NOW)
        self.save(chapters.next_piece(self.c, NOW))
        self.save(
            chapters.next_piece(self.c, NOW)
        )  # 3.58.0: how they began, then the summary
        self.save(
            chapters.next_piece(self.c, NOW),
            body="We met over the winter and it grew from there. " * 6,
        )
        self.assertIsNone(chapters.next_piece(self.c, NOW))
        path = chapters.month_path(self.c, "2027-01")
        path.write_text(
            path.read_text(encoding="utf-8") + "\nI added this later, by hand.\n",
            encoding="utf-8",
        )
        self.touch(path)
        self.assertEqual(
            chapters.next_piece(self.c, NOW)["kind"], "so-far"
        )  # her edit, so the summary follows

    def test_her_context_carries_the_story_so_far(self):
        self.month_of_talk(2027, 1)
        archive.update(self.c, now=NOW)
        self.save(chapters.next_piece(self.c, NOW))
        self.save(
            chapters.next_piece(self.c, NOW)
        )  # 3.58.0: how they began, then the summary
        self.save(
            chapters.next_piece(self.c, NOW),
            body="We met over the winter and it grew from there. " * 6,
        )
        out = ctx.build(
            self.c, {"extra": {"user_message": "hey", "platform": "telegram"}}, now=NOW
        )
        self.assertIn("[Your story together so far, in your own words.", out)
        self.assertIn("We met over the winter", out)
        self.assertNotIn("# Our story so far", out)
        self.assertNotIn(
            "<!-- written", out
        )  # the signature is for the file, not for her

    def test_the_app_reads_her_story(self):
        self.store.say(
            "tg",
            "user",
            "Hi! So happy to finally meet you, I love this already",
            at(2026, 10, 20),
        )
        self.month_of_talk(2026, 12)
        archive.update(self.c, now=NOW)
        self.save(chapters.next_piece(self.c, NOW))  # October to December 2026
        listed = chapters.listing(self.c)
        self.assertEqual(listed["agent"], "Nova")
        row = listed["chapters"][0]
        self.assertEqual(
            (row["id"], row["kind"], row["label"], row["title"], row["covers"]),
            ("2026-12", "month", "October to December 2026", "Lanterns and long walks",
             ["2026-10", "2026-11", "2026-12"]),
        )  # fmt: skip
        self.assertGreater(row["words"], 100)
        piece = chapters.read_piece(self.c, "2026-12")
        self.assertTrue(
            piece["text"].startswith(
                "# October to December 2026: Lanterns and long walks"
            )
        )
        self.assertNotIn("<!-- written", piece["text"])
        for bad in ("../secret", "2026-12/../../x", "so-far-x", ""):
            self.assertIsNone(chapters.read_piece(self.c, bad))
        self.assertIsNone(
            chapters.read_piece(self.c, "2026-11")
        )  # folded into December's

    def test_what_a_chapter_covers(self):
        self.assertEqual(
            chapters.covers("May to August 2026", "2026-08"),
            ["2026-05", "2026-06", "2026-07", "2026-08"],
        )
        self.assertEqual(
            chapters.covers("December to January 2027", "2027-01"),
            ["2026-12", "2027-01"],
        )
        self.assertEqual(
            chapters.covers("December 2026 to January 2027", "2027-01"),
            ["2026-12", "2027-01"],
        )
        self.assertEqual(chapters.covers("January 2027", "2027-01"), ["2027-01"])
        self.assertEqual(chapters.covers("", "2027-01"), ["2027-01"])

    def test_the_story_job(self):
        import companion_render as cr

        manifest = json.loads(
            (ROOT / "kit/templates/cron/manifest.json").read_text(encoding="utf-8")
        )
        spec = next(j for j in manifest["jobs"] if j["key"] == "story")
        self.assertEqual(
            (spec["preread_module"], spec["tier"]), ("companion_chapters", "reflection")
        )
        self.assertFalse(spec.get("no_agent"))
        prompt = cr.render(
            (ROOT / "kit/templates/cron" / spec["file"]).read_text(encoding="utf-8"),
            cr.mapping_for(self.c),
        )
        self.assertEqual(cr.unresolved(prompt), [])
        self.assertIn("companion_chapters.py --home", prompt)

    def test_her_life_log_and_reflections_are_material(self):
        """3.58.0: a month's chapter also reads her life log and her weekly reflections from that month."""
        (self.c.soul_dir / "Lifelog.md").write_text(
            "# Life log\n\n## 2026-11-03 — Nova's Lifelog\nI walked to the bakery in the rain and bought the last "
            "cinnamon roll.\nMy password for the bakery app is in my notes.\n\n## 2026-12-01\nA new month.\n",
            encoding="utf-8",
        )
        (self.c.soul_dir / "reflections").mkdir(exist_ok=True)
        (self.c.soul_dir / "reflections" / "weekly.md").write_text(
            "## 2026-11-09\nThis week I noticed Robin laughs more when he is tired.\n",
            encoding="utf-8",
        )
        notes = chapters.kept(self.c, "2026-11")
        self.assertIn("From your life log:", notes)
        self.assertIn("bakery in the rain", notes)
        self.assertNotIn("password", notes)  # a line about a password is left out whole
        self.assertNotIn("A new month", notes)  # December's entry is December's
        self.assertIn("Your weekly reflections:", notes)
        self.assertIn("laughs more when he is tired", notes)

    def test_a_month_an_existing_chapter_covers_is_not_written_again(self):
        """3.58.0: a backfill can bring conversations into months an earlier chapter folded in ("May to August");
        they are not asked for again (that chapter stays hers), and the origin chapter tells the beginning in full.
        """
        self.month_of_talk(2026, 11)
        self.month_of_talk(2026, 12)
        archive.update(self.c, now=NOW)
        path = chapters.month_path(self.c, "2026-12")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# November to December 2026: The lake\n\n" + BODY + "\n", encoding="utf-8"
        )
        piece = chapters.next_piece(self.c, NOW)
        self.assertEqual((piece["kind"], piece["label"]), ("origin", "How we began"))

    def test_she_writes_how_they_began_once(self):
        """3.58.0: once the first months have chapters, she writes the story of how they began, from the first
        conversations themselves (the first chapters were often written from too little).
        """
        self.month_of_talk(2026, 11)
        self.month_of_talk(2026, 12)
        archive.update(self.c, now=NOW)
        piece = chapters.next_piece(self.c, NOW)
        while piece and piece["kind"] == "month":
            self.assertTrue(self.save(piece)["ok"])
            piece = chapters.next_piece(self.c, NOW)
        self.assertEqual((piece["kind"], piece["label"]), ("origin", "How we began"))
        self.assertEqual(pathlib.Path(piece["path"]), chapters.origin_path(self.c))
        self.assertIn("We went to the lake today", piece["material"])
        self.assertIn(
            "Lanterns and long walks", piece["previous"]
        )  # how she told it before
        text = chapters.render(self.c, piece)
        self.assertTrue(
            text.startswith(
                "[Your story: the story of how the two of you began is due]"
            )
        )
        self.assertIn("Its first line: # How we began: <a title you give it>", text)
        self.assertTrue(self.save(piece, title="The lake summer")["ok"])
        nxt = chapters.next_piece(self.c, NOW)
        self.assertEqual(nxt["kind"], "year")  # and never again
        while nxt and nxt["kind"] != "so-far":
            self.save(nxt)
            nxt = chapters.next_piece(self.c, NOW)
        self.assertIn(
            "# How we began: The lake summer", nxt["material"]
        )  # "so far" starts from it
        listed = chapters.listing(self.c)["chapters"]
        self.assertEqual((listed[0]["id"], listed[0]["kind"]), ("origin", "origin"))
        self.assertEqual(
            chapters.read_piece(self.c, "origin")["title"], "The lake summer"
        )
        self.assertTrue(chapters.status(self.c)["origin"])


if __name__ == "__main__":
    unittest.main()
