"""The grain under her days: rare seeded moods, a low few days once a month, and how
a session went. Seeded and stable; shown as facts; never in the way of the needs."""

import datetime as dt
import pytest

import companion_arcs
import companion_config as cc
import companion_grain as grain
import companion_needs as needs

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
DAYS = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(400)]


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        quiet_start="23:00",
        quiet_end="07:00",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    return c


@pytest.fixture
def quiet(monkeypatch):
    """No week on record and no storyline: only the seeded part speaks."""
    monkeypatch.setattr(grain, "_home_share", lambda c, now: None)
    monkeypatch.setattr(grain, "_finished", lambda c, day: None)


def test_the_cycle_is_off_unless_switched_on(companion):
    assert not any(grain.dip(companion, d) for d in DAYS)


def test_a_low_few_days_about_every_28(companion):
    companion.mood_cycle = True
    low = [d for d in DAYS if grain.dip(companion, d)]
    starts = [d for d in low if grain.dip(companion, d)["day_of"] == 1]
    assert 13 <= len(starts) <= 15
    gaps = [(b - a).days for a, b in zip(starts, starts[1:])]
    assert all(28 - 4 <= g <= 28 + 4 for g in gaps)
    assert all(grain.dip(companion, d)["of"] in (2, 3) for d in low)
    assert 2 * len(starts) - 3 <= len(low) <= 3 * len(starts) + 3


def test_the_cycle_is_stable_and_differs_by_companion(companion):
    companion.mood_cycle = True
    first = [grain.dip(companion, d) for d in DAYS[:60]]
    assert first == [grain.dip(companion, d) for d in DAYS[:60]]
    other = cc.Companion(**{**companion.__dict__, "agent": "Ottoline Marsh"})
    other.mood_cycle = True
    assert [bool(x) for x in first] != [bool(grain.dip(other, d)) for d in DAYS[:60]]


def test_seeded_moods_at_the_owner_rates(companion, quiet):
    now = NOW
    picks = [grain.undertow(companion, d, now) for d in DAYS]
    high = sum(
        1 for p in picks if p and p[0] in ("giddy", "silly", "dramatic", "grumpy-funny")
    )
    sorts = sum(1 for p in picks if p and p[0] == "out of sorts")
    assert abs(high / len(DAYS) - 1 / 6) < 0.05
    assert abs(sorts / len(DAYS) - 1 / 8) < 0.05
    assert 0.25 < sum(1 for p in picks if p) / len(DAYS) < 0.55


def test_a_cold_or_rough_night_has_no_seeded_mood(companion, quiet):
    assert not any(
        grain.undertow(companion, d, NOW, ["caught a cold"]) for d in DAYS[:200]
    )
    assert not any(
        grain.undertow(companion, d, NOW, ["a rough night"]) for d in DAYS[:200]
    )


def test_a_low_day_keeps_only_moods_that_fit_it(companion, quiet):
    low = {"day_of": 1, "of": 3, "feels": "tired"}
    states = {
        p[0] for p in (grain.undertow(companion, d, NOW, (), low) for d in DAYS) if p
    }
    assert states and states <= grain.FITS_A_LOW_DAY


def test_a_week_indoors_is_restless_on_some_days_not_all(companion, monkeypatch):
    monkeypatch.setattr(grain, "_home_share", lambda c, now: 0.9)
    monkeypatch.setattr(grain, "_finished", lambda c, day: None)
    picks = [grain.undertow(companion, d, NOW) for d in DAYS]
    restless = [p for p in picks if p and p[0] == "restless"]
    assert 0.2 < len(restless) / len(DAYS) < 0.5
    assert "90% of your waking hours" in restless[0][1]


def test_a_finished_storyline_is_proud_then_flat(companion):
    day = dt.date(2026, 12, 1)
    companion_arcs.start(
        companion,
        "Learning the wheel",
        "A pottery course.",
        now=NOW - dt.timedelta(days=20),
    )
    ident = companion_arcs.active(companion)[0]["id"]
    companion_arcs.end(companion, ident, "resolved", "Made a bowl.", day=day)
    assert grain.undertow(companion, day, NOW)[0] == "proud"
    nxt = grain.undertow(companion, day + dt.timedelta(days=1), NOW)
    assert nxt[0] == "flat" and "Learning the wheel" in nxt[1]


def scene(activity, started, **state):
    return {
        "recorded_at": started,
        "state": {"activity": activity, "started_at": started, **state},
    }


def test_sessions_at_the_owner_rates_and_stable_within_a_session(companion):
    starts = [(NOW + dt.timedelta(minutes=37 * i)).isoformat() for i in range(400)]
    rolls = [grain.session(companion, scene("sketching ducks", s)) for s in starts]
    share = lambda o: sum(1 for r in rolls if r["outcome"] == o) / len(
        rolls
    )  # noqa: E731
    assert abs(share("comically badly") - 0.15) < 0.05
    assert abs(share("unusually well") - 0.20) < 0.05
    assert abs(share("ordinary") - 0.55) < 0.06
    again = grain.session(companion, scene("sketching ducks", starts[0]))
    assert again == rolls[0]


def test_upkeep_has_no_session_and_people_make_it_social(companion):
    t = NOW.isoformat()
    assert grain.session(companion, scene("evening shower", t)) is None
    assert grain.session(companion, scene("folding laundry", t)) is None
    assert grain.session(companion, scene("tea on the sofa", t)) is None
    assert grain.session(companion, scene("sketching", t, asleep=True)) is None
    assert (
        grain.session(companion, scene("tea", t, **{"with": ["robin-friend"]}))["kind"]
        == "social"
    )
    assert (
        grain.session(companion, scene("chess club at the hall", t))["kind"] == "social"
    )


def test_the_lines_are_facts_with_nothing_after_them():
    text = "\n".join(
        grain.lines(
            {
                "low_day": {"day_of": 2, "of": 3, "feels": "low-key and grumpy"},
                "undertow": {"state": "giddy", "words": "giddy, for no reason"},
                "session": {"outcome": "comically badly"},
            }
        )
    )
    assert "day 2 of about 3" in text and "Underneath today: giddy" in text
    lowered = text.casefold()
    for word in ("be funny", "quirky", "period", "menstrua", "cycle", "exclamation"):
        assert word not in lowered


def test_grain_off_is_silent(companion, quiet):
    companion.grain = False
    companion.mood_cycle = True
    assert grain.today(companion, DAYS[0], NOW) == {}


def test_a_low_day_costs_energy_and_shows_in_the_needs(companion, monkeypatch):
    companion.mood_cycle = True
    low = {"day_of": 1, "of": 2, "feels": "tired and a bit tender", "started": "x"}
    monkeypatch.setattr(grain, "dip", lambda c, day: low)
    monkeypatch.setattr(grain, "undertow", lambda *a, **k: None)
    monkeypatch.setattr(grain, "session", lambda *a, **k: None)
    state = needs.compute(companion, NOW, stage=2)
    assert state["grain"]["low_day"] == low
    assert "One of your low days" in needs.render(companion, state)
    monkeypatch.setattr(grain, "dip", lambda c, day: None)
    plain = needs.compute(companion, NOW, stage=2)
    assert state["needs"]["energy"]["level"] < plain["needs"]["energy"]["level"]


def test_a_broken_grain_never_costs_the_needs(companion, monkeypatch):
    monkeypatch.setattr(grain, "today", lambda *a, **k: 1 / 0)
    state = needs.compute(companion, NOW, stage=2)
    assert state["grain"] == {}
    monkeypatch.setattr(grain, "lines", lambda *a, **k: 1 / 0)
    needs.render(companion, {**state, "grain": {"undertow": {}}})


def test_config_takes_the_switches_as_booleans_only(companion):
    assert companion.grain is True and companion.mood_cycle is False
    with pytest.raises(ValueError):
        cc.Companion(**{**companion.__dict__, "mood_cycle": "yes"})
