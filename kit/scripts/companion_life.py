#!/usr/bin/env python3
"""Append-only imagined-life ledger. Schedules are suggestions, never evidence.

Config-driven: paths and names come from companion_config, so this file contains
no agent name, no human name, and no absolute path.
"""

from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import random
import re
import sys
from zoneinfo import ZoneInfo
from companion_platform import file_lock, atomic_write

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc

STATUSES = ("planned", "in_progress", "completed", "skipped")


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def read_events(root, day=None, limit=20, tz=None):
    """Daily files make today cheap; older history is requested explicitly."""
    tz = tz or ZoneInfo("UTC")
    day = day or dt.datetime.now(tz).date().isoformat()
    dt.date.fromisoformat(day)
    events = []
    try:
        with (pathlib.Path(root) / "episodes" / f"{day}.jsonl").open(
            encoding="utf-8"
        ) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("kind") == "imagined_episode":
                    events.append(row)
    except FileNotFoundError:
        pass
    return events[-limit:] if limit else events


def history_page(root, day, offset=0, limit=8, compact=False, tz=None):
    """Page chronologically without hiding earlier episodes behind the latest N."""
    if offset < 0 or not 1 <= limit <= 200:
        raise ValueError("offset must be nonnegative; limit must be 1–200")
    rows = read_events(root, day, limit=0, tz=tz)
    selected = rows[offset : offset + limit]
    if compact:
        selected = [
            {
                "id": r["id"],
                "recorded_at": r["recorded_at"],
                "activity": r["activity"],
                "status": r["status"],
                "text": r["text"][:400],
                "text_truncated": len(r["text"]) > 400,
                "location": r.get("state", {}).get("location"),
                "mood": r.get("state", {}).get("mood"),
                "confirmed": r.get("state", {}).get("confirmed", True),
                "outfit": [x["id"] for x in r.get("state", {}).get("outfit", [])],
                "care": r.get("state", {}).get("care", []),
            }
            for r in selected
        ]
    end = offset + len(selected)
    return {
        "kind": "imagined_history",
        "day": day,
        "total": len(rows),
        "offset": offset,
        "next_offset": end if end < len(rows) else None,
        "episodes": selected,
        "detail": (
            "For full records, repeat this offset/limit without --compact."
            if compact
            else ""
        ),
    }


def history_digest(root, day, offset=0, tz=None):
    """Mechanical excerpts of a whole day, bounded before tool-output spillover."""
    if offset < 0:
        raise ValueError("offset must be nonnegative")
    rows = read_events(root, day, limit=0, tz=tz)
    entries = []
    used = 0
    for index, row in enumerate(rows[offset : offset + 64], offset):
        state = row.get("state", {})
        excerpt = {
            "offset": index,
            "time": row["recorded_at"][11:16],
            "activity": row["activity"][:80],
            "mood": str(state.get("mood", ""))[:80],
            "text_excerpt": row["text"][:120],
            "confirmed": state.get("confirmed", True),
        }
        prior = rows[index - 1].get("state", {}) if index else {}
        if state.get("outfit") != prior.get("outfit"):
            excerpt["outfit"] = [item["id"] for item in state.get("outfit", [])]
        if state.get("care"):
            excerpt["care_excerpt"] = "; ".join(state["care"])[:160]
        size = len(json.dumps(excerpt, ensure_ascii=False)) + 80
        if entries and used + size > 22000:
            break
        entries.append(excerpt)
        used += size
    end = offset + len(entries)
    return {
        "kind": "imagined_history_digest",
        "day": day,
        "total": len(rows),
        "offset": offset,
        "next_offset": end if end < len(rows) else None,
        "episodes": entries,
        "detail": "These are shortened excerpts, not a new summary or evidence of human exchanges. "
        "For a full episode use history --day "
        + day
        + " --offset <its offset> --limit 1.",
    }


CUSTOM_THEME = "custom"


def themes(root):
    """The day-shapes this companion actually has, plus the open one.

    A theme is not a label on a plan: it replaces the whole day's anchors with a
    scripted set, so a wrong one rewrites her day. The valid names are hers, not
    a constant, which is why they are read rather than assumed.
    """
    root = pathlib.Path(root)
    try:
        catalog = json.loads((root / "routine.json").read_text(encoding="utf-8")).get(
            "routines_catalog", {}
        )
    except (OSError, ValueError):
        catalog = {}
    return [CUSTOM_THEME] + sorted(k for k in catalog if isinstance(k, str))


# --- people ----------------------------------------------------------------
#
# `recurring_cast` has been in the routine file since the beginning, and the
# guidance has always told a companion to "develop recurring fictional friends
# gradually". Nothing ever wrote one, so every companion had an empty world: no
# one to meet, no one to cook for, nothing to come back to. Ideas give her
# things to do; a cast gives her people to do them with, which is the difference
# between varied and alive.
#
# Seeded, then hers. Someone she sees weekly should be mid-conversation rather
# than reintroduced, so a last-seen date is kept per person, by id.
CAST_FILE = "cast.json"


def _seed_cast():
    path = (
        pathlib.Path(__file__).resolve().parent.parent
        / "personas"
        / "recurring_cast.json"
    )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data


# Setup now writes people of her own into the routine (`recurring_cast`), and she
# adds more herself. The shared seed list is a stopgap for a life that has nobody
# yet: every companion on a machine got the same eight names and, on a live
# install, not one of them ever came up. So it is offered only until she has
# people of her own, a few at a time and a different few per companion, and a
# seed she actually spent time with stays.
CADENCES = ("weekly", "fortnightly", "monthly")
OWN_ENOUGH = 3
SEEDS_OFFERED = 4
MAX_WITH = 8


def _routine_cast(root):
    """The people written into her routine at setup: hers from the start."""
    try:
        data = json.loads((pathlib.Path(root) / "routine.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("recurring_cast") if isinstance(data, dict) else None
    out = []
    for row in rows or []:
        if not isinstance(row, dict) or not str(row.get("name") or "").strip():
            continue
        name = str(row["name"]).strip()[:80]
        out.append(
            {
                "id": str(row.get("id") or "").strip()
                or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32],
                "name": name,
                "relation": str(row.get("relation") or row.get("who") or "friend")[
                    :300
                ],
                "note": str(row.get("standing") or row.get("note") or "")[:300],
                # Someone she wrote into her week at setup is someone she sees weekly.
                "cadence": (
                    row["cadence"] if row.get("cadence") in CADENCES else "weekly"
                ),
                "own": True,
            }
        )
    return out


def _offered_seeds(root, seeds):
    """A few seeded people, a different few for each companion's life folder."""
    key = str(pathlib.Path(root).resolve())
    ranked = sorted(
        seeds, key=lambda x: hashlib.sha256((key + "|" + x["id"]).encode()).digest()
    )
    return ranked[:SEEDS_OFFERED]


def cast(root):
    """Everyone in her life: her own people (from setup and the ones she added),
    plus a few seeded ones while she has fewer than OWN_ENOUGH of her own."""
    root = pathlib.Path(root)
    own = _cast_file(root)
    seen = own["last_seen"]
    spoke = own["last_contact"]
    news = own.get("news") if isinstance(own.get("news"), dict) else {}
    removed = set(own["removed"])
    people = {x["id"]: x for x in _routine_cast(root)}
    for row in own["added"]:
        if isinstance(row, dict) and row.get("id"):
            people[row["id"]] = {**row, "hers": True, "own": True}
    seeds = [
        x for x in _seed_cast().get("cast", []) if isinstance(x, dict) and x.get("id")
    ]
    # A seeded person she has spent time with, or talked to, is someone she knows
    # now: hers, and counted among her own, so strangers stop being offered.
    met = {
        x["id"]
        for x in seeds
        if x["id"] not in people and (seen.get(x["id"]) or spoke.get(x["id"]))
    }
    mine = [i for i in [*people, *met] if i not in removed]
    offered = _offered_seeds(root, seeds) if len(mine) < OWN_ENOUGH else []
    for x in seeds:
        if x["id"] not in people and (x in offered or x["id"] in met):
            people[x["id"]] = {**x, **({"own": True} if x["id"] in met else {})}
    out = []
    for ident, person in people.items():
        if ident in removed:
            continue
        person["last_seen"] = seen.get(ident)
        if spoke.get(ident):
            person["last_contact"] = spoke[ident]
        latest = (news.get(ident) or [None])[-1]
        if isinstance(latest, dict):
            person["news"] = latest
        out.append(person)
    return out


def own_people(root):
    """How many people in her life are hers rather than seeded."""
    return sum(1 for p in cast(root) if p.get("own"))


def find_people(root, names):
    """Ids for the people named (by id or name, any case); unknown names refused."""
    people = cast(root)
    by_key = {}
    for p in people:
        by_key[p["id"].casefold()] = p["id"]
        by_key[p["name"].casefold()] = p["id"]
    out = []
    for name in names:
        key = str(name or "").strip().casefold()
        if key not in by_key:
            listed = ", ".join(f'"{p["id"]}" ({p["name"]})' for p in people[:12])
            raise ValueError(
                f"nobody called {str(name)!r} is in your life yet. The people you know: "
                f"{listed or 'nobody yet'}. Someone new is added once with "
                "companion_life.py add-person, then they can be with you."
            )
        if by_key[key] not in out:
            out.append(by_key[key])
    return out


def saw_people(root, ids, day):
    """Record that she spent time with these people on `day`; writes only on change."""
    day = day.isoformat() if hasattr(day, "isoformat") else str(day)
    data = _cast_file(root)
    changed = [i for i in ids if data["last_seen"].get(i) != day]
    if not changed:
        return []
    for ident in changed:
        data["last_seen"][ident] = day
    _write_cast(root, data)
    return changed


def spoke_to(root, ids, day):
    """Record that she talked to these people on `day` without seeing them: a call,
    messages. Contact, so a friend she rang last week is not someone she has not
    been in touch with for six; writes only on change."""
    day = day.isoformat() if hasattr(day, "isoformat") else str(day)
    data = _cast_file(root)
    changed = [i for i in ids if data["last_contact"].get(i) != day]
    if not changed:
        return []
    for ident in changed:
        data["last_contact"][ident] = day
    _write_cast(root, data)
    return changed


def contacted(root, data):
    """Who a presence record says she talked to without being with them, as ids
    (`spoke_to`, by id or name). An event, not part of the scene: never carried."""
    names = data.get("spoke_to")
    if names in (None, "", []):
        return []
    if not isinstance(names, list) or len(names) > MAX_WITH:
        raise ValueError(
            f"spoke_to lists the people you talked to, by id or name (at most {MAX_WITH})"
        )
    if any(not isinstance(n, str) for n in names):
        raise ValueError("spoke_to lists people by id or name, as text")
    return find_people(root, names)


def add_news(root, ident, text, day):
    """What is going on in someone's own life, as she last heard it."""
    text = str(text or "").strip()
    if not text:
        raise ValueError("say what is new with them")
    if ident not in {p["id"] for p in cast(root)}:
        raise ValueError(f"Nobody called {ident!r} is in the cast")
    day = day.isoformat() if hasattr(day, "isoformat") else str(day)
    data = _cast_file(root)
    news = data.get("news") if isinstance(data.get("news"), dict) else {}
    rows = [r for r in news.get(ident, []) if isinstance(r, dict)]
    if rows and rows[-1].get("text") == text[:300]:
        return rows[-1]
    rows.append({"on": day, "text": text[:300]})
    news[ident] = rows[-10:]
    data["news"] = news
    _write_cast(root, data)
    return rows[-1]


def company(root, data, previous, location):
    """Who is with her in a presence record, as ids. `with` is hers to say; it
    carries forward while she stays in the same place and ends when she moves."""
    if "with" not in data:
        before = (previous or {}).get("state") or {}
        if previous and before.get("location") == location:
            return list(before.get("with") or [])
        return []
    names = data["with"]
    if not isinstance(names, list) or len(names) > MAX_WITH:
        raise ValueError(
            f"with lists the people you are with right now, by id or name (at most {MAX_WITH})"
        )
    if any(not isinstance(n, str) for n in names):
        raise ValueError("with lists people by id or name, as text")
    return find_people(root, names)


def _write_cast(root, data):
    atomic_write(
        pathlib.Path(root) / CAST_FILE,
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    )
    return data


def _cast_file(root):
    try:
        data = json.loads((pathlib.Path(root) / CAST_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("added", [])
    data.setdefault("removed", [])
    data.setdefault("last_seen", {})
    if not isinstance(data.get("last_contact"), dict):
        data["last_contact"] = {}
    return data


def add_person(root, person):
    """Someone she met herself. They join the cast and recur like anyone else."""
    name = str(person.get("name") or "").strip()
    if not name:
        raise ValueError("A person needs a name")
    ident = (
        str(person.get("id") or "").strip()
        or "her-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32]
    )
    data = _cast_file(root)
    data["added"] = [x for x in data["added"] if x.get("id") != ident]
    data["added"].append(
        {
            "id": ident,
            "name": name[:80],
            "relation": str(person.get("relation") or "friend")[:120],
            "met": str(person.get("met") or "")[:300],
            "traits": [str(t)[:32] for t in (person.get("traits") or [])][:6],
            "together": [str(t)[:80] for t in (person.get("together") or [])][:6],
            "cadence": person.get("cadence", "fortnightly"),
            "note": str(person.get("note") or "")[:300],
        }
    )
    data["removed"] = [x for x in data["removed"] if x != ident]
    _write_cast(root, data)
    return data["added"][-1]


def saw_person(root, ident, day=None):
    """Record that she spent time with someone, so the next meeting has a gap behind it."""
    day = day or dt.date.today().isoformat()
    dt.date.fromisoformat(day)
    if ident not in {p["id"] for p in cast(root)}:
        raise ValueError(f"Nobody called {ident!r} is in the cast")
    data = _cast_file(root)
    data["last_seen"][ident] = day
    _write_cast(root, data)
    return {"id": ident, "last_seen": day}


def drop_person(root, ident):
    """Take someone out of her life. Reversible by editing cast.json."""
    data = _cast_file(root)
    if ident not in data["removed"]:
        data["removed"].append(str(ident)[:80])
    data["added"] = [x for x in data["added"] if x.get("id") != ident]
    _write_cast(root, data)
    return {"removed": data["removed"]}


def people_due(root, day=None, count=3):
    """Who she has not seen in a while, longest gap first.

    Cadence is a rhythm rather than a rule: it decides who surfaces, never that
    a meeting happened. Nobody is 'overdue' in a way she owes anything about.
    """
    day = day or dt.date.today()
    if isinstance(day, str):
        day = dt.date.fromisoformat(day)
    spacing = {"weekly": 7, "fortnightly": 14, "monthly": 30}

    def ago(value):
        try:
            return (day - dt.date.fromisoformat(str(value)[:10])).days
        except ValueError:
            return None

    rows = []
    for person in cast(root):
        want = spacing.get(person.get("cadence", "fortnightly"), 14)
        seen = person.get("last_seen")
        since_seen = ago(seen) if seen else None
        # In touch is seeing them, talking to them, or hearing their news.
        heard = [
            ago(x)
            for x in (
                seen,
                person.get("last_contact"),
                (person.get("news") or {}).get("on"),
            )
            if x
        ]
        heard = [g for g in heard if g is not None]
        if heard:
            gap = min(heard)
        elif person.get("own"):
            gap = want * 2  # hers but never seen: as available as someone long overdue
        else:
            # A seeded stranger she has never met is not someone she has lost touch with.
            rows.append(
                {
                    **person,
                    "days_since": None,
                    "due": False,
                    "unmet": True,
                    "overdue_by": 0,
                }
            )
            continue
        rows.append(
            {
                **person,
                "days_since": since_seen,
                **({"days_since_contact": gap} if heard and gap != since_seen else {}),
                "due": gap >= want,
                "overdue_by": max(0, gap - want),
            }
        )

    # How overdue relative to how often they meet: a monthly friend unseen for six
    # weeks is less pressing than a weekly one unseen for three. Her own people
    # before seeded ones when it is close.
    def pressing(row):
        want = spacing.get(row.get("cadence", "fortnightly"), 14)
        gap = row.get("days_since_contact", row["days_since"])
        gap = gap if gap is not None else (0 if row.get("unmet") else want * 2)
        return -round(min(3.0, gap / want), 1), not row.get("own"), row["name"]

    rows.sort(key=pressing)
    return rows[:count] if count else rows


# --- late diary pages --------------------------------------------------------
#
# The daily journal writes yesterday's page, once, and a provider error that
# morning (rate limits, an outage) cost the whole page: days she lived, on record,
# with nothing in her diary. They are listed here for the next daily run to write
# late, a couple at a time, from that day's own records. A day with too little on
# record is not a day to write up: nothing is backfilled.
LATE_DAYS = 14
LATE_PER_RUN = 2
LATE_MIN_RECORDS = 6
_HEADING = re.compile(r"(?m)^## (\d{4}-\d{2}-\d{2})\b")


def _diary_days(c):
    """Every day with a page, in the diary and its monthly archives."""
    days = set()
    files = [c.soul_dir / "Lifelog.md"]
    files += sorted((c.soul_dir / "continuity" / "archive").glob("Lifelog-*.md"))
    for path in files:
        try:
            days.update(_HEADING.findall(path.read_text(encoding="utf-8")))
        except OSError:
            continue
    return days


def _lived(root, day):
    """How many awake records, confirmed by a run, the day has."""
    count = 0
    for row in read_events(root, day.isoformat(), limit=0):
        state = row.get("state") or {}
        if not state.get("asleep") and state.get("confirmed", True):
            count += 1
    return count


def late_pages(c, today):
    """Days of the last fortnight (before yesterday) she lived whose page is missing,
    oldest first, at most LATE_PER_RUN: {"late": [...], "more": n}."""
    if isinstance(today, str):
        today = dt.date.fromisoformat(today)
    written = _diary_days(c)
    missing = []
    for back in range(LATE_DAYS, 1, -1):
        day = today - dt.timedelta(days=back)
        if day.isoformat() in written:
            continue
        records = _lived(c.life, day)
        if records >= LATE_MIN_RECORDS:
            missing.append({"day": day.isoformat(), "records": records})
    return {
        "late": missing[:LATE_PER_RUN],
        "more": max(0, len(missing) - LATE_PER_RUN),
        "rule": (
            "Each is a day you lived whose page was never written. Write it from that day's "
            "own records only (history --day DAY --digest), headed exactly ## DAY, its first "
            "line saying it is written late and on which day. Nothing that is not on record, "
            "and no hindsight from the days after."
            if missing
            else "No late pages: every day you lived lately has its page."
        ),
    }


# --- their side --------------------------------------------------------------
#
# Her people existed only when she went to them: nobody ever texted first, had
# news of their own, or cancelled. A friend's side is seeded like the day's luck,
# so every job asks and gets the same day: on about one day in five for someone
# she sees weekly (one in ten fortnightly, one in twenty monthly) they reach out.
# At most one person a day, so they never crowd out the human. Unanswered, it is
# still there the next day, and then it lapses without a word.
REACH_ODDS = {"weekly": 1 / 5, "fortnightly": 1 / 10, "monthly": 1 / 20}
REACH_KINDS = (
    "texted to see how you are",
    "texted with news of their own",
    "texted wanting to make a plan",
    "sent you something that made them think of you",
)
# A plan with someone, today: about one in eight falls through on their side.
CANCEL_ODDS = 1 / 8
# Out of touch for this many of their usual gaps: drifting.
DRIFT_GAPS = 3
UNTOLD_DAYS = 7


def _unit(*parts):
    raw = hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(raw[:4], "big") / 2**32


def _heard_since(person, day):
    """Whether she saw or talked to them on or after `day`."""
    for key in ("last_seen", "last_contact"):
        try:
            if dt.date.fromisoformat(str(person.get(key) or "")[:10]) >= day:
                return True
        except ValueError:
            continue
    return False


def reach_out(root, day, salt=""):
    """Someone of hers reaching out first, today or (unanswered) yesterday:
    {"id", "name", "on", "what", "days_ago"}, or None."""
    if isinstance(day, str):
        day = dt.date.fromisoformat(day)
    people = sorted(
        (p for p in cast(root) if p.get("own")), key=lambda p: str(p.get("id"))
    )
    for back in (0, 1):
        on = day - dt.timedelta(days=back)
        hits = []
        for p in people:
            odds = REACH_ODDS.get(p.get("cadence", "fortnightly"), 1 / 10)
            roll = _unit(salt, p["id"], on.isoformat(), "reach")
            if roll < odds:
                hits.append((roll, p))
        if not hits:
            continue
        _, person = min(hits, key=lambda h: h[0])
        if _heard_since(person, on):
            return None
        what = REACH_KINDS[
            int(_unit(salt, person["id"], on.isoformat(), "kind") * len(REACH_KINDS))
        ]
        return {
            "id": person["id"],
            "name": person.get("name", "someone"),
            "on": on.isoformat(),
            "what": what,
            "days_ago": back,
        }
    return None


def cancelled(root, day, salt=""):
    """Today's commitments that name someone of hers who has had to cancel."""
    if isinstance(day, str):
        day = dt.date.fromisoformat(day)
    today = WEEKDAY_NAMES[day.weekday()]
    people = [p for p in cast(root) if p.get("own") and p.get("name")]
    out = []
    for x in commitments(root):
        if x.get("day") != today:
            continue
        text = f"{x.get('activity', '')} {x.get('setting', '')}".casefold()
        for p in people:
            if not re.search(r"\b" + re.escape(p["name"].casefold()) + r"\b", text):
                continue
            if (
                _unit(salt, p["id"], day.isoformat(), x.get("id"), "cancel")
                < CANCEL_ODDS
            ):
                out.append({"id": p["id"], "name": p["name"], "plan": x})
    return out


def drifting(person, day):
    """Whether someone has been out of touch for DRIFT_GAPS of their usual gaps."""
    spacing = {"weekly": 7, "fortnightly": 14, "monthly": 30}
    want = spacing.get(person.get("cadence", "fortnightly"), 14)
    gap = person.get("days_since_contact", person.get("days_since"))
    return isinstance(gap, int) and gap >= DRIFT_GAPS * want


def friends_lines(c, now, job=None, said=None):
    """Their side of things for a run's pre-read: someone reaching out, a plan that
    fell through, and (in the runs that choose whether to write) news of a friend's
    she has not passed on to the human. A few lines at most; never raises."""
    out = []
    try:
        day = now.astimezone(_tz(c)).date()
        salt = f"{getattr(c, 'profile', '')}|{c.agent}"
        reached = reach_out(c.life, day, salt)
        if reached:
            cmd_note = (
                f"`--spoke-to {reached['id']}` on your next `transition` or `continue`"
            )
            when = "yesterday" if reached["days_ago"] else "today"
            out.append(
                f"[{reached['name']} [id={reached['id']}] {reached['what']} {when}"
                + (" and you haven't answered yet" if reached["days_ago"] else "")
                + ". What they said is yours to decide. Answering is contact: "
                + cmd_note
                + ".]"
            )
        for row in cancelled(c.life, day, salt):
            out.append(
                f"[{row['name']} had to cancel today's {row['plan'].get('activity', 'plan')}: "
                "something came up on their side. It is your commitment to update.]"
            )
    except Exception:  # noqa: BLE001 -- their side is a line, never the run
        out = []
    if job not in ("autonomy", "window"):
        return out
    try:
        untold = []
        since = now - dt.timedelta(days=UNTOLD_DAYS)
        for p in cast(c.life):
            news = p.get("news") or {}
            try:
                heard = dt.date.fromisoformat(str(news.get("on"))[:10])
            except ValueError:
                continue
            if heard < since.astimezone(_tz(c)).date():
                continue
            if said is None:
                import companion_loops

                said = [t for _, t in companion_loops._her_words(c, since, now)[0]]
            name = re.compile(r"\b" + re.escape(str(p.get("name", ""))) + r"\b", re.I)
            if not any(name.search(t) for t in said):
                untold.append(f"{p['name']} ({news['text'][:90]})")
        if untold:
            out.append(
                f"[Friend news you have not mentioned to {c.human}: "
                + "; ".join(untold[:2])
                + ".]"
            )
    except Exception:  # noqa: BLE001
        pass
    return out


# --- commitments -----------------------------------------------------------
#
# Weekly anchors are suggestions, and suggestions lose to whatever is easiest:
# on a live install her weekly plans were skipped for whatever she was already
# doing, because the short form deferred any open anchor without asking. A
# commitment is an anchor somebody expects her at -- a shift, a
# class she signed up for, a standing evening with a friend. Going is the
# default, missing one is a decision she states, and a missed one is noted in
# the day's plan.
WEEKDAY_NAMES = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def _routine_file(root):
    path = pathlib.Path(root) / "routine.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("kind") != "imagined_routine":
        raise ValueError("routine must be imagined_routine")
    return path, data


def commitments(root):
    """Her weekly commitments, as they sit in her routine."""
    try:
        _, data = _routine_file(root)
    except (OSError, ValueError):
        return []
    return [
        x
        for x in data.get("weekly", [])
        if isinstance(x, dict) and x.get("commitment") is True
    ]


def add_commitment(root, spec):
    """Somewhere she is expected each week. Replaces the anchor at the same day and
    start, so an anchor she already has becomes a commitment rather than a twin."""
    day = str(spec.get("day") or "").strip().lower()
    if day not in WEEKDAY_NAMES:
        raise ValueError(f"day must be one of {', '.join(WEEKDAY_NAMES)}")
    start, end = str(spec.get("start") or ""), str(spec.get("end") or "")
    try:
        a, b = dt.time.fromisoformat(start), dt.time.fromisoformat(end)
    except ValueError:
        raise ValueError("start and end are HH:MM")
    if b <= a:
        raise ValueError("a commitment ends after it starts")
    activity = str(spec.get("activity") or "").strip()
    if not activity:
        raise ValueError("say what the commitment is")
    path, data = _routine_file(root)
    weekly = [x for x in data.get("weekly", []) if isinstance(x, dict)]
    entry = {
        "id": "commit-"
        + re.sub(r"[^a-z0-9]+", "-", f"{day}-{start}-{activity}".lower()).strip("-")[
            :48
        ],
        "day": day,
        "start": start,
        "end": end,
        "activity": activity[:120],
        "setting": str(spec.get("setting") or "")[:160],
        "commitment": True,
    }
    if spec.get("with"):
        entry["with"] = find_people(root, spec["with"])
    kept = [x for x in weekly if not (x.get("day") == day and x.get("start") == start)]
    clash = [
        x
        for x in kept
        if x.get("day") == day
        and str(x.get("start", "")) < end
        and start < str(x.get("end", ""))
        and x.get("commitment")
    ]
    if clash:
        raise ValueError(
            f"that overlaps {clash[0].get('activity')!r}, which is already a commitment"
        )
    data["weekly"] = kept + [entry]
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return entry


def drop_commitment(root, ident):
    """She quit, or it ended: the commitment leaves her week."""
    path, data = _routine_file(root)
    weekly = [x for x in data.get("weekly", []) if isinstance(x, dict)]
    kept = [x for x in weekly if x.get("id") != ident]
    if len(kept) == len(weekly):
        raise ValueError(f"no commitment {ident!r}")
    data["weekly"] = kept
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return {"dropped": ident}


# --- ideas for a day -------------------------------------------------------
#
# The complaint this answers: she stayed home and read, every day. Not because
# she had no options, but because nothing ever pushed against the safe answer.
# Seven generic anchors, five scripted days, and a one-in-a-hundred chance of a
# detour is not a life, and enumerating three hundred whole days to fix it would
# be unmaintainable and still fixed.
#
# So: a palette of ideas rather than a catalogue of days. A handful are offered
# each evening, weighted away from whatever she has done lately and toward the
# season and the day of the week. She takes one, or refuses them and writes her
# own, which then joins the palette. What she chose is recorded by id, so
# nothing here ever has to read what she wrote about it.
IDEAS_FILE = "interests.json"
RECENT_DAYS = 45


def _seed_ideas():
    path = (
        pathlib.Path(__file__).resolve().parent.parent
        / "personas"
        / "activity_ideas.json"
    )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x for x in data.get("ideas", []) if isinstance(x, dict) and x.get("id")]


def interests(root):
    """Her own layer over the shipped palette: what she added, chose, or ruled out."""
    root = pathlib.Path(root)
    try:
        data = json.loads((root / IDEAS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {
        "added": [
            x for x in data.get("added", []) if isinstance(x, dict) and x.get("id")
        ],
        "chosen": [
            x for x in data.get("chosen", []) if isinstance(x, dict) and x.get("id")
        ],
        "declined": [x for x in data.get("declined", []) if isinstance(x, str)],
    }


def _write_interests(root, data):
    atomic_write(
        pathlib.Path(root) / IDEAS_FILE,
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    )
    return data


def add_idea(root, idea):
    """Something she thought of herself, kept so it can come round again."""
    ident = str(idea.get("id") or "").strip()
    title = str(idea.get("title") or "").strip()
    if not title:
        raise ValueError("An idea needs a title")
    if not ident:
        ident = "her-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    data = interests(root)
    data["added"] = [x for x in data["added"] if x["id"] != ident]
    data["added"].append(
        {
            "id": ident,
            "title": title[:160],
            "tags": [str(t)[:24] for t in (idea.get("tags") or [])][:6],
            "season": idea.get("season", "any"),
            "energy": idea.get("energy", "medium"),
            "cost": idea.get("cost", "low"),
            "social": idea.get("social", "solo"),
            "setting": idea.get("setting", "local"),
            "hours": idea.get("hours", 2),
            "note": str(idea.get("note") or "")[:300],
            # When the note was written: a note left for one morning read as a standing
            # order for weeks, because nothing said how old it was (companion_preread).
            **(
                {"noted_on": str(idea["noted_on"])[:10]} if idea.get("noted_on") else {}
            ),
            "hers": True,
        }
    )
    _write_interests(root, data)
    return data["added"][-1]


def record_choice(root, ids, day=None):
    """What she picked, by id. Recency is a fact about ids, never about wording."""
    day = day or dt.date.today().isoformat()
    dt.date.fromisoformat(day)
    data = interests(root)
    known = {x["id"] for x in palette(root)}
    for ident in ([ids] if isinstance(ids, str) else list(ids or [])):
        ident = str(ident)
        if ident not in known:
            raise ValueError(f"Unknown idea {ident!r}")
        data["chosen"] = [
            x for x in data["chosen"] if not (x["id"] == ident and x.get("day") == day)
        ]
        data["chosen"].append({"id": ident, "day": day})
    data["chosen"] = data["chosen"][-400:]
    _write_interests(root, data)
    return data["chosen"][-1] if data["chosen"] else None


def decline_idea(root, ident):
    """Something she does not want offered again. Her call, and reversible."""
    data = interests(root)
    if ident not in data["declined"]:
        data["declined"].append(str(ident)[:80])
    _write_interests(root, data)
    return data["declined"]


# A note that closes one of her own ideas: it is finished, not something to offer again.
CLOSED_NOTE = ("closed", "finished", "done", "abandoned", "dropped", "let go")


def closed(idea):
    """Whether her note on an idea of her own says it is over."""
    note = " ".join(str((idea or {}).get("note") or "").split()).casefold()
    return note.startswith(CLOSED_NOTE)


def palette(root):
    """Every idea available to her: the shipped seeds plus her own, hers winning; one
    she has closed is not offered again (adding it anew reopens it)."""
    own = [x for x in interests(root)["added"] if not closed(x)]
    rows = {x["id"]: x for x in _seed_ideas()}
    rows.update({x["id"]: x for x in own})
    return list(rows.values())


def season_of(day):
    return {
        3: "spring",
        4: "spring",
        5: "spring",
        6: "summer",
        7: "summer",
        8: "summer",
        9: "autumn",
        10: "autumn",
        11: "autumn",
        12: "winter",
        1: "winter",
        2: "winter",
    }[day.month]


# How today is, when the caller knows it (companion_preread.idea_conditions): every
# idea carries its effort and where it happens, and none of it was read, so an
# effortful outing could be offered on a sick day and a long walk in the rain. Low
# energy leaves out the effortful ideas and favours the easy ones; rain or cold
# leaves out plain outdoor ones unless she is dressed for it, keeping those made for
# the weather.
OUTDOOR_SETTINGS = frozenset({"outdoors", "nature", "water"})
OUTDOOR_TAGS = frozenset({"outdoors", "walking", "water"})
WEATHER_MADE = re.compile(
    r"\b(bad weather|whatever the weather|properly dressed|wrapped up|frost\w*|"
    r"cold|snow\w*|rain\w*|winter)\b",
    re.I,
)


def _fits(idea, conditions):
    """The weight today gives an idea: 0 when it does not fit at all."""
    tags = {str(t) for t in (idea.get("tags") or [])}
    setting = str(idea.get("setting") or "")
    effort = str(idea.get("energy") or "medium")
    told = " ".join(
        [str(idea.get(k) or "") for k in ("id", "title", "note")] + sorted(tags)
    ).replace("-", " ")
    wet, cold = bool(conditions.get("wet")), bool(conditions.get("cold"))
    made = bool(WEATHER_MADE.search(told)) or (
        str(idea.get("season")) == "winter" and not wet
    )
    weight = 1.0
    if conditions.get("low_energy"):
        weight *= {"high": 0.0, "medium": 0.35, "low": 1.5}.get(effort, 1.0)
    outdoor = setting in OUTDOOR_SETTINGS or bool(tags & OUTDOOR_TAGS)
    if outdoor and (wet or cold) and not conditions.get("dressed") and not made:
        weight = 0.0
    if setting == "water" and conditions.get("cool") and not made:
        weight = 0.0
    return weight


def suggest(root, day=None, count=6, now=None, season="", conditions=None):
    """A few ideas for a given day, weighted away from what she has just done, and
    fitted to how today is when `conditions` says ({low_energy, wet, cold, cool,
    dressed}; see _fits).

    Deterministic for a given companion and date, so the evening's suggestions do
    not reshuffle if anything asks twice.
    """
    conditions = conditions if isinstance(conditions, dict) else {}
    day = day or dt.date.today()
    if isinstance(day, str):
        day = dt.date.fromisoformat(day)
    data = interests(root)
    declined = set(data["declined"])
    last_done = {}
    for row in data["chosen"]:
        try:
            chosen_on = dt.date.fromisoformat(row["day"])
        except (ValueError, KeyError, TypeError):
            continue
        if row["id"] not in last_done or chosen_on > last_done[row["id"]]:
            last_done[row["id"]] = chosen_on
    # "" means the caller did not say; None means it asked and the answer is "unknown"
    # (near the equator, or no way to tell the hemisphere), which weights no idea by season.
    if season == "":
        season = season_of(day)
    weekend = day.weekday() >= 5
    scored = []
    for idea in palette(root):
        if idea["id"] in declined:
            continue
        weight = 1.0
        # Recently chosen things fade out and come back, rather than being
        # banned: repeating something she liked a month ago is a life, and
        # repeating it three days running is a rut.
        done = last_done.get(idea["id"])
        if done is not None:
            age = (day - done).days
            if age < 0:
                continue
            if age < RECENT_DAYS:
                weight *= max(0.02, age / RECENT_DAYS)
        wants = idea.get("season", "any")
        if season is not None and wants not in ("any", season):
            weight *= 0.25
        # A day out needs a day to put it in.
        if float(idea.get("hours", 2)) >= 5 and not weekend:
            weight *= 0.3
        if idea.get("hers"):
            weight *= 1.4
        if done is None:
            weight *= 1.25
        if conditions:
            weight *= _fits(idea, conditions)
            if weight <= 0:
                continue
        scored.append((idea, weight))
    if not scored:
        return {
            "day": day.isoformat(),
            "season": season,
            "suggestions": [],
            "note": "No ideas available; add some with add-idea.",
        }
    rng = random.Random(f"{root}|{day.isoformat()}")
    picks = []
    pool = list(scored)
    for _ in range(min(count, len(pool))):
        total = sum(w for _, w in pool)
        if total <= 0:
            break
        roll = rng.random() * total
        for index, (idea, weight) in enumerate(pool):
            roll -= weight
            if roll <= 0:
                break
        selected = pool.pop(index)[0]
        picks.append(selected)
        # Diversify invitations within a day without banning a loved hobby.
        tags = set(selected.get("tags") or [])
        pool = [
            (idea, weight * (0.4 if tags.intersection(idea.get("tags") or []) else 1.0))
            for idea, weight in pool
        ]
    fitted = []
    if conditions.get("low_energy"):
        fitted.append("low energy")
    if (conditions.get("wet") or conditions.get("cold")) and not conditions.get(
        "dressed"
    ):
        fitted.append("wet" if conditions.get("wet") else "cold")
    return {
        "day": day.isoformat(),
        "season": season,
        "weekend": weekend,
        **({"fitted": fitted} if fitted else {}),
        "suggestions": [
            {
                "id": x["id"],
                "title": x["title"],
                "tags": x.get("tags", []),
                "setting": x.get("setting"),
                "social": x.get("social"),
                "hours": x.get("hours"),
                "note": x.get("note", ""),
                "last_done": (
                    last_done[x["id"]].isoformat() if x["id"] in last_done else None
                ),
            }
            for x in picks
        ],
        "note": (
            "Invitations, not obligations. Take one, combine two, or ignore them all and "
            "record what you would rather do with add-idea."
        ),
    }


def save_laid_out(root, day, items):
    """The clothes set out for a particular day.

    The only part of the old `tomorrow.json` that is not a plan: what she hung on
    the back of the door. It keeps its own small file so the plan stays a
    timeline and nothing else.
    """
    root = pathlib.Path(root)
    day = day.isoformat() if hasattr(day, "isoformat") else str(day)
    dt.date.fromisoformat(day)
    data = {"date": day, "items": [str(i)[:80] for i in (items or [])][:20]}
    atomic_write(
        root / "laid-out.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )
    return data


def laid_out(root, day=None):
    """What was set out, if it was set out for the day being asked about."""
    root = pathlib.Path(root)
    try:
        data = json.loads((root / "laid-out.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    if day is not None:
        want = day.isoformat() if hasattr(day, "isoformat") else str(day)
        if data.get("date") != want:
            return []
    return [str(i) for i in (data.get("items") or [])]


def _checked_tomorrow_plan(root, plan):
    """Validate what she means to do tomorrow before changing either store.

    The theme has to be a name she chose from her own catalog. It used to be
    guessed from the wording of her intention by substring -- 'beach' in the
    sentence meant a beach day -- which read "I would rather not go to the beach"
    as a beach day, "an interest" as a rest day (it contains "rest"), and a
    workshop as a shopping trip. Wording may refuse a plan and ask for a better
    one; it may never decide what the plan is.
    """
    root = pathlib.Path(root)
    plan = dict(plan)
    intent = plan.get("intent")
    if not isinstance(intent, str) or not intent.strip():
        raise ValueError("An intended day needs an intent written as a sentence")
    plan["intent"] = intent.strip()[:300]
    theme = plan.get("theme") or CUSTOM_THEME
    known = themes(root)
    if theme not in known:
        raise ValueError(f"Unknown theme {theme!r}. Choose one of: " + ", ".join(known))
    plan["theme"] = theme
    return plan


def save_tomorrow_plan(root, plan):
    """Record a validated intention in the compatibility summary."""
    root = pathlib.Path(root)
    plan = _checked_tomorrow_plan(root, plan)
    path = root / "tomorrow.json"
    atomic_write(path, json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    return plan


# A night nobody declared ends at four, the wind-down's last slot.
NIGHT_ENDS_HOUR = 4


def life_day(c, now):
    """The day she is living at `now`, which is not always the calendar's: up past
    midnight she is still in the day she woke into, until she sleeps. Read from her
    declared night and the quiet hours (companion_needs.her_day); while she is asleep
    the night belongs to the day she went to bed on."""
    import companion_needs
    import companion_sleep

    day = companion_needs.her_day(c, now)
    if day is not None:
        return day
    night = companion_sleep.read(c, now)
    start = night["from"] if night and night["from"] <= now else now
    return (start.astimezone(_tz(c)) - dt.timedelta(hours=NIGHT_ENDS_HOUR)).date()


def planning_for(c, now):
    """The day "tomorrow" means when she plans it: the day after the one she is
    living. The calendar's tomorrow filed a plan made after midnight a day late, so
    the next day read the day before's plan."""
    return life_day(c, now) + dt.timedelta(days=1)


def read_tomorrow_plan(root, now=None, for_day=None):
    """The plan she made at her last wind-down. With `for_day`, only a plan for that
    day: the routine of today must not run tomorrow's plan, which the wind-down writes
    before midnight. Otherwise a plan for today or tomorrow."""
    root = pathlib.Path(root)
    path = root / "tomorrow.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("intent"):
            return None
        plan_date = data.get("date")
        if for_day is not None:
            if plan_date and plan_date != for_day.isoformat():
                return None
        elif now:
            today_str = now.date().isoformat()
            tomorrow_str = (now.date() + dt.timedelta(days=1)).isoformat()
            if plan_date and plan_date not in (today_str, tomorrow_str):
                return None
        return data
    except (ValueError, OSError):
        return None


def expected_day(root, day, now=None):
    """The shape the companion expects a given day to have.

    `routine` answers "what is she doing right now", which is what the prompt
    needs and no use at all for looking a week ahead. This answers the question a
    person actually asks of a calendar -- what does her Thursday look like -- so
    there is something to talk to her about before it happens.

    Nothing here is a commitment or a completed event. These are the anchors of an
    imagined life: recurring daily ones, the weekly ones that belong to that
    weekday, and, when the day is the one it was written for, whatever she
    actually intends to do instead.
    """
    root = pathlib.Path(root)
    try:
        data = json.loads((root / "routine.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {
            "day": day.isoformat(),
            "configured": False,
            "anchors": [],
            "intended_plan": None,
        }
    if data.get("kind") != "imagined_routine":
        raise ValueError("routine must be imagined_routine")
    weekday = (
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    )[day.weekday()]

    catalog = data.get("routines_catalog", {})
    source = "routine"
    plan = None
    # The plan for the day is the authority when there is one. `tomorrow.json` is
    # read only so an older install still answers while it is being migrated.
    try:
        import companion_plan

        settled = companion_plan.read_for(root, day)
    except Exception:
        settled = None
    if settled and settled.get("settled_at"):
        rows = [
            {
                "start": x["start"],
                "end": x["end"],
                "activity": x["what"],
                "setting": x.get("where", ""),
                "id": x["id"],
                "recurrence": x["kind"],
                "status": x["status"],
            }
            for x in settled["items"]
            if x.get("status") == "planned"
        ]
        plan = {
            "intent": settled.get("intent", ""),
            "theme": settled.get("theme", "custom"),
            "date": day.isoformat(),
            "items": settled["items"],
            "history": settled.get("history", [])[-10:],
        }
        source = "intended"
        if not settled["items"]:
            # A plan that says what the day is for and lists nothing keeps the
            # routine's shape: her chosen day-shape when she picked one, else the
            # weekday's anchors below.
            theme = settled.get("theme")
            rows = (
                [
                    dict(x)
                    for x in catalog[theme].get("anchors", [])
                    if isinstance(x, dict)
                ]
                if theme in catalog
                else None
            )
            if rows is None:
                source = "routine"
    else:
        plan = read_tomorrow_plan(root, now)
        if plan and plan.get("date") and plan["date"] != day.isoformat():
            plan = None
        if plan and plan.get("anchors"):
            rows = [dict(x) for x in plan["anchors"] if isinstance(x, dict)]
            source = "intended"
        elif plan and plan.get("theme") in catalog:
            rows = [
                dict(x)
                for x in catalog[plan["theme"]].get("anchors", [])
                if isinstance(x, dict)
            ]
            source = "intended"
        else:
            rows = None
    if rows is None:
        rows = [
            dict(x, recurrence="weekly")
            for x in data.get("weekly", [])
            if isinstance(x, dict) and x.get("day") == weekday
        ]
        rows += [
            dict(x, recurrence="daily")
            for x in data.get("daily", [])
            if isinstance(x, dict)
        ]

    anchors = []
    for index, row in enumerate(rows):
        start, end = str(row.get("start", "")), str(row.get("end", ""))
        try:
            dt.time.fromisoformat(start)
            dt.time.fromisoformat(end)
        except (ValueError, TypeError):
            # A hand-edited line missing a time is skipped rather than allowed to
            # take the whole day's schedule down with it.
            continue
        anchors.append(
            {
                "id": row.get("id") or f"{source}-{index}",
                "start": start,
                "end": end,
                "activity": row.get("activity", ""),
                "setting": row.get("setting", ""),
                "recurrence": row.get("recurrence", source),
                "source": source,
            }
        )
    anchors.sort(key=lambda r: r["start"])
    # What she picked, resolved to titles, so a day she chose reads as one.
    titles = {x["id"]: x for x in palette(root)}
    taken = [
        {"id": i, "title": titles[i]["title"], "tags": titles[i].get("tags", [])}
        for i in ((plan or {}).get("ideas") or [])
        if i in titles
    ]
    return {
        "day": day.isoformat(),
        "weekday": weekday,
        "configured": True,
        "source": source,
        "anchors": anchors,
        "intended_plan": plan,
        "ideas": taken,
        "preferred_rhythm": data.get("preferred_rhythm", ""),
        "note": "Anchors are the shape of an imagined day, not commitments or completed events.",
    }


def routine(root, now, agent="the companion"):
    root = pathlib.Path(root)
    try:
        data = json.loads((root / "routine.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {
            "status": "no routine configured",
            "active_suggestions": [],
            "later_today": [],
            "recurring_cast": [],
            "current_books": [],
        }
    if data.get("kind") != "imagined_routine":
        raise ValueError("routine must be imagined_routine")
    today = (
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    )[now.weekday()]
    minute = now.hour * 60 + now.minute

    def mins(value):
        """None for anything unparseable. A hand-edited routine entry missing its
        start or end used to raise straight through the context hook, taking the
        whole injection with it over one malformed line."""
        try:
            t = dt.time.fromisoformat(str(value))
        except (ValueError, TypeError):
            return None
        return t.hour * 60 + t.minute

    # Today's routine runs today's plan only: between the wind-down and midnight the
    # plan on file is already tomorrow's.
    plan = read_tomorrow_plan(root, now, for_day=now.date())
    catalog = data.get("routines_catalog", {})
    if plan and plan.get("anchors"):
        items = [
            dict(x, id=x.get("id", f"intended-{i}"))
            for i, x in enumerate(plan["anchors"])
            if isinstance(x, dict)
        ]
    elif plan and plan.get("theme") in catalog:
        chosen_anchors = catalog[plan["theme"]].get("anchors", [])
        items = [dict(x, id=f"intended-{i}") for i, x in enumerate(chosen_anchors)]
    else:
        items = [
            dict(x, id=x.get("id", f"weekly-{i}"))
            for i, x in enumerate(data.get("weekly", []))
            if isinstance(x, dict) and x.get("day") == today
        ]
        items += [
            dict(x, id=x.get("id", f"daily-{i}"))
            for i, x in enumerate(data.get("daily", []))
            if isinstance(x, dict)
        ]
    windows = [(x, mins(x.get("start")), mins(x.get("end"))) for x in items]
    malformed = [
        x.get("activity") or "(unnamed)"
        for x, a, b in windows
        if a is None or b is None
    ]
    windows = [(x, a, b) for x, a, b in windows if a is not None and b is not None]
    return {
        "kind": "suggestions_not_completed_events",
        "local_time": now.isoformat(),
        "active_suggestions": [x for x, a, b in windows if a <= minute < b],
        "later_today": [x for x, a, b in windows if a > minute],
        "earlier_today": [x for x, a, b in windows if b <= minute],
        "preferred_rhythm": data.get("preferred_rhythm", ""),
        "intended_plan": plan,
        **({"malformed_entries": malformed} if malformed else {}),
        "guidance": data.get("guidance", ""),
        "recurring_cast": data.get("recurring_cast", []),
        "current_books": data.get("current_books", []),
        "routines_catalog": catalog,
    }


def record(
    root,
    text,
    activity,
    status,
    now,
    event_id=None,
    agent="companion",
    human="the human",
    *,
    state=None,
):
    root = pathlib.Path(root)
    if now.tzinfo is None:
        raise ValueError("timezone required")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    text = (text or "").strip()
    activity = (activity or "").strip()
    if not text or len(text) > 1600 or not activity or len(activity) > 120:
        raise ValueError("episode requires a concise activity and text")
    slot = now.replace(
        minute=now.minute // 15 * 15, second=0, microsecond=0
    ).isoformat()
    # A retried pulse cannot manufacture a second episode. No backdating from the CLI.
    event_id = event_id or "pulse-" + hashlib.sha256(slot.encode()).hexdigest()[:20]
    if len(event_id) > 100 or not all(ch.isalnum() or ch in "-_." for ch in event_id):
        raise ValueError("invalid id")
    episode = {
        "id": event_id,
        "kind": "imagined_episode",
        "subject": agent,
        "recorded_at": now.isoformat(),
        "status": status,
        "activity": activity,
        "text": text,
        "provenance": f"Authored by {agent} as companion fiction; not evidence about {human} or physical events",
    }
    if state is not None:
        episode["state"] = state
    folder = root / "episodes"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{now.date().isoformat()}.jsonl"
    with file_lock((folder / ".write.lock")):
        for e in read_events(root, now.date().isoformat(), limit=0):
            if e["id"] == event_id:
                if (e["text"], e["activity"], e["status"], e.get("state")) != (
                    text,
                    activity,
                    status,
                    state,
                ):
                    raise ValueError(
                        "id already exists with different content; original retained"
                    )
                return {"written": False, "episode": e}
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(json.dumps(episode, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
    return {"written": True, "episode": episode}


def contact(c, day=None):
    """Did the human actually speak to her on this day, per the session record.

    A journal that asks the model to remember whether anyone spoke to it is
    asking the wrong thing: it will fill the silence, because filling silences
    is what it is for. The sessions table already knows. A day whose every
    session came from cron had nobody in it, and that is a fact a prompt can be
    held to rather than a judgement it has to make.
    """
    import datetime as dt

    tz = _tz(c)
    day = str(day or "") or dt.datetime.now(tz).date().isoformat()
    try:
        target = dt.date.fromisoformat(day)
    except ValueError:
        raise SystemExit("Use a date as YYYY-MM-DD")
    path = pathlib.Path(c.home) / "state.db"
    out = {
        "day": target.isoformat(),
        "human_sessions": 0,
        "sources": {},
        "titles": [],
        "evidence": str(path),
        "verdict": "no recorded contact",
    }
    if not path.is_file():
        out["verdict"] = "unknown: no session record on this host"
        return out
    import companion_transcript as transcript

    start = dt.datetime.combine(target, dt.time(), tzinfo=tz)
    end = start + dt.timedelta(days=1)

    def read(view):
        if view is None:
            return None
        seen = set()
        for record in view.forward(
            start.timestamp(), 0, end.timestamp(), end_inclusive=False
        ):
            if record.speaker != "owner" or record.source_session in seen:
                continue
            seen.add(record.source_session)
            source = record.source_kind
            out["sources"][source] = out["sources"].get(source, 0) + 1
        return len(seen)

    try:
        count = transcript.owner_evidence(c, read)
    except transcript.SourceUnavailable as exc:
        out["verdict"] = f"unknown: session record unreadable ({exc})"
        return out
    if count is None:
        out["verdict"] = "unknown: no session record on this host"
        return out
    out["human_sessions"] = count

    if out["human_sessions"]:
        out["verdict"] = "contact recorded"
    out["titles"] = out["titles"][:20]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--home",
        type=pathlib.Path,
        help="companion home (default: $COMPANION_HOME/$HERMES_HOME)",
    )
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("tick")
    s.add_parser(
        "dates", help="Local today and yesterday, portable across operating systems"
    )
    s.add_parser(
        "late-pages",
        help="Days lately you lived whose diary page is missing, a couple at a time",
    )
    ct = s.add_parser(
        "contact",
        help="Whether the human actually spoke to her on a day, from the session record",
    )
    ct.add_argument("--day", help="YYYY-MM-DD; defaults to today")
    h = s.add_parser("history")
    h.add_argument("--day")
    h.add_argument("--limit", type=int, default=20)
    h.add_argument(
        "--offset", type=int, help="Read a chronological page instead of the latest N"
    )
    h.add_argument(
        "--compact", action="store_true", help="Short, paged records for model context"
    )
    h.add_argument(
        "--digest",
        action="store_true",
        help="Bounded chronological excerpts, up to 64 per page",
    )
    r = s.add_parser("record")
    r.add_argument("--activity", required=True)
    r.add_argument("--status", choices=STATUSES, required=True)
    text_input = r.add_mutually_exclusive_group()
    text_input.add_argument("--text", help="read from stdin if omitted")
    text_input.add_argument(
        "--text-file", type=pathlib.Path, help="Read literal UTF-8 prose from a file"
    )
    r.add_argument("--id")
    pt = s.add_parser(
        "plan-tomorrow", help="Author intended routine and lay out clothes for tomorrow"
    )
    pt.add_argument("--intent", required=True, help="Loose intention for tomorrow")
    pt.add_argument(
        "--outfit", help="Comma-separated clothing IDs to lay out for tomorrow"
    )
    pt.add_argument(
        "--theme",
        default=CUSTOM_THEME,
        help="One of her routine archetypes, or custom. Names are listed by `themes`.",
    )
    pt.add_argument(
        "--anchors-file",
        type=pathlib.Path,
        help="Optional JSON file with custom anchors list",
    )
    pt.add_argument(
        "--notes", default="", help="Personal reflections or notes for tomorrow"
    )
    s.add_parser(
        "planned-tomorrow", help="Read the active intended plan and laid-out clothes"
    )
    s.add_parser("themes", help="The day-shapes available to plan with, by name")
    s.add_parser("cast", help="The people in her life, and who she has not seen lately")
    ap = s.add_parser("add-person", help="Someone she met herself, kept so they recur")
    ap.add_argument("--name", required=True)
    ap.add_argument("--relation", default="friend")
    ap.add_argument("--met", default="")
    ap.add_argument("--traits", default="")
    ap.add_argument("--together", default="")
    ap.add_argument(
        "--cadence", default="fortnightly", choices=["weekly", "fortnightly", "monthly"]
    )
    ap.add_argument("--note", default="")
    ac = s.add_parser(
        "add-commitment",
        help="Somewhere you are expected each week: a shift, a class, a standing plan",
    )
    ac.add_argument("--day", required=True)
    ac.add_argument("--start", required=True)
    ac.add_argument("--end", required=True)
    ac.add_argument("--activity", required=True)
    ac.add_argument("--setting", default="")
    ac.add_argument(
        "--with", dest="with_", default="", help="people ids, comma-separated"
    )
    dc2 = s.add_parser("drop-commitment", help="A commitment that has ended, by id")
    dc2.add_argument("--id", required=True)
    nw = s.add_parser(
        "news", help="What is going on in someone's own life, as you last heard it"
    )
    nw.add_argument("--person", required=True)
    nw.add_argument("--text", required=True)
    sp = s.add_parser("saw", help="Record spending time with someone, by id")
    sp.add_argument("--person", required=True)
    sp.add_argument("--day")
    dp = s.add_parser("drop-person", help="Take someone out of the cast")
    dp.add_argument("--person", required=True)
    sg = s.add_parser(
        "suggest", help="A few ideas for a day, weighted away from what you did lately"
    )
    sg.add_argument("--day")
    sg.add_argument("--count", type=int, default=6)
    ai = s.add_parser(
        "add-idea", help="Keep an idea of your own so it comes round again"
    )
    ai.add_argument("--title", required=True)
    ai.add_argument("--tags", default="")
    ai.add_argument(
        "--season",
        default="any",
        choices=["any", "spring", "summer", "autumn", "winter"],
    )
    ai.add_argument("--energy", default="medium", choices=["low", "medium", "high"])
    ai.add_argument("--cost", default="low", choices=["none", "low", "moderate"])
    ai.add_argument("--social", default="solo", choices=["solo", "cast", "crowd"])
    ai.add_argument(
        "--setting",
        default="local",
        choices=["home", "local", "city", "outdoors", "nature", "water"],
    )
    ai.add_argument("--hours", type=float, default=2)
    ai.add_argument("--note", default="")
    ch = s.add_parser("chose", help="Record which ideas you actually took, by id")
    ch.add_argument("--idea", action="append", required=True)
    ch.add_argument("--day")
    dc = s.add_parser(
        "decline-idea",
        help="Stop offering an idea. Reversible by editing interests.json",
    )
    dc.add_argument("--idea", required=True)
    a = p.parse_args()
    c = cc.load(a.home)
    tz = _tz(c)
    now = dt.datetime.now(tz)
    root = c.life
    if a.cmd == "contact":
        out = contact(c, getattr(a, "day", None))
    elif a.cmd == "dates":
        out = {
            "today": now.date().isoformat(),
            "yesterday": (now.date() - dt.timedelta(days=1)).isoformat(),
            "timezone": c.timezone,
        }
    elif a.cmd == "plan-tomorrow":
        target_date = planning_for(c, now).isoformat()
        outfit_list = [x.strip() for x in (a.outfit or "").split(",") if x.strip()]
        custom_anchors = []
        if a.anchors_file and a.anchors_file.exists():
            try:
                ad = json.loads(a.anchors_file.read_text(encoding="utf-8"))
                if isinstance(ad, list):
                    custom_anchors = ad
                elif isinstance(ad, dict) and "anchors" in ad:
                    custom_anchors = ad["anchors"]
            except Exception:
                pass
        plan_dict = {
            "date": target_date,
            "created_at": now.isoformat(),
            "intent": a.intent,
            "laid_out_outfit": outfit_list,
            "theme": a.theme,
            "notes": a.notes or "",
        }
        if custom_anchors:
            plan_dict["anchors"] = custom_anchors
        out = _checked_tomorrow_plan(root, plan_dict)
        # The day's plan is the store everything else writes into (a lucky day, a
        # moved walk); this evening's intention is what it is for.
        import companion_plan

        items, refused = companion_plan.from_anchors(
            custom_anchors, companion_plan.promises(c, target_date)
        )
        try:
            companion_plan.settle(
                c, target_date, out["intent"], theme=out["theme"], items=items, now=now
            )
        except ValueError as exc:
            refused.append(f"the plan was not written: {exc}")
            out = {**out, "saved": False}
        else:
            # Only publish the summary after the authoritative plan accepts it.
            # Otherwise a rejected activity could still reach ActiveContext.
            out = save_tomorrow_plan(root, out)
        if refused:
            out = {**out, "not_planned": refused}
    elif a.cmd == "planned-tomorrow":
        out = read_tomorrow_plan(root, now) or {"status": "no plan recorded yet"}
    elif a.cmd == "cast":
        out = {"cast": people_due(root, now.date(), 0)}
    elif a.cmd == "add-person":
        out = add_person(
            root,
            {
                "name": a.name,
                "relation": a.relation,
                "met": a.met,
                "traits": [t.strip() for t in a.traits.split(",") if t.strip()],
                "together": [t.strip() for t in a.together.split(",") if t.strip()],
                "cadence": a.cadence,
                "note": a.note,
            },
        )
    elif a.cmd == "saw":
        out = saw_person(root, a.person, a.day or now.date().isoformat())
    elif a.cmd == "news":
        out = add_news(root, a.person, a.text, now.date())
    elif a.cmd == "add-commitment":
        out = add_commitment(
            root,
            {
                "day": a.day,
                "start": a.start,
                "end": a.end,
                "activity": a.activity,
                "setting": a.setting,
                "with": [x.strip() for x in a.with_.split(",") if x.strip()],
            },
        )
    elif a.cmd == "drop-commitment":
        out = drop_commitment(root, a.id)
    elif a.cmd == "drop-person":
        out = drop_person(root, a.person)
    elif a.cmd == "suggest":
        import companion_sensors

        day = dt.date.fromisoformat(a.day) if a.day else now.date()
        out = suggest(
            root,
            day,
            max(1, min(20, a.count)),
            now,
            season=companion_sensors.season_for(c, day),
        )
    elif a.cmd == "add-idea":
        out = add_idea(
            root,
            {
                "title": a.title,
                "tags": [t.strip() for t in a.tags.split(",") if t.strip()],
                "season": a.season,
                "energy": a.energy,
                "cost": a.cost,
                "social": a.social,
                "setting": a.setting,
                "hours": a.hours,
                "note": a.note,
                "noted_on": now.date().isoformat() if a.note else "",
            },
        )
    elif a.cmd == "chose":
        out = record_choice(root, a.idea, a.day or now.date().isoformat())
    elif a.cmd == "decline-idea":
        out = {"declined": decline_idea(root, a.idea)}
    elif a.cmd == "themes":
        out = {
            "themes": themes(root),
            "note": "Pick the one that matches what you mean to do, or custom to keep your ordinary day.",
        }
    elif a.cmd == "tick":
        from companion_presence import current

        out = {
            "current_state": current(c),
            "routine": routine(root, now, c.agent),
            "recent_episodes": read_events(root, limit=4, tz=tz),
            "instruction": (
                "Confirm the current outfit, setting and activity through companion_presence.py. "
                "Continue unchanged scenes briefly; record meaningful transitions without sending tick messages."
            ),
        }
    elif a.cmd == "late-pages":
        out = late_pages(c, now.astimezone(_tz(c)).date())
    elif a.cmd == "history":
        if a.digest:
            out = history_digest(
                root, a.day or now.date().isoformat(), a.offset or 0, tz
            )
        elif a.compact or a.offset is not None:
            out = history_page(
                root,
                a.day or now.date().isoformat(),
                a.offset or 0,
                min(a.limit, 8) if a.compact else a.limit,
                a.compact,
                tz,
            )
        else:
            out = {
                "kind": "imagined_history",
                "day": a.day or now.date().isoformat(),
                "episodes": read_events(root, a.day, min(max(a.limit, 1), 200), tz=tz),
            }
    else:
        text = (
            a.text
            if a.text is not None
            else (
                a.text_file.read_text(encoding="utf-8")
                if a.text_file
                else sys.stdin.read(2000)
            )
        )
        out = record(root, text, a.activity, a.status, now, a.id, c.agent, c.human)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
