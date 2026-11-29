#!/usr/bin/env python3
"""Deliver queued outreach through deterministic checks without an LLM.

A model may write a proposed message, but this maintenance job decides whether
it may leave the outbox. It checks expiry, not-before time, recipient, content
permissions, quiet hours and the durable daily allowance. High priority or
recent recorded human activity (or, with the sleep sense, a wearable saying they are up for the day) can
permit delivery during quiet hours, and a wearable saying they sleep holds the rest outside them; neither
exception raises the daily cap. At most one message is dispatched per run so a
backlog cannot arrive as a burst.

A nonblocking run lock permits only one dispatcher per life directory. Durable
attempt records distinguish claiming an entry, reserving a daily slot and
starting transport. If a process disappears after transport may have started,
recovery records an unknown outcome and never automatically sends it again.
Failed or uncertain delivery retains its slot: an unconfirmed send must not
become a duplicate message through a retry.

This is local outbox bookkeeping, separate from interactive companion chat.
It calls no language model and can continue applying the same boundaries while
inference providers are unavailable. All dispatcher processes sharing one life
directory must follow the same locking and attempt protocol.
"""

from __future__ import annotations
import argparse
import contextlib
import datetime as dt
import json
import os
import pathlib
import secrets
import subprocess
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc
import companion_outbox as outbox
import companion_outreach as outreach
from companion_platform import file_lock, hermes_command

RUN_LOCK = ".dispatch.run.lock"
# Hermes `error` strings verified to be returned BEFORE any platform adapter is called
# (observation O-7). Empty until a Hermes source reference is recorded for an entry:
# until then every reported error is `unknown`, never a definite failure.
PRE_PLATFORM_ERRORS = ()


def _hook(name):
    """Test seam at each crash boundary (delivery recovery). A no-op in production; a
    test replaces it to kill the process there. No environment variable is read (U6)."""


def run_lock_path(c):
    return pathlib.Path(c.life) / RUN_LOCK


def _tz(c):
    try:
        return ZoneInfo(c.timezone)
    except Exception:
        return ZoneInfo("UTC")


def recently_active(c, now, minutes=None):
    """Did the human write in the last few minutes?

    Read from the thread sensor (`ambient/thread.json`) when it is on. Absent, the
    honest answer is "we do not know", which means the sleep window stands. Until
    3.22 this read `relationship-thread.json`, a name nothing writes, so being
    visibly awake never lifted the window.
    """
    minutes = c.sleep_grace_minutes if minutes is None else minutes
    if not minutes:
        return False
    data = None
    for name in ("thread.json", "relationship-thread.json"):
        try:
            data = json.loads(
                (c.soul_dir / "ambient" / name).read_text(encoding="utf-8")
            )
            break
        except (OSError, ValueError):
            continue
    import companion_thread

    # A private stretch off the record (ambient/off-record.json) is talking too, and newer than the sensor's file.
    said = [data.get("last_from_human")] if isinstance(data, dict) else []
    said += [s.get("last_from_human") for s in companion_thread.off_record(c)]
    times = []
    for last in said:
        if not last:
            continue
        try:
            when = dt.datetime.fromisoformat(str(last))
        except ValueError:
            continue
        times.append(when if when.tzinfo else when.replace(tzinfo=_tz(c)))
    if not times:
        return False
    return (now - max(times)).total_seconds() <= minutes * 60


def wearable_says(c, now):
    """(asleep, up for the day) from a fresh wearable (companion_body, the sleep sense), or (None, False) when
    nothing says. The sense is a nicety: delivery never depends on it working."""
    try:
        import companion_body

        return companion_body.asleep(c, now), companion_body.up_for_the_day(c, now)
    except Exception:  # noqa: BLE001
        return None, False


def verdict(c, entry, now):
    """Whether this message goes now, and if not, what becomes of it."""
    if outbox.expired(entry, now):
        return {
            "action": "expire",
            "reason": "past its expiry; a stale message is never sent late",
        }
    if outbox.held_until(entry, now):
        return {"action": "hold", "reason": f"not before {entry['not_before'][11:16]}"}
    try:
        outbox.check_target(entry.get("target"), c.human, outbox.default_target(c))
    except ValueError as exc:
        return {"action": "withhold", "reason": str(exc)}
    permission = c.may_send(entry.get("content", "text"))
    if permission == "no":
        return {
            "action": "withhold",
            "reason": f"unprompted {entry.get('content')} is switched off for this companion",
        }
    if permission == "ask" and entry.get("content") != "text":
        return {
            "action": "withhold",
            "reason": f"{entry.get('content')} is set to ask: offer it in words, do not attach it unasked",
        }
    if entry.get("content", "text") != "text":
        try:
            import companion_gates

            ready = companion_gates.may_send(
                c, companion_gates.stage_now(c, now), entry.get("content")
            )
        except Exception:
            ready = True
        if not ready:
            return {
                "action": "withhold",
                "reason": f"unprompted {entry.get('content')} waits until you are Friends; until then only when asked",
            }
    import companion_thread

    if entry.get("priority") != "high" and companion_thread.off_record_open(c, now):
        # They are talking privately right now: nothing unprompted interrupts; its own expiry decides later.
        return {
            "action": "hold",
            "reason": f"you and {c.human} are talking off the record; it waits until that is over",
        }
    asleep = outreach.in_quiet_hours(c, now)
    sleeping, up = wearable_says(c, now)
    # Up for the day by the wearable lifts quiet hours the way writing to her does (only in the night's last hours).
    awake = asleep and (recently_active(c, now) or up)
    if asleep and entry.get("priority") != "high" and not awake:
        return {"action": "hold", "reason": f"quiet hours until {c.quiet_end}"}
    if not asleep and sleeping is True and entry.get("priority") != "high":
        # A lie-in or a nap: it waits until they wake, and its own expiry decides whether it is still worth it.
        return {
            "action": "hold",
            "reason": f"{c.human} is asleep, by the wearable; it waits until {c.h_subj()} wakes",
        }
    # The quiet-hours bypass is exactly that. The daily cap still applies, because
    # a cap the user set is not a bedtime and being awake does not raise it.
    urgent = entry.get("priority") == "high" or awake
    decision = outreach.decide(c, now, urgent=urgent)
    if not decision["allowed"]:
        # A cap reached today is a hold, not a drop: it may still be in time
        # tomorrow, and the expiry decides that rather than this code.
        return {"action": "hold", "reason": decision["reason"], "urgent": urgent}
    return {"action": "send", "reason": decision["reason"], "urgent": urgent}


def review_hold(c, entry):
    """Why an image may not go, or '' when it may. Never claims a slot."""
    if not pathlib.Path(entry["media_path"]).exists():
        return ""  # deliver() reports this
    from companion_media_review import ensure_delivery

    try:
        ensure_delivery(c, entry["media_path"], entry.get("body", ""))
    except Exception as exc:
        return "image held by pre-delivery review: " + str(exc)[:200]
    return ""


def deliver(c, entry):
    """Hand it to Hermes exactly once. Returns the outcome record (see classify()).
    A local check that stops it BEFORE Hermes is called is a definite `failed`."""
    body = entry["body"]
    private = False
    if entry.get("media_path"):
        if not pathlib.Path(entry["media_path"]).exists():
            return {
                "outcome": "failed",
                "detail": "the file to send is gone",
                "not_dispatched": True,
            }
        if entry.get("content") == "image":
            from companion_media_review import ensure_delivery

            try:
                ensure_delivery(c, entry["media_path"], body)
            except Exception:
                return {
                    "outcome": "failed",
                    "not_dispatched": True,
                    "detail": "image held: pre-delivery review did not pass; inspect it in Photos",
                }
        if entry.get("content") == "image":
            private = private_photo(entry["media_path"])
            worn = None if private else wearable_photo(c, entry)
            if worn:
                return worn
        body = f"MEDIA:{entry['media_path']}\n{body}"
    target = entry.get("target") or outbox.default_target(c)
    if private and target == "watch":
        target = outbox.default_target(
            c
        )  # an intimate photo: the chat only, never a device
    if target == "watch":
        return device_send_result(c, entry)
    return hermes_send_result(c, body, target)


def private_photo(path):
    """An intimate render, or one the scanner rated adult or was unsure about: the chat only, never what they wear or a
    watch (anyone nearby can see a wearable's screen). Unreadable metadata counts as private: the chat is always safe.
    """
    try:
        import companion_media_review as review

        meta = review.metadata(pathlib.Path(path))
    except Exception:  # noqa: BLE001
        return True
    if meta.get("intimate") or meta.get("rating") == "nsfw":
        return True
    # "unknown" is also what an image never scanned reads as; only a scan that looked and was unsure counts
    return meta.get("rating") == "unknown" and bool(meta.get("review"))


def wearable_photo(c, entry):
    """Her photo to what they wear, while they wear it (wearable_photos): the bridge takes it only then, shows it once
    and it never reaches the chat; a `sent` record, or None to send it to the chat as always (off, not worn, not
    online, no bridge)."""
    if not getattr(c, "wearable_photos", False) or not getattr(
        c, "device_bridge_url", ""
    ):
        return None
    import companion_watchalong as watchalong

    places, _why = watchalong.device_send(
        c,
        entry.get("body") or "",
        "message",
        "wearable-worn",
        entry.get("id") or "",
        photo=entry["media_path"],
    )
    if places:
        return {
            "outcome": "sent",
            "detail": "reached the wearable they wear (shown once; not sent to the chat)",
        }
    return None


def device_send_result(c, entry):
    """The human's watch, through the device bridge: a confirmed delivery is `sent`, a
    bridge that did not take it is `failed` (nothing was shown), never a guess."""
    import companion_watchalong as watchalong

    if not getattr(c, "device_bridge_url", ""):
        return {
            "outcome": "failed",
            "detail": "no device bridge is set up",
            "not_dispatched": True,
        }
    reached = watchalong.to_device(
        c, entry["body"], entry.get("buzz") or "message", "auto", entry.get("id") or ""
    )
    if reached:
        return {"outcome": "sent", "detail": f"reached {reached}"}
    return {"outcome": "failed", "detail": "the device bridge did not take it"}


def _env(c):
    env = {**os.environ, "HERMES_HOME": str(c.home), "PYTHONUTF8": "1"}
    if c.profile:
        prefixes = (
            "TELEGRAM_",
            "DISCORD_",
            "SLACK_",
            "SIGNAL_",
            "WHATSAPP_",
            "MATRIX_",
            "WEIXIN_",
            "FEISHU_",
            "DINGTALK_",
            "NTFY_",
            "SIMPLEX_",
            "QQBOT_",
            "YUANBAO_",
        )
        env = {k: v for k, v in env.items() if not k.startswith(prefixes)}
    return env


def classify(target, returncode=None, stdout="", stderr="", error=None):
    """Delivery outcome recording. Only a confirmed success is `sent`;
    `skipped` is `withheld`; an error on the verified pre-platform list is `failed`; every
    other error, a timeout, an OS error, a kill, non-JSON output or a non-zero exit is
    `unknown`. Nothing here ever leads to a resend."""
    record = {
        "platform": str(target).split(":", 1)[0],
        "requested_target": target,
        "recipient_resolved": None,
        "message_id": None,
        "id_scope": "last_chunk",
        "mirrored": None,
    }
    if error is not None:
        code = "timeout" if isinstance(error, subprocess.TimeoutExpired) else "os_error"
        return {
            "outcome": "unknown",
            "error_code": code,
            "delivery": record,
            "detail": f"delivery not confirmed ({code}: {str(error)[:160]}); the slot is kept and it is not retried",
        }
    try:
        payload = json.loads(stdout or "")
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        for key in ("chat_id", "recipient"):
            if isinstance(payload.get(key), (str, int)) and not isinstance(
                payload.get(key), bool
            ):
                record["recipient_resolved"] = payload[key]
                break
        if isinstance(payload.get("message_id"), (str, int)) and not isinstance(
            payload.get("message_id"), bool
        ):
            record["message_id"] = payload["message_id"]
        if isinstance(payload.get("mirrored"), bool):
            record["mirrored"] = payload["mirrored"]
    if not isinstance(payload, dict):
        return {
            "outcome": "unknown",
            "error_code": "no_json",
            "delivery": record,
            "detail": f"delivery not confirmed (exit {returncode}, no result from Hermes: "
            f'{(stderr or "").strip()[-160:]}); the slot is kept and it is not retried',
        }
    error_text = payload.get("error")
    if payload.get("success") is True and payload.get("skipped") and not error_text:
        return {
            "outcome": "withheld",
            "delivery": record,
            "detail": f"Hermes skipped it: {str(payload.get('reason') or payload.get('skipped'))[:200]}",
        }
    if returncode == 0 and payload.get("success") is True and not error_text:
        record["id_missing"] = record["message_id"] is None
        return {"outcome": "sent", "delivery": record, "detail": "sent"}
    if error_text and str(error_text) in PRE_PLATFORM_ERRORS:
        return {
            "outcome": "failed",
            "error_code": "pre_platform",
            "delivery": record,
            "not_dispatched": True,
            "detail": f"delivery failed before any platform call ({str(error_text)[:200]})",
        }
    # A photo upload that timed out on this side, with nothing else to send: Telegram
    # had usually taken it anyway. Read as "failed", the companion re-sent it twice.
    warnings = (
        payload.get("warnings") if isinstance(payload.get("warnings"), list) else []
    )
    if (
        error_text
        and "No deliverable" in str(error_text)
        and warnings
        and all("timed out" in str(w).lower() for w in warnings)
    ):
        return {
            "outcome": "unknown",
            "error_code": "upload_timeout",
            "delivery": record,
            "detail": "the upload timed out on this side, which usually still delivers; "
            "count it as sent and do not send it again",
        }
    # Keep Hermes's own reason: "failed or unconfirmed" alone sent the last
    # investigation into the logs to find a target Hermes had named plainly.
    why = error_text or (stderr or "").strip()[-200:] or f"exit {returncode}"
    return {
        "outcome": "unknown",
        "error_code": "hermes_error" if error_text else "unconfirmed",
        "delivery": record,
        "detail": f"delivery not confirmed ({str(why)[:200]}); it may well have arrived, so it is not "
        "sent again: do not queue it again, and ask if it matters",
    }


def _invoke(c, body, target):
    """The one call that can reach a platform. Tests replace this with a delivery double."""
    return subprocess.run(
        hermes_command("send", "--to", target, "--json"),
        input=body,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        env=_env(c),
    )


def hermes_send_result(c, body, target=None):
    """One native Hermes send with this profile's own credentials, classified; no target: her usual channel."""
    target = target or outbox.default_target(c)
    try:
        proc = _invoke(c, body, target)
    except (OSError, subprocess.SubprocessError) as exc:
        return classify(target, error=exc)
    return classify(target, proc.returncode, proc.stdout, proc.stderr)


def hermes_send(c, body, target=None):
    """(ok, detail): the older shape, kept for callers outside the outbox (the watch notifier)."""
    result = hermes_send_result(c, body, target)
    return result["outcome"] == "sent", result["detail"]


def _outcome(result):
    """A deliver() result as an outcome record. A (ok, detail) pair from an older caller or
    a test double is read conservatively: not confirmed means `unknown`, never `failed`.
    """
    if isinstance(result, dict) and result.get("outcome") in (
        "sent",
        "failed",
        "unknown",
        "withheld",
    ):
        return result
    if isinstance(result, tuple) and len(result) == 2:
        ok, detail = result
        if ok:
            return {
                "outcome": "sent",
                "detail": str(detail),
                "delivery": {
                    "message_id": None,
                    "id_missing": True,
                    "id_scope": "last_chunk",
                    "recipient_resolved": None,
                    "mirrored": None,
                },
            }
        return {
            "outcome": "unknown",
            "detail": str(detail),
            "error_code": "unconfirmed",
        }
    return {
        "outcome": "unknown",
        "detail": "the delivery result could not be read",
        "error_code": "unreadable_result",
    }


def recover(c, run_id, now):
    """Resolve attempts a dispatcher that no longer holds the run lock left mid-way (table
    7.3). Only called while THIS run holds the run lock, which is what proves the earlier
    run is gone; a timeout is never the evidence. Returns [(id, resolution)]."""
    out = []
    for entry in outbox.fold(c):
        status, attempt = entry["status"], entry.get("attempt")
        if status not in outbox.PHASES or not attempt or entry.get("run_id") == run_id:
            continue
        ident = entry["id"]

        def move(to, **extra):
            r = outbox.transition(c, ident, to, attempt, run_id, status, now, **extra)
            if r.get("written", True) is not False:
                out.append((ident, to if to != "failed" else "failed_not_dispatched"))

        if status == "dispatching":
            move(
                "queued",
                release_reason="abandoned",
                detail="a dispatcher stopped before reserving a slot; nothing was charged or sent",
            )
        elif status == "reserving_slot":
            try:
                n = outreach.charges_for(c, attempt)
            except (OSError, ValueError) as exc:
                move(
                    "reservation_unresolved",
                    detail="definitely not dispatched; whether a daily slot was used is unknown "
                    f"(the outreach ledger could not be read: {str(exc)[:120]}). Not requeued, not refunded.",
                )
                continue
            if n:
                move(
                    "failed",
                    not_dispatched=True,
                    detail="a dispatcher stopped after charging a slot and before sending; not sent, the slot stays used",
                )
            else:
                move(
                    "queued",
                    release_reason="abandoned",
                    detail="a dispatcher stopped before charging a slot; nothing was charged or sent",
                )
        elif status == "slot_reserved":
            move(
                "failed",
                not_dispatched=True,
                detail="a dispatcher stopped after reserving a slot and before sending; not sent, the slot stays used",
            )
        elif status == "sending":
            move(
                "unknown",
                error_code="dispatcher_stopped",
                detail="the dispatcher stopped mid-send; delivery is not known. It is never sent again.",
            )
    return out


def run(c, now=None, send=True):
    """One dispatcher run: at most one message leaves. Holds the run lock throughout."""
    now = (now or dt.datetime.now(_tz(c))).astimezone(_tz(c))
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(file_lock(run_lock_path(c), timeout=0))
        except TimeoutError:
            return {
                "at": now.isoformat(timespec="minutes"),
                "handled": [],
                "busy": True,
                "reason": "another dispatcher is running",
                "still_waiting": len(outbox.waiting(c, now)),
            }
        return _run_locked(c, now, send)


def _run_locked(c, now, send):
    run_id = secrets.token_hex(8)
    recovered = recover(c, run_id, now)
    handled = []

    def step(ident, status, attempt, expect, **extra):
        r = outbox.transition(c, ident, status, attempt, run_id, expect, now, **extra)
        return r.get("written", True) is not False, r.get("refused", "")

    for n, entry in enumerate(outbox.waiting(c, now)):
        ident, attempt = entry["id"], f"{run_id}:{n}"
        call = verdict(c, entry, now)
        if call["action"] == "hold":
            handled.append({"id": ident, **call})
            continue
        if call["action"] in ("expire", "withhold"):
            ok, why = step(
                ident,
                "expired" if call["action"] == "expire" else "withheld",
                attempt,
                "queued",
                detail=call["reason"],
            )
            handled.append(
                {"id": ident, **call}
                if ok
                else {"id": ident, "action": "skipped", "reason": why}
            )
            continue
        # A dry run decides and stops: claiming first used up a real daily slot for a
        # message it never sent.
        if not send:
            handled.append(
                {"id": ident, "action": "would-send", "reason": call["reason"]}
            )
            break
        ok, why = step(ident, "dispatching", attempt, "queued")  # 7.2 step 1: the claim
        if not ok:
            handled.append(
                {"id": ident, "action": "skipped", "reason": f"not claimed: {why}"}
            )
            continue
        _hook("after_claim")
        # A picture is reviewed BEFORE a slot is claimed. A review that holds it is a
        # verdict about the picture, not a delivery that failed, so it withholds the
        # message and leaves today's allowance alone.
        if entry.get("content") == "image" and entry.get("media_path"):
            held = review_hold(c, entry)
            if held:
                step(ident, "withheld", attempt, "dispatching", detail=held)
                handled.append({"id": ident, "action": "withhold", "reason": held})
                continue
        ok, why = step(
            ident, "reserving_slot", attempt, "dispatching"
        )  # 3a: intent BEFORE any charge
        if not ok:
            handled.append({"id": ident, "action": "stopped", "reason": why})
            break
        _hook("after_reservation_intent")
        # 3b: one charge per run, carrying the attempt, before delivery, so a crash
        # mid-send cannot hand back a free slot and a crash after it is found by lookup.
        slot = outreach.claim(
            c,
            entry.get("reason") or "outbox",
            now=now,
            urgent=call.get("urgent", False),
            attempt=attempt,
        )
        if not slot["allowed"]:
            step(
                ident,
                "queued",
                attempt,
                "reserving_slot",
                detail=slot["reason"],
                release_reason=(
                    "ledger_unreadable" if slot.get("storage_error") else "cap"
                ),
            )
            handled.append({"id": ident, "action": "hold", "reason": slot["reason"]})
            break
        _hook("after_charge")
        ok, why = step(ident, "slot_reserved", attempt, "reserving_slot")
        if not ok:
            handled.append({"id": ident, "action": "stopped", "reason": why})
            break
        _hook("after_slot_marker")
        ok, why = step(
            ident, "sending", attempt, "slot_reserved"
        )  # 4: marker right before the send
        if not ok:
            handled.append({"id": ident, "action": "stopped", "reason": why})
            break
        _hook("after_sending_marker")
        try:
            result = _outcome(deliver(c, entry))
        except Exception as exc:
            result = {
                "outcome": "unknown",
                "error_code": "dispatcher_error",
                "detail": f"the delivery step raised {type(exc).__name__}; delivery is not known and it is not retried",
            }
        _hook("after_delivery")
        extra = {
            k: result[k]
            for k in ("delivery", "not_dispatched", "error_code")
            if k in result
        }
        step(
            ident,
            result["outcome"],
            attempt,
            "sending",
            detail=result.get("detail", ""),
            **extra,
        )  # 5
        handled.append(
            {
                "id": ident,
                "action": result["outcome"],
                "reason": result.get("detail", ""),
            }
        )
        break
    return {
        "at": now.isoformat(timespec="minutes"),
        "run_id": run_id,
        "recovered": recovered,
        "handled": handled,
        "still_waiting": len(outbox.waiting(c, now)),
    }


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--home", type=pathlib.Path)
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="decide, expire and withhold, but send nothing",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="print the whole decision, not just problems",
    )
    a = p.parse_args()
    c = cc.load(a.home)
    result = run(c, send=not a.dry_run)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result.get("busy"):
        pass  # another run is going: a normal, silent tick
    else:
        # As a no-agent job, stdout is delivered. Stay silent unless something
        # went wrong: a dispatcher narrating every quiet tick is the noise this
        # whole design exists to stop.
        bad = [
            h
            for h in result["handled"]
            if h["action"] in ("failed", "unknown", "expire")
        ]
        for item in bad:
            print(f"{item['action']}: {item['reason']}")
        for ident, resolution in result.get("recovered", []):
            if resolution in (
                "unknown",
                "reservation_unresolved",
                "failed_not_dispatched",
            ):
                print(
                    f"{resolution}: {ident} (left by a dispatcher that stopped mid-way)"
                )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main() or 0)
    except (ValueError, OSError) as e:
        print(f"{e}", file=sys.stderr)
        sys.exit(1)
