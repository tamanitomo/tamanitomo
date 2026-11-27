#!/usr/bin/env python3
"""The sound around them, from a wearable's microphone level (the "surroundings" sense).

A client may write `<soul>/ambient/around.json`, numbers and states only (no audio, no words, nothing recorded):

    {"checked_at": "2026-11-27T15:10:00-05:00",  # the device's last reading (fresh for 20 minutes)
     "state": "lively",                          # quiet | some sound | lively | noisy, over the last half hour
     "since": "2026-11-27T14:20:00-05:00",       # when that state began
     "lively_pct": 34,                           # optional: share of the time sound rose well over the room's floor
     "floor_db": -58,                            # optional: how loud the room's floor is (dBFS)
     "source": "wearable"}                       # optional, a short word

With the sense on and a fresh reading, she knows, in her context, whether it has been quiet around them, lively
(voices, music, a film), a loud steady place (a car, a crowd, a machine) or something in between, and since when.
She can wonder about it or ask; she never assumes what it is, and it is never a reason to message. No model call
is ever made here.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

FRESH = dt.timedelta(minutes=20)
SENSE = "surroundings"
STATES = ("quiet", "some sound", "lively", "noisy")


def path(c) -> Path:
    return c.soul_dir / "ambient" / "around.json"


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:  # noqa: BLE001 -- an unknown zone reads as UTC, as elsewhere
        return ZoneInfo("UTC")


def _when(c, value):
    try:
        when = dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=_tz(c))


def read(c, now) -> dict:
    """What the device heard, or {} when the sense is off, the file is missing, malformed or stale."""
    if SENSE not in (c.sensors or []):
        return {}
    try:
        data = json.loads(path(c).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("state") not in STATES:
        return {}
    checked = _when(c, data.get("checked_at"))
    if (
        checked is None
        or now - checked > FRESH
        or checked - now > dt.timedelta(minutes=5)
    ):
        return {}
    since = _when(c, data.get("since"))
    if since is not None and (since > now + dt.timedelta(minutes=5) or since > checked):
        since = None
    return {
        "state": data["state"],
        "since": since,
        "source": str(data.get("source") or "")[:20],
    }


def render(c, now):
    """(line, data) for her context: the sound around them over the last half hour, and since when."""
    heard = read(c, now)
    if not heard:
        return "", {}
    who, poss, obj = c.human, c.h_poss(), c.h_obj()
    by = (
        f"by {poss} {heard['source']}'s microphone level"
        if heard["source"]
        else "by a wearable's microphone level"
    )
    since = heard["since"]
    when = (
        f" since {since.astimezone(_tz(c)).strftime('%H:%M')}" if since else " lately"
    )
    words = {
        "quiet": f"It has been quiet around {who}{when}",
        "some sound": f"There has been some sound around {who}, on and off,{when}",
        "lively": f"It has been lively around {who}{when}: voices, music or a film, people perhaps",
        "noisy": f"{who} has been somewhere loud and steady{when}: a car, a crowd or a machine",
    }[heard["state"]]
    line = (
        f"{words} ({by}; numbers only, nothing was recorded). Yours to wonder about or ask {obj}; "
        "never assume what it is."
    )
    return line, {
        "state": heard["state"],
        "since": since.isoformat() if since else None,
    }


def main():
    import argparse

    import companion_config as cc

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--home", default=None)
    ap.add_argument("cmd", choices=["status"])
    args = ap.parse_args()
    c = cc.load(Path(args.home).expanduser()) if args.home else cc.load()
    now = dt.datetime.now(_tz(c))
    line, _data = render(c, now)
    if line:
        print(line)
    elif SENSE not in (c.sensors or []):
        print('The "surroundings" sense is off.')
    else:
        print(f"No fresh reading in {path(c)}.")


if __name__ == "__main__":
    main()
