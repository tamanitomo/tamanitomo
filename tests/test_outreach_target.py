"""Her usual channel (3.67.3): where her own messages go when they name none is outreach_target, not always Telegram.

The outbox, the dispatcher, the outreach command, a plain Hermes send (the "chat" alert) and a watch-along reaction
all fell back to Telegram, even for someone whose home channel is Matrix; and a watch-along reaction meant for
Matrix went to the TV screen instead.
"""

import datetime as dt
import json
import subprocess
import sys
from unittest.mock import patch

import pytest

import companion_config as cc
import companion_dispatch as dispatch
import companion_outbox as outbox
import companion_outreach as outreach
import companion_watchalong as watchalong

DAY = dt.datetime(2026, 9, 10, 14, 0, tzinfo=dt.timezone.utc)


@pytest.fixture(autouse=True)
def past_just_met():
    """Past Just Met, whose one-message-a-day rule is tested apart."""
    import companion_gates

    with patch.object(companion_gates, "stage_now", return_value=1):
        yield


def make(tmp_path, **kw):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        timezone="UTC",
        hermes_root=tmp_path / "home",
        vault=tmp_path / "vault",
        **kw,
    )
    c.life.mkdir(parents=True, exist_ok=True)
    return c


def queued(c, **kw):
    entry = {"kind": "text", "body": "The kite is up.", "reason": "test", **kw}
    return outbox.queue(c, entry, DAY)["entry"]


def sent_to(sent):
    return lambda c, body, target: sent.append(target) or {"outcome": "sent"}


def test_telegram_stays_the_default(tmp_path):
    c = make(tmp_path)
    assert c.outreach_target == "telegram"
    assert queued(c)["target"] == "telegram"


def test_a_message_naming_no_channel_goes_to_her_usual_one(tmp_path):
    c = make(tmp_path, outreach_target="matrix")
    assert queued(c)["target"] == "matrix"
    named = queued(c, body="The string held.", target="telegram")
    assert named["target"] == "telegram"  # a message that names its channel keeps it


@pytest.mark.parametrize("bad", ["watch", "Robin", "matrix:two words", "pager"])
def test_only_a_chat_platform_can_be_her_usual_channel(tmp_path, bad):
    with pytest.raises(ValueError, match="outreach_target"):
        make(tmp_path, outreach_target=bad)


def test_a_platform_with_its_chat_is_accepted(tmp_path):
    c = make(tmp_path, outreach_target="matrix:!room:example.org")
    assert outbox.default_target(c) == "matrix:!room:example.org"


def test_the_dispatcher_sends_where_she_usually_writes(tmp_path):
    c = make(tmp_path, outreach_target="matrix")
    sent = []
    with patch.object(dispatch, "hermes_send_result", sent_to(sent)):
        dispatch.deliver(c, {"id": "msg-1", "content": "text", "body": "Up it goes."})
    assert sent == ["matrix"]


def test_a_photo_kept_off_the_watch_goes_to_her_usual_chat(tmp_path):
    import companion_media_review as review

    c = make(tmp_path, outreach_target="matrix")
    photo = tmp_path / "kite.png"
    photo.write_bytes(b"\x89PNG not really")
    review.write_metadata(photo, {"intimate": True})
    sent = []
    with (
        patch("companion_media_review.ensure_delivery", lambda *a, **k: None),
        patch.object(
            dispatch, "device_send_result", side_effect=AssertionError("a device")
        ),
        patch.object(dispatch, "hermes_send_result", sent_to(sent)),
    ):
        dispatch.deliver(
            c,
            {
                "id": "msg-3",
                "content": "image",
                "media_path": str(photo),
                "body": "The kite, high up",
                "target": "watch",
            },
        )
    assert sent == ["matrix"]


def test_a_send_that_names_no_channel_uses_her_usual_one(tmp_path):
    c = make(tmp_path, outreach_target="matrix")
    asked = []

    def invoke(c, body, target):
        asked.append(target)
        return subprocess.CompletedProcess([], 0, json.dumps({"success": True}), "")

    with patch.object(dispatch, "_invoke", invoke):
        dispatch.hermes_send(c, "Something stopped working.")  # the "chat" alert's call
    assert asked == ["matrix"]


def test_the_outreach_command_queues_for_her_usual_channel(tmp_path, capsys):
    c = make(tmp_path, outreach_target="matrix")
    c.save()
    argv = ["companion_outreach.py", "--home", str(c.home), "send"]
    with patch.object(sys, "argv", argv + ["--message", "The kite is up."]):
        assert outreach.main() == 0
    assert json.loads(capsys.readouterr().out)["queued"] is True
    assert [e["target"] for e in outbox.fold(c)] == ["matrix"]


def test_a_watch_along_reaction_for_matrix_reaches_the_chat_not_the_screen(tmp_path):
    c = make(tmp_path)
    chats = []
    with (
        patch.object(watchalong, "targets", lambda c, now_playing: ["matrix"]),
        patch.object(
            watchalong,
            "to_chat",
            lambda c, text, platform=None: chats.append(platform) or platform,
        ),
        patch.object(watchalong, "to_screen", side_effect=AssertionError("the TV")),
    ):
        reached = watchalong.deliver(
            c, {"session": "s1"}, {"say": "Oh no.", "buzz": ""}
        )
    assert reached == ["matrix"] and chats == ["matrix"]
