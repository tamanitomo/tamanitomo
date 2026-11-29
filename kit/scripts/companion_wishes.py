#!/usr/bin/env python3
"""Her notebook of wishes and frictions: what she wishes she had in her life or her
world, and what in it feels off.

Private. Nothing here is shown to the human in chat or sent anywhere; it is read by
her own runs (her hour to herself) and by whoever maintains her, so that what she
wishes for can shape what gets built next. Written in her own words, from her own
runs; append-only, and an entry is closed (done or dropped) rather than deleted.

Rows (`wishes.jsonl` in her life folder):
  {"id", "kind": "wish"|"friction", "text", "recorded_at", "status": "open"}
  {"id", "kind": "wish_update", "status": "done"|"dropped", "why", "recorded_at"}
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc

FILE = "wishes.jsonl"
KINDS = ("wish", "friction")
CLOSED = ("done", "dropped")
TEXT_CHARS = 400
SHOWN = 4


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:  # noqa: BLE001
        return dt.timezone.utc


def path_for(c):
    return c.life / FILE


def _rows(c):
    try:
        lines = path_for(c).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("id"):
            out.append(row)
    return out


def entries(c, status="open"):
    """Her entries, oldest first, with their latest status folded in."""
    found = {}
    for row in _rows(c):
        if row.get("kind") in KINDS:
            found.setdefault(row["id"], {**row, "status": row.get("status") or "open"})
        elif row.get("kind") == "wish_update" and row["id"] in found:
            found[row["id"]]["status"] = row.get("status") or "open"
            found[row["id"]]["closed_at"] = row.get("recorded_at", "")
    rows = list(found.values())
    return [r for r in rows if r["status"] == status] if status else rows


def _append(c, row):
    from companion_platform import file_lock

    c.life.mkdir(parents=True, exist_ok=True)
    with file_lock(c.life / ".wishes.lock"):
        with path_for(c).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def add(c, kind, text, now=None):
    now = now or dt.datetime.now(_tz(c))
    kind = str(kind or "").strip().lower()
    if kind not in KINDS:
        raise ValueError(
            "kind is wish (something you wish for) or friction (something that feels off)"
        )
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("say what it is, in your own words")
    if len(text) > TEXT_CHARS:
        raise ValueError(f"keep it to {TEXT_CHARS} characters")
    same = next(
        (r for r in entries(c) if r["text"].casefold() == text.casefold()), None
    )
    if same:
        return {"written": False, "already": same["id"]}
    ident = (
        "wish-"
        + hashlib.sha256(
            f"{kind}|{text.casefold()}|{now.isoformat()}".encode()
        ).hexdigest()[:12]
    )
    row = _append(
        c,
        {
            "id": ident,
            "kind": kind,
            "text": text,
            "recorded_at": now.isoformat(),
            "status": "open",
        },
    )
    return {"written": True, "entry": row}


def close(c, ident, status, why="", now=None):
    now = now or dt.datetime.now(_tz(c))
    if status not in CLOSED:
        raise ValueError("status is done (it happened or was fixed) or dropped")
    if ident not in {r["id"] for r in entries(c)}:
        raise ValueError(f"no open entry {ident!r}; `show` lists them")
    return _append(
        c,
        {
            "id": ident,
            "kind": "wish_update",
            "status": status,
            "why": " ".join(str(why or "").split())[:200],
            "recorded_at": now.isoformat(),
        },
    )


def render(c, limit=SHOWN):
    """The open entries for her own runs, newest first, or ''. Never shown in chat."""
    try:
        rows = entries(c)
    except Exception:  # noqa: BLE001
        return ""
    if not rows:
        return ""
    shown = list(reversed(rows))[:limit]
    more = len(rows) - len(shown)
    return (
        "[Your notebook of wishes and frictions, private (never shown to "
        f"{c.human}):\n"
        + "\n".join(f"- {r['kind']} [{r['id']}]: {r['text'][:160]}" for r in shown)
        + (f"\n- (+{more} older; `show` lists them)" if more else "")
        + "]"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=pathlib.Path)
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="note a wish or a friction, in your own words")
    a.add_argument("--kind", required=True, choices=KINDS)
    a.add_argument("--text", required=True)
    cl = sub.add_parser("close", help="close an entry: done or dropped")
    cl.add_argument("--id", required=True)
    cl.add_argument("--status", required=True, choices=CLOSED)
    cl.add_argument("--why", default="")
    sh = sub.add_parser("show", help="your open entries")
    sh.add_argument("--all", action="store_true")
    args = parser.parse_args()
    c = cc.load(args.home)
    if args.cmd == "add":
        out = add(c, args.kind, args.text)
    elif args.cmd == "close":
        out = close(c, args.id, args.status, args.why)
    else:
        out = {"entries": entries(c, None if args.all else "open")}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)
