"""Her people have their own side: they reach out first, cancel now and then, drift
when unfed, and their news is something she may not have passed on yet."""

import datetime as dt
import json

import pytest

import companion_config as cc
import companion_life as life
import companion_preread as preread

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
DAYS = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(400)]


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.save()
    for name, cadence in (("Ottoline", "weekly"), ("Ivo", "fortnightly")):
        life.add_person(c.life, {"name": name, "cadence": cadence})
    return c


def test_reach_outs_at_cadence_rates_one_a_day(companion):
    hits = [life.reach_out(companion.life, d, "s") for d in DAYS]
    today = [h for h in hits if h and h["days_ago"] == 0]
    # weekly 1/5 + fortnightly 1/10, at most one a day: about 28% of days
    assert 0.2 < len(today) / len(DAYS) < 0.36
    names = {h["name"] for h in today}
    assert names == {"Ottoline", "Ivo"}
    assert sum(h["name"] == "Ottoline" for h in today) > sum(
        h["name"] == "Ivo" for h in today
    )


def test_an_answered_reach_out_is_gone_and_unanswered_lapses_after_a_day(companion):
    day = next(
        d
        for d in DAYS
        if (life.reach_out(companion.life, d, "s") or {}).get("days_ago") == 0
    )
    first = life.reach_out(companion.life, day, "s")
    nxt = day + dt.timedelta(days=1)
    later = life.reach_out(companion.life, nxt, "s")
    if later and later["on"] == day.isoformat():
        assert later["days_ago"] == 1
    life.spoke_to(companion.life, [first["id"]], day)
    assert life.reach_out(companion.life, day, "s") is None
    two_on = day + dt.timedelta(days=2)
    late = life.reach_out(companion.life, two_on, "s")
    assert not late or late["on"] != day.isoformat()


def test_a_seeded_stranger_never_reaches_out(companion, monkeypatch):
    monkeypatch.setattr(
        life,
        "cast",
        lambda root: [{"id": "seed", "name": "Seed", "cadence": "weekly"}],
    )
    assert not any(life.reach_out(companion.life, d, "s") for d in DAYS[:100])


def test_a_plan_with_them_sometimes_falls_through(companion):
    (companion.life / "routine.json").write_text(
        json.dumps(
            {
                "kind": "imagined_routine",
                "weekly": [
                    {
                        "id": "tea-otto",
                        "day": "monday",
                        "start": "18:00",
                        "end": "19:00",
                        "activity": "tea with Ottoline",
                        "commitment": True,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    mondays = [d for d in DAYS if d.weekday() == 0]
    off = [d for d in mondays if life.cancelled(companion.life, d, "s")]
    assert 0 < len(off) / len(mondays) < 0.3
    assert not any(
        life.cancelled(companion.life, d, "s") for d in DAYS if d.weekday() == 1
    )


def test_drifting_after_three_of_their_gaps():
    assert life.drifting({"cadence": "weekly", "days_since": 22}, NOW.date())
    assert not life.drifting({"cadence": "weekly", "days_since": 12}, NOW.date())
    assert not life.drifting(
        {"cadence": "monthly", "days_since_contact": 40}, NOW.date()
    )


def test_untold_news_only_in_the_runs_that_choose(companion):
    ident = next(p["id"] for p in life.cast(companion.life) if p["name"] == "Ivo")
    life.add_news(companion.life, ident, "Ivo got the allotment", NOW.date())
    pulse = life.friends_lines(companion, NOW, "pulse", said=[])
    auto = life.friends_lines(companion, NOW, "autonomy", said=[])
    told = life.friends_lines(
        companion, NOW, "autonomy", said=["Ivo got an allotment!"]
    )
    assert not any("not mentioned" in x for x in pulse)
    assert any("Ivo (Ivo got the allotment)" in x for x in auto)
    assert not any("not mentioned" in x for x in told)


def test_friends_block_never_costs_the_preread(companion, monkeypatch):
    monkeypatch.setattr(life, "friends_lines", lambda *a, **k: 1 / 0)
    text = preread.preread(companion, NOW, job="autonomy")
    assert text.startswith("[Pre-read") and "[Local time:" in text
