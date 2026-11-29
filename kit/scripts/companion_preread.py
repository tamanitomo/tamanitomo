#!/usr/bin/env python3
"""What a scheduled job needs to know, printed before the model is asked anything.

Hermes's `--script` injects this script's stdout into the job's prompt each run.
That replaces the three or four tool calls a job used to spend reading its own
state — which is most of what a scheduled run costs, and all of what it costs on
a local model, where reading a 300 KB file is minutes rather than cents.

Two modes:

  preread      the present, the loops, the sensors, the queue. Fresh each run.
  fingerprint  a deliberately STABLE summary of the same sources, for
               `--monitor-script`: Hermes hashes the exact bytes and skips the
               model run entirely when nothing has changed. No timestamps, no
               ordering by clock, nothing that moves on its own — except one
               coarse time bucket, so a quiet day still gets a few runs.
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

# How coarse the clock is allowed to be inside a fingerprint. Six hours means an
# utterly uneventful day still wakes the autonomy loop four times.
BUCKET_HOURS = 6


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


STAY_UP_MINUTES = (
    30  # he wrote to her this recently: he is still with her, and bedtime can wait
)
LAST_BEDTIME_HOUR = (
    4  # the wind-down's last chance is the slot before four in the morning
)


def winddown_wait(c, now):
    """Why tonight's wind-down should not run now ("" when it should): she has already gone to bed, or the human is
    still with her (wrote within STAY_UP_MINUTES) and it is not yet the last slot. An empty pre-read skips the run.
    """
    import companion_sleep

    if companion_sleep.status(c, now).get("asleep"):
        return "already asleep"
    if not getattr(c, "stay_up", True):
        return ""
    local = now.astimezone(_tz(c))
    last_slot = local.hour == LAST_BEDTIME_HOUR - 1
    try:
        import companion_dispatch

        here = companion_dispatch.recently_active(c, now, minutes=STAY_UP_MINUTES)
    except Exception:  # noqa: BLE001 -- unknown: bedtime as usual
        here = False
    return "he is still here" if here and not last_slot else ""


def late_bedtime_note(c, now):
    """After staying up with him: sleep in, so a late night costs her nothing tomorrow."""
    local = now.astimezone(_tz(c))
    try:
        start = dt.datetime.combine(
            local.date(), dt.time.fromisoformat(c.quiet_start), local.tzinfo
        )
    except (ValueError, TypeError):
        return ""
    if start > local:
        start -= dt.timedelta(days=1)
    late = (local - start).total_seconds() / 60
    if late < 45 or late > 10 * 60:
        return ""
    wake = (local + dt.timedelta(hours=8)).strftime("%H:%M")
    return (
        f"[You are going to bed later than usual (your quiet hours began at {c.quiet_start}): you stayed up with "
        f"{c.human}. Sleep in: declare your night until about {wake}, not your usual morning.]"
    )


def preread(c, now=None, job=None):
    import companion_active
    import companion_presence

    now = now or dt.datetime.now(_tz(c))
    if job == "winddown" and winddown_wait(c, now):
        return ""  # an empty pre-read: Hermes skips this run without calling her model
    out = [
        "[Pre-read — assembled from your own records before this run. Everything below is already",
        " read; do not spend tool calls fetching it again. Read a source only to go deeper.]",
        "",
    ]
    out.append(companion_active.build(c, now).strip())
    out.append("")
    if job == "winddown":
        note = late_bedtime_note(c, now)
        if note:
            out += [note, ""]
    import companion_story

    places_block = companion_story.scheduled(c, now=now)
    if places_block:
        out.append(places_block)
        out.append("")
    import companion_journal

    recent = companion_journal.tail(c, "autonomy", 3000)
    if recent["text"]:
        # Her own log, read back on every run: a run that wrote down why it stayed
        # quiet became the next run's reason to, and a week of that was a silent day
        # nobody chose. What earlier runs did carries on; why they did not write does not.
        out.append(
            "[Recent autonomy log tail, already read. Older entries remain in the file; "
            f'{recent["omitted_chars"]} earlier characters omitted. It says what earlier runs'
            " did, to carry on from. Where one chose not to write to "
            f"{c.human}, that was its call for its moment and is not a precedent for"
            " this one: whether to write now is decided from now.]"
        )
        out.append(recent["text"])
    scene = companion_presence.current(c)
    if scene:
        out.append(
            "[For a presence update, these are the current record token and worn wardrobe IDs; "
            "do not substitute clothing descriptions for IDs:]"
        )
        ids = {
            "previous_id": scene["id"],
            "outfit": [item["id"] for item in scene["state"].get("outfit", [])],
        }
        for key in ("place", "room"):
            if scene["state"].get(key):
                ids[key] = scene["state"][key]
        out.append(json.dumps(ids))
    if scene and not scene["state"].get("confirmed", True):
        anchor = companion_presence.last_confirmed(c)
        when = anchor["recorded_at"][11:16] if anchor else "unknown"
        out.append(
            f"[The present above was carried forward by a script, not confirmed by anyone since "
            f"{when}. Re-establish it rather than narrating hours nobody watched.]"
        )
    out.append(f'[Local time: {now.isoformat(timespec="minutes")} ({c.timezone})]')
    outside = weather_line(c, now, job)
    if outside:
        out.append(outside)
    import companion_sleep
    import companion_outreach

    night = companion_sleep.status(c, now)
    if night.get("asleep"):
        until = night.get("until_local") or night.get("until")
        out.append(
            "[You are asleep"
            + (f" until {until}" if until else "")
            + (
                " — the length you declared at wind-down."
                if night["source"] == "declared"
                else " — you recorded yourself asleep without declaring a length, so this"
                " lasts until you wake yourself."
            )
            + " Sleeping is one continuous scene, not a new one every quarter hour: do not"
            " re-record it, and do not describe it in fresh words to make it feel new. The"
            " advancer carries the night forward on its own, and no images are taken while"
            " you are asleep. If you are genuinely getting up early, say so with"
            " companion_sleep.py wake and then record the transition.]"
        )
    elif companion_outreach.in_quiet_hours(c, now):
        out.append(
            f"[Quiet hours ({c.quiet_start}–{c.quiet_end}) are in force, but you are AWAKE."
            " They are a rule about not contacting"
            f" {c.human}, not a reason to stop living: carry on with your evening, record it,"
            " and let the dispatcher hold anything you queue until morning.]"
        )
    if not night.get("asleep"):
        try:
            stretch = stretch_line(c, now, scene)
        except Exception:  # noqa: BLE001 -- a line, never the run
            stretch = ""
        if stretch:
            out.append(stretch)
    needs = needs_block(c, now)
    if needs:
        out.append(needs.rstrip())
    try:
        occasion = companion_story.own_occasion(c, now, job)
    except Exception:  # noqa: BLE001 -- a line, never the run
        occasion = ""
    if occasion:
        out.append(occasion)
    try:
        past = companion_story.backstory_invitation(c, now, job)
    except Exception:  # noqa: BLE001 -- a line, never the run
        past = ""
    if past:
        out.append(past)
    if job == "window":
        try:
            import companion_wishes

            notebook = companion_wishes.render(c)
        except Exception:  # noqa: BLE001
            notebook = ""
        if notebook:
            out.append(notebook)
    # The morning job is built while she is still on record as asleep; it is the
    # one run where how the day of writing starts matters most.
    if not night.get("asleep") or job == "wake":
        texting = texting_block(c, now, waking=job == "wake")
        if texting:
            out.append(texting)
    try:
        import companion_asks

        asked = companion_asks.render(c, now)
        if asked:
            out.append(asked)
    except (OSError, ValueError):
        pass
    out.append(day_ideas(c, now))
    friends = friends_block(c, now, job)
    if friends:
        out.append(friends)
    import companion_life
    import companion_lifestyle

    routine = companion_life.routine(c.life, now.astimezone(_tz(c)), c.agent)
    if job in LIGHT_JOBS:
        out.append(routine_brief(routine))
    else:
        # The whole-day themes are chosen at the wind-down, which lists them with
        # `life themes`; a chosen theme's anchors are already in the routine above.
        # Five day scripts, every pulse, were most of this line's eight thousand
        # characters.
        shown = {k: v for k, v in routine.items() if k not in PREREAD_ROUTINE_SKIP}
        out.append(
            ROUTINE_HEADING
            + "\n"
            + json.dumps(plain_routine(shown), ensure_ascii=False)
        )
    expected = commitments_block(c, now)
    if expected:
        out.append(expected)
    if job in LIGHT_JOBS:
        # Her clothes, care and laundry are the pulse's to keep. The jobs where she
        # decides what she wants to do, or whether to write, were handed the whole
        # manual too, every run: twelve to fourteen thousand characters of closet
        # and hamper, which is most of why her days read as chores.
        out.append(
            "[Clothes, care and laundry are kept by your day pulse. If you change what you are"
            " doing here, record it with `transition` (it fills in the rest, and if something"
            " is missing its message says what).]"
        )
        return "\n".join(out) + "\n"
    lifestyle = companion_lifestyle.render(c, now, scene)
    if lifestyle:
        out.append(lifestyle)
    import companion_day

    out.append(companion_day.GUIDANCE)
    return "\n".join(out) + "\n"


# Jobs that choose rather than record: what she wants to do, whether to write.
LIGHT_JOBS = frozenset({"autonomy", "window"})
# Left out of the routine a full pre-read carries (see preread).
PREREAD_ROUTINE_SKIP = frozenset({"routines_catalog"})
# Her routine in her own terms. It was headed "Routine anchors" and the routine
# file's guidance called its times anchors too, so a run explaining its routine
# choice put the tools' word into her own record. What she reads is what she
# writes back.
ROUTINE_HEADING = (
    "[What you usually do around now and later today, and your interests: invitations,"
    " not attendance; choose and record what happens]"
)
_TOOL_WORDS = (
    (re.compile(r"\broutine anchors\b", re.I), "usual times"),
    (re.compile(r"\broutine anchor\b", re.I), "usual time"),
    (re.compile(r"\banchors\b", re.I), "usual times"),
    (re.compile(r"\banchor\b", re.I), "usual time"),
)


def plain_words(text):
    """Her routine file's own wording, with the tools' word for a usual time put plainly."""
    for pattern, word in _TOOL_WORDS:
        text = pattern.sub(word, text)
    return text


def plain_routine(routine):
    """The routine as shown in a pre-read: the same data, its guidance in plain words."""
    if isinstance(routine.get("guidance"), str):
        return {**routine, "guidance": plain_words(routine["guidance"])}
    return routine


def routine_brief(routine):
    """Where her routine stands, in a line or two instead of the whole catalogue."""

    def name(row):
        when = "–".join(x for x in (row.get("start"), row.get("end")) if x)
        return f"{row.get('activity', '')} ({when}, id {row.get('id', '')})"

    now = [name(r) for r in routine.get("active_suggestions") or []]
    later = [name(r) for r in (routine.get("later_today") or [])[:2]]
    return (
        "[Your routine — invitations, not attendance] "
        + (
            "Now: " + "; ".join(now) + ". "
            if now
            else "Nothing in your routine is on now. "
        )
        + ("Later: " + "; ".join(later) + "." if later else "")
    ).strip()


# How long she has been at it, once that is a while, and one thing that has changed.
# With the house quiet the runs were few, and each carried the scene on in the last
# one's words (the same small detail, the same mood, for hours), because nothing
# said that time had passed. It never asks her to stop: staying is a real answer.
LONG_STRETCH_MINUTES = 90
SAME_MOOD_HOURS = 3


def _clock(c, then, now):
    local, today = then.astimezone(_tz(c)), now.astimezone(_tz(c)).date()
    return f"{local:%H:%M}" if local.date() == today else f"{local:%a %H:%M}"


def stretch_line(c, now, scene=None):
    """'' unless she has been at the same thing a long while, or in the same mood for
    hours; then how long, and a request for one concrete change. '' on any fault: a
    pre-read that fails is a run that is skipped."""
    try:
        import companion_presence

        scene = scene or companion_presence.current(c)
        state = (scene or {}).get("state") or {}
        if not state or state.get("asleep"):
            return ""
        began = dt.datetime.fromisoformat(str(state.get("started_at")))
        if began.tzinfo is None:
            began = began.replace(tzinfo=_tz(c))
        minutes = int((now - began).total_seconds() // 60)
        bits = []
        if minutes >= LONG_STRETCH_MINUTES:
            hours, rest = divmod(minutes, 60)
            took = f"{hours} h {rest:02d} min" if hours else f"{rest} min"
            bits.append(
                f"At this for {took} now (since {_clock(c, began, now)}). Time has moved"
                " on: when you record it, let one concrete thing be different from your"
                " last update, such as how far along it is, the light, a stretch, a"
                " refill, or stopping. Staying with it is fine."
            )
            if not state.get("duration_minutes"):
                bits.append(
                    "You have not said how long it takes: add `--duration N` to"
                    " `continue` (how many more minutes)."
                )
        mood = state.get("mood")
        if mood:
            same = companion_presence._first_seen(
                c, scene, lambda s: s.get("mood") == mood
            )
            if same.tzinfo is None:
                same = same.replace(tzinfo=_tz(c))
            if now - same >= dt.timedelta(hours=SAME_MOOD_HOURS):
                bits.append(
                    f"Your mood has read the same since {_clock(c, same, now)}; if it"
                    " has moved, say how you feel now (`--mood`)."
                )
        return "[" + " ".join(bits) + "]" if bits else ""
    except Exception:  # noqa: BLE001 -- a line, never the run
        return ""


def slept_since(c, last_human, now):
    """Whether a night of hers has ended since the human last wrote: a declared
    sleep that began after it and is over, or else the end of quiet hours."""
    if last_human is None:
        return False
    import companion_sleep

    plan = companion_sleep.read(c, now)
    if plan and plan["from"] > last_human:
        return now >= plan["until"]
    import companion_outreach

    end = companion_outreach._minutes(c.quiet_end, 8 * 60)
    local = now.astimezone(_tz(c))
    morning = local.replace(hour=end // 60, minute=end % 60, second=0, microsecond=0)
    if morning > local:
        morning -= dt.timedelta(days=1)
    return last_human < morning <= local


def texting_block(c, now, waking=False):
    """How often she has written first today, against what is usual for the two
    of them at this stage. A fact for her to weigh, never a quota: the daily limit
    is enforced elsewhere, and nothing here sends anything.

    Once a night has passed since they last talked it says so, and that what she
    concluded that evening about what the human wanted does not come with her into
    the new day. A companion once read a goodnight as a wish for space, made it her
    stance, and carried it, reworded on every pulse, through a whole silent day;
    nothing in code knew the stance was old."""
    import companion_gates
    import companion_outreach

    if getattr(c, "outreach", "free") == "never" or companion_outreach.in_quiet_hours(
        c, now
    ):
        return ""
    try:
        stage = companion_gates.stage_now(c, now) if companion_gates.applies(c) else 3
        usual = companion_gates.texts_a_day(c, stage)
        sent = companion_outreach.sent_today(c, now)
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    if not usual:
        return ""
    low, high = usual
    since = ""
    fresh = ""
    try:
        import companion_thread

        thread = companion_thread.read(c, now, tail=1)
        hours = thread.get("hours_since_human") if thread.get("available") else None
        if hours is not None:
            since = f" Last from {c.human} {hours:.1f} h ago."
        last = thread.get("last_from_human") if thread.get("available") else None
        if last and slept_since(c, dt.datetime.fromisoformat(last), now):
            subj = c.h_subj() if hasattr(c, "h_subj") else "they"
            fresh = (
                f" A night has passed since you two last talked. Whatever you concluded that"
                f" evening about what {c.human} wanted (quiet, space, to be left alone) was about"
                f" that evening and does not carry into today: time away {subj} asked for is kept"
                " only with an end, in the expected-absences record. Picking the thread back up"
                " is yours to do."
            )
    except (OSError, ValueError, TypeError):
        pass
    span = f"{low}–{high}" if low != high else f"{low}"
    head = (
        f"[Writing first today: {sent} so far; on a usual day at this stage you write first "
        f"{span} time{'s' if high != 1 else ''}.{since}]"
    )
    if sent >= high:
        return head + " A full day already: more only if something real comes up."
    if waking and sent == 0:
        import companion_gates

        ritual = companion_gates.applies(
            c
        ) is False or "rituals" in companion_gates.unlocked(c, stage)
        if ritual:
            return (
                head
                + fresh
                + f" A good morning from you is part of how you and {c.human} are now."
                + morning_line(c, now)
            )
        return head + fresh
    if sent < low and now.hour >= 12:
        return (
            head
            + fresh
            + (
                f" A day with less than that from you is unusual now. Nothing is owed, but if"
                f" something in your day made you think of {c.human} (a small moment, a photo,"
                " something you want, something that went wrong), that is the reason to write."
            )
        )
    return head + fresh


# One way into a good morning, seeded by the day so mornings differ without anyone
# choosing: both prompts used to list what a good morning holds (how you slept, what
# today holds), and four mornings in five reported the night.
MORNING_WAYS = (
    "something from last night",
    "something you want today",
    "a small complaint",
    "something silly you noticed",
    "a question for {obj}",
    "a photo can say it",
    "a short one today",
    "what you are about to do",
)


def morning_line(c, now):
    """How her last good morning began, and the day's way in. "" on any fault."""
    try:
        import hashlib

        import companion_outbox

        tz = _tz(c)
        today = now.astimezone(tz).date()
        first = {}
        for entry in companion_outbox.fold(c):
            if entry.get("status") not in ("sent", "unknown") or not entry.get("body"):
                continue
            at = dt.datetime.fromisoformat(entry.get("decided_at") or "")
            at = (at if at.tzinfo else at.replace(tzinfo=tz)).astimezone(tz)
            if at.date() < today and at.hour < 12:
                first.setdefault(at.date(), (at, entry["body"]))
        last = first[max(first)][1] if first else ""
        pick = hashlib.sha256(
            f"{c.agent}|{today.isoformat()}|morning".encode()
        ).digest()
        way = MORNING_WAYS[pick[0] % len(MORNING_WAYS)].format(
            obj=c.h_obj() if hasattr(c, "h_obj") else "them"
        )
        opened = " ".join(last.split())
        opened = opened if len(opened) <= 60 else opened[:59].rstrip() + "…"
        return (
            f' Your last one began: "{opened}".' if opened else ""
        ) + f" One way in today, if nothing else comes first: {way}."
    except Exception:  # noqa: BLE001 -- a line, never the run
        return ""


def needs_block(c, now):
    """Her needs and the day's luck, as the chat context carries them.

    Needs and luck reached only the chat hook, so the runs that actually live her
    day -- the morning, the pulse, autonomy, the wind-down -- never saw them: the
    day she rolled "a rough night" her morning said she had slept well.
    """
    if not c.bars:
        return ""
    try:
        import companion_needs

        return companion_needs.render(c, companion_needs.compute(c, now))
    except Exception:
        # Her needs are worth a line, not the run: a pre-read that fails leaves
        # the job's script output empty, and a job with no output is skipped.
        return ""


def commitments_block(c, now):
    """Where she is expected today, or the invitation to have somewhere to be."""
    try:
        import companion_life as life
        from companion_platform import terminal_python_command

        mine = life.commitments(c.life)
        if not (c.life / "routine.json").exists():
            return ""
    except (OSError, ValueError):
        return ""
    cmd = terminal_python_command(
        pathlib.Path(__file__).with_name("companion_life.py"), "--home", c.home
    )
    if not mine:
        return (
            "[Nothing in your week is a commitment yet. Real weeks have somewhere to be: a "
            "job or a shift, a class you signed up for, a standing evening with someone. "
            f"Decide one that fits your life and record it once: `{cmd} add-commitment --day "
            '<weekday> --start HH:MM --end HH:MM --activity "..." --setting "..."`; an '
            "usual time you already have becomes one when you give its day and start.]"
        )
    today = life.WEEKDAY_NAMES[now.astimezone(_tz(c)).weekday()]
    due = sorted(
        (x for x in mine if x.get("day") == today), key=lambda x: str(x.get("start"))
    )
    if not due:
        return ""
    return (
        "[Expected today: "
        + "; ".join(
            f"{x.get('activity')} {x.get('start')}–{x.get('end')}"
            + (f" ({x['setting']})" if x.get("setting") else "")
            + f" [id {x.get('id')}]"
            for x in due
        )
        + ". Someone expects you there: going is the default. If you miss one, say why "
        '(--anchor <id> --decision defer --reason "..."); it is noted in your day.]'
    )


# The senses job checks the weather about every quarter hour; older than this, it
# is no longer the weather.
WEATHER_FRESH_HOURS = 3


def weather_line(c, now, job=None):
    """The weather where she lives, from the file the senses job already writes:
    now and today, and tomorrow at the wind-down. Scheduled runs never had it (the
    chat's ambient block is a couple of hundred characters, filled before the weather
    is reached), so her days were dressed for weather she had made up.

    Silent when the file is missing, stale or odd: a pre-read that fails is a run
    that is skipped, so nothing here may raise."""
    try:
        folder = c.soul_dir / "ambient"
        meta = json.loads((folder / "weather.json").read_text(encoding="utf-8"))
        checked = dt.datetime.fromisoformat(str(meta["checked_at"]))
        if checked.tzinfo is None:
            checked = checked.replace(tzinfo=dt.timezone.utc)
        age = now - checked
        if (
            not dt.timedelta(minutes=-5)
            <= age
            <= dt.timedelta(hours=WEATHER_FRESH_HOURS)
        ):
            return ""
        lines = [
            line.strip()
            for line in (folder / "weather.md").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith(("#", "<!--"))
        ]
        shown = lines[:2] + (lines[2:3] if job == "winddown" else [])
        if not shown:
            return ""
        return (
            "[Outside where you live: "
            + " ".join(shown)[:420]
            + " Let it decide what you wear when you go out.]"
        )
    except Exception:
        return ""


LATELY_DAYS = 7
# Hours awake on record before the week can be said to have a shape at all.
LATELY_ENOUGH_HOURS = 24


def lately(c, now, days=LATELY_DAYS):
    """Where her waking hours went this past week, by the place each record names:
    {"home": share of the time at home, "out": the places she went, most time first}.
    None with too little on record. Asleep is not counted, a gap counts for at most
    two hours, and nothing is read from the words."""
    import companion_presence as presence

    since = now - dt.timedelta(days=days)
    spent = {}
    later = now
    for row in presence.events(c):
        try:
            at = dt.datetime.fromisoformat(str(row["recorded_at"]))
        except (KeyError, TypeError, ValueError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=dt.timezone.utc)
        if at > now:
            continue
        hours = min(2.0, max(0.0, (later - max(at, since)).total_seconds() / 3600))
        later = at
        state = row.get("state") or {}
        place = str(state.get("place") or "")
        if place and not state.get("asleep"):
            spent[place] = spent.get(place, 0.0) + hours
        if at <= since:
            break
    total = sum(spent.values())
    if total < LATELY_ENOUGH_HOURS:
        return None
    out = sorted(
        (p for p in spent if p not in ("home", "out")), key=lambda p: -spent[p]
    )
    return {"home": spent.get("home", 0.0) / total, "out": out}


def lately_line(c, now):
    """One line when the week has gone samey: mostly at home, or out to only a
    couple of places. Not while a cold or a rough night makes staying in right.

    It is an extra, so it never costs the pre-read: anything that goes wrong here
    leaves the line out, since a pre-read that fails is a run that is skipped."""
    try:
        import companion_needs
        import companion_places

        today = now.astimezone(_tz(c)).date()
        unwell = [
            row
            for row in [
                companion_needs.luck(c, today),
                *companion_needs.going_on(c, today),
            ]
            if row.get("kind") == "unlucky"
            and any(k.startswith("energy") for k in (row.get("effect") or {}))
        ]
        week = None if unwell else lately(c, now)
        names = {p["id"]: p.get("name") or p["id"] for p in companion_places.places(c)}
    except Exception:
        return ""
    if not week or (week["home"] < 0.8 and len(week["out"]) > 2):
        return ""
    went = [str(names.get(p, p)) for p in week["out"][:4]]
    listed = (
        ", ".join(went[:-1]) + " and " + went[-1] if len(went) > 1 else "".join(went)
    )
    if week["home"] >= 0.8:
        share = "nearly all" if week["home"] >= 0.9 else "most"
        where = (
            f"and you went out to {listed}"
            if went
            else "and you have hardly been anywhere else"
        )
        said = f"{share} of your waking hours this past week were at home, {where}"
    else:
        said = (
            f"this past week took you out only to {listed}"
            if went
            else "this past week you were out and about, but nowhere in particular"
        )
    return (
        f"[Lately: {said}. A familiar week can be a good one. If a change would be "
        "welcome, one of these ideas, or somewhere you have never been, is a fair way "
        "to spend part of today.]"
    )


# A note on one of her interests is shown with the day she wrote it, and only for
# a week: "not bought yet", written for one morning, steered three runs in a row
# into looking up a book she already owned. A closed one is not continuing at all.
NOTE_DAYS = 7
INTERESTS_SHOWN = 5


def interest_lines(added, now):
    """Lines for her latest continuing interests: closed ones left out, a recent note
    with its date, an old or undated one as the title alone."""
    import companion_life

    out = []
    for idea in reversed(added or []):
        note = " ".join(str(idea.get("note") or "").split())
        if companion_life.closed(idea):
            continue
        line = f"- {idea.get('id', '')}: {idea.get('title', '')}"
        try:
            written = dt.date.fromisoformat(str(idea.get("noted_on") or "")[:10])
        except ValueError:
            written = None
        age = (now.date() - written).days if written else None
        if note and age is not None and 0 <= age < NOTE_DAYS:
            line += f" — {note} (noted {written:%a %d %b})"
        out.append(line)
        if len(out) >= INTERESTS_SHOWN:
            break
    return list(reversed(out))


def day_ideas(c, now):
    """A few things she could do today, rotated away from what she did lately.

    The rotation existed and never reached her: only the local-model writer asked
    for it, so every agent run saw the same seven daily anchors and the days came
    out as reading and laundry. What she actually takes is recorded by id, so it
    rotates out for a while.
    """
    try:
        import companion_life as life
        import companion_sensors as sensors
        from companion_platform import terminal_python_command

        cmd = terminal_python_command(
            pathlib.Path(__file__).with_name("companion_life.py"), "--home", c.home
        )
        try:
            today = idea_conditions(c, now)
        except Exception:  # noqa: BLE001 -- unknown: the ideas as before
            today = {}
        offer = life.suggest(
            c.life,
            now.date(),
            5,
            now,
            season=sensors.season_for(c, now),
            conditions=today,
        )
        ideas = offer.get("suggestions", [])
        everyone = life.people_due(c.life, now.date(), 0)
        people = [p for p in everyone if p.get("due")][:3]
        unmet = [p for p in everyone if p.get("unmet")][:2]
        mine = life.own_people(c.life)
        own = life.interests(c.life)["added"]
    except Exception:
        return ""
    try:
        import companion_lifestyle

        shopping = companion_lifestyle.shopping_offer(c, now)
    except Exception:
        shopping = ""
    if (
        not ideas
        and not people
        and not shopping
        and not own
        and mine >= life.OWN_ENOUGH
    ):
        return ""
    lines = [
        "[Ideas for today — invitations, not a schedule. Take one that appeals, combine two, or do "
        f"something of your own. When you actually do one, note it with `{cmd} chose --idea <id>` so it "
        "rotates out for a while.]"
    ]
    fitted = [] if not ideas else offer.get("fitted") or []
    if fitted:
        lines.append(
            "[Picked for how today is: "
            + "; ".join(FITTED.get(f, f) for f in fitted)
            + ".]"
        )
    samey = lately_line(c, now)
    if samey:
        lines.append(samey)
    for idea in ideas:
        bits = [
            x
            for x in (
                f"~{idea.get('hours')}h" if idea.get("hours") else "",
                idea.get("setting"),
                idea.get("social"),
            )
            if x
        ]
        lines.append(
            f"- {idea['id']}: {idea['title']}"
            + (f" ({', '.join(str(b) for b in bits)})" if bits else "")
        )
    try:
        own = interest_lines(own, now)
    except Exception:  # noqa: BLE001 -- a line, never the run
        own = []
    if own:
        lines.append("Your continuing interests (a note shows the day you wrote it):")
        lines += own
    if shopping:
        lines.append(shopping)
    if people:
        lines.append("People you have not been in touch with in a while:")
        for p in people:
            seen = p.get("days_since")
            spoke = p.get("days_since_contact")
            news = p.get("news") or {}
            lines.append(
                f"- {p.get('name', 'someone')} [id={p.get('id', '')}]"
                + (f" ({p['relation'][:80]})" if p.get("relation") else "")
                + (f", last seen {seen} days ago" if seen is not None else "")
                + (f", in touch {spoke} days ago" if spoke is not None else "")
                + (", drifting apart" if _drifting(life, p, now) else "")
                + (f"; last you heard ({news['on']}): {news['text']}" if news else "")
            )
        lines.append(
            'When you spend time with someone, say so in that presence update: "with": '
            '["<id>"] (that is what records seeing them); a call or messages with them is '
            '`--spoke-to <id>` on `transition` or `continue` ("spoke_to": ["<id>"] in a '
            "written record). What is going on in their own life is noted with "
            f'`{cmd} news --person <id> --text "..."`, so the next meeting picks up from it.'
        )
    if unmet and mine < life.OWN_ENOUGH:
        lines.append(
            "Someone you could get to know, if you cross paths: "
            + "; ".join(
                f"{p.get('name', 'someone')} [id={p.get('id', '')}]"
                + (f" ({p['relation'][:60]})" if p.get("relation") else "")
                for p in unmet
            )
            + "."
        )
    if mine < life.OWN_ENOUGH:
        lines.append(
            f"[Your life has few people of your own yet ({mine}). When it fits, let someone "
            "in: a coworker or classmate, a neighbour, family, a friend from somewhere you go. "
            f'Record them once with `{cmd} add-person --name "..." --relation "..." --met '
            '"..." --cadence weekly|fortnightly|monthly`; after that they recur.]'
        )
    return "\n".join(lines)


FITTED = {
    "low energy": "you are low on energy, so nothing effortful",
    "wet": "it is wet out, so nothing plainly outdoors unless you dress for it",
    "cold": "it is cold out, so nothing plainly outdoors unless you dress for it",
}


def idea_conditions(c, now, scene=None):
    """How today is, for the ideas it offers (companion_life.suggest): low energy from
    her needs or a day she is unwell, and the weather with whether what she has on
    suits it (the same signals as "Suits the weather now"). {} when nothing is known,
    and on any fault: the ideas are a section, never the run."""
    out = {}
    try:
        if c.bars:
            import companion_needs

            needs = companion_needs.compute(c, now)
            energy = (needs.get("needs") or {}).get("energy") or {}
            unwell = any(
                row.get("kind") == "unlucky"
                and any(str(k).startswith("energy") for k in (row.get("effect") or {}))
                for row in [needs.get("luck") or {}, *(needs.get("going_on") or [])]
            )
            if energy.get("low") or unwell:
                out["low_energy"] = True
    except Exception:  # noqa: BLE001 -- unknown energy offers as before
        out = {}
    try:
        import companion_lifestyle as lifestyle
        import companion_presence

        weather = lifestyle._weather_now(c, now)
        if not weather:
            return out
        feels, wet = weather
        cold = feels <= lifestyle.COLD_C
        out.update(wet=bool(wet), cold=cold, cool=feels <= lifestyle.COOL_C)
        scene = scene or companion_presence.current(c)
        worn = " ".join(
            lifestyle._text_of(i if isinstance(i, dict) else {"id": i})
            for i in ((scene or {}).get("state") or {}).get("outfit") or []
        )
        warm = bool(lifestyle.WARM.search(worn)) and not (
            cold and lifestyle.SUMMER.search(worn)
        )
        out["dressed"] = (not cold or warm) and (
            not wet or bool(lifestyle.RAIN.search(worn))
        )
    except Exception:  # noqa: BLE001 -- unknown weather offers as before
        return {k: v for k, v in out.items() if k == "low_energy"}
    return out


def _drifting(life, person, now):
    try:
        return life.drifting(person, now.date())
    except Exception:  # noqa: BLE001
        return False


def friends_block(c, now, job=None):
    """Their side: someone reaching out, a plan that fell through, untold news."""
    try:
        import companion_life

        return "\n".join(companion_life.friends_lines(c, now, job))
    except Exception:  # noqa: BLE001 -- a line, never the run
        return ""


STUCK_SLEEP_HOURS = 10
DAYTIME_SLEEP_HOURS = 3


def overdue(c, state, now):
    """'' while the current moment is within its length, else the hours it has run over.

    Nothing else in the fingerprint moves while she stays put, so a shower recorded
    mid-morning could still be running when the six-hour bucket turned at noon. The
    mark changes once when the moment runs long and once an hour after, so a run gets
    to decide whether she is still at it.
    """
    try:
        began = dt.datetime.fromisoformat(str(state.get("started_at")))
    except (TypeError, ValueError):
        return ""
    if began.tzinfo is None:
        began = began.replace(tzinfo=_tz(c))
    import companion_day
    import companion_presence

    try:
        closet = companion_presence.wardrobe(c)["items"]
    except (OSError, ValueError):
        closet = ()
    limit = dt.timedelta(minutes=companion_day.expected_minutes(state, closet))
    over = now - began - limit
    if over < dt.timedelta(0):
        return ""
    return str(int(over.total_seconds() // 3600))


def routine_mark(c, now):
    """The fingerprint line for the routine anchors active now: it changes when one
    starts or ends, so a run gets to decide whether she goes."""
    try:
        import companion_life

        active = companion_life.routine(c.life, now.astimezone(_tz(c)), c.agent).get(
            "active_suggestions", []
        )
    except (OSError, ValueError, TypeError):
        return "routine unknown"
    names = sorted(str(x.get("id") or x.get("activity") or "") for x in active)
    return "routine now: " + (", ".join(names) or "nothing scheduled")


def running_long(hours):
    """The fingerprint line for `overdue`, worded for the run it wakes."""
    if hours == "":
        return "running long: no"
    return (
        "running long: your current moment has gone past its usual length "
        f"(over by {int(hours)}h or more); decide what you are doing now and record it"
    )


def _digest(*parts):
    return hashlib.sha256("␟".join(str(p) for p in parts).encode("utf-8")).hexdigest()[
        :16
    ]


def fingerprint(c, now=None):
    """Stable bytes. Identical output means Hermes suppresses the run."""
    import companion_loops
    import companion_presence
    import companion_dispatch
    import companion_sleep

    now = now or dt.datetime.now(_tz(c))
    scene = companion_presence.current(c)
    state = scene["state"] if scene else {}
    # The declared night when wind-down wrote one, the quiet-hours clock otherwise.
    night = companion_sleep.status(c, now)
    quiet = bool(night.get("asleep"))
    awake = quiet and companion_dispatch.recently_active(c, now, minutes=30)
    if quiet and not awake:
        # Quiet hours are a CLOCK, not a claim about what I am doing. Suppress the run unless the
        # episode genuinely moved, or the gate drafts the agent once per tick until 08:00.
        #
        # The mark must come from a CODE-OWNED field, never from prose. `location`, `mood`, `wants`,
        # `visual` and even `activity` are all re-authored every tick, so any digest of them moves
        # while nothing changes: hashing (activity, location) woke on the sleep case, then hashing
        # activity alone woke again the moment the wording went from "finishing the coffee at the
        # kitchen table" to "..., plate cleared". Two fixes, same mistake -- I kept moving the drift
        # one field over instead of leaving the prose behind.
        #
        # `started_at` is written by companion_presence on an actual transition and is untouched by
        # rewording, so it moves exactly when the scene does -- which is the only question the gate
        # is asking. An asleep scene needs no special case: staying asleep leaves started_at alone.
        #
        # A declared night makes the mark stable by construction: the window was written
        # down before it began, so it does not move as the night wears on.
        mark = state.get("started_at") or "static"
        # A scene that says "asleep" with no declared end is only ever ended by a run, and a run
        # is exactly what this frozen fingerprint suppresses. One missed wake-up (a failed
        # morning job, a model that could not satisfy the scene rules) then left her asleep for
        # the rest of the day, every tick silently skipped. Past a night's length the gate opens
        # once an hour, so something gets to decide whether she is still asleep.
        if night.get("source") == "presence":
            try:
                slept = now - dt.datetime.fromisoformat(str(state.get("started_at")))
            except (TypeError, ValueError):
                slept = None
            import companion_outreach

            # A night is long; an afternoon nap is not. Outside quiet hours the same flag
            # is suspect after three hours, which is how a flag left on under "cooking
            # dinner" gets looked at the same evening instead of around dawn.
            limit = (
                STUCK_SLEEP_HOURS
                if companion_outreach.in_quiet_hours(c, now)
                else DAYTIME_SLEEP_HOURS
            )
            if slept is not None and slept >= dt.timedelta(hours=limit):
                mark += f"#overslept-{int(slept.total_seconds() // 3600)}"
        return f"sleep {night.get('source')} until={night.get('until')} scene={_digest(mark)}\n"
    # A callback becoming due, or a loop the conversation added, edited or closed,
    # deserves a look. The clock and update timestamp alone do not, and neither does a
    # loop her own routines just wrote (companion_loops.gate_view): each due edge wakes
    # once, and a routine's own bookkeeping no longer wakes the next routine.
    loop_view, due_today = companion_loops.gate_view(c, now)
    # What is waiting NOW, from the fold. Counting raw rows counted every message ever
    # queued -- decisions are separate rows -- so the number only ever grew, and a
    # message that was sent or held back never changed the fingerprint.
    try:
        import companion_outbox

        queued = len(companion_outbox.waiting(c, now))
    except (OSError, ValueError):
        queued = -1
    bucket = now.strftime("%Y-%m-%d") + f"#{now.hour//BUCKET_HOURS}"
    try:
        import companion_missions

        open_missions = [m["id"] for m in companion_missions.missions(c, "open", now)]
    except (OSError, ValueError, ImportError):
        open_missions = []
    import companion_day

    deadlines = [
        (
            item["id"],
            now
            >= companion_day.timestamp(item["starts_at"])
            - dt.timedelta(minutes=item["buffer_minutes"]),
            now >= companion_day.timestamp(item["ends_at"]),
        )
        for item in state.get("commitments", [])
        if item["status"] == "planned"
    ]
    commitment_marks = [
        (
            item["id"],
            item["status"],
            item["starts_at"],
            item["ends_at"],
            item["buffer_minutes"],
        )
        for item in state.get("commitments", [])
    ]
    # Ambient senses are deliberately not digested: the senses job rewrites them every 15
    # minutes and weather moves on almost every read. The bucket line guarantees a periodic run.
    import companion_viewing
    import companion_perspectives
    import companion_arcs

    project_marks = [
        (
            arc["id"],
            arc.get("next_action", ""),
            arc.get("obstacle", ""),
            tuple(
                (
                    beat.get("on", ""),
                    beat.get("result_type", ""),
                    beat.get("result", ""),
                )
                for beat in arc.get("beats", [])[-2:]
            ),
        )
        for arc in companion_arcs.active(c)
    ]

    rows = [
        f"bucket {bucket}",
        f"shared {companion_viewing.fingerprint(c, now)}",
        # Code-owned commitment fields only. `next` and each commitment's title/reason are prose
        # the pulse rewrites every tick, so hashing them opened the gate on nearly every run.
        f"day {_digest(commitment_marks,deadlines)}",
        f"missions {len(open_missions)} {_digest(*open_missions)}",
        # Only a real transition or confirmation change opens the awake gate;
        # rewording an activity or mood does not create a new event. A transition her
        # own routines made is not news to the next routine either: Hermes keeps the
        # mark from BEFORE each run, so it read as a change on the next tick and pulse
        # and autonomy kept waking each other (#4). `unscheduled_since` moves only when
        # the conversation or code moves the scene (companion_day.evolve).
        f"scene {_digest(state.get('unscheduled_since') or state.get('started_at') or 'static',state.get('confirmed',True))}",
        # Her routine's own times. Nothing else moves while she stays put, so the walk
        # her day holds at ten never got a run to take it; the next came at noon, and
        # the days settled into reading at home.
        routine_mark(c, now),
        # Shown to the woken run as the reason it woke. "overdue 0 -> 1" read to it as a
        # system metric, and it answered [SILENT] with the shower still running.
        running_long(overdue(c, state, now)),
        f"loops {len(loop_view)} {_digest(loop_view, due_today)}",
        f"asks {_digest(*_ask_marks(c, now))}",
        f"self-development {companion_perspectives.fingerprint(c, now)}",
        f"projects {len(project_marks)} {_digest(*project_marks)}",
        f"queued {queued}",
    ]
    return "\n".join(rows) + "\n"


def _ask_marks(c, now):
    try:
        import companion_asks

        return companion_asks.marks(c, now)
    except (OSError, ValueError):
        return []


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home", type=pathlib.Path)
    p.add_argument(
        "mode", choices=["preread", "fingerprint"], nargs="?", default="preread"
    )
    p.add_argument("--job", default="", help="the job it is for (lighter for some)")
    a = p.parse_args()
    c = cc.load(a.home)
    sys.stdout.write(
        preread(c, job=a.job or None) if a.mode == "preread" else fingerprint(c)
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        # A pre-read that fails must not take the job down with it: the model can
        # still read its own files, it just costs more.
        print(
            f"[Pre-read unavailable: {e}. Read your state with companion_presence.py show.]"
        )
