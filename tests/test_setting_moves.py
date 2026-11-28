"""Whether she could be seen is about where she is: a "public" setting stays at the
cafe when she goes home, so a shower at home is not refused as going out undressed."""

import datetime as dt

import pytest

import companion_config as cc
import companion_presence as presence

UTC = dt.timezone.utc
NOON = dt.datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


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
    presence.update_wardrobe(
        c, [{"id": "jeans", "description": "blue jeans", "use": "day"}]
    )
    presence.update(
        c,
        {
            "previous_id": None,
            "outfit": ["jeans"],
            "location": "a cafe downtown",
            "setting": "public",
            "activity": "coffee by the window",
            "mood": "bright",
            "care": [],
            "transition": "",
            "text": "Coffee by the window.",
        },
        NOON,
    )
    return c


def later(minutes):
    return NOON + dt.timedelta(minutes=minutes)


def test_public_stays_at_the_cafe(companion):
    presence.transition_scene(
        companion,
        "home again",
        "walked home",
        "Back in.",
        location="home, in the kitchen",
        now=later(40),
    )
    assert presence.current(companion)["state"].get("setting") != "public"


def test_a_shower_at_home_after_the_cafe(companion):
    presence.transition_scene(
        companion,
        "home again",
        "walked home",
        "Back in.",
        location="home, in the kitchen",
        now=later(40),
    )
    with pytest.raises(ValueError) as refused:
        presence.transition_scene(
            companion,
            "a shower",
            "time to wash",
            "Warm water.",
            location="home, in the bathroom",
            outfit=["bathing"],
            now=later(60),
        )
    assert "before going out" not in str(refused.value)
    assert '"setting": "private"' in str(refused.value)
    presence.transition_scene(
        companion,
        "a shower",
        "time to wash",
        "Warm water.",
        location="home, in the bathroom",
        outfit=["bathing"],
        setting="private",
        now=later(61),
    )
    assert presence.current(companion)["state"]["setting"] == "private"


def test_staying_put_keeps_what_she_said(companion):
    presence.transition_scene(
        companion, "a second coffee", "still here", "Another cup.", now=later(20)
    )
    assert presence.current(companion)["state"]["setting"] == "public"
