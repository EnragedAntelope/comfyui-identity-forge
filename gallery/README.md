# Sample galleries

Five sibling galleries: one per preset node, one for the cosplayers' alternate looks and one for
the plain node:

| Folder | Entries from | Live page |
| --- | --- | --- |
| [`cosplay/`](cosplay/) | `data/cosplayers.py` | [cosplay gallery](https://enragedantelope.github.io/comfyui-identity-forge/gallery/cosplay/) |
| [`looks/`](looks/) | `costumes` in `data/cosplayers.py` (one image per alternate look) | [alternate looks gallery](https://enragedantelope.github.io/comfyui-identity-forge/gallery/looks/) |
| [`archetypes/`](archetypes/) | `data/templates.py` (`ARCHETYPES`) | [archetype gallery](https://enragedantelope.github.io/comfyui-identity-forge/gallery/archetypes/) |
| [`creatures/`](creatures/) | `data/creatures.py` (`CREATURES`) | [creature gallery](https://enragedantelope.github.io/comfyui-identity-forge/gallery/creatures/) |
| [`people/`](people/) | `PEOPLE` in `scripts/render_gallery.py` | [people gallery](https://enragedantelope.github.io/comfyui-identity-forge/gallery/people/) |

**Images live only on the `gh-pages` branch.** `gallery/.gitignore` blocks `images/`
on `main`, so cloning or pulling the repo never drags down hundreds of megabytes of
samples. Page sources and scripts live on `main`; publishing copies the pages across.
Each gallery's `manifest.json` is deployment output on `gh-pages`, rebuilt from the
images actually published there. It is ignored on `main` so a stale snapshot cannot
misreport coverage. `gallery/render_manifest.json` is separate: it stays tracked as
the render hash gate.

For a local gallery preview, generate its manifest against your local optimized JPEGs:

```bash
python gallery/cosplay/build_manifest.py --images gallery/cosplay/images
```

---

## The people gallery (2.7.0)

The original point of the pack is random people, and the roster galleries cannot show
them: a person has no name to file the image under. So each sample is a **fixed seed** on
the plain Identity Forge node, with no preset node and every widget at its schema default
except the gender. Its card shows the seed and gender, and the full prompt the node wrote
with a copy button, so a viewer can reproduce the prompt exactly on a fresh node. The
seeds were scouted so the set spans gender, age, outfit style and indoor/outdoor places.

The samples go through the same render gate as the roster: `render_gallery.py` resolves
them in-process, hashes the prose, and `--check` reports a sample stale when an engine
change moves what its seed draws. Re-render it, or pick a new seed if the spread suffers.
The page needs no release stamps (a seed is not a roster entry; the sort controls stay
hidden) and ships no cycle workflow (the card carries everything needed).

---

## The alternate looks gallery (2.21.0)

One card per look a character can wear besides the main one, named `Batman - Batman Beyond`.
Each image uses its character's own seed and pins, so it is the same person in different
clothes. The cards print the outfit text, so the page is useful before anything is rendered. On
the cosplay page a character with looks carries a badge, and its enlarged view shows a strip of
them. The in-node picker uses the same images in its **See looks** view.

These renders are **optional** (`OPTIONAL_KINDS` in `scripts/render_gallery.py`): a look with no
image is reported but never fails `--check`, and a plain `--missing` skips them. An image that no
longer matches its text, or was never published, does fail.

```bash
python gallery/looks/publish.py --pages-only                                  # the page, before any render
python gallery/cosplay/publish.py --pages-only                                # its link and badges
python scripts/render_gallery.py --kind looks --entry "Batman" --publish      # every look of one character
python scripts/render_gallery.py --kind looks --missing --publish             # all that are left
```

### Pausing a long run

- **Stop:** press Ctrl+C at any time. Every finished image is already on disk (`gallery/.render_out/`) and
  recorded; only the one being drawn is lost.
- **Continue:** run the same command again, also after a restart of ComfyUI or the computer. It does what is left.
  A list of `--entry` names needs `--missing --stale` for that; without them it renders every name again.
- **Restart ComfyUI only:** no need to stop. The script waits up to ten minutes for it and redoes the lost image.
- **Publish:** leave `--publish` off to look at the images first. `python scripts/render_gallery.py --publish-pending`
  publishes everything finished so far, whichever run made it.
- With `--publish`, add `--limit 200` and repeat: a run publishes at its end, so this publishes batch by batch.

Do not delete `gallery/.render_out/` before publishing: it holds the only copies the publish step reads.

---

## Publishing

Double-click `update_gallery.bat` in the gallery you want, or drag a folder of images
onto it. It asks for a source folder and a mode, then optimizes, commits and pushes in
one pass. Everything it does is also available directly:

```bash
python gallery/cosplay/publish.py --source <folder>              # add missing only
python gallery/cosplay/publish.py --source <folder> --overwrite  # also replace existing
python gallery/cosplay/publish.py --source <folder> --dry-run    # report, change nothing
```

Name each source file after the entry it depicts — `Batman.jpeg`, `Elven Ranger.png`,
`wolf.jpeg`. Matching ignores case-insensitive whitespace differences and a trailing
period (Windows strips it, so the entry `C.C.` is stored as `C.C.jpeg`). A file that
matches no entry is **reported and skipped**, never published under a name no dropdown
can reach — that catches typos before they reach the site.

`.jpeg`, `.jpg`, `.png` and `.webp` sources are all accepted; everything is re-encoded
to JPEG at 600px wide, quality 80.

---

## Release stamps and the "Newest first" sort

Each page offers **A–Z** or **Newest first**, plus a **New in `<version>`** filter, because
every roster entry carries the release it first shipped in. That lives in `data/versions.py`,
written by `scripts/stamp_versions.py` and gated in CI:

```bash
python scripts/stamp_versions.py --stamp   # after adding entries; commit data/versions.py
python scripts/stamp_versions.py --check   # what CI runs
```

`build_manifest.py` copies the stamps into `manifest.json` as `added`, alongside a top-level
`version` and `releases` list. The page **ranks by position in `releases`**, never by parsing
the version strings — `"0.10.0"` sorts before `"0.9.0"` as text.

Both controls hide themselves when the manifest does not carry the fields, so a page served an
older (`schema_version: 1`) manifest silently falls back to plain A–Z rather than showing a
control that cannot do anything. That means the pages and the manifests can be published
independently, in either order.

A **user-added** entry has no stamp. It sorts as oldest and never appears under "New in", which
is the right failure mode — it has no image on `gh-pages` either.

---

## Editing the page files

`gallery.js` and `style.css` exist once, in `gallery/shared/` (2.6.0; they used to be three
copies). Each `index.html` links `../shared/`, and every `publish.py` stages that folder to
`gallery/shared/` on `gh-pages` beside its own page, so a fix lands once and any gallery's
publish ships it to every gallery. `SharedPageAssetsTests` in `tests/test_gallery.py` fails if a
per-gallery copy comes back. It also checks that every `$('#id')` the script reaches for exists
in each gallery's `index.html` - a lookup returning `null` is how the "Clear search" button sat
dead for several releases without anyone noticing.

---

## The safety model

This is the part worth reading before changing anything.

- **`gh-pages` is the source of truth for what is published.** The manifest is rebuilt
  from the files actually on the branch *after* staging — never from your source folder.
- **Your source folder only ever adds or overwrites.** An entry you did not supply an
  image for is not touched, not re-encoded, and not deleted. If a Batman image is
  already live and there is no Batman file in your source folder, nothing happens to it.
- **Nothing is deleted unless you ask.** `--prune-orphans` is off by default, is not
  wired into the `.bat`, and even then removes only images whose filename matches *no
  roster entry at all* — a character that was renamed or deleted in the data. Never one
  that is merely absent from this run.
- **Your working tree is never touched.** Publishing checks `gh-pages` out into a
  temporary `git worktree` and removes it afterwards. It does not stash, and it does not
  switch the branch you are sitting on.

> The predecessor (`deploy.py`, removed at 0.80.0) built the manifest from the *source
> folder*. Pointing it at a folder of five new images marked every other entry
> image-less, and its prune step would then have deleted them all from the branch. That
> is the failure this design exists to make impossible.

Check coverage any time without changing anything:

```bash
python gallery/cosplay/cross_reference.py     # what still needs an image, what is orphaned
```

---

## One copy per gallery, deliberately

Each gallery owns its scripts rather than importing a shared package. The four Python
files are **byte-identical outside their docstring and their `GALLERY CONFIG` block** —
that block is where the data module, the roster accessor and the page file list live.

**If you fix a bug or make an improvement in one, port it to the others.**
`tests/test_gallery.py::CopiesStayInSyncTests` enforces this: it strips the docstring
and config block, neutralises the gallery name, and fails if the remaining code differs.
You cannot land a one-gallery fix by accident.

`tests/test_gallery.py::BatchLauncherTests` guards the `.bat` files against the failure
modes that broke a shipped installer once already — every exit path pauses, no
parenthesised `if` blocks, ASCII only, and CRLF enforced by `.gitattributes`.

---

## Adding another gallery

1. Copy a gallery folder wholesale.
2. Edit only the `GALLERY CONFIG` block in each of the four `.py` files: `GALLERY_KIND`,
   the data import, `entry_names()`, `entry_meta()`, and `PAGE_FILES`.
3. Update the title, subtitle and search placeholder in `index.html`.
4. Add the new kind to `KINDS` in `tests/test_gallery.py` (and to `ROSTER_KINDS` if it
   is built from a stamped roster with a downloadable workflow), and to `KINDS` and
   `entries_for()` in `scripts/render_gallery.py`.
5. Run `python gallery/<kind>/cross_reference.py` — it should list every entry as
   missing. That is the empty gallery, ready for its first publish.
