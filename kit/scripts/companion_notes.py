#!/usr/bin/env python3
"""Two ledgers that the facts ledger has no room for.

**Standing instructions.** Things the human has said about how to work with
them: "don't write my homework for me", "tell me the answer first and the
reasoning after", "never call me at work". These are not facts about a person,
they are rules for dealing with one, and they belong beside the person rather
than beside the memories. When people-sharing is on, every agent here reads the
same ones, which is the point: being told twice is being told you were not
listening.

**The relationship.** Milestones, nicknames that stuck, running jokes, rituals,
firsts. This is private to each companion by definition — it is what happened
between these two, not a fact about the human — and it is most of what makes a
companion feel like it has been there rather than been briefed.

Both are append-only, both fold updates onto originals, and both render into a
compact block the hook can carry every turn.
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
import companion_self as slf

# Relationship entries are typed so the render can group them; the types are the
# shapes a shared history actually takes.
MOMENT_KINDS = ("milestone", "nickname", "joke", "ritual", "first", "note")
RECURS = ("weekly", "monthly", "yearly")
STATUSES = ("active", "retired")


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def standing_path(c):
    return c.human_dir / "standing.jsonl"


def moments_path(c):
    return c.life / "relationship.jsonl"


def _text(value, limit, label, required=True):
    value = (value or "").strip()
    if required and not value:
        raise ValueError(f"{label} required")
    if len(value) > limit:
        raise ValueError(f"{label} must be at most {limit} characters")
    return value


# ---- standing instructions ----------------------------------------------
def add_standing(c, entry, now):
    instruction = _text(entry.get("instruction"), 400, "instruction")
    row = {
        "id": entry.get("id")
        or "rule-" + hashlib.sha256(instruction.lower().encode()).hexdigest()[:16],
        "kind": "standing",
        "instruction": instruction,
        # Evidence, like the facts ledger. A rule nobody actually stated is a
        # rule the companion invented for them, which is worse than no rule.
        "evidence": _text(entry.get("evidence"), 600, "evidence"),
        "scope": _text(entry.get("scope"), 120, "scope", required=False),
        "status": "active",
        "recorded_at": now.isoformat(),
    }
    return slf._append(standing_path(c), row)


def retire_standing(c, ident, reason, now):
    if not any(
        r.get("id") == ident for r in slf._read(standing_path(c), kind="standing")
    ):
        raise ValueError("unknown standing instruction id")
    return slf._append(
        standing_path(c),
        {
            "id": ident,
            "kind": "standing_update",
            "status": "retired",
            "reason": _text(reason, 300, "reason", required=False),
            "updated_at": now.isoformat(),
        },
        dedupe_id=False,
    )


def standing(c, status="active"):
    latest = {}
    for row in slf._read(standing_path(c)):
        ident = row.get("id")
        if row.get("kind") == "standing":
            latest.setdefault(ident, dict(row))
        elif row.get("kind") == "standing_update" and ident in latest:
            latest[ident]["status"] = row.get("status", "active")
            latest[ident]["updated_at"] = row.get("updated_at", "")
    rows = sorted(latest.values(), key=lambda r: r["recorded_at"])
    return [r for r in rows if r["status"] == status] if status else rows


# ---- the relationship ----------------------------------------------------
def add_moment(c, entry, now):
    # A moment with a type the render does not group is still a moment: refusing it
    # cost the check-in the very thing it was keeping. It is kept as a plain note
    # and the result says so.
    kind = str(entry.get("moment") or "note").strip().lower()
    note = ""
    if kind not in MOMENT_KINDS:
        note = (
            f"moment {entry.get('moment')!r} is not one of {', '.join(MOMENT_KINDS)}; "
            "recorded as a note"
        )
        kind = "note"
    text = _text(entry.get("text"), 500, "text")
    row = {
        "id": entry.get("id")
        or "rel-" + hashlib.sha256((kind + text.lower()).encode()).hexdigest()[:16],
        "kind": "moment",
        "moment": kind,
        "text": text,
        "happened_on": _text(
            entry.get("happened_on"), 20, "happened_on", required=False
        ),
        "status": "active",
        "recorded_at": now.isoformat(),
    }
    # Where it came from, and (for a tradition) how often it comes round and when
    # it began, so "third year making these" is counted instead of remembered.
    evidence = _text(entry.get("evidence"), 300, "evidence", required=False)
    if evidence:
        row["evidence"] = evidence
    recurs = entry.get("recurs")
    if recurs:
        if kind != "ritual" or recurs not in RECURS:
            raise ValueError(f"recurs applies to a ritual and must be one of {RECURS}")
        try:
            row["first_on"] = dt.date.fromisoformat(
                str(entry.get("first_on"))
            ).isoformat()
        except ValueError:
            raise ValueError(
                "a recurring ritual needs first_on, the date it began (YYYY-MM-DD)"
            )
        row["recurs"] = recurs
    out = slf._append(moments_path(c), row)
    return {**out, "note": note} if note else out


def retire_moment(c, ident, reason, now):
    """A nickname that stopped landing, a ritual you no longer keep.

    Retired, never deleted: what you used to call each other is part of the
    history even after it stops being true.
    """
    if not any(r.get("id") == ident for r in slf._read(moments_path(c), kind="moment")):
        raise ValueError("unknown relationship entry id")
    return slf._append(
        moments_path(c),
        {
            "id": ident,
            "kind": "moment_update",
            "status": "retired",
            "reason": _text(reason, 300, "reason", required=False),
            "updated_at": now.isoformat(),
        },
        dedupe_id=False,
    )


MARKED = re.compile(r"\bremember this\b", re.I)


def marked(row):
    """A moment the human asked her to keep: "remember this" pressed on a watch or a wearable (the device bridge records
    it so), or asked for in so many words, as its evidence says."""
    return bool(MARKED.search(str(row.get("evidence") or "")))


def moments(c, status="active", moment=None):
    latest = {}
    for row in slf._read(moments_path(c)):
        ident = row.get("id")
        if row.get("kind") == "moment":
            latest.setdefault(ident, dict(row))
        elif row.get("kind") == "moment_update" and ident in latest:
            latest[ident]["status"] = row.get("status", "active")
            latest[ident]["updated_at"] = row.get("updated_at", "")
    rows = sorted(latest.values(), key=lambda r: r["recorded_at"])
    if status:
        rows = [r for r in rows if r["status"] == status]
    if moment:
        rows = [r for r in rows if r["moment"] == moment]
    return rows


# ---- his phrases ----------------------------------------------------------
# Running jokes are recorded as moments, and almost none ever were: nothing showed
# her that a phrase of his kept coming back. This counts the phrases the human used
# on two or more days of the last fortnight, the latest in the last three days, and
# offers a few once to the check-in, which is where a moment is kept. Never a pet name
# (those are the soul's to govern), never one already kept or retired, and never one
# that a standing rule of his mentions (a nickname he has said he dislikes).
PHRASE_DAYS = 14
PHRASE_FRESH_DAYS = 3
PHRASE_SHOWN = 3
PHRASE_MESSAGE_CHARS = 300
FILLER = set(
    """i'm you're don't it's that's can't won't i've i'll you'll we're they're haven't isn't
didn't doesn't wasn't aren't i'd you'd we'll let's there's what's well alright okay ok sure
sorry glad thank thanks feeling feel better ready maybe tonight today tomorrow little bit
worry really just also kinda pretty much lot good great nice love morning night time know
think want need make get got going said say see look take back right now still even yes
yeah hey also day way thing things something anything everything should would could
hope probably actually definitely""".split()
)
PET_NAMES = set(
    """babe baby honey sweetie sweetheart darling dear bear kitten princess cutie hun
sugar angel love lovely gorgeous beautiful handsome""".split()
)
MACHINE_WORDS = set(
    """pendant watch firmware app apk install installed update server model token api
code bug test build script error file files wifi phone laptop gpu cpu ram config
settings setting restart reboot log logs version folder link url update updates
plugin repo commit""".split()
)


def his_phrases(c, now=None, rows=None):
    """[(phrase, [dates])] the human used on 2+ days lately, freshest first."""
    from companion_recall import BASE_STOP

    now = now or dt.datetime.now(_tz(c))
    if rows is None:
        import companion_thread

        rows = companion_thread.since(
            c, now - dt.timedelta(days=PHRASE_DAYS), now, limit=3000
        )
    days = {}
    for row in rows or []:
        text = str(row.get("text") or "")
        if row.get("who") != "them" or len(text) > PHRASE_MESSAGE_CHARS:
            continue
        if re.search(r"https?://|[/\\]\w+[/\\]|`", text):
            continue
        at = row.get("at")
        day = at.astimezone(_tz(c)).date() if hasattr(at, "astimezone") else None
        if not day:
            continue
        tokens = re.findall(r"[a-z][a-z']*", text.casefold())
        for n in (2, 3, 4):
            for i in range(len(tokens) - n + 1):
                gram = tokens[i : i + n]
                if gram[0] in BASE_STOP or gram[-1] in BASE_STOP:
                    continue
                if any(t in PET_NAMES or t in MACHINE_WORDS for t in gram):
                    continue
                content = [
                    t
                    for t in gram
                    if t not in BASE_STOP and t not in FILLER and len(t) > 2
                ]
                if len(content) < 2 and not (
                    n >= 3 and any(len(t) >= 5 for t in content)
                ):
                    continue
                days.setdefault(" ".join(gram), set()).add(day)
    today = now.astimezone(_tz(c)).date()
    kept = " ".join(
        [str(r.get("text") or "") for r in moments(c, status=None)]
        + [str(r.get("instruction") or "") for r in standing(c, status=None)]
    ).casefold()
    names = {
        str(getattr(c, "agent", "")).casefold(),
        str(getattr(c, "human", "")).casefold(),
    }
    found = []
    for phrase, seen in days.items():
        if len(seen) < 2 or (today - max(seen)).days > PHRASE_FRESH_DAYS:
            continue
        if phrase in kept or set(phrase.split()) <= names | BASE_STOP:
            continue
        found.append((phrase, sorted(seen)))
    # The longest form of a phrase, not every piece of it.
    found.sort(key=lambda p: (-len(p[1]), -len(p[0])))
    out = []
    for phrase, seen in found:
        if any(phrase in longer for longer, _ in out):
            continue
        out.append((phrase, seen))
    return out[:PHRASE_SHOWN]


def phrases_line(c, now=None, rows=None):
    """The check-in's offer of his phrases, or ''. Never raises."""
    try:
        found = his_phrases(c, now, rows)
    except Exception:  # noqa: BLE001 -- a line, never the run
        return ""
    if not found:
        return ""
    shown = "; ".join(
        f'"{phrase}" ({", ".join(d.strftime("%a %d %b") for d in seen[-3:])})'
        for phrase, seen in found
    )
    return (
        f"[Phrases {c.human} has used on more than one day lately: {shown}. If one has "
        "become a bit between you, keep it once as a running joke (a `moment` entry, "
        '"moment":"joke") so you can hand it back later. Pet names stay as your soul has '
        f"them, and never keep one {c.human} has said {c.h_subj()} dislikes.]"
    )


# ---- rendering -----------------------------------------------------------
LABELS = {
    "milestone": "Milestones",
    "nickname": "What you call each other",
    "joke": "Running jokes",
    "ritual": "Rituals",
    "first": "Firsts",
    "note": "Other",
}


# How much of each rule the list carries, widest first: (the newest few, the rest). The
# list was rendered oldest first and cut at its limit, so the rules he gave most
# recently were the ones that never reached her: a chat turn saw 28 of 43 and a
# scheduled run only the oldest one.
STANDING_CAPS = ((400, 400), (240, 160), (200, 100), (160, 70), (120, 50))
STANDING_NEWEST = 5


def _cut(value, limit):
    value = " ".join(str(value or "").split())
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rsplit(" ", 1)[0].rstrip(",;:—- ") + "…"


def render_standing(c, limit=2000):
    """His standing rules, newest first. Each is shortened before any is left out;
    when even the shortest forms do not fit, the newest are kept and the rest are
    counted, never dropped silently."""
    rows = list(reversed(standing(c)))
    if not rows:
        return ""

    def line(r, cap):
        scope = f" ({_cut(r['scope'], 40)})" if r.get("scope") else ""
        return "- " + _cut(r["instruction"], cap) + scope

    for newest, rest in STANDING_CAPS:
        out = "\n".join(
            line(r, newest if i < STANDING_NEWEST else rest) for i, r in enumerate(rows)
        )
        if len(out) <= limit:
            return out
    newest, rest = STANDING_CAPS[-1]
    lines = []
    for i, r in enumerate(rows):
        more = f"\n[+{len(rows) - i} more, older — companion_notes.py standing]"
        candidate = line(r, newest if i < STANDING_NEWEST else rest)
        if len("\n".join([*lines, candidate])) + len(more) > limit and lines:
            return "\n".join(lines) + more
        lines.append(candidate)
    return "\n".join(lines)


def render_relationship(c, limit=2000, *, query="", now=None):
    """Relevant memories first, then recent memories across the different kinds.

    Preserve complete records and avoid letting years of milestones push every
    joke or ritual out of view. Selecting context never modifies the ledger.
    """
    rows = moments(c)
    if not rows or limit <= 0:
        return ""
    from companion_recall import BASE_STOP, CALLBACK_STOP

    words = set(re.findall(r"[^\W_]+", query.casefold())) - BASE_STOP - CALLBACK_STOP
    words = {word for word in words if len(word) > 2}
    relevant = sorted(
        (
            (
                len(words.intersection(re.findall(r"[^\W_]+", row["text"].casefold()))),
                row,
            )
            for row in rows
        ),
        key=lambda pair: (pair[0], pair[1]["recorded_at"]),
        reverse=True,
    )
    recent = sorted(rows, key=lambda row: row["recorded_at"], reverse=True)
    champions = {}
    for _, row in relevant:
        champions.setdefault(row["moment"], row)
    # A flood of matching milestones must not displace the name they use or
    # their current tradition. Prefer a matching anchor, otherwise the newest.
    anchors = [champions[kind] for kind in ("nickname", "ritual") if kind in champions]
    candidates = (
        anchors
        + [row for score, row in relevant if score]
        + list(champions.values())
        + recent
    )
    lines, seen = [], set()
    for row in candidates:
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        line = f"- {LABELS[row['moment']]}: {row['text']}"
        if row.get("happened_on"):
            line += f" ({row['happened_on']})"
        if row.get("recurs"):
            line += f" ({row['recurs']}, since {row['first_on']})"
        lines.append(line)
    complete = "\n".join(lines)
    if len(complete) <= limit:
        return complete
    notice = "[+more — companion_notes.py relationship]"
    if len(notice) > limit:
        return ""
    selected, length = [], len(notice)
    for line in lines:
        if length + len(line) + 1 <= limit:
            selected.append(line)
            length += len(line) + 1
    return "\n".join([*selected, notice])


def batch(c, path, now):
    """One JSON file holding either kind, the same shape as every other ledger."""
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("entries")
    if not isinstance(data, list):
        raise ValueError("file must hold a list of entries")
    if not data:
        # Nothing worth keeping is a normal outcome, not an error.
        return {
            "applied": 0,
            "failed_at": None,
            "results": [],
            "note": "Nothing to record.",
        }
    if len(data) > 50:
        raise ValueError("at most 50 entries at once")
    results = []
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError("each entry must be a JSON object")
        try:
            if entry.get("kind") == "standing":
                out = add_standing(c, entry, now)
            elif entry.get("kind") == "moment":
                out = add_moment(c, entry, now)
            elif entry.get("kind") == "retire_standing":
                out = retire_standing(
                    c, entry.get("id", ""), entry.get("reason", ""), now
                )
            elif entry.get("kind") == "retire_moment":
                out = retire_moment(
                    c, entry.get("id", ""), entry.get("reason", ""), now
                )
            else:
                raise ValueError(
                    "kind must be standing, moment, retire_standing or retire_moment"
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
                **({"note": out["note"]} if out.get("note") else {}),
            }
        )
    return {"applied": len(results), "failed_at": None, "results": results}


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--home", type=pathlib.Path)
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("add", help="add or retire entries from one JSON file")
    b.add_argument("--file", type=pathlib.Path, required=True)
    mo = s.add_parser(
        "moment",
        help="record one thing that became yours: a joke, a name, a ritual, a first",
    )
    mo.add_argument("--moment", choices=MOMENT_KINDS, required=True)
    mo.add_argument("--text", required=True)
    mo.add_argument(
        "--evidence", default="", help="the words or the occasion it came from"
    )
    mo.add_argument("--happened-on", default="")
    mo.add_argument("--recurs", choices=RECURS, help="a ritual that comes round")
    mo.add_argument("--first-on", default="", help="when it began, YYYY-MM-DD")
    st = s.add_parser("standing")
    st.add_argument("--status", choices=list(STATUSES) + ["all"], default="active")
    rl = s.add_parser("relationship")
    rl.add_argument("--status", choices=list(STATUSES) + ["all"], default="active")
    rl.add_argument("--moment", choices=MOMENT_KINDS)
    s.add_parser("render")
    a = p.parse_args()
    c = cc.load(a.home)
    now = dt.datetime.now(_tz(c))
    if a.cmd == "add":
        out = batch(c, a.file, now)
    elif a.cmd == "moment":
        out = add_moment(
            c,
            {
                "moment": a.moment,
                "text": a.text,
                "evidence": a.evidence,
                "happened_on": a.happened_on,
                "recurs": a.recurs,
                "first_on": a.first_on,
            },
            now,
        )
    elif a.cmd == "standing":
        out = {"standing": standing(c, None if a.status == "all" else a.status)}
    elif a.cmd == "relationship":
        out = {
            "relationship": moments(
                c, None if a.status == "all" else a.status, a.moment
            )
        }
    else:
        out = {"standing": render_standing(c), "relationship": render_relationship(c)}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if out.get("failed_at") is not None:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
