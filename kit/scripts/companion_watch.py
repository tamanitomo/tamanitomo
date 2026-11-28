#!/usr/bin/env python3
"""A watchdog for a life, not for an install.

`tamanitomo doctor` answers "was this set up correctly", once, by hand. This
answers "is she still all right", every hour, with nobody watching. The failure
it exists for is the one that started the v2 review: a pulse job rate-limited at
09:30, forty-seven failed runs over two days, and nothing anywhere saying so —
the companion did not know she had stopped, and neither did anyone else.

Runs as a no-agent cron job. Silent when healthy. When something is wrong the
app shows it (a banner, and the list under Diagnostics), `ambient/health.md`
tells the companion herself she is not well, and the alert goes wherever the
profile chose: a webhook such as a phone push service, and her own chat only
when `alerts` is "chat". Then it stays quiet about it for six hours rather than
repeating.

Her chat is not the default because a status report sent through her channel
lands in her conversation as something she said, and stays in her history:
"Nova is not well right now... Run: companion doctor", twice a day.

It sends for itself rather than printing for Hermes to deliver: kit jobs are
created `--deliver local`, which Hermes resolves to no target at all, so an
alert written to stdout was recorded as sent and reached nobody. It is not
outreach, so it does not use the companion's daily allowance -- but it does
wait out quiet hours, and is sent once they end.
"""

from __future__ import annotations
import contextlib
import argparse
import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc
from companion_platform import atomic_write

KIT = pathlib.Path(__file__).resolve().parents[2]
RENOTIFY_SECONDS = 6 * 3600
STATE_UNCONFIRMED_HOURS = 3
STATE_STUCK_HOURS = (
    24  # 3.59.0: a whole day unconfirmed is a stuck day, whatever the loops report
)
LOW_DISK_BYTES = 10_000_000_000  # 3.53.0: a backup stages a few GB of copies; 1 GB was too late to warn
LEARNING_QUIET_DAYS = (
    14  # 3.57.0: two weeks of conversations with no new fact about the human
)
# A passing hook run is reused briefly: the workspace polls problems every 30 s
# and each run spawns an interpreter. Failures are always re-run.
HOOK_PASS_REUSE_SECONDS = 300
_hook_passes = {}
# The same for the image servers: a working one is not asked again for ten
# minutes; one that failed is asked again after a minute.
PROBE_PASS_REUSE_SECONDS = 600
PROBE_FAIL_REUSE_SECONDS = 60
PROBE_TIMEOUT = 5
_probes = {}
# A sense that fails for a moment (a flaky weather service) is not news; one
# broken this long is.
SENSE_BROKEN_HOURS = 3
# Messages to the human that ended failed or unconfirmed, looked at this far back.
DELIVERY_LOOKBACK_HOURS = 6


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def expected_jobs(c):
    """The job names this profile should have, rendered from the kit manifest."""
    try:
        specs = json.loads(
            (KIT / "kit/templates/cron/manifest.json").read_text(encoding="utf-8")
        )["jobs"]
    except (OSError, ValueError):
        return {}
    out = {}
    for spec in specs:
        optional = spec.get("optional")
        if optional and not (c.image_timeline or (c.data / "image-timeline").exists()):
            continue
        out[spec["name"].replace("{{AGENT}}", c.agent)] = bool(spec.get("no_agent"))
    return out


def _jobs(c):
    try:
        return {
            j.get("name"): j
            for j in json.loads(
                (c.home / "cron/jobs.json").read_text(encoding="utf-8")
            )["jobs"]
        }
    except (OSError, ValueError, KeyError):
        return {}


def check_jobs(c, found):
    out = []
    for name, scripted in expected_jobs(c).items():
        job = found.get(name)
        if not job:
            out.append(f'the job "{name}" is missing')
            continue
        should_run = scripted or c.cron_active
        if should_run and not job.get("enabled"):
            out.append(f'"{name}" is paused, and it should be running')
        if job.get("enabled") and job.get("last_status") == "error":
            err = (job.get("last_error") or "").splitlines()
            out.append(f'"{name}" is failing: {(err[0] if err else "no detail")[:100]}')
    return out


# A routine run far past its own usual size. A model that explores instead of doing
# the job read about 2.9 million tokens a pulse where others read 0.3 million, and
# nothing said so until the allowance was the thing that noticed.
SPEND_LOOKBACK_HOURS = 2
SPEND_HISTORY_DAYS = 14
SPEND_MIN_HISTORY = 5
SPEND_FLOOR = 1_500_000
SPEND_FACTOR = 4


def check_spend(c, now, found=None):
    """Kit jobs whose latest runs used several times their usual tokens."""
    import sqlite3
    import statistics

    found = _jobs(c) if found is None else found
    path = c.home / "state.db"
    if not path.is_file():
        return []
    ids = {
        job["id"]: name
        for name, scripted in expected_jobs(c).items()
        if not scripted and (job := found.get(name)) and job.get("id")
    }
    if not ids:
        return []
    since = (now - dt.timedelta(days=SPEND_HISTORY_DAYS)).timestamp()
    recent = (now - dt.timedelta(hours=SPEND_LOOKBACK_HOURS)).timestamp()
    runs = {}
    with (
        contextlib.closing(
            sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        ) as db,
        db,
    ):
        for sid, started, model, used_in, cached, used_out in db.execute(
            "select id, started_at, model, input_tokens, cache_read_tokens, output_tokens "
            "from sessions where id like 'cron_%' and started_at >= ? and started_at <= ?",
            (since, now.timestamp()),
        ):
            job_id = sid.split("_")[1] if sid.count("_") >= 2 else ""
            if job_id not in ids or used_in is None:
                continue
            total = (used_in or 0) + (cached or 0) + (used_out or 0)
            runs.setdefault(job_id, []).append((started, total, model or ""))
    out = []
    for job_id, rows in runs.items():
        before = [t for s, t, _ in rows if s < recent]
        latest = [(t, m) for s, t, m in rows if s >= recent]
        if not latest:
            continue
        used, model = max(latest)
        usual = statistics.median(before) if len(before) >= SPEND_MIN_HISTORY else 0
        if used < SPEND_FLOOR or (usual and used < SPEND_FACTOR * usual):
            continue
        # Worded without the counts: the alert is repeated only when its text changes.
        out.append(
            f'"{ids[job_id]}" is using far more than usual on {model or "its model"}: '
            "one run reads several times what this job normally does. The model may be "
            "exploring instead of doing the job; compare models on the Models page"
        )
    return out


def check_state(c, now, found=None):
    # Nothing is expected to run while the schedule is paused by choice, so
    # saying the present is stale would be reporting the user's own decision
    # back to them as a fault.
    if not c.cron_active:
        return []
    try:
        from companion_presence import current, last_confirmed
    except ImportError:
        return []
    scene = current(c)
    if not scene:
        return [
            "no lived state has ever been recorded, though the loops are authorized"
        ]
    anchor = last_confirmed(c)
    if not anchor:
        return [
            "no model has ever confirmed the present; the script advancer is holding it alone"
        ]
    hours = (
        now - dt.datetime.fromisoformat(anchor["recorded_at"]).astimezone(now.tzinfo)
    ).total_seconds() / 3600
    if hours > STATE_UNCONFIRMED_HOURS:
        # A monitor-backed model job may intentionally suppress an agent run
        # when its fingerprint is unchanged. That is healthy no-change, not a
        # stale model. Alert only when the jobs that can refresh the state show
        # an actual failure or have themselves stopped running.
        jobs = found if found is not None else _jobs(c)
        refresh_names = (
            f"{c.agent} companion pulse",
            f"{c.agent} autonomy loop",
        )
        healthy_refresh = False
        for name in refresh_names:
            job = jobs.get(name)
            if not job or not job.get("enabled") or job.get("last_status") != "ok":
                continue
            stamp = job.get("last_run_at")
            if not stamp:
                continue
            try:
                age = (
                    now - dt.datetime.fromisoformat(stamp).astimezone(now.tzinfo)
                ).total_seconds() / 3600
            except (TypeError, ValueError):
                continue
            if age <= 1:
                healthy_refresh = True
                break
        if healthy_refresh and hours <= STATE_STUCK_HOURS:
            return []
        if healthy_refresh:
            # 3.59.0: the loops report ok but none confirmed the present all day: they run and write nothing.
            return [
                f"the present has not been confirmed by a model for {hours:.0f} hours "
                f'(last at {anchor["recorded_at"][:16]}), though its loops report ok: a loop that runs but '
                f"writes nothing (look at the pulse's and the autonomy loop's latest output)"
            ]
        return [
            f"the present has not been confirmed by a model for {hours:.0f} hours "
            f'(last at {anchor["recorded_at"][:16]}) and no healthy refresh loop ran recently'
        ]
    return []


def check_files(c):
    out = []
    checks = [
        ("SOUL.md", c.soul),
        ("PRESENCE.md", c.life / "PRESENCE.md"),
        ("ActiveContext.md", c.soul_dir / "ActiveContext.md"),
    ]
    for label, path in checks:
        try:
            if not path.exists():
                out.append(f"{label} is missing")
            elif not path.stat().st_size:
                out.append(f"{label} is empty")
        except OSError as exc:
            out.append(f"{label} is unreadable: {exc}")
    return out


def check_hook(c):
    hook = c.home / "hooks/companion-context.py"
    if not hook.exists():
        return ["the continuity hook is missing; every turn is running without context"]
    import time

    stat = hook.stat()
    version = (stat.st_mtime_ns, stat.st_size)
    passed = _hook_passes.get(str(hook))
    if (
        passed
        and passed[0] == version
        and time.monotonic() - passed[1] < HOOK_PASS_REUSE_SECONDS
    ):
        return []
    try:
        r = subprocess.run(
            [sys.executable, str(hook)],
            input="{}",
            capture_output=True,
            text=True,
            timeout=30,
            env={
                **os.environ,
                "HERMES_HOME": str(c.home),
                "COMPANION_HOME": str(c.home),
                "COMPANION_MEMORY_READ_ONLY": "1",
            },
            encoding="utf-8",
            errors="replace",
        )
        if r.returncode:
            return [
                f'the continuity hook exits {r.returncode}: {(r.stderr or "")[:100]}'
            ]
        if not isinstance(json.loads(r.stdout or "{}").get("context"), str):
            return ["the continuity hook returned no context"]
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return [f"the continuity hook failed: {exc}"]
    _hook_passes[str(hook)] = (version, time.monotonic())
    return []


def check_memory(c):
    try:
        from companion_memory import status

        return [
            f"{row['file']} is at {row['fraction']:.0%} of the Hermes memory cap; "
            f"new memories will start being refused"
            for row in status(c)
            if row["over_warn"]
        ]
    except (OSError, ValueError, ImportError):
        return []


def _stamp(c, text):
    try:
        at = dt.datetime.fromisoformat(str(text))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=_tz(c))


def _days_talked(c, since, now):
    """How many days in (since, now] hold a message from the human in the conversation archive."""
    import companion_archive as archive

    days, month = set(), dt.date(since.year, since.month, 1)
    while month <= dt.date(now.year, now.month, 1):
        path = archive.folder(c) / f"{month:%Y}" / f"{month:%Y-%m}.jsonl"
        try:
            with path.open(encoding="utf-8") as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    at = _stamp(c, row.get("at")) if row.get("who") == "owner" else None
                    if at and since < at <= now:
                        days.add(at.astimezone(_tz(c)).date())
        except OSError:
            pass
        month = (month.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return len(days)


def check_learning(c, now):
    """3.57.0: she stops learning about the human. A companion could learn steadily for a month and then
    almost stop (a refusal bug, fixed in 3.51.1, was one cause), and nothing said so. A companion that has learned
    before (ten facts, a month in) but nothing new for two weeks of conversations is reported; a retraction is not
    learning, and with no conversations the silence is expected."""
    stamps = []
    try:
        with (pathlib.Path(c.human_dir) / "facts.jsonl").open(encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("kind", "human_fact") == "human_fact":
                    at = _stamp(c, row.get("recorded_at"))
                    if at:
                        stamps.append(at)
    except OSError:
        return []
    if len(stamps) < 10:
        return []
    first, last = min(stamps), max(stamps)
    quiet = now - last
    if quiet < dt.timedelta(days=LEARNING_QUIET_DAYS) or now - first < dt.timedelta(
        days=2 * LEARNING_QUIET_DAYS
    ):
        return []
    talked = _days_talked(c, last, now)
    if talked < 3:
        return []
    return [
        f"{c.agent} has learned no new fact about {c.human} in {quiet.days} days (the last on "
        f"{last.astimezone(_tz(c)):%b} {last.astimezone(_tz(c)).day}), though they talked on {talked} of them: "
        f"look for refused writes in the facts ledger and check that the check-in job still writes"
    ]


def check_disk(c):
    try:
        free = shutil.disk_usage(c.data if c.data.exists() else c.vault.parent).free
    except OSError:
        return []
    if free < LOW_DISK_BYTES:
        return [
            f"only {free/1e9:.1f} GB free where the vault lives; writes will start failing"
        ]
    return []


def _probe(url):
    """(ok, why) for one GET, reusing a recent answer (see PROBE_*_REUSE_SECONDS)."""
    import time
    import urllib.error
    import urllib.request

    cached = _probes.get(url)
    if cached:
        ok, why, at = cached
        reuse = PROBE_PASS_REUSE_SECONDS if ok else PROBE_FAIL_REUSE_SECONDS
        if time.monotonic() - at < reuse:
            return ok, why
    try:
        with urllib.request.urlopen(url, timeout=PROBE_TIMEOUT) as response:
            ok, why = 200 <= response.status < 300, f"HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        ok, why = False, f"HTTP {exc.code}"
    except (urllib.error.URLError, OSError, ValueError) as exc:
        ok, why = False, str(getattr(exc, "reason", exc))
    _probes[url] = (ok, why, time.monotonic())
    return ok, why


def check_photos(c):
    """Whether the image servers her photos are routed to answer at all.

    Her photo setting once pointed at a server that had stopped, and every
    photo failed for a day: she said her camera was not answering, and nothing
    else said anything. Only ComfyUI endpoints are asked; a hosted provider has
    no cheap way to ask, and its failures show up as failing jobs."""
    if c.image_mode == "none" and not c.image_timeline:
        return []
    try:
        import companion_media

        data = companion_media.effective(c)
    except (OSError, ValueError, ImportError):
        return []
    used = {v for v in (data.get("routes") or {}).values() if v}
    if data.get("default_preset"):
        used.add(data["default_preset"])
    servers = sorted(
        {
            str(p["endpoint"]).rstrip("/")
            for p in data.get("presets") or []
            if p.get("id") in used
            and p.get("provider") == "comfyui"
            and p.get("endpoint")
        }
    )
    out = []
    for server in servers:
        ok, why = _probe(server + "/system_stats")
        if not ok:
            out.append(
                f"photos: the image server at {server} is not answering ({why}); "
                "every photo will fail until it is back"
            )
    return out


def check_senses(c, now):
    """Senses switched on whose source has stopped working for a while."""
    try:
        import companion_sensors

        broken = companion_sensors.broken_senses(c)
    except (OSError, ValueError, ImportError):
        return []
    out = []
    for name in c.sensors or []:
        row = broken.get(name)
        if not isinstance(row, dict) or not row.get("since"):
            continue
        try:
            since = dt.datetime.fromisoformat(row["since"]).astimezone(now.tzinfo)
        except (TypeError, ValueError):
            continue
        if (now - since).total_seconds() >= SENSE_BROKEN_HOURS * 3600:
            out.append(
                f"the {name} sense has not worked since {since.strftime('%a %H:%M')}: "
                f"{str(row.get('reason') or 'no detail')[:120]}"
            )
    return out


def check_delivery(c, now):
    """Messages to the human that failed lately, when none got through after them.

    A send whose delivery was not confirmed most likely arrived (a slow photo
    upload), so unconfirmed ones count only from the second in a row."""
    try:
        import companion_outbox

        rows = companion_outbox.fold(c)
    except (OSError, ValueError, ImportError):
        return []
    cutoff = now - dt.timedelta(hours=DELIVERY_LOOKBACK_HOURS)
    recent = []
    for row in rows:
        try:
            at = dt.datetime.fromisoformat(row.get("decided_at") or "")
        except ValueError:
            continue
        if at.astimezone(now.tzinfo) >= cutoff and row.get("status") in (
            "sent",
            "failed",
            "unknown",
        ):
            recent.append((at, row))
    if not recent:
        return []
    recent.sort(key=lambda pair: pair[0])
    last_sent = max((at for at, row in recent if row["status"] == "sent"), default=None)
    failed = [
        row
        for at, row in recent
        if row["status"] in ("failed", "unknown")
        and (last_sent is None or at > last_sent)
    ]
    if not any(row["status"] == "failed" for row in failed) and len(failed) < 2:
        return []
    detail = str(failed[-1].get("detail") or failed[-1].get("status"))[:120]
    return [
        f"{len(failed)} message(s) to {c.human} did not get through lately: {detail}"
    ]


ARCHIVE_BEHIND_HOURS = (
    3  # messages older than this, not yet in the conversation archive
)
VAULT_COMMIT_HOURS = 12  # changes waiting this long without a vault commit
CHAPTER_LATE_DAYS = (
    5  # a month over this long without its chapter (when the story job exists)
)
BACKUP_STALE_HOURS = (
    36  # a backup that reports itself (state/vault-backup-last.json) this old
)
# A restore drill that reports itself (state/restore-drill-last.json): weekly, with two days' grace.
RESTORE_DRILL_STALE_DAYS = 9
RECALL_DRILL_DAYS = 7  # how often her recall is tried against things they said long ago
RECALL_DRILL_TRIES = 5
RECALL_DRILL_MIN_AGE_DAYS = (
    30  # only lines at least this old: the drill is about the far past
)


def recall_drill_path(c):
    return pathlib.Path(c.home) / "state" / "recall-drill.json"


def _drill_sample(c, now, tries, rng):
    """A uniform random handful of their own lines (six words or more) from the vault's conversation archive, at
    least RECALL_DRILL_MIN_AGE_DAYS old, read as a stream (reservoir sampling) so a decade of months costs no memory.
    """
    cutoff = now - dt.timedelta(days=RECALL_DRILL_MIN_AGE_DAYS)
    picks, seen = [], 0
    import companion_archive as archive

    for path in sorted(archive.folder(c).glob("*/*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                row = json.loads(line)
                at = dt.datetime.fromisoformat(str(row.get("at")))
            except (ValueError, TypeError):
                continue
            if at.tzinfo is None:
                at = at.replace(tzinfo=now.tzinfo)
            text = str(row.get("text") or "")
            if row.get("who") != "owner" or at > cutoff or len(text.split()) < 6:
                continue
            seen += 1
            item = {"session": row.get("session"), "at": at, "text": text}
            if len(picks) < tries:
                picks.append(item)
            else:
                j = rng.randrange(seen)
                if j < tries:
                    picks[j] = item
    return picks


def _drill_found(row, result):
    """Did a recall result bring back this very line: the same session within two minutes, or its own words."""
    head = " ".join(row["text"].split())[:48].lower()
    for r in result.get("results") or []:
        stamp = r.get("timestamp")
        if stamp is None and r.get("recorded_at"):
            try:
                stamp = dt.datetime.fromisoformat(str(r["recorded_at"])).timestamp()
            except ValueError:
                stamp = None
        if (
            r.get("session") == row["session"]
            and stamp
            and abs(stamp - row["at"].timestamp()) <= 120
        ):
            return True
        if head and head[:32] in " ".join(str(r.get("excerpt") or "").split()).lower():
            return True
    return False


def recall_drill(c, now, tries=RECALL_DRILL_TRIES, rng=None):
    """Try her recall the way she uses it: a few of their own lines from at least a month ago, each searched by its
    most distinctive words. Returns {"at", "tried", "found", "missed": [dates]} and keeps it in state/recall-drill.json.
    No model is called; only her own search runs."""
    import random

    import companion_recall as recall

    rng = rng or random.Random()
    rows = _drill_sample(c, now, tries, rng)
    stop = recall.stopwords(c)
    found, missed = 0, []
    for row in rows:
        words = sorted(
            recall.terms(row["text"], stop, limit=12), key=lambda w: (-len(w), w)
        )[:4]
        try:
            result = recall.search(c, " ".join(words), limit=12, seconds=3.0, now=now)
        except (
            Exception
        ):  # noqa: BLE001 -- a search that breaks is a miss, which is the point
            result = {}
        if _drill_found(row, result):
            found += 1
        else:
            missed.append(row["at"].date().isoformat())
    report = {
        "at": now.isoformat(),
        "tried": len(rows),
        "found": found,
        "missed": missed,
    }
    path = recall_drill_path(c)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report), encoding="utf-8")
    return report


def check_recall(c, now):
    """Her recall, tried once a week against things they said long ago; the last drill's verdict until the next."""
    try:
        last = json.loads(recall_drill_path(c).read_text(encoding="utf-8"))
        at = dt.datetime.fromisoformat(str(last.get("at")))
        if at.tzinfo is None:
            at = at.replace(tzinfo=now.tzinfo)
    except (OSError, ValueError, TypeError):
        last, at = None, None
    if last is None or now - at >= dt.timedelta(days=RECALL_DRILL_DAYS):
        try:
            last = recall_drill(c, now)
        except (
            Exception
        ):  # noqa: BLE001 -- no archive yet, or one this check cannot read
            return []
    tried, found = int(last.get("tried") or 0), int(last.get("found") or 0)
    if tried >= 3 and tried - found >= 2:
        days = ", ".join((last.get("missed") or [])[:3])
        return [
            f"her recall missed {tried - found} of {tried} things {c.human} said a month or more ago (from {days}); "
            "her memory search may be broken (companion_watch.py --recall-drill tries again now)"
        ]
    return []


def check_keeping(c, now):
    """Is her memory still being kept? The conversation archive keeping up with the conversations, the vault being
    committed, last month's chapter written, and a backup that reports itself still succeeding. A memory meant to
    last decades fails quietly, so these are checked every hour like everything else here.
    """
    out = []
    # The archive: a message from hours ago that it has not copied means the vault commit job has stopped.
    try:
        import companion_archive as archive
        import companion_transcript as transcript

        after_stamp, after_id, _days = archive._cursor(c)
        cutoff = now.timestamp() - ARCHIVE_BEHIND_HOURS * 3600

        def first_waiting(view):
            if view is None:
                return None
            for record in view.forward(after_stamp, after_id, cutoff):
                return record
            return None

        waiting = transcript.owner_evidence(c, first_waiting)
        if waiting is not None:
            since = dt.datetime.fromtimestamp(waiting.occurred_at, now.tzinfo)
            out.append(
                f"the conversation archive is behind: messages since {since:%Y-%m-%d %H:%M} are not in the vault yet "
                "(the vault commit job copies them)"
            )
    except Exception:  # noqa: BLE001 -- no store yet, or a store this check cannot read
        pass
    # The vault's own history: changes sitting uncommitted for half a day.
    try:
        import companion_vault as vault

        root = pathlib.Path(c.vault)
        if vault.is_repo(root):
            status = vault._git(root, "status", "--porcelain")
            last = vault._git(root, "log", "-1", "--format=%ct")
            if (
                status.returncode == 0
                and status.stdout.strip()
                and last.returncode == 0
                and last.stdout.strip()
            ):
                hours = (now.timestamp() - int(last.stdout.strip())) / 3600
                if hours >= VAULT_COMMIT_HOURS:
                    out.append(
                        f"the vault has changes waiting and no commit for {hours:.0f} hours"
                    )
    except Exception:  # noqa: BLE001
        pass
    # Last month's chapter, when the story job is there to write it.
    try:
        import companion_chapters as chapters

        story = _jobs(c).get(f"{c.agent} story")
        if story is not None:
            piece = chapters.next_piece(c, now)
            if piece and piece["kind"] == "month":
                year, month = int(piece["what"][:4]), int(piece["what"][5:7])
                due = dt.datetime(
                    year + (month == 12), month % 12 + 1, 1, tzinfo=now.tzinfo
                )
                # A month older than the story job was owed from the day the job arrived, not from its own
                # end: a long history catching up is not a story that is late.
                try:
                    created = dt.datetime.fromisoformat(str(story.get("created_at")))
                    if created.tzinfo is None:
                        created = created.replace(tzinfo=now.tzinfo)
                    due = max(due, created)
                except (TypeError, ValueError):
                    pass
                if now - due >= dt.timedelta(days=CHAPTER_LATE_DAYS):
                    out.append(
                        f"her chapter for {piece['label']} is {(now - due).days} days overdue "
                        "(the story job writes it; see its last run)"
                    )
    except Exception:  # noqa: BLE001
        pass
    # A backup script may report itself in state/vault-backup-last.json ({"ok": bool, "at": ISO, "error": ...}).
    try:
        report = json.loads(
            (pathlib.Path(c.home) / "state" / "vault-backup-last.json").read_text(
                encoding="utf-8"
            )
        )
        at = dt.datetime.fromisoformat(str(report.get("at")))
        if at.tzinfo is None:
            at = at.replace(tzinfo=now.tzinfo)
        if report.get("ok") is False:
            out.append(
                f"the last backup failed: {str(report.get('error') or 'no reason given')[:120]}"
            )
        elif now - at >= dt.timedelta(hours=BACKUP_STALE_HOURS):
            out.append(f"no backup for {(now - at).total_seconds() / 3600:.0f} hours")
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    # A restore drill may report itself the same way, in state/restore-drill-last.json: a backup never restored is a
    # hope, and one restored every week (into a scratch folder, checked, and deleted) is a fact.
    try:
        report = json.loads(
            (pathlib.Path(c.home) / "state" / "restore-drill-last.json").read_text(
                encoding="utf-8"
            )
        )
        at = dt.datetime.fromisoformat(str(report.get("at")))
        if at.tzinfo is None:
            at = at.replace(tzinfo=now.tzinfo)
        if report.get("ok") is False:
            out.append(
                "the last restore drill failed (the backup may not restore): "
                + str(report.get("error") or "no reason given")[:120]
            )
        elif now - at >= dt.timedelta(days=RESTORE_DRILL_STALE_DAYS):
            out.append(f"no restore drill for {(now - at).days} days")
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return out


def problems(c, now=None):
    now = now or dt.datetime.now(_tz(c))
    found = _jobs(c)
    out = []
    for check in (
        lambda: check_jobs(c, found),
        lambda: check_state(c, now, found),
        lambda: check_spend(c, now, found),
        lambda: check_files(c),
        lambda: check_hook(c),
        lambda: check_memory(c),
        lambda: check_disk(c),
        lambda: check_learning(c, now),
        lambda: check_photos(c),
        lambda: check_senses(c, now),
        lambda: check_delivery(c, now),
        lambda: check_keeping(c, now),
        lambda: check_recall(c, now),
    ):
        try:
            out += check()
        except Exception as exc:
            out.append(f"a health check itself failed: {exc}")
    return out


def _record_healed(c, now, healed):
    """What the watch mended, kept beside its state for Diagnostics: the last twenty."""
    path = pathlib.Path(c.home) / "state" / "companion-watch-healed.jsonl"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = (
            path.read_text(encoding="utf-8").splitlines()[-19:] if path.exists() else []
        )
        rows.append(
            json.dumps({"at": now.isoformat(timespec="seconds"), "done": healed})
        )
        atomic_write(path, "\n".join(rows) + "\n")
    except OSError:
        pass


def _state_path(c):
    return c.home / "state/companion-watch.json"


def write_ambient(c, found, now):
    """So she can tell she is unwell, in the same place every other sense arrives."""
    path = c.soul_dir / "ambient/health.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not found:
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass
        return
    atomic_write(
        path,
        "Something about your own machinery is not working right now:\n\n"
        + "\n".join(f"- {p}" for p in found)
        + "\n\nThis is yours to know, not a script to read out. It is a reason to say you feel "
        "off, or that you lost some hours, rather than to explain cron to anyone.\n",
    )


def heal_keeping(c, now):
    """Mend what keeping her memory can mend by itself, before anyone is told: copy the conversations the archive
    missed, and commit a vault left with changes waiting. Both are what the vault commit job does every fifteen
    minutes, so running them here is safe; it is how her memory recovers on its own when that job was paused or
    failed for a while. Returns what was done (empty when nothing needed it)."""
    done = []
    found = check_keeping(c, now)
    if any("conversation archive is behind" in p for p in found):
        try:
            import companion_archive as archive

            copied = archive.update(c, now=now).get("copied", 0)
            if copied:
                done.append(f"copied {copied} message(s) the archive had missed")
        except Exception:  # noqa: BLE001 -- reported below if it is still behind
            pass
    if any("the vault has changes waiting" in p for p in found):
        try:
            import companion_vault as vault

            if vault.commit(
                c, now=now, message="health watch: changes left waiting"
            ).get("committed"):
                done.append("committed the vault's waiting changes")
        except Exception:  # noqa: BLE001
            pass
    return done


def run(c, now=None, renotify=RENOTIFY_SECONDS, notify=None, record=True):
    """Check, and when `notify` is given, deliver an alert through it.

    Nothing is recorded as notified until a delivery actually succeeded, so an
    alert held for quiet hours or lost to a failed send is tried again next run.
    """
    now = now or dt.datetime.now(_tz(c))
    try:
        healed = heal_keeping(c, now)
    except Exception:  # noqa: BLE001 -- mending is a bonus; the checks below still run
        healed = []
    if healed:
        _record_healed(c, now, healed)
    found = problems(c, now)
    write_ambient(c, found, now)
    path = _state_path(c)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    signature = " | ".join(sorted(found))
    if not found:
        if state.get("signature"):
            atomic_write(
                path,
                json.dumps(
                    {"signature": "", "recovered_at": now.isoformat()}, indent=2
                ),
            )
            return {"healthy": True, "recovered": True, "message": ""}
        return {"healthy": True, "recovered": False, "message": ""}
    last = state.get("at")
    try:
        since = (
            (now - dt.datetime.fromisoformat(last)).total_seconds() if last else None
        )
    except ValueError:
        since = None
    if state.get("signature") == signature and since is not None and since < renotify:
        return {
            "healthy": False,
            "repeat_suppressed": True,
            "message": "",
            "problems": found,
        }
    message = (
        f"{c.agent} is not well right now:\n"
        + "\n".join(f"- {p}" for p in found)
        + f'\n\nRun: companion --home "{c.home}" doctor'
    )
    result = {
        "healthy": False,
        "repeat_suppressed": False,
        "message": message,
        "problems": found,
    }
    if notify is not None:
        from companion_outreach import in_quiet_hours

        if in_quiet_hours(c, now.astimezone(_tz(c))):
            return {
                **result,
                "held": f"quiet hours until {c.quiet_end}",
                "delivered": False,
            }
        ok, detail = notify(c, message)
        result.update(delivered=ok, delivery=detail)
        if not ok:
            return result
    # A look by hand (--json) must not count as having told anyone.
    if record:
        atomic_write(
            path, json.dumps({"signature": signature, "at": now.isoformat()}, indent=2)
        )
    return result


def webhook_send(c, title, body, timeout=15):
    """POST one alert to the profile's webhook: (ok, detail). Never raises.

    JSON carries title, body and message (for push services that expect either);
    "text" is the plain body with a Title header, which is what ntfy reads.
    """
    import urllib.request

    headers = {"User-Agent": "tamanitomo"}
    if c.alerts_webhook_token_file:
        try:
            token = (
                pathlib.Path(c.alerts_webhook_token_file)
                .expanduser()
                .read_text(encoding="utf-8")
                .strip()
            )
        except OSError as exc:
            return False, f"webhook token unreadable ({exc.__class__.__name__})"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    if c.alerts_webhook_format == "text":
        data = body.encode("utf-8")
        headers["Content-Type"] = "text/plain; charset=utf-8"
        # Header values are Latin-1; a name outside it would fail the whole send.
        headers["Title"] = title.encode("latin-1", "replace").decode("latin-1")
        headers["Tags"] = "warning"
    else:
        data = json.dumps(
            {
                "title": title,
                "body": body,
                "message": body,
                "data": {"kind": "tamanitomo-health", "agent": c.agent},
            }
        ).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        c.alerts_webhook, data=data, headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300, f"webhook answered {response.status}"
    except Exception as exc:
        return False, f"webhook failed ({exc.__class__.__name__})"


def notifier(c):
    """How this profile hears about trouble beyond the app, or None for the app alone.

    One delivery that worked counts as told: a webhook that keeps failing must not
    turn a chat alert into one every hour."""
    sends = []
    if c.alerts == "chat":
        from companion_dispatch import hermes_send

        sends.append(hermes_send)
    if c.alerts_webhook:
        sends.append(
            lambda c, message: webhook_send(c, f"{c.agent} needs a look", message)
        )
    if not sends:
        return None

    def notify(c, message):
        results = [send(c, message) for send in sends]
        return any(ok for ok, _ in results), "; ".join(str(d) for _, d in results)

    return notify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home", type=pathlib.Path)
    p.add_argument(
        "--json", action="store_true", help="report even when healthy, as JSON"
    )
    p.add_argument(
        "--recall-drill",
        action="store_true",
        help="try her recall now against a few things said a month or more ago",
    )
    a = p.parse_args()
    c = cc.load(a.home)
    if a.recall_drill:
        report = recall_drill(c, dt.datetime.now(_tz(c)))
        print(
            f"her recall found {report['found']} of {report['tried']} lines from a month or more ago"
            + (
                f"; missed lines from {', '.join(report['missed'])}"
                if report["missed"]
                else ""
            )
        )
        return 0
    if a.json:
        print(json.dumps(run(c, record=False), ensure_ascii=False, indent=2))
        return 0
    result = run(c, notify=notifier(c))
    # Local job output: kept for `hermes cron` history, never the delivery path.
    if result["message"]:
        print(
            result["message"]
            + ("\n\n[" + (result.get("held") or result.get("delivery") or "") + "]")
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main() or 0)
    except (ValueError, OSError) as e:
        print(f"{e}", file=sys.stderr)
        sys.exit(1)
