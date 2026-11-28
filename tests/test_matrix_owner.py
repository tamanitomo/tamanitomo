"""Matrix as one of the human's own channels (3.62.0).

A companion talked to over Matrix (Hermes's Matrix adapter, a private homeserver) was invisible to the archive, recall
and the chapters: only Telegram and this machine's own clients counted as the human's. Now a Matrix direct chat with
the human's own Matrix ID (the owner file's "matrix" list, or a single MATRIX_ALLOWED_USERS entry) is theirs, like a
Telegram DM; anyone else, and any group room, is not.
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
import companion_transcript as transcript  # noqa: E402
from chat_fixtures import OWNER_TELEGRAM, HermesStore  # noqa: E402

TZ = ZoneInfo("America/New_York")
ROBIN = "@robin:example.org"


def at(day, hour, minute=0):
    return dt.datetime(2026, 11, day, hour, minute, tzinfo=TZ).timestamp()


class MatrixOwnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.c = cc.Companion(
            agent="Nova", human="Robin", profile="nova", timezone="America/New_York",
            hermes_root=self.tmp / ".hermes", vault=self.tmp / "vault",
        )  # fmt: skip
        self.c.home.mkdir(parents=True)
        self.store = HermesStore(self.c.home)

    def owner_file(self, **values):
        (self.c.home / ".tamanitomo-chat-owner.json").write_text(
            json.dumps(values), encoding="utf-8"
        )

    def room(self, ident, user, chat_type="dm"):
        self.store.session(ident, "matrix", started=at(20, 9), user_id=user, chat_id=f"!{ident}:example.org",
                           chat_type=chat_type)  # fmt: skip

    def archived(self):
        path = self.c.data / "conversations" / "2026" / "2026-11.jsonl"
        return (
            [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            if path.exists()
            else []
        )

    def test_a_matrix_dm_with_the_human_is_theirs(self):
        self.owner_file(telegram=[OWNER_TELEGRAM], matrix=[ROBIN])
        self.room("dm", ROBIN)
        self.store.say("dm", "user", "Hey, it's me on Matrix now", at(20, 21))
        self.store.say(
            "dm", "assistant", "Look at you, all private and encrypted", at(20, 21, 1)
        )
        archive.update(self.c)
        rows = self.archived()
        self.assertEqual(
            [(r["who"], r["channel"]) for r in rows],
            [("owner", "Matrix"), ("companion", "Matrix")],
        )

    def test_someone_else_or_a_group_room_is_not(self):
        self.owner_file(matrix=[ROBIN])
        self.room("other", "@sam:example.org")
        self.store.say("other", "user", "I am not Robin", at(20, 21))
        self.room("group", ROBIN, chat_type="group")
        self.store.say("group", "user", "Hello everyone", at(20, 22))
        archive.update(self.c)
        self.assertEqual(self.archived(), [])

    def test_a_single_allowed_matrix_user_is_the_owner_without_a_file(self):
        (self.c.home / ".env").write_text(
            f"TELEGRAM_ALLOWED_USERS={OWNER_TELEGRAM}\nMATRIX_ALLOWED_USERS={ROBIN}\n",
            encoding="utf-8",
        )
        binding = transcript.owner_binding(self.c)
        self.assertEqual(
            (binding.telegram, binding.matrix), ((OWNER_TELEGRAM,), (ROBIN,))
        )

    def test_a_malformed_matrix_id_is_ignored(self):
        self.owner_file(matrix=["robin", "@robin", "@Robin Smith:example.org", ROBIN])
        self.assertEqual(transcript.owner_binding(self.c).matrix, (ROBIN,))


if __name__ == "__main__":
    unittest.main()
