"""Optional user-supplied dropdown options (survive ``git pull``).

Drop a ``user_options.json`` in the pack root to add choices without editing the
source — so updates won't clobber them. Two sections, both optional::

    {
      "fields": {
        "ethnicity": ["Atlantean"],
        "hair_color": ["galaxy swirl", "holographic"],
        "location": ["a floating sky temple"]
      },
      "outfits": {
        "spacesuit": {
          "unisex": ["a sleek white EVA suit with a mirrored gold visor"],
          "female": ["a form-fitting flight suit with magnetic boots"],
          "male":   ["a bulky pressurized exosuit with chest controls"]
        }
      },
      "archetypes": {
        "Sky Pirate": {
          "gender": "Female", "outfit_style": "edgy alternative",
          "outfit_description": "a {color} longcoat over a leather bodice with brass buckles",
          "hair_color": "copper", "expression": "mischievous smile"
        }
      },
      "cosplayers": {
        "Custom Hero (My OC)": {
          "franchise": "Original", "gender": "Female",
          "costume": "a teal-and-silver bodysuit with a star emblem and white boots",
          "prop": "a glowing teal energy glaive held in one hand",
          "signature": {"hair_color": "electric blue", "hair_length": "long"},
          "physique": {"body_type": "athletic", "height": "tall"}
        },
        "Masked Vigilante (My OC)": {
          "franchise": "Original", "gender": "Male",
          "covers_face": true,
          "costume": "a matte-black tactical bodysuit with a grey chest sigil and a long cloak",
          "mask": "a full black helmet with narrow glowing eye slits",
          "physique": {"body_type": "athletic", "height": "tall"}
        }
      },
      "creatures": {
        "axolotl": {
          "class": "Marine Life", "palette": "pale pink",
          "head": "a wide-smiling axolotl head fringed with feathery external gills",
          "eyes": "tiny lidless dark eyes",
          "integument": "smooth translucent amphibian skin",
          "arms": "slender arms", "hands": "delicate four-fingered hands",
          "legs_feet": "small webbed feet", "tail": "a long finned tail"
        }
      }
    }

Reload the node / restart ComfyUI to apply. Notes:

* ``fields`` extends a dropdown's options. Every field can be extended *except*
  the control fields (``gender``, ``hair_color_scope``, ``location_setting``)
  and ``outfit_style`` / ``outfit_description`` — those are coupled to garment
  text and must go through the ``outfits`` section instead (see below).
* ``outfits`` adds a whole new outfit *style*: it registers the garment text
  **and** adds the style name to the ``outfit_style`` dropdown in one step, so
  the style can never be selected without clothing to back it. Buckets are
  ``unisex`` / ``female`` / ``male`` (any subset); ``unisex`` is always eligible,
  the gendered buckets are chosen by the ``wardrobe`` control. A style with no
  usable garment strings is skipped (it would otherwise emit an empty outfit).
* Custom hair colours appear only under the ``Full spectrum`` scope.
* For the three gender-specific fields (``bust``, ``facial_hair``,
  ``makeup_style``) custom options may not survive a live gender switch in the UI.
* ``archetypes`` adds presets to the Archetype node (same ``{field: value}``
  shape as the built-ins, list values and a ``variants`` block included;
  ``outfit_description`` may use ``{slot}`` costume placeholders). ``cosplayers`` adds characters to the Cosplayer node (keys:
  ``franchise``, ``gender`` Female/Male, ``costume`` text, optional ``prop`` (a
  signature held item, voiced as "holding …" when the node's prop toggle is on),
  optional ``signature`` / ``physique`` ``{field: value}`` maps). A user entry whose name matches a
  built-in overrides it. Run ``python tests/validate_data.py`` to check that your
  field values are valid options.
* **Masked characters (the ``mask`` flow — easy to get wrong).** For a full
  helmet/mask, set ``"covers_face": true`` *and* put the head covering in a
  separate ``"mask"`` string, keeping it **out** of ``costume`` (note the
  "Masked Vigilante" example above). ``covers_face`` hides the randomized
  face/hair so only the costume shows; the ``mask`` is appended to the costume in
  the node's default mode, but kept separate so its ``Unmask (show face)`` toggle
  can drop the mask and reveal the random head under the suit. Omit both
  ``covers_face`` and ``mask`` whenever the face is visible (an open cowl, body
  paint, a domino mask); a small mask named in ``costume`` can still come off with
  the toggle if ``"unmasked_costume"`` gives the same text without it.
* **Advanced cosplayer flags (all optional).** ``"covers_body": true`` — a full
  hard suit/armour hides bare skin, so worn jewellery/nails are suppressed
  (independent of the mask). ``"covers_hair": true`` — a hood/cowl encloses the
  scalp while the face shows, so randomized hair is dropped. ``"covers_skin": true``
  hides skin_tone and ethnicity on a fully masked head-to-toe cloth/spandex suit
  (build and height stay). ``"bald": true`` —
  a fully hairless head (also clears facial hair). ``"body_paint": true`` — the
  character's skin *is* the costume colour (e.g. painted aliens); add an
  optional ``"skin": "warm green"`` string to name the paint colour explicitly
  when it isn't obvious from the costume text. Only ``costume`` is required;
  every other key can simply be left out.

The file is parsed as plain JSON — no code is executed.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

#: 2.6.0: messages go to the logger like the rest of the pack (ComfyUI owns the
#: handlers); the logger name replaces the old '[IdentityForge]' prefix.
_LOG = logging.getLogger(__name__)

#: Default location of the user file: the pack root, next to __init__.py.
USER_OPTIONS_PATH = Path(__file__).resolve().parents[1] / "user_options.json"

#: Fields users may NOT extend through the flat ``fields`` section. Control
#: fields are engine-managed; ``outfit_style`` / ``outfit_description`` need
#: paired garment text, so they go through the ``outfits`` section instead.
_NOT_EXTENDABLE: frozenset[str] = frozenset({
    "gender", "hair_color_scope", "location_setting",
    "outfit_style", "outfit_description",
})

#: Garment buckets an ``outfits`` entry may define.
_OUTFIT_BUCKETS: tuple[str, ...] = ("unisex", "female", "male")

#: What the user file added, recorded as it merges: {field: {values}} and the set
#: of brand-new outfit styles. ``tests/validate_data.py`` subtracts these from its
#: strict shipped-data checks (family partitions, expected outfit-style sets) so a
#: user's perfectly legitimate additions don't read as data-integrity failures,
#: while drift in the *shipped* data is still caught. The engine also uses the
#: family-partition property: values outside every family (i.e. user additions)
#: are drawn via an implicit leftover family in ``_pick_family_weighted``.
USER_ADDED_FIELD_VALUES: dict[str, set[str]] = {}
USER_ADDED_OUTFIT_STYLES: set[str] = set()


def _clean_strings(values: Any) -> list[str]:
    """Return the usable, sentinel-free strings from a JSON list (else [])."""
    if not isinstance(values, list):
        return []
    return [v for v in values if isinstance(v, str) and v and v not in ("Random", "None")]


def _apply_fields(
    fields: dict[str, Any], field_definitions: dict[str, dict[str, Any]]
) -> int:
    """Merge the ``fields`` section into option pools, in place. Returns count."""
    added = 0
    for name, extra in fields.items():
        if name in _NOT_EXTENDABLE or name not in field_definitions:
            continue
        values = _clean_strings(extra)
        meta = field_definitions[name]
        for key in ("female_options", "male_options"):
            pool = meta.get(key)
            if isinstance(pool, list):
                for value in values:
                    if value not in pool:
                        pool.append(value)
                        USER_ADDED_FIELD_VALUES.setdefault(name, set()).add(value)
                        added += 1
    return added


def _apply_outfits(
    outfits: dict[str, Any],
    field_definitions: dict[str, dict[str, Any]],
    outfit_descriptions: dict[str, dict[str, list[str]]],
) -> int:
    """Register new outfit styles: merge garment text + add to the dropdown.

    A style is only added to the ``outfit_style`` dropdown if it carries at least
    one usable garment string, so the picker can never land on an empty outfit.
    Returns the number of garment strings added.
    """
    style_field = field_definitions.get("outfit_style")
    added = 0
    for style, buckets in outfits.items():
        if not isinstance(style, str) or not style or not isinstance(buckets, dict):
            continue
        cleaned = {b: _clean_strings(buckets.get(b)) for b in _OUTFIT_BUCKETS}
        if not any(cleaned.values()):  # nothing usable — skip the dangling key
            continue

        if style not in outfit_descriptions:
            USER_ADDED_OUTFIT_STYLES.add(style)
        target = outfit_descriptions.setdefault(style, {})
        for bucket, values in cleaned.items():
            if not values:
                continue
            pool = target.setdefault(bucket, [])
            for value in values:
                if value not in pool:
                    pool.append(value)
                    added += 1

        # Register the style in the dropdown (both gender pools) now that it has
        # garment text behind it.
        if style_field is not None:
            for key in ("female_options", "male_options"):
                pool = style_field.get(key)
                if isinstance(pool, list) and style not in pool:
                    pool.append(style)
    return added


def apply_user_options(
    field_definitions: dict[str, dict[str, Any]],
    outfit_descriptions: dict[str, dict[str, list[str]]] | None = None,
    path: Path | None = None,
) -> int:
    """Merge ``user_options.json`` additions in place. Returns options added.

    Processes the ``fields`` section (dropdown extensions) and, when
    ``outfit_descriptions`` is provided, the ``outfits`` section (new outfit
    styles with their garment text). Fails closed — warns and changes nothing —
    on a missing or malformed file, so a typo can never break node loading.
    """
    path = path or USER_OPTIONS_PATH
    if not path.is_file():
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:  # malformed JSON or unreadable
        _LOG.warning(f"Ignoring {path.name}: {exc}")
        return 0
    if not isinstance(data, dict):
        return 0

    added = 0
    fields = data.get("fields")
    if isinstance(fields, dict):
        added += _apply_fields(fields, field_definitions)

    outfits = data.get("outfits")
    if isinstance(outfits, dict) and outfit_descriptions is not None:
        added += _apply_outfits(outfits, field_definitions, outfit_descriptions)

    if added:
        _LOG.info(f"Loaded {added} custom option(s) from {path.name}.")
    return added


def _load_user_section(path: Path, section: str) -> dict[str, Any]:
    """Return the dict ``section`` of the user JSON, or {} on any problem.

    Fails closed (warns, returns {}) on a missing/malformed file so a typo can
    never break node loading.
    """
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        _LOG.warning(f"Ignoring {path.name}: {exc}")
        return {}
    block = data.get(section) if isinstance(data, dict) else None
    return block if isinstance(block, dict) else {}


def _clean_field_map(value: Any) -> dict[str, str]:
    """Keep only ``{str: non-empty str}`` pairs from a JSON object (else {})."""
    if not isinstance(value, dict):
        return {}
    return {f: v for f, v in value.items() if isinstance(f, str) and isinstance(v, str) and v}


def _clean_preset(value: Any) -> dict[str, Any]:
    """An archetype field map: ``{field: text}`` or ``{field: [text, ...]}`` (2.6.0).

    A list is a seed-picked choice, as in the built-ins; non-text entries are dropped.
    """
    if not isinstance(value, dict):
        return {}
    out: dict[str, Any] = {}
    for field, v in value.items():
        if not isinstance(field, str):
            continue
        if isinstance(v, str) and v:
            out[field] = v
        elif isinstance(v, list) and (items := [x for x in v if isinstance(x, str) and x]):
            out[field] = items
    return out


def apply_user_archetypes(archetypes: dict[str, dict], path: Path | None = None) -> int:
    """Merge the ``archetypes`` section of ``user_options.json`` in place.

    Each entry is a ``{field: value}`` preset (same shape as the built-ins;
    ``outfit_description`` may carry ``{slot}`` placeholders). A user entry whose
    name matches a built-in overrides it. Values are not strictly validated here
    — the engine's gender gate and constraints handle stray values at runtime,
    and ``tests/validate_data.py`` reports any invalid options. Returns count.
    """
    path = path or USER_OPTIONS_PATH
    added = 0
    for name, preset in _load_user_section(path, "archetypes").items():
        if not isinstance(name, str) or not name or not isinstance(preset, dict):
            continue
        cleaned: dict[str, Any] = _clean_preset(preset)
        variants = preset.get("variants")
        if isinstance(variants, dict):
            kept = {g: v for g in ("Female", "Male") if (v := _clean_preset(variants.get(g)))}
            if kept:
                cleaned["variants"] = kept
        if not cleaned:
            continue
        dropped = sorted(set(preset) - set(cleaned))
        if dropped:
            _LOG.warning("Archetype %r: ignored %s (values must be text, a list of text, "
                         "or a variants block).", name, ", ".join(dropped))
        archetypes[name] = cleaned
        added += 1
    if added:
        _LOG.info(f"Loaded {added} custom archetype(s) from {path.name}.")
    return added


#: Anatomy slots a ``creatures`` entry may fill (besides ``class`` / ``palette``).
_CREATURE_SLOTS: tuple[str, ...] = (
    "head", "eyes", "integument", "arms", "hands", "legs_feet", "wings", "tail", "extras",
)


def apply_user_creatures(creatures: dict[str, dict], path: Path | None = None) -> int:
    """Merge the ``creatures`` section of ``user_options.json`` in place.

    Each entry needs a ``class`` (which "Random - <class>" pool it joins), a
    ``palette`` (default integument colour) and the three core slots ``head`` /
    ``eyes`` / ``integument``; the limb / tail / wing / extras slots are optional.
    Slot text is free-form prose (not validated against ``data/fields.py`` — the
    species group has its own prose path), but it reaches the prompt, so keep it
    plain ASCII. A user entry whose name matches a built-in overrides it. Returns
    the number of creatures added. ``tests/validate_data.py`` checks the structure.
    """
    path = path or USER_OPTIONS_PATH
    added = 0
    for name, entry in _load_user_section(path, "creatures").items():
        if not isinstance(name, str) or not name or not isinstance(entry, dict):
            continue
        # The three core slots plus class/palette are what make a creature renderable.
        record: dict[str, str] = {}
        for key in ("class", "palette", "head", "eyes", "integument"):
            value = entry.get(key)
            if not isinstance(value, str) or not value:
                break
            record[key] = value
        else:
            for slot in _CREATURE_SLOTS:
                if slot in record:
                    continue
                value = entry.get(slot)
                if isinstance(value, str) and value:
                    record[slot] = value
            creatures[name] = record
            added += 1
            continue
        _LOG.warning(f"Skipping creature {name!r}: needs class, palette, "
              f"head, eyes and integument.")
    if added:
        _LOG.info(f"Loaded {added} custom creature(s) from {path.name}.")
    return added


def _clean_looks(value: Any) -> list[Any]:
    """Alternate looks (2.6.0): plain costume strings, or overlay dicts with a costume.

    An overlay may also set the per-look keys the built-ins use (``mask``,
    ``signature``, ``covers_face`` and so on); ``tests/validate_data.py`` reports a
    key the node does not read.
    """
    if not isinstance(value, list):
        return []
    looks: list[Any] = []
    for look in value:
        if isinstance(look, str) and look:
            looks.append(look)
        elif isinstance(look, dict) and isinstance(look.get("costume"), str) and look["costume"]:
            overlay = {k: v for k, v in look.items() if isinstance(k, str)}
            if "signature" in overlay:
                overlay["signature"] = _clean_field_map(overlay["signature"])
            looks.append(overlay)
    return looks


def apply_user_cosplayers(cosplayers: dict[str, dict], path: Path | None = None) -> int:
    """Merge the ``cosplayers`` section of ``user_options.json`` in place.

    Each entry needs a ``costume`` string (the only required key); ``franchise``
    defaults to "", ``gender`` to "Female" (used only for Random scoping),
    ``covers_face`` to ``False`` (set ``True`` for a fully masked head, and put the
    head covering in ``mask`` — see the module docstring), an optional ``prop``
    (a signature held item, emitted only when the Cosplayer node's prop toggle is
    on), and ``signature`` / ``physique`` to empty maps. The advanced flags
    ``covers_body`` / ``covers_hair`` / ``covers_skin`` / ``bald`` / ``body_paint`` (bools) and
    ``skin`` (body-paint colour text) are honoured when present and omitted
    otherwise, matching the built-in schema — see the module docstring for what
    each does. A user entry whose name matches a built-in overrides it. Returns
    the number of characters added.
    """
    path = path or USER_OPTIONS_PATH
    added = 0
    for name, entry in _load_user_section(path, "cosplayers").items():
        if not isinstance(name, str) or not name or not isinstance(entry, dict):
            continue
        costume = entry.get("costume")
        if not isinstance(costume, str) or not costume:
            continue  # costume is what drives the look; an entry without it is useless
        gender = entry.get("gender")
        franchise = entry.get("franchise")
        record: dict[str, Any] = {
            "franchise": franchise if isinstance(franchise, str) else "",
            "gender": gender if gender in ("Female", "Male") else "Female",
            # 1.5.5: was bool(...), so "covers_face": "false" (a string) coerced
            # to True -- the same mistake the covers_body/covers_hair/bald/
            # body_paint flags below already avoid with `is True`.
            "covers_face": entry.get("covers_face") is True,
            "costume": costume,
            "signature": _clean_field_map(entry.get("signature")),
            "physique": _clean_field_map(entry.get("physique")),
        }
        # Optional free-text keys follow the built-in schema: OMITTED when unused,
        # never stored as "" (validate_data treats an empty string as an error and
        # a present-but-empty 'mask' as a mask/covers_face mismatch).
        for optional_key in ("mask", "prop", "eyes", "skin", "costume_back", "mask_back",
                             "unmasked_costume", "unmasked_face"):
            value = entry.get(optional_key)
            if isinstance(value, str) and value:
                record[optional_key] = value
        # 2.6.0: the lead noun for a non-human head, voiced "a short <subject>", so an
        # article or trailing full stop the user typed would be doubled; drop them.
        subject = entry.get("subject")
        if isinstance(subject, str):
            words = subject.strip().rstrip(".,").split()
            if words and words[0].lower() in ("a", "an", "the"):
                words = words[1:]
            if words:
                record["subject"] = " ".join(words)
        looks = _clean_looks(entry.get("costumes"))
        if looks:
            record["costumes"] = looks
            weights = entry.get("costume_weights")
            if (isinstance(weights, list) and len(weights) == 1 + len(looks)
                    and all(isinstance(w, (int, float)) and not isinstance(w, bool)
                            and w > 0 for w in weights)):
                record["costume_weights"] = weights
            elif weights is not None:
                _LOG.warning("Cosplayer %r: ignored costume_weights (needs one positive "
                             "number per look: the costume, then each alternate).", name)
            names = entry.get("costume_names")
            if (isinstance(names, list) and len(names) == len(looks) == len(set(map(str, names)))
                    and all(isinstance(n, str) and n.strip() for n in names)):
                record["costume_names"] = [n.strip() for n in names]
            elif names is not None:
                _LOG.warning("Cosplayer %r: ignored costume_names (needs one different "
                             "name per alternate in costumes).", name)
        # Advanced bool flags, likewise omitted unless explicitly true so user
        # records mirror the built-in shape (built-ins never carry a False flag).
        for flag in ("covers_body", "covers_hair", "covers_skin", "bald", "body_paint"):
            if entry.get(flag) is True:
                record[flag] = True
        cosplayers[name] = record
        added += 1
    if added:
        _LOG.info(f"Loaded {added} custom cosplayer(s) from {path.name}.")
    return added
