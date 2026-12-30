"""Preview the Cosplayer node end-to-end without ComfyUI.

Wires IdentityForgeCosplayer into IdentityForge exactly as the graph does, so you
can eyeball real output (prose + optional JSON) for any character.

Examples (run from the repo root)::

    python tests/preview_cosplayer.py "She-Hulk"
    python tests/preview_cosplayer.py "Captain Marvel" --male          # crossplay
    python tests/preview_cosplayer.py "2B" --full --seed 7 --json
    python tests/preview_cosplayer.py "Iron Man" --unmask              # helmet off
    python tests/preview_cosplayer.py "Indiana Jones" --props          # signature prop on
    python tests/preview_cosplayer.py --random-female --seed 3
    python tests/preview_cosplayer.py --list
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.cosplayers import get_cosplayer_names
from nodes.identity_forge import (
    generate_character, _parse_archetype_json, _COSPLAY_LABEL_KEY, _COVERS_FACE_KEY,
    _COVERS_BODY_KEY, _COVERS_HAIR_KEY, _MASK_KEY, _SCALE_TIER_KEY, _CONTROL_FIELDS,
    _SPECIES_KEY, _ANATOMY_NOTE_KEY, _SUBJECT_NOUN_KEY,
)
from nodes.identity_forge_cosplayer import (
    build_cosplayer_json, _LOOK_RANDOM, _MASK_DEFAULT, _MASK_OFF,
)


def render(
    character: str, gender: str, look_level: str, seed: int, mask_mode: str = _MASK_DEFAULT,
    include_prop: bool = False, look: str = _LOOK_RANDOM,
) -> tuple[str, str]:
    """Build the cosplay JSON and run it through the IdentityForge engine."""
    flat = _parse_archetype_json(
        build_cosplayer_json(character, seed, look_level, mask_mode, include_prop,
                             look=look)
    )
    if not flat:
        raise SystemExit(f"No output for {character!r} — unknown name or empty Random pool.")
    label = flat.pop(_COSPLAY_LABEL_KEY, None)
    covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
    # The head covering travels beside covers_face and is voiced as its own sentence
    # by the engine, so the preview must pop and forward it exactly as the node does
    # -- without this a masked character previews bare-headed (the 0.51.0 lesson
    # again, this time for the 0.90.0 mask key).
    mask_text = flat.pop(_MASK_KEY, None)
    # Same trap as the mask above, for the body sentence a maskless multi-limbed
    # entry needs (0.97.0). A preview that skips a forwarded key misreports the very
    # thing you opened it to check.
    anatomy_note = flat.pop(_ANATOMY_NOTE_KEY, None)
    subject_noun = flat.pop(_SUBJECT_NOUN_KEY, None)  # same trap again (2.1.0)
    covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
    covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
    # The entry's own size_scale tier. The node pops and forwards this; the preview
    # must too, or a giant previews with the framing/location the real graph would
    # never give it (the 0.51.0 lesson -- a preview that skips a forwarded flag
    # misreports the very bug you are checking for).
    character_scale = flat.pop(_SCALE_TIER_KEY, "") or ""
    # A `body_plan: "feral"` entry travels as a species payload, exactly as a Creature
    # node's does. Forward it or the beast previews as a human in a fur suit -- the
    # same class of preview gap as the 0.91.0 mask one directly above, and it would
    # misreport the very behaviour this path exists to fix.
    species = flat.pop(_SPECIES_KEY, None)
    # The IdentityForge node forwards the parsed _meta gender; mirror that so the
    # person defaults to the character's gender unless --male/--female overrides.
    resolved_gender = gender or flat.get("gender", "Any")
    locked = {k: v for k, v in flat.items()
              if k not in _CONTROL_FIELDS and not k.startswith("__")}
    return generate_character(
        seed, resolved_gender, locked, cosplay_label=label, covers_face=covers_face,
        covers_body=covers_body, covers_hair=covers_hair, species=species,
        character_scale=character_scale, mask_text=mask_text,
        anatomy_note=anatomy_note, subject_noun=subject_noun,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Preview a Cosplayer render without ComfyUI.")
    parser.add_argument("character", nargs="?", help="Character name (see --list).")
    parser.add_argument("--list", action="store_true", help="List all character names and exit.")
    parser.add_argument("--random-any", action="store_true", help="Pick a random character.")
    parser.add_argument("--random-female", action="store_true", help="Random female-source character.")
    parser.add_argument("--random-male", action="store_true", help="Random male-source character.")
    parser.add_argument("--male", action="store_true", help="Render the person as male (crossplay).")
    parser.add_argument("--female", action="store_true", help="Render the person as female.")
    parser.add_argument("--full", action="store_true", help="Full character (lock physique too).")
    parser.add_argument("--unmask", action="store_true",
                        help="Drop the mask on a full-mask character (show the random head).")
    parser.add_argument("--props", action="store_true",
                        help="Include the character's signature prop (off by default, as in the node).")
    parser.add_argument("--seed", type=int, default=42, help="Seed (default 42).")
    parser.add_argument("--json", action="store_true", help="Also print the prompt_json.")
    args = parser.parse_args(argv)

    if args.list:
        names = get_cosplayer_names()
        print(f"{len(names)} characters:\n")
        print("\n".join(names))
        return 0

    if args.random_any:
        character = "Random — any"
    elif args.random_female:
        character = "Random — female"
    elif args.random_male:
        character = "Random — male"
    else:
        character = args.character
    if not character:
        parser.error("give a character name, a --random-* flag, or --list")

    gender = "Male" if args.male else "Female" if args.female else ""
    look_level = "Full character" if args.full else "Costume only"
    mask_mode = _MASK_OFF if args.unmask else _MASK_DEFAULT

    prose, js = render(character, gender, look_level, args.seed, mask_mode, args.props)
    print(prose)
    if args.json:
        print("\n--- prompt_json ---")
        print(js)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
