"""IdentityForge node — character description randomizer with constraint engine.

This module is split in two halves:

* **Engine** — pure functions (``generate_character`` and helpers) with no
  ComfyUI dependency, so they can be unit-tested without a ComfyUI install.
* **Node** — the V3 ``io.ComfyNode`` wrapper, only defined when ``comfy_api``
  is importable.

Design notes
------------
* ``gender`` and ``hair_color_scope`` are *control* fields (``"control": True``
  in :data:`data.fields.FIELD_DEFINITIONS`). They are read straight from their
  widgets, never randomized, and never emitted as descriptive text — they steer
  the option pools instead.
* A value that means "absent" (``"None"``, ``"no bag"``, ``"clean shaven"`` …)
  is skipped in the prose for readability but kept in the JSON for fidelity.
* The prose summarizes; the JSON is the complete, structured record.
"""
from __future__ import annotations

import logging

from collections import OrderedDict
from collections.abc import Iterator
import heapq
import json
import random
import re
from typing import Any, Literal, overload

# Dual import: package-relative inside ComfyUI (avoids polluting sys.path with
# the generic "data"/"nodes" names), absolute when run standalone for tests.
#: 1.2.0: runtime messages go to the logger, not stdout. ComfyUI owns root
#: logging configuration, so there is deliberately no handler and no
#: logging.basicConfig() call here. The logger NAME carries what the old
#: '[NodeName]' message prefix used to say, so those prefixes went with them.
_LOG = logging.getLogger(__name__)

try:
    from ..data.fields import (
        FIELD_DEFINITIONS, FIELD_FAMILIES, FIELD_HELP, OUTFIT_DESCRIPTIONS,
        SKIN_TONE_BANDS, ETHNICITY_REGION, OUTDOOR_LOCATIONS, STUDIO_BACKDROPS,
        INDOOR_ONLY_LIGHTING, OUTDOOR_ONLY_LIGHTING,
        HAIR_DEPENDENT_POSES, GARMENT_DEPENDENT_POSES, HAND_OCCUPIED_POSES,
        FERAL_POSES, LEGLESS_FERAL_POSES, ONE_HAND_POSES,
        FURNITURE_DEPENDENT_POSES,
        PALETTE_ADJECTIVES, PATTERN_TAILS, WORN_ITEM_RES,
        SHOE_RE, COLOUR_WORD_RE, PATTERN_WORD_RE, LEADING_ARTICLE_RE,
        WARM_ONLY_GARMENT_RE, BARE_TOP_RE, LAYER_WORD_RE, COLD_ONLY_GARMENT_RE,
        OUTER_LAYER_RE, LIGHT_LAYER_RE, MASCULINE_FAMILY_WEIGHTS, PALETTE_HUES,
        PALETTE_HUES_MASCULINE,
        FABRIC_WORD_RE, PATTERN_ADJECTIVES, PATTERN_LEAD_RES, PRINTLESS_LEAD_RE,
    )
    from ..data.constraints import (
        CONSTRAINT_RULES, RULES_BY_FIELD, RULES_BY_TARGET, RULES_BY_TRIGGER,
        LEGWEAR_BY_STYLE, _GATED_LEGWEAR,
        OUTERWEAR_BY_STYLE, OUTERWEAR_SEASONS, FOOTWEAR_BY_STYLE, _LOCATION_FAMILY,
        _BATHING_PLACES,
    )
    from ..data.cosplayers import COSPLAYERS
    from ..data.creatures import PERSON_BODIED
    from ..data.scale_places import (
        INDOOR_PLACES, SCALE_PLACES, WATER_PLACES, scale_place, scale_things,
    )
    from ..data.templates import COSTUME_SLOTS, LENGTH_SLOTS, fill_costume  # 2.0.0
except ImportError:  # pragma: no cover — standalone/test context
    from data.fields import (
        FIELD_DEFINITIONS, FIELD_FAMILIES, FIELD_HELP, OUTFIT_DESCRIPTIONS,
        SKIN_TONE_BANDS, ETHNICITY_REGION, OUTDOOR_LOCATIONS, STUDIO_BACKDROPS,
        INDOOR_ONLY_LIGHTING, OUTDOOR_ONLY_LIGHTING,
        HAIR_DEPENDENT_POSES, GARMENT_DEPENDENT_POSES, HAND_OCCUPIED_POSES,
        FERAL_POSES, LEGLESS_FERAL_POSES, ONE_HAND_POSES,
        FURNITURE_DEPENDENT_POSES,
        PALETTE_ADJECTIVES, PATTERN_TAILS, WORN_ITEM_RES,
        SHOE_RE, COLOUR_WORD_RE, PATTERN_WORD_RE, LEADING_ARTICLE_RE,
        WARM_ONLY_GARMENT_RE, BARE_TOP_RE, LAYER_WORD_RE, COLD_ONLY_GARMENT_RE,
        OUTER_LAYER_RE, LIGHT_LAYER_RE, MASCULINE_FAMILY_WEIGHTS, PALETTE_HUES,
        PALETTE_HUES_MASCULINE,
        FABRIC_WORD_RE, PATTERN_ADJECTIVES, PATTERN_LEAD_RES, PRINTLESS_LEAD_RE,
    )
    from data.constraints import (
        CONSTRAINT_RULES, RULES_BY_FIELD, RULES_BY_TARGET, RULES_BY_TRIGGER,
        LEGWEAR_BY_STYLE, _GATED_LEGWEAR,
        OUTERWEAR_BY_STYLE, OUTERWEAR_SEASONS, FOOTWEAR_BY_STYLE, _LOCATION_FAMILY,
        _BATHING_PLACES,
    )
    from data.cosplayers import COSPLAYERS
    from data.creatures import PERSON_BODIED
    from data.scale_places import (
        INDOOR_PLACES, SCALE_PLACES, WATER_PLACES, scale_place, scale_things,
    )
    from data.templates import COSTUME_SLOTS, LENGTH_SLOTS, fill_costume  # 2.0.0

# ---------------------------------------------------------------------------
# ComfyUI V3 API import — guarded so the engine helpers remain importable
# in environments where comfy_api is not installed (tests, CI).
# ---------------------------------------------------------------------------
try:
    from comfy_api.latest import io  # type: ignore[import-not-found]
    _COMFY_AVAILABLE: bool = True
except ImportError:  # pragma: no cover — exercised only outside ComfyUI
    _COMFY_AVAILABLE = False

# ---------------------------------------------------------------------------
# Derived constants
# ---------------------------------------------------------------------------

#: Fields that never get a user-facing widget (engine-generated).
_HIDDEN_FIELDS: frozenset[str] = frozenset({"outfit_description", "held_item"})

#: Hidden fields that are nonetheless honoured as preset-supplied locks (a costume
#: override and a cosplayer's signature prop). Everything else hidden is engine-only.
#:
#: **These two sets are EQUAL today, and that is not an accident worth collapsing.**
#: An audit flagged them as "identical twin constants"; the names are not redundant,
#: the *membership* happens to coincide because both hidden fields are currently
#: preset-supplied. The consequence is that
#: ``name not in _HIDDEN_FIELDS or name in _PRESET_HIDDEN_FIELDS`` is a tautology
#: right now -- it is kept because it is the clause that starts doing work the moment
#: a third engine-only hidden field is added, and rediscovering that requirement
#: after the fact is far more expensive than the dead branch. ``HiddenFieldTests``
#: pins the subset relation the clause depends on.
_PRESET_HIDDEN_FIELDS: frozenset[str] = frozenset({"outfit_description", "held_item"})

#: Fields drawn AFTER the main randomization loop, because their pool depends on the
#: finished ``outfit_description`` -- and for a randomly generated character that
#: string does not exist yet while the loop is running. It is composed afterwards,
#: from ``outfit_style``, in :func:`generate_character`.
#:
#: This bit us for real: gating ``legwear`` and ``tattoo_placement`` inside the loop
#: read an empty outfit every time, so legwear never appeared at all (0 in 2,000) and
#: forearm tattoos rendered under blazers. The symptom looked like two bad regexes;
#: the cause was one ordering mistake. Note that :func:`_performable_poses` reads the
#: same key from inside the loop and therefore only ever sees a PRESET costume -- for
#: a randomly generated outfit its garment check is inert. That is pre-existing and
#: is left alone here, but it is the same trap.
#: ``tattoos`` is here for a different reason from the other two: it needs no outfit
#: at all, but drawing it inside the loop would consume RNG *before*
#: ``_resolve_outfit_description``, shifting the outfit -- and therefore the whole
#: character -- for every existing seed. Deferring all three puts every new draw
#: after the last pre-existing one, so an identical seed yields an identical
#: character plus the new clauses. Verified, not assumed: see the seed-stability
#: check in tests/test_engine.py.
#: Draw order for the deferred fields. `outerwear` (1.5.0) goes BEFORE
#: `tattoo_placement`: a coat hides forearm/wrist/collarbone ink, so the placement has to
#: see it. It draws nothing when no coat is possible, so a coat-less character keeps the
#: placement it drew before. The set below is derived from this, so the two cannot drift.
_DEFERRED_ORDER: tuple[str, ...] = ("tattoos", "legwear", "outerwear", "tattoo_placement")
_DEFERRED_FIELDS: frozenset[str] = frozenset(_DEFERRED_ORDER)
#: 2.0.0: drawn after everything else, outfit and deferred fields included, by
#: :func:`_draw_pose_and_gaze`, so the pose sees the finished garment and the gaze sees
#: the pose. Unlike the deferred fields, rules naming these two are live: the draw
#: filters through :func:`_live_exclusions`.
_LAST_DRAWN: tuple[str, ...] = ("pose", "gaze")
_GAZE_VALUES: frozenset[str] = frozenset(FIELD_DEFINITIONS["gaze"]["female_options"])

#: The one shot_type value that occupies a hand (holding the camera at arm's length),
#: same as a held prop. Read by _performable_poses so a selfie never draws a
#: both-hands pose.
_SELFIE_SHOT_TYPE: str = "selfie framing at arm's length"

#: Field groups that are cosmetic and anatomically gender-neutral: an *explicitly
#: locked* value here (from an archetype/cosplayer preset) survives a downstream
#: gender override, because a man can wear bold glam just as a woman can. This lets
#: a forced-Male drag performer keep its glam makeup while *random* men still default
#: to the natural male pool. Only fields whose pools actually differ by gender (e.g.
#: makeup_style) are affected; identical-pool fields already pass the gate.
_GENDER_FLEXIBLE_GROUPS: frozenset[str] = frozenset({"Makeup"})

#: 2.4.0: eye cosmetics a LOCK keeps voiced on a bare face. A man's "no makeup"
#: default hid an Emo's or a New Wave look's locked eyeliner; random men lock nothing,
#: so their prose is unchanged. Lips, blush and contour stay hidden on purpose.
_BARE_FACE_KEEPS: tuple[str, ...] = ("eye_makeup", "eyeliner")

#: ``set_all_fields`` control values. "All to None" omits every field still on
#: "Random" (a blank-slate baseline) so only locked fields appear; a wired
#: character's signature look is exempt (see :func:`resolve_locked_fields`).
_SET_ALL_OFF = "Off"
_SET_ALL_NONE = "All to None"

#: Reserved key (not a real field) carrying a cosplay character label from a
#: connected Cosplayer node's ``_meta`` through the parsed-archetype dict.
_COSPLAY_LABEL_KEY = "__cosplay_label__"
#: Sentinel a downstream widget sends to mean "use the wired character's own
#: recorded control value" — i.e. honour a vault save's _meta. Distinct from
#: "Any", which is a generation-time choice, not a defer-to-preset.
_AUTO_PRESET = "Auto (preset)"
#: Reserved keys (not real fields) carrying the control values a saved
#: character recorded in _meta, surfaced through the parsed-archetype dict so
#: execute can defer to them when the widget is set to _AUTO_PRESET.
_WARDROBE_KEY = "__wardrobe__"
_HAIR_COLOR_SCOPE_KEY = "__hair_color_scope__"

#: Trailing "(...)" disambiguator on a roster key, e.g. "Blue Beetle (Ted Kord)".
_KEY_PARENTHETICAL_RE = re.compile(r"^(?P<base>.*?)\s*\((?P<paren>[^()]+)\)\s*$")


def _name_already_carries_franchise(name: str, franchise: str) -> bool:
    """True when appending ``(franchise)`` to ``name`` would stutter.

    The 0.77.0 rule ("a franchise-disambiguated key must not restate its franchise
    in the label") was enforced with an exact ``endswith("(<franchise>)")`` test,
    which only catches the case where the parenthetical *is* the franchise. Three
    shipped keys stuttered through that test for years -- "Ms. Marvel (Kamala Khan)
    (Marvel)", "Ms. Marvel (Sharon Ventura) (Marvel)" and "Duke Nukem (video game)
    (Duke Nukem)" -- and merging the Persona installments at 0.88.0 added a fourth,
    "Joker (Persona 5) (Persona)". Three shapes, one test:

    * the parenthetical IS the franchise -- "Jinx (League of Legends)";
    * either is a more specific form of the other -- "Mai (Avatar)" under
      "Avatar: The Last Airbender";
    * the base name already says it -- "Ms. Marvel", "Duke Nukem".

    The *narrower* direction of the second shape ("Joker (Persona 5)" under the
    series franchise "Persona") no longer occurs in the roster: 0.90.0 renamed that
    key to "Joker (Persona)" and added a ``validate_data.py`` rule forbidding a
    parenthetical that extends its franchise. The branch below still handles it, as
    defence in depth for data that has not been validated yet.

    Both the prefix test and the base-name test are word-bounded on purpose: a bare
    substring check would fire on any name that happened to contain a short
    franchise string, and a bare prefix check would let a one-letter parenthetical
    swallow a long franchise.

    * (2.0.0) the name IS the franchise -- "Shrek" under "Shrek" rendered
      "Shrek (Shrek)". It waited for the 2.0.0 full gallery re-render because it
      rewrites every eponymous entry's prose.

    **Scope.** Past those two exact tests, the rule applies only to keys that carry
    a "(...)" disambiguator. A name that merely contains its franchise
    ("Sterling Archer" under "Archer") keeps the suffix: there the franchise adds
    the show the name alone does not say.

    Prose-only -- no RNG draw here, so no seed drift.
    """
    if name.casefold() == franchise.casefold() or name.endswith(f"({franchise})"):
        return True
    match = _KEY_PARENTHETICAL_RE.match(name)
    if not match:
        return False
    folded = franchise.casefold()
    paren = match.group("paren").casefold()
    # Whichever is shorter must be a whole-word prefix of the longer.
    short, long = sorted((paren, folded), key=len)
    if re.match(rf"{re.escape(short)}\b", long):
        return True
    base = match.group("base").casefold()
    return re.search(rf"\b{re.escape(folded)}\b", base) is not None

#: Reserved key carrying a cosplayer's ``covers_face`` flag (see below) through
#: the parsed-archetype dict, the same way the cosplay label travels.
_COVERS_FACE_KEY = "__covers_face__"

#: Reserved key carrying a masked character's HEAD description, kept out of the
#: costume string on purpose (0.90.0).
#:
#: It used to be comma-appended to the costume, so "a head wrapped entirely in
#: blood-soaked gauze bandages" arrived as the SIXTH item of a "He wears ..."
#: garment list -- and t2i models rendered the clothes and ignored the head. The
#: maintainer's render review caught it on six entries at once (Silent Hill Nurse,
#: The Ghoul, Figrin D'an, Ithorian, Larfleeze, Dexter Jettster), every one of them
#: reading as an ordinary person in a costume.
#:
#: Same failure and same remedy as the tattoo clause: a description that competes
#: with a long clothing list loses, so it gets its own sentence.
_MASK_KEY = "__mask__"

#: Reserved key carrying a cosplayer's ``anatomy_note`` -- one sentence about the
#: BODY, voiced ahead of the clothing exactly as :data:`_MASK_KEY` is.
#:
#: Added 0.97.0 to close the gap the 0.96.0 limb-count fix left open. That fix works
#: by moving a count into a sentence that renders BEFORE the ``He wears ...`` list,
#: and the only such sentence a non-feral entry had was ``mask`` -- so it could not
#: reach the four multi-armed entries with no mask (``Shiva (Record of Ragnarok)``,
#: ``Salaak``, ``Spiral``, ``Greez Dritus``). This is that sentence, decoupled from
#: the head.
#:
#: **The note describes the body, never the clothes.** Garments belong in ``costume``;
#: putting one here would survive a downstream costume override and contradict it.
#: ``validate_data.py`` rejects a garment noun in the field.
#:
#: Distinct from a FERAL entry's ``anatomy``, which is a ``{slot: text}`` dict routed
#: into the species payload. ``anatomy_note`` is a plain string and is rejected on a
#: feral entry -- a beast already has a per-slot anatomy path and would voice the
#: body twice.
_ANATOMY_NOTE_KEY = "__anatomy_note__"

#: Reserved key carrying a cosplayer's ``subject`` noun (2.1.0): the lead phrase
#: uses it in place of "man" / "woman" ("a short pig-headed humanoid alien", "a
#: one-eyed cyclops woman"). A non-human face named only in a later sentence lost to
#: "a short man" on render (the Tellarite; Leela drew two eyes). The cosplayer node
#: omits it on unmask, where the person underneath shows.
_SUBJECT_NOUN_KEY = "__subject_noun__"

#: Reserved key carrying a cosplayer's ``covers_body`` flag through the parsed dict
#: (a full hard suit / armour / robot shell / exoskeleton — no skin for worn
#: jewellery to sit on).
_COVERS_BODY_KEY = "__covers_body__"

#: Reserved key carrying a cosplayer's ``covers_hair`` flag through the parsed dict
#: (a hood / cowl / helmet liner / replacing head-tails fully encloses the scalp,
#: but the face still shows — so hair is hidden while Face/Makeup stay).
_COVERS_HAIR_KEY = "__covers_hair__"

#: Reserved key carrying a cosplayer's ``covers_skin`` flag (full head-to-toe fabric/suit
#: coverage without hard-shell armour — hides skin_tone & ethnicity without dropping
#: body build/height or moving the character out of "People only").
_COVERS_SKIN_KEY = "__covers_skin__"

#: Reserved key carrying a cosplayer's ``size_scale`` tier ("giant" / "large" / "tiny")
#: through the parsed dict. The Cosplayer node already locks the entry's authored
#: ``scale_prose`` into the ``height`` slot, but that only states the scale in prose;
#: the engine needs the tier itself to keep the *scene* coherent with it (see
#: :func:`_scale_coherent_pool`). Travels exactly like the ``covers_*`` flags.
_SCALE_TIER_KEY = "__scale_tier__"

#: ``_meta`` keys that describe the *worn costume* rather than the document as a
#: whole, so a downstream node that supplies its own ``outfit_description`` makes
#: every one of them stale. Read by :func:`merge_preset_documents`, which is where
#: the "downstream wins" contract is enforced -- see its docstring for the leaks
#: this closes (Iron Man's faceplate rendering over a Hogwarts uniform, Godzilla's
#: scale on Hermione, a masked cosplayer suppressing an archetype's whole face).
_COSTUME_META_KEYS: tuple[str, ...] = (
    "covers_face", "covers_body", "covers_hair", "covers_skin", "mask", "size_scale",
    "anatomy_note", "subject",
)

#: Top-level section name a Modifier node adds to the chained preset document,
#: holding ``{field_or_group: descriptor}`` style modifiers.
_MODIFIERS_DOC_KEY = "_modifiers"

#: Reserved key carrying the parsed modifiers dict through the flattened
#: parsed-archetype dict (double-underscored so it never collides with a field).
_MODIFIERS_KEY = "__modifiers__"

#: JSON group a Creature node adds, holding ``{slot: prose}`` anatomy (a creature
#: head, integument, limbs …). Rendered by a dedicated species path, not the human
#: field engine, so its keys are *not* :data:`FIELD_DEFINITIONS` fields.
_SPECIES_GROUP = "Species & Anatomy"

#: Reserved key carrying the parsed species payload (slots + form + suppression)
#: through the flattened parsed-archetype dict.
_SPECIES_KEY = "__species__"

#: Reserved key carrying an archetype's per-gender variant look blocks
#: (``{"Female": {...}, "Male": {...}}``) through the flattened parsed-archetype
#: dict. Folded into the locks *after* the gender coin-flip so one archetype
#: selection yields either a coherent male or female look.
_VARIANTS_KEY = "__variants__"

#: Canonical transformation-form tokens emitted in a creature document's ``_meta``
#: (the node maps its friendlier widget labels onto these). ``Anthropomorphic`` and
#: ``Feral`` lead the prose with the creature; ``Subtle`` keeps the human subject and
#: appends the creature features as accents.
_FORM_ANTHRO = "Anthropomorphic"
_FORM_FERAL = "Feral"
_FORM_SUBTLE = "Subtle"
#: Creature classes whose anatomy slots describe the whole body (undead, golems,
#: aliens): the Anthropomorphic form calls them "humanoid", not a human "hybrid",
#: and drops the human body proportions (2.4.0).
_BODY_DEFINED_CLASSES = frozenset({"Monsters", "Aliens"})

#: Order anatomy slots are voiced / serialized in.
_SPECIES_SLOT_ORDER: tuple[str, ...] = (
    "head", "eyes", "integument", "arms", "hands", "legs_feet", "wings", "tail", "extras",
)

#: Field groups suppressed when a cosplayer sets ``covers_face`` — a full mask /
#: helmet / featureless head hides the randomized face, hair and makeup, so
#: describing them would only fight the costume at render time. Body and
#: demographics stay (the person under the mask is still a real body).
#:
#: **A WIDGET lock wins over this block; a preset lock does not (0.84.0).** Until
#: 0.84.0 the block dropped unconditionally, so on a masked character moving the
#: ``hair_color`` widget off ``Random`` did nothing, silently — the dead-widget failure
#: mode 0.83.0 closed for the wardrobe axis, and inconsistent with every other
#: suppression in this module (bald, full-shell skin, ``expression``), all of which
#: honour a lock.
#:
#: The fix keys off ``widget_locked``, **not** ``locked_clean``, and the distinction is
#: load-bearing rather than fussy. ``locked_clean`` merges three sources: the user's own
#: widget choices, a wired preset's authored ``signature`` / ``physique`` / ``eyes``
#: values, and the Cosplayer builder's injected ``"None"`` suppressions. Only the first
#: is a user decision. Measured on the shipped roster: **8 of 295** ``covers_face``
#: entries carry a ``signature`` pin in a concealed field (Princess Leia, The Atom,
#: Bo-Katan Kryze, Night Thrasher, Denji, Katana, Jane Foster Thor, Ermac) — and in every
#: one the mask is an *alternate* costume, so honouring the pin would render Leia's side
#: buns under the Boushh helmet. Honouring ``locked_clean`` here is therefore a
#: regression, not a fix; honouring ``widget_locked`` changes **no** shipped entry until
#: a user deliberately moves a widget.
_CONCEALED_FACE_GROUPS: frozenset[str] = frozenset({"Face", "Hair", "Makeup"})
#: Individual head-worn fields (outside the above groups) a full mask also hides.
_CONCEALED_FACE_FIELDS: frozenset[str] = frozenset({"earrings", "piercings"})

#: Fields a full mask hides that are dropped **only when not explicitly locked** (0.83.0).
#:
#: ``expression`` is the case this exists for. It lives in ``Setting & Shot``, not in
#: ``_CONCEALED_FACE_GROUPS``, so for every release a masked character has been rendering
#: "He wears a plush yordle suit. He is standing with arms crossed. **His expression is
#: steely.**" — a facial expression behind a moulded head. That was mechanical, never a
#: decision.
#:
#: **Why this is still a separate set from ``_CONCEALED_FACE_FIELDS``:** only the
#: membership differs now, not the semantics. Both blocks honour ``widget_locked`` as of
#: 0.84.0, but this one exists because ``expression`` lives in ``Setting & Shot`` — it is
#: not reachable by group, so it has to be named. Keeping it separate also keeps the
#: reason visible: these are fields a mask hides *incidentally*, not fields that describe
#: the head.
#:
#: 0.84.0 narrowed this from ``locked_clean`` to ``widget_locked`` so both blocks share
#: one rule — *the mask hides the face; only your own widget overrides it*. Verified a
#: no-op on shipped data: ``Harley Quinn`` is the only entry whose ``signature`` pins
#: ``expression`` and she is not ``covers_face``, and **no archetype sets
#: ``covers_face`` at all**. It is the future-proof half that matters — a masked entry
#: that pins an expression would otherwise reintroduce the exact bug this closed.
#:
#: ``mood`` deliberately stays: it describes the scene's atmosphere, not the face, and
#: reads fine over a mask. ``smile_type`` needs no entry — it is a Face field and the
#: group block already drops it.
_CONCEALED_FACE_SOFT_FIELDS: frozenset[str] = frozenset({"expression"})

#: Field groups suppressed when a cosplayer sets ``covers_body`` — a full hard
#: suit / armour / robot shell / exoskeleton leaves no bare skin for worn
#: jewellery or nails, so a randomized necklace/bracelet/ring/polish would only
#: render on top of the shell. Body and demographics stay (there is still a body,
#: and the silhouette has a height/build).
_CONCEALED_BODY_GROUPS: frozenset[str] = frozenset({"Jewelry & Nails"})

#: Individual fields dropped alongside ``_CONCEALED_BODY_GROUPS`` for a full shell:
#: ``accessories`` and ``bag`` (Clothing group) are worn/carried *on* the person —
#: sunglasses, a belt, a rattan bag — so a randomized draw would only render on top
#: of a mascot suit / armour shell (the sunglasses-on-Michelin-Man bug). The rest of
#: the Clothing group stays (the costume itself lives there via outfit_description).
#:
#: ``tattoos`` / ``tattoo_placement`` joined at 0.95.0. The tattoo axis shipped at
#: 0.90.0, *after* this set was written, and its standing rule -- ink sits on the body
#: under the costume, which is why it is deliberately absent from
#: ``_COSTUME_SUPPRESSED_EXTRAS`` -- silently assumed there is skin under the costume.
#: On a full shell there is none, so the placement clause described ink on a surface
#: that does not exist: measured at **7.9%** of ``covers_body`` + ``covers_face``
#: renders (38/480 across 60 entries x 8 seeds) -- Iron Man with "a soft watercolor
#: tattoo across the back of one hand", RoboCop with one on the neck, a Cylon
#: Centurion with a blackwork collarbone. Same shape as the 0.92.0 pose-gate finding:
#: a gate that predates the axis it needed to cover. Note this is the *shell* rule,
#: not the costume rule -- a character in ordinary clothes still gets ink.
_CONCEALED_BODY_FIELDS: frozenset[str] = frozenset({
    "accessories", "bag", "tattoos", "tattoo_placement",
})

#: Field groups suppressed when a cosplayer sets ``covers_hair`` — a hood / cowl /
#: helmet-liner (or alien head-tails) fully encloses the scalp while the face still
#: shows, so a randomized "Her hair is ..." line would only contradict the covering.
#: Narrower than ``covers_face`` (which also drops Face + Makeup): here the face is
#: visible, so only the Hair group goes.
_CONCEALED_HAIR_GROUPS: frozenset[str] = frozenset({"Hair"})

#: Scalp-hair fields dropped when ``hair_length`` resolves to "bald" — there is no
#: hair for a colour/texture/style/part/highlight/accessory to describe, so any of
#: them would only contradict the bald head. ``hair_length`` itself stays (it is
#: what voices the bald head) and ``facial_hair`` stays (bald + beard is natural).
#: Mirrors the Cosplayer node's ``_BALD_SUPPRESS`` for costume-declared bald heads.
_BALD_SCALP_FIELDS: tuple[str, ...] = (
    "hair_color", "hair_texture", "hair_style", "hair_part",
    "hair_highlights", "hair_accessory",
)

#: Body/Demographics fields dropped when a character is BOTH fully masked
#: (``covers_face``) AND a full hard shell (``covers_body`` / ``_FULL_COVER_RE``):
#: the being is entirely encased, so a randomized human ``skin_tone`` would render as
#: a stray patch of bare skin under the armour/droid plating (Iron Man, 2-1B, 4-LOM).
#: ``covers_face`` already drops the other skin fields (complexion / skin_details /
#: freckles are Face group; skin_finish is Makeup); only ``skin_tone`` (Body) leaks.
#: ``ethnicity`` (Demographics) joins it as of 0.65.0: it describes the cosplayer under
#: the costume, which is a deliberate design elsewhere (see the Cosplayer node's
#: "Costume only" tooltip), but on an entirely-encased character (Iron Giant, Ultraman,
#: Salacious Crumb, 2-1B, ...) mentioning it only risks biasing the render toward a
#: visible human trait with nothing left to attach it to. An explicit user lock on
#: either field is respected, same as every other suppression in this module.
#:
#: 1.5.1 widened it to the WHOLE randomized human body (renamed from
#: ``_CONCEALED_SHELL_SKIN_FIELDS``). The maintainer's Megatron render was a bare
#: bronze human torso inside robot plating and Chopper came back as a man sitting in
#: an astromech: the prose opened "a short 38-year-old Korean man with a slender
#: build ... slightly narrow shoulders, a slightly defined chest ...", and a T2I model
#: draws every body it is told about. Even a correctly shelled R2-D2 read "a muscular
#: physique with very broad shoulders, a muscular chest". Under a full shell the
#: wearer's age, build and proportions are invisible, so only AUTHORED values speak:
#: an entry's canon ``physique`` (Full character), its ``scale_prose`` and any widget
#: lock arrive in ``locked_clean`` and survive, exactly like the skin/ethnicity case.
_ENCASED_HIDDEN_FIELDS: frozenset[str] = frozenset({
    "skin_tone", "ethnicity", "age", "body_type", "height", "bust", "waist", "hips",
    "shoulder_width", "neck_length", "posture", "fitness_level",
})

#: Skin/demographic fields dropped when a character is fully masked AND covered
#: head-to-toe in cloth/spandex/flight-suit/gear (``covers_skin``): keeps visible
#: body build, height and "People only" classification while preventing stray
#: human skin tones and ethnicities under a closed mask (Spider-Man, Deadpool, ...).
_SKIN_HIDDEN_FIELDS: frozenset[str] = frozenset({"skin_tone", "ethnicity"})

#: Control fields: read from their toggle, never randomized, never described.
_CONTROL_FIELDS: frozenset[str] = frozenset(
    name for name, meta in FIELD_DEFINITIONS.items() if meta.get("control")
)

#: Canonical group ordering for prose and JSON output. ``Species & Anatomy`` sits
#: right after Demographics — it sets the substrate the rest is rendered on, and a
#: Modifier node can target the whole group by this name (it reads ``_GROUP_ORDER``).
_GROUP_ORDER: tuple[str, ...] = (
    "Demographics", _SPECIES_GROUP, "Body", "Face", "Hair", "Makeup",
    "Jewelry & Nails", "Clothing", "Setting & Shot",
)

#: Pronoun maps keyed by gender.
_SUBJ = {"Female": "She", "Male": "He", "Any": "They"}
_POSS = {"Female": "Her", "Male": "His", "Any": "Their"}
_GENDER_NOUN = {"Female": "woman", "Male": "man", "Any": "person"}

#: Values that read as "absent" and are skipped in prose.
_ABSENCE_EXACT: frozenset[str] = frozenset({
    "natural bare", "bare natural lips", "bare nails", "clean shaven", "none",
})

#: Gloved/gauntleted hands cover the fingers, so a randomized fingernail polish or
#: ring would render *on top of* the glove (a reported t2i bug). When the resolved
#: outfit covers the hands the engine forces the finger fields (nails, rings, and
#: ring-typed other_jewelry) absent — see ``generate_character``. ``_FINGERLESS_RE``
#: opts out: fingerless gloves expose the fingers, so nails/rings should still show.
#: Iconic power rings worn *over* the glove (Green Lantern, Sinestro) live in the
#: costume prose (outfit_description), not the ``rings`` field, so they are untouched.
_GLOVE_RE = re.compile(r"\b(?:glove|gauntlet|mitten)s?\b", re.IGNORECASE)
_FINGERLESS_RE = re.compile(r"fingerless", re.IGNORECASE)

#: 1.5.3: a mask/veil/scarf worn over the mouth or nose hides the lips, smile, nose and
#: any beard, but a costume-text mask is not ``covers_face`` so those fields were still
#: voiced ("petite and defined lips ... a soft smile ... glossy lip colour") and the
#: model drew the mouth it was told about, dragging Kitana's mask down under the chin.
#: A pulled-down mask ("face mask pulled down around the neck") and an upper-face half
#: mask do not match: neither covers the mouth.
_LOWER_FACE_COVER_RE = re.compile(
    r"\b(?:mask|veil|scarf|bandana|respirator|rebreather|muzzle|cloth|gaiter|balaclava|collar)\b"
    r"[^,;]{0,40}?\b(?:covering|over|across|up over)\s+(?:the\s+|her\s+|his\s+)?"
    r"(?:mouth|nose|lower\s+(?:half\s+of\s+the\s+)?face)",
    re.IGNORECASE,
)
_LOWER_FACE_HIDDEN_FIELDS: tuple[str, ...] = (
    "lips", "smile_type", "nose", "lips_makeup", "facial_hair", "expression",
    "jawline", "chin",  # 1.5.4: a jaw the mask hides is drawn as an exposed one
)

#: An outfit that already includes headwear (a top hat, a helmet, a hood) can't
#: also wear a randomized hat from the ``accessories`` field — "a top hat …
#: accessorized with wide brim sun hat" stacks two hats (the reported quirk).
#: When the resolved outfit_description reads as headwear, the engine drops a
#: hat-valued ``accessories`` draw (non-hat accessories — sunglasses, belts,
#: scarves — still show; an explicit user lock is respected, as with gloves).
#: ``_HAT_ACCESSORY_VALUES`` mirrors the hat entries of the ``accessories``
#: pool in ``data/fields.py`` — keep the two in sync when editing that field.
_HAT_RE = re.compile(
    r"\b(?:hat|cap|beret|hood(?:ed)?|helm(?:et)?|cowl|crown|tiara|beanie|fedora|"
    r"turban|headdress|headpiece|headscarf|bonnet|sombrero|circlet|diadem|veil|"
    r"visor)s?\b",
    re.IGNORECASE,
)
_HAT_ACCESSORY_VALUES: frozenset[str] = frozenset({
    "wide brim sun hat", "baseball cap", "beret", "woven hat",
    # 0.83.0 additions to the accessories pool. Keeping this in sync is mandatory --
    # the docstring above says so, and a missed entry means that hat can stack on a
    # hooded or helmeted outfit. Enforced mechanically by
    # ``GloveAccessoryTests.test_hat_accessory_values_stay_in_sync_with_the_pool``
    # rather than by someone reading this comment.
    "flat cap", "bucket hat", "wool beanie",
})

#: ``accessories`` values that cover the hands (0.83.0). ``_GLOVE_RE`` has always scanned
#: ``outfit_description``, but gloves became drawable from the ``accessories`` field in
#: 0.83.0, and a randomized glove there hides the fingers exactly the same way — so nails
#: and rings have to be dropped for it too, or polish renders on top of leather.
#: ``fingerless gloves`` is deliberately NOT here: it exposes the fingers, the same
#: carve-out ``_FINGERLESS_RE`` makes for costume text.
_GLOVE_ACCESSORY_VALUES: frozenset[str] = frozenset({
    "leather gloves", "long opera gloves",
})

#: Costume phrases that mean the whole body is encased in a hard shell — a robot /
#: droid / powered armour / full plate / exoskeleton / carapace — so there is no
#: bare skin for worn jewellery or nails to sit on. Detected on the resolved
#: outfit_description; when matched (or the ``covers_body`` flag is set) the engine
#: drops the Jewelry & Nails group so a random necklace/ring/polish can't render on
#: top of the shell. Kept conservative (terms that imply full hard coverage, never
#: a bare-chested gladiator's "breastplate" or a partial "cybernetic arm").
#: 0.78.0: every ``armor`` alternative accepts ``armour`` too. The pattern was
#: American-only while data/cosplayers.py carried 32 British-spelled values, so
#: those entries silently failed the full-shell test and drew necklaces and drop
#: earrings over plate armour. The data has been normalised to the majority
#: spelling (202 vs 32), but the regex stays spelling-agnostic because
#: user_options.json is free text and no validator can reach it.
_FULL_COVER_RE = re.compile(
    r"exoskeleton|carapace|\bdroid\b|\brobot\b|android|"
    r"power(?:ed)?[ -]armou?r|powered exosuit|\bexosuit\b|armou?red bodysuit|"
    r"plate armou?r|armou?r plating|beskar|mjolnir|bio-armou?r|"
    r"suit of .{0,40}?armou?r",
    re.IGNORECASE,
)

#: Random accessory "extras" dropped when a specific costume is provided
#: (``outfit_description`` locked by an archetype / cosplayer / a user-typed outfit).
#: A styled costume is a complete, intentional look; a random tote, a wristwatch, a
#: scrunchie or a pair of sunglasses bolted on top reads as anachronistic or just
#: noise (a designer bag on a samurai, a watch on a caped hero, a claw clip on a
#: knight). Explicit locks are respected -- a look that authored a signature scarf
#: (Parisian Chic), flower crown (Cottagecore) or hair comb (Regency) keeps it -- and
#: a plain no-costume run keeps them all (a random modern person may carry/wear them).
#: Jewellery/nails are NOT here: they sit on the body and are governed by the shell
#: rule (a full shell drops the whole Jewelry & Nails group), and a character may
#: coherently wear earrings or a ring over a costume.
#: ``legwear`` joins them at 0.90.0 for the doubling reason rather than the
#: anachronism one: an authored costume that already says "grey thigh-high stockings"
#: (Lucy) or "knee-high socks" (the school-uniform entries) would otherwise get a
#: second, contradicting pair randomized on top of it. Tattoos deliberately do NOT
#: join -- ink sits on the body under the costume, the same argument that keeps
#: jewellery out of this set.
_COSTUME_SUPPRESSED_EXTRAS: frozenset[str] = frozenset({
    "bag", "watch_type", "hair_accessory", "accessories", "legwear",
    "outerwear",  # 1.5.0: a costume is a finished look; it is never drawn for one
})

#: ``footwear`` values that need a whole replacement clause rather than the default
#: "in <value>" -- "in bare feet" is clumsy where "barefoot" is idiomatic, and it is an
#: adverb, so it takes no preposition at all. Keyed on the pool value so the option list
#: is untouched (removing a shipped combo value is a soft break).
_FOOTWEAR_CLAUSES: dict[str, str] = {"bare feet": "barefoot"}

#: 1.7.0: ``shot_type`` distances that crop the feet out of frame. The prose drops the
#: footwear clause for these (measured: every framing named the shoes, "extreme
#: close-up on face" included). Prose only -- the JSON keeps the shoes, because a
#: replay (Turnaround, Vault Load) reads them back out of ``outfit_description`` and
#: a full-body view of the same character must still have them. Matched on the part
#: before the first comma, so a Turnaround view ("medium shot from waist up, side
#: profile") counts too. Footwear the user locked on the WIDGET is still voiced (a lock
#: beats a guard); a wired lock is not, since a replay wires every field back in and must
#: reproduce the original prose.
_FEET_OUT_OF_FRAME_SHOTS: frozenset[str] = frozenset({
    "extreme close-up on face", "close-up portrait", "medium close-up from chest up",
    "medium shot from waist up", "cowboy shot from mid-thigh up",
})
#: 1.10.0: the framings that also crop the legs, so tights and stockings are not voiced.
#: A cowboy shot still shows the thighs.
_LEGS_OUT_OF_FRAME_SHOTS: frozenset[str] = _FEET_OUT_OF_FRAME_SHOTS - {
    "cowboy shot from mid-thigh up"}

#: Fields ``_compose_outfit_clause`` writes into a generated ``outfit_description``
#: verbatim, so a Modifier descriptor on one must decorate that copy too -- before
#: 1.7.0 ``footwear: anti-gravity hover`` reached the JSON and never the prose.
#: ``clothing_color`` and ``clothing_pattern`` are left out: the composer voices a
#: hue from the palette and a reworded pattern tail, so their values are not in the
#: text to decorate.
_VERBATIM_OUTFIT_FIELDS: tuple[str, ...] = ("footwear", "legwear")

#: 1.5.2: values whose words draw an OBJECT (maintainer renders): "money piece
#: highlights" drew a fan of banknotes, "feathered brows" drew feathers along the
#: neckline, "birthmark on neck" beside a collarbone tattoo drew a red paint splash.
#: Same fix as ``tie-dye``: the value (and JSON) stays, only the words change.
_OBJECT_TOKEN_CLAUSES: dict[tuple[str, str], str] = {
    ("hair_highlights", "money piece"): "bold bright highlights on the two front strands",
    ("eyebrow_makeup", "feathered"): "softly brushed-up brows",
    ("skin_details", "birthmark on neck"): "a small light-brown birthmark on the side of the neck",
    # 1.5.3: values with no noun of their own. "a delicate gemstone" drew a loose stone or
    # a necklace pendant (no ring), and "a prominent brow ridge forehead" read as two nouns.
    ("rings", "delicate gemstone"): "a delicate gemstone ring",
    ("rings", "simple band"): "a simple band ring",
    ("rings", "stacked thin bands"): "stacked thin band rings",
    ("bracelet", "cuff"): "a cuff bracelet",
    ("forehead", "prominent brow ridge"): "a prominent brow ridge",
}

#: 1.5.3: "an elegant neck" is a feminine-coded phrase; a masculine presentation gets the
#: plain length word. Voice only -- the pool value (and JSON) is unchanged.
_MASCULINE_NECK_CLAUSES: dict[str, str] = {"elegant": "a long neck"}

#: 1.5.3: hair-style families whose hair is GATHERED. Voiced "hair is <length colour>, high
#: ponytail" the style reads as a second, separate hairdo (a render drew a girl with loose
#: hair beside one with a bun); "worn in ..." says it is the same hair.
_GATHERED_HAIR_STYLES: frozenset[str] = frozenset(
    v for fam in ("half-up", "ponytail", "bun_small", "bun_gathered", "knots", "pigtails")
    for v in FIELD_FAMILIES["hair_style"][fam]["variants"])


#: 1.7.0: the same reasoning for every NOUN style. Hung bare after the comma ("hair is long
#: wavy brown, French braid") a cut or braid read as a tag list and dropped its article.
#: Styles that are already predicates ("worn down", "slicked back") keep their words; a
#: fringe or a finish takes "with"; any other drawn style is "worn in" one. Values outside
#: the families (a free-text lock) are voiced as written.
_PREDICATE_HAIR_STYLES: frozenset[str] = frozenset(
    v for fam in ("loose_styled", "loose_natural")
    for v in FIELD_FAMILIES["hair_style"][fam]["variants"]) - {"tousled bedhead"}
_WITH_HAIR_STYLES: frozenset[str] = frozenset(
    v for fam in ("bangs", "loose_wet") for v in FIELD_FAMILIES["hair_style"][fam]["variants"])
_FAMILY_HAIR_STYLES: frozenset[str] = frozenset(
    v for fam in FIELD_FAMILIES["hair_style"].values() for v in fam["variants"])

#: 1.7.0: lengths that are a noun (a cut), not a measure. Voiced last behind an article
#: ("a sleek straight dark brown chin length bob"), never mid-run ("chin length bob sleek
#: straight dark brown").
_NOUN_HAIR_LENGTHS: frozenset[str] = frozenset({"short pixie", "chin length bob"})


def _hair_style_voice(style: str) -> str:
    if style in _PREDICATE_HAIR_STYLES or style not in _FAMILY_HAIR_STYLES:
        return style
    if style == "half up half down":
        return f"worn {style}"
    if style in _WITH_HAIR_STYLES:
        return f"with {_article_if_singular(style)}"
    return f"worn in {_article_if_singular(style)}"

#: 1.5.0 round 4: how a MASCULINE presentation voices its jewellery. "a cross necklace"
#: rendered as a fine, glittering diamond-cut chain on a man; plain-metal wording and a
#: single stud steer the model to what a man actually wears. The field values (and the
#: JSON) are unchanged -- only the words differ, and a Feminine wardrobe keeps the plain
#: value names.
_MASCULINE_JEWELRY_CLAUSES: dict[str, str] = {
    "cross necklace": "a small plain cross on a steel chain",
    "subtle chain": "a plain steel chain",
    "beaded necklace": "a wooden bead necklace",
    # 1.5.2: "a small silver stud" still rendered a dangling charm; "plain" keeps it a stud.
    "small silver studs": "a small plain silver stud in one ear",
    "small gold studs": "a small plain gold stud in one ear",
    "diamond studs": "a small diamond stud in one ear",
    "chain bracelet": "a plain steel chain bracelet",
    "cuff": "a plain metal cuff bracelet",
    "beaded bracelet": "a wooden bead bracelet",
    "statement ring": "a chunky silver ring",
}

#: Paired accessories voiced as a pair (1.5.0): "accessorized with leather gloves"
#: rendered a single glove on one hand in maintainer testing.
_ACCESSORY_CLAUSES: dict[str, str] = {
    "leather gloves": "a pair of leather gloves",
    "fingerless gloves": "a pair of fingerless gloves",
    "long opera gloves": "a pair of long opera gloves",
    "earmuffs": "a pair of earmuffs",
}

#: Garments with neither pockets nor a collar -- swimwear, a leotard / bodysuit, a
#: gown, a toga. The three ``GARMENT_DEPENDENT_POSES`` ("hands in pockets", "touching
#: the collar", "adjusting one cuff") assume a shirt or jacket, so they are as
#: unperformable here as under
#: a full hard shell and get dropped the same way. Conservative: only garments that
#: clearly lack both (never a "suit"/"shirt"/"dress", which may have pockets).
_POCKETLESS_GARMENT_RE = re.compile(
    r"\b(?:swimsuit|swimwear|swim trunks|board shorts|trunks|bikini|monokini|"
    r"one-piece|speedo|wetsuit|leotard|unitard|bodysuit|catsuit|gown|toga|"
    r"loincloth|bedlah|tutu)s?\b",
    re.IGNORECASE,
)

#: Maximum constraint-propagation passes before giving up (cycle guard).
_MAX_CONSTRAINT_ITERATIONS: int = 12

#: The "Auto" sentinel for the manual-only ``size_scale`` control. It is not a tier
#: and is never selected by the randomizer -- ``Auto`` means "say nothing about
#: scale", which is why the field is bias-free by construction. Same contract as the
#: Creature node's ``integument_finish``: adding tiers cannot dilute anything,
#: because nothing is ever drawn from this pool.
_SIZE_SCALE_AUTO: str = "Auto"

#: ``height`` values that are BARE ADJECTIVES, and therefore read wrong in the
#: trailing list of the lead sentence: "a 22-year-old man with an average build
#: **and short**". Voiced as a PRENOMINAL adjective instead -- "a short
#: 22-year-old man with an average build" -- which is the same token in a slot
#: English actually allows, so a t2i prompt keeps the word and loses the wart.
#: Size precedes age in English adjective order, so this goes at the FRONT of the
#: lead, ahead of ``age`` and ``ethnicity``.
#:
#: **Membership is deliberately a literal list, not a computed one.** ``height`` is
#: also the slot :data:`_SIZE_SCALE_PHRASES` and a Cosplayer's ``scale_prose``
#: write into ("so colossal that the tiny houses ..."), and those are hand-authored phrases
#: that already read correctly where they are. Anything not named here -- the three
#: noun-phrase values, and every free-text override -- stays in the trailing list
#: untouched. ``HeightPrenominalTests`` pins every member against
#: ``FIELD_DEFINITIONS["height"]`` so a renamed value fails loudly instead of
#: silently falling back to the old wording.
_PRENOMINAL_HEIGHTS: frozenset[str] = frozenset({
    "very petite", "petite", "short", "tall", "statuesque", "very tall",
})

#: Hand-authored scale phrases, one per tier, that REPLACE the ``height`` value.
#:
#: This reuses the proven Cosplayer ``size_scale`` / ``scale_prose`` machinery: the
#: phrase is locked into the ``height`` slot with override=True, so it renders in the
#: LEAD sentence ("a 34-year-old woman with a slim build, well over seven feet
#: tall, and fair skin") rather than being prepended somewhere weaker. ``height``'s
#: two gender pools are identical, so ``_gender_permits`` short-circuits True and
#: passes the free text through -- the same route the body-paint skin anchor uses.
#:
#: Wording follows the doctrine established across 0.55.0/0.63.0 and must not be
#: "improved" casually:
#:   * CONCRETE MEASUREMENTS, never comparison objects. "beside a towering oak" or
#:     "the size of a mouse" makes t2i render the oak or the mouse. The one exception
#:     (2.15.0) is the giants: small people at the feet ARE the scale; "fifty feet tall"
#:     alone drew a normal person. For every extreme tier see :data:`_SCALE_SCENES`.
#:   * Never "insect-sized" / "three apples high" for the same reason.
#:   * Giant tiers pair scale with mass ("hulking", "dwarfing"), because a plain
#:     "very tall" reads as a tall human rather than a change of scale.
_SIZE_SCALE_PHRASES: "OrderedDict[str, str]" = OrderedDict([
    ("tiny", "so tiny that everyday things are giant"),
    ("miniature", "only two feet tall, with normal adult proportions"),
    ("short", "notably short and slight of frame"),
    ("large", "powerfully built and well over seven feet tall"),
    ("towering", "so gigantic that everything around is tiny"),
    ("colossal", "so colossal that whole buildings look like toys"),
])

#: Tiers that change the subject's *scale* rather than merely their stature, keyed
#: by both vocabularies that reach this code: the widget's tier names above and the
#: Cosplayer entry's ``size_scale`` ("giant"/"large"/"tiny").
#:
#: ``short`` and ``large`` are deliberately in NEITHER set. ``large`` (the widget's tier,
#: and a seven-to-nine-foot character such as Hulk) is a very tall *person* who fits
#: indoors, so it only drops the framings that hide the body and the petite builds.
_GIANT_TIERS: frozenset[str] = frozenset({"giant", "towering", "colossal"})
_TINY_TIERS: frozenset[str] = frozenset({"tiny", "miniature"})

#: 2.15.0: the opening sentence that makes an extreme size read, keyed by the ``height`` text
#: (a tiny Cosplayer entry opts in by using the ``tiny`` phrase as its ``scale_prose``).
#: Measured in renders: a size claim alone, in any wording, drew a normal person or a
#: bobblehead, and so did standing *beside* a chair, a door or tall grass. What works for a small
#: person is a camera on the ground with one ordinary thing rising out of the frame behind them
#: (``data/scale_places.py``), the whole body in frame, and no close-up face detail
#: (:data:`_SCALE_HIDDEN_GROUPS`). The thing is background, and the person stands on the surface
#: it belongs on (the ground, a bar top, a desk), never on the thing. "Resting on the {surface}
#: behind" keeps it from floating. They are always alone: never add a hand or a crowd for
#: scale. "Miniature", "macro photograph" and "tiny figure" draw a plastic figurine; say
#: "real, living".
_SCALE_SCENES: dict[str, str] = {
    _SIZE_SCALE_PHRASES["tiny"]:
        "Photo with the camera resting on the {surface}: a real, {who} only a few inches tall, "
        "{proportions}{stance} on the {surface}, alone, whole body in frame, with {thing}",
    _SIZE_SCALE_PHRASES["miniature"]:
        "Photo with the camera resting on the {surface}: a real, {who} only two feet tall, "
        "{proportions}{stance} on the {surface}, alone, whole body in frame, with {thing}",
    _SIZE_SCALE_PHRASES["towering"]:
        "Photo from the front and far away of a {giant} {stance} at full height, whole body and "
        "both feet in frame, {ground}",
    _SIZE_SCALE_PHRASES["colossal"]:
        "Photo from the front and far away of a {giant} {stance} at full height, whole body and "
        "both feet in frame, {ground}",
}

#: The scenery a colossal character's own ``scale_prose`` names ("so huge that the tiny houses
#: and trees all around are only knee-high"). In the prose, a place with a town of its own
#: names it instead; the stored height keeps the authored words.
_STOCK_SCENERY_RE = re.compile(
    r"\bthe tiny (?:houses|buildings|cars) and (?:trees|cars|people)\b(?: all around)?")


def _scale_opener(height: str, resolved: dict[str, str], gender: str, giant: str,
                  creature: str = "") -> str:
    """The opening sentence for an extreme size, or ``""`` for a height with no scene.

    The thing behind a small person is picked by the character and scene, not the seed, so a
    character recalled from the vault keeps it, and so does every view of a sheet. ``creature``
    names a small subject that is no human being.
    """
    location, light = resolved.get("location") or "", resolved.get("lighting")
    place = scale_place(location)
    things = scale_things(
        "tiny" if height == _SIZE_SCALE_PHRASES["tiny"] else "miniature", location,
        indoors=(True if light in INDOOR_ONLY_LIGHTING
                 else False if light in OUTDOOR_ONLY_LIGHTING else None))
    pick = random.Random("|".join(
        resolved.get(f) or "" for f in ("location", "pose", "lighting", "body_type", "eye_color")))
    spec = SCALE_PLACES.get(place, {})
    reach = "knees" if height == _SIZE_SCALE_PHRASES["towering"] else "ankles"
    if "giant" in spec:
        ground = f"with {spec['giant']} only reaching the {reach}"
    else:
        ground = (f"with a whole tiny {spec.get('town', 'town')} around the {giant}'s feet, its "
                  f"rooftops only reaching the {reach}")
    if place in WATER_PLACES:
        ground = f"both feet on the dry shore, {ground}"
    elif place in INDOOR_PLACES and place != "studio":
        ground = f"the head almost touching the ceiling, {ground}"
    thing, surface = pick.choice(things)
    return _SCALE_SCENES.get(height, "").format(
        who=(f"living {creature}" if creature
             else f"living grown {_GENDER_NOUN.get(gender, 'person')}"),
        proportions="" if creature else "with normal adult proportions, ",
        giant=giant, ground=ground, thing=thing, surface=surface,
        stance="posed" if resolved.get("pose") in _SCALE_BLOCKED_POSES else "standing")


#: The framings that hold a doll-sized person whole. ``shot_type`` is flat, so this is
#: bias-free. "Wide shot with subject off-center" is out: it cropped the person every time.
_TINY_SCENE_SHOTS: frozenset[str] = frozenset({
    "full body shot", "full body shot with environment visible",
    "wide shot with subject at center", "straight-on eye level",
})

#: Random detail only a close-up can show. Voiced, it pulls the camera in to the face.
_SCALE_HIDDEN_GROUPS: frozenset[str] = frozenset({"Face", "Makeup", "Jewelry & Nails"})

#: Whole ``pose`` families a towering person may not draw: they need a seat or wall that size
#: (a giant sat on nothing), or fold up the body whose height is the point. The ``gesture``
#: family is here for "resting chin on one hand", which draws a seated person.
_SCALE_BLOCKED_POSES: frozenset[str] = frozenset(
    pose for family in ("leaning", "seated", "seated_floor", "seated_perch", "gesture")
    for pose in FIELD_FAMILIES["pose"][family]["variants"])

#: The small sizes lose the poses that need a seat or wall their own size, and ``gesture``,
#: which sat a tiny man on the table edge. Sitting, kneeling or lying on the ground still
#: shows the size (render-tested).
_SMALL_BLOCKED_POSES: frozenset[str] = frozenset(
    pose for family in ("leaning", "seated", "seated_perch", "gesture")
    for pose in FIELD_FAMILIES["pose"][family]["variants"])

#: Whole ``location`` families a small person is not sent to at random: the thing behind them has
#: to be part of the place, and a cup on a rock or a bottle by a carousel is only litter. Hand-sized
#: things live in homes, food places, shops and workplaces; benches and tables also stand in cities.
_STRAY_PROP_PLACES: dict[str, frozenset[str]] = {
    size: frozenset(place for family in families
                    for place in FIELD_FAMILIES["location"][family]["variants"])
    for size, families in {
        "inch": ("leisure_fitness", "civic_institutional", "transit_travel", "transit_vehicle",
                 "urban_outdoor", "urban_landmark", "nature_outdoor", "nature_landmark"),
        "doll": ("nature_outdoor", "nature_landmark"),
    }.items()}

#: Whole ``location`` family kept away from ``large`` (7-9 ft) characters at random:
#: cramped vehicles, compartments, cabins and elevators. An explicit user lock still wins.
_LARGE_BLOCKED_PLACES: frozenset[str] = frozenset(
    FIELD_FAMILIES["location"]["transit_vehicle"]["variants"]
)

#: Framings that can actually carry a change of scale. A subject is only legible as
#: fifty feet tall when the frame holds enough of the world to compare them against,
#: or looks up at them from ground level. Everything else in ``shot_type`` -- every
#: portrait, every medium shot, every profile -- crops the reference away and renders
#: an ordinary person, no matter how emphatic the scale phrase in the prose is.
#:
#: Measured before this existed: 71 giant entries x 30 seeds drew a framing from this
#: set 26.2% of the time and an outdoor location 25.9% of the time, so a giant render
#: that could read as giant was roughly a 1-in-14 event.
#:
#: BIAS: ``shot_type`` is not in FIELD_FAMILIES and carries no ``weights`` map, so the
#: pick is flat uniform and narrowing the pool cannot redistribute anything. Same
#: property the 0.63.0 camera-only rework relied on.
_SCALE_SHOWING_SHOTS: frozenset[str] = frozenset({
    "full body shot with environment visible",
    "wide shot with subject at center",
    "wide shot with subject off-center",
    "extreme wide establishing shot",
    "low angle looking up",
    "worm's-eye view from ground",
})

#: Framings that show a seven-to-nine-foot body, indoors or out.
_LARGE_SHOWING_SHOTS: frozenset[str] = frozenset({
    "full body shot", "full body shot with environment visible",
    "cowboy shot from mid-thigh up", "wide shot with subject at center",
    "low angle looking up", "worm's-eye view from ground",
})

#: The mirror problem at the other end: a small subject in an establishing shot is a few
#: pixels. This light rule is for the small cosplay characters whose own shape shows the
#: size (Yoda, Pikachu); a doll-sized person needs :data:`_SCALE_SCENES`.
_SHOTS_TOO_WIDE_FOR_TINY: frozenset[str] = frozenset({
    "extreme wide establishing shot",
    "wide shot with subject off-center",
})

#: The only two ``body_type`` values that state *stature* rather than *shape*. They
#: land in the lead sentence two words from the scale phrase -- "a petite and curvy
#: build, colossal and hundreds of feet tall" -- and a flat contradiction beside a
#: high-attention token is exactly the failure the 0.78.0 Krusty fix documented.
#:
#: Deliberately narrow: "very slim" / "slender" / "lean" describe build, not size, and
#: a slender fifty-foot figure is perfectly coherent. Culling those would trade a real
#: contradiction for lost variety. ``body_type`` is flat (no families, no weights), so
#: removing two of nineteen values is bias-free.
_STATURE_BODY_TYPES: frozenset[str] = frozenset({"petite and slim", "petite and curvy"})

#: ``composition`` values that fight an EXTREME scale, split by which end they fail at.
#:
#: The fourth field of the giant gate, added 0.97.0 to close a measured gap: the scale
#: gate narrowed ``location``, ``shot_type``, ``body_type`` and ``pose`` but not
#: ``composition``, so a forty-foot subject could still draw "composed with the subject
#: filling most of the frame" -- which removes the very surroundings the other three
#: rules work to keep in shot. Observed on ``Falkor``.
#:
#: The two ends fail for opposite reasons, so they get their own sets:
#:
#: * **Giant** -- a frame with nothing but the subject in it has nothing to measure
#:   the subject against, and "colossal and fifty feet tall" is a claim about a
#:   *relationship*. Both survivors here are the framings that crop the world away.
#: * **Tiny** -- the mirror of :data:`_SHOTS_TOO_WIDE_FOR_TINY`, and the same single
#:   value it is built from: a doll-sized subject rendered deliberately small in a
#:   large empty frame resolves to nothing. A tight crop is *good* evidence at that
#:   end, so the tiny set stays a single value, matching the lighter touch the tiny
#:   tiers get everywhere else.
#:
#: BIAS: ``composition`` is flat -- no ``FIELD_FAMILIES`` entry, no ``weights`` map --
#: so the survivors stay uniform over each other. This is the partial cull that
#: architecture.md's "A flat field is where a partial cull is FINE" sanctions, and it
#: is the same property ``shot_type`` and ``body_type`` pass on.
#:
#: Four of the eight values are ALSO in ``_ENVIRONMENT_DEPENDENT_COMPOSITIONS``
#: (``data/constraints.py``), which culls them in a studio. The two rules compose:
#: worst case for a giant in a studio the pool narrows to two, and the ``or pool``
#: fallback below means an empty result keeps the value rather than raising.
_COMPOSITIONS_TOO_TIGHT_FOR_GIANT: frozenset[str] = frozenset({
    "the subject filling most of the frame",
    "a tight crop and little headroom",
})

#: See :data:`_COMPOSITIONS_TOO_TIGHT_FOR_GIANT`.
_COMPOSITIONS_TOO_WIDE_FOR_TINY: frozenset[str] = frozenset({
    "the subject small against open negative space",
})

#: Probability that a randomized skin tone is drawn from the ethnicity's
#: plausible band rather than the full spectrum. < 1.0 keeps real-world
#: diversity possible (and locking skin_tone bypasses the bias entirely).
SKIN_TONE_INBAND_PROBABILITY: float = 0.9  # 1.5.0 round 4: was 0.8

#: The believable human skin tones. A resolved ``skin_tone`` *outside* this set is a
#: non-human colour: a body-paint colour anchor (She-Hulk green, Mystique blue) or a
#: free-text ``skin`` override planted by the cosplayer builder. Such a colour must be
#: restated on the face (see _format_prose), because the opening sentence anchors it on
#: the body only and t2i otherwise renders the high-attention face from the (colourless)
#: facial-feature tokens, leaving it pale under the paint -- the green-body/white-face
#: bug. ``skin_tone``'s female/male pools are identical, so either list defines the set.
_STANDARD_SKIN_TONES: frozenset[str] = frozenset(
    FIELD_DEFINITIONS["skin_tone"]["female_options"]
)

#: Wardrobe modes: how the outfit picker maps to the gendered outfit buckets.
_WARDROBE_BY_GENDER: dict[str, str] = {
    "Female": "Feminine", "Male": "Masculine", "Any": "Any",
}

#: "Extra" fields (bags, jewellery, accessories) plus the two "sometimes" skin
#: features (freckles, distinguishing marks) whose single "absent" option is
#: otherwise drowned out by its present options — leaving ~90% of characters
#: over-accessorised / over-freckled. Each maps to (absent value, P(absent) at
#: "Balanced"); the accessory_density control scales that probability. Portrait-
#: rare items (bag, accessories) lean more absent than everyday jewellery
#: (necklace, earrings). Freckles/marks lean mostly-absent so they read as a
#: distinguishing feature, not a default.
#:
#: **The probability is a FLOOR, not the realized rate.** :func:`_maybe_absent` rolls
#: first, and when it declines the field still draws from a pool that *contains* the
#: absent value, so it can come up absent a second way. The realized rate is therefore
#: ``base + (1 - base) / len(pool)``, plus whatever the constraint engine's masculine
#: trims add on top: measured over 6,000 runs, ``other_jewelry`` 0.50 -> 0.63,
#: ``hair_highlights`` 0.45 -> 0.59, ``watch_type`` 0.60 -> 0.66. That is the intended
#: shape (these are floors below which an extra never falls) and the shipped rates are
#: the ones the roster was curated against, so the numbers are not being "corrected" --
#: but the table used to read as if the base *were* the outcome, which it never was.
#: ``ExtraAbsenceFloorTests`` pins the relationship so it stays true as pools grow.
_EXTRA_ABSENCE: dict[str, tuple[str, float]] = {
    # 0.90.0. Leans further absent than anything else here: tattoos should read as
    # a distinguishing feature on a minority of characters, not as a house style.
    # Routing rarity through this table rather than a `weights` map is deliberate --
    # it makes the accessory_density control govern tattoos for free ("None" strips
    # them, "Maximal" makes them common), which a weights map would not.
    # tattoo_placement is NOT listed: it is cascaded off `tattoos` by
    # _visible_tattoo_placements, so giving it an independent absence roll would
    # only desynchronise the pair.
    "tattoos": ("no tattoos", 0.85),
    # Whole-pool suppressed by _wearable_legwear whenever the outfit covers the leg,
    # so this probability only governs the bare-leg case.
    "legwear": ("no visible legwear", 0.55),
    "freckles_density": ("none", 0.72),
    "skin_details": ("no notable marks", 0.60),
    "bag": ("no bag", 0.65),
    "accessories": ("no accessories", 0.55),
    "hair_accessory": ("no hair accessory", 0.55),
    "watch_type": ("none", 0.60),
    # 1.5.0 round 2: 0.60 / 0.50 put a facial piercing on 37% and an anklet, body or
    # waist chain on 42% of women -- a house style, not an everyday rate.
    "piercings": ("no piercings beyond ears", 0.70),
    "other_jewelry": ("no other jewelry", 0.75),
    "rings": ("none", 0.50),
    "bracelet": ("none", 0.50),
    "hair_highlights": ("none", 0.45),
    "necklace": ("no necklace", 0.40),
    "earrings": ("no earrings", 0.35),
}

#: Absence rates for a MASCULINE presentation (1.5.0, round 2). The table above was one
#: set of odds for everyone, which at "Balanced" put earrings on 56% of default men,
#: a necklace on 54%, an arm cuff on 25%, a facial piercing on 37%, highlights on 41%
#: and a bandana or headband on 30% -- the "almost every man has something feminine"
#: report. These are the realistic everyday rates for men. Keyed on PRESENTATION, not
#: gender: a man with a Feminine/"Any" wardrobe keeps the table above (crossplay is a
#: deliberate choice). Same RNG shape (one rng.random()), only the threshold moves.
_EXTRA_ABSENCE_MASCULINE: dict[str, tuple[str, float]] = {
    "earrings": ("no earrings", 0.95),  # 1.5.3: was 0.9 (10% of men); 1.5.2: was 0.8
    "necklace": ("no necklace", 0.8),  # 1.5.0 round 4: was 0.72
    "other_jewelry": ("no other jewelry", 0.95),  # _maybe_absent caps at 0.95
    "rings": ("none", 0.6),
    "bracelet": ("none", 0.75),
    "piercings": ("no piercings beyond ears", 0.95),  # 1.5.2: was 0.9
    "hair_highlights": ("none", 0.88),
    "hair_accessory": ("no hair accessory", 0.93),
    "bag": ("no bag", 0.72),
}

#: Multiplier applied to each extra's base absence probability. ``None`` forces
#: absence; "Maximal" reproduces the old fully-accessorised behaviour.
_DENSITY_SCALE: dict[str, float | None] = {
    "None": None, "Minimal": 1.5, "Balanced": 1.0, "Maximal": 0.2,
}


def _maybe_absent(
    field_name: str, pool: list[str], density: str, rng: random.Random,
    # APPENDED (1.5.0): a Masculine presentation reads _EXTRA_ABSENCE_MASCULINE first.
    presentation: str | None = None,
) -> str | None:
    """Return the field's "absent" value if accessory density says to drop it.

    Returns ``None`` to mean "randomize normally". Only applies to the
    :data:`_EXTRA_ABSENCE` fields.
    """
    info = (_EXTRA_ABSENCE_MASCULINE.get(field_name) if presentation == "Masculine"
            else None) or _EXTRA_ABSENCE.get(field_name)
    if info is None:
        return None
    absent_value, base = info
    if absent_value not in pool:
        return None
    scale = _DENSITY_SCALE.get(density, 1.0)
    if scale is None:  # "None" — always drop
        return absent_value
    return absent_value if rng.random() < min(base * scale, 0.95) else None


# ===========================================================================
# Small text helpers
# ===========================================================================

def _is_absent(value: str | None) -> bool:
    """True when a value means "nothing to describe" and should be skipped."""
    if not value or value in ("None", "Random"):
        return True
    if value == "none" or value.startswith("no "):
        return True
    return value in _ABSENCE_EXACT


#: The article is chosen by the *sound* a word starts with, not its spelling, so a
#: bare vowel-letter test gets two classes wrong. Words opening on a "yoo" glide
#: ("university lecture hall", "uniform", "eucalyptus", "one-shoulder") take "a"
#: despite the vowel letter; words with a silent h ("hourglass", "honest") take
#: "an" despite the consonant. Both classes are live in the shipped pools --
#: ``body_type`` has "hourglass" and ``location`` has two "university …" values --
#: and free-text ``skin`` / ``eyes`` / ``scale_prose`` overrides route through here
#: too, so the exceptions are matched on the leading word rather than listed value
#: by value.
_CONSONANT_VOWEL_PREFIXES: tuple[str, ...] = (
    "uni", "use", "usu", "usa", "uti", "ubi", "eu", "ewe", "one", "once",
)
_VOWEL_CONSONANT_PREFIXES: tuple[str, ...] = ("hour", "honest", "honor", "heir")


def _a(word: str) -> str:
    """Return the indefinite article ("a"/"an") that fits ``word``.

    Vowel-letter test plus the two sound-based exception classes above, so
    "an hourglass build" and "a university lecture hall" both read correctly.
    """
    first = word.split(" ", 1)[0].lower() if word else ""
    if first.startswith(_VOWEL_CONSONANT_PREFIXES):
        return "an"
    if first.startswith(_CONSONANT_VOWEL_PREFIXES):
        return "a"
    # Numerals are read aloud, so the article follows the SPOKEN first sound, not
    # the digit: "an 18-year-old", "an 8-foot drop", "an 80s revival". Only a
    # leading 8 (eight / eighty / eight hundred) and the exact teens 11 and 18
    # (eleven / eighteen) take "an" -- 110 is "one hundred ten" and takes "a", so
    # this is deliberately not a blanket "starts with 1 or 8" test.
    leading_digits = re.match(r"\d+", first)
    if leading_digits:
        digits = leading_digits.group()
        return "an" if digits.startswith("8") or digits in ("11", "18") else "a"
    # `first[:1] in "aeiou"` is True for the EMPTY string (every string contains
    # ""), so an empty input returned "an". Guarded explicitly.
    return "an" if first[:1] and first[0] in "aeiou" else "a"


#: 2.0.0: an expression whose head is a countable noun takes an article ("His expression
#: is a bright smile"); adjectives ("confident") and mass nouns ("quiet amusement") do not.
#: Render-layer only: the values are locked across the roster, so they are not renamed.
_EXPRESSION_NOUN_RE = re.compile(r"\b(?:smile|grin|gaze|mid-laugh)$", re.IGNORECASE)


def _an(value: str, noun: str = "") -> str:
    """Render ``value`` (optionally with a trailing ``noun``) with its article."""
    tail = f" {noun}" if noun else ""
    return f"{_a(value)} {value}{tail}"


#: Locations voiced with NO article at all. A bare proper name reads wrong with
#: one ("set in a Trafalgar Square"), and unlike the self-articled landmarks it
#: cannot be detected from the string -- "Buddhist temple hall" and "French bistro
#: with mirrored walls" are also capitalised and DO want "a". Kept as an explicit
#: list because the distinction is semantic, not orthographic.
#: Locations that are bare proper nouns: they take NO article and supply none of their
#: own, so ``_location_clause`` must leave them alone ("set in Times Square").
#:
#: This has to be a hand-maintained list and cannot be derived. Four locations start with
#: a capital and they split two ways that no mechanical rule tells apart: these are
#: proper-noun PLACES, while `French bistro with mirrored walls`, `Buddhist temple hall`
#: and `Shinto shrine interior` open with a capitalised *adjective* and still need "a".
#: ``LocationArticleTests`` therefore asserts every capital-initial location is declared
#: in one bucket or the other, so a new one fails the suite until it is classified —
#: deliberate friction, the same device as ``PoseGrammarTests``' opener allowlist.
_NO_ARTICLE_LOCATIONS: frozenset[str] = frozenset([
    'Trafalgar Square', 'Times Square', 'Shibuya Crossing',
])


def _location_clause(value: str) -> str:
    """Render ``value`` for the "set in ..." slot, with the right article or none.

    The slot used to be a blind ``f"set in {_a(v)} {v}"``, which was correct for
    every common-noun location but broke on the named landmarks added later --
    they carry their own leading article, so the prompt shipped "set in **a the**
    Brooklyn Bridge pedestrian walkway", "set in **an a** Yosemite valley meadow"
    and "set in **a** Trafalgar Square".

    Same class of wart as the 0.72.0 ``outfit_description`` article sweep and
    ``_article_if_singular``: the slot's sentence frame is part of the field's
    contract. Fixed in the engine rather than by rewording the data, because
    "the Grand Canyon south rim" is the *correct* way to name that place and
    ``user_options.json`` is free text no validator can reach.

    A second, older breakage shares the slot: the pool mixes singular and plural
    heads ("neighborhood pharmacy" beside "cracked salt flats", "tide pools at low
    tide", "terraced rice paddies"), so the blind article also shipped "set in a
    cracked salt flats". ``_article_if_singular`` already solves exactly this for
    the worn-item pools, head-noun split and all -- reused here rather than
    reimplemented, so "a public library with tall bookshelves" still articles on
    ``library`` and not on the trailing ``bookshelves``.

    Prose-only: no pool change, no RNG draw, no seed drift.
    """
    if value in _NO_ARTICLE_LOCATIONS:
        return value
    if value.split(" ", 1)[0].lower() in ("a", "an", "the"):
        return value  # the value supplies its own article
    return _article_if_singular(value)


def _prepend_descriptor(phrase: str, descriptor: str) -> str:
    """Prepend ``descriptor`` to ``phrase``, relocating the article ("a"/"an").

    "a segmented exoskeleton" + "emerald" -> "an emerald segmented exoskeleton".
    A phrase without a leading article (a plural / mass noun) just gets the
    descriptor in front: "compound eyes" + "glowing" -> "glowing compound eyes".

    Lives here (rather than in the creature node, where it started) because the
    Modifier path needs exactly the same fix: costume prose starts with an article
    by convention -- 1107 of the shipped cosplayer costumes do -- so a blind
    prepend rendered "wears weathered a gothic black dress". The creature node
    imports it from here.
    """
    if not descriptor or not phrase:
        return phrase
    for article in ("a ", "an ", "A ", "An "):
        if phrase.startswith(article):
            return f"{_a(descriptor)} {descriptor} {phrase[len(article):]}"
    return f"{descriptor} {phrase}"


#: Splits a worn-item phrase at the preposition / participle that starts a
#: post-modifier, so the *head* noun can be inspected: "reading glasses pushed up
#: on head" heads on "reading glasses" (plural), not on the trailing "head", and
#: "belt cinching waist" heads on "belt" (singular), not on "waist". Without this
#: the naive last-word test gets both backwards.
_ITEM_TAIL_RE = re.compile(
    r"\s+(?:on|in|over|at|with|as|under|across|tied|worn|pushed|cinching|"
    r"bearing|falling|framing|tucked)\b"
)

#: A free-text ``eyes`` override (a cosplayer's non-standard eye description) may
#: already name the eye part it describes -- "green with vertical cat-slit pupils",
#: "red on black sclera", "warm brown behind thick round goggle lenses". The noun goes
#: after the colour, not at the end ("...pupils eyes") and not nowhere ("He has yellow
#: with vertical pupils"); a value that already names its eyes is left alone.
_EYE_PART_RE = re.compile(r"\beyes?\b|\b(?:pupils?|irises|iris|sclerae?|lenses|lens)$",
                          re.IGNORECASE)
_EYE_DETAIL_RE = re.compile(r"\s+(?=(?:with|on|behind|in)\s)", re.IGNORECASE)


def _eye_phrase(desc: str) -> str:
    """*desc* as a noun phrase: "yellow with slit pupils" -> "yellow eyes with slit pupils"."""
    colour, *detail = _EYE_DETAIL_RE.split(desc, maxsplit=1)
    if not _EYE_PART_RE.search(colour):
        colour += " eyes"
    return " ".join([colour, *detail])


def _article_if_singular(value: str) -> str:
    """Return ``value`` with an indefinite article when its head noun is singular.

    The worn-item pools mix singular and plural entries in the same slot — "brooch",
    "thumb ring" and "canvas tote" sit beside "pearl studs", "layered gold chains"
    and "classic black sunglasses". The prose voices them in one list, so a blanket
    article would give "a pearl studs" and no article gives "He has brooch, thumb
    ring, nose stud" (while the neighbouring watch, which does use ``_an``, reads
    correctly). Articling only the singular heads makes the whole list agree.

    Plural is detected on the head noun's final ``s`` (ignoring ``ss``, so "dress"
    and "sunglasses" are handled correctly by the head split above).
    """
    if not value:
        return value
    head = _ITEM_TAIL_RE.split(value, 1)[0]
    last = head.split()[-1].lower() if head.split() else ""
    if last.endswith("s") and not last.endswith("ss"):
        return value
    return _an(value)


def _join(items: list[str]) -> str:
    """Comma-join with an Oxford "and" before the final item."""
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _words(*items: str) -> str:
    """Space-join the non-empty arguments."""
    return " ".join(i for i in items if i)


def _dedupe(items: list[str]) -> list[str]:
    """Remove duplicates while preserving first-occurrence order."""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


# ===========================================================================
# Randomization engine (pure functions)
# ===========================================================================

def _presentation_mode(gender: str, wardrobe: str) -> str:
    """Resolve the wardrobe *presentation* — ``"Feminine"`` / ``"Masculine"`` / ``"Any"``.

    "Match gender" follows the character's gender (Female→Feminine, Male→Masculine,
    Any→Any); every other wardrobe value is an explicit presentation the user chose
    to mix. Drives both the outfit pool and the masculine jewellery trim so a man's
    accessories match the wardrobe he is actually wearing.
    """
    return _WARDROBE_BY_GENDER.get(gender, "Any") if wardrobe == "Match gender" else wardrobe


def _build_option_pool(
    field_name: str,
    field_def: dict,
    gender: str,
    resolved: dict[str, str],
) -> list[str]:
    """Return the valid randomization options for a field under ``gender``.

    Handles the ``hair_color`` / ``hair_color_scope`` interaction.
    """
    if gender == "Female":
        base = list(field_def["female_options"])
    elif gender == "Male":
        base = list(field_def["male_options"])
    else:  # "Any" — union of both genders' pools
        base = _dedupe(field_def["female_options"] + field_def["male_options"])

    if field_name == "hair_color" and resolved.get("hair_color_scope") == "Natural only":
        natural = set(field_def.get("natural_hair_colors", base))
        base = [c for c in base if c in natural]

    # An already-present hair_style (a lock — styles randomize after lengths)
    # implies scalp hair exists, so never draw a bald head under it: the bald
    # scrub spares locked styles, which would leave "bald ... high ponytail".
    if field_name == "hair_length" and resolved.get("hair_style"):
        base = [v for v in base if v != "bald"]

    if field_name == "location":
        setting = resolved.get("location_setting", "Any indoor/outdoor")
        if setting == "Studio / solid backdrop":
            base = [loc for loc in base if loc in STUDIO_BACKDROPS]
        elif setting == "Indoor":
            # Indoor real locations only — never an outdoor scene or a studio sweep.
            base = [loc for loc in base if loc not in OUTDOOR_LOCATIONS
                    and loc not in STUDIO_BACKDROPS]
        elif setting == "Outdoor":
            base = [loc for loc in base if loc in OUTDOOR_LOCATIONS]
        else:  # "Any indoor/outdoor" (default): every real location, never a studio
            base = [loc for loc in base if loc not in STUDIO_BACKDROPS]

    return base


def _gender_permits(field_def: dict, gender: str, value: str) -> bool:
    """Whether ``value`` is allowed for ``gender`` by the field's gender pools.

    Only the *gender* dimension is checked (the raw ``female_options`` /
    ``male_options`` lists), never scope/location coherence — so an intentionally
    locked fantasy hair colour under a "Natural only" scope is left untouched.
    A field whose two pools are identical is not gender-gated and always passes.
    """
    female = field_def.get("female_options")
    male = field_def.get("male_options")
    if female is None or male is None or female == male:
        return True
    if gender == "Female":
        return value in female
    if gender == "Male":
        return value in male
    return value in female or value in male  # "Any" — union of both pools


def _gender_from_locks(locked: dict[str, str]) -> str | None:
    """Infer a concrete gender from anatomically gender-specific locks.

    Used to resolve a "Any" gender widget into a coherent man/woman: an explicit
    lock on a single-gender anatomical field (``facial_hair`` beard -> Male, a
    feminine ``bust`` -> Female) decides the gender so the user's choice is honored
    instead of coin-flipped away. Cosmetic/stylable fields are deliberately ignored
    (they are gender-flexible). Returns ``"Female"``/``"Male"`` when exactly one
    gender is implied, else ``None`` (nothing implied, or contradictory locks).
    """
    implied: set[str] = set()
    for field in ("facial_hair", "bust"):
        value = locked.get(field)
        if not value or value in ("Random", "None") or _is_absent(value):
            continue
        field_def = FIELD_DEFINITIONS[field]
        in_female = value in field_def["female_options"]
        in_male = value in field_def["male_options"]
        if in_male and not in_female:
            implied.add("Male")
        elif in_female and not in_male:
            implied.add("Female")
    return implied.pop() if len(implied) == 1 else None


def _bias_skin_tone(pool: list[str], ethnicity: str | None, rng: random.Random) -> list[str]:
    """Optionally narrow the skin-tone pool to the ethnicity's plausible band.

    A soft bias: with probability :data:`SKIN_TONE_INBAND_PROBABILITY` the pool
    is restricted to the band; otherwise the full pool is kept, so any tone
    remains possible. Returns ``pool`` unchanged when the ethnicity is unmapped.
    """
    band = ETHNICITY_REGION.get(ethnicity or "")
    if not band:
        return pool
    if rng.random() >= SKIN_TONE_INBAND_PROBABILITY:
        # 1.5.1: the out-of-band draw stays NEAR the band. It used to reopen the whole
        # spectrum, which is how a Kenyan drew porcelain and an Icelandic woman warm
        # brown (maintainer renders #00537, #00653) -- mixed heritage shifts a shade,
        # it does not cross the range.
        return [tone for tone in pool if tone in _NEAR_BAND[band]] or pool
    in_band = [tone for tone in pool if tone in set(SKIN_TONE_BANDS.get(band, ()))]
    return in_band or pool


#: Skin tones in light-to-dark order, and each band widened by two steps either side --
#: the range an out-of-band draw may land in (see _bias_skin_tone).
_TONE_ORDER: list[str] = list(FIELD_DEFINITIONS["skin_tone"]["female_options"])
_NEAR_STEPS: int = 2


def _near(tones: "list[str]") -> frozenset[str]:
    idx = [_TONE_ORDER.index(t) for t in tones if t in _TONE_ORDER]
    lo, hi = max(0, min(idx) - _NEAR_STEPS), min(len(_TONE_ORDER), max(idx) + _NEAR_STEPS + 1)
    return frozenset(_TONE_ORDER[lo:hi])


_NEAR_BAND: dict[str, frozenset[str]] = {b: _near(t) for b, t in SKIN_TONE_BANDS.items()}


def _natural_brows(pool: list[str], resolved: dict[str, str]) -> list[str]:
    """1.5.1: bleached brows are a dye look, so "Natural only" hair leaves them out
    (renders #00800, #00809). A control, not a rule: a rule keyed on a control field
    would let a locked brow try to re-roll the control."""
    if resolved.get("hair_color_scope") == "Natural only":
        return [v for v in pool if v != "bleached"] or pool
    return pool


def _bias_ethnicity(pool: list[str], skin_tone: str | None, rng: random.Random) -> list[str]:
    """1.5.1: the reverse lean. A LOCKED skin tone (drawn before nothing -- ethnicity is
    the first body field) used to leave ethnicity flat-uniform, so a locked "pale" came
    back Sudanese and Ethiopian (renders #00780, #00790, #00816). Same odds as the
    forward lean: in band, else near band. A free-text tone (body paint) is unmapped
    and leaves the pool alone."""
    if not skin_tone or skin_tone not in _TONE_ORDER:
        return pool
    bands = SKIN_TONE_BANDS if rng.random() < SKIN_TONE_INBAND_PROBABILITY else _NEAR_BAND
    # An unmapped ethnicity has no band to contradict, so it always stays.
    fits = [e for e in pool if e not in ETHNICITY_REGION
            or skin_tone in bands.get(ETHNICITY_REGION[e], ())]
    return fits or pool


#: Probability, per ethnicity band, that NATURAL hair and eye colour are drawn from the
#: band's dominant colouring (1.5.0 round 2). A soft bias like the skin-tone one above:
#: the rest of the time the full pool stays open, because real people vary. Before
#: this, blonde/red hair and light eyes were as likely on a Sudanese or Tibetan
#: character as on a Swede (57% of everyone had blue, grey or green eyes), and a blonde
#: head pulls a T2I model toward rendering a white person -- quietly eroding the
#: diversity the ethnicity roll exists to give.
_HAIR_INBAND_PROBABILITY: dict[str, float] = {
    "olive": 0.8, "tan": 0.9, "brown": 0.95, "dark": 0.95,
    "east_asian": 0.95, "pacific": 0.95}  # 1.5.0 round 4 bands
_EYE_INBAND_PROBABILITY: dict[str, float] = {
    "olive": 0.7, "tan": 0.9, "brown": 0.93, "dark": 0.93,
    "east_asian": 0.95, "pacific": 0.93}
#: 1.5.0 round 4: coily and kinky-coily hair is an African-descent trait, and the flat
#: texture draw gave it to 13% of Czech, Japanese and Hungarian characters alike. Outside
#: the "dark" band it stays open only 8% of the time (mixed heritage), like the colour lean.
_COILY_TEXTURES: frozenset[str] = frozenset(["coily", "kinky coily"])
_COILY_OUT_OF_BAND_KEEP: float = 0.03  # 1.5.0 round 5: was 0.08
_DARK_EYES: frozenset[str] = frozenset([
    "hazel", "warm hazel", "light brown", "medium brown", "dark brown", "nearly black",
    "amber", "golden brown", "honey", "dark hazel"])
_LIGHT_HAIR_FAMILIES: tuple[str, ...] = ("blonde", "red")


#: Share of NATURAL hair that is grey/white at each age (1.5.0 round 2). The family
#: table gave `gray_white` a flat 20% at every age -- grey 18-year-olds, and 70-year-olds
#: who were mostly blonde. One draw decides grey-or-not by age, at the pool, so no
#: constraint has to re-pick hair colour afterwards (a re-pick would ignore the
#: ethnicity lean below). Under 35 is 0, as the grey -> age rule in constraints.py states.
_GREY_BY_AGE: dict[int, float] = {
    35: 0.05, 38: 0.08, 40: 0.1, 43: 0.15, 45: 0.2, 48: 0.28, 50: 0.35, 55: 0.5,
    60: 0.65, 65: 0.78, 70: 0.88, 75: 0.93, 80: 0.96}


_GREY_HAIR: frozenset[str] = frozenset(FIELD_FAMILIES["hair_color"]["gray_white"]["variants"])
_LIGHT_HAIR: frozenset[str] = frozenset(
    v for fam in _LIGHT_HAIR_FAMILIES for v in FIELD_FAMILIES["hair_color"][fam]["variants"])
#: The greys that ARE age. White and silver are also dye and fiction, so a young person
#: keeps them under Full spectrum (and under a lock); these three never land under 35.
_AGE_GREY: frozenset[str] = frozenset(["salt and pepper", "gray-streaked dark hair", "charcoal gray"])


_DARK_HAIR_BANDS: frozenset[str] = frozenset(["east_asian", "brown", "dark", "pacific"])
_BLACK_HAIR: frozenset[str] = frozenset(FIELD_FAMILIES["hair_color"]["black"]["variants"])
_DARK_BROWN_HAIR: frozenset[str] = frozenset(["dark brown", "medium brown", "chestnut"])
_BLACK_HAIR_SHARE: float = 0.6


def _bias_hair_color(pool: list[str], resolved: dict[str, str], rng: random.Random) -> list[str]:
    """Age decides grey-or-not, then natural colour leans toward the ethnicity (whole
    families both times, so the surviving families stay proportional)."""
    age = resolved.get("age") or ""
    if resolved.get("hair_color_scope") != "Natural only":
        # Full spectrum: dye is fair game at any age, but an age-grey is not a dye.
        if age.isdigit() and int(age) < 35:
            pool = [c for c in pool if c not in _AGE_GREY] or pool
        return pool
    grey = _GREY_HAIR
    if age.isdigit():
        if rng.random() < _GREY_BY_AGE.get(int(age), 0.0):
            return [c for c in pool if c in grey] or pool
        pool = [c for c in pool if c not in grey] or pool
    band = ETHNICITY_REGION.get(resolved.get("ethnicity") or "")
    p = _HAIR_INBAND_PROBABILITY.get(band or "")
    if not p or rng.random() >= p:
        return pool
    pool = [c for c in pool if c not in _LIGHT_HAIR] or pool
    # 1.5.0 round 4: in these bands natural hair is black or dark brown -- "ash brown" on
    # a Korean man and "light chestnut" on a Pakistani woman read as dye. The family
    # weights alone would make it two-thirds brunette, so black is decided first.
    if band in _DARK_HAIR_BANDS:
        if rng.random() < _BLACK_HAIR_SHARE:
            return [c for c in pool if c in _BLACK_HAIR] or pool
        return [c for c in pool if c in _DARK_BROWN_HAIR] or pool
    return pool


def _bias_hair_texture(pool: list[str], ethnicity: str | None, rng: random.Random) -> list[str]:
    """Keep coily textures to the band where they are the norm (flat field: uniform)."""
    band = ETHNICITY_REGION.get(ethnicity or "")
    if not band or band == "dark" or rng.random() < _COILY_OUT_OF_BAND_KEEP:
        return pool
    return [t for t in pool if t not in _COILY_TEXTURES] or pool


#: 1.5.0 round 5: Afro-textured STYLES lean to the band too. The texture gate allows them
#: on "curly" hair, which every band draws, so a 70-year-old Welsh man drew two-strand
#: twists. Whole families (`texture`, `braid_short`), so the other families stay
#: proportional; open 5% of the time outside the dark band.
_AFRO_STYLES: frozenset[str] = frozenset(
    FIELD_FAMILIES["hair_style"]["texture"]["variants"]
    + FIELD_FAMILIES["hair_style"]["braid_short"]["variants"])
_AFRO_STYLE_OUT_OF_BAND_KEEP: float = 0.05


def _bias_hair_style(pool: list[str], ethnicity: str | None, rng: random.Random) -> list[str]:
    """Keep Afro-textured styles to the band where they are the norm."""
    band = ETHNICITY_REGION.get(ethnicity or "")
    if not band or band == "dark" or rng.random() < _AFRO_STYLE_OUT_OF_BAND_KEEP:
        return pool
    return [v for v in pool if v not in _AFRO_STYLES] or pool


def _bias_eye_color(pool: list[str], ethnicity: str | None, rng: random.Random) -> list[str]:
    """Lean eye colour toward the ethnicity's dominant (brown/hazel) range."""
    p = _EYE_INBAND_PROBABILITY.get(ETHNICITY_REGION.get(ethnicity or "") or "")
    if not p or rng.random() >= p:
        return pool
    return [c for c in pool if c in _DARK_EYES] or pool


def _pick_family_weighted(
    field_name: str, pool: list[str], rng: random.Random,
    # APPENDED (1.5.0): a Masculine presentation reads MASCULINE_FAMILY_WEIGHTS.
    presentation: str | None = None,
) -> str:
    """Weighted two-tier pick for any field registered in :data:`FIELD_FAMILIES`:
    choose a family (weighted by its frozen original size), then a variant
    uniformly within it.

    This keeps each family's overall share independent of how many variants it
    holds, so adding variants subdivides a family's slice instead of inflating it
    (the bias-safe channel for growing a flat field). Because each family's weight
    equals its original variant count, the pick reproduces a flat uniform draw
    until new variants are added. Variants are intersected with ``pool`` (and
    empty families dropped) so any upstream filtering -- e.g. the location_setting
    indoor/outdoor/studio scope or a hair-length constraint -- still applies;
    falls back to a flat pick if the field has no families or nothing maps.
    """
    field_families = FIELD_FAMILIES.get(field_name)
    if not field_families:
        return rng.choice(pool)
    # A Masculine presentation re-weights whole families (never variants inside
    # one), so the within-family split stays uniform. Before 1.5.0 men drew
    # `hair_style` families at the women's odds, which is how a random man ended
    # up in milkmaid braids or a chignon. A missing key keeps the base weight.
    overrides = (MASCULINE_FAMILY_WEIGHTS.get(field_name, {})
                 if presentation == "Masculine" else {})
    in_pool = set(pool)
    families = [
        (overrides.get(name, fam["weight"]), [v for v in fam["variants"] if v in in_pool])
        for name, fam in field_families.items()
    ]
    families = [(weight, variants) for weight, variants in families if weight > 0 and variants]
    # Pool values outside every family are user_options.json additions (shipped
    # options always partition exactly — validator-enforced). Give them an
    # implicit leftover family weighted by its size: each such value then draws
    # at exactly the flat 1-in-N share the frozen family weights reproduce, so
    # user additions are reachable without disturbing the built-in distribution.
    # With no user file the leftover is empty and this is a no-op.
    covered = {v for fam in field_families.values() for v in fam["variants"]}
    leftover = [v for v in pool if v not in covered]
    if leftover:
        families.append((len(leftover), leftover))
    if not families:
        return rng.choice(pool)
    chosen = rng.choices(families, weights=[weight for weight, _ in families])[0]
    return rng.choice(chosen[1])


def _weighted_choice(
    field_def: dict, pool: list[str], gender: str, rng: random.Random,
    # APPENDED (1.5.0): `masculine_weights` apply to a Masculine presentation.
    presentation: str | None = None,
) -> str:
    """Pick from ``pool`` honoring a field's draw-weight maps.

    A field may carry draw-weight maps ({value: weight}) to lean the random draw
    without duplicating pool entries (the validator rejects duplicates). Two maps
    compose: ``weights`` applies to every gender (e.g. bleached eyebrows are rare
    for all), ``male_weights`` is a male-only overlay that wins on key collision
    (e.g. men lean toward 'no makeup' and away from silky-glossy hair). Weights may
    be floats so a single value can sit below its peers' implicit weight of 1.
    Missing values weigh 1; a single ``rng.choices`` call keeps the RNG stream
    shape identical to ``rng.choice``. Unweighted fields stay flat-uniform. Used by
    both the initial random fill and (via ``_repick``) the constraint engine's
    re-picks, so a down-weighted value stays rare even after an exclusion re-roll.
    """
    weights_map = field_def.get("weights")
    male_weights = field_def.get("male_weights") if gender == "Male" else None
    masculine = (field_def.get("masculine_weights") if presentation == "Masculine"
                 else None)
    if weights_map or male_weights or masculine:
        combined = {**(weights_map or {}), **(male_weights or {}), **(masculine or {})}
        weights = [combined.get(value, 1) for value in pool]
        return rng.choices(pool, weights=weights)[0]
    return rng.choice(pool)


def _repick(
    field_name: str, field_def: dict, pool: list[str], gender: str, rng: random.Random,
    presentation: str | None = None,  # APPENDED (1.5.0)
    resolved: dict[str, str] | None = None,  # APPENDED (1.5.0 round 5)
) -> str:
    """Draw a replacement value for ``field_name`` from an already-filtered ``pool``.

    Routes to the same picker the initial fill would have used: the two-tier
    weighted pick for fields registered in :data:`FIELD_FAMILIES`, the draw-weight
    pick otherwise. Constraint re-picks went straight to ``_weighted_choice``
    before 0.64.0, which silently dropped family weighting on the way through --
    a re-rolled hair_style or lighting came out flat-uniform over the survivors
    instead of keeping each family's share. Both pickers intersect with ``pool``,
    so any exclusion the caller already applied still holds.
    """
    # 1.5.0 round 5: the draw-time ethnicity/age leans applied to re-picks too. A buzz cut
    # re-picked `hair_texture` off a wave, straight past the coily lean, and a Welsh man
    # came back coily (the decide-at-the-draw trap, in the other direction).
    if resolved is not None:
        if field_name == "hair_texture":
            pool = _bias_hair_texture(pool, resolved.get("ethnicity"), rng)
        elif field_name == "hair_style":
            pool = _bias_hair_style(pool, resolved.get("ethnicity"), rng)
        elif field_name == "skin_tone":
            pool = _bias_skin_tone(pool, resolved.get("ethnicity"), rng)
        elif field_name == "ethnicity":
            pool = _bias_ethnicity(pool, resolved.get("skin_tone"), rng)
        elif field_name == "eyebrows":
            pool = _natural_brows(pool, resolved)
        elif field_name == "eye_color":
            pool = _bias_eye_color(pool, resolved.get("ethnicity"), rng)
        elif field_name == "hair_color":
            pool = _bias_hair_color(pool, resolved, rng)
    if field_name in FIELD_FAMILIES:
        return _pick_family_weighted(field_name, pool, rng, presentation)
    return _weighted_choice(field_def, pool, gender, rng, presentation)


_CUFFED_RE = re.compile(
    r"\b(?:shirt|blouse|blazer|jacket|coat|suit|tuxedo|sweater|cardigan|sweatshirt|hoodie|"
    r"henley|flannel|overshirt|long-sleeve|long sleeve|turtleneck|roll-neck|crewneck|jumper|"
    r"thermal|shacket|trench|peacoat|parka|overcoat|topcoat|raincoat|anorak)\b(?!\s+of\b)",
    re.IGNORECASE)
_COLLARED_RE = re.compile(
    r"\b(?:shirt|blouse|polo|blazer|jacket|coat|suit|tuxedo|turtleneck|roll-neck|collar\w*|"
    r"trench|peacoat|shacket|overshirt|henley|lapel|overcoat|topcoat|raincoat)\b(?!\s+of\b)",
    re.IGNORECASE)


# 1.10.0: `(?!\s+of\b)` on all three. In the roster "a coat of ..." is always a body
# (fur, feathers, paint) and "a suit of ..." armour; Bartok's fur coat drew hands in pockets.
_POCKETED_RE = re.compile(
    r"\b(?:trousers|jeans|pants|chinos|slacks|cargos|corduroys|shorts|joggers|jacket|coat|"
    r"blazer|hoodie|overalls|coveralls|jumpsuit|suit|tuxedo|cardigan|denim|parka|trench|"
    r"overcoat|topcoat|raincoat|anorak)\b(?!\s+of\b)",
    re.IGNORECASE)
# 1.5.1: a costume that HOLDS something ("a clipboard in one hand", "a rolled mat under one
# arm") occupies a hand exactly like a Cosplayer ``held_item`` does -- "stretching both arms
# overhead" left the clipboard floating. Held/carried forms only: "trousers held up by
# braces", "a belt carrying a sword" and "a clip holding the hair" are not in a hand.
_HAND_PROP_RE = re.compile(
    r"\b(?:in (?:one|each|both) hands?|in hand|under (?:one|the) arm|"
    r"held (?:in|at|under|over|across the shoulders|up(?! (?:by|with)))|"
    r"(?<=, )(?:holding|carrying|swirling|presenting|raising))\b",
    re.IGNORECASE)

#: 2.21.0: a power drawn at the hands ("flames burning in both palms") needs them in view:
#: one Jogo in six had clasped or pocketed hands.
_HAND_POWER_RE = re.compile(
    r"\b(?:glow(?:ing)?|flames?|fire|frost|ice|lightning|energy|magic|sand|starlight)\b[^,]*"
    r"\b(?:hands?|fists?|palms?|both gloves|fingertips)\b|\bfists? glowing\b", re.IGNORECASE)

#: 2.4.0: a held prop that fills both hands (twin pistols, a book in both hands).
_BOTH_HANDS_PROP_RE = re.compile(
    r"\b(?:in each hand|in either hand|in the other(?: hand)?|in both hands|"
    r"with both hands|in two hands)\b", re.IGNORECASE)
#: 2.21.0: the same for a prop whose text does not count the hands: a pair of pistols, a
#: rifle, a drawn bow. A rocket launcher drew "making a finger heart".
_TWO_HANDED_PROP_RE = re.compile(
    r"^(?!.*\b(?:sheathed|scabbard|holstered|slung|compact|in one hand|left hand)\b)"
    r"(?:(?:twin|two) |.*\b(?:pair of|(?:sub)?machine gun|minigun|flamethrower|chainsaw|"
    r"rifle|carbine|shotgun|musket|launcher|cannon|boltgun|bowcaster|greatsword|guitar|"
    r"war hammer|two-handed|crossbow|longbow|bow)\b)", re.IGNORECASE)


def _performable_poses(
    pool: list[str],
    resolved: dict[str, str],
    covers_face: bool,
    covers_body: bool,
    covers_hair: bool,
) -> list[str]:
    """Drop poses that reach for something this character does not have.

    The ``pose`` field is written as a gesture a *person* performs, which quietly
    assumes a person's parts: "running one hand through the hair" needs scalp hair,
    "posing with hands in pockets" and "touching the collar with one hand" need a
    worn garment *with pockets and a collar*. A fully masked / hooded / bald character
    has no hair to touch; a full hard shell or non-skin body (fur, plating, flame) has
    no pockets or collar (the Moogle-with-a-hairstyle-gesture bug); and a pocketless,
    collarless garment — swimwear, a leotard, a gown, a toga — has neither either, so
    the garment gestures are dropped for it the same way (hands-in-pockets on a bikini).

    A third assumption joined at 0.84.0: a pose that occupies **both hands** assumes the
    hands are empty. With the Cosplayer node's signature prop switched on, the prose
    rendered *"She is posing with hands in pockets, holding Mjolnir"* — measured at
    **14.37%** of prop-enabled renders, across 468 of 1,732 cosplayers that carry a
    ``prop``. One-handed poses are deliberately kept: the free hand holds the prop, which
    is the natural reading, so only :data:`HAND_OCCUPIED_POSES` goes.

    A fourth, 0.85.0: ``shot_type`` locked to the selfie framing assumes the same thing
    a held prop does — one hand is occupied holding the camera at arm's length, so
    :data:`HAND_OCCUPIED_POSES` drops for the same reason, reusing the existing set
    rather than hand-listing a selfie-specific subset.

    Reads ``hair_length``, ``outfit_description``, ``accessories`` and ``held_item`` out of
    ``resolved`` rather than taking more parameters: ``pose`` is drawn after all four
    (field indices 24/46/48 vs 67, and ``held_item`` is a preset-only lock present from the
    first line of :func:`_randomize_fields`), so their final values — locked *or*
    randomized — are already in hand. That also means an auto-detected shell (a randomly
    drawn plate-armour outfit) is caught without the caller having to flag it.

    Both bald routes count: the engine's own "bald" ``hair_length``, and the
    Cosplayer node's ``_BALD_SUPPRESS``, which locks the scalp fields to an *absent*
    value instead (never to "bald" — that option is male-only and would be
    gender-gated). Absent hair means no hair is described at all, so a hair gesture
    is unsupported either way.

    Whole families are removed, never single values, so the remaining families keep
    their proportional shares (see POSE_FAMILIES). Returns ``pool`` unchanged when
    nothing applies, and never returns empty.
    """
    hair_length = resolved.get("hair_length")
    outfit = resolved.get("outfit_description") or ""
    hair_hidden = (
        covers_face or covers_hair
        or hair_length == "bald" or _is_absent(hair_length)
        # 2.21.0: a hat is in the way (Sherlock Holmes, a hard hat, a drawn flat cap).
        or _HAT_RE.search(outfit) or resolved.get("accessories") in _HAT_ACCESSORY_VALUES
    )
    # A hard shell OR a pocketless/collarless garment (swimwear, leotard, gown, toga)
    # leaves nothing for the garment gestures to reach for.
    garmentless = (
        covers_body
        or bool(_FULL_COVER_RE.search(outfit))
        or bool(_POCKETLESS_GARMENT_RE.search(outfit))
    )
    held = resolved.get("held_item")
    excluded: set[str] = set()
    if hair_hidden:
        excluded |= HAIR_DEPENDENT_POSES
    if garmentless:
        excluded |= GARMENT_DEPENDENT_POSES
    if ((held and not _is_absent(held)) or resolved.get("shot_type") == _SELFIE_SHOT_TYPE
            or _HAND_PROP_RE.search(outfit) or _HAND_POWER_RE.search(outfit)):
        excluded |= HAND_OCCUPIED_POSES
    # 2.4.0: a prop in each hand leaves none free ("adjusting one cuff" drew a third hand).
    if held and (_BOTH_HANDS_PROP_RE.search(held) or _TWO_HANDED_PROP_RE.search(held)):
        excluded |= ONE_HAND_POSES
    # 1.5.0 round 4: "adjusting one cuff" in a poncho, "touching the collar" in a harness
    # top. Only once a garment exists (inside the fill loop it does not yet).
    if outfit and not _CUFFED_RE.search(outfit):
        excluded.add("adjusting one cuff")
    if outfit and not _COLLARED_RE.search(outfit):
        excluded.add("touching the collar with one hand")
    if outfit and not _POCKETED_RE.search(outfit):
        excluded.add("posing with hands in pockets")
    if not excluded:
        return pool
    return [p for p in pool if p not in excluded] or pool


#: Garments that leave the leg bare or mostly bare, so legwear and leg tattoos can
#: actually be seen. Matched against the resolved ``outfit_description`` text, the
#: same technique ``_POCKETLESS_GARMENT_RE`` already uses to gate poses -- the engine
#: has no structured garment model, and inventing one for two fields would cost far
#: more than it returns. Conservative by construction: anything not matched here is
#: treated as covering the leg, so the failure mode is a missing option rather than
#: tights rendered under a pair of jeans.
_BARE_LEG_RE = re.compile(
    r"\b(?:skirt|skort|dress|gown|shorts|playsuit|romper|leotard|unitard|bodysuit|"
    r"swimsuit|swimwear|bikini|monokini|kaftan|caftan|sundress|tunic|toga|"
    r"pinafore|kilt|sarong)s?\b",
    re.IGNORECASE,
)

#: Sleeves that reach the wrist, hiding a forearm / wrist / hand tattoo. Same
#: conservative posture as ``_BARE_LEG_RE``, but inverted: here a MATCH removes
#: options, so over-matching costs variety while under-matching would print ink
#: onto a covered arm. Listed garments are ones that are long-sleeved by
#: definition; ambiguous words ("shirt", "top") are deliberately absent because
#: they are as often short-sleeved.
_LONG_SLEEVE_RE = re.compile(
    r"\b(?:blazer|suit|tuxedo|coat|jacket|cardigan|sweater|sweatshirt|hoodie|"
    r"jumper|turtleneck|roll-neck|pullover|anorak|windbreaker|parka|robe|"
    r"long sleeve|long-sleeve|long-sleeved|bell sleeves|wide sleeves|"
    # Added after a sample render put a forearm tattoo under "a quarter-zip base
    # layer": these are long-sleeved by definition and the first pass missed them.
    r"quarter-zip|half-zip|zip-up|zip-through|base layer|thermal|henley|"
    r"flannel|overshirt|fleece|crewneck|poncho|duster|trench|kaftan|caftan)s?\b",
    re.IGNORECASE,
)

#: Hems that reach past the thigh (and, for the longest, past the calf too), so a
#: leg tattoo under them is covered even though the garment technically "shows leg".
#: Split from ``_BARE_LEG_RE`` rather than folded into it because the two answer
#: different questions: a maxi skirt still takes tights (they are seen when it
#: moves), but it does hide a thigh tattoo completely.
_LONG_HEM_RE = re.compile(
    r"\b(?:maxi|floor-length|ankle-length|full-length|midi|long skirt|"
    r"broomstick|tiered maxi)\b",
    re.IGNORECASE,
)

#: Necklines that sit high enough to cover a collarbone tattoo.
_HIGH_NECK_RE = re.compile(
    r"\b(?:turtleneck|roll-neck|high-neck|high neck|mock neck|crewneck|"
    r"high collar|standing collar|halter)s?\b",
    re.IGNORECASE,
)

#: 1.5.0 round 4. A leg-covering bottom wins over a leg-baring noun in the same phrase:
#: "a gauze tunic over flared linen trousers" matched `tunic` and drew knee-high socks.
_LEG_COVER_RE = re.compile(
    r"\b(?:trousers|jeans|pants|chinos|joggers|leggings|slacks|cargos|sweatpants|culottes|"
    r"flares|overalls|coveralls|jumpsuit|boilersuit|dungarees|corduroys)\b"
    # "a tee with loose denim": denim named as the bottom half.
    r"|\bwith\s+(?:[\w-]+\s+){0,2}denim\b",
    re.IGNORECASE,
)
#: Trousers that end above the ankle, so a sock over a low shoe is seen.
_ANKLE_TROUSERS_RE = re.compile(
    r"\b(?:cuffed|rolled-cuff|turned-up|ankle-length|cropped)\s+(?:[\w-]+\s+)?"
    r"(?:trousers|jeans|denim|chinos|slacks)\b", re.IGNORECASE)
_LOW_SHOES: frozenset[str] = frozenset(
    ["loafers", "oxfords", "derbies", "sneakers", "high-top sneakers"])
_VISIBLE_SOCKS: frozenset[str] = frozenset(
    ["ribbed crew socks", "athletic crew socks", "dark dress socks", "slouchy ankle socks"])
#: Shoes worn without socks.
_SOCKLESS_SHOES: frozenset[str] = frozenset(
    ["espadrilles", "boat shoes", "sandals", "slides", "mules", "slippers", "wedges"])
#: A hem to the floor hides the leg entirely ("a strapless gown with opaque black tights").
_FLOOR_LENGTH_RE = re.compile(r"\b(?:gown|ballgown|floor-length|maxi)\b", re.IGNORECASE)
#: The garment already names its hosiery ("a tennis skirt and knee socks").
_HOSIERY_RE = re.compile(r"\b(?:socks?|tights|stockings|leg warmers|hosiery)\b", re.IGNORECASE)
#: Legwear that reads as a young look past 45.
_YOUTHFUL_LEGWEAR: frozenset[str] = frozenset(
    ["over-the-knee socks", "ribbed knee-high socks", "fishnet tights"])
#: Hosiery nobody wears outdoors in summer (socks stay).
_WARM_HOSIERY_RE = re.compile(r"\b(?:tights|stockings)\b", re.IGNORECASE)

#: Legwear opaque enough to hide a thigh or calf tattoo underneath it.
_OPAQUE_LEGWEAR_RE = re.compile(r"\b(?:opaque|patterned|ribbed|over-the-knee)\b",
                                re.IGNORECASE)

#: Footwear that already covers the calf, so knee-high / over-the-knee legwear
#: would be layered invisibly underneath it.
_TALL_BOOT_RE = re.compile(r"\b(?:knee-high|thigh-high|over-the-knee)\b", re.IGNORECASE)


def _wearable_legwear(pool: list[str], resolved: dict[str, str]) -> list[str]:
    """Drop legwear the outfit would hide, or the footwear would swallow.

    Two independent gates:

    * **The outfit has to show leg at all.** Trousers, jeans and chinos hide tights
      completely, and naming a hidden garment in a t2i prompt does not add detail --
      it adds a contradiction the model has to resolve, usually by inventing a
      visible pair. When the leg is covered the whole pool goes, not part of it, so
      no share is concentrated on survivors (the partial-cull trap that
      ``FIELD_FAMILIES`` weights make dangerous elsewhere; ``legwear`` has no family
      entry, but whole-pool suppression is the honest shape regardless).
    * **Tall boots already cover the calf.** Knee-high socks under knee-high boots
      is not wrong so much as invisible, so those two values drop when the footwear
      reaches the knee.

    Returns ``[]`` when nothing is wearable; the caller's ``optional`` branch turns
    that into ``"None"``.
    """
    outfit = resolved.get("outfit_description") or ""
    if _HOSIERY_RE.search(outfit) or _FLOOR_LENGTH_RE.search(outfit):
        return []
    if not _BARE_LEG_RE.search(outfit) or _LEG_COVER_RE.search(outfit):
        # 1.5.0 round 4: the one place a sock shows under trousers -- a cuffed or
        # ankle-length hem over a low shoe. Socks only; tights stay hidden.
        if (_ANKLE_TROUSERS_RE.search(outfit)
                and resolved.get("footwear") in _LOW_SHOES):
            return [v for v in pool if v in _VISIBLE_SOCKS or v == "no visible legwear"]
        return []
    if resolved.get("season") == "summer":
        pool = [v for v in pool if not _WARM_HOSIERY_RE.search(v)]
    age = resolved.get("age") or ""
    if age.isdigit() and int(age) >= 45:
        pool = [v for v in pool if v not in _YOUTHFUL_LEGWEAR]
    footwear = resolved.get("footwear") or ""
    # 1.5.0: "with ribbed crew socks, barefoot" contradicts itself; bare feet wear
    # nothing, so the whole pool goes (no partial cull).
    if footwear == "bare feet":
        return []
    if footwear in _SOCKLESS_SHOES:  # 1.5.0 round 4: "crew socks, in espadrilles"
        pool = [v for v in pool if "sock" not in v]
    if _TALL_BOOT_RE.search(footwear):
        pool = [v for v in pool if not _TALL_BOOT_RE.search(v) and "knee" not in v.lower()]
    return pool


def _style_appropriate_legwear(pool: list[str], resolved: dict[str, str]) -> list[str]:
    """Drop men's socks the chosen ``outfit_style`` would not wear (1.2.0).

    The allowlist itself is ``LEGWEAR_BY_STYLE`` in ``data/constraints.py``, and it
    mirrors ``FOOTWEAR_BY_STYLE`` in shape and safety model: a value absent from a
    style's set is excluded there, so a future men's legwear addition is excluded
    everywhere until it is deliberately listed.

    **It cannot be a CONSTRAINT_RULES exclusion, and that is not a style choice.**
    ``legwear`` is in :data:`_DEFERRED_FIELDS`, so it is drawn after the constraint
    loop has finished -- an ``outfit_style`` -> ``legwear`` rule never runs. Written
    as a rule first and measured: 132 violations over 400 seeds per style, against 0
    for the identical footwear rule, which works only because ``footwear`` is drawn
    inside the loop. See the comment above ``LEGWEAR_BY_STYLE``.

    Scoped to ``_GATED_LEGWEAR`` -- the three male values added at 1.2.0 -- so every
    female value passes through untouched and women's draws stay byte-identical to
    1.1.0. ``no visible legwear`` is in no style's ban set, so the pool can never
    empty.
    """
    style = resolved.get("outfit_style") or ""
    if not style:
        return pool
    allowed = LEGWEAR_BY_STYLE.get(style)
    if allowed is None:
        return pool
    banned = _GATED_LEGWEAR - allowed
    if not banned:
        return pool
    return [v for v in pool if v not in banned]


#: 1.5.0 round 4: sleeves short enough to show an upper arm, and tops that bare the back.
#: A shoulder-blade tattoo under a suit made the model cut a hole in the jacket; an
#: upper-arm one under a long sleeve tore one sleeve off.
_SHORT_SLEEVE_RE = re.compile(
    r"\b(?:tee|t-shirt|tank|camisole|cami|sleeveless|short-sleeve|short sleeve|short-sleeved|"
    r"polo|strapless|halter\w*|one-shoulder|off-the-shoulder|crop top|bralette|tube top|"
    r"swim\w*|bikini|sundress|slip dress|muscle|bandeau|bodysuit)\b",
    re.IGNORECASE,
)
_BARE_BACK_RE = re.compile(
    r"\b(?:backless|open-back|low-back|strapless|halter\w*|tank|racerback|camisole|cami|"
    r"spaghetti|slip dress|bikini|swim\w*|bralette|one-shoulder|off-the-shoulder|tube top|"
    r"bandeau|cutout)\b",
    re.IGNORECASE,
)
_SLEEVES_UP_RE = re.compile(r"\bsleeves (?:pushed|rolled) up\b", re.IGNORECASE)
_TURTLENECK_RE = re.compile(r"\b(?:turtleneck|roll-neck|mock neck|high-neck|polo neck)\b",
                            re.IGNORECASE)
_TAILORED_NECK_RE = re.compile(r"\b(?:suit|tuxedo|tailcoat|dinner jacket|shirt|blouse)\b",
                               re.IGNORECASE)


def _upper_arm_bare(outfit: str, coated: bool) -> bool:
    """Short sleeves (or none), and nothing long-sleeved or a coat over them."""
    return (not coated and bool(_SHORT_SLEEVE_RE.search(outfit))
            and not _LONG_SLEEVE_RE.search(outfit))


#: How a bag value is voiced when its name alone draws the wrong shape (1.5.1).
_BAG_VOICE: dict[str, str] = {
    "leather briefcase in black": "hard-sided black leather briefcase",
}

_ALWAYS_SHOWN_PLACEMENTS: frozenset[str] = frozenset(
    ["across the back of one hand", "on the inner wrist", "on the side of the neck"])


def _visible_tattoo_placements(pool: list[str], resolved: dict[str, str]) -> list[str]:
    """Drop tattoo placements the character's clothing would cover.

    A tattoo the viewer cannot see is worse than no tattoo: the phrase still steers
    the image, so "a floral tattoo down one thigh" on a character in jeans pushes the
    model toward showing a thigh. This is the concrete failure the field was gated
    for from the start, rather than a refinement bolted on afterwards.

    Cascades off ``tattoos`` first -- a placement with nothing to place is dropped
    entirely. ``tattoos`` is drawn earlier (it is appended above ``legwear`` and
    ``tattoo_placement`` in ``FIELD_DEFINITIONS``), so its value is already settled.

    Every placement can be culled; when none survives, the caller drops the tattoo
    itself rather than let the model cut a window for it. No family weight (see
    :data:`FIELD_FAMILIES`), so culling re-picks over whatever draw-weights the field
    carries (1.5.5: hand/neck trimmed, see ``tattoo_placement`` in fields.py) instead
    of concentrating a frozen family weight.
    """
    tattoo = resolved.get("tattoos")
    if not tattoo or _is_absent(tattoo):
        return []
    outfit = resolved.get("outfit_description") or ""
    if not outfit:
        # 1.5.1: outfit_style None voices no clothing, so a thigh, collarbone or shoulder
        # placement would ask the model to bare that skin. Only what ordinary clothes
        # leave showing.
        return [p for p in pool if p in _ALWAYS_SHOWN_PLACEMENTS]
    legwear = resolved.get("legwear") or ""
    excluded: set[str] = set()
    # 1.5.0: a coat covers what long sleeves and a high neck cover. `outerwear` is
    # resolved before this field (see _DEFERRED_ORDER), so its value is settled here.
    coat = resolved.get("outerwear")
    coated = bool(coat) and not _is_absent(coat)
    if (coated or _LONG_SLEEVE_RE.search(outfit)) and not _SLEEVES_UP_RE.search(outfit):
        excluded |= {"on one forearm", "on the inner wrist"}
    # 1.5.0 round 4: a hand shows out of any sleeve -- only a glove covers it.
    if _GLOVE_RE.search(outfit) or resolved.get("accessories") in _GLOVE_ACCESSORY_VALUES:
        excluded.add("across the back of one hand")
    if not _upper_arm_bare(outfit, coated):
        excluded.add("on one upper arm")
    if coated or not _BARE_BACK_RE.search(outfit) or _LONG_SLEEVE_RE.search(outfit):
        excluded.add("across one shoulder blade")
    if _TURTLENECK_RE.search(outfit) or re.search(r"\btie\b(?!-)", outfit):
        excluded.add("on the side of the neck")
    # Three ways a leg tattoo ends up invisible: the garment covers the leg, the
    # garment shows leg but its hem still reaches past the thigh (a maxi skirt --
    # caught in a sample render), or opaque legwear covers what the hem does not.
    leg_bare = bool(_BARE_LEG_RE.search(outfit)) and not _LONG_HEM_RE.search(outfit)
    leg_covered_by_legwear = bool(legwear) and not _is_absent(legwear) and \
        bool(_OPAQUE_LEGWEAR_RE.search(legwear))
    if not leg_bare or leg_covered_by_legwear:
        excluded |= {"down one thigh", "on one calf"}
    if coated or _HIGH_NECK_RE.search(outfit) or _TAILORED_NECK_RE.search(outfit):
        excluded.add("across the collarbone")
    # 1.5.1: never drawn at random. Four of the maintainer's renders put it somewhere
    # else -- a patch across the temple (#00553), down the neck (#00613, #00809), painted
    # onto a ponytail (#00688) -- whatever the style's size. A lock still gets it: this
    # filter only shapes the random pool.
    excluded.add("behind one ear")
    if not excluded:
        return pool
    return [p for p in pool if p not in excluded]


def _resolve_deferred_fields(
    resolved: dict[str, str], gender: str, accessory_density: str, rng: random.Random,
    # APPENDED (1.5.0): only an engine-generated garment can take outerwear.
    generated_outfit: bool = False,
    presentation: str | None = None,  # APPENDED (1.5.0)
    locked: frozenset[str] | set[str] = frozenset(),  # APPENDED (1.5.0 round 4)
) -> None:
    """Draw :data:`_DEFERRED_FIELDS` now that ``outfit_description`` is final.

    Mirrors the main loop's tail exactly -- same pool build, same
    :func:`_maybe_absent` density roll, same ``optional`` fallback -- so these two
    fields behave like every other field except for *when* they are drawn.

    Called after the outfit clause is composed, so it runs at the very end of the
    draw order. Nothing is drawn after it, which is why adding these fields cannot
    shift any pre-existing field's random values: an identical seed produces an
    identical character, plus or minus the new clauses.
    """
    for field_name in _DEFERRED_ORDER:
        if field_name in resolved:
            continue
        field_def = FIELD_DEFINITIONS[field_name]
        pool = _build_option_pool(field_name, field_def, gender, resolved)
        if field_name == "outerwear":
            resolved[field_name] = _eligible_outerwear(pool, resolved, generated_outfit, rng)
            continue
        if field_name == "legwear":
            pool = _style_appropriate_legwear(_wearable_legwear(pool, resolved), resolved)
        elif field_name == "tattoo_placement":
            pool = _visible_tattoo_placements(pool, resolved)
            tattoo = resolved.get("tattoos")
            if not pool and tattoo and not _is_absent(tattoo) and "tattoos" not in locked \
                    and resolved.get("outfit_description"):
                # 1.5.0 round 4: every placement is under clothing, so there is no ink
                # to see -- a placeless tattoo lets the model cut a window for it.
                resolved["tattoos"] = "no tattoos"
        forced_absent = _maybe_absent(field_name, pool, accessory_density, rng,
                                      presentation)
        if forced_absent is not None:
            resolved[field_name] = forced_absent
        elif pool:
            resolved[field_name] = _weighted_choice(field_def, pool, gender, rng,
                                                    presentation)
        elif field_def["optional"]:
            resolved[field_name] = "None"


_NO_OUTERWEAR = "no outerwear"
#: Built-in places, so a known interior can veto a coat even when a LOCKED season kept
#: the season voiced there. A user_options.json place is not in it and follows the season.
_BUILTIN_LOCATIONS: frozenset[str] = frozenset(
    v for fam in FIELD_FAMILIES["location"].values() for v in fam["variants"])
#: Footwear that says the weather is warm: no coat goes over an outfit worn with these.
_OPEN_FOOTWEAR: frozenset[str] = frozenset(
    ["bare feet", "sandals", "espadrilles", "slides", "slippers",
     "mules", "wedges", "boat shoes"])  # last three 1.5.0 round 4


def _eligible_outerwear(
    pool: list[str], resolved: dict[str, str], generated_outfit: bool, rng: random.Random
) -> str:
    """Draw ``outerwear`` for a finished outfit, or return the absent token (1.5.0).

    Weather wear, so it needs weather: an outdoor season other than summer (the season
    is "None" indoors), an ENGINE-generated garment (a supplied costume is a finished
    look), and a garment with no outer layer of its own. A light layer -- a blazer, a
    cardigan, a tailored jacket -- can take a coat over it, but only in winter.

    Every ineligible case returns without touching ``rng``, so a seed whose character
    cannot wear a coat draws exactly what it drew before this field existed. Winter
    outdoors always gets a coat; spring and autumn get one half the time.
    """
    season = resolved.get("season")
    garment = resolved.get("outfit_description") or ""
    location = resolved.get("location") or ""
    indoors = location in _BUILTIN_LOCATIONS and location not in OUTDOOR_LOCATIONS
    if (not generated_outfit or indoors or _is_absent(season) or season == "summer"
            or location in _BATHING_PLACES  # 1.5.0 round 5
            or resolved.get("footwear") in _OPEN_FOOTWEAR
            or OUTER_LAYER_RE.search(garment) or _LAYERED_RE.search(garment)
            or (season != "winter" and LIGHT_LAYER_RE.search(garment))):
        return _NO_OUTERWEAR
    style = resolved.get("outfit_style") or ""
    allowed = OUTERWEAR_BY_STYLE.get(style)  # a user-added style allows every coat

    def _in_season(coat: str) -> bool:
        seasons = OUTERWEAR_SEASONS.get(coat)
        return True if seasons is None else season in seasons  # user-added coat: fail open

    coats = [c for c in pool if c != _NO_OUTERWEAR
             and (allowed is None or c in allowed) and _in_season(c)]
    if not coats:
        return _NO_OUTERWEAR
    if season != "winter" and rng.random() < 0.5:
        return _NO_OUTERWEAR
    return rng.choice(coats)


#: 1.5.0 round 4: extras that need something from the finished garment.
_TROUSERS_RE = re.compile(
    r"\b(?:trousers|jeans|pants|chinos|slacks|cargos|corduroys|flares|shorts)\b", re.IGNORECASE)
_OVER_SUSPENDERS_RE = re.compile(
    r"\b(?:suit|tuxedo|tux|blazer|jacket|coat|robe|cardigan|sweater|sweatshirt|hoodie|poncho|"
    r"kaftan|caftan|overalls|coveralls|jumpsuit|dungarees|harness|gilet|vest|waistcoat|"
    r"swim\w*|dress|gown|skirt|jumper|pullover|fleece|anorak|parka|tailcoat|knit|crewneck|"
    r"quarter-zip|turtleneck|roll-neck)\b", re.IGNORECASE)
_NO_BELT_RE = re.compile(
    r"\b(?:suit|tuxedo|tailcoat|dinner jacket|robe|coveralls|overalls|jumpsuit|dungarees|"
    r"boilersuit|hoodie|sweatshirt|poncho|kaftan|caftan|gown|ballgown|tunic|swim\w*|bikini|"
    r"lounge|nightdress|harness|sarong|cover-up|track pants|joggers|sweatpants|leggings|"
    r"fleece|quarter-zip)\b", re.IGNORECASE)
_LAPEL_RE = re.compile(r"\b(?:suit|tuxedo|blazer|jacket|sport coat|coat|tailcoat)\b",
                       re.IGNORECASE)
#: 1.5.2: a pocket square needs a TAILORED jacket's breast pocket. `_LAPEL_RE`'s bare
#: "coat"/"jacket" let one onto a wrap coat over a velvet dress (rendered as a silk scarf
#: in the hand) and onto harrington and collarless jackets.
_POCKET_SQUARE_RE = re.compile(
    r"\b(?:suit|tuxedo|blazer|sport coat|tailcoat|dinner jacket|\w+-lapel)\b", re.IGNORECASE)
#: 1.5.2: opera gloves are evening wear -- on a smocked mini sundress in a taxi one glove
#: rendered. A dress qualifies under an evening/cocktail style; otherwise only a gown.
_GOWN_RE = re.compile(r"\b(?:gown|ballgown)\b", re.IGNORECASE)
_EVENING_STYLES: frozenset[str] = frozenset(["evening formal", "cocktail semi-formal"])
_MIDRIFF_RE = re.compile(r"\b(?:crop top|cropped|bikini|bralette|midriff|bandeau|tube top)\b",
                         re.IGNORECASE)
_BARE_TORSO_RE = re.compile(
    r"\b(?:bikini|swim\w*|bralette|backless|crop top|cropped|strapless|slip dress|camisole|"
    r"cami|halter\w*|bandeau|tube top|worn open)\b", re.IGNORECASE)
_BROOCH_RE = re.compile(
    r"\b(?:blazer|jacket|coat|cardigan|dress|gown|suit|trench|peacoat|sweater|blouse|jumper|"
    r"knit|twinset|waistcoat)\b", re.IGNORECASE)
_TIE_RE = re.compile(r"\btie\b(?!-)", re.IGNORECASE)
_GOGGLES_RE = re.compile(r"\bgoggles\b", re.IGNORECASE)
_GARMENT_BOUND_ACCESSORIES: frozenset[str] = frozenset(
    ["silk pocket square", "lapel pin", "suspenders", "statement belt", "western belt",
     "belt cinching waist", "long opera gloves"])
_GARMENT_BOUND_JEWELRY: frozenset[str] = frozenset(["brooch", "waist chain", "body chain"])
_ANKLE_SHOES: frozenset[str] = frozenset(
    ["bare feet", "sandals", "slides", "espadrilles", "flats", "ballet flats", "heels",
     "kitten heels", "wedges", "mules", "mary janes"])


def _fit_extras_to_garment(resolved: dict[str, str], locked: set[str]) -> None:
    """Drop worn extras the finished outfit cannot carry (1.5.0 round 4).

    Suspenders over a double-breasted jacket or with swimwear, a statement belt on a
    ballgown or a hoodie, a pocket square without a breast pocket, a waist chain over a
    sweatshirt, an anklet under tights, a brooch on a sweatshirt, an arm cuff under a
    long sleeve -- all flagged renders. The field is set absent (no re-pick, no RNG),
    prose and JSON together; a lock always wins.
    """
    outfit = resolved.get("outfit_description") or ""
    if not outfit:
        # 1.5.0 round 5: outfit_style None voices no garment, so "accessorized with a silk
        # pocket square" alone drew a shirtless man. Garment-bound extras go with it.
        if (resolved.get("accessories") in _GARMENT_BOUND_ACCESSORIES
                and "accessories" not in locked):
            resolved["accessories"] = "no accessories"
        if (resolved.get("other_jewelry") in _GARMENT_BOUND_JEWELRY
                and "other_jewelry" not in locked):
            resolved["other_jewelry"] = "no other jewelry"
        return
    coat = resolved.get("outerwear")
    coated = bool(coat) and not _is_absent(coat)
    accessory = resolved.get("accessories") or ""
    drop_accessory = (
        (accessory == "suspenders"
         and (coated or not _TROUSERS_RE.search(outfit) or _OVER_SUSPENDERS_RE.search(outfit)))
        or (accessory in ("statement belt", "western belt", "belt cinching waist")
            and _NO_BELT_RE.search(outfit))
        or (accessory == "western belt" and not _TROUSERS_RE.search(outfit))
        or (accessory == "lapel pin" and not _LAPEL_RE.search(outfit))
        or (accessory == "silk pocket square" and not _POCKET_SQUARE_RE.search(outfit))
        or (accessory == "long opera gloves"
            and not (_GOWN_RE.search(outfit)
                     or (resolved.get("outfit_style") in _EVENING_STYLES
                         and _DRESS_RE.search(outfit)))))
    # The explicit absent token, not a pop: the saved document then pins the absence,
    # so a Turnaround / Vault replay does not re-roll a different extra into the gap.
    if drop_accessory and "accessories" not in locked:
        resolved["accessories"] = "no accessories"
    # "a pearl necklace" under a shirt and tie; 1.5.2: goggles on the forehead plus a
    # statement necklace drew a second pair of goggles hanging at the neck (#01166).
    if ((_TIE_RE.search(outfit) or _GOGGLES_RE.search(outfit)) and "necklace" not in locked
            and not _is_absent(resolved.get("necklace"))):
        resolved["necklace"] = "no necklace"
    jewel = resolved.get("other_jewelry") or ""
    legwear = resolved.get("legwear")
    drop_jewel = (
        (jewel == "waist chain" and not _MIDRIFF_RE.search(outfit))
        or (jewel == "body chain" and not _BARE_TORSO_RE.search(outfit))
        or (jewel == "arm cuff" and not _upper_arm_bare(outfit, coated))
        or (jewel == "brooch" and not _BROOCH_RE.search(outfit))
        or (jewel == "anklet" and (resolved.get("footwear") not in _ANKLE_SHOES
                                   or (legwear and not _is_absent(legwear))
                                   or not _BARE_LEG_RE.search(outfit)
                                   or _LEG_COVER_RE.search(outfit)
                                   or _FLOOR_LENGTH_RE.search(outfit))))
    if drop_jewel and "other_jewelry" not in locked:
        resolved["other_jewelry"] = "no other jewelry"


def _values_that_exclude(
    field: str, resolved: dict[str, str], presentation: str | None = None
) -> set[str]:
    """Values of ``field`` that, once drawn, would fire a rule against a value already set.

    The contrapositive of :func:`_live_exclusions`, for a field drawn after its rule
    targets: a locked ``gaze`` keeps the ``pose`` drawn before it from contradicting it.
    """
    banned: set[str] = set()
    for rule in RULES_BY_FIELD.get(field, ()):
        if rule["type"] != "exclusion":
            continue
        if rule.get("presentation_gated") and presentation != "Masculine":
            continue
        if resolved.get(rule["excludes_field"]) in rule["excludes_values"]:
            banned.add(rule["value"])
    return banned


_LEG_RE = re.compile(
    r"\b(?:legs?|prolegs|feet|foot|paws?|hoof|hooves|hooved|talons?|haunches|claws?|boots)\b")
_LEG_REPLACED_RE = re.compile(r"\b(?:in place|instead) of legs\b")


def _has_legs(species: dict | None) -> bool:
    """Whether the creature's final ``legs_feet`` text names something to stand on."""
    text = str(((species or {}).get("slots") or {}).get("legs_feet") or "")
    return bool(_LEG_RE.search(_LEG_REPLACED_RE.sub("", text)))


_BEAST_BELOW_RE = re.compile(r"\b(?:in place of legs|from the waist down)\b")
#: Poses that need human legs, or the pockets of the trousers such a creature lost.
_HUMAN_LEG_POSE_RE = re.compile(
    r"sitting|perched|kneeling|crouching|reclining|\blegs?\b|\bfeet\b|strid|step|walking|"
    r"pockets|contrapposto|hip\b")
_BOTTOMS = (r"(?:trousers|jeans|pants|chinos|slacks|shorts|skirt|leggings|joggers|culottes|"
            r"sweatpants|breeches|corduroys|cargos|skort|jodhpurs|flares|capris|hakama|kilt|"
            r"sarong|overalls|dungarees|knee socks|tights|bike short)")
#: "... with olive pleated trousers": the clause that adds a bottom after the upper garments.
_BOTTOM_CLAUSE_RE = re.compile(
    rf",? (?:with|and|over|tucked into) (?:(?!\b(?:with|and|over|under)\b)[^,])*"
    rf"\b(?:{_BOTTOMS}\b|denim$)(?=,| and\b| with\b| over\b| under\b|$)")
#: "denim skirt with a tucked-in tee": the bottom leads, so keep what follows it.
_BOTTOM_LEAD_RE = re.compile(rf"^.*?\b{_BOTTOMS}\b.*? (?:with|and|over) an? (.+)$")


def _beast_below_waist(species: dict | None) -> bool:
    """Whether the creature's own text gives it an animal's lower body (centaur, naga)."""
    slots = (species or {}).get("slots") or {}
    return any(_BEAST_BELOW_RE.search(str(slots.get(s) or "")) for s in ("integument", "legs_feet"))


def _upper_garments(garment: str) -> str:
    """The generated outfit without its trousers or skirt (2.15.0).

    "The four hooved legs of a horse" beside "tailored trousers, in espadrilles" drew a
    person in trousers next to half a horse. Runs on the bare corpus phrase, before any
    colour is added, so the test can check every phrase in the corpus.
    shortcut: a suit, set or jumpsuit has no separable bottom and stays whole.
    """
    top = _BOTTOM_CLAUSE_RE.sub("", garment)
    lead = _BOTTOM_LEAD_RE.match(top)
    return re.sub(r"\btucked(?:-in)? | tucked in\b", "", lead.group(1)) if lead else top


def _draw_pose_and_gaze(
    resolved: dict[str, str],
    gender: str,
    covers_face: bool,
    covers_body: bool,
    covers_hair: bool,
    scale_class: str,
    rng: random.Random,
    feral: bool = False,
    presentation: str | None = None,
    feral_poses: tuple[str, ...] = FERAL_POSES,
    human_legs: bool = True,
) -> None:
    """Draw ``pose`` and then ``gaze``, the last two draws of a character (2.0.0).

    Until 2.0.0 ``pose`` was drawn mid-loop, before a generated outfit existed, so its
    garment gate read an empty string and a ``_repair_pose`` pass re-picked it after
    the fact. Drawing it here, once the outfit is final, retires that repair: the
    garment, hair, prop, scale and rule filters all see their real inputs the first
    time. It was not done earlier because moving a mid-stream draw changes every seed;
    2.0.0 is the release that breaks seeds on purpose.

    ``gaze`` comes after ``pose`` because its rules read the pose (a wave is aimed at
    the camera). Both pools are filtered through the live rules, and the pose also
    drops any value that would contradict an already-set (locked) gaze. A feral
    subject draws no gaze: its authored pose already says where the head points. A
    locked value, including "None", is never redrawn.
    """
    if "pose" not in resolved and feral:
        # 2.15.0: "sitting with elbows on knees" of a wolf. The authored beast poses, as a
        # feral cosplay entry already locks.
        resolved["pose"] = rng.choice(feral_poses)
    if "pose" not in resolved:
        field_def = FIELD_DEFINITIONS["pose"]
        pool = _performable_poses(
            _build_option_pool("pose", field_def, gender, resolved),
            resolved, covers_face, covers_body, covers_hair,
        )
        if not human_legs:  # 2.15.0: "sitting with elbows on knees" of a naga
            pool = [p for p in pool if not _HUMAN_LEG_POSE_RE.search(p)]
        if scale_class:
            pool = _scale_coherent_pool("pose", pool, scale_class)
        banned = (_live_exclusions("pose", resolved, presentation)
                  | _values_that_exclude("pose", resolved, presentation))
        pool = [p for p in pool if p not in banned]
        resolved["pose"] = (_repick("pose", field_def, pool, gender, rng, presentation)
                            if pool else "None")
    if "gaze" not in resolved and not feral:
        field_def = FIELD_DEFINITIONS["gaze"]
        banned = _live_exclusions("gaze", resolved, presentation)
        pool = [v for v in _build_option_pool("gaze", field_def, gender, resolved)
                if v not in banned]
        resolved["gaze"] = (_repick("gaze", field_def, pool, gender, rng, presentation)
                            if pool else "None")


#: 1.5.0 round 3: how many adornment pieces one person wears at most, by presentation.
#: Each field's own odds are realistic, but they are independent, so a man could still
#: draw chains AND a thumb ring AND a wrap bracelet AND an earring ("pretty feminine for
#: a guy with all the necklaces"). Dropped in this order, least everyday first. A lock
#: is never dropped and never counts against a random piece's place in the order.
_ADORNMENT_BUDGET: dict[str, int] = {"Masculine": 2, "Feminine": 4}
_ADORNMENT_DROP_ORDER: tuple[tuple[str, str], ...] = (
    ("other_jewelry", "no other jewelry"), ("piercings", "no piercings beyond ears"),
    ("bracelet", "none"), ("rings", "none"), ("necklace", "no necklace"),
    ("earrings", "no earrings"),
)


def _cap_adornments(resolved: dict[str, str], locked: set[str], presentation: str) -> None:
    """Drop random adornment pieces beyond the presentation's budget. No RNG."""
    budget = _ADORNMENT_BUDGET.get(presentation)
    if budget is None:
        return
    worn = [f for f, absent in _ADORNMENT_DROP_ORDER
            if resolved.get(f) not in (None, "None", absent)]
    excess = len(worn) - budget
    for field, absent in _ADORNMENT_DROP_ORDER:
        if excess <= 0:
            break
        if field in worn and field not in locked:
            resolved[field] = absent
            excess -= 1


def _rules_against(
    target: str, resolved: dict[str, str], presentation: str | None
) -> Iterator[dict]:
    """Every rule about ``target`` whose trigger currently holds.

    A presentation-gated trim counts only for a Masculine presentation: a
    Feminine/"Any" wardrobe leaves the feminine-coded pool intact.
    """
    by_trigger = RULES_BY_TARGET.get(target, {})
    for trigger in resolved.items():
        for rule in by_trigger.get(trigger, ()):
            if presentation == "Masculine" or not rule.get("presentation_gated"):
                yield rule


def _firing_rules(resolved: dict[str, str], presentation: str | None) -> Iterator[dict]:
    """One pass over CONSTRAINT_RULES: each rule whose trigger holds *when its turn comes*.

    The caller edits ``resolved`` between rules, and an edit can arm or disarm any rule
    later in the list. Output must stay identical to walking the whole list in order,
    because every seed depends on it (``RuleIndexTests`` compares the two). Trigger
    values are concrete option values (e.g. "no makeup") and match exactly; the
    "absence" notion applies only to prose rendering, never to whether a rule fires.
    """
    waiting: list[int] = []  # heap of list positions
    seen: dict[str, str] = {}
    last = -1
    while True:
        if resolved != seen:
            for trigger in resolved.items() - seen.items():
                for i in RULES_BY_TRIGGER.get(trigger, ()):
                    if i > last:
                        heapq.heappush(waiting, i)
            seen = dict(resolved)
        if not waiting:
            return
        i = heapq.heappop(waiting)
        rule = CONSTRAINT_RULES[i]
        # Already had its turn (queued twice), or disarmed by an edit since it was queued.
        if i == last or resolved.get(rule["field"]) != rule["value"]:
            continue
        last = i
        if presentation == "Masculine" or not rule.get("presentation_gated"):
            yield rule


def _live_exclusions(
    field: str, resolved: dict[str, str], presentation: str | None = None
) -> set[str]:
    """Every value of ``field`` banned by an exclusion rule whose trigger currently holds.

    Shared by `_apply_constraints` (the union it re-picks against) and the post-loop
    repairs, which would otherwise re-open a value the loop closed.
    """
    banned: set[str] = set()
    for rule in _rules_against(field, resolved, presentation):
        if rule["type"] == "exclusion":
            banned.update(rule["excludes_values"])
    return banned


def _scale_class(widget_tier: str, character_tier: str | None) -> str:
    """Resolve the active scale class: ``"giant"``, ``"large"``, ``"tiny"`` or ``""`` (none).

    Two sources feed this. ``widget_tier`` is the manual ``size_scale`` control on the
    Identity Forge node; ``character_tier`` is a wired Cosplayer entry's own
    ``size_scale``. **The widget wins**, which is the node's precedence rule
    everywhere else and matches the height override the widget already performs -- a
    user who picks ``tiny`` for a colossal character gets a tiny scene to go with the
    tiny body, not a contradiction.

    Returns ``""`` for ``Auto`` with no wired character, and for the human-plausible
    ``short`` tier, so ordinary output is untouched.
    """
    for tier in (widget_tier, character_tier):
        if not tier:
            continue
        if tier in _GIANT_TIERS:
            return "giant"
        if tier in _TINY_TIERS:
            return "tiny"
        if tier in _SIZE_SCALE_PHRASES:
            return "large" if tier == "large" else ""
    return ""


def _scale_coherent_pool(field_name: str, pool: list[str], scale_class: str,
                         location: str | None = None) -> list[str]:
    """Narrow a scene/build pool so the render can actually show the subject's scale.

    An extreme change of scale is the one thing the prose cannot establish on its own.
    "Colossal and fifty feet tall" is a claim about the *relationship* between the
    subject and everything around them, so it only survives into the image when the
    frame contains something to measure against. Six fields decide that:

    * ``shot_type`` -- must hold a framing that keeps the world in shot, or looks up
      from ground level (:data:`_SCALE_SHOWING_SHOTS`).
    * ``location`` -- must be outdoors. A fifty-foot figure in a nail salon has no
      room to be fifty feet, and the interior sets the ceiling height that the model
      then draws the subject inside.
    * ``body_type`` -- must not simultaneously call the subject petite
      (:data:`_STATURE_BODY_TYPES`).
    * ``pose`` -- must not require furniture (:data:`FURNITURE_DEPENDENT_POSES`). This
      is a *consequence* of the location rule rather than an independent one: forcing
      the scene outdoors leaves no seat to perch on the edge of. Added 0.84.0; an audit
      of all 38 poses at giant scale found this to be the only genuinely impossible one
      (`leaning against a wall` reads better at scale, not worse -- the wall becomes a
      building).
    * ``composition`` -- must not crop the world away
      (:data:`_COMPOSITIONS_TOO_TIGHT_FOR_GIANT`). Added 0.97.0; without it the other
      three rules could keep the surroundings in shot and ``composition`` could then
      throw them out again, which is what "the subject filling most of the frame"
      did on ``Falkor``.
    * ``lighting`` (2.16.0) -- no window, hearth or ceiling light unless ``location`` is a
      room: at a place no rule knows ("an alien marketplace", none at all), sunlight through
      a window drew the giant and the little houses inside a house.

    Only the giant class takes all six; ``tiny`` takes the two framing rules, each in
    its own lighter form (:data:`_SHOTS_TOO_WIDE_FOR_TINY`,
    :data:`_COMPOSITIONS_TOO_WIDE_FOR_TINY`). ``inch``, ``doll`` and ``colossus`` (2.15.0) are a
    person whose size only the scene can show, see :data:`_SCALE_SCENES`: whole body in frame and
    no pose that needs a seat (:data:`_SCALE_BLOCKED_POSES`, :data:`_SMALL_BLOCKED_POSES`);
    ``inch`` (a few inches) and ``doll`` (two feet) also keep out of the places where the thing
    that shows the size would be litter (:data:`_STRAY_PROP_PLACES`, whole families);
    ``colossus`` is otherwise ``giant``. ``large`` takes the framing and build rules only: a
    seven-to-nine-foot person fits in a room.

    **This is called from the randomize loop, which has already skipped every locked
    field, so an explicit user lock is never narrowed** -- lock ``location`` to a
    kitchen and you get the kitchen. An empty result also falls back to ``pool``
    rather than failing: ``location_setting: Indoor`` plus a giant is a contradiction
    the user asked for, and the 0.63.0 empty-studio-pool precedent is to keep the
    value rather than raise.

    **BIAS.** All six fields are safe, each for its own reason. ``lighting`` loses whole
    families only (``INDOOR_ONLY_LIGHTING``). ``composition`` is
    flat (no ``FIELD_FAMILIES`` entry, no ``weights`` map), the same property that
    clears ``shot_type`` below. ``shot_type`` and
    ``body_type`` are flat -- no ``FIELD_FAMILIES`` entry, no ``weights`` map -- so a
    narrowed pool stays uniform over the survivors. ``pose`` is family-weighted and
    passes because ``FURNITURE_DEPENDENT_POSES`` is exactly the ``seated_perch`` family,
    split out at 0.84.0 for this rule -- a WHOLE family, so the other eleven stay
    proportional. ``location`` *is* family-weighted,
    and it passes because its thirteen families bucket perfectly: ``domestic``,
    ``food_drink``, ``retail_services``, ``leisure_fitness``, ``civic_institutional``,
    ``work_industrial``, ``transit_travel`` and ``transit_vehicle`` are entirely indoor;
    ``urban_outdoor``, ``urban_landmark``, ``nature_outdoor`` and ``nature_landmark``
    are entirely outdoor; ``studio`` is neither and is already excluded by every
    ``location_setting`` except its own. Filtering to outdoors therefore drops nine
    WHOLE families and leaves the surviving four proportional to each other -- the
    whole-unit drop the family-weight rule requires, never the partial cull that
    concentrates a frozen weight. This is also why the shipped
    ``location_setting: Outdoor`` control has never skewed anything.

    (The family list above was written when there were nine and went stale as the
    roster grew; it is re-verified mechanically by ``LocationFamilyBucketTests``, so
    a future family that straddles the boundary fails the suite rather than quietly
    skewing a giant's scenery.)
    """
    if scale_class in ("giant", "colossus"):
        if field_name == "shot_type":
            return [v for v in pool if v in _SCALE_SHOWING_SHOTS] or pool
        if field_name == "location":
            return [v for v in pool if v in OUTDOOR_LOCATIONS] or pool
        if field_name == "body_type":
            return [v for v in pool if v not in _STATURE_BODY_TYPES] or pool
        if field_name == "pose":
            blocked = (_SCALE_BLOCKED_POSES if scale_class == "colossus"
                       else FURNITURE_DEPENDENT_POSES)
            return [v for v in pool if v not in blocked] or pool
        if field_name == "composition":
            return [v for v in pool
                    if v not in _COMPOSITIONS_TOO_TIGHT_FOR_GIANT] or pool
        if field_name == "lighting" and scale_place(location or "") not in INDOOR_PLACES:
            return [v for v in pool if v not in INDOOR_ONLY_LIGHTING] or pool
    elif scale_class == "large":
        if field_name == "location":
            return [v for v in pool if v not in _LARGE_BLOCKED_PLACES] or pool
        if field_name == "shot_type":
            return [v for v in pool if v in _LARGE_SHOWING_SHOTS] or pool
        if field_name == "body_type":
            return [v for v in pool if v not in _STATURE_BODY_TYPES] or pool
    elif scale_class in ("inch", "doll"):
        if field_name == "location":
            return [v for v in pool if v not in _STRAY_PROP_PLACES[scale_class]] or pool
        if field_name == "shot_type":
            return [v for v in pool if v in _TINY_SCENE_SHOTS] or pool
        if field_name == "pose":
            return [v for v in pool if v not in _SMALL_BLOCKED_POSES] or pool
        if field_name == "composition":
            return [v for v in pool if v not in _COMPOSITIONS_TOO_WIDE_FOR_TINY
                    and v not in _COMPOSITIONS_TOO_TIGHT_FOR_GIANT] or pool
    elif scale_class == "tiny":
        if field_name == "shot_type":
            return [v for v in pool if v not in _SHOTS_TOO_WIDE_FOR_TINY] or pool
        if field_name == "composition":
            return [v for v in pool
                    if v not in _COMPOSITIONS_TOO_WIDE_FOR_TINY] or pool
    return pool


def _randomize_fields(
    locked: dict[str, str],
    gender: str,
    hair_color_scope: str,
    accessory_density: str,
    location_setting: str,
    rng: random.Random,
    covers_face: bool = False,
    covers_body: bool = False,
    covers_hair: bool = False,
    scale_class: str = "",
    # APPENDED, not inserted -- generate_character calls this positionally.
    feral: bool = False,
    presentation: str | None = None,  # APPENDED (1.5.0)
) -> dict[str, str]:
    """Fill every unlocked, non-control field from its option pool.

    ``locked`` maps field_name → user-chosen value (already excludes control
    and hidden fields). The returned dict contains every field.

    The ``covers_*`` and ``feral`` flags are unused here since 2.0.0: they only ever
    narrowed ``pose``, which is now drawn last by :func:`_draw_pose_and_gaze`. They
    stay in the signature because callers pass them.

    ``scale_class`` is ``"giant"`` / ``"large"`` / ``"tiny"`` / ``""`` and narrows the scene and
    build pools so the render can show the scale (see :func:`_scale_coherent_pool`).
    It is applied inside this loop precisely because the loop has already skipped
    every locked field, so a user's explicit choice is never narrowed.
    """
    resolved: dict[str, str] = {
        "gender": gender,
        "hair_color_scope": hair_color_scope,
        "location_setting": location_setting,
    }
    resolved.update(locked)

    for field_name, field_def in FIELD_DEFINITIONS.items():
        if field_name in _HIDDEN_FIELDS or field_name in _CONTROL_FIELDS:
            continue
        if field_name in _DEFERRED_FIELDS or field_name in _LAST_DRAWN:
            continue  # needs the finished outfit; drawn after it
        if field_name in resolved:  # locked
            continue

        pool = _build_option_pool(field_name, field_def, gender, resolved)
        if field_name == "ethnicity":
            pool = _bias_ethnicity(pool, resolved.get("skin_tone"), rng)
        elif field_name == "eyebrows":
            pool = _natural_brows(pool, resolved)
        elif field_name == "skin_tone":
            pool = _bias_skin_tone(pool, resolved.get("ethnicity"), rng)
        elif field_name == "hair_color":
            pool = _bias_hair_color(pool, resolved, rng)
        elif field_name == "eye_color":
            pool = _bias_eye_color(pool, resolved.get("ethnicity"), rng)
        elif field_name == "hair_texture":
            pool = _bias_hair_texture(pool, resolved.get("ethnicity"), rng)
        elif field_name == "hair_style":
            pool = _bias_hair_style(pool, resolved.get("ethnicity"), rng)
        if scale_class:
            pool = _scale_coherent_pool(field_name, pool, scale_class,
                                        resolved.get("location"))
        forced_absent = _maybe_absent(field_name, pool, accessory_density, rng,
                                      presentation)
        if forced_absent is not None:
            resolved[field_name] = forced_absent
        elif field_name in FIELD_FAMILIES and pool:
            # Bias-safe weighted pick for grown fields (hair_style, expression,
            # pose, mood, lighting, location). _maybe_absent is RNG-neutral for
            # these (none are density-gated), so seeds stay stable for the field.
            resolved[field_name] = _pick_family_weighted(field_name, pool, rng,
                                                         presentation)
        elif pool:
            resolved[field_name] = _weighted_choice(field_def, pool, gender, rng,
                                                    presentation)
        elif field_def["optional"]:
            resolved[field_name] = "None"
        else:  # non-optional field with an empty pool — fall back to raw list
            raw = field_def["male_options"] if gender == "Male" else field_def["female_options"]
            resolved[field_name] = raw[0] if raw else "None"

    return resolved


def _requirement_pins(
    field: str, resolved: dict[str, str], presentation: str
) -> bool:
    """Is ``field`` currently pinned to a value by another live requirement rule?

    The guard on the requirement-side contrapositive repair (0.82.0). Re-rolling a
    trigger only helps when the trigger is free to move; if some *other* firing rule
    pins it, the next iteration forces it straight back and the loop ping-pongs to
    the iteration cap.

    The concrete case is the makeup chain: ``gender=Male`` requires
    ``makeup_style="no makeup"``, which in turn requires bare lashes/lips. With a
    lash lock, repairing ``makeup_style`` would be undone on every pass. Note the
    check is presentation-aware, so a ``Feminine``/``Any`` wardrobe -- where the
    male-makeup rule is gated off and ``makeup_style`` genuinely randomizes -- does
    allow the repair.
    """
    return any(rule["type"] == "requirement"
               for rule in _rules_against(field, resolved, presentation))


def _conflicting_trigger_values(
    trigger: str, resolved: dict[str, str], locked: set[str], presentation: str
) -> set[str]:
    """Values of ``trigger`` that contradict a LOCKED field — across BOTH rule types.

    Shared by both halves of the contrapositive repair, and that sharing is the whole
    point. Each branch used to build this set from its *own* rule type only: the
    exclusion branch collected exclusion rules, the requirement branch collected
    requirement rules. Neither saw the other's bans on the same trigger, so each
    repair handed the other a value it would immediately reject — and for a male
    character with a bold eyeliner locked the two sets partition the whole five-value
    ``makeup_style`` pool between them:

        exclusion branch bans the four naturals  -> leaves only "no makeup"
        requirement branch bans "no makeup"      -> leaves only the four naturals

    That is a closed cycle, not a near miss. The loop ping-ponged to
    ``_MAX_CONSTRAINT_ITERATIONS`` and emitted whichever half of the cycle the 12th
    pass happened to hold, which is how a character came out wearing "no makeup"
    beside nude lipstick, lash extensions, laminated brows and dewy skin. Measured at
    **40 of 40 seeds** for each of 14 lock values (the bold ``eye_makeup`` /
    ``eyeliner`` / ``lashes`` entries) under gender ``Male`` with wardrobe
    ``Feminine`` or ``Any`` — i.e. squarely on the deliberately-femme male look the
    wardrobe control exists to serve.

    With one union the cycle cannot form: when every candidate is banned the pool
    comes back empty, the repair is correctly abandoned, and control falls through to
    the caller's ``warn()`` — the lock wins, the trigger keeps a value that is
    coherent with everything *else*, and the user is told about the conflict. This is
    the same union-of-every-live-rule argument the 0.78.0 comment makes for the
    forward direction, finally applied across rule types as well.

    Strictly a superset of what each branch computed before, so a repair that already
    converged is untouched: :func:`_repick` consumes the same RNG regardless of pool
    contents, so no seed drifts except where the broader ban actually removes the
    candidate that was about to be (wrongly) chosen.
    """
    conflicting: set[str] = set()
    for rule in RULES_BY_FIELD.get(trigger, ()):
        if rule.get("presentation_gated") and presentation != "Masculine":
            continue
        if rule["type"] == "exclusion":
            target = rule["excludes_field"]
            if target in locked and resolved.get(target) in set(rule["excludes_values"]):
                conflicting.add(rule["value"])
        else:
            target = rule["requires_field"]
            if target not in locked:
                continue
            want, have = rule["requires_value"], resolved.get(target)
            # Two absent-but-different values (e.g. "None" vs "no eyeshadow") both
            # render nothing, so they are not a contradiction — same equivalence the
            # requirement branch already applies before warning.
            if want == have or (_is_absent(want) and _is_absent(have)):
                continue
            conflicting.add(rule["value"])
    return conflicting


def _apply_constraints(
    resolved: dict[str, str],
    gender: str,
    locked: set[str],
    rng: random.Random,
    presentation: str = "Masculine",
    scale_class: str = "",
) -> list[str]:
    """Apply :data:`CONSTRAINT_RULES` until stable. Returns warning messages.

    Locked fields are never silently overwritten: when a constraint would
    change a locked field, the lock wins and a warning is recorded instead.

    ``presentation`` is the resolved wardrobe presentation. Rules flagged
    ``presentation_gated`` (the masculine-default jewellery/nail trims) apply only
    when a man reads ``"Masculine"``; a Feminine/"Any" wardrobe skips them so a
    deliberately femme male look keeps feminine-coded pieces available. The default
    is ``"Masculine"`` so a caller that omits it keeps the historical male defaults.

    ``scale_class`` narrows every re-pick pool the same way the initial fill was
    narrowed (see :func:`_scale_coherent_pool`). Without it a constraint could hand a
    giant an indoor location right back: the lighting rules use ``location`` as their
    trigger, so a *locked* indoor light drives the contrapositive repair to re-roll
    ``location`` -- straight past the filter the randomizer applied.
    """
    warnings: list[str] = []
    warned: set[tuple[str, str]] = set()

    def warn(field: str, detail: str) -> None:
        key = (field, detail)
        if key not in warned:
            warned.add(key)
            warnings.append(detail)

    for _ in range(_MAX_CONSTRAINT_ITERATIONS):
        changed = False

        for rule in _firing_rules(resolved, presentation):
            if rule["type"] == "exclusion":
                target = rule["excludes_field"]
                excluded = set(rule["excludes_values"])
                if resolved.get(target) not in excluded:
                    continue
                if target in locked:
                    # Contrapositive repair: the locked target keeps its value, so
                    # re-roll the randomized *trigger* away from every value that
                    # excludes it (a locked "sleek bun" re-rolls a random "buzzed
                    # very short" length). Only a real, unlocked, non-control
                    # trigger can move; otherwise (both locked, or a gender /
                    # scope trigger) fall back to warn-and-keep as before.
                    trigger = rule["field"]
                    trig_def = FIELD_DEFINITIONS.get(trigger)
                    if (trig_def is not None and trigger not in locked
                            and not trig_def.get("control")):
                        # Every value that contradicts ANY locked field, of EITHER
                        # rule type. Scoping this to exclusion rules on this one
                        # target is what let the two repairs deadlock — see
                        # _conflicting_trigger_values.
                        conflicting = _conflicting_trigger_values(
                            trigger, resolved, locked, presentation)
                        pool = [v for v in _scale_coherent_pool(
                            trigger,
                            _build_option_pool(trigger, trig_def, gender, resolved),
                            scale_class, resolved.get("location"),
                        ) if v not in conflicting]
                        if pool:
                            resolved[trigger] = _repick(trigger, trig_def, pool, gender, rng,
                                                        presentation, resolved)
                            changed = True
                            continue
                    warn(target, f"'{rule['field']}={rule['value']}' conflicts with "
                                 f"locked '{target}={resolved[target]}'; keeping lock.")
                    continue
                field_def = FIELD_DEFINITIONS.get(target)
                if field_def is None:
                    continue
                # Re-pick against the union of EVERY exclusion currently firing on
                # this target, not just this rule's values.
                #
                # 0.78.0 bug fix (latent since the multi-rule constraints landed):
                # filtering only ``excluded`` left the re-pick pool full of values
                # some *other* live rule forbids, so the loop ping-ponged -- rule A
                # re-picks a value rule B bans, rule B re-picks a value rule A bans
                # -- and whatever the 12th pass happened to hold was emitted. It
                # mostly went unnoticed because convergence was likely while few
                # values were banned. Splitting the ``loose`` family took the legal
                # hair_style set on a buzz cut from 7 of 33 down to 2 of 33, which
                # made the cap bite constantly and surfaced it: buzz cuts came out
                # with high ponytails, and afros landed on pin-straight hair.
                #
                # Collecting the union converges in a single pass and is strictly
                # more correct. The contrapositive branch above already builds its
                # ``conflicting`` set the same way, so this only brings the forward
                # direction in line with it.
                forbidden = set(excluded) | _live_exclusions(target, resolved, presentation)
                pool = [v for v in _scale_coherent_pool(
                    target,
                    _build_option_pool(target, field_def, gender, resolved),
                    scale_class, resolved.get("location"),
                ) if v not in forbidden]
                if pool:
                    resolved[target] = _repick(target, field_def, pool, gender, rng,
                                               presentation, resolved)
                    changed = True
                elif field_def["optional"]:
                    resolved[target] = "None"
                    changed = True
                else:
                    # Non-optional field with no allowed option left: the value is
                    # stuck at an excluded one. Don't flag a change (a no-op flag
                    # would churn iterations and mask the contradiction) -- surface
                    # it so the offending constraint/pool can be fixed.
                    warn(target, f"'{rule['field']}={rule['value']}' excludes every "
                                 f"option for required field '{target}'; left at "
                                 f"'{resolved.get(target)}'.")

            else:  # requirement
                target = rule["requires_field"]
                required = rule["requires_value"]
                if resolved.get(target) == required:
                    continue
                if target in locked:
                    # An absence-requiring rule (e.g. "no makeup" wants
                    # eye_makeup="no eyeshadow") is already satisfied when the lock
                    # holds a *different but equally absent* value ("None"): both
                    # render nothing, so warning is pure noise. Stay silent for that
                    # case; only a lock that holds a real, present value (e.g.
                    # lips_makeup="classic red" vs. "bare natural lips") is a genuine
                    # contradiction worth surfacing.
                    if _is_absent(required) and _is_absent(resolved.get(target)):
                        continue
                    # Contrapositive repair, requirement side (0.82.0). The exclusion
                    # branch above has re-rolled the randomized *trigger* since 0.50.0,
                    # but the requirement branch only ever warned -- so a deliberate
                    # lock lost to a random draw and said so twice per run:
                    #
                    #   'makeup_style=no makeup' wants 'lashes=natural bare' but
                    #   'lashes' is locked to 'lash extension look'; keeping lock.
                    #
                    # The lock did win, so the message described the engine doing the
                    # right thing -- while leaving the *output* incoherent (a bare-face
                    # style beside lash extensions). Re-rolling the trigger instead
                    # produces a makeup style that actually wants those lashes, and the
                    # warning disappears because the conflict does. Same shape for a
                    # locked smile_type against a contradicting random expression, and
                    # a locked hair_part against 'slicked back'.
                    trigger = rule["field"]
                    trig_def = FIELD_DEFINITIONS.get(trigger)
                    if (trig_def is not None and trigger not in locked
                            and not trig_def.get("control")
                            and not _requirement_pins(trigger, resolved, presentation)):
                        # Union of every trigger value that would contradict ANY
                        # locked target -- not just this rule's target, and not just
                        # this rule's TYPE. Filtering on one rule alone is the 0.78.0
                        # exclusion bug in the other branch; filtering on one rule
                        # type is the deadlock documented in
                        # _conflicting_trigger_values. The union converges in a
                        # single pass, or abandons the repair and warns.
                        conflicting = _conflicting_trigger_values(
                            trigger, resolved, locked, presentation)
                        pool = [v for v in _scale_coherent_pool(
                            trigger,
                            _build_option_pool(trigger, trig_def, gender, resolved),
                            scale_class, resolved.get("location"),
                        ) if v not in conflicting]
                        if pool:
                            resolved[trigger] = _repick(trigger, trig_def, pool, gender, rng,
                                                        presentation, resolved)
                            changed = True
                            continue
                    warn(target, f"'{rule['field']}={rule['value']}' wants "
                                 f"'{target}={required}' but '{target}' is locked to "
                                 f"'{resolved.get(target)}'; keeping lock.")
                    continue
                resolved[target] = required
                changed = True

        if not changed:
            break

    return warnings


def _resolve_outfit_description(
    resolved: dict[str, str], gender: str, wardrobe: str, rng: random.Random,
    slot_rng: random.Random | None = None,  # APPENDED (2.0.0)
) -> str:
    """Pick an outfit matching ``outfit_style`` and the wardrobe mode.

    The pool is the style's ``unisex`` bucket plus the gendered bucket selected
    by ``wardrobe``: "Match gender" follows the character's gender, while
    "Feminine"/"Masculine"/"Any" let a user deliberately mix wardrobes.

    2.0.0: a phrase may carry ``{slot}`` placeholders (per-garment variation slots),
    filled here from :data:`COSTUME_SLOTS` so every later gate reads the finished
    words. ``slot_rng`` is a stream of its own, so a slot draw moves no other field:
    a phrase gaining slots in a later release changes only its own words. Each value
    must pass the same season and age gates the phrase did.
    """
    buckets = OUTFIT_DESCRIPTIONS.get(resolved.get("outfit_style", "casual"))
    if not buckets:
        return ""
    mode = _presentation_mode(gender, wardrobe)
    pool = list(buckets.get("unisex", []))
    if mode == "Feminine":
        pool += buckets.get("female", [])
    elif mode == "Masculine":
        pool += buckets.get("male", [])
    else:  # "Any" — mix every wardrobe
        pool += buckets.get("female", []) + buckets.get("male", [])
    # 1.5.0: dress for the weather. The season is "None" indoors, so this only ever
    # narrows an outdoor scene. Fail-open: a style with nothing left for the season
    # (only reachable when the user locks both) keeps its whole pool.
    pool = [g for g in pool if _garment_fits_season(g, resolved.get("season"))] or pool
    pool = [g for g in pool if _garment_fits_place(g, resolved)] or pool
    age = resolved.get("age") or ""
    if age.isdigit() and int(age) >= 45:
        pool = [g for g in pool if not _YOUTHFUL_GARMENT_RE.search(g)] or pool
    # A LOCKED coat is already in `resolved` here; never draw a garment that brings
    # its own outer layer, or the prose stacks a parka over a bomber (round 2). Round 4:
    # nor one that is already two layers, nor a summer top under a winter-only coat.
    coat = resolved.get("outerwear")
    if coat and not _is_absent(coat):
        pool = [g for g in pool if not OUTER_LAYER_RE.search(g)
                and not _LAYERED_RE.search(g)] or pool
        if "summer" not in OUTERWEAR_SEASONS.get(coat, frozenset(["summer"])):
            pool = [g for g in pool if not _SUMMER_TOP_RE.search(g)
                    and not WARM_ONLY_GARMENT_RE.search(g)] or pool
    if not pool:
        return ""
    garment = rng.choice(pool)
    if "{" not in garment:
        return garment
    older = age.isdigit() and int(age) >= 45

    def fits(slot: str, value: str) -> bool:
        phrase = garment.replace("{" + slot + "}", value)
        return (_garment_fits_season(phrase, resolved.get("season"))
                and not (older and _YOUTHFUL_GARMENT_RE.search(phrase)))

    return fill_costume(garment, slot_rng or rng, keep=fits)


#: 2.0.0: the length-slot words, dropped from the prose of a generated outfit when the
#: framing crops the legs (the JSON keeps them, as it keeps the shoes).
_LENGTH_WORD_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(v) for s in sorted(LENGTH_SLOTS)
                        for v in COSTUME_SLOTS[s]) + r")\s", re.IGNORECASE)


#: 1.5.0 round 4 garment filters (engine corpus only).
#: Robes and swimwear stay where people wear them ("a knitted robe" in a corner bodega,
#: "a cotton robe worn open over swimwear" in a science museum atrium).
_ROBE_RE = re.compile(r"\b(?:robe|nightdress|pyjamas?|pajamas?)\b", re.IGNORECASE)
_SWIM_RE = re.compile(r"\b(?:swim\w*|bikini|monokini|bandeau swimsuit)\b", re.IGNORECASE)
_WATERSIDE_PLACES: frozenset[str] = frozenset([
    "wide sandy beach", "poolside cabana", "indoor swimming pool", "lakeside pier",
    "tide pools at low tide", "waterfall plunge pool", "volcanic black sand beach",
    "steaming hot spring pool", "the Copacabana promenade in Rio", "palm-lined promenade",
    "sea cave mouth", "the Halong Bay karst waters", "sailing yacht deck on open water"])
_ROBE_PLACES: frozenset[str] = frozenset(
    [loc for loc, fam in _LOCATION_FAMILY.items() if fam == "domestic"]
    + ["grand hotel suite", "budget motel room", "university dormitory room", "hospital room",
       "poolside cabana", "indoor swimming pool", "steaming hot spring pool"])
#: A garment phrase that is already two layers ("a cardigan over a blouse").
_LAYERED_RE = re.compile(r"\s(?:over|under)\s", re.IGNORECASE)
#: A summer top under a winter coat ("a shearling coat over a camp-collar silk shirt").
_SUMMER_TOP_RE = re.compile(r"\b(?:camp-collar|linen|short-sleeve|seersucker)\b", re.IGNORECASE)
#: Young looks that read as costume from 45 on ("a pleated tennis skirt and knee socks" at 60).
_YOUTHFUL_GARMENT_RE = re.compile(
    r"\b(?:crop top|cropped|mini ?skirt|tennis skirt|knee socks|bralette|hot pants|"
    r"baby tee|bike short|pinafore|corset|bustier|vinyl|harness)\b", re.IGNORECASE)


def _garment_fits_place(garment: str, resolved: dict[str, str]) -> bool:
    """False for a robe away from home or swimwear away from water (1.5.0 round 4).
    A user-added place is not in the family table, so it fails open."""
    location = resolved.get("location") or ""
    if location not in _BUILTIN_LOCATIONS:
        return True
    if _SWIM_RE.search(garment) and location not in _WATERSIDE_PLACES:
        return False
    if _ROBE_RE.search(garment) and location not in _ROBE_PLACES:
        return False
    return True


def _garment_fits_season(garment: str, season: str | None) -> bool:
    """False for a warm-only garment in winter or a cold-only one in summer (1.5.0)."""
    if season == "winter":
        return not (WARM_ONLY_GARMENT_RE.search(garment)
                    or (BARE_TOP_RE.search(garment) and not LAYER_WORD_RE.search(garment)))
    if season == "summer":
        return not COLD_ONLY_GARMENT_RE.search(garment)
    return True


#: 1.5.0 round 4 compose helpers.
_LEAD_SPLIT_RE = re.compile(r"\s(?:over|with|under|and)\s|,", re.IGNORECASE)
_DENIMABLE_RE = re.compile(
    r"\b(?:jacket|shirt|overshirt|skirt|dress|shirtdress|vest|waistcoat|jumpsuit|overalls|"
    r"shorts|trousers|pinafore|shacket)\b", re.IGNORECASE)
#: Jackets that never come in denim ("a denim track jacket").
_NOT_DENIM_RE = re.compile(
    r"\b(?:track|training|puffer|fleece|windbreaker|anorak|parka|quilted|knit|down|coach|"
    r"shell|rain)\b", re.IGNORECASE)
#: A matching set wears a pattern top to bottom ("a striped lounge set").
_SET_LEAD_RE = re.compile(
    r"\b(?:set|tracksuit|co-ord|twinset|pyjamas?|pajamas?)\b", re.IGNORECASE)
_PLAIN_GARMENT_RE = re.compile(
    r"\b(?:plain|minimal detailing|solid|seersucker|tweed|brocade|jacquard|boucle|herringbone)\b",
    re.IGNORECASE)
#: Knitwear reads a stripe, an argyle or a knit-in geometric; "a gingham quarter-zip
#: lambswool sweater" and "a floral open-weave sweater" do not.
_KNIT_LEAD_RE = re.compile(
    r"\b(?:sweater|knit|knitted|lambswool|merino|cashmere|cable-knit|crochet|jumper|"
    r"cardigan|fleece|waffle|crewneck|roll-neck|turtleneck)\b", re.IGNORECASE)
_KNIT_PATTERNS: frozenset[str] = frozenset(
    ["solid", "subtle texture", "stripes", "argyle", "geometric"])
_DRESS_RE = re.compile(
    r"\b(?:dress(?! (?:shirt|shoes|socks|trousers|pants))|gown|ballgown|skirt|sundress|"
    r"pinafore|shirtdress)\b", re.IGNORECASE)
_MENSWEAR_SHOES: frozenset[str] = frozenset(
    ["oxfords", "derbies", "work boots", "hiking boots", "boat shoes"])


#: 1.5.0 round 4 (QA renders): one named hue on the lead garment spread to the WHOLE
#: outfit -- an ivory jacket over an ivory sweater, a rust suit with a rust shirt and tie.
#: The other garments now get their own colour: a TONAL palette uses its other hues
#: ("a rust shirt with olive trousers"), an ACCENT palette a contrasting neutral ("an
#: emerald shirt with stone trousers"). A matched suit or set keeps its own bottoms.
_TONAL_PALETTES: frozenset[str] = frozenset([
    "neutral tones", "earth tones", "grey tones", "navy and white", "blue and white",
    "olive and khaki", "burgundy and grey", "camel and cream", "white and cream",
    "forest green and cream", "chocolate and light blue", "rust and navy", "plum and grey"])
#: The two-colour palettes ARE their pair, so the second colour is simply the other one.
#: The multi-hue tonal palettes must also contrast in LIGHTNESS -- "an oatmeal crewneck
#: over a taupe shirt with beige corduroys" was as flat as one colour.
_PAIR_PALETTES: frozenset[str] = frozenset([
    "navy and white", "blue and white", "olive and khaki", "burgundy and grey",
    "camel and cream", "white and cream",
    "forest green and cream", "chocolate and light blue", "rust and navy", "plum and grey"])
_LIGHT_HUES: frozenset[str] = frozenset([
    "white", "crisp white", "cream", "ivory", "beige", "oatmeal", "stone-grey", "light blue",
    "powder-blue", "mint", "pale sage", "blush-pink", "lavender", "butter-yellow", "khaki",
    "tan", "heather-grey", "camel", "taupe"])
_DARK_CONTRAST: tuple[str, ...] = ("navy", "charcoal", "black", "dark olive", "chocolate-brown")
_BLUE_HUES: frozenset[str] = frozenset(
    ["navy", "light blue", "powder-blue", "cobalt-blue", "sapphire", "blue"])
_DENIM_RE = re.compile(r"\b(?:denim|jeans|chambray)\b", re.IGNORECASE)
_LIGHT_CONTRAST_TOPS: tuple[str, ...] = ("white", "cream", "light grey")
_LIGHT_CONTRAST_BOTTOMS: tuple[str, ...] = ("stone", "khaki", "light grey", "navy", "charcoal",
                                            "black")
_SEGMENT_RE = re.compile(r"(\s(?:over|under|with)\s)")
_SEGMENT_HEAD_RE = re.compile(r"\s(?:and)\s|,")
_TOP_NOUN_RE = re.compile(
    r"\b(?:shirt|tee|t-shirt|sweater|tank|top|blouse|hoodie|henley|polo|crewneck|turtleneck|"
    r"roll-neck|camisole|cami|cardigan|jumper|sweatshirt|bodysuit|base layer|long sleeve|"
    r"thermal|knit|vest|waistcoat|dress|shell|popover|overshirt)s?\b", re.IGNORECASE)
_BOTTOM_NOUN_RE = re.compile(
    r"\b(?:trousers|pants|chinos|shorts|skirt|joggers|leggings|cargos|corduroys|slacks|"
    r"flares|culottes)\b", re.IGNORECASE)
_MATCHED_LEAD_RE = re.compile(
    r"\b(?:suit|tuxedo|set|tracksuit|co-ord|jumpsuit|overalls|coveralls|boilersuit|"
    r"twinset|pyjamas?|pajamas?)\b", re.IGNORECASE)
_NO_RECOLOUR_RE = re.compile(r"\b(?:denim|jeans|matching|camo|camouflage)\b", re.IGNORECASE)
_LEADING_ARTICLE_SEG_RE = re.compile(r"^(?:a|an)\s+", re.IGNORECASE)


def _colour_the_rest(base: str, palette: str, hue: str, hues: list[str],
                     rng: random.Random) -> str:
    """Give the garments after the lead one their own colour (1.5.0 round 4)."""
    parts = _SEGMENT_RE.split(base)
    # A set's "with a long sleeve and wide trousers" names its own matching pieces.
    if len(parts) < 3 or _SET_LEAD_RE.search(parts[0]):
        return base
    matched = bool(_MATCHED_LEAD_RE.search(parts[0]))
    used = {hue}
    for i in range(2, len(parts), 2):
        seg = parts[i]
        head = _SEGMENT_HEAD_RE.split(seg, 1)[0]
        is_top, is_bottom = bool(_TOP_NOUN_RE.search(head)), bool(_BOTTOM_NOUN_RE.search(head))
        if not (is_top or is_bottom) or (is_bottom and not is_top and matched):
            continue
        if (COLOUR_WORD_RE.search(head) or PATTERN_WORD_RE.search(head)
                or _NO_RECOLOUR_RE.search(head)):
            continue
        options = [h for h in hues if h not in used] if palette in _TONAL_PALETTES else []
        if palette not in _PAIR_PALETTES:
            options = [h for h in options if (h in _LIGHT_HUES) != (hue in _LIGHT_HUES)]
        if not options:
            pool = (_DARK_CONTRAST if hue in _LIGHT_HUES
                    else _LIGHT_CONTRAST_TOPS if is_top else _LIGHT_CONTRAST_BOTTOMS)
            options = [c for c in pool if c not in used
                       and not (c in _BLUE_HUES and _DENIM_RE.search(base))]
        if not options:
            continue
        colour = rng.choice(options)
        used.add(colour)
        article = _LEADING_ARTICLE_SEG_RE.match(seg)
        parts[i] = (_an(f"{colour} {seg[article.end():]}") if article
                    else f"{colour} {seg}")
    return "".join(parts)


def _insert_after_hue(phrase: str, adjective: str, hue: str) -> str:
    """Place a pattern adjective after the palette hue, before the garment."""
    if hue and phrase.startswith(hue + " "):
        return f"{hue} {adjective} {phrase[len(hue) + 1:]}"
    return f"{adjective} {phrase}"


def _compose_outfit_clause(
    garment: str, resolved: dict[str, str], locked_clean: set[str],
    rng: random.Random | None = None,  # APPENDED (1.5.0): picks a palette's hue
    presentation: str | None = None,   # APPENDED (1.5.0): masculine hue subsets
    voiced: dict[str, str] | None = None,  # APPENDED (1.8.0): the words actually inserted
) -> str:
    """Compose the generated outfit with its palette, pattern and footwear (0.83.0).

    ``voiced`` (1.8.0), when a dict, receives the words this clause actually put in the
    outfit -- ``clothing_color`` -> the lead hue, ``clothing_pattern`` -> the adjective --
    so ``_apply_modifiers`` can decorate them in place. The field values ("jewel tones",
    "stripes") never appear in the outfit verbatim, which is why a colour or pattern
    modifier used to miss it.

    ``garment`` is a garment phrase from ``OUTFIT_DESCRIPTIONS`` — garments and fabrics
    only, no leading article. Returns the finished clause for the "wears ..." slot, e.g.
    ``"a jewel-toned satin slip gown with delicate straps, in strappy heels"``.

    **Mutates ``resolved``**: any axis suppressed by a guard is popped, so ``prompt_json``
    can never disagree with ``prompt_text`` again — that mismatch is the defect this
    whole phase exists to fix. An explicitly locked field is never popped.

    Order matters. The palette adjective is prefixed and the phrase articled *before* the
    pattern tail is appended, so ``_article_if_singular`` reads the garment's head noun
    ("gown") rather than the tail's ("print").

    Called only for an outfit the ENGINE generated. A supplied costume (cosplayer /
    archetype / user-typed) drops all three fields instead — that boundary is what keeps
    this change non-breaking for the whole roster.
    """
    def _wanted(field: str, guard_fired: bool) -> str | None:
        """The value to voice for ``field``, or ``None`` after suppressing it.

        **A lock beats a guard.** Everywhere else in this engine an explicit lock survives
        suppression, and here the alternative is not merely inconsistent — skipping the
        clause while leaving the locked value in ``resolved`` would put the JSON back in
        disagreement with the prose, which is the exact defect this phase removes. So a
        locked field is voiced even when the garment already states that axis (striped
        denim is a real fabric), and only an UNLOCKED value yields to the garment.
        """
        value = resolved.get(field)
        if field in locked_clean:
            return value if value and not _is_absent(value) else None
        if guard_fired:
            resolved.pop(field, None)
            return None
        return value if value and not _is_absent(value) else None

    phrase = LEADING_ARTICLE_RE.sub("", garment).strip() or garment

    # --- palette ------------------------------------------------------------------
    # 1.5.0 round 5: "a mixed-print waffle-knit thermal" / an ombre knit read as the
    # "weird sweater" of round 2 -- a knit lead takes no multi-colour palette, and since
    # 2.21.0 neither does leather or corduroy.
    colour = _wanted("clothing_color", bool(COLOUR_WORD_RE.search(phrase)) or (
        resolved.get("clothing_color") in ("mixed prints", "gradient ombre")
        and bool(_KNIT_LEAD_RE.search(_LEAD_SPLIT_RE.split(garment, 1)[0])
                 or PRINTLESS_LEAD_RE.search(_LEAD_SPLIT_RE.split(garment, 1)[0]))))
    colour_word, second_hue = "", ""
    if colour:
        hues = ((PALETTE_HUES_MASCULINE.get(colour) if presentation == "Masculine" else None)
                or PALETTE_HUES.get(colour))
        # 1.5.0 round 4: no blue lead beside denim ("a navy blazer ... selvedge denim"
        # rendered blue on blue on blue). Falls back to the whole list if nothing is left.
        if hues and _DENIM_RE.search(phrase):
            hues = [h for h in hues if h not in _BLUE_HUES] or hues
        adjective = (rng.choice(hues) if hues and rng is not None
                     else PALETTE_ADJECTIVES.get(colour))
        if adjective:
            if hues and rng is not None:
                phrase = _colour_the_rest(phrase, colour, adjective, hues, rng)
            phrase = f"{adjective} {phrase}"
            colour_word = adjective
            second_hue = next((h for h in hues or () if h != adjective), "")
            if voiced is not None:
                voiced["clothing_color"] = adjective
        else:                    # unmapped value: say nothing rather than guess
            resolved.pop("clothing_color", None)

    # --- pattern ------------------------------------------------------------------
    # 1.5.0 round 4: voiced as an adjective on the LEAD garment, after the hue ("a navy
    # striped linen shirt with chinos"); a tail landed on the last noun instead. The
    # guard reads the lead garment only: "pleated cotton trousers in denim" was the round
    # 3 case (a named fabric cannot also be denim), and a denim tee is not a garment.
    lead = _LEAD_SPLIT_RE.split(garment, 1)[0]
    drawn = resolved.get("clothing_pattern")
    fits = PATTERN_LEAD_RES.get(drawn or "")
    pattern = _wanted("clothing_pattern", bool(PATTERN_WORD_RE.search(phrase))
                      or (fits is not None and not fits.search(lead))
                      # One colour cannot be a colour block ("an all-white color-block hoodie").
                      or (drawn == "color block" and bool(colour_word) and not second_hue)
                      or bool(_PLAIN_GARMENT_RE.search(phrase))
                      or bool(_SET_LEAD_RE.search(lead))
                      or bool(PRINTLESS_LEAD_RE.search(lead))
                      or (bool(_KNIT_LEAD_RE.search(lead))
                          and resolved.get("clothing_pattern") not in _KNIT_PATTERNS) or (
        resolved.get("clothing_pattern") == "denim"
        and (bool(FABRIC_WORD_RE.search(lead)) or not _DENIMABLE_RE.search(lead)
             or bool(_NOT_DENIM_RE.search(lead)))))
    tail = ""
    if pattern:
        adjective = PATTERN_ADJECTIVES.get(pattern)
        if adjective:
            if pattern == "color block" and second_hue:
                pair = f"{colour_word}-and-{second_hue}".replace(" ", "-")
                phrase = pair + phrase[len(colour_word):]
                colour_word = pair
                if voiced is not None:
                    voiced["clothing_color"] = pair
            phrase = _insert_after_hue(phrase, adjective, colour_word)
            if voiced is not None:
                voiced["clothing_pattern"] = adjective
        elif adjective is None:   # a user-added pattern: the old tail, else say nothing
            tail = PATTERN_TAILS.get(pattern) or ""
            if not tail:
                resolved.pop("clothing_pattern", None)
        # A mapped-but-EMPTY adjective ("solid") is deliberate silence and the field
        # stays: "solid" is true of the garment, it just does not need saying.

    phrase = _article_if_singular(phrase) + tail

    # --- outerwear (1.5.0) ---------------------------------------------------------
    # No guard: _eligible_outerwear already forced the absent token wherever a coat
    # does not belong, and a lock still wins, as above.
    # The coat LEADS: "a trench coat over a pastel sweatshirt with shorts ...". Trailing
    # it after the garment's own "with <bottoms>" tail read as the shorts being under
    # the coat, and stacked a second "under" onto "a dress under a fitted blazer".
    coat = _wanted("outerwear", False)
    if coat:
        phrase = f"{_article_if_singular(coat)} over {phrase}"

    # --- legwear ------------------------------------------------------------------
    # Sits between the garment and the shoes because that is the order it is worn in,
    # and reads as "a pleated skirt ..., with opaque black tights, in ankle boots".
    # No guard is passed: _wearable_legwear has already forced the absent token for
    # any outfit that covers the leg, so by the time the clause is built there is
    # nothing left to suppress -- and a lock still wins, exactly as it does above.
    hose = _wanted("legwear", False)
    if hose:
        phrase += f", with {hose}"

    # --- footwear -----------------------------------------------------------------
    shoes = _wanted("footwear", bool(SHOE_RE.search(phrase)))
    # 1.5.0 round 4: "a one-shoulder chiffon gown ... in oxfords". The style's shoe list
    # serves its men's and women's garments alike, so a dress re-picks away from the
    # men's lace-ups, honouring every exclusion still live (season, place, style).
    if (shoes in _MENSWEAR_SHOES and "footwear" not in locked_clean and rng is not None
            and _DRESS_RE.search(garment) and not _LEG_COVER_RE.search(garment)):
        banned = _live_exclusions("footwear", resolved, presentation) | _MENSWEAR_SHOES
        style_shoes = FOOTWEAR_BY_STYLE.get(resolved.get("outfit_style") or "")
        options = sorted(f for f in (style_shoes or FIELD_DEFINITIONS["footwear"]["female_options"])
                         if f not in banned)
        if options:
            shoes = rng.choice(options)
            resolved["footwear"] = shoes
        else:
            resolved.pop("footwear", None)
            shoes = None
    if shoes:
        override = _FOOTWEAR_CLAUSES.get(shoes)
        phrase += f", {override}" if override else f", in {shoes}"

    return phrase


# ===========================================================================
# Output formatting
# ===========================================================================

#: 2.14.0: poses a creature must voice without something to hold. The first drew a
#: person hugging a whole rooster, the second put a bamboo pole in bamboo hands.
_CREATURE_POSE_VOICE = {
    "wrapping both arms around the body": "standing with folded arms",
    "holding both hands loosely clasped": "standing with the fingers laced together",
}


def _species_subject(species: dict, gender: str) -> str:
    """Return the lead noun for an Anthropomorphic / Feral creature subject.

    e.g. ``"anthropomorphic praying-mantis hybrid"`` or ``"monstrous dragon"``,
    optionally prefixed by a ``size`` ("towering …"). Falls back to the plain
    gender noun for the Subtle form (handled by the caller).
    """
    base = species.get("creature_of") or "creature"
    form = species.get("form", "")
    if form == _FORM_ANTHRO and species.get("anthro_subject"):
        # 2.4.0: a creature's own anthro lead noun, for bodies the model otherwise
        # draws whole beside a person (see data/creatures.py "anthro").
        noun = species["anthro_subject"]
    elif form == _FORM_ANTHRO and species.get("creature_class") in _BODY_DEFINED_CLASSES:
        # 2.4.0: "anthropomorphic skeleton hybrid" read as a human with skeleton
        # traits; a skeleton, ghost or golem is already person-shaped.
        noun = f"humanoid {base}"
    elif form == _FORM_ANTHRO:
        noun = f"anthropomorphic {base} hybrid"
    elif form == _FORM_FERAL:
        creature_class = species.get("creature_class", "")
        if base in PERSON_BODIED:  # no age is voiced here, and a fairy rendered as a child
            base = _words("adult", base, _GENDER_NOUN.get(gender, ""))
        noun = f"monstrous {base}" if creature_class in ("Monsters", "Aliens") else base
        if noun.endswith(" folk"):  # 2.15.0: "a sunflower folk" drew a bare person in petals
            noun = f"{noun[:-5]} creature"
    else:
        return _GENDER_NOUN.get(gender, "person")
    size = species.get("size")
    return f"{size} {noun}" if size else noun


#: Emphatic phrasing for ``facial_hair``. A bare "a mustache" is a short,
#: unembellished clause sitting next to a paragraph of richly adjective-laden
#: description everywhere else in the prompt -- the same under-rendering
#: class the tattoo sentence was pulled out on its own to fix (see the
#: Tattoos section in ``_format_prose``), just milder: the value already gets
#: its own clause, but with too little descriptive weight to compete for the
#: model's attention (measured: 0/4 sampled renders showed the requested
#: facial hair with the bare noun phrase). Falls back to ``_an(fh)`` for any
#: value not listed here, so a future field addition never crashes.
_FACIAL_HAIR_PHRASING: dict[str, str] = {
    "stubble": "visible stubble",
    "short beard": "a neatly trimmed short beard",
    "full beard": "a thick, full beard",
    "goatee": "a well-groomed goatee",
    "mustache": "a neatly groomed mustache",
    "van dyke": "a sharply trimmed van dyke beard",
    "soul patch": "a small soul patch",
    "mutton chops": "bold mutton chops",
    "five o'clock shadow": "a visible five o'clock shadow",
}


#: Framings that show the costume's back. Matched as substrings, because the sheet
#: nodes compose a distance in front of them ("full body shot, view from directly behind").
_BACK_VIEW_SHOTS = ("from slightly behind and to the side", "view from directly behind",
                    "from behind and slightly below", "from above and behind")


def _costume_from_behind(outfit: str, mask: str | None, shot: str,
                         cosplay_label: str | None) -> tuple[str, str | None]:
    """``outfit`` and ``mask`` as seen from behind, when the camera is behind.

    A costume is one free-text string, so a back view draws the chest emblem on the
    back unless the entry carries an opt-in ``costume_back`` (2.0.0; every node with a
    framing since 2.15.0, not only Turnaround). ``mask_back`` does the same for the mask:
    a mask text naming eye lenses turns the head round to show them. ``cosplay_label``
    is the entry's key or "key (franchise)". The swap replaces the front text only where it appears
    verbatim, so an alternate look or a downstream outfit is left alone. Prose only:
    the JSON keeps the front text, so a replay from another angle is right again.
    """
    if not (cosplay_label and any(view in shot for view in _BACK_VIEW_SHOTS)):
        return outfit, mask
    entry = (COSPLAYERS.get(cosplay_label)
             or COSPLAYERS.get(cosplay_label.rsplit(" (", 1)[0]) or {})
    back = entry.get("costume_back")
    for front in (entry.get("costume"), entry.get("unmasked_costume")):
        if front and back:
            outfit = outfit.replace(front, back)
    if mask and mask == entry.get("mask"):
        mask = entry.get("mask_back", mask)
    return outfit, mask


def _format_prose(
    resolved: dict[str, str], gender: str, cosplay_label: str | None = None,
    species: dict | None = None, hands_visible: bool = True,
    mask_text: str | None = None, anatomy_note: str | None = None,
    presentation: str | None = None,  # APPENDED (1.5.0 round 4)
    feet_visible: bool = True,        # APPENDED (1.7.0): see _FEET_OUT_OF_FRAME_SHOTS
    subject_only: bool = False,       # APPENDED (1.8.0): person + outfit, no pose/scene
    subject_override: str | None = None,  # APPENDED (2.1.0): see _SUBJECT_NOUN_KEY
    kept_cosmetics: "tuple[str, ...]" = (),  # APPENDED (2.4.0): see _BARE_FACE_KEEPS
) -> str:
    """Build a natural-language description from resolved field values.

    ``subject_only`` (1.8.0) is the ``subject_text`` output: everything except the
    mouth/smile, the pose/held-item sentence and the scene sentence -- the parts a
    larger graph that brings its own pose and scene would otherwise re-parse away.

    When ``cosplay_label`` is set, the prose is prefixed ``Cosplaying as <label>:`` --
    unless the subject is Feral, where the label is apposed instead (``<label>, a
    colossal sky bison with ...``); see the note at the return.
    When ``species`` carries anatomy slots, an Anthropomorphic / Feral form leads
    with the creature subject and weaves its features in; a Subtle form keeps the
    human subject and appends the creature features as accents.
    """
    r = resolved
    subj = _SUBJ.get(gender, "They")
    poss = _POSS.get(gender, "Their")
    has = "have" if gender == "Any" else "has"
    is_v = "are" if gender == "Any" else "is"
    wears = "wear" if gender == "Any" else "wears"
    bust_noun = "chest" if gender == "Male" else "bust"

    def g(field: str) -> str:
        """Value for ``field`` or '' when absent."""
        v = r.get(field, "")
        return "" if _is_absent(v) else v

    species = species or {}
    slots = species.get("slots") or {}
    form = species.get("form", "")
    species_lead = bool(slots) and form in (_FORM_ANTHRO, _FORM_FERAL)
    subject_noun = _species_subject(species, gender) if species_lead \
        else (subject_override or _GENDER_NOUN.get(gender, "person"))
    # Anatomy phrases in reading order, plus any extras keyed outside the canon.
    anatomy = [slots[s] for s in _SPECIES_SLOT_ORDER if slots.get(s)]
    anatomy += [v for k, v in slots.items() if k not in _SPECIES_SLOT_ORDER and v]

    sentences: list[str] = []

    # --- Demographics + body core --------------------------------------
    # A bare-adjective height leads the phrase instead of trailing it -- see
    # _PRENOMINAL_HEIGHTS. Popped here so the `core` list below cannot voice it twice.
    prenominal_height = g("height") if g("height") in _PRENOMINAL_HEIGHTS else ""
    lead_bits = [b for b in (prenominal_height,
                             f"{g('age')}-year-old" if g("age") else "",
                             g("ethnicity")) if b]
    lead_tail = _words(*lead_bits, subject_noun)
    # Both branches now pick the article from the text. The human branch used to
    # hardcode "A " to avoid disturbing existing output, which shipped "A Armenian
    # woman" (18 of 92 ethnicities start with a vowel, and they lead whenever age is
    # omitted) and "a 18-year-old". Prose-only: no RNG draw moves, so no seed drift,
    # and entry_hash covers the entry dict rather than the prose, so no gallery
    # image is invalidated by this.
    lead = f"{_a(lead_tail).capitalize()} {lead_tail}"
    # An adjectival scale phrase ("colossal and over thirty feet tall") cannot sit in the
    # "with" list: it read "a man with a stocky build and colossal and over thirty feet
    # tall", or "a man with colossal ..." once an encased giant kept only its scale
    # (1.5.1). It is an appositive instead. Every stock non-prenominal height is a noun
    # phrase ending in "height", so this only ever touches a scale override.
    scale_phrase = g("height") if (g("height") and not prenominal_height
                                   and not g("height").endswith("height")) else ""
    if scale_phrase:
        lead = f"{lead}, {scale_phrase}"
    core = []
    if g("body_type"):
        body_type = g("body_type")
        # 1.5.3: "A petite ... woman with a petite and slim build" said petite twice.
        if prenominal_height and body_type.startswith(f"{prenominal_height} and "):
            body_type = body_type[len(prenominal_height) + 5:]
        core.append(_an(body_type, "build"))
    if g("height") and not prenominal_height and not scale_phrase:
        core.append(g("height"))
    if g("skin_tone"):
        # Normally "{tone} skin" ("bronze skin"). A body-paint colour anchor may be a
        # free-text value that already ends in its own material noun ("dark blue
        # scaled-skin", "golden cheetah-fur") — don't double the noun in that case.
        tone = g("skin_tone")
        core.append(tone if re.search(r"\b(?:skin|fur|scales?|hide)$", tone) else f"{tone} skin")
    if scale_phrase and core:
        sentences.append(f"{lead}, with {_join(core)}")
    else:
        sentences.append(lead + (" with " + _join(core) if core else ""))

    # --- Creature anatomy ----------------------------------------------
    # Lead forms put the creature features right after the subject; the Subtle
    # form folds them in as accents on the otherwise-human description.
    if anatomy:
        connector = f"{subj} {has} " if species_lead else f"{subj} also {has} "
        if form == _FORM_SUBTLE and slots.get("head"):  # 2.15.0: the creature's accent
            connector = f"{subj} {is_v} part {species.get('creature_of') or 'creature'}, with "
            if anatomy[1:]:  # the accent has its own commas, so the limbs need a separate join
                anatomy = [f"{anatomy[0]}, plus {_join(anatomy[1:])}"]
        sentences.append(connector + _join(anatomy))

    # --- Physique + body proportions -----------------------------------
    # Drop the fitness word when it merely restates the body_type silhouette
    # (e.g. "athletic build ... athletic physique"); body_type already carries it.
    physique = g("fitness_level")
    if physique and physique == g("body_type"):
        physique = ""
    body_detail = []
    if g("shoulder_width"):
        body_detail.append(f"{g('shoulder_width')} shoulders")
    if g("bust"):
        body_detail.append(_an(g("bust"), bust_noun))
    if g("waist"):
        body_detail.append(_an(g("waist"), "waist"))
    if g("hips"):
        body_detail.append(f"{g('hips')} hips")
    if g("neck_length"):
        body_detail.append(
            (_MASCULINE_NECK_CLAUSES.get(g("neck_length")) if presentation == "Masculine"
             else None) or _an(g("neck_length"), "neck"))
    if g("posture"):
        body_detail.append(f"{g('posture')} posture")
    if physique:
        s = f"{subj} {has} {_an(physique, 'physique')}"
        if body_detail:
            s += " with " + _join(body_detail)
        sentences.append(s)
    elif body_detail:
        sentences.append(f"{subj} {has} " + _join(body_detail))

    # --- Face structure -------------------------------------------------
    face_struct = []
    if g("forehead"):
        face_struct.append(_OBJECT_TOKEN_CLAUSES.get(("forehead", g("forehead")))
                           or _an(g("forehead"), "forehead"))
    if g("cheekbones"):
        face_struct.append(f"{g('cheekbones')} cheekbones")
    if g("jawline"):
        face_struct.append(_an(g("jawline"), "jawline"))
    if g("chin"):
        face_struct.append(_an(g("chin"), "chin"))
    if g("face_shape"):
        s = f"{poss} face is {g('face_shape')}"
        if face_struct:
            s += " with " + _join(face_struct)
        sentences.append(s)
    elif face_struct:
        sentences.append(f"{poss} face has " + _join(face_struct))

    # --- Eyes / nose / lips / brows ------------------------------------
    features = []
    if g("eye_color") or g("eye_shape"):
        features.append(_eye_phrase(_words(g("eye_color"), g("eye_shape"))))
    if g("nose"):
        # "wide with flared nostrils" -> "a wide nose with flared nostrils", not "...nostrils nose".
        shape, sep, rest = g("nose").partition(" with ")
        features.append(_an(shape, "nose") + (sep + rest if sep else ""))
    if g("lips"):
        features.append(g("lips") + " lips")
    if g("eyebrows"):
        brows = g("eyebrows")
        features.append(brows if "brow" in brows else f"{brows} eyebrows")
    if g("smile_type") and not subject_only:  # the mouth is expression state
        # Mouth/smile state (kept coherent with expression by constraints.py). Named
        # smiles read as-is; the bare modifiers (asymmetric / broad / subtle dimpled)
        # qualify "smile"; "closed mouth" voices the no-smile state.
        smile = g("smile_type")
        if smile == "closed mouth":
            features.append("a closed mouth")
        elif smile in ("soft smile", "toothy grin"):
            features.append(_an(smile))
        else:
            features.append(_an(f"{smile} smile"))
    if features:
        sentences.append(f"{subj} {has} " + _join(features))

    # --- Face colour reinforcement (body-paint / exotic skin) ----------
    # The opening sentence anchors a non-human skin colour on the body only; the face
    # is otherwise described purely by colourless feature tokens, so t2i defaults it to
    # a human tone (the green-body / white-face bug). When skin_tone is a non-standard
    # colour AND the face is actually being described, restate the colour on the face so
    # the face region renders coloured too. A masked (covers_face) or creature-replaced
    # face has its Face-group fields popped before render, so face_struct/features are
    # empty there and this correctly does not fire (the head is the mask/creature).
    skin_color = g("skin_tone")
    if skin_color and skin_color not in _STANDARD_SKIN_TONES and (face_struct or features):
        face_color = (skin_color if re.search(r"\b(?:skin|fur|scales?|hide)$", skin_color)
                      else f"{skin_color} skin")
        sentences.append(f"{poss} face has the same {face_color}")

    # --- Hand colour reinforcement (body-paint / exotic skin) ----------
    # The same restatement as the face, for the hands: t2i renders bare hands (and
    # any nail polish) in a default human tone unless the body-paint colour is
    # restated there too -- the green-body / white-hands bug. Fires only when the
    # hands actually show as skin; gloves or a full shell hide them (their nails
    # were already dropped upstream), so neither hand colour nor nails are voiced
    # under a covering. Prose-only -- no RNG draws, so no randomization bias.
    if hands_visible and skin_color and skin_color not in _STANDARD_SKIN_TONES:
        hand_color = (skin_color if re.search(r"\b(?:skin|fur|scales?|hide)$", skin_color)
                      else f"{skin_color} skin")
        sentences.append(f"{poss} hands have the same {hand_color}")

    # --- Complexion / skin details -------------------------------------
    skin = []
    if g("complexion"):
        skin.append(_an(g("complexion"), "complexion"))
    if g("skin_details"):
        skin.append(_OBJECT_TOKEN_CLAUSES.get(("skin_details", g("skin_details")))
                    or g("skin_details"))
    if g("freckles_density") and "freckle" not in g("skin_details"):
        skin.append(f"{g('freckles_density')} freckles")
    if skin:
        sentences.append(f"{poss} skin shows " + _join(skin))

    # --- Tattoos --------------------------------------------------------
    # Its OWN sentence, deliberately, rather than another item on the end of the
    # clothing list. A marking appended to a long garment list is the failure that
    # made Judy Alvarez's face tattoo and the Kabuki Actor's kumadori fail to
    # render -- by the time the model reaches it, sixty tokens of clothing have
    # already claimed the pixels. It also has to stand apart from the skin sentence
    # above because that sentence is Face-group and disappears behind a mask, while
    # body ink does not.
    if g("tattoos"):
        placement = g("tattoo_placement")
        sentences.append(f"{subj} {has} {g('tattoos')}"
                         + (f" {placement}" if placement else ""))

    # --- Hair -----------------------------------------------------------
    # "bald" is a head state, not a hair description — voice it as its own
    # sentence ("his head is bald", never "his hair is bald"). The engine has
    # already dropped the other scalp-hair fields for a bald head.
    if g("hair_length") == "bald":
        sentences.append(f"{poss} head is bald")
    is_bald = g("hair_length") == "bald"
    if is_bald:
        hair_desc = ""
    elif g("hair_length") in _NOUN_HAIR_LENGTHS:
        # "gray-streaked dark hair" and "black with colored tips" cannot sit before the noun.
        color, _, tips = re.sub(r" hair$", "", g("hair_color")).partition(" with ")
        hair_desc = (_an(_words(g("hair_texture"), color, g("hair_length")))
                     + (f" with {tips}" if tips else ""))
    else:
        hair_desc = _words(g("hair_length"), g("hair_texture"), g("hair_color"))
    if hair_desc:
        s = f"{poss} hair is {hair_desc}"
        if g("hair_style"):
            s += f", {_hair_style_voice(g('hair_style'))}"
        sentences.append(s)
    elif g("hair_style") and not is_bald:
        sentences.append(f"{poss} hair is {_hair_style_voice(g('hair_style'))}")
    hair_extra = []
    if g("hair_part") and not is_bald:
        part = g("hair_part")
        hair_extra.append(_an(part, "" if "part" in part else "part"))
    if g("hair_highlights") and not is_bald:
        hl = g("hair_highlights")
        hair_extra.append(_OBJECT_TOKEN_CLAUSES.get(("hair_highlights", hl))
                          or (hl if "highlight" in hl else f"{hl} highlights"))
    # 2.15.0: a character whose own beard is described ("an enormous drooping red mustache")
    # must not also get the stock "a neatly groomed mustache".
    if g("facial_hair") and not re.search(r"\b(?:beard|mustache)", anatomy_note or ""):
        fh = g("facial_hair")
        hair_extra.append(_FACIAL_HAIR_PHRASING.get(fh, _an(fh)))
    if g("hair_accessory") and not is_bald:
        acc = g("hair_accessory")
        # "... in/over hair" values are placement phrases; voice them with the
        # possessive ("tied in her hair") so they don't read as a bare "tied in
        # hair" stacked against the hair sentence. Option values stay untouched
        # (they are locked by archetypes/cosplayers) -- render-layer only.
        acc = re.sub(r"\b(in|over) hair$", rf"\1 {poss.lower()} hair", acc)
        # Plural pieces ("decorative hair pins") read naturally bare; singular
        # pieces take an article.
        hair_extra.append(acc if acc.endswith("s") else _an(acc))
    if hair_extra:
        sentences.append(f"{subj} {has} " + _join(hair_extra))

    # --- Makeup (skipped entirely when bare-faced) ---------------------
    # (field, noun, stem) — append " noun" only when the value doesn't already
    # carry the category (stem), avoiding "ombre lip lip colour" / "… liner
    # eyeliner" style doubling.
    # 2.4.0: with no style (a man's bare-faced default), only the locked eye fields in
    # ``kept_cosmetics`` are voiced; the random rest stays hidden as before.
    style = g("makeup_style")
    kept = () if style else tuple(f for f in kept_cosmetics if g(f))
    if style or kept:
        makeup = [style] if style else []
        for field, noun, stem in (
            ("eye_makeup", "eyeshadow", "shadow"), ("eyeliner", "eyeliner", "liner"),
            ("lashes", "lashes", "lash"), ("lips_makeup", "lip colour", "lip"),
            ("blush", "blush", "blush"), ("eyebrow_makeup", "brows", "brow"),
            ("contour", "contour", "contour"), ("highlight", "highlighter", "highlight"),
            ("skin_finish", "finish", "finish"),
        ):
            val = g(field)
            if val and (style or field in kept):
                makeup.append(_OBJECT_TOKEN_CLAUSES.get((field, val))
                              or (val if stem in val else f"{val} {noun}"))
        sentences.append(f"{subj} {wears} " + _join(makeup))

    # --- Jewellery & nails ---------------------------------------------
    jewelry = []
    for field in ("earrings", "necklace", "other_jewelry", "rings", "bracelet", "piercings"):
        if g(field):
            # Singular pieces take an article ("a brooch", "a nose stud"); plural ones
            # ("pearl studs", "layered gold chains") stay bare, so the list agrees with
            # the watch below, which has always been articled.
            jewelry.append(
                (_MASCULINE_JEWELRY_CLAUSES.get(g(field)) if presentation == "Masculine"
                 else None) or _OBJECT_TOKEN_CLAUSES.get((field, g(field)))
                or _article_if_singular(g(field)))
    if g("watch_type"):
        watch = g("watch_type")
        jewelry.append(_an(watch, "" if "watch" in watch else "watch"))
    if g("nails"):
        jewelry.append(f"{g('nails')} nails" if "nail" not in g("nails") else g("nails"))
    if jewelry:
        sentences.append(f"{subj} {has} " + _join(_dedupe(jewelry)))

    # --- The head, for a masked character -------------------------------
    # BEFORE the clothing, and in its own sentence. Until 0.90.0 the mask was
    # comma-appended to the costume string, so it arrived as the last item of a
    # "He wears ..." garment list -- and the model rendered the garments and
    # ignored the head. Six entries were reported at once from a render review
    # (Silent Hill Nurse, The Ghoul, Figrin D'an, Ithorian, Larfleeze, Dexter
    # Jettster), each rendering as an ordinary person wearing a costume.
    #
    # Position is the fix, not wording: leading the description with the head
    # gives it its own weight instead of making it compete with five garments.
    # "has" rather than "wears" because a mask slot describes what the head IS
    # (an alien skull, a bandaged stump), not something worn on top of it.
    # --- Body anatomy, for an entry that states one ---------------------
    # Same position and the same reason as the mask sentence below: a count or an
    # unusual body plan buried in the "He wears ..." garment list does not carry the
    # render (measured on Dexter Jettster -- architecture.md, "Limb and part counts").
    # Body BEFORE head, which is how the two read together on an entry carrying both.
    # "has", not "wears": this is what the body IS, never something worn on it.
    if anatomy_note:
        sentences.append(f"{subj} {has} {anatomy_note}")

    if mask_text:
        sentences.append(f"{subj} {has} {mask_text}")

    # --- Clothing -------------------------------------------------------
    # outfit_description already includes shoes/colour/pattern, so the separate
    # footwear/colour/pattern fields are only voiced when there is no full outfit.
    clothing = []
    outfit = g("outfit_description")
    shoes = g("footwear")
    if outfit:
        # A framing that crops the feet has already had the footwear clause trimmed off
        # the outfit by generate_character (see _FEET_OUT_OF_FRAME_SHOTS).
        clothing.append(f"{subj} {wears} {outfit}")
    else:
        pattern_color = _words(g("clothing_color"), g("clothing_pattern"))
        if pattern_color:
            clothing.append(f"{subj} {wears} {pattern_color} clothing")
        if shoes and feet_visible:
            clothing.append(f"in {shoes}")
    if g("bag"):
        # 1.5.1: "a leather briefcase in black" rendered as a small top-handle purse on a
        # man (#00547); the shape word is what carries it. Voice only -- the option value
        # is unchanged, so saved workflows keep working.
        bag = _BAG_VOICE.get(g("bag"), g("bag"))
        clothing.append(f"carrying {_article_if_singular(bag)}")
    if g("accessories"):
        acc = g("accessories")
        clothing.append(f"accessorized with "
                        f"{_ACCESSORY_CLAUSES.get(acc) or _article_if_singular(acc)}")
    if clothing:
        sentences.append(", ".join(clothing))

    # --- Pose & held item ----------------------------------------------
    # held_item is a hidden, preset-only field (a cosplayer's signature prop);
    # voiced here as "holding <value>", folded into the pose sentence when present.
    # 2.0.0: the gaze closes the same sentence ("standing naturally, looking ...").
    pose = g("pose")
    if species_lead:
        pose = _CREATURE_POSE_VOICE.get(pose, pose)
    action = [p for p in (pose, g("held_item") and f"holding {g('held_item')}",
                          g("gaze")) if p]
    if action and not subject_only:
        sentences.append(f"{subj} {is_v} {', '.join(action)}")

    # --- Setting & shot -------------------------------------------------
    scene = []
    if g("expression"):
        expression = g("expression")
        if _EXPRESSION_NOUN_RE.search(expression) and not LEADING_ARTICLE_RE.match(expression):
            expression = _an(expression)
        scene.append(f"{poss} expression is {expression}")
    if g("location"):
        scene.append(f"set in {_location_clause(g('location'))}")
    if g("lighting"):
        # lighting encodes time-of-day (golden hour / moonlight / midday sun), so the
        # separate time_of_day field was removed to avoid contradictions; season stands.
        scene.append(f"under {g('lighting')}")
    if g("season"):
        scene.append(f"during {g('season')}")
    if g("shot_type"):
        # No article: shot_type values vary wildly ("close-up portrait",
        # "from slightly behind…", "shot through a doorway") and "a/an" + value
        # reads badly or doubles "shot".
        scene.append(f"the framing is {g('shot_type')}")
    if g("composition"):
        scene.append(f"composed with {g('composition')}")
    # Skip mood when it merely restates the expression (e.g. expression "confident"
    # + "confident mood"); expression is the face, mood the scene -- only redundant
    # when identical.
    if g("mood") and g("mood") != g("expression"):
        scene.append(f"with {_a(g('mood'))} {g('mood')} mood")
    if scene and not subject_only:
        sentences.append(_join(scene) if len(scene) > 1 else scene[0])

    # Capitalize each sentence's first letter (0.83.0). The join has always been a plain
    # ". " and relied on every sentence opening with a pronoun or possessive -- which held
    # only by luck. Each scene element after the first is a lowercase fragment ("set in",
    # "under", "during", "the framing is", "composed with", "with a ... mood"), so
    # whenever `expression` was absent the whole scene sentence rendered lowercase:
    #
    #     "He is standing with feet planted wide. set in a retro diner-style kitchen, ..."
    #
    # This is LATENT AND PRE-0.83.0 -- locking `expression` to "None" reproduces it in
    # every prior release. Suppressing `expression` under a full mask merely made it
    # common (~200 masked entries) instead of rare, and the preview pass caught it.
    # Fixed at the join so the whole CLASS is closed rather than the one instance: any
    # future field that opens a sentence is covered. Prose-only, no RNG, and a no-op for
    # every sentence that already began with a capital.
    text = ". ".join(
        (s[0].upper() + s[1:]) for s in (s.strip() for s in sentences) if s
    )
    text = (text + ".") if text else ""
    # A FERAL subject is not a person in a costume, so it does not get the cosplay
    # framing (0.95.0). "Cosplaying as Appa: a colossal sky bison ..." tells a t2i
    # model to render a human in a suit -- which is exactly the failure the feral path
    # exists to fix, and it fought the suppression on the way. The label still leads,
    # because the character name is the single most useful token in the prompt; it is
    # just apposed to the subject instead of framing it:
    #
    #     "Appa (Avatar: The Last Airbender), a colossal sky bison with ..."
    #
    # Derived from the species payload rather than a new parameter: `species` is
    # already here, both producers (the Cosplayer node's body_plan and the Creature
    # node's Feral form) emit the same payload, and a derived rule cannot drift out of
    # sync with the suppression it pairs with. `prompt_json` is untouched -- it keeps
    # recording `cosplay_of`, which is still the character this depicts, so the vault
    # round-trip and the label-stutter guard in _parse_archetype_json are unaffected.
    label_is_subject = species_lead and form == _FORM_FERAL
    if cosplay_label and text:
        if label_is_subject:
            return f"{cosplay_label}, {text[0].lower() + text[1:]}"
        return f"Cosplaying as {cosplay_label}: {text[0].lower() + text[1:]}"
    if cosplay_label:
        return f"{cosplay_label}." if label_is_subject else f"Cosplaying as {cosplay_label}."
    return text


def group_fields(field_values: dict[str, str]) -> "OrderedDict[str, dict[str, str]]":
    """Nest ``{field: value}`` by group, in canonical group order.

    Control fields and absent sentinels (``"None"`` / ``"Random"``) are dropped.
    Shared by the JSON formatter and the archetype node so both emit the same
    shape.
    """
    grouped: "OrderedDict[str, dict[str, str]]" = OrderedDict(
        (group, {}) for group in _GROUP_ORDER
    )
    for field_name, value in field_values.items():
        if field_name in _CONTROL_FIELDS or value in ("None", "Random"):
            continue
        group = FIELD_DEFINITIONS.get(field_name, {}).get("group", "Other")
        grouped.setdefault(group, {})[field_name] = value
    return OrderedDict((group, fields) for group, fields in grouped.items() if fields)


def _as_dict(value: Any) -> dict:
    """Return ``value`` if it is a dict, else an empty dict."""
    return value if isinstance(value, dict) else {}


def _load_document(raw: str) -> dict:
    """Parse a preset JSON string into a dict; ``{}`` on empty/malformed input."""
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        _LOG.warning("Ignoring malformed preset JSON during merge.")
        return {}
    return data if isinstance(data, dict) else {}


def _document_fields(document: dict) -> set[str]:
    """Every field name a preset document sets across its group sub-dicts."""
    fields: set[str] = set()
    for key, value in document.items():
        if key in ("_meta", _MODIFIERS_DOC_KEY) or not isinstance(value, dict):
            continue
        fields.update(name for name, val in value.items() if isinstance(val, str))
    return fields


def merge_preset_documents(upstream_json: str, own_json: str) -> str:
    """Merge two preset JSON documents, with ``own`` (downstream) winning.

    Lets the preset nodes chain: an upstream preset's ``character_json`` is merged
    *under* this node's own output, so wiring ``Archetype -> Cosplayer ->
    IdentityForge`` keeps both connected. A node set to ``"None"`` emits ``"{}"``,
    which here passes the upstream through unchanged. On overlap the downstream
    (own) document wins, field by field, including ``_meta`` keys. ``_meta`` is
    emitted first and groups follow :data:`_GROUP_ORDER` for readable output.

    Either input may be empty, ``"{}"`` or malformed; the result is always a
    valid JSON object string.

    **"Own wins" has to hold for the reserved ``_meta`` keys too, not just fields.**
    A plain key-by-key merge honours it only for keys the downstream node actually
    writes, and two classes of key escaped that:

    * :data:`_COSTUME_META_KEYS` describe the *worn costume*, and the Cosplayer node
      writes ``covers_face`` / ``covers_body`` / ``covers_hair`` unconditionally
      (even when false) precisely so a downstream node overrides an upstream one --
      but ``mask`` and ``size_scale`` were only written when present, so they
      survived. Chaining Cosplayer "Iron Man" -> Cosplayer "Hermione Granger"
      correctly reset ``covers_face`` to false and still rendered "She has a
      faceplate with narrow glowing eye slits" over the Hogwarts uniform; via
      Godzilla it also leaked ``size_scale: giant`` and its authored ``height``.
      The Archetype / Creature / Modifier nodes write *none* of the five, so
      Cosplayer -> Archetype leaked all of them at once -- a ballerina in a tutu
      with Iron Man's faceplate, no face, no hair and no jewellery.
    * ``_meta.variants`` carries a per-gender archetype's two look blocks, and
      :func:`generate_character` folds the matching one in *after* the merged locks,
      so it beat everything downstream of it. Archetype "Battle Bard" -> Cosplayer
      "Hermione Granger" merged the Hogwarts uniform correctly into ``Clothing`` and
      then rendered the Bard's velvet doublet, speakeasy, string lights and cheerful
      mood over it, still labelled "Cosplaying as Hermione Granger". 34 archetypes
      carry variants.

    Both are fixed here rather than downstream because this is where the precedence
    contract lives -- and fixing it here covers every node pairing at once, including
    hand-authored documents, instead of patching each emitter. The rule for the
    costume keys is that a document supplying its own ``outfit_description`` replaces
    the *look*, so the upstream's costume-derived state is stale; the rule for
    variants is plain field-level precedence.
    """
    upstream = _load_document(upstream_json)
    own = _load_document(own_json)
    if not own:  # this node is inactive ("None") -> pass the upstream through
        return json.dumps(upstream, indent=2) if upstream else "{}"
    if not upstream:
        return json.dumps(own, indent=2)

    merged: "OrderedDict[str, Any]" = OrderedDict()
    own_meta = _as_dict(own.get("_meta"))
    meta = {**_as_dict(upstream.get("_meta")), **own_meta}
    own_fields = _document_fields(own)

    # The downstream document supplies its own costume, so the upstream's
    # costume-derived flags no longer describe anything that is being worn.
    #
    # A FERAL document counts as "its own costume" even though it emits no
    # ``outfit_description`` (0.95.0): it replaces the whole body, so an upstream
    # mask/scale is exactly as stale. Without this, Cosplayer "Iron Man" -> Cosplayer
    # "Toothless" rendered "He has a faceplate with narrow glowing eye slits" on the
    # dragon, and Godzilla -> Toothless leaked ``size_scale: giant``. Same leak class
    # as the 0.92.0 finding this block was written for, through the one door that did
    # not exist yet.
    own_is_feral = own_meta.get("form") == _FORM_FERAL and bool(own.get(_SPECIES_GROUP))
    dropped_scale = False
    if "outfit_description" in own_fields or own_is_feral:
        for key in _COSTUME_META_KEYS:
            if key not in own_meta and key in meta:
                del meta[key]
                dropped_scale = dropped_scale or key == "size_scale"

    # A ``size_scale`` entry always ships with an authored ``scale_prose`` locked into
    # ``height`` (validator-enforced), so dropping the tier has to drop that phrase
    # too -- otherwise the scene stops being narrowed for a giant while the lead
    # sentence still calls the character "colossal and hundreds of feet tall".
    stale_height = dropped_scale and "height" not in own_fields

    # Field-level precedence for an upstream archetype's variant look blocks: a
    # variant may only fill fields the downstream document leaves open.
    variants = meta.get("variants")
    if "variants" not in own_meta and isinstance(variants, dict) and own_fields:
        pruned = {
            variant_gender: {
                field: value for field, value in look.items()
                if field not in own_fields
            }
            for variant_gender, look in variants.items()
            if isinstance(look, dict)
        }
        pruned = {g: look for g, look in pruned.items() if look}
        if pruned:
            meta["variants"] = pruned
        else:
            del meta["variants"]

    if meta:
        merged["_meta"] = OrderedDict(meta)
    # Canonical groups first, then any unexpected extras; own fields win on overlap.
    keys = [k for k in _GROUP_ORDER if k in upstream or k in own]
    keys += [
        k for k in (*upstream, *own)
        if k != "_meta" and k not in _GROUP_ORDER and k not in keys
    ]
    height_group = FIELD_DEFINITIONS.get("height", {}).get("group", "Body")
    for key in keys:
        section = {**_as_dict(upstream.get(key)), **_as_dict(own.get(key))}
        if stale_height and key == height_group:
            section.pop("height", None)
        if section:
            merged[key] = section
    return json.dumps(merged, indent=2)


def _format_json(
    resolved: dict[str, str], gender: str, hair_color_scope: str, wardrobe: str,
    cosplay_label: str | None = None, species: dict | None = None,
    # APPENDED, not inserted -- generate_character calls this positionally, the same
    # rule the engine entry point documents for its own signature.
    covers_face: bool = False, covers_body: bool = False, covers_hair: bool = False,
    mask_text: str | None = None, anatomy_note: str | None = None, size_scale: str = "",
    omitted: "list[str] | None" = None,
    subject_noun: str | None = None,
    covers_skin: bool = False,
) -> str:
    """Build a JSON document: ``_meta`` plus fields nested by group.

    The seed is intentionally excluded — it is run-control noise, not part of
    the character description. A connected creature's ``Species & Anatomy`` group
    is re-emitted (in canonical order) alongside its identifying ``_meta``.

    **The document has to be self-describing, because the vault round-trips it.**
    ``prompt_json`` is exactly what Vault Save writes to disk, and Vault Load feeds it
    straight back into ``archetype_json`` — the node's stated promise being that "a
    single saved document captures the whole character regardless of how the graph was
    wired". It did not. Two omissions compounded:

    * The concealment state (``covers_face`` / ``covers_body`` / ``covers_hair`` /
      ``mask`` / ``size_scale``) lived only on the Cosplayer node's document, never on
      this one. So recall restored Iron Man's costume but not the *reasons* it hid
      anything: the faceplate sentence vanished and a full randomized face, hair and
      makeup were generated under the armour, with a stray ethnicity and skin tone on
      a fully-encased character.
    * :func:`group_fields` strips ``"None"``, which is precisely the token the
      Cosplayer builder injects to suppress a field. She-Hulk's ``ethnicity: "None"``
      therefore did not survive, and a randomized ethnicity reappeared under the body
      paint — the exact failure 0.78.0 added that suppression to fix.

    Both are recorded here, so recall needs no changes on the load side:
    :func:`_parse_archetype_json` already reads the five costume keys, and now reads
    ``omitted`` as well. ``omitted`` lists only *explicitly locked* absences, never a
    field that merely randomized to nothing, so a plain run records an empty list and
    is unchanged.
    """
    species = species or {}
    slots = species.get("slots") or {}

    meta: "OrderedDict[str, Any]" = OrderedDict()
    if cosplay_label:
        meta["cosplay_of"] = cosplay_label
    if slots:
        # ``size`` belongs with them: it prefixes the subject noun ("A towering lion"),
        # so leaving it out recalled a towering creature as a plain one.
        for key in ("creature_of", "creature_class", "form", "size", "anthro_subject"):
            if species.get(key):
                meta[key] = species[key]
        # The suppression lists travel with the form, for the same reason the five
        # costume keys above do: without them the document is not self-describing and
        # recall re-randomizes everything the species replaced. Measured before the fix
        # -- a saved feral lion recalled as "A 45-year-old Kenyan lion ... with brown
        # skin ... sloped shoulders, a slightly defined chest, a narrow waist". That is
        # 0.92.0 finding #4 again, left open on the species path because the Cosplayer
        # node was the only producer audited then; the Creature node round-trips too.
        # ``omitted`` cannot stand in: it records *explicitly locked* absences, and a
        # suppressed field is dropped outright, so it never appears there.
        # _parse_archetype_json already reads both keys, so recall needs no change.
        for key in ("suppress_groups", "suppress_fields"):
            if species.get(key):
                meta[key] = sorted(species[key])
    meta["gender"] = gender
    meta["hair_color_scope"] = hair_color_scope
    meta["wardrobe"] = wardrobe
    # Only emitted when actually in play, so an ordinary character's document is
    # byte-identical to previous releases.
    if covers_face:
        meta["covers_face"] = True
    if covers_body:
        meta["covers_body"] = True
    if covers_hair:
        meta["covers_hair"] = True
    if covers_skin:
        meta["covers_skin"] = True
    if mask_text:
        meta["mask"] = mask_text
    if anatomy_note:
        meta["anatomy_note"] = anatomy_note
    if subject_noun:
        meta["subject"] = subject_noun
    if size_scale:
        meta["size_scale"] = size_scale
    if omitted:
        meta["omitted"] = sorted(omitted)

    grouped = group_fields(resolved)
    if slots:
        anatomy: "OrderedDict[str, str]" = OrderedDict(
            (s, slots[s]) for s in _SPECIES_SLOT_ORDER if slots.get(s)
        )
        for slot, value in slots.items():  # any extras keyed outside the canon
            if slot not in anatomy and value:
                anatomy[slot] = value
        grouped[_SPECIES_GROUP] = anatomy

    document: "OrderedDict[str, Any]" = OrderedDict()
    document["_meta"] = meta
    # Re-order so the (manually added) species group lands in canonical position.
    for group in _GROUP_ORDER:
        if group in grouped:
            document[group] = grouped[group]
    for group, fields in grouped.items():
        if group not in document:
            document[group] = fields
    return json.dumps(document, indent=2)


def _apply_modifiers(
    resolved: dict[str, str], modifiers: dict[str, str] | None,
    voiced: dict[str, str] | None = None,  # APPENDED (1.8.0): see _compose_outfit_clause
) -> None:
    """Prepend style descriptors onto ``resolved`` values, in place.

    ``modifiers`` keys are either a field name (applies to that field only) or a
    group header (applies to every field in the group). A field key wins over a
    group key for the same field. Only *present* values are decorated — absent /
    ``"None"`` / suppressed fields are left untouched so a modifier styles an
    element without forcing one to appear.

    Goes through :func:`_prepend_descriptor` so an article-led value keeps its
    article in front: a costume reads "a gothic black dress" by convention, and a
    blind prepend produced "wears weathered a gothic black dress". Values with a
    plural / mass head ("robes", "plate armor") just take the descriptor in front.

    ``clothing_color`` / ``clothing_pattern`` are palette and pattern *names*; the
    outfit holds the hue ("emerald") or adjective ("striped") the composer chose from
    them. ``voiced`` carries that word, and a modifier keyed on the field itself is
    applied in front of its first whole-word occurrence ("a faded emerald ..."). A
    group-key modifier already decorates the whole outfit, so it is left alone.
    """
    if not modifiers:
        return
    for field in list(resolved):
        value = resolved[field]  # live, not a snapshot: a copy inside the outfit may have changed
        if _is_absent(value):
            continue
        descriptor = modifiers.get(field)
        if descriptor is None:
            group = FIELD_DEFINITIONS.get(field, {}).get("group")
            descriptor = modifiers.get(group) if group else None
        if descriptor:
            resolved[field] = _prepend_descriptor(value, descriptor)
            outfit = resolved.get("outfit_description") or ""
            word = (voiced or {}).get(field)
            if word and outfit and modifiers.get(field) is not None:
                hit = re.search(
                    rf"(?:\b(?:an?)\s+)?(?<![\w-]){re.escape(word)}(?![\w-])", outfit)
                if hit:
                    new = f"{descriptor} {word}"
                    if hit.group(0) != word:  # an article preceded it: re-article
                        new = _an(new)
                    resolved["outfit_description"] = (
                        outfit[:hit.start()] + new + outfit[hit.end():])
            if field in _VERBATIM_OUTFIT_FIELDS and outfit:
                # The last whole-phrase occurrence: the composer appends these after
                # the garment, and garments name no footwear or legwear.
                hits = list(re.finditer(rf"(?<![\w-]){re.escape(value)}(?![\w-])", outfit))
                if hits:
                    start, end = hits[-1].span()
                    resolved["outfit_description"] = (
                        outfit[:start] + resolved[field] + outfit[end:])


@overload
def generate_character(
    seed: int,
    gender: str,
    locked: dict[str, str],
    hair_color_scope: str = "Natural only",
    wardrobe: str = "Match gender",
    accessory_density: str = "Balanced",
    location_setting: str = "Any indoor/outdoor",
    cosplay_label: str | None = None,
    covers_face: bool = False,
    covers_body: bool = False,
    covers_hair: bool = False,
    modifiers: dict[str, str] | None = None,
    species: dict | None = None,
    gender_variants: dict[str, dict[str, str]] | None = None,
    size_scale: str = _SIZE_SCALE_AUTO,
    character_scale: str = "",
    *,
    widget_locked: frozenset[str] | None = None,
    mask_text: str | None = None,
    anatomy_note: str | None = None,
    subject_noun: str | None = None,
    with_subject: Literal[False] = False,
    covers_skin: bool = False,
) -> tuple[str, str]: ...


@overload
def generate_character(
    seed: int,
    gender: str,
    locked: dict[str, str],
    hair_color_scope: str = "Natural only",
    wardrobe: str = "Match gender",
    accessory_density: str = "Balanced",
    location_setting: str = "Any indoor/outdoor",
    cosplay_label: str | None = None,
    covers_face: bool = False,
    covers_body: bool = False,
    covers_hair: bool = False,
    modifiers: dict[str, str] | None = None,
    species: dict | None = None,
    gender_variants: dict[str, dict[str, str]] | None = None,
    size_scale: str = _SIZE_SCALE_AUTO,
    character_scale: str = "",
    *,
    widget_locked: frozenset[str] | None = None,
    mask_text: str | None = None,
    anatomy_note: str | None = None,
    subject_noun: str | None = None,
    with_subject: Literal[True],
    covers_skin: bool = False,
) -> tuple[str, str, str]: ...


@overload
def generate_character(
    seed: int,
    gender: str,
    locked: dict[str, str],
    hair_color_scope: str = "Natural only",
    wardrobe: str = "Match gender",
    accessory_density: str = "Balanced",
    location_setting: str = "Any indoor/outdoor",
    cosplay_label: str | None = None,
    covers_face: bool = False,
    covers_body: bool = False,
    covers_hair: bool = False,
    modifiers: dict[str, str] | None = None,
    species: dict | None = None,
    gender_variants: dict[str, dict[str, str]] | None = None,
    size_scale: str = _SIZE_SCALE_AUTO,
    character_scale: str = "",
    *,
    widget_locked: frozenset[str] | None = None,
    mask_text: str | None = None,
    anatomy_note: str | None = None,
    subject_noun: str | None = None,
    with_subject: bool,
    covers_skin: bool = False,
) -> tuple[str, str] | tuple[str, str, str]: ...


def generate_character(
    seed: int,
    gender: str,
    locked: dict[str, str],
    hair_color_scope: str = "Natural only",
    wardrobe: str = "Match gender",
    accessory_density: str = "Balanced",
    location_setting: str = "Any indoor/outdoor",
    cosplay_label: str | None = None,
    covers_face: bool = False,
    covers_body: bool = False,
    covers_hair: bool = False,
    modifiers: dict[str, str] | None = None,
    species: dict | None = None,
    gender_variants: dict[str, dict[str, str]] | None = None,
    size_scale: str = _SIZE_SCALE_AUTO,
    character_scale: str = "",
    # Keyword-only from here (1.7.0). `execute` passes the parameters above
    # positionally, so one inserted mid-signature silently shifted every argument
    # after it -- it put a string into `gender_variants` and crashed on `.get`.
    # Add new parameters after the `*`, where position cannot matter.
    *,
    widget_locked: frozenset[str] | None = None,
    mask_text: str | None = None,
    anatomy_note: str | None = None,
    subject_noun: str | None = None,
    with_subject: bool = False,  # APPENDED (1.8.0): also return the subject-only prose
    covers_skin: bool = False,   # APPENDED (2.18.0): hide skin_tone/ethnicity on full-covered masked suits
) -> tuple[str, str] | tuple[str, str, str]:
    """Engine entry point. Returns ``(prose, json_output)``, or
    ``(prose, json_output, subject)`` when ``with_subject`` is true.

    ``subject`` is the person and outfit only -- no pose, held item, expression, mouth
    or scene -- built from the same resolved fields with no extra RNG draws, so the
    other two outputs are identical either way.

    ``locked`` maps field_name → chosen value for every user-locked field
    (control fields excluded). A locked ``outfit_description`` is honoured as a
    costume, overriding the generated outfit (used by costume archetypes).

    ``cosplay_label`` (e.g. ``"2B (NieR: Automata)"``), when set by a connected
    Cosplayer node, prefixes the prose and is recorded in the JSON ``_meta``.

    ``covers_face`` (set by a full-mask cosplayer) drops the randomized face,
    hair and makeup so only the costume's mask/helmet is described.

    ``covers_body`` (set by a full hard-suit / armour / robot / exoskeleton
    cosplayer) drops the randomized Jewelry & Nails group so no necklace, ring or
    nail polish renders on top of the shell. When a character is both ``covers_face``
    and a full shell it is entirely encased, so the leaking Body ``skin_tone`` is
    dropped too (no bare skin shows under the armour/droid plating).

    ``covers_hair`` (set by a hooded / cowled / lekku cosplayer whose face still
    shows) drops only the randomized Hair group, so no "Her hair is ..." line
    contradicts the head covering while the face is still described.

    ``widget_locked`` names the fields whose **widget on this node** the user moved off
    ``"Random"``. It is deliberately narrower than ``locked``: see
    :data:`_CONCEALED_FACE_GROUPS` for why the concealment blocks need to tell a user's
    own choice apart from a wired preset's authored look. ``None`` (the default) means
    "no widget locks", so every caller that does not pass it is unaffected.

    ``modifiers`` (set by a connected Modifier node) maps a field name or group
    header to a descriptor that is prepended to the matching resolved value(s),
    e.g. ``{"footwear": "sci-fi"}`` → "sci-fi white sneakers".

    ``species`` (set by a connected Creature node) carries non-human anatomy: a
    ``slots`` map of ``{slot: prose}``, a ``form`` token and ``suppress_groups`` /
    ``suppress_fields`` lists. The suppressed human fields are dropped (a creature
    head hides the face/hair, a creature integument hides the skin) and the slots
    are woven into both outputs by the species-aware formatters.

    ``gender_variants`` (set by a per-gender archetype) maps ``"Female"`` /
    ``"Male"`` to a look block; once the gender is settled the matching block is
    folded into the locks, so one archetype selection yields a coherent male or
    female look (e.g. a housewife dress vs a suburban-dad sweater-vest).

    ``size_scale`` is a MANUAL-ONLY override. ``"Auto"`` (the default) leaves scale
    unstated and is never chosen by the randomizer, so the control cannot bias any
    distribution. Any other tier replaces the ``height`` value with a hand-authored
    scale phrase, letting a perfectly ordinary randomized person be rendered
    towering or doll-sized. A cosplayer's own ``size_scale`` wins, so selecting a
    tier cannot shrink a canonically giant character.

    ``character_scale`` is a wired Cosplayer entry's own ``size_scale`` tier. It does
    not set the height (the Cosplayer node already locked its authored ``scale_prose``
    into that slot); it tells the engine which scale is in play so the framing,
    location and build stay coherent with it.
    """
    rng = random.Random(seed)
    widget_locked = widget_locked or frozenset()
    # "None" locks the *absent* state (optional fields only); keep it. Only
    # "Random" means "engine, choose". ``outfit_description`` is hidden but may
    # be supplied as a costume override, so it is allowed through.
    locked_clean = {
        name: value
        for name, value in locked.items()
        if name in FIELD_DEFINITIONS
        and name not in _CONTROL_FIELDS
        and value != "Random"
        and (name not in _HIDDEN_FIELDS or name in _PRESET_HIDDEN_FIELDS)
    }
    # Manual size-scale override. Replaces `height` outright rather than prepending,
    # so the lead sentence reads "with a slim build, towering and hulking, easily
    # twelve feet tall, and fair skin" instead of stacking two contradictory height
    # words. Free text survives the gender gate because `height`'s two pools are
    # identical (`_gender_permits` short-circuits) -- the same route the Cosplayer
    # node's `scale_prose` and the body-paint skin anchor already take.
    #
    # PRECEDENCE: the widget wins, including over a wired character's own scale.
    # That is the node's rule everywhere else ("explicit non-Random widgets still
    # override" a preset), and a user who deliberately picks a tier expects it to
    # apply. The alternative -- silently ignoring the tier whenever a cosplayer is
    # connected -- looks like a broken control. `Auto` is never picked by the
    # randomizer, so this whole path is inert unless a human chooses a tier.
    if size_scale != _SIZE_SCALE_AUTO:
        phrase = _SIZE_SCALE_PHRASES.get(size_scale)
        if phrase:
            locked_clean["height"] = phrase
        else:
            _LOG.warning("Unknown size_scale %r; ignoring. Expected 'Auto' or "
                         "one of: %s.", size_scale, ", ".join(_SIZE_SCALE_PHRASES))

    # Which scale, if any, the scene has to be able to show. Empty for ordinary
    # output, so every pool below is untouched unless a scale is genuinely in play.
    scale_class = _scale_class(
        size_scale if size_scale != _SIZE_SCALE_AUTO else "", character_scale
    )
    scale_scene = locked_clean.get("height") in _SCALE_SCENES
    if scale_scene:
        scale_class = ("colossus" if scale_class == "giant" else
                       "inch" if locked_clean["height"] == _SIZE_SCALE_PHRASES["tiny"] else "doll")

    # A Feral subject has no upright two-armed body, so the arm/hip/chin gestures are
    # unperformable (see FERAL_POSES). One derivation for both producers: a
    # Creature node on the Feral form and a Cosplayer entry with body_plan "feral"
    # both arrive here as the same species payload, so neither needs its own flag.
    # Requires slots -- ``form`` alone, with no anatomy, describes nothing.
    is_feral = bool((species or {}).get("slots")) and (species or {}).get("form") == _FORM_FERAL

    # "Any" gender resolves to a concrete man or woman per seed so the person is
    # coherent: the gender gate and randomizer below then draw from a single
    # gender's pools (no beard on a bust, no "they/them" mix). An anatomically
    # gender-specific *lock* (a beard, a feminine bust) decides the gender so the
    # explicit choice is honored; otherwise it is an unbiased 50/50 coin-flip. The
    # deliberate full-mix "anything goes" mode -- both pools unioned, neutral
    # pronouns -- is preserved only when the user also sets wardrobe to "Any".
    if gender == "Any" and wardrobe != "Any":
        gender = _gender_from_locks(locked_clean) or rng.choice(["Female", "Male"])

    # A per-gender-variant archetype ships two look blocks; now that the gender is
    # settled, fold the matching block into the locks (the variant's look wins). This
    # lets one archetype selection render either a coherent male or female look. When
    # the gender is the neutral "Any" (the wardrobe="Any" escape hatch), coin-flip a
    # block so the outfit still reads coherent rather than half-mixed.
    if gender_variants:
        variant = gender_variants.get(gender)
        if variant is None and gender_variants:
            variant = gender_variants[rng.choice(sorted(gender_variants))]
        for name, value in (variant or {}).items():
            if (
                name in FIELD_DEFINITIONS
                and name not in _CONTROL_FIELDS
                and value != "Random"
                and (name not in _HIDDEN_FIELDS or name in _PRESET_HIDDEN_FIELDS)
            ):
                locked_clean[name] = value

    # 2.0.0: the `looking` poses became the `gaze` field. A workflow, vault character or
    # preset that locked one as a pose keeps it, as a gaze, instead of re-rolling.
    if locked_clean.get("pose") in _GAZE_VALUES:
        locked_clean.setdefault("gaze", locked_clean.pop("pose"))

    # The gender gate must hold for *injected* locks too. An archetype emits
    # look-defining fields (incl. facial_hair) and its own gender; when the
    # downstream gender widget overrides that gender, a value that is invalid for
    # the new gender — e.g. a male archetype's beard on a forced-Female character —
    # would otherwise be kept verbatim, bypassing the randomizer's gender pools and
    # the JS widget filter. Drop such values so the field re-randomizes within the
    # correct gender pool. "None" (an explicit omit) is gender-neutral and stays.
    for name, value in list(locked_clean.items()):
        if value == "None":
            continue
        field_def = FIELD_DEFINITIONS[name]
        if _gender_permits(field_def, gender, value):
            continue
        # A cosmetic field (makeup) that a preset explicitly locked is anatomically
        # gender-neutral; keep it when it's a real option for *some* gender so a
        # styled look (e.g. drag glam on a forced-Male subject) survives intact.
        if field_def.get("group") in _GENDER_FLEXIBLE_GROUPS and _gender_permits(
            field_def, "Any", value
        ):
            continue
        del locked_clean[name]
        _LOG.info("'%s=%s' is not valid for gender '%s'; re-randomizing "
                  "within the %s pool.", name, value, gender, gender)

    # Wardrobe presentation gates the masculine-default trims: a man reads Masculine
    # under "Match gender", but a Feminine/"Any" wardrobe keeps feminine-coded
    # jewellery/nails available so a deliberately femme male look still works.
    # Computed BEFORE the fill since 1.5.0, because the fill itself now leans on it
    # (masculine absence rates and hair family weights).
    presentation = _presentation_mode(gender, wardrobe)
    resolved = _randomize_fields(
        locked_clean, gender, hair_color_scope, accessory_density, location_setting, rng,
        covers_face=covers_face, covers_body=covers_body, covers_hair=covers_hair,
        scale_class=scale_class, feral=is_feral, presentation=presentation,
    )
    warnings = _apply_constraints(
        resolved, gender, set(locked_clean), rng, presentation, scale_class
    )
    for message in warnings:
        _LOG.info("%s", message)
    # 1.5.0 round 4: a LOCKED coat (or any rule) that moves an indoor scene outdoors after
    # the indoor requirement blanked the season left it blank outdoors -- 72 of 100 locked
    # winter coats voiced no season, so the garment was never dressed for the weather.
    if ("season" not in locked_clean and _is_absent(resolved.get("season"))
            and resolved.get("location") in OUTDOOR_LOCATIONS):
        banned = _live_exclusions("season", resolved, presentation)
        seasons = [v for v in FIELD_DEFINITIONS["season"]["female_options"] if v not in banned]
        if seasons:
            resolved["season"] = rng.choice(seasons)
            for message in _apply_constraints(resolved, gender, set(locked_clean), rng,
                                              presentation, scale_class):
                _LOG.info("%s", message)
    _cap_adornments(resolved, set(locked_clean), presentation)

    # A costume override (outfit_description supplied by an archetype/cosplayer)
    # is already a complete outfit, so the separately-randomized garment fields
    # (outfit_style, footwear, colour, pattern) would only add noise — and
    # sometimes contradiction ("barefoot" beside heeled boots) — to the JSON.
    # Drop them when a costume is set; the prose already omits them in that case.
    # When no costume is supplied, generate one from the random outfit_style.
    framed_shoes = ""  # the costume branch below sets it; a generated outfit reads it later
    generated_outfit = False  # 2.0.0: only a generated outfit's length words are trimmed
    voiced: dict[str, str] = {}  # colour/pattern words the composed outfit actually holds
    if _is_absent(resolved.get("outfit_description")):
        # 0.83.0: the generated outfit is a GARMENT phrase, so the palette, pattern and
        # footwear compose onto it instead of being drawn and thrown away. Mutates
        # `resolved`, popping any axis a guard suppressed, so the JSON matches the prose.
        # 2.0.0: the garment's {slot} words draw from their own stream (see the helper).
        garment = _resolve_outfit_description(resolved, gender, wardrobe, rng,
                                              random.Random(f"{seed}:garment-slots"))
        generated_outfit = True
        if garment and _beast_below_waist(species):
            garment = _upper_garments(garment)
            if "footwear" not in locked_clean:
                resolved.pop("footwear", None)
            if "legwear" not in locked_clean:
                resolved["legwear"] = "no visible legwear"
        # Three-step, and the order is forced. `legwear` gates on the garment, and
        # the composed clause then VOICES legwear -- so it has to be drawn between
        # picking the garment and composing around it. Parking the raw garment in
        # `resolved` first is what lets the deferred draw see it.
        resolved["outfit_description"] = garment or ""
        if not garment:
            # No garment (outfit_style set to None): the random palette, pattern and
            # shoes would describe nothing, and voiced "earth tones houndstooth
            # clothing, in flats". Only a field the user LOCKED is still voiced.
            for field in ("clothing_color", "clothing_pattern", "footwear"):
                if field not in locked_clean:
                    resolved.pop(field, None)
        _resolve_deferred_fields(resolved, gender, accessory_density, rng,
                                 generated_outfit=bool(garment),
                                 presentation=presentation, locked=set(locked_clean))
        if not garment:
            # 1.5.1 (maintainer): None says nothing about clothing at all. A carried bag, a
            # cap or glasses with no garment beside them read as "wearing nothing but"
            # ("Carrying a leather backpack, accessorized with a flat cap" drew a bare
            # chest, #00525/#00542). Absent tokens, not pops, so a vault replay keeps them
            # dropped. A lock is still voiced.
            for field, absent in (("bag", "no bag"), ("accessories", "no accessories"),
                                  ("legwear", "no visible legwear")):
                if field in resolved and field not in locked_clean:
                    resolved[field] = absent
        resolved["outfit_description"] = (
            _compose_outfit_clause(garment, resolved, set(locked_clean), rng, presentation,
                                   voiced)
            if garment else garment
        )
    else:
        # A replay (Turnaround, Vault Load) hands back a generated outfit as this costume,
        # its footwear clause included; the framing trim below still needs the shoes.
        framed_shoes = resolved.get("footwear") or ""
        for field in ("outfit_style", "footwear", "clothing_color", "clothing_pattern"):
            resolved.pop(field, None)
        # A preset costume is already a finished outfit string, so the deferred
        # fields can gate on it directly. legwear is suppressed for costumes further
        # down (_COSTUME_SUPPRESSED_EXTRAS); tattoo_placement still resolves, because
        # ink under a costume is coherent.
        _resolve_deferred_fields(resolved, gender, accessory_density, rng,
                                 presentation=presentation, locked=set(locked_clean))

    # The outfit is final, so the pose can see it; the gaze then sees the pose.
    _draw_pose_and_gaze(resolved, gender, covers_face, covers_body, covers_hair,
                        scale_class, rng, is_feral, presentation,
                        FERAL_POSES if _has_legs(species) else LEGLESS_FERAL_POSES,
                        not _beast_below_waist(species))

    # Gloved/gauntleted hands hide the fingers, so a randomized fingernail polish or
    # ring would render on top of the glove (the reported bug). Force the finger
    # fields absent when the resolved outfit covers the hands -- unless they expose
    # the fingers ("fingerless") or the user explicitly locked the field. A power
    # ring worn over the glove (Green Lantern, Sinestro) is written into the costume
    # prose itself, not the ``rings`` field, so it survives this suppression.
    # ``other_jewelry`` now holds only body pieces (anklet, arm cuff, body chain, …),
    # none of which sit on the fingers, so gloves only suppress nails + the dedicated
    # rings field.
    outfit_text = resolved.get("outfit_description") or ""

    # An outfit that already includes headwear can't stack a second hat from the
    # randomized ``accessories`` field ("a top hat … accessorized with wide brim
    # sun hat"). Drop a hat-valued draw when the outfit reads as headwear — this
    # covers cosplayer costumes, archetype outfits and random outfits alike, and
    # costs no RNG. Non-hat accessories still show; a user lock is respected.
    if (_HAT_RE.search(outfit_text)
            and resolved.get("accessories") in _HAT_ACCESSORY_VALUES
            and "accessories" not in locked_clean):
        resolved.pop("accessories", None)

    # The same rule, generalized to every other worn item the costume can already name
    # (0.83.0). See ``WORN_ITEM_RES``: a costume that spells out a pendant, earrings, a
    # ring, a bangle, a brooch or a bag must not have a second one bolted on by the
    # randomizer. Costs no RNG (the field is dropped after the fill) and respects an
    # explicit lock, so a user who deliberately locks a necklace still gets it. Only the
    # NAMED field is dropped — this is not the 0.66.0 group-level question.
    for field, pattern in WORN_ITEM_RES.items():
        if (field in resolved
                and field not in locked_clean
                and not _is_absent(resolved.get(field))
                and pattern.search(outfit_text)):
            resolved.pop(field, None)

    # A provided costume (archetype / cosplayer / a user-typed outfit) is a complete,
    # intentional look, so the engine should not bolt a random accessory *extra* onto
    # it — a designer tote or wristwatch on a samurai, a scrunchie or sunglasses on a
    # knight (anachronistic or just noise). When an outfit_description was locked, drop
    # the random bag / watch / hair accessory / accessory unless the look explicitly set
    # one (an authored scarf, flower crown or hair comb survives). A plain no-costume run
    # has no locked outfit, so a random modern person still gets them. No RNG; respects
    # explicit locks. (The hat-stacking rule above still guards plain runs whose auto
    # outfit rolls headwear; jewellery stays, governed by the full-shell rule below.)
    if "outfit_description" in locked_clean:
        for field in _COSTUME_SUPPRESSED_EXTRAS:
            if field not in locked_clean:
                resolved.pop(field, None)
        # 1.5.0: a coat the user LOCKED onto a costume is voiced, so the JSON never
        # carries a coat the prose does not show (and that hides tattoo placements).
        coat = resolved.get("outerwear")
        # A recalled 1.5.0 vault save already carries "a trench coat over ..." in its
        # composed outfit text, so only voice a coat the text does not already name.
        if "outerwear" in locked_clean and coat and not _is_absent(coat) \
                and resolved.get("outfit_description") \
                and coat.lower() not in resolved["outfit_description"].lower():
            resolved["outfit_description"] = (
                f"{_article_if_singular(coat)} over {resolved['outfit_description']}")

    # Gloved/gauntleted hands hide the fingers, so a randomized fingernail polish or ring
    # would render on top of the glove (the reported bug). Two sources: the resolved
    # outfit text, and -- since 0.83.0, when gloves joined the pool -- the `accessories`
    # field. ``_FINGERLESS_RE`` opts out: fingerless gloves expose the fingers, so
    # nails/rings should still show. A power ring worn OVER the glove (Green Lantern,
    # Sinestro) is written into the costume prose, not the ``rings`` field, so it survives.
    # ``other_jewelry`` holds only body pieces (anklet, arm cuff, body chain, ...), none of
    # which sit on the fingers, so gloves suppress nails + the dedicated rings field only.
    #
    # Deliberately placed AFTER the costume-extras suppression above: a locked costume
    # drops the random `accessories` draw entirely, and suppressing nails for a glove that
    # was itself just dropped would be over-suppression from a value that never renders.
    _fit_extras_to_garment(resolved, set(locked_clean))
    if ((_GLOVE_RE.search(outfit_text) and not _FINGERLESS_RE.search(outfit_text))
            or resolved.get("accessories") in _GLOVE_ACCESSORY_VALUES):
        for field in ("nails", "rings"):
            if field not in locked_clean:
                resolved.pop(field, None)

    # 1.5.3: a lower-face mask hides the mouth (see _LOWER_FACE_COVER_RE). Value-
    # independent, so a plain pop replays identically. Only a WIDGET lock survives, the
    # same rule as the covers_face block below: the mask hides the face.
    if _LOWER_FACE_COVER_RE.search(outfit_text):
        for field in _LOWER_FACE_HIDDEN_FIELDS:
            if field not in widget_locked:
                resolved.pop(field, None)

    # A species `hands` slot REPLACES the human hand, so the human `nails` field is
    # describing anatomy the subject does not have: every one of the 249 creatures
    # fills `hands` ("small black-clawed hands", "broad hoof-tipped forelimbs",
    # "sucker-lined tentacles"), and `nails` could still draw "He has square nails"
    # over the claws. The same slot reaches a Cosplayer entry carrying
    # ``body_plan: "feral"``, so a named beast is covered too.
    #
    # `nails` only -- not `rings`. A ring is a WORN item and a clawed or taloned hand
    # can wear one (and several roster entries do); a fingernail is a claim about the
    # hand itself, which is exactly what the slot has just overwritten. Two entries
    # name human-like hands (`raccoon`, `android`); neither wants a manicure either.
    #
    # No RNG moves -- the field was already drawn and is dropped after the fill, the
    # same shape as the glove rule above -- so nothing biases. An explicit lock wins,
    # as everywhere else.
    hands_replaced = bool(species and (species.get("slots") or {}).get("hands"))
    if hands_replaced and "nails" not in locked_clean:
        resolved.pop("nails", None)

    # A full hard shell -- robot / droid / powered armour / full plate / exoskeleton
    # -- leaves no bare skin for worn jewellery or nails, so a randomized necklace,
    # ring or polish would only render on top of the shell. Drop the whole Jewelry &
    # Nails group when the costume reads as full coverage (or the cosplayer set the
    # ``covers_body`` flag for a case the prose doesn't spell out). Auto-detection
    # here also covers full-plate archetypes (Holy Paladin, Human Knight). Explicit
    # user locks are respected, as with the glove rule above.
    full_shell = covers_body or bool(_FULL_COVER_RE.search(outfit_text))
    if full_shell:
        for field in list(resolved):
            if ((FIELD_DEFINITIONS.get(field, {}).get("group") in _CONCEALED_BODY_GROUPS
                    or field in _CONCEALED_BODY_FIELDS)
                    and field not in locked_clean):
                resolved.pop(field, None)

    # A character that is BOTH fully masked and a full hard shell is entirely
    # encased: a randomized human skin_tone would render as a stray patch of bare
    # skin under the armour/droid plating (Iron Man, 2-1B). covers_face already drops
    # the Face/Makeup skin fields; only the Body-group skin_tone leaks, so drop it
    # here. ethnicity (Demographics) joins it: with no visible skin or face left,
    # mentioning it only risks nudging the render toward a human trait that has
    # nothing to attach to. An explicit user lock on either field is respected.
    # 1.5.1: the randomized build/age/proportions go too -- see _ENCASED_HIDDEN_FIELDS.
    if covers_face and full_shell:
        for field in _ENCASED_HIDDEN_FIELDS:
            if field not in locked_clean:
                resolved.pop(field, None)
    elif covers_face and covers_skin:
        for field in _SKIN_HIDDEN_FIELDS:
            if field not in locked_clean:
                resolved.pop(field, None)

    # A studio / solid backdrop wants clean, even studio light — a scene-specific
    # value ("neon-lit street", "dappled forest canopy") on a green screen reads
    # wrong and defeats the easy-masking intent. When the resolved location is a
    # backdrop and lighting was not explicitly locked, neutralize it. Scope is kept
    # to lighting (the one strong scene-tell); an explicit lighting lock still wins.
    if (resolved.get("location") in STUDIO_BACKDROPS
            and "lighting" not in locked_clean
            and not _is_absent(resolved.get("lighting"))):
        resolved["lighting"] = "soft studio three-point lighting"

    # A full mask / helmet hides the face: drop the now-irrelevant face, hair and
    # makeup fields so neither prose nor JSON describes a face that contradicts
    # the costume. Done after constraints so nothing downstream expects them.
    #
    # 0.84.0: a WIDGET lock wins. Deliberately `widget_locked`, not `locked_clean` --
    # see _CONCEALED_FACE_GROUPS for the eight entries that measurement caught.
    if covers_face:
        for field in list(resolved):
            if ((FIELD_DEFINITIONS.get(field, {}).get("group") in _CONCEALED_FACE_GROUPS
                    or field in _CONCEALED_FACE_FIELDS)
                    and field not in widget_locked):
                resolved.pop(field, None)
        # 0.83.0: a facial expression behind a moulded head. Separate block because
        # `expression` is in Setting & Shot and so cannot be reached by group -- but the
        # same widget-lock rule (0.84.0). See _CONCEALED_FACE_SOFT_FIELDS.
        for field in _CONCEALED_FACE_SOFT_FIELDS:
            if field not in widget_locked:
                resolved.pop(field, None)

    # A hood / cowl / lekku covers only the scalp while the face shows: drop the Hair
    # group so no randomized hair contradicts the covering, but keep Face and Makeup.
    # (A character with both covers_face and covers_hair has its hair dropped by the
    # covers_face block above already; this just handles the face-visible case.)
    # Widget locks win here for the same reason, and on the same evidence.
    if covers_hair:
        for field in list(resolved):
            if (FIELD_DEFINITIONS.get(field, {}).get("group") in _CONCEALED_HAIR_GROUPS
                    and field not in widget_locked):
                resolved.pop(field, None)

    # A "bald" hair_length (locked or randomly drawn from the male pool) is
    # scalp-only: drop the randomized scalp-hair fields so no "bald wavy auburn
    # hair, high ponytail" contradiction renders. An explicitly locked scalp
    # field survives with the usual locked-wins semantics (like constraints).
    # facial_hair is untouched either way (bald + beard is natural).
    if resolved.get("hair_length") == "bald":
        for field in _BALD_SCALP_FIELDS:
            if field not in locked_clean:
                resolved.pop(field, None)

    # A creature form suppresses the human fields it replaces — generalizing the
    # covers_face mechanism. The two unions naturally: a masked cosplayer + an
    # integument-only creature drop both the face and the skin.
    if species:
        suppress_groups = set(species.get("suppress_groups", []))
        suppress_fields = set(species.get("suppress_fields", []))
        if suppress_groups or suppress_fields:
            for field in list(resolved):
                if (FIELD_DEFINITIONS.get(field, {}).get("group") in suppress_groups
                        or field in suppress_fields):
                    resolved.pop(field, None)

    # Style modifiers: prepend a descriptor to the surviving values. Applied last so
    # it decorates exactly what prose and JSON will show (and never an item that was
    # pruned above). Both outputs read from the same modified ``resolved``.
    _apply_modifiers(resolved, modifiers, voiced)
    # The same modifiers can tilt the whole species group (e.g. "Species & Anatomy:
    # bioluminescent"); a per-slot key wins over the group key if a future Modifier
    # node exposes slot names.
    if species and species.get("slots") and modifiers:
        group_descriptor = modifiers.get(_SPECIES_GROUP)
        for slot, value in list(species["slots"].items()):
            descriptor = modifiers.get(slot) or group_descriptor
            if descriptor and value:
                species["slots"][slot] = f"{descriptor} {value}"

    # Restate the body-paint / exotic skin colour on the hands too (see
    # _format_prose), but only when the hands show as bare skin -- gloves or a
    # full shell hide them, and their nails were already dropped above.
    hands_covered = full_shell or bool(
        _GLOVE_RE.search(outfit_text) and not _FINGERLESS_RE.search(outfit_text)
    ) or resolved.get("accessories") in _GLOVE_ACCESSORY_VALUES
    shot_distance = (resolved.get("shot_type") or "").split(",")[0].strip()
    feet_visible = ("footwear" in (widget_locked or ())
                    or shot_distance not in _FEET_OUT_OF_FRAME_SHOTS)
    prose_fields = resolved
    outfit = resolved.get("outfit_description") or ""
    shoes = resolved.get("footwear") or framed_shoes
    if not feet_visible and outfit and shoes:
        # The composer appends the footwear clause last; drop only that exact tail. On a
        # copy: the JSON keeps it, so a full-body replay of this character has the shoes.
        for raw, clause in [*_FOOTWEAR_CLAUSES.items(), (shoes, f"in {shoes}")]:
            if shoes.endswith(raw) and outfit.endswith(f", {clause}"):
                prose_fields = {**resolved,
                                "outfit_description": outfit[: -len(f", {clause}")]}
                break
    hose = resolved.get("legwear")
    if (hose and not _is_absent(hose) and "legwear" not in (widget_locked or ())
            and shot_distance in _LEGS_OUT_OF_FRAME_SHOTS):
        # 1.10.0: the same trim for the composer's ", with <legwear>" clause (a Modifier
        # descriptor may prefix the value, hence the [^,]*). Generated outfits only: a
        # costume never carries the clause, because legwear is suppressed for costumes.
        trimmed = re.sub(rf", with [^,]*{re.escape(hose)}(?=,|$)", "",
                         prose_fields.get("outfit_description") or "", count=1)
        prose_fields = {**prose_fields, "outfit_description": trimmed}
    if generated_outfit and shot_distance in _LEGS_OUT_OF_FRAME_SHOTS:
        # 2.0.0: a skirt length the frame cannot show is dropped from the prose too.
        trimmed = _LENGTH_WORD_RE.sub("", prose_fields.get("outfit_description") or "")
        prose_fields = {**prose_fields, "outfit_description": trimmed}
    seen, seen_mask = _costume_from_behind(
        outfit, mask_text, resolved.get("shot_type") or "", cosplay_label)
    if seen != outfit:
        prose_fields = {**prose_fields, "outfit_description": seen}
    kept_cosmetics = tuple(f for f in _BARE_FACE_KEEPS if f in locked_clean)
    opener, prose_subject = "", subject_noun
    scale_shots = _SCALE_SHOWING_SHOTS if scale_class == "colossus" else _TINY_SCENE_SHOTS
    if scale_scene and not is_feral and resolved.get("shot_type") in scale_shots:
        # Prose only, and only what was drawn at random: a locked eye colour is still said.
        prose_fields = {k: v for k, v in prose_fields.items() if k in locked_clean
                        or FIELD_DEFINITIONS.get(k, {}).get("group") not in _SCALE_HIDDEN_GROUPS}
        giant = "colossal " + ("giantess" if gender == "Female" else "giant")
        if scale_class == "colossus":
            prose_subject = subject_noun or giant
        opener = _scale_opener(
            locked_clean["height"], resolved, gender, giant,
            creature=(subject_noun or "creature") if covers_body else "") + ". "
    elif scale_class == "giant" and prose_fields.get("height"):
        town = SCALE_PLACES.get(scale_place(resolved.get("location") or ""), {}).get("town")
        if town:
            prose_fields = {**prose_fields, "height": _STOCK_SCENERY_RE.sub(
                f"the tiny houses of {_an(town)} all around", prose_fields["height"])}
    prose = opener + _format_prose(prose_fields, gender, cosplay_label, species,
                          hands_visible=not hands_covered, mask_text=seen_mask,
                          anatomy_note=anatomy_note, presentation=presentation,
                          subject_override=prose_subject,
                          feet_visible=feet_visible, kept_cosmetics=kept_cosmetics)
    # Fields a preset or a widget deliberately locked ABSENT. They are stripped from
    # the group output (``group_fields`` drops "None"), so without recording them the
    # document cannot round-trip through the vault -- a recalled She-Hulk grew a
    # randomized ethnicity back under her body paint. Only explicit locks qualify; a
    # field that merely randomized to nothing is not a decision worth restoring.
    omitted = sorted(name for name, value in locked_clean.items() if value == "None")
    json_output = _format_json(
        resolved, gender, hair_color_scope, wardrobe, cosplay_label, species,
        covers_face=covers_face, covers_body=covers_body, covers_hair=covers_hair,
        mask_text=mask_text,
        anatomy_note=anatomy_note,
        subject_noun=subject_noun,
        # The tier actually in force: the widget overrides a wired character's own,
        # which is the precedence _scale_class applies a few lines above.
        size_scale=(size_scale if size_scale != _SIZE_SCALE_AUTO else character_scale),
        omitted=omitted,
        covers_skin=covers_skin,
    )
    if with_subject:
        # `resolved`, not `prose_fields`: the framing is scene, so the subject keeps
        # the full outfit including footwear.
        subject = _format_prose(resolved, gender, cosplay_label, species,
                                hands_visible=not hands_covered, mask_text=mask_text,
                                anatomy_note=anatomy_note, presentation=presentation,
                                subject_override=subject_noun,
                                feet_visible=True, subject_only=True,
                                kept_cosmetics=kept_cosmetics)
        return prose, json_output, subject
    return prose, json_output


def resolve_locked_fields(
    field_values: dict[str, str],
    archetype_locked: dict[str, str],
    set_all: str = _SET_ALL_OFF,
) -> dict[str, str]:
    """Combine a wired character's locks with the per-field widget choices.

    ``archetype_locked`` holds the concrete field values supplied by a connected
    Archetype/Cosplayer node (its signature look / physique). ``field_values``
    maps each randomizable field to its widget value (``"Random"`` / a concrete
    value / ``"None"``).

    With ``set_all == _SET_ALL_NONE`` every field left on ``"Random"`` is omitted
    (set to ``"None"``) *unless* the wired character supplied it — so a cosplayer's
    iconic hair/eyes survive the reset while the random-person noise is stripped.
    Explicit widget choices (a concrete value or ``"None"``) always win, matching
    the per-field behaviour when the reset is ``"Off"``.
    """
    locked = dict(archetype_locked)
    for field_name in FIELD_DEFINITIONS:
        if field_name in _HIDDEN_FIELDS or field_name in _CONTROL_FIELDS:
            continue
        value = field_values.get(field_name, "Random")
        if (value == "Random" and set_all == _SET_ALL_NONE
                and field_name not in archetype_locked):
            value = "None"
        if value == "None":
            locked[field_name] = "None"  # explicit omit, overrides any archetype value
        elif value != "Random":
            locked[field_name] = value
    return locked


def _parse_archetype_json(raw: str) -> dict[str, Any]:
    """Parse an optional archetype JSON string into a field→value dict.

    Accepts either a flat ``{field: value}`` mapping or the grouped document
    produced by :class:`IdentityForge` / the archetype node (``_meta`` plus
    per-group sub-dicts). Reserved metadata keys may hold nested dictionaries
    (species, variants, modifiers), while field values are strings.
    Returns ``{}`` on empty or malformed input.
    """
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        _LOG.warning("Ignoring malformed archetype_json input.")
        return {}
    if not isinstance(data, dict):
        return {}

    flat: dict[str, Any] = {}
    for key, value in data.items():
        if key == "_meta":
            meta = value if isinstance(value, dict) else {}
            # `gender` is the one control a preset may set: the widget's "Any"
            # is an explicit defer-to-the-preset sentinel, and `execute` reads it
            # back out of the parsed document by name.
            #
            # `hair_color_scope` was copied here too until 0.91.1 and never
            # arrived: `execute` builds `archetype_locked` with `name not in
            # _CONTROL_FIELDS`, which drops it before the engine sees it (measured:
            # an upstream "Full spectrum" left 0/200 seeds with a fantasy shade).
            # It is deliberately NOT wired up. The scope widget has no defer
            # sentinel -- its default "Natural only" is indistinguishable from a
            # deliberate user choice -- and the main node writes the resolved scope
            # into its own prompt_json `_meta`, which is exactly what the vault
            # stores, so honouring it would make every recalled character silently
            # override the user's widget. Adding it back needs an explicit
            # "Auto (preset)" option on the widget first.
            if isinstance(meta.get("gender"), str):
                flat["gender"] = meta["gender"]
            # Wardrobe / hair_color_scope are control fields, not body fields, so
            # they travel only in _meta. They are surfaced under reserved keys so
            # execute can defer to them when the downstream widget is explicitly
            # set to _AUTO_PRESET — the widget default must never silently override
            # a saved character's own choice (the 0.91.1 trap). The locked-field
            # loops skip them because the keys are not real field names.
            if isinstance(meta.get("wardrobe"), str) and meta["wardrobe"] not in ("", _AUTO_PRESET):
                flat[_WARDROBE_KEY] = meta["wardrobe"]
            if isinstance(meta.get("hair_color_scope"), str) and meta["hair_color_scope"] not in ("", _AUTO_PRESET):
                flat[_HAIR_COLOR_SCOPE_KEY] = meta["hair_color_scope"]
            # Per-gender variant look blocks from a merged archetype. Kept under a
            # reserved key (not real fields) so the locked-field loops never treat
            # them as locks; applied in generate_character after the gender is fixed.
            variants = meta.get("variants")
            if isinstance(variants, dict):
                clean = {
                    g: {k: v for k, v in look.items() if isinstance(v, str)}
                    for g, look in variants.items()
                    if g in ("Female", "Male") and isinstance(look, dict)
                }
                if clean:
                    flat[_VARIANTS_KEY] = clean
            # A cosplay preset names its character; surface a display label under
            # a reserved key (not a real field, so the locked-field loops ignore
            # it) for the prose prefix / JSON _meta.
            cosplay_of = meta.get("cosplay_of")
            if isinstance(cosplay_of, str) and cosplay_of:
                franchise = meta.get("franchise")
                # A key disambiguated *by its franchise* already carries it
                # ("Red (Pokemon)", "Zero (Code Geass)"), so appending again
                # stuttered -- "Cosplaying as Red (Pokemon) (Pokemon)". 29 shipped
                # entries did this. Prose-only, no RNG draw, no seed drift.
                flat[_COSPLAY_LABEL_KEY] = (
                    f"{cosplay_of} ({franchise})"
                    if isinstance(franchise, str) and franchise
                    and not _name_already_carries_franchise(cosplay_of, franchise)
                    else cosplay_of
                )
            if meta.get("covers_face"):
                flat[_COVERS_FACE_KEY] = "1"
            # Gated on ``covers_face`` on purpose. The mask describes a HEAD that is
            # hidden; voicing it on a face-visible character renders a helmet over a
            # perfectly good face. merge_preset_documents now drops a stale mask at
            # the source, so this is defence in depth -- but it is the half that also
            # covers a hand-authored document, and the cost is one boolean.
            head = meta.get("mask")
            if meta.get("covers_face") and isinstance(head, str) and head:
                flat[_MASK_KEY] = head
            noun = meta.get("subject")
            if isinstance(noun, str) and noun:
                flat[_SUBJECT_NOUN_KEY] = noun
            # NOT gated on covers_face: an anatomy note describes the body, not the
            # head, and every entry it exists for is face-visible. See
            # :data:`_ANATOMY_NOTE_KEY`.
            note = meta.get("anatomy_note")
            if isinstance(note, str) and note:
                flat[_ANATOMY_NOTE_KEY] = note
            # Fields a saved document records as deliberately absent (see
            # _format_json). Re-injected as "None" locks so a recalled character keeps
            # its suppressions instead of re-randomizing them. ``setdefault`` never
            # beats a real value: the group loop below overwrites, and group_fields
            # has already stripped "None" from the groups, so there is no collision.
            omitted = meta.get("omitted")
            if isinstance(omitted, list):
                for name in omitted:
                    if isinstance(name, str) and name in FIELD_DEFINITIONS:
                        flat.setdefault(name, "None")
            if meta.get("covers_body"):
                flat[_COVERS_BODY_KEY] = "1"
            if meta.get("covers_hair"):
                flat[_COVERS_HAIR_KEY] = "1"
            if meta.get("covers_skin"):
                flat[_COVERS_SKIN_KEY] = "1"
            tier = meta.get("size_scale")
            if isinstance(tier, str) and tier:
                flat[_SCALE_TIER_KEY] = tier
            # A creature preset carries its form + suppression here. ``form`` is
            # the marker that species data is present; slots arrive in the group.
            form = meta.get("form")
            if isinstance(form, str) and form:
                species = flat.setdefault(_SPECIES_KEY, {})
                species["form"] = form
                for str_key in ("creature_of", "creature_class", "size", "anthro_subject"):
                    if isinstance(meta.get(str_key), str):
                        species[str_key] = meta[str_key]
                for list_key in ("suppress_groups", "suppress_fields"):
                    raw_list = meta.get(list_key)
                    if isinstance(raw_list, list):
                        species[list_key] = [v for v in raw_list if isinstance(v, str)]
            continue
        if key == _SPECIES_GROUP:
            # Anatomy slots: capture the whole group verbatim under the reserved
            # species key (its slot names are not FIELD_DEFINITIONS fields, so the
            # generic group-flatten below would otherwise scatter and drop them).
            if isinstance(value, dict):
                slots = {k: v for k, v in value.items() if isinstance(v, str) and v}
                if slots:
                    species = flat.setdefault(_SPECIES_KEY, {})
                    species["slots"] = {**species.get("slots", {}), **slots}
            continue
        if key == _MODIFIERS_DOC_KEY:
            # Style modifiers from a Modifier node: a {field_or_group: descriptor}
            # map. Kept under a reserved key so the locked-field loops never treat
            # its entries as field locks; merged across chained Modifier nodes.
            if isinstance(value, dict):
                mods = {k: v for k, v in value.items() if isinstance(v, str)}
                if mods:
                    flat[_MODIFIERS_KEY] = {**flat.get(_MODIFIERS_KEY, {}), **mods}
            continue
        if isinstance(value, dict):  # a group sub-dict
            for sub_key, sub_value in value.items():
                if isinstance(sub_value, str):
                    flat[sub_key] = sub_value
        elif isinstance(value, str):  # flat mapping
            flat[key] = value
    return flat


def run_identity_forge(kwargs: dict[str, Any]) -> tuple[str, str, str]:
    """The IdentityForge node's whole run, from widget values to
    ``(prose, json, subject)`` -- ``subject`` is the person and outfit only (1.8.0).

    Module-level (1.7.0) so the "Roll + lock all" route resolves a roll through the same
    path as a queued run, with every weight and constraint applied.
    """
    seed = int(kwargs.get("seed", 0))

    archetype = _parse_archetype_json(kwargs.get("archetype_json", ""))
    cosplay_label = archetype.pop(_COSPLAY_LABEL_KEY, None)
    covers_face = bool(archetype.pop(_COVERS_FACE_KEY, None))
    mask_text = archetype.pop(_MASK_KEY, None)
    anatomy_note = archetype.pop(_ANATOMY_NOTE_KEY, None)
    subject_noun = archetype.pop(_SUBJECT_NOUN_KEY, None)
    covers_body = bool(archetype.pop(_COVERS_BODY_KEY, None))
    covers_hair = bool(archetype.pop(_COVERS_HAIR_KEY, None))
    covers_skin = bool(archetype.pop(_COVERS_SKIN_KEY, None))
    character_scale = archetype.pop(_SCALE_TIER_KEY, "") or ""
    modifiers = archetype.pop(_MODIFIERS_KEY, None)
    species = archetype.pop(_SPECIES_KEY, None)
    gender_variants = archetype.pop(_VARIANTS_KEY, None)
    if species is not None and not species.get("slots"):
        species = None  # form without anatomy → nothing to render

    # Gender: an explicit widget choice wins; "Any" defers to the archetype.
    widget_gender = kwargs.get("gender", "Any")
    gender = widget_gender if widget_gender != "Any" else archetype.get("gender", "Any")
    if gender not in _SUBJ:
        gender = "Any"

    # Control fields are not body fields; they live only in _meta. When the
    # widget is explicitly set to _AUTO_PRESET we defer to the wired
    # character's own recorded value (recall of a vault save made with
    # wardrobe='Any' / a full-spectrum hair colour). The widget default is
    # preserved otherwise, so a recall never silently overrides a
    # deliberate user choice -- that was the 0.91.1 trap, and the reason
    # these controls were not honoured until the sentinel existed.
    widget_hair_scope = kwargs.get("hair_color_scope", "Natural only")
    if widget_hair_scope == _AUTO_PRESET:
        # Defer to the wired character's recorded scope; fall back to the
        # default when nothing is wired (never pass the sentinel through).
        hair_color_scope = archetype.get(_HAIR_COLOR_SCOPE_KEY) or "Natural only"
    else:
        hair_color_scope = widget_hair_scope
    widget_wardrobe = kwargs.get("wardrobe", "Match gender")
    if widget_wardrobe == _AUTO_PRESET:
        wardrobe = archetype.get(_WARDROBE_KEY) or "Match gender"
    else:
        wardrobe = widget_wardrobe
    accessory_density = kwargs.get("accessory_density", "Balanced")
    location_setting = kwargs.get("location_setting", "Any indoor/outdoor")

    # Locked fields: the wired character's values, overridden by explicit
    # widgets. The 'set_all_fields' reset turns every untouched field into
    # an omit, while leaving the wired character's signature look intact.
    #
    # A wired "None" is an *explicit omit* the character chose -- the
    # cosplayer builder injects them to suppress fields the costume already
    # settles: skin_tone/complexion under body paint, scalp hair on a bald
    # head, eye_shape/size under a free-text eye colour. They MUST survive to
    # the engine; excluding them let a default "Random" widget re-randomize a
    # human skin tone under She-Hulk's green or hair on Voldemort's bald head.
    # Kept here so a deliberate concrete widget choice still overrides (handled
    # in resolve_locked_fields), but an untouched "Random" widget preserves the
    # omit. "Random" itself carries no information and stays excluded.
    archetype_locked: dict[str, str] = {
        name: value
        for name, value in archetype.items()
        if name in FIELD_DEFINITIONS
        and name not in _CONTROL_FIELDS
        and value != "Random"
    }
    set_all = kwargs.get("set_all_fields", _SET_ALL_OFF)
    locked = resolve_locked_fields(kwargs, archetype_locked, set_all)

    # Which locks are the USER's own widget choices, as opposed to the wired
    # character's authored look. `locked` above deliberately merges the two, but
    # the concealment blocks need to tell them apart: a mask must hide a
    # cosplayer's signature hair while still obeying a user who deliberately
    # moved the hair_color widget. See _CONCEALED_FACE_GROUPS. Read straight
    # from kwargs, so a `set_all_fields` reset (which writes "None" into fields
    # the user never touched) correctly does not count as a widget lock.
    widget_locked = frozenset(
        name for name in FIELD_DEFINITIONS
        if name not in _HIDDEN_FIELDS
        and name not in _CONTROL_FIELDS
        and kwargs.get(name, "Random") != "Random"
    )

    prose, json_output, subject = generate_character(
        seed, gender, locked, hair_color_scope, wardrobe,
        accessory_density, location_setting, cosplay_label, covers_face,
        covers_body, covers_hair, modifiers, species, gender_variants,
        kwargs.get("size_scale", _SIZE_SCALE_AUTO),
        character_scale,
        widget_locked=widget_locked,
        mask_text=mask_text,
        anatomy_note=anatomy_note,
        subject_noun=subject_noun,
        with_subject=True,
        covers_skin=covers_skin,
    )
    return prose, json_output, subject


def roll_field_values(widgets: dict[str, Any], seed: int) -> dict[str, str]:
    """Every field value one engine run resolves, for the frontend to lock.

    1.7.0: "Roll + lock all" used to pick each dropdown uniformly in JS, so it ignored
    the weights and could lock a pair the engine forbids. Fields the run left absent
    are omitted; the frontend locks those to "None". Every input the button sends is a
    dropdown, so non-text values are dropped (2.6.0: ``{"age": 3.5}`` raised a 500).
    """
    text = {name: value for name, value in widgets.items() if isinstance(value, str)}
    _, json_output, _ = run_identity_forge({**text, "seed": seed})
    return {name: value for name, value in _parse_archetype_json(json_output).items()
            if name in FIELD_DEFINITIONS and name not in _HIDDEN_FIELDS
            and name not in _CONTROL_FIELDS}


# ===========================================================================
# ComfyUI V3 node
# ===========================================================================

if _COMFY_AVAILABLE:

    class IdentityForge(io.ComfyNode):  # type: ignore[misc, valid-type]
        """Randomize a detailed character description with a constraint engine."""

        @classmethod
        def define_schema(cls) -> "io.Schema":
            inputs: list[Any] = [
                io.Int.Input(
                    "seed",
                    default=0,
                    min=0,
                    max=0xFFFFFFFFFFFFFFFF,
                    # A string value sets the control_after_generate widget's
                    # default mode; "randomize" makes every queue produce a new
                    # character (switch it to "fixed" to reproduce one). A bare
                    # True would default the control to "fixed" instead.
                    control_after_generate="randomize",
                    tooltip="Seed for reproducible randomization. The control below "
                            "defaults to 'randomize' so every run differs; set it to "
                            "'fixed' to reproduce a character.",
                ),
                io.Combo.Input(
                    "gender",
                    options=["Any", "Female", "Male"],
                    default="Any",
                    tooltip="Steers gender-specific presentation and pronouns: "
                            "'Male' keeps the random fill masculine (no makeup, "
                            "polish, feminine jewellery or hairstyles), 'Female' "
                            "allows them. 'Any' rolls a coherent man OR woman each "
                            "run (set wardrobe to 'Any' to instead unlock every "
                            "mixed-gender combination). Locked / archetype / "
                            "cosplayer values are always respected; 'Any' defers to "
                            "a connected archetype's gender.",
                ),
                io.Combo.Input(
                    "wardrobe",
                    options=["Match gender", "Feminine", "Masculine", "Any", _AUTO_PRESET],
                    default="Match gender",
                    tooltip="Which outfit wardrobe to draw from -- and how the character "
                            "presents. 'Match gender' keeps outfits typical for the chosen "
                            "gender; 'Feminine' / 'Masculine' force a wardrobe (e.g. a man "
                            "in feminine outfits). 'Any' mixes outfits -- and, when gender "
                            "is also 'Any', unlocks fully mixed-gender features too. On a "
                            "man, 'Feminine' / 'Any' also lift the masculine defaults for "
                            "jewellery, nails and makeup so a full femme look is reachable. "
                            "'Auto (preset)' defers to a wired character's own saved "
                            "wardrobe (use it when recalling a vault save made with 'Any').",
                ),
                io.Combo.Input(
                    "size_scale",
                    options=[_SIZE_SCALE_AUTO] + list(_SIZE_SCALE_PHRASES),
                    default=_SIZE_SCALE_AUTO,
                    tooltip="Force an unrealistic body scale on an otherwise ordinary "
                            "person -- a doll-sized office worker, a fifty-foot "
                            "commuter.\n"
                            "'Auto' (the default) says nothing about scale and is "
                            "NEVER chosen at random, so this control only ever does "
                            "something when you pick a tier yourself -- it cannot "
                            "affect normal randomized output.\n"
                            "A tier replaces the height description in the opening "
                            "sentence, and overrides a connected Cosplayer's own "
                            "scale, so you can make any character giant or tiny.\n"
                            "'tiny', 'miniature', 'towering' and 'colossal' also pick a "
                            "scene that shows the size, with something of known size that "
                            "belongs in the place, and leave random face detail out of the "
                            "prompt. 'large' still fits indoors. Lock the location, framing "
                            "or a face field and your choice is kept.",
                ),
                io.Combo.Input(
                    "hair_color_scope",
                    options=["Natural only", "Full spectrum", _AUTO_PRESET],
                    default="Natural only",
                    tooltip="Defaults to realistic hair colours; choose 'Full spectrum' "
                            "to allow fantasy shades (pink, blue, ...). 'Auto (preset)' "
                            "defers to a wired character's own saved scope (use it when "
                            "recalling a vault save made with 'Full spectrum').",
                ),
                io.Combo.Input(
                    "accessory_density",
                    options=["Balanced", "Minimal", "Maximal", "None"],
                    default="Balanced",
                    tooltip="How often random characters carry bags / jewellery / "
                            "accessories. 'Balanced' keeps it tasteful, 'None' strips "
                            "them, 'Maximal' decks everyone out. (Fields you lock are "
                            "unaffected.)",
                ),
                io.Combo.Input(
                    "location_setting",
                    options=["Any indoor/outdoor", "Indoor", "Outdoor", "Studio / solid backdrop"],
                    default="Any indoor/outdoor",
                    tooltip="Restrict the random location. 'Any indoor/outdoor' (default) "
                            "picks any real scene but never a studio. 'Studio / solid "
                            "backdrop' forces a plain, easily-maskable background (grey, "
                            "white, black, or chroma-key green screen) and a clean studio "
                            "light. A locked location overrides this.",
                ),
                io.Combo.Input(
                    "set_all_fields",
                    options=[_SET_ALL_OFF, _SET_ALL_NONE],
                    default=_SET_ALL_OFF,
                    tooltip="Quick reset for the fields below. 'All to None' omits "
                            "every field left on 'Random', so only the fields you "
                            "lock to a specific value appear in the output. A wired "
                            "costume and the character's signature look (hair, eyes, "
                            "physique) are kept. Handy for tweaking a cosplay: blank "
                            "the random-person noise, then enable just the fields you "
                            "want.",
                ),
            ]

            # One COMBO per randomizable field, in group order. Every field
            # offers a single "None" so any of them — including scene fields like
            # location / lighting / framing — can be omitted from the output
            # entirely (e.g. to describe a character only and add your own scene).
            # In-pool "absent" values ("no earrings", "none", "bare nails", "clean
            # shaven", …) are hidden from the widget: the engine already treats them
            # identically to "None" (see _is_absent), so showing them would be a
            # redundant second "nothing" entry. They stay in the pools below for
            # randomization / accessory_density, which read the pools, not the widget.
            for field_name, field_def in FIELD_DEFINITIONS.items():
                if field_name in _HIDDEN_FIELDS or field_name in _CONTROL_FIELDS:
                    continue
                visible = [
                    v for v in _dedupe(field_def["female_options"] + field_def["male_options"])
                    if not _is_absent(v)
                ]
                options = ["Random"] + visible + ["None"]
                # Per-field help first, then the shared mechanic line. Before 0.78.0
                # every field carried only the mechanic sentence, which explained the
                # widget but never the field itself.
                help_text = FIELD_HELP.get(field_name)
                mechanic = (f"{field_def['group']} · 'Random' = randomize, "
                            f"a value = lock, 'None' = omit from the output.")
                inputs.append(
                    io.Combo.Input(
                        field_name,
                        options=options,
                        default="Random",
                        tooltip=f"{help_text}\n{mechanic}" if help_text else mechanic,
                    )
                )

            # Optional archetype JSON input socket (wire IdentityForgeArchetype's
            # character_json here). force_input makes it a connectable socket
            # rather than a text widget.
            inputs.append(
                io.String.Input(
                    "archetype_json",
                    default="",
                    optional=True,
                    force_input=True,
                    tooltip="Connect an IdentityForgeArchetype, IdentityForgeCosplayer or "
                            "IdentityForgeCreature here (chain several via their 'upstream' "
                            "inputs). Its fields seed the character; explicit non-'Random' "
                            "widgets still override it. Leave unconnected (or use 'None') "
                            "for no override.",
                )
            )

            return io.Schema(
                node_id="IdentityForge",
                display_name="Identity Forge",
                category="conditioning/character",
                description="Randomize a detailed character description across many "
                            "lockable fields with a constraint engine, producing "
                            "natural-language prose and structured JSON. Wire "
                            "'prompt_text' into CLIP Text Encode, and 'prompt_json' into "
                            "a sheet node or Vault Save.",
                inputs=inputs,
                outputs=[
                    io.String.Output(display_name="prompt_text",
                                     tooltip="The full description as prose. Wire into CLIPTextEncode."),
                    io.String.Output(display_name="prompt_json",
                                     tooltip="The resolved character as JSON. Wire into a sheet node, Vault Save, or another Identity Forge's 'archetype_json' to reuse the person."),
                    # Appended last (1.8.0) so links on slots 0 and 1 stay intact.
                    io.String.Output(display_name="subject_text",
                                     tooltip="The person and outfit only, without the scene, lighting or framing."),
                ],
            )

        @classmethod
        def execute(cls, **kwargs: Any) -> "io.NodeOutput":
            return io.NodeOutput(*run_identity_forge(kwargs))
