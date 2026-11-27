"""The sound around them, from a wearable's microphone level (companion_surroundings, the "surroundings" sense): what a
fresh ambient/around.json says (quiet, some sound, lively, noisy; since when), the line in her context, and that
nothing is said when the sense is off, the reading is stale or the file is malformed.
"""

import datetime as dt
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "kit" / "scripts")]

import companion_config as cc  # noqa: E402
import companion_surroundings as around  # noqa: E402

UTC = dt.timezone.utc


def at(hour, minute=0, day=9):
    return dt.datetime(2026, 9, day, hour, minute, tzinfo=UTC)


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(agent="Nova", human="Robin", hermes_root=tmp_path / "hermes", vault=tmp_path / "vault",
                     timezone="UTC", boundary="next-door", outreach="free", outreach_per_day=5,
                     quiet_start="23:00", quiet_end="08:00", soul_in_vault=False)  # fmt: skip
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.soul_dir.mkdir(parents=True, exist_ok=True)
    c.sensors = ["surroundings"]
    c.save()
    return c


def write(c, checked, state, since=None, raw=None):
    folder = c.soul_dir / "ambient"
    folder.mkdir(parents=True, exist_ok=True)
    row = {
        "checked_at": checked.isoformat(),
        "state": state,
        "lively_pct": 30,
        "floor_db": -58,
        "source": "wearable",
    }
    if since:
        row["since"] = since.isoformat()
    (folder / "around.json").write_text(
        raw if raw is not None else json.dumps(row), encoding="utf-8"
    )


@pytest.mark.parametrize(
    "state, words",
    [
        ("quiet", "It has been quiet around Robin since 14:20"),
        (
            "some sound",
            "There has been some sound around Robin, on and off, since 14:20",
        ),
        (
            "lively",
            "It has been lively around Robin since 14:20: voices, music or a film, people perhaps",
        ),
        (
            "noisy",
            "Robin has been somewhere loud and steady since 14:20: a car, a crowd or a machine",
        ),
    ],
)
def test_each_state_and_since_when(companion, state, words):
    write(companion, at(15, 0), state, since=at(14, 20))
    line, data = around.render(companion, at(15, 5))
    assert line.startswith(words)
    assert (
        "numbers only, nothing was recorded" in line
        and "never assume what it is" in line
    )
    assert data == {"state": state, "since": at(14, 20).isoformat()}


def test_without_since(companion):
    write(companion, at(15, 0), "lively")
    assert "lively around Robin lately" in around.render(companion, at(15, 5))[0]


@pytest.mark.parametrize(
    "checked, now", [(at(14, 30), at(15, 0)), (at(15, 30), at(15, 0))]
)
def test_stale_or_future_says_nothing(companion, checked, now):
    write(companion, checked, "lively", since=at(14, 0))
    assert around.render(companion, now) == ("", {})


@pytest.mark.parametrize("raw", ["not json", "[]", '{"checked_at": "2026-09-09T15:00:00+00:00", "state": "party"}',
                                 '{"checked_at": "soon", "state": "quiet"}'])  # fmt: skip
def test_malformed_says_nothing(companion, raw):
    write(companion, at(15, 0), "quiet", raw=raw)
    assert around.render(companion, at(15, 5)) == ("", {})


def test_sense_off_says_nothing(companion):
    write(companion, at(15, 0), "lively", since=at(14, 20))
    companion.sensors = []
    assert around.render(companion, at(15, 5)) == ("", {})


def test_the_sense_is_known_and_has_its_own_context_section(companion):
    import companion_context as cx
    import companion_sensors as sensors

    assert sensors.REGISTRY["surroundings"]["fn"] == "surroundings"
    write(companion, at(15, 0), "lively", since=at(14, 20))
    sensors.run_one(
        companion, "surroundings", at(15, 5)
    )  # writes surroundings.md/.json beside around.json
    assert (
        json.loads(
            (companion.soul_dir / "ambient" / "around.json").read_text(encoding="utf-8")
        )["state"]
        == "lively"
    )
    out = cx.build(
        companion,
        {"extra": {"user_message": "hey", "platform": "telegram"}},
        now=at(15, 5),
    )
    assert "[Around them] It has been lively around Robin since 14:20" in out
    assert out.count("lively around Robin") == 1
