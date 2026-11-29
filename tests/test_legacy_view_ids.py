"""An old authored preference is shown as a reason, never with ids a command would take."""

import datetime as dt
import json

import companion_config as cc
import companion_perspectives as perspectives


def test_legacy_preferences_are_not_offered_as_perspective_ids(tmp_path):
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
    (c.life / "preferences.jsonl").write_text(
        json.dumps(
            {
                "kind": "companion_preference",
                "id": "pref-0123abcd",
                "subject": "kites",
                "text": "I like kites in a cold wind.",
                "valence": "like",
                "recorded_at": dt.datetime(
                    2026, 9, 1, tzinfo=dt.timezone.utc
                ).isoformat(),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    text = perspectives.render_current(c)
    assert "kites" in text and "pref-0123abcd" in text
    assert "perspective=pref-0123abcd" not in text
    assert "revision=pref-0123abcd" not in text
