"""Watching together, live: she follows the dialogue of what the human plays and may say something now and then.

Subtitles are read once, the playhead is carried forward between the server's reports, a seek skips lines without
reacting to them, she never sees a line past the playhead, the pace setting decides how often she is asked, silence
is a fine answer, and what she says reaches the human where they last talked, the device bridge, a chat or the TV.
"""

import datetime as dt
import http.server
import json
import pathlib
import sys
import threading
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kit/scripts"), str(ROOT)]

import companion_config as cc  # noqa: E402
import companion_context as context  # noqa: E402
import companion_watchalong as wa  # noqa: E402

TOKEN = "media-token-xyz"
BRIDGE = "bridge-token-abc"
SRT = """﻿1
00:00:05,000 --> 00:00:07,000
<i>[distant thunder]</i>

2
00:02:30,000 --> 00:02:32,000
Pass the salt, would you?

3
00:41:30,000 --> 00:41:33,200
I'll always love you,
no matter what.

4
00:43:00,000 --> 00:43:02,000
Promise me you won't leave.

5
00:44:10,000 --> 00:44:12,000
The ferry leaves at noon.

6
00:58:00,000 --> 00:58:03,000
Will you marry me?

7
01:20:00,000 --> 01:20:02,000
Goodbye, captain.
"""
VTT = """WEBVTT

00:01.000 --> 00:02.500 align:start
<v Captain>Hold fast!</v>

1:02:03.400 --> 1:02:05.000
We reached the shore.
"""


class Fake(http.server.BaseHTTPRequestHandler):
    """Plex, Jellyfin and a device bridge, as far as the follower asks them."""

    routes = {}
    posts = []

    def _ok(self):
        auth = self.headers.get("Authorization", "")
        return (
            self.headers.get("X-Plex-Token") == TOKEN
            or (
                auth.startswith("MediaBrowser ")
                and f'Token="{TOKEN}"' in auth
                and 'DeviceId="' in auth
            )
            or auth == f"Bearer {BRIDGE}"
        )

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        body = Fake.routes.get(url.path)
        if not self._ok():
            self.send_response(401)
            self.end_headers()
            return
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = body(url) if callable(body) else body
        raw = data if isinstance(data, str) else json.dumps(data)
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain" if isinstance(data, str) else "application/json",
        )
        self.end_headers()
        self.wfile.write(raw.encode())

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        Fake.posts.append(
            {
                "path": self.path,
                "body": body,
                "auth": self.headers.get("Authorization", ""),
            }
        )
        if not self._ok():
            self.send_response(401)
            self.end_headers()
            return
        reply = (
            {"delivered": ["watch"], "id": body.get("id")}
            if self.path == "/knock"
            else {}
        )
        self.send_response(200 if self.path == "/knock" else 204)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if self.path == "/knock":
            self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    Fake.routes, Fake.posts = {}, []
    httpd = http.server.HTTPServer(("127.0.0.1", 0), Fake)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova", human="Robin", hermes_root=tmp_path / "hermes", vault=tmp_path / "vault",
        timezone="UTC", soul_in_vault=False,
    )  # fmt: skip
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.soul_dir.mkdir(parents=True, exist_ok=True)
    (c.home / "SOUL.md").write_text(
        "Nova: warm, wry, quick to tease.", encoding="utf-8"
    )
    c.save()
    return c


def connect(c, url, kind="plex"):
    token = c.home / "secrets" / "media.token"
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(TOKEN + "\n", encoding="utf-8")
    c.media_server, c.media_kind, c.media_token_file = url, kind, str(token)
    c.sensors = ["viewing"]
    c.watchalong = "occasional"
    return c


# ---- subtitles --------------------------------------------------------------------------------------------------
def test_subrip_and_webvtt_become_clean_lines():
    cues = wa.parse_subtitles(SRT)
    assert cues[0].text == "[distant thunder]"
    assert cues[2] == wa.Cue(
        2_490_000, 2_493_200, "I'll always love you, no matter what."
    )
    vtt = wa.parse_subtitles(VTT)
    assert [c.text for c in vtt] == ["Hold fast!", "We reached the shore."]
    assert vtt[1].start == 3_723_400
    assert wa.parse_subtitles("garbage\n\n12\nnot a time\nwords") == []


def test_the_window_never_reaches_past_the_playhead():
    track = wa.Track(wa.parse_subtitles(SRT))
    at = 2_493_200
    assert [c.text for c in track.window(at)] == [
        "I'll always love you, no matter what."
    ]
    assert all(c.end <= at for c in track.window(at, span_ms=10**9))
    assert [c.text for c in track.ended_between(2_400_000, 2_500_000)] == [
        "I'll always love you, no matter what."
    ]


def test_what_lands_and_what_does_not():
    cues = {c.text: c for c in wa.parse_subtitles(SRT)}
    length = 7_200_000
    strong, _ = wa.score(
        cues["I'll always love you, no matter what."], 2_493_200, length
    )
    plain, _ = wa.score(cues["The ferry leaves at noon."], 2_652_000, length)
    proposal, kind = wa.score(cues["Will you marry me?"], 3_483_000, length)
    assert strong >= wa.PACE["occasional"]["threshold"] and plain == 0
    assert proposal >= wa.PACE["moments"]["threshold"] and "a proposal" in kind
    opening, _ = wa.score(cues["[distant thunder]"], 7_000, length)
    credits, _ = wa.score(cues["Goodbye, captain."], length - 60_000, length)
    assert opening == 0 and credits == 0


def test_the_playhead_runs_on_between_reports_and_a_jump_is_a_seek():
    head = wa.Playhead()
    assert head.update(60_000, "playing", 100.0) is True
    assert head.estimate(105.0) == 65_000
    assert (
        head.update(60_000, "playing", 108.0) is False
    )  # the player has not reported since: no jump back
    assert head.estimate(108.0) == 68_000
    assert (
        head.update(66_000, "playing", 110.0) is False
    )  # a report two seconds old: the estimate stands
    assert head.estimate(110.0) == 70_000
    assert (
        head.update(71_000, "playing", 110.0) is False
        and head.estimate(110.0) == 71_000
    )  # ahead: taken
    assert (
        head.update(71_500, "paused", 120.0) is False and head.estimate(500.0) == 71_500
    )  # paused: frozen
    assert head.update(2_400_000, "playing", 501.0) is True
    assert head.update(2_380_000, "playing", 510.0) is True  # well behind: a seek back
    head.update(2_390_000, "playing", 520.0)
    assert (
        head.update(2_393_000, "playing", 523.0) is False
    )  # a short skip back shows twice running
    assert (
        head.update(2_394_000, "playing", 524.0) is False
        and head.estimate(524.0) == 2_394_000
    )


# ---- the follower ------------------------------------------------------------------------------------------------
class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def playing_at(position_ms, state="playing", key="film-1", can_message=False):
    return {
        "server": "plex", "key": key, "what": "movie", "show": None, "season": None, "episode": None,
        "title": "Harbor Lights", "year": 2019, "position_ms": position_ms, "length_ms": 7_200_000,
        "state": state, "session": "s1", "client": "Den", "can_message": can_message,
        "subtitle_stream": None, "media_source": None, "summary": "Two clockmakers fall out.",
    }  # fmt: skip


def follower(c, script, replies=None, notes=None, fetch=None, glimpses=None):
    """A follower on fakes: `script` maps clock time to what the server reports. Notes are written in step; each
    note call answers from `notes`, then "Note N."; a fold answers "The story so far, folded.".
    """
    clock = Clock()
    asked, sent, seen, count = [], [], [], [0]

    def see(_c, messages):
        seen.append(messages)
        if "running story" in messages[0]["content"]:
            return "The story so far, folded."
        count[0] += 1
        return notes.pop(0) if notes else f"Note {count[0]}."

    def read(_c):
        # Like a server: the player reports every ten seconds, so the position it gives is up to that stale.
        current, since = None, None
        for t in sorted(script):
            if t <= clock.t:
                current, since = script[t], t
        if not current:
            return []
        if current["state"] == "playing":
            reported = since + ((clock.t - since) // 10) * 10
            return [
                {
                    **current,
                    "position_ms": current["position_ms"]
                    + int((reported - since) * 1000),
                }
            ]
        return [current]

    def speak(_c, messages):
        asked.append(messages)
        answer = (
            (replies or []).pop(0) if replies else '{"say": "aww, same", "buzz": "tap"}'
        )
        return answer, "test-model"

    def send(_c, now_playing, said):
        sent.append(said)
        return ["watch"]

    f = wa.Follower(
        c,
        clock=clock,
        read=read,
        fetch=fetch or (lambda _c, _p: (SRT, "1")),
        speak=speak,
        send=send,
        see=see,
        frames=glimpses or (lambda *_a, **_k: []),
        threaded=False,
    )
    f.seen = seen
    return f, clock, asked, sent


def run_until(f, clock, until):
    while clock.t < until:
        wait = f.tick()
        clock.t += min(wait, 1.0)


def test_she_says_something_at_a_line_that_lands_and_never_sees_ahead(
    companion, server
):
    c = connect(companion, server)
    c.device_bridge_url = server + "/knock"
    f, clock, asked, sent = follower(c, {1000.0: playing_at(2_480_000)})
    run_until(f, clock, 1030.0)
    assert len(asked) == 1 and sent == [{"say": "aww, same", "buzz": "tap"}]
    user = asked[0][1]["content"]
    assert ">> [41:30] I'll always love you, no matter what." in user
    assert (
        "Promise me" not in user and "marry" not in user
    )  # what comes later is never shown
    assert "Harbor Lights" in user and "Robin" in asked[0][0]["content"]
    rows = [
        json.loads(line)
        for line in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    said = [r for r in rows if r["event"] == "said"]
    assert said[0]["said"] == "aww, same" and said[0]["line"].startswith(
        "I'll always love you"
    )


def test_the_pace_keeps_her_from_talking_over_the_film(companion, server):
    c = connect(companion, server)
    # 41:30 lands, and 43:00 ("Promise me") lands too, inside the nine-minute gap: one call only.
    f, clock, asked, _sent = follower(c, {1000.0: playing_at(2_480_000)})
    run_until(f, clock, 1000.0 + 200)
    assert len(asked) == 1
    c.watchalong = "commentary"
    f2, clock2, asked2, _ = follower(c, {1000.0: playing_at(2_480_000)})
    run_until(f2, clock2, 1000.0 + 200)
    assert (
        len(asked2) == 1
    )  # commentary waits 150 s: the second line at +105 s is still too soon
    c.watchalong = "quiet"
    f3, clock3, asked3, _ = follower(c, {1000.0: playing_at(2_480_000)})
    run_until(f3, clock3, 1030.0)
    assert asked3 == [] and wa.scene_now(
        c
    )  # quiet: no word of her own, but she knows the scene


def test_a_seek_past_a_line_is_not_a_reaction(companion, server):
    c = connect(companion, server)
    f, clock, asked, _ = follower(
        c, {1000.0: playing_at(2_400_000), 1006.0: playing_at(2_700_000)}
    )
    run_until(f, clock, 1030.0)
    assert asked == []  # 41:30 was jumped over, never heard


def test_a_pause_holds_everything(companion, server):
    c = connect(companion, server)
    f, clock, asked, _ = follower(c, {1000.0: playing_at(2_480_000, state="paused")})
    run_until(f, clock, 1300.0)
    assert asked == []
    assert "paused at 41:20" in wa.scene_now(c)


def test_silence_is_an_answer(companion, server):
    c = connect(companion, server)
    f, clock, asked, sent = follower(
        c, {1000.0: playing_at(2_480_000)}, replies=['{"say": ""}']
    )
    run_until(f, clock, 1030.0)
    assert len(asked) == 1 and sent == []
    events = [
        json.loads(line)["event"]
        for line in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    assert "silent" in events and "said" not in events


def test_replies_are_read_kindly():
    assert wa.parse_reply('Sure! {"say": "  oh   stop  ", "buzz": "nudge"}') == {
        "say": "oh stop",
        "buzz": "nudge",
    }
    assert wa.parse_reply("SILENT") is None
    assert wa.parse_reply('{"say": "hm", "buzz": "earthquake"}')["buzz"] == "message"
    assert len(wa.parse_reply(json.dumps({"say": "x" * 500}))["say"]) == wa.SAY_CHARS


# ---- seeing it, and keeping the story --------------------------------------------------------------------------------
def with_video(_c, _p):
    return {"raw": SRT, "stream": "1", "why": "", "read": None,
            "video": {"path": "/library/parts/9/9/film.mkv", "kbps": 4000}}  # fmt: skip


def glimpses_into(record):
    """A stand-in for reading frames off the server: a file per moment asked for."""

    def grab(_view, video, moments, folder):
        folder.mkdir(parents=True, exist_ok=True)
        out = []
        for ms in moments:
            path = folder / f"{ms}.jpg"
            path.write_bytes(b"\xff\xd8 a stand-in picture")
            out.append((ms, path))
        record.append((video, list(moments), folder))
        return out

    return grab


def test_a_cut_off_answer_keeps_her_words_and_a_cut_off_note_is_none(
    companion, monkeypatch
):
    # Claude thinks within max_tokens: at 200 her reactions stopped mid-JSON and read as silence
    cut = '{"say": "Oh, that line. \'Every single time.\' I\'d tell you that too.", "buzz": "'
    assert wa.parse_reply(cut) == {
        "say": "Oh, that line. 'Every single time.' I'd tell you that too.", "buzz": "message"}  # fmt: skip
    assert wa.parse_reply('{"say": "ditto", "buzz": "tap"') == {
        "say": "ditto",
        "buzz": "tap",
    }
    assert (
        wa.parse_reply('{"say": "I was going to') is None
    )  # her words themselves cut: nothing
    quoted = wa.parse_reply(
        '{"say": "\\"No matter what.\\" Mm. Me too.", "buzz": "tap"}'
    )
    assert (
        quoted["say"] == '"No matter what." Mm. Me too.'
    )  # a quoted phrase keeps both its quotes
    assert (
        wa.parse_reply('{"say": "\\"ditto\\""}')["say"] == "ditto"
    )  # wrapped whole: unwrapped
    import companion_worker_model as worker_model

    seen = {}

    def complete(_c, payload, route, **_k):
        seen["max_tokens"] = payload["max_tokens"]
        return {
            "content": "A man crosses a roof",
            "finish_reason": "length",
            "model": "m",
        }

    monkeypatch.setattr(
        worker_model,
        "resolve",
        lambda _c, tier="loops": {"model": "m", "provider": "p"},
    )
    monkeypatch.setattr(worker_model, "complete", complete)
    with pytest.raises(ValueError):
        wa.describe(
            companion, [{"role": "user", "content": "note this"}]
        )  # half a note is not a note
    assert seen["max_tokens"] >= 4000
    wa.ask(companion, [{"role": "user", "content": "would you say something?"}])
    assert seen["max_tokens"] >= 1000  # room to think and still close the answer


def test_the_characters_come_from_the_server(companion, server):
    # names as the server spells them, so the note can say "Juniper" once the dialogue makes clear who that is
    c = connect(companion, server, kind="jellyfin")
    Fake.routes.update({
        "/Users": [{"Id": "u1", "Name": "robin", "Policy": {"IsAdministrator": True}}],
        "/Users/u1/Items/ep9": {"SeriesId": "s1", "People": [
            {"Name": "A. Actor", "Role": "Juniper Vale (voice)", "Type": "Actor"},
            {"Name": "B. Director", "Role": "", "Type": "Director"}]},
        "/Users/u1/Items/s1": {"Overview": "In a harbor town, two clockmakers keep its tower running.", "People": [
            {"Name": "A. Actor", "Role": "Juniper Vale", "Type": "Actor"},
            {"Name": "C. Actor", "Role": "Captain Ivo / Narrator", "Type": "Actor"}]},
    })  # fmt: skip
    cast, about = wa.cast_of(c, {"server": "jellyfin", "key": "ep9", "what": "episode"})
    assert cast == ["Juniper Vale", "Captain Ivo"] and about.startswith(
        "In a harbor town"
    )
    told = wa.note_messages(c, playing_at(0), (0, 120_000), [], [], "", cast, about)[1][
        "content"
    ]
    assert "Characters (as the server spells them): Juniper Vale, Captain Ivo" in told
    assert "The show: In a harbor town" in told
    scene = wa.render_scene(
        c, {"title": "Harbor Lights", "position_ms": 0, "cast": cast}
    )
    assert "Characters: Juniper Vale, Captain Ivo." in scene
    c = connect(companion, server)  # Plex: the film's roles
    Fake.routes["/library/metadata/91"] = {"MediaContainer": {"Metadata": [
        {"Role": [{"tag": "Some Actor", "role": "Brian"}, {"tag": "Other", "role": "Roman"}]}]}}  # fmt: skip
    assert wa.cast_of(c, {"server": "plex", "key": "91", "what": "movie"}) == (
        ["Brian", "Roman"],
        "",
    )
    assert wa.cast_of(c, {"server": "plex", "key": "404", "what": "movie"}) == (
        [],
        "",
    )  # none known: none named


def test_signs_and_songs_tracks_are_never_followed():
    streams = [
        {"id": "3", "text": True, "sidecar": False, "forced": False, "hi": False, "lang": "eng", "title": "Signs / Songs"},
        {"id": "4", "text": True, "sidecar": False, "forced": False, "hi": False, "lang": "eng", "title": "Dialogue"},
    ]  # fmt: skip
    assert wa._choose(streams, None)["id"] == "4"
    assert (
        wa._choose(streams, "3")["id"] == "4"
    )  # a dub shows only the signs; the dialogue is still followed
    assert wa._choose(streams[:1], None) is None  # signs only: listened to instead
    assert wa._choose([{**streams[1], "title": "English [Full]"}], None)["id"] == "4"


def test_she_listens_in_her_own_language_or_not_at_all(companion):
    assert wa._audio([{"index": 1, "lang": "jpn"}, {"index": 2, "lang": "eng"}]) == 2
    assert (
        wa._audio([{"index": 1, "lang": "jpn"}]) is False
    )  # the speech model would only invent English
    assert wa._audio([{"index": 1, "lang": ""}]) is None and wa._audio([]) is None
    plan = {"read": {"path": "/x", "index": None, "kbps": 1, "audio": 2}}
    assert "0:2" in wa.Reader(companion, plan, wa.Track(), 0, realtime=False).command(
        "http://x"
    )
    row = {"server": "jellyfin", "key": "abc", "media_source": "abc", "kbps": 9000, "subtitle_stream": None,
           "streams": [{"Type": "Audio", "Index": 1, "Language": "jpn"},
                       {"Type": "Subtitle", "Index": 3, "Language": "eng", "IsTextSubtitleStream": False,
                        "Title": "Dialogue"}]}  # fmt: skip
    plan = wa.dialogue(companion, row)
    assert plan["read"] is None and "another language" in plan["why"]
    assert plan["video"]["path"].startswith(
        "/Videos/abc/stream?static=true"
    )  # it can still be seen
    row["streams"].insert(0, {"Type": "Audio", "Index": 0, "Language": "eng"})
    assert wa.dialogue(companion, row)["read"]["audio"] == 0
    # a Jellyfin session gives no bitrate: the streams' own rates are added up, so a heavy file is not read in full
    del row["kbps"]
    row["streams"] += [{"Type": "Video", "Index": 9, "BitRate": 52_000_000}]
    plan = wa.dialogue(companion, row)
    assert plan["read"]["kbps"] == 52_000 and plan["video"]["kbps"] == 52_000
    assert wa.can_read(companion, plan)[0] is False


def test_she_keeps_the_story_as_it_plays_and_never_past_the_playhead(companion, server):
    c = connect(companion, server)
    c.watchalong = (
        "quiet"  # she never speaks up on her own; the story is kept all the same
    )
    f, clock, asked, _sent = follower(
        c,
        {1000.0: playing_at(2_400_000)},
        notes=["Two clockmakers argue in a workshop; one says he will always love her.",
               "She asks him to promise he won't leave."],
    )  # fmt: skip
    run_until(f, clock, 1275.0)
    first, second = f.story.open_notes()
    assert first["text"].startswith("Two clockmakers") and second["text"].startswith(
        "She asks him"
    )
    assert first["from"] == 2_400_000 and first["to"] - first["from"] >= wa.BEAT_MS
    assert second["from"] == first["to"]  # one stretch after another
    told = f.seen[0][1]["content"]
    assert "I'll always love you, no matter what." in told
    assert (
        "Promise me you won't leave." not in told
    )  # said after that stretch: not known yet
    assert "Promise me you won't leave." in f.seen[1][1]["content"]
    assert all(
        isinstance(m[1]["content"], str) for m in f.seen
    )  # no sight: no pictures
    assert asked == []
    scene = wa.scene_now(c)
    assert "The story so far" in scene
    assert scene.index("Two clockmakers") < scene.index("She asks him")
    assert (
        len(wa.Story(c, playing_at(2_640_000)).open_notes()) == 2
    )  # kept: tomorrow goes on from here


def test_with_sight_she_glimpses_each_stretch_and_a_seek_starts_a_new_one(
    companion, server
):
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    grabbed = []
    f, clock, _asked, _sent = follower(
        c, {1000.0: playing_at(600_000), 1060.0: playing_at(3_000_000)}, fetch=with_video,
        glimpses=glimpses_into(grabbed),
    )  # fmt: skip
    run_until(f, clock, 1200.0)
    notes = f.story.open_notes()
    assert (
        len(notes) == 1 and notes[0]["from"] == 3_000_000
    )  # the minute before the skip is never noted
    video, moments, folder = grabbed[0]
    assert (
        video["path"] == "/library/parts/9/9/film.mkv"
        and len(moments) == wa.BEAT_FRAMES
    )
    assert all(
        3_000_000 <= m <= notes[0]["to"] for m in moments
    )  # only what was watched
    assert not folder.exists()  # deleted once the note was written
    content = f.seen[0][1]["content"]
    pictures = [part for part in content if part["type"] == "image_url"]
    assert len(pictures) == wa.BEAT_FRAMES
    assert pictures[0]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert f"{wa.BEAT_FRAMES} glimpses of the screen follow" in content[0]["text"]
    assert notes[0]["frames"] == wa.BEAT_FRAMES and notes[0]["lines"] == 0


def test_a_refused_glimpse_falls_back_to_what_was_said(companion, server):
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    f, clock, _asked, _sent = follower(
        c, {1000.0: playing_at(2_400_000)}, fetch=with_video, glimpses=glimpses_into([]),
        notes=["", "He tells her he will always love her."],
    )  # fmt: skip
    run_until(f, clock, 1125.0)
    assert [n["text"] for n in f.story.open_notes()] == [
        "He tells her he will always love her."
    ]
    assert isinstance(f.seen[0][1]["content"], list) and isinstance(
        f.seen[1][1]["content"], str
    )


def test_a_word_mid_film_gets_a_note_on_the_last_minute_first(companion, server):
    # "that jump!": the two-minute note has not reached it yet; her reply asks for one and waits a few seconds
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    grabbed = []
    f, clock, _asked, _sent = follower(
        c,
        {1000.0: playing_at(600_000)},
        fetch=with_video,
        glimpses=glimpses_into(grabbed),
    )
    run_until(f, clock, 1050.0)
    f._write_scene(clock.t)
    assert f.story.open_notes() == []

    def beside(_seconds):  # the follower runs on while her reply waits
        clock.t += 0.4
        f.tick()

    assert wa.catch_up(c, wait_s=5, sleep=beside) is True
    (note,) = f.story.open_notes()
    assert note["from"] == 600_000 and note["to"] >= 649_000
    assert (
        len(grabbed[0][1]) == 3
    )  # a short stretch: fewer glimpses, so the note comes sooner
    assert not wa.note_request_path(c).exists()
    assert "Note 1." in wa.scene_now(
        c
    )  # read as saved, though the scene was written before it
    assert (
        wa.catch_up(c, wait_s=5, sleep=beside) is False
    )  # the newest note is fresh: no waiting
    # an old request is not acted on; without sight there is nothing to wait for
    wa.note_request_path(c).write_text(json.dumps({"at": 0}), encoding="utf-8")
    run_until(f, clock, clock.t + 30)
    assert len(f.story.open_notes()) == 1 and not wa.note_request_path(c).exists()
    c.watchalong_sight = False
    run_until(f, clock, clock.t + 30)
    assert wa.catch_up(c, wait_s=5, sleep=beside) is False


def test_a_standout_moment_on_screen_can_get_a_word_from_her(companion, server):
    # a fight with no words in it never scored as a line; seen, it can be her moment (at the same pace)
    c = connect(companion, server)
    c.watchalong_sight = True
    c.device_bridge_url = server + "/knock"
    f, clock, asked, sent = follower(
        c, {1000.0: playing_at(600_000)}, fetch=with_video, glimpses=glimpses_into([]),
        notes=["A white-haired boy leaps from a rooftop onto the beast.\nSTANDOUT: yes",
               "They walk home in the rain.\nSTANDOUT: no", "Another huge leap.\nSTANDOUT: yes"],
    )  # fmt: skip
    run_until(f, clock, 1125.0)
    (note,) = f.story.open_notes()
    assert (
        note["text"] == "A white-haired boy leaps from a rooftop onto the beast."
    )  # the flag is not kept
    assert len(asked) == 1 and sent == [{"say": "aww, same", "buzz": "tap"}]
    user = asked[0][1]["content"]
    assert (
        "What you just saw on screen (your note on the last stretch): A white-haired boy"
        in user
    )
    assert "about what you just saw?" in user and ">>" not in user
    rows = [
        json.loads(x) for x in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    assert [r for r in rows if r["event"] == "said"][0]["line"].startswith(
        "(on screen) A white-haired boy"
    )
    run_until(
        f, clock, 1365.0
    )  # a plain stretch, then a standout one inside the nine-minute gap
    assert len(asked) == 1


def test_a_note_he_asked_for_never_adds_a_word_of_her_own(companion, server):
    c = connect(companion, server)
    c.watchalong_sight = True
    c.device_bridge_url = server + "/knock"
    f, clock, asked, _sent = follower(
        c, {1000.0: playing_at(600_000)}, fetch=with_video, glimpses=glimpses_into([]),
        notes=["He leaps from the roof.\nSTANDOUT: yes"],
    )  # fmt: skip
    run_until(f, clock, 1050.0)
    f._write_scene(clock.t)

    def beside(_seconds):
        clock.t += 0.4
        f.tick()

    assert wa.catch_up(c, wait_s=5, sleep=beside) is True
    assert asked == []  # he is already talking to her about it


def test_older_notes_fold_into_the_story_so_far(companion, server):
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    f, clock, _asked, _sent = follower(
        c, {1000.0: playing_at(600_000)}, fetch=with_video, glimpses=glimpses_into([])
    )
    run_until(f, clock, 1000.0 + 10 * 120 + 5)
    story = f.story
    assert story.so_far == "The story so far, folded." and story.folded == 3
    assert len(story.open_notes()) == 7
    folds = [m for m in f.seen if "running story" in m[0]["content"]]
    assert len(folds) == 1
    assert (
        "Note 1." in folds[0][1]["content"] and "Note 4." not in folds[0][1]["content"]
    )
    f._write_scene(clock.t)
    scene = wa.scene_now(c)
    assert "The story so far, folded." in scene and "Note 10." in scene
    assert (
        "Note 1." not in scene and "Note 4." not in scene
    )  # folded, or older than the last six


def test_when_it_ends_she_remembers_it_and_can_talk_about_it_after(companion, server):
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    ep1 = {**playing_at(600_000, key="ep-1"), "what": "episode", "show": "Harbor Lights", "season": 1,
           "episode": 1, "length_ms": 1_440_000}  # fmt: skip
    f, clock, _asked, _sent = follower(
        c, {1000.0: ep1, 1400.0: None}, fetch=with_video, glimpses=glimpses_into([])
    )
    run_until(f, clock, 1460.0)
    rows = [
        json.loads(x) for x in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    watched = [r for r in rows if r["event"] == "watched"]
    assert len(watched) == 1 and watched[0]["show"] == "Harbor Lights"
    # the stretch it stopped in (from 16:00, after three two-minute notes) was noted before the fold
    notes = wa.read_story(c, "plex", "ep-1")["notes"]
    assert (
        len(notes) == 4 and notes[-1]["from"] == 960_000 and notes[-1]["to"] >= 990_000
    )
    assert (
        watched[0]["story"] == "The story so far, folded."
        and watched[0]["finished"] is False
    )
    assert wa.scene_now(c) == ""
    after = wa.just_watched(c)
    assert "stopped it at" in after and "The story so far, folded." in after
    text = context.build(
        c, {"extra": {"user_message": "that fight though", "platform": "telegram"}}
    )
    assert "[Just watched together" in text and "The story so far, folded." in text
    assert (
        wa.just_watched(c, dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5))
        == ""
    )
    ep2 = {**ep1, "key": "ep-2", "episode": 2, "position_ms": 0}
    assert wa.previously(c, ep2).endswith(
        "The story so far, folded."
    )  # the next episode knows the last one
    assert wa.previously(c, {**ep2, "show": "Another Show"}) == ""


def test_a_binge_remembers_each_episode_as_the_next_one_starts(companion, server):
    # autoplay goes straight on to the next episode: the last one is remembered, and the next knows it
    c = connect(companion, server)
    c.watchalong, c.watchalong_sight = "quiet", True
    ep1 = {**playing_at(600_000, key="ep-1"), "what": "episode", "show": "Harbor Lights", "season": 1,
           "episode": 1, "length_ms": 1_440_000}  # fmt: skip
    ep2 = {**ep1, "key": "ep-2", "episode": 2, "position_ms": 0}
    f, clock, _asked, _sent = follower(
        c, {1000.0: ep1, 1300.0: ep2}, fetch=with_video, glimpses=glimpses_into([])
    )
    run_until(f, clock, 1310.0)
    rows = [
        json.loads(x) for x in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    watched = [r for r in rows if r["event"] == "watched"]
    assert [r["key"] for r in watched] == ["ep-1"]
    assert f.story is not None and f.story.previously.endswith(
        "The story so far, folded."
    )
    assert "The episode before, which you watched together" in wa.scene_now(c)


def test_a_film_watched_together_before_is_remembered_when_it_plays_again(
    companion, server
):
    c = connect(companion, server)
    c.watchalong = "quiet"
    year_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=370)).isoformat(
        timespec="seconds"
    )
    today = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    rows = [
        {"event": "watched", "at": year_ago, "title": "Harbor Lights (2019)", "server": "plex", "key": "film-1",
         "finished": True, "story": "Two clockmakers fall out over a stolen design, then make up on the pier."},
        {"event": "watched", "at": today, "title": "Harbor Lights (2019)", "server": "plex", "key": "film-1",
         "finished": False, "story": "Earlier tonight."},
    ]  # fmt: skip
    wa.log_path(c).write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    before = wa.watched_before(c, playing_at(0))
    assert (
        before["story"].startswith("Two clockmakers") and before["finished"] is True
    )  # not tonight's: a day+
    f, clock, _asked, _sent = follower(c, {1000.0: playing_at(2_400_000)})
    run_until(f, clock, 1031.0)
    scene = wa.scene_now(c)
    assert (
        "You watched this together before, to the end, on" in scene
        and "Two clockmakers fall out" in scene
    )
    assert (
        wa.watched_before(c, {**playing_at(0, key="film-2"), "title": "Another Film"})
        == {}
    )


def test_what_they_watch_together_and_whether_the_next_episode_is_there(
    companion, server
):
    import companion_viewing as viewing

    c = connect(companion, server, kind="jellyfin")
    now = dt.datetime.now(dt.timezone.utc)
    day = lambda n: (now - dt.timedelta(days=n)).isoformat(
        timespec="seconds"
    )  # noqa: E731
    rows = [
        {"event": "watched", "at": day(40), "show": "", "title": "Old Film", "server": "jellyfin", "key": "f0",
         "finished": True},
        {"event": "watched", "at": day(2), "show": "Harbor Lights", "title": "Harbor Lights S1E1 \u201cThe Pier\u201d",
         "server": "jellyfin", "base": server, "key": "ep1", "finished": True, "position_ms": 1_400_000},
        {"event": "watched", "at": day(1), "show": "", "title": "Night Ferry (2020)", "server": "jellyfin",
         "base": server, "key": "f1", "finished": False, "position_ms": 3_000_000, "length_ms": 6_600_000},
    ]  # fmt: skip
    wa.log_path(c).write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    Fake.routes.update({
        "/Users": [{"Id": "u1", "Name": "robin", "Policy": {"IsAdministrator": True}}],
        "/Users/u1/Items/ep1": {"Id": "ep1", "SeriesId": "s1"},
        "/Shows/s1/Episodes": {"Items": [
            {"Id": "ep1", "Type": "Episode", "Name": "The Pier", "SeriesName": "Harbor Lights",
             "ParentIndexNumber": 1, "IndexNumber": 1},
            {"Id": "ep2", "Type": "Episode", "Name": "The Lighthouse", "SeriesName": "Harbor Lights",
             "ParentIndexNumber": 1, "IndexNumber": 2}]},
    })  # fmt: skip
    asked = []

    def counting(view, kind, key):
        asked.append(key)
        return wa.next_episode(view, kind, key)

    phrases = wa.ours(c, now, wa.next_of_cached(c, lookup=counting))
    assert len(phrases) == 2  # forty days ago is not lately
    assert phrases[0].startswith("Night Ferry (2020), stopped at 50:00 of 1:50:00")
    assert phrases[1].startswith("Harbor Lights, last S1E1 \u201cThe Pier\u201d")
    assert phrases[1].endswith(
        "; the next, S1E2 \u201cThe Lighthouse\u201d, is on the server"
    )
    wa.ours(c, now, wa.next_of_cached(c, lookup=counting))
    assert asked == ["ep1"]  # the server is asked once; the answer is kept for hours
    text = viewing.render(c, now, [], next_of=wa.next_of_cached(c, lookup=counting))
    assert "- Watching together lately: Night Ferry (2020), stopped at" in text


def test_her_words_on_his_screen_only_while_he_has_it_on(companion, server):
    # his watch by default; the screen too only when he turns it on (watching alone), and it lapses by itself
    c = connect(companion, server)
    c.watchalong_reach = ["watch"]
    c.device_bridge_url = server + "/knock"
    row = {**playing_at(0), "can_message": True}
    assert wa.targets(c, row) == ["watch"]
    assert "screen on" in wa._screen_line(c) and "never with family" in wa._screen_line(
        c
    )
    until = wa.set_screen(c, True, hours=2)
    assert wa.targets(c, row) == ["watch", "screen"]
    assert wa.targets(c, {**row, "can_message": False}) == [
        "watch"
    ]  # a player that cannot show it: the watch
    assert "shows on Robin's screen until" in wa._screen_line(
        c
    ) and "screen off" in wa._screen_line(c)
    assert wa.screen_until(c, now=until + 1) == 0  # lapsed: the watch only again
    wa.set_screen(c, False)
    assert wa.targets(c, row) == ["watch"]


def test_a_few_seconds_played_are_not_a_memory(companion, server):
    c = connect(companion, server)
    c.watchalong = "quiet"
    f, clock, _asked, _sent = follower(c, {1000.0: playing_at(2_400_000), 1060.0: None})
    run_until(f, clock, 1100.0)
    rows = [
        json.loads(x) for x in wa.log_path(c).read_text(encoding="utf-8").splitlines()
    ]
    assert not [r for r in rows if r["event"] == "watched"] and wa.just_watched(c) == ""


def test_a_glimpse_is_the_keyframe_at_or_before_its_moment(companion, ranged, tmp_path):
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    # A colour every five seconds, a keyframe every ten: at 17 s the screen is cyan, the keyframe before it (10 s)
    # lime and the one after it (20 s) blue; at 27 s magenta, blue before, white after. Open GOPs with B-frames, as
    # on a Blu-ray: decoding only key frames skips their keyframes and lands at 30 s for both (white).
    colours = ["red", "yellow", "lime", "cyan", "blue", "magenta", "white", "black"]
    parts = ";".join(
        f"color=c={c}:s=160x120:d=5:r=5[c{i}]" for i, c in enumerate(colours)
    )
    joined = "".join(f"[c{i}]" for i in range(len(colours)))
    film = tmp_path / "keys.mkv"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-filter_complex", f"{parts};{joined}concat=n={len(colours)}:v=1:a=0",
         "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
         "-x264-params", "open-gop=1:bframes=2:keyint=50:min-keyint=50:scenecut=0", str(film)],
        check=True,
    )  # fmt: skip
    Ranged.files["/library/parts/2/2/keys.mkv"] = film.read_bytes()
    c = connect(companion, ranged)
    got = wa.grab_frames(
        c, {"path": "/library/parts/2/2/keys.mkv"}, [17_000, 27_000], tmp_path / "g"
    )
    assert [ms for ms, _ in got] == [17_000, 27_000]

    def colour(path):
        rgb = subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", "scale=1:1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
            capture_output=True, check=True,
        ).stdout  # fmt: skip
        return tuple(int(v > 128) for v in rgb[:3])

    assert colour(got[0][1]) == (
        0,
        1,
        0,
    )  # lime: the keyframe at 10 s, not cyan (the moment) nor blue (after it)
    assert colour(got[1][1]) == (
        0,
        0,
        1,
    )  # blue: the keyframe at 20 s, never white (30 s)
    assert all(
        h.get("X-Plex-Token") == TOKEN for h in Ranged.seen
    )  # the relay added the token
    assert all(
        TOKEN not in arg
        for arg in wa.frame_command("http://127.0.0.1:1/x", 15_000, "out.jpg")
    )


# ---- her context ---------------------------------------------------------------------------------------------------
def test_her_context_has_the_scene_while_it_is_now(companion, server):
    c = connect(companion, server)
    f, clock, _asked, _sent = follower(c, {1000.0: playing_at(2_480_000)})
    run_until(f, clock, 1030.0)
    text = context.build(
        c, {"extra": {"user_message": "did you hear that?", "platform": "telegram"}}
    )
    assert "[On screen now" in text and "I'll always love you, no matter what." in text
    assert 'What you said during it: "aww, same"' in text
    data = json.loads(wa.scene_path(c).read_text(encoding="utf-8"))
    data["checked_at"] = (
        dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=10)
    ).isoformat()
    wa.scene_path(c).write_text(json.dumps(data), encoding="utf-8")
    assert wa.scene_now(c) == ""  # ten minutes old while playing: not now any more


# ---- reaching the human ----------------------------------------------------------------------------------------------
def test_reach_is_made_concrete(companion, server, monkeypatch):
    c = connect(companion, server)
    c.watchalong_reach = ["last", "watch", "screen"]
    monkeypatch.setattr(wa, "last_place", lambda _c: "wearable")
    assert (
        wa.targets(c, playing_at(0)) == []
    )  # no bridge: neither the wearable nor the watch
    c.device_bridge_url = server + "/knock"
    assert wa.targets(c, playing_at(0)) == [
        "watch"
    ]  # wearable and watch: one message, the bridge mirrors it
    assert wa.targets(c, playing_at(0, can_message=True)) == ["watch", "screen"]
    monkeypatch.setattr(wa, "last_place", lambda _c: "telegram")
    assert wa.targets(c, playing_at(0)) == ["telegram", "watch"]
    monkeypatch.setattr(wa, "last_place", lambda _c: "game")
    assert wa.targets(c, playing_at(0)) == [
        "watch"
    ]  # the game cannot be reached mid-film


def test_the_device_bridge_gets_a_short_knock(companion, server):
    c = connect(companion, server)
    token = c.home / "secrets" / "bridge.token"
    token.write_text(BRIDGE, encoding="utf-8")
    c.device_bridge_url, c.device_bridge_token_file = server + "/knock", str(token)
    assert wa.to_device(c, "aww, same", "tap", "auto", "w-1") == "watch"
    post = Fake.posts[-1]
    assert post["body"] == {
        "text": "aww, same",
        "kind": "tap",
        "surface": "auto",
        "id": "w-1",
    }
    assert post["auth"] == f"Bearer {BRIDGE}"
    c.device_bridge_token_file = str(c.home / "secrets" / "missing")
    assert wa.to_device(c, "aww, same", "tap", "auto", "w-2") == ""


# ---- the servers -----------------------------------------------------------------------------------------------------
def test_plex_playhead_and_a_sidecar_subtitle(companion, server):
    c = connect(companion, server)
    Fake.routes.update({
        "/status/sessions": {"MediaContainer": {"Metadata": [{
            "type": "movie", "title": "Harbor Lights", "year": 2019, "ratingKey": "77", "viewOffset": 2_480_000,
            "duration": 7_200_000, "User": {"id": "1", "title": "robin"}, "Player": {"state": "playing", "title": "TV"},
            "Session": {"id": "abc"}}]}},
        "/library/metadata/77": {"MediaContainer": {"Metadata": [{"Media": [{"Part": [{"Stream": [
            {"streamType": 3, "id": 5, "codec": "pgs", "languageCode": "eng"},
            {"streamType": 3, "id": 6, "codec": "srt", "languageCode": "eng", "forced": True, "key": "/library/streams/6"},
            {"streamType": 3, "id": 7, "codec": "srt", "languageCode": "eng", "key": "/library/streams/7"}]}]}]}]}},
        "/library/streams/7.srt": SRT,
    })  # fmt: skip
    now = wa.playing(c)
    assert (
        now[0]["position_ms"] == 2_480_000
        and now[0]["state"] == "playing"
        and now[0]["can_message"] is False
    )
    raw, stream = wa.subtitles(c, now[0])
    assert (
        stream == "7" and "no matter what" in raw
    )  # the full track, not the forced one, not the image one
    raw_again, _ = wa.subtitles(c, now[0])
    assert raw_again == raw and len(list(wa.cache_dir(c).glob("*.srt"))) == 1


def test_plex_embedded_subtitles_say_why_they_cannot_be_followed(companion, server):
    c = connect(companion, server)
    Fake.routes["/library/metadata/78"] = {"MediaContainer": {"Metadata": [{"Media": [{"Part": [{"Stream": [
        {"streamType": 3, "id": 9, "codec": "srt", "languageCode": "eng"}]}]}]}]}}  # fmt: skip
    raw, why = wa.subtitles(c, {**playing_at(0, key="78"), "server": "plex"})
    assert raw is None and "inside the video file" in why
    Fake.routes["/library/metadata/78"]["MediaContainer"]["Metadata"][0]["Media"][0][
        "Part"
    ][0]["key"] = "/p/1/f.mkv"
    plan = wa.dialogue(c, {**playing_at(0, key="78"), "server": "plex"})
    assert plan["video"]["path"] == "/p/1/f.mkv"  # a film: it can be seen
    Fake.routes["/library/metadata/78"]["MediaContainer"]["Metadata"][0][
        "guid"
    ] = "local://4411"
    assert (
        wa.dialogue(c, {**playing_at(0, key="78"), "server": "plex"}).get("video")
        is None
    )  # home videos: never


def test_jellyfin_playhead_subtitles_and_the_tv_screen(companion, server):
    c = connect(companion, server, kind="jellyfin")
    Fake.routes.update({
        "/Users": [{"Id": "u1", "Name": "robin", "Policy": {"IsAdministrator": True}}],
        "/Sessions": [{"Id": "sess-9", "UserId": "u1", "DeviceName": "Den TV", "SupportsRemoteControl": True,
                       "NowPlayingItem": {"Id": "it1", "Name": "Harbor Lights", "Type": "Movie", "ProductionYear": 2019,
                                          "RunTimeTicks": 72_000_000_000, "MediaStreams": [
                                              {"Type": "Subtitle", "Index": 3, "IsTextSubtitleStream": True,
                                               "Language": "eng", "IsForced": False}]},
                       "PlayState": {"PositionTicks": 24_800_000_000, "IsPaused": False, "MediaSourceId": "ms1"}}],
        "/Videos/it1/ms1/Subtitles/3/Stream.srt": SRT,
    })  # fmt: skip
    now = wa.playing(c)
    assert (
        now[0]["position_ms"] == 2_480_000
        and now[0]["can_message"]
        and now[0]["session"] == "sess-9"
    )
    raw, stream = wa.subtitles(c, now[0])
    assert stream == "3" and "Will you marry me?" in raw
    assert wa.to_screen(c, now[0], "aww, same") == "screen"
    post = Fake.posts[-1]
    assert post["path"] == "/Sessions/sess-9/Message"
    assert post["body"] == {"Header": "Nova", "Text": "aww, same", "TimeoutMs": 9000}


def test_what_lands_tuned_on_real_subtitles():
    # nominations cost one of her few slots an hour (and a model call): lines like these, from real films, are
    # moments or are not
    class Cue:
        def __init__(self, text):
            self.text, self.end, self.start = text, 30 * 60_000, 30 * 60_000 - 2000

    def lands(text):
        return (
            wa.score(Cue(text), 30 * 60_000, None)[0]
            >= wa.PACE["occasional"]["threshold"]
        )

    for moment in ("I'll always love you, no matter what.", "I love you, Dad.", "Don't leave me!", "Please don't go.",
                   "Don't leave me, Sam.", "Promise me you'll come back.", "I won't leave you.", "Will you marry me?",
                   "No matter what happens, I'm here."):  # fmt: skip
        assert lands(moment), moment
    for not_one in ("You don't go anywhere near the station.", "That's thirty planes that don't go down.",
                    "Don't leave me hanging.", "It'll be fun. I promise.", "Every day, no matter what the weather.",
                    "Beautiful kill, Spike.", "You and him don't go everywhere together?"):  # fmt: skip
        assert not lands(not_one), not_one


def test_subtitles_in_other_languages_are_never_followed():
    # a real release: its English tracks are pictures (PGS), its text tracks Arabic, Bulgarian, Chinese...
    def track(ident, lang, text=True, forced=False, hi=False):
        return {
            "id": ident,
            "text": text,
            "sidecar": False,
            "forced": forced,
            "hi": hi,
            "lang": lang,
        }

    release = [track("3", "eng", text=False, forced=True), track("4", "eng", text=False, hi=True),
               track("5", "ara"), track("6", "bul"), track("7", "zho")]  # fmt: skip
    assert wa._choose(release, None) is None  # listened to instead
    assert wa._choose(release, "5")["id"] == "5"  # unless he shows that track himself
    assert (
        wa._choose(release + [track("9", "")], None)["id"] == "9"
    )  # a track with no language given
    assert (
        wa._choose(release + [track("8", "eng", hi=True), track("10", "en")], None)[
            "id"
        ]
        == "10"
    )  # not HI first
    assert wa._choose(release + [track("8", "ENG")], None)["id"] == "8"


def test_settings_are_checked(companion):
    for bad in ({"watchalong": "always"}, {"watchalong_reach": ["fax"]}, {"watchalong_reach": ["watch", "watch"]},
                {"watchalong_scope": "sometimes"}, {"device_bridge_url": "ftp://x"},
                {"device_bridge_url": "http://user@host/knock"}):  # fmt: skip
        with pytest.raises(ValueError):
            cc.Companion(agent="Nova", human="Robin", **bad)
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        watchalong="auto",
        watchalong_reach=["screen", "last"],
    )
    assert c.watchalong_reach == ["screen", "last"]


# ---- reading the film itself ---------------------------------------------------------------------------------------
class Ranged(http.server.BaseHTTPRequestHandler):
    """A media server's file download: the token required, byte ranges served (ffmpeg seeks with them)."""

    files = {}
    seen = []

    def do_GET(self):
        Ranged.seen.append(dict(self.headers))
        if self.headers.get("X-Plex-Token") != TOKEN:
            self.send_response(401)
            self.end_headers()
            return
        data = Ranged.files.get(urllib.parse.urlsplit(self.path).path)
        if data is None:
            self.send_response(404)
            self.end_headers()
            return
        first, last = 0, len(data) - 1
        wanted = self.headers.get("Range", "")
        if wanted.startswith("bytes="):
            a, _, b = wanted[6:].partition("-")
            first, last = int(a or 0), min(
                int(b) if b else len(data) - 1, len(data) - 1
            )
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
        else:
            self.send_response(200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(last - first + 1))
        self.send_header("Content-Type", "video/x-matroska")
        self.end_headers()
        try:
            self.wfile.write(data[first : last + 1])
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


def make_film(folder):
    """Forty seconds of test picture and tone with an embedded SubRip track."""
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    subs = folder / "lines.srt"
    subs.write_text(
        "1\n00:00:05,000 --> 00:00:07,000\nThe ferry leaves at noon.\n\n"
        "2\n00:00:30,000 --> 00:00:33,000\nI'll always love you, no matter what.\n\n"
        "3\n00:00:36,000 --> 00:00:38,000\nPromise me.\n",
        encoding="utf-8",
    )
    film = folder / "film.mkv"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x48:rate=5:duration=40",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=40", "-i", str(subs),
         "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
         "-c:s", "srt", str(film)],
        check=True,
    )  # fmt: skip
    return film.read_bytes()


@pytest.fixture
def ranged(tmp_path):
    Ranged.files, Ranged.seen = {"/library/parts/1/1/file.mkv": make_film(tmp_path)}, []
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ranged)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_embedded_subtitles_are_read_from_the_film_itself(companion, ranged):
    c = connect(companion, ranged)
    track = wa.Track()
    track.live = True
    plan = {"read": {"path": "/library/parts/1/1/file.mkv", "index": 2, "kbps": 500}}
    reader = wa.Reader(c, plan, track, start_ms=0, realtime=False)
    reader.begin_ms = (
        25_000  # from just before the line, as the follower would with its lead
    )
    assert "-re" not in reader.command("http://x") and "0:2" in reader.command(
        "http://x"
    )
    reader.start()
    reader.join(60)
    assert not reader.error, reader.error
    texts = [(cue.end, cue.text) for cue in track.ended_between(0, 10**9)]
    assert (
        33_000,
        "I'll always love you, no matter what.",
    ) in texts  # on the film's own clock
    assert (38_000, "Promise me.") in texts
    assert all(
        h.get("X-Plex-Token") == TOKEN for h in Ranged.seen
    )  # the relay added the token itself
    assert all(
        TOKEN not in arg for arg in reader.command(reader.c.media_server)
    )  # never on a command line


def test_a_film_without_text_subtitles_is_listened_to(
    companion, ranged, tmp_path, monkeypatch
):
    c = connect(companion, ranged)
    # A stand-in for the speech model: one line per chunk, on the film's clock.
    fake = tmp_path / "fake_worker.py"
    fake.write_text(
        "import json, sys\n"
        "print(json.dumps({'ready': True}), flush=True)\n"
        "while True:\n"
        "    head = sys.stdin.buffer.readline()\n"
        "    if not head: break\n"
        "    meta = json.loads(head); sys.stdin.buffer.read(meta['bytes'])\n"
        "    cue = {'start': meta['offset_ms'] + 1000, 'end': meta['offset_ms'] + 2500, 'text': 'heard at %d' % meta['offset_ms']}\n"
        "    print(json.dumps({'offset_ms': meta['offset_ms'], 'cues': [cue]}), flush=True)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(wa, "WORKER", fake)
    transcriber = wa.Transcriber(sys.executable)
    track = wa.Track()
    track.live = True
    reader = wa.Reader(c, {"read": {"path": "/library/parts/1/1/file.mkv", "index": None}}, track, 0,
                       transcriber, realtime=False)  # fmt: skip
    reader.begin_ms = 4_000
    reader.start()
    reader.join(60)
    transcriber.close()
    assert not reader.error, reader.error
    texts = [cue.text for cue in track.ended_between(0, 10**9)]
    assert texts[:2] == [
        "heard at 4000",
        "heard at 16000",
    ]  # twelve-second chunks, from where it began


def test_the_real_speech_model_hears_nothing_in_a_tone(companion, ranged):
    c = connect(companion, ranged)
    python = wa.listen_python(c)
    if not python:
        pytest.skip("no interpreter with faster_whisper here")
    transcriber = wa.Transcriber(python)
    try:
        assert (
            transcriber(0, b"\0\0" * 16000 * 3) == []
        )  # three seconds of silence: no invented line
    finally:
        transcriber.close()


def test_reading_is_refused_when_it_would_crowd_the_network(
    companion, server, monkeypatch
):
    c = connect(companion, server)
    # ffmpeg is pinned both ways, so the answer never depends on what the test machine has installed.
    monkeypatch.setattr(wa.shutil, "which", lambda name, *a, **k: f"/usr/bin/{name}")
    ok, why = wa.can_read(
        c,
        {
            "why": "it has no text subtitles",
            "read": {"path": "/x", "index": 2, "kbps": 60_000},
        },
    )
    assert not ok and "too heavy" in why
    ok, _ = wa.can_read(
        c, {"why": "", "read": {"path": "/x", "index": 2, "kbps": 8_000}}
    )
    assert ok
    monkeypatch.setattr(wa, "listen_python", lambda _c: "")
    ok, why = wa.can_read(
        c,
        {
            "why": "it has no text subtitles",
            "read": {"path": "/x", "index": None, "kbps": 8000},
        },
    )
    assert not ok and "speech model" in why
    monkeypatch.setattr(wa.shutil, "which", lambda name, *a, **k: None)
    ok, why = wa.can_read(
        c,
        {
            "why": "it has no text subtitles",
            "read": {"path": "/x", "index": 2, "kbps": 8000},
        },
    )
    assert not ok and "ffmpeg is not installed" in why


def test_sight_is_a_switch_and_off_unless_chosen(tmp_path):
    made = dict(agent="Nova", human="Robin", hermes_root=tmp_path / "h", vault=tmp_path / "v", timezone="UTC",
                soul_in_vault=False)  # fmt: skip
    assert cc.Companion(**made).watchalong_sight is False
    with pytest.raises(ValueError):
        cc.Companion(**made, watchalong_sight="yes")
