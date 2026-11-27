"""Which moment each structured box describes when a picture is compiled."""

import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import companion_config as cc
import companion_media as media
import companion_portrait as portrait

RECORDED = {
    "identity": "adult woman, curly grey hair",
    "scene": "repotting a fern at the potting bench",
    "wardrobe": "a navy work apron",
    "feeling": "pleased with the new pot",
    "lighting": "a bare bulb over the potting bench",
    "camera": "low angle from beside the bench",
}
DRAFT = {
    "id": "draft",
    "provider": "comfyui",
    "endpoint": "http://127.0.0.1:8188",
    "parts": {"quality": "best quality"},
    "workflow": {},
    "mappings": {},
}


class CompileTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        self.c = cc.Companion(
            agent="Nova", human="Alex", hermes_root=root / "home", vault=root / "vault"
        )
        self.c.home.mkdir(parents=True, exist_ok=True)
        patcher = patch.object(portrait, "recorded_parts", return_value=dict(RECORDED))
        patcher.start()
        self.addCleanup(patcher.stop)

    def parts(self, overrides=None):
        return media.compile(self.c, overrides=overrides, draft=dict(DRAFT))["parts"]

    def test_a_requested_scene_does_not_inherit_the_recorded_light_framing_or_mood(
        self,
    ):
        parts = self.parts({"scene": "on the back steps at dawn with coffee"})
        self.assertEqual(parts["scene"], "on the back steps at dawn with coffee")
        self.assertEqual(
            [parts.get(k, "") for k in ("lighting", "camera", "feeling")], ["", "", ""]
        )

    def test_she_is_still_wearing_what_she_has_on(self):
        self.assertEqual(
            self.parts({"scene": "on the back steps"})["wardrobe"], "a navy work apron"
        )

    def test_boxes_passed_with_the_scene_fill_their_own_nodes(self):
        parts = self.parts(
            {
                "scene": "on the back steps",
                "lighting": "cool dawn light",
                "camera": "wide shot",
                "wardrobe": "jeans",
            }
        )
        self.assertEqual(
            (parts["lighting"], parts["camera"], parts["wardrobe"]),
            ("cool dawn light", "wide shot", "jeans"),
        )

    def test_without_a_requested_scene_the_recorded_moment_fills_every_box(self):
        parts = self.parts()
        for key in ("scene", "wardrobe", "feeling", "lighting", "camera"):
            self.assertEqual(parts[key], RECORDED[key])

    def test_a_photo_comes_back_with_the_line_that_sends_it(self):
        # Left to write the MEDIA line herself, a companion once sent a path to a
        # file that never existed and the reply arrived as bare alt text.
        made = {"path": "/vault/creations/image-studio/a.png", "file": "a.png"}
        argv = [
            "companion_portrait.py",
            "--home",
            str(self.c.home),
            "generate",
            "--scene",
            "on the back steps",
        ]
        out = io.StringIO()
        with (
            patch.object(sys, "argv", argv),
            patch.object(cc, "load", return_value=self.c),
            patch.object(media, "generate", return_value=dict(made)),
            redirect_stdout(out),
        ):
            portrait.main()
        result = json.loads(out.getvalue())
        self.assertEqual(next(iter(result)), "send")
        self.assertEqual(result["send"], "MEDIA:/vault/creations/image-studio/a.png")
        self.assertEqual(result["path"], made["path"])

    def test_what_she_has_on_beats_the_presets_default_outfit(self):
        # A preset's wardrobe dressed every picture in the same outfit, over the one
        # she had on.
        draft = dict(
            DRAFT, parts={"quality": "best quality", "wardrobe": "grey hoodie"}
        )
        parts = media.compile(
            self.c, overrides={"scene": "on the back steps"}, draft=draft
        )["parts"]
        self.assertEqual(parts["wardrobe"], "a navy work apron")
        with patch.object(
            portrait, "recorded_parts", return_value=dict(RECORDED, wardrobe="")
        ):
            parts = media.compile(
                self.c, overrides={"scene": "on the back steps"}, draft=draft
            )["parts"]
        self.assertEqual(parts["wardrobe"], "grey hoodie")

    def test_an_intimate_render_never_borrows_the_presets_outfit(self):
        # An empty recorded outfit used to take the preset's, so an intimate capture
        # came back in the preset's clothes.
        draft = dict(
            DRAFT,
            parts={"quality": "best quality", "wardrobe": "grey hoodie"},
            mappings={"negative": ["201", "text"]},
            workflow={"201": {"inputs": {"text": ""}}},
        )
        with (
            patch.object(
                portrait, "recorded_parts", return_value=dict(RECORDED, wardrobe="")
            ),
            patch.object(media, "intimacy_gate", return_value=(True, [])),
        ):
            parts = media.compile(self.c, draft=draft, intimate=True)["parts"]
        self.assertEqual(parts["wardrobe"], "")

    def test_an_intimate_render_takes_the_intimate_route_and_an_everyday_one_does_not(
        self,
    ):
        everyday = dict(DRAFT, id="everyday", category="anime")
        close = dict(DRAFT, id="close", category="realistic", mappings={"negative": ["201", "text"]},
                     workflow={"201": {"inputs": {"text": ""}}})  # fmt: skip
        (self.c.home / media.CONFIG).write_text(
            json.dumps({"version": 1, "presets": [everyday, close], "default_preset": "everyday",
                        "routes": {"portrait": "everyday", "intimate": "close"}}),
            encoding="utf-8",
        )  # fmt: skip
        self.assertEqual(
            media.compile(self.c, category="portrait")["preset"]["id"], "everyday"
        )
        with patch.object(media, "intimacy_gate", return_value=(True, [])):
            chosen = media.compile(self.c, category="portrait", intimate=True)[
                "preset"
            ]["id"]
        self.assertEqual(chosen, "close")

    def test_the_intimate_route_must_name_a_saved_preset(self):
        hosted = {"id": "everyday", "name": "Everyday", "category": "anime", "provider": "hermes",
                  "hermes_provider": "openai-codex", "parts": {}}  # fmt: skip
        saved = {"version": 1, "presets": [hosted]}
        media.validate(
            {**saved, "routes": {"intimate": "everyday"}}
        )  # a saved one: fine
        with self.assertRaisesRegex(ValueError, "routes must reference saved presets"):
            media.validate({**saved, "routes": {"intimate": "nobody"}})

    def test_a_preset_nobody_saved_is_named_with_the_ones_that_were(self):
        (self.c.home / media.CONFIG).write_text(
            json.dumps({"version": 1, "presets": [dict(DRAFT, id="studio")]}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            ValueError, r"no image preset called 'nightlight'.*studio"
        ):
            media.compile(self.c, "nightlight")

    def test_modesty_words_sort_into_the_bucket_she_may_set_aside(self):
        always, modesty = media.sort_negative(
            "blurry, child, nude, cleavage, provocative pose"
        )
        self.assertEqual(always, "blurry")
        self.assertEqual(modesty, "nude, cleavage, provocative pose")


SHOWERING = {"state": {"activity": "taking a shower", "outfit": [{"id": "bathing"}]}}
TOWEL = {
    "state": {
        "activity": "drying off",
        "outfit": [{"id": "towel", "description": "wrapped in a bath towel"}],
    }
}
DRESSED = {
    "state": {"activity": "reading", "outfit": [{"id": "x", "description": "jeans"}]}
}
NOT_YET = (False, "you are not there with Alex yet")


class UndressedPhotoTests(unittest.TestCase):
    """Asked for a photo while the record says she is undressed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        self.c = cc.Companion(
            agent="Nova", human="Alex", hermes_root=root / "home", vault=root / "vault"
        )
        self.c.home.mkdir(parents=True, exist_ok=True)

    def run_generate(self, *flags, now=SHOWERING, allowed=NOT_YET):
        import companion_presence as presence

        argv = [
            "companion_portrait.py",
            "--home",
            str(self.c.home),
            "generate",
            "--scene",
            "after a shower",
            *flags,
        ]
        made = {"path": "/vault/a.png", "file": "a.png"}
        with (
            patch.object(sys, "argv", argv),
            patch.object(cc, "load", return_value=self.c),
            patch.object(presence, "current", return_value=now),
            patch.object(presence, "wardrobe", return_value={"items": []}),
            patch.object(
                portrait,
                "undressed_render_allowed",
                **(
                    {"side_effect": allowed}
                    if callable(allowed)
                    else {"return_value": allowed}
                ),
            ),
            patch.object(media, "generate", return_value=made) as generate,
            redirect_stdout(io.StringIO()),
        ):
            portrait.main()
        return generate.call_args

    def test_not_yet_is_said_rather_than_painted_over_with_clothes(self):
        with self.assertRaisesRegex(
            ValueError,
            "in the bath or shower.*not a photo you are ready to send Alex: you are not there with Alex yet",
        ):
            self.run_generate()

    def test_the_refusal_is_hers_to_say_never_a_setting(self):
        with self.assertRaisesRegex(
            ValueError, "never explain it as a setting, a filter or a model"
        ):
            self.run_generate()

    def test_it_offers_only_what_she_could_really_send(self):
        with self.assertRaisesRegex(ValueError, "one once you are dressed"):
            self.run_generate()
        towel_only = lambda c, kind=None: (True, "") if kind == "towel" else NOT_YET
        with self.assertRaisesRegex(
            ValueError, "one wrapped in a towel once you are out.*promise"
        ):
            self.run_generate(allowed=towel_only)

    def test_once_it_is_hers_to_choose_the_refusal_names_how(self):
        with self.assertRaisesRegex(ValueError, "--intimate"):
            self.run_generate(allowed=(True, ""))

    def test_a_towel_she_is_ready_to_send_is_photographed_as_it_is(self):
        towel_only = lambda c, kind=None: (True, "") if kind == "towel" else NOT_YET
        call = self.run_generate(now=TOWEL, allowed=towel_only)
        self.assertFalse(call.kwargs["intimate"])

    def test_a_towel_she_is_not_ready_to_send_is_refused(self):
        with self.assertRaisesRegex(
            ValueError, "in a towel right now.*not a photo you are ready to send"
        ):
            self.run_generate(now=TOWEL)

    def test_a_photo_cannot_dress_her_in_something_she_does_not_have_on(self):
        # A flag that dressed her for the picture could show a dress she does not have on.
        with self.assertRaisesRegex(
            ValueError, "A photo shows what you have on: jeans.*change first"
        ):
            self.run_generate("--wardrobe", "the white dress", now=DRESSED)
        with self.assertRaisesRegex(
            ValueError, "what you have on: in the bath or shower"
        ):
            self.run_generate("--wardrobe", "a striped beach towel")

    def test_with_nothing_recorded_the_wardrobe_still_describes_her(self):
        call = self.run_generate("--wardrobe", "a yellow raincoat", now=None)
        self.assertEqual(call.args[3]["wardrobe"], "a yellow raincoat")

    def test_an_intimate_photo_she_chose_has_no_wardrobe_box(self):
        call = self.run_generate("--intimate", allowed=(True, ""))
        self.assertTrue(call.kwargs["intimate"])
        self.assertEqual(call.args[3]["wardrobe"], "")

    def test_an_intimate_photo_is_refused_before_anything_renders_when_not_allowed(
        self,
    ):
        with self.assertRaisesRegex(
            ValueError, "not a photo you are ready to send Alex"
        ):
            self.run_generate("--intimate", now=DRESSED)

    def test_no_record_at_all_is_not_undressed(self):
        call = self.run_generate(now=None)
        self.assertFalse(call.kwargs["intimate"])


if __name__ == "__main__":
    unittest.main()


class WaitingRenderTests(unittest.TestCase):
    """A render someone is waiting for (an intimate one, mid-exchange) says so to ComfyUI in extra_data, so a switch
    in front of several machines can keep it off the slowest; an everyday one is a plain prompt.
    """

    def test_an_everyday_render_is_a_plain_prompt(self):
        self.assertEqual(
            media.prompt_payload({"1": {}}, "c1"),
            {"prompt": {"1": {}}, "client_id": "c1"},
        )

    def test_a_waited_for_render_says_so(self):
        body = media.prompt_payload({"1": {}}, "c1", waiting=True)
        self.assertEqual(body["extra_data"], {"tamanitomo": {"waiting": True}})
        self.assertEqual((body["prompt"], body["client_id"]), ({"1": {}}, "c1"))
