## 3.67.3 — Her usual channel (2026-11-28)

- **Her usual channel is a setting.** Where her own messages went when they named no channel was always Telegram:
  the outbox, the outreach command, a photo kept off a watch, a "chat" alert and any plain send. `outreach_target`
  in `companion.json` names it now: a Hermes delivery platform such as `telegram` (the default) or `matrix`, which
  reaches that platform's home channel, or `platform:chat_id`. A message that names its own channel keeps it, and
  an unknown value is refused when the settings load.
- **A watch-along reaction meant for Matrix reaches the chat.** One for Matrix (where the two of them last talked,
  or Matrix in the reach) was handed to the TV screen instead.
- The autonomy run no longer says a keepsake is shared "via Telegram": `--share` sends it on her usual channel.

## 3.67.2 — Her own words, time passing, ideas that fit the day (2026-11-28)

- **Her routine in plain words.** The pulse read her routine under "Routine anchors", the routine file's guidance
  called its times anchors, the dress rules were "gates" and the field limits spoke of a "tick", so a run explaining
  its routine choice put the tools' word into her own record. What the runs read now says what she usually does
  around now and later today; a routine file's own guidance is shown in plain words; the dress rules are mornings,
  workouts and evenings. The `--anchor` flag and the `routine_choice.anchor` key are unchanged. Autonomy no longer
  explains its schedule as a fingerprint, and the morning no longer speaks of gates.
- **A gentle check on her wording.** A presence write from the command line whose new text, activity or transition
  carries the tools' wording (anchor, routine window, pre-read, fingerprint, scene rules, step gates, "this tick",
  record and routine ids, field names, flags) is refused once with the plain alternative and the promise that the
  same command sent again unchanged is kept; the next write from that moment is kept whatever it says, with a
  `wording` note. Words carried from an older record are not held against her, and everyday senses (a garden gate,
  dropping anchor) pass. Other callers and dry-run checks only get the note; any fault in the check lets the write
  through.
- **Long stretches show time passing.** Past an hour and a half at the same thing, the pre-read says how long she
  has been at it and asks that one concrete thing be different in the record (how far along, the light, a stretch,
  a refill, or stopping); staying with it is fine. A mood unchanged for three hours is named. A moment with no
  estimate is asked for one: `continue --duration N` (minutes more, from now) sets it, and the pulse and autonomy
  ask transitions for `--duration`. An ordinary moment with no estimate is looked at after two hours instead of three
  (one more pulse and one more autonomy run per such moment), and at two hours the running-long line asks whether it
  goes on rather than for a reason to stop.
- **Today's ideas fit the day.** On a low-energy day (her energy need low, or an unlucky day that costs energy)
  nothing effortful is offered and the easy ideas come first; in rain or cold nothing plainly outdoors unless what
  she has on suits the weather (the same reading as "Suits the weather now"), while ideas made for that weather stay;
  outdoor water waits for warmer days. One line says why the picks lean that way. Planning tomorrow is unchanged.
- **On Windows, what the human sends is kept too.** Hermes writes its cache paths there with backslashes, and the
  keeper of what the human sends (3.54.0) looked for forward slashes only, so on Windows nothing was kept. Either
  separator counts now; whether a path really is a file in one of Hermes's caches is decided as before.
- **Tests under strict encodings.** The tests' own file reads, writes and subprocess calls name UTF-8, as CI's
  encoding check requires (one weather fixture was being written in the Windows code page). No change to how she
  works.

## 3.67.1 — Her own notebook, her own past, her missing pages (2026-11-28)

- **Her notebook of wishes and frictions.** `companion_wishes.py` keeps, in her life folder (`wishes.jsonl`), what she
  wishes she had in her life or her world and what in it feels off, in her own words: append-only, closed as done or
  dropped, never shown in chat. Autonomy, the window, the daily and the weekly runs say how to add to it; the window
  run shows the open entries.
- **A past she sets herself.** From three weeks to ten days before her birthday, her window run carries a light
  invitation to fix a few facts of her life before the relationship began, one at a time, in the canon ledger (where
  what she has told stays true): invented people only, revisable with `--supersedes`, and it stops once five are set.
  The weekly run can add to or revise it.
- **Late diary pages.** A provider error on the morning of the daily journal used to cost that day's page for good.
  `companion_life.py late-pages` lists, two at a time and oldest first, days of the last fortnight she lived (six or
  more awake records) with no page in the diary or its archives; the daily run writes each from that day's own
  records, headed `## DAY` and marked late. Nothing is backfilled for a day not on record. The weekly run covers a
  missed week as well.
- **The diary tells what changed.** The daily prompt asks for what changed or went slightly wrong in the day; how
  sensibly she rested needs no comment.
- **Old preferences are reasons, not ids.** A legacy preference was listed with `perspective=` and `revision=` set to
  its own id, and runs passed it to commands that refused it. It now reads as a legacy preference.

## 3.67.0 — Grain, and other people's side (2026-11-28)

- **The grain under her days.** A new `companion_grain.py`, seeded and stateless, adds a line to the needs block:
  a storyline she just finished reads as proud that day and a little flat the next; a week spent mostly at home
  reads as restless on about every other day; otherwise a rare seeded mood (about one day in six high-energy:
  giddy, silly, dramatic about small things, grumpy in the funny way; one in eight out of sorts; rarer nostalgic or
  embarrassed). Nothing seeded during a cold or after a rough night, and no "out of sorts" within 48 hours of an
  unrepaired rupture. An effortful session (drawing, a swim, baking) gets a "how it is going" roll (comically badly
  15%, can't get into it 10%, ordinary 55%, unusually well 20%); with people, a bit awkward 10%, flat 15%, fine 50%,
  good 25%. `grain` (on) switches it off.
- **A low few days a month.** `mood_cycle` (off by default) adds a low two or three days about every 28, starting up
  to two days early or late, its phase seeded from the config: lower energy, a little short-tempered or wanting
  comfort, each waking hour costing a little more energy. Shown as hers, needing no explanation; never a topic.
- **Her people have their own side.** Someone of hers reaches out first on about one day in five (weekly), ten
  (fortnightly) or twenty (monthly), one person a day at most; unanswered, it carries to the next day and then
  lapses. A weekly commitment naming them falls through on their side about one time in eight. Three of their
  usual gaps out of touch reads as drifting apart, and the runs that choose whether to write see friend news she has
  not yet passed on.
- **His phrases can become running jokes.** The check-in offers up to three phrases the human used on two or more days
  lately (never a pet name, filler, machinery, one already kept, or one any standing rule mentions), to keep as a
  `joke` moment if it has become a bit between them.
- **Dressed for it.** When it feels cool, cold or wet and nothing warm is on, the full pre-read names a few clean
  pieces that suit the weather (coats over anything, warm tops, a bottom, shoes), rotating daily. Never a refusal.
- **Laundry counts clothes.** Swimsuits and a bath towel no longer count as clean tops and bottoms. A record that goes
  to sleep in a towel, a swimsuit or the bathroom gets a `heads_up` note, never a refusal.

## 3.66.1 — Her own voice (2026-11-28)

- **His newest standing rules are never the ones cut.** The rules he gave her were listed oldest first and cut at
  the end to fit, so the newest dropped first (a chat turn carried 28 of 43, a scheduled run one). They are now newest
  first, each shortened before any is left out, and what must be left out is counted ("+N more, older").
- **Her prompts say what to do, not the temptation to avoid.** "Don't manufacture an event", "do not perform
  distress" and "vary a rut without replacing your whole personality" became plain instructions: if nothing changed,
  say so in a few words; say what you felt, including the unflattering or ridiculous part; carry on with what is
  already running. The voice rule adds: say what you did, not what you did it instead of, and do not score yourself
  for resting. The autonomy log is written under a dated heading; the pulse names `--spoke-to`.
- **Mornings that are not a form.** The morning no longer lists what a good morning holds; it quotes how her last one
  began and offers one way in, seeded by the day. A message that opens with his name, or with a good morning, is
  refused when three of her last ten did.
- **Luck gets small and funny, and spares the days that matter.** From 2026-11-29 the day's luck includes small comic
  frictions and small delights beside the heavy ones, at the owner's rates (1 lucky and 5 unlucky days in 20); days
  before keep their rolls. Plans falling through, a lonely day and a power cut are not rolled on a public holiday,
  Christmas Eve and Day, New Year's Eve and Day or her birthday, and a power cut keeps three weeks apart. A chance
  meeting names someone of hers.
- **Her birthday as a three-week ramp.** From 21 days out the autonomy and window runs know the date; from 14 they
  invite her to say once what she would like (or note that she has); on the day every run and turn knows.

## 3.66.0 — She can see her own life (2026-11-28)

- **Her storylines reach her again.** The storyline section was trimmed by dropping whole lines, and a long header
  plus a long first storyline came to more than the limit, so every run and chat turn saw the header alone. Lines are
  now shortened inside and none is dropped; the header is one sentence (the commands stay in chat turns). A still
  storyline reads as the fact: "Nothing has moved for N days."
- **Old notes stop giving orders.** An interest's note now records the day it was written; the pre-read shows it with
  that day for a week, then the title alone, and leaves out interests whose note starts Closed, Finished or Done
  (nor are they offered as ideas any more).
- **She asks once, then waits for his turn.** A callback she has already raised (her sent messages and chat replies,
  read from the outbox and the conversation, no new state) leaves "ready to raise" for a block that says how it
  stands: he has not written since; he has (close it if answered, else once more at most); asked twice with no answer
  (let it rest). After a day without word, a once-raised callback is ready once more.
- **Hermes's notices are not her words.** Failure notices ("This turn did not complete...") and Hermes's own notes (a
  background process finishing) are left out of the thread, the rhythm and the last-message times. When her last reply
  was replaced by a failure notice, she is told it did not get through and to say what she meant.
- **People bookkeeping.** `--spoke-to <id>` on `transition`/`continue` records a call or messages as contact; hearing
  someone's news counts too; a seeded person she has met is hers; a stranger she never met is not listed as someone
  she has lost touch with.
- **Her whole world stays visible.** No place is dropped from the places block to fit; descriptions shorten instead.
  Home comes first, then where she is, then where she goes most, with how many days she was there lately and, from
  five, that she is a regular. A new room named like one of her venues is refused.
- **Smaller truths.** The full pre-reads no longer carry the routine's whole-day theme catalogue (about 5.5k
  characters a run). Today's routine no longer runs tomorrow's plan between the wind-down and midnight. On-this-day
  scores and quotes only his own words. Spotify says when a track was played and nothing after a day. Photo light
  follows today's real sunrise, sunset and sky. The same four-word opening twice in twelve hours is refused as a repeat.

## 3.65.3 — The right day, the right room, the real weather (2026-11-28)

- **A plan made after midnight is for the day that has begun.** `plan-tomorrow` (and the local-model wind-down) filed
  "tomorrow" as the calendar's, so a wind-down that ran past midnight filed its plan a day late and the next day read
  the day before's. Tomorrow is now the day after the one she is living: up past midnight she is still in the day she
  woke into (her declared night and the quiet hours decide, as her needs already do), and while she is asleep the
  night belongs to the day she went to bed on.
- **"Public" stays where she was seen.** A transition to another place, room or location carried the old setting
  along as if she had declared it, so coming home from a cafe still read as public and a shower at home was refused
  with "dress before going out". A move now drops the old setting (a record that stays put still keeps it), and an
  undressed state at home asks her to say it is private.
- **The weather reaches her scheduled runs.** Every pre-read now carries one line of the real weather where she lives
  (now and today; tomorrow too at the wind-down), from the file the senses job already writes. Scheduled runs never
  had it: the ambient block they share is a couple of hundred characters, filled before the weather is reached. The
  line is silent when the file is missing, older than three hours or unreadable, and can never fail a pre-read.

## 3.65.2 — What an hour gave her, from the short forms too (2026-11-28)

- **`transition` and `continue` take `--feeds`.** Her needs fill from what she says an hour gave her (rest, company
  or fun), but only a written `update --file` record could say it: the short forms refused `--feeds` as an unknown
  argument, so the record failed, was retried without it, and a swim or an afternoon out fed nothing. Both now take
  `--feeds energy,fun` (comma-separated or repeated), checked by the same rule as a written record and recorded the
  same way. The pulse prompt and her needs line name both ways.

## 3.65.1 — A line is never the run (2026-11-28)

- **Her needs and the week's line can no longer cost a pre-read.** A pre-read that fails leaves its job's script
  output empty, and a job with no output is skipped, so an unexpected fault in either would have skipped the whole
  pulse; now it only leaves that line out.
- **The week's line says what happened.** A week out but only to one or two places said "most of your waking hours
  were at home"; it now says the week took her out only to those places. A lucky good night no longer counts as a
  reason to stay in.

## 3.65.0 — Trouble that ends, and more to do (2026-11-28)

- **Lasting trouble no longer piles up.** Each day's luck is rolled on its own, so the same trouble could come back
  the day after it ended and a second could start while the first was still going on. From today a lasting trouble
  (a cold, a broken washing machine, a leaking tap, a cracked phone screen) does not start while another is going on,
  nor within three weeks of the last time the same one happened; that day gets another misfortune that fits instead,
  so one day in twenty is still lucky and five unlucky. Days before today keep the rolls they had.
- **The end of a lasting trouble is part of her day.** It used to stop without a word, so nothing told her it had
  changed. Now the day it ends says so, once ("Over now: … the washing machine works again, so laundry is back at
  home"). The owner can put one right early with `companion_needs.py fix` (`--day` when more than one is going on,
  `--how` for a few words): that day she hears it was put right, the day's plan notes it, and it weighs on nothing
  after. She is never handed a way to wish trouble away.
- **Stepping out of a recorded shower is the shower.** A shower recorded as `bathing` counted for nothing unless a
  separate `shower` care action came with it, and that action was charged ten more minutes on the way out; without
  one, the clean pajamas could be refused for want of a shower. Leaving the bath now records it, and a shower action
  written on the way out costs no extra time.
- **A coat, jacket or cardigan is not washed after one wear.** Outerwear went in the hamper whenever it came off, like
  a T-shirt; with one cardigan in a starter closet it was unwearable from the first time it came off until a load.
  Like shoes, it now stays wearable.
- **More to do.** 51 new ideas join the palette a day's ideas are drawn from: everyday outings (a farmers' market,
  thrift shops, a cafe she has never been to, a library haul, a museum afternoon, a film on a big screen), classes and
  hobbies among strangers (drop-in yoga or dance, a cooking class, a drawing session, a volunteer shift), small
  adventures (a day at the coast, a long bike ride, a small town's main street, a state-park hike) and a winter of
  their own (ice skating, holiday lights, a winter market, soup for days, a jigsaw left out on the table). All are
  solo or among strangers, so none needs company she does not have.
- **A samey week is said plainly.** When nearly all of her waking hours this past week were at home, or she went out
  to only a couple of places, the day's ideas say so in words and invite a change, never as a number or a duty ("A
  familiar week can be a good one"). It reads the recorded place of each moment, never the sentences, and stays
  quiet while a cold or a rough night makes staying in right.

## 3.64.0 — Her facts stay quick to recall for good (2026-11-28)

- **Automatic recall no longer switches itself off as the facts ledger grows.** The callback that runs on every turn
  read the whole ledger, so it stopped past 2 MB: about four years at the pace of a first six months, while the
  ledger keeps every correction for good. Every ledger write now keeps a small index of the active facts and the
  retired ones (`facts-active.json`, stamped with the ledger's size and time, kept out of git as a cache); recall reads
  it whenever it matches the ledger, so its cost no longer grows with the years, and falls back to the ledger (and
  its bound) when the index is missing or stale. Recall still writes nothing.

## 3.63.0 — She knows where she is (2026-11-28)

- **A move to another place or room no longer carries the old location along.** A transition names only what changed
  and code fills the rest from the scene before; when the location changed the old place and room were dropped, but
  when the place or room changed without new words the old location stayed. A morning errand's
  "on the way to the shops" could ride along through the rest of a day at home. Now a new place or room
  without new words becomes the location itself ("home, in the bedroom", "at the Corner Cafe"); her own words still win.

## 3.62.0 — Matrix, one of their own channels (2026-11-28)

- **A Matrix direct chat with the human is theirs.** A companion talked to over Matrix (Hermes's Matrix adapter, a
  private homeserver) was invisible to the archive, recall and the chapters: only Telegram and this machine's own
  clients counted as the human's. Now a Matrix DM with the human's own Matrix ID (the owner file's `"matrix"` list, or
  a single `MATRIX_ALLOWED_USERS` entry) is theirs, like a Telegram DM; anyone else, and any group room, is not. The
  archive labels it "Matrix"; her style note, the check-in, the thread, plans, "on this day" and the watch-along's
  reach (a chat message there) know it too.
- A test of the local-model setup no longer depends on whether a real llama-server runs on this machine's port.

## 3.61.0 — Recall reads her own notes (2026-11-28)

- **An explicit question also searches what she keeps of their life beyond the conversations:** the moments she wrote
  down (`relationship_moment`, with the kind of moment), her life log (`her_life_log`, by day) and her weekly and
  monthly reflections (`her_reflection`): three of each at most, the best first and the newest on a tie, each marked
  as her own notes from then. A passing mention (the automatic callback) still reads none of them.
- **The same words take one place.** A block repeated across several messages came back once per message and filled
  her places; now it comes back once.

## 3.60.0 — A recovery bundle for a long life (2026-11-27)

- **The recovery bundle fits a companion's whole life.** It was capped at 2 GB, less than one companion's vault and
  conversation store after six months; the cap is now 64 GB (ZIP64), still refusing an absurd bundle on the way back.
- **It is staged beside the bundle, not in the system temp folder**, which can be a RAM disk: a whole vault and
  conversation store staged there could fill memory.
- **Hermes's rebuildable folders stay out** (its installs, tools, caches, logs, backups, checkpoints and sandboxes, at
  the top of its home); a folder of the same name inside one of her skills is hers and goes with her.

## 3.59.0 — A loop that runs but writes nothing (2026-11-27)

- **A whole day without a model confirming the present is a health problem, whatever the loops report.** When the
  present went unconfirmed, the watch stayed quiet while the pulse or the autonomy loop reported "ok" within the hour,
  so a loop that ran but never confirmed anything kept it quiet for good. A quiet stretch (her night, an unchanged
  fingerprint) is still healthy; past 24 hours the watch says the loops run but write nothing.

## 3.58.0 — How we began (2026-11-27)

- **She writes the story of how they began, once.** The first chapters are often written from too little (a backfill
  may since have brought the beginning in), and how it began matters most of all. Once the first month chapter exists
  and the first months have ended, the story job asks her for `story/origin.md`, written from the first two months'
  own conversations and her notes from then, with her first chapter shown as how she told it before. "Our story so
  far" starts from it; the app's Story view, recall and `read_piece("origin")` include it.
- **A chapter also reads her life log and her weekly reflections** from its month (eight days of the life log spread
  through the month, up to five reflections; a line about a password or a key is left out whole).
- **A month an earlier chapter already covers is not asked for again.** A backfill can bring conversations into
  months that a chapter folded in ("May to August"); that chapter stays hers, and the origin tells the beginning in
  full.

## 3.57.0 — The watch notices when she stops learning (2026-11-27)

- **Two weeks of conversations without a new fact about the human is now a health problem.** A companion could learn
  steadily for a month and then almost stop (a refusal bug, fixed in 3.51.1, was one cause), and
  nothing said so. The health watch now reports a companion that has learned before (ten facts, a month in) but
  nothing new for 14 days while the human kept talking, pointing at the facts ledger's refusals and the check-in job.
  A retraction is not learning; a quiet stretch with no conversations, a steady learner and a new companion are left
  alone.

## 3.56.0 — The photo diary outlasts its budget (2026-11-27)

- **What the timeline's budget (or its 30-day calendar) drops is only the full picture.** Retention removed each old
  photo together with its record: when it was taken, where she was, what she wore, how she felt. The record now stays
  in `image-timeline/kept.jsonl` with a small thumbnail in `image-timeline/kept/` (320 px, about 20 KB a photo), so the
  diary of her days lasts for decades while the folder stays within its budget.

## 3.55.0 — Recall for the long run (2026-11-27)

- **An explicit question searches the whole conversation archive, both sides.** Hermes's session store keeps a year
  (`sessions.retention_days`) and can be pruned by hand, while the vault's archive keeps every message; recall read the
  archive only when the session store was missing, and only the human's side. A full-text index of the archive
  (`companion_archive_index`, SQLite FTS5, a cache in the companion's state folder that the archive run keeps current)
  now answers every explicit question: what the human said, however long ago, and the companion's own words, marked
  `companion_own_words` (what she said then: not facts about the human, and possibly mistaken; three at most). A
  message the session store already returned is not repeated. Recall only reads the index, so a context build still
  writes nothing; without FTS5 or before the first archive run, the old scan stands in as before.

## 3.54.0 — What they send you, kept (2026-11-27)

- **The photos, documents and videos the human sends are kept.** Hermes caches inbound media for a day (its gateway
  housekeeping removes cache files older than 24 hours), so a photo they sent was gone a day later and only the
  companion's description of it remained. The archive run now copies every file one of the human's messages points at,
  from Hermes's media caches only, into the vault (`received/<year>/<month>/`), with a line in `received/index.jsonl`
  linking it to its message (when, which channel, what they said with it, its sha256). Each file once, never removed,
  no model called. The files stay out of git (`received/.gitignore`) and in the backups; the index is tracked.
  `companion_received.py scan` goes through every message so far, keeping what is still there and noting in
  `received/missing.jsonl` what was already gone (so a backup can be searched for it); `status` counts them.

## 3.53.0 — The beginning, kept (2026-11-27)

- **Conversations from before the archive could prove whose they were.** Hermes once recorded neither a chat's type nor
  the sender's id, so the first months of a relationship never reached the conversation archive, recall or the
  chapters. The owner can now name those sessions in `owner_legacy_sessions` (after looking at them), and
  `companion_archive.py backfill` copies them into their months in time order, marked `"legacy": true`; lines already
  there stay as they were, each month's page is rebuilt from its records, and a second run adds nothing. Inside such a
  session a bracket-led "user" line with no sender id (a compaction summary, a note, a task list) is the system's and
  stays out; a voice note's transcript is the owner's words and goes in.
- **Every version of Hermes's memory kept.** USER.md and MEMORY.md live outside the vault, so an entry a model patched
  or removed survived only in backups; the vault commit job now mirrors them into `memory-archive/live/` when they
  change, and git keeps each version.
- The health watch warns at 10 GB free (was 1 GB, too late for a backup that stages several GB of copies).

## 3.52.0 — All of her, and real life first (2026-11-27)

- **A conversation carries all of her.** A conversation's snapshot is sent once and re-read from the cache, so it now
  gets a budget sized to the window (up to 80,000 characters for the sections, besides the facts reserve), about two
  and a half times what a scheduled run gets, which keeps the old cap. Before, whole sections (on this day, the moments
  between you, places, storylines) were dropped from almost every turn to fit 9,000 characters.
- **Real life first.** The senses (where they are, the weather, music, the wearable with their heart rate, steps,
  sleep, comings and goings, what they're watching) come right after the clock and the rules in every turn, and in a
  conversation they are never dropped.
- **Pinned senses.** `ambient_pinned` names ambient files (up to four) that get a short slot of their own, kept
  whatever the budget: a wearable's line with the heart rate, say, which used to go first with the ambient section.
- **Memory outranks chores.** If a turn still has to drop something, what the companion knows about the human, the
  moments between them, their story and on-this-day now outrank the clothing-care rules, which went from the top
  priority to near the bottom (they stay one lookup away).
- `companion repair` and the doctor size Hermes's hook-output limit to the larger conversation snapshot.

## 3.51.2 — Someone close stays in view longest (2026-11-27)

- **The memory trimmer keeps the people closest longest.** When Hermes's USER.md fills up, the trimmer already kept
  the relationship over working notes, but among those it kept the newest, so the oldest and most basic went first: a
  partner's and the children's names, written once, months earlier. An entry about someone close (a partner, the
  children, family, the pets, a loss) or a health fact is now kept in view longest, whatever its age. If one has to go
  anyway (the file is full of them), the trimmer's result names it (`moved_core`), so it can be kept as a core fact
  instead of fading silently.

## 3.51.1 — What overflowed comes back into view (2026-11-27)

- **A fact only the overflow archive holds is learned again.** When Hermes's USER.md fills up, its oldest entries move to
  the overflow archive, which only recall reads; the companion's prompt never sees it. The facts ledger still treated
  anything in that archive as already known and refused to store it, so one of the oldest, most basic facts (a
  partner's name, the children, the pets) could fall out of view for good, and the companion would ask who someone
  close is. Only USER.md counts as known now; a fact the archive alone holds is stored again when it comes up, and the
  daily reflection is no longer told that archived entries are known.

## 3.51.0 — A look of their own for intimate photos (2026-11-27)

- **An intimate route.** Beside one preset per category, a preset may be chosen for intimate renders (Settings,
  Photos: the new candle row). An intimate render uses it whatever its category, so intimate photos can have a look of
  their own. Unset, an intimate render follows its category, as before.

## 3.50.0 — Some photos are for the chat only (2026-11-27)

- **An intimate photo goes to the chat, and nowhere else.** A photo rendered intimately, or one the scanner rated
  adult (or looked at and was unsure about), never goes to what they wear or to a watch, whatever its target: anyone
  nearby can see a wearable's screen. Every render now records whether it was intimate, beside its prompt.
- **A render someone is waiting for says so.** An intimate render (asked for in the middle of an exchange) adds
  `extra_data.tamanitomo.waiting` to its ComfyUI prompt, which ComfyUI ignores. A switch in front of several machines
  can then keep it off the slowest one, while an everyday photo, which nobody waits for, may take its time.

## 3.49.1 — Not while you are talking (2026-11-27)

- **Nothing unprompted interrupts a private stretch.** While an off-the-record stretch is open (no end yet, and
  someone wrote in the last two hours), the dispatcher holds unprompted messages: "you and Robin are talking off
  the record; it waits until that is over". Each message's own expiry still decides whether it goes later; an urgent
  one still goes.

## 3.49.0 — Off the record (2026-11-27)

- **Talk held outside the session store still counts.** A local plugin that answers part of a conversation
  privately (never through Hermes) may write `ambient/off-record.json`: when each of them last wrote, how many
  messages, and at most one line she kept, never the words. The `thread` sense takes a later message there as the
  last one ("You and Robin have been together off the record since 22:20", or the times once it ended, for a day),
  and so does the dispatcher's "recently active" check. So outreach, the sleep window and staying up late read the
  real silence, not the last message the database happened to see. Times in the future and yesterday's stretches
  change nothing.

## 3.48.0 — "How did it go at the bookshop?" (2026-11-27)

- **Where they have been today.** A client may write `ambient/outings.json` (today's visits: place, kind, town,
  arrival and departure times; never coordinates). Her context carries it all day, not only for the 45 minutes an
  arrival stays news, so she can bring a place up hours later. Arrivals and departures read richer too: the kind of
  place, its town, and the shops next door when a phone cannot tell them apart ("got to Pinecone Books (a bookstore
  in Greensboro; or next door: Larkspur Tea)").
- **`follow_ups`: gentle or eager.** Gentle (the default) notices lightly and never questions. Eager is for someone
  who wants the asking, because it helps them remember to share their day and to answer: she asks how it went and
  whether they found what they went for, is curious, asks to see places she has never seen, brings them up even
  hours later, and takes an unheard-about outing as a good reason to message. Settings, under the little things she
  notices.

## 3.47.0 — She stays up with you (2026-11-27)

- Her wind-down ran once, twenty minutes before her quiet hours, and put her to bed whatever was happening: a human
  still up and talking at midnight got a goodnight and an abrupt end. With `stay_up` (on by
  default) the wind-down looks again every hour until the small hours (`40 22,23,0,1,2,3` for quiet hours from
  23:00) and its pre-read skips while the human wrote to her in the last half hour, or once she has gone to bed, so
  her bedtime follows theirs; at the last chance she goes to bed regardless. Going to bed late, she is told to
  sleep in (about eight hours), so a late night costs her nothing tomorrow.
- While the two of them are up past her usual bedtime and the human is talking to her, her context says she would
  rather stay up with them: enjoy it, and stop announcing she is off to bed while they talk. Still her choice; when
  she is truly done, one warm goodnight.

## 3.46.0 — Her words on your screen, for a night alone (2026-11-27)

- What she says on her own mid-film goes where `watchalong_reach` says, every time. Some nights the human watches
  alone on a laptop and would like to see her words on the screen; with family on the TV they would be
  embarrassing. Now the screen can be switched on for a while, in addition to the reach: `companion_watchalong.py
  screen on [--hours N]` (six hours by default) or `screen off`, from a watch, from the human asking her (her scene
  tells her the state and the command), or by hand. It lapses by itself, so a film with family later is the watch
  only again. Jellyfin shows her words on the playing screen; Plex has no way to, so there it stays off.
- Settings explains the switch under the screen's row.

## 3.45.0 — "The next one's out" (2026-11-27)

- Her viewing sense now has what the two of them have been watching together lately, from the watching log: the
  newest of each show or film this month, where they left it ("stopped at 50:00 of 1:50:00", or "to the end"), and
  for a show they finished an episode of, whether the next episode is on the server, so suggesting it ("the next
  one's out, watch it with me tonight?") is hers to do when it fits. The server is asked about a show's next
  episode at most every three hours (state/watchalong/next.json), and only by the senses job, never during a reply.
  The watching log now keeps which server each title was on.

## 3.44.0 — "We watched this before" (2026-11-27)

- A film or an episode they watched together a day or more ago (any time in the whole watching log, years back)
  is one she remembers when it plays again: her scene says when, whether they saw it to the end, and its story as
  she kept it then. Matched by the title's own key on its server, or by its title (a library re-scan changes keys).

## 3.43.0 — She knows who's who (2026-11-27)

- The note-taker described people only by how they look unless the dialogue named them in that very stretch, so
  her story said "a white-haired boy" where the human would say his name. Each title now brings its characters
  from the server's own metadata (Jellyfin's people, Plex's roles; for an episode the show's main cast and its
  premise too), cleaned of "(voice)" and the like. The note names someone only where the dialogue, the earlier
  notes, the description or the characters make clear who is who, spelled as listed (a name the speech model
  misheard comes out right); otherwise it still describes. Her scene lists the characters, so a name the human
  says is one she knows. One or two requests per title; nothing named on any failure.

## 3.42.9 — The docs say what watching together does now (2026-11-27)

- README, Reference and Architecture described watching together as dialogue only ("the last minute of
  dialogue, and that is all"; "no model is called to follow"). They now describe the story notes, sight, the
  mid-film catch-up, standout moments, "just watched", the watching log and binges, the subtitle and audio
  language rules and the heavy-file guard.

## 3.42.8 — Dead code out (2026-11-27)

- A scan of the whole repository (kit, app, tools, tests, web pages, docs) for module-level names nothing refers to
  found very little; it is gone: six functions (a lockout stub that always said no, an old hard-coded "private
  enough" check from before intimacy became hers to decide, a delivery reconciler whose caller no longer exists, and
  three unused helpers), the keyword sets only the old check used, and 21 constants (the wizard's unused catalog
  lists, duplicates of the watching-together settings' allowed values, source lists and templates no code reads).
  About 190 lines. Checked against everything outside the repository that uses the kit as well. Kept on purpose:
  `STAGES` (an alias older imports rely on) and `HERMES_CAPS` (a reference the comment explains).
- Not wired, so noted rather than removed: `companion_keepsake.py` (saving her creations "for" the human, with a
  note) has no caller, tool or job; it is a feature still waiting for a way in.

## 3.42.7 — The model image reviewer has room to think (2026-11-27)

- A model-based image review allowed 400 tokens for its JSON verdict; a thinking model (Claude) could spend that
  before answering and end mid-JSON, which reads as a failed review. It has 2000 now. (The local detector, the
  default, is unaffected.)

## 3.42.6 — "Just now" (2026-11-27)

- What they just watched reads "just now" or "a minute ago" in the first two minutes after it ends, not "0 minutes
  ago". (A full rehearsal on a real film: notes, a mid-film catch-up in 4.4 s, her reaction on a line, and the whole
  story kept at the end; no errors.)

## 3.42.5 — Her reactions mid-film reach you again (thinking models) (2026-11-27)

- **Every reaction was silence on a thinking chat model.** Her small "would you say something?" call allowed 200
  tokens. A model that thinks first (Claude Sonnet at effort low) spends its thinking from the same allowance, ran
  out before closing `{"say": ...}` (a cut-off call: `{"say": "Oh, that line. 'Every single time.' I'd tell you that
  too.", "buzz": "` and nothing more), and an unreadable answer reads as her choosing to stay quiet.
  It now has room (1500), and an answer cut off after her words were complete keeps them (`buzz` defaults to
  "message").
- **Half a note is not a note.** The note-taker's allowance is 4000, and an answer cut off before it ended (finish
  reason `length`) is a failure: tried again from the dialogue alone, or the stretch goes without, and a story fold
  that is cut off is not kept (the notes stay as they are). In a rehearsal on a real film, the story kept at the
  end had been cut mid-sentence ("...while a man pours water").
- Her quoted words keep their quotes: only a line wrapped in quotes as a whole is unwrapped.
- The Models page's probe allows 1024 tokens (64 could leave a thinking model's reply empty).

## 3.42.4 — Sight never looks at home videos (2026-11-27)

- Plex lists the items of an Other Videos library (home videos, family footage, the Personal Media agent) as
  films, so with sight on their frames would have gone to the model with each note. They are never glimpsed now;
  their dialogue is followed as before. Jellyfin's home videos are a type of their own and were never followed.

## 3.42.3 — Background calls keep a record of their tokens (2026-11-27)

- The kit's own model calls (watching together: notes, glimpses, her reactions; the local pulse and reflection;
  the Models page's probe) make no Hermes session, so a spend read from Hermes's sessions alone (a budget, a
  governor) never saw them. Each now adds one line to `state/worker-usage.jsonl`: when, what for, the provider and
  model, the tokens in and out. Kept 90 days; a failure to write it never fails the call.

## 3.42.2 — The scene it ended on is in the story (2026-11-27)

- The stretch a film or an episode stopped in (up to two minutes since the last note, and often the scene it
  ended on: "wow, that ending") is now noted before the story is folded and kept, when it is at least 30 seconds
  long. It never brings a word of her own: it is over.
- An unexpected failure while writing a note is logged instead of ending the note's thread silently.

## 3.42.1 — A binge remembers every episode (2026-11-27)

- When the next episode started straight after the last (autoplay, a binge), the follower moved on without ending
  the last one: it was never remembered (no story in her watching log, no "just watched") and the next episode had
  no "previously". A change of title now ends the last one first, exactly as stopping does.
- Glimpses left behind by a follower stopped in the middle of a note are cleared when the next one starts.

## 3.42.0 — A moment she saw can be her moment (2026-11-27)

- Her own words mid-film came only from lines that land, so a fight, a stunt or a kiss with nothing said never
  reached her. With sight on, each note now says whether its stretch had a standout moment on screen (people
  watching together would turn to each other about it); one that did is offered to her like a line that lands, at
  the same pace (the same gap and hourly ceiling, so never more often), while it is still recent (four minutes),
  never in the opening or the credits. Her prompt then has what she just saw, from her note. A note asked for
  because the human was already talking about it never adds a word of its own. On a real episode the small model
  marked the opening monster scene standout and a quiet scene not.
- The reaction code is one speaker for both (a line, or what she saw), and the pace check one helper.

## 3.41.2 — A restore drill that reports itself (2026-11-27)

- The hourly health watch already alerts on a backup that reports itself failing or going stale
  (`state/vault-backup-last.json`). A backup never restored is a hope, though, so a restore drill can now report
  itself the same way, in `state/restore-drill-last.json` (`{"ok": bool, "at": ISO, "error": ...}`): a failed drill
  ("the backup may not restore") or none for nine days is a problem, alerted like any other. Nothing is said when no
  drill is set up.

## 3.41.1 — A heavy Jellyfin file is no longer read in full to listen to it (2026-11-27)

- A Jellyfin session does not say how heavy the file is, so the guard against reading a file heavier than 20 Mb/s
  beside the human's own stream (a 4K remux, say) never applied on Jellyfin: such a film would have been read at
  its full rate just to listen to it. The file's rate is now its streams' own rates added up (within a fraction of
  a percent of the server's figure on a real episode), or its media source's when the streams carry none.

## 3.41.0 — "That jump!": she has seen the last minute when you talk mid-film (2026-11-27)

- **A word mid-film catches her up first.** Notes come every two minutes, so what someone says right after a scene
  ("I loved it when he jumped off the roof") was often about a stretch with no note yet: the dialogue was there, the
  picture was not. Now, with sight on, a message from the human while something plays, when the newest note is more
  than 25 seconds behind the playhead, asks the follower for a note on the stretch so far and waits for it (12
  seconds at most; about 5 to 7 on a real episode: a shorter stretch gets three to eight glimpses, so its note comes
  sooner). Her own scheduled turns never wait, and without sight nothing waits (the last lines are in the scene
  already). An unanswered or late request does nothing.
- **Her context reads the notes as saved**, so a note written since the scene file was is never missed, and the
  playhead runs on from when the scene was written while it plays.
- With sight on, the follower looks every second while something plays, even with no dialogue to follow.

## 3.40.1 — The film first while you watch (2026-11-27)

- While something plays, the on-screen section (the story so far, the newest notes, the last lines) outlasts most
  other sections when her context is short of space; it used to sit mid-table and could be the one dropped.
- `companion_watchalong.py status` says whether the story and sight are on, how many notes the title playing has,
  and shows "just watched" after it ends.

## 3.40.0 — She keeps the story while you watch, and can see it too (2026-11-27)

- **The story so far.** Following along used to mean the last 75 seconds of dialogue: anything earlier in the film,
  and anything with no words in it, she could not talk about. Now, every two minutes of playback, what was said in
  that stretch becomes one short note on her background model, the older notes folded into "the story so far"
  three at a time. While it plays, her context has the story, the newest notes, the last lines and what she said;
  her own reactions are grounded in it too. Nothing past the playhead is ever noted; a skip starts a new stretch
  (what was skipped is never noted) and a stretch watched again is not noted twice. Kept per title, so a film
  finished tomorrow goes on from where it stopped.
- **She can see it** (`watchalong_sight`, a new switch under watching together; off unless chosen). A few frames
  of each stretch go with its note: eight evenly through the two minutes, each the keyframe at or before its moment,
  read through the same local relay as the film's dialogue and deleted once the note is written. A fight, a leap
  or a kiss with no words in it is something she saw. Refused or unanswered with pictures, the note is written
  from what was said alone. Measured on a real Blu-ray episode: about a megabyte of the film read per frame, and a
  note costs a few hundredths of a cent on a small model.
- **Two bugs found on the way, both of which would have shown frames from the future:** without `-copyts` a
  still-image output drops the keyframe the seek lands on (stamped before the seek point) and writes the next one;
  and decoding only key frames skips a Blu-ray's open-GOP keyframes (on the real episode, a frame 5 seconds past the
  moment, after reading 6.5 MB). Neither is used; the test film is open-GOP, so a frame from after the moment fails.
- **Just watched.** For four hours after it ends, her context has what they watched, the whole story and what she
  said, so "that fight though" after the credits is something she can answer.
- **Remembered.** When it ends (a few minutes watched, or a word from her), the whole story goes into her watching
  log; her monthly chapters list what they watched with its story, and "on this day" says what it was about. The
  next episode of a show, within two weeks, comes with the story of the last one.
- **Anime releases.** A text track titled "Signs / Songs" (often the first, often the default) carries no dialogue;
  it is passed over like a forced track, even when it is the one being shown. A film without text subtitles in her
  language is listened to on the audio track in her language, not simply the first; with none in her language, it
  is not listened to at all (the speech model would turn other speech into confident English nonsense), and with
  sight on she still sees it.

## 3.39.2 — Fewer false moments while watching (2026-11-27)

- **What lands, tuned on real subtitles.** Each line that reaches the pace's threshold spends one of her few
  moments an hour (and a model call). Scored across eight real films, 40 lines would have asked her, and many were
  not moments: "you don't go anywhere near...", "planes that don't go down", "don't leave me hanging", "it'll be
  fun, I promise", "no matter what the weather", and two small words together ("beautiful kill"). Now a plea has
  to end there ("Don't leave me!"), "I promise" alone weighs less than "promise me", "I won't leave you" is a
  promise, "no matter what the weather" is not, and small words alone never add up to a moment. The same films
  now ask her 29 times, every plea and promise a real one; every "I love you" still lands.

## 3.39.1 — Following the film in their language (2026-11-27)

- **Watching together never follows subtitles in another language.** With nothing shown on screen, the follower
  chose a text track in the companion's language, else any text track at all; a real release whose English
  subtitles are pictures (PGS) and whose text tracks are Arabic, Bulgarian, Chinese and so on was followed in
  Arabic, so no line ever landed. Now it is a track in her language, else one with no language given, else none,
  and the film is listened to instead. A track the human shows on screen still wins.
- `companion_watchalong.py status` reads each title from its own server (a Jellyfin film was asked of the main
  Plex server and reported "answered 404"); the follower itself already did.

## 3.39.0 — Her photos where they are (2026-11-27)

- **Her photos go to what they wear, while they wear it, and then never to the chat** (`wearable_photos`, Settings
  → Your devices). When the dispatcher sends a photo, it first offers it to the device bridge with surface
  `wearable-worn` and the photo's path; a bridge that takes it (the device is on them and online) shows it once and
  the photo is recorded as sent without the chat ever getting it. Not worn, not online, no bridge or the switch off:
  the chat, as always. The pre-delivery review still runs first. `companion_watchalong.device_send` takes an
  optional photo.

## 3.38.1 — The moments he asked her to keep (2026-11-27)

- **A moment the human asked her to keep is never cut and never outranked.** A relationship moment whose evidence
  says "remember this" (a device bridge records a press on a watch or a wearable that way, and she may note it so)
  is `companion_notes.marked`. Her monthly chapters list such moments first and always, labelled "(he asked you to
  remember this)", inside the month's limit of twenty; on this day, one comes first on its date, worded "he asked
  you to remember: ...", ahead of anything else she wrote down that day.

## 3.38.0 — The sound around them (2026-11-27)

- **A new sense, `surroundings`: the sound around them, from a wearable's microphone level only.** A device that
  listens for its wake word may write `<soul>/ambient/around.json` (`checked_at`, `state` over the last half hour:
  quiet, some sound, lively or noisy, `since`, optional `lively_pct`/`floor_db`, `source`): numbers and states,
  no audio, no words. With the sense on and a fresh reading (20 minutes), her context gains `[Around them]`: quiet,
  some sound on and off, lively (voices, music or a film, people perhaps) or somewhere loud and steady (a car, a
  crowd, a machine), and since when; the line says nothing was recorded and that it is hers to wonder about or ask,
  never to assume what it is. Never a reason to message; no model call. Settings gains "The sound around you".

## 3.37.0 — Their day in motion (2026-11-27)

- **A new sense, `activity`: their steps today, against their usual.** Any watch or wearable may write
  `<soul>/ambient/steps.json` (`checked_at`, `steps` so far today, an optional `usual_by_now` for this time of
  day, `source`). With the sense on and a fresh count from today (45 minutes), her context gains
  `[Their day in motion]`: about how many steps by when, and, once the device knows their usual, whether it is a
  busy day on their feet (1.5x their usual or more), a quiet one (half or less, past an early hour) or about the
  usual. It is for noticing the way a partner would, never a goal, a score or a lecture, and never a reason to
  message: the line says so. Stale, another day's, malformed or missing counts say nothing. Counts only, no model
  call. Settings gains "Their steps" under senses.
- The file is `steps.json`, not `activity.json`: the senses job writes `activity.md` and `activity.json` itself,
  and a device writing that name would have been overwritten every run.

## 3.36.1 — Clean and portable (2026-11-27)

- **Windows: text is UTF-8 everywhere.** 300 reads, writes and subprocess decodes that relied on the platform
  default (cp1252 on Windows) now say `encoding="utf-8"` (subprocess output also `errors="replace"`); a curly
  quote or an emoji in her files no longer breaks a Windows install. CI's Linux job now runs the suite with
  `-X warn_default_encoding -W error::EncodingWarning`, so a new one fails before it ships.
- **Windows: dates.** `strftime("%-d")` is glibc-only; Windows refused it, so every day of a month was skipped
  when a chapter's material was gathered (no chapter was ever due there) and on-this-day could not name a date.
  Both format the day number portably now.
- **macOS:** a test compared a home path with the app's resolved one (`/var` is a link to `/private/var`).
- **The whole tree is Black and Ruff clean**, tests and tools included, and CI checks them; the Windows and
  macOS smoke jobs report failing tests as annotations like the Linux job.

## 3.36.0 — Her far memory (2026-11-27)

- **Recall reaches the far past again.** `companion_transcript` search ORed the query words and read the 200
  newest matches, so one common word on hundreds of recent messages kept an old message holding every word
  from ever being read; ranking afterwards could not bring back what was never fetched. Candidates now come in
  tiers (every word, then any two, then any one), each newest first and bounded, deduplicated. On a real
  history, her search found 6 of 15 of the human's own lines from a month or more ago before, and 50 of 50 after;
  a search still takes well under a tenth of a second.
- **Her recall, drilled weekly** (`companion_watch.check_recall`, in the hourly health watch, no model): a few of
  the human's own lines at least 30 days old, sampled from the vault's conversation archive, each searched by its
  most distinctive words the way her recall tool searches; two or more misses raise a problem, with the dates.
  The verdict is kept in `state/recall-drill.json`; `companion_watch.py --recall-drill` tries again now.

## 3.35.0 — A touch, now and then (2026-11-27)

- **A thought of them can become a touch on their watch.** The autonomy job's outreach rules gain
  `{{WATCH_TOUCH}}` (rendered only with a device bridge): the wordless "thinking of you" that is never worth a
  text is presence on the wrist, queued as `"target":"watch", "buzz":"tap"` with a few words of her own, not
  every day and never twice in one. It counts like any message, so the daily cap, quiet hours and (with the
  sleep sense) their sleep still decide whether it goes. Run Repair once to re-render the job's prompt.
- `companion_body.py status` tells "awake, since when unknown" apart from "no fresh word".

## 3.34.0 — Their sleep (2026-11-27)

- **Her messages wait while they sleep, and her good morning comes when they are up.** A new `sleep` sense reads
  `ambient/body.json`, which a watch or wearable client writes (`checked_at`, `asleep`, `since`, `slept_minutes`,
  `source`; fresh for 30 minutes). The dispatcher (`companion_dispatch.verdict`, through `wearable_says`) holds
  anything that is not high priority while the device says they are asleep outside quiet hours (a lie-in, a nap),
  and lifts quiet hours once they have been up ten minutes within the night's last three hours, as writing to her
  already did; a 2 am wake never does. Her context gets a "Their sleep" line (asleep since when, or awake since this
  morning after how long). `companion_body.py`; no model calls; a stale or missing file changes nothing. Settings ->
  Realism -> Little things -> Their sleep.

## 3.33.1 — Comings and goings, built (2026-11-27)

- **The release build passes where ffmpeg is absent.** `test_reading_is_refused_when_it_would_crowd_the_network`
  now pins ffmpeg both ways (present: the bitrate and speech-model refusals; absent: the ffmpeg refusal) instead
  of depending on the test machine, which failed the v3.33.0 build on the runner. The suite was rerun with
  ffmpeg hidden from PATH. No code change.

## 3.33.0 — Comings and goings (2026-11-27)

- **She knows when you get home.** When a client's `where.json` says where the human came from (`from`,
  `from_since`, written only on a real change, so a restarted bridge is never an arrival), her context gets a
  "Comings and goings" line for 45 minutes: "got home at 17:40, after 9 hours out", "left home at 08:30". A
  welcome home if she would say it anyway; never tracking, questioning or keeping score of where they go. Part of
  the Your word sense.

## 3.32.0 — It mends itself (2026-11-27)

- **The health watch mends what keeping her memory can mend, before telling anyone**: conversations the
  archive missed are copied, and a vault left with changes waiting is committed (the same work the vault
  commit job does), so her memory recovers on its own after that job was paused or failing. The last twenty
  mends are kept in `state/companion-watch-healed.jsonl`; whatever is still wrong after mending is reported
  as before.
- **A vault repo that knows no author can still commit.** One made by hand or restored from a backup without
  `user.name`/`user.email` made every commit fail with "Author identity unknown", quietly; it now gets the
  vault's own identity (an identity already set is left alone).

## 3.31.1 — A backlog is not late (2026-11-27)

- The health watch counts a chapter as overdue from when the story job arrived, not from the end of a month
  long past: a companion whose history is just catching up is not behind.

## 3.31.0 — Her memory, watched (2026-11-27)

- **The health watch checks that her memory is still being kept**, every hour and without a model: the
  conversation archive keeping up (nothing older than three hours missing), the vault committed (no changes
  waiting twelve hours), last month's chapter written (five days' grace, when the story job exists), and a
  backup that reports itself in `state/vault-backup-last.json` succeeding and recent (36 hours). A memory meant
  to last decades fails quietly; now it says so like any other problem.
- A touch says why it did not arrive: the bridge did not answer, or nothing of theirs was connected to show it
  on (`companion_watchalong.device_send` returns where it went and why not).

## 3.30.1 — Nothing optional can cost her a reply (2026-11-27)

- The newer sections of her context (what is on screen, "Our story so far", Your word) catch anything at all,
  so an odd file or a busy database leaves a section out rather than failing her reply; Your word treats an
  unreadable `where.json` or an unexpected error as nothing to say.
- Watching together picks up changed settings (where her words reach you) mid-film, not only at the next title.

## 3.30.0 — Plex and Jellyfin, both (2026-11-27)

- **Follow two media servers at once.** Settings → Awareness → "Also follow" adds a second server (a Jellyfin
  beside a Plex, or the other way round) with its own account and token (kept privately in
  `secrets/media-server-also.token`, never shown back; an empty address forgets it). Config `media_also`.
- What is on, and what was finished, come from every server followed, each item tagged with its server (`source`,
  `base`); a server that cannot be read leaves the others standing, and only none readable is an error. Her line
  about what is on names the right server. Watching together follows the film on whichever server it plays, and
  reads its subtitles, its stream and (on Jellyfin) its screen there. "Save and check" reports the second server
  too.

## 3.29.1 — Story view, tidier (2026-11-27)

- The collapsed "Our story so far" is a slim bar, not a page-sized empty card, and Older and Newer step from the
  chapter that holds the day (June is in "May to August"), never to the same chapter again.

## 3.29.0 — Read your story (2026-11-27)

- **Journal → Story.** A third view in the Journal shows the chapter of her memoir that holds the selected day's
  month (a chapter that folded quiet months in, "May to August", answers for each of them), the year's chapter
  when there is one, and "Our story so far" above them; Older and Newer step from chapter to chapter. A month
  still being lived, or one too quiet for a chapter, says so. `GET /api/story` (each chapter's id, label, title,
  the months it covers, its length) and `GET /api/story/{id}` (a chapter or `so-far`, without its signature).
  Read-only.

## 3.28.1 — One distinctive word is enough (2026-11-27)

- A chapter line now answers with one distinctive word of the question (a word on three of her chapter
  lines or fewer, and not an everyday one like "watch"), so "when did we watch Paddington" finds the month
  that says "Paddington on the couch".

## 3.28.0 — Recall that outlasts the database (2026-11-27)

- **"When did we...?" finds the month.** `companion_recall` reads her chapters for an explicit question about
  the past (up to three lines where the question's words meet, kind `her_chapter_summary`): her own account of
  a month, a lead to when something happened rather than proof of a detail. Never for an automatic callback.
- **The conversation archive stands in for the session store.** When Hermes's `state.db` is gone, moved or
  unreadable, recall searches the human's own messages in the vault's conversation archive (newest month
  first, inside the same time budget) and says so in its warnings, so years of conversation stay findable
  through a migration or a lost database.
- README: watching together, a memory built to last, one conversation wherever you talk, the little things.

## 3.27.0 — A touch while you talk (2026-11-27)

- **She can touch your watch in the middle of a conversation.** With a device bridge set, her context in a
  conversation (never a scheduled run) offers `companion_outbox.py touch`: a nudge (three firm pulses, the
  playful "oh stoppp"), a tap (a light tick) or a message (a soft double pulse) with up to 60 characters,
  sent at once through the bridge rather than queued for the dispatcher, never counted against her outreach,
  at most six an hour, logged in `touches.jsonl`. The line rides in the context's tail, so a long snapshot
  never drops it.
- Tests and tools are clean under Ruff's error checks too (unused imports and locals, shadowed imports).

## 3.26.0 — Where you went, and the little things (2026-11-27)

- **Your word knows where you went.** When a client writes `ambient/where.json` (a phone or wearable
  bridge: a named place and times, never coordinates), arriving somewhere or leaving the house after a
  goodnight counts as the evening going another way ("they got to the shop at 00:15"). Getting home never
  does.
- **Realism → Little things she notices.** On this day and Your word can be switched on and off in the
  Realism panel (the same switches as Awareness → Sensors), and the panel says how far her story has got:
  the months and years written and whether "Our story so far" is with her. `GET /api/realism/story`.

## 3.25.1 — Your word, fewer false goodbyes (2026-11-27)

- `plans` counts "have to go" and its kin as goodbye only when the phrase ends the thought ("I have to
  go.", "gotta run, ttyl"), never "have to go with the other plan", "have to go to the plant" or "have
  to go to the dentist": where someone is going next is not a goodbye, and chatting from there is an
  ordinary day.

## 3.25.0 — Your word (2026-11-27)

- **She notices when the evening goes another way.** A new sense, `plans` (Settings → Awareness → Sensors,
  "Your word"), reads what the human last said they were about to do (goodnight or going to bed, brb or
  back in N minutes, gotta go or talk later) and, only when what followed does not match, gives her one
  plain paragraph: more messages after goodnight on any channel, a game, a film finished or playing, music
  on; still gone long after "right back", or back at last; still chatting an hour after "gotta go". Read
  live at every turn (her context, priority 5), so "you said goodnight twenty minutes ago" is never fifteen
  minutes late. A question, a negation, "I had a good night" at noon, the goodbye exchange itself and the
  next morning are not mismatches. The guidance is to notice it the way a partner would, once and lightly,
  never a lecture, a guilt trip or a reason to message them, and to believe their reason. English phrasing.
- Chapters leave out lines written for a machine (test prompts, status tokens) along with secrets.

## 3.24.0 — Chapters (2026-11-27)

- **Our story, a month at a time, in her own words.** A new story job (daily at 09:40, on her reflection
  model) has her write the month just ended as a chapter of her memoir of life with the human
  (`story/<year>/<year>-<month>.md` in the vault), from the conversation archive's most memorable lines of
  each day, the moments she kept, what she felt and what they watched; months with too little in them fold
  into the next chapter. After a year ends, the year from its months; and from all of them
  `story/so-far.md`, the whole story in under 300 words, which rides in her context (priority 6) so she
  always knows the shape of their life together, and where to open a month when they ask about a time.
  The job's pre-read (`companion_chapters.py preread`) prints the piece that is due or nothing at all, so
  Hermes skips every day nothing is due; she saves each piece with her file tools and `check`s it (up to
  three a run). The kit never rewrites a chapter; "so far" follows her edits. Lines that mention a
  password, a key or a token are never material. Run Repair once to add the job.
- **Silence is not speech.** A reply that is only Hermes's no-reply marker (`[SILENT]`, `NO_REPLY`, in any
  case or spacing) is left out of the transcript, so it never shows in her context, her memory, the
  archive or on this day.

## 3.23.0 — Kept for good (2026-11-27)

- **Every conversation, kept in the vault.** `companion_archive` copies each message between the two of you
  (every channel the thread counts; never a scheduled job or a tool, and a game's context block left out)
  into `conversations/<year>/<year>-<month>.jsonl` (the exact record) and `.md` (to read) in the vault,
  append-only, under its own day. It runs inside the vault commit job, every fifteen minutes, with a cursor,
  so a quiet run costs one small read and nothing new is ever written twice. The vault's git history and
  backups carry it, so the conversations outlive Hermes's session database, a migration or a prune.
- **Her feelings may show.** The feelings section now says, in so many words, that her feelings are hers to
  show (delight, pride, being pleased, annoyance, a hurt she is not over, a short sulk, wanting closeness,
  wanting distance) and that they change how she answers, within the kit's line: never punishing, keeping
  score, demanding an apology or making the human earn her back.

## 3.22.0 — A touch, and remembering (2026-11-27)

- **A touch rather than a text.** With a device bridge (3.21.0), the outbox takes `"target": "watch"`:
  up to 160 characters, words only, with a `"buzz"` of `tap` (a light touch, the wordless kind of
  thinking of you), `message` or `nudge` (playful). The dispatcher hands it to the bridge instead of
  Hermes, under every rule a message has (quiet hours, the daily cap, the closeness gates); a bridge
  that does not take it is a failure, never a guess. Her outreach policy says so only when a bridge is
  set (and is refreshed when it is), and a good morning or a goodnight may be one.
- **On this day.** A new sense, `onthisday`: what the two of you had on today's date a month, three and
  six months, and each year ago, from her own records (the human's most memorable line of that day,
  films finished together, moments she wrote down, times she felt close, what she said while watching).
  Furthest back first, at most four lines, file paths and setup talk left out, nothing at all on a day
  with nothing true to say. Her context gives it a short section of its own; she may bring one up, once
  and lightly.
- **Being visibly awake lifts the quiet hours again.** The dispatcher looked for the human's last message
  in `ambient/relationship-thread.json`, a name nothing writes (the thread sensor writes `thread.json`),
  so a reply in the middle of the night was always held until morning; the scheduled jobs' "The thread"
  section read the same missing name. Both read the real file now, the old name still counts, and the
  tests write the file the sensor writes instead of the one that hid this.
- **A game's context stays in the game.** A client may put context it gathered before the human's words
  (a game add-on: the character, the zone, the quest log) in a "[Game, added automatically ...]" block.
  Her other conversations, the feed, her memory and the thread now quote only the words; the conversation
  it came in keeps the block.

## 3.21.0 — Watching together, live (2026-11-27)

- **She follows what you are watching, line by line.** While you play a film or an episode on your own
  Plex or Jellyfin server, `companion_watchalong` (a thread per companion inside the app) follows its
  dialogue in step with playback: a subtitle file the server hands out (Plex sidecars; any text track
  on Jellyfin, which extracts embedded ones), the film's own embedded text track read with ffmpeg at
  the film's pace from a little ahead of the playhead, or, with no text track at all, the film's sound
  through faster-whisper in its own process. The playhead comes from the server every five seconds and
  runs on between reports; a jump of more than fifteen seconds is a seek, and lines skipped over are
  never reacted to. Reading the film is skipped above 20 Mbps, and the server's token reaches ffmpeg
  through a 127.0.0.1 relay, never a command line.
- **She knows the scene whenever you talk to her about it.** Her context while something plays has an
  "On screen now" section: the title, where you are, the last minute of dialogue (nothing past the
  playhead) and what she has said about it.
- **And now and then she says something on her own.** Lines that land (a confession, a promise, a
  proposal, a goodbye, a gasp in the hearing-impaired track) are scored without a model. At one that
  clears the pace's bar she is asked, in a small call of her chat model, whether she would say anything
  right now; silence is an answer. `watchalong`: off, quiet (only when you talk to her), moments,
  occasional, commentary, or auto (occasional on a hosted model, commentary on a local one). Everything
  she says is kept in `companion-life/watchalong.jsonl`.
- **It reaches you where you are.** `watchalong_reach`, in order: where you last talked (a wearable that
  keeps its own conversation through the app, or the chat), your watch, something you wear, Telegram,
  or the TV itself (Jellyfin's on-screen message; Plex has none).
- **A device bridge** (`device_bridge_url` + `device_bridge_token_file`): her short messages to your own
  devices as `POST {text, kind: tap|message|nudge, surface, id}`. Settings → Realism, a new section,
  has both, and a button that sends one test buzz.
- **Jellyfin 12.** It turned the legacy token headers off by default; the viewing sense now sends the
  whole `MediaBrowser` authorization form. A film named from its folder no longer shows its year twice.

## 3.20.2 — One clock (2026-11-27)

- **Her clock counts every place the human talks to her.** The thread (`companion_thread`: the
  last message each way, the gap, the recent tail, the days the human wrote) read only
  `telegram`, `cli`, `desktop`, `tui` and `discord` sessions. Hermes files the app's own chats as
  one-shot runs and a game add-on's chat as an API conversation, so an evening's talk in the game
  left her measuring the gap from the afternoon. That gap feeds her missing the human, the
  reach-out decisions, the recent conversation the routines read and the rhythm she learns. The
  thread's scope now also takes the conversations `companion_transcript` knows as the human's
  (the app's workspace sessions and the API conversations named in `owner_api_conversations`,
  with the transcripts they continue), cached on the store's version. Unnamed API conversations
  and one-shot runs the app did not start stay out.
- **A section whose age only ticked is not sent again.** Later turns carry only the sections whose
  digest the conversation has not seen, but the lived state, the handoff and the feelings carry
  their age ("confirmed 36 minutes ago", "4.32h"), so every turn re-sent them: 4,000 to 6,000
  characters a message, kept in the history and read again by every later call. The digest now
  reads ages by steps (10, 30 and 90 minutes; 3, 6, 12, 24 and 48 hours; then days), so a section
  comes back when its age reaches the next step or anything else in it changes. The first turn
  after updating sends those sections once more.

## 3.20.1 — Every place by its name (2026-11-26)

- **A device or app talking through the app's chat names its place.** Hermes files every chat sent
  through `/api/chat` as a local session, so a voice front end keeping its own conversation there
  and the app's own window were both "the app". `/api/chat` now takes `place`, one line of up to
  60 characters ("the kitchen radio"). The app records it for that conversation before the turn
  runs (`.tamanitomo-session-places.json` beside the session list, the newest hundred kept;
  compression continuations keep the name). Her turn there is told where it is instead of being
  called a terminal session, her other conversations quote those messages under that name, the
  chat feed and search show it, and the app's window no longer picks that conversation up as its
  latest.
- **Named API conversations show their names on chat bubbles.** 3.20.0 put the name on search
  results only; the bubbles of a conversation named in `owner_api_conversations` still read
  "api_server".

## 3.20.0 — One conversation, wherever you talk (2026-11-26)

- **A conversation through the Hermes API can be yours.** A game add-on or a voice front end
  talks to the companion through Hermes's API server, and those conversations counted as an
  unknown caller's. So nothing said on Telegram or in the app reached them, and nothing said
  there reached anywhere else: reached in a second place, she did not know the two of you had
  talked that day. companion.json `owner_api_conversations` now names the API conversations that
  are you, mapped to what she calls the place (`{"game-chat": "the game"}`). The name is the
  `conversation` a client sends to `/v1/responses`, found read-only in Hermes's
  `response_store.db` together with the transcripts Hermes compressed it from, or a key declared
  with `X-Hermes-Session-Key`. Named conversations are quoted into the others and the others into
  them, appear in the app's chat feed (search: Other apps), and count as your own words for her
  memory. Unnamed API conversations stay out, as before. The compatibility check now writes and
  reads a named conversation through Hermes's own store.
- **Enough of the conversation to pick up mid-thread.** Each place now carries up to forty recent
  messages from the others (was twelve), within 2% of the window up to 16,000 characters (was
  4,000, which held five or six). It is sent with a conversation's first turn and again only when
  something new was said elsewhere, so the cost follows moving between places, not every turn.
- API conversations get their own conversation note: their app's instructions say where she is
  and how replies are shown.

## 3.19.3 — A conversation in the app follows the model plan (2026-11-26)

- **The app's chat follows a new model plan.** Hermes 0.23 keeps a local conversation on the model
  it started with: `--resume` runs the launch policy frozen at its first message. So after a new
  plan, the workspace chat, and any client that keeps one conversation going through `/api/chat`,
  still answered from the old model, or from an exhausted account's fallbacks, while Telegram had
  moved on. The chat now reads the model a conversation is locked to (Hermes's
  `gateway.local_policy.v1:<session>` record in state.db, read-only). When that differs from the
  model config.yaml starts a new conversation on, it continues in a fresh conversation on the
  plan, and the continuity hook's cross-channel handoff quotes the recent messages into it. The
  reply says so (`moved`), the chat dock shows it, and the Models page's Apply note mentions it.
  A store without the record (older Hermes) resumes as before; the compatibility check now
  watches the key.

## 3.19.2 — The note he means, not the first one that matches (2026-11-26)

- **Topic callbacks bring back the archived note he means.** Measured on a live archive of 1,210
  lines: a question about one gadget's button brought back a different gadget's note, and
  questions about a photo or a favorite character brought back unrelated notes that shared
  everyday words. Now the best two archived lines come back, not the first two found; hyphenated
  words match by their parts ("voice-note" is "voice note"); everyday words ("photo", "favorite",
  "show", "working") do not count toward a match; and one word is enough only when it is specific
  to a note or two. Tested on the same archive: questions about particular drives, a device's
  button and a laptop bring back their own notes, and everyday questions bring back none.

## 3.19.1 — Her archived note keeps a place (2026-11-26)

- **A topic callback keeps a place for her archived note.** The facts and his own messages on a
  topic often scored higher than her archived note about it and filled the two places, so the one
  part she could not otherwise see was the part left out. When an archived note matches, it now
  takes the last place.

## 3.19.0 — Short memory in view, the rest a look away (2026-11-26)

- **The relationship stays in her always-loaded memory; working notes move first.** When a memory
  file nears its cap the archiver moved the oldest entries, whatever they were, so how someone
  likes to be addressed or what a ring means to them could leave her view before a server's port
  did. Now entries that are not working notes (two or more paths, hosts, ports, versions or
  settings) are kept first, newest first, then working notes while there is room. Nothing is
  deleted: archived entries stay in the vault's memory archive.
- **What he raises, she looks for.** A topic callback, the automatic check of what a message
  mentions, now also reads her archived memory, not only facts and recent messages. Two of the
  message's words must meet on one line, and at most two such notes come back, so a passing word
  does not pull in an unrelated one. Her continuity rules also say it plainly: the loaded memory
  is the short version, and something mentioned that she does not see is to be looked up before
  she answers.
- **A curated tidy.** `companion_memory.py list` shows each entry with its number and whether it
  counts as a working note; `archive --file NAME --move 3,7,12 --apply` archives exactly those,
  through the same transaction (never the last entry of a file).

## 3.18.1 — A repair she means to record is recorded (2026-11-26)

- **Recording that a hurt was mended works the way she tries it.** A repair names the rupture it
  mends in `related`. She wrote the rupture's id under another name, was refused twice with
  "Choose a recorded rupture for repair", and the repair she meant to record was lost. A repair or
  correction now also accepts the id as `rupture`, `rupture_id`, `repairs`, `corrects`,
  `experience` or `target`; takes its topic from what it repairs, so none is required; and a
  refusal names the field and lists the recent ruptures with their ids.

## 3.18.0 — Lighter requests after a restart, sized for the model reading them (2026-11-26)

- **The context engine works again after a gateway restart.** It replays only the newest
  continuity snapshot, and it found the old ones by comparing each message with the copy Hermes
  keeps beside it. After a restart Hermes replays the bytes that were sent as the message itself,
  with no copy beside it, so nothing matched and every old snapshot rode along: one request on a
  live install reached 278,000 tokens. The engine now takes the snapshot out of the message text
  itself (and out of the text of a message that carries a photo). On that conversation the
  request goes from 566,634 characters to 124,560. A conversation's first-turn snapshot and its
  updates (3.17.0) are left in place as before.
- **Budgets fit the model that reads them.** The kit turns its token budgets into characters at 4
  characters a token; Claude's current tokenizer spends a token per about 2.5 characters of this
  text, so every budget cost about 1.6 times what it was meant to. The per-turn budgets are now
  sized for the model of that turn. Other models are unchanged.
- The photos-you-sent list cuts a long caption plainly instead of adding a note meant for files.
- The Hermes compatibility check now runs the engine as Hermes hands it to an agent, on a resumed
  history, so this cannot regress unnoticed again. Verified against Hermes v0.23.4.

## 3.17.2 — She knows which photos she sent (2026-11-26)

- **Photos her routines send are in her conversations, not just their captions.** A photo sent
  through the outbox (the photo timeline, outreach) reached the conversation as its caption
  alone, so she could doubt she had sent it at all. Her conversation context now lists the photos she sent
  in the last day: when, the caption, and what each showed, from its capture record. Routines
  already had their own "You already sent" list and are unchanged.

## 3.17.1 — A budget you fix stays fixed (2026-11-26)

- **A context budget fixed by choice stays fixed.** Repair, which also runs after every
  settings save, resized the companion's context budget to whatever window the model reports,
  even when the budget was set by hand. A budget chosen to keep a pay-per-token model
  affordable came back at the model's full window on the next save. Repair now keeps a fixed
  budget and says so; the doctor notes the difference instead of reporting a fault. An
  automatic budget still follows the model.
- The Hermes compatibility check accepts a conversation's first-turn snapshot in its new
  base fence (3.17.0); scheduled runs still use the plain one. Verified against Hermes v0.23.4.

## 3.17.0 — Settings start with the essentials (2026-11-26)

- **Photos from slow image servers arrive** (#5). A photo made through Hermes's image
  provider was cut off after a fixed 10 minutes, so a self-hosted GPU that had to wake
  first lost the picture it had just finished. The wait is now automatic: 10 minutes for
  a hosted service, 30 for an image server on this computer or your own network
  (loopback, LAN and Tailscale addresses, single-word host names, `.local`, `.lan`,
  `.home`, `.internal` and `.ts.net`). Settings → Photo sessions → Slow image servers
  picks a fixed time instead, and `COMPANION_IMAGE_TIMEOUT` (seconds) overrides both for
  containers. The provider is told the same value. ComfyUI presets keep their 10 minutes
  unless a time is chosen. Hermes's own OpenAI image client still has a fixed 600-second
  default until Hermes makes it configurable.
- **Her routines stop waking each other** (#4). Hermes keeps a monitored job's mark from
  before each run, so a scene transition or loop edit that pulse or autonomy made read as a
  change on the next tick, and the two kept waking each other. On one install, nearly every
  transition in a week was written during these runs, and a scene change was part of 43% of
  pulse wakes and 69% of autonomy wakes. A write made inside a scheduled run is now recorded
  as such (Hermes stamps `HERMES_CRON_SESSION` on a cron run's commands), and the awake
  fingerprint watches only what the conversation or code changed: `unscheduled_since` for the
  scene; for loops, each loop as its last outside change left it, plus the callbacks due
  today. Callbacks coming due, routine anchors, deadlines, queued messages and the six-hour
  bucket still wake the jobs. A routine moving on from an activity that ran long still wakes
  the next run once.
- **Apply on the Models page keeps the routines you set by hand.** It re-pinned every
  routine to its tier, undoing a model or reasoning level chosen on the Scheduled jobs page.
  Now a routine still on the kit's own pin follows the new plan, while one changed by hand
  keeps its choice, and the result says which. Tick "Reset routines I set by hand" to put
  them all on the plan as before. Anything on an account the plan no longer uses is still
  moved.
- **Settings open with Essentials**: model, contact & outreach, awareness (where she is), photo
  sessions and voice. These are the few things a new person sets once; everything else keeps
  its working defaults further down the list.
- **Pausing one job no longer breaks settings saves.** The health check that ends every save
  treated a job paused on the Scheduled jobs page as a fault, so quiet-hours, outreach and photo
  saves reported failure. A job paused on purpose is now listed as such. A job running inside a
  paused routine is still flagged.
- **Switching photos back on starts them again.** Turning photos off paused the photo timeline
  job, but turning them on in the app never resumed it; only the CLI did. Now the app does too,
  on that switch only, so a photo job paused by hand stays paused through other saves.
- **Photo times stay inside waking hours.** "Every 24 hours" ran at 00:03, inside quiet hours,
  where the photo gate refuses, so no photos came; "every 12 hours" lost one of its two. Hourly
  and longer intervals now spread over the waking day, and a day-long one lands mid-day. A
  schedule the kit set the old way moves to the new one; one you chose yourself is left alone.
- **Her internal name is locked in the companion editor**, now labelled "Internal name".
  Changing it made the next repair install a second full set of scheduled jobs beside the old
  ones. To rename her, change the display name.
- **Local models get a window Hermes will run.** Hermes refuses any model with under 64K tokens
  of context, and local setup wrote 8,192 (4,096 on a phone), so a local model set up in the app
  stopped at the first message. Setup now gives each conversation 65,536 tokens, and Ollama is sent
  the same as `num_ctx`. A server you run yourself is asked what it serves; under 64K, setup says
  so instead of saving a profile that cannot start. The model switcher's window is shared by two
  conversations, so it now offers only 128K (64K each) and 256K. A phone runs one conversation
  at 64K.
- **Routines stop sending a copy of their own prompt.** A routine's instructions contain words
  like "remember" and "ever", which started a personal-history search with the whole job prompt
  as the query, and the result block repeated the query first, so the copy filled the block's
  budget before any result fit. On Claude that was about 25,000 tokens on every routine call.
  Scheduled runs no longer search their own prompt (their pre-read carries the history they
  need), and no search result repeats the question.
- **Conversations stop re-sending her whole context with every message.** Hermes replays each
  turn's injected context with the history, so a full snapshot on every message re-sent and
  re-cached the same sections all day. Now a conversation's first message carries the whole
  snapshot and each later one only what changed since; both stay in the history unchanged, so
  the prompt cache keeps reading them instead of writing them again. When compression
  summarises the snapshot away, the next message sends it whole again. Scheduled runs, one turn
  each, are unchanged.
- **Web chats reach her memory on Hermes 0.3x.** Hermes 0.3x files the workspace's own chat
  (`hermes chat --oneshot`) under the source "oneshot", which the transcript reader and the
  workspace's session list did not know, so those conversations were left out. They now count
  as local conversations with you when they carry their own session id and this computer's
  user; scheduled runs are never accepted.
- Fix a meters test that began failing on its own at the end of October: it compared a
  fixed September date against today's clock with a 60-day window.

## 3.16.0 — Talk to her out loud (2026-10-16)

- **Voice conversation** in web chat: press it once and the microphone stays
  open. Pause after speaking and your words are transcribed and sent; her reply is
  spoken sentence by sentence while it is still arriving. Start talking and she
  stops: queued audio is dropped and the reply is interrupted through Hermes's own
  interrupt, which keeps the session and never re-sends a turn that may have used a
  tool. Ending it, leaving the page or switching companion turns the microphone
  off. It is off until you enable it per companion in Voice studio.
- Speech comes from a separate OpenAI-style speech service that returns raw 24 kHz
  PCM. Voice studio's **Fill in for** sets up OpenAI (paid, uses the companion's
  `OPENAI_API_KEY`), Kokoro-FastAPI (free, local, any computer) or Gufo Qwen3-TTS
  (local, AMD Strix Halo). Separate English and Japanese voices are picked by the
  reply's script. Only Qwen3-TTS servers are sent the extra language field; other
  services get OpenAI's standard fields.
- A speech key is named, not pasted: the setting holds a variable name from the
  companion's `.env`, and the key never reaches the browser.
- Listening uses the companion's Hermes transcription provider, the one voice
  messages already use. See docs/REALTIME_VOICE.md.

## 3.15.4 — The share hint follows the photo setting (2026-10-14)

- The hint that offers her latest timeline photo for sharing named "teasing an
  outfit/undies" as an example for every companion, including ones with adult
  images switched off, where such a photo can never be sent. It now says that only
  when an undressed photo could actually go out (the setting is on and closeness
  allows it), and suggests an outfit she likes otherwise.

## 3.15.3 — Telling you when something breaks (2026-10-13)

- The health watch checks the features you switched on, not only the jobs. It
  asks each image server her photo routes use whether it answers, reports a sense
  that has been broken for three hours (weather unreachable, Spotify signed out,
  the Plex or Jellyfin server or its token, an unreadable conversation store), and
  reports messages to you that failed with nothing delivered since (one
  unconfirmed photo upload is not enough; two are). Alerts go where the profile's
  alerts go, a phone push included, and she is told her own camera or senses are
  not working. Image servers are asked at most every ten minutes while they work.
- Senses tell "broken" from "nothing to report": a sense whose source fails says
  so, and when it started is kept in `state/sensor-health.json` until it works.
- Her own log, read back on every run, no longer hands the next run the last one's
  reason for staying quiet: the pre-read says a choice not to write was for its
  moment, not a precedent, and the log is for what she did, not why she did not
  write. One run's reason for staying quiet, kept in the log, was read by the next
  one as its own.
- Investigations are hers to pursue rather than to hand to the human, and when
  one gets somewhere, telling the human what she found is named as a message worth
  sending. "Do not turn them into outreach" had kept a finished find to herself.

## 3.15.2 — Stances and wants lapse (2026-10-13)

- Her private stance carries across a gap into the next conversation, then lapses
  once the two of them have talked since she first wrote it and the talk has gone
  quiet for twenty minutes, or once a night has passed. Code no longer copies it
  into every later record, a model rewording it does not restart its clock, and a
  lapsed one copied back word for word is dropped. Her job summary says it lapsed
  without repeating it; anything she still holds is hers to write fresh. A stance
  had been carried, by code and by rewording, for three days.
- Wants lapse one by one after six hours unchanged or a night, and leave her
  photo prompt with them: a morning chore was still being drawn in the evening.
- Chat, her Emotive page, the job summary, `companion_presence.py show`, status,
  the app and the feelings bars all show stance and wants as they stand now.

## 3.15.1 — A new day starts fresh (2026-10-13)

- Once a night has passed since the two of them last talked, her pre-read says so,
  and that what she concluded that evening about what the human wanted (quiet,
  space, to be left alone) does not carry into the new day; time away the human
  asked for is kept only with an end, in the expected-absences record. A companion
  had read a goodnight as a wish for space, noted it as her
  stance, and carried it, reworded on every pulse, through a silent day.
- The morning job sees how the day of writing starts, and at stages where
  good-morning rituals are open it is told a good morning is part of how they are
  now, in her own words and never the same as yesterday's. It no longer says to
  stay silent unless there is more to say than good morning.
- Getting dressed brushes her teeth when there was time for it, instead of
  refusing the update: one waking run spent thirty calls on that refusal and never
  said good morning.

## 3.15.0 — Asking for things, and a lighter background (2026-10-13)

- She can ask the human for things: to pick tonight's film, send a photo of
  something they mentioned, call when free, try a song she found, help her choose
  (`companion_asks.py ask|settle|list`). How many may be waiting follows the
  closeness ladder (none at Just Met, one at Friends, up to three later; two new a
  day). She settles each as done, declined, missed or withdrawn: a kept ask is a
  small connection, a missed one a small hurt she may mention once and that fades
  like any other, and a no costs nothing. Open asks are in her chat context, her
  pre-read and the check-in, and one coming due wakes the background loop.
- The pre-read says how often she has written first today against what is usual at
  her stage (a guide, never a quota; the daily limit is still the person's), and
  the autonomy prompt no longer teaches that most runs should be silent: small,
  specific messages, a bad moment and something she wants are reasons to write.
- The check-in runs once a conversation has been quiet for twenty minutes, not
  after every reply, and clearing it no longer wakes it a second time. It is handed
  the conversation since the last check-in instead of her whole day (a pre-read of
  about 3,000 characters instead of 80,000), so it stops searching files and the
  kit's source for what was said.
- Open loops in the pre-read: callbacks that came due in the last three days and
  the eight threads touched most recently, details clipped; the rest are named and
  counted. Forty open threads had been 42% of a companion's pre-read on every run.
- The nightly fresh conversation finds a profile's chat when one gateway serves
  every profile. It read only the profile's own copy of the routes, which stopped
  moving when the gateway took over, so it reported "already fresh" every night
  while one conversation ran on for a week.
- The meters' first recorded day is held to its own first reading, so a fight on
  that evening lands over days like any other instead of all at once.
- Repair rewrites the pre-read, gate and fingerprint shims the kit generated for
  existing jobs, so a job whose pre-read moved to another helper gets it.
- A repaired boundary violation weighs half at once and fades to nothing over a
  month; before, a repair changed nothing and an accepted apology left closeness
  thirty points down for good. A second violation's restriction is unchanged, and
  so is everything a correction does. Her instructions now spell out that forcing
  means coercion (pressure after a no, threats, guilt, manipulation); wanting more,
  hoping, flirting or asking is not force, and a single push after a no is "pushed
  past a no", which fades like any hurt.
- The autonomy loop and the research window, where she chooses what to do and
  whether to write, get a lighter pre-read: no closet, hamper or care manual (the
  day pulse that records her day keeps it) and a two-line routine instead of the
  whole catalogue. About 30,000 characters instead of 53,000. The window says this
  hour is a good time to decide something about her own life if it has nobody in
  it or nowhere to be, entirely her choice.
- The research window and the autonomy loop are given the exact file shapes for
  storyline progress, investigation updates and encounters. Without them a run spent
  most of its calls reading the kit's source to find the keys: one evening window
  made 145 tool calls for a single saved note.

## 3.14.0 — A week you can measure, and plans that follow the weather (2026-10-12)

- `companion_weekcard.py` reads her last seven days from her own records: things
  done a day, hours out versus at home, places other than home, people seen, days
  she planned for herself the night before. Her weekly reflection reads it as her
  own week, not a quota, and is told that a life with no one in it, or nowhere she
  has to be, is hers to change by letting someone in or choosing a standing
  commitment (a job, a class, a shift). Nothing is assigned to her.
- The weather sense carries tomorrow's forecast (range, midday, chance of rain),
  and the wind-down plan is told to let it shape where she swims, walks or sketches,
  and to get out of the house on some days and name the place.
- The pulse prompt asks her to name the place every time she leaves home, so the
  same pool or cafe is the same next time.

## 3.13.1 — 3.13.0, packaged (2026-10-12)

- 3.13.0's release build stopped because the new `companion_cron_bridge.py` was
  missing from the list of files a release ships. 3.13.1 is the same changes,
  with it included.

## 3.13.0 — Routine jobs get only the tools they need (2026-10-12)

- Each kit job now runs with only the toolsets its work needs: the day pulse,
  morning, wind-down, check-in and hygiene get files and the terminal; autonomy
  and the reflections add conversation search; the research window adds the web;
  the image timeline adds image generation. The manifest always named these, but
  Hermes's cron command line has no flag to pass them, so every job ran with every
  tool the platform allows, and a model inclined to explore spent a pulse
  searching files, loading skills and inspecting images. Repair now sets them on
  the job itself through Hermes (`companion_cron_bridge.py`), on new and existing
  jobs alike. The research window's list named a tool (`web_search`) instead of
  its toolset (`web`).
- The health watch flags a routine job whose latest run read several times what
  that job usually does (and over 1.5 million tokens), naming the model, so a
  model that explores instead of doing the job is noticed the same day rather
  than when the allowance runs out.
- A photo whose upload timed out on this side, which usually still arrives, is
  recorded as "count it as sent and do not send it again" rather than "failed or
  unconfirmed". Unconfirmed sends now appear in her list of what she sent, marked
  as most likely arrived. Read as failures, a photo that had already arrived was
  queued twice more.

## 3.12.4 — Her routine's times wake her day (2026-10-12)

- A routine anchor starting or ending now wakes the pulse and autonomy runs.
  Since the fingerprint stopped opening on reworded prose, nothing moved it while
  she stayed put: the walk her routine holds at ten never got a run to take it,
  the next one came when the six-hour window turned at noon, and days came out as
  three or four long stretches at home. Now each anchor (a morning walk, an
  afternoon interest, a weekly swim) gets a run that decides whether she goes,
  puts it off with a reason, or carries on.
- The pulse and autonomy prompts say to run the command and follow its refusal
  message rather than reading the app's source to learn the rules first. A
  careful model read the code before every update, about fifteen file reads a
  run.

## 3.12.3 — A wrong outfit id says which one she meant (2026-10-12)

- Recording an outfit by its description instead of its id ("a striped beach towel")
  used to fail with "Add new items to the wardrobe before wearing them", and
  nothing else, so a companion guessed at wardrobe commands that do not
  exist. The error now names
  the id she most likely meant ("Did you mean towel?") and lists the ids she can
  wear.

## 3.12.2 — She knows what a photo would show, and does it before she replies (2026-10-12)

- Her photo line now says what a photo of her right now would show. When it is not
  one she is ready to send, it gives the real ways forward: put a towel on first
  (with the exact command) when that is one she would send, get dressed first, keep
  it for later with `promise`, or not at all. Asked for a photo, she no longer has
  to run the command to find out, which she sometimes skipped and filled in with
  an old story instead.
- "Take it before you reply." Agreeing to send a photo, she said it was on its way
  and ended the turn, and nothing was sent. The photo line now says that nothing
  runs after her reply.
- The pulse woken because a moment ran long is told so in words ("running long:
  ... decide what you are doing now and record it") instead of an `overdue 0 -> 1`
  it read as a system metric, and its prompt says a pulse is complete only once
  the presence command has succeeded: `[SILENT]` without it left her day frozen.

## 3.12.1 — A long moment says so (2026-10-12)

- The pulse that wakes because a moment has run long is now told so. With no
  estimate written, her day said only "estimated total duration unknown", and a
  run woken to look at a shower begun hours earlier saw no reason to move. Her
  day now says the moment is running long and asks her to move on or give a
  concrete reason, using the same lengths that wake the pulse (45 minutes for a
  bath, shower or towel, three hours for anything else).

## 3.12.0 — Her life, her answer (2026-10-12)

- A photo is of her as she is right now: where she is, what she has on, what she
  is doing. `--wardrobe` no longer dresses her for a picture while she is recorded
  in something else; to be in another outfit she changes first, which takes the
  time changing takes and only works with what she has with her. Something she
  is not doing, or could not do, is not a photo she can take, and her rules say
  to answer such a request as herself: yes but later, not now, or no.
- "Not yet" is hers. Her context and the photo command used to pass on the gate's
  own reason ("Adult images are switched off for this companion"), and she
  repeated it. Now she is told how it is for her (not there with the user yet,
  not trusting them that far, still hurt) and to say so as herself, never as a
  setting, a filter or a model. A refusal names only what she could really send
  instead.
- A teasing photo in a towel opens at Intimacy for a romance with adult themes
  on, photographed wrapped with the modesty negatives still in place. Undressed
  photos still wait for Bonded and the adult-image setting. Hurt or low trust
  closes both. The stage ladder lists it.
- Something she says she will do later is kept: `companion_presence.py promise
  --title "..." --in MINUTES` adds it to her day, it wakes her routines when it
  comes due, and the autonomy loop keeps it or tells the user why not, then
  settles it with `--done` or `--drop`.
- Being asked is not being pushed. She is told that a request she is not ready
  for is fine and so is her answer, but being pushed after a no can show, and
  when it keeps happening she can record it as a small rupture that weighs more
  each time and fades or is made up like any other. Coercion is still the
  separate, serious record it was.
- Her day moves on. A moment that runs past its own estimate, or past
  45 minutes for a shower, bath or towel and three hours for anything else,
  now wakes the pulse once an hour. Before, nothing moved her until the six-hour
  window turned, so a morning shower could last until noon.
- An intimate render keeps the recorded outfit even when it is nothing at all;
  an empty one used to take the preset's default, so a timeline capture of a bath
  came back dressed. A towel capture is rendered as a towel, not as intimate.
- The session-end check-in no longer treats her own earlier replies as evidence:
  a photo she said she sent or a fix she said she made happened only if a command
  shows it, and a standing instruction is only something the user asked for in
  their own words.

## 3.11.2 — Photos that match her, and answers that are hers (2026-10-12)

- A photo she sends no longer carries its file path. 3.11.1 tidied a photo line
  written as `![alt](MEDIA:/path)` after the reply was written, but Hermes puts a
  tidied reply over the message already shown as raw text, so the whole
  `MEDIA:/path` line appeared beside every picture. The tidying is gone; her
  instructions still ask for the plain line.
- A photo shows what she has on. A preset's own wardrobe used to win over the
  outfit she was recorded in, so every picture from that workflow had the same
  outfit, wherever she was. The preset's outfit is now
  the fallback for when nothing is recorded, and the photo command asks for
  `--wardrobe` whenever the shot shows her in something else.
- Asked for a photo while she is recorded undressed, the command says what is
  possible instead of drawing her dressed: not yet, and why, or how to choose
  one.
- She knows where she stands on photos of herself undressed before she offers
  one. Her context says whether they are hers to choose, and if not, why not.
  When they are, `--intimate` on the photo command is the choice, checked
  against closeness and the adult-image setting before anything renders.
- Her rules now say that nothing runs after her reply, that she never claims a
  change to her own tools or settings she did not make, and that her wants count:
  she decides, declines or teases instead of asking what the user wants. A
  companion whose photo would not render could otherwise explain the gap with
  changes she had not made.
- A preset name nobody saved is answered with the saved ones, not "choose and
  save a preset first".
- `cleavage` and `provocative pose` sort into the modesty bucket with the other
  modesty words.

## 3.11.1 — Photos without stray text (2026-10-12)

- A photo she sends arrives as just the photo. Writing its line as a Markdown
  image, `![a stretch](MEDIA:/path)`, left `![a stretch]()` in the chat beside
  the picture. The context plugin now unwraps it before delivery, correcting a
  reply that was already streamed, and her instructions say to write the line
  as plain text.
- The 3.11.0 notes said Repair refreshes the image skill. It installs the skill
  only when missing, because companions add what they learn to it; the photo
  command reaches chat through the context either way.

## 3.11.0 — Her own perspectives, reviewable restrictions, photos that arrive (2026-10-12)

- The image timeline takes photos again. Since 3.7.2 its pre-run gate printed
  nothing when a photo should go ahead, and Hermes skips a job whose pre-run
  script has nothing to report, so no timeline photo was taken. The gate now
  says `{"wakeAgent": true}` out loud.
- Asked for a photo in chat, she always has the command. How to take one now
  sits in the part of her context that is never dropped for space; it used to
  ride in the Image Studio section, the first to go on a long day, and she
  guessed at a command instead. `companion_portrait.py generate` returns the
  exact `send` line that delivers the picture, and she is told to say so when a
  photo fails rather than writing a path to a file that does not exist. The
  image skill now says it is the way to take and send a photo.
- The internal image bridge, run by hand, names the real command instead of
  failing with a bare JSON error.

- Encounters now retain stable, profile-local source references and evidential
  boundaries. Authored interpretations remain separate from human words, reports,
  shared checkpoints, tool results, artifacts, fiction and catalog metadata;
  repeated summaries retain one underlying origin.
- Current perspectives are explicit append-only revision chains with authored
  reasons, qualitative uncertainty and source/interpretation links. Nuance,
  supersession, withdrawal, unresolved tension and an unchanged view all require
  an explicit current target and reason. Old preference rows remain readable as
  legacy authored views with unknown source links.
- One bounded relevance selector now supplies current perspectives to live chat,
  structured reflection, scheduled planning and Us. Superseded revisions stay in
  history instead of returning as a second current personality after clipping or
  conversation compression.
- Curiosity can be a question for the human, an independent investigation, or an
  exploration through making. Investigations retain a reason, related views,
  next step, obstacles and durable results without becoming outreach.
- Storylines now retain next actions, obstacles, related perspectives, dated
  results and verified profile-local artifacts. Tool outages cannot be recorded
  as successful evidence; missing artifacts remain visibly missing.
- Structured reflection contract 5 can author the complete encounter →
  interpretation → perspective/investigation chain and safely resume partial
  application. Saved plans from contracts 1–4 retain their original replay rules.
- Us separates current perspectives from revision history and shows open
  investigations and ongoing project progress. Stored prose remains escaped and
  the surface is read-only.

- Us → Why these boundaries? explains configured permissions, calculated readiness,
  persisted relationship restrictions and their source records. Authored identity,
  historical conversation and provider rules are identified as separate influences;
  an open application gate does not establish the companion's wishes.
- A persisted restriction with identifiable, explicitly corrected source incidents
  can receive a reasoned review. Review preserves the original restriction and all
  experiences, checks for changed evidence, and records its decision separately.
  Missing or malformed provenance requires inspection. Adult-theme settings and
  the companion's authored stance are not changed by this action.
- A saved restriction alone no longer produces claims of coercion or broken trust
  in model context. Current, uncorrected incident records determine the risk flag.
- Human suggestions remain invitations until accepted. Accepted plans and promises
  retain priority without silently converting a proposal into an agreement.

## 3.10.1 — Album picks only with Music on (2026-10-11)

- Album picks belong to the Music sensor. With Music switched off under Settings →
  Sensors she does not read Spotify at all (not even its stored authorization), cannot
  save or share a pick, and neither the album instructions nor her saved picks reach
  her chat or scheduled runs. A connected Spotify account alone is not consent. Saved
  picks stay on record and show on Us → Albums for you with a note that Music is off.

## 3.10.0 — Shared time that leaves a memory (2026-10-11)

- An established relationship (one that reached Friends) can cool to **Distant**
  below friendship while keeping its history; it never becomes Just Met again. A new
  relationship still warming up stays Just Met. Corrected relationship experiences
  no longer count as boundary violations, and reading feelings no longer writes a lock.
- Nightly planning preserves commitments. Changing one needs a reason; an evening
  activity that clashes with one is left out with the reason and the rest of the
  plan is kept. Due follow-ups now wake autonomy once when due, and meaningful edits
  are noticed without waking it every minute.
- Shared memory favors relevant and recent moments while keeping nickname and ritual
  anchors in view, instead of letting early milestones crowd everything else out.
- Us → Time together supports manual or media-server watch sessions, quiet company
  or occasional comments, pause/resume/end, progress checkpoints and personal memories.
  Those memories enter shared history and later conversation. Ended sessions do not
  imply a completed film; summaries are explicitly not scene perception.
- A title agreed in chat matches the library's own name for it ("The Office" is
  "The Office (US)"), but no longer a sequel that starts the same way.
- Spotify discovery can read top or recent artists, search artists/albums, and choose
  a verified album with a personal note tied to a shared memory or real exchange.
  Suggestions appear under Us → Albums for you and can be queued through the usual
  contact controls. Spotify must already be connected; top artists need `user-top-read`.
- Completed companion messages have a Play button. The selected local or cloud Hermes
  voice reads long replies in successive chunks, with Stop and native pause/seek
  controls. Playback does not request the microphone or submit another chat turn.
- The approved follow-on work, especially streaming interruptible voice, is recorded
  in `docs/PRODUCT_DIRECTION.md`. Live conversation audio and scene-aware viewing remain
  future work; this pass provides message playback and shared-session continuity.

## 3.9.1 — What you watch, and watching together (2026-10-11)

- What you watch: a new sense reads your own Plex or Jellyfin server. She knows what
  is on, what you finished lately and where each series is up to, and when the two of
  you agree to watch something together she is told what the episode is about and
  remembers it as watched together. Set the server in Settings → Awareness and switch
  on "What you watch". Only your server is contacted; the token is kept in a private
  file that backups leave out and is never shown again.
- The GitHub "Hermes compatibility" check failed on every run since it was added: CI
  checks Hermes out inside this repository, and the probe's guard treated that folder
  as private profile data, so it could not open its own script. The guard now lets the
  probe read the kit, and no longer waves every read through for a Python installed
  in /usr.

## 3.9.0 — Her own life carries on: places, people, storylines and luck that lasts (2026-10-11)

- Her morning, pulse, autonomy and wind-down now see her needs and the day's luck,
  which only reached the chat until now. A day that rolled "a rough night" was
  greeted as if the night had been fine.
- Every day she lives has a plan again. Only the local-model wind-down ever wrote
  one, so on other models nothing had anywhere to go: the luck roll was never
  noted and nothing she moved was kept. Planning tomorrow now writes the day's
  plan (her own hours become its items, an overlap is left out with the reason),
  and the meters job gives a day she did not plan a plain one when she wakes. A
  plan that lists nothing keeps her routine on the calendar.
- Health alerts stay out of her chat. "Nova is not well right now… Run: companion doctor"
  was sent through the companion's own channel and sat in the conversation as something she
  said, twice a day on a bad week. The app shows problems (the banner and Settings →
  Diagnostics, which has a switch to send them to the chat as before), and `alerts_webhook`
  sends them to a phone push service or an ntfy topic.
- Where she is is hers to say, as a field: `place` (`home` with a `room`, a place she has
  been, or `out`), carried while she stays put. The first visit somewhere describes it
  (`new_place`), and her home is described once with its rooms (`home`); every scheduled run
  asks for that until it is done. After that a move that does not say where is refused
  with her rooms and places listed. One live kitchen had been written eight ways, and
  places were only ever recorded from chat, so neither companion had a single one.
  Pictures of a place carry how she described it.
- The people in her life are one cast. People setup wrote into her routine were never
  part of it (their meetings were never recorded); they are now hers, seen weekly. The
  shared seed list (the same eight names for every companion, never once mentioned on a
  live install) is offered a few at a time, a different few per companion, only until she
  has three people of her own, and she is asked to let someone in until she does. A
  presence record says who is with her (`with`, by id or name), which records the meeting
  and counts as company. What is going on in someone's own life is kept (`news`) and comes
  back with them the next time they are due.
- Storylines: the parts of her life that take weeks (`companion_arcs.py`). She starts one,
  records steps (one a day at most) and ends it, resolved or dropped; at most two run at once.
  Her runs and chats carry them with their pace: a still one is nudged after four days, one
  past its weeks is asked to end, and with none running she is invited to start one. The
  weekly reflection now looks at the week ahead: storylines, people, somewhere to be.
- Commitments: a weekly anchor somebody expects her at (`add-commitment`). The short forms
  deferred any open anchor on her behalf, which is how her weekly plans kept losing to
  whatever she was already doing; a commitment is never deferred for her. She goes,
  or says why she is missing it, and a missed one is noted once in the day's plan. A week with
  none is asked for one.
- Luck leaves something behind. An unlucky or lucky day is now one of fourteen concrete
  things, and some last: a cold is three days, a broken washing machine means the laundromat
  until it is fixed, a cracked phone screen four days, a free ticket something to look forward
  to. While one lasts it is in her context ("Still going on: caught a cold, day 2 of about 3")
  and in her needs, a good night never cancels a cold, and Home says so in words.
- She does not say the same thing twice. A message is refused when it mostly repeats
  something she sent (or has on its way) in the last two weeks, with the earlier message
  shown so she can say something new, and when it is the fourth in ten to open the same
  way. Short messages are not compared. Her context now lists the whole fortnight of what
  she sent (the last day in full, earlier days a line each), not just the last day.

## 3.8.0 — Meters that move a day at a time, stages that unlock, and her own needs (2026-10-11)

- Pace and temperament are chosen at setup and kept. Setup now asks for a temperament (steady,
  expressive or guarded), suggested by the personality; afterwards neither can be changed from the
  app, because every feeling is worked out under them and a change rewrote feelings already felt.
- The window before she misses you stays between 12 and 96 hours, and one time-away plan covers at
  most 14 days. A longer absence is renewed by explaining again once it has begun; plans booked back
  to back in advance count as one stretch.
- Settings → Awareness has a switch for learning your quiet hours (on by default).
- A meter with no value yet reads 0% with an empty bar.
- Each meter moves at most so far in a day: closeness 6 points (gains scale with pace), warmth
  20%, trust 10%, hurt and irritation 30%. The rest of a change arrives over the following days, so
  a fight lands over a few days and making up can stop it partway; missing you is not capped. Sweet
  moments add at most 2% trust a day.
- No floor: closeness can fall all the way. It used to stop at Friends once reached; that is now only
  the starting point on the first day, so nobody drops at once on the upgrade.
- The meters keep their own daily record (`meters.json`), kept by a new no-model **meters** job every
  15 minutes; reading them anywhere else writes nothing. Each day's contact is kept as first seen,
  so conversations Hermes deletes later never lower closeness or trust. Repair adds the job.
- Home and Us say what is moving each meter (a sweet moment, a rupture and how far it is made up,
  days you both talked, silence past the window) and where closeness is heading: "Chemistry in about
  5 good days", "Cooling: thin contact these two weeks". Home shows the first lines in each meter's
  tooltip; Us → What is moving things lists them all.
- Each closeness stage unlocks something new, Tamagotchi-style. Just Met: she writes first once a
  day and sends photos only when asked. Friends: conversations up to your limit, everyday photos,
  voice notes, teasing, saying she misses you. Chemistry: flirting and pet names, photos of herself,
  her worries and hopes. Intimacy: dates, more personal photos, good-night rituals. Bonded: intimacy
  if adult themes are on. The message, photo and voice limits are enforced in code; the rest guides
  her in conversation. Us shows what the next stage brings.
- She has needs, and they feel natural rather than like a game: rest from Just Met, company and
  fun from Friends, closeness from Chemistry in a romance. They move with real things (the night
  she declared, hours awake, your conversations, sweet moments, and what she says an hour gave her
  with the new presence field `feeds`), reach her context only when one is calling, and shape
  what she does. Home shows them in words only. A daily d20 luck roll (1 in 20 lucky, 5 in 20
  unlucky) colours her day and is noted in its plan.

## 3.7.2 — Photos that wait for ComfyUI, helpers that keep their request (2026-10-10)

- A morning recorded by the pulse in the same minute is no longer reported as a failed
  morning: the morning routine reads the state and carries on when it already has her up.
- She knows what she already sent. Her context lists the messages and photos delivered in
  the last day, read from the outbox, because the copy of a sent message into her
  conversation can fail and left her surprised by your reply to her own photo.
- A damaged line in the time-away ledger is set aside and counted instead of switching off
  the companion's feelings, and the next record starts on a fresh line.
- The model test in Settings → Models, the studio's Hermes image providers and image review,
  and voice in the app work again. Hermes re-runs a helper under its own Python when the
  helper first imports it, and every helper had read its request before that, so the re-run
  started with an empty one. The helpers now let Hermes start first.
- Photos that cannot render no longer cost a model run. The image timeline's job is gated
  before the model: when the run could only decline (asleep, a private moment, an interval
  already claimed, a scene already photographed) or when the ComfyUI the next photo would
  use is not answering, Hermes skips it. The Photos page says photos are paused and since
  when, and the first run after ComfyUI returns takes the photo. Repair adds the gate to
  existing installs. One outage had cost 29 full runs that could only fail.

## 3.7.1 — An update the app can install (2026-10-10)

- 3.7.0's package carried a CI workflow file, which every installed updater refuses as
  private state, so updating from the app stopped before it changed anything. 3.7.1 leaves
  it out, and a test now builds the package and runs it through the updater's own checks.

## 3.7.0 — Cleaner memory, her own story, and one conversation everywhere (2026-10-10)

- Keep recall inside the selected companion's owner-verified conversations, including
  original messages retained through compaction. Add bounded, topic-based callbacks to
  active facts and recent conversations, with provenance and correction handling.
- Refresh the chat dock across trusted channels without resending a turn or disturbing
  drafts. Search conversations by literal text, date and channel, then open nearby messages.
- Record dated time away with an explanation and editable history. Combine it with weekly
  and learned routines so explained time does not count as silence. A dated plan also
  pauses the closeness contact window; routines do not, so declaring them cannot inflate
  contact or cancel its target.
- Function words such as "with", and everyday words such as "working" and "fun", no
  longer bring up unrelated messages as recall topics.
- One fact said twice stays one fact (#2). A reworded repeat becomes evidence for the
  fact it repeats, and a close one is returned with the fact it matched. Matching
  ignores word endings, grammar and the people's names and weighs rare words more, so
  "would consider opening a nursery" and "is considering opening a nursery" now meet,
  and a detail only one statement capitalises ("IT-support") no longer reads as a
  different name. Batch results now say why a fact was not written, which they never
  did, so a refused fact can be superseded or confirmed as told.
- One day's news no longer stays a fact: a statement that says today, tonight, tomorrow
  or this week leaves the profile after the following day (a week for this week). The
  ledger keeps it, and `lasting` keeps a fact in view. The check-in now asks for lasting
  facts only.
- A statement about the companion's own day, or a technical note citing a file, is no
  longer recorded as a fact about the person; the answer says where it belongs.
- `companion_self.py tidy` plans a one-time tidy of an older ledger -- facts recorded
  more than once, stale day news, quote-style facts to rewrite -- and applies only a
  plan that has been read. The weekly hygiene works through it ten rewrites at a time.
- Resume the onboarding interview after refresh, keeping non-secret answers on this device
  for seven days. Recover interrupted creation by its operation before offering a retry.
  Stage new connection settings privately so creating another companion does not change
  the current companion's accounts or model.
- Export and verify a complete companion recovery bundle, inspect it before restoring to
  new folders, and keep restored schedules and outreach paused. Credentials are opt-in.
- Show unrecorded presence, location, mood and clothing honestly on Home.
- Add isolated multi-day continuity scenarios and compatibility checks against actual Hermes
  plugin discovery, gateway, cron and no-agent maintenance paths.

- Stop inventing signals. With Spotify unconnected the music sensor is silent (it no longer
  makes up a listening mood from the hour, and removes its stale legacy file); the season
  follows her hemisphere from weather latitude or her timezone's coordinates, and is omitted
  near the equator or when unknown; Home shows an unknown meter as a dash, not a resting number.
- One missing-you measure. The raw-hours "feeling the gap" bar is gone; missing you is the
  feelings `longing`, which excludes expected routines. Her usual quiet hours are now learned
  from when messages actually arrive (timestamps only, 28 days, needs 10 active days), so a
  night's sleep is not distance. Entered routines are kept; `learn_rhythm` turns it off.
- AGENTS.md: absence may cool the relationship and she may say she misses the human, but never
  as a demand, accusation or debt.
- Her story and what she can notice (see docs/STORY.md). New `together` sense: the first
  conversation, monthly and day anniversaries, your birthday once told, and recurring traditions
  counted ("the 3rd time"), with no dates file to keep. New `holidays` sense (country from her
  timezone, looked up once, off until switched on). Chat context carries counted observations
  (late nights, much shorter messages than usual, a question left hanging), stated without moods.
- She keeps her own history straight: `companion_canon.py` refuses to contradict what she has
  already said about her past unless she revises or adds knowingly; `companion_places.py` gives her
  home a floor plan and records other places the first time she describes them (readable copy in
  `places.md`). Relationship moments gain evidence and recurrence.
- Warmth and trust now move slowly from days of real two-way conversation and kept requests,
  small and capped, and paused while a rupture is unrepaired.

## 3.6.3 — One model plan, steadier routines, and a companion who keeps the thread (2026-10-09)

- Pick up where you left off: each turn now quotes the last few messages from the
  human's other conversations (another channel, or the same one before the morning's
  fresh start), from the last 36 hours, in a reserve of its own so no other section is
  pushed out. It was a development switch; it is now on by default under Settings →
  Awareness.
- Read web pages on this machine: a kit plugin fetches pages from their own sites and
  turns them into Markdown locally, so no reading service sees what a companion reads.
  It becomes a profile's page reader unless another was chosen, and a failed read is no
  longer passed to Hermes's free online tier. Settings → Awareness switches it; a newly
  installed plugin loads when the gateway restarts.

- Consolidate development on `beta`, stable releases on `main`, and the website on
  `gh-pages`; retain Android wheel downloads through an immutable tag.
- Recover sleep-gate and presence-transition fixes, including private-scene continuity.
- Add a signed-in ChatGPT workload preset; update existing cron jobs and migrate
  legacy provider-pinned script workers. Keep ordered primary/fallback/final routes,
  with a Hermes adapter for pinned cron jobs and live free-model bundle refresh.
- Continue independent projects, interests and fictional friendships during human
  absence. Vary suggestions and preserve project notes; avoid automatic plan abandonment.
- Count trusted owner messages for daily contact and quiet-hours learning. Recognize
  native cron usage logs and show input/output separately without a spending cap.

- Support Hermes store-managed launchers when resetting morning conversations.

- One model plan for every companion: Settings → AI models → Models replaces Overview,
  Models & fallbacks, the ready-made presets, the per-tier form and the jobs page's
  "move every job" card. Conversation, everyday routines, reflection and fallbacks are
  set once and applied to the companions ticked: Hermes's primary and fallbacks, the
  companion's tiers, every routine's pin, and anything (helper tasks such as vision,
  delegated tasks, the cron default, your own jobs) still pointing at an account the
  plan no longer uses. Hermes reads the model on every message, so it lands on the next
  one. Each companion's status says what is off the plan and why.
- Conversations send only the newest continuity snapshot. Hermes replayed every turn's
  snapshot, so in a ten-turn evening three quarters of each request was stale copies;
  the kit now installs a context engine (Hermes's own compressor plus that one change)
  for every companion. Stored history is untouched.
- The chat feed reads only conversation sources instead of paging through scheduled
  runs (0.6 s to 0.02 s per load), and the model page no longer waits up to ten seconds
  for OpenRouter's model list: it answers from the saved list and refreshes behind it.
- Presence: a second real update in the same quarter hour lands (the id now includes
  the state it builds on, so retries still repeat it); a collision names the id to build
  on; a teleport error says what changed and that `transition` explains it, and a
  top-level `reason` counts as the transition; `continue --delay-reason` carries an
  overrunning activity without hand-writing the record.
- Ledgers keep what they are given: an empty batch is "nothing to record", an unknown
  fact category is filed under its obvious match or `other` (with a note), and an
  unknown moment type is kept as a note.
- Scheduled prompts tell the model to run kit commands directly: a scheduled run cannot
  approve `python -c`, `bash -c` or heredoc wrappers, which cost one companion most of
  its pulses in a day, and JSON goes to a fresh file each run.
- The health watch no longer reports a stale state while the pulse or autonomy loop is
  healthy and simply had nothing new to record.

## 3.6.2 — Facts she can actually use, and a calmer pulse (2026-09-30)

- What is known about the human now gets its own room in every turn's context, sized from
  the window (2%, up to 60,000 characters), instead of a 900-character slice that showed
  two facts out of seventy-eight. When everything fits it is shown with its evidence;
  when it does not, as bare statements, so many facts beat two well-documented ones.
- Add fact weight. Core facts (health facts by default; anything via `weigh` or
  `--weight core`) always lead the list and are the last to be cut.
- Fix the profile listing every category backwards, which put `other` first and meant
  `history` facts could never be shown.
- A fact that says nearly what an active one says is no longer written: the answer names
  the existing fact so it can be refined (`supersedes`) or confirmed separate. Different
  names, numbers, negations and symbols are never treated as similar. Reflections set such
  a fact aside for review rather than dropping it.
- The weekly hygiene job now merges duplicate facts, promotes core ones, and writes
  `facts-index.md` next to the ledger.
- A fact that Hermes's USER.md or its overflow archive already says is no longer stored
  in the ledger, matched within a sentence or two so a long entry cannot cover a short
  statement by chance. Passing or unclear things (an illness, a bad week) are steered to
  open loops instead of facts in the reflection prompts.
- The reflection now reasons about each fact against everything known, including Hermes's
  own USER.md notes: it says whether the fact is new, adds evidence to an existing fact,
  replaces one, or is already known. A repeat is kept as another bullet of evidence under
  the fact (newest five stored, two injected, all in the index) instead of a duplicate.
  One-off events are steered to the journal rather than facts; lasting patterns are facts.
- Fix the pulse/autonomy gate opening nearly every tick: the awake fingerprint no longer
  hashes ambient sensor files or re-authored prose in the day plan.

## 3.6.1 — Connected accounts & routing, and a steadier Vault (2026-09-27)

- Add a "Connected accounts & routing" settings panel: every reachable provider (API
  key, OAuth sign-in, or reachable endpoint) alongside the primary model, tier status,
  and how many jobs follow it versus override it, with a "Use everywhere" action that
  points the primary model, both tiers, and every shipped job at one account in a
  single operation.
- Read Hermes's own `auth.json` for OAuth sign-ins, so a freshly connected account
  (Grok, ChatGPT) is reported immediately and marked active, independent of the model
  cache. Add explicit "Connect Grok" / "Connect ChatGPT" sign-in buttons using the
  existing device-code flow as an alternative to the raw Hermes console.
- After a successful OAuth sign-in, offer to use that account for this companion's
  images (only when Hermes reports an image-capable provider for it, with a style
  picker) and then for voice (mapped to the matching voice engine, noting that speech
  needs its own key since sign-in covers chat only), so connecting an account and
  putting it to work no longer take unrelated, undiscoverable steps.
- Add the Vault's Living Archive presentation.
- Fix date/datetime properties not serializing to ISO strings in the Vault link index.
- Fix Windows and macOS portability issues in process, file, and locking behavior
  surfaced by the platform test matrix.

## 3.6.0 — Core cohesion, one chat dock and a linked Vault (2026-09-25)

- Replace the previous conversation stack with one floating desktop/mobile dock using the
  Hermes streaming bridge. Interrupted connections recover through the existing operation,
  without replaying a chat turn. Owner/profile transcript boundaries remain enforced.
- Reduce primary navigation to Home, Journal, Vault, Photos and Settings; retain auxiliary
  routes as accessible subviews. Align dialogs and the dock with light/dark theme tokens.
- Cascade configured worker/chat providers on transient HTTP errors and timeouts, with
  explicit credential isolation and local endpoints. Preserve the single-route dry-run probe.
- Guard OS-specific memory, process, locking and network behavior; fix IPv6 browser URLs
  and report unavailable hardware measurements honestly.
- Format all production Python, document deterministic boundaries and quote-backed memory,
  and consolidate regression coverage into seven fast domain suites.
- Preserve the existing Vault editor and backups while adding the derived note index,
  backlinks, properties, safe embeds and link-aware rename/move. Expanded folders load
  before being shown as empty; failed reads offer retry controls.
- Preserve check-in ownership/fingerprint fixes and dispatcher draining during updates,
  with the correct Hermes root and previously paused schedules left paused.
- Keep existing profiles and vault data unchanged; preserve the Android wheelhouse branch.

## 3.5.0 — Persistent Chat, the Vault editor, and three reported fixes (2026-09-25)

- Activate the earlier persistent conversation interface for the normal installed app,
  including its page, dock and mobile sheet. Version 3.6.0 supersedes that implementation
  with the single streaming dock. The original process supervision limitations are recorded
  below as historical context for 3.5.0.
- Add the Vault editor: a locally bundled CodeMirror 6, Source/Reading/Split modes, note tabs,
  byte-exact per-note backups, autosave with offline/conflict/recovered-draft states, and "save
  a copy" that never overwrites newer typing. No Node or CDN is needed to run it.
- Fix check-ins re-arming themselves (#3). The reflection job's own turn ending was
  indistinguishable from a real conversation ending, so it kept waking itself up after nothing
  had happened. It now only re-arms on an owner-facing session (terminal, Telegram, the app).
- Fix the pulse/autonomy scheduler opening on generated wording alone (#4). Its "has anything
  changed" check hashed free-text scene descriptions, which are reworded every tick even when
  nothing did; it now uses the same code-owned scene-start marker the overnight version already
  used correctly.
- Verified (#2, duplicate memory): the exact-duplicate write-time check and the review queue for
  possible restatements were already shipped and are unchanged; no new duplicate-memory work
  landed this release. A dry-run repair tool for facts duplicated before that protection existed
  is not built.

### Known limits, stated plainly

- **Tool-process containment.** A tool a model turn starts (or a background job it leaves
  running) is supervised by process group, not by a boundary that also catches a process that
  detaches its own session. A prototype using a per-attempt Linux cgroup/systemd scope was built
  and verified to catch that case; it is not shipped in 3.5.0.
- **Compression-lineage reads.** After Hermes compresses a session in place, the read paths
  (history, snapshot, search) do not yet carry original-message identity through the rewrite.
- **Journal/Timeline.** Journal's Day/Reflection archive is complete; Timeline is not yet
  retired (no multi-day stream, scene/place search, or live "now" marker in Journal) and remains
  available alongside it.
- **Vault.** The editor and safe-save are new; backlinks, the note index, wikilink/embed
  resolution, properties, link-aware rename, the command palette and a local graph are not in
  this release.
- **Update path.** The in-app updater does not yet pause a running dispatcher before applying an
  update; see the owner-facing upgrade guide for the manual quiescent-install procedure.

## 3.0.24 — Pronouns, questions asked to you, facts as statements (2026-09-24)

- Use the companion's configured pronouns on Us. `/api/relationship` returns `pronoun_set`; "preferences of her/his/their own" follows it, and singular they is used only for a they/them companion or an unknown set. The test that required neutral copy is replaced by one per pronoun set.
- Author curiosity questions as the companion would ask them. The reflection prompt asks for "you"/"your", and a new question that names the human or says "the human"/"the user" is rejected; he/she/they stay allowed because a question can be about someone else. Stored questions are not rewritten; Talk about this drafts `You had this question for me: "…"` for old and new alike.
- Store reflection facts as propositions. Each fact now carries a `statement` (a concise durable claim wholly supported by the selected quote); the exact quote stays the evidence. Statements shaped like "<human> said/mentioned/told me …" are rejected. A plan saved under the old contract still applies as it was authored.
- Show reflection the facts already known (`existing_facts`, newest first, within 6,000 characters, with a note when older ones are left out) and tell it not to restate them.
- Refuse a fact whose canonical statement (Unicode form, case, whitespace, quote style and punctuation outside words and numbers) matches an active fact, whatever its category, source or evidence: `written: false`, `duplicate_of`. A correction may restate the fact it supersedes; retractions and history are unchanged.
- Add `companion_self.py duplicate-facts`: likely duplicate pairs with ids, categories, statements, similarity and reason, flagging pairs that differ by a number, ordinal or negation. Report only; the ledger is not changed.
- Replace the preview's first-seven-words collapse, which merged facts that only opened alike ("the first spare shed" / "the second spare shed"). A preview row is now hidden only when every content word appears in another fact and nothing differs by a number, ordinal or negation. It is documented as legacy display protection; the library lists every active record.
- Let `tests/test_onboarding_ui.js` run directly (it fetches the catalog keys from Python when the wrapper does not pass them), and run `tests/test_updates_ui.js` from pytest.

## 3.0.23 — Us: threads and repeats (2026-09-23)

- Alternate open questions with carried threads in "Still between you". Questions were listed first, and a profile with 35 open questions showed no carried thread in the first five rows.
- Collapse near-duplicate facts in the memory preview (same first seven words, case and punctuation ignored); the library still lists every record.

## 3.0.22 — Us, tuned on real data (2026-09-23)

- Draw Us without waiting for `/overview` (about 2.7s on a lived-in profile, against 0.1–1.7s for the others) and fill in carried threads when it arrives; a later page render discards a stale fill.
- Let untyped moments lead with their own text. On a real profile 66 of 70 active moments are notes, so the feed repeated "A moment worth keeping" on nearly every row.
- Rank the memory preview before spreading it across categories: verbatim quotes ("… said:"), statements carrying an ISO date, and very long statements rank lower; likes, dislikes, people, places and history rank higher. 58 of 84 real facts were quotes and filled the preview. The library is unchanged.

## 3.0.21 — Us (2026-09-23)

- Merge the Together and Memories pages into one page, Us (internal route `relationship`). Memories is no longer a destination; `knows` in a link, a `#knows` URL or a saved bottom-bar pin resolves to Us before the route is committed, and navigation search for memories, together, feelings or milestones finds it.
- Lead with a hero that says how things feel: the stage name, a sentence chosen by threshold from the existing meters (no model call), and chips for the notable meters only. The progression track has no percentage. Friendship-established, stepped-back and boundary-violation notices stay on the hero. Non-romantic connections show their own stage and no romantic stages.
- Make shared history the body: a Recently feed of shared moments and connection, rupture and repair experiences (corrected experiences and corrections excluded; evidence folded away), then "Things that became ours" with only moments that happened. The earned/unearned milestone grid is removed.
- Show five memories across categories, each opening to its category, why it is remembered, and Mark incorrect (still a superseding correction). The full library keeps search, category filter, paging and correction, in a dialog. The KPI strip is removed, and standing instructions are listed apart from memories.
- Give the companion's own preferences their own read-only section, and combine open questions with carried threads under "Still between you", each with Talk about this: Chat opens with an editable draft (an existing unsent draft is kept) and nothing is sent.
- Keep the exact score, the five meters, pace, temperament, mood, violation count and the paged emotional history under "How things work between you". The page lives in `static/us.js`; `tests/test_us_ui.js` covers it.

## 3.0.20 — A day you can read at a glance (2026-09-23)

- Redraw the companion's day as one component used on Home and on Plans & calendar: a time rail with a card per block, its kind (routine, her idea, seeing someone, promised, weekly), start, end and length, finished blocks dimmed, the current one highlighted with its progress, and a now-line with what she is doing when she is between blocks. Her own intention for the day leads it. Routine "settings" were guidance to the model ("choose a route that fits") and are no longer shown as places.
- Rebuild Plans & calendar: a compact month picker with a dot on days that have something on your list, the chosen day beside it (her day, then your list with one add box and an optional note), and your whole list below as an agenda (overdue, coming up, any time, then done and removed). This replaces the stat strip, the second add form and the "All Scheduled Tasks" panel. Removing an item no longer goes through the long-running operation wrapper, which the drop endpoint never used.
- Home shows the companion's day for today and what is on your list today, in place of a second month grid.
- Rebuild the timeline so photos belong to the scene they were taken in. A scene is one card with its start, its length, mood, place and a strip of its photos; a night's sleep is one card instead of a row per rewrite with a photo wedged between each. Hidden photos say so instead of showing an unexplained grey box.
- Declare the night at a local-model wind-down. The hosted wind-down declared its own sleep window, but the local variant told the model its record was already saved, so nothing declared the night, every overnight photo gate read "awake", and one night produced ten photos of the companion asleep. The wake time is the end of quiet hours, or earlier if tomorrow's plan starts earlier; a night already declared is left alone.
- Offer a clothes-shopping trip among the day's ideas and in the wind-down plan once one is due (every 14 days, with the lifestyle on), with how to record it: the `shop` care action with up to three new pieces, each saying what it covers. Buying clothes was possible but only mentioned in the middle of whatever she was doing, and no companion had ever bought anything.
- Remove "fictional" from activity-idea titles and a persona description that is written into the SOUL.

## 3.0.19 — Varied days, laundry when due, photos that get sent (2026-09-23)

- Put the activity-idea rotation and the people she has not seen lately into every pre-read (`day_ideas`), with how to mark one taken; the wind-down plans tomorrow from `suggest` and `themes`. The rotation was built to stop days collapsing into reading, but only the local-model writer ever asked for it, so every agent run saw the same seven anchors.
- Make laundry need-based: the care state reports LAUNDRY DUE only when clean tops, bottoms, underwear or sleepwear drop below two, and no default daily routine schedules laundry.
- Offer each saved timeline photo for sharing (`share_opportunity`, returned by `save`): photos set to yes, outreach on, adult ratings behind the adult gate, at most two a day. The photo job writes one line in her voice and queues it. Before this, no image had ever entered either companion's outbox.
- Render prompt and hook commands with the app's own venv interpreter (`kit_python`) instead of whichever Python ran repair. A repair from the `companion` launcher wrote the system python3 into every prompt, and image jobs failed with "No module named 'PIL'" until the next repair.

## 3.0.18 — Their day, their words (2026-09-23)

- Center the daily diary on the companion's own day, with the human in it only as part of that day, and an example of the register wanted; facts about the human are filed by the later steps, not written into the diary.
- Set `display.show_reasoning: false` on setup and repair when the profile has not chosen, and strip `<think>`/`<thinking>`/`<reasoning>` blocks from the web chat's final reply as the live stream already did. Hermes's CLI, which the web chat runs, shows reasoning by default; the Telegram gateway already did not.
- On repair, replace hand-made `companion-local-*-preread.py` pre-reads on agent jobs with the kit's pre-read (old files kept in `scripts/legacy-backup/`). They ran the local-model presence writer before the job, so morning and wind-down states were written twice.

## 3.0.17 — A fresh morning, a real diary (2026-09-23)

- Add a nightly rollover job (`companion_rollover.py`, 90 minutes before quiet hours end). This Hermes never starts a session on a clock — `session_reset` is inert — so long chats were compressed again and again until Hermes itself warned that accuracy degrades. The job ends the human's direct-message session (the newest link of its compression chain) through Hermes's own `SessionDB.end_session`; the gateway treats an ended routed session as over and starts a fresh one on the next message. It flags the check-in first, is skipped if the human wrote in the last two hours, never touches group channels or threads, and logs to `companion-life/rollover.jsonl`.
- Rewrite the daily journal instructions as a diary: first person, past tense, no records, sessions, logs, evidence or "recorded". The weekly and monthly reflections and the local-model reflection follow.
- Add one voice rule to every job whose writing the human reads (autonomy, morning, wind-down, window, daily, weekly, monthly): write as yourself; do real work and talk about it plainly; leave your own inner workings out unless asked to work on them. "How things work" says the same for conversation.

## 3.0.16 — Keep the image words in view (2026-09-23)

- Add a test that the words sent to image models stay under the appearance section on the new identity layout, and that they read the appearance text without its heading.

## 3.0.15 — How things work (2026-09-23)

- Add a hidden "How things work" section to the SOUL. 3.0.14 moved operating knowledge out of the identity file and two pieces had nowhere else to live: the tool safety rules (no exposed secrets, no destructive or irreversible changes without asking, reversible steps when unattended) and the image rules for pictures made in a conversation (use the saved workflows, adults only, review before attaching). The per-turn hook does run on Telegram, but it rides on the message and can be trimmed; SOUL.md is the system prompt on every platform. The section also says how the current moment is kept in step with the day, where memory lives, how voice notes are made and that anything unprompted is queued.
- Keep the section current on `companion repair`, preserving anything written between the local-notes markers. The Identity page does not show it and the API will not edit it.

## 3.0.14 — Who they are, and how you meet them (2026-09-23)

- Rebuild the base SOUL as eleven sections, each with a keeper: shared, yours, theirs, fixed. Closeness (five sections), conduct (three), honesty (two) and voice (two) are stated once; commands, image rules and operating instructions are out of the identity file.
- Add `companion_soul.py`: which sections the companion may rewrite, gated on the highest closeness stage reached and days together, with cooldowns, size limits, the human's lock switches, a log of every change with the reason given, and private notes kept outside SOUL.md, read into the conversation and never shown in the app. The weekly and monthly reflections use it.
- State realism once, in a fixed section: the companion is a person with their own life, never describes themselves as an AI, a program or a character, and answers a sincere, serious question honestly in their own voice.
- Rewrite everything the companion reads — the catalogue, relationship descriptions, per-turn rules, job prompts, routine and presence guides — so their life is their own rather than "shared fiction", "imagined episodes" or "the premise", keeping the rules those phrases carried.
- Rebuild setup as a story quiz: a "who are you hoping to meet" step (gender, age band), sixteen personality scenes scored by tally so all twenty personalities are reachable, seven scenes about their world and look, an editable reveal with Shuffle, and a "who keeps what" step that sets locks. Setup accepts catalogue ids, locks and the hope answer.
- Identity page: keeper badges and guidance per section, lock switches, the companion's changes with reasons, private notes as sealed cards; their own words and the fixed section cannot be edited from the app.
- Fix pronouns hardcoded as "she"/"him" in texting styles and hard lines; "__skip__" written into SOUL.md for a skipped answer; siblings, pen pals, housemates and creative partners being asked for a flirtation style; verb agreement for they/them companions; girlfriend/boyfriend by pronoun; an empty pronoun field overriding the chosen one; an undefined border colour in setup.

## 3.0.13 — Levels you are told about (2026-09-23)

- Refuse an outbox `target` that is not a delivery platform. A companion wrote the human's name there, the outbox accepted it, and Hermes refused it at send time ("Unknown or unregistered plugin platform"), so the message was lost. Leaving `target` out still reaches the human on the usual channel; a message already queued with a bad target is withheld without using a slot.
- Keep Hermes's own reason when a send fails instead of only "failed or unconfirmed".
- Announce a change of closeness level the next time the app is opened: a large pop-up for a level never reached before and for a drop, a small note for climbing back to a level reached before. The level a companion was at when this shipped is the baseline, so nothing is announced for it. Nothing is announced while the meters are hidden or progression is off.
- Let closeness accrue past 100 to a ceiling of 120 while Bonded still begins at 90. The extra is reserve that decay has to use up before Bonded is lost. The shown score stays a 0-100 percentage; `points` and `reserve` carry the rest.
- Offer the adult-image choice only once a relationship has reached Bonded: it is hidden in Settings before then and the server refuses to switch it on. A choice made at Bonded is kept if the relationship later dips below it; the picture gate still applies.
- Make the idea-rotation test independent of the temporary folder's name.

## 3.0.12 — What she sends, when she wakes, what she keeps (2026-09-23)

- Deliver the health watch's alert. Kit jobs are created to keep their output local, which Hermes treats as "deliver nowhere", so the watch recorded an alert as sent and then kept quiet about it for six hours while nobody had seen it. It now sends through the companion's own channel, waits out quiet hours, and only counts an alert as given once it was delivered. Looking with `--json` no longer counts as having told anyone.
- Decide what a companion may send in one place. The settings say you are willing; closeness, trust and any step back in the relationship now decide too, for every picture she makes, every review verdict and every delivery. A verdict recorded earlier is checked again when the picture would actually leave, including when pre-delivery review is off.
- Record what each piece of clothing covers (`covers`: top, bottom, full or none). The starter closet states it, new pieces must, and older pieces fall back by category. Socks, shoes, a cardigan or a top on their own no longer count as being dressed, and the camera describes what is really worn.
- Keep a moment she marks private out of the camera, always. What she has on is now read from the outfit rather than stored as if she had asked for privacy, so the two can no longer be confused.
- Add a `setting` field (`private` or `public`) to presence updates. It carries forward while she stays put and must be given again after a move; the rules about what she may wear where read it instead of guessing from the location's words, which counted "Home Depot" as home. The words are used only to ask about a record that contradicts itself.
- Run the morning routine when her declared morning arrives. It looks every quarter hour around the end of quiet hours and a fingerprint lets it run once, at the time she declared at wind-down, or just after quiet hours with no declaration.
- Keep a hook command that already works when `companion repair` runs under a different Python. Hermes records consent against the exact command, so rewriting it to the launcher's system Python withdrew consent and unattended turns ran without continuity.
- Judge the continuity hook by the command actually registered, not by the Python the doctor happens to run under, and treat `hooks_auto_accept` as consent. The doctor called a healthy hook unregistered and unapproved whenever it ran under a different interpreter.
- Let `companion repair` move an existing morning job to the new schedule, and give any existing job the change gate its definition now carries, so installs made before this release get both.
- Queue from `companion_outreach.py send` instead of delivering, and stop teaching a direct send in the prompts. A thought that was both queued and sent arrived twice.
- Stop opening the Closet from switching on the clothing-care routine, and start a newly enabled routine with only the last two days' clothes in the hamper.
- Clear only the conversations a check-in was started for, so one that ends while it runs is still reflected on.
- Record a keepsake as shared only when it was queued; photos set to ask are offered in words.
- Review a picture before claiming the day's message slot, and let a dry run of the dispatcher decide without claiming one.
- Count what is waiting in the outbox for the autonomy fingerprint, not every message ever queued.
- Leave the root companion's own folders off a profile's vault map.
- Teach file-based recording in the per-turn lookup hints, matching the scheduled jobs.

## 3.0.11 — Updates on the phone stay fixed (2026-09-23)

- Keep `hermes update` from trying to build nemo-relay on the phone. 3.0.10 left it out of the first install, but an update resolves Hermes's dependencies again and would have hit the same failure. The installer now writes an override that uv honours, exports it in the shell and in both background services, and installs uv so Hermes updates through it. An update may report one package as missing; that is this package, and the update still completes.
- Remember `ANDROID_API_LEVEL` in the shell profile, so a later update that has to build a Rust package from source does not fail asking for it.
- Apply both on upgrade as well, so a phone that is already installed picks them up by running the installer again.

## 3.0.10 — Phones Hermes does not recognise (2026-09-23)

- Install Hermes on Android without `nemo-relay`. Hermes asks for that package everywhere except Android and recognises Android by the word "android" in the kernel's release string, which older phone kernels do not carry. On those phones pip set out to compile nemo-relay from Rust source and the install ended in "Failed to build nemo-relay" before Tamanitomo was ever downloaded. Hermes runs without it, so the installer now installs Hermes's own dependency list without that one package and then Hermes itself, which is the workaround Hermes suggests for these devices.

## 3.0.9 — Installing again is how you update (2026-09-23)

- Ask what to do when the Linux or Android installer finds Tamanitomo already installed: upgrade, which keeps everything and moves the program to the newest release, or a fresh install, which sets the old program folder aside and installs a clean copy. Before, running the installer again quietly kept the old code, so someone who reinstalled to fix a problem was still running the version that had it. Your companion, your setup answers and your vault are kept either way, and an unattended run always upgrades.
- Install the newest published release rather than whatever is on the main branch, so a new install gets exactly what was released and tested.
- Leave a checkout with its own code changes, or one already past the newest release, exactly as it is, and say so.
- Make the Android `--upgrade` option move to the newest release as well, instead of pulling the main branch.

## 3.0.8 — A budget that counts what it budgets (2026-09-23)

- Stop the doctor reporting every full continuity block as over budget. It was counting the two markers around the block, about seventy-five characters the budget never covered, so a block written exactly to size always read as too large and left the check marked incomplete.

## 3.0.7 — A map of the vault (2026-09-22)

- Give the companion a map of the whole vault at the start of every session: every folder, how many notes it holds, and up to five of the files that say what it is, a folder's README first and then the newest. Before, she only knew the files something else happened to mention, and "is there a note about this" was a guess. `companion_vault_index.py show <folder>` lists any folder in full, with each note's sections.
- Send the map once per session, not once per turn. Hermes replays each turn's injected context with the history, so a map sent every turn would be carried over and over; sent once, it stays in the cached prefix. It is sent again only when compression has summarised it away.
- Size the map from the model's window, up to a tenth of it, set by `vault_index_tokens` (`0` switches it off). A two-thousand-note vault takes about ten thousand tokens. On a tight window the key files per folder shrink before any folder is dropped, and a very small window gets a tree of folder counts, saying so.
- Leave installed tool folders such as `node_modules` off the map, since nobody wrote what is in them.
- Leave other agents' private folders off the map, along with hidden folders and anything named in `vault_index_exclude`.
- Recognise the kit's own Hermes hooks whatever Python the command names. Repair run under a different interpreter used to register the continuity hook a second time, and Hermes then ran both copies, so every turn carried the whole continuity block twice. The doctor now reports a duplicate.
- Raise Hermes's hook output limit so the first turn of a session is not written to disk in place of being read, and have the doctor say when that limit is too low.

## 3.0.6 — One Python on the phone (2026-09-22)

- Require Python 3.11 for every virtualenv on Termux, since the prebuilt Android packages exist for no other version. The installer used to fall back to whatever `python3` was there, pip rejected all eighteen wheels in silence, and the install died compiling Rust with `error running maturin`.
- Install the Termux packages one at a time when installing them together fails. apt is all or nothing, so a single unavailable package had been quietly taking Python 3.11 and the Rust toolchain down with it.
- Rebuild a virtualenv an earlier run left on the wrong Python, rather than reusing it and failing the same way on every attempt; and install Hermes into its virtualenv whenever it is missing, not only when the virtualenv is new.
- Show why the prebuilt packages did not install instead of discarding the output, and when pip does fail, say which Python the virtualenv has, whether Rust is installed and whether `ANDROID_API_LEVEL` is set. That variable is now set from the phone, because maturin will not build for Android without it.
- Stop pip announcing a newer version of itself during install, which read as the error.

## 3.0.5 — Six pages that had stopped being read (2026-09-22)

- Fold Creations into the Vault, which held the same files behind a second door: a Recent view that lists them newest first with a type filter and thumbnails, and a Folders view that is the tree and the reader. The old page laid every file out flat with no hierarchy and grew to a hundred and twenty-four thousand pixels of identical document icons; Recent is five thousand. The old route still answers, so an existing link lands somewhere sensible.
- Give the Memories page the forty preferences she had written about herself, which the server had been sending and no screen had ever shown.
- Join the questions she wants to ask you and the threads she is carrying into one list, instead of asking the same thing twice under two names on two different pages, and leave Plans and calendar to be about time.
- Read a day on the Timeline as a day: her reflection leads it, the scenes follow in order, and the photographs sit inline at the hour they were taken rather than behind a button that says View photo.
- Collapse a scene that was rewritten every few minutes into the span it actually covered, so one morning's shower stops being six identical rows — thirty-eight rows became twenty-six for a single day.
- Page the long lists rather than printing all of them: facts, moments, files and days all arrive in batches now, with what remains offered rather than assumed.
- Photograph the outside of an outfit rather than every layer of it. A record of jeans over briefs handed both to the image model, which drew the briefs riding out of the jeans — in every picture, because she is wearing underwear in every picture. A layer nothing covers is still described.
- Let the picture viewer's top bar float over the photograph without a divider, and stop it crushing the back button on a narrow cover screen.
- Keep bookmark, regenerate and the safety rating on the bar itself and put the rest behind the dots, and let the back arrow be an arrow instead of a button in a circle.

## 3.0.4 — Forwarding, and whose photograph this is (2026-09-22)

- Forward whatever Hermes passes to the functions the streaming bridge wraps, so a chat turn no longer fails with `TypeError: run() got an unexpected keyword argument 'emitter'` on Hermes 0.21.3 while cron jobs carry on working. Reported, diagnosed and fixed by **erohtar** (#1).
- Stop assigning an HTML-escaped URL directly to an image property: the entities stayed literal, `profile` arrived named `amp;profile`, and the photo viewer silently showed nothing for every companion but the first. The access token was being dropped the same way.
- Make the viewer's navigation arrows a hint rather than furniture — no pill, no border, no blur, fading in only when a pointer is near — and remove them entirely where there is no pointer, since swiping is the interaction there.

## 3.0.3 — An empty day is allowed to be empty (2026-09-22)

- Check the session record before writing about the person: `companion_life.py contact --day` reports how many of a day's sessions came from someone actually present rather than from a scheduled job, with their times and titles.
- Require the daily journal to run that check before it attributes a single word, want or feeling to the human, and to say plainly that a day held no exchange when none is recorded.
- Treat a session title as what it is — a summary written afterwards — and never as something the person said.
- Report an unreadable or absent session record as unknown rather than as nobody having been there; the two are not the same and only one is safe to write from.
- Count a dialogue between two companions as what it is, rather than as company.
- Judge a presence record by the moment it describes instead of the moment it is validated, so the same pulse no longer passes before nine in the morning and fails at ten, and a job catching up is not measured against a day it was not writing about.
- Let a browser keep a photograph instead of forbidding it, and answer the revalidation here, so scrolling a gallery stops re-fetching the whole library.
- Track every pointer in the photo viewer, so two fingers pinch to zoom rather than reading as one violent swipe; add pan while zoomed and double tap to zoom where you tapped.
- Move the picture out the way it was pushed and bring the next in from the far side, instead of snapping back and then changing.
- Restore the picture without waiting for an animation frame, which never arrives in a tab that is not being drawn — a swipe before switching away used to leave it invisible.
- Start selecting photographs by holding one, rather than only through a chip among the collection filters.

## 3.0.2 — What was missing, said out loud (2026-09-22)

- Import a workflow from a picture made with custom nodes: read the weights and the sampler's numbers off the field names rather than a handful of stock class names, so a graph from a node pack is no longer called incomplete for being unfamiliar.
- Drop the non-finite numbers ComfyUI stamps on the nodes it saves, which parsed fine and then made the reply unencodable, with an error that named no file.
- Name the node classes and the model files the target ComfyUI does not have, instead of letting the render fail later with an error from deep inside it.
- Read the card's VRAM and say when a model will not fit on it, with what to do about it: the same weights exist quantised. Do not suggest that to someone who already has a quantisation.
- Fetch a civitai.red link from the mirror that answers, since that host refuses an ordinary client and the failure blamed the link.
- Stop a preference save reporting that background jobs could not be updated when the jobs were updated and something unrelated was merely flagged.
- Keep a worker alive when the retry meant to improve its answer is refused, and when a provider replies with no choices at all.
- Scale the token budget for a reasoning model, so a job that thought hard does not return its answer cut in half.
- Find Hermes in a checkout made by `uv`, which writes `.venv` where this looked only for `venv`.
- Retire plan items whose time has passed unrecorded, so a morning walk stops reading as still ahead at four in the afternoon, and carry the reasons a day changed into what she is thinking with.
- Keep the newest few update backups rather than one per update, forever.
- Rebuild an imported workflow out of what it used — its model, its LoRAs at their strengths, its sampler settings — into a lane of this kit's own shape, and offer that beside the graph as detected and a download of the publisher's original file.
- Read the architecture of an imported graph from its own wiring rather than from a filename, and say so plainly when a graph does not declare one instead of guessing.
- Check settings recovered from someone else's image exactly as strictly as typed ones.
- Mark an imported workflow incomplete when the target ComfyUI is missing the nodes it needs, rather than calling it renderable and failing later.
- Stop advising on VRAM for weights that are already installed.
- Carry LoRA activation keywords in a companion's own quality tags, so the trigger a character LoRA needs reaches the prompt on ComfyUI lanes without displacing her written appearance.
- Give `feeling` a prompt box in the workflow template, and read the sampler's conditioning from the end of the chain so a contract that grows cannot orphan its last box.

## 3.0.1 — Reasoning that is actually asked for (2026-09-21)

- Keep `reasoning_effort` when a schema is restated into the prompt; that path had been stripping it from every structured request, so the workers that most need to think were told not to.
- Drop the fields a provider may have objected to only on the retry after it actually objected, which is what that code was written for.
- Treat "the provider does not report reasoning" as its own answer rather than as "it did not reason", and warn only on a reported zero.
- Say on the jobs page when a provider cannot confirm reasoning, so an effort setting that is being sent does not look like one that is being ignored.

## 3.0.0 — One author for a day (2026-09-21)

- Hold each day in one plan with one ordered timeline; two items may not occupy the same hours, and a plan that overlaps itself is refused when written, not only when added to.
- Require anything taking an occupied slot to name what it displaces, and record the displacement and its reason in that day's history. Nothing is deleted; items are marked done, moved or dropped.
- Keep whether an item was promised or merely wanted, and give the promise the slot when a day will not hold both.
- Make presence commitments a channel into that plan rather than a second store of dated plans; leave two clashing promises for the companion to resolve rather than choosing one.
- Migrate `tomorrow.json` and presence commitments into the plan, idempotently, leaving any day already settled by hand alone.
- Read care follow-ups from the loops the companion already records, instead of a file that had never existed for anyone.
- Index each archived memory as it moves, with a backfill for everything archived before, and snapshot a memory file before trimming it.
- Group background jobs by origin — shipped, yours, or not companion work — and within that by what they send; show a 24-hour view of when things run, and disclose jobs that make a second model call.
- Retire nine jobs: eight duplicating shipped machinery, and the present advancer, whose rendering was already done by every presence write.
- Judge whether the present is stale by when a model last confirmed it, not by a file's modification time.
- Stop trusting a provider to enforce a JSON schema it accepts and ignores; state the schema in the prompt and check the shape that comes back.
- Validate a presence record where the model can still be told what was wrong, rather than after the correction loop has ended.
- Sync the directory after an atomic replace, so the rename survives an unclean shutdown.
- Separate your to-do list from things you have told her about, and keep both out of her plan.

## 2.9.1 — Uncapped windows, and the call you could not see (2026-09-21)

- Take the largest window a model is measured at rather than the smallest, so nothing caps the context but an explicit `context_length`.
- Ignore endpoints on the local network when sizing a model reached through a hosted provider; a same-named local model may be a different size entirely.
- Show the second model call a pre-read job makes, and which setting governs it, instead of showing only the job's own model.
- Stop describing an unrecognised job as sending nothing private, which was an assertion about a prompt the app had not read.

## 2.9.0 — People, and where her private life goes (2026-09-21)

- Add a recurring cast of eight fictional friends, each with a rhythm, and offer whoever has not been seen lately alongside the evening's ideas. The field has existed since the beginning and nothing ever filled it.
- Let a companion add people she meets and drop ones she does not want; record who she saw by id, so a gap is a fact rather than something read out of her wording.
- Group background jobs by what they send: never contacts a model, contacts one with nothing private, or sends the companion's inner life or the human's own words. Each group states the risk and the safest choice; each job states what it sends.
- Summarise how many scheduled jobs send private material and to which provider, and stop showing a provider on jobs that never contact one.
- Stop inheriting Hermes' 2,200 and 1,375 character memory limits when a profile's config is silent; a missing setting now means the full allowance.
- Resolve a model's context window by name when the provider has no endpoint address, which had sized a 272,000-token model as 32,000 and starved the memory tier chosen from it.

## 2.8.0 — Something to want, and the model you chose (2026-09-21)

- Add a palette of 84 activity ideas, tagged by season, setting, company, energy and length, as seeds for a day rather than scripts for one.
- Offer a handful each evening, weighted away from what was recently chosen and toward the season and whether the day has room, and deterministic per day so the offer does not reshuffle.
- Let the companion add ideas of her own, which join the palette and are favoured afterwards, and decline ones she never wants offered again.
- Record what she chose by id, so recency never involves reading back what she wrote about it.
- Show the ideas she chose for a day alongside its schedule.
- Resolve a background worker's model from the companion's own `models.<tier>` configuration instead of from whatever endpoint the job was written with.
- Reach providers Hermes holds the session for, through a text bridge, so a worker is no longer limited to endpoints with a URL and a bearer token.

## 2.7.0 — A companion plans her day (2026-09-21)

- Ask the companion at wind-down what she means to do tomorrow: one sentence, a day-shape chosen by name, and the clothes she sets out. Nothing had looked past the end of the day, so she had a rhythm and no intentions.
- Take the day-shape from a field she sets rather than from words found in her sentence. The guess read a refusal as an acceptance, "an interest" as a rest day because the word contains "rest", and a workshop as a shopping trip -- and a shape replaces the whole day, so a wrong one rewrote it.
- Refuse a day-shape the companion does not have, naming the ones she does, instead of storing it and silently ignoring it later.
- Read the stated intention as the object the schema has produced for some time; reading it as text raised as soon as there was anything to plan.
- Choose the clothes laid out for tomorrow by the wardrobe's own category rather than by searching their names for "pyjama" or "sleep".
- Add `companion_life.py themes` and validate `plan-tomorrow --theme` against it.

## 2.6.0 — Her day, and your chosen face (2026-09-21)

- Show the companion's expected day on the calendar: daily anchors, the weekly ones belonging to that weekday, and what she intends instead on a day she has planned. A full imagined week previously showed as an empty month.
- Add `GET /api/schedule`, which answers for any day asked for rather than only for right now.
- Fall back to the companion's chosen visual style for a render's quality, which had no fallback at all; a drawn style sent no style direction and came back photorealistic.
- Keep the two style entries that describe a companion rather than a picture out of image prompts.
- Show the chosen profile photo on the home screen, which had been showing the newest picture in the library instead, and redraw it as soon as one is chosen.
- Never use a blurred or sensitive picture as the home screen face; one was used and blurred in place.
- Work out today in the companion's timezone, so the calendar stops highlighting tomorrow through the evening.

## 2.5.0 — Creations and captures are different things (2026-09-21)

- Render an automatic capture out of sight and hand it straight to the timeline, instead of writing it into Creations and copying what the timeline needed; a moment from the companion's day was being filed as something she made.
- Leave one file per photo, which is what made deleting one work: the duplicate copy was why a deleted picture reappeared.
- Treat another version of an existing moment as part of that moment rather than a new creation.
- Keep a capture held for review in Creations, where it can still be found and decided about.
- Clear renders abandoned partway rather than keeping them in a folder built so that nobody sees them.
- Default a render to a creation, so nothing becomes a capture by omission.

## 2.4.1 — Deleting, and knowing a render is running (2026-09-21)

- Delete every saved copy of a photo rather than whichever one the grouping named first; the other copy survived, so the picture reappeared and delete looked broken while reporting success.
- Leave album copies alone, as the confirmation has always promised, and delete only the album copy when that is the one chosen.
- Apply the same expansion to a batch delete, so a photo shown once is deleted once.
- Queue a regeneration through the operation status toast instead of holding the request open for the length of the render, which is why pressing Generate appeared to do nothing.
- Show a progress wheel in that toast, filled from the render's own step count where the provider reports one and turning where it does not, and report queue position while a job waits its turn.
- Blur the versions in a photo's version strip; they were shown in the clear beneath a blurred picture.
- Send each version's own review with it, so choosing one no longer removes the blur, and treat an unreviewed or newly made version as unreviewed rather than safe.

## 2.4.0 — A day counts for what was in it (2026-09-21)

- Score each day of conversation on its own merits rather than counting any day the human spoke, so closeness reflects what was actually said.
- Weigh how much was said, how many times, and how much of the day it spanned, each capped so no one of them can stand in for a day on its own.
- Ignore a message repeating something already said that day, which is what made the old count farmable.
- Charge for thin contact as well as silence, measured over a fortnight against a par of a real conversation every other day, and never charge for both at once.
- Count days in the human's own timezone, so an evening conversation is one day rather than two half-days.
- Keep the stage timings as they were: friendship in about four days, the deepest stage at about two months of genuine daily conversation.

## 2.3.10 — Pictures stay with their companion (2026-09-21)

- Scope a moment's identifier to the companion, so two companions can no longer produce pictures with the same filename.
- Attach the companion to the variant thumbnail, which was the one media link built without it and could show another companion's picture.
- Honour a seed sent with a regeneration; asking for a new one previously had no effect.
- Store each compiled prompt under its own name, and translate pictures recorded under the previous names.
- Give the wardrobe, lighting and framing one place each instead of repeating them inside the scene.
- Record what is actually being done, and mark a moment as private rather than inferring it from wording.

## 2.3.9 — Prompt details (2026-09-21)

- Store each compiled prompt under its own name; the details pane had been showing the two forms with their titles swapped.
- Translate pictures recorded under the previous names instead of relabelling them, so older pictures read correctly too.
- Show the form that was actually sent, with the other folded away, rather than printing the same scene twice.

## 2.3.8 — Deleting one picture from a moment (2026-09-21)

- Carry a picture's version marker with it when switching between renders of the same moment, so deleting one is no longer refused as a conflict.
- Resolve a deleted picture back to the moment it belongs to, remove just that render, promote another if it was the one on display, and retire the moment only when nothing remains.
- Tidy a record whose file is already gone instead of refusing it.

## 2.3.7 — Wardrobe accuracy and relationship scales (2026-09-21)

- Read a companion's wardrobe state from the record rather than inferring it from activity or location wording, which could contradict what she was recorded wearing.
- Keep picture prompts and their constraints consistent, so a private routine is rendered in keeping with your settings or not captured at all.
- Give non-romantic companions their own closeness scale, and allow any companion to reach the final stage.
- Earn closeness from days that belong to the relationship instead of the whole message history.
- Add a finer control under Companion → Relationship for what a companion may send.
- Judge shower duration by the recorded bathing state rather than by any activity that mentions one.
- Stop the update notice and photo provider picker from crushing their own text, and let picture variants render without holding the page.

## 2.3.6 — Photo fixes, moment variations, and daily routine transitions (2026-09-21)

- Photo fixes: accurately honor wardrobe states and contextual prompt compilation for private routines and bathing, eliminating conflicting outerwear prompts.
- Multi-provider moment variations: retry any captured moment with another configured image provider while keeping the companion's scene, activity, wardrobe, and identity locked.
- Lightbox variant switcher: inspect multiple renders for a single moment and select "Use this photo for this moment" to update primary timeline and gallery cards without modifying profile portraits.
- Dual prompt inspection: view both prose narrative and structured prompts in the photo details viewer.
- Daily routine hygiene: cap shower durations to 40 minutes, track removed clothing items into laundry care, and enforce daytime attire before leaving home.

## 2.3.5 — Overnight sleep cadence and quiet hours separation (2026-09-20)

- Separate sleeping state from quiet-hours outreach rules so scheduled lifecycles remain consistent overnight.
- Gate photographic capture on scene changes rather than time intervals during rest.
- Group daily rhythm settings into companion preferences and reflect commitments on the calendar.

## 2.3.4 — Reliable pulse-to-image handoff (2026-09-19)

- Teach companion pulses the smallest valid recovery when clothing-care timing rules conflict with a full bedtime transition, preventing stale state from needlessly starving image timeline captures.
- Flatten mood and current wants into clean emotional-tone text instead of leaking Python list notation into hosted image prompts.

## 2.3.3 — Simpler companion settings (2026-09-19)

- Move Daily rhythm into the Companion settings group and remove the now-empty Schedule & usage menu.

## 2.3.2 — Hot-fix update completion (2026-09-19)

- Let the rollback installer complete when an installed bootstrap file already exactly matches the verified staged release, while continuing to reject unrelated local edits.

## 2.3.1 — Reliable in-app updates (2026-09-19)

- Keep application-wide update operations visible to the browser while preserving installation and profile isolation.
- Allow a trusted release to adopt files that already exactly match it, so an official update can replace an earlier hot-fix without weakening local-change protection.
- Give the primary update action comfortable line height, spacing and mobile wrapping.

## 2.3.0 — Companion continuity and structured image routing (2026-09-19)

- Add Companion Continuity Settings under Models & providers with live provider/model dropdowns, the full Hermes reasoning-effort range, per-job guidance, bulk routing, failure details, and editable schedules/prompts.
- Migrate recognizable legacy Tamanitomo workers that bypassed Hermes through provider-pinned scripts back to native Hermes agent jobs without changing job IDs, schedules, enabled state, or run history.
- Keep script-only maintenance explicitly model-free while making every model-backed Tamanitomo job configurable through the UI.
- Give hosted image providers a labelled identity, wardrobe, scene, feeling, lighting, camera, and quality brief. Preserve ComfyUI's mapped-node contract: separately mapped parts remain separate, while single-prompt workflows retain their combined diffusion prompt.
- Bundle direct Mistral model and FLUX image-provider plugins, add Mistral model discovery, image-studio setup, and Voxtral voice model selection.
- Add photo multi-select album/delete actions and allow an existing vault image to become the companion's reference portrait.
- Preserve the current provider/model settings when repairing jobs and expose the expanded Hermes reasoning levels from `none` through `ultra`.

## 2.2.3 — Patch notes before updating (2026-09-19)

- Show the latest stable release notes directly in the Updates panel, with the Update button beneath them.
- Send the home-screen update notice to that review screen instead of installing immediately.
- Preserve line breaks, safely escape release text, and keep long notes usable on mobile in a bounded scrolling panel.

## 2.2.2 — Official release updates (2026-09-19)

- Publish a source-only `tamanitomo-release.zip` with an explicit file manifest and SHA-256 checksums for every stable release.
- The in-app update feature uses the latest published stable release for both ZIP and Git installations. It reports unavailable checks, rejects downgrades and missing assets, and verifies the downloaded asset digest when GitHub provides one.
- Dependency failures stop code installation. ZIP installs retain rollback backups and preserve executable permissions; locally edited installations are refused.
- Restart only the current workspace, retain Hermes profiles and private data, and wait for the new server instance before reconnecting.
- Include the onboarding and Termux lifecycle fixes already present on main.

## 2.2.1 — Interactive Onboarding, Intimacy Recalibration & Mobile Hardening (2026-09-17)

- **Interactive First-Visit Onboarding:** Zero-profile detection triggers guided birth wizard (Telegram BotFather/userinfobot guide, Relational vs Worker choice, 8 PMD-style dilemma questions, Sam companion card reveal with in-drawer customizer, and cloud device-code OAuth for xAI Grok and OpenAI Codex).
- **Default Companion Name:** Default companion is now officially **Sam** (gender-neutral).
- **Intimacy Recalibration & Neglect Decay:** Starts at Level 0 (Just Met), Stage 1 Friends floor (25 pts), Stage 2 Chemistry flirting (50 pts, can be lost from >24h neglect), Stage 4 Bonded taking ~2 months of daily interaction.
- **Finish Customizing Banner:** Secondary workspace notification banner and 3-card modal for Spoken Voice (with preview), Photos/Images, and Location/Sensors.
- **Emergency CLI PIN Reset:** `tamanitomo pin [--set PIN | --clear]` to inspect, change, or remove remote access network PIN.
- **Vault Backup & Export:** One-click web download (`/api/vault/export`) and `tamanitomo backup` CLI command.
- **Android & Mobile Hardening:** Battery optimization guidance for Termux, and Wi-Fi to cellular rollover delay/finish hooks for gateway stability.
- **Local LLM Memory Guardrails & On-Device Verification:** Automatic host RAM probing (`get_host_memory`), mobile platform detection (`is_mobile`), 2.8 GB model weight safety limit to prevent Android Low Memory Killer (LMK) crashes, 4,096-token context cap, 4-thread concurrency limits for mobile SoC thermal stability, mobile model recommendations (SmolLM2 1.7B, Qwen 2.5 1.5B, Llama 3.2 1B/3B), and live verified 17.3 t/s on-device inference on Google Pixel 8 Pro (Tensor G3).
- **"Keep It Local" Guided Onboarding:** 100% private on-device brain setup in the first-visit wizard, featuring hardware detection, mobile limitations guidance (RAM limits, battery drain, thermal pacing), 1-click downloading/configuration for mobile and desktop models, and automated companion activation.
- **In-App 1-Click Updates:** Interactive "⚡ Update Now" buttons in Settings and the Home notification banner for zero-terminal upgrades. Automatically fetches and applies verified releases, syncs dependencies, and reboots the workspace service with an automated browser reconnection heartbeat, while explicitly isolating the Hermes engine and leaving companion memories, journals, and vault files untouched.

## 2.2.0 — Initial Release (2026-09-17)

**Name change.** The project is now published as **tamanitomo** (魂の友 — "Soul of a Friend").
All user-facing references to `companion-kit` have been updated: CLI help, version strings,
User-Agent headers, Windows launcher (`tamanitomo.cmd`), git vault identity, setup wizard banner,
CI artifacts, and documentation. Internal script filenames (`companion_*.py`), config files
(`companion.json`), and environment variables (`COMPANION_HOME`) are unchanged in this release to
avoid breaking existing installations. A future compatibility pass will rename them with a
migration script.

## Unreleased — interface overhaul

**Licence.** Relicensed from AGPL-3.0 to PolyForm Noncommercial 1.0.0. Any noncommercial
purpose is permitted; commercial use is not. Fill in the `Required Notice:` line in `LICENSE`
with your name before publishing.

**Theming actually works now.** The stylesheet carried 492 hardcoded colours and 95 hardcoded
`rgba()` values that ignored the seven theme variables entirely, so every theme except the
default rendered partly in the default palette. All of them, plus 113 in inline styles, are now
design tokens, and themes derive the rest with `color-mix()`. Twelve themes (nine dark, three
light), a live accent-colour picker, and a Match-system mode. Appearance is stored per companion
on the server and mirrored to `localStorage`, so a companion looks the same on every device and
the first paint never flashes.

**Navigation.** Phones get a bottom bar instead of a hamburger drawer: four destinations you
choose, with More permanently in the last slot opening a directory of everything, each entry
explained in a line and starrable straight onto the bar. The desktop rail keeps its groups.

**Creating a companion is an interview.** Seven situational questions, one per screen, propose a
personality, a relationship frame, a pace and contact limits, then show every value they chose in
plain language. From there: save, edit, start over, or start over without the questions and fill
the fields in directly. Keyboard-answerable, skippable throughout.

**Fixed while rebuilding it:**
- Creating a companion from the browser always failed. The form submitted `explicit` and
  `relationship_pace`, which `POST /api/profiles` rejects as unknown setup answers. The existing
  test only ever sent a five-key subset, so nothing caught it. `relationship_pace` is now a real
  setup answer and reaches the saved config; `explicit` is no longer sent at all.
- The wizard had two `<select name="boundary">` controls, so the relationship frame chosen on
  step 2 was silently discarded on submit.
- Step 4's frames (`partner`, `crush`, `platonic`) were not real catalog keys, and its
  `explicit = boundary !== 'platonic'` rule set adult themes on frames that forbid them.
- The Profile ID field's `pattern` never validated anything: browsers compile `pattern` with the
  regex `v` flag, where its unescaped `-` is a syntax error.
- `.section-subheading` was used in the markup but never defined in the stylesheet.
- Theme preview swatches were hardcoded and disagreed with the themes they previewed; they now
  read the live token values.
- Identity opened on a configuration warning above the page title. It now opens on a profile
  header — who they are, their personality, your frame, their age and timezone.

**Licensing audit.** Added `THIRD-PARTY-NOTICES.md`. The interface icons derive from Feather
(MIT) and Lucide (ISC) and were shipping without their required notices; both are now reproduced.
Nothing else third-party is redistributed — Hermes (MIT), ComfyUI (GPL-3.0) and Ollama (MIT) are
fetched from their publishers, and release archives stay source-only, which is what keeps the
LGPL-3.0 `pyte` dependency an ordinary library import rather than a redistribution. The Civitai
downloader already read each model's permission flags but never showed them; it now displays
commercial-use, derivative, credit and relicensing terms before a download, marked when restricted.

**Tests.** 760 passing. New coverage for the appearance API, per-profile isolation and validation;
the full creation payload a browser actually sends; unknown-answer rejection; navigation/pin
allowlist parity; and the interview's derivation, checked against the real persona and
relationship-frame catalogs so it can never propose something the backend would refuse.

## 0.9.0-beta.1 — friend deployment beta

- Opening photo details never reveals an NSFW image; reveal is explicit inside the viewer. Unreviewed photos are no longer blurred automatically.
- Add push-to-talk browser voice with profile-owned STT/TTS, visible recording state, cancel, playback controls and bounded temporary audio.
- Add trusted release ZIP staging, managed-file checks, launcher-time updates, runtime locking and rollback copies.
- Add Windows-first setup/feature guide, private distribution plan and source-checked Android WebToApp settings.
- Improve mobile photo details and group update controls outside advanced command-line setup.

## Unreleased — companion editors and media studios

### Contextual feelings

- Browse older relationship experiences and select them for repair or correction, even after they leave the latest 30 records.

- Derive warmth, trust, hurt, irritation and missing-you indicators from expected routines, temperament and evidence-backed relationship experiences, alongside the existing authored mood.
- Carry the same live state into chat and scheduled context; preserve a returning human's preceding gap even when the new message is already saved.
- Add Together controls for overnight/weekly routines, temperament, connection, rupture, repair and correction. Repeated ruptures have stronger effects; repair softens without deleting history; corrections exclude mistaken records.
- Keep experience ledgers companion-private, protect settings with revisions, and make experience retries idempotent. Add a feelings shortcut beneath the companion's name in chat.
- Find the last human contact independently of the recent assistant-message tail, so long runs of updates do not hide it.

### Daily browsing and conversation

- Keep the composer and Send visible in short phone viewports; constrain long moods and names so they do not displace chat controls.
- Fix journal horizontal page overflow and add a collapsible vertical entry picker for narrow screens.
- Stop microphone capture and playback before refreshing Conversation or starting a new chat.

- Keep successful chat notices from covering Send; remove the empty welcome card when sending the first message.
- Resolve older chat media and album-copy references before gallery paging, preserving concealment across duplicates. Skip gallery scans for text-only history.
- Fix the empty Gateway & routine tab and make Gateway settings open its controls directly; add a shortcut from Hermes settings.

- Page through photo archives beyond 1,500 images; search and filter across the scanned collection. Preserve duplicate privacy and album membership, and update ratings across copies even outside the first page.

- Page through journal archives beyond 1,000 entries, search across the scanned archive, and load long entries fully in the reader. Keep the journal paging button reachable alongside the sticky list and report archive scan limits explicitly.
- Page through older conversations and messages using stable cursors, retaining the selected conversation even when it falls outside the latest 100. Loading earlier messages preserves the current scroll position and marks the beginning of the conversation.
- Put Conversation first, retain direct Hermes settings and Jobs & health navigation, and gather secondary destinations under More. Page search recognizes provider and administration terminology.
- Give chat the available window height, format saved messages with the shared escaped Markdown renderer, add date separators, and stop streamed replies pulling readers away from older messages.
- Ignore out-of-order conversation-history responses after another conversation has been selected.
- Group photos by day in a compact grid, move capture diagnostics into a disclosure, and keep journal/photo filters while visiting other pages. Keep the journal's selected entry and provide a sticky reading list on larger screens.

### Reliability and predictable editing

- Make unlimited proactive contact an explicit choice; numeric daily caps start at one, and Replies only is clearly labeled.
- Keep NSFW/unreviewed chat and activity images concealed until revealed, and fix authenticated URLs used for spoken replies and choosing photo references.
- Preserve existing human records when changing sharing, reject conflicting destinations, and apply the same photo validation and background-job synchronization from both preference editors.
- Scope operation results to their originating companion, retain status recovery after connection failures, and avoid blindly resubmitting work with an unknown outcome.
- Protect unsaved notes, documents, profile settings, and preferences with a visible indicator and Stay/Discard controls; recover the composer after failed transcription.
- Version page asset URLs by content so refreshed workspaces do not combine new and cached older scripts.
- Match whole mood words and suppress local negation in the basic wellbeing scorer; remove stale Markdown and JSON indicator snapshots when disabled or empty.

### Day continuity and self-directed images

- Every companion can retain previously / now / next, estimated activity duration and timed commitments in the presence ledger. Chat and scheduled context flag preparation deadlines and plans that will not fit; passing time never completes a promise automatically.
- Model-authored pose, hands, gaze, framing, props, expression and lighting direct images of the saved current moment. Recorded wardrobe and visual identity remain authoritative.
- Skip consecutive unchanged timeline scenes after a successful capture; failed renders remain retryable and unconfirmed carried state cannot trigger a photo.
- Existing histories require no rewrite. Repair updates shared presence guidance and adds the continuity instruction to existing pulse prompts while preserving custom text.

### Media deletion, provenance and pre-delivery review

- Add profile-scoped file deletion with change checks and protection for identity/reference files; preserve independent album copies.
- Show recorded generation sources and keep labels/ratings on album copies.
- Blur NSFW and unreviewed images by default, with per-profile preferences and manual rating controls.
- Review actual image pixels against intent before generation succeeds or the Companion outbox sends; hold mismatches and unavailable reviews, while supporting explicitly requested adult images.

### Guided Comfy workflow creator

- Compose six-section prompt recipes with checkpoint/model, encoder, VAE and LoRA slots, strengths, enable switches and architecture compatibility checks.
- Inspect Civitai versions and download selected SafeTensors/GGUF weights to a local or SSH Comfy host with SHA-256 verification and private API-key storage.
- Derive separate reference-based image-to-image presets from compatible single-sampler workflows.
- Install a reusable prompt-structure skill without overwriting companion-authored guidance.
- Disable supported Comfy API-node/frontend networking and telemetry in managed launches by default.

### Local stack setup and studio provider routing

- Added a host-local Ollama installer with official release SHA-256 verification, safe extraction, startup, streamed model downloads, and per-profile assignment after a real load test.
- Added Qwen3 4B/8B/14B Q4_K_M recommendations with weight sizes and memory guidance. Local assignment removes cloud fallbacks and resets companion job overrides.
- Added timezone dropdowns to onboarding and companion editing; timezone edits also update Hermes configuration.
- Discover configured/available Hermes image providers as named preset drafts, including OAuth; route saved presets through Hermes's plugin-aware dispatcher with a per-request provider selection.
- Added Civitai/Hugging Face model guidance and fixed preset ID creation on HTTP LAN origins.
- Normal browser launcher now supports host and LAN access by default with its access token; explicit reverse-proxy binds remain unchanged.
- Added the local stack guide and boundary tests for downloads, provider dispatch, profile isolation, and timezone synchronization.

### Companion editors and media studios

- Repair adopted identity documents by wrapping existing prose; empty markers no longer hide an authored appearance. Preserve self-authored blocks.
- Pass canonical reference images through saved Hermes image presets.
- Correct Pocket TTS decode-step arguments and enable voice-note conversion for local speech adapters.
- Move workspace renaming into the full companion editor; load current configuration and authored SOUL sections with backups and conflict checks.
- Add Image Studio under Identity: named provider/workflow presets, PlantMilk-style prompt components, per-category defaults, workflow downloads, LoRA controls, and ComfyUI installation on the Hermes host.
- Add Chatterbox, Audio8, Pocket TTS, and Qwen3-TTS through Hermes command providers, with provider-specific controls and independent or inherited companion settings.
- Integrate the complete installed Hermes dashboard and its WebSocket/API surface into settings while retaining native CLI setup.
- Add vault breadcrumbs/back navigation, recoverable trash, and server-enforced read-only protection for critical files.

## 2.2.0-beta.5 — hosted companion workspace

- Add an optional native Hermes streaming bridge and inline vault media in chat.
- Add an activity feed combining latest job results and saved creations.
- Add a persistent backend entry point and documented Authelia/Tailscale deployment.
- Verify signed-out access, admin policy, authenticated browser reads/actions, and native streaming with a local model fixture. All 548 tests pass on Linux.

## 2.2.0-beta.4 — conversation and gateway clarity

- Add a conversation header, collapsible history, remembered thread, saved draft, keyboard sending, and reply status.
- Support workspace display names for all profiles, including the default Hermes home.
- Show gateway checks alongside service controls and explain background independence.
- Validation: all 21 workspace contract tests pass; JavaScript syntax checked.

## 2.2.0-beta.3 — relationship preferences

- Enable the two computed indicators by default, preserving explicit opt-outs.
- Show indicators on Home and Together; move relationship pace and related choices into Preferences only.
- Add a first-install handoff checklist and document Android hosting limits.
- Validation: 543 tests pass on Linux/Python 3.14.

## 2.2.0-beta.2 — companion product interface

- Redesign the local desktop app with grouped navigation, quick page search, responsive layouts, and a content-focused home.
- Add photo browsing by day and collection, full-size viewing, downloads, and album copies for companion-owned images.
- Add a searchable journal reader for dated Lifelog entries and archived journals, and a creations library for writing, images, audio, video, and documents.
- Combine recorded life, photographs, and journal entries in the Timeline. Explain disabled, paused, missing, and failed photo capture states.
- Organize Hermes management and companion preferences into focused panels. Replace duplicate job listings with search, filters, run results, and schedule editing.
- Enforce profile boundaries and secret/symlink exclusions for new content routes; retain raw documents without executing their HTML.

## 2.2.0-beta.1 — companion workspace

- Bootstrap launchers for Windows/Linux, including Python provisioning when needed.
- Existing and kit-managed Hermes environments; explicit per-request profile scope.
- Profile creation/adoption/archive/restore; native-session chat and history.
- Primary/fallback providers, write-only credentials, native setup consoles, advanced config,
  gateway controls, job history/actions, and application of pins to existing jobs.
- Lived-state timeline, relationship preferences/milestones, vault browsing/search/edit/export.
- Private media authentication, cross-origin write protection, optimistic note editing.
- Normalize Hermes's trimmed job prompts when checking fingerprints; keep meaningful user edits protected.
- Reserve memory-omission disclosures when relationship preferences consume context.

This is a private-test beta. Native Windows and live model/day-long acceptance are not implied by unit tests.
See docs/DESKTOP.md for the complete limits and setup steps.

# Changelog

Versions are `companion --version`. Dates are the day the work landed.

## 2.1.0 — 2026-09-10

The first install by someone other than the author, and what it found. Ash, a
cold install on another machine from the release archive against Hermes 0.21.1,
is recorded in `docs/REVIEW.md`.

### Fixed

- **The kit would not run on Python 3.11 at all.** A backslash escape inside a
  nested f-string expression in `companion_wizard.py` is 3.12+ syntax; on the
  3.11 the README promises and CI tests, twenty-four tests errored out on the
  `SyntaxError`. The suite now passes on 3.11 and 3.14, and 3.14 joins the CI matrix. The 3.11 lane
  that should have caught this has existed all along; no run of it has ever been observed.
- **`companion init --home X` was rejected.** `--home` is accepted on either
  side of the subcommand now, which is what everybody tries first.
- **A birthday was computed in the caller's timezone rather than the
  companion's.** A companion whose day had not turned over yet could be told it
  was her birthday, or not told on the day. Her own timezone decides.
- **A likeness stored as a JPEG or WebP was invisible.** `save_reference` wrote
  `reference-portrait.jpg`; everything that looked for it looked only for the
  `.png`. The reference existed and was never passed to a provider. Replacing a
  likeness now also removes the old one, so there is exactly one canonical face.

### Added

- **A photograph can become the appearance section.** Upload a likeness in the
  app, and `companion_vision.py` asks a model to read the face and propose the
  locked `appearance` block, rendered through the same interview fields and the
  same fixed order a typed description uses. It proposes; a person reads it and
  keeps it. Nothing reaches `SOUL.md` without that. This is the only part of the
  kit that calls a model, and the only thing in the app that costs money; it runs
  with `--ignore-rules`, so it is a model looking at a picture rather than the
  companion looking at a picture of herself.
- The app grows `GET/POST/DELETE /api/portrait`, `GET /media/portrait` and
  `POST /api/portrait/describe`; the write still goes through the section editor
  that already existed.
- `hermes -p <profile> chat -q 'hello' --oneshot --accept-hooks` is documented as
  the hook-consent path for an unattended install, in the README, the migration
  steps, doctor and setup's own next steps.
- The README says to probe a model chain rather than pick it from a catalog
  listing, and that a fresh install generates no image until a model-backed job
  has recorded a present.

### Also fixed, found by running that loop against a real model

- **The compiled image prompt carried instructions meant for her.** The
  appearance section ends by telling her how to maintain a wardrobe, with the
  command that does it, and the identity block was handing that to image
  providers as part of her face. The template marks that paragraph as excluded
  from prompts; a SOUL written before the marker is cut at the paragraph holding
  the first inline code span. This predates the vision work and affected every
  companion.
- The vision prompt asks for a complete sentence rather than a fragment, so a
  described face is shaped like a typed one, and it refuses to describe the
  absence of something — "no visible facial hair" is a phrase an image generator
  will draw around.

## 2.0.0 — 2026-09-10

The v2 line, built from the three review rounds recorded in
`notes/companion-kit-*-2026-09-10.md`. Its target: install Hermes,
configure a messaging platform, run one command, meet your companion — and have
that companion stay honest when the model is down.

### Phase 0 — stabilize (2026-09-10)

- Reflections are recorded from one JSON file (`companion_self.py ledger --file`)
  instead of quoted shell arguments. An apostrophe in a remembered sentence no
  longer breaks an unattended daily, weekly or monthly run. A rendered-prompt
  scan in the suite fails if any cron template goes back to quoting prose.
- `companion_prune.py` removes files older than seven days from the only two
  directories that hold disposable work: staged prose and Hermes's capture of
  each job's stdout. Both are resolved from the profile config, never from an
  argument. The weekly hygiene job runs it dry first.
- `companion doctor` reports staging sizes, the episode ledger size, and any job
  running on a model other than the profile default.
- Setup replaces the stock `SOUL.md` that `hermes profile create` writes, after
  backing it up, so a fresh profile no longer keeps Hermes's system prompt in
  place of the companion's identity. A SOUL someone else wrote is still left
  alone, and doctor now says so instead of staying quiet.
- `bin/companion` is a thin entry point; the command lives in `kit/cli/`.
- `companion repair` can re-render installed job prompts from the current
  templates, so a prompt fix reaches companions that already exist. The kit
  records a hash of each prompt it writes and never overwrites one you edited
  without `--prompts force`, which backs your version up first.
- `companion --version`, and this file.
- The questionnaire test no longer touches a real terminal.

### Phase 1 — present, loops, resilience (2026-09-10)

- The presence state gains `wants` and `private_stance`, and `Emotive.md` is
  rendered from it rather than written by hand. One state, one author.
- Open loops become a ledger, each entry carrying a `gentle_use` line saying how
  and when to raise the thing.
- `ActiveContext.md` is assembled by `companion_active.py` from the state, that
  ledger and whatever sensors exist. The model no longer writes it. An absent
  sensor produces no section rather than a claim.
- A no-agent present advancer carries the state forward when no model is
  available, marked `confirmed: false`; the hook says `UNCONFIRMED since HH:MM`.
- The pulse and autonomy loop get an assembled pre-read through `--script`;
  autonomy is gated by `--monitor-script` on a stable fingerprint; both use
  `--continuity`.
- `companion models` chooses per-tier models and reasoning effort and writes up
  to two `fallback_providers` entries into Hermes's config.
- A no-agent health watch, and `companion status`.
- The continuity hook waits at most two seconds on a contended lock.

### Phase 2 — outreach and senses (2026-09-10)

- Nothing sends directly any more. Jobs queue into `companion_outbox.py`; a
  no-agent dispatcher decides what leaves, one message per run, enforcing
  expiry, earliest-send time, the sleep window, per-content permission and the
  daily cap. Expired messages are dropped rather than delivered late.
- Being visibly awake — a message from the human in the last 45 minutes — steps
  past the sleep window without raising the cap.
- Five optional sensors write into `ambient/`: weather, daylight, dates, care
  follow-ups, and the relationship thread. A sensor with nothing to say writes
  nothing and removes its stale file.
- A morning job and a wind-down job on the edges of the sleep window, moving
  with it. Overnight is script-only.
- Adaptive quiet hours, opt-in: evidence only, a fortnight not a night, half an
  hour at a time, never below six hours, mentioned once when it moves.
- Setup asks for a location, which sensors to switch on, and whether unprompted
  photos and voice notes are allowed.

### Phase 3 — agents and memory (2026-09-10)

- Three agent types chosen first at setup — companion, colleague, quiet worker —
  deciding which jobs are installed and what the SOUL says the agent is.
- Memory caps sized at the end of setup from the context window and the rendered
  SOUL, written where Hermes reads them, instead of its 2,200/1,375 defaults.
- The vault becomes a local git repo with a commit job, and `companion restore`
  brings an old version back beside the current file rather than over it.
- Standing instructions and a relationship ledger, both injected every turn.
  Zero-budget sections are now named in the omissions line rather than being
  quietly absent.
- People-sharing setting: one record of the human across agents, or private.
- Missions with exclusive claims and self-releasing stale ones, worked in
  configurable autonomy windows.
- A check-in gated on Hermes's `on_session_end`, reflecting within minutes of a
  conversation rather than at 04:00, and silent otherwise.

### Phase 4 — identity (2026-09-10)

- A birthdate instead of a frozen age. The age is computed at render time and on
  every turn, the appearance paragraph moves with it, and the hook marks the day.
- SOUL.md gains section markers; `companion identity <section> --rerender`
  rebuilds exactly one and verifies every other byte is unchanged.
- The build and the human's boundaries are LOCKED against the companion; the
  self-edit helper refuses a block that restates them.
- Texting style, pet-name mode, a "won't do" list, and a paragraph the human
  writes that the companion cannot edit or argue with.
- Five more relationship frames that are not a romance with the romance removed.
- A durations sensor: "friends for 9 years", counted rather than remembered.

### Phase 5 — media and voice (2026-09-10)

- `companion_portrait.py` compiles the image prompt: locked appearance in a
  fixed order, then the recorded scene, then the style. It refuses when there is
  no state, because a scene invented for the camera is the thing to prevent.
- Timeline retention is a storage budget rather than thirty days. Albums keep
  copies that retention never touches, and take the human's own pictures too.
- Voice notes go through the outbox with the words beside the audio. Cloning
  writes Hermes's own neutts keys and requires saying the recording is yours.

### Phase 6 — the app (2026-09-10)

- `companion app`: one companion on localhost — now, timeline scrubber, loops
  and missions, what she knows, settings, identity, health and token usage.
- Two optional computed bars, written as signals rather than a nag schedule.

### Phase 7 — adoption (2026-09-10)

- `upgrade --soul keep` leaves an existing SOUL byte-for-byte alone.
- Verified on a simulated long-lived agent: memories, session database and vault
  all stay where they are while the machinery is installed around them.

### Phase 8 — docs (2026-09-10)

- `docs/CONCEPTS.md` (why it is shaped this way), `docs/REFERENCE.md` (the full
  command, file and scripting reference) and `docs/TROUBLESHOOTING.md` (organized
  by symptom). The README was rewritten as an explainer and installation guide;
  the reference material it had accreted moved into `docs/REFERENCE.md`, and the
  stale claims in it — six jobs, six relationship frames, thirty-day image
  retention, Hermes's default memory caps — were corrected or removed.
