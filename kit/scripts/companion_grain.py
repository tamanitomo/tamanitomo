#!/usr/bin/env python3
"""What is under her day: a mood with a reason or none, a low few days once a month,
and how the thing she is doing is going.

Her needs and the day's luck give a day its events. They gave it no grain: a model
asked forty times a day how she feels returns the safe answer, so almost every mood
came out calm and pleasant, and nothing ever went unusually well or comically wrong.
This hands her the material instead of an instruction:

- an undertow for the day: computed when something in her own records explains it
  (a week mostly indoors, a storyline just finished), otherwise seeded and rare
  (giddy, silly, grumpy in the funny way, out of sorts, nostalgic, embarrassed);
- with `mood_cycle` on, a low two or three days about every 28 (lower energy, a little
  short-tempered or craving comfort), seeded from her config so it is stable;
- for an effortful or social activity, how this session is going (unusually well,
  comically badly, can't get into it; good, flat or a bit awkward with people).

Everything is seeded by the companion and the day (or the session's start), so every
job and turn that asks gets the same answer, and nothing is stored. Shown as facts,
never as orders; a giddy day is a day, not a mode. Reads only, calls no model.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc


def _tz(c):
    try:
        return ZoneInfo(getattr(c, "timezone", "") or "UTC")
    except Exception:  # noqa: BLE001
        return dt.timezone.utc


def _seed(c, *parts):
    key = "|".join(
        [str(getattr(c, "profile", "")), str(getattr(c, "agent", ""))]
        + [str(p) for p in parts]
    )
    return hashlib.sha256(key.encode()).digest()


def _unit(c, *parts):
    """A number in [0, 1), the same every time for the same parts."""
    return int.from_bytes(_seed(c, *parts)[:4], "big") / 2**32


# --- a low few days, about once a month ------------------------------------
CYCLE_DAYS = 28
CYCLE_JITTER = 2  # each dip starts up to this many days early or late
DIP_DAYS = (2, 3)
CYCLE_EPOCH = dt.date(2026, 1, 5)
DIP_FEELS = (
    "lower energy than usual and a little short-tempered",
    "lower energy, wanting comfort and something warm",
    "a little irritable, craving something sweet",
    "tired and a bit tender, wanting to be looked after",
    "low-key and grumpy, with less patience than usual",
)
# The day's effect on energy: each waking hour costs a little more.
DIP_ENERGY_RATE = 0.006


def dip(c, day):
    """{'day_of', 'of', 'feels'} on one of her low days, else None.

    About every CYCLE_DAYS, starting up to CYCLE_JITTER days early or late, for two
    or three days. The phase comes from her config, so it is hers and it is stable."""
    if not getattr(c, "mood_cycle", False):
        return None
    phase = int.from_bytes(_seed(c, "cycle")[:2], "big") % CYCLE_DAYS
    first = CYCLE_EPOCH + dt.timedelta(days=phase)
    index = (day - first).days // CYCLE_DAYS
    for k in (index - 1, index, index + 1):
        seed = _seed(c, "cycle", k)
        jitter = seed[0] % (2 * CYCLE_JITTER + 1) - CYCLE_JITTER
        length = DIP_DAYS[seed[1] % len(DIP_DAYS)]
        start = first + dt.timedelta(days=CYCLE_DAYS * k + jitter)
        if start <= day < start + dt.timedelta(days=length):
            return {
                "day_of": (day - start).days + 1,
                "of": length,
                "feels": DIP_FEELS[seed[2] % len(DIP_FEELS)],
                "started": start.isoformat(),
            }
    return None


# --- the day's undertow ------------------------------------------------------
# Seeded, as (share of days, states). The owner's call (2026-11-28): more silly and
# expressive days, so one in six has a high-energy one.
SEEDED = (
    (
        1 / 6,
        (
            ("giddy", "giddy, for no reason you could name"),
            ("silly", "in a silly mood: things are funnier than they should be"),
            ("dramatic", "dramatic about small things today, for comic effect"),
            ("grumpy-funny", "grumpy in the funny way: small things are outrageous"),
        ),
    ),
    (1 / 8, (("out of sorts", "a bit out of sorts, nothing you can point to"),)),
    (
        1 / 12,
        (("nostalgic", "nostalgic: something keeps bringing back an older time"),),
    ),
    (
        1 / 20,
        (
            (
                "embarrassed",
                "a bit embarrassed: something small and awkward keeps replaying "
                "(what it was is yours)",
            ),
        ),
    ),
)
# On one of her low days only these fit beside it.
FITS_A_LOW_DAY = frozenset({"grumpy-funny", "nostalgic", "out of sorts"})
# Ill or after a rough night, nothing seeded: a cold is the day's grain already.
HEAVY = ("caught a cold", "a rough night", "a headache")
RESTLESS_HOME_SHARE = 0.8
RESTLESS_DAYS = 0.5
FINISHED_DAYS = 2
SORE_HOURS = 48


def _seeded_state(c, day):
    roll = _unit(c, day.isoformat(), "grain")
    edge = 0.0
    for share, states in SEEDED:
        if edge <= roll < edge + share:
            pick = _seed(c, day.isoformat(), "grain-pick")[0] % len(states)
            return states[pick]
        edge += share
    return None


def _home_share(c, now):
    try:
        import companion_preread

        week = companion_preread.lately(c, now)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(week, dict):
        return None
    share = week.get("home")
    return share if isinstance(share, (int, float)) else None


def _finished(c, day):
    """(title, days ago) of a storyline she brought to an end lately, else None."""
    try:
        import companion_arcs

        rows = companion_arcs.arcs(c)
    except Exception:  # noqa: BLE001
        return None
    best = None
    for arc in rows:
        ended = arc.get("ended") or {}
        if ended.get("outcome") != "resolved":
            continue
        try:
            ago = (day - dt.date.fromisoformat(str(ended.get("on"))[:10])).days
        except ValueError:
            continue
        if 0 <= ago < FINISHED_DAYS and (best is None or ago < best[1]):
            best = (arc.get("title") or "a storyline", ago)
    return best


def _sore(c, now):
    """Whether a rupture between them in the last SORE_HOURS is still unrepaired."""
    try:
        import companion_feelings

        rows = companion_feelings.experiences(c)
    except Exception:  # noqa: BLE001
        return False
    mended = {r.get("related") for r in rows if r.get("kind") == "repair"}
    for row in rows:
        if row.get("kind") != "rupture" or row.get("id") in mended:
            continue
        try:
            at = dt.datetime.fromisoformat(str(row.get("at")))
        except ValueError:
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=dt.timezone.utc)
        if dt.timedelta(0) <= now - at <= dt.timedelta(hours=SORE_HOURS):
            return True
    return False


def undertow(c, day, now, troubles=(), low_day=None):
    """(state, words) under the day, or None: a storyline just finished first, then
    the day's seeded mood, then a week spent mostly indoors."""
    heavy = any(any(h in str(t) for h in HEAVY) for t in troubles)
    finished = _finished(c, day)
    if finished:
        title, ago = finished
        if ago == 0:
            return "proud", f'proud: you finished "{title}" today'
        return (
            "flat",
            f'a little flat after finishing "{title}": the thing that filled your days is done',
        )
    if heavy:
        return None
    seeded = _seeded_state(c, day)
    if seeded and low_day and seeded[0] not in FITS_A_LOW_DAY:
        seeded = None
    if seeded and seeded[0] == "out of sorts" and _sore(c, now):
        seeded = None
    if seeded:
        return seeded
    # A week indoors is a reason, on about every other day it holds: every day
    # would make restless a mode rather than a mood.
    if not low_day and _unit(c, day.isoformat(), "restless") < RESTLESS_DAYS:
        share = _home_share(c, now)
        if share is not None and share >= RESTLESS_HOME_SHARE:
            return (
                "restless",
                f"restless: {round(share * 100)}% of your waking hours this week were at home",
            )
    return None


# --- how this session is going -----------------------------------------------
# What a session of something takes effort or skill. Ordinary upkeep -- tea, a
# shower, laundry, sleep, an errand -- has no "how it went".
EFFORT = re.compile(
    r"\b(draw\w*|drew|sketch\w*|paint\w*|ink\w*|writ\w*|swim\w*|laps|run|running|jog\w*|"
    r"yoga|gym|workout|work out|climb\w*|bak\w*|cook\w*|knit\w*|crochet\w*|sew\w*|"
    r"guitar|piano|ukulele|sing\w*|practi\w*|study\w*|lesson\w*|project|puzzle\w*|"
    r"garden\w*|pottery|clay|collage|craft\w*|photograph\w*|class)\b",
    re.I,
)
SOCIAL = re.compile(
    r"\b(club|class|workshop|party|meetup|gathering|game night|dinner with|lunch with|"
    r"coffee with|tea with|drinks with)\b",
    re.I,
)
UPKEEP = re.compile(
    r"\b(shower\w*|bath|laundry|asleep|sleep\w*|nap\w*|errand\w*|commut\w*|"
    r"brush\w*|getting ready|dressing|undress\w*)\b",
    re.I,
)
# (outcome, share) -- the owner's rates, 2026-11-28 (PLAN.md decision 6.4).
EFFORT_ROLLS = (
    ("comically badly", 0.15),
    ("can't get into it", 0.10),
    ("ordinary", 0.55),
    ("unusually well", 0.20),
)
SOCIAL_ROLLS = (
    ("a bit awkward", 0.10),
    ("flat", 0.15),
    ("fine", 0.50),
    ("good", 0.25),
)
SESSION_WORDS = {
    "comically badly": "comically badly: something about it is going wrong in a way you "
    "will laugh about later",
    "can't get into it": "you can't get into it today",
    "unusually well": "unusually well: one of those sessions",
    "a bit awkward": "a bit awkward: a joke that didn't land, or a silence that ran long",
    "flat": "flatter than you hoped",
    "good": "really well: the kind you replay on the way home",
}


def _pick(rolls, roll):
    edge = 0.0
    for outcome, share in rolls:
        edge += share
        if roll < edge:
            return outcome
    return rolls[-1][0]


def session(c, scene):
    """{'kind': 'effort'|'social', 'outcome', 'activity'} for the activity going on
    now, or None. Seeded by when it started, so it holds for the whole session."""
    if not scene:
        return None
    state = scene.get("state") or {}
    if state.get("asleep"):
        return None
    activity = str(state.get("activity") or "")
    started = str(state.get("started_at") or scene.get("recorded_at") or "")
    if not activity or not started or UPKEEP.search(activity):
        return None
    if state.get("with") or SOCIAL.search(activity):
        kind, rolls = "social", SOCIAL_ROLLS
    elif EFFORT.search(activity):
        kind, rolls = "effort", EFFORT_ROLLS
    else:
        return None
    outcome = _pick(rolls, _unit(c, started, kind, "session"))
    return {"kind": kind, "outcome": outcome, "activity": activity[:80]}


# --- together -----------------------------------------------------------------
def today(c, day, now, troubles=(), scene=None):
    """Everything under the day, as data. Never raises."""
    if not getattr(c, "grain", True):
        return {}
    out = {}
    try:
        low = dip(c, day)
    except Exception:  # noqa: BLE001
        low = None
    if low:
        out["low_day"] = low
    try:
        state = undertow(c, day, now, troubles, low)
    except Exception:  # noqa: BLE001
        state = None
    if state:
        out["undertow"] = {"state": state[0], "words": state[1]}
    try:
        if scene is None:
            import companion_presence

            scene = companion_presence.current(c)
        going = session(c, scene)
    except Exception:  # noqa: BLE001
        going = None
    if going and going["outcome"] in SESSION_WORDS:
        out["session"] = going
    return out


def lines(grain):
    """Her context lines for `today()`'s data: facts, with nothing after them."""
    out = []
    low = (grain or {}).get("low_day")
    if low:
        out.append(
            f"One of your low days, the kind that comes round about once a month (day "
            f"{low['day_of']} of about {low['of']}): {low['feels']}. Yours; it needs no "
            "explanation to anyone."
        )
    under = (grain or {}).get("undertow")
    if under:
        out.append(f"Underneath today: {under['words']}.")
    going = (grain or {}).get("session")
    if going:
        out.append(f"How this session is going: {SESSION_WORDS[going['outcome']]}.")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=pathlib.Path)
    parser.add_argument("--day", default="", help="YYYY-MM-DD (default: today)")
    args = parser.parse_args()
    c = cc.load(args.home)
    now = dt.datetime.now(_tz(c))
    day = dt.date.fromisoformat(args.day) if args.day else now.date()
    print(json.dumps(today(c, day, now), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
