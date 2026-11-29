#!/usr/bin/env python3
"""Keep what the human sends: the photos, documents, videos and voice notes their messages point at (3.54.0).

Hermes caches inbound media for a day (its gateway housekeeping removes cache files older than 24 hours), so a photo
the human sent was gone a day later and only the companion's description of it remained. The archive run
(companion_archive.update, from the vault commit job) hands its new messages here: every file a message of the
human's points at, inside Hermes's media caches, is copied into the vault (received/<year>/<month>/) with a line in
received/index.jsonl linking it to its message. Each file once (by content), never removed, no model called. The
files stay out of git (received/.gitignore) and in the backups; the index is tracked.

    companion_received.py [--home H] scan     every message so far: keep what is still there, note what was lost
    companion_received.py [--home H] status   how many are kept, and how many were already gone
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil

import companion_config as cc
from companion_platform import atomic_write, file_lock

# Hermes's media caches under the companion's home (gateway/platforms/base.py: cache/<kind>, or the older <kind>_cache)
CACHES = {
    "cache/images": "image",
    "image_cache": "image",
    "cache/audio": "audio",
    "audio_cache": "audio",
    "cache/documents": "document",
    "document_cache": "document",
    "cache/videos": "video",
}
MAX_BYTES = 200 * 1024 * 1024
GITIGNORE = (
    "# Tamanitomo: the files are kept on disk and in the backups, not in git history; the index is tracked\n"
    "*\n!*/\n!.gitignore\n!index.jsonl\n!missing.jsonl\n"
)
# How Hermes names an attachment in the message ("[Image attached at: /path]"), and what is left out of "said".
_ATTACHED = re.compile(r"attached at: ([^\]\n]{1,300})\]")
_WRAPPER = re.compile(
    r"\[[A-Za-z ]{0,20}attached at: [^\]]*\]|\[screenshot\]|<!--.*?-->", re.S
)


def folder(c):
    return pathlib.Path(c.data) / "received"


def _tz(c):
    import companion_archive as archive

    return archive._tz(c)


# Either separator: on Windows Hermes writes its own paths with backslashes (3.67.2). A match that is not really a
# cache path on this system is refused by _cache_kind, as before.
_SEP = r"[\\/]"


def _parts(path):
    return _SEP.join(re.escape(p) for p in re.split(r"[\\/]", str(path)))


def _bare(c):
    """Paths written without a wrapper (a direct child of one of the caches, Hermes's own file names)."""
    home = _parts(pathlib.Path(c.home))
    dirs = "|".join(_parts(d) for d in sorted(CACHES, key=len, reverse=True))
    return re.compile(
        rf"({home}{_SEP}(?:{dirs}){_SEP}[A-Za-z0-9][A-Za-z0-9._-]{{0,120}})"
    )


def _candidates(c, text):
    found = [m.strip() for m in _ATTACHED.findall(text or "")] + _bare(c).findall(
        text or ""
    )
    return list(dict.fromkeys(found))


def _cache_kind(c, path):
    """The kind of media when `path` names a file directly in one of Hermes's caches, else None."""
    home = pathlib.Path(c.home)
    for rel, kind in CACHES.items():
        if path.parent == home / rel and path.name not in ("", ".", ".."):
            return kind
    return None


def _safe(c, path):
    """A regular file that really is in that cache (a link out of it, or a folder, is refused)."""
    try:
        return (
            (not path.is_symlink())
            and path.is_file()
            and path.resolve().parent == path.parent.resolve()
        )
    except OSError:
        return False


def _said(text):
    return re.sub(r"\s+", " ", _WRAPPER.sub(" ", text or "")).strip()[:300]


def _read_rows(path):
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    return rows


def _append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def keep_records(c, records, tz=None, missing=False):
    """Keep the files the human's messages among `records` point at; with `missing`, note the ones already gone.
    Returns {"kept": n, "missing": n}."""
    import companion_archive as archive

    owner = [
        r
        for r in records
        if r.speaker == "owner"
        and r.content
        and ("/" in r.content or "\\" in r.content)
    ]
    if not owner:
        return {"kept": 0, "missing": 0}
    tz = tz or _tz(c)
    base = folder(c)
    lock = pathlib.Path(c.home) / "state" / "received.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    kept = lost_now = 0
    with file_lock(lock):
        index, gone = base / "index.jsonl", base / "missing.jsonl"
        rows = _read_rows(index)
        known = {row.get("sha256") for row in rows}
        lost = {(row.get("message"), row.get("from")) for row in _read_rows(gone)}
        for record in owner:
            for raw in _candidates(c, record.content):
                path = pathlib.Path(raw)
                kind = _cache_kind(c, path)
                if not kind:
                    continue
                at = dt.datetime.fromtimestamp(record.occurred_at, tz)
                row = {
                    "at": at.isoformat(timespec="seconds"),
                    "message": record.source_message,
                    "session": record.source_session,
                    "channel": record.channel
                    or archive.CHANNELS.get(record.source_kind, record.source_kind),
                    "kind": kind,
                    "from": path.name,
                    "said": _said(record.content),
                }
                if not path.exists():
                    if missing and (record.source_message, path.name) not in lost:
                        base.mkdir(parents=True, exist_ok=True)
                        _append(gone, row)
                        lost.add((record.source_message, path.name))
                        lost_now += 1
                    continue
                if not _safe(c, path) or path.stat().st_size > MAX_BYTES:
                    continue
                digest = _sha256(path)
                if digest in known:
                    continue
                rel = f"{at:%Y}/{at:%m}/{at:%Y%m%d-%H%M%S}-{path.name}"
                dest, n = base / rel, 1
                while dest.exists():
                    n += 1
                    rel = f"{at:%Y}/{at:%m}/{at:%Y%m%d-%H%M%S}-{n}-{path.name}"
                    dest = base / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = dest.with_name(dest.name + ".part")
                shutil.copyfile(path, part)
                os.replace(part, dest)
                if (base / ".gitignore").exists() is False or (
                    base / ".gitignore"
                ).read_text(encoding="utf-8") != GITIGNORE:
                    atomic_write(base / ".gitignore", GITIGNORE)
                _append(
                    index,
                    {
                        **row,
                        "file": rel,
                        "bytes": dest.stat().st_size,
                        "sha256": digest,
                    },
                )
                known.add(digest)
                kept += 1
    return {"kept": kept, "missing": lost_now}


def scan(c, now=None, limit=500000):
    """Every message of the human's so far (the archive's reading, from the start): keep what is still in the caches
    and note in missing.jsonl what was already gone. Idempotent."""
    import companion_transcript as transcript

    now = now or dt.datetime.now(dt.timezone.utc)

    def read(view):
        rows = []
        if view is None:
            return rows
        for record in view.forward(0, 0, now.timestamp()):
            if record.speaker == "owner":
                rows.append(record)
                if len(rows) >= limit:
                    break
        return rows

    try:
        records = transcript.owner_evidence(c, read)
    except (transcript.SourceUnavailable, ValueError, OSError) as exc:
        return {"kept": 0, "missing": 0, "reason": str(exc)[:200]}
    return keep_records(c, records, missing=True)


def status(c):
    base = folder(c)
    rows = _read_rows(base / "index.jsonl")
    return {
        "kept": len(rows),
        "bytes": sum(int(row.get("bytes") or 0) for row in rows),
        "missing": len(_read_rows(base / "missing.jsonl")),
        "folder": str(base),
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--home", type=pathlib.Path)
    parser.add_argument(
        "action", nargs="?", default="status", choices=["scan", "status"]
    )
    args = parser.parse_args()
    c = cc.load(args.home)
    print(json.dumps(scan(c) if args.action == "scan" else status(c)))


if __name__ == "__main__":
    main()
