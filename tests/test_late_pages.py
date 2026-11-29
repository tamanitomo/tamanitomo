"""Late diary pages for days she lived whose page a failed run never wrote, and the
template lines that reach the new commands."""

import datetime as dt
import json
import pathlib

import pytest

import companion_canon as canon
import companion_config as cc
import companion_life as life
import companion_preread as preread
import companion_story as story
import companion_wishes as wishes

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture
def companion(tmp_path):
    c = cc.Companion(
        agent="Nova",
        human="Robin",
        hermes_root=tmp_path / "hermes",
        vault=tmp_path / "vault",
        timezone="UTC",
        soul_in_vault=False,
        birthdate="2001-11-12",
        relationship_started="2026-05-02",
    )
    c.home.mkdir(parents=True)
    c.life.mkdir(parents=True)
    c.soul_dir.mkdir(parents=True, exist_ok=True)
    c.save()
    return c


# --- late pages ---------------------------------------------------------------
def lived(c, day, n=8, asleep=False):
    folder = c.life / "episodes"
    folder.mkdir(exist_ok=True)
    with (folder / f"{day}.jsonl").open("a", encoding="utf-8") as f:
        for i in range(n):
            f.write(
                json.dumps(
                    {
                        "kind": "imagined_episode",
                        "id": f"{day}-{i}",
                        "recorded_at": f"{day}T{10 + i % 10:02d}:00:00+00:00",
                        "state": {"asleep": asleep, "confirmed": True},
                    }
                )
                + "\n"
            )


def test_late_pages_lists_lived_days_without_a_page_oldest_first(companion):
    for d in ("2026-11-15", "2026-11-20", "2026-11-22", "2026-11-25", "2026-11-27"):
        lived(companion, d)
    lived(companion, "2026-11-21", n=3)  # too little on record: not a day to write up
    (companion.soul_dir / "Lifelog.md").write_text(
        "# Lifelog\n\n## 2026-11-20\nA day.\n", encoding="utf-8"
    )
    archive = companion.soul_dir / "continuity" / "archive"
    archive.mkdir(parents=True)
    (archive / "Lifelog-2026-11.md").write_text(
        "## 2026-11-22\nOld page.\n", encoding="utf-8"
    )
    out = life.late_pages(companion, "2026-11-29")
    assert [x["day"] for x in out["late"]] == ["2026-11-15", "2026-11-25"]
    assert out["more"] == 1  # 2026-11-27, next run
    # yesterday is the ordinary run's page, not a late one
    assert "2026-11-28" not in [x["day"] for x in out["late"]]


def test_late_pages_bounded_per_run_and_quiet_when_none(companion):
    for d in ("2026-11-18", "2026-11-19", "2026-11-20"):
        lived(companion, d)
    out = life.late_pages(companion, "2026-11-29")
    assert len(out["late"]) == life.LATE_PER_RUN and out["more"] == 1
    lived(companion, "2026-11-10")  # 19 days back: past the fortnight
    assert "2026-11-10" not in [
        x["day"] for x in life.late_pages(companion, "2026-11-29")["late"]
    ]
    empty = life.late_pages(companion, "2026-12-30")
    assert empty["late"] == [] and "No late pages" in empty["rule"]


def test_a_night_asleep_is_not_a_lived_day(companion):
    lived(companion, "2026-11-24", n=20, asleep=True)
    assert life.late_pages(companion, "2026-11-29")["late"] == []


# --- templates ----------------------------------------------------------------
def test_templates_name_the_new_commands_and_they_resolve(companion):
    import companion_render

    mapping = companion_render.mapping_for(companion)
    for key in ("WISHES_CMD", "CANON_CMD"):
        assert key in mapping
    daily = (ROOT / "kit/templates/cron/daily.md.tmpl").read_text(encoding="utf-8")
    assert "late-pages" in daily and "{{WISHES_CMD}}" in daily
    assert "{{WISHES_CMD}}" in (ROOT / "kit/templates/cron/autonomy.md.tmpl").read_text(
        encoding="utf-8"
    )
    weekly = (ROOT / "kit/templates/cron/weekly.md.tmpl").read_text(encoding="utf-8")
    assert "{{CANON_CMD}}" in weekly and "cover both weeks" in weekly
