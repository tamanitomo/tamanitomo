#!/usr/bin/env python3
"""Wardrobe and lived state, with episode records as the state authority.

Deterministic boundaries belong here, not in model instructions. Every recorded
outfit must contain declared wardrobe IDs or explicit virtual tokens such as
``bathing`` and ``towel``. The writer rejects unknown IDs, duplicates, more than
20 entries, and inconsistent clothing or public/private declarations. A model
may propose a transition; it cannot make an invalid transition valid by wording
it differently. The previous episode ID is checked under the state lock so a
stale worker cannot replace a newer state.

``location``, ``activity``, ``outfit``, ``care`` and ``mood`` describe the present;
``wants`` and ``private_stance`` retain the companion's current intentions and
perspective. Emotive.md is rendered from these records rather than maintained
as a second, potentially contradictory source of truth.
"""

from __future__ import annotations
import re
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import sys
from zoneinfo import ZoneInfo
import companion_config as cc
from companion_platform import atomic_write, file_lock
from companion_life import read_events, record

# Not-dressed is a state the record carries, not something a later reader infers.
# These ids stand in for wardrobe items so "she is in the shower" survives as data
# instead of having to be guessed from the sentence describing the scene.
VIRTUAL_TOKENS = {
    "nude": "undressed",
    "undressed": "undressed",
    "bathing": "in the bath/shower",
    "towel": "wrapped in a bath towel",
}
# The ones that mean nothing is being worn, as opposed to very little.
BARE_TOKENS = ("nude", "undressed", "bathing")


# Being in the water, as opposed to being near it or dressed for it. Deliberately
# narrow, and used for one thing only: refusing a record that says she is bathing
# while listing the clothes she is wearing. "sunbathing" has no word break before
# "bathing", and a bathing suit, a bathroom and a shower that is being cleaned are
# all excluded, because each of them is a thing done with clothes on.
BATHING_ACTIVITY = re.compile(
    r"\b(?:in|under|taking|having|getting|steps?|stepping|stood|standing)\b[^.,;]{0,24}"
    r"\b(?:shower|bath|tub)\b(?!\s*(?:suit|costume|room|mat|robe))"
    r"|\bshowering\b|\bbathing\b(?!\s*(?:suit|costume))|\bsoaking in\b",
    re.I,
)


# Where she is, as she declares it. A code-owned field like `asleep`: the rules about
# being undressed or in pyjamas somewhere she could be seen read THIS, never the
# words of the location. Substring-matching the location read "Home Depot" and a
# "public bathroom at the mall" as home, and "carpool" as a swim -- the fifth time
# prose decided something in this file. Absent, it carries forward while she stays
# where she is; once she moves it is unknown until she says, and unknown is never
# treated as private.
SETTINGS = ("private", "public")
# Words are kept for one job only: noticing a declaration that plainly disagrees
# with where she says she is, so she can be asked to correct it. Whole words only.
PUBLIC_PLACES = {
    "office",
    "library",
    "park",
    "street",
    "pavement",
    "sidewalk",
    "cafe",
    "restaurant",
    "mall",
    "shop",
    "store",
    "market",
    "supermarket",
    "grocery",
    "gym",
    "pool",
    "beach",
    "bus",
    "train",
    "station",
    "airport",
    "museum",
    "cinema",
    "theatre",
    "bar",
    "pub",
    "clinic",
    "hospital",
    "school",
    "campus",
    "workplace",
    "salon",
    "studio",
    "church",
    "stadium",
}
PRIVATE_PLACES = {
    "home",
    "house",
    "apartment",
    "flat",
    "bedroom",
    "bathroom",
    "ensuite",
    "room",
    "changing",
    "fitting",
    "cabin",
    "tent",
    "hotel",
}


def in_public(state):
    """Whether she is somewhere she could be seen: her own declaration, nothing else."""
    return (state or {}).get("setting") == "public"


def reads_public(location):
    """True only when the location's words name a public place and no private one."""
    words = set(re.findall(r"[a-z]+", (location or "").lower()))
    return bool(words & PUBLIC_PLACES) and not (words & PRIVATE_PLACES)


# What each piece of clothing covers. Kit-generated closet ids are code-owned, so
# their shape is known; anything else declares `covers` or falls back by category.
COVERS = ("top", "bottom", "full", "none")
STARTER_COVERS = (
    ("closet-pajamas-", "full"),
    ("closet-sports-bra-", "top"),
    ("closet-training-vest-", "top"),
    ("closet-training-bottoms-", "bottom"),
    ("closet-day-top-", "top"),
    ("closet-day-bottoms-", "bottom"),
    ("closet-underwear-", "none"),
    ("closet-socks-", "none"),
    ("closet-cardigan", "top"),
    ("closet-trainers", "none"),
    ("closet-jeans", "bottom"),
    ("closet-shorts", "bottom"),
    ("closet-occasion", "full"),
    ("closet-swimwear", "full"),
)
# A piece nobody described keeps the old reading -- it covers -- except where the
# category says plainly that it cannot.
CATEGORY_COVERS = {
    "underwear": "none",
    "footwear": "none",
    "outerwear": "top",
    "sleep": "full",
    "active": "full",
    "day": "full",
}


def covers_of(item, closet=None):
    """top, bottom, full or none, for a worn entry or a wardrobe item."""
    if isinstance(item, str):
        item = {"id": item}
    if not isinstance(item, dict):
        return "full"
    known = (closet or {}).get(item.get("id")) if isinstance(closet, dict) else None
    for source in (item, known or {}):
        if source.get("covers") in COVERS:
            return source["covers"]
    ident = str(item.get("id") or "")
    for prefix, value in STARTER_COVERS:
        if ident.startswith(prefix):
            return value
    category = item.get("category") or (known or {}).get("category")
    return CATEGORY_COVERS.get(category, "full")


def _closet_map(closet):
    if isinstance(closet, dict):
        return closet
    return {i.get("id"): i for i in (closet or ()) if isinstance(i, dict)}


def undress(state, closet=()):
    """What the record says she has on: ('undressed'|'bathing'|'towel'|'underwear'|None, text).

    Read from outfit ids and what each piece covers, never from prose. Sniffing
    `activity` and `location` for "bath" stripped the clothes off anyone brushing
    their teeth in the bathroom, sunbathing, or shopping for a bathing suit.

    'underwear' means nothing she has on covers her hips: underwear alone, or with
    socks, a cardigan or a top. Socks used to count as clothes, so underwear and
    socks was "dressed" and was photographed as "wearing socks".
    """
    # Both shapes reach this: a stored state holds {'id','description'} pairs, while a
    # validator sees the raw id list the update was written with.
    items = state.get("outfit") or []
    ids = {i.get("id", "") if isinstance(i, dict) else str(i) for i in items}
    text = ", ".join(
        i["description"] for i in items if isinstance(i, dict) and i.get("description")
    )
    if not items:
        return "undressed", ""
    for token in BARE_TOKENS:
        if token in ids:
            return ("bathing" if token == "bathing" else "undressed"), ""
    if "towel" in ids:
        return "towel", text
    known = _closet_map(closet)
    worn = [
        i
        for i in items
        if (i.get("id") if isinstance(i, dict) else i) not in VIRTUAL_TOKENS
    ]
    if not any(covers_of(i, known) in ("bottom", "full") for i in worn):
        return "underwear", text
    return None, text


# Moments the camera treats as private unless the adult gate is open. Her own
# `private: true` is a different thing and is never overridden.
UNDRESSED_KINDS = ("undressed", "bathing", "towel", "underwear")


def private_reason(state, closet=()):
    """'declared' when she marked the moment private, 'undressed' when her outfit
    makes it so, else None. Only the second can be unlocked by permissions."""
    if (state or {}).get("private"):
        return "declared"
    if undress(state or {}, closet)[0] in UNDRESSED_KINDS:
        return "undressed"
    return None


BASE_LAYERS = ("underwear",)


def visible_outfit(state, closet=()):
    """The clothes a camera would see, rather than every layer she has on.

    An outfit is a stack. Handing the whole stack to an image model describes
    it all at once and it obligingly draws all of it, so a record of jeans over
    briefs came back as briefs riding up out of the jeans -- in every picture,
    because she is wearing underwear in every picture.

    A base layer is left out only when something she has on actually covers her
    hips, which `undress` decides from what each piece covers. Socks, shoes, a
    cardigan or a top alone cover nothing there: that outfit is 'underwear' and is
    described in full, never as "wearing socks".
    """
    kind, text = undress(state, closet)
    if kind:
        return kind, text
    known = _closet_map(closet)

    def base(item):
        cat = item.get("category") or (known.get(item.get("id")) or {}).get("category")
        return cat in BASE_LAYERS or str(item.get("id", "")).startswith(
            "closet-underwear-"
        )

    items = [i for i in (state.get("outfit") or []) if isinstance(i, dict)]
    return kind, ", ".join(
        i["description"] for i in items if i.get("description") and not base(i)
    )


def wardrobe_clause(text):
    """`wearing X`, unless the description already reads as its own phrase.

    Without this the towel produced "wearing wrapped in a bath towel" in the
    prompt sent to the image model.
    """
    if not text:
        return ""
    return (
        text
        if text.split()[0] in ("wrapped", "in", "wearing", "dressed", "covered")
        else "wearing " + text
    )


def events(c):
    for path in sorted((c.life / "episodes").glob("????-??-??.jsonl"), reverse=True):
        for row in reversed(read_events(c.life, path.stem, limit=0)):
            if isinstance(row.get("state"), dict):
                yield row


def current(c):
    return next(events(c), None)


# ---- how long an intention lasts -------------------------------------------
# A stance is about a moment between the two of them, and wants are what she is
# after right now. Both used to be copied into every later record by code, so a
# conclusion drawn one evening (that he wanted space) was still steering
# every pulse the next afternoon, after they had talked twice. Each now carries
# when it was first written, and lapses once it has outlived its moment.
WANTS_HOURS = 6
# How long the human has to be quiet before a conversation counts as over.
QUIET_MINUTES = 20


def _first_seen(c, scene, holds, days=3):
    """When the run of records ending at `scene` started to satisfy `holds`.

    Only records written before the since fields existed need this walk; it stops
    at the first record that disagrees or already knows the answer, and after
    `days` (anything older has lapsed by a night anyway)."""
    oldest = dt.datetime.fromisoformat(scene["recorded_at"])
    floor = oldest - dt.timedelta(days=days)
    started = False
    for row in events(c):
        if not started:
            started = row["id"] == scene["id"]
            if not started:
                continue
        elif not holds(row["state"]):
            break
        if dt.datetime.fromisoformat(row["recorded_at"]) < floor:
            break
        known = holds(row["state"])
        if isinstance(known, str):
            return dt.datetime.fromisoformat(known)
        oldest = dt.datetime.fromisoformat(row["recorded_at"])
    return oldest


def _stance_since(c, scene):
    st = scene["state"]
    if st.get("stance_since"):
        return dt.datetime.fromisoformat(st["stance_since"])

    # Any wording: a model rewords the stance it was shown on every pulse.
    def holds(s):
        if not s.get("private_stance"):
            return False
        return s.get("stance_since") or True

    return _first_seen(c, scene, holds)


def _wants_since(c, scene):
    st = scene["state"]
    stored = st.get("wants_since") if isinstance(st.get("wants_since"), dict) else {}
    out = {}
    for want in st.get("wants") or []:
        if stored.get(want):
            out[want] = dt.datetime.fromisoformat(stored[want])
            continue

        def holds(s, want=want):
            if want not in (s.get("wants") or []):
                return False
            known = s.get("wants_since")
            return (known.get(want) if isinstance(known, dict) else None) or True

        out[want] = _first_seen(c, scene, holds)
    return out


def _night_since(c, since, now):
    import companion_preread

    try:
        return companion_preread.slept_since(c, since, now)
    except (OSError, ValueError, TypeError):
        return False


def _talked_since(c, since, now):
    """They have written to each other since `since`, and it has gone quiet."""
    import companion_thread

    try:
        thread = companion_thread.read(c, now, tail=1)
        last = thread.get("last_from_human") if thread.get("available") else None
    except (OSError, ValueError, TypeError):
        return False
    if not last:
        return False
    last = dt.datetime.fromisoformat(last)
    return last > since and now - last >= dt.timedelta(minutes=QUIET_MINUTES)


def lapsed(c, scene, now=None):
    """What of her carried intentions has outlived its moment.

    The stance lapses once the two of them have talked since she first wrote it
    (rewordings since included) and the talk has gone quiet, or a night has passed:
    it carries across a gap into the next conversation, and is hers to rewrite
    after it. A want lapses after a night
    or after WANTS_HOURS unchanged. Returns {"private_stance": bool, "wants": [...]}.
    """
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    out = {"private_stance": False, "wants": []}
    if not scene:
        return out
    st = scene["state"]
    if st.get("private_stance"):
        since = _stance_since(c, scene)
        out["private_stance"] = _talked_since(c, since, now) or _night_since(
            c, since, now
        )
    if st.get("wants"):
        for want, since in _wants_since(c, scene).items():
            if now - since >= dt.timedelta(hours=WANTS_HOURS) or _night_since(
                c, since, now
            ):
                out["wants"].append(want)
    return out


def held(c, scene, now=None):
    """The scene's state as it stands now: lapsed stance and wants left out.

    Every reader that shows her stance or wants goes through this, so an old
    conclusion stops being presented as how she feels the moment it lapses, not
    at the next record."""
    if not scene:
        return {}, {"private_stance": False, "wants": []}
    gone = lapsed(c, scene, now)
    state = dict(scene["state"])
    if gone["private_stance"]:
        state["private_stance"] = ""
    if gone["wants"]:
        state["wants"] = [w for w in state.get("wants") or [] if w not in gone["wants"]]
    return state, gone


def wardrobe(c):
    path = c.life / "wardrobe.json"
    if not path.exists():
        return {
            "items": [],
            "guidance": "A developing closet, not a fixed costume. Add items as life requires.",
        }
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Invalid wardrobe")
    scene = current(c)
    acquired = scene["state"].get("lifestyle", {}).get("acquired", []) if scene else []
    owned = {item["id"]: item for item in acquired}
    owned.update({item["id"]: item for item in data["items"]})
    data["items"] = list(owned.values())
    return data


def text(value, name, limit=500):
    # Missing, wrong type, blank and too long each get their own message. One
    # shared "nonempty, at most N" sent a model that had named the field
    # "episode" instead of "text" to shorten a 245-character episode, again
    # and again, when the field was simply not there.
    if value is None:
        raise ValueError(f"{name} is missing")
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text, not {type(value).__name__}")
    if not value.strip():
        raise ValueError(f"{name} is empty")
    if len(value) > limit:
        raise ValueError(f"{name} is {len(value)} characters; at most {limit}")
    return value.strip()


def update_wardrobe(c, items):
    if not isinstance(items, list) or not items:
        raise ValueError("Supply a JSON list of wardrobe items")
    with file_lock(c.life / ".presence.lock"):
        data = wardrobe(c)
        by_id = {item["id"]: item for item in data["items"]}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Each wardrobe item must be an object")
            ident = text(item.get("id"), "item id", 80)
            if not all(ch.isalnum() or ch in "-_" for ch in ident):
                raise ValueError(
                    "Use letters, digits, hyphens or underscores in item IDs"
                )
            row = {
                "id": ident,
                "description": text(item.get("description"), "description"),
                "use": text(item.get("use"), "use", 160),
                "condition": text(item.get("condition", "clean"), "condition", 160),
            }
            covers = item.get("covers", by_id.get(ident, {}).get("covers"))
            if covers is not None:
                if covers not in COVERS:
                    raise ValueError("covers must be top, bottom, full or none")
                row["covers"] = covers
            category = item.get("category", by_id.get(ident, {}).get("category"))
            if category is not None:
                import companion_lifestyle

                if category not in companion_lifestyle.CATEGORIES:
                    raise ValueError("Invalid clothing category")
                row["category"] = category
            by_id[ident] = row
        data["items"] = list(by_id.values())
        atomic_write(
            c.life / "wardrobe.json",
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        )
    return data


def show(c, now=None):
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    closet = wardrobe(c)
    needed = {item["id"] for item in closet["items"]}
    last = {}
    for row in events(c):
        for item in row["state"].get("outfit", []):
            if item["id"] in needed:
                last[item["id"]] = row["recorded_at"]
                needed.remove(item["id"])
        if not needed:
            break
    import companion_lifestyle

    cur = current(c)
    if cur:
        # Shown as it stands now, so a lapsed stance is not there to be copied back.
        shown, _gone = held(c, cur, now)
        cur = {**cur, "state": shown}
    result = {
        "current": cur,
        "wardrobe": {
            **closet,
            "items": [
                {**item, "last_worn": last.get(item["id"])} for item in closet["items"]
            ],
        },
    }
    if companion_lifestyle.enabled(c):
        result["everyday_life"] = companion_lifestyle.render(c, now)
    return result


def check(c, data, now=None):
    """Would `update` accept this record? Raises the same ValueError if not.

    The pulse asks before it writes, so a model that got a field wrong is told
    what was wrong and asked again, rather than the job dying on a rule it was
    never shown. Validation-only: it writes nothing.

    `now` is the moment the record is about, and it matters: the rules being
    checked include which routine anchor is active, which is a question about
    that moment and not about when the check happens to run. Left to default,
    a record for eight in the morning was judged against whatever the clock
    said at validation time -- so the same pulse passed or failed depending on
    the hour it was run, and a job replaying or catching up was checked against
    a day it was not writing about.
    """
    return update(c, data, now, dry_run=True)


def transition_text(data):
    """How she got from the last state to this one.

    The short form takes it as `transition --reason`, so a model writing the full
    record reaches for "reason" too. A top-level "reason" means nothing else in a
    state record, so it is read as the transition rather than refused as a teleport.
    """
    value = data.get("transition")
    if not (isinstance(value, str) and value.strip()):
        value = data.get("reason")
    return value.strip() if isinstance(value, str) else ""


def update(c, data, now=None, dry_run=False, ask_wording=False):
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    if not isinstance(data, dict):
        raise ValueError("State must be an object")
    # Optimistic concurrency protects a chat transition from an older scheduled update.
    if "previous_id" not in data:
        # Name the value to copy. "Read current state first" alone sent a pulse
        # round the same read-and-retry loop eleven times: it had read the state,
        # but kept the id somewhere other than a top-level previous_id.
        latest = (current(c) or {}).get("id")
        nested = [
            k for k, v in data.items() if isinstance(v, dict) and "previous_id" in v
        ]
        raise ValueError(
            'previous_id is missing at the top level of the record; set "previous_id": '
            + (
                json.dumps(latest) + " (the current state's id)"
                if latest
                else "null (there is no state yet)"
            )
            + (f"; it is nested inside {nested[0]!r}" if nested else "")
        )
    with file_lock(c.life / ".presence.lock"):
        previous = current(c)
        utc = now.astimezone(dt.timezone.utc)
        slot = utc.replace(minute=utc.minute // 15 * 15, second=0, microsecond=0)
        # The id is the quarter hour AND the state it was built on. The quarter hour
        # alone made a retry idempotent, but it also refused every second real write
        # in the same quarter hour: the autonomy loop recorded at :35 and the pulse at
        # :37 was told "this tick is already recorded" although it had read that very
        # state and was building on it. A retry still repeats both halves, so it still
        # lands on the same id; two writers racing from the same parent still collide.
        ident = (
            data.get("id")
            or "state-"
            + hashlib.sha256(
                (slot.isoformat() + "|" + str(data["previous_id"])).encode()
            ).hexdigest()[:20]
        )
        closet = {item["id"]: item for item in wardrobe(c)["items"]}
        import companion_lifestyle

        if companion_lifestyle.enabled(c):
            companion_day_schema = companion_lifestyle.schema_fields()[
                "wardrobe_additions"
            ]
            import companion_day

            companion_day._validate(
                data.get("wardrobe_additions", []),
                companion_day_schema,
                "wardrobe_additions",
            )
            closet.update(
                {item["id"]: item for item in data.get("wardrobe_additions", [])}
            )
        outfit = data.get("outfit")
        # One message used to cover missing, wrong type and too long, so a record
        # that nested everything under "presence" with a "clothes" list was told
        # "at most 20 items" nine times running, and the model rewrote a
        # one-item list until it gave up and wrote the state file by hand.
        if outfit is None:
            nested = [
                k
                for k, v in data.items()
                if isinstance(v, dict)
                and {"outfit", "clothes", "location", "activity"} & set(v)
            ]
            raise ValueError(
                'outfit is missing: give a top-level "outfit" list of wardrobe item IDs'
                + (
                    f"; the fields are nested inside {nested[0]!r}, move them to the top level"
                    if nested
                    else ""
                )
                + (
                    '; the key is "outfit", not "clothes"'
                    if "clothes" in data
                    or any("clothes" in (data.get(k) or {}) for k in nested)
                    else ""
                )
            )
        if not isinstance(outfit, list):
            raise ValueError(
                f"outfit must be a list of wardrobe item IDs, not {type(outfit).__name__}"
            )
        if len(outfit) > 20:
            raise ValueError(f"outfit lists {len(outfit)} items; at most 20")
        # An item that is not a string reached `set()` and raised TypeError, which
        # the caller's correction loop does not catch -- so a model that answered
        # with objects instead of ids took the whole tick down with an error about
        # hashability rather than being told what was wrong and asked again.
        bad = [item for item in outfit if not isinstance(item, str)]
        if bad:
            raise ValueError(
                "outfit must be wardrobe item IDs as plain strings, "
                f"not {type(bad[0]).__name__} values"
            )
        if len(set(outfit)) != len(outfit):
            raise ValueError("Duplicate outfit item")
        for item in outfit:
            if item not in closet and item not in VIRTUAL_TOKENS:
                # "Add new items to the wardrobe" was all it said, so an item named by its
                # description instead of its id led to guessed wardrobe commands
                # that do not exist.
                words = set(str(item).lower().replace("-", " ").split())
                guess = [t for t in VIRTUAL_TOKENS if t in words] or [
                    i
                    for i in closet
                    if words & set(i.lower().replace("-", " ").split())
                ]
                raise ValueError(
                    f"{item!r} is not a wardrobe id. "
                    + (f"Did you mean {', '.join(guess[:3])}? " if guess else "")
                    + "Wear ids you have ("
                    + ", ".join([*VIRTUAL_TOKENS, *list(closet)[:12]])
                    + (", ..." if len(closet) > 12 else "")
                    + "), or add a new piece first with `wardrobe --file`."
                )
        loc = text(data.get("location"), "location", 240)
        act = text(data.get("activity"), "activity", 120)
        # A shower recorded while still wearing pyjamas is not a
        # scene, it is two records disagreeing -- and it photographed exactly as it
        # read. The words are only used to REFUSE and ask for a correction, never to
        # decide anything on their own; the outfit stays the thing that is believed.
        dressed = [
            i
            for i in outfit
            if i not in VIRTUAL_TOKENS
            and closet.get(i, {}).get("category") not in ("underwear",)
        ]
        if dressed and BATHING_ACTIVITY.search(act) and not data.get("private"):
            raise ValueError(
                "A bath or shower cannot be taken in clothes: record the outfit as "
                "bathing, towel or undressed, or say what you are really doing. "
                "If this is something else in a bathroom, set private explicitly."
            )
        # Where she is, as she says. Carried forward only while she stays put: once the
        # location moves, the old answer is about somewhere else.
        setting = data.get("setting")
        if setting is not None and setting not in SETTINGS:
            raise ValueError('setting must be "private" or "public"')
        if (
            setting is None
            and previous
            and previous["state"].get("setting") in SETTINGS
            and previous["state"].get("location") == loc
        ):
            setting = previous["state"]["setting"]
        kind = undress({"outfit": outfit}, closet)[0]
        exposed = kind in ("undressed", "bathing", "underwear")
        if exposed and setting != "private":
            if setting == "public":
                raise ValueError(
                    "Changing or undressed states require a private setting; dress in daytime "
                    "or active clothes before going out."
                )
            raise ValueError(
                "Undressed, bathing or underwear-only states need you to say where you are: "
                'add "setting": "private" if nobody can see you here (home, a changing room), '
                'or "public" if they can.'
            )
        # The words are used only to ask, never to decide: a declared private place whose
        # name is plainly a public one is a record that disagrees with itself.
        if exposed and setting == "private" and reads_public(loc):
            raise ValueError(
                f'"{loc}" reads as a public place but setting says private. Name the private '
                "part of it (a changing room, a hotel room), or dress before being there."
            )
        care = data.get("care", [])
        if not isinstance(care, list) or len(care) > 10:
            raise ValueError("care must be a short list of actual routine transitions")
        wants = data.get("wants", [])
        if not isinstance(wants, list) or len(wants) > 5:
            raise ValueError(
                "wants must be a list of at most 5 short things she is after right now"
            )
        outfit_entries = [
            (
                {"id": key, "description": closet[key]["description"]}
                if key in closet
                else {"id": key, "description": VIRTUAL_TOKENS[key]}
            )
            for key in outfit
        ]
        state = {
            "location": text(data.get("location"), "location", 240),
            "activity": text(data.get("activity"), "activity", 120),
            "outfit": outfit_entries,
            "mood": text(data.get("mood"), "mood", 240),
            "wants": [text(item, "want", 160) for item in wants],
            # Hers, not a line to say out loud. It exists so the same feeling
            # carries across a gap between conversations instead of resetting.
            "private_stance": str(data.get("private_stance") or "").strip()[:300],
            "care": [text(item, "care event", 160) for item in care],
            "transition": transition_text(data),
            # A model looked at this and said it was so. The script advancer
            # below writes False, and the hook says so rather than presenting
            # an unwatched hour as a confirmed present.
            "confirmed": True,
        }
        if len(state["transition"]) > 500:
            raise ValueError("Keep transition under 500 characters")
        # Whether she is asleep is a fact the overnight gates act on, so it is a field she
        # sets rather than a word the next reader has to find in her prose. Absent from an
        # update it carries forward, so sleep persists across ticks without being
        # re-asserted -- and stays absent entirely on records written before it existed,
        # which is what lets a pre-upgrade replay still compare equal.
        if "asleep" in data:
            state["asleep"] = bool(data["asleep"])
        elif previous and "asleep" in previous["state"]:
            # Sleep persists across ticks that change nothing. A record that moves her to a
            # different activity and does not say she is still asleep has ended it: the flag
            # left on under "cooking breakfast" kept every overnight gate shut for hours.
            state["asleep"] = bool(previous["state"]["asleep"]) and (
                state["activity"] == previous["state"].get("activity")
            )
        # Whether this is a moment she would not want photographed. Like `asleep`, a
        # field she sets rather than something a later reader infers from the words.
        # It does NOT carry forward: privacy is about this moment, and a bath that
        # quietly persisted into breakfast would be worse than useless.
        # Only her own declaration is stored. Being undressed is read from the outfit by
        # private_reason() instead, so the camera can tell "she asked not to be
        # photographed" (never overridden) from "she is undressed" (the adult gate's call).
        if "private" in data:
            state["private"] = bool(data["private"])
        # What this hour gave her, as she says: rest, company or fun. Her needs
        # (companion_needs) fill from it. Like `private`, it is about this moment
        # and does not carry forward.
        if "feeds" in data:
            feeds = data["feeds"]
            if not isinstance(feeds, list) or not set(feeds) <= {
                "energy",
                "social",
                "fun",
            }:
                raise ValueError(
                    'feeds lists what this moment gave you: any of "energy", "social", "fun"'
                )
            if feeds:
                state["feeds"] = sorted(set(feeds))
        if setting in SETTINGS:
            state["setting"] = setting
        narrative = text(data.get("text"), 'episode text (key "text")', 1600)
        import companion_day

        parent = previous
        if previous and previous["id"] == ident:
            parent = next(
                (row for row in events(c) if row["id"] == data["previous_id"]), None
            )
        # A lapsed stance or want copied back word for word is the copy talking, not
        # her: it is dropped. Said again in new words, it is hers and starts fresh.
        # What is still current keeps the time it was first written.
        at = (
            dt.datetime.fromisoformat(previous["recorded_at"])
            if previous and previous["id"] == ident
            else now
        )
        before = parent["state"] if parent else {}
        gone = lapsed(c, parent, at)
        if gone["private_stance"] and state["private_stance"] == before.get(
            "private_stance"
        ):
            state["private_stance"] = ""
        state["wants"] = [w for w in state["wants"] if w not in gone["wants"]]
        if state["private_stance"]:
            # Reworded or not, a stance written while the last one still held is that
            # stance going on, and keeps its clock: a model rewording what it was shown
            # kept one evening's conclusion "new" for a whole day. Only a stance written
            # after the last one lapsed starts a clock of its own.
            going_on = before.get("private_stance") and not gone["private_stance"]
            state["stance_since"] = (
                _stance_since(c, parent) if going_on else at
            ).isoformat()
        if state["wants"]:
            kept = _wants_since(c, parent) if parent else {}
            state["wants_since"] = {
                w: (kept[w] if w in kept else at).isoformat() for w in state["wants"]
            }
        # Which place she is in: hers to say, carried while she stays put (see
        # companion_places.resolve). Writes wait for the record itself.
        import companion_places

        where, place_writes = companion_places.resolve(
            c, data, parent, state["location"]
        )
        state.update(where)
        # Who she is with, by id: hers to say, and how a friend comes to have
        # been seen (companion_life.company).
        import companion_life

        with_ids = companion_life.company(c.life, data, parent, state["location"])
        if with_ids:
            state["with"] = with_ids
        # Who she talked to without being with them (a call, messages): contact, kept
        # in her cast as it happens, never carried into the next record.
        spoke_ids = companion_life.contacted(c.life, data)
        legacy_retry = (
            previous
            and previous["id"] == ident
            and "started_at" not in previous["state"]
            and not any(key in data for key in companion_day.schema_fields())
        )
        if not legacy_retry:
            import companion_sleep

            state.update(
                companion_day.evolve(
                    data,
                    state,
                    parent,
                    (
                        dt.datetime.fromisoformat(previous["recorded_at"])
                        if previous and previous["id"] == ident
                        else now
                    ),
                    asleep=companion_sleep.asleep(c, now),
                )
            )
        # Replay uses the original parent; care and acquisitions commit in the same
        # append as presence, so a rejected/racing write cannot wash or buy anything.
        if companion_lifestyle.enabled(c) and (
            not previous or previous["id"] != ident or "lifestyle" in previous["state"]
        ):
            base_closet = wardrobe(c)["items"]
            if previous and previous["id"] == ident:
                added = {i["id"] for i in data.get("wardrobe_additions", [])}
                base_closet = [i for i in base_closet if i["id"] not in added]
            state["lifestyle"] = companion_lifestyle.evolve(
                c,
                {**data, "setting": state.get("setting")},
                outfit,
                parent,
                base_closet,
                (
                    dt.datetime.fromisoformat(previous["recorded_at"])
                    if previous and previous["id"] == ident
                    else now
                ),
            )
            state["care_actions"] = data.get("care_actions", [])
            state["wardrobe_additions"] = data.get("wardrobe_additions", [])
        if previous and previous["id"] == ident:
            if (
                "lifestyle" not in previous["state"]
                and (data.get("care_actions") or data.get("wardrobe_additions"))
            ) or (previous["state"] != state or previous["text"] != narrative):
                # Two writers started from the same state in the same quarter hour,
                # and the other one landed first. Name the id to build on: "use a
                # distinct id" sent a pulse inventing ids until it ran out of turns.
                raise ValueError(
                    "This moment is already recorded: another update landed first from the "
                    f'same starting state (id "{ident}"). Read the current state; if something '
                    f'has really changed since, write again with "previous_id": "{ident}".'
                )
            return {"written": False, "episode": previous}
        companion_day.validate_plan(data, state, now)
        if data["previous_id"] != (previous["id"] if previous else None):
            raise ValueError(
                "State changed since read; read current state and reconsider the transition"
            )
        if previous:
            before = previous["state"]
            if now < dt.datetime.fromisoformat(previous["recorded_at"]):
                raise ValueError("Cannot move state backward in time")
            changed = [
                f'{name} "{was}" -> "{now_}"'
                for name, was, now_ in (
                    (
                        "outfit",
                        ",".join(i["id"] for i in before["outfit"]),
                        ",".join(i["id"] for i in state["outfit"]),
                    ),
                    ("location", before["location"], state["location"]),
                    ("activity", before["activity"], state["activity"]),
                )
                if was != now_
            ]
            if changed and not state["transition"]:
                # Say what changed and which field explains it. The bare rule left a
                # model rewording the activity, adding "reason" in the wrong place
                # and retrying until the tick was lost.
                raise ValueError(
                    "Explain the transition; do not teleport: "
                    + "; ".join(changed)
                    + '. Add a top-level "transition" saying how you got from one to the '
                    "other. If nothing really changed, repeat the previous values word for word."
                )
        # Her words, not the tools': checked last, so a record refused for anything
        # else has not used up the one time she is asked (see _wording).
        try:
            wording = _wording(
                c, data, state, narrative, parent, now, ask_wording and not dry_run
            )
        except ValueError:
            raise
        except Exception:  # noqa: BLE001 -- a check, never the record
            wording = ""
        # Everything above is validation; this is the only line that writes.
        if dry_run:
            return {
                "written": False,
                "valid": True,
                **({"wording": wording} if wording else {}),
            }
        companion_places.record_writes(c, place_writes, now)
        if with_ids:
            companion_life.saw_people(
                c.life, with_ids, now.astimezone(ZoneInfo(c.timezone)).date()
            )
        if spoke_ids:
            companion_life.spoke_to(
                c.life, spoke_ids, now.astimezone(ZoneInfo(c.timezone)).date()
            )
        result = record(
            c.life,
            narrative,
            state["activity"],
            "in_progress",
            now,
            ident,
            c.agent,
            c.human,
            state=state,
        )
    # Outside the lock: the view is derived, so a failure to write it must not
    # cost the state that was just recorded.
    try:
        _note_missed_commitment(c, state, parent, now)
    except (OSError, ValueError):
        pass
    try:
        write_emotive(c, now)
    except OSError:
        pass
    try:
        import companion_active

        companion_active.write(c, now)
    except (OSError, ValueError, ImportError):
        pass
    try:
        heads_up = bedtime_heads_up(state, previous)
    except Exception:  # noqa: BLE001 -- a note, never the record
        heads_up = ""
    if heads_up and isinstance(result, dict):
        result = {**result, "heads_up": heads_up}
    if wording and isinstance(result, dict):
        result = {**result, "wording": wording}
    return result


# Asleep in a towel, a swimsuit or the bathroom: a night recorded straight from a
# shower could carry that until morning. Not refused (she may really have dozed off
# there); said once, on the record that starts the sleep.
_BATHROOM = re.compile(r"\b(bath ?room|shower|en ?suite)\b", re.I)
_WET = re.compile(r"\b(towel|swim\w*|bikini|bathing)\b", re.I)


def bedtime_heads_up(state, previous=None):
    """A note when a record goes to sleep in a towel, a swimsuit or the bathroom."""
    if not state.get("asleep") or ((previous or {}).get("state") or {}).get("asleep"):
        return ""
    wet = []
    for item in state.get("outfit") or []:
        ident = str(item.get("id") or "") if isinstance(item, dict) else str(item)
        text = (
            ident
            + " "
            + (str(item.get("description") or "") if isinstance(item, dict) else "")
        )
        if _WET.search(text.replace("-", " ").replace("_", " ")):
            wet.append(ident)
    where = " ".join(str(state.get(k) or "") for k in ("room", "location"))
    bits = []
    if wet:
        bits.append("still in " + ", ".join(sorted(set(wet))))
    if _BATHROOM.search(where):
        bits.append("in the bathroom")
    if not bits:
        return ""
    return (
        "Recorded asleep " + " and ".join(bits) + ". If that is really how the night "
        "began, leave it. If you meant to go to bed, record the change: pajamas (or "
        "whatever you sleep in) and the bedroom."
    )


# Her record is her day in her own words. A run explaining its routine choice wrote
# the tools' word for a usual time into her record, and the next continuation read
# it back as hers. The check is gentle: a model at the command line is told once,
# with the plain alternative, and its next write from the same moment is kept
# whatever it says, with a note. Any other caller only gets the note. Nothing here
# may cost the record: a fault in the check, or no way to remember having asked,
# and the write goes through.
WORDING_FILE = ".wording-hint.json"
_NOT_A_SHIP = "".join(
    f"(?<!{w} )"
    for w in (
        "drop",
        "dropped",
        "dropping",
        "weigh",
        "weighed",
        "weighing",
        "cast",
        "raise",
        "boat's",
        "ship's",
        "news",
    )
)
_TOOL_WORDING = tuple(
    (re.compile(pattern, re.I), plain)
    for pattern, plain in (
        (r"\broutine[ -]windows?\b", "what you usually do around now"),
        (
            _NOT_A_SHIP + r"\banchors?\b",
            "name the thing itself: dinner, the swim, the afternoon",
        ),
        (r"\bpre-?reads?\b", "what you know"),
        (r"\bfingerprints?\b", ""),
        (r"\bscene rules?\b", ""),
        (
            r"\b(?:morning|evening|wind-down|care|reflection|rhythm|hobby|workout|"
            r"beach|swimming|overnight|awake|quiet-house)[ -]gates?\b",
            "the step itself: teeth brushed, dressed",
        ),
        (
            r"\b(?:this|that|next|last|previous|every|each|quiet) tick\b",
            "now, this moment",
        ),
        (r"\bstate-[0-9a-f]{6,}\b", ""),
        (r"\b(?:daily|weekly|intended)-\d+\b", "name the thing itself"),
        (
            r"\b(?:routine_choice|previous_id|activity_change|duration_minutes|"
            r"private_stance|delay_reason|care_actions|wardrobe_additions)\b",
            "",
        ),
        (r"(?<![\w-])--(?:anchor|decision|delay-reason|duration|spoke-to|feeds)\b", ""),
    )
)


def tool_words(*texts):
    """The tools' own words in these texts, each once, in order. Never raises."""
    found = []
    try:
        for text in texts:
            if not isinstance(text, str):
                continue
            for pattern, plain in _TOOL_WORDING:
                for match in pattern.finditer(text):
                    word = match.group(0)
                    if word.casefold() not in (w.casefold() for w, _ in found):
                        found.append((word, plain))
    except Exception:  # noqa: BLE001 -- a check, never the record
        return []
    return found


def _wording(c, data, state, narrative, parent, now, ask=False):
    """'' when what she wrote is her own words, else a note that it was kept. With
    `ask`, the first write from a moment that carries the tools' words is refused
    once with the plain alternative; the next write from it is kept either way."""
    before = (parent or {}).get("state") or {}
    written = [
        new
        for new, old in (
            (narrative, (parent or {}).get("text")),
            (state.get("activity"), before.get("activity")),
            (state.get("transition"), before.get("transition")),
        )
        if new and new != old
    ]
    found = tool_words(*written)
    if not found:
        return ""
    words = ", ".join(f'"{w}"' for w, _ in found[:4])
    kept = (
        f"Kept as written, but {words} is the tools' wording, not your day's: "
        "leave it out of the next one."
    )
    if not ask:
        return kept
    try:
        path = c.life / WORDING_FILE
        moment = str(data.get("previous_id"))
        try:
            asked = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            asked = {}
        if isinstance(asked, dict) and asked.get("previous_id") == moment:
            return kept
        atomic_write(
            path,
            json.dumps(
                {
                    "previous_id": moment,
                    "words": [w for w, _ in found[:4]],
                    "at": now.isoformat(),
                }
            )
            + "\n",
        )
    except Exception:  # noqa: BLE001 -- cannot remember asking: never refuse
        return kept
    plain = []
    for _word, hint in found:
        if hint and hint not in plain:
            plain.append(hint)
    raise ValueError(
        f"Your record says {words}: that is the tools' wording, not your day's. "
        + (f"Say it plainly ({'; '.join(plain)}) " if plain else "Leave it out ")
        + "and run the same command again; nothing else in it is wrong. If you meant "
        "it as written, run it again unchanged and it is kept."
    )


def _note_missed_commitment(c, state, parent, now):
    """A commitment she said she is missing goes into the day's plan, once."""
    choice = (state.get("lifestyle") or {}).get("routine_choice") or {}
    if choice.get("decision") != "defer":
        return
    before = ((parent or {}).get("state", {}).get("lifestyle") or {}).get(
        "routine_choice"
    ) or {}
    if (
        before.get("anchor") == choice.get("anchor")
        and before.get("decision") == "defer"
    ):
        return
    import companion_life
    import companion_plan

    local = now.astimezone(ZoneInfo(c.timezone))
    active = companion_life.routine(c.life, local, c.agent)["active_suggestions"]
    found = next(
        (
            a
            for a in active
            if a.get("id") == choice.get("anchor") and a.get("commitment") is True
        ),
        None,
    )
    if not found:
        return
    companion_plan.ensure(c, local.date(), now)
    companion_plan.note(
        c,
        local.date(),
        f"missed {found.get('activity')} ({found.get('start')}–{found.get('end')}): "
        + str(choice.get("reason") or "")[:200],
        now,
    )


# ---- keeping the present honest without a model --------------------------
_VISUAL_KEYS = ("pose", "hands", "gaze", "framing", "props", "expression", "lighting")


def _carried_record(c, now=None):
    """The scene as it stands, as an `update` record: everything a model has to get right
    and keeps getting wrong (the previous id, every outfit id, the wants list, the day
    plan). A continuation or a transition changes a few fields of this; the rest is code.
    A stance or want that has lapsed is not carried (see `lapsed`).
    """
    cur = current(c)
    if not cur:
        raise ValueError(
            "there is no recorded scene yet; write the first one with `update --file`"
        )
    st, _gone = held(c, cur, now)
    rec = {
        "previous_id": cur["id"],
        "outfit": [item["id"] for item in st.get("outfit", [])],
        "location": st["location"],
        "activity": st["activity"],
        "mood": st["mood"],
        "wants": list(st.get("wants", [])),
        "private_stance": st.get("private_stance", ""),
    }
    if st.get("setting"):
        rec["setting"] = st["setting"]
    for key in ("place", "room"):
        if st.get(key):
            rec[key] = st[key]
    if "private" in st:
        rec["private"] = st["private"]
    for key in ("duration_minutes", "next"):
        if st.get(key) is not None:
            rec[key] = st[key]
    # The picture direction is carried only when it is whole; a partial one is rejected as
    # an invalid record, and a scene that never had one simply goes without.
    visual = st.get("visual")
    if isinstance(visual, dict) and all(
        isinstance(visual.get(k), str) and visual[k] for k in _VISUAL_KEYS
    ):
        rec["visual"] = {k: visual[k] for k in _VISUAL_KEYS}
    return rec


def _routine_choice(c, now, rec, anchor="", decision="", reason=""):
    """The routine_choice the lifestyle rules demand, or none when they are off. With an
    active anchor the answer has to be the model's (it is a real decision), so asking for
    it is an error that names the ids; with none, the only valid answer is "free"."""
    import companion_lifestyle

    if not companion_lifestyle.enabled(c):
        return None
    from companion_life import routine

    active = routine(c.life, now.astimezone(ZoneInfo(c.timezone)), c.agent)[
        "active_suggestions"
    ]
    if not active:
        return {
            "anchor": "free",
            "decision": "free",
            "reason": reason or f"continuing {rec['activity']}",
        }
    ids = [a["id"] for a in active]
    expected = [a for a in active if a.get("commitment") is True]
    if anchor and anchor in ids and decision in ("follow", "defer"):
        if decision == "defer" and not reason and anchor in {a["id"] for a in expected}:
            raise ValueError(
                "missing a commitment is a decision: say why with --reason"
            )
        return {
            "anchor": anchor,
            "decision": decision,
            "reason": reason or rec["activity"],
        }
    if not anchor and not decision:
        if expected:
            # A commitment is not deferred on her behalf: that is how her weekly plans
            # kept losing to whatever she was already doing.
            a = expected[0]
            raise ValueError(
                f"{a.get('activity')} ({a.get('start')}–{a.get('end')}) is a commitment and it "
                f"is on now: go (a transition with --anchor {a['id']} --decision follow) or "
                f"say why you are missing it (--anchor {a['id']} --decision defer --reason "
                '"...")'
            )
        # Staying where she is while an anchor is open is a deferral, and saying so is honest.
        return {
            "anchor": ids[0],
            "decision": "defer",
            "reason": reason or f"still in the middle of {rec['activity']}",
        }
    raise ValueError(
        "something you usually do is on now: pass --anchor one of "
        + ", ".join(ids)
        + " and --decision follow or defer"
    )


def continue_scene(
    c,
    text_,
    mood="",
    asleep=None,
    now=None,
    delay_reason="",
    anchor="",
    decision="",
    reason="",
    feeds=None,
    spoke_to=None,
    ask_wording=False,
    more=None,
):
    """Nothing has changed: the same scene, one short continuation.

    An activity that has run past its planned length needs a `delay_reason` to
    carry on; without a way to give one here, an overrunning dinner forced the
    model out of the short form and into hand-writing the whole record.

    `more` is how many more minutes she expects to be at it, from now. A moment
    begun without an estimate kept none, so only the two-hour mark ever looked at
    it again; said here, the estimate is the whole length so far plus what is left.
    """
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    rec = _carried_record(c, now)
    if more and int(more) > 0:
        began = current(c)["state"].get("started_at")
        try:
            so_far = (now - dt.datetime.fromisoformat(str(began))).total_seconds() / 60
        except (TypeError, ValueError):
            so_far = 0
        rec["duration_minutes"] = max(1, min(1440, round(max(0, so_far) + int(more))))
    if mood:
        rec["mood"] = mood
    if asleep is not None:
        rec["asleep"] = asleep
    if delay_reason:
        rec["delay_reason"] = delay_reason
    if feeds:
        rec["feeds"] = list(feeds)
    if spoke_to:
        rec["spoke_to"] = list(spoke_to)
    rec.update({"text": text_, "activity_change": "continue"})
    choice = _routine_choice(c, now, rec, anchor, decision, reason)
    if choice:
        rec["routine_choice"] = choice
    return update(c, rec, now, ask_wording=ask_wording)


PROMISE_PREFIX = "promise-"


def promise(
    c,
    title="",
    minutes=None,
    length=30,
    done="",
    drop="",
    reason="",
    delay_reason="",
    now=None,
):
    """Something she said she will do later, kept in her day so it is still hers then.

    Said and not written down, "I'll send you one when I'm out" was gone by the next
    turn: nothing runs after a reply, and the jobs that keep her day act only on what
    the record holds. A commitment comes due, wakes them, and is in front of them.
    `done` or `drop` with an id settles one, with the reason it went that way.
    """
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    cur = current(c)
    rec = _carried_record(c, now)
    settle = done or drop
    if settle:
        held = {item["id"]: item for item in cur["state"].get("commitments", [])}
        if settle not in held:
            raise ValueError(
                f"There is no commitment {settle!r}; the open ones are: "
                + (
                    ", ".join(i for i, v in held.items() if v["status"] == "planned")
                    or "none"
                )
            )
        if not reason.strip():
            raise ValueError("Say what happened with --reason")
        item = {
            **held[settle],
            "status": "completed" if done else "cancelled",
            "reason": reason.strip()[:300],
        }
    else:
        title = " ".join(str(title or "").split())
        if not title:
            raise ValueError("Say what you will do with --title")
        if minutes is None or not 0 <= minutes <= 7 * 24 * 60:
            raise ValueError("--in is minutes from now, at most a week")
        if not 5 <= length <= 24 * 60:
            raise ValueError("--for is how many minutes it takes, 5 to 1440")
        start = (now + dt.timedelta(minutes=minutes)).replace(second=0, microsecond=0)
        item = {
            "id": PROMISE_PREFIX
            + hashlib.sha256(
                (title.lower() + start.date().isoformat()).encode()
            ).hexdigest()[:12],
            "title": title[:160],
            "starts_at": start.isoformat(),
            "ends_at": (start + dt.timedelta(minutes=length)).isoformat(),
            "buffer_minutes": 0,
            "status": "planned",
            "reason": (reason.strip() or f"I told {c.human} I would.")[:300],
        }
    rec.update(
        {
            "text": cur.get("text") or rec["activity"],
            "activity_change": "continue",
            "commitments": [item],
        }
    )
    if delay_reason:
        rec["delay_reason"] = delay_reason
    out = update(c, rec, now)
    return {**out, "commitment": item}


def _place_location(c, place, room):
    """Words for where she is, from a place and a room: "home, in the bedroom", "at the Corner Cafe", "out"."""
    room = str(room or "").strip().lower()
    where = f", in the {room}" if room else ""
    if not place or place == "out":
        return "out" + where
    if place == "home":
        return "home" + where
    try:
        import companion_places

        for row in companion_places.places(c):
            if row.get("id") == place:
                if place == getattr(companion_places, "HOME_ID", "home"):
                    return "home" + where
                return f"at {row.get('name') or row.get('label') or place}" + where
    except Exception:  # noqa: BLE001 - a name is a nicety; the move is what matters
        pass
    return (
        f"at {str(place).removeprefix('place-').rsplit('-', 1)[0].replace('-', ' ')}"
        + where
    )


def transition_scene(
    c,
    activity,
    reason,
    text_,
    location="",
    outfit=None,
    mood="",
    duration=None,
    asleep=None,
    anchor="",
    decision="",
    setting="",
    now=None,
    place="",
    room="",
    new_place=None,
    with_=None,
    feeds=None,
    spoke_to=None,
    ask_wording=False,
):
    """A real change. Only what changed is named; `update` still applies every rule."""
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    rec = _carried_record(c, now)
    rec.update(
        {
            "activity": activity,
            "text": text_,
            "transition": reason,
            "activity_change": "transition",
        }
    )
    # The old plan is about the old activity; a real transition starts a new one.
    rec.pop("next", None)
    rec.pop("duration_minutes", None)
    rec.pop("visual", None)
    rec.pop("private", None)
    old_place, old_room = rec.get("place"), rec.get("room")
    moved = bool(location and location != rec.get("location")) or bool(
        (place and place != old_place) or (room and room != old_room)
    )
    if moved:
        # Somewhere else: whether she could be seen is about where she was. A
        # carried "public" followed her home from a cafe and read as a declaration,
        # so a shower at home was refused with "dress before going out". `update`
        # carries a setting only while the location stays the same; so does this.
        rec.pop("setting", None)
    if location and location != rec.get("location"):
        # Somewhere else: the old place is about the old location.
        rec.pop("place", None)
        rec.pop("room", None)
    if location:
        rec["location"] = location
    if place:
        rec["place"] = place
    if room:
        rec["room"] = room
    if not location and ((place and place != old_place) or (room and room != old_room)):
        # 3.63.0, the other way round: a new place or room without new words. The old location is about the old
        # place; a morning errand's "on the way to the shops" could otherwise ride along until bed.
        rec["location"] = _place_location(c, rec.get("place"), rec.get("room"))
    if new_place:
        rec["new_place"] = new_place
    if with_ is not None:
        rec["with"] = with_
    if feeds:
        # What this hour gave her, checked by `update` exactly as in a written record.
        rec["feeds"] = list(feeds)
    if spoke_to:
        rec["spoke_to"] = list(spoke_to)
    if outfit is not None:
        rec["outfit"] = outfit
    if mood:
        rec["mood"] = mood
    if duration:
        rec["duration_minutes"] = int(duration)
    # A transition ends sleep unless it says it is going to sleep. The flag carries forward,
    # and a scene that reads "cooking" but still says asleep keeps every overnight gate shut.
    rec["asleep"] = bool(asleep)
    if setting:
        rec["setting"] = setting
    choice = _routine_choice(c, now, rec, anchor, decision, reason)
    if choice:
        rec["routine_choice"] = choice
    return update(c, rec, now, ask_wording=ask_wording)


def last_confirmed(c):
    """The newest state a model actually looked at."""
    for row in events(c):
        if row["state"].get("confirmed", True):
            return row
    return None


def advance(c, now=None, min_age_minutes=20):
    """Carry the present forward when no model is available to confirm it.

    This never invents. It repeats the last recorded state with `confirmed`
    false, which is the honest claim: nothing has changed on the record, and
    nobody has checked. The hook turns that into "state unconfirmed since
    HH:MM" so the next conversation opens on a truthful present instead of a
    Tuesday evening presented as now.
    """
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    # The assembled context is cheap and depends on sensors, not only on state,
    # so refresh it whether or not the state itself needs carrying forward.
    try:
        import companion_active

        companion_active.write(c, now)
    except (OSError, ValueError, ImportError):
        pass
    previous = current(c)
    if not previous:
        return {"written": False, "reason": "no state to carry forward"}
    age = (
        now - dt.datetime.fromisoformat(previous["recorded_at"])
    ).total_seconds() / 60
    if previous["state"].get("confirmed", True) and age < min_age_minutes:
        return {
            "written": False,
            "reason": f"a model confirmed the state {int(age)} minutes ago",
        }
    with file_lock(c.life / ".presence.lock"):
        previous = current(c)
        utc = now.astimezone(dt.timezone.utc)
        slot = utc.replace(minute=utc.minute // 15 * 15, second=0, microsecond=0)
        ident = "advance-" + hashlib.sha256(slot.isoformat().encode()).hexdigest()[:16]
        if previous["id"] == ident:
            return {"written": False, "episode": previous}
        if now < dt.datetime.fromisoformat(previous["recorded_at"]):
            return {
                "written": False,
                "reason": "clock moved backward; state left alone",
            }
        state = {**previous["state"], "transition": "", "confirmed": False}
        anchor = last_confirmed(c)
        since = dt.datetime.fromisoformat(anchor["recorded_at"]) if anchor else None
        note = (
            "No change recorded and no model confirmed it"
            + (
                f" since {since.astimezone(ZoneInfo(c.timezone)).strftime('%H:%M')}"
                if since
                else ""
            )
            + "."
        )
        result = record(
            c.life,
            note,
            state["activity"],
            "in_progress",
            now,
            ident,
            c.agent,
            c.human,
            state=state,
        )
    for step in (write_emotive,):
        try:
            step(c, now)
        except OSError:
            pass
    try:
        import companion_active

        companion_active.write(c, now)
    except (OSError, ValueError, ImportError):
        pass
    return result


# ---- Emotive.md, rendered ------------------------------------------------
EMOTIVE_NOTE = (
    "<!-- Rendered from the presence state by companion_presence.py. Editing this file\n"
    "     changes nothing: the next state update overwrites it. Change how you feel by\n"
    "     recording a state, which is the only place a mood is real. -->"
)


def mood_history(c, limit=12):
    """Recent moods, newest first, one per recorded state."""
    out = []
    for row in events(c):
        state = row["state"]
        out.append(
            {
                "at": row["recorded_at"],
                "mood": state.get("mood", ""),
                "activity": state.get("activity", ""),
                "location": state.get("location", ""),
            }
        )
        if len(out) >= limit:
            break
    return out


def render_emotive(c, now=None):
    now = now or dt.datetime.now(ZoneInfo(c.timezone))
    row = current(c)
    lines = [f"# Emotive — {c.agent}", "", EMOTIVE_NOTE, ""]
    if not row:
        lines += [
            "No state has been recorded yet, so there is nothing here to feel.",
            "",
        ]
        return "\n".join(lines)
    state, _gone = held(c, row, now)
    when = dt.datetime.fromisoformat(row["recorded_at"]).astimezone(
        ZoneInfo(c.timezone)
    )
    lines += [
        "## Right now",
        f"_as of {when.strftime('%A')} {when.day} {when.strftime('%B, %H:%M')}_",
        "",
        f"**Mood.** {state.get('mood') or 'unrecorded'}",
        "",
        f"**Where and what.** {state.get('activity','')} — {state.get('location','')}",
        "",
    ]
    if state.get("wants"):
        lines += ["**What I want.**", ""] + [f"- {w}" for w in state["wants"]] + [""]
    if state.get("private_stance"):
        lines += [
            "**Where I actually stand.** " + state["private_stance"],
            "",
            "_This one is mine. It shapes how I answer; it is not a line to deliver._",
            "",
        ]
    history = mood_history(c)[1:]
    if history:
        lines += ["## How it has been moving", ""]
        for h in history:
            at = dt.datetime.fromisoformat(h["at"]).astimezone(ZoneInfo(c.timezone))
            lines.append(f"- {at.strftime('%a %H:%M')} — {h['mood']}")
        lines.append("")
    return "\n".join(lines)


def write_emotive(c, now=None):
    path = c.soul_dir / "Emotive.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, render_emotive(c, now))
    return path


def _feeds_arg(values):
    """`--feeds energy,fun` or `--feeds energy --feeds fun`, as the list a record holds."""
    return [x.strip() for v in values or () for x in str(v).split(",") if x.strip()]


SPOKE_HELP = (
    "who you talked to by phone or messages without being with them: ids or names, "
    "comma-separated or repeated"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=pathlib.Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("show")
    sub.add_parser("emotive")
    sub.add_parser("advance")
    ct = sub.add_parser(
        "continue",
        help="nothing changed: the same scene, one short continuation (code fills the rest)",
    )
    ct.add_argument("--text", required=True)
    ct.add_argument("--mood", default="")
    ct.add_argument(
        "--asleep",
        choices=("yes", "no"),
        help="say it if the record has the wrong answer",
    )
    ct.add_argument(
        "--delay-reason",
        default="",
        help="why the activity is running past its planned length",
    )
    ct.add_argument(
        "--duration",
        type=int,
        help="how many more minutes you expect to be at it, from now",
    )
    ct.add_argument(
        "--anchor", default="", help="the id of the usual time this answers"
    )
    ct.add_argument("--decision", choices=("", "follow", "defer"), default="")
    ct.add_argument(
        "--reason", default="", help="why, when you are missing a commitment"
    )
    ct.add_argument(
        "--feeds",
        action="append",
        default=None,
        help="what this gave you: energy, social or fun (comma-separated or repeated)",
    )
    ct.add_argument("--spoke-to", dest="spoke_to", action="append", help=SPOKE_HELP)
    tr = sub.add_parser(
        "transition",
        help="a real change; name only what changed, code fills the rest",
    )
    tr.add_argument("--activity", required=True)
    tr.add_argument(
        "--reason", required=True, help="why and how she got from there to here"
    )
    tr.add_argument("--text", required=True)
    tr.add_argument("--location", default="")
    tr.add_argument(
        "--outfit",
        default="",
        help="comma-separated wardrobe ids; omit to keep the outfit",
    )
    tr.add_argument("--mood", default="")
    tr.add_argument("--duration", type=int)
    tr.add_argument("--asleep", choices=("yes", "no"))
    tr.add_argument("--setting", choices=SETTINGS)
    tr.add_argument("--anchor", default="")
    tr.add_argument("--decision", choices=("", "follow", "defer"), default="")
    tr.add_argument(
        "--place",
        default="",
        help='where you are: "home", "out", or a place id from your places',
    )
    tr.add_argument("--room", default="", help="the room, when the place is home")
    tr.add_argument(
        "--new-place",
        default="",
        help="somewhere you have not been before, by name (with --place-description)",
    )
    tr.add_argument("--place-description", default="")
    tr.add_argument(
        "--with",
        dest="with_",
        default=None,
        help="who you are with now, comma-separated ids or names; empty for nobody",
    )
    tr.add_argument(
        "--feeds",
        action="append",
        default=None,
        help="what this gave you: energy, social or fun (comma-separated or repeated)",
    )
    tr.add_argument("--spoke-to", dest="spoke_to", action="append", help=SPOKE_HELP)
    pm = sub.add_parser(
        "promise",
        help="something you said you will do later, kept in your day until it is due",
    )
    pm.add_argument("--title", default="", help="what you will do, in a few words")
    pm.add_argument("--in", dest="in_", type=int, help="minutes from now")
    pm.add_argument(
        "--for", dest="for_", type=int, default=30, help="how many minutes it takes"
    )
    pm.add_argument("--done", default="", help="the id of one you kept")
    pm.add_argument("--drop", default="", help="the id of one you will not keep")
    pm.add_argument("--reason", default="", help="why, or what happened")
    pm.add_argument(
        "--delay-reason",
        default="",
        help="why the current activity is running past its planned length",
    )
    for name in ("update", "wardrobe"):
        p = sub.add_parser(name)
        p.add_argument("--file", type=pathlib.Path, required=True)
    args = parser.parse_args()
    c = cc.load(args.home)
    if args.action == "show":
        out = show(c)
    elif args.action == "emotive":
        out = {"written": str(write_emotive(c))}
    elif args.action == "advance":
        out = advance(c)
    elif args.action == "promise":
        out = promise(
            c,
            args.title,
            args.in_,
            args.for_,
            done=args.done,
            drop=args.drop,
            reason=args.reason,
            delay_reason=args.delay_reason,
        )
    elif args.action == "continue":
        out = continue_scene(
            c,
            args.text,
            args.mood,
            None if args.asleep is None else args.asleep == "yes",
            delay_reason=args.delay_reason,
            anchor=args.anchor,
            decision=args.decision,
            reason=args.reason,
            feeds=_feeds_arg(args.feeds),
            spoke_to=_feeds_arg(args.spoke_to),
            ask_wording=True,
            more=args.duration,
        )
    elif args.action == "transition":
        out = transition_scene(
            c,
            args.activity,
            args.reason,
            args.text,
            args.location,
            (
                [x.strip() for x in args.outfit.split(",") if x.strip()]
                if args.outfit
                else None
            ),
            args.mood,
            args.duration,
            None if args.asleep is None else args.asleep == "yes",
            args.anchor,
            args.decision,
            args.setting,
            place=args.place,
            room=args.room,
            new_place=(
                {"name": args.new_place, "description": args.place_description}
                if args.new_place
                else None
            ),
            with_=(
                None
                if args.with_ is None
                else [x.strip() for x in args.with_.split(",") if x.strip()]
            ),
            feeds=_feeds_arg(args.feeds),
            spoke_to=_feeds_arg(args.spoke_to),
            ask_wording=True,
        )
    else:
        data = json.loads(args.file.read_text(encoding="utf-8"))
        out = (
            update(c, data, ask_wording=True)
            if args.action == "update"
            else update_wardrobe(c, data)
        )
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)
