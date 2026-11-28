#!/usr/bin/env python3
"""A full-text index of the conversation archive, both sides, for recall (3.55.0).

Hermes's session store keeps a year of conversations (sessions.retention_days) and can be pruned by hand; the vault's
conversation archive (companion_archive) keeps every message for good. Recall read the archive only when the session
store was missing, and only the human's side, so a conversation older than the store's oldest message, or something
the companion herself said, could not be found once the store let it go. This keeps an SQLite FTS5 index of the
archive's month files in the companion's state folder (a cache: deleting it costs one rebuild), refreshed whenever a
month file changed (by the archive run, so recall itself only reads). Bracket-led lines (a game's event, a system note) are left out, as recall leaves them out.

    companion_archive_index.py [--home H] refresh|status
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import time

import companion_config as cc

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(name TEXT PRIMARY KEY, size INTEGER, mtime INTEGER);
CREATE VIRTUAL TABLE IF NOT EXISTS rows USING fts5(
    text, who UNINDEXED, at UNINDEXED, id UNINDEXED, file UNINDEXED, line UNINDEXED,
    tokenize='unicode61 remove_diacritics 2'
);
"""
FIELDS = ("text", "who", "at", "id", "file", "line")


def path(c):
    return pathlib.Path(c.home) / "state" / "archive-index.db"


def available():
    """Whether this Python's SQLite has FTS5 (without it recall scans the archive as before)."""
    try:
        con = sqlite3.connect(":memory:")
        try:
            con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        finally:
            con.close()
        return True
    except sqlite3.Error:
        return False


def _connect(c):
    p = path(c)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p), timeout=5)
    con.executescript(SCHEMA)
    return con


def refresh(c, deadline=None):
    """Bring the index up to the archive's month files. A file that changed is indexed again whole (a backfill inserts
    lines in time order, so line numbers move); one that is gone leaves. Returns how many files were (re)indexed.
    """
    import companion_archive as archive

    present = {}
    for p in sorted(archive.folder(c).glob("*/*.jsonl")):
        try:
            st = p.stat()
        except OSError:
            continue
        present[p.name] = (st.st_size, st.st_mtime_ns, p)
    con = _connect(c)
    changed = 0
    try:
        known = {
            name: (size, mtime)
            for name, size, mtime in con.execute("SELECT name, size, mtime FROM files")
        }
        with con:
            for name in set(known) - set(present):
                con.execute("DELETE FROM rows WHERE file=?", (name,))
                con.execute("DELETE FROM files WHERE name=?", (name,))
        # newest month first: within a time budget the months most asked about are current first
        for name, (size, mtime, p) in sorted(present.items(), reverse=True):
            if known.get(name) == (size, mtime):
                continue
            if deadline is not None and time.monotonic() > deadline:
                break
            batch = []
            try:
                with p.open(encoding="utf-8") as f:
                    for n, line in enumerate(f, 1):
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        text = str(row.get("text") or "")
                        if not text.strip() or text.lstrip().startswith("["):
                            continue
                        batch.append((text, str(row.get("who") or ""), str(row.get("at") or ""),
                                      str(row.get("id") or ""), name, n))  # fmt: skip
            except (OSError, UnicodeError):
                continue
            with con:
                con.execute("DELETE FROM rows WHERE file=?", (name,))
                con.executemany(
                    "INSERT INTO rows(text, who, at, id, file, line) VALUES (?,?,?,?,?,?)",
                    batch,
                )
                con.execute(
                    "INSERT OR REPLACE INTO files(name, size, mtime) VALUES (?,?,?)",
                    (name, size, mtime),
                )
            changed += 1
    finally:
        con.close()
    return changed


def search(c, words, limit=40, who=None):
    """Archive rows holding any of `words` (as words or word starts), best match first: dicts with FIELDS. Read-only
    (a context build writes nothing); None when there is no index yet (the archive run builds it).
    """
    words = [w for w in words if w and w.strip()]
    if not words:
        return []
    if not path(c).exists():
        return None
    query = " OR ".join('"' + w.replace('"', '""') + '"*' for w in words)
    sql = "SELECT text, who, at, id, file, line FROM rows WHERE rows MATCH ?"
    args = [query]
    if who:
        sql += " AND who=?"
        args.append(who)
    sql += " ORDER BY bm25(rows) LIMIT ?"
    args.append(int(limit))
    con = sqlite3.connect(f"file:{path(c)}?mode=ro", uri=True, timeout=5)
    try:
        return [dict(zip(FIELDS, row)) for row in con.execute(sql, args)]
    finally:
        con.close()


def status(c):
    con = _connect(c)
    try:
        files = con.execute("SELECT count(*) FROM files").fetchone()[0]
        rows = con.execute("SELECT count(*) FROM rows").fetchone()[0]
    finally:
        con.close()
    return {"files": files, "rows": rows, "index": str(path(c))}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--home", type=pathlib.Path)
    parser.add_argument(
        "action", nargs="?", default="status", choices=["refresh", "status"]
    )
    args = parser.parse_args()
    c = cc.load(args.home)
    if args.action == "refresh":
        refresh(c)
    print(json.dumps(status(c)))


if __name__ == "__main__":
    main()
