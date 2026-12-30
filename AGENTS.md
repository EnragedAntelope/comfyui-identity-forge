# AGENTS.md — comfyui-identity-forge

A character creator and person generator for ComfyUI. Builds coherent, seed-reproducible people from dropdown menus with a constraint engine that prevents clashing traits. Zero dependencies, fully offline — no LLM, no API keys. Built on ComfyUI V3 API (`comfy_api.latest`), category: `conditioning/character`.

**Docs: `docs/architecture.md` (deep reference: working principles, data schemas, conventions,
gotchas cheat-sheet — read before engine/data changes) and `docs/history.md` (per-release
investigation notes, 1.5.0+ — the reasoning for every item in the release list below)**

## Current state

_Last verified: 2026-12-30_

- **Status:** in active development; main is v2.21.0 (`pyproject.toml`); 2.0.0 was the seed epoch (every seed resolves differently from 1.x, by design). Published to the Comfy Registry via `.github/workflows/publish_action.yml`, which fires on a `pyproject.toml` version change on `main` - bump the version on every functional commit or the release never ships. CI (`.github/workflows/ci.yml`) is deliberately dependency-free, has a Windows leg, and `publish-node` needs it (1.8.0).
- **Works:** the constraint engine resolving dropdowns into coherent prose plus structured JSON, seed-reproducible; the four preset layer nodes (Archetype, Creature, Modifier, Cosplayer); searchable dropdown widgets, live preview, the `franchise_filter`, the `random_pool` scope-composing filter, and the save/load vault in `js/` (an atomic overwrite, a disk-change-aware cache fingerprint, and Windows-reserved-name handling as of 1.5.5); a searchable **in-node roster picker** (`js/identity_forge_picker.js`) on the Cosplayer/Archetype/Creature nodes - trait facets, gender and franchise filters, cross-tab search, opt-in gallery thumbnails, backed by a generated `js/identity_forge_roster.json` search index; Stylebook interop, the composition axis, and the **Turnaround** reference-set node (which emits every camera view of one resolved character as a list, so one queue renders the set) and its face-side sibling the **Expression Sheet** (1.10.0: one view per curated expression/mood/smile triple); a free-text `held_item` on the Modifier node; a jsdom frontend suite alongside the Python one; generated reference docs and JS data, and a committed field-marginals baseline (`scripts/sweep_marginals.py`, 1.5.5 - catches a value drawing far more or less often than intended), plus a reachability gate (`--unreachable`, 1.8.0: every pool value some gender can draw, or a reasoned exception in `tests/fixtures/unreachable_by_design.json`), all with `--check` modes wired into the gate. A cosplay entry may render as a **person in a costume**, as a **mascot suit** (`covers_face` + `covers_body` + `mask`), or - since 0.95.0 - as the **beast itself** (`body_plan: "feral"`, which emits the Creature node's Species & Anatomy payload instead of a costume); see architecture.md -> "Animal characters split four ways". `scripts/render_gallery.py` renders a roster entry's gallery image by driving a running ComfyUI over HTTP and publishes it to `gh-pages`, and `gallery/render_manifest.json` + `--check` fail CI when an entry's text changes without a re-render (architecture.md -> "The gallery render pipeline"). Since 0.97.0 every roster entry also carries a **release stamp** (`data/versions.py`, written by `scripts/stamp_versions.py`, gated in CI), which is what lets the three sample gallery pages offer **A-Z / Newest first** and a **New in `<version>`** filter. Since 2.0.0: a **`gaze`** field drawn last with `pose` (both with live constraint rules; architecture.md -> "pose and gaze draw last"), opt-in **`costume_back`** / `mask_back` for views from behind (every node with a framing since 2.15.0), **per-garment `{slot}` variation** in the outfit corpus on its own seed stream, and a gallery hash over **resolved prose** so an engine change marks images stale. Since 2.3.0: the **Outfit Sheet** and **Age Progression** sheet nodes (they release the fields a pin refuses via `lock_clash` rather than override them; architecture.md -> "Sheets that change the person"), and picker previews served through a **server-side gallery cache** (`nodes/gallery_cache.py`) so they work under ComfyUI `--offline`. Since 2.6.0: the **Scene Sheet** node (one person in several places, dressed for each), `pin_framing()` for every sheet's framing pin, picker stars, a seeded random pick on Vault Load, example workflows for every sheet, and one `gallery/shared/` copy of the gallery page assets. Since 2.7.0: a fourth gallery, **`gallery/people/`** - fixed seeds on the plain node at its defaults (`PEOPLE` in `scripts/render_gallery.py`, same prose-hash gate), each card showing its seed and full prompt with a copy button (gallery/README.md -> "The people gallery"). Since 2.13.0: a **`costume`** dropdown on the Cosplayer node, shown only for a character with alternate looks (architecture.md -> "Choosing a look"). Since 2.14.0: `Full character` locks a canon age from `data/cosplay_ages.py` and invents nothing about the person the entry does not state (docs/cosplayer-notes.md -> "Ages", "Non-human heads and painted faces"). Since 2.15.0: every creature has a `subtle` accent line for the Subtle hybrid form, and Feral draws an animal pose and drops human limbs except for the `PERSON_BODIED` creatures (architecture.md -> "Feral must stop describing a person"); the main node has a Help page in `js/docs/` (a file there REPLACES the help ComfyUI builds from the tooltips, so the other nodes have none on purpose). Since 2.16.0: `data/scale_places.py` names what shows an extreme `size_scale` in each kind of place; a new built-in location must match one of its kinds, and a new object must be render-tested (architecture.md -> "`data/scale_places.py`").
- **In progress:** roster and coherence curation is the ongoing work, not a milestone - each release adds characters/creatures/archetypes and closes coherence bugs found by rendering them. `docs/suggested-additions.md` is the live backlog (under consideration / decided against / still to consider). Next: a way for an alternate look to carry its own `costume_back` (the main costumes with a chest emblem, cape or long coat are covered as of 2.21.0), and more slotted corpus phrases; both are seed-safe (a slot draws from its own stream; a back text touches only back views).
- **Recent releases** — one line each. **This list is a pointer, not a changelog:** the reasoning for every item is in `docs/history.md` (the sections are named there per release) and the full messages are in `git log`. Keep roughly the last eight and let older ones drop off; do not let an entry grow into a paragraph.
  - **2.21.0** - The picker keeps its scroll place (queueing, closing, stars, previews), and a **See looks** view shows every outfit of a character before you render it. New `gallery/looks/` page; its renders are optional (`OPTIONAL_KINDS` in `scripts/render_gallery.py`). 154 characters (Grand Theft Auto is a new franchise) and 114 alternate looks added, checked against the wikis. About 200 older characters got the object, power or build they are known for. New makeup, colour pairs, patterns and garments on the main node; no prints on leather. Random characters move. See docs/history.md -> "2.21.0".
  - **2.20.1** - Characters generate about 3x faster (constraint rules are looked up by index, `RULES_BY_TRIGGER` in `data/constraints.py`) and the test suite runs on all cores (`scripts/run_tests.py`). Every seed's output is unchanged. See docs/history.md -> "2.20.1".
  - **2.20.0** - `Full character` states the canon ethnicity (`data/cosplay_ethnicity.py`; docs/cosplayer-notes.md -> "Ethnicity"). A look may carry its own `physique` and `subject`. Emma Frost's Diamond form has a crystal head and hair, Gamora's green skin leads her text, every Giganta look is two hundred feet tall. New looks: Giganta, She-Hulk, the Absolute DC cast and other well-known comic suits; Red She-Hulk added. Random characters unchanged (Cosplayer Random picks move). See docs/history.md -> "2.20.0".
  - **2.19.0** - Looks that were only "with / without the mask" are now the `mask` toggle (clearer labels, same stored values; new `unmasked_costume` key), so Spider-Gwen and Gabimaru are masked by default; renamed looks still load by their old names. `Full character` unmasked shows the canon face (`physique` plus `unmasked_face`; architecture.md -> "The face under the mask"). Well-known mascots have a `Human version` look, which Random picks under *People only* wear; the two Pink Guards are one. Titania, Poison Ivy, Binary and Julia Carpenter looks redrawn from reference art. Picker: **Queue all looks**. Catwoman's Golden Age look is the purple dress and green cape. Random characters unchanged. See docs/history.md -> "2.19.0".
  - **2.18.0** - Added `covers_skin` suppression for head-to-toe masked suits so they omit stray `skin_tone` and `ethnicity` without losing build/height or `"People only"` status (fixes `Spider-Man`, `Deadpool`, `Boba Fett`, `Stormtrooper`, `Katana`, `Pinocchio` and ~67 more). Audited 28 existing cosplayers with canon fixes and alternate looks (incl. `Mitsuri Kanroji`, `Black Canary`, `Captain Marvel`, `Quiet`, `Mary Jane Watson`, `Emma Frost`), added 15 curated cosplayers (incl. `Dexter's Mom`, `Karolina Dean`, `Super Sonico`, `Ishtar`, `Charlotte Linlin`), and logged declines in `docs/suggested-additions.md`. Plain-node random characters unchanged; Cosplayer Random picks move. See docs/history.md -> "2.18.0".
  - **2.17.0** - Removed `"toolbox"` from `data/scale_places.py` (drawn as a man-high tool chest) and split `transit_travel` 12:8 into `transit_travel` + `transit_vehicle` so random `large` (7-9 ft) characters skip cramped vehicles and elevators; added 3 hair styles, 3 outerwear coats, 9 locations, 10 archetypes (incl. Volleyball Player), 13 creatures, 16 alternate cosplay looks (incl. Sara Pezzini's NYPD Detective), 22 new cosplayers (fighting games, comics/cartoons, movies, mascots), and character builds and descriptions better aligned to canon. Random characters move. See docs/history.md -> "2.17.0".
  - **2.16.0** - The object that shows a tiny, two-foot or giant size is now part of the place (`data/scale_places.py`), and random small people are drawn where such things live; giants stand in a whole native town; seven-to-nine-foot characters are `large` and may be indoors. Random characters without a size unchanged. See docs/history.md -> "2.16.0".
  - **2.15.0** - Subtle hybrid shows the creature, Feral animals stand like animals and person-shaped ones stay dressed, Turnaround drops what its framing refuses. Fuller text for the shortest costumes, new looks (Dirty Pair Flash, Bankai, Archangel and others), a view from behind uses the back of the costume and mask on the main node too, canon fixes to heads, hair, scars, sealed helmets and giant or tiny size from a full gallery audit, and a batch of film, cartoon, anime and game characters (Lonette, Daria, Kazuma Kiryu and others). The extreme `size_scale` tiers show their size (`_SCALE_SCENES`). Random characters unchanged except that a black outfit says "jet-black", not "monochrome" (Cosplayer and Creature Random picks and some creature clothes and poses move). See docs/history.md -> "2.15.0".
  - **2.14.0** - `Full character` is the canon character: fitting ages (18 for canon minors), no invented ethnicity, hair or makeup, and a heads-and-faces sweep (non-human heads, face paint, scars, bald heads). Dirty Pair, Anya Forger, M3GAN and other new characters. New places across most location families, Golfer and Baseball Player archetypes. Anthropomorphic creatures render as one body, not an animal beside a person. Random characters move. See docs/history.md -> "2.14.0".
- **Known gaps / next steps:** two deliberate, open items - not to be re-litigated without a fresh case (the old pockets-allowlist gap was measured and closed in 1.10.0): (1) a view from behind still draws a costume's front-facing detail (e.g. a chest emblem) on the back for any entry without a `costume_back` (opt-in since 2.0.0; 264 entries, no alternate look yet); never parse the front text for back clauses (the regex-over-prose trap), add `costume_back` (and `mask_back` for a mask that names its eyes) to the entry instead. (2) Costume text that asserts a body trait against an unpinned random field (e.g. "on a hulking frame" beside a random, unlocked `build`) - the `signature`/`physique` split that causes it is deliberate; measure again from scratch before touching it, a naive regex sweep has reported a wrong count here before. `docs/suggested-additions.md` is the live backlog for roster/field-option candidates.
- **Deep docs:** `docs/architecture.md` (deep reference — read before engine or data changes), `docs/history.md` (per-release investigation notes, 1.5.0+), `docs/usage.md`, `docs/cosplayer-notes.md`, `docs/creature-notes.md`, `docs/suggested-additions.md` (backlog), `docs/reference/*.md` (generated).

## Architecture in 60 seconds

- **Data-driven constraint engine.** `data/` modules define cosplayers, creatures, templates, and constraints. `nodes/identity_forge.py` is the engine that resolves dropdowns into coherent natural-language prose + structured JSON.
- **Preset layer nodes.** Optional nodes stack in front of Identity Forge: Archetype (themed looks), Creature (animal/monster/alien), Modifier (field tweaks), Cosplayer (fictional character costumes with canon-checked visual descriptions).
- **ComfyUI frontend extensions.** `js/` modules provide searchable dropdown widgets, live preview, the vault (save/load characters), and a searchable roster picker modal.
- **Generated reference docs.** `docs/reference/*.md` are regenerated from data by `scripts/generate_reference_docs.py` — commit them after data changes.
- **Gallery on `gh-pages`.** Sample renders and deployment manifests live on `gh-pages`; `gallery/.gitignore` keeps them off `main`. See `gallery/README.md` for local previews.

## Layout

| Directory | Purpose |
|-----------|---------|
| `data/` | Cosplayers, creatures, templates, constraints, fields, user options |
| `nodes/` | Engine + main node, cosplayer/creature/archetype/modifier nodes, vault save/load |
| `js/` | ComfyUI frontend extensions (widgets, preview, vault UI, cosplayer franchise filter) |
| `tests/` | Data validation, engine/creature/vault/gallery tests, a `comfy_api` stub (`comfy_stub/`) so node classes define outside ComfyUI, and a jsdom frontend suite (`frontend/`) |
| `scripts/` | Reference doc generator, JS data sync generator, frontend schema fixture generator, release stamper, gallery renderer + hash gate |
| `docs/` | Usage, architecture (deep reference), cosplayer/creature notes |
| `gallery/` | Sample render manifests and build scripts (images on `gh-pages` only) |
| `example_workflows/` | Ready-made workflows; ComfyUI lists them in its template browser. Build them in the real frontend (an isolated instance), never by hand: `widgets_values` order is positional |

## Build / test / run

```bash
# Validate data integrity
python tests/validate_data.py

# Run all tests on every core. THIS is the command and the CI gate (about a minute).
# Takes dotted names too (tests.test_vault), and --slowest 20.
python scripts/run_tests.py

# The same tests in one process. -t . makes `tests` a real subpackage, which is what
# guarantees tests/__init__.py registers the comfy_api stub before any node import.
python -m unittest discover -s tests -t . -v

# `pytest tests` also works as of 1.2.0 (rootdir conftest.py + a ComfyExtension
# export on the stub) and is a convenience, not the gate.

# Scan tracked markdown for categorical leaks (paths, private IPs, secrets).
# NOT the maintainer's denylist checker, which lives outside this repo.
python scripts/check_public_safety.py

# Lint. pyproject.toml pins ruff to the CI version (required-version); another
# local ruff refuses to run, so call the pinned one:
uvx ruff@0.15.11 check .

# Frontend jsdom suite (separate toolchain: npm ci once, then this)
npm run test:frontend

# Regenerate reference docs after data changes
python scripts/generate_reference_docs.py

# Regenerate the JS data blocks (GROUP_ORDER/FIELD_TO_GROUP/GENDER_POOLS in
# identity_forge.js, COSPLAYER_FRANCHISES in identity_forge_cosplayer.js)
python scripts/generate_js_data.py

# Regenerate the frontend test fixture after a node schema change
python scripts/dump_frontend_fixtures.py

# Stamp new roster entries with the current release (galleries sort by it)
python scripts/stamp_versions.py --stamp

# Check reference docs / JS data / frontend fixture / release stamps (CI/pre-commit)
python scripts/generate_reference_docs.py --check
python scripts/generate_js_data.py --check
python scripts/dump_frontend_fixtures.py --check
python scripts/stamp_versions.py --check

# Every pool value no gender can draw must be a listed exception (1.8.0)
python scripts/sweep_marginals.py --unreachable

# Check every roster entry's gallery image matches its current text (CI).
# Network-free. Rendering the ones it reports needs a running ComfyUI:
#   python scripts/render_gallery.py --missing --save-originals --publish
# It also fails on an image rendered but never published (1.10.0); fix with:
#   python scripts/render_gallery.py --publish-pending
# A deliberate prose-only change across the roster (2.0.0) is accepted, without
# re-rendering, by: python scripts/render_gallery.py --rehash
python scripts/render_gallery.py --check
```

## Conventions & gotchas

- Zero dependencies. Python ≥3.10. No pip installs required — pack drops into ComfyUI's `custom_nodes/`.
- Working principles (from `docs/architecture.md`): no bloat, no duplication, docs stay accurate, tooltips stay current, curate don't hoard.
- **Coherence checklist — run it BEFORE shipping any new value, phrase or rule** (each line is a class the maintainer found in renders; details in docs/history.md → "Round 2" / "Round 4"):
  1. *Hidden items get exposed.* Anything named must be visible in the finished garment (tattoo placement, legwear, belts, suspenders, body jewellery, necklace under a tie) — check it in `_fit_extras_to_garment` / `_visible_tattoo_placements` / `_wearable_legwear`, never before the outfit exists.
  2. *One named colour spreads to the whole outfit.* A garment phrase with several pieces must let `_colour_the_rest` colour the others; sets and suits stay matched; a pattern goes on the lead garment only, never on a set.
  3. *Men's defaults must read masculine.* New jewellery/hair/accessory values get a masculine trim or plain wording (`_MASCULINE_EXCLUDED_VALUES`, `_MASCULINE_JEWELRY_CLAUSES`); a man's single long braid, hoops, a thin headband and a neck scarf all rendered feminine.
  4. *Every value needs a place, a season, an age, a style and a body it fits* — gate it (style/place/season/age tables in `data/constraints.py`), and keep culls whole-family.
  5. *Framing vs pose, expression vs mood, look vs makeup detail* must agree.
  6. **Measure, don't eyeball:** `RoundFourQaTests` (incl. the final-state invariant: no unlocked field holds a value a live rule excludes), plus a before/after sweep of every field's marginals over a few thousand seeds per gender (no share moves you did not intend, nothing newly unreachable), then render the maintainer's flagged seeds again.
- After data changes: run `python scripts/generate_reference_docs.py` and commit the refreshed `docs/reference/*.md`.
- After adding a roster entry: also run `python scripts/stamp_versions.py --stamp` and commit `data/versions.py`. An unstamped entry sorts as though it had always shipped, and CI rejects it.
- **Release tags.** After a release PR merges, tag the merge commit (`git tag -a vX.Y.Z <sha> -m "X.Y.Z"`) and push that tag **by name** (`git push origin vX.Y.Z`). Never `git push --tags` — local-only backup tags exist and must not be published. Tags are for humans (compare links, `git checkout vX.Y.Z`); the Registry publish is driven by the `pyproject.toml` version, not by tags. First tags: `v1.2.0`, `v1.3.0`, `v1.4.0`.
- **Never read the data layer by importing it in a build script.** Importing runs `apply_user_*` at the bottom of each data module, which merges the maintainer's local `user_options.json` — an import-based generator bakes private entries into a committed, published file. `scripts/generate_js_data.py` and `scripts/stamp_versions.py` both parse the source with `ast` instead.
- **No alcohol, tobacco, smoking or drug items in anything generated, however iconic** (maintainer's standing rule; `tests/validate_data.py` rejects the words). The only exceptions are the Sommelier's wine and the Bartender's shaker; bar-type locations may stay. Leave the prop out or pick a different one.
- The data modules are large — always grep existing keys before adding a character/creature/archetype.
- Test fake keys in secret-scan must be realistic but contain "EXAMPLE" to hit the allowlist.
- Gallery images live ONLY on `gh-pages`; the manifest is rebuilt from published files (never deletes).
- Run tests with `scripts/run_tests.py`, or `unittest discover` with `-t .`. Without `-t .`, `tests/__init__.py` — which registers the `comfy_api` stub before any node module can import it — never runs first, and node-class-dependent tests silently behave as if ComfyUI were unavailable.
- After a node schema change (`define_schema()` in `nodes/*.py`): also run `python scripts/dump_frontend_fixtures.py` and commit the refreshed `tests/frontend/fixtures/nodes.json`. **Run it with plain `python`, never with a real ComfyUI on `sys.path`** — `IdentityForgeVaultLoad` would then list your own saved characters and commit them. The script refuses to run in that case; see architecture.md → the release-stamp/generator traps.

## Security

This file is **public-safe by default**. Never add local paths, credentials, personal data, infrastructure details, or subscription info.

Before pushing: run the maintainer's AGENTS.md denylist checker (kept outside this repo,
not a tracked file here) against `AGENTS.md` and `CLAUDE.md` — it must exit 0.

Deep design rationale, working principles, and data schemas: `docs/architecture.md`.

## Maintenance

**Update rule:** When you change the architecture, build/test commands, or conventions, update this AGENTS.md in the same commit. Keep under 200 lines. Link to `docs/architecture.md` for detail.

**CLAUDE.md:** One-line shim: `@AGENTS.md`.

**New-repo rule:** Create AGENTS.md in the first session a new repo is worked on.

**No-overlap rule:** Explanatory prose lives in one file. AGENTS.md = agent-facing summary; `docs/architecture.md` = deep reference. Identical build/test commands may be restated verbatim. Explanatory prose must not be duplicated — link instead.
