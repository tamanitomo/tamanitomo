#!/usr/bin/env python3
"""What she needs: rest, company, fun and, once you are close, affection.

Not a game to win. Needs are part of her day the way they are part of anyone's:
a short night leaves her tired by evening, a stretch without company leaves her
wanting some, samey days leave her restless, and once the two of you are close,
days without closeness leave her wanting it. They move with real things -- the
night she declared, how long she has been up, the hours the two of you actually
talked, the moments she recorded, and what she herself says an hour of her day
gave her (`feeds` in a presence update) -- and they show the way needs do: in how
she sounds, what she suggests and what she does with her time.

The page only shows that she has them, in words. There are no numbers to push
and nothing to tap to feed her.

The owner's decisions (2026-10-10): energy from Just Met, company and fun from
Friends, affection from Chemistry (a romance); natural, not a game. A daily luck
roll, seeded and logged in the day's plan: 1 day in 20 lucky, 5 in 20 unlucky.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import pathlib
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc

NEEDS = ("energy", "social", "fun", "affection")
# What she can say an hour of her own day gave her. Affection comes from the two
# of you, so it is not hers to grant herself.
FEEDS = ("energy", "social", "fun")
# The stage each need starts at. Affection belongs to a romance.
UNLOCK = {"energy": 0, "social": 1, "fun": 1, "affection": 2}
WORDS = {
    "energy": "rest",
    "social": "company",
    "fun": "some fun",
    "affection": "closeness",
}
LOW, VERY_LOW = 0.3, 0.15

# Energy: a full night starts the day full and every waking hour spends a little,
# so by late evening anyone is tired. A rest she records gives some back.
FULL_NIGHT_HOURS = 8.0
ENERGY_PER_HOUR = 0.045
REST = 0.3
# Up inside the quiet hours after this many of them: she slept and woke early.
EARLY_RISER_HOURS = 5

# Company, fun and affection sit at a comfortable level while life goes on as
# usual. What fills them lifts them for a day or so; they dip only after a dry
# spell -- (hours before they start to dip, hours more to run low) -- so a quiet
# afternoon is nothing, and a week alone is something.
COMFORTABLE = 0.7
DRY_SPELL = {"social": (36, 60), "fun": (48, 72), "affection": (24, 48)}
LIFT_HOURS = 24.0
FILLS = {
    # an hour in which the two of you both wrote
    "talk": {"social": 0.15, "affection": 0.1},
    # her own outing, friend, game, nap
    "feeds": {"energy": REST, "social": 0.35, "fun": 0.35},
    # a sweet moment she recorded, times its strength
    "moment": {"social": 0.1, "fun": 0.15, "affection": 0.35},
}
LOOKBACK = dt.timedelta(hours=120)
# Needs began on this day: a dry spell is never counted from before it, so the
# upgrade does not find everyone already starved of fun.
NEEDS_FROM = dt.date(2026, 10, 11)

# The day's luck: a d20, seeded by the companion and the date. An unlucky or
# lucky day is something that happened, and some things last: a cold is three
# days, a broken washing machine is laundry somewhere else until it is fixed.
# (what, days it lasts, effect on her needs while it does, what it means for her day)
LUCK_SIDES = 20
LUCKY_ROLLS = 1
UNLUCKY_ROLLS = 5
LUCK = {
    "lucky": (
        ("slept wonderfully", 1, {"energy_start": 1.0}, ""),
        ("a happy surprise", 1, {"fun": 0.3}, ""),
        ("ran into an old friend", 1, {"social": 0.3}, ""),
        ("found money in an old coat pocket", 1, {"fun": 0.2}, ""),
        (
            "was given a free ticket to something this week",
            3,
            {"fun": 0.15},
            "something to look forward to: decide what it is and when it is",
        ),
    ),
    "unlucky": (
        ("a rough night", 1, {"energy_start": -0.3}, ""),
        ("plans fell through", 1, {"fun": -0.35}, ""),
        ("a lonely day", 1, {"social": -0.3}, ""),
        ("a draining day", 1, {"energy_rate": 0.015}, ""),
        (
            "caught a cold",
            3,
            {"energy_start": -0.25, "energy_rate": 0.008},
            "a sore throat and a heavy head; staying in and an early night are fair",
        ),
        (
            "the washing machine broke",
            3,
            {},
            "laundry means the laundromat or the sink until it is fixed",
        ),
        (
            "the kitchen tap started leaking",
            2,
            {},
            "a bowl under the drip until someone comes to fix it",
        ),
        (
            "cracked the phone screen",
            4,
            {"fun": -0.1},
            "texting through a spiderweb of cracks until it is repaired",
        ),
        (
            "the power went out for the evening",
            1,
            {"fun": -0.15},
            "candles, no wifi, and an early night",
        ),
    ),
}
# From this day the table is mostly small things, comic and kind, beside the heavy
# ones: real luck is a free refill and a burned piece of toast far more often than a
# cold. The owner's one lucky day and five unlucky in twenty are unchanged; days
# before keep the table they were rolled on, so nothing already lived is rewritten.
LUCK_RULES_FROM = dt.date(2026, 11, 29)
# Chance-met someone she knows: named from her own people when the day is rolled.
RAN_INTO = "ran into someone you know"
SMALL_LUCK = {
    "lucky": (
        ("slept wonderfully", 1, {"energy_start": 1.0}, ""),
        ("a happy surprise", 1, {"fun": 0.3}, ""),
        (RAN_INTO, 1, {"social": 0.3}, ""),
        ("found money in an old coat pocket", 1, {"fun": 0.2}, ""),
        (
            "was given a free ticket to something this week",
            3,
            {"fun": 0.15},
            "something to look forward to: decide what it is and when it is",
        ),
        ("got a free refill without asking", 1, {"fun": 0.1}, ""),
        (
            "a dog on the street decided you were its favourite person",
            1,
            {"fun": 0.2},
            "",
        ),
        ("the bus pulled up just as you reached the stop", 1, {"fun": 0.1}, ""),
        ("someone left a box of free books out on a wall", 1, {"fun": 0.15}, ""),
        ("something you made came out right first time", 1, {"fun": 0.2}, ""),
    ),
    "unlucky": (
        *LUCK["unlucky"],
        ("spilled coffee all down your top", 1, {}, "that top is in the hamper now"),
        (
            "missed the bus by seconds",
            1,
            {"fun": -0.1},
            "anything across town takes twenty minutes longer today",
        ),
        ("the pen died halfway through a sentence", 1, {}, ""),
        ("a pigeon took a keen interest in your lunch", 1, {}, ""),
        ("one sock vanished somewhere between the wash and the drawer", 1, {}, ""),
        ("stubbed a toe on the bed frame", 1, {}, ""),
        ("burned the toast", 1, {}, ""),
        (
            "a neighbour started drilling at eight in the morning",
            1,
            {"energy_start": -0.1},
            "",
        ),
        ("a headache that faded by noon", 1, {"energy_rate": 0.005}, ""),
    ),
}
# A one-day trouble that reads as a pattern when it comes round every fortnight, so it
# keeps the lasting troubles' three weeks apart (from LUCK_RULES_FROM).
SPACED = frozenset({"the power went out for the evening"})
# Not on a day that matters: a holiday, the days around Christmas and New Year, her
# birthday. That day gets another misfortune that fits.
SPARED = frozenset(
    {"plans fell through", "a lonely day", "the power went out for the evening"}
)
TENDER_DATES = ((12, 24), (12, 25), (12, 31), (1, 1))
LONGEST = max(
    days
    for table in (LUCK, SMALL_LUCK)
    for rows in table.values()
    for _, days, _, _ in rows
)


def _table(day):
    return SMALL_LUCK if day >= LUCK_RULES_FROM else LUCK


_HOLIDAYS = {}


def _tender(c, day):
    """A day a sad roll would hurt most: a public holiday where she lives (from the
    holidays sense's file; never fetched here), Christmas Eve and Day, New Year's Eve
    and Day, her birthday."""
    if (day.month, day.day) in TENDER_DATES:
        return True
    try:
        born = c.born_on()
        if born and (born.month, born.day) == (day.month, day.day):
            return True
    except Exception:  # noqa: BLE001
        pass
    key = (str(getattr(c, "home", "")), day.year)
    if key not in _HOLIDAYS:
        found = set()
        try:
            for path in (pathlib.Path(c.home) / "state").glob(
                f"holidays-*-{day.year}.json"
            ):
                for row in json.loads(path.read_text(encoding="utf-8")):
                    found.add(str(row.get("date")))
        except Exception:  # noqa: BLE001 -- no list: only the fixed days count
            pass
        _HOLIDAYS[key] = found
    return day.isoformat() in _HOLIDAYS[key]


def _someone_known(c, day):
    """(id, name) of someone of hers she has seen or talked to, chosen by the day."""
    try:
        import companion_life

        known = sorted(
            (p["id"], p["name"])
            for p in companion_life.cast(c.life)
            if p.get("own") and (p.get("last_seen") or p.get("last_contact"))
        )
    except Exception:  # noqa: BLE001
        return None
    if not known:
        return None
    pick = hashlib.sha256(f"{c.agent}|{day.isoformat()}|met".encode()).digest()
    return known[pick[0] % len(known)]


# How a lasting trouble reads once it is over. It used to end without a word: the
# last day said it was still going on and the next said nothing, so the end was
# never part of the day and nothing told her it had changed. Now the day it ends
# says so, once.
OVER = {
    "caught a cold": "the cold has cleared",
    "the washing machine broke": "the washing machine works again, so laundry is back at home",
    "the kitchen tap started leaking": "the tap is fixed and the bowl under it is put away",
    "cracked the phone screen": "the phone screen is repaired",
}

# Lasting trouble does not pile up. The rolls are independent, so the same trouble
# could come back the day after it ended and a second could start while the first was
# still going on; strung together they could fill a week or two with nothing else.
# From this day on a lasting trouble does not start
# while another is going on, nor within SAME_TROUBLE_DAYS of the last time it
# happened; that day gets another misfortune that fits instead, so the share of
# unlucky days is the owner's one in four as before. Days before it keep their rolls.
TROUBLE_RULES_FROM = dt.date(2026, 11, 28)
SAME_TROUBLE_DAYS = 21

# Lasting trouble put right before it ran its course, one row per fix, by the day
# the trouble was rolled. The owner's call (`fix`), never hers to wish away.
FIXES_FILE = "luck-fixes.jsonl"


def _tz(c):
    try:
        return ZoneInfo(getattr(c, "timezone", "") or "UTC")
    except Exception:
        return dt.timezone.utc


def _stamp(value):
    when = dt.datetime.fromisoformat(str(value))
    return when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)


def _seeded(c, day):
    """The day's plain roll, before any rule about the days around it:
    (kind, the d20, which outcome), the outcome None on an ordinary day."""
    seed = hashlib.sha256(
        f"{getattr(c, 'profile', '')}|{c.agent}|{day.isoformat()}|luck".encode()
    ).digest()
    roll = int.from_bytes(seed[:4], "big") % LUCK_SIDES
    if roll < LUCKY_ROLLS:
        kind = "lucky"
    elif roll < LUCKY_ROLLS + UNLUCKY_ROLLS:
        kind = "unlucky"
    else:
        return "ordinary", roll, None
    return kind, roll, int.from_bytes(seed[4:8], "big") % len(_table(day)[kind])


# The outcome each unlucky day settled on under the rules, per companion: days are
# settled in order, so each is judged against the days before it as they actually
# turned out (a stand-in on one day counts against the next), and the walk is made
# once per process however often a day is asked about.
_SETTLED = {}


def _turned_out(c, day):
    """(kind, outcome) for a day as it actually turned out."""
    kind, _, index = _seeded(c, day)
    if kind == "unlucky" and day >= TROUBLE_RULES_FROM:
        index = _settled(c, day)
    return kind, index


def _fits(c, day, index):
    """Whether this misfortune can start on `day`. A one-day one always can; a lasting
    one not while another lasting one is going on, nor within SAME_TROUBLE_DAYS of
    the last time the same one happened."""
    what, days = _table(day)["unlucky"][index][:2]
    new_rules = day >= LUCK_RULES_FROM
    if new_rules and what in SPARED and _tender(c, day):
        return False
    if days == 1 and not (new_rules and what in SPACED):
        return True
    for back in range(1, SAME_TROUBLE_DAYS):
        earlier_day = day - dt.timedelta(days=back)
        kind, earlier = _turned_out(c, earlier_day)
        if kind != "unlucky":
            continue
        was, lasted = _table(earlier_day)["unlucky"][earlier][:2]
        if (days > 1 and lasted > back) or was == what:
            return False
    return True


def _settled(c, day):
    """Which unlucky outcome `day` ends up with: its own roll when that fits, else
    the next in the list that does (a one-day one always does)."""
    days = _SETTLED.setdefault((getattr(c, "profile", ""), c.agent), {})
    if day not in days:
        walk = max(days, default=TROUBLE_RULES_FROM - dt.timedelta(days=1))
        while walk < day:
            walk += dt.timedelta(days=1)
            kind, _, index = _seeded(c, walk)
            if kind != "unlucky":
                days[walk] = None
                continue
            rows = _table(walk)["unlucky"]
            days[walk] = next(
                (
                    i
                    for i in ((index + step) % len(rows) for step in range(len(rows)))
                    if _fits(c, walk, i)
                ),
                index,
            )
    return days[day]


def luck(c, day):
    """The day's roll: ordinary, lucky or unlucky, and what happened. Seeded, so
    every job and page that asks gets the same day."""
    kind, roll, index = _seeded(c, day)
    if kind == "ordinary":
        return {"day": day.isoformat(), "kind": "ordinary", "roll": roll + 1}
    if kind == "unlucky" and day >= TROUBLE_RULES_FROM:
        index = _settled(c, day)
    table = _table(day)
    what, days, effect, means = table[kind][index]
    if what == RAN_INTO:
        # Never someone invented for the occasion: one of hers, or another small fortune.
        known = _someone_known(c, day)
        if known:
            what = f"ran into {known[1]} by chance"
        else:
            what, days, effect, means = table[kind][(index + 1) % len(table[kind])]
    return {
        "day": day.isoformat(),
        "kind": kind,
        "roll": roll + 1,
        "what": what,
        "days": days,
        "effect": dict(effect),
        "means": means,
    }


def fixes(c):
    """Lasting trouble put right early, by the day it was rolled. Reads only."""
    out = {}
    try:
        lines = (c.life / FIXES_FILE).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("day") and row.get("at"):
            out[str(row["day"])] = row
    return out


def _fixed_on(c, fix):
    """The local day a fix was recorded, or None for an unreadable one."""
    try:
        return _stamp(fix["at"]).astimezone(_tz(c)).date()
    except (KeyError, TypeError, ValueError):
        return None


def going_on(c, day):
    """Luck from the days before that is still part of this one, oldest first:
    the cold she caught on Monday, on Tuesday. Today's own roll is not included,
    and neither is a trouble put right by now."""
    out = []
    fixed = fixes(c)
    for back in range(LONGEST - 1, 0, -1):
        earlier = luck(c, day - dt.timedelta(days=back))
        if earlier["kind"] == "ordinary" or earlier.get("days", 1) <= back:
            continue
        fix = fixed.get(earlier["day"])
        when = _fixed_on(c, fix) if fix else None
        if when and when <= day:
            continue
        out.append({**earlier, "day_of": back + 1})
    return out


def ended(c, day):
    """Lasting trouble that is over as of `day`, said on that day only: put right
    that day, or run its course the day before. Today's own roll counts when it was
    put right today."""
    out = []
    fixed = fixes(c)
    for back in range(LONGEST, -1, -1):
        earlier = luck(c, day - dt.timedelta(days=back))
        if earlier["kind"] != "unlucky" or earlier.get("days", 1) < 2:
            continue
        fix = fixed.get(earlier["day"])
        if fix:
            if _fixed_on(c, fix) == day:
                out.append(
                    {**earlier, "fixed_at": fix["at"], "how": fix.get("how") or ""}
                )
        elif back == earlier["days"]:
            out.append(earlier)
    return out


def fix(c, now=None, day=None, how=""):
    """Put a lasting trouble right before it runs its course: the washing machine
    repaired today rather than in two days. The owner's call, recorded once and told
    to her as part of the day; she is never handed a way to wish trouble away."""
    from companion_platform import file_lock

    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(_tz(c)).date()
    done = fixes(c)
    live = [
        row
        for row in [luck(c, today), *going_on(c, today)]
        if row["kind"] == "unlucky"
        and row.get("days", 1) > 1
        and row["what"] in OVER
        and row["day"] not in done
    ]
    if day:
        live = [row for row in live if row["day"] == str(day)]
    if not live:
        raise ValueError(
            "Nothing lasting is going on to put right"
            + (f" from {day}" if day else "")
            + "; a one-day trouble is over by tomorrow on its own"
        )
    if len(live) > 1:
        raise ValueError(
            "More than one trouble is going on; say which with --day: "
            + ", ".join(f"{row['day']} ({row['what']})" for row in live)
        )
    row = live[0]
    entry = {
        "day": row["day"],
        "what": row["what"],
        "at": now.isoformat(),
        "how": str(how or "").strip()[:200],
    }
    with file_lock(c.life / ".luck-fixes.lock"):
        with (c.life / FIXES_FILE).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        import companion_plan

        companion_plan.note(c, today, f"luck: {row['what']} put right", now)
    except (OSError, ValueError):
        pass
    return entry


def _effects(today, older):
    """The needs effect of today's luck and of whatever is still going on."""
    merged = {}
    for row in [today, *older]:
        for key, value in (row.get("effect") or {}).items():
            if key == "energy_start":
                current = merged.get(key, 0)
                # A good night does not cancel a cold; the worse start wins.
                merged[key] = (
                    min(current, value)
                    if value < 0 or current < 0
                    else max(current, value)
                )
            else:
                merged[key] = merged.get(key, 0) + value
    return merged


def unlocked(c, stage):
    """The needs she has at this stage."""
    import companion_gates
    import companion_intimacy

    romantic = companion_intimacy.is_romantic(c)
    open_to = stage if companion_gates.applies(c) else max(stage, 1)
    return [
        need
        for need in NEEDS
        if (need != "affection" or (romantic and stage >= UNLOCK[need]))
        and open_to >= UNLOCK[need]
    ]


def _presence_feeds(c, since, now):
    """(time, need) for every presence update since `since` that says what it fed."""
    import companion_presence

    out = []
    for row in companion_presence.events(c):
        try:
            at = _stamp(row.get("recorded_at"))
        except (TypeError, ValueError):
            continue
        if at < since:
            break
        if at > now:
            continue
        fed = set(row["state"].get("feeds") or ())
        # Time with someone from her life is company, whether or not she said so.
        if row["state"].get("with"):
            fed.add("social")
        for need in sorted(fed):
            if need in FEEDS:
                out.append((at, need))
    return out


def _talk_hours(c, since, now):
    """The start of each hour in which both of you wrote. Times only, no text."""
    import companion_thread

    hours = {}
    for role, stamp, _length in companion_thread.activity(c, now, 60):
        if since <= stamp <= now:
            key = stamp.replace(minute=0, second=0, microsecond=0)
            hours.setdefault(key, set()).add(role)
    return [hour for hour, roles in hours.items() if {"user", "assistant"} <= roles]


def _moments(c, since, now):
    import companion_feelings

    out = []
    for row in companion_feelings.experiences(c):
        if row.get("kind") != "connection":
            continue
        try:
            at = _stamp(row["at"])
        except (KeyError, TypeError, ValueError):
            continue
        if since <= at <= now:
            out.append((at, float(row.get("strength") or 0)))
    return out


def _quiet(c, now):
    """The latest start and end of her quiet hours at or before now, and their length."""
    tz = _tz(c)

    def minutes(hhmm, fallback):
        try:
            hours, mins = str(hhmm).split(":")
            return int(hours) * 60 + int(mins)
        except (TypeError, ValueError):
            return fallback

    start, end = minutes(c.quiet_start, 23 * 60), minutes(c.quiet_end, 7 * 60)
    local = now.astimezone(tz)

    def latest(minute):
        at = local.replace(
            hour=minute // 60, minute=minute % 60, second=0, microsecond=0
        )
        return at if at <= local else at - dt.timedelta(days=1)

    length = ((end - start) % (24 * 60)) / 60 or FULL_NIGHT_HOURS
    return latest(start), latest(end), length


def _night(c, now):
    """Whether she is asleep, and when she woke from her last night and after how
    long. A declared night is the authority. A night with no declaration is still
    a night, spent in the quiet hours: up early in them, after most of a night, she
    slept and woke early; up just after they began, she is staying up late and her
    day goes on."""
    import companion_sleep

    if companion_sleep.status(c, now).get("asleep"):
        return {"asleep": True, "woke": None, "slept": None}
    plan = companion_sleep.read(c, now)
    if plan and plan["from"] <= now < plan["until"]:
        # Up in the middle of a declared night: woken, or up early.
        return {"asleep": False, "woke": now, "slept": _hours(now - plan["from"])}
    began, ended, length = _quiet(c, now)
    if plan and plan["until"] <= now and began <= plan["until"]:
        # No night has begun since she woke from the declared one.
        return {
            "asleep": False,
            "woke": plan["until"],
            "slept": _hours(plan["until"] - plan["from"]),
        }
    if began > ended and _hours(now - began) >= EARLY_RISER_HOURS:
        return {"asleep": False, "woke": now, "slept": _hours(now - began)}
    return {"asleep": False, "woke": ended, "slept": length}


def _energy(c, now, rests, night, effect, causes=()):
    if night["asleep"]:
        return {"level": None, "asleep": True, "why": []}
    woke, slept = night["woke"], night["slept"]
    start = min(1.0, max(0.35, slept / FULL_NIGHT_HOURS))
    rate = ENERGY_PER_HOUR
    if effect.get("energy_start", 0) > 0:
        start = 1.0
    elif effect.get("energy_start", 0) < 0:
        start = max(0.2, start + effect["energy_start"])
    rate += effect.get("energy_rate", 0)
    level, at = start, woke
    for when in sorted(t for t in rests if woke <= t <= now):
        level = min(1.0, max(0.0, level - rate * _hours(when - at)) + REST)
        at = when
    level = max(0.0, level - rate * _hours(now - at))
    why = []
    if slept < 6.5:
        why.append(f"a short night ({round(slept)} hours)")
    if _hours(now - woke) >= 12:
        why.append(f"up since {woke.astimezone(_tz(c)).strftime('%H:%M')}")
    for row in causes:
        own = row.get("effect") or {}
        if own.get("energy_start", 0) < 0 or own.get("energy_rate", 0) > 0:
            why.append(row["what"])
    return {"level": round(level, 3), "asleep": False, "why": why}


def _hours(delta):
    return max(0.0, delta.total_seconds() / 3600)


def _filled(need, events, now, since):
    """A need that sits comfortable, lifts with what fills it and dips after a dry
    spell. `events` are (time, amount)."""
    grace, span = DRY_SPELL[need]
    last = max((at for at, _ in events), default=since)
    dry = _hours(now - max(last, since))
    level = COMFORTABLE - (COMFORTABLE - 0.1) * min(1.0, max(0.0, dry - grace) / span)
    lift = sum(
        amount * math.exp(-_hours(now - at) / LIFT_HOURS) for at, amount in events
    )
    level += min(1.0 - COMFORTABLE, lift)
    return max(0.0, min(1.0, level)), dry


def compute(c, now=None, stage=None):
    """Her needs now. Reads only."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if stage is None:
        import companion_gates

        stage = companion_gates.stage_now(c, now)
    has = unlocked(c, stage)
    # Her day runs from when she woke until she sleeps, not from midnight: a
    # rough night belongs to the morning after it, not to the hour after twelve.
    night = _night(c, now)
    her_day = (night["woke"] or now).astimezone(_tz(c)).date()
    day_luck = luck(c, her_day)
    older = going_on(c, her_day)
    over = ended(c, her_day)
    # Today's own trouble, put right today, no longer weighs on the day.
    mended = next((r for r in over if r["day"] == day_luck["day"]), None)
    if mended:
        day_luck = {**day_luck, "fixed_at": mended["fixed_at"]}
    live = {"kind": "ordinary"} if mended else day_luck
    effect = _effects(live, older)
    causes = [r for r in [live, *older] if r["kind"] != "ordinary"]
    try:
        import companion_grain

        grain = companion_grain.today(
            c, her_day, now, [r.get("what", "") for r in causes]
        )
    except Exception:  # noqa: BLE001 -- the grain is a line, never the needs
        grain = {}
    if grain.get("low_day"):
        # One of her low days: each waking hour costs a little more.
        effect["energy_rate"] = (
            effect.get("energy_rate", 0) + companion_grain.DIP_ENERGY_RATE
        )
        causes.append(
            {
                "kind": "low_day",
                "what": "one of your low days",
                "effect": {"energy_rate": companion_grain.DIP_ENERGY_RATE},
            }
        )
    since = now - LOOKBACK
    began = dt.datetime.combine(NEEDS_FROM, dt.time(), tzinfo=_tz(c))
    try:
        started = dt.date.fromisoformat(getattr(c, "relationship_started", "") or "")
        began = max(began, dt.datetime.combine(started, dt.time(), tzinfo=_tz(c)))
    except ValueError:
        pass
    floor = max(since, began)

    feeds = _presence_feeds(c, since, now)
    talk = _talk_hours(c, since, now)
    moments = _moments(c, since, now)
    out = {}
    if "energy" in has:
        out["energy"] = _energy(
            c,
            now,
            [at for at, need in feeds if need == "energy"],
            night,
            effect,
            causes,
        )
    for need in ("social", "fun", "affection"):
        if need not in has:
            continue
        events = (
            [(at, FILLS["talk"].get(need, 0)) for at in talk]
            + [(at, FILLS["feeds"][need]) for at, fed in feeds if fed == need]
            + [(at, FILLS["moment"].get(need, 0) * s) for at, s in moments]
        )
        events = [(at, amount) for at, amount in events if amount > 0]
        level, dry = _filled(need, events, now, floor)
        level = max(0.0, min(1.0, level + effect.get(need, 0)))
        why = []
        if dry >= DRY_SPELL[need][0]:
            days = int(dry // 24)
            why.append(
                {
                    "social": f"little company for {days} days",
                    "fun": f"samey days lately ({days} days)",
                    "affection": f"{days} days without much closeness",
                }[need]
            )
        why += [r["what"] for r in causes if (r.get("effect") or {}).get(need, 0) < 0]
        out[need] = {"level": round(level, 3), "why": why}
    for need, info in out.items():
        level = info.get("level")
        info["low"] = level is not None and level < LOW
        info["very_low"] = level is not None and level < VERY_LOW
    asleep = bool(out.get("energy", {}).get("asleep"))
    return {
        "at": now.isoformat(),
        "stage": stage,
        "has": has,
        "needs": out,
        "asleep": asleep,
        "wants": [WORDS[n] for n, info in out.items() if info.get("low")],
        "luck": day_luck,
        "going_on": older,
        "ended": over,
        "grain": grain,
    }


def render(c, state):
    """Her context: the needs that are low, in her terms, and the day's luck."""
    lines = []
    human = c.human
    needs = state.get("needs") or {}
    energy = needs.get("energy") or {}
    if energy.get("low"):
        why = ", ".join(energy["why"]) or "a long day"
        lines.append(
            f"You are {'worn out' if energy['very_low'] else 'tired'} ({why}). It shows a "
            "little: shorter replies, wanting a quiet evening or an early night."
        )
    if (needs.get("social") or {}).get("low"):
        why = ", ".join(needs["social"]["why"]) or "a quiet stretch"
        lines.append(
            f"You have had {why}; you would like some company, a friend or time with "
            f"{human}. Go and find it, or say so lightly if it fits; never as a complaint."
        )
    if (needs.get("fun") or {}).get("low"):
        why = ", ".join(needs["fun"]["why"]) or "samey days"
        lines.append(
            f"You are restless ({why}) and craving something fun. Do something about "
            "it, or suggest something to do."
        )
    if (needs.get("affection") or {}).get("low"):
        why = ", ".join(needs["affection"]["why"]) or "a while"
        lines.append(
            f"You would like some closeness with {human} ({why}). You can say so "
            "warmly, once; never as a demand, a debt or an accusation."
        )
    day_luck = state.get("luck") or {}
    if day_luck.get("kind") in ("lucky", "unlucky") and not day_luck.get("fixed_at"):
        lasts = day_luck.get("days", 1)
        lines.append(
            f"Today's luck: {day_luck['what']} (the day's roll, {day_luck['roll']} of "
            f"{LUCK_SIDES})"
            + (f"; it will be part of the next {lasts} days" if lasts > 1 else "")
            + (f": {day_luck['means']}" if day_luck.get("means") else "")
            + ". Let it be part of your day."
        )
    for row in state.get("going_on") or ():
        lines.append(
            f"Still going on: {row['what']} (since {row['day']}, day {row['day_of']} of "
            f"about {row['days']})"
            + (f": {row['means']}" if row.get("means") else "")
            + ". It ends on its own; let it shape the day."
        )
    for row in state.get("ended") or ():
        over = OVER.get(row["what"], "it is over")
        how = f" ({row['how']})" if row.get("how") else ""
        lines.append(
            (
                f"Put right today: {row['what']} (since {row['day']}){how}: {over}."
                if row.get("fixed_at")
                else f"Over now: {row['what']} (since {row['day']}, about "
                f"{row['days']} days): {over}."
            )
            + " It no longer shapes your day."
        )
    try:
        import companion_grain

        lines += companion_grain.lines(state.get("grain") or {})
    except Exception:  # noqa: BLE001
        pass
    if not lines:
        return ""
    return (
        "[Your needs, yours rather than a score]\n"
        + "\n".join(lines)
        + "\nLet them shape what you do with your day and how you sound, the way "
        f"they would for anyone. Never recite them, and never make {human} "
        "responsible for them. When something you do gives you rest, company or fun, "
        'say so in that presence update: "feeds": ["energy"|"social"|"fun"] in an '
        "`update --file` record, or `--feeds energy,fun` on `transition` or `continue`.\n"
    )


def her_day(c, now=None):
    """The day she is living now (it runs from when she woke), or None while asleep."""
    now = now or dt.datetime.now(dt.timezone.utc)
    night = _night(c, now)
    if night["asleep"]:
        return None
    return night["woke"].astimezone(_tz(c)).date()


def log_luck(c, now=None):
    """Note a lucky or unlucky day in that day's plan, once. Called by the meters
    job; an ordinary day, or a day with no plan yet, writes nothing."""
    import companion_plan

    now = now or dt.datetime.now(dt.timezone.utc)
    night = _night(c, now)
    if night["asleep"]:
        return None
    today = night["woke"].astimezone(_tz(c)).date()
    day_luck = luck(c, today)
    if day_luck["kind"] == "ordinary":
        return None
    lasts = day_luck.get("days", 1)
    return companion_plan.note(
        c,
        today,
        f"luck: {day_luck['what']} ({day_luck['kind']}, rolled {day_luck['roll']} of "
        f"{LUCK_SIDES})" + (f", for about {lasts} days" if lasts > 1 else ""),
        now,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=pathlib.Path)
    parser.add_argument(
        "command", choices=("show", "luck", "fix"), nargs="?", default="show"
    )
    parser.add_argument(
        "--day",
        default="",
        help="fix: the day the trouble began, when more than one is going on",
    )
    parser.add_argument(
        "--how", default="", help="fix: a few words on how it was put right"
    )
    args = parser.parse_args()
    c = cc.load(args.home)
    now = dt.datetime.now(dt.timezone.utc)
    if args.command == "luck":
        out = luck(c, now.astimezone(_tz(c)).date())
    elif args.command == "fix":
        try:
            out = fix(c, now, day=args.day or None, how=args.how)
        except ValueError as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            sys.exit(1)
    else:
        out = compute(c, now)
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
