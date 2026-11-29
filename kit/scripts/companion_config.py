#!/usr/bin/env python3
"""Profile resolution and context budgeting.

Every other script in the kit asks this module where things live and how much room
it has. Nothing else may hardcode a path, a name, or a size.

Budgets are derived from the model's real context window rather than guessed, using
the same arithmetic Hermes uses to truncate context files (prompt_builder.py:
max_chars = clamp(context_length * 4 * 0.06, 20_000, 500_000)). That matters because
a companion running on an 8K local model and one on a 272K cloud model cannot carry
the same amount of context, and the small one must degrade by carrying less rather
than by being silently cut off mid-sentence.
"""

from __future__ import annotations
import dataclasses
import json
import os
import pathlib
from typing import Optional
from companion_platform import default_home, atomic_write
import re

CONFIG_NAME = "companion.json"
DEFAULT_CONTEXT_TOKENS = 32768
# detect_context_tokens returns this as its source when it found nothing to read.
# A guess must never be treated as evidence that a recorded window is now wrong.
FALLBACK_SOURCE = "fallback default"


def detected_for_real(how: str) -> bool:
    return not str(how).startswith(FALLBACK_SOURCE)


# Session sources that are the companion's own machinery rather than a person:
# scheduled jobs, tool runs, sub-agents and setup audits. Their "user" turns are
# prompts the kit wrote, so they must never count as the human having spoken.
MACHINE_SESSION_SOURCES = (
    "cron",
    "subagent",
    "tool",
    "config-audit",
    "local-default-audit",
    "local-tool-proof",
)


def machine_sources_sql(column: str) -> str:
    """A SQL condition excluding machine sessions; the source list is constant."""
    listed = ",".join(f"'{source}'" for source in MACHINE_SESSION_SOURCES)
    return f"lower(coalesce({column},'')) NOT IN ({listed})"


_parsed_files: dict = {}


def yaml_load(text: str):
    """Parse YAML with PyYAML's C parser when it is built in, else pure Python.

    Same result; Hermes's config.yaml takes ~5 ms instead of ~33 ms, and the
    per-turn hook parses it several times in a fresh process.
    """
    import yaml

    return yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def hermes_config(home) -> dict:
    """Hermes's config.yaml for reading only, parsed once per on-disk version."""
    path = pathlib.Path(home) / "config.yaml"
    if not path.exists():
        return {}
    return _read_parsed(path, yaml_load) or {}


def _read_parsed(path: pathlib.Path, parse):
    """Parse a Hermes-owned file once per on-disk version.

    config.load runs on every request, and the Hermes config and the models.dev
    catalog took ~100 ms to re-parse each time. Treat the result as read-only.
    """
    stat = path.stat()
    key = (str(path), parse)
    version = (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
    cached = _parsed_files.get(key)
    if cached and cached[0] == version:
        return cached[1]
    value = parse(path.read_text(encoding="utf-8"))
    _parsed_files[key] = (version, value)
    return value


# Hermes' own context-file rule, reproduced so we can stay under it deliberately.
HERMES_CHARS_PER_TOKEN = 4
# Characters per token by model family, to turn the token budgets below into characters for
# the model that will read them. The budgets assume 4 (OpenAI's tokenizer on English prose).
# Claude's current tokenizer spends a token per ~2.5 characters of this kit's injected text
# (Anthropic's token counter, 2026-11-26: 2.4-2.8 on prose, ~2.0 on file paths), so a budget
# meant as N tokens cost about 1.6 N on Claude.
CHARS_PER_TOKEN = {"claude": 2.5}


def chars_per_token(model) -> float:
    """Characters per token for `model` (its family), HERMES_CHARS_PER_TOKEN when unknown."""
    name = str(model or "").lower()
    for family, ratio in CHARS_PER_TOKEN.items():
        if family in name:
            return ratio
    return float(HERMES_CHARS_PER_TOKEN)


def budget_scale(model) -> float:
    """How much of each character budget fits the same tokens on `model` (1.0 when unknown)."""
    return chars_per_token(model) / HERMES_CHARS_PER_TOKEN


HERMES_CONTEXT_FILE_FRACTION = 0.06
HERMES_CONTEXT_FILE_FLOOR = 20_000
HERMES_CONTEXT_FILE_CEILING = 500_000
# The per-turn injection takes a smaller slice than a context file: it is paid on
# every single turn, where SOUL.md rides in the cached prefix.
INJECTION_FRACTION = 0.03
INJECTION_MIN = 1_200
INJECTION_MAX = 9_000
# A conversation is different (3.52.0): its snapshot is sent once, on the first turn, and later
# turns re-read it from the cache and add only what changed, so it may carry everything the
# window comfortably holds. Tamanitomo means "friend's soul": in a conversation she should have
# all of herself, not the 9,000 characters a scheduled run gets. Scheduled runs keep the cap
# above (each is one turn, sent whole every time).
CONVERSATION_INJECTION_FRACTION = 0.08
CONVERSATION_INJECTION_MAX = 80_000
# What is known about the human is the point of the product, so it does not compete with
# the other sections for their share: it gets a reserve of its own on top of the cap, sized
# from the window (2% of it, in characters, up to 60,000). A 9,000-character cap once left
# room for two facts out of seventy-eight. The reserve counts toward injection_cap, so the
# hook-output spill limit that follows injection_cap follows this too.
FACTS_FRACTION = 0.02
FACTS_RESERVE_MAX = 60_000
# The last messages from the human's other conversations -- another channel, or this
# one before the morning's fresh start -- quoted so a new session can pick the thread
# up. Reserved on top, like the facts, so it never pushes another section out. Sized
# for a real stretch of conversation (about forty messages): 4,000 characters held
# five or six, and a companion reached in a second place did not know the two of
# them had already talked that day. It is sent once per session and again only when
# something new was said elsewhere, so the cost follows switching places, not turns.
CONVERSATION_FRACTION = 0.02
CONVERSATION_RESERVE_MAX = 16_000
# The vault map is sent once per session and then rides in the cached prefix, so
# it may take a larger slice than the per-turn injection. Automatic sizing gives
# it a tenth of the window, up to 25K tokens; a fixed setting may go higher.
VAULT_INDEX_FRACTION = 0.10
VAULT_INDEX_AUTO_MAX_TOKENS = 25_000
VAULT_INDEX_MIN_CHARS = 2_000

# subject, object, possessive-determiner, possessive-pronoun, reflexive.
# Third-person singular only: setup asks whether the companion is male or female
# and every template, persona and catalog line is written to agree with a
# singular verb. A plural set would need a parallel set of verb forms.
# What a job is for, which is what decides how much thinking it is worth paying
# for. Named rather than numbered so the recommendation table can talk about them.
# What kind of agent this is. Not a personality setting — a decision about what
# machinery exists at all.
#
#   companion  a full life: a present, moods, a relationship, outreach.
#   colleague  a personality that grows and remembers, and no social outreach.
#              It speaks first only when something is actually broken. This is
#              what most people who like the idea but do not want a companion
#              are actually asking for.
#   worker     no relationship layer. It does work, keeps records, and stays
#              quiet. Missions and the vault, none of the inner life.
AGENT_TYPES = {
    "companion": "A full life: a present, moods, a relationship, and permission to write first.",
    "colleague": "A personality that grows and remembers you, but never reaches out socially — "
    "only when something is genuinely broken.",
    "worker": "No relationship layer at all. Work, records, and quiet.",
}

JOB_TIERS = {
    "loops": "the 15- and 30-minute loops that keep the present moving",
    "reflection": "the daily, weekly and monthly jobs that decide what lasts",
    "chat": "conversation itself, which Hermes owns",
}
REASONING_EFFORTS = (
    "none",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
    "ultra",
)

# What an unprompted message may contain, and whether it may. "ask" is the
# middle setting that most people actually want: she may offer a photo, she may
# not attach one unasked.
CONTENT_KINDS = ("text", "image", "voice")
PERMISSIONS = ("yes", "ask", "no")

PRONOUNS = {
    "she": ("she", "her", "her", "hers", "herself"),
    "he": ("he", "him", "his", "his", "himself"),
    "they": ("they", "them", "their", "theirs", "themselves"),
}


def _clamp(v, lo, hi):
    return max(lo, min(int(v), hi))


def soul_cap(context_tokens: int) -> int:
    """Chars at which Hermes head/tail-truncates a context file such as SOUL.md."""
    return _clamp(
        context_tokens * HERMES_CHARS_PER_TOKEN * HERMES_CONTEXT_FILE_FRACTION,
        HERMES_CONTEXT_FILE_FLOOR,
        HERMES_CONTEXT_FILE_CEILING,
    )


def injection_cap(context_tokens: int, conversation: bool = False) -> int:
    """Chars the per-turn continuity injection may occupy (a conversation's is larger)."""
    if conversation:
        return _clamp(
            context_tokens * HERMES_CHARS_PER_TOKEN * CONVERSATION_INJECTION_FRACTION,
            INJECTION_MIN,
            CONVERSATION_INJECTION_MAX,
        )
    return _clamp(
        context_tokens * HERMES_CHARS_PER_TOKEN * INJECTION_FRACTION,
        INJECTION_MIN,
        INJECTION_MAX,
    )


def facts_reserve(context_tokens: int) -> int:
    """Chars reserved, on top of injection_cap(), for what is known about the human.
    None on a tiny window, where every section is already fighting for a fragment."""
    if tier(context_tokens) == "tiny":
        return 0
    return _clamp(
        context_tokens * HERMES_CHARS_PER_TOKEN * FACTS_FRACTION,
        0,
        FACTS_RESERVE_MAX,
    )


def conversation_reserve(context_tokens: int) -> int:
    """Chars reserved, on top of injection_cap(), for recent messages from the human's
    other conversations. None on a tiny window."""
    if tier(context_tokens) == "tiny":
        return 0
    return _clamp(
        context_tokens * HERMES_CHARS_PER_TOKEN * CONVERSATION_FRACTION,
        0,
        CONVERSATION_RESERVE_MAX,
    )


def vault_index_cap(context_tokens: int, setting: int = -1) -> int:
    """Chars the once-per-session vault map may occupy. `setting` is tokens:
    -1 sizes it from the window, 0 switches the map off. Never more than half the
    window, whatever was asked for."""
    if setting == 0:
        return 0
    ceiling = context_tokens * HERMES_CHARS_PER_TOKEN // 2
    if setting < 0:
        tokens = min(
            int(context_tokens * VAULT_INDEX_FRACTION), VAULT_INDEX_AUTO_MAX_TOKENS
        )
    else:
        tokens = setting
    return max(VAULT_INDEX_MIN_CHARS, min(tokens * HERMES_CHARS_PER_TOKEN, ceiling))


def tier(context_tokens: int) -> str:
    if context_tokens <= 16_384:
        return "tiny"
    if context_tokens <= 65_536:
        return "small"
    if context_tokens <= 200_000:
        return "medium"
    return "large"


# Proportions of the injection budget left after the fixed rules and lookup tail.
# Open loops and the handoff earn the most because they are what the agent acts on.
# Weights descend in the same order as _PRIORITY below, so a section never gets
# a larger share than something the kit considers more important.
_WEIGHTS = {
    "loops": 0.22,
    "handoff": 0.19,
    "standing": 0.14,
    "facts": 0.13,
    "relationship": 0.10,
    "episodes": 0.09,
    "preferences": 0.06,
    "questions": 0.04,
    "ambient": 0.03,
}
# Degradation order for small windows: drop whole sections rather than starve every
# one of them into uselessness. Knowing the human outranks the agent's own fiction,
# and a rule the human gave outranks a fact about them: being told twice how to
# work with someone is being told you were not listening.
_PRIORITY = [
    "loops",
    "handoff",
    "standing",
    "facts",
    "relationship",
    "episodes",
    "preferences",
    "questions",
    "ambient",
]
_MIN_USEFUL = 150


@dataclasses.dataclass
class Companion:
    """One agent. `profile` is '' for the root Hermes home, else profiles/<name>/."""

    persona: str = "warm"
    cron_active: bool = True
    agent: str = "Companion"
    pronoun_set: str = "she"
    human_pronoun_set: str = "he"
    human: str = "the user"
    names: list = dataclasses.field(default_factory=list)
    age: int = 24
    # A birthdate rather than an age, so the companion gets older with you and
    # has a birthday you can mark. `age` above is what setup recorded on the day
    # it ran; `current_age` below is what anything should actually use.
    birthdate: str = ""
    explicit: bool = False
    remote_pin: str = ""
    timezone: str = "UTC"
    profile: str = ""
    hermes_root: pathlib.Path = dataclasses.field(default_factory=default_home)
    vault: pathlib.Path = pathlib.Path.home() / "vault"
    context_tokens: int = DEFAULT_CONTEXT_TOKENS
    context_mode: str = (
        "auto"  # auto follows Hermes on each load; fixed is an intentional kit override
    )
    # The vault map sent at the start of each session, in tokens: -1 sizes it
    # from the window, 0 switches it off. Folders listed in vault_index_exclude
    # (paths relative to the vault) are left off the map entirely.
    vault_index_tokens: int = -1
    vault_index_exclude: list = dataclasses.field(default_factory=list)
    image_interval_minutes: int = 15
    # Seconds one photo may take before the image bridge gives up. 0 is automatic
    # (companion_media.image_timeout): 10 minutes for a hosted service, 30 for an
    # endpoint on this machine or the owner's network, where a GPU may need waking.
    image_timeout_seconds: int = 0
    schedule_offset_minutes: int = 0
    image_timeline: bool = False
    image_mode: str = "none"  # codex | local | none
    image_style: str = "none"
    boundary: str = "best-friend"
    soul_in_vault: bool = True
    quiet_start: str = "23:00"
    quiet_end: str = "08:00"
    outreach: str = "updates_only"
    # Hard cap on unprompted messages per day, enforced by companion_outreach
    # without consulting a model. 0 means the user chose not to limit it.
    outreach_per_day: int = 3
    # Where her own messages go when they name no channel (her outbox, the outreach command, a
    # photo kept off a watch, a "chat" alert, a watch-along reaction to the chat): a Hermes
    # delivery platform such as telegram or matrix, which reaches that platform's home channel,
    # or platform:chat_id (3.67.3).
    outreach_target: str = "telegram"
    # Where the human lives, in whatever form a weather service understands
    # ("Raleigh, NC"). Empty means the weather and daylight sensors stay silent
    # rather than guessing a location.
    location: str = ""
    # Still up if they messaged this recently, even inside the sleep window. A
    # sleep window is a description of a person's night, not a gate that should
    # ignore them being visibly awake.
    sleep_grace_minutes: int = 45
    # Her bedtime gives way to the human's company: the wind-down that puts her to bed looks again every hour until
    # the small hours while they are still talking to her, so she goes to bed after they do and sleeps in after a
    # late night. Off: she goes to bed at the start of her quiet hours, as before.
    stay_up: bool = True
    # Where the human has been (a phone or wearable writing where.json / outings.json): "gentle" notices it lightly
    # and never questions it; "eager" asks how it went, wonders, wants to see the places, and brings it up hours
    # later. Eager is for someone who wants the asking: it helps them remember to share their day.
    follow_ups: str = "gentle"
    # Per-content-type permission for unprompted sends: yes | ask | no.
    # "ask" means the companion may offer, never attach unasked.
    content_permissions: dict = dataclasses.field(default_factory=dict)
    # Let the sleep window drift toward the hours actually kept, from evidence,
    # by at most half an hour at a time, never below six hours. Opt-in.
    adaptive_quiet: bool = False
    # Whether what this agent learns about the human is shared with the other
    # agents on this machine, or kept to itself.
    #
    # Defaults to False so that adding this field cannot silently relocate an
    # existing companion's ledger. Setup asks, and the question defaults to
    # sharing: if one agent learns you are allergic to shellfish, the one
    # ordering dinner should know. Some people want the opposite — a new
    # companion who discovers them from nothing — and that is the setting.
    share_people: bool = False
    # When the companion gets an hour to herself: either to work on something
    # the human asked for, or to go and find something out because she wanted
    # to. Two a day by default. An empty list switches the windows off.
    autonomy_windows: list = dataclasses.field(
        default_factory=lambda: ["10:20", "20:20"]
    )
    agent_type: str = "companion"
    # How much disk the rolling image timeline may use, in gigabytes. When it is
    # over, the oldest captures go — never anything copied into an album, which
    # is the whole point of albums. 0 means keep everything and let the disk
    # decide, which the doctor will warn about rather than enforce.
    timeline_budget_gb: float = 2.0
    # Computed relationship indicators, enabled by default and user-switchable.
    bars: bool = True
    # The grain under her days (companion_grain): a mood with a reason or none, and
    # how a session of something went. Rare and seeded; off turns it all off.
    grain: bool = True
    # A low two or three days about every 28 (lower energy, a little short-tempered,
    # wanting comfort), seeded from this config. Off unless switched on.
    mood_cycle: bool = False
    relationship_progression: str = "subtle"
    relationship_pace: str = "natural"
    # Whether adult imagery is permitted, which is a separate question from whether
    # the relationship is romantic at all. Someone can want a romance and no nudity;
    # folding the two together left no way to say so. Romance is required but never
    # sufficient: this must be switched on deliberately, on its own.
    adult_images: bool = False
    # The day this relationship began, as YYYY-MM-DD. Closeness is earned over days
    # spent together, and without an anchor that count reaches back through every
    # conversation the underlying assistant ever had -- so a companion installed onto
    # a year-old Hermes would start out already close to someone it had just met.
    # Empty means "no anchor recorded", which reads the whole history as before.
    relationship_started: str = ""
    peer_interaction: bool = True
    # Quote the last messages from the human's other conversations into each turn:
    # another channel, or this one before the morning's fresh start. Starting fresh
    # keeps replies quick; this keeps the thread.
    conversation_handoff: bool = True
    # Conversations through Hermes's API server that are the human talking -- a game
    # add-on, a voice front end -- by the name the client gives `conversation` on
    # /v1/responses (or declares with X-Hermes-Session-Key), mapped to what to call
    # the place: {"game-chat": "the game"}. An API caller is not the human by
    # default (a script, a shared front end); named here, the conversation is read
    # like Telegram and the app: quoted into the others and kept as the human's words.
    owner_api_conversations: dict = dataclasses.field(default_factory=dict)
    # Read web pages on this machine instead of through a reading service. The kit
    # sets this up wherever no other reader was chosen in Hermes.
    local_web_reader: bool = True
    # Where "something has stopped working" goes. The app always shows it. "chat"
    # also sends it through her own channel, which puts a status report in her
    # voice into her conversation, so it is off unless chosen. A webhook (a phone
    # push service, an ntfy topic) gets it as well when set; a bearer token for it
    # is read from alerts_webhook_token_file so no secret sits in this file.
    alerts: str = "app"
    alerts_webhook: str = ""
    alerts_webhook_token_file: str = ""
    alerts_webhook_format: str = "json"  # json | text (ntfy)
    # The human's own Plex or Jellyfin server, read by the "viewing" sensor: what is
    # on, what was finished, what the two of them watch together. media_user names
    # the human's account on it (empty: the server's owner). The token is read from
    # media_token_file so no secret sits in this file.
    media_server: str = ""
    media_kind: str = "plex"  # plex | jellyfin
    media_user: str = ""
    media_token_file: str = ""
    # More servers followed the same way (a Plex and a Jellyfin, say): each
    # {"server": address, "kind": plex|jellyfin, "user": account or "", "token_file": path}.
    media_also: list = dataclasses.field(default_factory=list)
    # Watching together, live (companion_watchalong): while the human plays something on
    # that server, she follows its dialogue and knows the scene whenever they talk.
    # watchalong is how often she speaks up on her own: off | quiet (only when spoken to)
    # | moments (a few big ones) | occasional (now and then) | commentary (often) | auto
    # (occasional on a hosted chat model, commentary on a local one). watchalong_reach is
    # where it reaches the human, in order: last (where the two of them last talked),
    # watch, wearable (both through the device bridge), telegram, screen (Jellyfin shows it
    # on the TV). watchalong_scope: anything the human plays, or only titles the two of
    # them agreed to watch together.
    watchalong: str = "quiet"
    watchalong_reach: list = dataclasses.field(
        default_factory=lambda: ["last", "watch"]
    )
    # Ambient sense files (their names without .md, e.g. a wearable's state with the human's
    # heart rate) that get a short slot of their own in every turn's context instead of a share
    # of the ambient section, which is the first thing dropped when the context is full.
    ambient_pinned: list = dataclasses.field(default_factory=list)
    # Session ids (from Hermes's state.db) the owner has looked at and names as their own conversations with the
    # companion, from before Hermes recorded a chat's type or the sender's id (or from a channel no longer used): the
    # archive, recall and chapters accept them, and `companion_archive.py backfill` copies them in (3.53.0).
    owner_legacy_sessions: list = dataclasses.field(default_factory=list)
    watchalong_scope: str = "anything"
    # While she follows along she keeps the story, a short note every two minutes on her
    # background model. watchalong_sight adds a few frames of each stretch to its note (keyframes
    # behind the playhead, read from the server, sent to that model, deleted once the note is
    # written), so a fight or a kiss with no words in it is something she saw too.
    watchalong_sight: bool = False
    # A bridge to the human's own devices for her short messages (a buzz on the watch, a
    # line on something they wear): POST {text, kind: tap|message|nudge, surface: auto |
    # watch | wearable | both, id} with a bearer
    # token read from device_bridge_token_file, so no secret sits in this file.
    device_bridge_url: str = ""
    device_bridge_token_file: str = ""
    # Her photos to what they wear, while they wear it (the bridge says whether it took one: surface
    # "wearable-worn"), and then never to the chat: shown once there and gone. Not worn, not online, or no
    # bridge: the chat, as always.
    wearable_photos: bool = False
    # Which sensors this profile has switched on, by name.
    sensors: list = dataclasses.field(default_factory=list)
    # Per-job model choices, written by `tamanitomo models`. Empty means "whatever
    # the profile is configured with"; the kit never picks a model for anyone.
    #   {"loops":{"model":..,"provider":..,"reasoning_effort":".."}, "reflection":{...},
    #    "fallbacks":[{"provider":..,"model":..}, ...]}
    models: dict = dataclasses.field(default_factory=dict)

    def __post_init__(self):
        target = str(self.outreach_target or "").strip()
        if target:
            platform = target.split(":", 1)[0]
            try:
                from companion_outbox import PLATFORMS
            except (
                ImportError
            ):  # the kit's scripts are not importable here: the shape alone
                PLATFORMS = (platform,)
            if (
                len(target) > 80
                or not re.fullmatch(r"[a-z][a-z0-9_]{1,19}(:\S{1,60})?", target)
                or platform not in PLATFORMS
            ):
                raise ValueError(
                    'outreach_target must be a chat platform such as "telegram" or "matrix",'
                    " or platform:chat_id"
                )
        if self.relationship_progression not in ("off", "subtle", "milestones"):
            raise ValueError(
                "relationship_progression must be off, subtle, or milestones"
            )
        if self.relationship_pace not in ("slow", "natural", "quick"):
            raise ValueError("relationship_pace must be slow, natural, or quick")
        if self.relationship_started:
            import datetime as _dt

            try:
                _dt.date.fromisoformat(self.relationship_started)
            except (TypeError, ValueError):
                raise ValueError(
                    "relationship_started must be a date as YYYY-MM-DD, or empty"
                )
        if not isinstance(self.peer_interaction, bool):
            raise ValueError("peer_interaction must be true or false")
        if not isinstance(self.conversation_handoff, bool):
            raise ValueError("conversation_handoff must be true or false")
        if isinstance(self.owner_api_conversations, list):
            # A bare list of names: each place is called by its name.
            self.owner_api_conversations = {
                name: name for name in self.owner_api_conversations
            }
        if not isinstance(self.owner_api_conversations, dict) or any(
            not isinstance(name, str)
            or not name.strip()
            or len(name) > 256
            or not isinstance(label, str)
            or len(label) > 60
            or any(ch in name + label for ch in "\r\n\t")
            for name, label in self.owner_api_conversations.items()
        ):
            raise ValueError(
                "owner_api_conversations must map API conversation names (up to 256 "
                "characters) to what to call each place (up to 60 characters)"
            )
        if not isinstance(self.wearable_photos, bool):
            raise ValueError("wearable_photos must be true or false")
        if not isinstance(self.watchalong_sight, bool):
            raise ValueError("watchalong_sight must be true or false")
        if not isinstance(self.local_web_reader, bool):
            raise ValueError("local_web_reader must be true or false")
        if self.alerts not in ("app", "chat"):
            raise ValueError('alerts must be "app" or "chat"')
        if not isinstance(self.alerts_webhook, str) or (
            self.alerts_webhook
            and not self.alerts_webhook.startswith(("https://", "http://"))
        ):
            raise ValueError("alerts_webhook must be an http(s) address, or empty")
        if not isinstance(self.alerts_webhook_token_file, str):
            raise ValueError("alerts_webhook_token_file must be a path, or empty")
        if self.alerts_webhook_format not in ("json", "text"):
            raise ValueError('alerts_webhook_format must be "json" or "text"')
        if not isinstance(self.media_server, str) or (
            self.media_server
            and not self.media_server.startswith(("https://", "http://"))
        ):
            raise ValueError("media_server must be an http(s) address, or empty")
        if any(mark in self.media_server for mark in ("?", "#", "@")):
            # A pasted address can carry the token; it belongs in its own file.
            raise ValueError(
                "media_server must be the server's address alone, like "
                "http://192.168.1.10:32400 (the token goes in its own field)"
            )
        if self.media_kind not in ("plex", "jellyfin"):
            raise ValueError('media_kind must be "plex" or "jellyfin"')
        if not isinstance(self.media_user, str) or len(self.media_user) > 100:
            raise ValueError("media_user must be an account name, or empty")
        if not isinstance(self.media_token_file, str):
            raise ValueError("media_token_file must be a path, or empty")
        if not isinstance(self.media_also, list) or len(self.media_also) > 3:
            raise ValueError("media_also must be a list of up to three more servers")
        for extra in self.media_also:
            if not isinstance(extra, dict):
                raise ValueError(
                    "each of media_also is {server, kind, user, token_file}"
                )
            address = extra.get("server")
            if not isinstance(address, str) or not address.startswith(
                ("https://", "http://")
            ):
                raise ValueError("each of media_also needs an http(s) server address")
            if any(mark in address for mark in ("?", "#", "@")):
                raise ValueError(
                    "a media_also server is its address alone; the token goes in its own file"
                )
            if extra.get("kind", "jellyfin") not in ("plex", "jellyfin"):
                raise ValueError('a media_also kind must be "plex" or "jellyfin"')
            if (
                not isinstance(extra.get("user", ""), str)
                or len(extra.get("user", "")) > 100
            ):
                raise ValueError("a media_also user must be an account name, or empty")
            if not isinstance(extra.get("token_file", ""), str):
                raise ValueError("a media_also token_file must be a path, or empty")
        if self.watchalong not in (
            "off",
            "quiet",
            "moments",
            "occasional",
            "commentary",
            "auto",
        ):
            raise ValueError(
                "watchalong must be off, quiet, moments, occasional, commentary or auto"
            )
        reach = self.watchalong_reach
        if (
            not isinstance(reach, list)
            or len(reach) > 5
            or any(
                r not in ("last", "watch", "wearable", "telegram", "matrix", "screen")
                for r in reach
            )
            or len(set(reach)) != len(reach)
        ):
            raise ValueError(
                "watchalong_reach must list last, watch, wearable, telegram or screen, each once"
            )
        legacy = self.owner_legacy_sessions
        if (
            not isinstance(legacy, list)
            or len(legacy) > 500
            or any(
                not isinstance(n, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", n)
                for n in legacy
            )
        ):
            raise ValueError(
                "owner_legacy_sessions must list session ids (letters, digits, _ . : -)"
            )
        pinned = self.ambient_pinned
        if (
            not isinstance(pinned, list)
            or len(pinned) > 4
            or any(
                not isinstance(n, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", n)
                for n in pinned
            )
        ):
            raise ValueError(
                "ambient_pinned must list up to 4 ambient file names (letters, digits, - or _)"
            )
        if self.watchalong_scope not in ("anything", "together"):
            raise ValueError('watchalong_scope must be "anything" or "together"')
        if not isinstance(self.device_bridge_url, str) or (
            self.device_bridge_url
            and not self.device_bridge_url.startswith(("https://", "http://"))
        ):
            raise ValueError("device_bridge_url must be an http(s) address, or empty")
        if any(mark in self.device_bridge_url for mark in ("#", "@")):
            raise ValueError(
                "device_bridge_url must be the address alone (the token goes in its own file)"
            )
        if not isinstance(self.device_bridge_token_file, str):
            raise ValueError("device_bridge_token_file must be a path, or empty")
        if not isinstance(self.adult_images, bool):
            raise ValueError("adult_images must be true or false")
        if self.adult_images and not self.explicit:
            raise ValueError(
                "Adult images require a romantic relationship; enable romance first"
            )
        if not isinstance(self.explicit, bool):
            raise ValueError("explicit must be true or false")
        if self.explicit:
            from companion_render import NON_ROMANTIC

            if self.current_age() < 18 or self.boundary in NON_ROMANTIC:
                raise ValueError(
                    "Adult themes require an adult companion and an eligible relationship frame"
                )
        if not isinstance(self.location, str) or len(self.location) > 120:
            raise ValueError("location must be a short piece of text, or empty")
        if not isinstance(self.remote_pin, str) or (
            self.remote_pin
            and (not self.remote_pin.isdigit() or len(self.remote_pin) != 4)
        ):
            raise ValueError("remote_pin must be a 4-digit numeric PIN, or empty")
        if (
            not isinstance(self.sleep_grace_minutes, int)
            or not 0 <= self.sleep_grace_minutes <= 240
        ):
            raise ValueError("sleep_grace_minutes must be between 0 and 240")
        if not isinstance(self.stay_up, bool):
            raise ValueError("stay_up must be true or false")
        if self.follow_ups not in ("gentle", "eager"):
            raise ValueError("follow_ups must be gentle or eager")
        if not isinstance(self.adaptive_quiet, bool):
            raise ValueError("adaptive_quiet must be true or false")
        if not isinstance(self.content_permissions, dict):
            raise ValueError("content_permissions must be an object")
        for key, value in self.content_permissions.items():
            if key not in CONTENT_KINDS:
                raise ValueError(
                    f"unknown content kind {key!r}; expected {sorted(CONTENT_KINDS)}"
                )
            if value not in PERMISSIONS:
                raise ValueError(f"{key} permission must be one of {PERMISSIONS}")
        if self.birthdate:
            import datetime as _dt

            try:
                born = _dt.date.fromisoformat(self.birthdate)
            except (ValueError, TypeError):
                raise ValueError("birthdate must be YYYY-MM-DD")
            years = _dt.date.today().year - born.year
            if not 18 <= years <= 120:
                raise ValueError("birthdate must make the companion an adult under 120")
        if type(
            self.image_interval_minutes
        ) is not int or self.image_interval_minutes not in (
            5,
            10,
            15,
            20,
            30,
            60,
            120,
            240,
            360,
            720,
            1440,
        ):
            raise ValueError(
                "Choose a supported image interval between 5 minutes and 24 hours"
            )
        if type(self.image_timeout_seconds) is not int or not (
            self.image_timeout_seconds == 0 or 60 <= self.image_timeout_seconds <= 7200
        ):
            raise ValueError(
                "Photo timeout must be automatic (0) or between 60 seconds and 2 hours"
            )
        if (
            type(self.schedule_offset_minutes) is not int
            or not 0 <= self.schedule_offset_minutes < 15
        ):
            raise ValueError("Schedule offset must be between 0 and 14 minutes")
        if not isinstance(self.bars, bool):
            raise ValueError("bars must be true or false")
        for name in ("grain", "mood_cycle"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be true or false")
        if (
            isinstance(self.timeline_budget_gb, bool)
            or not isinstance(self.timeline_budget_gb, (int, float))
            or not 0 <= self.timeline_budget_gb <= 1000
        ):
            raise ValueError(
                "timeline_budget_gb must be a number of gigabytes between 0 and 1000"
            )
        if self.agent_type not in AGENT_TYPES:
            raise ValueError(f"agent_type must be one of {sorted(AGENT_TYPES)}")
        if (
            not isinstance(self.autonomy_windows, list)
            or len(self.autonomy_windows) > 6
        ):
            raise ValueError(
                "autonomy_windows must be a list of at most six HH:MM times"
            )
        for value in self.autonomy_windows:
            try:
                import datetime as _dt

                _dt.time.fromisoformat(
                    str(value) if len(str(value)) == 5 else str(value) + ":00"
                )
            except (ValueError, TypeError):
                raise ValueError(f"{value!r} is not an HH:MM time")
        if not isinstance(self.share_people, bool):
            raise ValueError("share_people must be true or false")
        if not isinstance(self.sensors, list) or any(
            not isinstance(s, str) for s in self.sensors
        ):
            raise ValueError("sensors must be a list of sensor names")
        if not isinstance(self.models, dict):
            raise ValueError("models must be an object")

        def validate_model(value, fallback=False):
            if not isinstance(value, dict):
                raise ValueError("Model entries must be objects")
            if set(value) - {
                "model",
                "provider",
                "reasoning_effort",
                "base_url",
                "api_key_env",
                "key_env",
            }:
                raise ValueError("Unknown model tier field")
            if any(
                not isinstance(v, str) or len(v) > 500 or any(ord(ch) < 32 for ch in v)
                for v in value.values()
            ):
                raise ValueError("Model tier values must be plain text")
            if fallback and not value.get("model", "").strip():
                raise ValueError("Every fallback needs a model")
            if value.get("base_url"):
                from urllib.parse import urlsplit

                endpoint = urlsplit(value["base_url"])
                if (
                    endpoint.scheme not in ("http", "https")
                    or not endpoint.hostname
                    or endpoint.username
                    or endpoint.password
                ):
                    raise ValueError(
                        "Use an HTTP(S) model tier URL without credentials"
                    )
            for field in ("api_key_env", "key_env"):
                if value.get(field) and not re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_]*", value[field]
                ):
                    raise ValueError(
                        "Model credentials must name an environment variable"
                    )
            effort = value.get("reasoning_effort")
            if effort not in (None, "") and effort not in REASONING_EFFORTS:
                raise ValueError(f"reasoning_effort must be one of {REASONING_EFFORTS}")

        for key, value in self.models.items():
            if key == "fallbacks":
                if not isinstance(value, list) or len(value) > 8:
                    raise ValueError(
                        "models.fallbacks must be a list of at most eight providers"
                    )
                for fallback in value:
                    validate_model(fallback, fallback=True)
                continue
            if key not in JOB_TIERS:
                raise ValueError(
                    f"unknown model tier {key!r}; expected {sorted(JOB_TIERS)}"
                )
            validate_model(value)
        self.hermes_root = pathlib.Path(self.hermes_root).expanduser().absolute()
        self.vault = pathlib.Path(self.vault).expanduser().absolute()
        if self.profile:
            from companion_platform import profile_name

            self.profile = profile_name(self.profile)
        if self.pronoun_set not in PRONOUNS or self.human_pronoun_set not in PRONOUNS:
            raise ValueError("Invalid pronouns")
        if not isinstance(self.image_timeline, bool):
            raise ValueError("image_timeline must be true or false")
        if self.context_mode not in ("auto", "fixed"):
            raise ValueError("Invalid context mode")
        if (
            not isinstance(self.context_tokens, int)
            or not 2048 <= self.context_tokens <= 10_000_000
        ):
            raise ValueError("Invalid context window")
        if not isinstance(self.cron_active, bool):
            raise ValueError("cron_active must be true or false")
        if (
            not isinstance(self.outreach_per_day, int)
            or not 0 <= self.outreach_per_day <= 100
        ):
            raise ValueError(
                "outreach_per_day must be a whole number of messages, 0 for no limit"
            )
        if not isinstance(self.soul_in_vault, bool):
            raise ValueError("soul_in_vault must be true or false")
        if (
            isinstance(self.vault_index_tokens, bool)
            or not isinstance(self.vault_index_tokens, int)
            or self.vault_index_tokens < -1
        ):
            raise ValueError(
                "vault_index_tokens must be -1 (automatic), 0 (off) or a number of tokens"
            )
        if not isinstance(self.vault_index_exclude, list) or not all(
            isinstance(x, str) for x in self.vault_index_exclude
        ):
            raise ValueError("vault_index_exclude must be a list of folder paths")

    # ---- per-job model choices -------------------------------------------
    def tier_model(self, tier: str) -> dict:
        """What this tier of job should run on, or {} for the profile default."""
        value = self.models.get(tier) or {}
        return value if isinstance(value, dict) else {}

    # ---- age, computed rather than stored --------------------------------
    def born_on(self):
        try:
            import datetime as _dt

            return _dt.date.fromisoformat(self.birthdate) if self.birthdate else None
        except (ValueError, TypeError):
            return None

    def current_age(self, today=None) -> int:
        """Age at `today`, from the birthdate. Falls back to the recorded number.

        Nothing stores an age. A companion created at 25 who is still 25 three
        years later is a companion who is not really there with you, and a
        number written down once is a number that quietly becomes wrong.
        """
        import datetime as _dt

        born = self.born_on()
        if not born:
            return int(self.age)
        today = today or _dt.date.today()
        return (
            today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        )

    def birthday_in(self, today=None):
        """Days until the next birthday, or None when no birthdate is set."""
        import datetime as _dt

        born = self.born_on()
        if not born:
            return None
        today = today or _dt.date.today()
        for year in (today.year, today.year + 1):
            try:
                when = _dt.date(year, born.month, born.day)
            except ValueError:
                when = _dt.date(year, 3, 1) if born.month == 2 else None
            if when and when >= today:
                return (when - today).days
        return None

    @property
    def has_inner_life(self) -> bool:
        """Whether this agent has a present, moods and a relationship at all."""
        return self.agent_type in ("companion", "colleague")

    def may_send(self, kind: str) -> str:
        """Whether an unprompted message of this kind is allowed: yes, ask or no.

        Text defaults to yes because that is what outreach means; anything that
        arrives as a file defaults to ask, because a photo you did not request
        is a different kind of surprise from a sentence."""
        default = {"text": "yes", "image": "ask", "voice": "ask"}.get(kind, "no")
        value = self.content_permissions.get(kind, default)
        return value if value in PERMISSIONS else default

    def fallbacks(self) -> list:
        rows = self.models.get("fallbacks") or []
        return [dict(r) for r in rows if isinstance(r, dict) and r.get("model")][:8]

    # ---- locations -------------------------------------------------------
    @property
    def home(self) -> pathlib.Path:
        """The agent's own Hermes home: root, or profiles/<name>/."""
        return (
            self.hermes_root
            if not self.profile
            else self.hermes_root / "profiles" / self.profile
        )

    @property
    def is_root(self) -> bool:
        return not self.profile

    @property
    def adult_images_allowed(self) -> bool:
        """Whether adult imagery may be produced or delivered for this companion.

        One place answers this, because the question used to be answered by reading
        `explicit` at four separate call sites -- which meant every romantic
        companion was also an adult-image companion, with nothing to say otherwise.
        """
        return bool(self.explicit and self.adult_images)

    @property
    def soul(self) -> pathlib.Path:
        """Where Hermes looks. This path is not configurable in Hermes (it is
        hardcoded as <hermes_home>/SOUL.md), so it stays put even when the real
        file lives in the vault behind a symlink."""
        return self.home / "SOUL.md"

    @property
    def canonical_soul(self) -> pathlib.Path:
        """Where the file actually lives. In the vault by default, so the agent's
        identity is covered by the same backups and history as the rest of its
        life; ~/.hermes/SOUL.md then symlinks to it."""
        return (self.data / "soul" / "SOUL.md") if self.soul_in_vault else self.soul

    @property
    def soul_backups(self) -> pathlib.Path:
        """Backups follow the canonical file so a vault restore brings them too."""
        return self.canonical_soul.parent / "soul-backups"

    @property
    def soul_linked(self) -> bool:
        return (
            self.soul.is_symlink()
            and self.soul.resolve() == self.canonical_soul.resolve()
        )

    @property
    def data(self) -> pathlib.Path:
        """Where this agent's life is stored. Profiles get their own subtree so two
        agents on one machine can never read or overwrite each other's history."""
        return self.vault if self.is_root else self.vault / "agents" / self.profile

    @property
    def life(self) -> pathlib.Path:
        return self.data / "companion-life"

    @property
    def people(self) -> pathlib.Path:
        """Where facts about the humans live: shared across agents, or this one's own."""
        return (self.vault / "people") if self.share_people else (self.data / "people")

    @property
    def human_dir(self) -> pathlib.Path:
        return self.people / _slug(self.human)

    @property
    def all_names(self) -> list:
        """Every name the agent may use for the human; the first is the real one."""
        return [n for n in (self.names or []) if n] or [self.human]

    @property
    def soul_dir(self) -> pathlib.Path:
        return self.data / "soul"

    # ---- language --------------------------------------------------------
    @property
    def pronouns(self):
        return PRONOUNS.get(self.pronoun_set, PRONOUNS["she"])

    def subj(self):
        return self.pronouns[0]

    def obj(self):
        return self.pronouns[1]

    def poss(self):
        return self.pronouns[2]

    def refl(self):
        return self.pronouns[4]

    @property
    def human_pronouns(self):
        return PRONOUNS.get(self.human_pronoun_set, PRONOUNS["he"])

    def h_subj(self):
        return self.human_pronouns[0]

    def h_obj(self):
        return self.human_pronouns[1]

    def h_poss(self):
        return self.human_pronouns[2]

    # ---- budgets ---------------------------------------------------------
    @property
    def tier(self) -> str:
        return tier(self.context_tokens)

    @property
    def soul_cap(self) -> int:
        return soul_cap(self.context_tokens)

    @property
    def soul_warn(self) -> int:
        return int(self.soul_cap * 0.9)

    @property
    def injection_cap(self) -> int:
        return (
            injection_cap(self.context_tokens)
            + facts_reserve(self.context_tokens)
            + self.conversation_cap
        )

    @property
    def conversation_injection_cap(self) -> int:
        """injection_cap for a conversation turn (the largest the hook ever writes)."""
        return (
            injection_cap(self.context_tokens, conversation=True)
            + facts_reserve(self.context_tokens)
            + self.conversation_cap
        )

    @property
    def conversation_cap(self) -> int:
        """Chars for recent messages from the human's other conversations."""
        if not self.conversation_handoff:
            return 0
        return conversation_reserve(self.context_tokens)

    @property
    def compact(self) -> bool:
        """Small windows get a condensed rules block instead of losing sections."""
        return self.tier in ("tiny", "small")

    def budgets(self, scale: float = 1.0, in_conversation: bool = False) -> dict:
        """Chars per injected section, scaled to the window. Rules and the lookup
        tail are reserved first and never sacrificed. On a small window whole
        sections are dropped (set to 0) in reverse priority order, because a
        90-character fragment of open loops helps nobody.

        `scale` fits the character budgets to the reading model's tokenizer
        (budget_scale(model)): the same tokens hold fewer characters on Claude."""
        rules = 380 if self.compact else 1450
        tail = 260 if self.compact else 620
        reserve = int(facts_reserve(self.context_tokens) * scale)
        conversation = int(self.conversation_cap * scale)
        total = int(
            (self.conversation_injection_cap if in_conversation else self.injection_cap)
            * scale
        )
        free = max(0, total - reserve - conversation - rules - tail)
        keep = [
            k for i, k in enumerate(_PRIORITY) if (i + 1) * _MIN_USEFUL <= free
        ] or _PRIORITY[:1]
        wsum = sum(_WEIGHTS[k] for k in keep)
        out = {k: 0 for k in _WEIGHTS}
        for k in keep:
            out[k] = max(_MIN_USEFUL, int(free * _WEIGHTS[k] / wsum))
        # Rounding overshoot comes off the least important sections first, so the
        # highest-priority one is never the one that shrinks.
        over = sum(out.values()) - free
        while over > 0 and keep:
            # Shave the least important section that still has slack. Dropping a
            # whole section to absorb a few characters of rounding would be a poor
            # trade, so that is the last resort rather than the first move.
            slack = [k for k in reversed(keep) if out[k] > _MIN_USEFUL]
            if slack:
                k = slack[0]
                take = min(over, out[k] - _MIN_USEFUL)
                out[k] -= take
                over -= take
            else:
                dropped = keep.pop()
                over -= out[dropped]
                out[dropped] = 0
        out["facts"] += reserve
        out["conversation"] = conversation
        out["rules"], out["tail"], out["total"] = rules, tail, total
        return out

    # ---- io --------------------------------------------------------------
    def to_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d["hermes_root"] = str(self.hermes_root)
        d["vault"] = str(self.vault)
        return d

    def save(self, path: Optional[pathlib.Path] = None) -> pathlib.Path:
        path = path or self.home / CONFIG_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(
            path, json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"
        )
        try:
            import companion_integrity

            if not companion_integrity.integrity_file_path(self).exists():
                companion_integrity.sign_creation(self)
        except Exception:
            pass
        return path


# A provider name alone does not identify a model's context window.


def detect_context_tokens(
    home: pathlib.Path,
    hermes_root: Optional[pathlib.Path] = None,
    model_name: Optional[str] = None,
) -> tuple:
    """Work out the model's context window from Hermes itself.

    Returns (tokens, how). Nobody should have to know this number by hand, and a
    wrong answer silently changes how much the agent can carry, so we read it from
    the same places Hermes does rather than asking.
    """
    home = pathlib.Path(home)
    hermes_root = pathlib.Path(hermes_root or home)
    try:
        import yaml
    except ImportError:
        return DEFAULT_CONTEXT_TOKENS, FALLBACK_SOURCE + " (PyYAML unavailable)"
    cfg = {}
    try:
        cfg = hermes_config(home)
    except (OSError, Exception):
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    model = cfg.get("model") if isinstance(cfg.get("model"), dict) else {}
    # 1. An explicit context_length in the agent's own config always wins.
    explicit = model.get("context_length")
    if (
        isinstance(explicit, int)
        and not isinstance(explicit, bool)
        and 2048 <= explicit <= 10_000_000
    ):
        return int(explicit), "config.yaml model.context_length"
    name = str(model_name or model.get("default") or model.get("model") or "").strip()
    base = str(model.get("base_url") or "").strip()
    provider = str(model.get("provider") or "").strip()
    # 2. Hermes' own measured cache, keyed model@base_url.
    cache = {}
    for root in (hermes_root, home):
        try:
            data = _read_parsed(root / "context_length_cache.yaml", yaml_load) or {}
            cache.update(data.get("context_lengths") or {})
        except (OSError, Exception):
            continue

    def sane(value):
        return (
            isinstance(value, int)
            and not isinstance(value, bool)
            and 2048 <= value <= 10_000_000
        )

    if name:
        for key in (f"{name}@{base}", f"{name}@{base}/", f'{name}@{base.rstrip("/")}'):
            value = cache.get(key)
            if sane(value):
                return value, "Hermes context_length_cache"
        # A provider Hermes holds the session for has no base_url to key on, so
        # every lookup missed and the window fell back to the conservative
        # default -- which sized a 272k model as though it were 32k, and with it
        # the memory tier that is chosen from the window.
        #
        # The window should be whatever the model actually allows; only the
        # person running it should cap that, and `model.context_length` above is
        # where they do. So take the largest measured window for this model --
        # but only from endpoints that are not on this network, because a local
        # server is always configured with an address and a same-named model
        # behind a hosted one may be an entirely different size.
        if not base:
            from urllib.parse import urlsplit as _split

            hosted = []
            for key, value in cache.items():
                model_part, _, endpoint = key.partition("@")
                if model_part != name or not sane(value):
                    continue
                host = (_split(endpoint).hostname or "").lower()
                if (
                    not host
                    or host in ("localhost", "::1")
                    or host.startswith(("127.", "10.", "192.168."))
                    or re.match(r"172\.(1[6-9]|2\d|3[01])\.", host)
                ):
                    continue
                hosted.append(value)
            if hosted:
                return max(hosted), "Hermes context_length_cache (model name)"
    # Read Hermes's local provider catalog without a network call on every turn.
    # Only use it for the provider's own endpoint: hosted variants may have smaller caps.
    from urllib.parse import urlparse

    for root in dict.fromkeys((home, hermes_root)):
        try:
            catalog = _read_parsed(root / "models_dev_cache.json", json.loads)
            entry = catalog.get(provider, {})
            native = urlparse(entry.get("api", "")).hostname
            if base and (not native or urlparse(base).hostname != native):
                continue
            value = (
                entry.get("models", {}).get(name, {}).get("limit", {}).get("context")
            )
            if (
                isinstance(value, int)
                and not isinstance(value, bool)
                and 2048 <= value <= 10_000_000
            ):
                return value, "Hermes provider model catalog"
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return DEFAULT_CONTEXT_TOKENS, FALLBACK_SOURCE


def _slug(name: str) -> str:
    keep = [c.lower() if c.isalnum() else "-" for c in (name or "human").strip()]
    slug = "".join(keep).strip("-") or "human"
    from companion_platform import WINDOWS_RESERVED

    return "person-" + slug if slug in WINDOWS_RESERVED else slug


# Values written by an older version of this kit that the current one no longer
# accepts. The constructor stays strict — someone passing nonsense should hear
# about it — but a stored config is our own past output, and refusing to read it
# would take the agent's identity, hook and jobs down with it.
def migrate(kwargs: dict) -> dict:
    """Corrections applied when reading a config an older kit wrote. An
    unsupported pronoun set falls back to that field's current default rather
    than to a fixed one, so the companion and the human do not both become 'she'."""
    out = {}
    for key, fallback in (("pronoun_set", "she"), ("human_pronoun_set", "he")):
        value = kwargs.get(key)
        if isinstance(value, str) and value not in PRONOUNS:
            out[key] = fallback
    return out


def load(home: Optional[pathlib.Path] = None) -> Companion:
    """Resolve the active companion: explicit home, else $TAMANITOMO_HOME, else
    $COMPANION_HOME, else $HERMES_HOME, else ~/.hermes. Missing config yields safe defaults.
    """
    home = (
        pathlib.Path(
            home
            or os.environ.get("TAMANITOMO_HOME")
            or os.environ.get("COMPANION_HOME")
            or os.environ.get("HERMES_HOME")
            or default_home()
        )
        .expanduser()
        .absolute()
    )
    path = home / CONFIG_NAME
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(f"Invalid companion configuration: {path}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"Configuration must be an object: {path}")
    fields = {f.name for f in dataclasses.fields(Companion)}
    kwargs = {k: v for k, v in data.items() if k in fields}
    for k in ("hermes_root", "vault"):
        if k in kwargs:
            kwargs[k] = pathlib.Path(kwargs[k])
    kwargs.update(migrate(kwargs))
    c = Companion(**kwargs)
    # INVARIANT: the home we were asked for is the home we return. Deriving these
    # from the path rather than trusting stored/default values is what stops a
    # caller pointed at a sandbox from resolving to the real ~/.hermes and writing
    # there. load(X).home == X, always.
    if home.parent.name == "profiles":
        c = dataclasses.replace(c, profile=home.name, hermes_root=home.parent.parent)
    else:
        c = dataclasses.replace(c, profile="", hermes_root=home)
    if c.context_mode == "auto":
        tokens, source = detect_context_tokens(home, c.hermes_root)
        if detected_for_real(source) or (home / "config.yaml").exists():
            c = dataclasses.replace(c, context_tokens=tokens)
    assert c.home == home, f"home invariant violated: {c.home} != {home}"
    return c


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--home", type=pathlib.Path)
    a = p.parse_args()
    c = load(a.home)
    print(
        json.dumps(
            {
                "agent": c.agent,
                "profile": c.profile or "(root)",
                "home": str(c.home),
                "data": str(c.data),
                "tier": c.tier,
                "context_tokens": c.context_tokens,
                "soul_cap": c.soul_cap,
                "soul_warn": c.soul_warn,
                "budgets": c.budgets(),
            },
            indent=2,
        )
    )


def access_pin(root, fallback=""):
    """One host access policy, shared by all selectable profiles and the CLI.

    Older installs stored PINs in companion.json. Conflicting legacy PINs need
    a local reset rather than arbitrarily trusting an unprotected profile.
    """
    root = pathlib.Path(root)
    path = root / ".tamanitomo-access.json"
    if path.exists():
        value = json.loads(path.read_text(encoding="utf-8")).get("remote_pin", "")
    else:
        pins = {fallback} if fallback else set()
        for legacy in [
            root / CONFIG_NAME,
            *sorted((root / "profiles").glob("*/" + CONFIG_NAME)),
        ]:
            if legacy.exists():
                pin = json.loads(legacy.read_text(encoding="utf-8")).get(
                    "remote_pin", ""
                )
                if pin:
                    pins.add(pin)
        if len(pins) > 1:
            raise ValueError("Conflicting legacy PINs. Set one workspace PIN locally.")
        value = next(iter(pins), "")
    if not isinstance(value, str) or (
        value and (len(value) != 4 or not value.isascii() or not value.isdigit())
    ):
        raise ValueError("Invalid workspace access PIN")
    return value


def save_access_pin(root, pin):
    if not isinstance(pin, str) or (
        pin and (len(pin) != 4 or not pin.isascii() or not pin.isdigit())
    ):
        raise ValueError("PIN must contain exactly four digits, or be empty")
    path = pathlib.Path(root) / ".tamanitomo-access.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps({"remote_pin": pin}) + "\n")
    path.chmod(0o600)
