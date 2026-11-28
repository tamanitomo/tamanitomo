#!/usr/bin/env python3
"""Compile a scene prompt that produces the same person every time.

Consistent character generation does not come from a seed or a model; it comes
from describing the same person the same way in every single prompt. The parts
that must never vary — age, hair, eyes, build, complexion — are compiled from
the locked appearance section of SOUL.md, in a fixed order, and prepended to
whatever the scene happens to be. The scene comes from the recorded presence
state, so a photo is a glimpse of a moment that actually happened rather than a
staged one.

A reference portrait is stored in the vault for deliberate reuse. Ordinary
photos use the appearance description and current scene without an input image.
"""

from __future__ import annotations
import argparse
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import companion_config as cc
from companion_platform import atomic_write

# The order matters. A description read in a stable order produces a stable
# person; the same facts shuffled produce a different one.
IDENTITY_ORDER = (
    "age",
    "complexion",
    "eyes",
    "hair_color",
    "hair_style",
    "facial_hair",
    "marks",
    "build",
    "height",
    "style",
)

PORTRAIT_EXTS = ("png", "jpg", "webp")
EXCLUDE = "COMPANION-PROMPT-EXCLUDE"


def portrait_path(c):
    """The stored likeness, whatever it was uploaded as.

    A JPEG saved as `reference-portrait.jpg` used to be invisible here, because
    this only ever looked for the `.png` — so the reference existed and was
    never passed to anything.
    """
    base = c.data / "soul" / "reference-portrait"
    for ext in PORTRAIT_EXTS:
        candidate = base.with_suffix("." + ext)
        if candidate.is_file():
            return candidate
    return base.with_suffix(".png")


def identity_block(c, use_override=True):
    """The unvarying description of this person, from the locked SOUL section."""
    import companion_media as media

    override = media.effective(c).get("identity_override")
    if use_override and override is not None:
        return override
    import companion_identity as identity

    try:
        _, text = identity.read(c)
        section = identity.sections(text).get("appearance")
    except (OSError, ValueError):
        section = None
    if not section or not section["body"].strip():
        # Adopted Hermes profiles often have a hand-authored SOUL without kit
        # markers. Read an explicitly named appearance section without rewriting it.
        try:
            match = re.search(
                r"^#{1,3}\s+(?:Physical Description|Appearance|Visual Identity)\s*\n(.*?)(?=^#{1,3}\s|\Z)",
                text,
                re.M | re.S | re.I,
            )
        except UnboundLocalError:
            match = None
        if not match:
            return ""
        section = {"body": match.group(1)}
    # The section ends with instructions addressed to her — how to maintain a
    # wardrobe, and the command that does it. Marked in the template so it can
    # be cut here; in a SOUL written before the marker existed, the paragraph
    # holding the first inline code span is where the description stopped and
    # the instructions began. Cut by paragraph, not by line: the sentence above
    # the command belongs to the command, and a line is not a thought.
    kept = []
    for block in re.split(r"\n\s*\n", section["body"]):
        if EXCLUDE in block or "`" in block:
            break
        kept.append(block)
    lines = [
        l.strip()
        for l in "\n".join(kept).splitlines()
        if l.strip() and "✎ EDIT" not in l
    ]
    # Headings and comments are how the file is organized for a reader; a prompt
    # that carries "## Physical Description" is describing a document.
    lines = [l for l in lines if not l.startswith("<!--") and not l.startswith("#")]
    return " ".join(lines).strip()


# Visual fields that have a box of their own. Anything else in `visual` describes
# what she is doing, so it belongs with the scene.
OWN_BOX = {"lighting": "lighting", "framing": "camera"}


def place_look(c, state, limit=160):
    """How the place looks, as she first described it, so the shop or the room she
    goes back to is the same shop and the same room in every picture. '' when the
    record names no place, or one with nothing to show (her home as a whole, out)."""
    ident = state.get("place")
    if not ident:
        return ""
    try:
        import companion_places as places

        found = next((p for p in places.places(c) if p["id"] == ident), None)
    except (OSError, ValueError):
        return ""
    if not found:
        return ""
    if ident == places.HOME_ID:
        room = next(
            (
                r
                for r in found.get("rooms", [])
                if r["name"].casefold() == str(state.get("room", "")).casefold()
            ),
            None,
        )
        if not (room and room.get("description")):
            return ""
        look = f"the {room['name'].lower()}: {room['description']}"
    else:
        look = f"{found['name']}: {found['description']}"
    if len(look) <= limit:
        return look
    return look[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def scene_block(c, record=None):
    """Where she is and what she is doing. Only that.

    It used to append the outfit, the light and the framing as well, which put the
    same clothes into the scene box and the wardrobe box, and the framing into the
    scene, the camera box and the tag list at once. Every one of those has a place
    of its own; what belongs here is the moment.
    """
    from companion_presence import current

    scene = record if record is not None else current(c)
    if not scene:
        return "", None
    state = scene["state"]
    # Locations get recorded however they were written — "the kitchen" wants an
    # "in", "in the car on the highway" already has one.
    place = state.get("location", "")
    if place and not re.match(
        r"(in|on|at|by|near|inside|outside|under|beside)\b", place.strip(), re.I
    ):
        place = "in " + place
    visual = state.get("visual") or {}
    parts = [state.get("activity", ""), place, place_look(c, state)]
    parts.extend(
        f"{key}: {value}"
        for key, value in visual.items()
        if value and key not in OWN_BOX
    )
    return ", ".join(p for p in parts if p), scene


# Daylight by the clock, for the times nothing recorded the light. Approximate
# on purpose: a picture wants to know it is golden hour, not the sun's azimuth.
DAYLIGHT = (
    (5, "soft dawn light"),
    (8, "bright morning light"),
    (11, "midday daylight"),
    (16, "warm late afternoon light"),
    (19, "golden hour, low sun"),
    (21, "blue hour dusk"),
)
INDOOR_WORDS = (
    "indoors",
    "inside",
    "room",
    "bedroom",
    "kitchen",
    "living room",
    "office",
    "home",
    "car",
    "bed",
    "sofa",
    "couch",
    "bath",
    "shower",
    "studio",
    "cafe",
    "restaurant",
    "shop",
)
OUTDOOR_WORDS = (
    "beach",
    "park",
    "street",
    "road",
    "highway",
    "trail",
    "forest",
    "garden",
    "field",
    "mountain",
    "coast",
    "shore",
    "outside",
    "outdoors",
    "sky",
    "city",
)


# Words in the weather's description that mean the sun is hidden.
OVERCAST_WORDS = (
    "overcast",
    "cloud",
    "rain",
    "drizzle",
    "shower",
    "mist",
    "fog",
    "snow",
    "sleet",
    "thunder",
    "storm",
)


def _sun_today(c, now):
    """(sunrise, sunset, description) for today from the senses job's weather file,
    as aware datetimes; None when it is missing, from another day or unreadable."""
    import datetime as dt

    try:
        meta = json.loads((c.soul_dir / "ambient" / "weather.json").read_text("utf-8"))
        checked = dt.datetime.fromisoformat(str(meta["checked_at"]))
        checked = checked if checked.tzinfo else checked.replace(tzinfo=now.tzinfo)
        today = now.date()
        if checked.astimezone(now.tzinfo).date() != today:
            return None

        def clock(value):
            t = dt.datetime.strptime(str(value).strip().upper(), "%I:%M %p").time()
            return dt.datetime.combine(today, t, now.tzinfo)

        rise, down = clock(meta["sunrise"]), clock(meta["sunset"])
        if not rise < down:
            return None
        return rise, down, str(meta.get("description") or "").lower()
    except Exception:  # noqa: BLE001 -- no file, no sun: the clock's table answers
        return None


def _daylight_by_sun(now, rise, down, sky):
    """The light from today's real sunrise and sunset; None at night."""
    import datetime as dt

    hour = dt.timedelta(hours=1)
    if now < rise - hour / 2 or now >= down + hour / 2:
        return None
    if now < rise + hour:
        label = "soft dawn light"
    elif now >= down:
        return "blue hour dusk"
    elif now >= down - hour:
        label = "golden hour, low sun"
    else:
        noon = rise + (down - rise) / 2
        label = (
            "bright morning light"
            if now < noon - 2 * hour
            else (
                "midday daylight"
                if now < down - 2.5 * hour
                else "warm late afternoon light"
            )
        )
    if any(w in sky for w in OVERCAST_WORDS):
        return (
            "soft grey dawn light"
            if label == "soft dawn light"
            else ("soft overcast daylight")
        )
    return label


def lighting_guess(c, location="", now=None):
    """What the light is probably doing, when nothing recorded it.

    A guess, and only ever used where the field would otherwise be blank: a
    recorded `visual.lighting` always wins. Today's real sunrise and sunset (and
    whether the sky is overcast) come from the senses job's weather file; without
    it, a table by the clock, which knows nothing of the season, answers.
    """
    import datetime as dt

    try:
        zone = (
            dt.timezone.utc
            if not c.timezone
            else __import__("zoneinfo").ZoneInfo(c.timezone)
        )
    except Exception:
        zone = dt.timezone.utc
    now = (now or dt.datetime.now(zone)).astimezone(zone)
    hour = now.hour
    place = str(location or "").lower()
    outdoor = any(w in place for w in OUTDOOR_WORDS)
    indoor = any(w in place for w in INDOOR_WORDS) and not outdoor
    night = "warm indoor lamplight" if indoor else "night, ambient streetlight"
    sun = _sun_today(c, now)
    if sun:
        daylight = _daylight_by_sun(now, *sun)
        if daylight is None:
            return night
    else:
        # Before dawn and after dusk there is no daylight to describe, whatever the
        # table's last row says.
        if hour < 5 or hour >= 22:
            return night
        daylight = DAYLIGHT[0][1]
        for start, label in DAYLIGHT:
            if hour >= start:
                daylight = label
    if indoor:
        return daylight + " through a window"
    return daylight


def feeling_text(state):
    """Flatten mood and immediate wants without leaking Python list syntax."""
    values = []
    mood = str(state.get("mood", "")).strip()
    if mood:
        values.append(mood)
    wants = state.get("wants", [])
    if isinstance(wants, list):
        values.extend(str(value).strip() for value in wants if str(value).strip())
    elif str(wants).strip():
        values.append(str(wants).strip())
    return ", ".join(values)


def recorded_parts(c, record=None):
    """The recorded moment, split into the boxes a workflow actually has.

    `scene_block` joins everything into one line because a single-prompt workflow
    has nowhere else to put it. A workflow with separate conditioning wants the
    outfit in wardrobe and the light in lighting, so the scene is left holding only
    what it is: where she is and what she is doing.

    One function does the splitting. Two of them meant the recorded path handed a
    whole joined line to the scene box and then set wardrobe, lighting and framing
    again beside it, so the same clothes were described twice and the framing three
    times -- once as its own box, once inside the scene, and once in the tag list.
    """
    from companion_presence import current, held, visible_outfit, wardrobe

    scene = record if record is not None else current(c)
    state = (scene or {}).get("state", {}) if scene else {}
    # What the camera sees, not every layer she has on: a base layer under
    # something else is not part of the picture.
    try:
        closet = wardrobe(c)["items"]
    except Exception:
        closet = ()
    _kind, outfit = visible_outfit(state, closet)
    visual = state.get("visual") or {}
    location = state.get("location", "")
    action = [state.get("activity", ""), location]
    action += [
        f"{key}: {value}"
        for key, value in visual.items()
        if value and key not in OWN_BOX
    ]
    return {
        "identity": identity_block(c),
        "scene": ", ".join(p for p in action if p),
        "wardrobe": outfit,
        # A want that has lapsed is not part of this picture: a morning chore was
        # still going into the prompt in the evening.
        "feeling": feeling_text(held(c, scene)[0] if record is None else state),
        "lighting": visual.get("lighting") or lighting_guess(c, location),
        "camera": visual.get("framing") or "",
    }


def prompt_parts(c, record=None):
    return recorded_parts(c, record)


# How a refusal names what the record says she has on.
UNDRESSED_WORDS = {
    "undressed": "undressed",
    "bathing": "in the bath or shower",
    "towel": "in a towel",
    "underwear": "in your underwear",
}


def undressed_render_allowed(c, kind=None):
    """Whether a recorded undressed moment may be photographed as one.

    The same single gate every adult release asks: the user's switches AND the
    closeness readiness `companion_intimacy` owns -- except a towel, which is a
    tease rather than a nude and opens a stage sooner. Returns (allowed, why not),
    the why in her terms (companion_media.photo_standing), never the gate's.
    """
    import companion_media as media

    standing = media.photo_standing(c)
    allowed = standing["towel"] if kind == "towel" else standing["undressed"]
    return allowed, "" if allowed else standing["why"]


def not_ready(c, kind, why):
    """The refusal for a photo she is not ready to send, and what she could offer.

    Only what she really could send is offered: suggesting a towel the command would
    then refuse is how the last promise turned into a made-up excuse.
    """
    towel = kind in ("bathing", "undressed") and undressed_render_allowed(c, "towel")[0]
    if not kind:
        after = "one of you as you are"
    elif towel and kind == "bathing":
        after = "one wrapped in a towel once you are out, or one once you are dressed"
    elif towel:
        after = "one in a towel, or one once you are dressed"
    else:
        after = "one once you are dressed"
    return (
        f"That is not a photo you are ready to send {c.human}: {why}. Say so as yourself; it "
        "is how you feel, so never explain it as a setting, a filter or a model. If you want "
        f"to, offer something you really could send ({after}, kept with the presence "
        "`promise` command so it is still yours to do later), or nothing."
    )


def recorded_overrides(c, record=None):
    from companion_presence import current

    record = record if record is not None else current(c)
    if not record or not (record.get("state") or {}).get("activity"):
        raise ValueError("No recorded scene to photograph")
    parts = recorded_parts(c, record)
    # Identity is the preset's or the profile's business, not the moment's.
    return {k: v for k, v in parts.items() if k != "identity" and v}


def style_block(c):
    from companion_render import load_styles

    style = load_styles().get(c.image_style) or {}
    return style.get("soul", "")


def compile_prompt(c, extra="", use_reference=False):
    """The whole prompt as prose, for a provider that takes one block of text.

    A hosted model reads sentences, so everything is spelled out here rather than
    split into boxes — but each thing is still said exactly once, and the scene is
    the scene rather than a bag with the wardrobe and the lighting folded into it.
    """
    identity = identity_block(c)
    parts = recorded_parts(c)
    scene, record = scene_block(c)
    style = style_block(c)
    if not identity:
        return {
            "ready": False,
            "reason": "no appearance description in SOUL.md — a photo of nobody in particular "
            "produces a different person every time. Fill in the appearance section "
            "first: companion identity appearance",
        }
    if not scene:
        return {
            "ready": False,
            "reason": "no recorded state, so there is no moment to photograph. A scene invented "
            "for the camera is exactly what this pipeline exists to prevent.",
        }
    from companion_presence import wardrobe_clause

    pieces = [identity]
    if parts.get("wardrobe"):
        pieces.append("She is " + wardrobe_clause(parts["wardrobe"]))
    pieces.append(scene)
    if parts.get("feeling"):
        pieces.append(parts["feeling"])
    if parts.get("lighting"):
        pieces.append(parts["lighting"])
    if parts.get("camera"):
        pieces.append(parts["camera"])
    if extra.strip():
        pieces.append(extra.strip())
    if style:
        pieces.append(style)
    prompt = " ".join(p.rstrip(".") + "." for p in pieces if p)
    reference = portrait_path(c)
    import companion_media as media

    recipe = media.effective(c)
    selected = recipe.get("routes", {}).get("portrait") or recipe.get("default_preset")
    return {
        "ready": True,
        "prompt": prompt,
        "image_preset": selected or None,
        "generation_command": (
            ("companion_portrait.py --home " + str(c.home) + " generate")
            if selected
            else None
        ),
        "identity": identity,
        "scene": scene,
        "style": style,
        "reference_image": (
            str(reference) if use_reference and reference.is_file() else None
        ),
        "recorded_at": record["recorded_at"] if record else None,
        "note": (
            "Generate a fresh image from the appearance description and scene. "
            "Do not attach the stored portrait unless reference reuse was explicitly requested. "
            "Keep the identity wording unchanged."
        ),
    }


def save_reference(c, source):
    """Store a likeness as the canonical reference."""
    import companion_timeline as timeline

    data, ext = timeline.load_image(str(source))
    target = (c.data / "soul" / "reference-portrait").with_suffix("." + ext)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    # One canonical likeness: replacing a PNG with a JPEG must not leave the old
    # face behind for portrait_path to find first.
    for other in PORTRAIT_EXTS:
        stale = target.with_suffix("." + other)
        if stale != target and stale.is_file():
            stale.unlink()
    return {
        "saved": str(target),
        "bytes": len(data),
        "note": "Stored in the vault, so it is covered by the same history as everything else.",
    }


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--home", type=pathlib.Path)
    s = p.add_subparsers(dest="cmd", required=True)
    pr = s.add_parser("prompt", help="compile the scene prompt for right now")
    pr.add_argument(
        "--use-reference",
        action="store_true",
        help="Explicitly reuse the saved portrait as an input image",
    )
    pr.add_argument("--extra", default="", help="anything specific to this shot")
    gp = s.add_parser(
        "generate", help="generate using the saved Image Studio category/workflow"
    )
    gp.add_argument("--category", default="portrait")
    gp.add_argument("--preset", default="")
    gp.add_argument("--scene")
    # One flag per structured box, so a requested picture fills the same boxes a
    # recorded one does instead of folding light and framing into the scene.
    gp.add_argument(
        "--wardrobe",
        help="only when nothing is recorded; otherwise the photo shows what you have on",
    )
    gp.add_argument("--lighting")
    gp.add_argument("--camera")
    gp.add_argument("--feeling")
    gp.add_argument(
        "--allow-nsfw",
        action="store_true",
        help="The intended image explicitly includes adult content",
    )
    gp.add_argument(
        "--intimate",
        action="store_true",
        help="A photo of you undressed, which you choose. Only once closeness and the "
        "user's adult-image setting allow it; the command says so when they do not",
    )
    gp.add_argument(
        "--recorded",
        action="store_true",
        help="Use the current recorded scene and wardrobe exactly",
    )
    rv = s.add_parser(
        "review", help="Review an externally generated image before delivery"
    )
    rv.add_argument("--source", required=True)
    rv.add_argument("--scene", required=True)
    rv.add_argument("--allow-nsfw", action="store_true")
    rf = s.add_parser("reference", help="store a likeness as the canonical reference")
    rf.add_argument("--source", required=True)
    s.add_parser("show")
    a = p.parse_args()
    c = cc.load(a.home)
    if a.cmd == "prompt":
        out = compile_prompt(c, a.extra, a.use_reference)
    elif a.cmd == "generate":
        import companion_media as media

        overrides = {
            k: getattr(a, k)
            for k in ("scene", "wardrobe", "lighting", "camera", "feeling")
            if getattr(a, k)
        } or None
        intimate = bool(a.intimate)
        if intimate:
            # Asked here rather than left to the scanner: without it the render ran,
            # came back held, and a clothed replacement arrived instead.
            allowed, why = undressed_render_allowed(c)
            if not allowed:
                raise ValueError(not_ready(c, None, why))
        if not a.recorded:
            # A requested photo is still of her as she is now: compile carries her
            # outfit over. Undressed, with nothing said about what the picture shows,
            # the modesty negatives and an empty wardrobe argued and the model settled
            # it by dressing her. Say what is possible instead, so the answer she gives
            # is hers.
            from companion_presence import (
                current,
                private_reason,
                undress,
                visible_outfit,
                wardrobe,
            )

            state = (current(c) or {}).get("state", {})
            closet = wardrobe(c)["items"]
            # No record at all reads as an empty outfit; that is not undressed.
            reason = private_reason(state, closet) if state.get("activity") else None
            if reason == "declared":
                raise ValueError(
                    "She marked this moment private; it cannot be photographed."
                )
            if a.wardrobe and state.get("activity"):
                # What she has on is recorded, and a photo is of her as she is. A flag
                # that dressed her for the picture could show a dress she wore last
                # week while she was recorded at the pool in a swimsuit.
                kind, worn = visible_outfit(state, closet)
                raise ValueError(
                    "A photo shows what you have on: "
                    + (worn or UNDRESSED_WORDS.get(kind, "nothing recorded"))
                    + ". To be in something else for it, change first with the presence "
                    "`transition --outfit` (which takes the time changing takes, and only "
                    "works with what you have with you), then take the photo without "
                    "--wardrobe."
                )
            if reason == "undressed" and not intimate:
                kind = undress(state, closet)[0]
                allowed, why = undressed_render_allowed(c, kind)
                if not allowed:
                    raise ValueError(
                        f"You are {UNDRESSED_WORDS.get(kind, 'undressed')} right now, so a "
                        "photo of you now is a photo of that. "
                        + not_ready(c, kind, why)
                    )
                # A towel she is ready to send is photographed as it is: wrapped, with
                # the modesty negatives on. Anything barer is hers to choose outright.
                if kind != "towel":
                    raise ValueError(
                        f"You are {UNDRESSED_WORDS.get(kind, 'undressed')} right now, so a "
                        "photo of you now is a photo of that. Add --intimate if you choose "
                        "to send one; otherwise send something else, or say no."
                    )
        if a.recorded:
            overrides = recorded_overrides(c)
            # A recorded bath is only photographable as one. Leaving the wardrobe
            # blank while the modesty negatives still forbid bare skin asks the model
            # for a contradiction, and it resolves it by putting clothes back on --
            # which is the whole complaint. Either the negatives lift, or no photo.
            from companion_presence import current, private_reason, undress, wardrobe

            state = (current(c) or {}).get("state", {})
            closet = wardrobe(c)["items"]
            reason = private_reason(state, closet)
            if reason == "declared":
                raise ValueError(
                    "She marked this moment private; it cannot be photographed."
                )
            if reason == "undressed":
                kind = undress(state, closet)[0]
                allowed, why = undressed_render_allowed(c, kind)
                if not allowed:
                    raise ValueError(
                        "This moment is a private one and cannot be photographed: "
                        + why
                    )
                intimate = kind in ("undressed", "bathing", "underwear")
        if intimate:
            # Undressed means no wardrobe box at all. Left out, a preset's default
            # outfit filled it, and an intimate render was asked to show a tee.
            overrides = {"wardrobe": "", **(overrides or {})}
        out = media.generate(
            c,
            a.preset,
            a.category,
            overrides,
            allow_nsfw=a.allow_nsfw,
            intimate=intimate,
        )
        # First, and copied verbatim: the line that sends this picture in a reply.
        # Left to compose it herself she once wrote a path that did not exist, and
        # what arrived was the leftover alt text instead of a photo.
        out = {"send": "MEDIA:" + out["path"], **out}
    elif a.cmd == "review":
        import companion_media_review as review

        out = review.inspect(c, pathlib.Path(a.source), a.scene, a.allow_nsfw)
    elif a.cmd == "reference":
        out = save_reference(c, a.source)
    else:
        ref = portrait_path(c)
        out = {
            "identity": identity_block(c),
            "style": style_block(c),
            "reference_image": str(ref) if ref.is_file() else None,
        }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
