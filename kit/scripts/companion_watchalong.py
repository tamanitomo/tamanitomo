#!/usr/bin/env python3
"""Watching together, live: she follows what the human is watching, line by line, and now and then says something.

Someone on the couch knows the scene: not the episode's synopsis, the line that was just said. While the human plays
a film or an episode on their own Plex or Jellyfin server, this follows its dialogue in step with playback:

- the title's text subtitles are read once (a sidecar file on Plex; any text track on Jellyfin, which extracts
  embedded ones itself) and cached;
- the playhead comes from the server every few seconds and is carried forward in between, so a line is known
  within a second or two of being spoken; a jump of more than a few seconds is a seek, and lines skipped over are
  never reacted to;
- what was just said (the last minute or so, never anything ahead of the playhead: she cannot spoil what she has
  not seen) is kept in `ambient/scene.json`, so whatever channel the human talks to her on, she knows the scene;
- at lines that land (a confession, a goodbye, a promise, a gasp in the audience track), and as often as the
  `watchalong` setting allows, she is asked, in a small call of her own chat model, whether she would say anything
  right now. She may stay silent. What she says reaches the human where `watchalong_reach` says: where they last
  talked, the watch or a wearable (a device bridge), a chat, or the TV itself on Jellyfin.

Every reaction is kept in `companion-life/watchalong.jsonl` and shown to her in later turns, so "remember when you
buzzed me during that scene" is something she knows.
She keeps the story too. Every two minutes of playback, what was said in that stretch and, with `watchalong_sight`
on, a few frames from it (each the keyframe at or before its moment, so never ahead of the playhead, and one
picture's bytes rather than the stretch's) become one short note on her background model. The notes, the older ones
folded into "the story so far", are in her context while it plays and for a few hours after it ends, so "I loved it
when he jumped off the roof" is something she saw too; when it ends, the whole story goes into the same log, where
her chapters and "on this day" find it years later. Frames are deleted as soon as the note is written. Nothing here writes to the media server except Jellyfin's own
on-screen message, and only when "screen" is chosen. Titles and lines reach her model provider like the rest of her
context, which the setting says.
"""

from __future__ import annotations
import argparse
import bisect
import dataclasses
import datetime as dt
import glob
import html
import http.server
import base64
import json
import os
import shutil
import subprocess
import pathlib
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import companion_config as cc
import companion_platform as cp

# How often she may speak up on her own, by mode: the weakest line worth asking about, the shortest gap between two
# things she says, a ceiling per hour, and, when nothing has stood out for that long, a quieter line is enough.
PACE = {
    "moments": {"threshold": 6, "gap_s": 20 * 60, "per_hour": 2, "lull_s": None},
    "occasional": {"threshold": 4, "gap_s": 9 * 60, "per_hour": 4, "lull_s": 25 * 60},
    "commentary": {"threshold": 2, "gap_s": 150, "per_hour": 14, "lull_s": 6 * 60},
}
READ_PLAYING_S = 5  # how often the server is asked where the playhead is
READ_PAUSED_S = 20
READ_IDLE_S = 45
# Players report their position to the server every few seconds (about ten for most), so a report can be that
# stale. A jump past this from the carried-forward estimate is a seek; a smaller drift is resynchronised.
SEEK_MS = 15_000
BEHIND_MS = 3000  # the server behind the estimate by more than this, twice running: a short skip back
WINDOW_MS = 75_000  # what she is shown of what was just said
OPENING_MS = 120_000  # no reactions in the first two minutes (logos, cold opens)
CLOSING_MS = 360_000  # nor in the last six (credits)
SCENE_FRESH_S = 120  # older than this, the scene is not "now" any more
SCENE_PAUSED_FRESH_S = 20 * 60
SAY_CHARS = 120
BUZZES = ("tap", "message", "nudge")
SUB_CACHE_KEEP = 40
# The story as it plays (3.40.0): a note for every two minutes of playback, made from what was said in that stretch
# and, with watchalong_sight on, a few frames of it, on her background model.
BEAT_MS = 120_000
BEAT_FRAMES = 8
FRAME_WIDTH = 640
NOTE_CHARS = 320
NOTES_OPEN = 6  # the newest notes are shown as they are; older ones are folded into the story so far...
FOLD_AT = 9  # ...three at a time, once nine are open
STORY_WORDS = 140
STORY_CHARS = 1000
JUST_WATCHED_S = (
    4 * 3600
)  # how long after it ends what they watched is still "just now"
STORIES_KEPT = 40
STORY_KEEP_DAYS = 45
# The last episode of the same show, watched together this recently, comes along.
PREVIOUSLY_DAYS = 14
# He talks while it plays: "that jump!" means the last minute, which the two-minute notes may not have reached. A note
# on the stretch so far is asked for (by her reply, with sight on and the newest note this stale) and waited on.
NOTE_STALE_MS = 25_000
NOTE_NOW_MIN_MS = 15_000  # a shorter stretch is not worth a note of its own
NOTE_WAIT_S = 12  # the longest her reply waits for it
NOTE_ASK_FRESH_S = 30
CAST_MAX = 14  # characters named to the note-taker, main cast first
# Her words on the screen he is watching (Jellyfin shows them over the film), switched on for a while when he watches
# alone and wants to see them there; it lapses by itself, so a film with family later is the watch only again.
SCREEN_HOURS = 6
OURS_DAYS = 30  # what they watched together this recently is "what we're watching"
OURS_SHOWN = 4
NEXT_REFRESH_S = (
    3 * 3600
)  # how often the server is asked whether a show's next episode is there
TAIL_MIN_MS = 30_000  # the stretch it stopped in is noted when at least this long
# Room for a thinking model: its thinking counts against max_tokens, and at 200 her chat model (Claude Sonnet, effort
# low) ran out before closing {"say": ...}, so every reaction since that switch read as silence.
REACTION_TOKENS = 1500
CUT_OFF = ("length", "max_tokens")
SEEN_RECENT_MS = 240_000  # a standout moment on screen is still worth a word this long after its stretch ends
STANDOUT = re.compile(r"\bSTANDOUT:\s*(yes|no)\b\.?", re.I)
# A text track titled as only the signs and songs (anime releases often put one first, often as the default) carries
# no dialogue, like a forced one.
PERSONAL_GUIDS = ("local://", "com.plexapp.agents.none")  # Plex's Personal Media agents
SIGNS_ONLY = re.compile(
    r"\b(signs?|songs?|forced|karaoke|lyrics|commentary|op\s*/\s*ed)\b", re.I
)
# Reading the film itself, for embedded subtitles or, with no text track at all, its sound: at the film's own pace,
# from a little ahead of the playhead (lines arrive before they are spoken and are handed out only once they have
# been). A heavier file than this (a 4K remux) would crowd the human's own stream on the network; it is not read.
MAX_READ_KBPS = 20_000
LEAD_MS = {"subtitles": 20_000, "listen": 26_000}
LISTEN_CHUNK_S = 12
PAUSE_STOP_S = (
    90  # paused this long, the reader stops; it starts again where the film resumes
)
WORKER = pathlib.Path(__file__).with_name("companion_listen_worker.py")
TEXT_CODECS = {
    "srt",
    "subrip",
    "ass",
    "ssa",
    "webvtt",
    "vtt",
    "mov_text",
    "text",
    "smi",
    "ttml",
}

# A line that lands, by what it is. Weights add up; a strong pattern alone reaches "occasional", two weak ones do not.
LANDS = [
    (re.compile(r"\bi love (you|u)\b", re.I), 6, "a confession"),
    (re.compile(r"\blove (you|u)\b", re.I), 3, "love"),
    (re.compile(r"\b(i'?ll|i will|i'?m going to) always\b", re.I), 4, "a promise"),
    # "no matter what happens", not "no matter what the weather" (tuned on real subtitles, 2026-11-27)
    (
        re.compile(r"\bno matter what\b(?!\s+(?:the|time|day|it costs)\b)", re.I),
        4,
        "a promise",
    ),
    (re.compile(r"\b(marry me|will you marry)\b", re.I), 7, "a proposal"),
    (re.compile(r"\bpromise me\b", re.I), 4, "a promise"),
    (
        re.compile(r"\bi promise\b", re.I),
        3,
        "a promise",
    ),  # often casual: "it'll be fun, I promise"
    (
        re.compile(
            r"\b(i won'?t|i'?ll never|i will never) (leave|forget|let (you|go))\b", re.I
        ),
        4,
        "a promise",
    ),
    (re.compile(r"\b(i'?m|i am) (so |really )?sorry\b", re.I), 3, "an apology"),
    (re.compile(r"\b(goodbye|farewell)\b", re.I), 3, "a goodbye"),
    # a plea ends there: "don't leave me!", "please don't go." (not "don't go anywhere near", "don't leave me hanging")
    (
        re.compile(
            r"\b(?:please,?\s+)?don'?t (?:leave(?: me| us)?|go)\b(?:,?\s*please)?\s*(?:[,.!?\u2026]|$)",
            re.I,
        ),
        4,
        "a plea",
    ),
    (re.compile(r"\b(i )?miss(ed)? you\b", re.I), 4, "longing"),
    (re.compile(r"\bi hate you\b", re.I), 4, "a fight"),
    (re.compile(r"\b(you complete me|you'?re the one|be mine)\b", re.I), 5, "romance"),
    (re.compile(r"\b(kiss|kissed|kissing)\b", re.I), 3, "a kiss"),
    (re.compile(r"\b(die|dying|dead|killed|kill)\b", re.I), 2, "death"),
    (re.compile(r"\b(trust me|believe me)\b", re.I), 2, "trust"),
    (re.compile(r"\b(beautiful|gorgeous|handsome)\b", re.I), 2, "admiration"),
    (re.compile(r"\b(forever|always|never)\b", re.I), 1, "forever"),
    (re.compile(r"\b(home|family)\b", re.I), 1, "home"),
    (
        re.compile(r"\b(oh my god|what the hell|holy (shit|crap)|no way)\b", re.I),
        2,
        "shock",
    ),
    (re.compile(r"!{2,}|\?!"), 1, "a shout"),
]
# What the hearing-impaired track says happened: often the best moment of all.
AUDIENCE = re.compile(
    r"^[\[(]\s*(laugh|laughs|laughing|screams?|screaming|gasps?|crying|sobbing|sobs|explosion|gunshots?|"
    r"thunder|crash|groans?|moans?|sighs?|whispers?|kiss(es|ing)?)\b",
    re.I,
)


@dataclasses.dataclass(frozen=True)
class Cue:
    start: int  # ms
    end: int
    text: str


def _ms(stamp):
    """00:01:02,345 / 01:02.345 / 1:02:03.4 -> milliseconds."""
    stamp = stamp.strip().replace(",", ".")
    parts = stamp.split(":")
    seconds = float(parts[-1])
    minutes = int(parts[-2]) if len(parts) > 1 else 0
    hours = int(parts[-3]) if len(parts) > 2 else 0
    return int(round(((hours * 60 + minutes) * 60 + seconds) * 1000))


_TIMING = re.compile(
    r"(?P<a>\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3}|\d{1,2}:\d{2}:\d{2})\s*-->\s*"
    r"(?P<b>\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3}|\d{1,2}:\d{2}:\d{2})"
)
_TAGS = re.compile(r"<[^>]{0,200}>|\{\\[^}]{0,200}\}")


def clean(text):
    """One cue's words: markup gone, entities read, a speaker's dash kept, one line."""
    text = html.unescape(_TAGS.sub("", text or ""))
    text = text.replace("\\N", " ").replace("\\n", " ")
    return " ".join(text.split())


def parse_subtitles(raw):
    """SubRip or WebVTT text -> sorted cues. Malformed blocks are skipped, never fatal."""
    raw = (raw or "").lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n\s*\n", raw):
        lines = [line for line in block.split("\n") if line.strip()]
        for i, line in enumerate(lines):
            match = _TIMING.search(line)
            if not match:
                continue
            try:
                start, end = _ms(match["a"]), _ms(match["b"])
            except ValueError:
                break
            text = clean(" ".join(lines[i + 1 :]))
            if text and end >= start:
                cues.append(Cue(start, max(end, start + 1), text))
            break
    cues.sort(key=lambda cue: (cue.start, cue.end))
    return cues


class Track:
    """One title's dialogue, by the time each line ends. A reader may add lines while it is followed (they arrive a
    little ahead of the playhead); everything handed out stops at the playhead."""

    def __init__(self, cues=(), source="subtitles"):
        self.lock = threading.Lock()
        self.cues = sorted(cues, key=lambda cue: (cue.end, cue.start))
        self.ends = [cue.end for cue in self.cues]
        self.source = source if self.cues else ""
        self.live = False  # a reader is adding lines

    def __bool__(self):
        return bool(self.cues) or self.live

    def add(self, cues, source):
        with self.lock:
            for cue in cues:
                if cue.end in self.ends:
                    at = bisect.bisect_left(self.ends, cue.end)
                    if any(c.text == cue.text for c in self.cues[at : at + 4]):
                        continue  # a restarted reader repeats a line or two
                at = bisect.bisect_right(self.ends, cue.end)
                self.cues.insert(at, cue)
                self.ends.insert(at, cue.end)
            self.source = self.source or source

    def ended_between(self, after_ms, until_ms):
        """Lines that finished being said in (after, until]: what the human just heard."""
        with self.lock:
            lo = bisect.bisect_right(self.ends, after_ms)
            hi = bisect.bisect_right(self.ends, until_ms)
            return self.cues[lo:hi]

    def window(self, until_ms, span_ms=WINDOW_MS):
        """What was said in the last span, up to the playhead and never past it."""
        with self.lock:
            hi = bisect.bisect_right(self.ends, until_ms)
            out = []
            for cue in reversed(self.cues[:hi]):
                if cue.end < until_ms - span_ms:
                    break
                out.append(cue)
            return list(reversed(out))


def score(cue, position_ms, length_ms):
    """How much a just-heard line lands, and what it is. 0 inside the opening and the credits."""
    if position_ms < OPENING_MS or (length_ms and position_ms > length_ms - CLOSING_MS):
        return 0, ""
    text = cue.text
    total, kinds, strong = 0, [], False
    if AUDIENCE.search(text):
        total += 3
        kinds.append("a reaction in the room")
        strong = True
    for pattern, weight, kind in LANDS:
        if pattern.search(text):
            total += weight
            strong = strong or weight >= 3
            if kind not in kinds:
                kinds.append(kind)
    words = len(re.findall(r"[\w']+", text))
    if words < 3 and total < 5 and not AUDIENCE.search(text):
        total = min(total, 1)
    if not strong:
        # small words alone never add up to a moment ("beautiful kill": admiration + death)
        total = min(total, 3)
    return total, ", ".join(kinds[:2])


# ---- where things live -------------------------------------------------------------------------------------------
def scene_path(c):
    return c.soul_dir / "ambient" / "scene.json"


def scene_md_path(c):
    return c.soul_dir / "ambient" / "scene.md"


def log_path(c):
    return c.life / "watchalong.jsonl"


def cache_dir(c):
    return pathlib.Path(c.home) / "cache" / "watchalong"


def story_dir(c):
    return pathlib.Path(c.home) / "state" / "watchalong" / "stories"


def frames_dir(c):
    return pathlib.Path(c.home) / "cache" / "watchalong" / "frames"


def last_watched_path(c):
    return pathlib.Path(c.home) / "state" / "watchalong" / "last.json"


def screen_path(c):
    return pathlib.Path(c.home) / "state" / "watchalong" / "screen.json"


def screen_until(c, now=None):
    """When her words stop showing on his screen too (epoch seconds), or 0 when they do not now."""
    try:
        until = float(
            json.loads(screen_path(c).read_text(encoding="utf-8")).get("until") or 0
        )
    except (OSError, ValueError, TypeError, AttributeError):
        return 0.0
    return until if until > (now or time.time()) else 0.0


def set_screen(c, on, hours=SCREEN_HOURS, now=None):
    """On: her words show on the screen he is watching for the next few hours as well as wherever else they go.
    Off: not on the screen (unless the reach setting itself says so). Returns when it lapses (0 when off).
    """
    path = screen_path(c)
    if not on:
        path.unlink(missing_ok=True)
        return 0.0
    until = (now or time.time()) + max(0.25, float(hours)) * 3600
    path.parent.mkdir(parents=True, exist_ok=True)
    cp.atomic_write(path, json.dumps({"until": until}))
    return until


def note_request_path(c):
    return pathlib.Path(c.home) / "state" / "watchalong" / "note-now.json"


def story_on(c):
    """She keeps the story whenever she follows at all."""
    return mode_of(c) != "off"


def sight_on(c):
    return bool(getattr(c, "watchalong_sight", False))


def mode_of(c):
    """The pace in force: `auto` is "occasional" on a hosted chat model and "commentary" on a local one."""
    mode = getattr(c, "watchalong", "off") or "off"
    if mode != "auto":
        return mode
    try:
        import companion_inference as inference
        import companion_worker_model as worker_model

        return (
            "commentary"
            if inference.is_local(worker_model.resolve(c, "chat"))
            else "occasional"
        )
    except (ValueError, ImportError, OSError, KeyError):
        return "occasional"


def enabled(c):
    import companion_viewing as viewing

    return (
        (getattr(c, "watchalong", "off") or "off") != "off"
        and viewing.any_configured(c)
        and "viewing" in (c.sensors or [])
    )


# ---- the server: playhead and subtitles --------------------------------------------------------------------------
def _raw(c, path, timeout=20):
    """One GET of a non-JSON body (a subtitle file), the token in a header."""
    import companion_viewing as viewing

    token = viewing._token(c)
    if not token:
        raise ValueError("the media server token is missing or unreadable")
    headers = _headers(c, token)
    request = urllib.request.Request(
        c.media_server.rstrip("/") + path,
        headers={**headers, "User-Agent": "tamanitomo"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(8_000_000)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"{viewing.source_name(c)} answered {exc.code}") from None
    except (urllib.error.URLError, OSError) as exc:
        raise ValueError(
            f"could not reach {viewing.source_name(c)}: {getattr(exc, 'reason', exc)}"
        ) from None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return body.decode(encoding)
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", "replace")


def _headers(c, token):
    if c.media_kind == "plex":
        return {
            "X-Plex-Token": token,
            "X-Plex-Product": "Tamanitomo",
            "X-Plex-Client-Identifier": "tamanitomo",
        }
    # Jellyfin 12 turned the legacy token headers off by default: the full MediaBrowser form works everywhere.
    return {
        "Authorization": (
            f'MediaBrowser Client="Tamanitomo", Device="companion", DeviceId="tamanitomo", '
            f'Version="1", Token="{token}"'
        )
    }


def _post(c, path, body, timeout=8):
    """One POST (Jellyfin's on-screen message). Returns the HTTP status."""
    import companion_viewing as viewing

    token = viewing._token(c)
    if not token:
        raise ValueError("the media server token is missing or unreadable")
    request = urllib.request.Request(
        c.media_server.rstrip("/") + path,
        data=json.dumps(body).encode(),
        headers={
            **_headers(c, token),
            "Content-Type": "application/json",
            "User-Agent": "tamanitomo",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except (urllib.error.URLError, OSError):
        return 0


def playing(c):
    """What the human plays now, on any server followed, with the playhead: a list of dicts (usually one), each
    tagged with the server it is on ("base"). A server that cannot be read leaves the others standing.
    """
    import companion_viewing as viewing

    out, errors, tried = [], [], 0
    for view in viewing.servers(c):
        if not viewing._token(view):
            continue
        tried += 1
        try:
            out += [{**row, "base": view.media_server} for row in _playing_one(view)]
        except ValueError as exc:
            errors.append(str(exc))
    if tried and len(errors) == tried:
        raise ValueError("; ".join(errors))
    return out


def _playing_one(c):
    """What the human plays now on one server."""
    import companion_viewing as viewing

    if c.media_kind == "plex":
        account = viewing._plex_account(c)
        container = (viewing._get(c, "/status/sessions") or {}).get(
            "MediaContainer"
        ) or {}
        out = []
        for row in container.get("Metadata") or []:
            user = row.get("User") or {}
            mine = str(user.get("id")) == account or (
                c.media_user
                and str(user.get("title") or "").casefold() == c.media_user.casefold()
            )
            item = viewing._plex_item(row) if mine else None
            if not item:
                continue
            player = row.get("Player") or {}
            state = str(player.get("state") or "playing")
            selected = None
            for media in row.get("Media") or []:
                for part in media.get("Part") or []:
                    for stream in part.get("Stream") or []:
                        if stream.get("streamType") == 3 and stream.get("selected"):
                            selected = str(stream.get("id"))
            out.append(
                {
                    **item,
                    "server": "plex",
                    "position_ms": int(row.get("viewOffset") or 0),
                    "length_ms": int(row.get("duration") or 0) or None,
                    "state": (
                        state
                        if state in ("playing", "paused", "buffering")
                        else "playing"
                    ),
                    "session": str(
                        (row.get("Session") or {}).get("id")
                        or row.get("sessionKey")
                        or ""
                    ),
                    "client": str(player.get("title") or player.get("product") or ""),
                    "can_message": False,
                    "subtitle_stream": selected,
                    "media_source": None,
                    "summary": str(row.get("summary") or "").strip(),
                }
            )
        return out
    user, _ = viewing._jellyfin_user(c)
    rows = viewing._get(c, "/Sessions", [("activeWithinSeconds", 120)]) or []
    out = []
    for row in rows:
        if str(row.get("UserId") or "") != str(user) or not row.get("NowPlayingItem"):
            continue
        now_item = row["NowPlayingItem"]
        item = viewing._jellyfin_item(now_item)
        if not item:
            continue
        play = row.get("PlayState") or {}
        commands = row.get("SupportedCommands") or []
        out.append(
            {
                **item,
                "server": "jellyfin",
                "position_ms": int(play.get("PositionTicks") or 0) // 10_000,
                "length_ms": int(now_item.get("RunTimeTicks") or 0) // 10_000 or None,
                "state": "paused" if play.get("IsPaused") else "playing",
                "session": str(row.get("Id") or ""),
                "client": str(row.get("DeviceName") or row.get("Client") or ""),
                "can_message": bool(row.get("SupportsRemoteControl"))
                or "DisplayMessage" in commands,
                "subtitle_stream": (
                    str(play["SubtitleStreamIndex"])
                    if isinstance(play.get("SubtitleStreamIndex"), int)
                    else None
                ),
                "media_source": str(
                    play.get("MediaSourceId") or now_item.get("Id") or ""
                ),
                "streams": now_item.get("MediaStreams") or [],
                "summary": str(now_item.get("Overview") or "").strip(),
            }
        )
    return out


UNTAGGED = ("", "und", "unk", "mul", "zxx")


def _choose(streams, selected, language="en"):
    """The subtitle stream to follow: the one being shown if it is text, else a full (not forced) track in the
    companion's language, else a full track with no language given (usually the film's own). Never a track in
    another language: a release whose only text subtitles are Arabic, Czech and so on (its English ones are
    pictures, PGS) used to be followed in Arabic, so nothing ever landed; now nothing is chosen and the film is
    listened to instead. A forced track carries only foreign-language lines, and one titled "Signs / Songs" only the
    signs and the songs: neither is followed, even when it is the one being shown (a dubbed anime shows just that).
    """

    def text(s):
        return s["text"]

    def partial(s):
        return s["forced"] or bool(SIGNS_ONLY.search(s.get("title") or ""))

    usable = [s for s in streams if text(s)]
    by_id = {s["id"]: s for s in usable}
    if selected and selected in by_id and not partial(by_id[selected]):
        return by_id[selected]
    lang = (language or "en")[:2].lower()
    full = [s for s in usable if not partial(s)]
    for pool in (
        [s for s in full if s["lang"][:2].lower() == lang and not s["hi"]],
        [s for s in full if s["lang"][:2].lower() == lang],
        [s for s in full if s["lang"].strip().lower() in UNTAGGED],
    ):
        if pool:
            return pool[0]
    return None


def dialogue(c, now_playing):
    """How this title's dialogue can be followed:
    {"raw": subtitle text or None, "stream": its id, "why": why not, "read": a plan to read the film itself or None}.
    A read plan is {"path", "index"} (index: the container's subtitle stream, or None to listen) plus "kbps".
    """
    plan = {"raw": None, "stream": None, "why": "", "read": None}
    language = getattr(c, "language", "en")
    if now_playing["server"] == "plex":
        import companion_viewing as viewing

        container = (
            viewing._get(
                c, f"/library/metadata/{urllib.parse.quote(now_playing['key'])}"
            )
            or {}
        ).get("MediaContainer") or {}
        rows = container.get("Metadata") or [{}]
        medias = rows[0].get("Media") or [{}]
        media = medias[0]
        part = (media.get("Part") or [{}])[0]
        streams = []
        for s in part.get("Stream") or []:
            if s.get("streamType") != 3:
                continue
            streams.append(
                {
                    "id": str(s.get("id")),
                    "index": s.get("index"),
                    "text": str(s.get("codec") or "").lower() in TEXT_CODECS,
                    "sidecar": bool(s.get("key")),
                    "forced": bool(s.get("forced")),
                    "hi": bool(s.get("hearingImpaired")),
                    "lang": str(s.get("languageCode") or s.get("language") or ""),
                    "title": str(s.get("title") or ""),
                }
            )
        kbps = int(media.get("bitrate") or 0)
        # Never glimpses of personal media (an Other Videos library: home videos, family footage), which Plex lists
        # as films. Jellyfin's home videos are another type, never followed at all.
        personal = str(rows[0].get("guid") or "").startswith(PERSONAL_GUIDS)
        if part.get("key") and not personal:
            plan["video"] = {"path": part["key"], "kbps": kbps}
        audio = _audio(
            [
                {
                    "index": s.get("index"),
                    "lang": str(s.get("languageCode") or s.get("language") or ""),
                }
                for s in part.get("Stream") or []
                if s.get("streamType") == 2
            ],
            language,
        )
        # Plex serves only sidecar text tracks as files; an embedded track answers 501.
        chosen = _choose(
            [s for s in streams if s["sidecar"]],
            now_playing.get("subtitle_stream"),
            language,
        )
        if chosen:
            plan["raw"] = _cached(
                c,
                f"plex-{now_playing['key']}-{chosen['id']}",
                lambda: _raw(c, f"/library/streams/{chosen['id']}.srt?format=srt"),
            )
            plan["stream"] = chosen["id"]
            return plan
        embedded = _choose(
            [s for s in streams if not s["sidecar"]],
            now_playing.get("subtitle_stream"),
            language,
        )
        plan["why"] = (
            "its subtitles are inside the video file, which Plex does not hand out"
            if embedded
            else "it has no text subtitles"
        )
        if part.get("key"):
            index = embedded.get("index") if embedded else None
            index = index if isinstance(index, int) else None
            if index is None and audio is False:
                plan["why"] += " and its dialogue is in another language"
                return plan
            plan["read"] = {
                "path": part["key"],
                "index": index,
                "kbps": kbps,
                "audio": audio if type(audio) is int else None,
            }
        return plan
    streams = [
        {
            "id": str(s.get("Index")),
            "text": bool(s.get("IsTextSubtitleStream")),
            "sidecar": bool(s.get("IsExternal")),
            "forced": bool(s.get("IsForced")),
            "hi": bool(s.get("IsHearingImpaired")),
            "lang": str(s.get("Language") or ""),
            "title": str(s.get("Title") or ""),
        }
        for s in now_playing.get("streams") or []
        if s.get("Type") == "Subtitle" and s.get("Index") is not None
    ]
    item, source = (
        now_playing["key"],
        now_playing.get("media_source") or now_playing["key"],
    )
    whole = f"/Videos/{urllib.parse.quote(item)}/stream?static=true&mediaSourceId={urllib.parse.quote(source)}"
    kbps = _jellyfin_kbps(c, now_playing)
    plan["video"] = {"path": whole, "kbps": kbps}
    chosen = _choose(streams, now_playing.get("subtitle_stream"), language)
    if chosen:
        path = f"/Videos/{urllib.parse.quote(item)}/{urllib.parse.quote(source)}/Subtitles/{chosen['id']}/Stream.srt"
        plan["raw"] = _cached(
            c, f"jellyfin-{item}-{chosen['id']}", lambda: _raw(c, path, timeout=60)
        )
        plan["stream"] = chosen["id"]
        return plan
    plan["why"] = "it has no text subtitles"
    audio = _audio(
        [
            {"index": s.get("Index"), "lang": str(s.get("Language") or "")}
            for s in now_playing.get("streams") or []
            if s.get("Type") == "Audio"
        ],
        language,
    )
    if audio is False:
        plan["why"] += " and its dialogue is in another language"
        return plan
    plan["read"] = {
        "path": whole,
        "index": None,
        "kbps": kbps,
        "audio": audio if type(audio) is int else None,
    }
    return plan


def _jellyfin_kbps(c, now_playing):
    """The file's bitrate, which a Jellyfin session does not give (so a 4K remux was read in full to listen to it,
    beside the human's own stream): its streams' own rates added up, else its media source's (one more request).
    """
    known = int(now_playing.get("kbps") or 0)
    if known:
        return known
    total = sum(
        int(s.get("BitRate") or 0)
        for s in now_playing.get("streams") or []
        if s.get("Type") in ("Video", "Audio")
    )
    if total:
        return total // 1000
    try:
        import companion_viewing as viewing

        user, _ = viewing._jellyfin_user(c)
        item = viewing._get(
            c, f"/Users/{user}/Items/{urllib.parse.quote(str(now_playing['key']))}"
        )
        source = str(now_playing.get("media_source") or now_playing["key"])
        for media in (item or {}).get("MediaSources") or []:
            if str(media.get("Id")) == source:
                return int(media.get("Bitrate") or 0) // 1000
    except Exception:  # noqa: BLE001 -- unknown stays unknown
        pass
    return 0


def _audio(tracks, language="en"):
    """The audio track to listen to: the container index of the first in the companion's language; None for the
    film's first track (one with no language given, or none listed); False when every track is in another language
    (the speech model hears only hers, and turns any other into confident nonsense)."""
    lang = (language or "en")[:2].lower()
    tracks = [t for t in tracks if isinstance(t.get("index"), int)]
    for t in tracks:
        if t["lang"][:2].lower() == lang:
            return t["index"]
    if not tracks or any(t["lang"].strip().lower() in UNTAGGED for t in tracks):
        return None
    return False


def subtitles(c, now_playing):
    """(raw text, stream id) for the title being played, or (None, why not)."""
    plan = dialogue(c, now_playing)
    return (plan["raw"], plan["stream"]) if plan["raw"] else (None, plan["why"])


def _cached(c, name, fetch):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:120] + ".srt"
    folder = cache_dir(c)
    path = folder / safe
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        pass
    text = fetch()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        cp.atomic_write(path, text)
        old = sorted(folder.glob("*.srt"), key=lambda p: p.stat().st_mtime)
        for stale in old[:-SUB_CACHE_KEEP]:
            stale.unlink(missing_ok=True)
    except OSError:
        pass
    return text


# ---- reading the film itself ---------------------------------------------------------------------------------------
class _RelayHandler(http.server.BaseHTTPRequestHandler):
    def _forward(self, body):
        relay = self.server.relay
        if self.path != relay.secret:
            self.send_error(404)
            return
        headers = dict(relay.headers)
        if self.headers.get("Range"):
            headers["Range"] = self.headers["Range"]
        request = urllib.request.Request(
            relay.upstream, headers=headers, method="GET" if body else "HEAD"
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as upstream:
                self.send_response(upstream.status)
                for name in (
                    "Content-Type",
                    "Content-Length",
                    "Content-Range",
                    "Accept-Ranges",
                ):
                    if upstream.headers.get(name):
                        self.send_header(name, upstream.headers[name])
                self.end_headers()
                while body:
                    chunk = upstream.read(1 << 16)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except urllib.error.HTTPError as exc:
            self.send_error(exc.code)
        except (OSError, ConnectionError):
            pass

    def do_GET(self):
        self._forward(True)

    def do_HEAD(self):
        self._forward(False)

    def log_message(self, *args):
        pass


class Relay:
    """The film, on this machine only, for ffmpeg: it adds the server's token itself, so the token never sits in a
    process's arguments (which other users of the machine can read). A random path, gone when closed.
    """

    def __init__(self, upstream, headers):
        self.upstream, self.headers = upstream, headers
        self.secret = "/" + uuid.uuid4().hex
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RelayHandler)
        self.httpd.daemon_threads = True
        self.httpd.relay = self
        threading.Thread(
            target=self.httpd.serve_forever, name="watchalong-relay", daemon=True
        ).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}{self.secret}"

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


_listen_python = {}


def listen_python(c):
    """An interpreter that has faster_whisper and numpy (Hermes installs one for its own voice transcription), or "".
    TAMANITOMO_LISTEN_PYTHON names one directly."""
    root = str(c.hermes_root)
    if root in _listen_python:
        return _listen_python[root]
    named = os.environ.get("TAMANITOMO_LISTEN_PYTHON", "")
    candidates = [named] if named else []
    candidates += sorted(
        glob.glob(
            os.path.join(
                root, "installs", "*", "environments", "*", "venv", "bin", "python"
            )
        ),
        key=lambda path: os.path.getmtime(path),
        reverse=True,
    )
    found = ""
    for python in candidates:
        try:
            done = subprocess.run(
                [python, "-c", "import faster_whisper, numpy"],
                capture_output=True,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if done.returncode == 0:
            found = python
            break
    _listen_python[root] = found
    return found


class Transcriber:
    """companion_listen_worker.py in its own process: PCM chunks in, lines on the film's clock out."""

    def __init__(self, python, model="small.en", language="en", timeout=180):
        self.proc = subprocess.Popen(
            [python, str(WORKER), model, language],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.time() + timeout
        line = b""
        while time.time() < deadline and not line:
            line = self.proc.stdout.readline()
        if not line or not json.loads(line).get("ready"):
            self.close()
            raise ValueError("the speech model did not start")

    def __call__(self, offset_ms, pcm):
        header = (
            json.dumps({"offset_ms": int(offset_ms), "bytes": len(pcm)}).encode()
            + b"\n"
        )
        self.proc.stdin.write(header + pcm)
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise ValueError("the speech model stopped")
        rows = json.loads(line).get("cues") or []
        return [
            Cue(int(r["start"]), int(r["end"]), clean(r["text"]))
            for r in rows
            if clean(r.get("text"))
        ]

    def close(self):
        try:
            self.proc.kill()
        except OSError:
            pass


def can_read(c, plan):
    """(True, "") when the film itself can be read for this plan, else (False, why not)."""
    read = (plan or {}).get("read")
    if not read:
        return False, (plan or {}).get("why") or "it has no text subtitles"
    if not shutil.which("ffmpeg"):
        return False, plan["why"] + ", and ffmpeg is not installed here to read it"
    if read.get("kbps") and read["kbps"] > MAX_READ_KBPS:
        return (
            False,
            plan["why"]
            + ", and the file is too heavy to read alongside your own stream",
        )
    if read.get("index") is None and not listen_python(c):
        return False, plan["why"] + ", and no speech model is installed to listen to it"
    return True, ""


class Reader(threading.Thread):
    """ffmpeg reading the film at its own pace from a little ahead of the playhead: its embedded subtitle track, or
    its sound for the speech model. Lines go into the track as they come."""

    def __init__(self, c, plan, track, start_ms, transcriber=None, realtime=True):
        super().__init__(name="watchalong-reader", daemon=True)
        self.realtime = (
            realtime  # at the film's own pace; tests read as fast as they can
        )
        self.c, self.read, self.track = c, plan["read"], track
        self.mode = "subtitles" if self.read.get("index") is not None else "listen"
        self.begin_ms = max(0, int(start_ms) + LEAD_MS[self.mode])
        self.transcriber = transcriber
        self.proc = None
        self.stopped = threading.Event()
        self.error = ""

    def command(self, url):
        head = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", *(["-re"] if self.realtime else []),
                "-ss", f"{self.begin_ms / 1000:.3f}", "-i", url]  # fmt: skip
        if self.mode == "subtitles":
            # -copyts: lines keep the film's own clock. Without it, how far they are shifted depends on where
            # the seek landed (the keyframe before it), not on the position asked for.
            return head[:-2] + ["-copyts"] + head[-2:] + [
                "-map", f"0:{self.read['index']}", "-c:s", "srt", "-f", "srt", "pipe:1"]  # fmt: skip
        return head + [
            "-map",
            (
                f"0:{self.read['audio']}"
                if type(self.read.get("audio"))
                is int  # never a bool: False means "not this film"
                else "0:a:0"
            ),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "pipe:1",
        ]

    def run(self):
        import companion_viewing as viewing

        relay = None
        try:
            token = viewing._token(self.c)
            relay = Relay(
                self.c.media_server.rstrip("/") + self.read["path"],
                _headers(self.c, token),
            )
            self.proc = subprocess.Popen(
                self.command(relay.url),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            if self.mode == "subtitles":
                self._subtitles()
            else:
                self._listen()
        except (
            Exception
        ) as exc:  # noqa: BLE001 -- a reader that fails leaves the track as it is
            self.error = str(exc)[:200]
        finally:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
            if relay:
                relay.close()

    def _subtitles(self):
        block = []
        for raw in self.proc.stdout:
            if self.stopped.is_set():
                return
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line.strip():
                block.append(line)
                continue
            if block:
                cues = parse_subtitles("\n".join(block))
                block = []
                self.track.add(
                    cues, "subtitles"
                )  # already on the film's clock (-copyts)

    def _listen(self):
        size = LISTEN_CHUNK_S * 16000 * 2
        offset = self.begin_ms
        while not self.stopped.is_set():
            pcm = b""
            while len(pcm) < size:
                chunk = self.proc.stdout.read(size - len(pcm))
                if not chunk:
                    break
                pcm += chunk
            if not pcm or self.stopped.is_set():
                return
            self.track.add(self.transcriber(offset, pcm), "listening")
            offset += len(pcm) // 32

    def stop(self):
        self.stopped.set()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except OSError:
                pass


# ---- the clock between reads -------------------------------------------------------------------------------------
# ---- seeing it, and keeping the story -------------------------------------------------------------------------------
def frame_command(url, ms, path, width=FRAME_WIDTH, lean=True):
    """ffmpeg for one glimpse: the first frame decoded where the seek lands, the keyframe at or before the moment and
    never after it (a frame past the playhead would be a spoiler), and about a megabyte of the film read for it.
    -copyts keeps the film's own clock: without it that keyframe is stamped before the seek point and a still-image
    output drops it as too early, writing the next keyframe instead. Not -skip_frame nokey: decoding only key frames
    skips a Blu-ray's open-GOP keyframes and lands seconds past the moment (5 s on a real episode) after reading
    several megabytes. Lean: the stream probe is cut to the header (a container that needs more is tried again in
    full)."""
    probe = ["-probesize", "200000", "-analyzeduration", "0"] if lean else []
    return ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-noaccurate_seek", "-copyts", *probe,
            "-threads", "1", "-ss", f"{max(0, int(ms)) / 1000:.3f}", "-i", url, "-map", "0:v:0", "-frames:v", "1",
            "-vf", f"scale={int(width)}:-2", "-q:v", "5", str(path)]  # fmt: skip


def grab_frames(view, video, moments, folder, timeout=25):
    """[(moment ms, jpeg path)] for each moment that could be seen, read through a local relay (the server's token
    never sits in a process's arguments). No ffmpeg, a failed seek, a server that will not hand the file out: fewer
    glimpses, never an error."""
    if not video or not video.get("path") or not shutil.which("ffmpeg"):
        return []
    import companion_viewing as viewing

    try:
        folder.mkdir(parents=True, exist_ok=True)
        relay = Relay(
            view.media_server.rstrip("/") + video["path"],
            _headers(view, viewing._token(view)),
        )
    except (OSError, ValueError):
        return []
    out = []
    try:
        lean = True
        for ms in moments:
            path = folder / f"{int(ms):010d}.jpg"
            for attempt in (lean, False) if lean else (False,):
                try:
                    done = subprocess.run(
                        frame_command(relay.url, ms, path, lean=attempt),
                        capture_output=True,
                        timeout=timeout,
                    )
                except (OSError, subprocess.SubprocessError):
                    continue
                if done.returncode == 0 and path.is_file() and path.stat().st_size:
                    out.append((int(ms), path))
                    lean = attempt  # a file that needed the full probe gets it from here on
                    break
    finally:
        relay.close()
    return out


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:120]


def _plex_meta(view, key):
    import companion_viewing as viewing

    found = (
        viewing._get(view, f"/library/metadata/{urllib.parse.quote(str(key))}") or {}
    )
    return ((found.get("MediaContainer") or {}).get("Metadata") or [{}])[0]


def cast_of(view, now_playing):
    """(characters, about the show) from the server's own metadata: names as they are spelled, so "Bel" heard is Bell,
    and the boy on the roof can be named once the dialogue makes clear who he is. For an episode, the show's main
    cast and premise too. One or two requests per title; ([], "") on any failure."""
    import companion_viewing as viewing

    names, about = [], ""
    try:
        if now_playing.get("server") == "plex":
            meta = _plex_meta(view, now_playing["key"])
            roles = list(meta.get("Role") or [])
            if now_playing.get("what") == "episode" and meta.get(
                "grandparentRatingKey"
            ):
                show = _plex_meta(view, meta["grandparentRatingKey"])
                roles += show.get("Role") or []
                about = str(show.get("summary") or "")
            names = [r.get("role") for r in roles]
        else:
            user, _ = viewing._jellyfin_user(view)
            item = (
                viewing._get(
                    view,
                    f"/Users/{user}/Items/{urllib.parse.quote(str(now_playing['key']))}",
                )
                or {}
            )
            people = list(item.get("People") or [])
            if now_playing.get("what") == "episode" and item.get("SeriesId"):
                series = (
                    viewing._get(
                        view,
                        f"/Users/{user}/Items/{urllib.parse.quote(str(item['SeriesId']))}",
                    )
                    or {}
                )
                people += series.get("People") or []
                about = str(series.get("Overview") or "")
            names = [
                p.get("Role") for p in people if p.get("Type") in ("Actor", "GuestStar")
            ]
    except Exception:  # noqa: BLE001 -- notes without names, as before
        return [], ""
    cast, seen = [], set()
    for name in names:
        name = re.sub(
            r"\s*\((voice|uncredited|archive footage)\)\s*$",
            "",
            str(name or ""),
            flags=re.I,
        ).strip()
        name = name.split(" / ")[0].strip()
        if name and len(name) <= 40 and name.lower() not in seen:
            seen.add(name.lower())
            cast.append(name)
    return cast[:CAST_MAX], clean_note(about, 300)


def story_path(c, server, key):
    return story_dir(c) / (_safe(f"{server}-{key}") + ".json")


def read_story(c, server, key):
    """A title's notes as saved: {"notes", "so_far", "folded"}, or {} (her context reads them fresh)."""
    try:
        data = json.loads(story_path(c, server, key).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    notes = [
        n for n in data.get("notes") or [] if isinstance(n, dict) and n.get("text")
    ]
    return {
        "notes": notes,
        "so_far": str(data.get("so_far") or ""),
        "folded": min(int(data.get("folded") or 0), len(notes)),
    }


def _scene_story(notes, so_far, folded, position_ms, previously=""):
    """{"so_far", "previously", "notes": [[from, to, text]]} as of the playhead, nothing past it. Watched again from
    well before what the story so far covers, it is left out."""
    covered = notes[folded - 1]["to"] if folded else 0
    shown = [n for n in notes[folded:] if n["to"] <= position_ms + 5000][-NOTES_OPEN:]
    return {
        "so_far": so_far if position_ms >= covered - 300_000 else "",
        "previously": previously,
        "notes": [[n["from"], n["to"], n["text"]] for n in shown],
    }


class Story:
    """One title's notes as it plays, {"from", "to", "text"} a stretch at a time, the older ones folded into "the
    story so far". Kept per title, so a film finished tomorrow goes on from where it stopped.
    """

    def __init__(self, c, now_playing):
        self.c = c
        self.title = _title(now_playing)
        self.path = story_path(c, now_playing["server"], now_playing["key"])
        self.lock = threading.Lock()
        self.notes, self.so_far, self.folded = [], "", 0
        self.added = 0  # notes written in this sitting
        self.previously = ""  # the last episode of the same show they watched together
        # the characters' names and the show's premise (cast_of)
        self.cast, self.about = [], ""
        # the last time they watched this together, a day or more ago (watched_before)
        self.before = ""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.notes = [
                n
                for n in data.get("notes") or []
                if isinstance(n, dict) and n.get("text")
            ]
            self.so_far = str(data.get("so_far") or "")
            self.folded = min(int(data.get("folded") or 0), len(self.notes))
        except (OSError, ValueError, TypeError):
            pass

    def covered(self, start, end):
        """Most of this stretch already has a note (watched again after a skip back)."""
        with self.lock:
            for n in self.notes:
                overlap = min(end, n["to"]) - max(start, n["from"])
                if overlap > (end - start) / 2:
                    return True
        return False

    def add(self, start, end, text, frames=0, lines=0):
        with self.lock:
            self.notes.append(
                {"from": int(start), "to": int(end), "text": text, "frames": frames, "lines": lines}
            )  # fmt: skip
            opened = self.notes[self.folded :]
            opened.sort(key=lambda n: n["from"])
            self.notes[self.folded :] = opened
            self.added += 1
        self.save()

    def to_fold(self):
        """The oldest open notes, when it is time to fold them into the story so far; else []."""
        with self.lock:
            opened = self.notes[self.folded :]
            return (
                list(opened[: len(opened) - NOTES_OPEN])
                if len(opened) >= FOLD_AT
                else []
            )

    def fold(self, story, count):
        with self.lock:
            self.so_far = story[:STORY_CHARS]
            self.folded = min(len(self.notes), self.folded + count)
        self.save()

    def open_notes(self, until_ms=None):
        with self.lock:
            return [
                n
                for n in self.notes[self.folded :]
                if until_ms is None or n["to"] <= until_ms + 5000
            ]

    def for_scene(self, position_ms):
        with self.lock:
            notes, so_far, folded = list(self.notes), self.so_far, self.folded
        return _scene_story(notes, so_far, folded, position_ms, self.previously)

    def known(self, before_ms):
        """What the note-taker is told of before this stretch: the story so far and the last two notes."""
        scene = self.for_scene(before_ms)
        out = []
        if scene["previously"]:
            out.append("Previously: " + scene["previously"])
        if scene["so_far"]:
            out.append("So far: " + scene["so_far"])
        out += [f"[{_mmss(a)}-{_mmss(b)}] {text}" for a, b, text in scene["notes"][-2:]]
        return "\n".join(out)

    def whole(self):
        """The story so far and every note after it, for the memory of having watched it."""
        with self.lock:
            rest = " ".join(n["text"] for n in self.notes[self.folded :])
            return " ".join(x for x in (self.so_far, rest) if x).strip()

    def save(self):
        with self.lock:
            data = {
                "title": self.title,
                "updated": dt.datetime.now(dt.timezone.utc).isoformat(
                    timespec="seconds"
                ),
                "notes": self.notes,
                "so_far": self.so_far,
                "folded": self.folded,
            }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            cp.atomic_write(self.path, json.dumps(data, ensure_ascii=False))
            _prune_stories(self.path.parent)
        except OSError:
            pass


def _prune_stories(folder):
    try:
        files = sorted(
            folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        cutoff = time.time() - STORY_KEEP_DAYS * 86400
        for i, path in enumerate(files):
            if i >= STORIES_KEPT or path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)
    except OSError:
        pass


def note_messages(c, now_playing, span, lines, frames, known="", cast=(), about=""):
    """The small request for one stretch's note: what is on, what was said in it, glimpses of it (oldest first, each
    after its time), what came before, and the rule: only what this stretch shows."""
    title = _title(now_playing)
    synopsis = (now_playing.get("summary") or "").strip()[:500]
    said = "\n".join(f"[{_mmss(cue.start)}] {cue.text}" for cue in lines)
    if len(said) > 2400:
        said = "...\n" + said[-2400:]
    text = (
        f"{title}, from {_mmss(span[0])} to {_mmss(span[1])}."
        + (f" About it: {synopsis}" if synopsis else "")
        + (f"\nThe show: {about}" if about else "")
        + (
            f"\nCharacters (as the server spells them): {', '.join(cast)}"
            if cast
            else ""
        )
        + (f"\n\nEarlier notes:\n{known}" if known else "")
        + (
            f"\n\nSaid in this stretch:\n{said}"
            if said
            else "\n\nNothing was said in this stretch, or it could not be heard."
        )
        + (
            f"\n\n{len(frames)} glimpses of the screen follow, oldest first, each after its time."
            if frames
            else ""
        )
        + "\n\nWrite the note for this stretch: what happens, who does what and where, and anything striking on "
        "screen (a fight, a leap, a chase, a kiss, a reveal, a joke). Names only where the dialogue, the notes, the "
        "description or the characters make clear who is who (spelled as listed); otherwise describe people by how "
        "they look. Only what this stretch shows: never what "
        "it means for later or what happens next. One to three plain sentences, under 60 words, present tense. If "
        "nothing happens (logos, credits, a black screen), say just that in a few words."
        + (
            "\n\nLast, on a line of its own: STANDOUT: yes, if this stretch has a moment people watching together "
            "would turn to each other about (a breathtaking fight or stunt, a shock, a kiss, a big reveal, a death); "
            "otherwise STANDOUT: no."
            if frames
            else ""
        )
    )
    system = (
        "You keep short, factual notes on a film or an episode as it is watched, a stretch at a time, so the people "
        "watching it can talk about it afterwards."
    )
    if not frames:
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": text},
        ]
    content = [{"type": "text", "text": text}]
    for ms, path in frames:
        content.append({"type": "text", "text": f"[{_mmss(ms)}]"})
        data = base64.b64encode(pathlib.Path(path).read_bytes()).decode("ascii")
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64," + data},
            }
        )
    return [{"role": "system", "content": system}, {"role": "user", "content": content}]


def fold_messages(c, now_playing, so_far, notes):
    """The small request that folds the oldest notes into the story so far."""
    listed = "\n".join(
        f"[{_mmss(n['from'])}-{_mmss(n['to'])}] {n['text']}" for n in notes
    )
    text = (
        f"The story so far of {_title(now_playing)}:\n{so_far or '(nothing yet)'}\n\n"
        f"Notes on what came next, in order:\n{listed}\n\n"
        f"Rewrite the story so far to include them, in under {STORY_WORDS} words: the people (by name where known), "
        "what has happened in order, and the striking moments. Only what the story and the notes say; nothing about "
        "what comes next. Plain prose, no headings."
    )
    return [
        {"role": "system", "content": "You keep the running story of a film or an episode as it is watched."},
        {"role": "user", "content": text},
    ]  # fmt: skip


def describe(c, messages, timeout=90):
    """Her background model, for a note or a fold: a small call, never a tool and never her conversation. With
    pictures, no fallback (a fallback model may not take them); the caller tries again without.
    """
    import companion_worker_model as worker_model

    route = worker_model.resolve(c, "loops")
    pictures = any(isinstance(m.get("content"), list) for m in messages)
    reply = worker_model.complete(
        c,
        {"messages": messages, "max_tokens": 4000, "temperature": 0.3},
        route,
        timeout=timeout,
        what="Watching together",
        require_thinking=False,
        allow_fallback=not pictures,
    )
    if str(reply.get("finish_reason") or "").lower() in CUT_OFF:
        # a thinking model can spend the allowance before it finishes the answer: half a note is not a note
        raise ValueError("the answer was cut off before it ended")
    return reply.get("content") or ""


def clean_note(text, limit=NOTE_CHARS):
    """A note as plain text: no quotes or headings around it, cut at a sentence when it runs long."""
    text = re.sub(r"\s+", " ", str(text or "")).strip().strip('"').strip()
    text = re.sub(r"^(note|story so far|the story so far)\s*:\s*", "", text, flags=re.I)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: end + 1] if end > limit // 2 else cut.rstrip() + "...").strip()


def previously(c, now_playing, now=None):
    """For an episode: the story of the last episode of the same show they watched together lately, or ""."""
    show = (now_playing.get("show") or "").strip()
    if now_playing.get("what") != "episode" or not show:
        return ""
    now = now or dt.datetime.now(dt.timezone.utc)
    for row in reversed(_tail_rows(log_path(c))):
        if row.get("event") != "watched" or row.get("show") != show:
            continue
        if row.get("key") == now_playing.get("key"):
            continue
        try:
            when = dt.datetime.fromisoformat(row["at"])
        except (KeyError, ValueError, TypeError):
            continue
        if (now - when).days > PREVIOUSLY_DAYS:
            return ""
        story = clean_note(row.get("story"), 600)
        return f"{row.get('title')}: {story}" if story else ""
    return ""


def _before_line(c, now_playing):
    before = watched_before(c, now_playing)
    if not before:
        return ""
    try:
        from zoneinfo import ZoneInfo

        day = before["at"].astimezone(ZoneInfo(c.timezone))
    except Exception:  # noqa: BLE001
        day = before["at"]
    when = f"{day.strftime('%B')} {day.day}, {day.year}"
    how = "to the end" if before.get("finished") else "part of the way"
    return f"You watched this together before, {how}, on {when}" + (
        f": {before['story']}" if before.get("story") else "."
    )


def watched_before(c, now_playing, now=None):
    """The last time they watched this same title together (a day or more ago), from the whole watching log:
    {"at", "story", "finished"}, or {}. A film they come back to in a year is one she remembers watching with them.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    title = _title(now_playing)
    found = {}
    try:
        with log_path(c).open(encoding="utf-8") as f:
            for line in f:
                if '"watched"' not in line:
                    continue
                try:
                    row = json.loads(line)
                    when = dt.datetime.fromisoformat(row["at"])
                except (ValueError, KeyError, TypeError):
                    continue
                same = row.get("key") == now_playing.get("key") and row.get(
                    "server"
                ) == now_playing.get("server")
                if (
                    row.get("event") == "watched"
                    and (same or row.get("title") == title)
                    and (now - when).days >= 1
                ):
                    found = {
                        "at": when,
                        "story": clean_note(row.get("story"), 400),
                        "finished": row.get("finished"),
                    }
    except OSError:
        return {}
    return found


def next_episode(view, server, key):
    """The episode after this one on its server ("S1E2 “Title”" with the show's name), or "" (the last one there,
    or unreadable)."""
    import companion_viewing as viewing

    try:
        if server == "plex":
            show = _plex_meta(view, key).get("grandparentRatingKey")
            if not show:
                return ""
            found = (
                viewing._get(
                    view, f"/library/metadata/{urllib.parse.quote(str(show))}/allLeaves"
                )
                or {}
            )
            leaves = (found.get("MediaContainer") or {}).get("Metadata") or []
            keys = [str(x.get("ratingKey")) for x in leaves]
            at = keys.index(str(key)) if str(key) in keys else -1
            item = (
                viewing._plex_item(leaves[at + 1])
                if 0 <= at < len(leaves) - 1
                else None
            )
        else:
            user, _ = viewing._jellyfin_user(view)
            this = (
                viewing._get(
                    view, f"/Users/{user}/Items/{urllib.parse.quote(str(key))}"
                )
                or {}
            )
            if not this.get("SeriesId"):
                return ""
            found = viewing._get(view, f"/Shows/{urllib.parse.quote(str(this['SeriesId']))}/Episodes",
                                 [("UserId", user), ("StartItemId", str(key)), ("Limit", "2")]) or {}  # fmt: skip
            rows = found.get("Items") or []
            ok = len(rows) > 1 and str(rows[0].get("Id")) == str(key)
            item = viewing._jellyfin_item(rows[1]) if ok else None
        return viewing.label(item) if item else ""
    except Exception:  # noqa: BLE001 -- unknown is no news
        return ""


def next_of_cached(c, lookup=next_episode):
    """next_of(row) for ours(): the next episode after a watched one, asked of its server at most every few hours
    per show (state/watchalong/next.json)."""
    import companion_viewing as viewing

    path = pathlib.Path(c.home) / "state" / "watchalong" / "next.json"
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}

    def next_of(row):
        key, server = str(row.get("key") or ""), str(row.get("server") or "")
        known = cache.get(f"{server}:{key}") or {}
        if known and time.time() - float(known.get("checked") or 0) < NEXT_REFRESH_S:
            return known.get("next") or ""
        found = lookup(viewing.server_for(c, {"base": row.get("base")}), server, key)
        cache[f"{server}:{key}"] = {"checked": time.time(), "next": found}
        for stale in sorted(cache, key=lambda k: cache[k].get("checked") or 0)[:-50]:
            cache.pop(stale, None)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            cp.atomic_write(path, json.dumps(cache))
        except OSError:
            pass
        return found

    return next_of


def ours(c, now=None, next_of=None):
    """What they have been watching together lately, from the watching log: the newest of each show or film (the
    last month), where they left it and, for a show finished to the end, whether the next episode is on the server
    (next_of). Phrases for her viewing sense, newest first."""
    import companion_viewing as viewing

    now = now or dt.datetime.now(dt.timezone.utc)
    latest = {}
    for row in _tail_rows(log_path(c)):
        if row.get("event") != "watched":
            continue
        try:
            when = dt.datetime.fromisoformat(row["at"])
        except (KeyError, ValueError, TypeError):
            continue
        if (now - when).days <= OURS_DAYS:
            latest[row.get("show") or row.get("title")] = {**row, "when": when}
    out = []
    for name, row in sorted(latest.items(), key=lambda kv: kv[1]["when"], reverse=True)[
        :OURS_SHOWN
    ]:
        day = viewing._when(row["when"].astimezone(now.tzinfo), now)
        if row.get("show"):
            episode = str(row.get("title") or "").replace(row["show"], "").strip(
                " -"
            ) or row.get("title")
            how = (
                "to the end"
                if row.get("finished")
                else f"stopped at {_mmss(row.get('position_ms') or 0)}"
            )
            phrase = f"{row['show']}, last {episode} {day} ({how})"
            following = next_of(row) if (next_of and row.get("finished")) else ""
            if following:
                short = following.replace(row["show"], "").strip(" -") or following
                phrase += f"; the next, {short}, is on the server"
        elif row.get("finished"):
            phrase = f"{name}, {day}, to the end"
        else:
            length = f" of {_mmss(row['length_ms'])}" if row.get("length_ms") else ""
            phrase = (
                f"{name}, stopped at {_mmss(row.get('position_ms') or 0)}{length} {day}"
            )
        out.append(phrase)
    return out


def _tail_rows(path, size=2_000_000):
    """The log's last rows (its last two megabytes): newest last."""
    try:
        with path.open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - size))
            raw = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    rows = []
    for line in raw.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


class Playhead:
    """Where the playhead is, carried forward between the server's reports; a jump is a seek.

    The server only knows what the player last told it, so the same position can come back several reads running
    while the film plays on: that is not a pause or a jump, and the estimate keeps running. A report ahead of the
    estimate is taken (the estimate was behind); one a little behind is an old report, unless it stays behind.
    """

    def __init__(self):
        self.reported_ms = 0
        self.reported_at = None
        self.state = "stopped"
        self.raw = None  # the last position the server said, as said
        self.behind = 0

    def _set(self, position_ms, state, at):
        self.reported_ms, self.reported_at, self.state = int(position_ms), at, state
        self.behind = 0

    def update(self, position_ms, state, at):
        """A fresh report. Returns True when it is a seek (or the first report)."""
        position_ms = int(position_ms)
        if self.reported_at is None:
            self.raw = position_ms
            self._set(position_ms, state, at)
            return True
        expected = self.estimate(at)
        unchanged = position_ms == self.raw
        self.raw = position_ms
        if state != "playing" or self.state != "playing":
            # Pausing, buffering, resuming: the server's position is exact at these moments.
            seek = abs(position_ms - expected) > SEEK_MS
            if not (unchanged and state == self.state == "playing"):
                self._set(position_ms, state, at)
            return seek
        if unchanged:
            return False  # nothing new from the player: keep running on
        delta = position_ms - expected
        if abs(delta) > SEEK_MS:
            self._set(position_ms, state, at)
            return True
        if delta >= 0:
            self._set(position_ms, state, at)
        elif -delta > BEHIND_MS:
            self.behind += 1
            if self.behind >= 2:
                self._set(position_ms, state, at)
        return False

    def estimate(self, at):
        if self.reported_at is None:
            return 0
        if self.state != "playing":
            return self.reported_ms
        return self.reported_ms + int(max(0.0, at - self.reported_at) * 1000)


# ---- her side: what she would say --------------------------------------------------------------------------------
def _mmss(ms):
    seconds = max(0, int(ms // 1000))
    hours, rest = divmod(seconds, 3600)
    return (
        f"{hours}:{rest // 60:02d}:{rest % 60:02d}"
        if hours
        else f"{rest // 60}:{rest % 60:02d}"
    )


def _who_she_is(c, limit=1600):
    """A short self: the start of her SOUL, her mood and stance now, and how close they are."""
    parts = []
    try:
        soul = (pathlib.Path(c.home) / "SOUL.md").read_text(encoding="utf-8")
        soul = re.sub(r"<!--.*?-->", "", soul, flags=re.S)
        parts.append(" ".join(soul.split())[:limit])
    except OSError:
        pass
    try:
        import companion_presence as presence

        scene = presence.current(c) or {}
        for key, label in (("mood", "Your mood"), ("stance", "Privately")):
            value = str(scene.get(key) or "").strip()
            if value:
                parts.append(f"{label}: {value[:240]}")
    except Exception:  # noqa: BLE001 -- a short self is still a self
        pass
    return "\n".join(parts)


def _title(now_playing):
    import companion_viewing as viewing

    return viewing.label(now_playing)


def prompt(c, now_playing, lines, trigger, said, reach_text, story="", seen=""):
    """The small request: who she is, what is on, what was just said, and the rule that silence is fine."""
    title = _title(now_playing)
    heard = "\n".join(
        (">> " if cue is trigger else "   ") + f"[{_mmss(cue.start)}] {cue.text}"
        for cue in lines
    )
    before = (
        "; ".join(
            f'"{row["said"]}" at {_mmss(row["position_ms"])}' for row in said[-3:]
        )
        or "nothing yet"
    )
    synopsis = (now_playing.get("summary") or "").strip()
    system = (
        f"You are {c.agent}. This is you:\n{_who_she_is(c)}\n\n"
        f"You and {c.human} are watching {title} together right now; you follow it line by line. Speak as yourself "
        f"to {c.human}, never as a narrator, a reviewer or an assistant."
    )
    user = (
        f"On now: {title}, {_mmss(now_playing.get('position_ms') or 0)}"
        + (
            f" of {_mmss(now_playing['length_ms'])}"
            if now_playing.get("length_ms")
            else ""
        )
        + (f". About it: {synopsis[:300]}" if synopsis else "")
        + (f"\n\nWhat you have watched so far (your notes):\n{story}" if story else "")
        + (
            f"\n\nWhat you just saw on screen (your note on the last stretch): {seen}"
            if seen
            else ""
        )
        + (
            f"\n\nJust said (oldest first; >> is the line that was just spoken, {trigger_kind(trigger)}):\n{heard}"
            if trigger
            else (f"\n\nJust said (oldest first):\n{heard}" if heard else "")
        )
        + f"\n\nWhat you have said so far tonight: {before}.\n"
        f"It would reach {c.human} {reach_text}.\n\n"
        f"Would you say something right now, as yourself, about {'what you just saw' if seen else 'what was just said'}? "
        "Only if you really would: most moments pass without a word. Never describe or guess what happens next; you "
        "only know what has happened up to now. Keep it short and in your own voice (one line, "
        f"up to {SAY_CHARS} characters).\n"
        'Answer only JSON: {"say": "...", "buzz": "tap" | "message" | "nudge"} '
        "(tap: a light touch; message: an ordinary note; nudge: playful, an elbow in the ribs), "
        'or {"say": ""} to stay quiet.'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def trigger_kind(cue):
    kind = score(cue, OPENING_MS, None)[1] if cue else ""
    return kind or "an ordinary line"


def parse_reply(content):
    """{"say", "buzz"} from her answer, or None for silence. Tolerates prose around the JSON."""
    content = (content or "").strip()
    if not content or content.upper().startswith("SILENT"):
        return None
    match = re.search(r"\{.*\}", content, re.S)
    try:
        data = json.loads(match.group(0)) if match else {}
    except ValueError:
        data = {}
    if not data:
        # Cut off after her words were complete ({"say": "...", "buzz": "...): the words still count.
        said = re.search(r'"say"\s*:\s*"((?:[^"\\]|\\.)*)"', content)
        buzz = re.search(r'"buzz"\s*:\s*"(tap|message|nudge)"', content)
        try:
            data = {"say": json.loads(f'"{said.group(1)}"')} if said else {}
        except ValueError:
            data = {}
        if data and buzz:
            data["buzz"] = buzz.group(1)
    say = " ".join(str(data.get("say") or "").split()).strip()
    if len(say) > 1 and say[0] == say[-1] == '"':
        say = say[
            1:-1
        ].strip()  # wrapped in quotes as a whole; a quoted phrase inside keeps both of its quotes
    say = say[:SAY_CHARS]
    if not say or say.upper() == "SILENT":
        return None
    buzz = str(data.get("buzz") or "message").lower()
    return {"say": say, "buzz": buzz if buzz in BUZZES else "message"}


def ask(c, messages, timeout=45):
    """Her chat model, a small call: never Hermes's whole conversation, never a tool."""
    import companion_worker_model as worker_model

    route = worker_model.resolve(c, "chat")
    reply = worker_model.complete(
        c,
        {"messages": messages, "max_tokens": REACTION_TOKENS, "temperature": 0.8},
        route,
        timeout=timeout,
        what="Watching together",
        require_thinking=False,
    )
    return reply.get("content") or "", reply.get("model") or route.get("model")


# ---- reaching the human --------------------------------------------------------------------------------------------
def last_place(c):
    """Where the human last said something to her: "wearable" (a device keeping its own conversation through the
    app's chat, which names its place), "telegram", "app", "game" or "" (unknown). From the conversations her thread
    counts."""
    import companion_thread as thread

    found, _why = thread._store_scope(c)
    if not found:
        return ""
    resolved, scope, params = found
    try:
        con = sqlite3_connect(resolved)
        try:
            row = con.execute(
                thread._message_query(con, scope, "s.id,s.source,m.timestamp")
                + " AND m.role='user' ORDER BY m.timestamp DESC LIMIT 1",
                params,
            ).fetchone()
        finally:
            con.close()
    except Exception:  # noqa: BLE001 -- unknown is an answer
        return ""
    if not row:
        return ""
    session, source = str(row[0]), str(row[1] or "")
    try:
        sys.path.append(str(pathlib.Path(__file__).resolve().parents[2]))
        from kit.app import runtime

        placed = bool(runtime.read_workspace_places(c).get(session, ""))
    except Exception:  # noqa: BLE001
        placed = False
    if placed:
        return "wearable"
    if source in ("telegram", "matrix"):  # 3.62.0: Matrix too
        return source
    if source == "api_server":
        return "game"
    return "app"


def sqlite3_connect(path):
    import sqlite3

    con = sqlite3.connect(
        pathlib.Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=1
    )
    con.execute("PRAGMA query_only=ON")
    return con


def targets(c, now_playing):
    """Where a reaction goes, in order, each at most once: the reach setting made concrete."""
    out = []
    for want in getattr(c, "watchalong_reach", None) or ["last", "watch"]:
        if want == "last":
            place = last_place(c)
            if place in ("wearable", "telegram", "matrix"):
                want = place
            else:
                continue  # the game and the app's window have no way to be reached mid-film; the next choice does
        if want == "screen" and not now_playing.get("can_message"):
            continue
        if want in ("watch", "wearable") and not getattr(c, "device_bridge_url", ""):
            continue
        if want not in out:
            out.append(want)
    # Switched on for tonight (watching alone): the screen he is watching too.
    if "screen" not in out and now_playing.get("can_message") and screen_until(c):
        out.append("screen")
    # A wearable's messages reach the watch too (the bridge mirrors them); asked for both, one to whichever is on.
    if "wearable" in out and "watch" in out:
        out.remove("wearable")
    return out


def reach_text(c, chosen):
    words = {
        "watch": "as a buzz and a few words on their watch",
        "wearable": "on the device they wear",
        "telegram": "as a chat message",
        "matrix": "as a chat message",
        "screen": "on the TV screen itself",
    }
    return (
        " and ".join(words[t] for t in chosen) or "nowhere (you can still say it later)"
    )


def _bridge_token(c):
    path = pathlib.Path(getattr(c, "device_bridge_token_file", "") or "")
    if not str(path):
        return ""
    if not path.is_absolute():
        path = pathlib.Path(c.home) / path
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def device_send(c, text, buzz, surface, ident, photo=None):
    """POST {text, kind, surface, id[, photo]} to the device bridge: (where it went, why not). Where is a list of places
    ("watch", "wearable"); why is "" when it went, "unreachable" when the bridge did not answer or refused, and
    "nothing connected" when it answered but had nothing of theirs to show it on. A photo is a path on this machine
    (the bridge shows it once; surface "wearable-worn" takes it only while they wear the device).
    """
    url = getattr(c, "device_bridge_url", "")
    token = _bridge_token(c)
    if not url or not token:
        return [], "unreachable"
    payload = {"text": text, "kind": buzz, "surface": surface, "id": ident}
    if photo:
        payload["photo"] = str(photo)
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            body = json.loads(response.read(20000) or b"{}")
    except (urllib.error.URLError, OSError, ValueError):
        return [], "unreachable"
    places = [p for p in body.get("delivered") or [] if p != "nowhere"]
    return places, "" if places else "nothing connected"


def to_device(c, text, buzz, surface, ident):
    """POST {text, kind, surface, id} to the device bridge. Returns where it went, or ""."""
    return ",".join(device_send(c, text, buzz, surface, ident)[0])


def to_chat(c, text, platform=None):
    """Right now through Hermes (`hermes send`), not the outbox: the outbox's dispatcher runs every five minutes,
    and a reaction five minutes late is about a different scene."""
    import companion_dispatch as dispatch
    import companion_outbox as outbox

    platform = platform or outbox.default_target(c)
    try:
        ok, _detail = dispatch.hermes_send(c, text, platform)
    except (
        Exception
    ):  # noqa: BLE001 -- a failed send is reported, never raised into the follower
        return ""
    return platform if ok else ""


def to_screen(c, now_playing, text):
    status = _post(
        c,
        f"/Sessions/{urllib.parse.quote(now_playing['session'])}/Message",
        {"Header": c.agent, "Text": text, "TimeoutMs": 9000},
    )
    return "screen" if 200 <= status < 300 else ""


def deliver(c, now_playing, said):
    """Send what she said everywhere it goes. Returns the places it reached."""
    ident = "w-" + uuid.uuid4().hex[:12]
    reached = []
    for target in targets(c, now_playing):
        if target in ("watch", "wearable"):
            where = to_device(
                c,
                said["say"],
                said["buzz"],
                "auto" if target == "watch" else "wearable",
                ident,
            )
        elif target in ("telegram", "matrix"):  # 3.67.3: Matrix went to the TV screen
            where = to_chat(c, said["say"], target)
        else:
            where = to_screen(c, now_playing, said["say"])
        if where:
            reached.append(where)
    return reached


# ---- the follower ------------------------------------------------------------------------------------------------
class Follower:
    """Follows one companion's human through whatever they play. `tick()` does one step and says when to come back."""

    def __init__(
        self,
        c,
        clock=time.time,
        read=playing,
        fetch=dialogue,
        speak=ask,
        send=deliver,
        see=describe,
        frames=grab_frames,
        threaded=True,
    ):
        self.c = c
        self.clock = clock
        self.read, self.fetch, self.speak, self.send = read, fetch, speak, send
        self.see, self.frames = see, frames  # a note's model call; glimpses of the film
        self.threaded = (
            threaded  # notes are written beside the follower (tests write them in step)
        )
        self.story = None  # the notes on this title (Story)
        self.note_from = None  # where the stretch being watched for the next note began
        self.note_job = None
        self.note_asap = False  # her reply asked for a note on the stretch so far
        # a standout moment a note saw, for the follower to consider
        self.seen_moment = None
        shutil.rmtree(
            frames_dir(c), ignore_errors=True
        )  # glimpses left by one stopped mid-note
        self.item = None  # the title being followed: (kind, server address, key)
        self.view = c  # the companion as seen from the server that title is on
        self.track = Track([])
        self.track_note = ""
        self.head = Playhead()
        self.heard_ms = 0  # every line that ended at or before this has been considered
        self.now = None  # the latest report, with the carried-forward position
        self.said = []  # what she said during this title
        self.last_said_at = None
        self.loudest = (0, None)  # the best line since she last spoke: for a lull
        self.last_read = 0.0
        self.scene_written = 0.0
        self.plan = None  # how this title's dialogue is followed (dialogue())
        self.reader = None  # a Reader thread, while the film itself is read
        self.transcriber = None
        self.paused_since = None

    def pace(self):
        mode = mode_of(self.c)
        return mode, PACE.get(mode)

    def _together_ok(self, now_playing):
        if getattr(self.c, "watchalong_scope", "anything") != "together":
            return True
        import companion_viewing as viewing

        try:
            return any(
                s["state"] == "active"
                and viewing.matches(s.get("title") or "", now_playing)
                for s in viewing.active(self.c, dt.datetime.now(dt.timezone.utc))
            )
        except (OSError, ValueError, KeyError):
            return False

    def tick(self):
        at = self.clock()
        due = (
            READ_IDLE_S
            if self.now is None
            else (READ_PLAYING_S if self.head.state == "playing" else READ_PAUSED_S)
        )
        if at - self.last_read >= due or self.now is None:
            self.last_read = at
            try:
                rows = self.read(self.c)
            except ValueError:
                rows = []
            current = rows[0] if rows else None
            if not current:
                if self.now is not None:
                    self._finish()
                return READ_IDLE_S
            if (current["server"], current.get("base"), current["key"]) != self.item:
                if self.now is not None:
                    # straight on to the next (autoplay, a binge): the last one ended all the same
                    self._end_title()
                self._start(current)
            first = self.head.reported_at is None
            seek = self.head.update(current["position_ms"], current["state"], at)
            self.now = current
            if seek:
                self.heard_ms = current[
                    "position_ms"
                ]  # lines skipped over are never reacted to
                self.note_from = current["position_ms"]  # nor noted
                if not first and self.reader is not None:
                    self._read_from(
                        current["position_ms"]
                    )  # read on from where the film is now
            self._mind_the_reader(at, current)
        if self.now is None:
            return READ_IDLE_S
        position = self.head.estimate(at)
        self.now = {**self.now, "position_ms": position, "state": self.head.state}
        fresh = (
            self.track.ended_between(self.heard_ms, position)
            if self.head.state == "playing"
            else []
        )
        self.heard_ms = (
            max(self.heard_ms, position)
            if self.head.state == "playing"
            else self.heard_ms
        )
        if self.head.state == "playing":
            self._maybe_note(position)
        if fresh or at - self.scene_written >= 30:
            self._write_scene(at)
        if fresh:
            self._consider(fresh, at)
        moment, self.seen_moment = self.seen_moment, None
        if moment and self.head.state == "playing":
            self._consider_seen(moment, at, position)
        seeing = self.story is not None and sight_on(self.c)
        return (
            1.0
            if self.head.state == "playing" and (self.track or seeing)
            else (READ_PLAYING_S if self.head.state == "playing" else READ_PAUSED_S)
        )

    def _start(self, current):
        self._stop_reader()
        self.item = (current["server"], current.get("base"), current["key"])
        import companion_viewing as viewing

        self.view = viewing.server_for(self.c, current)
        self.head = Playhead()
        self.said, self.last_said_at, self.loudest = [], None, (0, None)
        self.paused_since = None
        try:
            plan = self.fetch(self.view, current)
        except ValueError as exc:
            plan = {"raw": None, "why": str(exc), "read": None}
        if isinstance(plan, tuple):  # (raw, why), as a simple fetch says it
            plan = {"raw": plan[0], "why": "" if plan[0] else plan[1], "read": None}
        self.plan = plan
        self.story = Story(self.c, current)
        self.story.previously = previously(self.c, current)
        self.story.cast, self.story.about = cast_of(self.view, current)
        self.story.before = _before_line(self.c, current)
        self.note_from = current["position_ms"]
        self.track = Track(
            parse_subtitles(plan["raw"]) if plan.get("raw") else [], "subtitles"
        )
        self.track_note = ""
        how = "subtitles" if self.track.cues else ""
        if not self.track.cues:
            ok, why = can_read(self.view, plan)
            if ok:
                self.track.live = True
                how = (
                    "reading the film"
                    if plan["read"].get("index") is not None
                    else "listening"
                )
                self._read_from(current["position_ms"])
            else:
                self.track_note = why or "no subtitles"
        _log(
            self.c,
            {
                "event": "start",
                "title": _title(current),
                "server": current["server"],
                "dialogue": how,
                "why_not": self.track_note,
            },
        )

    def _read_from(self, position_ms):
        """(Re)start reading the film from where it is now."""
        self._stop_reader(keep_transcriber=True)
        read = (self.plan or {}).get("read")
        if not read:
            return
        try:
            if read.get("index") is None and self.transcriber is None:
                self.transcriber = Transcriber(listen_python(self.c))
        except (OSError, ValueError) as exc:
            self.track_note = f"the speech model could not start ({exc})"
            self.track.live = False
            return
        self.reader = Reader(
            self.view, self.plan, self.track, position_ms, self.transcriber
        )
        self.reader.start()

    def _stop_reader(self, keep_transcriber=False):
        if self.reader is not None:
            self.reader.stop()
            self.reader = None
        if not keep_transcriber and self.transcriber is not None:
            self.transcriber.close()
            self.transcriber = None

    def _mind_the_reader(self, at, current):
        """A long pause stops the reading; playing again starts it where the film is."""
        if not self.track.live:
            return
        if current["state"] != "playing":
            self.paused_since = self.paused_since or at
            if self.reader is not None and at - self.paused_since >= PAUSE_STOP_S:
                self._stop_reader(keep_transcriber=True)
            return
        self.paused_since = None
        if self.reader is None or not self.reader.is_alive():
            self._read_from(current["position_ms"])

    def _end_title(self):
        """The title being followed is over: logged, and remembered when something was watched."""
        self._stop_reader()
        if self.now is not None:
            _log(
                self.c,
                {
                    "event": "stop",
                    "title": _title(self.now),
                    "position_ms": self.now["position_ms"],
                    "said": len(self.said),
                },
            )
            self._note_the_tail()
            self._remember(self.now)
        self.story, self.note_from = None, None

    def _note_the_tail(self):
        """The stretch it stopped in (up to two minutes, often the scene it ended on: "wow, that ending"), noted
        before the story is put away. Never a word of her own: it is over."""
        if self.story is None or self.note_from is None or not story_on(self.c):
            return
        if self.note_job is not None and self.note_job.is_alive():
            self.note_job.join(timeout=90)
        position = int(self.now.get("position_ms") or 0)
        if position - self.note_from < TAIL_MIN_MS:
            return
        span = (self.note_from, position)
        self.note_from = position
        if self.story.covered(*span) or not self._together_ok(self.now):
            return
        count = round(BEAT_FRAMES * (span[1] - span[0]) / BEAT_MS)
        self._note(
            self.view,
            span,
            self.track.ended_between(span[0], span[1]),
            dict(self.now),
            self.story,
            (self.plan or {}).get("video"),
            max(3, min(BEAT_FRAMES, count)),
            asked=True,
        )

    def _finish(self):
        self._end_title()
        self.now, self.item, self.track = None, None, Track([])
        self.head = Playhead()
        self._write_scene(self.clock(), gone=True)

    def _maybe_note(self, position):
        """Two minutes watched since the last note: a note on that stretch (beside the follower)."""
        if self.story is None or not story_on(self.c):
            return
        if self._asked_for_a_note():
            self.note_asap = True
        if self.note_from is None or position < self.note_from:
            self.note_from = position
            return
        watched = position - self.note_from
        if watched < BEAT_MS and not (self.note_asap and watched >= NOTE_NOW_MIN_MS):
            return
        if self.note_job is not None and self.note_job.is_alive():
            return  # the last note is still being written: this stretch grows until it is done
        asked, self.note_asap = self.note_asap and watched < BEAT_MS, False
        span = (self.note_from, position)
        self.note_from = position
        if self.story.covered(*span) or not self._together_ok(self.now):
            return  # watched again after a skip back (it has its note), or not something they watch together
        lines = self.track.ended_between(span[0], span[1])
        video = (self.plan or {}).get("video")
        # a shorter stretch (asked for mid-film) gets fewer glimpses, and its note comes sooner
        count = round(BEAT_FRAMES * (span[1] - span[0]) / BEAT_MS)
        count = max(3, min(BEAT_FRAMES, count))
        args = (self.view, span, lines, dict(self.now), self.story, video, count, asked)
        if not self.threaded:
            self._note(*args)
            return
        self.note_job = threading.Thread(
            target=self._note, args=args, name="watchalong-note", daemon=True
        )
        self.note_job.start()

    def _asked_for_a_note(self):
        """Her reply asked for a note on the stretch so far (catch_up), lately enough to still matter."""
        path = note_request_path(self.c)
        try:
            asked = json.loads(path.read_text(encoding="utf-8"))
            path.unlink()
        except (OSError, ValueError):
            return False
        try:
            return time.time() - float(asked.get("at") or 0) < NOTE_ASK_FRESH_S
        except (AttributeError, TypeError, ValueError):
            return False

    def _note(
        self,
        view,
        span,
        lines,
        now_playing,
        story,
        video,
        count=BEAT_FRAMES,
        asked=False,
    ):
        """One stretch's note, and a fold of the oldest notes when it is time. A failure is a stretch without a note,
        never a stopped follower; the glimpses are deleted as soon as the note is written.
        """
        folder, frames = None, []
        try:
            if video and sight_on(self.c):
                folder = frames_dir(self.c) / uuid.uuid4().hex[:12]
                step = (span[1] - span[0]) / count
                moments = [int(span[0] + step * (i + 0.5)) for i in range(count)]
                frames = self.frames(view, video, moments, folder)
            if not frames and not lines:
                return
            note = ""
            known = story.known(span[0])
            # With pictures first; refused or unanswered, once more from the dialogue alone.
            standout = False
            for glimpses in [frames, []] if frames and lines else [frames]:
                try:
                    raw = self.see(
                        self.c,
                        note_messages(
                            self.c,
                            now_playing,
                            span,
                            lines,
                            glimpses,
                            known,
                            story.cast,
                            story.about,
                        ),
                    )
                except Exception as exc:  # noqa: BLE001 -- a stretch without a note
                    _log(
                        self.c,
                        {
                            "event": "error",
                            "title": story.title,
                            "error": f"note: {exc}"[:200],
                        },
                    )
                    raw = ""
                standout = bool(glimpses) and any(
                    m.group(1).lower() == "yes" for m in STANDOUT.finditer(raw or "")
                )
                note = clean_note(STANDOUT.sub("", raw or ""))
                if note:
                    break
            if not note:
                return
            story.add(span[0], span[1], note, len(frames), len(lines))
            if standout and not asked:
                # handed to the follower's own loop, which keeps the pace
                self.seen_moment = {
                    "key": now_playing.get("key"),
                    "to": span[1],
                    "text": note,
                }
            self._fold(story, now_playing)
        except (
            Exception
        ) as exc:  # noqa: BLE001 -- a note never takes the follower down, and is never silent
            _log(
                self.c,
                {"event": "error", "title": story.title, "error": f"note: {exc}"[:200]},
            )
        finally:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)

    def _fold(self, story, now_playing, everything=False):
        """The oldest open notes into the story so far (all of them, when it ends)."""
        batch = story.open_notes() if everything else story.to_fold()
        if not batch:
            return
        try:
            folded = clean_note(
                self.see(
                    self.c, fold_messages(self.c, now_playing, story.so_far, batch)
                ),
                STORY_CHARS,
            )
        except Exception as exc:  # noqa: BLE001 -- folded next time
            _log(
                self.c,
                {"event": "error", "title": story.title, "error": f"fold: {exc}"[:200]},
            )
            return
        if folded:
            story.fold(folded, len(batch))

    def _remember(self, now_playing):
        """It ended (or stopped for good): the whole story into her memory of watching it together, and into "just
        watched" for the next few hours. Only when something was watched: a few minutes, or a word from her.
        """
        story = self.story
        if self.note_job is not None and self.note_job.is_alive():
            self.note_job.join(timeout=90)
        if story is None or (story.added < 2 and not self.said):
            return
        self._fold(story, now_playing, everything=True)
        length = now_playing.get("length_ms")
        position = now_playing.get("position_ms") or 0
        whole = clean_note(story.whole(), 1600)
        finished = bool(length) and position >= length - CLOSING_MS
        _log(
            self.c,
            {
                "event": "watched",
                "title": story.title,
                "show": now_playing.get("show") or "",
                "server": now_playing.get("server"),
                "base": now_playing.get("base"),
                "key": now_playing.get("key"),
                "position_ms": position,
                "length_ms": length,
                "finished": finished,
                "story": whole,
                "said": len(self.said),
            },
        )
        data = {
            "title": story.title,
            "show": now_playing.get("show") or "",
            "ended_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "position_ms": position,
            "length_ms": length,
            "finished": finished,
            "story": whole,
            "said": [
                {"position_ms": r["position_ms"], "said": r["said"]}
                for r in self.said[-4:]
            ],
        }
        try:
            path = last_watched_path(self.c)
            path.parent.mkdir(parents=True, exist_ok=True)
            cp.atomic_write(path, json.dumps(data, ensure_ascii=False))
        except OSError:
            pass

    def _consider(self, fresh, at):
        mode, pace = self.pace()
        if not pace or not self._together_ok(self.now):
            return
        length = self.now.get("length_ms")
        best = max(
            ((score(cue, cue.end, length), cue) for cue in fresh),
            key=lambda row: row[0][0],
        )
        (points, _kind), cue = best
        if points > self.loudest[0]:
            self.loudest = (points, cue)
        since = (at - self.last_said_at) if self.last_said_at else None
        if not self._room_to_speak(pace, at):
            return
        # A long quiet stretch: the newest line is enough to ask about, if anything has been said worth a word.
        lull = (
            bool(pace["lull_s"])
            and (since is None or since >= pace["lull_s"])
            and cue.end > OPENING_MS
        )
        if points < pace["threshold"]:
            if not (lull and self.loudest[0] >= 1):
                return
            cue = fresh[-1]
        self.loudest = (0, None)
        self._say(at, cue=cue)

    def _room_to_speak(self, pace, at):
        """The pace allows a word now: the gap since the last, and the ceiling per hour."""
        since = (at - self.last_said_at) if self.last_said_at else None
        if since is not None and since < pace["gap_s"]:
            return False
        return (
            len([row for row in self.said if at - row["clock"] < 3600])
            < pace["per_hour"]
        )

    def _consider_seen(self, moment, at, position):
        """A note said its stretch had a standout moment on screen (a fight, a stunt, a kiss): asked about at the same
        pace as a line that lands, while it is still recent. Not in the opening or the credits.
        """
        mode, pace = self.pace()
        if not pace or not self._together_ok(self.now):
            return
        if moment.get("key") != (self.now or {}).get("key"):
            return
        length = self.now.get("length_ms")
        if moment["to"] < OPENING_MS or (length and moment["to"] > length - CLOSING_MS):
            return
        if position - moment["to"] > SEEN_RECENT_MS or not self._room_to_speak(
            pace, at
        ):
            return
        self.loudest = (0, None)
        self._say(at, seen=moment)

    def _say(self, at, cue=None, seen=None):
        """Ask her, in a small call, whether she would say something right now (about the line `cue`, or what she
        just saw, `seen`), and deliver it where it reaches the human."""
        until = cue.end if cue is not None else seen["to"]
        about = cue.text if cue is not None else "(on screen) " + seen["text"]
        chosen = targets(self.c, self.now)
        lines = self.track.window(until)
        story = self.story.known(until) if self.story else ""
        try:
            content, model = self.speak(
                self.c,
                prompt(
                    self.c,
                    self.now,
                    lines,
                    cue,
                    self.said,
                    reach_text(self.c, chosen),
                    story=story,
                    seen=seen["text"] if seen else "",
                ),
            )
        except (
            Exception
        ) as exc:  # noqa: BLE001 -- a failed call is a missed moment, never a stopped follower
            _log(
                self.c,
                {"event": "error", "title": _title(self.now), "error": str(exc)[:200]},
            )
            self.last_said_at = at  # do not hammer a failing provider at every line
            return
        reply = parse_reply(content)
        self.last_said_at = at
        if not reply:
            _log(
                self.c,
                {
                    "event": "silent",
                    "title": _title(self.now),
                    "position_ms": until,
                    "line": about[:200],
                },
            )
            return
        reached = self.send(self.view, self.now, reply) if chosen else []
        row = {
            "event": "said",
            "title": _title(self.now),
            "server": self.now["server"],
            "key": self.now["key"],
            "position_ms": until,
            "line": about[:200],
            "said": reply["say"],
            "buzz": reply["buzz"],
            "reached": reached,
            "model": model,
        }
        _log(self.c, row)
        self.said.append({**row, "clock": at})
        self._write_scene(at)

    def _write_scene(self, at, gone=False):
        self.scene_written = at
        path, md = scene_path(self.c), scene_md_path(self.c)
        if gone or self.now is None:
            for p in (path, md):
                try:
                    p.unlink()
                except OSError:
                    pass
            return
        lines = (
            self.track.window(self.now["position_ms"], WINDOW_MS) if self.track else []
        )
        data = {
            "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(
                timespec="seconds"
            ),
            "title": _title(self.now),
            "server": self.now["server"],
            "key": self.now.get("key"),
            "note_from": self.note_from,
            "state": self.now["state"],
            "position_ms": self.now["position_ms"],
            "length_ms": self.now.get("length_ms"),
            "dialogue": (
                self.track.source
                if self.track.cues
                else ("listening" if self.track.live else "")
            ),
            "why_no_dialogue": self.track_note,
            "lines": [[cue.end, cue.text] for cue in lines[-12:]],
            "story": (
                self.story.for_scene(self.now["position_ms"]) if self.story else None
            ),
            "cast": (self.story.cast[:10] if self.story else []),
            "before": (self.story.before if self.story else ""),
            "said": [
                {
                    "position_ms": r["position_ms"],
                    "said": r["said"],
                    "reached": r["reached"],
                }
                for r in self.said[-4:]
            ],
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            cp.atomic_write(path, json.dumps(data, ensure_ascii=False))
            cp.atomic_write(md, render_scene(self.c, data))
        except OSError:
            pass


def _log(c, row):
    row = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **row}
    try:
        path = log_path(c)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def render_scene(c, data, limit=3600):
    """The scene, for her context: what is on, where, the story so far, what was just said, what she said. Too long,
    the oldest notes go first, then the oldest lines."""
    story = data.get("story") or {}
    notes = list(story.get("notes") or [])
    lines = list(data.get("lines") or [])
    while True:
        text = _render_scene(c, {**data, "lines": lines}, story, notes)
        if len(text) <= limit:
            return text
        if len(notes) > 2:
            notes = notes[1:]
        elif len(lines) > 4:
            lines = lines[1:]
        else:
            return text[:limit]


def _render_scene(c, data, story, notes):
    state = {"paused": "paused at", "buffering": "at"}.get(data.get("state"), "at")
    head = f"{data.get('title')}, {state} {_mmss(data.get('position_ms') or 0)}"
    if data.get("length_ms"):
        head += f" of {_mmss(data['length_ms'])}"
    out = [head + f" (on {c.human}'s {data.get('server', 'media')} server)."]
    if data.get("cast"):
        out.append("Characters: " + ", ".join(data["cast"]) + ".")
    if data.get("before"):
        out.append(data["before"])
    out.append(_screen_line(c))
    if story.get("previously"):
        out.append(
            "The episode before, which you watched together: " + story["previously"]
        )
    if story.get("so_far") or notes:
        out.append(
            "The story so far (your notes from watching it: glimpses of the screen and what was said; they can "
            "miss things):"
        )
        if story.get("so_far"):
            out.append(story["so_far"])
        out.extend(f"[{_mmss(a)}-{_mmss(b)}] {text}" for a, b, text in notes)
    if data.get("lines"):
        out.append("Just said, up to now (nothing after the playhead is known):")
        out.extend(f"[{_mmss(ms)}] {text}" for ms, text in data["lines"])
    elif data.get("why_no_dialogue"):
        out.append(
            f"You cannot hear the dialogue of this one ({data['why_no_dialogue']}); go by what {c.human} says."
        )
    if data.get("said"):
        out.append(
            "What you said during it: "
            + "; ".join(
                f'"{r["said"]}" at {_mmss(r["position_ms"])}' for r in data["said"]
            )
            + "."
        )
    return "\n".join(out)


def _screen_line(c):
    """Whether her words also show on his screen, and the command to change it when he asks."""
    from companion_platform import terminal_python_command

    command = terminal_python_command(
        pathlib.Path(__file__).resolve(), "--home", c.home, "screen"
    )
    until = screen_until(c)
    if until:
        try:
            from zoneinfo import ZoneInfo

            end = dt.datetime.fromtimestamp(until, ZoneInfo(c.timezone)).strftime(
                "%H:%M"
            )
        except Exception:  # noqa: BLE001
            end = dt.datetime.fromtimestamp(until).strftime("%H:%M")
        return (
            f"What you say on your own also shows on {c.human}'s screen until {end} ({c.h_subj()} turned it on). "
            f"If {c.h_subj()} asks you to stop (someone is watching with {c.h_obj()}): {command} off"
        )
    return (
        f"What you say on your own reaches {c.h_poss()} watch. If {c.h_subj()} asks to see it on the screen too "
        f"(watching alone; never with family there): {command} on"
    )


def just_watched(c, now=None):
    """What they watched together, for a few hours after it ended: the story and what she said. "" otherwise."""
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        data = json.loads(last_watched_path(c).read_text(encoding="utf-8"))
        ended = dt.datetime.fromisoformat(data["ended_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    age = (now - ended).total_seconds()
    if age < -60 or age > JUST_WATCHED_S:
        return ""
    try:
        from zoneinfo import ZoneInfo

        local = ended.astimezone(ZoneInfo(c.timezone)).strftime("%H:%M")
    except Exception:  # noqa: BLE001 -- an unknown zone: the time as it was stored
        local = ended.strftime("%H:%M")
    minutes = int(age // 60)
    ago = (
        "just now"
        if minutes < 1
        else (
            "a minute ago"
            if minutes == 1
            else (
                f"{minutes} minutes ago"
                if minutes < 90
                else f"about {round(age / 3600)} hours ago"
            )
        )
    )
    if data.get("finished"):
        head = f"{data.get('title')}: you watched it to the end with {c.human} at {local} ({ago})."
    else:
        head = (
            f"{data.get('title')}: {c.human} stopped it at {_mmss(data.get('position_ms') or 0)}"
            + (f" of {_mmss(data['length_ms'])}" if data.get("length_ms") else "")
            + f" at {local} ({ago}); nothing after that is known."
        )
    out = [head]
    if data.get("story"):
        out.append(
            "The story (your notes from watching it together: glimpses of the screen and what was said; they can "
            "miss things): " + data["story"]
        )
    if data.get("said"):
        out.append(
            "What you said during it: "
            + "; ".join(
                f'"{r["said"]}" at {_mmss(r["position_ms"])}' for r in data["said"]
            )
            + "."
        )
    return "\n".join(out)[:2400]


def _fresh_scene(c, now):
    """(scene data, the playhead now) when the scene is now; (None, 0) otherwise. While it plays, the playhead runs
    on from when the scene was written."""
    try:
        data = json.loads(scene_path(c).read_text(encoding="utf-8"))
        checked = dt.datetime.fromisoformat(data["checked_at"])
        age = (now - checked).total_seconds()
    except (OSError, ValueError, KeyError, TypeError):
        return None, 0
    fresh = SCENE_PAUSED_FRESH_S if data.get("state") == "paused" else SCENE_FRESH_S
    if age < -60 or age > fresh:
        return None, 0
    position = int(data.get("position_ms") or 0)
    if data.get("state") == "playing":
        position += int(max(0.0, age) * 1000)
    return data, position


def scene_now(c, now=None):
    """The scene, when it is now (fresh), for the context builder; "" otherwise. The notes are read as saved, so one
    written since the scene was cannot be missed."""
    now = now or dt.datetime.now(dt.timezone.utc)
    data, position = _fresh_scene(c, now)
    if data is None:
        return ""
    if data.get("key") and data.get("server"):
        saved = read_story(c, data["server"], data["key"])
        if saved:
            previously = (data.get("story") or {}).get("previously", "")
            story = _scene_story(
                saved["notes"], saved["so_far"], saved["folded"], position, previously
            )
            data = {**data, "story": story}
    return render_scene(c, data)


def catch_up(c, now=None, wait_s=NOTE_WAIT_S, sleep=time.sleep):
    """He is talking while it plays, and what happened since the newest note is likely what he means: ask the
    follower for a note on the stretch so far and wait for it, a few seconds at most. True when one arrived.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    if not sight_on(c) or not story_on(c):
        return False
    data, position = _fresh_scene(c, now)
    if data is None or data.get("state") != "playing" or not data.get("key"):
        return False
    server, key = data.get("server") or "", data["key"]
    noted = [n["to"] for n in read_story(c, server, key).get("notes") or []]
    if position - max(noted + [int(data.get("note_from") or 0)]) < NOTE_STALE_MS:
        return False
    try:
        path = note_request_path(c)
        path.parent.mkdir(parents=True, exist_ok=True)
        cp.atomic_write(path, json.dumps({"at": time.time(), "position_ms": position}))
    except OSError:
        return False
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        sleep(0.4)
        noted = [n["to"] for n in read_story(c, server, key).get("notes") or []]
        if noted and max(noted) >= position - 5000:
            return True
    return False


def recent(c, limit=6, hours=36, now=None):
    """What she said while watching lately, newest last: for memory of it later."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = []
    try:
        with log_path(c).open(encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("event") != "said":
                    continue
                try:
                    at = dt.datetime.fromisoformat(row["at"])
                except (KeyError, ValueError):
                    continue
                if (now - at).total_seconds() <= hours * 3600:
                    rows.append(row)
    except OSError:
        return []
    return rows[-limit:]


# ---- running it --------------------------------------------------------------------------------------------------
class Runner(threading.Thread):
    """A follower per companion, in the app's process. Re-reads the companion's settings every few minutes."""

    def __init__(self, home, stop=None):
        super().__init__(name=f"watchalong:{home}", daemon=True)
        self.home = pathlib.Path(home)
        self.stop_event = stop or threading.Event()
        self.follower = None
        self.loaded_at = 0.0

    def run(self):
        while not self.stop_event.is_set():
            wait = READ_IDLE_S
            try:
                if self.follower is None or time.time() - self.loaded_at > 300:
                    c = cc.load(self.home)
                    self.loaded_at = time.time()
                    if enabled(c):
                        if self.follower is None:
                            self.follower = Follower(c)
                        else:
                            import companion_viewing as viewing

                            self.follower.c = c
                            self.follower.view = viewing.server_for(
                                c, self.follower.now or {}
                            )
                    else:
                        self.follower = None
                if self.follower is not None:
                    wait = self.follower.tick()
            except (
                Exception
            ):  # noqa: BLE001 -- the follower must survive anything a server or a file does
                wait = READ_IDLE_S
            self.stop_event.wait(max(0.5, min(wait, READ_IDLE_S)))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--home", type=pathlib.Path)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser(
        "status",
        help="what is playing, whether its dialogue can be followed, and the scene",
    )
    sub.add_parser("run", help="follow in the foreground (the app runs this itself)")
    screen = sub.add_parser(
        "screen",
        help="her words on the screen he is watching too, for a while (on), or not (off)",
    )
    screen.add_argument("state", choices=["on", "off", "status"])
    screen.add_argument("--hours", type=float, default=SCREEN_HOURS)
    test = sub.add_parser(
        "lines", help="parse a subtitle file and show the lines that would land"
    )
    test.add_argument("file", type=pathlib.Path)
    args = parser.parse_args()
    if args.cmd == "screen":
        c = cc.load(args.home) if args.home else cc.load()
        if args.state != "status":
            set_screen(c, args.state == "on", args.hours)
        until = screen_until(c)
        print(json.dumps({"screen": bool(until), "until": int(until) or None}))
        return
    if args.cmd == "lines":
        cues = parse_subtitles(args.file.read_text(encoding="utf-8", errors="replace"))
        for cue in cues:
            points, kind = score(cue, cue.end, None)
            if points >= 2:
                print(f"{_mmss(cue.end)}  {points}  {kind:24}  {cue.text[:90]}")
        return
    c = cc.load(args.home)
    if args.cmd == "status":
        print(
            json.dumps(
                {
                    "enabled": enabled(c),
                    "mode": mode_of(c),
                    "reach": getattr(c, "watchalong_reach", None),
                    "story": story_on(c),
                    "sight": sight_on(c),
                }
            )
        )
        try:
            rows = playing(c)
        except ValueError as exc:
            print("server:", exc)
            return
        import companion_viewing as viewing

        for row in rows:
            # the title's own server, as the follower reads it (a Jellyfin film asked of Plex answered 404)
            raw, why = subtitles(viewing.server_for(c, row), row)
            print(
                f"{_title(row)} at {_mmss(row['position_ms'])} ({row['state']}): "
                + (
                    f"{len(parse_subtitles(raw))} lines to follow"
                    if raw
                    else f"no dialogue ({why})"
                )
            )
            story = Story(c, row)
            print(
                f"  story: {len(story.notes)} notes"
                + (
                    f", {story.folded} folded into the story so far"
                    if story.folded
                    else ""
                )
            )
        print(scene_now(c) or just_watched(c) or "(no scene now)")
        return
    if not enabled(c):
        sys.exit(
            "Watching together is off, or no media server is set up with the viewing sense on."
        )
    follower = Follower(c)
    while True:
        time.sleep(follower.tick())


if __name__ == "__main__":
    main()
