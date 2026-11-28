#!/usr/bin/env python3
"""Open loops: the threads between two people that are not finished yet.

An open loop is a thing left hanging — an interview on Thursday, a dentist
appointment, a book lent out, a fight half-resolved. Each carries a `gentle_use`
line saying how and when to raise it, because the difference between a companion
and a reminder app is that a companion knows a question can be unwelcome.

Append-only, like every other ledger here. Closing a loop appends a closing
entry; it never removes the original, so what mattered last month is still
readable next year.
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
from companion_platform import file_lock
import companion_self as slf

STATUSES = ("open", "closed", "paused")


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def path_for(c):
    return c.life / "open-loops.jsonl"


def _text(value, limit, label, required=True):
    value = (value or "").strip()
    if required and not value:
        raise ValueError(f"{label} required")
    if len(value) > limit:
        raise ValueError(f"{label} must be at most {limit} characters")
    return value


def _parse_follow_up(value, now, tz):
    if not value:
        return ""
    val = str(value).strip().lower()
    if val.startswith("+"):
        body = val[1:].strip()
        try:
            if body.endswith("h"):
                return (now + dt.timedelta(hours=float(body[:-1]))).isoformat()
            if body.endswith("m"):
                return (now + dt.timedelta(minutes=float(body[:-1]))).isoformat()
            if body.endswith("d"):
                return (now + dt.timedelta(days=float(body[:-1]))).isoformat()
        except ValueError:
            pass
    if val in ("this_evening", "evening"):
        target = now.replace(hour=19, minute=0, second=0, microsecond=0)
        if target <= now:
            target = now + dt.timedelta(hours=2)
        return target.isoformat()
    if val in ("tomorrow_morning", "morning"):
        target = (now + dt.timedelta(days=1)).replace(
            hour=9, minute=0, second=0, microsecond=0
        )
        return target.isoformat()
    if val in ("tomorrow_evening", "tomorrow"):
        target = (now + dt.timedelta(days=1)).replace(
            hour=19, minute=0, second=0, microsecond=0
        )
        return target.isoformat()
    try:
        when = dt.datetime.fromisoformat(val)
        if when.tzinfo is None:
            when = when.replace(tzinfo=tz)
        return when.isoformat()
    except ValueError:
        return ""


def add(c, entry, now):
    title = _text(entry.get("title"), 160, "title")
    follow_up = _parse_follow_up(
        entry.get("follow_up_at") or entry.get("follow_up_after"), now, _tz(c)
    )
    row = {
        "id": entry.get("id")
        or "loop-" + hashlib.sha256(title.lower().encode()).hexdigest()[:16],
        "kind": "loop",
        "title": title,
        "detail": _text(entry.get("detail"), 600, "detail", required=False),
        "gentle_use": _text(entry.get("gentle_use"), 300, "gentle_use"),
        "category": _text(
            entry.get("category", "care"), 50, "category", required=False
        ),
        "follow_up_at": follow_up,
        "status": "open",
        "recorded_at": now.isoformat(),
    }
    _mark_routine(row)
    return slf._append(path_for(c), row)


def update(c, entry, now):
    ident = _text(entry.get("id"), 120, "id")
    status = entry.get("status", "open")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    if not any(r.get("id") == ident for r in slf._read(path_for(c), kind="loop")):
        raise ValueError("unknown loop id")
    follow_up = _parse_follow_up(
        entry.get("follow_up_at") or entry.get("follow_up_after"), now, _tz(c)
    )
    row = {
        "id": ident,
        "kind": "loop_update",
        "status": status,
        "detail": _text(entry.get("detail"), 600, "detail", required=False),
        "gentle_use": _text(entry.get("gentle_use"), 300, "gentle_use", required=False),
        "category": _text(entry.get("category"), 50, "category", required=False),
        "follow_up_at": follow_up,
        "note": _text(entry.get("note"), 300, "note", required=False),
        "updated_at": now.isoformat(),
    }
    _mark_routine(row)
    return slf._append(path_for(c), row, dedupe_id=False)


def _mark_routine(row):
    """Note a row written inside one of her scheduled runs (see gate_view)."""
    from companion_platform import in_scheduled_run

    if in_scheduled_run():
        row["by"] = "routine"


def gate_view(c, now):
    """What the background gate watches: each open loop as its last change from outside
    her own scheduled runs left it, and the callbacks that have come due today.

    A routine adding, editing or closing a loop is her own work, and the next routine
    need not wake for it; Hermes keeps the gate's mark from before each run, so it used
    to (#4). A callback coming due is news whoever wrote it, and stays listed for the
    rest of that day even once a routine closes it, so the closing wakes nothing.
    Rows from before this have no author and count as outside, as they did.
    """
    state, seen, last_by = {}, {}, {}
    for r in slf._read(path_for(c)):
        ident = r.get("id")
        if r.get("kind") == "loop":
            if ident in state:
                continue
            state[ident] = dict(r)
        elif r.get("kind") == "loop_update" and ident in state:
            loop = state[ident]
            loop["status"] = r.get("status", loop["status"])
            for key in ("detail", "gentle_use", "category", "follow_up_at"):
                if r.get(key):
                    loop[key] = r[key]
            if r.get("note"):
                loop["note"] = r["note"]
        else:
            continue
        routine = r.get("by") == "routine"
        last_by[ident] = "routine" if routine else "outside"
        if not routine:
            seen[ident] = dict(state[ident])
    fields = ("id", "title", "detail", "gentle_use", "category", "follow_up_at", "note")
    marks = sorted(
        tuple(loop.get(key, "") for key in fields)
        for loop in seen.values()
        if loop.get("status") == "open"
    )
    today = now.astimezone(_tz(c)).date()
    due = []
    for ident, loop in state.items():
        when = _due_at(c, loop)
        if when is None or when > now or when.astimezone(_tz(c)).date() != today:
            continue
        if loop.get("status") == "open" or last_by.get(ident) == "routine":
            due.append(ident)
    return marks, sorted(due)


def loops(c, status="open"):
    """Fold updates onto originals; newest change wins, nothing is discarded."""
    latest = {}
    for r in slf._read(path_for(c)):
        ident = r.get("id")
        if r.get("kind") == "loop":
            latest.setdefault(ident, dict(r))
        elif r.get("kind") == "loop_update" and ident in latest:
            loop = latest[ident]
            loop["status"] = r.get("status", loop["status"])
            for key in ("detail", "gentle_use", "category", "follow_up_at"):
                if r.get(key):
                    loop[key] = r[key]
            loop["updated_at"] = r.get("updated_at", "")
            if r.get("note"):
                loop["note"] = r["note"]
    rows = sorted(
        latest.values(), key=lambda l: l.get("updated_at") or l["recorded_at"]
    )
    return [l for l in rows if l["status"] == status] if status else rows


def batch(c, path, now):
    """One JSON file, the same shape the reflection ledgers take."""
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("entries")
    if not isinstance(data, list) or not data:
        raise ValueError("batch file must hold a list of entries")
    if len(data) > 50:
        raise ValueError("batch file holds more than 50 entries")
    results = []
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError("each entry must be a JSON object")
        try:
            out = (
                update(c, entry, now)
                if entry.get("id") and entry.get("kind") == "update"
                else add(c, entry, now)
            )
        except (ValueError, OSError, TypeError) as exc:
            results.append({"index": i, "ok": False, "error": str(exc)})
            return {
                "applied": sum(1 for r in results if r.get("ok")),
                "failed_at": i,
                "results": results,
            }
        results.append(
            {
                "index": i,
                "ok": True,
                "id": out["entry"]["id"],
                "written": out["written"],
            }
        )
    return {"applied": len(results), "failed_at": None, "results": results}


# What every scheduled run is handed. All of it, every run, was 34,000 characters
# for a companion with forty threads open -- 42% of her whole pre-read, re-sent on
# every model call -- and a callback that came due in September stayed "ready to
# raise" for ever, beside this week's. A person keeps the last few things in mind
# and remembers the rest when something brings them up.
DUE_WITHIN_HOURS = 72
DUE_SHOWN = 5
SHOWN = 8
DETAIL_CHARS = 280


def _due_at(c, loop):
    fu = loop.get("follow_up_at")
    if not fu:
        return None
    try:
        when = dt.datetime.fromisoformat(fu)
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=_tz(c))


def _clip(text, limit=DETAIL_CHARS):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# A callback she has already raised waits for his turn. It used to be offered as
# ready to raise on every run for three days with no record that she had asked, so
# the same question reached him two and three times. Whether she raised it is read,
# not stored: her messages since shortly before it came due (what she sent, and her
# replies in the conversation) that share three of its words, one of them the
# title's, or two of the title's. The conversation that made the loop is not a raise.
RAISE_BEFORE_DUE = dt.timedelta(hours=12)
RAISE_AFTER_RECORD = dt.timedelta(hours=1)
# Her turn again after a day without word from him: once more at most.
RAISE_WAIT = dt.timedelta(hours=24)
# Messages this close together are one raise, not two.
RAISE_CLUSTER = dt.timedelta(hours=3)
RAISE_WORDS = 3
_TOPIC = re.compile(r"[a-z][a-z'’]{3,}")
# Words that say nothing about what a thread is: how to raise it, when, feelings in general.
_GENERIC = frozenset("""
    about above after again also always another anything around asked asking away back been
    before being below between both bring came cannot come comes coming could does doing done
    down during each either else even ever every first from gave gently gentle give going gone
    good great have having hear here hers herself himself however into just keep kept know knew
    last later least less like little long look looked looking made make makes making maybe mean
    means mention might mind more most much must naturally need needs never next nothing once
    only other over pressure quite raise rather really right said same says should since some
    something soon still such sure take tell than that their them then there these they thing
    things think this those though thought through time today told tomorrow tonight under until
    upon very want wanted wants warm warmly well went were what when where whether which while
    will with without would yeah your yours yourself morning evening night afternoon feel feels
    felt check checking light okay sorry thanks thank love whatever happy hope hoping glad lightly
    ask asks follow follows thread loop""".split())
_GENERIC_STEMS = frozenset(slf._stem(w) for w in _GENERIC)


def _topic(text, names=frozenset()):
    """What a message or a thread is about: its longer words, stemmed, without the
    names in it and without the words any message has."""
    out = set()
    for word in _TOPIC.findall(str(text or "").casefold()):
        word = word.replace("’", "'")
        if word.endswith("'s"):
            word = word[:-2]
        word = word.strip("'")
        if len(word) < 4 or word in _GENERIC or word in names:
            continue
        stem = slf._stem(word)
        if stem not in _GENERIC_STEMS:
            out.add(stem)
    return out


def _her_words(c, since, now):
    """([(when, text)] she said to the human since `since`, the human's last message
    or None). Her sent messages and her replies in the conversation, once each."""
    tz = _tz(c)
    said = {}
    try:
        import companion_outbox

        for entry in companion_outbox.fold(c):
            if entry.get("status") not in ("sent", "unknown") or not entry.get("body"):
                continue
            try:
                at = dt.datetime.fromisoformat(entry.get("decided_at") or "")
            except ValueError:
                continue
            at = at if at.tzinfo else at.replace(tzinfo=tz)
            if since <= at <= now:
                said.setdefault(" ".join(entry["body"].split()), at)
    except (OSError, ValueError):
        pass
    last_human = None
    try:
        import companion_thread

        for row in companion_thread.since(c, since, now) or []:
            if row["who"] == "you" and row.get("text"):
                said.setdefault(" ".join(row["text"].split()), row["at"])
        data = companion_thread.read(c, now, tail=1)
        if data.get("available") and data.get("last_from_human"):
            last_human = dt.datetime.fromisoformat(data["last_from_human"])
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return sorted((at, text) for text, at in said.items()), last_human


def _raised(c, due, now):
    """{loop id: (raise times, quote of the latest, the human's last message)} for the
    due callbacks she has already raised."""
    if not due:
        return {}
    names = {str(n).casefold() for n in [c.human, c.agent, *(c.names or [])] if n}
    starts = {}
    for when, loop in due:
        try:
            recorded = dt.datetime.fromisoformat(loop["recorded_at"])
        except (KeyError, TypeError, ValueError):
            recorded = when - RAISE_BEFORE_DUE
        recorded = recorded if recorded.tzinfo else recorded.replace(tzinfo=_tz(c))
        starts[loop["id"]] = max(recorded + RAISE_AFTER_RECORD, when - RAISE_BEFORE_DUE)
    said, last_human = _her_words(c, min(starts.values()), now)
    out = {}
    for _when, loop in due:
        title = _topic(loop.get("title"), names)
        words = _topic(
            " ".join(str(loop.get(k) or "") for k in ("title", "detail", "gentle_use")),
            names,
        )
        hits = []
        for at, text in said:
            if at < starts[loop["id"]]:
                continue
            shared = words & _topic(text, names)
            if (len(shared) >= RAISE_WORDS and shared & title) or len(
                shared & title
            ) >= 2:
                hits.append((at, text))
        if not hits:
            continue
        times = [hits[0][0]]
        for at, _ in hits[1:]:
            if at - times[-1] >= RAISE_CLUSTER:
                times.append(at)
        out[loop["id"]] = (times, _clip(hits[-1][1], 70), last_human)
    return out


def _raised_note(c, raised, now):
    """(still ready to raise, the line that says how it stands)."""
    times, quote, last_human = raised
    last = times[-1]
    when = f"{last.astimezone(_tz(c)):%a %H:%M}"
    he = c.h_subj() if hasattr(c, "h_subj") else "they"
    his = c.h_poss() if hasattr(c, "h_poss") else "their"
    if last_human and now >= last_human > last:
        if len(times) > 1:
            return False, (
                f"You have raised this {len(times)} times, last {when}, and {he} has "
                "written since. If that answered it, close it; if not, let it rest "
                f"unless {he} brings it up."
            )
        return False, (
            f'You raised this {when} ("{quote}") and {he} has written since. If that '
            "answered it, close it; if not, ask once more at most, or let it go."
        )
    if now - last < RAISE_WAIT:
        return False, (
            f'You raised this {when} ("{quote}"); {he} has not written since. '
            f"It is {his} turn."
        )
    if len(times) == 1:
        return True, (
            f"You asked {when} and {he} did not pick it up. Once more at most, or let it go."
        )
    return False, (
        f"You have raised this {len(times)} times, last {when}, with no answer. Let it "
        f"rest unless {he} brings it up."
    )


def render(c, limit=SHOWN, now=None):
    """The markdown the ActiveContext assembler shows: callbacks that came due in
    the last few days, then the threads touched most recently. Older ones are
    counted and named, never dropped -- `list` reads every one. `limit=None`
    renders everything. A callback she has already raised is shown with how it
    stands instead of as ready to raise (see _raised)."""
    now = now or dt.datetime.now(_tz(c))
    rows = loops(c, "open")
    if not rows:
        return "Nothing is hanging between you right now.\n"
    due, stale = [], []
    for l in rows:
        when = _due_at(c, l)
        if when is None or when > now:
            continue
        if limit is None or now - when <= dt.timedelta(hours=DUE_WITHIN_HOURS):
            due.append((when, l))
        else:
            stale.append(l)
    due.sort(key=lambda pair: pair[0], reverse=True)
    if limit is not None:
        stale += [l for _, l in due[DUE_SHOWN:]]
        due = due[:DUE_SHOWN]
    raised = {l["id"] for _, l in due}
    rest = [l for l in rows if l["id"] not in raised]
    shown = rest if limit is None else rest[-limit:]
    hidden = [l for l in rest if l not in shown]
    try:
        asked = _raised(c, due, now)
    except (
        Exception
    ):  # noqa: BLE001 -- unknown: every due callback stays ready, as before
        asked = {}
    ready, waiting = [], []
    for _when, loop in due:
        if loop["id"] in asked:
            still, note = _raised_note(c, asked[loop["id"]], now)
            (ready if still else waiting).append((loop, note))
        else:
            ready.append((loop, ""))
    out = []
    if ready:
        out.append("## [CARING CALLBACKS READY TO RAISE]")
        out.append(
            "The following open thread(s) have reached their follow-up horizon. Check in warmly and gently:\n"
        )
        for loop, note in ready:
            out.append(f"**{loop['title']}** (follow up: {loop['follow_up_at'][:16]})")
            if loop.get("detail"):
                out.append(
                    f"- Detail: {loop['detail'] if limit is None else _clip(loop['detail'])}"
                )
            out.append(f"- How to raise gently: {loop['gentle_use']}")
            if note:
                out.append(f"- {note}")
            out.append("")
    if waiting:
        out.append("## [CALLBACKS YOU HAVE ALREADY RAISED]")
        for loop, note in waiting:
            out.append(f"**{loop['title']}** [id={loop['id']}]")
            out.append(f"- {note}")
            out.append("")
    for loop in shown:
        out.append(f"### {loop['title']}")
        if loop.get("detail"):
            out.append(loop["detail"] if limit is None else _clip(loop["detail"]))
        out.append(
            f"- status: open since {loop['recorded_at'][:10]}"
            + (
                f", last touched {loop['updated_at'][:10]}"
                if loop.get("updated_at")
                else ""
            )
        )
        out.append(f"- gentle use: {loop['gentle_use']}")
        if loop.get("follow_up_at"):
            out.append(f"- follow up: {loop['follow_up_at'][:16]}")
        if loop.get("note"):
            out.append(f"- note: {loop['note']}")
        out.append("")
    if hidden:
        names = "; ".join(_clip(l["title"], 60) for l in reversed(hidden[-12:]))
        more = len(hidden) - min(len(hidden), 12)
        out.append(
            f"[{len(hidden)} older open thread(s) not shown, nothing lost: {names}"
            + (f"; and {more} more" if more else "")
            + ". Read one in full with `list` when it comes up; close any that are"
            " already finished.]"
        )
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home", type=pathlib.Path)
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("add", help="add or update loops from one JSON file")
    b.add_argument("--file", type=pathlib.Path, required=True)
    l = s.add_parser("list")
    l.add_argument("--status", choices=list(STATUSES) + ["all"], default="open")
    cl = s.add_parser("close")
    cl.add_argument("--id", required=True)
    s.add_parser("render")
    a = p.parse_args()
    c = cc.load(a.home)
    now = dt.datetime.now(_tz(c))
    if a.cmd == "add":
        out = batch(c, a.file, now)
    elif a.cmd == "list":
        out = {"loops": loops(c, None if a.status == "all" else a.status)}
    elif a.cmd == "close":
        out = update(c, {"id": a.id, "status": "closed"}, now)
    else:
        out = {"markdown": render(c)}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
