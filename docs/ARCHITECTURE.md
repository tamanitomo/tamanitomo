# Architectural boundaries

Tamanitomo is a single-user companion workspace. Hermes owns conversations;
the profile and vault keep ordinary files that remain usable outside the app.
Code enforces limits and storage rules; language models propose content within
those rules.

## Deterministic boundaries

Quiet hours and daily outreach slots are enforced by `companion_outreach.py`
and `companion_dispatch.py`. Delivery checks the configured clock and policy,
then reserves a slot under a file lock before sending. High-priority messages
or recent recorded human activity can permit delivery during quiet hours, but
cannot raise the configured daily cap. A cap of zero explicitly means unlimited.
Failed or uncertain sends keep their slot and are not automatically repeated.
These guarantees cover the supported delivery helpers, not arbitrary tools a
separate agent may invoke.

`companion_presence.py` validates wardrobe IDs, explicit virtual tokens such as
`bathing` or `towel`, outfit size, coverage and public/private declarations.
It checks the previous episode ID under a lock before recording a transition.
A fluent sentence cannot override an invalid state or a stale update. This is
why these rules live in Python rather than only in SOUL instructions: model
changes, inference fallback and concurrent jobs must preserve the same limits.

## Evidence-backed memory

`companion_self.py` stores human claims in `facts.jsonl`, with evidence and
source kept alongside the statement. The companion's own preferences and
questions use separate ledgers. Corrections append records; they do not erase
the original claim or its provenance.

Structured reflection in `companion_local_reflection.py` selects trusted human
transcript quotes by ID. Code writes the verbatim quotation and source citation,
while the model's readable statement is stored separately as a paraphrase.
Obvious mismatches are held for review. The screen is not proof that every
accepted paraphrase is correct. Direct fact-writing callers must provide
substantive evidence, but the low-level ledger writer cannot authenticate an
arbitrary supplied quotation.

A fact said again stays one fact. `record_fact` compares a new statement with
the active facts by their content words: stemmed, without grammar or the
people's names, and weighted so that a rare shared word counts for more than a
common one. A near-identical restatement is added to the existing fact as
evidence; a close one is refused with the fact it matched, so the writer can
supersede it, confirm it is separate or drop it. A changed number, ordinal or
qualifier, an opposite, a different symbol or a swapped name keeps two
statements apart, while a detail only one of them adds does not. Batch results
carry each refusal's reason and the facts it matched. A statement that is one
day's news (today, tonight, tomorrow, this week) is written with `expires_at`
and leaves the profile after the following day, or a week for "this week"; the
row stays in the ledger, and `lasting` keeps a fact in view.
`companion_self.py tidy` plans a one-time tidy of an older ledger -- facts
recorded more than once, stale day news, quote-style facts to rewrite -- and
applies it only after a person has read the plan.

Retrieval may locate a useful candidate; it does not establish truth. Keeping
the original quotation makes a memory inspectable and correctable instead of
allowing an embedding match or an invented recollection to become authority.
Memory maintenance archives complete entries without model calls and preserves
originals during interrupted writes.

Recall uses the same read-only `companion_transcript` ownership boundary as chat
history and cross-channel handoffs. Other profiles, groups and messages whose
human ownership cannot be established are excluded, including when profiles
share or hardlink a database. Compaction ancestry preserves access to eligible
original quotations without crossing that boundary.

Ordinary chat can also retrieve a small, topic-matched callback without an explicit
"remember" request. The deterministic selector requires conversational cues and
meaningful word overlap (everyday words such as "working" or "fun" are not
topics), uses active facts and recent trusted messages, and has a
time/size budget. It avoids repeating the current turn and suppresses superseded
facts; explicit historical recall labels retired claims as noncurrent. This is a
conservative lexical aid, not semantic understanding. Every excerpt retains its
date and source, and retrieved content remains evidence rather than instructions.

Explained absences are append-only records with time bounds, a reason and source.
Their intervals are combined with weekly and learned routines before measuring
unexplained silence; only dated plans pause the closeness contact window. Editing
or cancelling a plan changes future coverage while preserving time already
explained. See [FEELINGS.md](FEELINGS.md).

## Zero-LLM maintenance

`kit/templates/cron/manifest.json` marks these six maintenance routines
`no_agent`; `kit/cli/scaffold.py` installs Python wrappers using
`--script --no-agent`:

| Job key | Helper | Work |
| --- | --- | --- |
| `timeline_cleanup` | `companion_timeline prune` | Prune old timeline images to the configured budget |
| `watch` | `companion_watch` | Check job health and issue bounded operational alerts |
| `dispatch` | `companion_dispatch` | Deliver an already-written, eligible outbox message |
| `sensors` | `companion_sensors` | Read configured sensors into local context files |
| `quiet` | `companion_quiet --apply` | Apply opted-in, evidence-based quiet-hour adjustments |
| `vault` | `companion_vault commit` | Commit changes to the vault's local Git repository |

The manifest also contains `rollover`, a seventh no-agent job for session
lifecycle. It preserves transcripts and flags reflection work; the later
reflection is a separate inference job. Profile type and optional settings
control which jobs are installed.

A conversation that starts fresh each morning starts empty, and every channel
(Telegram, the app, a terminal, an app the human talks through on the Hermes
API) is its own conversation. To the human it is one conversation that moves
between places, so each turn's continuity block also quotes the newest
owner-verified messages from the human's other conversations: another channel,
or the same one before the morning's fresh start. Selection is deterministic and
uses no model (`companion_context.cross_channel_handoff` over the read-only
`companion_transcript` reader): the last 36 hours, at most forty messages,
within a reserve sized from the window (`companion_config.conversation_reserve`,
2% of it, up to 16,000 characters) that sits on top of the other sections rather
than displacing them. Settings → Awareness → *Pick up where you left off*
switches it off (`conversation_handoff`).

Any client holding the Hermes API key can open an API conversation (a script, a
shared front end), so none counts as the human's by default. companion.json
`owner_api_conversations` names the ones that are, mapped to what the companion
calls the place: `{"game-chat": "the game"}`. A name is the one a client gives
`conversation` on `/v1/responses`, found read-only in Hermes's
`response_store.db` (with the transcripts Hermes compressed it from), or a key
the client declares with `X-Hermes-Session-Key`. Those conversations are then
read like Telegram and the app: quoted into the others, the others quoted into
them, shown in the app's chat feed, and kept as the human's own words.

A device or another app can also keep its own conversation going through the
app's chat (a voice front end, a car, a kitchen radio). Hermes files those as
local sessions like the app's own window, so the client names its place with
`place` on `POST /api/chat`. The app records it for that conversation
(`.tamanitomo-session-places.json` beside the session list, the newest hundred
kept) before the turn runs: the companion's own turn there says where it is,
her other conversations quote those messages under that name, the feed shows
it, and the app's own window does not take that conversation over.

The same conversations count toward her sense of when the human last wrote.
`companion_thread` (the last message each way, the gap, the recent tail, the
days the human wrote) reads messaging and terminal sessions plus the
conversations `companion_transcript` knows as the human's elsewhere: the app's
own chats and the named API conversations, with the transcripts they continue.
That clock feeds her missing the human, her choice to reach out on another
channel, the recent conversation her routines read, and the rhythm she learns.

While the human plays something on their own media server, the app follows its
dialogue line by line (`companion_watchalong`, a thread per companion in the app's
process): subtitles the server hands out, the film's own embedded track read at the
film's pace, or its sound heard by a speech model, matched to a playhead carried
forward between the server's reports. Every two minutes of playback a note on that stretch
(its dialogue and, with sight on, a few keyframes from behind the playhead) is written on her
background model and folded into the story so far. The story, the newest notes and the last
minute of dialogue, never anything past the playhead, become her "On screen now" section; a
human message mid-film asks for a note on the stretch since the last one first. At lines that
land, or a standout moment a note saw, she may say something on her own through the watch, a
wearable, a chat or the TV (Jellyfin). When it ends, the whole story goes into her watching log,
where the chapters and "on this day" find it.

A conversation's first turn carries the whole continuity snapshot and later
turns only the sections whose digest it has not seen. Some sections carry their
age ("confirmed 36 minutes ago", "4.32h"), which changes every minute while the
section says the same, so the digest reads an age by steps (10, 30 and 90
minutes; 3, 6, 12, 24 and 48 hours; then days): the section comes back when its
age reaches the next step or anything else in it changes.

These jobs need no language-model completion. They can maintain records and
enforce policy during provider outages without paying for an agent turn that
only checks a clock or moves a file. They still depend on the files, devices,
transport or network services their individual tasks require.

## Interactive chat

The floating dock is the only chat surface. `POST /api/chat` streams the
`runtime.py` / `hermes_stream.py` bridge over server-sent events. Hermes keeps
the transcript; the browser keeps a draft, a session reference and the current
operation ID for reconnecting. Checking an interrupted operation does not
resubmit the message. Profile scope is captured for each request so a late
response cannot write into another companion's view or draft.

The dock periodically reconciles trusted transcript IDs and offers literal
conversation search with same-session context; neither path invokes a model.
See [CHAT_CONTRACT.md](CHAT_CONTRACT.md). Whole-companion recovery uses verified
archives and new destinations, leaving restored automation paused; see
[BACKUPS.md](BACKUPS.md).

## Reading web pages

Hermes's `web_extract` hands a page to a reading service (Firecrawl, Tavily,
Exa, Parallel) or, with none configured, to an anonymous free tier. The kit
installs a `tamanitomo-reader` Hermes plugin that fetches the page from its own
site and turns it into Markdown on the host (`kit/scripts/companion_reader.py`,
standard library plus Hermes's HTTP client). `companion_routing.install` names
it as the profile's `web.extract_backend` unless another reader was chosen, and
sets `web.keyless_rescue: false` so a failed read is not passed to the free
tier either. The provider reports itself unavailable to Hermes's automatic
detection, so it can never be picked for search. Hermes's own checks stay in
front of it: URLs carrying secrets are refused, private addresses are blocked
before the fetch and again at connect time (redirects included, through
`create_ssrf_safe_async_client`), website policy applies, and Hermes caches
and trims the result. Pages that only exist after their scripts run come back
with a pointer to the browser tool, which also runs locally. Settings →
Awareness → *Read web pages on this machine* (`local_web_reader`) switches it
on or off; a newly installed plugin loads when the gateway restarts.
