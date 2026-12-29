"""IdentityForgeCosplayer node — fictional characters as a worn cosplay look.

Pick (or randomize) a fictional character and emit a JSON document of overrides.
Wire its ``character_json`` output into the ``archetype_json`` input of an
:class:`~nodes.identity_forge.IdentityForge` node. The character's costume defines
the *look* and IdentityForge randomizes the person underneath, so every run is a
different individual cosplaying the same character.

Presets chain: connect another preset's ``character_json`` into the optional
``upstream`` input and they stack into one document (this node wins on overlap),
so Archetype and Cosplayer nodes can all stay wired at once. Set a node to
``None`` and it simply passes its upstream through.

Two look levels:

* **Costume only** (default) — only the costume and a few signature look traits
  (hair, eyes) are sent, so body, face, and demographics stay free to randomize.
  This is the "a random person cosplaying X" mode.
* **Full character** — also locks the character's physique (body type, height,
  skin tone, ...), a fitting age (``data/cosplay_ages.py``) and the canon ethnicity
  (``data/cosplay_ethnicity.py``), and says nothing else the entry does not state; the mouth, expression, pose
  and scene still randomize.

Full-mask characters (``covers_face``) carry their head covering in a separate
``mask`` field. The node's ``mask`` widget defaults to keeping it on (face/hair
suppressed); ``"Unmask (show face)"`` drops it so the head shows under the suit - a
helmet-off look: randomized in Costume only, the canon face in Full character where
the entry gives one. A domino or half mask written into the costume text comes off
too when the entry has ``unmasked_costume``; other face-visible characters ignore it.

Characters with a signature held prop (Thor's hammer, Captain America's shield)
carry it in an optional ``prop`` field. The ``props`` widget is **off by default**
("worn, not held" stays the norm); ``"Include signature prop"`` emits the prop as
the hidden ``held_item`` lock, voiced downstream as "holding …". It is a no-op for
characters without a ``prop``.

When the signature object is *worn* in the costume rather than held (a bullwhip
coiled on a belt, swords sheathed at a hip), the entry also carries an optional
``prop_costume``: the identical look with that object removed. Switching the prop
on swaps it in, so the item moves from the belt to the hand instead of rendering
twice. See ``build_cosplayer_json``.

The *person's* gender is chosen on the IdentityForge node, independent of the
character's, so crossplay (e.g. a man cosplaying a female character) works: the
downstream gender gate drops any value invalid for the chosen gender. The source
character's gender here only scopes the "Random — female / male" picks.

The engine half (:func:`build_cosplayer_json`) is a pure function, testable
without ComfyUI.
"""
from __future__ import annotations

import logging

from collections import OrderedDict
import json
import random
import re
from typing import Any

# Dual import: package-relative inside ComfyUI, absolute when run standalone.
#: 1.2.0: runtime messages go to the logger, not stdout. ComfyUI owns root
#: logging configuration, so there is deliberately no handler and no
#: logging.basicConfig() call here. The logger NAME carries what the old
#: '[NodeName]' message prefix used to say, so those prefixes went with them.
_LOG = logging.getLogger(__name__)

try:
    from ..data.cosplayers import (
        COSPLAYERS, get_cosplayer, get_cosplayer_names,
        get_cosplayer_categories,
    )
    from ..data.cosplay_ages import COSPLAY_AGES, DEFAULT_RANGE
    from ..data.cosplay_ethnicity import canon_ethnicity
    from ..data.fields import FERAL_POSES, FIELD_DEFINITIONS
    from .identity_forge import (
        group_fields, merge_preset_documents, _FULL_COVER_RE, _SPECIES_GROUP, _FORM_FERAL,
    )
    from .identity_forge_creature import _suppression
except ImportError:  # pragma: no cover — standalone/test context
    from data.cosplayers import (
        COSPLAYERS, get_cosplayer, get_cosplayer_names,
        get_cosplayer_categories,
    )
    from data.cosplay_ages import COSPLAY_AGES, DEFAULT_RANGE
    from data.cosplay_ethnicity import canon_ethnicity
    from data.fields import FERAL_POSES, FIELD_DEFINITIONS
    from nodes.identity_forge import (
        group_fields, merge_preset_documents, _FULL_COVER_RE, _SPECIES_GROUP, _FORM_FERAL,
    )
    from nodes.identity_forge_creature import _suppression

try:
    from comfy_api.latest import io  # type: ignore[import-not-found]
    _COMFY_AVAILABLE: bool = True
except ImportError:  # pragma: no cover — exercised only outside ComfyUI
    _COMFY_AVAILABLE = False

#: Sentinels for the character combo.
_NONE = "None"
_RANDOM_ANY = "Random — any"
_RANDOM_FEMALE = "Random — female"
_RANDOM_MALE = "Random — male"
_RANDOM_POOLS: dict[str, str | None] = {
    _RANDOM_ANY: None,        # any source gender
    _RANDOM_FEMALE: "Female",
    _RANDOM_MALE: "Male",
}

#: Look-level options.
_COSTUME_ONLY = "Costume only"
_FULL = "Full character"

#: Mask options (only affect ``covers_face`` characters).
_MASK_DEFAULT = "Default"
_MASK_OFF = "Unmask (show face)"

#: Signature-prop options (only affect characters that carry a ``prop``).
_PROP_OFF = "No prop"
_PROP_ON = "Include signature prop"

#: The `costume` widget (2.13.0): the canonical look, a per-seed roll, or an
#: alternate by its own name. Stored by name, so reordering a pool is harmless.
_LOOK_MAIN = "Main look"
_LOOK_RANDOM = "Random look (by seed)"

#: Random-scope sentinel: no franchise/category limit on the Random picks.
_SCOPE_ANY = "Any"

#: The one ``body_plan`` value. A named fictional beast whose canonical form is a body
#: **a person cannot occupy** -- a quadruped, a serpent, a six-legged sky bison -- so
#: the mascot-suit reading ("a person inside a Pikachu suit") is not available and the
#: whole ``covers_face`` + ``mask`` + body-as-costume idiom renders it wrong: as a
#: human in a fur suit, with human demographics, human proportions, jewellery and a
#: "He *wears* a ... body" verb.
#:
#: Such an entry emits the Creature node's ``Species & Anatomy`` payload instead of a
#: costume, so the engine's existing species prose path and Feral suppression handle
#: it. There is deliberately no second value: ``body_plan`` is a switch onto that
#: path, not a taxonomy. Which characters qualify is settled in
#: docs/architecture.md -> "Animal characters split four ways".
_FERAL = "feral"

#: Entry keys carrying anatomy for a feral entry. ``mask`` -> the ``head`` slot and
#: ``costume`` -> the ``integument`` slot are REUSED rather than renamed, so
#: ``_pick_look``, ``entry_hash``, the Masked / Mascot / Non-human scopes and the
#: gallery keep working on a feral entry untouched. Everything else goes in
#: ``anatomy``, keyed by the Creature node's own slot names.
_FERAL_HEAD_SLOT = "head"
_FERAL_INTEGUMENT_SLOT = "integument"

#: Special Random scopes that filter the pool by a character *attribute* instead of
#: its franchise category. They are offered ahead of the franchise categories in the
#: node's ``random_scope`` dropdown and combine with the gender scope. Each maps to a
#: predicate over a cosplayer entry. "Non-human / colored" reuses the body-paint
#: detector (an all-over non-natural skin/fur/scale colour) plus the explicit
#: ``skin``/``body_paint`` overrides; "Masked" keys off ``covers_face``. Kept in the
#: node (not the data layer) so ``get_cosplayer_names`` stays a pure franchise filter.
def _scope_is_giant(entry: dict) -> bool:
    return entry.get("size_scale") in ("giant", "large")


def _scope_is_tiny(entry: dict) -> bool:
    return entry.get("size_scale") == "tiny"


def _scope_is_masked(entry: dict) -> bool:
    # A feral entry sets covers_face (that is what drops the human head), but it is
    # not *masked* -- there is no person wearing anything. It has its own scope, and
    # docs/reference/cosplayers.md already makes the same distinction (`beast`, not
    # `masked`), so the scopes must agree with it. Same for the mascot scope below.
    return bool(entry.get("covers_face")) and entry.get("body_plan") != _FERAL


def _scope_is_nonhuman(entry: dict) -> bool:
    override = entry.get("body_paint")
    if override is not None:
        return bool(override)
    if entry.get("skin"):
        return True
    return bool(_BODY_PAINT_RE.search(entry.get("costume", "")))


def _scope_is_mascot(entry: dict) -> bool:
    """A full head-and-body covering: a person inside a mascot/creature suit.

    0.82.0, proposed in docs/suggested-additions.md and finally built. Derived
    from the two flags rather than a new schema key, so it counts
    ``user_options.json`` additions and self-maintains as the roster grows -- and
    because it is a *filter over the existing pool* it adds no entries and cannot
    shift any field's distribution. Bias-free by construction.

    It earns its place on discoverability: the entries this predicate matches
    (Pikachu, the TMNT, Bugs Bunny, Godzilla, Moogle, Teemo, ...) had no way to
    be found short of luck.

    Feral entries are excluded (0.95.0). They carry both flags too, but the scope means
    *a person inside a suit*, which is precisely what a feral entry is not -- and the
    two scopes would otherwise overlap completely, so picking "Mascot / full-suit"
    could hand you a bantha.
    """
    return (bool(entry.get("covers_body")) and bool(entry.get("covers_face"))
            and entry.get("body_plan") != _FERAL)


def _scope_is_feral(entry: dict) -> bool:
    """A named beast rendered as itself -- see :data:`_FERAL` and ``body_plan``.

    Derived from the schema key rather than hand-listed, exactly like
    :func:`_scope_is_mascot`: it is a *filter over the existing pool*, so it adds no
    entries, cannot shift any field's distribution, and counts ``user_options.json``
    additions for free.
    """
    return entry.get("body_plan") == _FERAL


_SPECIAL_SCOPES: "dict[str, Any]" = {
    "Giant characters": _scope_is_giant,
    "Tiny characters": _scope_is_tiny,
    "Non-human / colored": _scope_is_nonhuman,
    "Masked": _scope_is_masked,
    "Mascot / full-suit": _scope_is_mascot,
    "Beast / non-humanoid": _scope_is_feral,
}


def _pool_is_people(entry: dict) -> bool:
    return not _pool_is_mascot_or_beast(entry) or _human_look_name(entry) is not None


def _pool_is_mascot_or_beast(entry: dict) -> bool:
    return _scope_is_mascot(entry) or _scope_is_feral(entry)


#: `random_pool` widget values (1.1.0): a POSITIVE attribute filter over the same
#: Random pool `random_scope` narrows, composing with it rather than replacing it --
#: `random_scope` stays single-select, so "Marvel, no mascots" stays reachable as
#: scope + pool together. Reuses `_scope_is_mascot`/`_scope_is_feral` rather than new
#: detection logic, so it self-maintains as the roster grows exactly like those two
#: random_scope entries do. "All characters" applies no filter and reproduces
#: pre-1.1.0 picks seed-for-seed; together the other two cover any fixed scope. They
#: overlap only on mascots with a human look (2.19.0), which "People only" wears. Mirrored verbatim by the Phase 4 picker modal (a later,
#: separate task) -- do not rename any of the three strings.
_POOL_ALL = "All characters"
_POOL_PEOPLE = "People only — no mascot suits or beasts"
_POOL_MASCOT = "Mascot suits and beasts only"

_POOL_PREDICATES: "dict[str, Any]" = {
    _POOL_PEOPLE: _pool_is_people,
    _POOL_MASCOT: _pool_is_mascot_or_beast,
}

#: Minimum roster size for a franchise to earn its own Random scope. The nine
#: broad categories leave the biggest ones unbrowsable (Video Games alone is 268
#: characters), but exposing all 263 franchises does not work either: 135 of them
#: are singletons and would each return one fixed character forever -- the reason
#: franchise scoping was scoped and rejected once before. A threshold keeps only
#: the franchises deep enough for a Random pick to feel random.
_FRANCHISE_SCOPE_MINIMUM: int = 8

#: Prefix so franchise scopes read as one family in the dropdown, sorted together
#: and visibly distinct from the attribute scopes and the broad categories.
_FRANCHISE_SCOPE_PREFIX = "Franchise: "


def _build_franchise_scopes() -> "dict[str, Any]":
    """Derive ``{"Franchise: X": predicate}`` for every franchise big enough to browse.

    Built from :data:`COSPLAYERS` at import, so it picks up ``user_options.json``
    additions and self-maintains as the roster grows -- no hand-kept list to drift.
    Franchises whose name is already a broad category (Marvel, DC, Star Wars) are
    skipped: they would be an exact duplicate of the category entry.
    """
    counts: dict[str, int] = {}
    for entry in COSPLAYERS.values():
        franchise = entry.get("franchise", "")
        if franchise:
            counts[franchise] = counts.get(franchise, 0) + 1
    categories = set(get_cosplayer_categories())
    scopes: "dict[str, Any]" = {}
    for franchise in sorted(counts):
        if counts[franchise] < _FRANCHISE_SCOPE_MINIMUM or franchise in categories:
            continue
        # Bind the franchise per iteration; a closure over the loop variable would
        # leave every predicate matching the last franchise only.
        scopes[f"{_FRANCHISE_SCOPE_PREFIX}{franchise}"] = (
            lambda entry, _f=franchise: entry.get("franchise") == _f
        )
    return scopes


#: Franchise scopes, offered after the broad categories in ``random_scope``.
_FRANCHISE_SCOPES: "dict[str, Any]" = _build_franchise_scopes()

#: Every predicate-driven scope (attribute + franchise), which is what
#: ``_resolve_character`` looks a scope up in. The two are kept apart above only so
#: the dropdown can order them: attributes first, then categories, then franchises.
_PREDICATE_SCOPES: "dict[str, Any]" = {**_SPECIAL_SCOPES, **_FRANCHISE_SCOPES}

#: A face-visible character whose colour covers the whole body (and therefore the
#: face) — She-Hulk's green, Mystique's blue, a Nightsister's chalk-white — is
#: written with a canonical skin-native phrasing: "smooth, flawless <colour> skin"
#: for even colour, or "uniform, all-over <colour> <material>" when the surface is
#: textured (scaled/craggy/pebbled…). Live A/B testing (0.52) showed skin-native
#: wording renders a uniform colour, while "body paint"/"dye" wording made models
#: layer a streaky coat OVER a human tone — so the paint word was swept out. The
#: older "an even … coat of <colour> …" anchor is still recognised (fur/feather/
#: flame entries and user_options presets may use it). When any marker is present
#: the engine must NOT also randomize a human skin tone, complexion, skin marks, or
#: skin-toned makeup underneath: those describe a natural-coloured face that t2i
#: models then render *under* the colour, leaving the face pale while the body is
#: coloured. This regex detects the marker so the contradicting fields can be
#: locked absent (the costume's own colour becomes the only skin descriptor).
_BODY_PAINT_RE = re.compile(
    r"\ban even\b.*?\bcoat of\b|\bsmooth, flawless\b|\buniform, all-over\b",
    re.IGNORECASE,
)

#: Skin / makeup fields force-locked absent for body-paint characters, each mapped
#: to the absent token the engine expects. ``makeup_style`` is locked to "no makeup"
#: (which the constraints in data/constraints.py cascade to clear every cosmetic
#: sub-field, and which _is_absent() treats as omitted so the whole makeup sentence
#: drops): the umbrella style word ("soft glam", "dewy look", ...) implies a face
#: foundation that t2i models render as a pale base *under* the paint, leaving the
#: face light while the body is coloured (the She-Hulk / Satana pale-face bug). With
#: the style suppressed the costume's own paint colour becomes the only skin/face
#: descriptor. ``"None"`` is the universal absent sentinel for the skin fields, which
#: carry no such constraint; "no blush"/"none" match the makeup absent tokens.
#:
#: ``ethnicity`` joined at 0.78.0 for the same reason the rest of this map exists.
#: It had been the one skin-describing field left randomizing under a full-body
#: colour, and it is the *loudest* of them: the lead sentence opened "a 19-year-old
#: Chilean man ... with chalk-white skin", and t2i resolves the high-attention face
#: token to the ethnicity, rendering an ordinary human face above a coloured body.
#: That is the Lobo report ("a hispanic guy wearing Lobo's clothes but not his
#: face") and it reproduces at every seed. Same argument, same verdict as 0.65.0,
#: which added ``ethnicity`` to ``_ENCASED_HIDDEN_FIELDS`` for fully-encased
#: characters: when no natural skin is visible there is nothing for an ethnicity to
#: attach to, so naming one only fights the colour the costume just established.
#:
#: **Seeds drift for body-paint characters** (only). Locking a field makes the
#: randomizer skip it, so ``ethnicity``'s draw leaves the RNG stream and every
#: field resolved after it shifts. Scope is exactly the entries where
#: ``_is_body_paint`` is true; plain runs, archetypes and unpainted cosplayers are
#: byte-identical. Verified by previewing Lobo at seeds 0/2 before and after.
_BODY_PAINT_SUPPRESS: dict[str, str] = {
    "skin_tone": "None",
    "ethnicity": "None",
    "complexion": "None",
    "skin_details": "None",
    "freckles_density": "None",
    "skin_finish": "None",
    "makeup_style": "no makeup",
    "blush": "no blush",
    "contour": "none",
    "highlight": "none",
}


def _is_body_paint(entry: dict, costume: str) -> bool:
    """Whether the character's colour covers the face (so human skin must be hid).

    Defaults to auto-detecting the canonical body-paint phrase in the costume; an
    explicit ``body_paint`` key on the entry forces it on or off.
    """
    override = entry.get("body_paint")
    if override is not None:
        return bool(override)
    return bool(_BODY_PAINT_RE.search(costume))


#: Pulls the colour descriptor out of the canonical body-paint phrase so it can be
#: planted in the (otherwise empty) ``skin_tone`` slot as a *colour anchor*. Body
#: paint suppresses the human ``skin_tone``/``complexion``, which leaves the opening
#: prose with no skin colour at all ("...with a slim build and tall.") — the costume
#: clause is the only mention, so t2i routinely defaults the high-attention *face* to
#: a human tone (the Poison Ivy white-face / TMNT pale-face bug). Re-injecting the
#: colour ("...and vivid green skin") anchors face + body. Captures the words between
#: the canonical marker and the material noun: "smooth, flawless <rich green> skin",
#: "uniform, all-over <dark blue scaled> skin", or the legacy
#: "an even, smooth coat of <vivid green> body paint".
_BODY_PAINT_COLOR_RE = re.compile(
    r"\b(?:coat of|smooth, flawless|uniform, all-over)\s+(.+?)\s+"
    r"(body\s+paint|skin|fur|scales?|hide|carapace|exoskeleton|plating|paint|coat)\b",
    re.IGNORECASE,
)


def _body_paint_skin_color(entry: dict, costume: str) -> str | None:
    """The colour string to anchor in ``skin_tone`` for a body-paint character.

    An explicit ``skin`` entry key wins (free-text, for phrasings the regex misses or
    where a cleaner word is wanted); otherwise the colour is auto-derived from the
    canonical "coat of <colour> <material>" clause. Returns ``None`` when neither is
    available (the field then stays suppressed, as before).
    """
    explicit = entry.get("skin")
    if explicit:
        return str(explicit)
    match = _BODY_PAINT_COLOR_RE.search(costume)
    if not match:
        return None
    colour, material = match.group(1).strip(), match.group(2).lower()
    # 1.5.4: keep a furred/scaled/hided material in the anchor. "blue" voiced "blue skin"
    # in the lead and on the face, and "a coat of blue fur" then rendered as a fur jacket
    # over blue skin (Beast). The engine's material-noun guard stops a doubled noun.
    return f"{colour} {material}" if re.fullmatch(r"fur|scales?|hide", material) else colour


#: A bald character states it in the costume by convention ("a bald head", "a
#: clean-shaven bald scalp"). ``\bbald\b`` matches that without catching "baldric"
#: (the 'r' after 'd' breaks the word boundary). When present the builder locks the
#: scalp-hair fields absent so a randomized "His hair is ..." line cannot contradict
#: the bald head (the Doctor Manhattan / Voldemort bald-but-random-hair bug). An
#: explicit ``bald`` entry key overrides the auto-detection. ``facial_hair`` is left
#: alone (bald + beard is natural); "clean-shaven" handles that separately below.
_BALD_RE = re.compile(r"\bbald\b", re.IGNORECASE)
_BALD_SUPPRESS: dict[str, str] = {
    "hair_color": "None",
    "hair_length": "None",
    "hair_texture": "None",
    "hair_style": "None",
    "hair_part": "None",
    "hair_highlights": "None",
    "hair_accessory": "None",
}

#: 1.5.3: random jewellery / nail polish a cosplay can carry that its costume never
#: names (Chewbacca's signet ring, Kitana's bead bracelet, a stud on a 1940s detective).
#: Applied with ``override=False`` so an entry's own ``signature`` pin survives, and only
#: by look level: Full character is the canon character, so nothing random is added;
#: Costume only keeps jewellery (a person wearing the costume) unless the head is masked.
_JEWELRY_SUPPRESS: dict[str, str] = {
    "earrings": "None", "necklace": "None", "other_jewelry": "None",
    "rings": "None", "bracelet": "None", "piercings": "None",
}
#: 2.12.0: tattoos joined it: a default run inked about one canon character in seven.
_NAILS_TATTOOS_SUPPRESS: dict[str, str] = {"nails": "None", "tattoos": "no tattoos"}

#: 2.14.0: a Full character run used to invent the rest of the person - Kirk came out
#: Japanese, Palpatine in a twist-out, Yuffie in 1950s pin-up makeup. What the entry does
#: not state about the person now goes unsaid. Its own pins survive (``override=False``);
#: the mouth, expression, pose and scene stay random.
_NOT_CANON_SUPPRESS: dict[str, str] = {
    name: "None" for name, meta in FIELD_DEFINITIONS.items()
    if meta["group"] in ("Demographics", "Body", "Face", "Hair", "Makeup")
    and name not in ("gender", "age", "smile_type", "hair_color_scope")
}

#: 1.5.3: a costume that says "a bare muscular chest" / "muscular arms" asserts the body,
#: so the random ``fitness_level`` ("lightly active") must not contradict it (Shao Kahn).
_MUSCLE_RE = re.compile(r"\bmuscul(?:ar|ed)\b", re.IGNORECASE)

#: "clean-shaven" / "clean shaven" in the costume locks ``facial_hair`` absent so a
#: random beard does not sprout on a face the costume explicitly calls bare.
#: 2.12.0: Full character applies it to every man whose signature names no facial hair.
_CLEAN_SHAVEN_RE = re.compile(r"clean[ -]?shaven", re.IGNORECASE)
_CLEAN_SHAVEN_SUPPRESS: dict[str, str] = {"facial_hair": "clean shaven"}

#: 2.9.0: a blindfold hides the eyes, so a random eye colour, eye shape or eye makeup
#: describes what the render must not show and invites the model to drop the cloth
#: (2B and Gojo drew "emerald almond eyes" under theirs). Fills randomized gaps only.
_BLINDFOLD_RE = re.compile(r"\bblindfold", re.IGNORECASE)
_BLINDFOLD_SUPPRESS: dict[str, str] = {
    "eye_color": "None", "eye_shape": "None", "eye_makeup": "None",
    "eyeliner": "None", "lashes": "None",
}

#: 2.2.0: a costume that names its own earrings or necklace must not also get a random
#: one in Costume only mode (Volcana's gold hoops came back beside random silver hoops).
_COSTUME_JEWELRY_RES: dict[str, re.Pattern] = {
    "earrings": re.compile(r"\bearrings?\b|\bhoops\b|\bear studs?\b", re.IGNORECASE),
    "necklace": re.compile(r"\bnecklaces?\b|\bchokers?\b|\bpendant\b|\blocket\b|\bdog tags\b",
                           re.IGNORECASE),
}

# Size-scale entries ("giant"/"large"/"tiny") pair with a hand-authored ``scale_prose``
# phrase that REPLACES the human ``height`` value (applied in build_cosplayer_json).
# ``height``'s gender pools are identical, so the engine's gender gate passes any
# free text and the lead sentence renders it verbatim ("… with an athletic build,
# colossal and fifty feet tall, and warm tan skin") — the same free-text-lock route
# the body-paint skin_tone anchor uses. Early placement is deliberate: T2I models
# weight lead tokens, so the scale lands up front and the costume prose reinforces
# it later.


#: Conservative auto-detect for full-skin-covered masked costumes that are not
#: hard shells (so they keep visible build/height and stay in "People only",
#: while hiding stray skin_tone and ethnicity under the closed mask). Entries
#: with ambiguous prose may opt in explicitly with ``"covers_skin": True``.
_FULL_SKIN_COSTUME_RE = re.compile(
    r"\b(?:skintight .{0,25}(?:bodysuit|spider suit)|symbiote bodysuit|"
    r"full glossy black leather bodysuit|scale-mail suit|mandalorian armou?r|"
    r"stormtrooper armou?r|plastoid armou?r|deep-sea diving suit|cryo-suit|"
    r"boiler suit|fire-retardant suit|ninja bodysuit|shadow ninja uniform|"
    r"stealth suit|praetor combat armou?r|armou?red tactical bodysuit|"
    r"bladed silver armou?r plates|hooded .{0,20}(?:jumpsuit|overcoat|robe|parka))\b",
    re.IGNORECASE,
)
_EXPOSED_SKIN_RE = re.compile(
    r"\bbare\b|sleeveless|tank top|shorts\b|half-?mask|domino|open[- ]face|"
    r"fingerless|open only at|leaving (?:only |the )?(?:nose|mouth|jaw|chin|lower face|a grim mouth)|"
    r"lower face (?:bare|visible|exposed)|exposed (?:chin|jaw|mouth|lower face|arm|chest|belly|midriff)|"
    r"above a bare|chest cutout|open[- ]jaw|beneath the mask",
    re.IGNORECASE,
)
_FULL_HEAD_MASK_RE = re.compile(
    r"\b(?:full-head|full-face|enclosing the whole head|covering the whole head|"
    r"covering the whole face|completely covered|in place of a head|"
    r"featureless .{0,25}(?:head|mask)|dome helmet|diving helmet|"
    r"stormtrooper helmet|snowtrooper helmet|trooper helmet|armou?red helmet|"
    r"war helm|samurai helmet and faceplate|gas mask|respirator|"
    r"balaclava|hood and mask|ninja mask and hood|ninja hood and face wrap|"
    r"parka hood drawn tight|wrapped completely in white gauze|"
    r"pig's head mask|mirror-chrome head|black spherical head|"
    r"shadowed hood|lost in deep shadow|rebreather grille|"
    r"skull-shaped mask|purple cloth mask covering the whole head|"
    r"sith face mask|burlap sack mask|rounded crimson helmet|"
    r"horned purple cosmic helmet|black leather hood laced tight|"
    r"ant-faced mask|matte black mask bearing)\b",
    re.IGNORECASE,
)


def _covers_all_skin(entry: dict, costume: str, mask: str, full_shell: bool) -> bool:
    """Whether a masked look covers the wearer's skin head-to-toe."""
    if full_shell or entry.get("covers_skin"):
        return True
    if _EXPOSED_SKIN_RE.search(f"{costume} {mask}"):
        return False
    return bool(_FULL_SKIN_COSTUME_RE.search(costume) and _FULL_HEAD_MASK_RE.search(mask))


#: Per-look keys an alternate costume may override (everything else stays shared at
#: entry level). Deliberately excludes ``size_scale``/``scale_prose``/``franchise``/
#: ``gender`` so a giant stays giant no matter which costume is rolled. ``physique``
#: (2.20.0) is for a version of the character with another body (Absolute Batman);
#: like ``signature`` it replaces the entry's map, it does not merge with it.
_LOOK_OVERRIDE_KEYS = (
    "costume", "signature", "mask", "anatomy_note", "covers_face", "covers_body",
    "covers_hair", "covers_skin", "prop", "prop_costume", "unmasked_costume",
    "body_paint", "skin", "eyes", "physique", "subject",
)

#: Look names changed in 2.19.0, so a saved workflow keeps its outfit. Mirrored by
#: RENAMED_LOOKS in js/identity_forge_cosplayer.js.
_RENAMED_LOOKS = {
    "Masked metallic suit": "Metallic violet suit",
    "Golden Age gown": "Golden Age",
    "Binary": "Cosmic power-up",
}
#: Big Bertha's old alternate: the main look with the mask toggle off.
_UNMASKED_LOOK = "No mask"


def _look_names(entry: dict) -> list[str]:
    """Dropdown names of the alternates, in pool order.

    Every built-in names its own (``costume_names``); a ``user_options.json`` entry
    without them gets "Look 2", "Look 3" and so on (the main look is the first).
    """
    return entry.get("costume_names") or [
        f"Look {i}" for i, _ in enumerate(entry.get("costumes") or (), start=2)]


def _looks_by_character() -> dict[str, list[str]]:
    """``{character: alternate look names}`` for every entry that has alternates."""
    return {name: _look_names(entry) for name, entry in COSPLAYERS.items()
            if entry.get("costumes")}


def _is_human_look(entry: dict, alternate: object) -> bool:
    """Whether ``alternate`` shows a mascot-suit character as a person in its clothes."""
    return (bool(entry.get("covers_face") and entry.get("covers_body"))
            and isinstance(alternate, dict)
            and not alternate.get("covers_face", True)
            and not alternate.get("covers_body", True))


def _human_look_name(entry: dict) -> "str | None":
    """The name of a mascot's human look, or ``None`` for an entry without one."""
    for name, alternate in zip(_look_names(entry), entry.get("costumes") or ()):
        if _is_human_look(entry, alternate):
            return name
    return None


def _pick_look(entry: dict, rng: random.Random, look: str = _LOOK_RANDOM) -> dict:
    """Return ``entry`` with one costume from its ``costumes`` pool applied.

    An entry may carry an optional ``costumes`` list of *alternate looks*, each a
    plain costume string or a dict overlay of :data:`_LOOK_OVERRIDE_KEYS`. The pool is
    the canonical ``costume`` followed by those alternates. ``look`` names the one to
    wear, or asks for an ``rng`` pick per seed (the default, and what every release
    before 2.13.0 always did); a name this entry lacks gives the main look. Shared
    keys (size_scale, franchise, gender) are never per-look, so scale is stable across
    costumes. The exception is a mascot's
    human look (:func:`_is_human_look`): those keys describe the suit, so it drops them.
    It is worn only when asked for by name (as the "People only" pool does): the roll
    skips it, so workflows older than 2.13.0 and the Random scopes (Mascot, Tiny) keep the
    suit they were promised.

    Returns ``entry`` unchanged (and consumes no RNG) when there are no alternates, so
    the 900+ single-costume entries reproduce their existing seeds exactly.
    """
    alternates = entry.get("costumes")
    if look == _LOOK_RANDOM and any(_is_human_look(entry, alt) for alt in alternates or ()):
        kept = [i for i, alt in enumerate(alternates) if not _is_human_look(entry, alt)]
        weights = entry.get("costume_weights")
        entry = {**entry, "costumes": [alternates[i] for i in kept]}
        if weights:
            entry["costume_weights"] = [weights[0], *(weights[i + 1] for i in kept)]
        alternates = entry["costumes"]
    if not alternates:
        return entry
    pool: list[dict] = [{"costume": entry["costume"]}]
    pool += [alt if isinstance(alt, dict) else {"costume": alt} for alt in alternates]
    # Optional ``costume_weights`` (2.1.0), one per look in pool order, leans the
    # roll toward the best-known look. Unweighted entries keep rng.choice, so their
    # seeds do not move.
    weights = entry.get("costume_weights")
    if look == _LOOK_RANDOM:
        chosen = rng.choices(pool, weights=weights)[0] if weights else rng.choice(pool)
    else:
        names = _look_names(entry)
        chosen = pool[1 + names.index(look)] if look in names else pool[0]
    merged = dict(entry)
    merged.pop("costumes", None)
    if _is_human_look(entry, chosen):
        for key in ("physique", "size_scale", "scale_prose", "subject"):
            merged.pop(key, None)
    # Overlay only the keys the chosen look actually sets; absent keys fall back to the
    # entry-level value already in ``merged`` (a plain-string alternate sets only
    # ``costume``). A face-visible alternate of a masked character sets
    # ``covers_face: False``; the stale entry-level ``mask`` is then ignored downstream
    # because the mask clause is only attached when ``covers_face`` is truthy.
    for key in _LOOK_OVERRIDE_KEYS:
        if key in chosen:
            merged[key] = chosen[key]
    # ``prop_costume`` is the same look as ``costume`` minus the worn prop (and
    # ``unmasked_costume`` minus the mask), so it is only ever valid for the costume it
    # ships with. An alternate that changes the costume without supplying its own drops
    # it rather than pairing the base entry's text with a different costume.
    if chosen is not pool[0]:
        for key in ("prop_costume", "unmasked_costume"):
            if key not in chosen:
                merged.pop(key, None)
    return merged


def _canon_age(name: str, seed: int) -> str:
    """An age inside the character's canon range (:mod:`data.cosplay_ages`).

    Its own random stream, so it never shifts which costume the seed picks.
    """
    low, high = COSPLAY_AGES.get(name, DEFAULT_RANGE)
    ages = [a for a in FIELD_DEFINITIONS["age"]["female_options"] if low <= int(a) <= high]
    return random.Random(f"{seed}:age").choice(ages)


def _is_bald(entry: dict, costume: str) -> bool:
    """Whether the costume describes a bald head (so scalp hair must be hidden)."""
    override = entry.get("bald")
    if override is not None:
        return bool(override)
    return bool(_BALD_RE.search(costume))


def _apply_suppress(
    document: "OrderedDict[str, Any]", suppress: dict[str, str], *, override: bool
) -> None:
    """Lock each field in ``suppress`` to its absent token in ``document``.

    ``override`` replaces an existing locked value (used by body paint, which must
    beat an explicit physique skin tone); otherwise an explicit signature/physique
    lock is preserved (used by bald / clean-shaven, which only fill randomized gaps).
    """
    for field_name, absent in suppress.items():
        group = FIELD_DEFINITIONS.get(field_name, {}).get("group", "Other")
        bucket = document.setdefault(group, OrderedDict())
        if override or field_name not in bucket:
            bucket[field_name] = absent


#: (character, scope) combos whose pool size has already been announced this
#: session, so the info line below prints at most once per combo (not per seed).
_SCOPE_NOTICE_SEEN: set[tuple[str, str]] = set()


#: Outcomes of narrowing the Random pool, reported by :func:`_announce_scope`.
_SCOPE_OK = "ok"                    # the (gender, scope) combo had characters
_SCOPE_GENDER_RELAXED = "gender"    # scope kept, gender dropped to fill it
_SCOPE_ABANDONED = "abandoned"      # scope itself matched nothing (result out of scope)


def _announce_scope(
    character: str, category: str, gender: str | None, count: int, outcome: str,
    pool: str = _POOL_ALL,
) -> None:
    """Print a one-time console note of the in-scope pool size for a Random combo.

    A franchise/attribute scope narrows the Random pool. A *small* pool (e.g.
    ``Masked`` + ``female`` = 8) then repeats characters across seeds, which reads
    like the scope was ignored even though it is working. Printing the pool size
    once per (character, scope, pool) combo makes the scope legible without
    spamming the console every generation. ``pool`` (the `random_pool` widget)
    joins the cache key at 1.1.0: a different pool over the same scope is a
    genuinely different combo and must not be silently suppressed by the first
    one's announcement.

    ``outcome`` distinguishes the two degraded cases, which are very different for
    the user: :data:`_SCOPE_GENDER_RELAXED` still honours the franchise they asked
    for (only the *source* gender was dropped, which crossplay makes harmless),
    while :data:`_SCOPE_ABANDONED` means the scope matched nothing at all and the
    result really is out of scope.
    """
    key = (character, category, pool)
    if key in _SCOPE_NOTICE_SEEN:
        return
    _SCOPE_NOTICE_SEEN.add(key)
    gender_word = gender.lower() if gender else "any-gender"
    plural = "s" if count != 1 else ""
    # Named only when it actually narrows anything, so the default ("All
    # characters") reproduces the pre-1.1.0 message text byte-for-byte.
    pool_note = f" + pool '{pool}'" if pool != _POOL_ALL else ""
    if outcome == _SCOPE_GENDER_RELAXED:
        _LOG.warning(f"scope '{category}'{pool_note} has no "
              f"{gender_word} characters; keeping the scope and picking from all "
              f"{count} character{plural} in it instead. Set the person's gender "
              f"on the IdentityForge node for crossplay.")
    elif outcome == _SCOPE_ABANDONED:
        _LOG.warning(f"'{character}' + scope '{category}'{pool_note} "
              f"matched no characters; falling back to the full {gender_word} pool "
              f"({count} characters). The result will be OUT OF SCOPE.")
    else:
        _LOG.info(f"'{character}' + scope '{category}'{pool_note}: "
              f"{count} character{plural} in scope.")


def _resolve_character(
    character: str, rng: random.Random, category: str = _SCOPE_ANY,
    pool: str = _POOL_ALL,
) -> str | None:
    """Resolve a combo selection to a concrete character name.

    Returns ``None`` for "None", an unknown name, or a Random pick over an empty
    pool (e.g. "Random — male" before any male characters are added). ``category``
    limits the Random picks to one franchise/category ("Any" = no limit). ``pool``
    (the `random_pool` widget) is a POSITIVE attribute filter that composes with
    ``category`` -- both narrow the same Random draw, independently, so a franchise
    scope plus "People only" is expressible together. A specific character
    selection ignores both.

    When a (gender, scope, pool) combo is empty the **scope and pool win and the
    gender is relaxed**: asking for "Random — male" + "Franchise: Date A Live" (an
    all-female cast) returns a Date A Live character rather than an out-of-scope one
    from the whole roster. Scope and pool are both deliberate, visible choices; the
    source gender only pre-filters the pool, and the *person* cosplaying is gendered
    separately on the IdentityForge node, so crossplay already makes the relaxed
    pick valid. Only a combo that matches nothing at all falls back to the full
    roster, loudly.
    """
    if character in _RANDOM_POOLS:
        gender = _RANDOM_POOLS[character]
        scoped = category != _SCOPE_ANY or pool != _POOL_ALL
        predicate = _PREDICATE_SCOPES.get(category)
        pool_predicate = _POOL_PREDICATES.get(pool)

        def in_scope(for_gender: str | None) -> list[str]:
            if predicate is not None:
                # Attribute scope (Giant/Tiny/Non-human/Masked) or a single-franchise
                # scope: filter the gender pool by the predicate instead of by category.
                names = [n for n in get_cosplayer_names(gender=for_gender)
                         if predicate(get_cosplayer(n))]
            else:
                names = get_cosplayer_names(gender=for_gender, category=category)
            if pool_predicate is not None:
                names = [n for n in names if pool_predicate(get_cosplayer(n))]
            return names

        candidates = in_scope(gender)
        outcome = _SCOPE_OK
        if not candidates and scoped and gender is not None:
            # Keep the scope/pool the user picked; drop only the source-gender filter.
            candidates = in_scope(None)
            outcome = _SCOPE_GENDER_RELAXED
        if not candidates:
            # The scope/pool itself is empty (only reachable via user_options.json).
            outcome = _SCOPE_ABANDONED if scoped else _SCOPE_OK
            candidates = get_cosplayer_names(gender=gender)
        if not candidates:
            _LOG.warning("No characters available for '%s'.", character)
            return None
        if scoped:
            _announce_scope(character, category, gender, len(candidates), outcome, pool)
        return rng.choice(candidates)
    if character == _NONE or character not in COSPLAYERS:
        return None
    return character


def build_cosplayer_json(
    character: str,
    seed: int = 0,
    look_level: str = _COSTUME_ONLY,
    mask_mode: str = _MASK_DEFAULT,
    include_prop: bool = False,
    random_scope: str = _SCOPE_ANY,
    random_pool: str = _POOL_ALL,
    look: str = _LOOK_RANDOM,
) -> str:
    """Return the cosplay preset as a grouped JSON string.

    ``character`` may be a name, ``"None"`` (→ ``"{}"``), or one of the
    ``"Random — …"`` scoping picks. In ``"Costume only"`` mode the costume plus
    signature look is emitted; ``"Full character"`` also locks the physique and a
    canon age, and leaves out whatever else about the person the entry does not say.

    ``mask_mode`` only affects full-mask characters (those with ``covers_face``
    and a ``mask`` clause). ``"Default"`` attaches the mask to the costume and
    keeps ``covers_face`` set so IdentityForge drops the randomized face/hair.
    ``"Unmask (show face)"`` omits the mask clause and clears ``covers_face`` so
    the head shows (a "helmet-off" look): randomized in Costume only, the canon face
    in Full character where ``physique`` / ``unmasked_face`` give one. It also swaps
    in ``unmasked_costume`` for a small mask written into the costume text, and is a
    no-op for every other face-visible character.

    ``include_prop`` (default ``False``) adds the character's signature held prop
    (e.g. Thor's hammer) as the hidden ``held_item`` lock, voiced downstream as
    "holding …". It is a no-op for characters without a ``prop``. When the entry
    also defines ``prop_costume`` — the same look with a *worn* signature object
    removed — that costume is swapped in, so Indiana Jones' whip leaves his belt
    when it reaches his hand rather than being rendered twice.

    ``random_scope`` (default ``"Any"``) limits the ``"Random — …"`` picks to one
    franchise/category, or to one of the attribute scopes (Giant / Tiny / Non-human /
    Masked); it is ignored when a specific character is selected.

    ``random_pool`` (default ``"All characters"``) is a positive attribute filter
    that composes with ``random_scope`` rather than replacing it -- "People only —
    no mascot suits or beasts" and "Mascot suits and beasts only" split any fixed
    scope; a mascot with a human look is in both, and "People only" draws it as that
    person. It is ignored when a specific character is selected. "All characters" applies no filter and reproduces
    pre-1.1.0 output seed-for-seed.

    ``look`` picks which costume a specific character wears: ``"Main look"``, an
    alternate's name, or ``"Random look (by seed)"`` (the default here, so a caller
    that predates 2.13.0 keeps its output). A Random character always rolls.
    """
    rng = random.Random(seed)
    name = _resolve_character(character, rng, random_scope, random_pool)
    if name is None:
        return "{}"

    # Resolve the character, then pick one of its costumes (a no-op for the common
    # single-costume entry). Rebinding ``entry`` to the merged look means every read
    # below transparently sees the chosen costume and its per-look overrides.
    entry = get_cosplayer(name)
    if character in _RANDOM_POOLS:
        look = (random_pool == _POOL_PEOPLE and _human_look_name(entry)) or _LOOK_RANDOM
    entry = _pick_look(entry, rng, look)

    covers = bool(entry.get("covers_face", False))
    # A full hard suit / armour / robot shell / exoskeleton hides the body's skin,
    # so worn jewellery and nails don't belong. Independent of the mask: unmasking
    # reveals the head, but the body stays encased.
    covers_body = bool(entry.get("covers_body", False))
    # A hood / cowl / lekku encloses the scalp while the face shows: hides the
    # randomized hair only (the engine drops the Hair group). Independent of the mask.
    covers_hair = bool(entry.get("covers_hair", False))
    unmask = covers and mask_mode == _MASK_OFF
    # The mask clause lives apart from the costume so it can be dropped on unmask.
    costume = entry["costume"]
    # A character whose signature object is *worn* rather than held (Indiana Jones'
    # bullwhip is coiled on his belt, Zoro's three swords are sheathed at his hip)
    # describes it in the costume, so emitting the prop as well renders the object
    # twice -- 0.63.0 caught a real double-whip render this way. Such an entry may
    # carry ``prop_costume``: the same look with the object removed, used only when
    # the prop is switched on, so the item moves from the belt to the hand instead of
    # appearing in both. Entries without one are unaffected (worn stays worn).
    if mask_mode == _MASK_OFF and entry.get("unmasked_costume"):
        costume = entry["unmasked_costume"]
    if include_prop and entry.get("prop") and entry.get("prop_costume"):
        costume = entry["prop_costume"]
    # The head travels in `_meta` rather than being glued onto the costume, so the
    # engine can give it its own sentence ahead of the clothing. Appending it here
    # made it the last item of a "He wears ..." list, where t2i models reliably
    # ignored it -- see the note on `_MASK_KEY` in identity_forge.py.
    head_text = entry["mask"] if (covers and not unmask and entry.get("mask")) else None
    # A feral entry's ``mask`` IS its head slot, voiced by the species path, so the
    # separate mask sentence would describe the same head twice. Unmasking is a no-op
    # for the same reason there is no mascot reading: there is no person underneath a
    # bantha to reveal.
    feral = entry.get("body_plan") == _FERAL
    if feral:
        head_text = None
        # ...and unmasking must not clear ``covers_face`` either. It normally does, to
        # reveal the randomized head under a helmet; on a beast that head does not
        # exist, and clearing the flag let the human Face group back in ("His
        # expression is warm smile" on a bantha). Caught by
        # FeralBodyPlanTests.test_unmask_is_a_no_op_for_a_beast.
        unmask = False

    # The costume drives IdentityForge's hidden outfit_description override; the
    # signature look (hair/eyes) is always applied; physique only in Full mode.
    # A feral entry has no costume: its ``costume`` is the integument slot and goes to
    # the species group below, so nothing locks ``outfit_description`` (the Feral form
    # suppresses the whole Clothing group anyway).
    fields: dict[str, str] = {} if feral else {"outfit_description": costume}
    fields.update(entry.get("signature", {}))
    # Free-text canonical eye-colour override for characters whose eyes fall outside
    # the believable-people eye_color pool (e.g. "crimson", "golden cat-slit pupils").
    # eye_color has identical gender pools, so the downstream gender gate passes the
    # free-text value straight to the prose. Applied in both look levels.
    if entry.get("eyes"):
        fields["eye_color"] = entry["eyes"]
    # ``physique`` is normally Full-character-only, because Costume-only deliberately
    # randomizes *the person wearing the costume*. A feral entry has no person
    # underneath -- the physique IS the animal -- so it applies in both look levels.
    # This is also what keeps a costume-asserted body trait from contradicting an
    # unpinned random field (docs/suggested-additions.md "Still to consider" #2).
    if feral or look_level == _FULL:
        fields.update(entry.get("physique", {}))
    # A masked full shell shows nobody to have an age (see _ENCASED_HIDDEN_FIELDS).
    encased = covers and not unmask and (covers_body or bool(_FULL_COVER_RE.search(costume)))
    # Full head-to-toe masked coverage (hard shell OR fabric/spandex suit) hides human
    # skin_tone and ethnicity so neither leaks beside a closed mask.
    hides_skin = covers and not unmask and _covers_all_skin(entry, costume, head_text or "", encased)
    if look_level == _FULL and not feral and not encased:
        fields.setdefault("age", _canon_age(name, seed))
        ethnicity = canon_ethnicity(name, entry.get("franchise", ""), fields.get("skin_tone"))
        if ethnicity:
            fields.setdefault("ethnicity", ethnicity)
    # Drop human skin_tone/ethnicity on fully covered masked looks (body paint runs
    # below and re-plants its exotic colour anchor; Unmask keeps the canon tone).
    if hides_skin:
        fields.pop("skin_tone", None)
        fields.pop("ethnicity", None)
    # Signature held prop → hidden held_item lock (opt-in; off by default).
    if include_prop and entry.get("prop"):
        fields["held_item"] = entry["prop"]
    # Feral pose: authored, seed-picked and locked, so the global pose pool is never
    # drawn from and no family weight moves (see FERAL_POSES). An entry may pin its
    # own ``poses`` for an unusual body plan (a serpent cannot walk, a phoenix flies),
    # and an explicit signature ``pose`` still wins over both.
    if feral and "pose" not in fields:
        fields["pose"] = rng.choice(tuple(entry.get("poses") or FERAL_POSES))

    document: "OrderedDict[str, Any]" = OrderedDict()
    document["_meta"] = OrderedDict([
        ("cosplay_of", name),
        ("franchise", entry.get("franchise", "")),
        ("gender", entry.get("gender", "Any")),
        ("look_level", look_level),
        ("covers_face", covers and not unmask),
        ("covers_body", covers_body),
        ("covers_hair", covers_hair),
    ])
    if hides_skin:
        document["_meta"]["covers_skin"] = True
    if head_text:
        document["_meta"]["mask"] = head_text
    # One sentence about the BODY, voiced ahead of the clothing exactly as the mask
    # is -- the only route a maskless entry has to state a limb count where the
    # render will act on it (see ``_ANATOMY_NOTE_KEY`` in identity_forge.py).
    # Feral entries are excluded at the data layer: they carry a per-slot ``anatomy``
    # dict instead, and voicing both would describe the body twice. Unmasking does
    # NOT clear it -- it is not part of the head.
    notes = [] if feral else [entry.get("anatomy_note")]
    # What the canon face shows that no field can say (Deadpool's scars, an eyepatch).
    if unmask and look_level == _FULL:
        notes.append(entry.get("unmasked_face"))
    if any(notes):
        document["_meta"]["anatomy_note"] = ", and ".join(filter(None, notes))
    # The lead noun for a non-human head ("pig-headed humanoid alien", "one-eyed
    # cyclops woman"), only while that head is shown - dropped when unmasking reveals
    # the person underneath. See ``_SUBJECT_NOUN_KEY`` in identity_forge.py.
    if not feral and not unmask and entry.get("subject"):
        document["_meta"]["subject"] = entry["subject"]
    size_scale = entry.get("size_scale", "")
    if size_scale:
        document["_meta"]["size_scale"] = size_scale
    # A feral entry emits the Creature node's document shape: the Feral form token, the
    # species noun the prose leads with, and the suppression the form implies. The
    # suppression is computed by the Creature node's own ``_suppression`` rather than
    # restated here, so the two producers cannot drift -- a beast and a Feral creature
    # drop exactly the same human fields, and any future change to the form lands on
    # both at once.
    if feral:
        slots: "OrderedDict[str, str]" = OrderedDict()
        if entry.get("mask"):
            slots[_FERAL_HEAD_SLOT] = entry["mask"]
        slots[_FERAL_INTEGUMENT_SLOT] = costume
        for slot, text in (entry.get("anatomy") or {}).items():
            slots[slot] = text
        document["_meta"]["creature_of"] = entry.get("creature_of", "") or name
        document["_meta"]["creature_class"] = entry.get("creature_class", "Mammals")
        document["_meta"]["form"] = _FORM_FERAL
        suppress_groups, suppress_fields = _suppression(_FORM_FERAL, slots)
        document["_meta"]["suppress_groups"] = suppress_groups
        document["_meta"]["suppress_fields"] = suppress_fields
    document.update(group_fields(fields))
    if feral:
        document[_SPECIES_GROUP] = slots
    # When an eye-colour override is in play, lock eye_shape to absent so the override
    # reads clean downstream ("crimson eyes", not "crimson deep-set eyes"). Injected
    # here, after group_fields (which strips "None" on the build side), because the
    # engine keeps a locked "None" as the absent state and omits it from its own prose
    # and JSON. setdefault preserves an explicit signature eye_shape if one was set.
    if entry.get("eyes"):
        for group_values in document.values():
            if isinstance(group_values, dict) and "eye_color" in group_values:
                # eye_shape is the single eye-structure field (it also encodes size),
                # so locking it absent is enough for the free-text override to read clean.
                group_values.setdefault("eye_shape", "None")
                break
    # Costume-driven suppressions: lock fields absent that the costume prose has
    # already settled, so the engine's randomizer can't add a value that contradicts
    # the look. Injected here for the same reason as the eye locks above: group_fields
    # strips "None" on the build side, but the engine keeps a locked "None"/absent
    # token as the absent state and omits it from prose and JSON.
    #
    # Body paint runs even for a masked face: covers_face hides the Face/Hair/Makeup
    # groups but NOT the Body-group skin_tone, so an all-over coat ("flame", "scaled
    # skin") would otherwise still report a stray human skin tone under it.
    if not feral and _is_body_paint(entry, costume):
        _apply_suppress(document, _BODY_PAINT_SUPPRESS, override=True)
        # Re-plant the paint colour in the (now-suppressed) skin_tone slot so the
        # opening prose anchors it ("...and vivid green skin") instead of leaving the
        # face uncoloured for t2i to default to a human tone. Free-text value, voiced
        # verbatim like the ``eyes`` override; the demographics formatter guards the
        # trailing " skin" so "...scaled-skin" / "...fur" don't read doubled.
        skin_color = _body_paint_skin_color(entry, costume)
        if skin_color:
            group = FIELD_DEFINITIONS.get("skin_tone", {}).get("group", "Body")
            document.setdefault(group, OrderedDict())["skin_tone"] = skin_color
    # Bald / clean-shaven only fill randomized gaps (override=False) so an entry can
    # still lock a deliberate topknot or stray hairs via its signature. Auto-detected
    # "bald" in the prose suppresses scalp hair only (a bald man may keep a beard); an
    # explicit ``bald: True`` is the stronger "fully hairless head" assertion used for
    # creatures/aliens, so it also clears facial hair.
    if not feral and _is_bald(entry, costume):
        _apply_suppress(document, _BALD_SUPPRESS, override=False)
        if entry.get("bald") is True:
            _apply_suppress(document, _CLEAN_SHAVEN_SUPPRESS, override=False)
    # Only where a beard could show: a lock skips a draw, which moves every later pick.
    beardable = entry.get("gender") == "Male" and (unmask or not covers)
    if not feral and ((look_level == _FULL and beardable) or _CLEAN_SHAVEN_RE.search(costume)):
        _apply_suppress(document, _CLEAN_SHAVEN_SUPPRESS, override=False)
    if not feral and _BLINDFOLD_RE.search(costume):
        _apply_suppress(document, _BLINDFOLD_SUPPRESS, override=False)
    if not feral:
        for field, pattern in _COSTUME_JEWELRY_RES.items():
            if pattern.search(costume):
                _apply_suppress(document, {field: "None"}, override=False)
    if not feral and _MUSCLE_RE.search(costume):
        _apply_suppress(document, {"fitness_level": "muscular"}, override=False)
    if not feral and (look_level == _FULL or (covers and not unmask)):
        _apply_suppress(document, _JEWELRY_SUPPRESS, override=False)
        if look_level == _FULL:
            _apply_suppress(document, _NAILS_TATTOOS_SUPPRESS, override=False)
            _apply_suppress(document, _NOT_CANON_SUPPRESS, override=False)
    # Size-scale: replace the human height with the entry's authored scale_prose so
    # the scale reads in the lead sentence (strongest T2I position) instead of a
    # contradictory "very tall"/"petite". override=True beats any physique.height
    # lock. Validator guarantees scale_prose accompanies size_scale.
    # 0.95.0: gated on ``scale_prose`` rather than ``size_scale``, so a FERAL entry can
    # state a concrete size without claiming a giant/tiny *tier*. The tier is a scene
    # control (it forces the framing and location that can show the scale); most beasts
    # -- a tauntaun, a chocobo, a direwolf -- are simply an animal-sized animal, and
    # "very tall" from the human height pool says nothing useful about one. The
    # validator allows the pairing only for a feral entry; every tiered entry still
    # ships both, and the size_scale-requires-scale_prose rule is unchanged.
    #
    # Feral ``scale_prose`` is worded as an APPOSITIVE ("small, about two feet long"),
    # not as the conjunction the other 101 entries use ("tiny and barely a foot tall").
    # That is deliberate: a human entry has three core items (build, height, skin tone)
    # so ``_join`` commas them, but a feral entry has two -- no skin tone -- and the
    # conjunctive form renders "with a stocky build and tiny and barely two feet long".
    # Do not align the two forms.
    if entry.get("scale_prose"):
        _apply_suppress(document, {"height": entry["scale_prose"]}, override=True)
    return json.dumps(document, indent=2)


if _COMFY_AVAILABLE:

    class IdentityForgeCosplayer(io.ComfyNode):  # type: ignore[misc, valid-type]
        """Fictional-character cosplay presets that feed IdentityForge."""

        @classmethod
        def define_schema(cls) -> "io.Schema":
            return io.Schema(
                node_id="IdentityForgeCosplayer",
                display_name="Identity Forge Cosplayer",
                category="conditioning/character",
                description="Pick or randomize a fictional character and emit JSON to "
                            "seed an IdentityForge node — a random (optionally cross-"
                            "gender) person cosplaying that character. Wire 'character_json' "
                            "into its 'archetype_json'. Chain presets via "
                            "the 'upstream' input so Archetype and Cosplayer nodes can "
                            "all stay wired at once.",
                inputs=[
                    io.Combo.Input(
                        "character",
                        options=[_NONE, _RANDOM_ANY, _RANDOM_FEMALE, _RANDOM_MALE]
                                + get_cosplayer_names(),
                        default=_NONE,
                        tooltip="Character to cosplay. 'None' emits nothing; the "
                                "'Random — …' entries pick one using the seed, scoped by "
                                "the source character's gender (and by 'random_scope' "
                                "below). Type to filter the list.\n"
                                "Many characters ship several canonical outfits (Leia's "
                                "white gown / Hoth / Boushh, Harley's classic and Arkham "
                                "looks). Pick one of those and a 'costume' choice appears; "
                                "the Random entries roll the outfit too.",
                    ),
                    io.Combo.Input(
                        "random_scope",
                        options=([_SCOPE_ANY] + list(_SPECIAL_SCOPES)
                                 + get_cosplayer_categories() + list(_FRANCHISE_SCOPES)),
                        default=_SCOPE_ANY,
                        tooltip="Limits the 'Random — …' picks. Attribute scopes come "
                                "first (Giant / Tiny characters, Non-human / colored, "
                                "Masked, Mascot / full-suit), then the broad "
                                "categories (only Anime & Manga, "
                                "only Marvel, …), then 'Franchise: …' entries for single "
                                "franchises with enough characters to browse (Pokemon, "
                                "Final Fantasy, Mortal Kombat, …). 'Any' = no limit. "
                                "Combines with the gender scope; no effect when a specific "
                                "character is picked. The console prints the in-scope pool "
                                "size the first time you use a combo.",
                    ),
                    io.Combo.Input(
                        "look_level",
                        options=[_COSTUME_ONLY, _FULL],
                        default=_COSTUME_ONLY,
                        tooltip="'Costume only' sends the costume + signature hair/eyes so "
                                "the person (body, face, ethnicity) randomizes freely. "
                                "'Full character' is the character as the source shows "
                                "them: it also locks the physique and a fitting age, and "
                                "adds no random hair, makeup or ethnicity. Set the IdentityForge 'gender' widget to mix for "
                                "crossplay.",
                    ),
                    io.Combo.Input(
                        "mask",
                        options=[_MASK_DEFAULT, _MASK_OFF],
                        default=_MASK_DEFAULT,
                        # The dropdown shows clearer labels (MASK_LABELS in
                        # js/identity_forge_cosplayer.js); the stored values stay, so
                        # saved workflows and API prompts keep working.
                        tooltip="The default keeps the mask on if the character has "
                                "one (Spider-Man, Iron Man, ...). Unmasked shows the "
                                "face: a random one with 'Costume only', the "
                                "character's own with 'Full character'. "
                                "No effect on characters without a removable mask, or "
                                "on beasts and non-humanoid droids (R2-D2, a Dalek), "
                                "which have no person inside.",
                    ),
                    io.Combo.Input(
                        "props",
                        options=[_PROP_OFF, _PROP_ON],
                        default=_PROP_OFF,
                        tooltip="Off by default. 'Include signature prop' adds the "
                                "character's iconic held prop (e.g. Thor's hammer, "
                                "Captain America's shield), voiced as 'holding …'. No "
                                "effect on characters without a signature prop. Note: "
                                "held objects can stress hand rendering in some models.",
                    ),
                    io.Int.Input(
                        "seed",
                        default=0,
                        min=0,
                        max=0xFFFFFFFFFFFFFFFF,
                        # String value sets the control widget's default mode to
                        # randomize (a bare True would default it to "fixed").
                        control_after_generate="randomize",
                        tooltip="Seed for the random character pick. The control below "
                                "defaults to 'randomize'.",
                    ),
                    io.String.Input(
                        "upstream",
                        default="",
                        optional=True,
                        force_input=True,
                        tooltip="Optional: connect another preset's character_json here "
                                "to stack presets. This node's values win where they "
                                "overlap; set this node to 'None' to pass the upstream "
                                "through unchanged.",
                    ),
                    # Appended at the END of the schema, never inserted among the
                    # inputs above -- see WIDGETS_ADDED_BY_RELEASE in
                    # js/identity_forge_cosplayer.js for why: a saved workflow's
                    # widgets_values is positional, so this widget's slot must only
                    # ever grow at the tail.
                    io.Combo.Input(
                        "random_pool",
                        options=[_POOL_ALL, _POOL_PEOPLE, _POOL_MASCOT],
                        default=_POOL_ALL,
                        tooltip="Narrows the 'Random — …' picks to a positive "
                                "attribute, composing with 'random_scope' above "
                                "(e.g. a franchise scope + 'People only' keeps that "
                                "franchise's mascots and beasts out of the roll, "
                                "except mascots with a 'Human version', which are "
                                "drawn as that person). "
                                "'All characters' applies no filter. No effect when "
                                "a specific character is picked.",
                    ),
                    # Optional, so an API prompt saved before 2.13.0 still validates;
                    # ``execute`` then keeps the old per-seed roll. The frontend shows
                    # it only for a character listed in ``if_looks``, and narrows the
                    # list to that character's own looks.
                    io.Combo.Input(
                        "costume",
                        options=[_LOOK_MAIN, _LOOK_RANDOM] + sorted(
                            {look for looks in _looks_by_character().values()
                             for look in looks}),
                        default=_LOOK_MAIN,
                        optional=True,
                        extra_dict={"if_looks": _looks_by_character()},
                        tooltip="Which of this character's outfits to wear. 'Main look' "
                                "is the best-known one; 'Random look (by seed)' changes "
                                "outfit with the seed. Shown only for a character with "
                                "more than one. The Random characters always "
                                "roll their outfit by seed.",
                    ),
                ],
                outputs=[io.String.Output(
                    display_name="character_json",
                    tooltip="The preset as JSON. Wire into Identity Forge's 'archetype_json', or into another preset's 'upstream' to stack them.",
                )],
            )

        @classmethod
        def validate_inputs(cls, costume: Any = None) -> "bool | str":
            # Naming the input skips ComfyUI's combo check: a look renamed or removed
            # since the workflow was saved falls back to the main look instead of
            # failing the whole queue.
            return True

        @classmethod
        def execute(cls, **kwargs: Any) -> "io.NodeOutput":
            character = kwargs.get("character", _NONE)
            look = kwargs.get("costume") or _LOOK_RANDOM
            looks = _looks_by_character().get(character, [])
            mask_mode = kwargs.get("mask", _MASK_DEFAULT)
            if look not in looks:
                if look == _UNMASKED_LOOK:
                    look, mask_mode = _LOOK_MAIN, _MASK_OFF
                look = _RENAMED_LOOKS.get(look, look)
            if looks and look not in (_LOOK_MAIN, _LOOK_RANDOM, *looks):
                _LOG.warning("%s has no costume named %r; using the main look.",
                             character, look)
            own = build_cosplayer_json(
                character,
                int(kwargs.get("seed", 0)),
                kwargs.get("look_level", _COSTUME_ONLY),
                mask_mode,
                kwargs.get("props", _PROP_OFF) == _PROP_ON,
                kwargs.get("random_scope", _SCOPE_ANY),
                kwargs.get("random_pool", _POOL_ALL),
                look,
            )
            character_json = merge_preset_documents(kwargs.get("upstream", ""), own)
            return io.NodeOutput(character_json)
