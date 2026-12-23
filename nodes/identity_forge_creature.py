"""IdentityForgeCreature node — a non-human *form* layer (animal / monster / alien).

Pick (or randomize) a creature and emit a ``Species & Anatomy`` JSON document that
seeds an :class:`~nodes.identity_forge.IdentityForge` node: a creature head, eyes,
integument (skin / fur / scales / chitin / shell) and optional limbs, tail and wings.
IdentityForge renders the chosen *form* and **suppresses** the human fields it
replaces (a creature head hides the face/hair, a creature integument hides the skin),
while everything not replaced — a wired costume, the surviving body, the scene — still
composes. Wire ``character_json`` into IdentityForge's ``archetype_json`` (or chain it
after an Archetype / Cosplayer via the optional ``upstream`` input; the node closest to
IdentityForge wins on overlap).

**Only-one vs mix-everything.** The ``creature`` widget answers it in one dropdown:
``None`` (off), ``Random - any`` (across every class), ``Random - <class>`` (only
monsters / only insects / only aliens / …), or a specific creature.

**Hybrids / chimeras.** Each anatomy slot (``head``, ``eyes``, ``integument``, ``arms``,
``hands``, ``legs_feet``, ``tail``, ``wings``) can override the base creature — set it to
``Follow base``, ``Random``, or a specific creature. So a praying-mantis body with a
sloth's head is ``creature = praying mantis`` + ``head = sloth``. The free-text
``more_features`` box (``slot: phrase`` lines, or bare extra features) adds unlimited
detail without a wall of widgets.

**Form.** ``Anthropomorphic`` (default) keeps a humanoid silhouette so costumes stay
compatible; ``Feral / full creature`` drops the human clothing/makeup/jewellery for a
true beast; ``Subtle hybrid`` keeps the human and adds the creature as accents. ``Random``
rolls one with the seed.

The engine half (:func:`build_creature_json`) is a pure function, testable without
ComfyUI.
"""
from __future__ import annotations

import logging

import json
import random
import re
from collections import OrderedDict
from typing import Any

# Dual import: package-relative inside ComfyUI, absolute when run standalone.
#: 1.2.0: runtime messages go to the logger, not stdout. ComfyUI owns root
#: logging configuration, so there is deliberately no handler and no
#: logging.basicConfig() call here. The logger NAME carries what the old
#: '[NodeName]' message prefix used to say, so those prefixes went with them.
_LOG = logging.getLogger(__name__)

try:
    from ..data.creatures import (
        CREATURES, CREATURE_CLASSES, CREATURE_SLOTS, PERSON_BODIED,
        get_creature, get_creature_names, get_creature_names_by_class,
    )
    from .identity_forge import (
        merge_preset_documents, _prepend_descriptor, _SPECIES_GROUP,
        _FORM_ANTHRO, _FORM_FERAL, _FORM_SUBTLE, _BODY_DEFINED_CLASSES,
    )
except ImportError:  # pragma: no cover — standalone/test context
    from data.creatures import (
        CREATURES, CREATURE_CLASSES, CREATURE_SLOTS, PERSON_BODIED,
        get_creature, get_creature_names, get_creature_names_by_class,
    )
    from nodes.identity_forge import (
        merge_preset_documents, _prepend_descriptor, _SPECIES_GROUP,
        _FORM_ANTHRO, _FORM_FERAL, _FORM_SUBTLE, _BODY_DEFINED_CLASSES,
    )

try:
    from comfy_api.latest import io  # type: ignore[import-not-found]
    _COMFY_AVAILABLE: bool = True
except ImportError:  # pragma: no cover — exercised only outside ComfyUI
    _COMFY_AVAILABLE = False

# --- creature combo sentinels ----------------------------------------------
_NONE = "None"
_RANDOM_ANY = "Random - any"
#: "Random - <class>" -> class, for the only-a-monster / only-an-insect scoping.
_RANDOM_CLASS_LABELS: dict[str, str] = {f"Random - {c}": c for c in CREATURE_CLASSES}

# --- per-slot override sentinels -------------------------------------------
_FOLLOW = "Follow base"
_RANDOM_SLOT = "Random"

# --- detail sentinels ------------------------------------------------------
_AUTO = "Auto"
#: Palette combo: roll a colour from _PALETTES with the seed (works on any creature).
_RANDOM_PALETTE = "Random"
_FINISHES = ["matte", "glossy", "iridescent", "slimy", "bioluminescent",
             "translucent", "metallic", "wet", "fuzzy", "furred", "scaled", "plated",
             "feathered", "mossy", "icy", "spiny", "leathery",
             # 0.67.0 additions (manual-only overrides; Auto never selects a finish,
             # so these widen creative range without touching any randomization).
             "crystalline", "chitinous", "velvety", "molten", "gelatinous",
             "bark-like", "pearlescent", "waxy"]
_PALETTES = ["emerald", "crimson", "sapphire blue", "royal violet", "gold", "obsidian black",
             "bone white", "ash grey", "blood red", "electric blue", "toxic green",
             "iridescent", "chrome", "deep purple", "amber", "teal", "rose pink",
             "silver", "jade", "ruby red", "copper", "ivory"]
_SIZES = ["tiny", "small", "human-sized", "large", "towering"]

# --- form labels (UI) -> canonical tokens (the engine's vocabulary) --------
_FORM_LABEL_ANTHRO = "Anthropomorphic"
_FORM_LABEL_FERAL = "Feral / full creature"
_FORM_LABEL_SUBTLE = "Subtle hybrid"
_FORM_LABEL_RANDOM = "Random"
_FORM_LABEL_TO_TOKEN: dict[str, str] = {
    _FORM_LABEL_ANTHRO: _FORM_ANTHRO,
    _FORM_LABEL_FERAL: _FORM_FERAL,
    _FORM_LABEL_SUBTLE: _FORM_SUBTLE,
}

#: Which human groups/fields a form (and its filled slots) suppress. Mirrors and
#: generalizes IdentityForge's covers_face behaviour: the creature replaces them.
_FORM_SUPPRESS_GROUPS: dict[str, set[str]] = {
    _FORM_ANTHRO: {"Demographics"},
    _FORM_FERAL: {"Demographics", "Makeup", "Jewelry & Nails", "Clothing"},
    _FORM_SUBTLE: set(),
}
#: A feral (non-humanoid) form also drops the humanoid body proportions — a beast has
#: no bust / waist / hips / shoulders. Build / height stay (a "powerful, towering"
#: creature reads fine). Anthro keeps them all (it is humanoid).
#:
#: ``fitness_level`` joined at 0.83.0. The distinction is narrow and worth keeping
#: straight: ``body_type`` states a *shape* ("athletic", "stocky") and reads on anything,
#: but ``fitness_level``'s low values state a human *lifestyle* — a fire elemental
#: described as "sedentary" or "lightly active" is asserting gym habits for a being that
#: has none. Shape stays, lifestyle goes.
#:
#: 2.4.0: Anthro drops ``fitness_level`` for the same reason ("a nautilus hybrid with a
#: sedentary physique"). An Anthro Monster or Alien also drops the human proportions
#: (see _BODY_DEFINED_CLASSES): its anatomy slots already ARE the body.
_HUMAN_PROPORTION_FIELDS = {"bust", "waist", "hips", "shoulder_width", "neck_length"}
_FORM_SUPPRESS_FIELDS: dict[str, set[str]] = {
    _FORM_ANTHRO: {"fitness_level"},
    _FORM_FERAL: {"bust", "waist", "hips", "shoulder_width", "neck_length", "posture",
                  "fitness_level"},
    _FORM_SUBTLE: set(),
}
#: A creature head hides the human face/hair/makeup; an integument hides the skin.
#: arms/hands/legs map to no human field (the body is humanoid), so they add only text.
_SLOT_CONCEAL_GROUPS: dict[str, set[str]] = {"head": {"Face", "Hair", "Makeup"}}
_SLOT_CONCEAL_FIELDS: dict[str, set[str]] = {
    "integument": {"skin_tone", "skin_details", "complexion", "skin_finish", "freckles_density"},
}
#: The Subtle form keeps the human face and skin, so the replacers (eyes, integument) are
#: dropped and the head slot carries the creature's ``subtle`` accent instead (2.15.0).
_SUBTLE_DROP_SLOTS: frozenset[str] = frozenset({"eyes", "integument"})
#: 2.15.0: with an accent in place these base-creature slots go too. "Lean muscular arms"
#: and "digitigrade paws" under sleeves and trousers drew nothing, and a full limb list
#: drew the whole animal in the person's arms. A slot the user picks is always kept.
_SUBTLE_ACCENT_DROP_SLOTS: frozenset[str] = frozenset({"arms", "legs_feet", "extras"})
#: Front feet named as hands drew the animal itself, held by the person.
_FOREFEET_RE = re.compile(r"\b(?:forefeet|forepaws|feet)\b")
#: 2.15.0: limb text that only suits the upright forms. "Muscular arms" and "clawed webbed
#: hands" on a Feral shark stood it up on two legs; the animal's own name draws the rest.
_UPRIGHT_LIMB_RE = re.compile(r"\b(?:arms?|hands?)\b")
_FINNED_LEGS_RE = re.compile(r"\blegs\b.*\bfin|\bfin(?:ned)?\b.*\blegs\b")

#: The eight anatomy slots exposed as override dropdowns (``extras`` is base-only,
#: plus whatever the free-text box adds).
_OVERRIDE_SLOTS: tuple[str, ...] = (
    "head", "eyes", "integument", "arms", "hands", "legs_feet", "tail", "wings",
)

_MORE_HELP = (
    "# Optional free text — delete these lines to use it.\n"
    "# 'slot: phrase' overrides a slot; a plain line adds an extra feature.\n"
    "# slots: head, eyes, integument, arms, hands, legs_feet, tail, wings\n"
    "#\n"
    "# eyes: six glowing ocelli\n"
    "# a crown of bone spurs\n"
)


# ``_prepend_descriptor`` started here (palette + finish onto an integument slot)
# and now lives in nodes/identity_forge.py, imported above: the engine's Modifier
# path needs the identical article relocation for costume prose. Same function,
# one home.


def _resolve_creature(creature: str, rng: random.Random) -> str | None:
    """Resolve the ``creature`` combo to a concrete name (or ``None``)."""
    if creature == _RANDOM_ANY:
        pool = get_creature_names()
        return rng.choice(pool) if pool else None
    if creature in _RANDOM_CLASS_LABELS:
        pool = get_creature_names_by_class(_RANDOM_CLASS_LABELS[creature])
        if not pool:
            _LOG.warning("No creatures available for '%s'.", creature)
            return None
        return rng.choice(pool)
    if creature == _NONE or creature not in CREATURES:
        return None
    return creature


#: 2.14.0: four-legged words the Anthropomorphic form must not say. "slim forelegs"
#: drew the whole antelope standing over a pair of trousers.
_UPRIGHT_WORDS = (("forelegs", "arms"), ("forelimbs", "arms"),
                  ("forefeet", "hands"), ("forepaws", "paws"))


def _slot_text(entry: dict, slot: str, anthro: bool):
    """The entry's text for ``slot``; in Anthro form its ``anthro`` text wins ("" drops it)."""
    rewrites = entry.get("anthro") or {}
    if anthro and slot in rewrites:
        return rewrites[slot]
    value = entry.get(slot)
    if anthro and isinstance(value, str):
        for word, upright in _UPRIGHT_WORDS:
            value = value.replace(word, upright)
    return value


def _resolve_slot(
    slot: str, base_name: str | None, selection: str, rng: random.Random,
    anthro: bool = False,
) -> tuple[str | None, str | None]:
    """Resolve one slot to ``(value, source_creature)``.

    ``Follow base`` uses the base creature; ``Random`` picks any creature for that
    slot; a name uses that creature. Returns ``(None, None)`` when nothing applies
    (e.g. the source creature does not fill that slot). ``anthro`` prefers the
    source's ``anthro`` text for the slot (2.4.0; no extra draw, so seed-safe).
    """
    if selection == _FOLLOW:
        source = base_name
    elif selection == _RANDOM_SLOT:
        pool = get_creature_names()
        source = rng.choice(pool) if pool else None
    elif selection in CREATURES:
        source = selection
    else:
        source = None
    if not source:
        return None, None
    value = _slot_text(get_creature(source), slot, anthro)
    return (value if isinstance(value, str) and value else None), source


def _parse_more_features(text: str, slots: "OrderedDict[str, str]") -> list[str]:
    """Apply ``more_features`` overrides in place; return loose extra features.

    A ``slot: phrase`` line whose key is a known slot overrides that slot verbatim
    (so the user wins over palette/finish). Any other ``key: phrase`` line or a bare
    line becomes an extra feature appended to ``extras``.
    """
    extras: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            key, _, value = line.partition(":")
            key, value = key.strip().lower(), value.strip()
            if not value:
                continue
            if key in CREATURE_SLOTS:
                slots[key] = value
                continue
            extras.append(value)
        else:
            extras.append(line)
    return extras


def _suppression(form_token: str, slots: "OrderedDict[str, str]",
                 creature_class: str = "", person_bodied: bool = False,
                 ) -> tuple[list[str], list[str]]:
    """Return ``(suppress_groups, suppress_fields)`` for the form and filled slots."""
    groups = set(_FORM_SUPPRESS_GROUPS.get(form_token, set()))
    fields = set(_FORM_SUPPRESS_FIELDS.get(form_token, set()))
    if form_token == _FORM_ANTHRO and creature_class in _BODY_DEFINED_CLASSES:
        fields |= _HUMAN_PROPORTION_FIELDS
    if form_token == _FORM_FERAL:
        if person_bodied:
            groups.discard("Clothing")
        else:
            fields.add("body_type")  # "a jellyfish with an hourglass build"
    if form_token != _FORM_SUBTLE:  # Subtle keeps the human; its creature bits are accents
        for slot in slots:
            groups |= _SLOT_CONCEAL_GROUPS.get(slot, set())
            fields |= _SLOT_CONCEAL_FIELDS.get(slot, set())
    return sorted(groups), sorted(fields)


def build_creature_json(
    creature: str,
    seed: int = 0,
    form: str = _FORM_LABEL_ANTHRO,
    head: str = _FOLLOW,
    eyes: str = _FOLLOW,
    integument: str = _FOLLOW,
    arms: str = _FOLLOW,
    hands: str = _FOLLOW,
    legs_feet: str = _FOLLOW,
    tail: str = _FOLLOW,
    wings: str = _FOLLOW,
    integument_finish: str = _AUTO,
    palette: str = _AUTO,
    size_scale: str = _AUTO,
    more_features: str = "",
) -> str:
    """Return the creature preset as a ``Species & Anatomy`` JSON string.

    ``creature`` may be a name, ``"None"`` (→ ``"{}"``), ``"Random - any"`` or
    ``"Random - <class>"``. Each slot override is ``Follow base`` / ``Random`` / a
    name. ``palette`` (default = the integument source's colour) and
    ``integument_finish`` recolour/retexture the integument; ``size_scale`` scales the
    subject; ``more_features`` adds free-text slots/extras. Emits ``"{}"`` when nothing
    is selected, so an inactive node passes its upstream through.
    """
    rng = random.Random(seed)

    form_token = _FORM_LABEL_TO_TOKEN.get(form)
    if form_token is None:  # "Random" (or anything unexpected) -> seed-pick a form
        form_token = rng.choice([_FORM_ANTHRO, _FORM_FERAL, _FORM_SUBTLE])

    base_name = _resolve_creature(creature, rng)
    if base_name is None:  # master switch off ("None") -> inactive, pass upstream through
        return "{}"

    overrides = {
        "head": head, "eyes": eyes, "integument": integument, "arms": arms,
        "hands": hands, "legs_feet": legs_feet, "tail": tail, "wings": wings,
    }
    slots: "OrderedDict[str, str]" = OrderedDict()
    integument_source = head_source = base_name
    for slot in CREATURE_SLOTS:
        if slot in _OVERRIDE_SLOTS:
            value, source = _resolve_slot(slot, base_name, overrides[slot], rng,
                                          anthro=form_token == _FORM_ANTHRO)
            if slot == "integument" and source:
                integument_source = source
            if slot == "head" and source:
                head_source = source
        elif base_name:  # base-only slots (extras)
            raw = _slot_text(get_creature(base_name), slot, form_token == _FORM_ANTHRO)
            value = raw if isinstance(raw, str) and raw else None
        else:
            value = None
        if value:
            slots[slot] = value

    # Subtle form keeps the human face/skin: the accent replaces the creature head, so
    # the result is a human with creature ears/horns/hands/wings/tail, not two faces.
    if form_token == _FORM_SUBTLE:
        for drop in _SUBTLE_DROP_SLOTS:
            slots.pop(drop, None)
        accent = get_creature(head_source).get("subtle") if slots.pop("head", None) else None
        if accent:
            slots["head"] = accent
            for drop in _SUBTLE_ACCENT_DROP_SLOTS:
                if overrides.get(drop, _FOLLOW) == _FOLLOW:
                    slots.pop(drop, None)
            if hands == _FOLLOW and _FOREFEET_RE.search(slots.get("hands", "")):
                del slots["hands"]

    if form_token == _FORM_FERAL and base_name and base_name not in PERSON_BODIED \
            and get_creature(base_name).get("class") not in _BODY_DEFINED_CLASSES:
        for slot, upright in (("arms", _UPRIGHT_LIMB_RE), ("hands", _UPRIGHT_LIMB_RE),
                              ("legs_feet", _FINNED_LEGS_RE)):
            if overrides[slot] == _FOLLOW and upright.search(slots.get(slot, "")):
                del slots[slot]

    # Recolour / retexture the integument. Palette resolves last — after every
    # creature / slot / form pick — so a given seed keeps its creature and only the
    # colour shifts: an explicit colour wins; "Random" rolls any palette; "Auto" uses
    # the source creature's own colour, or, for colour-variable species that ship a
    # ``palette_pool`` (most of the roster since 0.38), a seed-varied hue from it, so
    # they are not the same colour every run. The finish then sits outermost.
    if slots.get("integument"):
        src = get_creature(integument_source) if integument_source else {}
        if palette == _RANDOM_PALETTE:
            palette_value = rng.choice(_PALETTES)
        elif palette != _AUTO:
            palette_value = palette
        else:
            pool = src.get("palette_pool")
            palette_value = rng.choice(pool) if pool else src.get("palette")
        if palette_value:
            slots["integument"] = _prepend_descriptor(slots["integument"], palette_value)
        if integument_finish != _AUTO:
            slots["integument"] = _prepend_descriptor(slots["integument"], integument_finish)

    # Free-text overrides win verbatim; loose lines accrue onto extras.
    extras = _parse_more_features(more_features, slots)
    if extras:
        existing = slots.get("extras")
        slots["extras"] = f"{existing}, {', '.join(extras)}" if existing else ", ".join(extras)

    if not slots:  # nothing to render -> inactive, pass upstream through
        return "{}"

    size = size_scale if size_scale != _AUTO else None
    meta: "OrderedDict[str, Any]" = OrderedDict()
    if base_name:
        meta["creature_of"] = base_name
    meta["creature_class"] = get_creature(base_name).get("class", "") if base_name else ""
    meta["form"] = form_token
    if size:
        meta["size"] = size
    anthro_subject = (get_creature(base_name).get("anthro") or {}).get("subject") if base_name else None
    # "goat-headed humanoid" is only true while the creature keeps its own head.
    own_head = slots.get("head") == _slot_text(get_creature(base_name), "head", True)
    if form_token == _FORM_ANTHRO and anthro_subject and own_head:
        meta["anthro_subject"] = anthro_subject
    suppress_groups, suppress_fields = _suppression(
        form_token, slots, meta["creature_class"], base_name in PERSON_BODIED)
    if form_token == _FORM_SUBTLE and "in place of hair" in slots.get("head", ""):
        suppress_groups.append("Hair")  # snakes or kelp for hair: no second hair sentence
    meta["suppress_groups"] = suppress_groups
    meta["suppress_fields"] = suppress_fields

    document: "OrderedDict[str, Any]" = OrderedDict()
    document["_meta"] = meta
    document[_SPECIES_GROUP] = OrderedDict(
        (slot, slots[slot]) for slot in CREATURE_SLOTS if slots.get(slot)
    )
    return json.dumps(document, indent=2)


if _COMFY_AVAILABLE:

    class IdentityForgeCreature(io.ComfyNode):  # type: ignore[misc, valid-type]
        """Render a character as a non-human creature / monster / alien form."""

        @classmethod
        def define_schema(cls) -> "io.Schema":
            names = get_creature_names()
            slot_options = [_FOLLOW, _RANDOM_SLOT] + names
            return io.Schema(
                node_id="IdentityForgeCreature",
                display_name="Identity Forge Creature",
                category="conditioning/character",
                description=(
                    "Render a character as a creature / monster / alien. Pick one "
                    "('Random - <class>' scopes to only animals / insects / monsters / "
                    "aliens / …), then override individual anatomy slots to build a "
                    "hybrid (a mantis body with a sloth's head). Wire 'character_json' "
                    "into Identity Forge's 'archetype_json', or chain after an Archetype "
                    "/ Cosplayer via 'upstream'."
                ),
                inputs=[
                    io.Combo.Input(
                        "creature",
                        options=[_NONE, _RANDOM_ANY] + list(_RANDOM_CLASS_LABELS) + names,
                        default=_NONE,
                        tooltip="The base creature. 'None' emits nothing; 'Random - any' "
                                "picks across every class; 'Random - <class>' stays within "
                                "one (only a monster / only an insect / …). Type to filter.",
                    ),
                    io.Combo.Input(
                        "form",
                        options=[_FORM_LABEL_ANTHRO, _FORM_LABEL_FERAL, _FORM_LABEL_SUBTLE,
                                 _FORM_LABEL_RANDOM],
                        default=_FORM_LABEL_ANTHRO,
                        tooltip="'Anthropomorphic' keeps a humanoid body (costumes still "
                                "fit); 'Feral / full creature' is the creature itself: a wolf "
                                "on four legs with no clothes, while a person-shaped one "
                                "(vampire, orc, fairy) stays dressed; 'Subtle hybrid' keeps "
                                "the human and adds a few creature traits (ears, horns, a "
                                "patch of scales, a tail). 'Random' rolls one with the seed.",
                    ),
                    io.Int.Input(
                        "seed",
                        default=0,
                        min=0,
                        max=0xFFFFFFFFFFFFFFFF,
                        control_after_generate="randomize",
                        tooltip="Seed for the random creature / slot / form picks. The "
                                "control below defaults to 'randomize'.",
                    ),
                    # --- hybrid slots (collapsed by default in the UI) ---------
                    io.Combo.Input("head", options=slot_options, default=_FOLLOW,
                                   tooltip="Head slot. 'Follow base' uses the chosen "
                                           "creature; 'Random' picks any; or pick a creature "
                                           "to graft its head (a sloth head on a mantis)."),
                    io.Combo.Input("eyes", options=slot_options, default=_FOLLOW,
                                   tooltip="Eyes slot. Follow base / Random / a creature."),
                    io.Combo.Input("integument", options=slot_options, default=_FOLLOW,
                                   tooltip="Skin / fur / scales / chitin / shell. Follow "
                                           "base / Random / a creature."),
                    io.Combo.Input("arms", options=slot_options, default=_FOLLOW,
                                   tooltip="Arms slot. Follow base / Random / a creature."),
                    io.Combo.Input("hands", options=slot_options, default=_FOLLOW,
                                   tooltip="Hands / claws slot. Follow base / Random / a "
                                           "creature."),
                    io.Combo.Input("legs_feet", options=slot_options, default=_FOLLOW,
                                   tooltip="Legs / feet slot. Follow base / Random / a "
                                           "creature."),
                    io.Combo.Input("tail", options=slot_options, default=_FOLLOW,
                                   tooltip="Tail slot. Follow base / Random / a creature "
                                           "(many creatures have none)."),
                    io.Combo.Input("wings", options=slot_options, default=_FOLLOW,
                                   tooltip="Wings slot. Follow base / Random / a creature "
                                           "(many creatures have none)."),
                    # --- detail (collapsed by default in the UI) ---------------
                    io.Combo.Input("integument_finish", options=[_AUTO] + _FINISHES,
                                   default=_AUTO,
                                   tooltip="Surface finish on the skin/hide (matte, glossy, "
                                           "iridescent, slimy, bioluminescent, …)."),
                    io.Combo.Input("palette", options=[_AUTO, _RANDOM_PALETTE] + _PALETTES,
                                   default=_AUTO,
                                   tooltip="Recolour the integument. 'Auto' uses the "
                                           "creature's own colour (amorphous creatures like "
                                           "the blob alien vary it each seed); 'Random' rolls "
                                           "any colour with the seed; or pick a specific one."),
                    io.Combo.Input("size_scale", options=[_AUTO] + _SIZES, default=_AUTO,
                                   tooltip="Scale of the subject (tiny … towering). "
                                           "'Auto' leaves it unstated."),
                    io.String.Input(
                        "more_features",
                        multiline=True,
                        default=_MORE_HELP,
                        tooltip="Optional free text. 'slot: phrase' overrides a slot "
                                "(head, eyes, integument, arms, hands, legs_feet, tail, "
                                "wings, extras); a line with no ':' is an extra feature. "
                                "Unlimited detail without more widgets.",
                    ),
                    io.String.Input(
                        "upstream",
                        default="",
                        optional=True,
                        force_input=True,
                        tooltip="Optional: connect another preset's character_json here to "
                                "stack presets (Cosplayer -> Creature -> Identity Forge). "
                                "This node wins where they overlap; set 'None' to pass the "
                                "upstream through unchanged.",
                    ),
                ],
                outputs=[io.String.Output(
                    display_name="character_json",
                    tooltip="The preset as JSON. Wire into Identity Forge's 'archetype_json', or into another preset's 'upstream' to stack them.",
                )],
            )

        @classmethod
        def execute(cls, **kwargs: Any) -> "io.NodeOutput":
            own = build_creature_json(
                kwargs.get("creature", _NONE),
                int(kwargs.get("seed", 0)),
                kwargs.get("form", _FORM_LABEL_ANTHRO),
                kwargs.get("head", _FOLLOW),
                kwargs.get("eyes", _FOLLOW),
                kwargs.get("integument", _FOLLOW),
                kwargs.get("arms", _FOLLOW),
                kwargs.get("hands", _FOLLOW),
                kwargs.get("legs_feet", _FOLLOW),
                kwargs.get("tail", _FOLLOW),
                kwargs.get("wings", _FOLLOW),
                kwargs.get("integument_finish", _AUTO),
                kwargs.get("palette", _AUTO),
                kwargs.get("size_scale", _AUTO),
                kwargs.get("more_features", ""),
            )
            character_json = merge_preset_documents(kwargs.get("upstream", ""), own)
            return io.NodeOutput(character_json)
