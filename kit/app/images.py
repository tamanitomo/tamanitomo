"""Image studio HTTP boundary; the generation recipe also runs outside the app."""

import copy
import json
import os
from pathlib import Path
import subprocess
import time
import sys
import uuid
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
import companion_media as media
import companion_portrait as portrait


def register(app, select, load):
    from .workflows import register as register_workflows

    register_workflows(app, select, load)

    def operation(label, fn):
        rt, p = select()
        c = load()
        return app.state.operations.submit(
            str(rt.root), label, lambda report: fn(rt, c, report), profile=p
        )

    @app.get("/api/images")
    def settings():
        c = load()
        data = media.load(c)
        warning = ""
        try:
            connected = media.discovered_presets(c)
        except Exception as exc:
            connected = []
            warning = str(exc)
        # Offer connected providers as editable drafts; GET never writes profile files.
        pinned = {
            p.get("hermes_provider")
            for p in data["presets"]
            if p.get("provider") == "hermes"
        }
        for preset in connected:
            if preset["hermes_provider"] not in pinned and preset["id"] not in {
                p["id"] for p in data["presets"]
            }:
                data["presets"].append(preset)
                if preset["active"] and not data.get("default_preset"):
                    data["default_preset"] = preset["id"]
        import companion_identity as identity

        soul = (
            identity.sections(c.soul.read_text(encoding="utf-8"))
            .get("appearance", {})
            .get("body", "")
            if c.soul.exists()
            else ""
        )
        scene, _ = portrait.scene_block(c)
        import companion_config as cc

        root_settings = media.load(cc.load(c.hermes_root))
        return {
            "connected_providers": connected,
            "provider_warning": warning,
            "settings": data,
            "effective": media.effective(c),
            "installation_presets": root_settings.get("presets", []),
            "revision": media.revision(c),
            "identity": portrait.identity_block(c),
            "appearance": soul or portrait.identity_block(c, use_override=False),
            "scene": scene,
            "categories": media.CATEGORIES,
            "routes": media.ROUTES,
            "parts": media.PARTS,
            "safety_floor": list(media.SAFETY_FLOOR),
        }

    @app.post("/api/images")
    def save(payload: dict):
        try:
            media.save(load(), payload.get("settings"), payload.get("revision"))
        except FileExistsError as exc:
            raise HTTPException(409, str(exc))
        return {"saved": True, "revision": media.revision(load())}

    @app.get("/api/images/template")
    def template():
        return JSONResponse(
            media.template(),
            headers={
                "Content-Disposition": 'attachment; filename="comfy-plantmilk-template.json"'
            },
        )

    @app.get("/api/images/companion-parts")
    def companion_parts():
        """What the companion is, and what they are doing, box by box.

        The same blocks the scheduled captures use, so a workflow filled from
        here matches what the companion sends unprompted. Identity is the saved
        image block when there is one, which is what keeps a likeness the same
        from one picture to the next.
        """
        import companion_portrait as portrait
        import companion_image_identity as block

        c = load()
        parts = portrait.prompt_parts(c)
        return {**parts, "identity_saved": block.state(c)["saved"]}

    @app.post("/api/images/prompt")
    def prompt(payload: dict):
        return media.compile(
            load(),
            payload.get("preset", ""),
            payload.get("category", "portrait"),
            payload.get("parts"),
        )

    FORBIDDEN_NSFW_TERMS = {
        "nude",
        "naked",
        "nsfw",
        "erotic",
        "undressed",
        "lingerie",
        "nipple",
        "explicit",
        "sex",
        "pussy",
        "penis",
        "breasts",
        "boobs",
        "orgasm",
        "porn",
    }

    @app.post("/api/images/generate")
    def generate(payload: dict):
        parts = payload.get("parts") or {}
        combined = " ".join(str(v) for v in parts.values()).lower()
        if any(term in combined for term in FORBIDDEN_NSFW_TERMS):
            raise HTTPException(
                400,
                "Manual generation of intimate/NSFW media of your companion without their agency and consent is strictly disallowed.",
            )

        def run(rt, c, report):
            result = media.generate(
                c,
                payload.get("preset", ""),
                payload.get("category", "portrait"),
                payload.get("parts"),
                report,
                allow_nsfw=False,
                draft=payload.get("draft"),
            )
            return {
                **result,
                "image": "/api/images/file?name=" + result["file"],
                "note": "Image saved to Creations / image-studio.",
            }

        return operation("Generate image", run)

    @app.get("/api/images/file")
    def file(name: str):
        if Path(name).name != name or Path(name).suffix not in (
            ".png",
            ".jpg",
            ".webp",
        ):
            raise HTTPException(404, "Image not found")
        root = (load().data / "creations" / "image-studio").resolve()
        path = (root / name).resolve()
        if path.parent != root or not path.is_file():
            raise HTTPException(404, "Image not found")
        stat = path.stat()
        return FileResponse(
            path,
            headers={
                "Cache-Control": "private, max-age=604800",
                "ETag": f'"{int(stat.st_mtime)}-{stat.st_size}"',
            },
        )

    @app.get("/api/images/modular-template")
    def modular_template():
        from companion_workflow import modular_template

        return modular_template()

    @app.post("/api/images/img2img")
    def img2img(payload: dict):
        from companion_workflow import image_to_image

        data = media.load(load())
        preset = next(
            (p for p in data["presets"] if p["id"] == payload.get("preset")), None
        )
        if preset is None:
            raise ValueError("Save and select a ComfyUI preset first")
        return image_to_image(preset, payload.get("denoise", 0.35))

    @app.post("/api/images/import")
    async def import_workflow(request: Request):
        raw = await request.body()
        if not raw:
            raise HTTPException(400, "Choose an image first")
        import companion_image_import as importer

        name = request.headers.get("x-image-name", "")
        try:
            return _settle_import(importer.read_image_workflow(raw, name))
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @app.post("/api/images/import/original")
    async def import_original(request: Request):
        """Exactly what made that picture, for opening in ComfyUI unchanged.

        The adapted lane is ours and the as-detected one has had its inputs
        mapped; neither is the file the person published. Someone chasing a
        result wants that file, so it is handed back byte-faithful rather than
        reconstructed from what we understood of it.
        """
        raw = await request.body()
        if not raw:
            raise HTTPException(400, "Choose an image first")
        import companion_image_import as importer

        try:
            chunks, _ = importer._text_chunks(raw)
        except Exception:
            raise HTTPException(400, "That file is not an image this can read")
        # `workflow` is the editor graph, which is what opens; `prompt` is the
        # API graph, which is all some renders carry.
        for key, suffix in (("workflow", ""), ("prompt", ".api")):
            if not chunks.get(key):
                continue
            try:
                json.loads(chunks[key])
            except ValueError:
                continue
            stem = (
                request.headers.get("x-image-name", "workflow") or "workflow"
            ).rsplit(".", 1)[0][:60]
            return Response(
                content=chunks[key],
                media_type="application/json",
                headers={
                    "Content-Disposition": f'attachment; filename="{stem}{suffix}.json"'
                },
            )
        raise HTTPException(400, "That image carries no ComfyUI workflow to download.")

    def _settle_import(result):
        from .workflows import settings as workflow_settings

        preset = result.get("preset") or {}
        try:
            preset["endpoint"] = workflow_settings(select()[0].root).get(
                "endpoint"
            ) or preset.get("endpoint", "")
        except Exception:
            pass
        preset["include_identity"] = False
        # An imported workflow arrives with one monolithic negative. Sorting it
        # here means the two buckets are real from the moment it lands, rather
        # than something the person has to unpick by hand.
        if preset.get("negative"):
            always, modesty = media.sort_negative(preset["negative"])
            preset["negative"], preset["modesty_negative"] = always, modesty
            if modesty:
                result.setdefault("notes", []).append(
                    "Sorted "
                    + str(len(media.split_terms(modesty)))
                    + " of its negative terms into the modesty bucket."
                )
        installed = set()
        classes = set()
        try:
            # No local import here: `media` is imported at module scope, and
            # re-importing it inside this function made the name local to the
            # whole of it -- so the sort_negative call further up, which runs
            # first, raised UnboundLocalError and no workflow carrying a
            # negative prompt could be imported at all.
            info = media.request_json(
                media.endpoint(preset["endpoint"]) + "/object_info"
            )
            classes = set(info)
            for node, spec_group in info.items():
                for spec in (
                    spec_group.get("input", {}).get("required", {}) or {}
                ).values():
                    if isinstance(spec, list) and spec and isinstance(spec[0], list):
                        installed.update(x for x in spec[0] if isinstance(x, str))
        except Exception:
            result.setdefault("notes", []).append(
                "Could not reach ComfyUI to see which of these you already have."
            )
        _report_gaps(result, installed, classes, preset)
        _offer_adaptation(result, classes)
        for row in (result.get("found") or {}).get("resources", []) or []:
            row["installed"] = bool(row.get("file") and row["file"] in installed)
        return result

    def _adaptable(result):
        """Their graph, in our shape -- or a plain reason why not."""
        import companion_image_import as importer
        import companion_workflow as workflow

        found = result.get("found") or {}
        graph = (result.get("preset") or {}).get("workflow") or {}
        if found.get("source") != "ComfyUI graph" or not graph:
            return None, "Only a ComfyUI graph carries the parts to rebuild from."
        spec = importer.extract_recipe(
            graph, found, (result["preset"].get("name") or "")
        )
        if spec.get("missing_family"):
            return None, (
                "This graph does not say which architecture it is for, and a filename "
                "is not evidence of one. Choose the family and it can be rebuilt."
            )
        if not spec["model"]["filename"]:
            return (
                None,
                "No checkpoint or diffusion model was named, so there is nothing to build around.",
            )
        if spec["family"] not in ("sdxl", "sd15") and not (
            spec.get("clip", {}).get("filename") and spec.get("vae", {}).get("filename")
        ):
            return (
                None,
                "This family needs a text encoder and a VAE, and the graph names only one of them.",
            )
        return spec, ""

    def _offer_adaptation(result, classes):
        """Rebuild what they used into our own lane, beside their original.

        Their graph runs their way, which is only compatible with ours when it
        happens to use our nodes. What transfers reliably is not the wiring but
        the ingredients -- the model, the LoRAs and their strengths, the sampler
        settings -- and those can be put into our shape, where the prompt is in
        seven boxes and the companion's contract still applies.
        """
        import companion_workflow as workflow

        spec, why = _adaptable(result)
        if spec is None:
            result["adapted"] = None
            result["adapted_error"] = why
            return
        # One stack node beats a chain, but only where the host has it.
        spec["lora_stack"] = workflow.POWER_LORA_NODE in classes if classes else False
        try:
            lane = workflow.create_recipe(spec)
        except ValueError as exc:
            result["adapted"] = None
            result["adapted_error"] = str(exc)
            return
        lane["endpoint"] = (result.get("preset") or {}).get("endpoint", "")
        lane["include_identity"] = True
        missing = set(result.get("found", {}).get("missing_models") or [])
        lane["incomplete"] = bool(missing)
        result["adapted"] = lane
        result["adapted_error"] = ""
        note = (
            "Rebuilt into a companion-kit lane: "
            + spec["model"]["filename"]
            + (f", {len(spec['loras'])} LoRA(s)" if spec["loras"] else "")
            + f", {spec.get('steps','?')} steps, CFG {spec.get('cfg','?')}"
            + (". Their original is offered as a download beside it.")
        )
        result.setdefault("notes", []).append(note)
        if missing:
            result["notes"].append(
                "That rebuilt lane still needs the weights listed above before "
                "it will render; everything else about it is ready."
            )

    def _report_gaps(result, installed, classes, preset):
        """Say what this ComfyUI is missing, and whether it could run it anyway.

        An imported workflow that names a node pack you do not have, or a model
        twice the size of your card, fails at render time with an error from
        somewhere deep inside ComfyUI. Everything needed to say so plainly is
        already in hand at import; it was simply never looked at.
        """
        import companion_image_import as importer

        found = result.get("found") or {}
        notes = result.setdefault("notes", [])
        leaf = lambda name: str(name).replace(chr(92), "/").rsplit("/", 1)[-1]
        if classes:
            missing = [t for t in (found.get("node_types") or []) if t not in classes]
            if missing:
                found["missing_nodes"] = missing
                # It cannot render here, whatever else is wired, so it must not
                # be assignable to a lane yet. Saying "renderable" of a graph
                # whose nodes this ComfyUI has never heard of is just a later,
                # more confusing failure.
                result.setdefault("preset", {})["incomplete"] = True
                preset["incomplete"] = True
                # The import said "this needs custom nodes" without knowing
                # which ComfyUI it was going to. Now that we have asked one,
                # that guess is replaced rather than repeated beside the answer.
                generic = [
                    n for n in notes if n.startswith("This graph uses custom nodes")
                ]
                for line in generic:
                    notes.remove(line)
                notes.append(
                    "Not installed in this ComfyUI: "
                    + ", ".join(missing[:6])
                    + ("" if len(missing) <= 6 else f" and {len(missing)-6} more")
                    + ". Install the node pack that provides them (ComfyUI Manager "
                    "can search by node name), then import this again."
                )
        if installed:
            names = {leaf(x) for x in installed}
            absent = []
            for kind in ("checkpoints", "loras", "vaes", "clips"):
                for name in found.get(kind) or []:
                    if name and leaf(name) not in names:
                        absent.append(leaf(name))
            if absent:
                found["missing_models"] = absent
                notes.append(
                    "Not on this ComfyUI yet: "
                    + ", ".join(absent[:6])
                    + ("" if len(absent) <= 6 else f" and {len(absent)-6} more")
                    + "."
                )
        vram = 0
        try:
            stats = media.request_json(
                media.endpoint(preset["endpoint"]) + "/system_stats"
            )
            vram = max(
                [int(d.get("vram_total") or 0) for d in (stats.get("devices") or [])]
                or [0]
            )
        except Exception:
            pass
        if not vram:
            return
        found["vram_total"] = vram
        sized = [
            (r.get("file") or r.get("name"), int(r["size_kb"] * 1024))
            for r in (found.get("resources") or [])
            if r.get("size_kb") and str(r.get("kind")) == "checkpoint"
        ]
        if sized:
            for name, size in sized[:2]:
                advice = importer.describe_fit(vram, size, name)
                if advice:
                    notes.append(advice)
        elif found.get("missing_models"):
            # Only worth saying about something still to be downloaded. A model
            # already sitting on this ComfyUI has self-evidently fitted.
            advice = importer.describe_fit(vram, None, found["missing_models"][0])
            if advice:
                notes.append(advice)

    SLOT_FOR_KIND = {
        "checkpoint": "checkpoint",
        "lora": "lora",
        "lycoris": "lora",
        "locon": "lora",
        "vae": "vae",
        "embedding": "embedding",
    }

    def _inspect_version(version):
        """What Civitai says about one model version, including its own terms."""
        from .workflows import inspect_model
        import companion_image_import as importer

        rt, _ = select()
        try:
            info = importer._json_get(
                f"https://civitai.com/api/v1/model-versions/{int(version)}"
            )
            model_id = (info.get("model") or {}).get("id") or info.get("modelId")
            if not model_id:
                raise ValueError(
                    "Civitai did not say which model that version belongs to"
                )
            return rt, inspect_model(
                rt.root,
                f"https://civitai.com/models/{model_id}?modelVersionId={int(version)}",
                int(version),
            )
        except (ValueError, TypeError) as exc:
            raise HTTPException(400, str(exc))
        except Exception:
            raise HTTPException(400, "Could not reach Civitai for that resource")

    @app.get("/api/images/resource-terms")
    def resource_terms(version_id: int = 0):
        """The publisher's terms for a set of weights, to be read before fetching them.

        A model's licence travels with its weights, not with this kit, so the
        person downloading them is shown what they are agreeing to first.
        """
        if not version_id:
            raise HTTPException(400, "That resource has no Civitai version")
        _, data = _inspect_version(version_id)
        files = data.get("files") or []
        primary = next(
            (f for f in files if f.get("primary")), files[0] if files else None
        )
        return {
            "name": data.get("name") or "these weights",
            "base_model": data.get("base_model") or "",
            "type": data.get("type") or "",
            "page": data.get("page") or "",
            "license": data.get("license"),
            "trigger_words": data.get("trigger_words") or [],
            "size_bytes": (primary or {}).get("size_bytes") or 0,
        }

    @app.post("/api/images/fetch-resource")
    def fetch_resource(payload: dict):
        from .workflows import download

        version = payload.get("version_id")
        slot = SLOT_FOR_KIND.get(str(payload.get("kind", "")).lower())
        if not version:
            raise HTTPException(400, "That resource has no Civitai version to fetch")
        if not slot:
            raise HTTPException(400, "There is nowhere to put that kind of file")
        rt, data = _inspect_version(version)
        files = data.get("files") or []
        primary = next(
            (f for f in files if f.get("primary")), files[0] if files else None
        )
        if not primary:
            raise HTTPException(
                400, "Civitai lists no downloadable file for that version"
            )
        return app.state.operations.submit(
            str(rt.root),
            "Download " + str(data.get("name") or "weights"),
            lambda report: download(
                rt.root,
                {"version_id": version, "file_id": primary["id"], "slot": slot},
                report,
            ),
        )

    @app.post("/api/images/import-url")
    def import_workflow_url(payload: dict):
        import companion_image_import as importer

        try:
            return _settle_import(importer.read_image_url(payload.get("url", "")))
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @app.get("/api/images/model-families")
    def model_families(refresh: int = 0):
        """What each installed model says it was trained for.

        Cached, because reading a hundred file headers over SSH is not something
        to do on every page load. `refresh=1` rereads them.
        """
        from .workflows import (
            settings as workflow_settings,
            run_scan,
            read_scan_cache,
            write_scan_cache,
        )

        rt, _ = select()
        if not refresh:
            cached = read_scan_cache(rt.root)
            if cached.get("models"):
                return {**cached, "cached": True}
        config = workflow_settings(rt.root)
        folders = []
        try:
            listing = media.request_json(
                media.endpoint(config["endpoint"]) + "/api/experiment/models"
            )
            for row in listing:
                if row.get("name") in (
                    "loras",
                    "checkpoints",
                    "vae",
                    "text_encoders",
                    "clip",
                ):
                    folders.extend(row.get("folders") or [])
        except Exception:
            raise HTTPException(
                400,
                "Could not ask ComfyUI where its models are. Check the address in Preferences.",
            )
        if not folders:
            raise HTTPException(400, "ComfyUI reported no model folders")
        hashing = bool(config.get("hash_lookup"))
        previous = read_scan_cache(rt.root).get("models") or {}
        digests = {
            k: v["sha256"]
            for k, v in previous.items()
            if isinstance(v, dict) and v.get("sha256")
        }
        try:
            result = run_scan(config, folders, hashing, digests)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        notes = []
        if hashing:
            notes.extend(
                _name_by_hash(result["models"], previous, config.get("api_key", ""))
            )
        known = sum(1 for v in result["models"].values() if v.get("family"))
        payload = {
            **result,
            "scanned_at": time.time(),
            "known": known,
            "total": len(result["models"]),
            "hash_lookup": hashing,
            "notes": notes,
        }
        write_scan_cache(rt.root, payload)
        return {**payload, "cached": False}

    def _name_by_hash(models, previous, api_key):
        """Ask Civitai what the files no header could place actually are.

        Civitai indexes weights by their whole-file SHA256, so a digest is
        enough to recover the flavour a safetensors header never records —
        Illustrious and Pony both report themselves as plain SDXL. Answers are
        kept in the scan cache so a hash is only ever asked about once.
        """
        from .workflows import api_json, family as family_of

        seen = {}
        for name, row in previous.items():
            looked = row.get("hash_lookup") if isinstance(row, dict) else None
            if isinstance(looked, dict) and row.get("sha256"):
                seen[row["sha256"]] = looked
        asked = failed = 0
        for name, row in models.items():
            digest = row.get("sha256")
            if row.get("family") or not digest:
                continue
            if digest not in seen:
                if failed >= 5:
                    continue
                asked += 1
                try:
                    found = api_json("model-versions/by-hash/" + digest, api_key)
                    seen[digest] = {
                        "base_model": found.get("baseModel") or "",
                        "model": (found.get("model") or {}).get("name") or "",
                        "version": found.get("name") or "",
                        "version_id": found.get("id") or 0,
                    }
                except ValueError:
                    seen[digest] = {}
                    failed += 1
            match = seen[digest]
            row["hash_lookup"] = match
            if match.get("base_model"):
                row["family"] = match["base_model"]
                row["source"] = "Civitai hash"
                row["model"] = match.get("model") or ""
        notes = []
        if asked:
            notes.append(f"Looked up {asked} unidentified file(s) on Civitai by hash.")
        if failed >= 5:
            notes.append(
                "Civitai stopped answering, so some files were left unidentified."
            )
        return notes

    @app.post("/api/images/interactive-workflow")
    def interactive_workflow(payload: dict):
        """Rebuild the ComfyUI editor graph so a workflow can be opened and edited.

        Presets store the API format, which is what the server executes; the
        editor additionally needs each node's declared slot order, and only that
        ComfyUI knows it. So this asks the configured host rather than guessing,
        and says so plainly when the host is unreachable.
        """
        import companion_workflow as wf

        preset = payload.get("preset") or {}
        graph = preset.get("workflow")
        if preset.get("provider", "comfyui") != "comfyui":
            raise HTTPException(400, "Only ComfyUI workflows have an editor graph")
        if not isinstance(graph, dict) or not graph:
            raise HTTPException(400, "That workflow has no nodes")
        # The graph carries whatever negative it was built with. What the kit
        # actually renders is the composed one, so bake that in: a workflow you
        # open in ComfyUI should behave like the lane it came from, safety floor
        # included. The modesty bucket stays in, since an exported file has no
        # companion attached to set it aside.
        mapped = (preset.get("mappings") or {}).get("negative")
        if mapped and str(mapped[0]) in graph:
            graph = copy.deepcopy(graph)
            graph[str(mapped[0])]["inputs"][mapped[1]] = media.negative_prompt(
                preset, intimate=False
            )
        base = media.endpoint(preset.get("endpoint") or "")
        try:
            schema = media.request_json(base + "/object_info")
        except Exception:
            raise HTTPException(
                400,
                "Could not reach ComfyUI at "
                + base
                + " to read its node definitions. The editor format needs them; the plain Download still works.",
            )
        try:
            return wf.interactive_graph(
                graph, schema, str(preset.get("name") or "Companion workflow")
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @app.get("/api/images/recommendations")
    def model_recommendations(checkpoint: str = ""):
        import companion_image_import as importer

        return importer.recommendations(checkpoint)

    @app.post("/api/images/check")
    def check(payload: dict):
        base = media.endpoint(payload.get("endpoint", ""))
        try:
            info = media.request_json(base + "/object_info")
        except (OSError, ValueError) as exc:
            raise ValueError(
                "Could not connect to ComfyUI. Check that the server is running and its address is reachable from the Hermes host."
            ) from exc
        models = {}
        for node in (
            "CheckpointLoaderSimple",
            "LoraLoader",
            "UpscaleModelLoader",
            "UnetLoaderGGUF",
            "UNETLoader",
            "CLIPLoader",
            "VAELoader",
        ):
            for key, spec in (
                info.get(node, {}).get("input", {}).get("required", {}).items()
            ):
                if isinstance(spec[0], list):
                    models[key] = list(dict.fromkeys(models.get(key, []) + spec[0]))
        return {"connected": True, "nodes": list(info), "models": models}

    @app.post("/api/images/install")
    def install():
        def run(rt, c, report):
            root = rt.root / "companion-engines" / "comfyui"
            root.parent.mkdir(parents=True, exist_ok=True)

            def command(argv, timeout=1200):
                from .runtime import redact

                result = subprocess.run(
                    argv,
                    capture_output=True,
                    text=True,
                    stdin=subprocess.DEVNULL,
                    timeout=timeout,
                    encoding="utf-8",
                    errors="replace",
                )
                if result.returncode:
                    raise ValueError(redact(result.stderr or result.stdout)[-4000:])

            if not root.exists():
                report("Downloading ComfyUI to the Hermes host")
                command(
                    [
                        "git",
                        "clone",
                        "--depth",
                        "1",
                        "https://github.com/Comfy-Org/ComfyUI.git",
                        str(root),
                    ],
                    180,
                )
            if not (root / "main.py").is_file():
                raise ValueError(
                    "The ComfyUI directory is incomplete; inspect it before retrying"
                )
            python = (
                root
                / "venv"
                / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            )
            if not python.exists():
                command([sys.executable, "-m", "venv", str(root / "venv")], 120)
            report(
                "Installing ComfyUI dependencies. Checkpoints and LoRAs are selected separately."
            )
            command(
                [
                    str(python),
                    "-m",
                    "pip",
                    "install",
                    "-r",
                    str(root / "requirements.txt"),
                ]
            )
            return {
                "note": "ComfyUI installed beside Hermes. Start it here, add your models, then test the saved endpoint."
            }

        return operation("Install ComfyUI", run)

    @app.post("/api/images/start")
    def start(payload: dict):
        def run(rt, c, report):
            root = rt.root / "companion-engines" / "comfyui"
            python = (
                root
                / "venv"
                / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            )
            if not python.is_file():
                raise ValueError("Install ComfyUI first")
            try:
                media.request_json("http://127.0.0.1:8188/system_stats")
                return {"note": "ComfyUI is already running at http://127.0.0.1:8188"}
            except Exception:
                pass
            log = open(root / "companion-server.log", "ab")
            args = [
                str(python),
                str(root / "main.py"),
                "--listen",
                "127.0.0.1",
                "--port",
                "8188",
                "--disable-api-nodes",
            ]
            if payload.get("cpu"):
                args.append("--cpu")
            proc = subprocess.Popen(
                args,
                env={
                    **os.environ,
                    "HF_HUB_DISABLE_TELEMETRY": "1",
                    "DO_NOT_TRACK": "1",
                },
                cwd=root,
                stdout=log,
                stderr=log,
                stdin=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            )
            log.close()
            import time

            for _ in range(60):
                if proc.poll() is not None:
                    raise ValueError(
                        "ComfyUI could not start. See "
                        + str(root / "companion-server.log")
                    )
                try:
                    media.request_json("http://127.0.0.1:8188/system_stats")
                    return {"note": "ComfyUI is ready at http://127.0.0.1:8188"}
                except Exception:
                    time.sleep(1)
            return {
                "note": "ComfyUI is still starting. Test the endpoint shortly; startup log: "
                + str(root / "companion-server.log")
            }

        return operation("Start ComfyUI", run)
