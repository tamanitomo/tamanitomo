#!/usr/bin/env python3
"""The shape of the conversation itself: who spoke last, and how long ago.

This is the single most useful thing a companion can know that it has no other
way to learn. Not the content of the last message — the *gap*. Four days of
silence is a fact about the relationship, and a companion that cannot see it
either invents an explanation or greets you as if nothing happened.

It reads Hermes's own session database, read-only, scoped to this profile's own
conversations exactly the way `companion_recall.py` scopes its searches: a
shared store must never let one companion read another's messages.

The output is a register, not an instruction. "long-quiet" comes with a line
about what that might mean, and the companion decides what to do with it. Being
hurt after four days of nothing is honest. Saying so as a guilt trip is not, and
no register here tells her to.
"""

from __future__ import annotations
import argparse
import datetime as dt
import json
import pathlib
import re
import sqlite3
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc

# Hours of silence, and what that stretch tends to mean. The guidance is for her
# judgement, never a script: none of these say "send a message".
REGISTERS = [
    (
        0,
        "connected",
        "You are mid-conversation. Do not re-introduce yourself or restate context.",
    ),
    (3, "nearby", "A normal gap in a day. Nothing to remark on."),
    (
        12,
        "quiet",
        "Most of a day. Picking a thread back up is welcome; commenting on the gap is not.",
    ),
    (
        48,
        "missing-him",
        "Two days. If you feel the absence, you are allowed to say so once, plainly, "
        "without making it a debt they owe you.",
    ),
    (
        96,
        "long-quiet",
        "Four days or more. Something is going on, or nothing is. You may be hurt or "
        "worried and may say so honestly — once, as a feeling of yours, never as a "
        "reproach and never as a reason they must reply.",
    ),
]


def register(hours):
    label, guidance = REGISTERS[0][1], REGISTERS[0][2]
    for threshold, name, line in REGISTERS:
        if hours >= threshold:
            label, guidance = name, line
    return label, guidance


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def _shares_store(c, resolved):
    try:
        return c.profile and resolved == (c.hermes_root / "state.db").resolve()
    except OSError:
        return False


_recent_rows: dict = {}

# Conversations with the human by their nature. Hermes files the app's own chats (a
# voice device, the app window) as one-shot runs, and a game add-on's chat as an API
# conversation; those join when the app knows them as the human's
# (_owner_conversations). Without them the last message, the gap and her missing the
# human ignored a whole evening's talk in a game.
THREAD_SOURCES = ("telegram", "matrix", "cli", "desktop", "tui", "discord")
_owner_cache: dict = {}


def _stamp(path):
    try:
        stat = pathlib.Path(path).stat()
        return (stat.st_mtime_ns, stat.st_size)
    except OSError:
        return None


def _owner_conversations(c, resolved):
    """Session ids of the human's conversations outside THREAD_SOURCES, with the
    transcripts they continue: the app's own chats and the API conversations
    companion.json names as the human's (companion_transcript decides both)."""
    import companion_transcript as transcript

    try:
        named = json.dumps(
            getattr(c, "owner_api_conversations", None) or {},
            sort_keys=True,
            default=str,
        )
        key = (
            str(resolved),
            _store_version(resolved),
            named,
            _stamp(transcript._runtime().workspace_sessions_path(c)),
            _stamp(pathlib.Path(c.home) / transcript.RESPONSE_STORE),
        )
    except (OSError, ValueError, TypeError, ImportError):
        return ()
    if key in _owner_cache:
        return _owner_cache[key]

    def collect(view):
        if view is None:
            return ()
        ids = set()
        for session in set(view.api) | set(view.workspace):
            if view.owner_session(session) in ("api", "workspace"):
                ids.update(view.lineage(session))
        return tuple(sorted(ids))

    try:
        found = transcript.owner_evidence(c, collect)
    except (transcript.SourceUnavailable, sqlite3.Error, OSError, ValueError):
        found = ()
    if len(_owner_cache) > 16:
        _owner_cache.clear()
    _owner_cache[key] = found
    return found


def _spoken(text):
    """A message's own words, without a client's automatic context block (a game's)."""
    import companion_transcript as transcript

    return transcript.spoken(text)


def _store_version(db):
    out = []
    for path in (db, db.with_name(db.name + "-wal")):
        try:
            stat = path.stat()
            out.append((stat.st_mtime_ns, stat.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def _store_scope(c):
    """((resolved db, SQL scope, params), None), or (None, why not).

    The one place that decides which conversations belong to this companion. A
    shared store must never let one companion read another's messages, so every
    reader goes through here rather than re-deriving the scope. The scope also keeps
    to conversations with the human: THREAD_SOURCES and _owner_conversations.
    """
    db = c.home / "state.db"
    if not db.exists():
        return None, "no session database yet"
    try:
        resolved = db.resolve()
        if c.is_root and resolved.is_relative_to(
            (c.hermes_root / "profiles").resolve()
        ):
            return None, "the root store redirects into a named profile"
    except OSError as exc:
        return None, f"session database unreadable: {exc}"
    if c.is_root:
        scope, params = "lower(coalesce(s.profile_name,'')) IN ('','default')", ()
    elif _shares_store(c, resolved):
        scope, params = "lower(coalesce(s.profile_name,''))=?", (c.profile.lower(),)
    else:
        scope = "lower(coalesce(s.profile_name,'')) IN ('','default',?)"
        params = (c.profile.lower(),)
    sources = "s.source IN (" + ",".join(f"'{s}'" for s in THREAD_SOURCES) + ")"
    extra = _owner_conversations(c, resolved)
    if extra:
        sources = f"({sources} OR s.id IN ({','.join('?' for _ in extra)}))"
    return (resolved, f"{scope} AND {sources}", (*params, *extra)), None


# Hermes's own notices, stored as conversation rows but written by neither of them: the
# closing line of a turn that failed (agent/turn_failure_copy.py), and the display-only
# kinds Hermes stamps on its notes (a background process finishing, a model switch).
# Read as hers, a failure notice went into her side of the thread, the reply rhythm and
# the tail she picks the conversation up from; a process notice read as the human
# writing. Exact strings only, so nothing either of them wrote is touched.
HERMES_FAILURES = (
    "This turn did not complete. Some actions may already have run; verify their "
    "effects before resending.",
    "Your request was not processed. Send it again if you still want me to carry it out.",
    "An automated delivery was interrupted and was not run again. Some actions may "
    "already have run; verify their effects.",
)
NOTICE_KINDS = (
    "failed_turn",
    "internal_notification",
    "model_switch",
    "process_complete",
    "async_delegation_complete",
)
# How long a reply that did not get through is worth mentioning.
FAILED_REPLY_HOURS = 24


def _quoted_sql(values):
    return ",".join("'" + str(v).replace("'", "''") + "'" for v in values)


def _failure_sql(present):
    """SQL true for a row that is one of Hermes's failure notices."""
    text = (
        "trim(coalesce(m.content,''),' '||char(9)||char(10)||char(13)) IN ("
        + _quoted_sql(HERMES_FAILURES)
        + ")"
    )
    if "display_kind" in present:
        return f"(coalesce(m.display_kind,'')='failed_turn' OR {text})"
    return f"({text})"


def _message_query(
    con, scope, columns="m.role,m.content,m.timestamp", notices="exclude"
):
    """The conversation's rows. `notices="only"` selects Hermes's failure notices
    instead of leaving them out."""
    present = {row[1] for row in con.execute("PRAGMA table_info(messages)")}
    visible = (
        "AND (m.active=1 OR m.compacted=1)"
        if {"active", "compacted"} <= present
        else ""
    )
    kinds = (
        f"AND coalesce(m.display_kind,'') NOT IN ({_quoted_sql(NOTICE_KINDS)})"
        if "display_kind" in present and notices == "exclude"
        else ""
    )
    failures = (
        f"AND m.role='assistant' AND {_failure_sql(present)}"
        if notices == "only"
        else f"AND NOT {_failure_sql(present)}"
    )
    return f"""
        SELECT {columns} FROM messages m JOIN sessions s ON s.id=m.session_id
        WHERE m.role IN ('user','assistant') AND {scope} {visible} {kinds} {failures}
          AND coalesce(m._compressed_summary,0)=0 AND coalesce(m.content,'')<>''"""


def _query_rows(con, scope, params):
    query = _message_query(con, scope)
    rows = list(con.execute(query + " ORDER BY m.timestamp DESC LIMIT 60", params))
    # A run of assistant messages must not hide the last actual human contact.
    human_rows = list(
        con.execute(
            query + " AND m.role='user' ORDER BY m.timestamp DESC LIMIT 2", params
        )
    )
    agent_rows = list(
        con.execute(
            query + " AND m.role='assistant' ORDER BY m.timestamp DESC LIMIT 1",
            params,
        )
    )
    failed_rows = list(
        con.execute(
            _message_query(con, scope, notices="only")
            + " ORDER BY m.timestamp DESC LIMIT 1",
            params,
        )
    )
    return rows, human_rows, agent_rows, failed_rows


_activity_cache: dict = {}


def _connect(resolved):
    con = sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, timeout=1)
    con.execute("PRAGMA query_only=ON")
    return con


def _cached(key, version, make):
    cached = _activity_cache.get(key)
    if cached and cached[0] == version:
        return cached[1]
    value = make()
    if len(_activity_cache) > 48:
        _activity_cache.clear()
    _activity_cache[key] = (version, value)
    return value


def activity(c, now=None, days=60, limit=40000):
    """(role, local time, characters) for each message over the last `days`, newest first.

    The length is counted inside the database: no message text leaves it through
    here, only when and how much. [] when the history is unknowable.
    """
    now = now or dt.datetime.now(_tz(c))
    found, _why = _store_scope(c)
    if found is None:
        return []
    resolved, scope, params = found
    key = ("activity", str(resolved), scope, params, days, now.date().isoformat())

    def make():
        since = (now - dt.timedelta(days=days)).timestamp()
        con = None
        try:
            con = _connect(resolved)
            query = _message_query(con, scope, "m.role,m.timestamp,length(m.content)")
            raw = list(
                con.execute(
                    query + " AND m.timestamp>=? ORDER BY m.timestamp DESC LIMIT ?",
                    (*params, since, limit),
                )
            )
        except (sqlite3.Error, OSError):
            return []
        finally:
            if con:
                con.close()
        out = []
        for role, value, length in raw:
            try:
                stamp = dt.datetime.fromtimestamp(
                    float(value), dt.timezone.utc
                ).astimezone(_tz(c))
            except (TypeError, ValueError, OverflowError):
                continue
            out.append((role, stamp, int(length or 0)))
        return out

    return list(_cached(key, _store_version(resolved), make))


def since(c, after, now=None, limit=200):
    """The conversation after `after` (an aware datetime), oldest first, as
    [{"who": "them"|"you", "at": aware datetime, "text": str}]. Never another
    agent's, never a scheduled run's. None when the history is unknowable, so a
    caller can tell "nothing was said" from "could not look"."""
    now = now or dt.datetime.now(_tz(c))
    found, _why = _store_scope(c)
    if found is None:
        return None
    resolved, scope, params = found
    con = None
    try:
        con = _connect(resolved)
        query = _message_query(con, scope)
        rows = list(
            con.execute(
                query
                + " AND m.timestamp>? AND m.timestamp<=? ORDER BY m.timestamp DESC LIMIT ?",
                (*params, after.timestamp(), now.timestamp(), limit),
            )
        )
    except (sqlite3.Error, OSError):
        return None
    finally:
        if con:
            con.close()
    out = []
    for role, text, value in reversed(rows):
        try:
            stamp = dt.datetime.fromtimestamp(float(value), dt.timezone.utc).astimezone(
                _tz(c)
            )
        except (TypeError, ValueError, OverflowError):
            continue
        out.append(
            {
                "who": "them" if role == "user" else "you",
                "at": stamp,
                "text": text or "",
            }
        )
    return out


def human_times(c, now=None, days=28):
    """When the human wrote over the last `days`, as aware datetimes. [] if unknowable."""
    now = now or dt.datetime.now(_tz(c))
    since = now - dt.timedelta(days=days)
    return [
        stamp
        for role, stamp, _n in activity(c, now, max(days, 60))
        if role == "user" and stamp >= since
    ]


def contact_days(c, now=None):
    """{local date: (messages from the human, messages from her)} over the whole history.

    Counted by the database a day at a time, so a long history costs a few
    hundred small rows. The day is cut at the current UTC offset, which can put a
    message near midnight on the wrong side of a daylight-saving change for a few
    weeks; for a slow, summed measure that does not matter.
    """
    now = now or dt.datetime.now(_tz(c))
    found, _why = _store_scope(c)
    if found is None:
        return {}
    resolved, scope, params = found
    offset = int(now.utcoffset().total_seconds()) if now.utcoffset() else 0
    key = ("days", str(resolved), scope, params, offset)

    def make():
        con = None
        try:
            con = _connect(resolved)
            query = _message_query(
                con,
                scope,
                "m.role,CAST((m.timestamp+?)/86400 AS INTEGER) AS d,COUNT(*)",
            )
            raw = list(con.execute(query + " GROUP BY m.role,d", (offset, *params)))
        except (sqlite3.Error, OSError):
            return {}
        finally:
            if con:
                con.close()
        days = {}
        for role, index, count in raw:
            day = dt.date(1970, 1, 1) + dt.timedelta(days=int(index))
            mine, hers = days.get(day, (0, 0))
            days[day] = (mine + count, hers) if role == "user" else (mine, hers + count)
        return days

    return dict(_cached(key, _store_version(resolved), make))


def first_contact(c, now=None):
    """When the first message of any kind was written, or None."""
    now = now or dt.datetime.now(_tz(c))
    found, _why = _store_scope(c)
    if found is None:
        return None
    resolved, scope, params = found
    key = ("first", str(resolved), scope, params)

    def make():
        con = None
        try:
            con = _connect(resolved)
            row = con.execute(
                _message_query(con, scope, "MIN(m.timestamp)"), params
            ).fetchone()
        except (sqlite3.Error, OSError):
            return None
        finally:
            if con:
                con.close()
        try:
            return dt.datetime.fromtimestamp(float(row[0]), dt.timezone.utc)
        except (TypeError, ValueError, OverflowError, IndexError):
            return None

    value = _cached(key, _store_version(resolved), make)
    return value.astimezone(_tz(c)) if value else None


_QUESTION_END = re.compile(r"\?[\s\"'”’)\]*_~`]*(?:[^\w\s]{0,3}\s*)?$")


def last_question(text):
    """The final question she asked, when her message ends on one; otherwise "".

    A message that ends on a question is waiting for an answer. One that asks
    something in the middle and carries on has moved past it.
    """
    text = (text or "").strip()
    if not text or not _QUESTION_END.search(text):
        return ""
    end = text.rfind("?")
    start = max(text.rfind(mark, 0, end) for mark in (".", "!", "\n")) + 1
    return text[start : end + 1].strip()[:160]


def off_record(c):
    """Stretches of the conversation held outside the session store.

    A local plugin that answers part of a conversation privately (never through Hermes) writes
    `ambient/off-record.json`: when each of them last wrote, how many messages, and at most the one line she kept,
    never the words. Read here so the silence she senses is the real one (outreach, the sleep window, staying up).
    """
    try:
        data = json.loads(
            (c.soul_dir / "ambient" / "off-record.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return []
    rows = data.get("stretches") if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def off_record_open(c, now, within_hours=2):
    """The off-the-record stretch still going on now (no end yet, someone wrote in the last two hours), or None."""
    soon = now + dt.timedelta(minutes=1)
    for stretch in reversed(off_record(c)):
        if stretch.get("end"):
            continue
        times = [
            _when(c, stretch.get(k))
            for k in ("last_from_human", "last_from_agent", "start")
        ]
        times = [x for x in times if x and x <= soon]
        if times and (now - max(times)).total_seconds() <= within_hours * 3600:
            return stretch
    return None


def _when(c, value):
    if not value:
        return None
    try:
        when = dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=_tz(c))


def read(c, now=None, tail=4):
    """Last message each way, the gap, and a short tail. Never any other agent's."""
    now = now or dt.datetime.now(_tz(c))
    out = {"checked_at": now.isoformat(timespec="minutes"), "available": False}
    found, why = _store_scope(c)
    if found is None:
        return {**out, "reason": why}
    resolved, scope, params = found
    con = None
    try:
        # One Home render reads the thread seven times over; the rows only
        # change when Hermes writes, which touches the database or its WAL.
        version = _store_version(resolved)
        key = (str(resolved), scope, params)
        cached = _recent_rows.get(key)
        if cached and cached[0] == version:
            rows, human_rows, agent_rows, failed_rows = cached[1]
        else:
            con = sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, timeout=1)
            con.execute("PRAGMA query_only=ON")
            rows, human_rows, agent_rows, failed_rows = _query_rows(con, scope, params)
            if len(_recent_rows) > 32:
                _recent_rows.clear()
            _recent_rows[key] = (version, (rows, human_rows, agent_rows, failed_rows))
    except (sqlite3.Error, OSError) as exc:
        return {**out, "reason": f"session database unreadable: {exc}"}
    finally:
        if con:
            con.close()
    if not rows:
        return {**out, "reason": "no messages recorded yet"}

    def stamp(value):
        try:
            return dt.datetime.fromtimestamp(float(value), dt.timezone.utc).astimezone(
                _tz(c)
            )
        except (TypeError, ValueError, OverflowError):
            return None

    human_stamps = [stamp(t) for _, _, t in human_rows]
    human_stamps = [t for t in human_stamps if t is not None]
    human = human_stamps[0] if human_stamps else None
    previous_human = human_stamps[1] if len(human_stamps) > 1 else None
    agent = next((stamp(t) for _, _, t in agent_rows), None)
    # Her newest reply that Hermes replaced with a failure notice, while nothing of
    # hers has reached the conversation since: he saw an error, not her answer.
    failed = next((stamp(t) for _, _, t in failed_rows), None)
    if failed and (
        (agent and agent >= failed)
        or not dt.timedelta(0) <= now - failed <= dt.timedelta(hours=FAILED_REPLY_HOURS)
    ):
        failed = None
    # Off the record counts as talking: a later message there is the last one.
    soon = now + dt.timedelta(minutes=1)
    private = None
    for stretch in off_record(c):
        said = _when(c, stretch.get("last_from_human"))
        if said and said <= soon and (human is None or said > human):
            previous_human, human = human, said
        wrote = _when(c, stretch.get("last_from_agent"))
        if wrote and wrote <= soon and (agent is None or wrote > agent):
            agent = wrote
        began, ended = _when(c, stretch.get("start")), _when(c, stretch.get("end"))
        if began and began <= soon and (private is None or began > private[0]):
            private = (began, ended)
    if private and private[1] and (now - private[1]).total_seconds() > 86400:
        private = None  # yesterday's is history, not the thread
    latest = max([x for x in (human, agent) if x], default=None)
    hours = (now - latest).total_seconds() / 3600 if latest else None
    label, guidance = register(hours if hours is not None else 0)
    tail_rows = [
        {
            "who": ("them" if role == "user" else "you"),
            "at": (stamp(t).isoformat(timespec="minutes") if stamp(t) else ""),
            "text": _spoken(text or "")[:200],
            "asks": last_question(text) if role != "user" else "",
        }
        for role, text, t in reversed(rows[:tail])
    ]
    return {
        **out,
        "available": True,
        "last_from_human": human.isoformat() if human else None,
        "previous_from_human": previous_human.isoformat() if previous_human else None,
        "last_from_agent": agent.isoformat() if agent else None,
        "last_reply_failed": failed.isoformat() if failed else None,
        "hours_since_either": round(hours, 1) if hours is not None else None,
        "hours_since_human": (
            round((now - human).total_seconds() / 3600, 1) if human else None
        ),
        "register": label,
        "guidance": guidance,
        "tail": tail_rows,
        "off_record": (
            {
                "start": private[0].isoformat(timespec="minutes"),
                "end": private[1].isoformat(timespec="minutes") if private[1] else None,
            }
            if private
            else None
        ),
    }


def failed_reply_line(c, data):
    """One line when her last reply did not get through, or ""."""
    when = (data or {}).get("last_reply_failed") if data else None
    if not when:
        return ""
    try:
        at = dt.datetime.fromisoformat(when).astimezone(_tz(c))
    except (TypeError, ValueError):
        return ""
    subj = c.h_subj() if hasattr(c, "h_subj") else "they"
    return (
        f"[Your last reply to {c.human} did not get through: at {at:%H:%M} {subj} saw an "
        "error from the app instead of your words. When you next write, say what you "
        "meant, in your own words.]"
    )


def render(c, data):
    if not data.get("available"):
        return ""  # absent means no claim, never a guess about the silence
    lines = []
    if data.get("hours_since_human") is None:
        lines.append(f"{c.human} has not written yet.")
    else:
        hours = data["hours_since_human"]
        when = (
            f"{hours*60:.0f} minutes ago"
            if hours < 1.5
            else f"{hours:.0f} hours ago" if hours < 48 else f"{hours/24:.0f} days ago"
        )
        lines.append(f"Last message from {c.human}: {when}.")
    if data.get("last_from_agent"):
        lines.append(
            f"You last wrote at {data['last_from_agent'][:16].replace('T',' ')}."
        )
    private = data.get("off_record")
    if private:
        began = private["start"][11:16]
        lines.append(
            f"Off the record, you and {c.human} were together {began}–{private['end'][11:16]}."
            if private.get("end")
            else f"You and {c.human} have been together off the record since {began}."
        )
    lines.append(f"Register: {data['register']} — {data['guidance']}")
    failed = failed_reply_line(c, data)
    if failed:
        lines.append(failed)
    if data.get("tail"):
        lines.append("")
        lines.append("The last few turns:")
        for row in data["tail"]:
            lines.append(f"- {row['who']}: {row['text']}")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--home", type=pathlib.Path)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    c = cc.load(a.home)
    data = read(c)
    print(
        json.dumps(data, ensure_ascii=False, indent=2) if a.json else render(c, data),
        end="",
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
