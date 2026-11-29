"""Her needs: rest, company, fun and, once close, affection. Natural, not a game."""

import datetime as dt
import json
import pathlib
import sys
from unittest.mock import patch

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit/scripts"))

import companion_config as cc  # noqa: E402
import companion_needs as needs  # noqa: E402
import companion_presence as presence  # noqa: E402
import companion_sleep as sleep  # noqa: E402

UTC = dt.timezone.utc
# Needs began on 2026-10-11; these days come after it.
DAY = dt.datetime(2026, 10, 20, tzinfo=UTC)
ORDINARY = {"day": "2026-10-20", "kind": "ordinary", "roll": 10}


def at(hour, minute=0, day=0):
    return DAY + dt.timedelta(days=day, hours=hour, minutes=minute)


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        boundary="next-door",
        quiet_start="23:00",
        quiet_end="07:00",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    return c


def ordinary_luck():
    return patch.object(needs, "luck", return_value=dict(ORDINARY))


def usual_life():
    """You talked last night; two days ago she went out with friends."""
    from contextlib import ExitStack

    stack = ExitStack()
    stack.enter_context(
        patch.object(needs, "_talk_hours", return_value=[at(20, day=-1)])
    )
    stack.enter_context(
        patch.object(
            needs,
            "_presence_feeds",
            return_value=[(at(19, day=-2), "social"), (at(19, day=-2), "fun")],
        )
    )
    return stack


def night(c, start, end):
    sleep.path(c).write_text(
        json.dumps(
            {
                "from": start.isoformat(),
                "until": end.isoformat(),
                "hours": (end - start).total_seconds() / 3600,
            }
        ),
        encoding="utf-8",
    )


class TestEnergy:
    def test_a_full_night_and_a_long_day(self, companion):
        night(companion, at(23, day=-1), at(7))
        with ordinary_luck():
            morning = needs.compute(companion, at(8), stage=0)["needs"]["energy"]
            late = needs.compute(companion, at(23, 30), stage=0)["needs"]["energy"]
        assert morning["level"] == pytest.approx(0.955)
        assert not morning["low"]
        assert late["low"] and "up since 07:00" in late["why"]

    def test_a_short_night_starts_the_day_lower(self, companion):
        night(companion, at(2), at(7))
        with ordinary_luck():
            energy = needs.compute(companion, at(7, 30), stage=0)["needs"]["energy"]
        assert energy["level"] == pytest.approx(0.625 - 0.0225, abs=1e-3)
        assert energy["why"] == ["a short night (5 hours)"]

    def test_asleep_is_not_tired(self, companion):
        night(companion, at(23, day=-1), at(7))
        with ordinary_luck():
            state = needs.compute(companion, at(3), stage=0)
        assert state["asleep"] and state["needs"]["energy"]["level"] is None
        assert state["wants"] == []

    def test_a_rest_she_records_gives_some_back(self, companion):
        night(companion, at(23, day=-1), at(7))
        with (
            ordinary_luck(),
            patch.object(needs, "_presence_feeds", return_value=[(at(15), "energy")]),
        ):
            rested = needs.compute(companion, at(22), stage=0)["needs"]["energy"]
        assert rested["level"] == pytest.approx(1 - 0.045 * 15 + 0.3)

    def test_an_undeclared_night_is_still_a_night(self, companion):
        with ordinary_luck():
            early = needs.compute(companion, at(6), stage=0)["needs"]["energy"]
            late = needs.compute(companion, at(0, 30), stage=0)["needs"]["energy"]
        # Up at six, seven hours into the quiet hours: slept and woke early.
        assert early["level"] == pytest.approx(7 / 8)
        # Up at half past midnight: staying up, her day goes on.
        assert late["low"] and "up since 07:00" in late["why"]


class TestCompanyFunAffection:
    def test_life_as_usual_is_comfortable(self, companion):
        with ordinary_luck(), usual_life():
            state = needs.compute(companion, at(12), stage=2)
        assert state["needs"]["social"]["level"] > needs.COMFORTABLE
        assert state["wants"] == []

    def test_a_long_dry_spell_runs_low_and_says_why(self, companion):
        with ordinary_luck():
            state = needs.compute(companion, at(12), stage=2)
        assert state["needs"]["social"]["low"]
        assert state["needs"]["social"]["why"] == ["little company for 5 days"]
        assert set(state["wants"]) >= {"company", "some fun", "closeness"}

    def test_never_counted_from_before_needs_began(self, companion):
        first = dt.datetime(2026, 10, 12, 12, tzinfo=UTC)
        with ordinary_luck():
            state = needs.compute(companion, first, stage=2)
        assert state["wants"] == []

    def test_what_she_does_and_your_moments_fill_them(self, companion):
        with (
            ordinary_luck(),
            patch.object(needs, "_presence_feeds", return_value=[(at(10), "fun")]),
            patch.object(needs, "_moments", return_value=[(at(11), 1.0)]),
        ):
            state = needs.compute(companion, at(12), stage=2)["needs"]
        assert state["fun"]["level"] > needs.COMFORTABLE
        assert state["affection"]["level"] > needs.COMFORTABLE

    def test_bad_luck_can_bring_one_low(self, companion):
        unlucky = {
            **ORDINARY,
            "kind": "unlucky",
            "what": "plans fell through",
            "effect": {"fun": -0.35},
        }
        with ordinary_luck(), usual_life():
            usual = needs.compute(companion, at(12), stage=2)["needs"]["fun"]
        with patch.object(needs, "luck", return_value=unlucky), usual_life():
            state = needs.compute(companion, at(12), stage=2)["needs"]["fun"]
        assert state["level"] == pytest.approx(usual["level"] - 0.35, abs=1e-3)
        assert "plans fell through" in state["why"]


class TestWhichNeedsAndWhen:
    def test_they_unlock_with_closeness(self, companion):
        assert needs.unlocked(companion, 0) == ["energy"]
        assert needs.unlocked(companion, 1) == ["energy", "social", "fun"]
        assert needs.unlocked(companion, 2) == ["energy", "social", "fun", "affection"]

    def test_affection_belongs_to_a_romance(self, companion):
        companion.boundary = "best-friend"
        assert "affection" not in needs.unlocked(companion, 4)

    def test_progression_off_has_the_everyday_ones(self, companion):
        companion.relationship_progression = "off"
        assert needs.unlocked(companion, 0) == ["energy", "social", "fun"]


class TestLuck:
    def test_one_day_in_twenty_lucky_five_unlucky(self, companion):
        days = [dt.date(2026, 1, 1) + dt.timedelta(days=n) for n in range(4000)]
        kinds = [needs.luck(companion, day)["kind"] for day in days]
        assert 0.035 < kinds.count("lucky") / len(days) < 0.065
        assert 0.22 < kinds.count("unlucky") / len(days) < 0.28

    def test_the_same_day_always_rolls_the_same(self, companion):
        day = dt.date(2026, 10, 20)
        assert needs.luck(companion, day) == needs.luck(companion, day)

    def test_a_lucky_or_unlucky_day_is_noted_in_its_plan_once(self, companion):
        import companion_plan

        unlucky = {**ORDINARY, "kind": "unlucky", "what": "a lonely day", "roll": 4}
        night(companion, at(23, day=-1), at(7))
        with patch.object(needs, "luck", return_value=unlucky):
            assert needs.log_luck(companion, at(9)) is None  # no plan yet
            companion_plan.settle(companion, DAY.date(), "A slow Tuesday", now=at(8))
            needs.log_luck(companion, at(9))
            needs.log_luck(companion, at(10))
        notes = [
            row["change"]
            for row in companion_plan.read(companion, DAY.date())["history"]
            if row["change"].startswith("luck:")
        ]
        assert notes == ["luck: a lonely day (unlucky, rolled 4 of 20)"]

    def test_an_ordinary_day_writes_nothing(self, companion):
        night(companion, at(23, day=-1), at(7))
        with ordinary_luck():
            assert needs.log_luck(companion, at(9)) is None


class TestLuckThatLasts:
    COLD = {
        "kind": "unlucky",
        "roll": 2,
        "what": "caught a cold",
        "days": 3,
        "effect": {"energy_start": -0.25, "energy_rate": 0.008},
        "means": "a sore throat and a heavy head",
    }

    def rolls(self, sick_on):
        def luck(c, day):
            if day == sick_on:
                return {**self.COLD, "day": day.isoformat()}
            return {"day": day.isoformat(), "kind": "ordinary", "roll": 10}

        return patch.object(needs, "luck", side_effect=luck)

    def test_a_cold_is_still_there_the_next_day_and_gone_after(self, companion):
        sick_on = DAY.date() - dt.timedelta(days=1)
        night(companion, at(23, day=-1), at(7))
        with self.rolls(sick_on):
            state = needs.compute(companion, at(20), stage=0)
            text = needs.render(companion, state)
        assert [r["what"] for r in state["going_on"]] == ["caught a cold"]
        assert "caught a cold" in state["needs"]["energy"]["why"]
        assert (
            "Still going on: caught a cold (since 2026-10-19, day 2 of about 3): "
            "a sore throat and a heavy head." in text
        )
        later = DAY.date() + dt.timedelta(days=2)
        with self.rolls(sick_on):
            assert needs.going_on(companion, later) == []

    def test_the_first_day_says_how_long(self, companion):
        night(companion, at(23, day=-1), at(7))
        with self.rolls(DAY.date()):
            text = needs.render(companion, needs.compute(companion, at(9), stage=0))
        assert (
            "Today's luck: caught a cold (the day's roll, 2 of 20); it will be part"
            in (text)
        )

    def test_every_outcome_is_whole(self):
        for kind, rows in needs.LUCK.items():
            for what, days, effect, means in rows:
                assert what and 1 <= days <= needs.LONGEST
                assert set(effect) <= {"energy_start", "energy_rate", "social", "fun"}
                assert (
                    days == 1 or means
                ), f"{what} lasts but says nothing of what it means"


def plain_rolls(by_day):
    """Patch the seeded roll: {date: unlucky outcome}, every other day ordinary. The
    settled days are forgotten on the way in and out, since they belong to the seed."""
    from contextlib import contextmanager

    names = {row[0]: index for index, row in enumerate(needs.LUCK["unlucky"])}

    def seeded(c, day):
        if day in by_day:
            return "unlucky", 3, names[by_day[day]]
        return "ordinary", 10, None

    @contextmanager
    def rolls():
        needs._SETTLED.clear()
        try:
            with patch.object(needs, "_seeded", side_effect=seeded):
                yield
        finally:
            needs._SETTLED.clear()

    return rolls()


WASHER = "the washing machine broke"
COLD = "caught a cold"
TAP = "the kitchen tap started leaking"


class TestTroubleDoesNotPileUp:
    START = needs.TROUBLE_RULES_FROM + dt.timedelta(days=10)

    def day(self, n):
        return self.START + dt.timedelta(days=n)

    def test_no_new_lasting_trouble_while_one_is_going_on(self, companion):
        with plain_rolls({self.day(0): WASHER, self.day(1): COLD}):
            second = needs.luck(companion, self.day(1))
        assert second["kind"] == "unlucky"
        assert second["what"] != COLD and second["days"] == 1

    def test_the_same_trouble_does_not_come_back_within_three_weeks(self, companion):
        with plain_rolls({self.day(0): WASHER, self.day(5): WASHER}):
            again = needs.luck(companion, self.day(5))
        assert again["kind"] == "unlucky" and again["what"] != WASHER
        with plain_rolls({self.day(0): WASHER, self.day(25): WASHER}):
            assert needs.luck(companion, self.day(25))["what"] == WASHER

    def test_a_stand_in_counts_against_the_days_after_it(self, companion):
        rolls = {self.day(0): WASHER, self.day(4): WASHER, self.day(10): TAP}
        with plain_rolls(rolls):
            assert needs.luck(companion, self.day(4))["what"] == TAP
            assert needs.luck(companion, self.day(10))["what"] != TAP

    def test_days_before_the_rules_keep_the_rolls_they_had(self, companion):
        before = needs.TROUBLE_RULES_FROM - dt.timedelta(days=10)
        later = before + dt.timedelta(days=3)
        with plain_rolls({before: WASHER, later: WASHER}):
            assert needs.luck(companion, later)["what"] == WASHER

    def test_every_lasting_trouble_says_how_it_ends(self):
        for what, days, _, _ in needs.LUCK["unlucky"]:
            assert days == 1 or needs.OVER.get(what), f"{what} never says it is over"


class TestTroubleThatEnds:
    WASHER = {
        "kind": "unlucky",
        "roll": 3,
        "what": WASHER,
        "days": 3,
        "effect": {},
        "means": "laundry means the laundromat or the sink until it is fixed",
    }

    def rolls(self, *broke_on):
        def luck(c, day):
            if day in broke_on:
                return {**self.WASHER, "day": day.isoformat()}
            return {"day": day.isoformat(), "kind": "ordinary", "roll": 10}

        return patch.object(needs, "luck", side_effect=luck)

    def test_put_right_early_is_said_that_day_and_then_it_is_gone(self, companion):
        import companion_plan

        broke = DAY.date() - dt.timedelta(days=1)
        night(companion, at(23, day=-1), at(7))
        companion_plan.settle(companion, DAY.date(), "A slow Tuesday", now=at(8))
        with self.rolls(broke):
            before = needs.render(companion, needs.compute(companion, at(9), stage=0))
            entry = needs.fix(companion, at(10))
            state = needs.compute(companion, at(11), stage=0)
            text = needs.render(companion, state)
            night(companion, at(23), at(7, day=1))
            tomorrow = needs.compute(companion, at(9, day=1), stage=0)
            natural_end = needs.ended(companion, broke + dt.timedelta(days=3))
            with pytest.raises(ValueError, match="Nothing lasting"):
                needs.fix(companion, at(12))
        assert "Still going on: the washing machine broke" in before
        assert entry["day"] == broke.isoformat() and entry["what"] == WASHER
        assert state["going_on"] == []
        assert (
            "Put right today: the washing machine broke (since 2026-10-19): the "
            "washing machine works again, so laundry is back at home." in text
        )
        assert "Still going on" not in text
        assert tomorrow["going_on"] == [] and tomorrow["ended"] == []
        assert natural_end == []
        notes = [
            r["change"] for r in companion_plan.read(companion, DAY.date())["history"]
        ]
        assert "luck: the washing machine broke put right" in notes

    def test_one_that_runs_its_course_says_so_the_day_after(self, companion):
        broke = DAY.date() - dt.timedelta(days=3)
        night(companion, at(23, day=-1), at(7))
        with self.rolls(broke):
            state = needs.compute(companion, at(9), stage=0)
            text = needs.render(companion, state)
            next_day = needs.ended(companion, DAY.date() + dt.timedelta(days=1))
        assert [r["what"] for r in state["ended"]] == [WASHER]
        assert state["going_on"] == []
        assert (
            "Over now: the washing machine broke (since 2026-10-17, about 3 days): "
            "the washing machine works again" in text
        )
        assert next_day == []

    def test_todays_own_trouble_put_right_today_weighs_nothing(self, companion):
        night(companion, at(23, day=-1), at(7))
        with self.rolls(DAY.date()):
            needs.fix(companion, at(15))
            state = needs.compute(companion, at(16), stage=0)
            text = needs.render(companion, state)
        assert state["luck"]["fixed_at"]
        assert "Today's luck" not in text
        assert "Put right today: the washing machine broke" in text

    def test_nothing_to_put_right_and_which_one(self, companion):
        night(companion, at(23, day=-1), at(7))
        with ordinary_luck(), pytest.raises(ValueError, match="Nothing lasting"):
            needs.fix(companion, at(9))
        both = (DAY.date() - dt.timedelta(days=1), DAY.date() - dt.timedelta(days=2))
        with self.rolls(*both):
            with pytest.raises(ValueError, match="say which with --day"):
                needs.fix(companion, at(9))
            entry = needs.fix(companion, at(9), day=both[1].isoformat())
            left = needs.going_on(companion, DAY.date())
        assert entry["day"] == both[1].isoformat()
        assert [r["day"] for r in left] == [both[0].isoformat()]


class TestHerContext:
    def test_nothing_to_say_when_all_is_well(self, companion):
        night(companion, at(23, day=-1), at(7))
        with ordinary_luck(), usual_life():
            state = needs.compute(companion, at(12), stage=2)
        assert needs.render(companion, state) == ""

    def test_a_calling_need_in_her_terms_never_a_number(self, companion):
        with ordinary_luck():
            text = needs.render(companion, needs.compute(companion, at(12), stage=2))
        assert "you would like some company" in text
        assert "never as a demand" in text
        assert '"feeds"' in text
        assert "0." not in text and "%" not in text


class TestHerScheduledRuns:
    """The morning, pulse, autonomy and wind-down read the pre-read, not the chat
    hook, so needs and luck have to be there too."""

    UNLUCKY = {
        **ORDINARY,
        "kind": "unlucky",
        "roll": 4,
        "what": "a rough night",
        "effect": {"energy_start": -0.3},
    }

    def test_the_morning_knows_the_days_luck(self, companion):
        import companion_preread

        night(companion, at(23, day=-1), at(7))
        with patch.object(needs, "luck", return_value=self.UNLUCKY):
            text = companion_preread.preread(companion, at(7, 15))
        assert "[Your needs, yours rather than a score]" in text
        assert "Today's luck: a rough night" in text

    def test_meters_off_means_no_needs(self, companion):
        import companion_preread

        companion.bars = False
        night(companion, at(23, day=-1), at(7))
        with patch.object(needs, "luck", return_value=self.UNLUCKY):
            text = companion_preread.preread(companion, at(7, 15))
        assert "Your needs" not in text and "Today's luck" not in text

    def test_the_jobs_that_choose_are_not_handed_the_closet(self, companion):
        import companion_preread

        night(companion, at(23, day=-1), at(7))
        with patch.object(needs, "luck", return_value=self.UNLUCKY):
            pulse = companion_preread.preread(companion, at(9), job="pulse")
            free = companion_preread.preread(companion, at(9), job="autonomy")
        assert "Today's luck: a rough night" in free
        assert (
            "kept by your day pulse" in free and "kept by your day pulse" not in pulse
        )
        assert companion_preread.ROUTINE_HEADING in pulse
        assert companion_preread.ROUTINE_HEADING not in free
        assert len(free) < len(pulse)

    def test_a_fault_in_her_needs_never_costs_the_run(self, companion):
        import companion_preread

        night(companion, at(23, day=-1), at(7))
        with patch.object(needs, "compute", side_effect=IndexError("boom")):
            text = companion_preread.preread(companion, at(9), job="pulse")
        assert "Your needs" not in text
        assert companion_preread.ROUTINE_HEADING in text


class TestFeedsInPresence:
    def setup(self, companion):
        presence.update_wardrobe(
            companion,
            [{"id": "jeans", "description": "blue jeans", "use": "day"}],
        )

    def state(self, **extra):
        return {
            "previous_id": None,
            "outfit": ["jeans"],
            "location": "a cafe downtown",
            "activity": "coffee with a friend",
            "mood": "bright",
            "care": [],
            "transition": "",
            "text": "Coffee with Mia.",
            **extra,
        }

    def test_she_says_what_an_hour_gave_her(self, companion):
        self.setup(companion)
        presence.update(companion, self.state(feeds=["social", "fun"]), at(10))
        assert presence.current(companion)["state"]["feeds"] == ["fun", "social"]
        found = needs._presence_feeds(companion, at(9), at(11))
        assert sorted(need for _, need in found) == ["fun", "social"]

    def test_only_rest_company_or_fun(self, companion):
        self.setup(companion)
        with pytest.raises(ValueError, match="feeds"):
            presence.update(companion, self.state(feeds=["affection"]), at(10))

    def test_the_short_forms_say_it_too(self, companion):
        self.setup(companion)
        presence.update(companion, self.state(), at(10))
        presence.transition_scene(
            companion,
            "a long swim",
            "walked over to the pool",
            "Laps until my arms ached.",
            location="the pool",
            feeds=["energy", "fun"],
            now=at(11),
        )
        assert presence.current(companion)["state"]["feeds"] == ["energy", "fun"]
        presence.continue_scene(
            companion, "Still floating.", feeds=["energy"], now=at(11, 15)
        )
        assert presence.current(companion)["state"]["feeds"] == ["energy"]
        found = needs._presence_feeds(companion, at(9), at(12))
        assert sorted(need for _, need in found) == ["energy", "energy", "fun"]
        with pytest.raises(ValueError, match="feeds"):
            presence.continue_scene(
                companion, "Still here.", feeds=["affection"], now=at(11, 30)
            )

    def test_the_command_line_takes_feeds(self, companion):
        import subprocess

        self.setup(companion)
        presence.update(companion, self.state(), at(10))
        script = ROOT / "kit/scripts/companion_presence.py"
        base = [sys.executable, str(script), "--home", str(companion.home)]
        done = subprocess.run(
            base
            + ["transition", "--activity", "a long swim", "--reason", "walked over"]
            + ["--text", "Laps.", "--location", "the pool"]
            + ["--feeds", "energy,fun", "--feeds", "social"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert done.returncode == 0, done.stderr
        assert presence.current(companion)["state"]["feeds"] == [
            "energy",
            "fun",
            "social",
        ]
        refused = subprocess.run(
            base + ["continue", "--text", "Still here.", "--feeds", "affection"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert refused.returncode == 1 and "feeds" in refused.stderr


def test_home_shows_needs_in_words_only():
    from tests.test_chat_dock import run_browser_contract

    run_browser_contract(r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('kit/app/static/feelings.js', 'utf8');
vm.runInThisContext(`
const esc=v=>String(v).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
${source.slice(source.indexOf('const NEED_WORDS'), source.indexOf('function feelingMeters'))}
globalThis.needsRow=needsRow;
`);
const calling = needsRow({has: ['energy', 'social', 'fun'], wants: ['rest', 'some fun'], asleep: false,
  luck: {kind: 'unlucky', what: 'a rough night'}, needs: {energy: {level: 0.2}}});
assert.ok(calling.includes('rest, some fun'));
assert.ok(!/\d/.test(calling.replace(/title="[^"]*"/, '')), 'no numbers on the row');
assert.ok(calling.includes('Today: a rough night.'));
assert.ok(needsRow({has: ['energy'], wants: [], asleep: false,
  going_on: [{what: 'caught a cold'}]}).includes('Still: caught a cold.'));
assert.ok(needsRow({has: ['energy'], wants: [], asleep: false}).includes('Nothing pressing'));
assert.ok(needsRow({has: ['energy'], wants: [], asleep: true}).includes('Asleep'));
assert.equal(needsRow({has: []}), '');
assert.equal(needsRow(null), '');
""")


class TestTheSmallLuckTable:
    """From LUCK_RULES_FROM the table is mostly small comic things and kind ones; the
    owner's rates hold, days before keep their rolls, a sad roll spares the days that
    matter, a power cut is not a fortnightly habit, and a chance meeting is with
    someone she knows."""

    def make(self, tmp_path, name):
        c = cc.Companion(
            agent=name,
            human="Robin",
            hermes_root=tmp_path / name / "hermes",
            vault=tmp_path / name / "vault",
            timezone="UTC",
            soul_in_vault=False,
        )
        c.home.mkdir(parents=True)
        c.life.mkdir(parents=True)
        return c

    def days(self, start, count):
        return [start + dt.timedelta(days=n) for n in range(count)]

    def test_days_before_keep_the_old_table(self, tmp_path):
        c = self.make(tmp_path, "Nova")
        old = {what for rows in needs.LUCK.values() for what, *_ in rows}
        for day in self.days(needs.LUCK_RULES_FROM - dt.timedelta(days=90), 90):
            roll = needs.luck(c, day)
            if roll["kind"] != "ordinary":
                assert roll["what"] in old
                if day < needs.TROUBLE_RULES_FROM:
                    kind, _, index = needs._seeded(c, day)
                    assert roll["what"] == needs.LUCK[kind][index][0]

    def test_the_owners_rates_hold(self, tmp_path):
        c = self.make(tmp_path, "Nova")
        rolls = [
            needs.luck(c, d)["kind"] for d in self.days(needs.LUCK_RULES_FROM, 4000)
        ]
        assert abs(rolls.count("lucky") / 4000 - 1 / 20) < 0.015
        assert abs(rolls.count("unlucky") / 4000 - 5 / 20) < 0.025
        small = {what for what, *_ in needs.SMALL_LUCK["unlucky"][9:]}
        assert any(
            needs.luck(c, d).get("what") in small
            for d in self.days(needs.LUCK_RULES_FROM, 200)
        )

    def test_the_days_that_matter_are_spared_a_sad_roll(self, tmp_path):
        tender = [
            dt.date(2026, 12, 24),
            dt.date(2026, 12, 25),
            dt.date(2026, 12, 31),
            dt.date(2027, 1, 1),
        ]
        holiday = dt.date(2027, 7, 5)
        unlucky = 0
        for n in range(150):
            c = self.make(tmp_path, f"Nova{n}")
            (c.home / "state").mkdir()
            (c.home / "state" / "holidays-XX-2027.json").write_text(
                json.dumps([{"date": holiday.isoformat(), "name": "A holiday"}]),
                encoding="utf-8",
            )
            for day in tender + [holiday]:
                roll = needs.luck(c, day)
                if roll["kind"] == "unlucky":
                    unlucky += 1
                    assert roll["what"] not in needs.SPARED, (c.agent, day)
        assert unlucky > 20

    def test_a_power_cut_is_never_within_three_weeks_of_the_last(self, tmp_path):
        for n in range(12):
            c = self.make(tmp_path, f"Nova{n}")
            cuts = [
                d
                for d in self.days(needs.LUCK_RULES_FROM, 730)
                if needs.luck(c, d).get("what") == "the power went out for the evening"
            ]
            assert all(
                (b - a).days >= needs.SAME_TROUBLE_DAYS for a, b in zip(cuts, cuts[1:])
            )

    def test_a_chance_meeting_is_with_someone_she_knows(self, tmp_path):
        import companion_life

        met = []
        for n in range(200):
            c = self.make(tmp_path, f"Nova{n}")
            for day in self.days(needs.LUCK_RULES_FROM, 60):
                kind, _, index = needs._seeded(c, day)
                if (
                    kind == "lucky"
                    and needs.SMALL_LUCK["lucky"][index][0] == needs.RAN_INTO
                ):
                    met.append((c, day))
            if len(met) >= 3:
                break
        assert met
        c, day = met[0]
        assert "ran into" not in needs.luck(c, day)["what"]
        companion_life.add_person(
            c.life, {"name": "Ottoline Marsh", "relation": "friend"}
        )
        assert "ran into" not in needs.luck(c, day)["what"]  # never seen yet
        companion_life.saw_person(c.life, "her-ottoline-marsh", "2026-11-20")
        assert needs.luck(c, day)["what"] == "ran into Ottoline Marsh by chance"
