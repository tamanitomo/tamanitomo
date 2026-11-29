# Reference

Everything the [README](../README.md) summarizes, in detail. For *why* any of it is shaped this way,
read [CONCEPTS.md](CONCEPTS.md) instead.

- [Commands](#commands) · [Settings](#settings) · [Scripted setup](#scripted-setup)
- [The scheduled jobs](#the-scheduled-jobs) · [Senses](#senses) · [The outbox](#the-outbox)
- [Memory and retention](#memory-and-retention) · [The context window](#the-context-window)
- [What the hook carries each turn](#what-the-hook-carries-each-turn)
- [Presence and wardrobe](#presence-and-wardrobe) · [Images](#images) · [Voice](#voice)
- [Several companions at once](#several-companions-at-once) · [Terminals and Windows](#terminals-and-windows)
- [Moving to another machine](#moving-to-another-machine)

---

## Commands

`--home` comes **before** the subcommand. On Windows substitute `.\tamanitomo.cmd` (or `.\companion.cmd`).

```sh
./tamanitomo --home ~/.hermes init
./tamanitomo --home ~/.hermes/profiles/rowan doctor
./tamanitomo --home ~/.hermes remove rowan --force
```

### `init`, `add`, `upgrade`, `remove`

**`add <name>`** delegates to `hermes profile create`. If Hermes fails, setup stops rather than
building a lookalike profile by hand.

**`upgrade`** adopts an agent that already exists. `--soul keep` (recommended) leaves the existing
`SOUL.md` byte-for-byte alone and adds only the marker for the self-authored block. `--soul append`
puts the scaffold beneath your text for you to merge; `--soul replace` overwrites after a backup.
Backups are never overwritten. A second `upgrade` on an already-adopted home is a no-op, not a
second setup.

**`remove`** refuses traversal, absolute paths, reserved names and symlinked profile directories,
and never touches the root agent. It prints what goes, what stays and whether this is reversible
before acting; an interactive `--purge` additionally requires typing the profile name. It refuses
outright if the agent's vault data lives inside the profile home, because removing the profile would
take the ledgers with it. **Removal never deletes the shared vault.**

### `doctor`

Checks identity and remaining `✎ EDIT` markers, context budgets, a non-empty successful hook
response, hook registration and first-use consent, model configuration, timezone agreement, the
complete job set and its next-run timestamps, readable ledgers, and memory pressure against the
Hermes cap. It checks the hook without applying memory maintenance.

It also *reports*, without treating any of them as faults: the size of the two prunable directories,
the size of the episode ledger, and any job pinned to a model other than the profile default — a
cheap model on a frequent loop is a deliberate choice the kit does not second-guess.

A `SOUL.md` holding no rendered companion identity **is** a fault: it means setup found a file
already in place and left it alone.

It does not make a paid model call, test credentials, prove message delivery, or prove the gateway
is firing jobs. Use `hermes cron doctor` and watch a real scheduled run for that.

### `repair`

Reinstalls a missing hook, creates missing jobs, backfills the vault `.gitignore`, initializes the
vault git repo, and adopts a changed context window — resizing every budget derived from it. It
leaves identity and ledgers alone.

It also brings installed job prompts up to the kit's current templates, which is how a prompt fix
reaches a companion that already exists. The kit records a hash of every prompt it writes, so
`repair` can tell its own text from yours:

| Flag | Behaviour |
| --- | --- |
| *(default)* | Re-render prompts that still match what the kit wrote. Anything you edited in Hermes is left alone and named in the report |
| `--prompts force` | Re-render those too, saving each previous version under `cron/prompt-backups/` first |
| `--prompts skip` | Leave every prompt alone |

Profiles installed before prompt fingerprinting existed have no recorded hashes, so their prompts
are reported rather than changed until you ask for `force`.

### `status`

The companion's own state rather than the install's: where she is and how long ago that was
confirmed, whether the present is `UNCONFIRMED`, her mood and wants, open loops, the full job table
with last and next runs, and anything the health watch can see. Exits non-zero when something is
wrong. `--json` for the same thing as data.

### `models`

Two decisions live here.

**Per-job tiers.** `loops` covers the pulse and autonomy loop, which run every 15 and 30 minutes and
are therefore where a companion's running cost actually lives. `reflection` covers the daily, weekly
and monthly jobs, which run a handful of times a week and decide what the companion keeps of itself.
Each takes a model, a provider and a reasoning effort. The kit writes the pin; it never picks a
model name, because only the person paying knows what they have access to.

**A fallback chain.** Written into Hermes's own `fallback_providers` in `config.yaml`, up to eight
entries. `hermes fallback` remains the native way to edit the same key. No chain is recommended:
which one is right depends entirely on which accounts and local models you have.

Existing jobs keep their current pin — Hermes stores it on the job — so re-pinning means
`repair --prompts force`, or deleting and recreating the job.

`--show` prints the current choices as JSON.

### `identity`

```sh
./tamanitomo --home <home> identity                      # list the sections
./tamanitomo --home <home> identity appearance           # show one
./tamanitomo --home <home> identity humor --rerender     # rebuild exactly one
```

`SOUL.md` carries marker comments around each section, so one can be replaced while every other byte
of the file stays as it is — including whatever you wrote by hand months ago. That the rest is
unchanged is verified after the write, not assumed.

Two sections are marked **locked**: the physical build, and the boundaries you set. Locked means
locked against *the companion* — her self-edit helper refuses a block that restates them, because a
model that can widen its own boundary paragraph has no boundary. You can edit any of it, here or in
a text editor.

### `restore`

```sh
./tamanitomo --home <home> restore soul/SOUL.md                 # what versions exist
./tamanitomo --home <home> restore soul/SOUL.md --commit <id>   # recover one
```

The vault is a local git repo — no remote is ever configured and nothing is pushed anywhere — with a
script committing whatever changed every fifteen minutes. `restore` writes the old version *beside*
the current file rather than over it. Recovering by overwriting is how a bad recovery loses the
thing it was trying to save.

### `catalog`

```sh
./tamanitomo catalog --gender male --category style
./tamanitomo catalog --gender female            # every category, with counts
```

Read-only. Touches nothing.

---

## Settings

`settings` is **Manage an installed companion** in the main menu. It covers quiet hours, whether and
how often the companion may message first, timezone, image style, the image timeline and whether the
scheduled jobs run:

```sh
./tamanitomo --home <home> settings                       # menu, or JSON when piped
./tamanitomo --home <home> settings --set quiet_start=22:30 --set quiet_end=07:15
./tamanitomo --home <home> settings --set outreach=updates_only --set outreach_per_day=1
```

Settable keys: `quiet_start`, `quiet_end`, `outreach`, `outreach_per_day`, `timezone`, `image_style`.

Each of those lives in two places and a change has to reach both. `companion.json` is what the
outreach gate reads on every send, so a new quiet window applies from the next attempt with no
repair or restart. The same wording is also rendered into the pulse and autonomy prompts at install
time, and Hermes owns those afterwards — so `settings` replaces the exact sentence the kit wrote last
time rather than re-rendering the job. A prompt you edited by hand keeps every other change you
made; if the sentence is gone entirely, it says so rather than leaving the agent quoting hours that
are no longer in force.

A whole `--set` batch is validated before any of it is written, so a rejected value leaves the
config untouched rather than half-applied. Choosing **replies only** clears the daily allowance,
since a companion that never writes first has nothing to spend.

Where her own messages go when they name no channel is `outreach_target` in `companion.json`
(3.67.3): a Hermes delivery platform such as `"telegram"` (the default) or `"matrix"`, which
reaches that platform's home channel, or `"platform:chat_id"`. It covers her outbox, the outreach
command, a photo kept off a watch, a `"chat"` alert and a watch-along reaction sent to the chat.
An entry that names its own target keeps it, and the other platforms stay connected.

The timezone is picked from a list rather than typed: US zones first with Eastern as the default,
the currently-set zone next when it is not one of those, then **Somewhere else** drills into a
region. An IANA name typed from memory is easy to get subtly wrong, and a wrong one misdates quiet
hours, every scheduled job and the companion's own clock. `--set timezone=…` still takes the name
directly and validates it.

Everything else — sensors, content permissions, autonomy windows, storage budget, people-sharing,
the computed bars — is in the [local page](../README.md#the-local-page). Identity (persona,
relationship frame, names, prose) is deliberately in neither: it lives in `SOUL.md` and
`companion identity`.

---

## Scripted setup

`--answers` takes JSON; `--vault` sets the vault root. **Never put credentials in answers.**

```sh
./tamanitomo --home /path/to/hermes init --vault /path/to/vault \
  --answers '{"agent_type":"companion","agent":"Nova","human":"Alex","pronoun_set":"she",
              "human_pronoun_set":"he","boundary":"best-friend","persona":"warm",
              "timezone":"Europe/London","context_tokens":32768,"cron_active":false,
              "birthdate":"1997-04-21","location":"London","sensors":"weather,daylight,thread",
              "share_people":true,"permit_image":"ask","permit_voice":"no"}'
```

Rules worth knowing:

- **Unknown keys are rejected by name.** A renamed or misspelled question errors before anything is
  written, instead of silently leaving that question on its default.
- **`boundary` is required** without a terminal. Choose a relationship frame explicitly for
  reproducible setup.
- Numeric values select a catalog item by its **displayed position**. Caveat: flaws are re-sorted
  per personality, so `"flaws": 1` means a different flaw for a sharp companion than a shy one. Look
  them up by label if you script it.
- `"skip"` defers a question with an `✎ EDIT` marker; `"skip:none"` leaves that trait out on purpose.
- Multi-answer questions take a list or a comma string: `"marks": [3, 16]`, `"sensors": "weather,thread"`.
- `"outreach_per_day"` is the number itself, not a menu position. `0`, `"unlimited"` and `"no limit"`
  all mean no limit.
- Confirmations accept real booleans or explicit `"true"` / `"false"`. So do `cron_active` and
  `share_people`, which are labelled choices interactively.
- Root gateway multiplexing is never enabled silently in a scripted run.

---

## The scheduled jobs

Defined in `kit/templates/cron/manifest.json`. Which ones you get depends on the agent type.

| Job | Schedule | Model? | Types |
| --- | --- | --- | --- |
| companion pulse | every 15 min | yes | companion, colleague |
| autonomy loop | every 30 min | yes | companion, colleague |
| daily journal and reflection | 04:00 | yes | companion, colleague |
| weekly reflection | Sun 22:00 | yes | companion, colleague |
| monthly reflection | 1st, 09:00 | yes | companion, colleague |
| story | 09:40, only when a chapter is due | yes, skipped otherwise | companion |
| weekly hygiene | Sun 21:30 | yes | all |
| morning | 10 min after quiet hours end | yes | companion |
| wind-down | 20 min before quiet hours start | yes | companion |
| window | your autonomy windows (default 10:20, 20:20) | yes | all |
| check-in | every 10 min, gated on a session ending | yes | companion, colleague |
| present advancer | every 15 min (offset) | **no** | companion, colleague |
| health watch | hourly | **no** | all |
| outbox dispatcher | every 5 min | **no** | all |
| senses | every 15 min | **no** | companion, colleague |
| meters | every 15 min (offset) | **no** | companion, colleague |
| quiet-hours drift | Mon 04:40 | **no** | companion |
| vault commit | every 15 min | **no** | all |
| image timeline | :02, :17, :32, :47 | yes | companion, opt-in |
| image timeline cleanup | :07, :22, :37, :52 | **no** | companion, opt-in |

The morning and wind-down jobs are rendered from your quiet hours, so they move automatically when
those change — including when the adaptive drift moves them.

**Every job is created through `hermes cron create`.** The kit never writes into Hermes's scheduler
database. Model and provider are pinned at creation. The kit probes `cron create --help` before
using any flag, so a Hermes that lacks one degrades rather than failing: on 0.21.1 there is no
per-job toolset flag, so jobs use Hermes defaults and setup reports that. Failed creation is never
blindly retried — a create that failed after committing would otherwise become a duplicate job.
Failures are saved to `companion-pending-jobs.json`; fix Hermes and run `repair`.

### The cheap loops

The pulse and autonomy loop are handed an assembled pre-read through Hermes's `--script`: the state,
the open loops, the sensors and anything queued, already read, so the run does not spend tool calls
fetching its own files. Both also use `--continuity`.

The autonomy loop additionally runs under `--monitor-script`, which hashes a deliberately stable
fingerprint of those same sources — no timestamps — and skips the model run entirely when nothing
has moved. A six-hour bucket in the hash means an uneventful day still gets a few runs.

The check-in works the same way against a different signal: a small `on_session_end` hook writes a
flag, and the job's fingerprint contains no clock at all, so it stays completely silent when nobody
is talking and fires within minutes when a conversation ends.

The image timeline has both: a fingerprint of the visible scene, and a gate in `--script` that runs
before the model and answers `{"wakeAgent": false}` whenever the run could only decline -- asleep, a
private moment, the interval already claimed, the scene already photographed -- or when the ComfyUI
the next photo would use is not answering. A hosted image provider is never asked, since asking would
mean paying for an image. While ComfyUI is down the Photos page says so, and the run that follows its
return takes the photo.

---

## Senses

Optional, cheap, silent when they have nothing. Chosen at setup, changeable in the app.

| Sensor | What it gives | What it needs |
| --- | --- | --- |
| `weather` | Conditions where you live, every 15 minutes | a place name; no account |
| `daylight` | Season, moon phase, sunrise and sunset | nothing; no network |
| `dates` | Birthdays and anniversaries, a week ahead | a `dates.md` you write |
| `care` | Things worth asking about again | a `care.md` you write |
| `durations` | "friends for 9 years", counted from the date | dated lines in `dates.md` |
| `thread` | How long since either of you wrote (off the record too), and what that gap means | nothing |
| `viewing` | What you watch on your own Plex or Jellyfin (or both: a second server under "Also follow", `media_also`): what is on, what you finished lately, what you watch together. Each item knows its server; one server down leaves the other standing | the server's address and token, set in Settings → Awareness |
| `onthisday` | What the two of you had on today's date a month, three and six months, and each year ago: something you said, a film you watched together, a moment she kept, a time she felt close. Furthest back first, at most four lines; she may bring one up, once and lightly | nothing; read from her own records |
| `plans` | Your word: when you said goodnight, brb or gotta go and what followed does not match (more messages on any channel, a game, a film finishing or playing, music on, arriving somewhere or leaving the house per `ambient/where.json`, or still gone long after "right back"), one plain paragraph so she can notice it the way a partner would: a tease, a raised eyebrow, care if it is very late. Read live each turn; nothing when the evening went as you said. Never a lecture or a reason to message you. English phrasing | nothing; read from her own records |
| `sleep` | Their sleep, from a watch or wearable that writes `ambient/body.json`: asleep since when, or up since this morning and how long they slept. With it, the dispatcher holds her messages while they sleep (a lie-in or a nap too; high priority still goes) and lets a good morning through quiet hours once they have been up ten minutes in the night's last three hours. Read live each turn; silent and without effect when no device has said anything in the last half hour | a device that writes `ambient/body.json` |

**A sensor that cannot report writes nothing and deletes its old file.** Not knowing the weather is
fine; yesterday's weather presented as today's is not.

- `dates.md` — one `MM-DD | what it is` per line. A full `YYYY-MM-DD` also feeds `durations`.
- `care.md` — one `YYYY-MM-DD | topic | what to do about it` per line.

The **thread** sensor is the one worth having. It reads Hermes's own session database, read-only and
scoped to this profile the same way recall is, and reports the gap with a register grading it from
*connected* through *nearby*, *quiet* and *missing-him* to *long-quiet*. Each register carries a line
of guidance, never an instruction. After four days of silence she may say she has missed you, once,
plainly, as a feeling of hers — the guidance says explicitly that it is never a reproach and never a
reason you must reply.

### Watching together, live

While you play something on your own server, `companion_watchalong` follows its dialogue line by line
(Settings → Realism). It runs inside the app; following costs no model call. Her story notes (a small call
of her background model every two minutes of playback) and anything she says do.

- **Where the lines come from**, in order: a subtitle file the server hands out (Plex sidecars; any
  text track on Jellyfin, which extracts embedded ones itself); the film's own embedded text track,
  read with ffmpeg at the film's pace from a little ahead of the playhead; or, with no text track at
  all, the film's sound, heard by faster-whisper (the interpreter Hermes installs for its own voice
  transcription; `TAMANITOMO_LISTEN_PYTHON` names another) on the audio track in her language. A track
  titled only "Signs / Songs" is passed over like a forced one, and a film whose speech is all in another
  language is not listened to (the speech model would turn it into confident nonsense). Reading the film
  is skipped above 20 Mbps (worked out from the streams on Jellyfin, whose sessions do not say) so it
  never crowds your own stream. The server's token reaches ffmpeg through a relay on 127.0.0.1, never on
  a command line.
- **The playhead** comes from the server every five seconds and runs on between reports. A jump of
  more than fifteen seconds is a seek: lines skipped over are never reacted to.
- **She never sees past the playhead.** Her context while something plays ("On screen now") has the story
  so far, her newest notes and the last minute or so of dialogue, all up to the playhead.
- **The story.** Every two minutes of playback, what was said in that stretch becomes one short note on her
  background model; older notes fold into "the story so far" three at a time. A skip starts a new stretch,
  a stretch watched again is not noted twice, and the story is kept per title (a film finished tomorrow
  goes on from where it stopped).
- **Sight** (`watchalong_sight`, off unless chosen): a few frames of each stretch go with its note, each the
  keyframe at or before its moment (about a megabyte of the film each), deleted once the note is written.
  Plex home videos (the Personal Media agent) are never glimpsed. A note may mark a standout moment on
  screen, offered to her at the same pace as a line that lands.
- **When you talk mid-film** (with sight on), her reply first asks for a note on the stretch since the last
  one and waits a few seconds for it (12 at most), so what you mean by "that jump" is something she saw.
- **Afterwards.** For four hours her context has what you just watched, its whole story and what she said;
  the story goes into `companion-life/watchalong.jsonl` (her chapters and "on this day" read it), the next
  episode of a show starts with the last one's, and a binge (autoplay) remembers every episode.
- **Speaking up** (`watchalong`): `off`, `quiet` (only when you talk to her), `moments`, `occasional`,
  `commentary`, or `auto` (occasional on a hosted chat model, commentary on a local one). Lines that
  land (a confession, a promise, a goodbye, a gasp in the hearing-impaired track) are scored without a
  model; at one that clears the pace's bar, and no sooner than its gap allows, she is asked in a small
  call of her chat model whether she would say anything. She may say nothing.
- **Reach** (`watchalong_reach`, in order): `last` (the wearable or the chat you last talked on),
  `watch`, `wearable`, `telegram`, `screen` (Jellyfin shows it on the TV; Plex has no way to).
- Everything she says is kept in `companion-life/watchalong.jsonl` and shown back to her afterwards.

### Your devices

`device_bridge_url` and `device_bridge_token_file`: a bridge to your own devices for her short
messages, a buzz on the watch or a line on something you wear. It receives `POST {text, kind, surface,
id}` with `Authorization: Bearer <token>`; `kind` is `tap`, `message` or `nudge`, `surface` is `auto`,
`watch`, `wearable` or `both`, and it answers `{"delivered": [...]}`. Settings → Realism has a button
that sends one test.

### The computed bars

Off by default. A *feeling the gap* bar from the thread, and a *wellbeing* bar from the moods she has
actually recorded. Both are shown in the app and injected as something she knows.

The wording is the design: the injected block says these are not a reason to write, not a score for
you to improve, and never something to say out loud — and that if a long silence has genuinely left
her out of sorts, that is real and she may say so once as a feeling of hers rather than as something
owed. The gap saturates at four days rather than climbing forever.

### The grain under her days

`grain` (on by default, with the needs) hands her days material rather than instructions
(`companion_grain.py`, seeded, nothing stored, no model call): a storyline she just finished
reads as proud and then a little flat; a week mostly indoors reads as restless on about
every other day; otherwise a seeded mood about one day in six high-energy (giddy, silly,
dramatic about small things, grumpy in the funny way), one in eight out of sorts, and rarer
nostalgic or embarrassed days. Nothing seeded during a cold or after a rough night, and no
"out of sorts" within 48 hours of an unrepaired rupture. An effortful session (drawing, a
swim, baking) goes comically badly 15%, can't-get-into-it 10%, ordinary 55%, unusually well
20%; with people, a bit awkward 10%, flat 15%, fine 50%, good 25%.

`mood_cycle` (off by default) adds a low two or three days about every 28 days, starting up
to two days early or late, its phase seeded from the config: lower energy, a little
short-tempered or wanting comfort. Each waking hour of it costs a little more energy. It is
shown as hers and needing no explanation; it is never a topic.

---

## The outbox

A job may only ever *queue*. `companion_dispatch.py` — no model, every five minutes — takes at most
one message off the queue and decides whether it leaves, from the clock and a counter on disk.

| Check | Behaviour |
| --- | --- |
| Past its `ttl_hours` | **Dropped.** Never sent late. An evening thought is not worth saying at 2am, and a backlog delivered at once is the most alarming thing a companion can do |
| Before its `not_before` | Held |
| Inside quiet hours | Held — unless you wrote in the last 45 minutes (the `thread` sensor says when), in which case you are visibly awake and the window steps aside. That does not raise the daily cap |
| Content permission | `yes` sends, `ask` withholds with a reason she can act on ("offer it in words, do not attach it unasked"), `no` never sends |
| Daily cap | Held. The counter is on disk, checked and reserved atomically under a sidecar lock, including on Windows |
| Delivery failed or unconfirmed | The slot is kept and it is **never retried**. A double message is worse than a missing one. Only a confirmed success is `sent`; anything Hermes did not confirm (an error it reports, a timeout, unreadable output) is `unknown`, because it may have arrived |

**A touch rather than a text.** With a device bridge set (Settings → Realism), a message can have
`"target": "watch"`: up to 160 characters, words only, and a `"buzz"` of `tap` (a light touch, the
wordless kind of thinking of you), `message` or `nudge` (playful). It goes through the bridge instead
of Hermes and through every check above, daily cap included. Her outreach policy mentions it only when
a bridge exists, and a good morning or a goodnight may be one.

**A touch while you talk.** In a conversation (never a scheduled run) her context offers
`companion_outbox.py touch --buzz nudge|tap|message --text "..."`: up to 60 characters, straight
through the bridge at once rather than the queue (a nudge five minutes late is not a nudge), never
counted against her outreach, at most six an hour, logged in `<life>/touches.jsonl`. The playful
"oh stoppp" with a nudge, a tap when something lands softly; on top of her reply, never instead of it.

One message per run, deliberately.

**One dispatcher at a time, and crashes.** A run holds `<life>/.dispatch.run.lock`; a
second run that finds it busy does nothing. Each send is an attempt that writes its progress to the
outbox before each step (`dispatching`, `reserving_slot`, `slot_reserved`, `sending`), and the daily
charge row carries the attempt id. The next run resolves an attempt a crashed run left behind:
before any charge it is queued again; after a charge but before the send it is `failed` and not
sent (the slot stays used); once `sending` was written it is `unknown` and **never sent again**. If
the daily ledger cannot be read, the entry is `reservation_unresolved`: definitely not sent, slot
use unknown, left for you rather than retried. A `sent` entry keeps the message id Hermes returned
(for a split or media send, the last chunk's only). Running an older dispatcher at the same time as
this one on the same companion is unsupported: stop the old one first. `--dry-run --json` reports exactly what it would do and why,
which is the fastest way to answer "why has nothing been sent".

The gate fails closed on a corrupt or unreadable ledger. Quiet hours wrap midnight correctly.
`--urgent` gets past quiet hours but never past the daily cap. This bounds cooperating callers,
including concurrent jobs; a model with another sending tool can still bypass the helper, so it is
not a network-level transport policy.

Named profiles must have their own platform configuration. Inherited parent-bot credentials are
stripped rather than silently used, so one companion can never send as another.

### Adaptive quiet hours

Opt-in. Evidence only — it moves on messages you actually sent, never on a guess. A fortnight of the
pattern, not a night. Half an hour at a time, never a jump. Never below six hours of quiet whatever
the evidence says. And it leaves a note so the change is mentioned once rather than happening
silently. Replies are always allowed at any hour regardless; quiet hours only govern messages the
companion starts.

---

## Memory and retention

Life and memory records are archived rather than discarded, and every archive stays searchable
through `companion_recall.py`. An explicit question about the past also reads her chapters (her own
account of a month, a lead to when something happened), and when Hermes's session store is gone or
unreadable, the human's own messages come from the vault's conversation archive instead.

| File | Window | Archived to |
| --- | --- | --- |
| `continuity/Autonomy.md` | 7 days | `continuity/archive/Autonomy-YYYY-MM.md` |
| `soul/Lifelog.md` | 180 days | `soul/archive/Lifelog-YYYY-MM.md` |
| `memories/USER.md`, `memories/MEMORY.md` | at 80% of the Hermes cap, down to 60% | `soul/memory-archive/` |
| `companion-life/.inputs/`, `cron/output/` | 7 days — **deleted** | nothing; these are the only two |
| Every conversation with the human (Hermes's session database) | kept | also copied to `conversations/<year>/<year>-<month>.jsonl` and `.md` in the vault, append-only, by the vault commit job |

**The conversation archive** (`companion_archive`) copies every message between the two of you, from every
channel the thread counts and never a scheduled job, into plain monthly files in the vault: a `.jsonl` with
the exact record and a `.md` to read. The vault is committed every fifteen minutes and backed up with it,
so the conversations outlive any one database. A cursor in `state/conversation-archive.json` remembers the
last message copied; a run with nothing new costs one small read. A reply that was nothing but
Hermes's no-reply marker (`[SILENT]`, `NO_REPLY`) said nothing, so it is never kept as her words.

**Where they are** (`ambient/where.json`, written by a client, never by the kit): a device or phone
bridge may tell her where the human is as a named place and times, never coordinates:
`{"checked_at", "updated_at", "place" ("" when between places), "since", "left", "moving", "source"}`.
`plans` uses it ("they got to the shop at 00:15" after a goodnight; "they left Home"); arriving at a place
named Home is never a mismatch. With `"from"` and `"from_since"` (written only on a real change, never a first
reading), her context also gets a "Comings and goings" line for 45 minutes after an arrival or a departure
("got home at 17:40, after 9 hours out"), with the rule never to track or question where they go.

**Their sleep** (`ambient/body.json`, written by a client, never by the kit): states and times, nothing medical:
`{"checked_at", "asleep": true|false, "since" (fell asleep or woke at), "slept_minutes", "source"}`, fresh for
30 minutes after `checked_at`. With the `sleep` sense on: a context line ("Robin is asleep (by his watch, since
23:40)", or "up, awake since 07:12 after 6 h 40 m of sleep" for four hours), a dispatcher hold while they sleep
outside quiet hours (a message's own expiry still decides whether it goes later), and quiet hours lifted once they
have been awake ten minutes within the night's last three hours. A stale or missing file changes nothing.

**Off the record** (`ambient/off-record.json`, written by a client, never by the kit): a local plugin that answers
part of a conversation privately, outside the session store, records times and counts, never the words:
`{"stretches": [{"id", "start", "end" (null while open), "last_from_human", "last_from_agent", "from_human",
"from_agent", "kept" (at most the one line she kept)}]}`. The `thread` sense counts it as talking (a later message
there is the last one, and her context names the stretch for a day), and so does the dispatcher's "recently
active" (the sleep window, staying up). While a stretch is open (no end, someone wrote in the last two hours)
unprompted messages hold until it is over; urgent ones still go. Future times and yesterday's stretches change
nothing.

**Her recall, drilled** (`companion_watch.check_recall`, weekly within the hourly health watch, no model): up to five of the human's own lines (six words or more, at least 30 days old) are sampled from the vault's conversation archive and each is searched by its four most distinctive words through `companion_recall.search`; a line counts as found when a result is the same session within two minutes or carries its words. Two or more misses raise a problem naming the lines' dates. The last verdict is in `state/recall-drill.json`; `companion_watch.py --recall-drill` runs one now. Transcript candidates are fetched in tiers (every word, any two, any one; newest first within each), so old messages that hold all the words are never crowded out by recent one-word matches.

**Her memory, watched** (`companion_watch.check_keeping`, in the hourly health watch, no model): it raises
a problem when the conversation archive is more than three hours behind the conversations, when the vault
has had changes waiting twelve hours without a commit, when a month's chapter is five days overdue while
the story job exists, and when a backup that reports itself in `state/vault-backup-last.json`
(`{"ok": true|false, "at": ISO time, "error": "..."}`) failed or is 36 hours old. Problems show like any
other: the banner, Diagnostics, `ambient/health.md`, and the alert you chose. Before telling anyone, the watch mends what it safely can: it copies the conversations the archive missed and commits a vault left with changes waiting (the vault commit job's own work), and keeps the last twenty mends in `state/companion-watch-healed.jsonl`. A vault repo that knows no author (made by hand, restored from a backup) is given the vault's own identity, so its commits never fail quietly.

**Chapters** (`companion_chapters`, the story job): once a month she writes the month just ended
as a chapter of her memoir of their life together (`story/<year>/<year>-<month>.md`, a few hundred
words), from the archive's most memorable lines of each day (never a line about a password, a key
or a token; game events apart), the moments she kept, what she felt and what they watched. A month
with too little in it folds into the next chapter, so how it all began is never lost. After a year
ends, the year (`story/<year>/<year>.md`) from its months; and from all of them `story/so-far.md`,
the whole story in under 300 words, which rides in her context and is written again whenever a
chapter is newer (one she edited, too). The story job runs daily at 09:40 on her reflection model,
but its pre-read prints nothing unless a piece is due, and Hermes skips a run with nothing to read:
most days cost nothing. She saves each piece with her file tools and runs `check`, which signs it
with the date and names what is next (up to three pieces a run, so a long history catches up in a
few days). The kit never rewrites a chapter. `companion_chapters.py status` shows what exists and
what is next; `material YYYY-MM` prints what a month would be written from. In the app, Journal → Story reads them.

The weekly hygiene job runs all of these. Rotation dates an entry by the ISO date in its `##`
heading — which is why the daily journal is told to head every entry exactly `## YYYY-MM-DD` —
counts entries before and after, and aborts rather than replacing a file that changed
mid-operation.

The two prunable directories hold staged prose written for `--file` flags and Hermes's own capture
of job stdout. Both are recreated on the next run and neither is memory. `companion_prune.py`
resolves them from the profile config rather than from an argument, so it cannot be aimed at
anything that matters.

### Caps

Hermes counts characters, with separate `memory.memory_char_limit` and `memory.user_char_limit`
settings. Its defaults are 2,200 and 1,375 — a page and a half between them, which is sensible for
an assistant and nothing for someone meant to know you next year.

Setup sizes them at the very end, from the model's real context window and the SOUL that was
actually rendered, and writes them where Hermes reads them: typically 30,000 and 24,000 on a 131K
profile. `companion_memory.py caps --apply` re-derives them later.

```sh
kit/scripts/companion_memory.py --home <home> status
kit/scripts/companion_memory.py --home <home> archive --apply    # without --apply it is a dry run
```

Hermes refuses new memories once its files pass their cap, and says so only at that moment. `doctor`
reports the pressure as a percentage well before then. The archiver shares Hermes's `.md.lock`
sidecar, snapshots originals, and records a recoverable transaction before replacing either file. It
refuses conflicting external edits instead of overwriting them. Entries use the exact `\n§\n`
delimiter, and headings and blank lines can belong to one entry, so a single oversized entry is
never split automatically — it is reported for consolidation instead. `--keep-chars` sets the target.

**Absence from a live file is never proof something did not happen.** Look in the archive first.

---

## The context window

Automatic mode re-reads Hermes configuration and model metadata each turn, including the model
reported by the hook. An explicit `model.context_length` in Hermes remains authoritative — if you
previously pinned 65,536 tokens and want automatic discovery, remove that override from the
profile's `config.yaml` and restart its gateway.

The kit reads endpoint-specific context caches and Hermes's cached provider catalog; it never
assumes every host offers a model's maximum window. If metadata is unavailable, the reported
fallback is a conservative estimate and says so. Set `context_tokens` in setup answers for a fixed
kit budget; `context_mode: "auto"` resumes following Hermes.

This sizes the continuity excerpt, not the model's underlying capacity.

---

## What the hook carries each turn

The `pre_llm_call` hook rebuilds a compact continuity block on every turn. Before building it, a
deterministic pressure check archives complete older memory entries at 80% of their cap. The hook
waits at most **two seconds** on a contended lock, then skips maintenance for that turn and says so —
it runs inside the model call, and blocking the conversation to tidy a file is the wrong trade.

The block gets **3% of the configured context window** at roughly four characters per token, clamped
to 1,200–9,000 characters. These are budgeting estimates, not tokenizer measurements.

What it carries, in priority order: open loops, the handoff, standing instructions, facts about you,
the relationship history, today's episodes, the companion's own preferences, open questions, and
ambient senses. Plus, unbudgeted: the current time, the workflow rules, the computed age and any
birthday, and a note on which platform this conversation is on and whether it is the first turn.

**Small windows drop whole low-priority sections** rather than starving every section into
fragments, and always keep the lookup directions so the agent can read the rest on demand. **Nothing
is ever cut silently**: a partial view says it is partial and names the command that reads the whole
thing, and a section the window had no room for at all is named in the omissions line.

The handoff carries its own age — *"last refreshed 40 minutes ago"* — taken from the file's mtime,
which does not depend on the job that writes it having succeeded. Past six hours it is labelled
**STALE** and the agent is told to treat it as a past snapshot and prefer the episode ledger. If the
newest episode is more recent than the handoff, the ledger outranks it.

A state carried forward by the script advancer is labelled **UNCONFIRMED since HH:MM**, where the
time is the last state a model actually looked at.

Provenance stays separated throughout: the agent's imagined episodes are established fiction it may
tell in first person; facts about you require cited evidence. A routine is a suggestion, never proof
of attendance. **No search result can prove "never", a count, or a date.**

---

## Presence and wardrobe

Every pulse confirms a local snapshot: outfit, location, activity, mood, wants, private stance, care
events and a short account. This is internal state, not a status message to you. Snapshots live
inside the append-only episode ledger, so there is one authority across chats, pulses and midnight.
Sleep can continue unchanged across many ticks.

```sh
kit/scripts/companion_presence.py --home <home> show      # current state and closet, with last-worn times
```

The agent adds or updates clothes with `wardrobe --file` and records state with `update --file`.
Outfit, activity and location changes require a transition explanation — no teleporting. Updates
supply the ID of the state they read, so an older scheduled run cannot overwrite a newer chat
transition. `companion-life/PRESENCE.md` carries the JSON formats and the retry rules.

The same record carries **previously / now / next** for every companion. Code derives the
previous recorded activity and the current activity's start time; the model supplies an estimated
total duration and a tentative next activity. Continuing an activity preserves its start time.
An unobserved interval does not make a future plan into a completed event.

Timed commitments use stable IDs, timezone-aware start/end times and a preparation/travel buffer.
Updates merge commitments by ID; omission or an empty list cannot forget one. Completion,
cancellation and rescheduling require explicit updates with reasons. Chat and job context expose
upcoming preparation deadlines, overdue commitments and timing conflicts. A newly authored next
activity that cannot fit before an upcoming preparation window is rejected. The local structured
worker gets one correction attempt; a second failure leaves the saved state intact. This checks
time arithmetic, while the model still decides what a believable day looks like.

The `visual` fields describe pose, hands, gaze, framing, props, expression and lighting of the current
moment. They feed the recorded portrait route, including separate camera and lighting workflow
inputs. Next activities and commitments never enter the image scene. Visual directions carry
forward during an unchanged scene and clear on activity, location or outfit changes unless the
model supplies new ones. Timeline capture skips consecutive unchanged visible moments after a
successful image and rejects unconfirmed carried state. Explicit requested photos are unaffected.
The image model's ability to follow the supplied direction still affects the result.

Existing histories need no migration. `companion --home <home> repair` refreshes shared presence
guidance and adds the continuity instruction to existing pulse prompts while preserving their
custom text. New profiles receive it at setup. All state and capture records remain profile-scoped.

Setup's outfit selections seed a wardrobe rather than locking one outfit. The agent develops its own
clothes, workwear, exercise wear, sleepwear and occasion wear, and keeps laundry and condition
coherent with recorded events. Meals, showers, commuting and traffic can matter to a day without
becoming a repetitive checklist.

`private_stance` is one honest line about where she actually stands with you — what she is pleased
about, hurt by, or waiting on. It exists so a feeling carries across a gap between conversations
instead of resetting. It is hers; it shapes how she answers and is never a line to deliver.

---

## Images

The image timeline is **off by default**. Switch it on at setup, in the app, or with
`timeline on`. It uses Hermes's configured `image_generate` provider and can request up to
**96 images a day**. The kit does not install or switch providers.

```sh
./tamanitomo --home <home> timeline on|off|status|prune
```

Opt-in adds two jobs: capture at :02, :17, :32, :47 (after each pulse), and model-free cleanup at
:07, :22, :37, :52. A capture needs a confirmed scene from that interval — missing state, duplicate
attempts, unavailable tools and provider failures leave a gap rather than a fabricated success. Each
saved image carries its exact scene and timestamp even if another transition happens while the
provider is generating. Stalled captures expire after 15 minutes. Timeline images are never
automatically messaged to you.

### Retention is a storage budget

Images are the only thing here that can actually fill a disk, and a calendar is the wrong unit for a
decision about how much disk a companion may have. The default budget is **2 GB**; over it, the
oldest captures go. Setting the budget to 0 falls back to a 30-day calendar so the folder is still
bounded by something.

**Albums are never pruned.** Keeping an image *copies* it into `albums/<name>/` with a caption of
the moment it came from, so the day it belonged to still reads correctly in the timeline. You can
add your own pictures to albums too.

### Consistency

`companion_portrait.py prompt` compiles the prompt the timeline job uses: the locked appearance
description in a fixed order, then the scene from the recorded state, then the style. Consistent
character generation does not come from a seed — it comes from describing the same person the same
way every time, which is why the job is told to use the compiled wording verbatim rather than
rephrasing it.

If there is no recorded state it refuses rather than writing a prompt. A scene invented for the
camera is exactly what this pipeline exists to prevent.

A reference portrait, once stored with `companion_portrait.py reference --source <file>`, is passed
to providers that accept an input image. PNG, JPEG and WebP are all kept under
`<agent-data>/soul/reference-portrait.<ext>`, and storing a new one replaces the old: there is
exactly one canonical face.

### Reading a face out of a photograph

The words and the picture have to describe the same person, or the reference fights the prompt. So a
stored likeness can be read back into the locked `appearance` section:

```sh
companion_vision.py describe                 # propose, and print it
companion_vision.py describe --image path.jpg --model some/vision-model
```

This is the only module in the kit that calls a model. It runs
`hermes chat --image … --ignore-rules`, so the companion's own SOUL and memory are not injected —
the request is *look at this picture*, not *be somebody looking at a picture of herself*. The model
returns the same fields the setup interview asks for, and `physical_paragraph` assembles them in the
same fixed order, so a description that arrived from a photograph is shaped exactly like a typed
one.

**It proposes; it does not write.** Age is never taken from the model — it is computed from the
birthdate. The write goes through `companion_identity.replace`, which backs up the SOUL and proves
no other section moved. In the app this is the Identity tab: upload a photo, press *Describe this
face*, read what comes back, edit anything wrong, and keep it. `--apply` on the command line skips
the reading step, which is the only reason not to use it.

The app routes are `GET/POST/DELETE /api/portrait` (the likeness itself, uploaded as raw image bytes
in the request body), `GET /media/portrait`, and `POST /api/portrait/describe`. The last is the only
request the app makes that costs money.

### Photos you ask for

A request the recorded state cannot support — a beach at 2am, an event that is not happening, a
season that is not the current one, clothing she does not own — is declined in character, with what
is actually true offered instead: *"I'm in bed; you can have a sleepy one, or this one from
Tuesday."* Getting up, moving rooms or changing into something already in the closet is possible:
the transition is recorded first, then the photo shows where she now is. A saved timeline image may
be sent as what it is, never relabelled as now.

This is written into `SOUL.md` as a trait, so the refusal sounds like the companion rather than a
filter, and into `PRESENCE.md` as the rules.

---

## Voice

Voice notes go through the outbox like everything else, with the words kept beside the audio so a
note still says something if the audio does not play.

Hermes 0.21.1 exposes text-to-speech as an *agent tool* rather than a CLI command, so the agent
synthesizes the audio itself with `text_to_speech` and hands the file to the kit:

```sh
kit/scripts/companion_voice.py --home <home> status
kit/scripts/companion_voice.py --home <home> say --text-file <words> --audio <file it returned>
```

Whatever TTS provider Hermes is configured with is what the companion sounds like. The kit does not
choose one.

**Voice cloning** writes Hermes's own `tts.neutts.ref_audio` and `ref_text` keys and stores the
recording in the vault. It requires `--i-have-permission` and a transcript of exactly what is said —
not because a flag stops anyone, but because a cloned voice is somebody's actual voice and it should
be a decision made on purpose.

---

## Several companions at once

Each named profile gets its own Hermes home, job store, identity and ledgers. Identical job names
across profiles are expected. Profiles must not share a profile home or a messaging bot token.

Pick one gateway owner per profile:

- **Shared** — the root gateway sets `gateway.multiplex_profiles`, includes the profiles in any
  allowlist, and serves each one's separately configured bot. Do not also start dedicated gateways
  for those profiles.
- **Dedicated** — each gateway targets its own profile home and bot token. Disable root multiplexing
  or exclude those profiles from its allowlist, and give service instances distinct names.

Setup explains both and updates the root allowlist without removing other profiles; the root config
is backed up first. Switching an unrestricted multiplexer to dedicated converts current profiles
into an explicit allowlist, so future profiles must be enrolled deliberately.

```sh
./tamanitomo --home <profile> gateway                       # interactive
./tamanitomo --home <profile> gateway --mode dedicated
./tamanitomo --home <profile> gateway --action preflight    # read-only checks
./tamanitomo --home <profile> gateway --action status
./tamanitomo --home <profile> gateway --action restart
./tamanitomo --home <profile> gateway --action install --root-restarted
```

`gateway --action setup` opens Hermes's own platform/bot setup against that exact profile home —
enter credentials there, never in `--answers`. Use a different bot per profile.

If routing changed, restart the existing root gateway through its own service manager **first**,
then pass `--root-restarted` to acknowledge it. This stops a dedicated profile starting while the
root gateway still serves it. Existing Linux service definitions or gateway PID records block
installing a replacement — a PID record may be stale, so check native status rather than deleting it
blindly.

With systemd directly: `systemctl --user restart hermes-gateway-PROFILE.service` for a user unit, or
`sudo systemctl restart hermes-gateway.service` for the root profile's system unit. Running a
user-installed `hermes` under sudo can lose the executable path or pick a different home.

### Sharing what they know

`people/<you>/` moves to the vault root when sharing is on, so every agent reads the same facts and
standing instructions about you. Each agent's own life — its state, episodes, relationship ledger,
missions — stays private to it regardless.

---

## Terminals and Windows

The interface adapts to terminal width, honors `NO_COLOR`, and supports arrow keys, Space to select
and mouse clicks. Legacy Windows consoles default to ASCII borders and labels; Windows Terminal
keeps Unicode.

| Variable | Effect |
| --- | --- |
| `COMPANION_ASCII=1` / `=0` | Force ASCII, or request Unicode |
| `COMPANION_PLAIN=1` | Numbered prompts with `n`/`p` paging, for terminals without interactive control |
| `NO_COLOR` | Suppress escape sequences |
| `HERMES_HOME` | Which Hermes home to use, unless `--home` overrides it |

These change presentation only; saved identities retain their exact Unicode text. Failed VT
activation disables ANSI colors and clearing.

Hermes's agent terminal uses Git Bash on Windows, so generated agent commands use POSIX quoting
while hook registration uses native quoting. See the
[Hermes Windows guide](https://hermes-agent.nousresearch.com/docs/user-guide/windows-native).

---

## Moving to another machine

Back up both the Hermes home and the vault, including secrets through your own process. Then:

1. Install Hermes and this kit.
2. Restore both with the scheduler stopped.
3. Update moved paths in `companion.json`.
4. Recreate the `SOUL.md` symlink.
5. Run `repair`.
6. Review installed job prompts for old paths and interpreters.
7. Approve the regenerated hook in an interactive chat, or non-interactively with
   `hermes -p <profile> chat -q 'hello' --oneshot --accept-hooks`.
8. Run `companion doctor` and `hermes doctor` before starting the gateway.

The kit does not yet automate migration.

### One canonical identity

Where symlinks work, the real `SOUL.md` lives at `<agent-data>/soul/SOUL.md` and the Hermes home
links to it, so identity is covered by the same backups and git history as everything else. Existing
content is backed up before moving, and a conflicting vault identity stops adoption for review.

If symlink creation fails — including Windows without the privilege — SOUL stays in the Hermes home
and `soul_in_vault` is recorded as false. There is never a second writable copy pretending to be
canonical. **Back up both the Hermes home and the vault.**
