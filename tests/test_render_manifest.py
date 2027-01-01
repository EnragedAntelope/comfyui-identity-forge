"""Guard the gallery render gate in ``scripts/render_gallery.py``.

The gate's whole value rests on three properties, and each one has a way of
quietly breaking:

* ``--check`` passes on the committed tree. If it does not, either somebody
  edited an entry without re-rendering (which is the gate doing its job) or the
  manifest was seeded at the wrong moment (which is the gate lying).
* ``entry_hash`` is deterministic across processes and actually reacts to the
  text it claims to cover. A hash over the wrong thing still produces a stable
  hex string and looks entirely healthy.
* Importing the module is inert. It is imported by CI, which installs nothing
  and has no ComfyUI and no network, so any HTTP or node import at module scope
  would turn every CI run into a network call.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import render_gallery  # noqa: E402


class CheckPassesTests(unittest.TestCase):
    def test_check_is_clean_on_the_committed_tree(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = render_gallery.main(["--check"])
        self.assertEqual(
            code, 0,
            "scripts/render_gallery.py --check is failing on the committed "
            "tree:\n" + buffer.getvalue(),
        )

    def test_the_manifest_covers_every_kind(self) -> None:
        manifest = render_gallery.load_manifest()
        self.assertEqual(manifest["schema_version"], render_gallery.MANIFEST_VERSION)
        for kind in set(render_gallery.KINDS) - render_gallery.OPTIONAL_KINDS:
            self.assertTrue(
                manifest["entries"].get(kind),
                f"the manifest has no entries recorded for {kind}",
            )

    def test_the_render_block_is_not_part_of_any_entry_record(self) -> None:
        # Deliberate: ~2,150 images predate this pipeline and were rendered
        # under settings nobody recorded, so folding render settings into the
        # per-entry hash would mark every one of them stale. If this ever
        # starts failing, read the note on entry_hash before "fixing" it.
        manifest = render_gallery.load_manifest()
        for kind, records in manifest["entries"].items():
            for name, record in records.items():
                self.assertEqual(
                    set(record) - {"hash", "rendered", "seed", "published"}, set(),
                    f"{kind}/{name} records more than a hash, a date, an "
                    f"optional re-rolled seed and a publish flag",
                )

    def test_a_render_that_never_reached_gh_pages_fails_check(self) -> None:
        # 1.10.0: a tile rendered and recorded but never published used to pass
        # --check. A record without the key predates the flag.
        # One entry only: the whole roster is test_check_is_clean_on_the_committed_tree.
        kind = "cosplay"
        name = "2B"
        manifest = render_gallery.load_manifest()
        record = {**manifest["entries"][kind][name], "published": True}
        manifest["entries"][kind] = {name: record}
        with mock.patch.object(render_gallery, "load_manifest", lambda: manifest), \
             mock.patch.object(render_gallery, "entries_for", lambda _kind: [name]), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(render_gallery.main(["--check", "--kind", kind]), 0)
            record["published"] = False
            self.assertEqual(render_gallery.survey((kind,))[kind]["unpublished"], [name])
            self.assertEqual(render_gallery.main(["--check", "--kind", kind]), 1)


class RehashTests(unittest.TestCase):
    def test_rehash_clears_stale_and_keeps_everything_else(self) -> None:
        # 2.0.0: accept a release-wide prose change without re-rendering. Only the
        # hash moves; an unpublished tile stays unpublished.
        kind = "creatures"
        manifest = render_gallery.load_manifest()
        names = list(manifest["entries"][kind])[:2]
        for name in names:
            manifest["entries"][kind][name]["hash"] = "0" * 16
        manifest["entries"][kind][names[1]]["published"] = False
        saved = {}
        original_load, original_save = render_gallery.load_manifest, render_gallery.save_manifest
        render_gallery.load_manifest = lambda: manifest
        render_gallery.save_manifest = lambda m: saved.setdefault("m", m)
        try:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(render_gallery.main(["--rehash", "--kind", kind]), 0)
            result = render_gallery.survey((kind,))[kind]
            self.assertEqual(result["stale"], [])
            # Other tiles may be legitimately unpublished on a release branch.
            self.assertIn(names[1], result["unpublished"])
            self.assertNotIn(names[0], result["unpublished"])
            self.assertIs(saved["m"], manifest)
        finally:
            render_gallery.load_manifest = original_load
            render_gallery.save_manifest = original_save


class PublishPendingDryRunTests(unittest.TestCase):
    def test_dry_run_publishes_nothing(self) -> None:
        # 2.3.0: --publish-pending ignored --dry-run and pushed to gh-pages.
        original_survey, original_publish = render_gallery.survey, render_gallery.publish_kind
        render_gallery.survey = lambda kinds: {k: {"unpublished": ["X"]} for k in kinds}
        render_gallery.publish_kind = lambda *a: self.fail("dry run must not publish")
        try:
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = render_gallery.main(["--publish-pending", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("would publish X", buffer.getvalue())
        finally:
            render_gallery.survey, render_gallery.publish_kind = original_survey, original_publish


class LongRunTests(unittest.TestCase):
    """2.21.0: what a long unattended run must survive."""

    def test_a_broken_manifest_stops_the_run_instead_of_reading_as_empty(self) -> None:
        # Read as empty, the next save would have dropped every record.
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "render_manifest.json"
            broken.write_text('{"entries": {"cosplay"', encoding="utf-8")
            with mock.patch.object(render_gallery, "MANIFEST", broken):
                self.assertRaises(render_gallery.RenderError, render_gallery.load_manifest)

    def test_saving_leaves_no_partial_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "render_manifest.json"
            with mock.patch.object(render_gallery, "MANIFEST", target):
                render_gallery.save_manifest(render_gallery._blank_manifest())
                render_gallery.load_manifest()
            self.assertEqual([p.name for p in Path(folder).iterdir()], [target.name])

    def _run(self, answers: bool, renders: list[bool]) -> tuple[int, str, int]:
        client = mock.Mock(**{"reachable.side_effect": [True] + [answers] * 99,
                              "back_within.return_value": False,
                              "queue_depth.return_value": (0, 0)})
        buffer = io.StringIO()
        with mock.patch.multiple(
                render_gallery, ComfyClient=mock.Mock(return_value=client),
                preflight=mock.Mock(return_value=True), save_manifest=mock.Mock(),
                _targets=mock.Mock(return_value=[("creatures", "lion")] * 20),
                render_one=mock.Mock(side_effect=renders + [False] * 99)) as _, \
                redirect_stdout(buffer):
            code = render_gallery.main(["--missing"])
            return code, buffer.getvalue(), render_gallery.render_one.call_count

    def test_a_failed_render_is_tried_once_more(self) -> None:
        _, out, _ = self._run(True, [False, True])
        self.assertIn("Rendered 1, failed 5.", out)

    def test_repeated_failures_stop_the_run(self) -> None:
        code, out, calls = self._run(True, [])
        self.assertEqual((code, calls), (1, 2 * render_gallery.MAX_FAILED_IN_A_ROW))
        self.assertIn("Stopped with 15 not tried.", out)

    def test_ctrl_c_stops_cleanly_and_says_how_to_go_on(self) -> None:
        code, out, _ = self._run(True, [True, True, KeyboardInterrupt()])
        self.assertEqual(code, 1)
        self.assertIn("Rendered 2, failed 0.", out)
        self.assertIn("Stopped with 18 not tried.", out)
        self.assertIn("--publish-pending", out)

    def test_a_comfyui_that_stays_away_stops_the_run(self) -> None:
        code, out, calls = self._run(False, [])
        self.assertEqual((code, calls), (1, 1))
        self.assertIn("Stopped with 19 not tried.", out)


class EntryHashTests(unittest.TestCase):
    def test_hash_is_stable_across_calls(self) -> None:
        first = render_gallery.entry_hash("cosplay", "2B")
        second = render_gallery.entry_hash("cosplay", "2B")
        self.assertEqual(first, second)

    def test_hash_changes_when_a_costume_string_changes(self) -> None:
        from data.cosplayers import COSPLAYERS

        name = "2B"
        before = render_gallery.entry_hash("cosplay", name)
        original = COSPLAYERS[name]["costume"]
        try:
            COSPLAYERS[name]["costume"] = original + " and a scarf"
            self.assertNotEqual(before, render_gallery.entry_hash("cosplay", name))
        finally:
            COSPLAYERS[name]["costume"] = original
        self.assertEqual(before, render_gallery.entry_hash("cosplay", name))

    def test_hash_covers_the_merged_archetype_costume(self) -> None:
        from data.templates import ARCHETYPES

        name = next(iter(ARCHETYPES))
        before = render_gallery.entry_hash("archetypes", name)
        entry = ARCHETYPES[name]
        original = entry["outfit_description"]
        entry["outfit_description"] = original + ", and a red scarf"
        try:
            self.assertNotEqual(before, render_gallery.entry_hash("archetypes", name))
        finally:
            entry["outfit_description"] = original

    def test_hash_is_over_the_resolved_prose(self) -> None:
        # 2.0.0: an engine change that rewrites the prose must mark the tile stale,
        # which a hash over the entry dict could not see.
        import hashlib

        prose = render_gallery.resolve_prose("cosplay", "2B")
        expected = hashlib.sha256(("v2:" + prose).encode("utf-8")).hexdigest()[:16]
        self.assertEqual(render_gallery.entry_hash("cosplay", "2B"), expected)

    def test_a_rerolled_tile_hashes_its_own_seed(self) -> None:
        name = "2B"
        record = {"seed": render_gallery.entry_seed("cosplay", name, 3)}
        self.assertEqual(render_gallery.record_reroll("cosplay", name, record), 3)
        self.assertEqual(render_gallery.record_reroll("cosplay", name, {}), 0)

    def test_a_people_sample_uses_its_own_seed_on_a_stock_node(self) -> None:
        # 2.7.0: a card names its seed and gender, and that pair alone must
        # reproduce the prompt on a fresh node: no preset node, no gallery pins.
        from nodes.identity_forge import IdentityForge

        seeds = [(s["seed"], s["widgets"]["gender"]) for s in render_gallery.PEOPLE.values()]
        self.assertEqual(len(seeds), len(set(seeds)), "two samples share a seed")
        name, sample = next(iter(render_gallery.PEOPLE.items()))
        self.assertEqual(render_gallery.entry_seed("people", name, 2), sample["seed"] + 2)
        stock = {s.id: s.default for s in IdentityForge.define_schema().inputs
                 if hasattr(s, "default")}
        stock.update(seed=sample["seed"], archetype_json="", **sample["widgets"])
        prose = IdentityForge.execute(**stock).args[0]
        self.assertEqual(render_gallery.resolve_prose("people", name), prose)
        card = render_gallery.people_card(name)
        self.assertEqual(card["prompt"], prose)
        self.assertIn(f"seed {sample['seed']}", card["settings"])

    def test_a_look_renders_its_characters_sample_in_that_outfit(self) -> None:
        # 2.21.0: same person, framing and pins as the cosplay picture; only the look differs.
        name = "Batman - Zur-En-Arrh"
        self.assertEqual(render_gallery.entry_seed("looks", name),
                         render_gallery.entry_seed("cosplay", "Batman"))
        card = render_gallery.look_card(name)
        self.assertEqual((card["character"], card["look"]), ("Batman", "Zur-En-Arrh"))
        prose = render_gallery.resolve_prose("looks", name)
        self.assertIn("a bright red bodysuit", card["outfit"])
        self.assertIn("a bright red bodysuit", prose)
        self.assertNotIn("a bright red bodysuit", render_gallery.resolve_prose("cosplay", "Batman"))

    def test_an_unrendered_look_is_reported_but_never_fails_or_joins_a_plain_run(self) -> None:
        import argparse

        manifest = render_gallery.load_manifest()
        name = "Batman - Zur-En-Arrh"
        manifest["entries"]["looks"] = {}
        args = argparse.Namespace(entry=[], missing=True, stale=False, kind="all")
        with mock.patch.object(render_gallery, "load_manifest", lambda: manifest):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.assertFalse(render_gallery._report(render_gallery.survey(("looks",))))
            self.assertIn("missing", buffer.getvalue())
            self.assertEqual(render_gallery._targets(args, ("looks",)), [])
            args.kind = "looks"
            self.assertIn(("looks", name), render_gallery._targets(args, ("looks",)))
            args.entry = ["Batman"]
            self.assertEqual({n.split(" - ")[0] for _, n in render_gallery._targets(args, ("looks",))},
                             {"Batman"})
            # Once rendered, a changed text is stale like any other entry's.
            manifest["entries"]["looks"][name] = {"hash": "old", "rendered": "2026-01-01"}
            with redirect_stdout(io.StringIO()):
                self.assertTrue(render_gallery._report(render_gallery.survey(("looks",))))

    def test_named_entries_with_missing_or_stale_skip_the_finished_ones(self) -> None:
        """So a paused run of named entries can go on with the same command."""
        import argparse

        manifest = {"entries": {"cosplay": {
            "Batman": {"hash": render_gallery.entry_hash("cosplay", "Batman")},
            "Superman": {"hash": "old"}}}}
        args = argparse.Namespace(entry=["Batman", "Superman", "Isla"], kind="cosplay",
                                  missing=False, stale=False)
        with mock.patch.object(render_gallery, "load_manifest", lambda: manifest):
            def names() -> list[str]:
                return [name for _, name in render_gallery._targets(args, ("cosplay",))]
            self.assertEqual(names(), args.entry)  # named outright: always rendered
            args.missing = args.stale = True
            self.assertEqual(names(), ["Superman", "Isla"])
            args.stale = False
            self.assertEqual(names(), ["Isla"])

    def test_seed_is_deterministic_and_matches_the_recorded_formula(self) -> None:
        import hashlib

        name = "Jack Skellington"
        expected = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:15], 16)
        self.assertEqual(render_gallery.entry_seed("cosplay", name), expected)
        self.assertEqual(
            render_gallery.load_manifest()["seed_formula"],
            render_gallery.SEED_FORMULA,
        )


class GalleryShotPoolTests(unittest.TestCase):
    """Regression: ``_gallery_shot`` must always pin a real camera angle.

    ``shot_type``'s option list carries "Random" (its control value) and
    "None" (its omit sentinel) alongside actual framings. The pool filter
    excluded "Random" but not "None" -- so on the seeds that landed on it,
    the gallery render passed shot_type="None" into IdentityForge.execute,
    which (a non-Random widget value always beats a preset lock) silently
    discarded whatever shot_type the archetype/cosplayer itself locked,
    with no framing at all. Caught via ``Kendo Practitioner`` (locked to
    "full body shot") rendering as an extreme close-up twice in a row.
    """

    def test_never_returns_the_omit_sentinel_or_control_value(self) -> None:
        for seed in range(500):
            shot = render_gallery._gallery_shot(seed)
            self.assertNotEqual(shot, "None", f"seed {seed} picked the omit sentinel")
            self.assertNotEqual(shot, "Random", f"seed {seed} picked the control value")
            self.assertNotIn(shot, render_gallery._BACK_FACING_SHOTS,
                              f"seed {seed} picked a back-facing shot")
            # 1.5.1: a sample shows most of the body and the face, front-on.
            self.assertIn(shot, render_gallery._GALLERY_SHOTS, f"seed {seed}: {shot}")

    def test_pose_pins_name_real_poses_and_entries(self) -> None:
        from data.cosplayers import COSPLAYERS
        from data.creatures import CREATURES
        from data.fields import POSE_FAMILIES
        poses = {v for fam in POSE_FAMILIES.values() for v in fam["variants"]}
        roster = {"cosplay": COSPLAYERS, "creatures": CREATURES}
        for kind, pins in render_gallery._GALLERY_POSE.items():
            self.assertIn(kind, roster)
            for name, pose in pins.items():
                self.assertIn(name, roster[kind])
                self.assertIn(pose, poses, name)

    def test_lock_level_pins_name_real_archetypes_and_levels(self) -> None:
        from data.templates import ARCHETYPES
        from nodes.identity_forge_archetype import IdentityForgeArchetype
        spec = {i.id: i for i in IdentityForgeArchetype.define_schema().inputs}
        for name, level in render_gallery._GALLERY_LOCK_LEVEL.items():
            self.assertIn(name, ARCHETYPES)
            self.assertIn(level, spec["lock_level"].options, name)

    def test_shot_pins_name_real_entries_and_gallery_shots(self) -> None:
        from data.cosplayers import COSPLAYERS
        from data.templates import ARCHETYPES
        rosters = {"archetypes": ARCHETYPES, "cosplay": COSPLAYERS}
        for kind, pins in render_gallery._GALLERY_SHOT.items():
            for name, shot in pins.items():
                self.assertIn(name, rosters[kind])
                self.assertIn(shot, render_gallery._GALLERY_SHOTS, name)


class RuntimeLoggingTests(unittest.TestCase):
    """1.2.0: node runtime messages go to `logging`, not stdout.

    Only the RUNTIME modules were converted (`nodes/*.py` and the entrypoint,
    18 call sites). `scripts/` and `gallery/` are CLI tools where `print` IS the
    output, and `data/user_options.py` prints at import time on behalf of those
    same CLIs -- both deliberately left alone, so this test is scoped to the
    runtime tree rather than the whole repo.

    No handler and no `basicConfig()` is configured anywhere in the pack:
    ComfyUI owns root logging, and a library that grabs it is a library that
    fights its host.
    """

    _RUNTIME = ("nodes", "__init__.py")

    def _runtime_files(self):
        root = Path(__file__).resolve().parents[1]
        files = [root / "__init__.py"]
        files += sorted((root / "nodes").glob("*.py"))
        return files

    def test_no_print_remains_in_the_runtime_tree(self):
        offenders = []
        for path in self._runtime_files():
            for number, line in enumerate(
                    path.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"(?<![\w.])print\s*\(", line):
                    offenders.append(f"{path.name}:{number}")
        self.assertEqual(offenders, [], "use _LOG.<level>(...) in runtime code; "
                                        "print is for the scripts/ CLIs")

    def test_every_runtime_module_that_logs_has_its_own_logger(self):
        for path in self._runtime_files():
            text = path.read_text(encoding="utf-8")
            if "_LOG." not in text:
                continue
            with self.subTest(module=path.name):
                self.assertIn("_LOG = logging.getLogger(__name__)", text)
                self.assertIn("\nimport logging\n", text)

    def test_the_pack_never_configures_root_logging(self):
        # ComfyUI owns it; a handler or a basicConfig() call here hijacks the
        # host. COMMENTS ARE STRIPPED FIRST: every module carries a comment
        # explaining that it makes no such call, and a naive substring scan
        # matches that explanation -- the check has to read code, not prose.
        for path in self._runtime_files():
            code = "\n".join(
                line for line in path.read_text(encoding="utf-8").splitlines()
                if not line.lstrip().startswith(("#", "#:")))
            with self.subTest(module=path.name):
                self.assertNotIn("basicConfig", code)
                self.assertNotIn("addHandler", code)
                self.assertNotIn("logging.getLogger()", code)  # never the root

    def test_messages_dropped_the_bracket_prefix(self):
        # The logger name carries it now; keeping both double-prints it.
        for path in self._runtime_files():
            text = path.read_text(encoding="utf-8")
            with self.subTest(module=path.name):
                self.assertNotIn("[IdentityForge]", text)
                self.assertNotIn("[IdentityForgeCosplayer]", text)


class StubRegistrationTests(unittest.TestCase):
    """1.2.0: `pytest` works, and the stub covers the entrypoint too.

    Two independent things had to be true and only the first was:

    * the stub has to be registered before any node module is imported --
      `tests/__init__.py` gets that from `-t .` under unittest, and the rootdir
      `conftest.py` gets it under pytest; and
    * the stub has to export everything the pack imports from `comfy_api`.
      It did not. The repo-root `__init__.py` does
      `from comfy_api.latest import ComfyExtension, io`, and the stub package
      was empty, so `pytest` failed all 772 tests with
      `ImportError: cannot import name 'ComfyExtension'`. unittest never
      imported the root package, so the gap was invisible there.
    """

    def test_comfy_api_resolves(self):
        import comfy_api.latest  # noqa: F401
        from comfy_api.latest import io  # noqa: F401
        self.assertTrue(hasattr(io, "ComfyNode"))

    def test_the_entrypoints_import_surface_exists(self):
        # Exactly the import the repo-root __init__.py performs.
        from comfy_api.latest import ComfyExtension, io  # noqa: F401
        self.assertTrue(callable(getattr(ComfyExtension, "get_node_list", None)))

    def test_node_modules_saw_the_api(self):
        # The ordering guarantee itself: if the stub had been registered late,
        # this would be False for the rest of the process.
        from nodes.identity_forge import _COMFY_AVAILABLE
        self.assertTrue(_COMFY_AVAILABLE,
                        "a node module was imported before the comfy_api stub "
                        "was registered -- check conftest.py / tests/__init__.py")

    def test_a_rootdir_conftest_exists(self):
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / "conftest.py").is_file(),
                        "the rootdir conftest.py is what makes pytest correct")


class ImportIsInertTests(unittest.TestCase):
    """The module must import with no ComfyUI, no network and no side effects."""

    def test_importing_opens_no_socket(self) -> None:
        # A subprocess, because render_gallery is already imported in this one:
        # a module runs its top-level code once per process, so patching sockets
        # here would prove nothing about import time.
        probe = (
            "import socket, sys\n"
            "class Blocked(socket.socket):\n"
            "    def connect(self, *a, **k):\n"
            "        raise AssertionError('render_gallery opened a socket at import')\n"
            "socket.socket = Blocked\n"
            f"sys.path.insert(0, {str(ROOT)!r})\n"
            f"sys.path.insert(0, {str(ROOT / 'scripts')!r})\n"
            "import render_gallery\n"
            "assert 'comfy_api' not in sys.modules, 'ComfyUI imported at import time'\n"
            "print('ok')\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", probe], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok", result.stdout)

    def test_the_manifest_file_is_valid_json_with_a_trailing_newline(self) -> None:
        raw = render_gallery.MANIFEST.read_text(encoding="utf-8")
        self.assertTrue(raw.endswith("\n"))
        json.loads(raw)


if __name__ == "__main__":
    unittest.main()
