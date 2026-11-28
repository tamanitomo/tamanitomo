"""Laundry counts clothes, not swimsuits and towels; sleep in a towel is noticed."""

import companion_lifestyle as lifestyle
import companion_presence as presence


CLOSET = [
    {"id": "tee", "category": "day", "covers": "top", "description": "grey tee"},
    {"id": "jeans", "category": "day", "covers": "bottom", "description": "jeans"},
    {
        "id": "beach-towel",
        "category": "day",
        "covers": "full",
        "description": "striped beach towel",
    },
    {
        "id": "red-suit",
        "category": "active",
        "covers": "full",
        "description": "red racing swimsuit",
    },
    {
        "id": "closet-swimwear",
        "category": "active",
        "covers": "full",
        "description": "ribbed two-piece",
    },
    {
        "id": "pool-tee",
        "category": "day",
        "covers": "top",
        "description": "soft tee",
        "use": "after a swim",
    },
]


def test_swimsuits_and_towel_are_not_clean_tops():
    state = {"clothes": {"tee": "dirty", "jeans": "dirty", "pool-tee": "dirty"}}
    text = lifestyle.laundry_status(state, CLOSET)
    assert text.startswith("LAUNDRY DUE")
    assert "tops" in text and "bottoms" in text


def test_a_piece_whose_use_mentions_a_swim_is_still_clothing():
    assert lifestyle.day_wear(CLOSET[-1])
    assert not lifestyle.day_wear(CLOSET[2])
    assert not lifestyle.day_wear(CLOSET[3])
    assert not lifestyle.day_wear(CLOSET[4])


def test_asleep_in_a_towel_in_the_bathroom_is_noted():
    state = {
        "asleep": True,
        "outfit": [{"id": "beach-towel", "description": "striped beach towel"}],
        "room": "Bathroom",
        "location": "home, in the bathroom",
    }
    note = presence.bedtime_heads_up(state, {"state": {"asleep": False}})
    assert "beach-towel" in note and "bathroom" in note


def test_ordinary_bedtime_and_a_continuing_night_say_nothing():
    pjs = {"asleep": True, "outfit": [{"id": "pajamas"}], "room": "Bedroom"}
    assert presence.bedtime_heads_up(pjs, {"state": {"asleep": False}}) == ""
    towel = {"asleep": True, "outfit": [{"id": "towel"}], "room": "Bathroom"}
    assert presence.bedtime_heads_up(towel, {"state": {"asleep": True}}) == ""
    assert presence.bedtime_heads_up({**towel, "asleep": False}) == ""
