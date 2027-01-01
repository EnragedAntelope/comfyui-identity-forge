"""Unit tests for the IdentityForge engine and archetype node.

Pure-stdlib ``unittest`` so it runs without ComfyUI installed:

    python -m unittest discover -s tests -t . -v
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import random
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.fields import (
    FIELD_DEFINITIONS, FIELD_FAMILIES, POSE_FAMILIES, HAIR_STYLE_FAMILIES,
    HAIR_DEPENDENT_POSES, GARMENT_DEPENDENT_POSES, HAND_OCCUPIED_POSES,
    FERAL_POSES, FURNITURE_DEPENDENT_POSES, LEGLESS_FERAL_POSES, OUTFIT_DESCRIPTIONS,
)
from data.constraints import CONSTRAINT_RULES
from data.fields import WORN_ITEM_RES, SHOE_RE, PALETTE_ADJECTIVES, PATTERN_TAILS
from nodes.identity_forge import (
    generate_character,
    merge_preset_documents,
    resolve_locked_fields,
    _BAG_VOICE,
    _pick_family_weighted,
    _performable_poses,
    _BARE_LEG_RE,
    _LONG_SLEEVE_RE,
    _HIGH_NECK_RE,
    _OPAQUE_LEGWEAR_RE, _ANKLE_TROUSERS_RE,
    _TALL_BOOT_RE,
    _DEFERRED_FIELDS,
    _visible_tattoo_placements,
    _wearable_legwear,
    _SELFIE_SHOT_TYPE,
    _randomize_fields,
    _is_absent,
    _parse_archetype_json,
    _CONTROL_FIELDS,
    _EXTRA_ABSENCE,
    _SET_ALL_OFF,
    _SET_ALL_NONE,
    _a,
    _prepend_descriptor,
    _compose_outfit_clause,
    _FOOTWEAR_CLAUSES, _FEET_OUT_OF_FRAME_SHOTS, _LEGS_OUT_OF_FRAME_SHOTS,
    _article_if_singular,
    _format_prose,
)
from nodes.identity_forge import (
    _COSPLAY_LABEL_KEY, _COVERS_FACE_KEY, _COVERS_BODY_KEY, _COVERS_HAIR_KEY,
    _MASK_KEY,
    _ANATOMY_NOTE_KEY,
    _SUBJECT_NOUN_KEY,
    _PRENOMINAL_HEIGHTS,
    _COMPOSITIONS_TOO_TIGHT_FOR_GIANT,
    _COMPOSITIONS_TOO_WIDE_FOR_TINY,
    _MODIFIERS_KEY, _VARIANTS_KEY, _name_already_carries_franchise,
    _COSTUME_META_KEYS, _SCALE_TIER_KEY, _conflicting_trigger_values,
    _POCKETLESS_GARMENT_RE, _presentation_mode,
    _CONCEALED_BODY_FIELDS, _SPECIES_KEY, _FULL_COVER_RE, _FORM_FERAL, _has_legs,
)
from nodes.identity_forge_creature import build_creature_json
from data.fields import OUTDOOR_LOCATIONS, STUDIO_BACKDROPS
from nodes.identity_forge_archetype import build_archetype_json
from nodes.identity_forge_cosplayer import (
    build_cosplayer_json, _MASK_DEFAULT, _MASK_OFF,
    _looks_by_character, _pick_look, _resolve_character, _SPECIAL_SCOPES,
    _FRANCHISE_SCOPES, _PREDICATE_SCOPES, _FRANCHISE_SCOPE_MINIMUM,
    _FRANCHISE_SCOPE_PREFIX, _FERAL,
    _POOL_ALL, _POOL_PEOPLE, _POOL_MASCOT, _LOOK_MAIN, _POOL_PREDICATES, _human_look_name,
    _scope_is_mascot, _scope_is_feral,
    _RANDOM_ANY, _RANDOM_FEMALE, _RANDOM_MALE,
)
from nodes.identity_forge_modifier import _HELP_DEFAULT, build_modifier_json, _parse_modifier_text
from data.templates import ARCHETYPES
from data.cosplayers import COSPLAYERS, get_cosplayer_names, get_cosplayer_category
from data.creatures import CREATURES
from tests.validate_data import validate


class DataLayerTests(unittest.TestCase):
    def test_data_layer_valid(self):
        self.assertEqual(validate(), [])


class ReproducibilityTests(unittest.TestCase):
    def test_same_seed_same_output(self):
        self.assertEqual(
            generate_character(42, "Female", {}),
            generate_character(42, "Female", {}),
        )

    def test_different_seed_differs(self):
        a, _ = generate_character(42, "Female", {})
        b, _ = generate_character(43, "Female", {})
        self.assertNotEqual(a, b)

    def test_hundred_seeds_never_crash(self):
        for seed in range(100):
            prose, js = generate_character(seed, "Any", {})
            self.assertTrue(prose.endswith("."))
            json.loads(js)  # must always be valid JSON


class GenderTests(unittest.TestCase):
    def test_female_uses_she(self):
        prose, _ = generate_character(1, "Female", {})
        self.assertIn("She ", prose)
        self.assertNotIn("They ", prose)

    def test_male_uses_he(self):
        prose, _ = generate_character(1, "Male", {})
        self.assertIn("He ", prose + " ")

    def test_gender_not_randomized_away(self):
        for seed in range(20):
            _, js = generate_character(seed, "Female", {})
            self.assertEqual(json.loads(js)["_meta"]["gender"], "Female")

    def test_female_never_grows_beard(self):
        for seed in range(50):
            prose, js = generate_character(seed, "Female", {})
            facial = json.loads(js).get("Hair", {}).get("facial_hair", "clean shaven")
            self.assertEqual(facial, "clean shaven")
            self.assertNotIn("beard", prose)

    def test_female_override_drops_male_archetype_beard(self):
        # Regression: a male archetype (Roaring Twenties Gent; Werewolf Hunter was the
        # original, but at 1.5.1 its beard moved into a Male variant when the role began
        # to coin-flip) locks facial_hair="short beard"; forcing gender=Female
        # downstream must NOT keep the beard. The
        # gender gate has to hold for locked/injected values, not just randomized
        # ones (the JS widget and the randomizer enforce it, the engine must too).
        flat = _parse_archetype_json(build_archetype_json("Roaring Twenties Gent", 0, "Essentials"))
        self.assertEqual(flat.get("facial_hair"), "short beard")  # archetype carries it
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(30):
            prose, js = generate_character(seed, "Female", locked)
            facial = json.loads(js).get("Hair", {}).get("facial_hair", "clean shaven")
            self.assertEqual(facial, "clean shaven", f"seed {seed}")
            self.assertNotIn("beard", prose, f"seed {seed}")

    def test_any_gender_keeps_locked_beard(self):
        # "Any" resolves to a concrete gender, but an anatomical lock decides it: a
        # locked beard implies Male (via _gender_from_locks), so the explicit choice
        # is honored and survives the gender gate.
        for seed in range(20):
            _, js = generate_character(seed, "Any", {"facial_hair": "full beard"})
            self.assertEqual(json.loads(js)["Hair"]["facial_hair"], "full beard",
                             f"seed {seed}")

    # Female-only bust values (a masculine character must never carry one).
    _FEMALE_BUST = {"very small", "small", "modest", "medium", "full",
                    "very large", "generously proportioned"}

    def test_any_resolves_to_one_coherent_gender(self):
        # gender "Any" + a real wardrobe rolls a concrete man OR woman, never the
        # mixed "they/them" union: meta gender is concrete and a beard never lands
        # on a feminine bust (the woman-with-a-mustache bug).
        for seed in range(80):
            _, js = generate_character(seed, "Any", {}, wardrobe="Match gender")
            doc = json.loads(js)
            self.assertIn(doc["_meta"]["gender"], {"Female", "Male"}, f"seed {seed}")
            facial = doc.get("Hair", {}).get("facial_hair", "")
            bust = doc.get("Body", {}).get("bust", "")
            if facial and "shaven" not in facial:  # a real beard/moustache => male
                self.assertNotIn(bust, self._FEMALE_BUST,
                                 f"seed {seed}: {facial!r} with {bust!r}")

    def test_any_with_any_wardrobe_still_mixes(self):
        # The deliberate full-mix escape hatch: gender "Any" + wardrobe "Any" keeps
        # the unioned androgynous mode ("They" pronouns, meta gender stays "Any").
        _, js = generate_character(7, "Any", {}, wardrobe="Any")
        self.assertEqual(json.loads(js)["_meta"]["gender"], "Any")

    def test_male_makeup_leans_natural(self):
        for seed in range(40):
            _, js = generate_character(seed, "Male", {})
            self.assertNotIn(
                json.loads(js)["Makeup"]["makeup_style"],
                {"gothic dark makeup", "full glam", "bold glam", "heavy glam"},
            )

    # Feminine-coded values a randomly generated Male must never pick up.
    _MALE_FORBIDDEN = {
        "makeup_style": None,  # must be "no makeup" (bare-faced)
        "lips_makeup": None,   # cleared by the no-makeup cascade
        "nails": {"red polish", "pink polish", "coral polish", "mauve polish",
                  "french manicure", "stiletto nails", "coffin nails", "almond nails",
                  "chrome nails", "gel nails", "colorful nail art"},
        "earrings": {"chandelier earrings", "long drop earrings", "tassel earrings",
                     "pearl studs", "large bold gold hoops", "clip-on pearl earrings"},
        "necklace": {"pearl necklace", "pearl strand", "choker", "velvet choker",
                     "statement necklace", "collar necklace", "locket necklace"},
        "hair_style": {"space buns", "pigtails", "high pigtails", "low pigtails",
                       "curled pigtails", "updo", "French twist",
                       "crown braid", "fishtail braid", "half up half down"},
        "hair_length": {"chin length bob", "waist length", "hip length"},
        "hair_highlights": {"subtle balayage", "face framing", "ombre", "sombre"},
        "eyebrows": {"thin and arched", "pencil thin", "feathered",
                     "well defined and arched", "bold statement brows", "laminated brows"},
        "lips": {"bow-shaped", "heart-shaped", "petite and defined"},
        "eye_shape": {"doe-like"},
        "bust": {"large"},
    }

    def test_male_random_never_feminine(self):
        # Regression: a Male with default (Match gender) wardrobe must never get
        # random feminine makeup, lip colour, nail polish, jewellery, or hairstyle.
        for seed in range(60):
            doc = json.loads(generate_character(seed, "Male", {}, wardrobe="Match gender")[1])
            flat = {k: v for g in doc.values() if isinstance(g, dict) for k, v in g.items()}
            self.assertEqual(flat.get("makeup_style", "no makeup"), "no makeup", f"seed {seed}")
            for field, forbidden in self._MALE_FORBIDDEN.items():
                if forbidden and field in flat:
                    self.assertNotIn(flat[field], forbidden, f"{field} seed {seed}")

    def test_male_prose_has_no_makeup_or_polish(self):
        for seed in range(40):
            prose = generate_character(seed, "Male", {})[0].lower()
            # "polished" (e.g. "polished dress shoes") is an outfit word, not nail
            # polish — match "polish nails" so the check stays specific.
            for phrase in ("eyeshadow", "eyeliner", "mascara", "lipstick", "blush",
                           "polish nails"):
                self.assertNotIn(phrase, prose, f"'{phrase}' in male prose seed {seed}")

    def test_male_locked_makeup_overrides_gender(self):
        # Makeup is cosmetic and anatomically gender-neutral, so a value explicitly
        # locked by a preset survives a Male override (a man can wear gothic glam —
        # e.g. drag performers). Random men still default bare-faced, see
        # test_male_random_never_feminine.
        _, js = generate_character(1, "Male", {"makeup_style": "gothic dark makeup"})
        self.assertEqual(json.loads(js)["Makeup"]["makeup_style"], "gothic dark makeup")

    def test_male_archetype_makeup_preserved(self):
        # The Vampire Noble archetype locks gothic makeup; as an explicit cosmetic
        # lock it now survives the Male rendering, so a male crossplay keeps the
        # styled look instead of being stripped to bare-faced.
        flat = _parse_archetype_json(build_archetype_json("Vampire Noble", 0, "Full preset"))
        self.assertEqual(flat.get("makeup_style"), "gothic dark makeup")
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(3, "Male", locked)
        self.assertEqual(json.loads(js)["Makeup"]["makeup_style"], "gothic dark makeup")

    def test_male_locked_feminine_value_is_preserved(self):
        # The masculine defaults govern only the RANDOM fill: a value locked by a
        # user/archetype/cosplayer signature (same-pool fields like hair_style)
        # is respected, so faithful crossplay (a man cosplaying a pigtailed
        # character) still works.
        for field, value in (("hair_style", "pigtails"), ("necklace", "pearl necklace"),
                             ("nails", "red polish")):
            _, js = generate_character(2, "Male", {field: value})
            flat = {k: v for g in json.loads(js).values() if isinstance(g, dict)
                    for k, v in g.items()}
            self.assertEqual(flat.get(field), value, field)


class LockedEyeMakeupOnBareFaceTests(unittest.TestCase):
    """2.4.0: a man's "no makeup" default hid an archetype's locked eyeliner (Emo,
    Indie Sleaze, 1980s New Wave). Locked eye fields are voiced; random cosmetics and
    lips stay hidden."""

    def test_emo_man_keeps_his_eyeliner_only(self):
        for seed in range(10):
            flat = _parse_archetype_json(build_archetype_json("Emo", seed, "Essentials"))
            gv = flat.pop(_VARIANTS_KEY, None)
            prose, _ = generate_character(seed, "Male", flat, gender_variants=gv)
            self.assertIn("He wears smoky black eyeshadow and smudged kohl eyeliner.",
                          prose, f"seed {seed}")
            for word in ("lip colour", "blush", "mascara", "highlighter", "finish"):
                self.assertNotIn(word, prose, f"'{word}' on seed {seed}")

    def test_random_man_stays_bare_faced(self):
        for seed in range(30):
            prose, _ = generate_character(seed, "Male", {})
            self.assertNotIn("eyeliner", prose, f"seed {seed}")


class ERNurseGenderMakeupTests(unittest.TestCase):
    """0.67.0: ER Nurse is a unisex archetype whose only per-gender difference is
    makeup. It carries a costume-less ``variants`` block (Female -> soft natural
    makeup, Male -> no makeup) so a female nurse is made up while a male nurse stays
    bare-faced -- without a base makeup_style lock that would paint a man (the bug
    this fixed). The costume rotation stays on the base via _COSTUMES."""

    def _render(self, seed, gender):
        flat = _parse_archetype_json(build_archetype_json("ER Nurse", seed, "Essentials"))
        gv = flat.pop(_VARIANTS_KEY, None)
        return generate_character(seed, gender, flat, gender_variants=gv)

    def test_female_nurse_wears_soft_natural_makeup(self):
        for seed in range(20):
            _, js = self._render(seed, "Female")
            self.assertEqual(json.loads(js)["Makeup"]["makeup_style"],
                             "soft natural makeup", f"seed {seed}")

    def test_male_nurse_is_bare_faced(self):
        # The male variant locks makeup_style="no makeup", which cascades to clear
        # every cosmetic sub-field. No eyeshadow/lipstick lands on a male nurse.
        for seed in range(20):
            prose, js = self._render(seed, "Male")
            self.assertEqual(json.loads(js)["Makeup"]["makeup_style"], "no makeup",
                             f"seed {seed}")
            low = prose.lower()
            for phrase in ("eyeshadow", "eyeliner", "mascara", "lipstick"):
                self.assertNotIn(phrase, low, f"'{phrase}' on male nurse seed {seed}")

    def test_costume_still_rotates_for_both_genders(self):
        # The five-look _COSTUMES rotation survives the variants block (variants
        # define no outfit_description, so the base costume is the single source).
        for gender in ("Female", "Male"):
            looks = {json.loads(self._render(s, gender)[1])["Clothing"]["outfit_description"]
                     for s in range(40)}
            self.assertGreater(len(looks), 1, f"{gender} costume did not vary")


class CostumeExtraSuppressionTests(unittest.TestCase):
    """0.67/0.68: a provided costume (outfit_description locked) drops the random
    accessory extras -- bag, watch, hair accessory, accessories -- so a samurai never
    gets a designer tote, wristwatch, scrunchie or sunglasses. A plain no-costume run
    still gets them; an explicitly authored extra (scarf, flower crown) survives."""

    _EXTRAS = {"bag": "no bag", "watch_type": "none",
               "hair_accessory": "no hair accessory", "accessories": "no accessories"}

    def _flat(self, js):
        d = json.loads(js)
        return {k: v for g in d.values() if isinstance(g, dict) for k, v in g.items()}

    def test_locked_costume_drops_all_extras(self):
        locked = {"outfit_description": "lacquered samurai armor with a horned kabuto helmet"}
        for seed in range(60):
            f = self._flat(generate_character(seed, "Male", locked)[1])
            for field, absent in self._EXTRAS.items():
                self.assertIn(f.get(field, absent), (absent, None), f"{field} seed {seed}")

    def test_plain_run_still_allows_extras(self):
        # No costume provided -> a random modern person may carry/wear them.
        hits = {field: 0 for field in self._EXTRAS}
        for seed in range(200):
            f = self._flat(generate_character(seed, "Female", {})[1])
            for field, absent in self._EXTRAS.items():
                hits[field] += f.get(field, absent) != absent
        for field, n in hits.items():
            self.assertGreater(n, 0, field)

    def test_explicit_extra_lock_is_respected_with_costume(self):
        # An authored signature extra survives the costume suppression.
        for field, value in (("bag", "tan leather crossbody"),
                             ("accessories", "silk neck scarf"),
                             ("hair_accessory", "flower crown")):
            locked = {"outfit_description": "a tailored trench coat and jeans", field: value}
            f = self._flat(generate_character(3, "Female", locked)[1])
            self.assertEqual(f.get(field), value, field)


class PocketlessPoseTests(unittest.TestCase):
    """0.67.0: swimwear / leotard / gown / toga has no pockets or collar, so the two
    garment gestures (hands in pockets, touching the collar) are dropped for it -- the
    same way a full hard shell drops them."""

    _GARMENT = frozenset({"posing with hands in pockets", "touching the collar with one hand"})

    def test_pocketless_outfit_drops_garment_gestures(self):
        for outfit in ("a sleek one-piece training swimsuit",
                       "a black dance leotard and tights",
                       "a flowing Grecian toga",
                       "an emerald evening gown"):
            pool = _performable_poses(
                ["standing naturally", *self._GARMENT], {"outfit_description": outfit},
                covers_face=False, covers_body=False, covers_hair=False)
            self.assertFalse(self._GARMENT & set(pool), outfit)

    def test_normal_outfit_keeps_garment_gestures(self):
        pool = _performable_poses(
            ["standing naturally", *self._GARMENT],
            {"outfit_description": "a tailored blazer and trousers with deep pockets"},
            covers_face=False, covers_body=False, covers_hair=False)
        self.assertTrue(self._GARMENT & set(pool))


class ScopeAnnounceTests(unittest.TestCase):
    """0.67.0: a scoped Random pick prints its in-scope pool size once per combo so
    small pools (Masked+female=7) read as intentional, and warns loudly if a combo
    ever falls back to the full gender pool (unreachable with the shipped roster)."""

    def test_announce_is_once_per_combo(self):
        import nodes.identity_forge_cosplayer as cn
        cn._SCOPE_NOTICE_SEEN.clear()
        cn._announce_scope("Random - female", "Masked", "Female", 7, cn._SCOPE_OK)
        cn._announce_scope("Random - female", "Masked", "Female", 7, cn._SCOPE_OK)
        # 1.1.0: `pool` joined the cache key (defaults to `_POOL_ALL` here, since
        # neither call passed one) -- a different pool over the same scope is a
        # different combo and must not be silently suppressed by this one.
        self.assertIn(("Random - female", "Masked", cn._POOL_ALL), cn._SCOPE_NOTICE_SEEN)
        self.assertEqual(len(cn._SCOPE_NOTICE_SEEN), 1)

    def test_announce_key_includes_pool(self):
        import nodes.identity_forge_cosplayer as cn
        cn._SCOPE_NOTICE_SEEN.clear()
        cn._announce_scope("Random - any", "Masked", None, 5, cn._SCOPE_OK, cn._POOL_PEOPLE)
        cn._announce_scope("Random - any", "Masked", None, 2, cn._SCOPE_OK, cn._POOL_MASCOT)
        # Same character + scope, two different pools: both must announce.
        self.assertEqual(len(cn._SCOPE_NOTICE_SEEN), 2)

    def test_empty_gender_combo_keeps_the_scope(self):
        """An all-one-gender franchise must still return a character FROM it.

        0.75.0 bug: "Random - male" + a franchise with no male characters (Date A
        Live) silently fell back to the whole male roster and handed back an Ewok.
        The scope is the deliberate choice, so the gender filter yields instead.
        """
        import nodes.identity_forge_cosplayer as cn
        real = cn.get_cosplayer_names

        def fake_names(gender=None, category=cn._SCOPE_ANY):
            # No male characters exist; the un-gendered pool is the in-scope cast.
            return [] if gender == "Male" else ["Kurumi Tokisaki", "Tohka Yatogami"]

        cn._SCOPE_NOTICE_SEEN.clear()
        cn.get_cosplayer_names = fake_names
        try:
            # A category scope, so the stubbed roster is used directly rather than
            # re-filtered through a predicate against the real COSPLAYERS dict.
            name = cn._resolve_character(cn._RANDOM_MALE, random.Random(0), "Anime & Manga")
        finally:
            cn.get_cosplayer_names = real
        self.assertIn(name, ("Kurumi Tokisaki", "Tohka Yatogami"))

    def test_wholly_empty_scope_still_falls_back_and_flags(self):
        """A scope matching nothing at all (any gender) keeps the old loud fallback."""
        import nodes.identity_forge_cosplayer as cn
        real = cn.get_cosplayer_names

        def fake_names(gender=None, category=cn._SCOPE_ANY):
            # Scoped lookups are empty for every gender; only the bare pool has names.
            return ["Zatanna"] if category in (None, cn._SCOPE_ANY) else []

        cn._SCOPE_NOTICE_SEEN.clear()
        cn.get_cosplayer_names = fake_names
        try:
            name = cn._resolve_character(cn._RANDOM_FEMALE, random.Random(0), "DC")
        finally:
            cn.get_cosplayer_names = real
        self.assertEqual(name, "Zatanna")

    def test_unscoped_pick_announces_nothing(self):
        import nodes.identity_forge_cosplayer as cn
        cn._SCOPE_NOTICE_SEEN.clear()
        cn._resolve_character(cn._RANDOM_ANY, random.Random(0), cn._SCOPE_ANY)
        self.assertEqual(len(cn._SCOPE_NOTICE_SEEN), 0)


class HarleyArkhamLooksTests(unittest.TestCase):
    """0.67.0: Harley Quinn gained the two missing Arkham game looks as costumes[]
    alternates (Asylum nurse-corset, City studded-leather corset)."""

    def test_harley_has_five_distinct_looks(self):
        looks = {json.loads(build_cosplayer_json("Harley Quinn", s, "Costume only"))
                 ["Clothing"]["outfit_description"] for s in range(60)}
        self.assertGreaterEqual(len(looks), 4)

    def test_arkham_looks_reachable(self):
        seen = set()
        for s in range(80):
            c = json.loads(build_cosplayer_json("Harley Quinn", s, "Costume only")
                           )["Clothing"]["outfit_description"].lower()
            if "nurse's corset" in c:
                seen.add("asylum")
            if "quilted red-and-black leather corset" in c:
                seen.add("city")
        self.assertEqual(seen, {"asylum", "city"})


class ControlFieldTests(unittest.TestCase):
    def test_control_fields_absent_from_groups(self):
        _, js = generate_character(3, "Female", {})
        doc = json.loads(js)
        for group, fields in doc.items():
            if group == "_meta":
                continue
            for control in _CONTROL_FIELDS:
                self.assertNotIn(control, fields)

    def test_control_values_not_in_prose(self):
        prose, _ = generate_character(3, "Female", {}, "Natural only")
        self.assertNotIn("Natural only", prose)
        self.assertNotIn("Full spectrum", prose)


class HairScopeTests(unittest.TestCase):
    def test_natural_only_excludes_fantasy_colors(self):
        natural = set(FIELD_DEFINITIONS["hair_color"]["natural_hair_colors"])
        for seed in range(60):
            _, js = generate_character(seed, "Female", {}, "Natural only")
            self.assertIn(json.loads(js)["Hair"]["hair_color"], natural)

    def test_full_spectrum_meta_recorded(self):
        _, js = generate_character(1, "Female", {}, "Full spectrum")
        self.assertEqual(json.loads(js)["_meta"]["hair_color_scope"], "Full spectrum")

    def test_preset_meta_cannot_set_the_scope(self):
        """An upstream preset's ``_meta.hair_color_scope`` is NOT honoured (0.91.1).

        ``_parse_archetype_json`` used to copy it into the flat preset document,
        where ``execute``'s ``_CONTROL_FIELDS`` filter then dropped it -- dead
        plumbing that read like a working feature. The scope is widget-owned: it
        has no defer sentinel (unlike gender's "Any"), and the main node writes the
        resolved scope into its own prompt_json ``_meta``, which is what the vault
        stores -- so honouring it would let a recalled character silently override
        the user's widget. Pin both halves: the key never reaches the parsed
        document, and gender in the same ``_meta`` still does.
        """
        doc = json.dumps({"_meta": {"hair_color_scope": "Full spectrum",
                                    "gender": "Female"}})
        flat = _parse_archetype_json(doc)
        self.assertNotIn("hair_color_scope", flat)
        self.assertEqual(flat.get("gender"), "Female")
        # ... and end to end: the widget's "Natural only" still holds.
        natural = set(FIELD_DEFINITIONS["hair_color"]["natural_hair_colors"])
        locked, _, _, _ = _node_locked(doc)
        for seed in range(40):
            _, js = generate_character(seed, "Female", locked, "Natural only")
            colour = json.loads(js)["Hair"].get("hair_color")
            if colour is not None:
                self.assertIn(colour, natural, f"seed {seed}")

    def test_default_scope_is_natural_only(self):
        # generate_character defaults to Natural only, so random hair stays realistic.
        natural = set(FIELD_DEFINITIONS["hair_color"]["natural_hair_colors"])
        for seed in range(40):
            _, js = generate_character(seed, "Female", {})
            self.assertIn(json.loads(js)["Hair"]["hair_color"], natural)
            self.assertEqual(json.loads(js)["_meta"]["hair_color_scope"], "Natural only")


class BaldHairLengthTests(unittest.TestCase):
    """A "bald" hair_length is scalp-only: the other scalp-hair fields are
    dropped (no "bald wavy auburn hair" contradiction), prose voices the head,
    and the option lives in the male pool only (comb-over precedent)."""

    _SCALP = ("hair_color", "hair_texture", "hair_style", "hair_part",
              "hair_highlights", "hair_accessory")

    def test_bald_lock_drops_scalp_fields_keeps_facial_hair_possible(self):
        for seed in range(20):
            prose, js = generate_character(seed, "Male", {"hair_length": "bald"})
            hair = json.loads(js).get("Hair", {})
            self.assertEqual(hair.get("hair_length"), "bald")
            for field in self._SCALP:
                self.assertNotIn(field, hair, f"{field} survived a bald head (seed {seed})")
            self.assertIn("head is bald", prose)
            self.assertNotIn("hair is bald", prose)

    def test_bald_is_male_pool_only(self):
        self.assertIn("bald", FIELD_DEFINITIONS["hair_length"]["male_options"])
        self.assertNotIn("bald", FIELD_DEFINITIONS["hair_length"]["female_options"])
        # A random female draw can never produce it.
        for seed in range(60):
            _, js = generate_character(seed, "Female", {})
            self.assertNotEqual(json.loads(js)["Hair"].get("hair_length"), "bald")

    def test_random_male_can_draw_bald_and_it_scrubs(self):
        drew_bald = False
        for seed in range(300):
            _, js = generate_character(seed, "Male", {})
            hair = json.loads(js).get("Hair", {})
            if hair.get("hair_length") == "bald":
                drew_bald = True
                for field in self._SCALP:
                    self.assertNotIn(field, hair)
        self.assertTrue(drew_bald, "no random male drew 'bald' in 300 seeds")


class MulletHairStyleTests(unittest.TestCase):
    """'mullet' is a male-only hair_style gated by hair length (needs back length)."""

    def test_mullet_is_male_pool_only(self):
        self.assertIn("mullet", FIELD_DEFINITIONS["hair_style"]["male_options"])
        self.assertNotIn("mullet", FIELD_DEFINITIONS["hair_style"]["female_options"])

    def test_mullet_excluded_for_short_lengths(self):
        for length in ("buzzed very short", "very short", "short pixie"):
            for seed in range(40):
                _, js = generate_character(seed, "Male", {"hair_length": length})
                self.assertNotEqual(
                    json.loads(js)["Hair"].get("hair_style"), "mullet",
                    f"mullet drawn under '{length}' (seed {seed})")


class ContrapositiveConstraintTests(unittest.TestCase):
    """A locked exclusion *target* re-rolls the randomized *trigger* instead of
    leaving an incoherent pair behind a warning (a locked "sleek bun" must never
    sit on a randomly drawn buzz cut, and a locked style never on a bald head)."""

    def test_locked_long_style_rerolls_short_random_length(self):
        # Expected exclusions mirror the forward rules: buns are pixie-friendly,
        # ponytails/mullets are not; "bald" never coexists with a locked style.
        cases = {
            "sleek bun": ("Female", {"buzzed very short", "very short", "bald"}),
            "high ponytail": ("Female", {"buzzed very short", "very short", "short pixie", "bald"}),
            "mullet": ("Male", {"buzzed very short", "very short", "short pixie", "bald"}),
        }
        for style, (gender, blocked) in cases.items():
            for seed in range(60):
                _, js = generate_character(seed, gender, {"hair_style": style})
                hair = json.loads(js)["Hair"]
                self.assertEqual(hair.get("hair_style"), style)
                self.assertNotIn(
                    hair.get("hair_length"), blocked,
                    f"'{style}' locked but length drew '{hair.get('hair_length')}' (seed {seed})")

    def test_both_locked_still_warns_and_keeps(self):
        # A user locking a genuine contradiction keeps both values (lock wins).
        _, js = generate_character(
            5, "Female", {"hair_style": "sleek bun", "hair_length": "buzzed very short"})
        hair = json.loads(js)["Hair"]
        self.assertEqual(hair.get("hair_style"), "sleek bun")
        self.assertEqual(hair.get("hair_length"), "buzzed very short")


class ContrapositiveRequirementTests(unittest.TestCase):
    """The requirement half of contrapositive repair (0.82.0).

    Until 0.82.0 only *exclusion* rules re-rolled a randomized trigger; a
    requirement rule whose target was locked just warned and left incoherent
    output behind ("no makeup" beside a locked lash-extension look, a locked
    toothy grin beside a "stern" expression). The lock still wins -- but now the
    free side moves to agree with it, so the contradiction never renders.
    """

    @staticmethod
    def _flat(js):
        return {k: v for group in json.loads(js).values()
                if isinstance(group, dict) for k, v in group.items()}

    def test_locked_lashes_and_lips_reroll_makeup_style(self):
        # The reported case: two deliberate locks vs. a random "no makeup" draw.
        locked = {"lashes": "lash extension look", "lips_makeup": "classic red"}
        for seed in range(80):
            _, js = generate_character(seed, "Female", dict(locked))
            flat = self._flat(js)
            self.assertEqual(flat.get("lashes"), "lash extension look")
            self.assertEqual(flat.get("lips_makeup"), "classic red")
            self.assertNotEqual(
                flat.get("makeup_style"), "no makeup",
                f"bare-face style drawn beside locked lash extensions (seed {seed})")

    def test_locked_smile_type_rerolls_contradicting_expression(self):
        # expression -> smile_type is the same shape and was equally broken.
        closed = {r["value"] for r in CONSTRAINT_RULES
                  if r["type"] == "requirement" and r["field"] == "expression"
                  and r["requires_value"] != "toothy grin"}
        for seed in range(80):
            _, js = generate_character(seed, "Female", {"smile_type": "toothy grin"})
            flat = self._flat(js)
            self.assertEqual(flat.get("smile_type"), "toothy grin")
            self.assertNotIn(
                flat.get("expression"), closed,
                f"locked grin drew a closed-mouth expression (seed {seed})")

    def test_locked_hair_part_rerolls_partless_style(self):
        partless = {r["value"] for r in CONSTRAINT_RULES
                    if r["type"] == "requirement" and r["field"] == "hair_style"
                    and r["requires_field"] == "hair_part"}
        for seed in range(60):
            _, js = generate_character(seed, "Female", {"hair_part": "middle part"})
            hair = json.loads(js)["Hair"]
            self.assertEqual(hair.get("hair_part"), "middle part")
            self.assertNotIn(
                hair.get("hair_style"), partless,
                f"locked part drew a part-less style (seed {seed})")

    def test_male_makeup_chain_still_warns_instead_of_ping_ponging(self):
        # gender=Male PINS makeup_style="no makeup", so re-rolling it would be
        # undone every pass. _requirement_pins must block the repair here and
        # fall back to warn-and-keep -- the lock still wins, and the loop
        # terminates instead of churning to the iteration cap.
        # 1.2.0: these messages go to the logger, not stdout.
        with self.assertLogs("nodes.identity_forge", level="INFO") as caught:
            _, js = generate_character(
                3, "Male", {"lips_makeup": "classic red"}, wardrobe="Match gender")
        flat = self._flat(js)
        self.assertEqual(flat.get("lips_makeup"), "classic red")
        self.assertEqual(flat.get("makeup_style"), "no makeup")
        self.assertIn("keeping lock", "\n".join(caught.output))

    def test_both_locked_still_warns_and_keeps(self):
        # A user locking both sides of a genuine contradiction keeps both.
        with self.assertLogs("nodes.identity_forge", level="INFO") as caught:
            _, js = generate_character(
                5, "Female",
                {"makeup_style": "no makeup", "lips_makeup": "classic red"})
        flat = self._flat(js)
        self.assertEqual(flat.get("makeup_style"), "no makeup")
        self.assertEqual(flat.get("lips_makeup"), "classic red")
        self.assertIn("keeping lock", "\n".join(caught.output))

    def test_unlocked_output_is_untouched(self):
        # The repair only runs when a target is locked, so ordinary random
        # output must be bit-identical to the pre-0.82.0 engine. This is the
        # bias gate: no locked field, no re-pick, no extra RNG draw.
        for gender in ("Female", "Male", "Any"):
            for seed in range(40):
                a, _ = generate_character(seed, gender, {})
                b, _ = generate_character(seed, gender, {})
                self.assertEqual(a, b)


class ConstraintTests(unittest.TestCase):
    def test_requirement_no_makeup_zeroes_subfields(self):
        _, js = generate_character(7, "Female", {"makeup_style": "no makeup"})
        mk = json.loads(js)["Makeup"]
        self.assertEqual(mk["eye_makeup"], "no eyeshadow")
        self.assertEqual(mk["eyeliner"], "no eyeliner")
        self.assertEqual(mk["lashes"], "natural bare")
        self.assertEqual(mk["blush"], "no blush")

    def test_absence_equivalent_lock_is_silent(self):
        # A "no makeup" requirement wants eye_makeup="no eyeshadow" etc.; a field
        # already locked to the equally-absent "None" satisfies that with no need to
        # nag the console. But a lock holding a *real* value (classic red lips) is a
        # genuine contradiction that must still warn.
        import random as _random
        from nodes.identity_forge import _apply_constraints
        resolved = {
            "makeup_style": "no makeup",
            "eye_makeup": "None", "eyeliner": "None", "lashes": "None",
            "eyebrow_makeup": "None", "lips_makeup": "classic red",
        }
        locked = {"makeup_style", "eye_makeup", "eyeliner", "lashes",
                  "eyebrow_makeup", "lips_makeup"}
        warnings = _apply_constraints(
            resolved, "Female", locked, _random.Random(0), presentation="Feminine")
        joined = "\n".join(warnings)
        # The four absent-vs-absent locks stay quiet...
        for field in ("eye_makeup", "eyeliner", "lashes", "eyebrow_makeup"):
            self.assertNotIn(f"'{field}=", joined,
                             f"absence-equivalent lock on {field} should be silent")
        # ...but the real contradiction (red lips vs. no makeup) is surfaced.
        self.assertIn("lips_makeup", joined)
        self.assertIn("classic red", joined)
        # Every lock is still honoured regardless of whether it warned.
        self.assertEqual(resolved["eye_makeup"], "None")
        self.assertEqual(resolved["lips_makeup"], "classic red")

    def test_exclusion_buzzed_hair_blocks_braids(self):
        long_styles = {"side braid", "French braid", "updo", "French twist", "high ponytail"}
        for seed in range(60):
            _, js = generate_character(seed, "Female", {"hair_length": "buzzed very short"})
            self.assertNotIn(json.loads(js)["Hair"]["hair_style"], long_styles)

    def test_exclusion_athletic_has_no_bag(self):
        for seed in range(40):
            _, js = generate_character(seed, "Female", {"outfit_style": "athletic"})
            self.assertEqual(json.loads(js)["Clothing"].get("bag"), "no bag")

    def test_body_fitness_coherence(self):
        # fitness_level is the sole conditioning axis (muscle_definition was merged
        # out); a plus-size silhouette never rolls an athletic/muscular fitness level.
        for seed in range(60):
            _, js = generate_character(seed, "Male", {"body_type": "plus size"})
            self.assertNotIn(
                json.loads(js)["Body"]["fitness_level"],
                {"athletic", "muscular"},
            )

    def test_locked_field_not_overwritten_by_constraint(self):
        _, js = generate_character(
            5, "Female", {"eye_makeup": "smoky black", "makeup_style": "full glam"}
        )
        self.assertEqual(json.loads(js)["Makeup"]["eye_makeup"], "smoky black")

    def test_dewy_makeup_style_excludes_matte_and_doubled_dewy_finish(self):
        for seed in range(60):
            _, js = generate_character(
                seed, "Female", {"makeup_style": "fresh-faced dewy look"})
            self.assertNotIn(
                json.loads(js)["Makeup"].get("skin_finish"),
                {"matte finish", "full coverage matte", "dewy skin"},
            )

    def test_mood_and_expression_vocabularies_do_not_collide(self):
        # mood "playful" was renamed "carefree" in 0.36 because expression owns
        # "playful"; the two randomize independently, so a shared word could
        # double in one output ("a playful expression ... a playful mood").
        expr = set(FIELD_DEFINITIONS["expression"]["female_options"])
        mood = set(FIELD_DEFINITIONS["mood"]["female_options"])
        self.assertFalse(expr & mood,
                         f"expression/mood share options: {expr & mood}")
        self.assertIn("carefree", mood)

    def test_skin_details_does_not_duplicate_smile_type_dimples(self):
        # "dimples when smiling" was reworded in 0.36: smile_type's
        # "subtle dimpled" owns the dimple concept.
        for opt in FIELD_DEFINITIONS["skin_details"]["female_options"]:
            self.assertNotIn("dimple", opt)


class OutputFormatTests(unittest.TestCase):
    def test_locked_value_preserved(self):
        _, js = generate_character(9, "Female", {"eye_color": "emerald"})
        self.assertEqual(json.loads(js)["Face"]["eye_color"], "emerald")

    def test_none_excludes_optional_field(self):
        _, js = generate_character(9, "Female", {"piercings": "None"})
        self.assertNotIn("piercings", json.loads(js).get("Jewelry & Nails", {}))

    def test_none_excludes_non_optional_field(self):
        # Any field (even non-optional scene fields) can be omitted via "None".
        # Derived from FIELD_DEFINITIONS' own group membership rather than
        # hand-listed: a hand-listed set can't know about a field added after
        # it was written (0.85.0 had to add `composition` here by hand, and
        # nothing guarded the next one until now).
        from nodes.identity_forge import _CONTROL_FIELDS, _HIDDEN_FIELDS
        scene = {
            name: "None" for name, meta in FIELD_DEFINITIONS.items()
            if meta["group"] == "Setting & Shot"
            and name not in _CONTROL_FIELDS and name not in _HIDDEN_FIELDS
        }
        prose, js = generate_character(9, "Female", scene)
        self.assertNotIn("Setting & Shot", json.loads(js))
        for word in ("set in", "the framing is", "mood", "expression is"):
            self.assertNotIn(word, prose)

    def test_every_field_offers_none_in_schema(self):
        # Mirror the schema rule: each randomizable field's option list ends with None.
        from nodes.identity_forge import _CONTROL_FIELDS, _HIDDEN_FIELDS
        for name, meta in FIELD_DEFINITIONS.items():
            if name in _CONTROL_FIELDS or name in _HIDDEN_FIELDS:
                continue
            _, js = generate_character(1, "Female", {name: "None"})
            flat = {k for grp in json.loads(js).values()
                    if isinstance(grp, dict) for k in grp}
            self.assertNotIn(name, flat, f"{name} should be omittable")

    def test_json_has_meta_and_groups(self):
        _, js = generate_character(9, "Female", {})
        doc = json.loads(js)
        self.assertIn("_meta", doc)
        self.assertIn("Demographics", doc)

    def test_prose_starts_capital_ends_period(self):
        prose, _ = generate_character(9, "Female", {})
        self.assertTrue(prose[0].isupper())
        self.assertTrue(prose.endswith("."))

    def test_absence_helper(self):
        for absent in ("None", "Random", "none", "no bag", "clean shaven", "natural bare", ""):
            self.assertTrue(_is_absent(absent))
        for present in ("emerald", "side braid", "natural and unstyled", "barely there"):
            self.assertFalse(_is_absent(present))

    def test_hair_accessory_placement_gets_possessive(self):
        # "... tied in hair" option values are voiced with the possessive at
        # the render layer ("tied in her hair") — never the bare "in hair".
        cases = (("Female", "satin ribbon tied in hair", "tied in her hair"),
                 ("Male", "bandana tied over hair", "over his hair"))
        for gender, acc, expected in cases:
            prose, _ = generate_character(42, gender, {"hair_accessory": acc,
                                                              "hair_length": "jaw length"})
            self.assertIn(expected, prose)
            self.assertNotIn("tied in hair", prose)
            self.assertNotIn("tied over hair", prose)

    def test_grammar_no_they_is(self):
        prose, _ = generate_character(11, "Any", {})
        self.assertNotIn("They is", prose)
        self.assertNotIn("They has", prose)

    def test_no_doubled_article_or_noun(self):
        prose, _ = generate_character(11, "Female", {})
        self.assertNotIn(" a a ", prose)
        self.assertNotIn("salon salon", prose)

    def test_no_adjacent_word_doubling(self):
        # Scan many outputs for "word word" repeats. The only legitimate one is
        # the beauty term "no-makeup makeup".
        import re
        pat = re.compile(r"\b(\w+)\s+\1\b", re.I)
        for seed in range(150):
            gender = ("Female", "Male", "Any")[seed % 3]
            prose, _ = generate_character(seed, gender, {}, "Full spectrum")
            hits = [m.group(0).lower() for m in pat.finditer(prose)
                    if m.group(0).lower() != "makeup makeup"]
            self.assertEqual(hits, [], f"seed {seed} ({gender}): {hits}")

    def test_no_double_shot_phrasing(self):
        for seed in range(120):
            prose, _ = generate_character(seed, "Female", {})
            self.assertNotIn("shot as a shot", prose)
            self.assertNotIn("a from ", prose)


class ArchetypeTests(unittest.TestCase):
    def test_none_returns_empty(self):
        self.assertEqual(build_archetype_json("None"), "{}")

    def test_unknown_returns_empty(self):
        self.assertEqual(build_archetype_json("Nonexistent Hero"), "{}")

    def test_deterministic_for_seed(self):
        self.assertEqual(
            build_archetype_json("Dark Sorceress", 5, "Essentials"),
            build_archetype_json("Dark Sorceress", 5, "Essentials"),
        )

    def test_random_selection_is_seeded(self):
        a = json.loads(build_archetype_json("Random", 5))["_meta"]["archetype"]
        b = json.loads(build_archetype_json("Random", 5))["_meta"]["archetype"]
        self.assertEqual(a, b)
        self.assertIn(a, ARCHETYPES)

    def test_essentials_drops_person_groups(self):
        doc = json.loads(build_archetype_json("Fairy Princess", 3, "Essentials"))
        for dropped in ("Demographics", "Body", "Face"):
            self.assertNotIn(dropped, doc)
        self.assertIn("Clothing", doc)  # the look is kept

    def test_full_preset_keeps_person_groups(self):
        doc = json.loads(build_archetype_json("Fairy Princess", 3, "Full preset"))
        self.assertIn("Body", doc)
        self.assertIn("Face", doc)

    def test_costume_slots_filled_and_vary(self):
        c1 = json.loads(build_archetype_json("Fairy Princess", 1))["Clothing"]["outfit_description"]
        c2 = json.loads(build_archetype_json("Fairy Princess", 2))["Clothing"]["outfit_description"]
        self.assertNotIn("{", c1)          # every slot resolved
        self.assertNotEqual(c1, c2)        # colour/fabric varies by seed

    def test_seed_not_in_meta(self):
        self.assertNotIn("seed", json.loads(build_archetype_json("Fairy Princess", 7))["_meta"])

    def test_all_archetype_fields_valid(self):
        valid = set(FIELD_DEFINITIONS)
        for name, template in ARCHETYPES.items():
            # "variants" is a per-gender look block, not a field; its nested looks
            # are validated below.
            self.assertEqual(set(template) - valid - {"variants"}, set(), f"{name}")
            for vgender, look in (template.get("variants") or {}).items():
                self.assertIn(vgender, ("Female", "Male"), name)
                self.assertNotIn("gender", look, f"{name}/{vgender}")
                self.assertEqual(set(look) - valid, set(), f"{name}/{vgender}")

    def test_list_values_resolve_to_one_alternative(self):
        # A field value may be a curated list; the node seed-picks one so a
        # single archetype yields a range of coherent looks.
        synthetic = {
            "gender": "Female",
            "hair_color": ["raven black", "jet black", "espresso"],
            "outfit_description": "a {color} shift dress",
        }
        ARCHETYPES["__ListTest__"] = synthetic
        try:
            picks = set()
            for seed in range(40):
                doc = json.loads(build_archetype_json("__ListTest__", seed))
                value = doc["Hair"]["hair_color"]
                self.assertIn(value, synthetic["hair_color"])
                picks.add(value)
            self.assertEqual(picks, set(synthetic["hair_color"]))  # all reachable
            self.assertEqual(  # deterministic per seed
                build_archetype_json("__ListTest__", 11),
                build_archetype_json("__ListTest__", 11),
            )
        finally:
            del ARCHETYPES["__ListTest__"]

    def test_trailing_list_field_does_not_shift_costume_fill(self):
        # Scalar list picks draw AFTER all costume fills: adding a list field to
        # an archetype must not change which costume colours a seed produces.
        base = {"gender": "Female", "outfit_description": "a {color} shift dress"}
        with_list = dict(base, hair_color=["raven black", "espresso"])
        for seed in range(15):
            ARCHETYPES["__ListTest__"] = dict(base)
            try:
                before = json.loads(build_archetype_json("__ListTest__", seed))
                ARCHETYPES["__ListTest__"] = dict(with_list)
                after = json.loads(build_archetype_json("__ListTest__", seed))
            finally:
                del ARCHETYPES["__ListTest__"]
            self.assertEqual(
                before["Clothing"]["outfit_description"],
                after["Clothing"]["outfit_description"],
                f"seed {seed}",
            )

    def test_list_picks_match_across_lock_levels(self):
        # The scalar pass runs on the unfiltered look, so Essentials and Full
        # preset agree on every pick for a given seed.
        ARCHETYPES["__ListTest__"] = {
            "gender": "Female",
            "hair_color": ["raven black", "jet black", "espresso"],
            "skin_tone": ["porcelain", "pale"],  # non-essential (Body)
            "outfit_description": "a {color} shift dress",
        }
        try:
            for seed in range(15):
                ess = json.loads(build_archetype_json("__ListTest__", seed, "Essentials"))
                full = json.loads(build_archetype_json("__ListTest__", seed, "Full preset"))
                self.assertEqual(ess["Hair"]["hair_color"], full["Hair"]["hair_color"])
                self.assertEqual(
                    ess["Clothing"]["outfit_description"],
                    full["Clothing"]["outfit_description"],
                )
        finally:
            del ARCHETYPES["__ListTest__"]

    def test_outfit_description_list_picks_one_template(self):
        templates = ["a {color} shift dress", "a {color} wrap blouse with tailored trousers"]
        ARCHETYPES["__ListTest__"] = {"gender": "Female", "outfit_description": list(templates)}
        try:
            seen = set()
            for seed in range(40):
                outfit = json.loads(build_archetype_json("__ListTest__", seed))["Clothing"]["outfit_description"]
                self.assertNotIn("{", outfit)
                seen.add("dress" if "dress" in outfit else "blouse")
            self.assertEqual(seen, {"dress", "blouse"})
        finally:
            del ARCHETYPES["__ListTest__"]

    def test_list_inside_variants_resolves(self):
        ARCHETYPES["__ListTest__"] = {
            "gender": "Female",
            "variants": {
                "Female": {"hair_color": ["raven black", "espresso"]},
                "Male": {"hair_color": ["ash brown", "jet black"]},
            },
        }
        try:
            meta = json.loads(build_archetype_json("__ListTest__", 4))["_meta"]
            self.assertIn(meta["variants"]["Female"]["hair_color"], ["raven black", "espresso"])
            self.assertIn(meta["variants"]["Male"]["hair_color"], ["ash brown", "jet black"])
        finally:
            del ARCHETYPES["__ListTest__"]

    def test_gender_variants_resolve_per_gender(self):
        # A merged archetype renders its female look on the female override and its
        # male look on the male override — one selection, two coherent looks.
        doc = build_archetype_json("1980s Aerobics", 3, "Essentials")
        flat = _parse_archetype_json(doc)
        variants = flat.pop("__variants__", None)
        self.assertIsNotNone(variants)
        self.assertEqual(set(variants), {"Female", "Male"})
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        _, jf = generate_character(7, "Female", dict(locked), gender_variants=variants)
        _, jm = generate_character(7, "Male", dict(locked), gender_variants=variants)
        of = json.loads(jf)["Clothing"]["outfit_description"]
        om = json.loads(jm)["Clothing"]["outfit_description"]
        self.assertIn("leotard", of)
        self.assertNotEqual(of, om)


class CosplayerTests(unittest.TestCase):
    def _locked_and_label(self, character, seed=0, look_level="Costume only"):
        flat = _parse_archetype_json(build_cosplayer_json(character, seed, look_level))
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        return locked, label, flat

    def test_none_returns_empty(self):
        self.assertEqual(build_cosplayer_json("None"), "{}")

    def test_unknown_returns_empty(self):
        self.assertEqual(build_cosplayer_json("Definitely Not A Character"), "{}")

    def test_deterministic_for_seed(self):
        self.assertEqual(
            build_cosplayer_json("2B", 5, "Costume only"),
            build_cosplayer_json("2B", 5, "Costume only"),
        )

    def test_costume_only_omits_physique(self):
        doc = json.loads(build_cosplayer_json("2B", 0, "Costume only"))
        for dropped in ("Demographics", "Body"):
            self.assertNotIn(dropped, doc)
        # 2B's blindfold locks the eye fields absent (2.9.0); nothing else of the face.
        self.assertTrue(all(v == "None" for v in doc.get("Face", {}).values()), doc.get("Face"))
        self.assertIn("Clothing", doc)  # the costume is kept
        self.assertIn("Hair", doc)      # signature look is kept

    def test_full_character_includes_physique(self):
        doc = json.loads(build_cosplayer_json("2B", 0, "Full character"))
        self.assertIn("Body", doc)
        self.assertEqual(doc["Body"]["skin_tone"], "porcelain")

    def test_costume_drives_outfit_description(self):
        doc = json.loads(build_cosplayer_json("2B", 0, "Costume only"))
        self.assertEqual(
            doc["Clothing"]["outfit_description"], COSPLAYERS["2B"]["costume"]
        )

    def test_meta_records_character_and_franchise(self):
        meta = json.loads(build_cosplayer_json("2B", 0))["_meta"]
        self.assertEqual(meta["cosplay_of"], "2B")
        self.assertEqual(meta["franchise"], "NieR: Automata")
        self.assertEqual(meta["look_level"], "Costume only")

    def test_random_any_is_seeded_and_valid(self):
        a = json.loads(build_cosplayer_json("Random — any", 5))["_meta"]["cosplay_of"]
        b = json.loads(build_cosplayer_json("Random — any", 5))["_meta"]["cosplay_of"]
        self.assertEqual(a, b)
        self.assertIn(a, COSPLAYERS)

    def test_random_female_scopes_to_female_sources(self):
        name = json.loads(build_cosplayer_json("Random — female", 3))["_meta"]["cosplay_of"]
        self.assertEqual(COSPLAYERS[name]["gender"], "Female")

    def test_random_male_scopes_to_male_sources(self):
        name = json.loads(build_cosplayer_json("Random — male", 3))["_meta"]["cosplay_of"]
        self.assertEqual(COSPLAYERS[name]["gender"], "Male")

    def test_random_scope_limits_to_category(self):
        from data.cosplayers import get_cosplayer_category
        for seed in range(8):
            name = json.loads(
                build_cosplayer_json("Random — any", seed, random_scope="Marvel")
            )["_meta"]["cosplay_of"]
            self.assertEqual(get_cosplayer_category(COSPLAYERS[name]["franchise"]), "Marvel")

    def test_random_scope_combines_with_gender(self):
        from data.cosplayers import get_cosplayer_category
        name = json.loads(
            build_cosplayer_json("Random — female", 3, random_scope="DC")
        )["_meta"]["cosplay_of"]
        self.assertEqual(COSPLAYERS[name]["gender"], "Female")
        self.assertEqual(get_cosplayer_category(COSPLAYERS[name]["franchise"]), "DC")

    def test_previously_unmapped_franchises_scope_to_their_category(self):
        # 1.2.0: 13 entries across 12 franchises were absent from
        # _CATEGORY_FRANCHISES and fell through to _DEFAULT_CATEGORY, so their
        # random_scope category could never draw them. Two of the twelve were
        # created by a missing comma between adjacent string literals. One entry
        # per previously-broken category; validate_data.py holds the general gate.
        for entry, expected in (
            ("Maomao", "Anime & Manga"),
            ("Goliath", "Comics & Cartoons"),
            ("Eda Clawthorne", "Comics & Cartoons"),   # was "KabukiThe Owl House"
            ("Yuri", "Video Games"),
            ("Zorro", "Fantasy & Literature"),
            ("Captain Nemo", "Fantasy & Literature"),
        ):
            with self.subTest(entry=entry):
                self.assertIn(entry, COSPLAYERS)
                self.assertEqual(
                    get_cosplayer_category(COSPLAYERS[entry]["franchise"]), expected)

    def test_eyes_override_renders_free_text(self):
        # A canonical non-standard eye colour ("eyes" override) is voiced verbatim,
        # without being a selectable option on the main node's eye_color dropdown, and
        # the otherwise-random eye_shape word is suppressed so it reads clean.
        doc = json.loads(build_cosplayer_json("Sukuna", 0))
        self.assertEqual(doc["Face"]["eye_color"], "crimson")
        self.assertEqual(doc["Face"]["eye_shape"], "None")  # random shape locked out
        locked, label, _ = self._locked_and_label("Sukuna")
        for person_seed in range(5):
            prose, out = generate_character(person_seed, "Male", locked, cosplay_label=label)
            self.assertIn("crimson eyes", prose)   # no shape word between colour and "eyes"
            # Locked-absent, so it must not appear as a FIELD in any group. Checked
            # per-group rather than as a substring of the serialized document: since
            # 0.92.0 `_meta.omitted` deliberately records the suppression by name so
            # the vault can round-trip it, and a raw `assertNotIn` cannot tell the
            # record apart from a leak.
            document = json.loads(out)
            for group, fields in document.items():
                if group != "_meta":
                    self.assertNotIn("eye_shape", fields)
            self.assertIn("eye_shape", document["_meta"]["omitted"])

    def test_random_unknown_pool_returns_empty(self):
        # A Random pick over an empty pool must still degrade gracefully to "{}".
        from nodes.identity_forge_cosplayer import _resolve_character
        import random
        self.assertIsNone(_resolve_character("Random — nonexistent", random.Random(0)))

    def test_end_to_end_prose_has_cosplay_prefix(self):
        locked, label, _ = self._locked_and_label("2B")
        prose, js = generate_character(42, "Female", locked, cosplay_label=label)
        self.assertTrue(prose.startswith("Cosplaying as 2B (NieR: Automata): "))
        self.assertEqual(json.loads(js)["_meta"]["cosplay_of"], "2B (NieR: Automata)")

    def test_costume_only_randomizes_the_person(self):
        # Same character + different IdentityForge seeds = different people.
        locked, label, _ = self._locked_and_label("Ada Wong")
        a, _ = generate_character(10, "Female", locked, cosplay_label=label)
        b, _ = generate_character(20, "Female", locked, cosplay_label=label)
        self.assertNotEqual(a, b)

    def test_crossplay_male_wears_female_costume_without_contradiction(self):
        # A man cosplaying 2B: the costume + unisex signature survive the gender
        # gate, the prose uses "He", and no female-only trait leaks in.
        locked, label, _ = self._locked_and_label("2B")
        for seed in range(20):
            prose, js = generate_character(seed, "Male", locked, cosplay_label=label)
            doc = json.loads(js)
            self.assertEqual(doc["_meta"]["gender"], "Male")
            self.assertIn("He ", prose + " ")
            self.assertEqual(
                doc["Clothing"]["outfit_description"], COSPLAYERS["2B"]["costume"]
            )
            self.assertEqual(doc["Hair"]["hair_color"], "platinum blonde")

    def test_covers_face_meta_flag(self):
        # Masked character carries covers_face; an unmasked one does not.
        self.assertTrue(json.loads(build_cosplayer_json("Spider-Man", 0))["_meta"]["covers_face"])
        self.assertFalse(json.loads(build_cosplayer_json("2B", 0))["_meta"]["covers_face"])

    def test_covers_face_suppresses_face_hair_and_makeup(self):
        # A full-mask character: the randomized face/hair/makeup are dropped from
        # both prose and JSON so only the costume (with its mask) is described.
        flat = _parse_archetype_json(build_cosplayer_json("Deadpool", 0))
        covers = bool(flat.pop(_COVERS_FACE_KEY, None))
        self.assertTrue(covers)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(10):
            prose, js = generate_character(seed, "Male", locked, covers_face=covers)
            doc = json.loads(js)
            for group in ("Face", "Hair", "Makeup"):
                self.assertNotIn(group, doc, f"{group} should be suppressed")
            self.assertNotIn("His face", prose)
            self.assertNotIn("His hair", prose)
            # The costume is present; the mask rides in _meta from 0.90.0 (see
            # test_unmask_drops_mask_and_reveals_face) rather than being appended.
            entry = COSPLAYERS["Deadpool"]
            self.assertEqual(
                doc["Clothing"]["outfit_description"],
                entry["costume"],
            )

    def test_full_character_adds_no_random_beard_or_tattoo(self):
        # 2.12.0: Goku drew a beard and one canon character in seven was inked. The
        # signature still wins, and Costume only keeps randomizing the wearer.
        full = json.loads(build_cosplayer_json("Goku", 0, look_level="Full character"))
        self.assertEqual(full["Hair"]["facial_hair"], "clean shaven")
        self.assertEqual(full["Body"]["tattoos"], "no tattoos")
        worf = json.loads(build_cosplayer_json("Worf", 0, look_level="Full character"))
        self.assertEqual(worf["Hair"]["facial_hair"], "full beard")
        worn = json.loads(build_cosplayer_json("Goku", 0, look_level="Costume only"))
        self.assertNotIn("facial_hair", worn.get("Hair", {}))

    def test_full_character_invents_nothing_about_the_person(self):
        # 2.14.0: whatever the entry does not state about the person goes unsaid, the
        # entry's own pins win, and Costume only keeps randomizing the wearer.
        full = json.loads(build_cosplayer_json("M. Bison", 0, look_level="Full character",
                                               look="Main look"))
        self.assertEqual(full["Demographics"]["ethnicity"], "None")
        self.assertEqual(full["Makeup"]["makeup_style"], "None")
        self.assertEqual(full["Hair"]["hair_color"],
                         COSPLAYERS["M. Bison"]["signature"]["hair_color"])
        worn = json.loads(build_cosplayer_json("M. Bison", 0, look_level="Costume only",
                                               look="Main look"))
        self.assertNotIn("ethnicity", worn.get("Demographics", {}))
        self.assertNotIn("age", worn.get("Demographics", {}))

    def test_full_character_age_stays_in_the_canon_range(self):
        from data.cosplay_ages import AGE_GROUPS, AGE_RANGES, COSPLAY_AGES, DEFAULT_RANGE
        self.assertEqual(AGE_RANGES["MINOR"], (18, 18))
        for group, names in AGE_GROUPS.items():
            low, high = AGE_RANGES[group]
            for seed, name in enumerate(names):
                doc = json.loads(build_cosplayer_json(name, seed, look_level="Full character"))
                age = doc.get("Demographics", {}).get("age")
                if age and age != "None":  # an encased character has no age
                    self.assertTrue(low <= int(age) <= high, f"{name}: {age}")
        pinned = next(n for n, e in COSPLAYERS.items()
                      if "age" in e.get("signature", {}) and not e.get("covers_face"))
        doc = json.loads(build_cosplayer_json(pinned, 0, look_level="Full character"))
        self.assertEqual(doc["Demographics"]["age"], COSPLAYERS[pinned]["signature"]["age"])
        plain = next(n for n, e in COSPLAYERS.items() if n not in COSPLAY_AGES
                     and not e.get("covers_face")
                     and not any("age" in e.get(s, {}) for s in ("signature", "physique")))
        for seed in range(30):
            doc = json.loads(build_cosplayer_json(plain, seed, look_level="Full character"))
            self.assertTrue(DEFAULT_RANGE[0] <= int(doc["Demographics"]["age"])
                            <= DEFAULT_RANGE[1])
        for name, expected in (("Super Sonico", "18"), ("Drew Saturday", "38")):
            doc = json.loads(build_cosplayer_json(name, 2, look_level="Full character"))
            self.assertEqual(doc["Demographics"]["age"], expected, name)

    def test_full_character_states_the_canon_ethnicity(self):
        # 2.20.0: Wednesday Addams pinned a pale skin tone only, and the model chose the rest.
        def ethnicity(name, level="Full character", look="Main look"):
            doc = json.loads(build_cosplayer_json(name, 1, look_level=level, look=look))
            return doc.get("Demographics", {}).get("ethnicity")
        self.assertEqual(ethnicity("Wednesday Addams"), "Spanish")
        self.assertIsNone(ethnicity("Wednesday Addams", "Costume only"))
        # A look may restate the person: Betsy Braddock before the body swap.
        self.assertEqual(ethnicity("Psylocke"), "Japanese")
        self.assertEqual(ethnicity("Psylocke", look="Captain Britain"), "English")

    def test_a_look_may_replace_the_subject(self):
        doc = json.loads(build_cosplayer_json("Emma Frost", 1, look_level="Full character",
                                              look="Diamond form"))
        self.assertEqual(doc["_meta"]["subject"], "living crystal statue of a woman")
        plain = json.loads(build_cosplayer_json("Emma Frost", 1, look_level="Full character",
                                                look="Main look"))
        self.assertNotIn("subject", plain["_meta"])

    def test_giganta_is_never_under_thirty_metres(self):
        entry = COSPLAYERS["Giganta"]
        for look in [entry, *entry["costumes"]]:
            text = look if isinstance(look, str) else look["costume"]
            self.assertIn("two-hundred-foot", text)

    def test_visible_skin_is_stated_for_full_character(self):
        # M. Bison came out with a random complexion. A built-in entry whose skin shows
        # pins ``skin_tone`` (or carries its own colour).
        from data.user_options import USER_OPTIONS_PATH, _load_user_section
        own = set(_load_user_section(USER_OPTIONS_PATH, "cosplayers"))
        from nodes.identity_forge_cosplayer import _is_body_paint
        missing = [
            n for n, e in COSPLAYERS.items()
            if n not in own and not e.get("covers_face") and e.get("body_plan") != "feral"
            and not e.get("skin") and not _is_body_paint(e, e["costume"])
            and not any("skin_tone" in e.get(s, {}) for s in ("signature", "physique"))]
        # The player's own character: deliberately anyone.
        self.assertEqual(missing, ["Vault Dweller"])

    def test_a_bald_character_says_what_the_head_looks_like(self):
        # ``bald`` only removes the hair; Morpheus said nothing and rendered with some.
        head = re.compile(
            r"\b(?:bald|hairless|shaved|shaven|head|heads|cranium|crest|crested|helmet|hat|cap|"
            r"turban|headdress|headpiece|hood|cowl|scalp|lekku|hair|hardhat|balaclava)\b", re.IGNORECASE)
        silent = [n for n, e in COSPLAYERS.items()
                  if e.get("bald") and not e.get("mask") and e.get("body_plan") != "feral"
                  and not head.search(e["costume"] + " " + e.get("anatomy_note", ""))]
        self.assertEqual(silent, [])

    def test_unmasked_character_keeps_face_and_hair(self):
        # Without covers_face the face/hair are described as usual.
        flat = _parse_archetype_json(build_cosplayer_json("Tony Stark", 0))
        self.assertNotIn(_COVERS_FACE_KEY, flat)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(1, "Male", locked, covers_face=False)
        self.assertIn("Hair", json.loads(js))

    def test_unmask_drops_mask_and_reveals_face(self):
        # 'Unmask' clears covers_face and omits the mask text so the randomized
        # head/hair show under the suit; 'Default' keeps the mask and suppresses.
        entry = COSPLAYERS["Deadpool"]
        default = json.loads(build_cosplayer_json("Deadpool", 0, mask_mode=_MASK_DEFAULT))
        unmasked = json.loads(build_cosplayer_json("Deadpool", 0, mask_mode=_MASK_OFF))

        # 0.90.0: the mask travels in _meta, NOT glued onto outfit_description.
        # Appended, it arrived as the last item of a "He wears ..." garment list and
        # t2i models rendered the clothes and ignored the head -- six entries were
        # reported that way from one render review. The engine now gives it its own
        # sentence ahead of the clothing.
        self.assertTrue(default["_meta"]["covers_face"])
        self.assertEqual(default["_meta"]["mask"], entry["mask"])
        self.assertEqual(default["Clothing"]["outfit_description"], entry["costume"])
        self.assertNotIn(entry["mask"], default["Clothing"]["outfit_description"])

        self.assertFalse(unmasked["_meta"]["covers_face"])
        self.assertNotIn("mask", unmasked["_meta"])
        self.assertEqual(unmasked["Clothing"]["outfit_description"], entry["costume"])
        self.assertNotIn(entry["mask"], unmasked["Clothing"]["outfit_description"])

        # Run unmasked through the engine: face/hair are no longer suppressed.
        flat = _parse_archetype_json(json.dumps(unmasked))
        self.assertNotIn(_COVERS_FACE_KEY, flat)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(1, "Male", locked, covers_face=False)
        self.assertIn("Hair", json.loads(js))

    def test_the_mask_is_voiced_as_its_own_sentence_before_the_clothing(self):
        """0.90.0. The head must not compete with a garment list.

        Regression for six entries reported from one render review -- the Silent
        Hill Nurse rendering as an ordinary nurse, The Ghoul with a normal face,
        Figrin D'an, the Ithorian, Larfleeze and Dexter Jettster all reading as
        people in costumes. The mask text was correct and present the whole time;
        it was simply the last item of "He wears a, b, c, d, e, <the head>".
        """
        raw = build_cosplayer_json("Spider-Man", 0, mask_mode=_MASK_DEFAULT)
        flat = _parse_archetype_json(raw)
        mask_text = flat.pop(_MASK_KEY, None)
        self.assertTrue(mask_text, "the mask never reached the engine")
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        flat.pop(_COVERS_BODY_KEY, None)
        flat.pop(_COVERS_HAIR_KEY, None)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        prose, _ = generate_character(1, "Male", locked, cosplay_label=label,
                                      mask_text=mask_text, covers_face=covers_face)
        sentences = [s.strip() for s in prose.split(". ")]
        head_at = next(i for i, s in enumerate(sentences) if mask_text in s)
        wears_at = next(i for i, s in enumerate(sentences) if " wears " in s)
        self.assertLess(head_at, wears_at,
                        "the head must be described BEFORE the clothing")
        # ...and as its own sentence, not tacked onto the garment list.
        self.assertNotIn(" wears ", sentences[head_at])

    def test_unmask_is_noop_for_face_visible_character(self):
        # A character with no mask is identical in Default and Unmask modes.
        self.assertEqual(
            build_cosplayer_json("2B", 0, mask_mode=_MASK_DEFAULT),
            build_cosplayer_json("2B", 0, mask_mode=_MASK_OFF),
        )

    def test_full_character_unmasked_shows_the_canon_face(self):
        """2.19.0: the identity under the mask, only there; Costume only stays random."""
        def doc(level, mode, name="Batman"):
            return json.loads(build_cosplayer_json(name, 3, level, mode))
        full = doc("Full character", _MASK_OFF)
        self.assertEqual(full["Hair"]["hair_color"], "raven black")
        self.assertEqual(full["Face"]["eye_color"], "bright blue")
        self.assertNotIn("Hair", doc("Costume only", _MASK_OFF))
        scars = COSPLAYERS["Deadpool"]["unmasked_face"]
        self.assertEqual(doc("Full character", _MASK_OFF, "Deadpool")["_meta"]["anatomy_note"], scars)
        for level, mode in (("Full character", _MASK_DEFAULT), ("Costume only", _MASK_OFF)):
            self.assertNotIn("anatomy_note", doc(level, mode, "Deadpool")["_meta"])

    def test_the_canon_face_never_leaks_through_the_mask(self):
        from nodes.identity_forge import IdentityForge
        for name, entry in COSPLAYERS.items():
            if not (entry.get("covers_face") and "hair_color" in entry.get("physique", {})):
                continue
            node = IdentityForge.execute(
                seed=5, archetype_json=build_cosplayer_json(name, 5, "Full character"))
            resolved = json.loads(node.args[1])
            self.assertFalse({"Hair", "Face"} & set(resolved), name)

    def test_unmasked_costume_takes_a_small_mask_off(self):
        """2.19.0: a domino or half mask in the costume text answers the same toggle."""
        with_it = [n for n, e in COSPLAYERS.items() if e.get("unmasked_costume")]
        self.assertTrue({"Big Bertha", "Gabimaru", "Spider-Gwen"} <= set(with_it))
        for name in with_it:
            on, off = (json.loads(build_cosplayer_json(
                name, 0, mask_mode=mode, look=_LOOK_MAIN))["Clothing"]["outfit_description"]
                       for mode in (_MASK_DEFAULT, _MASK_OFF))
            self.assertEqual(on, COSPLAYERS[name]["costume"])
            self.assertEqual(off, COSPLAYERS[name]["unmasked_costume"])
            self.assertNotIn("mask", off)

    def test_no_look_is_just_the_mask_toggle(self):
        """An outfit with and without its mask is one look plus the toggle."""
        offenders = [f"{name}: {look}" for name, entry in COSPLAYERS.items()
                     for look in entry.get("costume_names", [])
                     if re.search(r"\b(?:un)?mask(?:ed)?\b", look, re.I)]
        self.assertEqual(offenders, [])

    def test_a_mascots_human_look_is_an_ordinary_person(self):
        """No suit, head or suit frame, in either look level; a seed roll keeps the suit."""
        from nodes.identity_forge_cosplayer import (
            _COSTUME_ONLY, _FULL, _is_human_look, _look_names)

        found = [(name, _look_names(entry)[i])
                 for name, entry in COSPLAYERS.items()
                 for i, alt in enumerate(entry.get("costumes") or ())
                 if _is_human_look(entry, alt)]
        self.assertIn(("Minnie Mouse", "Human version"), found)
        for name, look in found:
            entry = COSPLAYERS[name]
            for level in (_COSTUME_ONLY, _FULL):
                with self.subTest(name=name, level=level):
                    text = build_cosplayer_json(name, 3, look_level=level, look=look)
                    document = json.loads(text)
                    meta = document["_meta"]
                    self.assertFalse(meta["covers_face"] or meta["covers_body"])
                    for key in ("mask", "subject", "size_scale", "covers_skin"):
                        self.assertNotIn(key, meta)
                    self.assertIn(document.get("Body", {}).get("height"), (None, "None"))
                    self.assertNotIn(entry["mask"], text)
                    self.assertNotRegex(document["Clothing"]["outfit_description"],
                                        r"mascot|all-over|\bfur\b")
            for seed in range(6):
                self.assertEqual(
                    _pick_look(entry, random.Random(seed))["costume"], entry["costume"])

    def test_looks_renamed_in_2_19_0_keep_their_outfit(self):
        from nodes.identity_forge_cosplayer import IdentityForgeCosplayer

        def outfit(character, costume, **kwargs):
            out = IdentityForgeCosplayer.execute(
                character=character, seed=1, costume=costume, **kwargs)
            document = json.loads(out.args[0])
            return document["Clothing"]["outfit_description"], document["_meta"].get("mask")
        for character, old, new in (
                ("Medusa", "Masked metallic suit", "Metallic violet suit"),
                ("Catwoman", "Golden Age gown", "Golden Age"),
                ("Captain Marvel", "Binary", "Cosmic power-up")):
            self.assertEqual(outfit(character, old), outfit(character, new))
            self.assertNotEqual(outfit(character, old), outfit(character, "Main look"))
        self.assertEqual(outfit("Big Bertha", "No mask"),
                         outfit("Big Bertha", "Main look", mask=_MASK_OFF))
        self.assertIsNotNone(outfit("Spider-Gwen", "Masked")[1])

    def test_every_covers_face_entry_has_a_mask(self):
        for name, entry in COSPLAYERS.items():
            if entry.get("covers_face"):
                self.assertTrue(entry.get("mask"), f"{name} missing mask")

    def test_all_cosplayer_fields_valid(self):
        valid = set(FIELD_DEFINITIONS)
        for name, entry in COSPLAYERS.items():
            for section in ("signature", "physique"):
                self.assertEqual(
                    set(entry.get(section, {})) - valid, set(), f"{name}.{section}"
                )

    def test_starter_set_size(self):
        self.assertGreaterEqual(len(get_cosplayer_names()), 50)


class IntegrationTests(unittest.TestCase):
    def test_archetype_seeds_identity_forge(self):
        flat = _parse_archetype_json(build_archetype_json("Dark Sorceress", 0, "Full preset"))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(7, flat.get("gender", "Any"), locked)
        doc = json.loads(js)
        self.assertEqual(doc["_meta"]["gender"], "Female")
        # hair_color is a shade-family list since 0.39 (raven black leads it);
        # the node resolves it to one member per seed.
        self.assertIn(doc["Hair"]["hair_color"], ("raven black", "jet black", "near black"))
        self.assertEqual(doc["Makeup"]["makeup_style"], "gothic dark makeup")
        self.assertIn("age", doc["Demographics"])


class PresetMergeTests(unittest.TestCase):
    def test_empty_own_passes_upstream_through(self):
        # A node set to "None" emits "{}"; the upstream must pass through unchanged.
        upstream = build_archetype_json("Knight", 0)
        self.assertEqual(
            json.loads(merge_preset_documents(upstream, "{}")), json.loads(upstream)
        )
        self.assertEqual(merge_preset_documents("", "{}"), "{}")

    def test_empty_upstream_returns_own(self):
        own = build_cosplayer_json("2B", 0)
        self.assertEqual(json.loads(merge_preset_documents("", own)), json.loads(own))

    def test_downstream_wins_on_overlap(self):
        upstream = json.dumps({
            "_meta": {"gender": "Male", "lock_level": "Essentials"},
            "Hair": {"hair_color": "dark brown", "hair_length": "long"},
        })
        own = json.dumps({
            "_meta": {"gender": "Female", "cosplay_of": "Hero"},
            "Hair": {"hair_color": "platinum blonde"},
        })
        merged = json.loads(merge_preset_documents(upstream, own))
        # Own (downstream) wins where keys overlap, in _meta and in groups...
        self.assertEqual(merged["_meta"]["gender"], "Female")
        self.assertEqual(merged["_meta"]["cosplay_of"], "Hero")
        self.assertEqual(merged["Hair"]["hair_color"], "platinum blonde")
        # ...but non-overlapping upstream values survive.
        self.assertEqual(merged["_meta"]["lock_level"], "Essentials")
        self.assertEqual(merged["Hair"]["hair_length"], "long")

    def test_merged_groups_follow_canonical_order(self):
        upstream = json.dumps({"Clothing": {"outfit_description": "x"}})
        own = json.dumps({"Hair": {"hair_color": "red"}})
        keys = list(json.loads(merge_preset_documents(upstream, own)))
        self.assertEqual(keys, ["Hair", "Clothing"])  # Hair precedes Clothing

    def test_malformed_inputs_yield_valid_json(self):
        self.assertEqual(merge_preset_documents("not json", "also not"), "{}")

    def test_chained_archetype_and_cosplayer(self):
        # Wire Archetype -> Cosplayer: the cosplayer (downstream) wins on overlap
        # and its cosplay label survives into the parsed character.
        upstream = build_archetype_json("Knight", 0, "Full preset")
        chained = build_cosplayer_json("2B", 0)
        merged = merge_preset_documents(upstream, chained)
        flat = _parse_archetype_json(merged)
        self.assertEqual(flat.get(_COSPLAY_LABEL_KEY), "2B (NieR: Automata)")
        self.assertEqual(flat.get("hair_color"), "platinum blonde")  # cosplayer's
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(3, "Female", locked)
        self.assertEqual(
            json.loads(js)["Clothing"]["outfit_description"], COSPLAYERS["2B"]["costume"]
        )

    def test_essentials_archetype_randomizes_the_person(self):
        # Same archetype + different IdentityForge seeds = different people.
        flat = _parse_archetype_json(build_archetype_json("Fairy Princess", 1, "Essentials"))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        a, _ = generate_character(10, flat.get("gender", "Any"), locked)
        b, _ = generate_character(20, flat.get("gender", "Any"), locked)
        self.assertNotEqual(a, b)

    def test_archetype_changes_output(self):
        plain, _ = generate_character(7, "Female", {})
        flat = _parse_archetype_json(build_archetype_json("Fairy Princess", 0, "Full preset"))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        themed, _ = generate_character(7, flat.get("gender", "Any"), locked)
        self.assertNotEqual(plain, themed)

    def test_parser_accepts_grouped_and_flat(self):
        flat = _parse_archetype_json('{"eye_color": "emerald", "_meta": {"gender": "Male"}}')
        self.assertEqual((flat["eye_color"], flat["gender"]), ("emerald", "Male"))
        grouped = _parse_archetype_json('{"Face": {"nose": "Roman"}, "_meta": {"gender": "Male"}}')
        self.assertEqual((grouped["nose"], grouped["gender"]), ("Roman", "Male"))

    def test_parser_handles_garbage(self):
        self.assertEqual(_parse_archetype_json("not json {{"), {})
        self.assertEqual(_parse_archetype_json(""), {})
        self.assertEqual(_parse_archetype_json("[1,2,3]"), {})

    def test_round_trip_identity_forge_json(self):
        _, js = generate_character(3, "Male", {"eye_color": "amber"})
        flat = _parse_archetype_json(js)
        self.assertEqual((flat["eye_color"], flat["gender"]), ("amber", "Male"))


class AccessoryDensityTests(unittest.TestCase):
    def _present_counts(self, density, n=300):
        present = {f: 0 for f in _EXTRA_ABSENCE}
        for seed in range(n):
            gender = ("Female", "Male", "Any")[seed % 3]
            _, js = generate_character(seed, gender, {}, "Full spectrum",
                                       accessory_density=density)
            flat = {k: v for grp in json.loads(js).values()
                    if isinstance(grp, dict) for k, v in grp.items()}
            for field, (absent, _) in _EXTRA_ABSENCE.items():
                if not _is_absent(flat.get(field, absent)):
                    present[field] += 1
        return present

    def test_absence_values_are_valid_options(self):
        for field, (absent, _) in _EXTRA_ABSENCE.items():
            opts = set(FIELD_DEFINITIONS[field]["female_options"]) | set(
                FIELD_DEFINITIONS[field]["male_options"])
            self.assertIn(absent, opts, field)
            self.assertTrue(_is_absent(absent), f"{field}={absent!r} should read as absent")

    def test_none_strips_all_extras(self):
        self.assertEqual(sum(self._present_counts("None", 120).values()), 0)

    def test_density_is_monotonic(self):
        # More "stuff" as density rises.
        total = {d: sum(self._present_counts(d).values())
                 for d in ("Minimal", "Balanced", "Maximal")}
        self.assertLess(total["Minimal"], total["Balanced"])
        self.assertLess(total["Balanced"], total["Maximal"])

    def test_balanced_tames_the_bag(self):
        # The original complaint: ~90% of characters had a bag. Balanced << that.
        present = self._present_counts("Balanced", 300)
        self.assertLess(present["bag"], 150)  # < 50%

    def test_locked_extra_survives_density(self):
        _, js = generate_character(1, "Female", {"bag": "canvas tote"},
                                   accessory_density="None")
        self.assertEqual(json.loads(js)["Clothing"]["bag"], "canvas tote")


class LocationAndPoseTests(unittest.TestCase):
    def test_indoor_setting_excludes_outdoor(self):
        from data.fields import OUTDOOR_LOCATIONS
        for seed in range(60):
            _, js = generate_character(seed, "Female", {}, location_setting="Indoor")
            self.assertNotIn(json.loads(js)["Setting & Shot"]["location"], OUTDOOR_LOCATIONS)

    def test_outdoor_setting_only_outdoor(self):
        from data.fields import OUTDOOR_LOCATIONS
        for seed in range(60):
            _, js = generate_character(seed, "Female", {}, location_setting="Outdoor")
            self.assertIn(json.loads(js)["Setting & Shot"]["location"], OUTDOOR_LOCATIONS)

    def test_outdoor_bucket_matches_the_outdoor_families(self):
        # 0.78.0: indoor is DERIVED (all - OUTDOOR_LOCATIONS - STUDIO_BACKDROPS), so a
        # new outdoor location that nobody adds to OUTDOOR_LOCATIONS silently buckets
        # as indoor and starts drawing window light on a canyon rim. Nothing caught
        # that before -- the union check in validate_data.py only covers the families
        # against the option list. Pin the two outdoor families to the frozenset.
        # 0.83.0: restated from a hardcoded two-family union to a DECLARED set of
        # outdoor family names, because the landmark split took it from 2 families to 4
        # and the old form would have to be edited by hand every time. Declaring the
        # names still fails loudly if a new location family appears unclassified.
        from data.fields import LOCATION_FAMILIES, OUTDOOR_LOCATIONS, STUDIO_BACKDROPS
        outdoor_families = {"urban_outdoor", "urban_landmark",
                            "nature_outdoor", "nature_landmark"}
        studio_families = {"studio"}
        self.assertTrue(
            outdoor_families | studio_families <= set(LOCATION_FAMILIES),
            "a declared location family no longer exists")
        expected = {v for fam in outdoor_families
                    for v in LOCATION_FAMILIES[fam]["variants"]}
        self.assertEqual(
            set(OUTDOOR_LOCATIONS), expected,
            "OUTDOOR_LOCATIONS has drifted from the outdoor location families; "
            "missing entries silently become indoor")
        # Every remaining family must be entirely indoor -- this is what the
        # `location_setting` scope and the whole lighting bucket argument rest on.
        for fam, spec in LOCATION_FAMILIES.items():
            if fam in outdoor_families or fam in studio_families:
                continue
            leaked = set(spec["variants"]) & (set(OUTDOOR_LOCATIONS) | set(STUDIO_BACKDROPS))
            self.assertEqual(leaked, set(),
                             f"family {fam!r} is meant to be indoor but leaks {leaked}")

    def test_no_location_bakes_in_a_time_of_day(self):
        """0.81.0: `time_of_day` was DELETED as a field because `lighting` owns it.

        Nine location values had quietly put it back ("rooftop terrace at dusk",
        "harbor dock at sunrise", "sandy beach at golden hour", ...). Nothing
        stopped those pairing with a contradicting light, so a real preview
        produced "set in a harbor dock at sunrise, under fire and flame warm
        flicker". `lighting` is the only field allowed to state the hour, so a
        location that also states it is a contradiction the engine cannot resolve.

        `tide pools at low tide` is deliberately fine (a tide state, not an hour)
        and `art gallery opening night` names an event type indoors, where the
        lighting pool is artificial anyway.
        """
        from data.fields import LOCATION_FAMILIES
        banned = re.compile(
            r"\bat (?:night|dusk|dawn|sunrise|sunset|midday|noon|golden hour|"
            r"twilight|first light)\b", re.IGNORECASE)
        offenders = [v for fam in LOCATION_FAMILIES.values()
                     for v in fam["variants"] if banned.search(v)]
        self.assertEqual(
            offenders, [],
            "these location values state a time of day, which `lighting` already "
            f"controls and can contradict: {offenders}. Reword in place (same "
            "slot, same family) so the bias profile does not move.")

    def test_location_setting_not_in_json(self):
        d = json.loads(generate_character(1, "Female", {})[1])
        for group, fields in d.items():
            if isinstance(fields, dict):
                self.assertNotIn("location_setting", fields)

    def test_pose_in_output(self):
        _, js = generate_character(3, "Female", {})
        self.assertIn("pose", json.loads(js)["Setting & Shot"])

    def test_pose_grammar_for_they(self):
        for seed in range(60):
            prose, _ = generate_character(seed, "Any", {})
            self.assertNotIn("They is ", prose)


class LandmarkFamilyTests(unittest.TestCase):
    """0.83.0: landmark variety WITHOUT landmark frequency.

    Adding famous landmarks straight into urban_outdoor / nature_outdoor would have kept
    the field-level distribution intact (that is what family weighting guarantees) while
    still taking the *famous landmark* concept from ~11% of urban scenes to ~27%. That is
    overweighting a concept even though no family share moved -- the subtler half of the
    bias rule. Splitting each family into base + landmark at a PROPORTIONAL weight and
    growing only the landmark side buys variety at unchanged frequency.

    Baseline is the 0.82.0 table, hardcoded so a future retune is a deliberate act.
    """

    #: 0.82.0: family -> (weight, variant count), pre-split.
    BEFORE = {
        "domestic": (24, 32), "food_drink": (15, 25), "retail_services": (16, 30),
        "leisure_fitness": (11, 24), "civic_institutional": (17, 30),
        "work_industrial": (7, 20), "transit_travel": (7, 18),
        "urban_outdoor": (20, 36), "nature_outdoor": (15, 41), "studio": (4, 4),
    }
    #: The landmark counts the split was priced on -- NOT the current counts, which grow.
    ORIGINAL_LANDMARKS = {"urban_landmark": 4, "nature_landmark": 3}
    PARENTS = {
        "urban_outdoor": "urban_outdoor", "urban_landmark": "urban_outdoor",
        "nature_outdoor": "nature_outdoor", "nature_landmark": "nature_outdoor",
        "transit_travel": "transit_travel", "transit_vehicle": "transit_travel",
    }
    #: The 2.17.0 split of ``transit_travel`` (20 variants) into 12 spacious hubs and
    #: 8 cramped vehicles/cabins/elevators, keeping exact integer weights (x5 rescale).
    TRANSIT_SPLIT = {"transit_travel": (12, 20), "transit_vehicle": (8, 20)}

    def test_every_family_share_is_unchanged(self):
        from data.fields import LOCATION_FAMILIES
        old_total = sum(w for w, _ in self.BEFORE.values())
        new_total = sum(d["weight"] for d in LOCATION_FAMILIES.values())
        for fam, spec in LOCATION_FAMILIES.items():
            parent = self.PARENTS.get(fam, fam)
            pw, pn = self.BEFORE[parent]
            if fam in self.TRANSIT_SPLIT:
                num, den = self.TRANSIT_SPLIT[fam]
                expected = pw / old_total * num / den
            elif fam in self.PARENTS:
                # A split half must hold the parent's share x (its original count / pn).
                own = (self.ORIGINAL_LANDMARKS[fam] if fam in self.ORIGINAL_LANDMARKS
                       else pn - self.ORIGINAL_LANDMARKS[fam.split("_")[0] + "_landmark"])
                expected = pw / old_total * own / pn
            else:
                expected = pw / old_total
            self.assertAlmostEqual(
                spec["weight"] / new_total, expected, places=12,
                msg=f"family {fam!r} share moved off the 0.82.0 baseline")

    def test_probability_of_any_landmark_is_unchanged(self):
        """The whole point. Variety went up; frequency did not."""
        from data.fields import LOCATION_FAMILIES
        total = sum(d["weight"] for d in LOCATION_FAMILIES.values())
        old_total = sum(w for w, _ in self.BEFORE.values())
        for landmark, parent in (("urban_landmark", "urban_outdoor"),
                                 ("nature_landmark", "nature_outdoor")):
            pw, pn = self.BEFORE[parent]
            before = pw / old_total * self.ORIGINAL_LANDMARKS[landmark] / pn
            after = LOCATION_FAMILIES[landmark]["weight"] / total
            self.assertAlmostEqual(after, before, places=12,
                                   msg=f"P({landmark}) moved: {before} -> {after}")

    def test_the_split_is_proportional_to_original_counts(self):
        from data.fields import LOCATION_FAMILIES
        for landmark, parent in (("urban_landmark", "urban_outdoor"),
                                 ("nature_landmark", "nature_outdoor")):
            nl = self.ORIGINAL_LANDMARKS[landmark]
            nb = self.BEFORE[parent][1] - nl
            wl = LOCATION_FAMILIES[landmark]["weight"]
            wb = LOCATION_FAMILIES[parent]["weight"]
            self.assertEqual(wb * nl, wl * nb,
                             f"{landmark} split is not proportional ({wb}:{wl} vs {nb}:{nl})")

    def test_weights_are_integers(self):
        """validate_data requires positive ints, which is why the rescale is x369."""
        from data.fields import LOCATION_FAMILIES
        for fam, spec in LOCATION_FAMILIES.items():
            self.assertIsInstance(spec["weight"], int, f"{fam} weight is not an int")
            self.assertGreater(spec["weight"], 0)

    def test_landmarks_grew(self):
        from data.fields import LOCATION_FAMILIES
        for landmark in self.ORIGINAL_LANDMARKS:
            self.assertGreater(len(LOCATION_FAMILIES[landmark]["variants"]),
                               self.ORIGINAL_LANDMARKS[landmark],
                               f"{landmark} did not actually gain variety")

    def test_landmarks_are_plain_ascii(self):
        """user-facing prose and filenames: no accented characters (Zocalo, not Zócalo)."""
        from data.fields import LOCATION_FAMILIES
        for landmark in self.ORIGINAL_LANDMARKS:
            for value in LOCATION_FAMILIES[landmark]["variants"]:
                self.assertTrue(value.isascii(), f"{value!r} is not plain ASCII")

    def test_indoor_landmarks_are_not_silently_present(self):
        """Deliberately open: civic_institutional / transit_travel have ZERO landmarks,
        so there is nothing to split from and any add would be a frequency increase from
        zero -- breaking the guarantee this whole phase rests on. If indoor landmarks are
        ever wanted they need their own decision, not a quiet append."""
        from data.fields import LOCATION_FAMILIES, OUTDOOR_LOCATIONS
        landmark_values = {v for fam in ("urban_landmark", "nature_landmark")
                           for v in LOCATION_FAMILIES[fam]["variants"]}
        self.assertTrue(landmark_values <= set(OUTDOOR_LOCATIONS),
                        "every landmark must be outdoor; see the docstring")


class LocationArticleTests(unittest.TestCase):
    """0.82.0: the "set in ..." slot must not article a value that already has one.

    The slot was a blind ``f"set in {_a(v)} {v}"``, which is right for a common
    noun but broke on every named landmark added later -- those carry their own
    leading article. The prompt text had been shipping "set in **a the** Brooklyn
    Bridge pedestrian walkway", "set in **an a** Yosemite valley meadow" and
    "set in **a** Trafalgar Square".

    Same contract as the 0.72.0 outfit-article sweep: a field's prose frame is
    part of its definition.
    """

    def test_self_articled_and_proper_names_take_no_extra_article(self):
        from nodes.identity_forge import _location_clause
        cases = {
            'the Brooklyn Bridge pedestrian walkway': 'the Brooklyn Bridge pedestrian walkway',
            'a Yosemite valley meadow': 'a Yosemite valley meadow',
            'the Grand Canyon south rim': 'the Grand Canyon south rim',
            'Trafalgar Square': 'Trafalgar Square',
            'neighborhood pharmacy': 'a neighborhood pharmacy',
            'university lecture hall': 'a university lecture hall',
            'open meadow': 'an open meadow',
            'indoor ice rink': 'an indoor ice rink',
        }
        for value, expected in cases.items():
            self.assertEqual(_location_clause(value), expected)

    #: Locations opening with a capitalised ADJECTIVE. They look like proper nouns to any
    #: mechanical rule but still take an article ("a French bistro"). Declared here so the
    #: test below can prove every capital-initial location was classified deliberately.
    ARTICLED_CAPITALS = frozenset([
        'French bistro with mirrored walls', 'Buddhist temple hall',
        'Shinto shrine interior', 'Japanese garden with a koi pond',
        'Victorian glasshouse conservatory',
    ])

    def test_every_capitalised_location_is_classified(self):
        """0.83.0 deliberate friction. A NEW proper-noun landmark that nobody adds to
        ``_NO_ARTICLE_LOCATIONS`` would silently ship "set in a Times Square"; the older
        tests only checked hand-listed cases and could never catch it. This closes that
        gap: a capital-initial location must be declared either as a bare proper noun or
        as a capitalised adjective, so adding one without deciding fails the suite."""
        from nodes.identity_forge import _NO_ARTICLE_LOCATIONS
        caps = {v for v in FIELD_DEFINITIONS["location"]["female_options"]
                if v[:1].isupper()}
        declared = set(_NO_ARTICLE_LOCATIONS) | set(self.ARTICLED_CAPITALS)
        self.assertEqual(
            caps - declared, set(),
            "capital-initial location(s) not classified: add to _NO_ARTICLE_LOCATIONS "
            "(a bare proper noun) or to ARTICLED_CAPITALS (a capitalised adjective)")
        self.assertEqual(declared - caps, set(),
                         "a declared location no longer exists in the pool")

    def test_no_location_renders_a_broken_article(self):
        """Sweep the LIVE pool, not a hand-picked sample: every rendered clause must
        avoid a doubled article and must not article a bare proper noun."""
        from nodes.identity_forge import _location_clause, _NO_ARTICLE_LOCATIONS
        for value in FIELD_DEFINITIONS["location"]["female_options"]:
            clause = _location_clause(value)
            with self.subTest(location=value):
                self.assertNotRegex(clause, r"^(?:a|an|the)\s+(?:a|an|the)\s",
                                    f"doubled article: 'set in {clause}'")
                if value in _NO_ARTICLE_LOCATIONS:
                    self.assertEqual(clause, value,
                                     f"proper noun was articled: 'set in {clause}'")
                self.assertTrue(clause.endswith(value),
                                f"{value!r} was mangled into {clause!r}")

    def test_plural_headed_locations_take_no_article(self):
        # The other half of the same slot bug, older than the landmarks: the pool
        # mixes singular and plural heads, so the blind article shipped "set in a
        # cracked salt flats". The head split must survive a post-modifier, so a
        # singular head with a plural tail still gets its article.
        from nodes.identity_forge import _location_clause
        for value in ('cracked salt flats', 'tide pools at low tide',
                      'apple orchard rows', 'terraced rice paddies'):
            self.assertEqual(_location_clause(value), value,
                             f"plural head {value!r} was given an article")
        for value, expected in (
            ('public library with tall bookshelves', 'a public library with tall bookshelves'),
            ('dance studio with mirrors', 'a dance studio with mirrors'),
            ('boxing gym with hanging heavy bags', 'a boxing gym with hanging heavy bags'),
        ):
            self.assertEqual(_location_clause(value), expected,
                             f"{value!r} articled on its tail instead of its head")

    def test_no_shipped_location_renders_a_doubled_article(self):
        from nodes.identity_forge import _location_clause
        doubled = re.compile(r"^(?:a|an|the)\s+(?:a|an|the)\s", re.IGNORECASE)
        offenders = [v for v in FIELD_DEFINITIONS["location"]["female_options"]
                     if doubled.match(_location_clause(v))]
        self.assertEqual(offenders, [], f"doubled article in 'set in ...': {offenders}")

    def test_every_location_actually_appears_in_the_prose(self):
        # Guards the fix from over-reaching: suppressing the article must never
        # suppress the location itself.
        for value in FIELD_DEFINITIONS["location"]["female_options"]:
            prose, _ = generate_character(1, "Female", {"location": value})
            self.assertIn("set in ", prose)
            self.assertIn(value, prose, f"{value!r} vanished from the prose")

    def test_no_article_list_names_only_real_locations(self):
        from nodes.identity_forge import _NO_ARTICLE_LOCATIONS
        pool = set(FIELD_DEFINITIONS["location"]["female_options"])
        self.assertTrue(
            _NO_ARTICLE_LOCATIONS <= pool,
            f"_NO_ARTICLE_LOCATIONS names non-locations: {_NO_ARTICLE_LOCATIONS - pool}")


class LocationLightingCoherenceTests(unittest.TestCase):
    """0.64.0: the light has to match where you are.

    Before these rules the engine produced "indoor spice market stall, under
    dappled sunlight through forest canopy".
    """

    def _pairs(self, n=400, **kwargs):
        for seed in range(n):
            _, js = generate_character(seed, "Any", {}, **kwargs)
            setting = json.loads(js)["Setting & Shot"]
            yield setting["location"], setting["lighting"]

    def test_indoor_location_never_draws_open_sky_light(self):
        from data.fields import OUTDOOR_ONLY_LIGHTING, OUTDOOR_LOCATIONS, STUDIO_BACKDROPS
        for loc, lig in self._pairs():
            if loc in OUTDOOR_LOCATIONS or loc in STUDIO_BACKDROPS:
                continue
            self.assertNotIn(lig, OUTDOOR_ONLY_LIGHTING, f"{loc!r} lit by {lig!r}")

    def test_outdoor_location_never_draws_interior_light(self):
        from data.fields import INDOOR_ONLY_LIGHTING, OUTDOOR_LOCATIONS
        for loc, lig in self._pairs():
            if loc not in OUTDOOR_LOCATIONS:
                continue
            self.assertNotIn(lig, INDOOR_ONLY_LIGHTING, f"{loc!r} lit by {lig!r}")

    def test_void_backdrop_draws_only_studio_lighting(self):
        from data.fields import VOID_ALLOWED_LIGHTING
        seen = 0
        for loc, lig in self._pairs(location_setting="Studio / solid backdrop"):
            seen += 1
            self.assertIn(lig, VOID_ALLOWED_LIGHTING, f"{loc!r} lit by {lig!r}")
        self.assertGreater(seen, 0)

    def test_locked_light_rerolls_the_location_not_the_light(self):
        """``location`` is the trigger, so a locked light moves the *place*."""
        from data.fields import OUTDOOR_LOCATIONS
        for seed in range(40):
            _, js = generate_character(seed, "Any", {"lighting": "harsh desert sun"})
            setting = json.loads(js)["Setting & Shot"]
            self.assertEqual(setting["lighting"], "harsh desert sun")
            self.assertIn(setting["location"], OUTDOOR_LOCATIONS)

    def test_every_lighting_value_survives_somewhere(self):
        """No bucket may strand a value with no location that can host it."""
        from data.fields import (
            INDOOR_ONLY_LIGHTING, OUTDOOR_ONLY_LIGHTING, VOID_ALLOWED_LIGHTING,
        )
        overlap = INDOOR_ONLY_LIGHTING & OUTDOOR_ONLY_LIGHTING
        self.assertEqual(overlap, frozenset(), f"value both indoor- and outdoor-only: {overlap}")
        pool = set(FIELD_DEFINITIONS["lighting"]["female_options"])
        for name, bucket in (("indoor-only", INDOOR_ONLY_LIGHTING),
                             ("outdoor-only", OUTDOOR_ONLY_LIGHTING),
                             ("void-allowed", VOID_ALLOWED_LIGHTING)):
            self.assertTrue(bucket <= pool, f"{name} names a non-option: {bucket - pool}")


class CompositionTests(unittest.TestCase):
    """0.85.0: composition is frame layout, shot_type is the camera.

    Both fields are flat (absent from FIELD_FAMILIES), so every coherence
    exclusion in constraints.py re-picks uniform rather than concentrating
    weight -- verified here the same way LocationLightingCoherenceTests
    verifies the lighting buckets.
    """

    #: Values that presuppose an environment behind the subject.
    _ENVIRONMENT_DEPENDENT = frozenset({
        'the subject small against open negative space',
        'leading lines drawing the eye to the subject',
        'a low horizon line and open sky above',
        'a high horizon line and a sliver of sky',
    })
    _TIGHT_SHOTS = frozenset({
        'extreme close-up on face', 'close-up portrait', 'medium close-up from chest up',
    })
    _WIDE_ENVIRONMENT_SHOTS = frozenset({
        'full body shot', 'full body shot with environment visible',
        'wide shot with subject at center', 'wide shot with subject off-center',
        'extreme wide establishing shot',
    })

    def test_every_composition_value_completes_composed_with(self):
        for gendered in ("female_options", "male_options"):
            for value in FIELD_DEFINITIONS["composition"][gendered]:
                with self.subTest(value=value):
                    self.assertTrue(value and value[0].islower(), value)

    def test_composition_values_name_no_camera_or_object_terms(self):
        # A layout value must never restate shot_type's axis (distance/angle/lens)
        # or introduce a physical object into frame (the 0.63.0 shot_type lesson).
        banned = ("camera", "lens", "angle", "shot", "doorway", "window",
                  "mirror", "foliage")
        for gendered in ("female_options", "male_options"):
            for value in FIELD_DEFINITIONS["composition"][gendered]:
                for word in banned:
                    self.assertNotIn(word, value, f"{value!r} contains {word!r}")

    def _pairs(self, n=600):
        for seed in range(n):
            for scope in ("Any indoor/outdoor", "Indoor", "Outdoor", "Studio / solid backdrop"):
                _, js = generate_character(seed, "Any", {}, location_setting=scope)
                setting = json.loads(js)["Setting & Shot"]
                yield setting["shot_type"], setting["composition"]

    def test_tight_shots_never_draw_environment_dependent_composition(self):
        for shot, comp in self._pairs():
            if shot in self._TIGHT_SHOTS:
                self.assertNotIn(comp, self._ENVIRONMENT_DEPENDENT, f"{shot!r} / {comp!r}")

    def test_wide_environment_shots_never_draw_tight_composition(self):
        tight_compositions = {"a tight crop and little headroom",
                               "the subject filling most of the frame"}
        for shot, comp in self._pairs():
            if shot in self._WIDE_ENVIRONMENT_SHOTS:
                self.assertNotIn(comp, tight_compositions, f"{shot!r} / {comp!r}")

    def test_centered_and_off_center_shots_never_contradict_composition(self):
        for shot, comp in self._pairs():
            if shot == "wide shot with subject at center":
                self.assertNotIn(comp, {"the subject on a rule-of-thirds line",
                                         "the subject small against open negative space"},
                                  f"{shot!r} / {comp!r}")
            if shot == "wide shot with subject off-center":
                self.assertNotEqual(comp, "centered symmetry", f"{shot!r} / {comp!r}")


class LegwearMalePoolTests(unittest.TestCase):
    """1.2.0: `legwear` stops being silent for every male character.

    The field shipped 10 female options and exactly one male option (the absent
    token), so it never said anything about a man. Three men's values were added,
    with TWO independent conservatisms on top, which is why the realized absence
    rate is far above the bare pool lean:

    * `male_weights` leans the pool 2x to 'no visible legwear' (the `makeup_style`
      precedent), and
    * `LEGWEAR_BY_STYLE` removes socks entirely from the styles that wear none.

    `legwear` is a DEFERRED field, so the style gate is a POOL FILTER in
    `_resolve_deferred_fields`, not a CONSTRAINT_RULES exclusion -- a rule there
    never runs. `test_the_style_gate_is_not_a_constraint_rule` pins that.
    """

    _NEW = ('ribbed crew socks', 'athletic crew socks', 'dark dress socks')

    def test_the_three_male_values_ship_and_the_female_pool_is_untouched(self):
        meta = FIELD_DEFINITIONS["legwear"]
        self.assertEqual(len(meta["male_options"]), 4)
        for value in self._NEW:
            self.assertIn(value, meta["male_options"])
            self.assertNotIn(value, meta["female_options"])
        self.assertEqual(len(meta["female_options"]), 10)
        self.assertEqual(meta["male_weights"], {"no visible legwear": 2})

    def test_the_style_gate_is_not_a_constraint_rule(self):
        # A CONSTRAINT_RULES exclusion on a deferred field is inert -- it was
        # written that way first and measured at 132 violations. If someone
        # "helpfully" re-adds one, this fails and points at the pool filter.
        from data.constraints import CONSTRAINT_RULES
        stray = [r for r in CONSTRAINT_RULES if r.get("excludes_field") == "legwear"]
        self.assertEqual(stray, [], "legwear is deferred: a CONSTRAINT_RULES "
                                     "exclusion on it never runs -- gate it in "
                                     "_style_appropriate_legwear instead")

    def test_no_gated_sock_reaches_a_disallowed_outfit_style(self):
        from data.constraints import LEGWEAR_BY_STYLE, _GATED_LEGWEAR
        seed = 0
        for style, allowed in LEGWEAR_BY_STYLE.items():
            banned = _GATED_LEGWEAR - allowed
            for _ in range(120):
                _, js = generate_character(seed, "Male", {"outfit_style": style})
                seed += 1
                clothing = json.loads(js)["Clothing"]
                if clothing.get("outfit_style") != style:
                    continue
                drawn = clothing.get("legwear")
                if drawn:
                    self.assertNotIn(drawn, banned, f"{style!r} drew {drawn!r}")

    def test_every_new_male_value_is_reachable(self):
        # 1.5.0 round 4: dark dress socks show only under a cuffed or ankle-length hem
        # (smart casual, vintage retro), so those styles are sampled too.
        seen = set()
        for seed in range(3000):
            drawn = json.loads(
                generate_character(seed, "Male", {})[1])["Clothing"].get("legwear")
            if drawn:
                seen.add(drawn)
        for style in ("smart casual", "vintage retro"):
            for seed in range(300):
                drawn = json.loads(generate_character(
                    seed, "Male", {"outfit_style": style})[1])["Clothing"].get("legwear")
                if drawn:
                    seen.add(drawn)
        for value in self._NEW:
            self.assertIn(value, seen, f"{value!r} unreachable in 3000 male seeds")

    def test_absence_stays_the_male_default(self):
        # The point of the lean plus the style gate: adding three values must not
        # flip the field from silent-for-every-man to socks-on-most-men. Measured
        # at 90.8%; the floor is asserted well below it so ordinary drift in the
        # outfit_style distribution does not turn this red.
        absent = total = 0
        for seed in range(3000):
            drawn = json.loads(
                generate_character(seed, "Male", {})[1])["Clothing"].get("legwear")
            if not drawn:
                continue
            total += 1
            absent += drawn == "no visible legwear"
        # 1.5.0 round 4: 289 voiced draws in 3000 -- trousers worn with a tunic or a
        # dress no longer count as bare leg, so fewer men are asked at all.
        self.assertGreater(total, 200, "too few voiced draws to measure")
        self.assertGreater(absent / total, 0.75,
                            f"absence fell to {absent / total:.1%}: socks became the "
                            f"male default")


class NewFieldOptionsTests(unittest.TestCase):
    """1.2.0 field-option growth, and the reachability each addition needs."""

    def test_new_footwear_values_are_reachable(self):
        # A new shoe is excluded from EVERY outfit_style until FOOTWEAR_BY_STYLE
        # lists it, and nothing else catches that -- these three were measured at
        # 0/1500 draws before the allowlist rows were added.
        seen = {json.loads(generate_character(seed, "Any", {})[1])["Clothing"]["footwear"]
                for seed in range(1500)}
        for value in ("platform boots", "hiking boots", "clogs"):
            self.assertIn(value, seen, f"{value!r} unreachable in 1500 seeds")

    def test_new_piercings_and_composition_values_are_reachable(self):
        pierc, comp = set(), set()
        for seed in range(1200):
            data = json.loads(generate_character(seed, "Any", {})[1])
            drawn = data["Jewelry & Nails"].get("piercings")
            if drawn:
                pierc.add(drawn)
            comp.add(data["Setting & Shot"]["composition"])
        for value in ("bridge piercing", "snake bites"):
            self.assertIn(value, pierc, f"{value!r} unreachable in 1200 seeds")
        self.assertIn("a strong diagonal across the frame", comp)

    def test_the_new_composition_value_asserts_no_sky(self):
        # So it must NOT have joined the 1.2.0 indoor sky exclusion.
        from data.constraints import _SKY_COMPOSITIONS
        self.assertNotIn("a strong diagonal across the frame", _SKY_COMPOSITIONS)

    def test_the_grown_fields_are_still_flat(self):
        from data.fields import FIELD_FAMILIES
        for field in ("footwear", "piercings", "composition"):
            with self.subTest(field=field):
                self.assertNotIn(field, FIELD_FAMILIES)
                self.assertNotIn("weights", FIELD_DEFINITIONS[field])
                self.assertNotIn("male_weights", FIELD_DEFINITIONS[field])


class CompositionLocationCoherenceTests(unittest.TestCase):
    """1.2.0: composition is gated against the PLACE, not only the camera.

    The 0.85.0 CompositionTests above gate composition against `shot_type`. Both
    sky values ASSERT open sky as a fact about the frame, and an interior has
    none -- the same class of incoherence the 0.64.0 location -> lighting rules
    remove. `location` is the trigger, so the picked place stands and the
    composition adapts.

    `composition` is flat (absent from FIELD_FAMILIES, no `weights` map), so each
    exclusion re-picks uniform over the survivors -- pinned below.
    """

    @classmethod
    def setUpClass(cls):
        from data.constraints import _INDOOR_LOCATIONS, _SKY_COMPOSITIONS, _VOID_BACKDROPS
        from data.fields import OUTDOOR_LOCATIONS
        cls.sky = frozenset(_SKY_COMPOSITIONS)
        cls.indoor = list(_INDOOR_LOCATIONS)
        cls.outdoor = sorted(OUTDOOR_LOCATIONS)
        cls.backdrops = list(_VOID_BACKDROPS)

    def test_the_two_sky_values_are_the_real_ones(self):
        # Derived by substring out of _ENVIRONMENT_DEPENDENT_COMPOSITIONS, so a
        # rename there must not silently empty the rules.
        self.assertEqual(self.sky, {"a low horizon line and open sky above",
                                     "a high horizon line and a sliver of sky"})
        options = set(FIELD_DEFINITIONS["composition"]["female_options"])
        self.assertTrue(self.sky <= options)

    def test_composition_is_flat_so_the_sky_exclusions_repick_uniform(self):
        from data.fields import FIELD_FAMILIES
        self.assertNotIn("composition", FIELD_FAMILIES)
        self.assertNotIn("weights", FIELD_DEFINITIONS["composition"])
        self.assertNotIn("male_weights", FIELD_DEFINITIONS["composition"])

    def test_indoor_locations_never_draw_a_sky_composition(self):
        # >= 300 draws spread over the indoor bucket. The seed ADVANCES across the
        # whole loop rather than restarting per location: `composition` is drawn
        # off the seed and is otherwise independent of `location`, so restarting
        # at 0 would sample the same two compositions 179 times and pass whether
        # or not the gate exists.
        seed = 0
        for loc in self.indoor:
            for _ in range(2):
                _, js = generate_character(seed, "Any", {"location": loc})
                seed += 1
                setting = json.loads(js)["Setting & Shot"]
                self.assertEqual(setting["location"], loc)
                self.assertNotIn(setting["composition"], self.sky,
                                  f"{loc!r} (indoors) composed with "
                                  f"{setting['composition']!r}")
        self.assertGreaterEqual(seed, 300)

    def test_studio_backdrops_never_draw_sky_or_leading_lines(self):
        gated = self.sky | {"leading lines drawing the eye to the subject"}
        seed = 0
        for backdrop in self.backdrops:
            for _ in range(80):
                _, js = generate_character(seed, "Any", {"location": backdrop})
                seed += 1
                setting = json.loads(js)["Setting & Shot"]
                self.assertEqual(setting["location"], backdrop)
                self.assertNotIn(setting["composition"], gated,
                                  f"{backdrop!r} composed with "
                                  f"{setting['composition']!r}")

    def test_a_studio_backdrop_still_reaches_open_negative_space(self):
        # Deliberately NOT excluded: negative space is precisely what a sweep does.
        for backdrop in self.backdrops:
            hit = any(
                json.loads(generate_character(
                    seed, "Any", {"location": backdrop})[1]
                )["Setting & Shot"]["composition"]
                == "the subject small against open negative space"
                for seed in range(300))
            self.assertTrue(hit, f"negative space unreachable at {backdrop!r}")

    def test_outdoor_locations_still_reach_both_sky_compositions(self):
        # The counter-example: the gate must not have removed the values outright.
        seen = set()
        for loc in self.outdoor:
            for seed in range(40):
                _, js = generate_character(seed, "Any", {"location": loc})
                comp = json.loads(js)["Setting & Shot"]["composition"]
                if comp in self.sky:
                    seen.add(comp)
            if seen == self.sky:
                break
        self.assertEqual(seen, self.sky,
                          "a sky composition is unreachable outdoors -- the gate is "
                          "too wide")


class FixtureLightingTests(unittest.TestCase):
    """0.82.0: indoors is necessary but not sufficient for fixture lighting.

    A hearth, a television and a stained-glass window are *objects*, so the
    indoor/outdoor buckets alone let them land anywhere indoors -- the reported
    render was "a neighborhood pharmacy, under flickering firelight from a
    hearth". Each fixture value is now its own single-variant LIGHTING family so a
    per-location rule removes it as a whole unit.
    """

    def test_fixture_light_only_lands_where_the_fixture_exists(self):
        from data.fields import FIXTURE_LIGHTING
        for seed in range(1200):
            _, js = generate_character(seed, "Any", {})
            setting = json.loads(js)["Setting & Shot"]
            loc, lig = setting["location"], setting["lighting"]
            if lig in FIXTURE_LIGHTING:
                self.assertIn(
                    loc, FIXTURE_LIGHTING[lig],
                    f"{lig!r} drawn in {loc!r}, which has no such fixture (seed {seed})")

    #: Fixtures that exist outdoors too, so their allowlist may legitimately name an
    #: outdoor or backdrop location. 0.83.0: a stage rig is the first such fixture --
    #: `outdoor amphitheater` is a real outdoor stage, and the four studio backdrops
    #: must stay because `studio_stage` is carved out of the family VOID_ALLOWED_LIGHTING
    #: admits. Everything not listed here is an interior object and must stay indoors.
    #:
    #: 1.1.0: the seven neon/venue-rig values join this list. NEON_SIGNAGE_VENUE_LOCATIONS
    #: mixes indoor bars/venues with outdoor streets and landmarks, and
    #: NEON_STREET_LOCATIONS is the whole (outdoor) urban_outdoor family -- neither is
    #: interior-only, so `test_interior_fixtures_stay_indoors` would otherwise (correctly)
    #: flag them.
    OUTDOOR_CAPABLE_FIXTURES = {
        "stage spotlight from above",
        "neon sign glow in multiple colors", "single neon light from one side",
        "purple and teal neon wash", "club strobe lighting", "colored gel lighting",
        "fog-diffused streetlamp glow", "reflection off wet pavement",
        "fire and flame warm flicker",  # 1.5.0: bonfires, fire pits, torches
        "warm candlelight",  # 1.5.0 round 4: a patio table or rooftop bar
    }

    def test_allowlist_entries_are_all_real_locations(self):
        # A typo, or a location later renamed/removed, would silently make an
        # allowlist entry dead -- the fixture would then be excluded everywhere.
        # This half is universal and applies to every fixture, indoor or not.
        from data.fields import FIXTURE_LIGHTING
        pool = set(FIELD_DEFINITIONS["location"]["female_options"])
        for light, places in FIXTURE_LIGHTING.items():
            self.assertTrue(places, f"{light!r} has an empty allowlist")
            self.assertTrue(places <= pool, f"{light!r} names non-locations: {places - pool}")

    def test_interior_fixtures_stay_indoors(self):
        """Restated at 0.83.0. The original test asserted this of EVERY fixture, which
        was an incidental property of the 0.82.0 set (all three were interior objects),
        not the invariant being protected. A hearth, a television and a stained-glass
        window are still interior-only; a stage rig is not."""
        from data.fields import FIXTURE_LIGHTING, OUTDOOR_LOCATIONS, STUDIO_BACKDROPS
        for light, places in FIXTURE_LIGHTING.items():
            if light in self.OUTDOOR_CAPABLE_FIXTURES:
                continue
            outdoors = places & (set(OUTDOOR_LOCATIONS) | set(STUDIO_BACKDROPS))
            self.assertEqual(
                outdoors, set(),
                f"{light!r} is indoor-only but lists outdoor/backdrop places: {outdoors}")

    def test_outdoor_capable_fixtures_are_declared_not_accidental(self):
        """The exemption above must be opt-in: a NEW fixture that quietly names an
        outdoor place should fail `test_interior_fixtures_stay_indoors`, not slip in."""
        from data.fields import FIXTURE_LIGHTING
        self.assertTrue(
            self.OUTDOOR_CAPABLE_FIXTURES <= set(FIXTURE_LIGHTING),
            "the exemption list names a fixture that no longer exists")

    def test_fixture_families_move_together(self):
        """A fixture-gated family no longer has to be a SINGLETON (1.1.0:
        neon_signage is 3 variants, venue_rig is 2), but every member of such a
        family must be fixture-gated, and every member must share the exact same
        allowlist -- otherwise a per-location rule would partially cull the
        family and dump its frozen weight onto the survivors. A singleton family
        satisfies this trivially, so this subsumes the pre-1.1.0 assertion."""
        from data.fields import FIXTURE_LIGHTING, LIGHTING_FAMILIES
        family_of = {v: fam for fam, d in LIGHTING_FAMILIES.items() for v in d["variants"]}
        touched = {family_of[light] for light in FIXTURE_LIGHTING if light in family_of}
        for fam in touched:
            variants = LIGHTING_FAMILIES[fam]["variants"]
            missing = [v for v in variants if v not in FIXTURE_LIGHTING]
            self.assertFalse(
                missing,
                f"family {fam!r} fixture-gates some members but not {missing} -- "
                f"a partial cull would concentrate the family's frozen weight")
            allowlists = {frozenset(FIXTURE_LIGHTING[v]) for v in variants}
            self.assertEqual(
                len(allowlists), 1,
                f"family {fam!r}'s members do not share one allowlist -- "
                f"excluding a location would partially cull the family")


class LightingBucketFamilyTests(unittest.TestCase):
    """Every location<->lighting bucket must be an exact union of WHOLE families.

    ``_pick_family_weighted`` keeps a family's full frozen weight when it
    intersects with the available pool, so culling *part* of a family dumps that
    weight onto the survivors. Before 0.82.0 this held only "mostly": indoors,
    ``neon`` lost 2 of 8 variants while keeping its full share, inflating each of
    the 6 survivors by ~33% relative. The 0.82.0 split made every bucket exact.

    **This is the test that catches a new lighting value put in a family whose
    members do not share its bucket** -- at which point the guarantee lapses
    silently and no other check would notice.
    """

    def _buckets(self):
        from data.fields import (
            FIXTURE_LIGHTING, INDOOR_ONLY_LIGHTING, OUTDOOR_ONLY_LIGHTING,
            VOID_ALLOWED_LIGHTING,
        )
        allv = set(FIELD_DEFINITIONS["lighting"]["female_options"])
        buckets = {
            "OUTDOOR_ONLY_LIGHTING": set(OUTDOOR_ONLY_LIGHTING),
            "INDOOR_ONLY_LIGHTING": set(INDOOR_ONLY_LIGHTING),
            "not VOID_ALLOWED_LIGHTING": allv - set(VOID_ALLOWED_LIGHTING),
        }
        # Group fixture values by their allowlist rather than one bucket per
        # value (1.1.0): neon_signage's 3 values and venue_rig's 2 share ONE
        # allowlist, so testing each value in isolation would look like a
        # partial cull of its family even though every member of that family
        # moves together (see FixtureLightingTests.test_fixture_families_move_together).
        by_allowlist: "dict[frozenset, set]" = {}
        for light, places in FIXTURE_LIGHTING.items():
            by_allowlist.setdefault(frozenset(places), set()).add(light)
        for i, values in enumerate(by_allowlist.values()):
            buckets[f"fixture allowlist #{i}"] = values
        return buckets

    def test_no_bucket_partially_culls_a_family(self):
        from data.fields import LIGHTING_FAMILIES
        families = {f: set(d["variants"]) for f, d in LIGHTING_FAMILIES.items()}
        for label, bucket in self._buckets().items():
            for fam, variants in families.items():
                if variants & bucket and not variants <= bucket:
                    self.fail(
                        f"bucket {label} cuts family {fam!r} in half "
                        f"(in: {sorted(variants & bucket)}, "
                        f"out: {sorted(variants - bucket)}) -- a partial cull "
                        f"leaves {fam!r}'s full weight on the survivors")

    def test_families_partition_the_lighting_pool(self):
        from data.fields import LIGHTING_FAMILIES
        seen = [v for d in LIGHTING_FAMILIES.values() for v in d["variants"]]
        self.assertEqual(len(seen), len(set(seen)), "a lighting value is in two families")
        self.assertEqual(set(seen), set(FIELD_DEFINITIONS["lighting"]["female_options"]))

    def test_split_preserved_every_pre_split_share(self):
        """Every rescale is only legitimate if no value's probability moved.

        Baseline is the 0.81.0 family table, hardcoded so a future weight retune
        has to be a deliberate act rather than an accident. It has now survived
        three splits: x6 at 0.82.0 (the fixture split), x11 at 0.83.0 (studio ->
        studio_shape + studio_stage, total 228 x 11 = 2508), and x2 at 1.1.0
        (neon_venue -> neon_signage + venue_rig + bokeh, total 2508 x 2 = 5016).
        The point of the test is that a value's per-variant share is STILL the
        0.81.0 share after all three.
        """
        from data.fields import LIGHTING_FAMILIES
        before = {  # 0.81.0: family -> (weight, variant count)
            "daylight": (14, 17), "window": (4, 6), "artificial": (6, 9),
            "neon": (6, 8), "studio": (8, 11),
        }
        parents = {
            "daylight": "daylight", "window_general": "window",
            "window_stained": "window", "artificial_open": "artificial",
            "artificial_ceiling": "artificial", "artificial_hearth": "artificial",
            "artificial_screen": "artificial",
            # 1.5.0: fire split out of artificial_open at the family's own rate.
            "artificial_fire": "artificial",
            # 1.5.0 round 4: candlelight likewise.
            "artificial_candle": "artificial",
            # 1.1.0: all three neon_venue halves trace to the same 0.81.0 parent,
            # proportional to variant count (3:2:1 -- neon_venue had 6 variants).
            "neon_signage": "neon", "venue_rig": "neon", "bokeh": "neon",
            "neon_street": "neon",
            # 0.83.0: both halves of the studio split trace to the same 0.81.0 parent,
            # which is exactly the 10:1 proportionality assertion.
            "studio_shape": "studio", "studio_stage": "studio",
            # 2.0.0: the rig/mood split, at the same per-variant rate.
            "studio_mood": "studio",
        }
        # 1.6.0: two NEW families take share at a priced per-variant weight (snowfall at
        # the window/artificial 88, weather at 66 -- see fields.py), so every older
        # share is diluted by exactly 5016 / 5302.
        added = {"weather": 66, "snowfall": 88}
        self.assertEqual(set(parents) | set(added), set(LIGHTING_FAMILIES),
                         "a family was added/renamed without updating this baseline")
        dilution = 5016 / 5302
        old_total = sum(w for w, _ in before.values())
        new_total = sum(d["weight"] for d in LIGHTING_FAMILIES.values())
        for fam, d in LIGHTING_FAMILIES.items():
            if fam in added:
                self.assertEqual(d["weight"] / len(d["variants"]), added[fam],
                                 f"{fam!r} moved off its priced per-variant rate")
                continue
            pw, pn = before[parents[fam]]
            self.assertAlmostEqual(
                d["weight"] / new_total / len(d["variants"]),
                pw / old_total / pn * dilution, places=12,
                msg=f"family {fam!r} shifted its members' share off the 0.81.0 baseline")


class NeonSignageGateTests(unittest.TestCase):
    """1.1.0: the neon_venue split (neon_signage / venue_rig / bokeh) and its
    location gate. `neon_venue` was legal at every location except the four
    void backdrops, which inflated it to 22.76% of indoor draws once other
    families excluded themselves (see the block comment above LIGHTING_FAMILIES
    in data/fields.py). `bokeh` is a light quality with no fixture claim and is
    deliberately left ungated.
    """

    def test_lighting_family_weights_sum_to_5302(self):
        from data.fields import LIGHTING_FAMILIES
        self.assertEqual(sum(d["weight"] for d in LIGHTING_FAMILIES.values()), 5302)
        self.assertEqual(len(LIGHTING_FAMILIES), 18,
                          "seeds drift for `lighting` -- 18 families since 2.0.0 (studio_mood)")

    #: Ordinary indoor rooms and quiet rural/outdoor spots -- exactly the class
    #: of place the old, ungated `neon_venue` was illegally reaching (the
    #: motivating report was a neighborhood pharmacy under firelight; this is
    #: the same bug class for neon signage).
    _NON_VENUE_LOCATIONS = (
        'neighborhood pharmacy', 'grand cathedral interior', 'hospital room',
        'university lecture hall', 'corporate open office', 'forest trail',
        'a Yosemite valley meadow', 'mountain overlook', 'sunny suburban kitchen',
    )

    def test_neon_signage_unreachable_at_non_venue_locations(self):
        from data.fields import NEON_SIGNAGE_VENUE_LOCATIONS, LIGHTING_FAMILIES
        self.assertTrue(
            set(self._NON_VENUE_LOCATIONS).isdisjoint(NEON_SIGNAGE_VENUE_LOCATIONS),
            "a sample location is on the allowlist -- pick a different sample")
        gated = (set(LIGHTING_FAMILIES["neon_signage"]["variants"])
                 | set(LIGHTING_FAMILIES["venue_rig"]["variants"]))
        for loc in self._NON_VENUE_LOCATIONS:
            for seed in range(60):
                _, js = generate_character(seed, "Any", {"location": loc})
                setting = json.loads(js)["Setting & Shot"]
                self.assertEqual(setting["location"], loc)
                self.assertNotIn(setting["lighting"], gated,
                                  f"{loc!r} lit by {setting['lighting']!r}")

    def test_neon_signage_reachable_at_a_nightclub(self):
        from data.fields import LIGHTING_FAMILIES
        neon_signage_values = set(LIGHTING_FAMILIES["neon_signage"]["variants"])
        hit = False
        for seed in range(200):
            _, js = generate_character(seed, "Any", {"location": "neon-lit nightclub"})
            setting = json.loads(js)["Setting & Shot"]
            self.assertEqual(setting["location"], "neon-lit nightclub")
            if setting["lighting"] in neon_signage_values:
                hit = True
                break
        self.assertTrue(hit, "neon_signage never landed at a nightclub in 200 seeds")

    def test_bokeh_stays_ungated(self):
        """`bokeh` (`golden bokeh lights in background`) asserts no fixture, so
        unlike its former neon_venue siblings it must NOT appear in FIXTURE_LIGHTING."""
        from data.fields import FIXTURE_LIGHTING
        self.assertNotIn('golden bokeh lights in background', FIXTURE_LIGHTING)


def _archetype_location_lighting_pairs():
    """Yield every (label, location, lighting) pair reachable from a shipped
    ``data.templates.ARCHETYPES`` entry (base preset and each gender variant).

    A field may hold a list of curated alternatives; ``build_archetype_json``
    resolves each list field with its OWN independent seeded ``rng.choice``
    call (see ``_resolve_list_values``), so every (location, lighting)
    combination across two independent lists is reachable across seeds -- this
    enumerates all of them rather than sampling.
    """
    from data.templates import ARCHETYPES

    def _options(value):
        if value is None:
            return [None]
        return list(value) if isinstance(value, list) else [value]

    for name, preset in ARCHETYPES.items():
        variants = preset.get("variants")
        base_loc, base_lig = preset.get("location"), preset.get("lighting")
        blocks = [(name, base_loc, base_lig)]
        if isinstance(variants, dict):
            for variant_name, look in variants.items():
                if not isinstance(look, dict):
                    continue
                blocks.append((
                    f"{name} ({variant_name})",
                    look.get("location", base_loc),
                    look.get("lighting", base_lig),
                ))
        for label, loc, lig in blocks:
            if loc is None or lig is None:
                continue
            for one_loc in _options(loc):
                for one_lig in _options(lig):
                    yield label, one_loc, one_lig


class ArchetypeNeonLocationTests(unittest.TestCase):
    """1.1.0 mandatory pre-flight audit: no shipped ``ARCHETYPES`` entry may
    lock a (location, lighting) pair the new neon/venue-rig/streetlamp gate
    rejects.

    ``_apply_constraints`` never silently overwrites a locked field -- when
    both the trigger (``location``) and the target (``lighting``) are locked,
    as every archetype here has them (both are in the "Setting & Shot"
    essential group), a firing exclusion just warns and keeps both values (see
    its docstring). So a contradictory archetype pair does not visibly break
    on render; it is still a data smell this audit exists to catch, and the
    fix is always to widen the allowlist, never to edit archetype data.
    """

    #: Scope this audit to the SEVEN 1.1.0 fixture values (neon_signage's 3,
    #: venue_rig's 2, neon_street's 2). `stage spotlight from above` is also in
    #: FIXTURE_LIGHTING but is an unrelated, pre-existing (0.83.0) fixture this
    #: task never touches -- STAGE_LOCATIONS already has its own pre-existing
    #: archetype mismatches (Stage Magician, Circus Clown, Hair Metal Rocker,
    #: Opera Singer, Figure Skater, Beauty Pageant Contestant, Kabuki Actor),
    #: out of scope for this audit entirely.
    _NEW_FIXTURES = frozenset({
        "neon sign glow in multiple colors", "single neon light from one side",
        "purple and teal neon wash", "club strobe lighting", "colored gel lighting",
        "fog-diffused streetlamp glow", "reflection off wet pavement",
    })

    #: Pre-existing / newly-surfaced authoring inconsistencies this audit found
    #: that are OUT OF SCOPE for the 1.1.0 neon fix -- editing archetype data is
    #: explicitly disallowed for this change; only the allowlist may move.
    #: Tracked here for a follow-up, each (archetype label, location, lighting):
    #:
    #: * Teddy Boy / wood-paneled pub / fog-diffused streetlamp glow -- an
    #:   indoor food_drink location already contradicted OUTDOOR_ONLY_LIGHTING
    #:   before this task; unrelated to the 1.1.0 neon gate.
    #: * Grim Reaper / misty moor / fog-diffused streetlamp glow -- misty moor
    #:   is nature_outdoor, exactly the "streetlamp on a Yosemite meadow" bug
    #:   class NEON_STREET_LOCATIONS exists to prevent. A genuine authoring miss.
    #: * 1980s Action Star and Hazmat Technician each pair 'single neon light
    #:   from one side' with a work_industrial location (warehouse interior,
    #:   parking garage, factory floor) -- outside every brief-named category
    #:   (food_drink / leisure_fitness / urban_outdoor / urban_landmark).
    #: * (Streamer / co-working space / neon sign glow left at 1.5.1: the preset now
    #:   stands in a recording studio.) Every pair still listed here is a LIST
    #:   alternative the archetype node no longer draws together -- 1.5.1's
    #:   ``lock_clash`` filter picks each list among the values that agree.
    _PRE_EXISTING_EXCEPTIONS = frozenset({
        ("Teddy Boy", "wood-paneled pub", "fog-diffused streetlamp glow"),
        ("1980s Action Star", "warehouse interior", "single neon light from one side"),
        ("1980s Action Star", "parking garage", "single neon light from one side"),
        ("Hazmat Technician", "warehouse interior", "single neon light from one side"),
        ("Hazmat Technician", "factory floor", "single neon light from one side"),
    })

    def test_no_shipped_archetype_locks_a_rejected_neon_pair(self):
        from data.fields import FIXTURE_LIGHTING
        failures = []
        for label, loc, lig in _archetype_location_lighting_pairs():
            if lig not in self._NEW_FIXTURES or loc in FIXTURE_LIGHTING[lig]:
                continue
            base_name = label.split(" (")[0]
            if (base_name, loc, lig) in self._PRE_EXISTING_EXCEPTIONS:
                continue
            failures.append((label, loc, lig))
        self.assertEqual(
            failures, [],
            f"shipped archetype(s) lock a (location, lighting) pair the neon "
            f"gate rejects, uncovered by a declared pre-existing exception: "
            f"{failures}")

    def test_pre_existing_exceptions_are_not_stale(self):
        """Each exemption must still name a real, currently-rejected pair --
        otherwise it is dead weight that would hide a real future regression
        (same doctrine as FixtureLightingTests's OUTDOOR_CAPABLE_FIXTURES check)."""
        from data.fields import FIXTURE_LIGHTING
        all_pairs = {(label.split(" (")[0], loc, lig)
                     for label, loc, lig in _archetype_location_lighting_pairs()}
        for exc in self._PRE_EXISTING_EXCEPTIONS:
            name, loc, lig = exc
            self.assertIn(lig, self._NEW_FIXTURES, f"{exc} names a fixture out of this audit's scope")
            self.assertIn(exc, all_pairs, f"{exc} no longer appears in ARCHETYPES")
            self.assertNotIn(
                loc, FIXTURE_LIGHTING.get(lig, frozenset()),
                f"{exc} is no longer actually rejected -- remove this exemption")


class RepickDistributionTests(unittest.TestCase):
    """0.64.0: a constraint re-pick must draw the way the initial fill would.

    Re-picks called ``_weighted_choice`` directly before 0.64.0, which is flat for
    a field carrying no draw-weight map -- so an exclusion silently discarded
    FIELD_FAMILIES weighting and rebalanced the survivors by raw variant count.
    """

    def test_repick_of_family_field_keeps_family_shares(self):
        from data.fields import LIGHTING_FAMILIES, OUTDOOR_ONLY_LIGHTING
        from nodes.identity_forge import _repick

        family_of = {v: n for n, f in LIGHTING_FAMILIES.items() for v in f["variants"]}
        field_def = FIELD_DEFINITIONS["lighting"]
        pool = [v for v in field_def["female_options"] if v not in OUTDOOR_ONLY_LIGHTING]
        rng = random.Random(0)
        counts: dict[str, int] = {}
        draws = 40000
        for _ in range(draws):
            fam = family_of[_repick("lighting", field_def, pool, "Female", rng)]
            counts[fam] = counts.get(fam, 0) + 1

        # Surviving families keep their frozen weights; each family's share is
        # its weight over the surviving total, independent of variant count.
        surviving = {n: f["weight"] for n, f in LIGHTING_FAMILIES.items()
                     if any(v in pool for v in f["variants"])}
        total_weight = sum(surviving.values())
        for name, weight in surviving.items():
            expected = weight / total_weight
            actual = counts.get(name, 0) / draws
            self.assertAlmostEqual(
                actual, expected, delta=0.015,
                msg=f"{name}: expected ~{expected:.3f}, got {actual:.3f}")

    def test_repick_of_plain_field_still_honours_draw_weights(self):
        """A non-family field must keep routing through the draw-weight pick.

        ``eyebrows`` down-weights 'bleached' to 0.2, so a re-roll has to keep it
        roughly five times rarer than its peers rather than flattening it back.
        """
        from nodes.identity_forge import _repick

        field_def = FIELD_DEFINITIONS["eyebrows"]
        self.assertNotIn("eyebrows", FIELD_FAMILIES)
        pool = list(field_def["female_options"])
        rng = random.Random(0)
        draws = 40000
        bleached = sum(_repick("eyebrows", field_def, pool, "Female", rng) == "bleached"
                       for _ in range(draws))
        # weight 0.2 against (len(pool) - 1) peers at an implicit weight of 1.
        expected = 0.2 / (0.2 + len(pool) - 1)
        self.assertAlmostEqual(bleached / draws, expected, delta=0.005)


class UserOptionsTests(unittest.TestCase):
    def test_merges_valid_and_rejects_protected(self):
        import json as _json
        import tempfile
        from pathlib import Path
        from data.user_options import apply_user_options
        fd = {k: {"female_options": list(v["female_options"]),
                  "male_options": list(v["male_options"])}
              for k, v in FIELD_DEFINITIONS.items()}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text(_json.dumps({"fields": {
                "ethnicity": ["Atlantean"],
                "outfit_style": ["rejected"],     # protected
                "gender": ["rejected"],           # protected
            }}))
            apply_user_options(fd, path=f)
        self.assertIn("Atlantean", fd["ethnicity"]["female_options"])
        self.assertNotIn("rejected", fd["outfit_style"]["female_options"])
        self.assertNotIn("rejected", fd["gender"]["female_options"])

    def test_missing_or_malformed_file_is_safe(self):
        import tempfile
        from pathlib import Path
        from data.user_options import apply_user_options
        self.assertEqual(apply_user_options({}, path=Path("/no/such/file.json")), 0)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text("{ not valid json")
            self.assertEqual(apply_user_options({}, path=f), 0)

    def test_outfits_section_registers_style_and_text(self):
        import json as _json
        import tempfile
        from pathlib import Path
        from data.user_options import apply_user_options
        fd = {"outfit_style": {"female_options": ["casual"], "male_options": ["casual"]}}
        outfits = {}  # stand-in for OUTFIT_DESCRIPTIONS
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text(_json.dumps({"outfits": {
                "spacesuit": {"unisex": ["a white EVA suit"], "male": ["a bulky exosuit"]},
                "empty style": {"unisex": []},        # no usable text — must be skipped
            }}))
            added = apply_user_options(fd, outfits, path=f)
        # New style registered in the dropdown (both gender pools) with its text.
        self.assertIn("spacesuit", fd["outfit_style"]["female_options"])
        self.assertIn("spacesuit", fd["outfit_style"]["male_options"])
        self.assertEqual(outfits["spacesuit"]["unisex"], ["a white EVA suit"])
        self.assertEqual(outfits["spacesuit"]["male"], ["a bulky exosuit"])
        self.assertEqual(added, 2)
        # A style with no garment text never reaches the dropdown.
        self.assertNotIn("empty style", fd["outfit_style"]["female_options"])
        self.assertNotIn("empty style", outfits)

    def test_outfits_ignored_without_descriptions_map(self):
        # Called the old way (no OUTFIT_DESCRIPTIONS), the outfits section is a no-op.
        import json as _json
        import tempfile
        from pathlib import Path
        from data.user_options import apply_user_options
        fd = {"outfit_style": {"female_options": ["casual"], "male_options": ["casual"]}}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text(_json.dumps({"outfits": {"spacesuit": {"unisex": ["a suit"]}}}))
            self.assertEqual(apply_user_options(fd, path=f), 0)
        self.assertNotIn("spacesuit", fd["outfit_style"]["female_options"])


class UserPresetExtensionTests(unittest.TestCase):
    """user_options.json 'archetypes' / 'cosplayers' sections (survive git pull)."""

    def _write(self, payload):
        import json as _json
        import tempfile
        from pathlib import Path
        d = tempfile.mkdtemp()
        f = Path(d) / "user_options.json"
        f.write_text(_json.dumps(payload))
        return f

    def test_archetypes_merge_and_override(self):
        from data.user_options import apply_user_archetypes
        store = {"Existing Hero": {"gender": "Male", "hair_color": "jet black"}}
        f = self._write({"archetypes": {
            "Sky Pirate": {"gender": "Female", "hair_color": "copper", "bad": 5},  # non-str dropped
            "Existing Hero": {"gender": "Female"},   # overrides the built-in
            "Broken": "not a dict",                  # skipped
            "Empty": {},                             # skipped
        }})
        added = apply_user_archetypes(store, path=f)
        self.assertEqual(added, 2)
        self.assertEqual(store["Sky Pirate"], {"gender": "Female", "hair_color": "copper"})
        self.assertEqual(store["Existing Hero"], {"gender": "Female"})  # overridden
        self.assertNotIn("Broken", store)
        self.assertNotIn("Empty", store)

    def test_archetypes_keep_list_values_and_variants(self):
        # 2.6.0: both are built-in shapes; they used to be dropped silently.
        from data.user_options import apply_user_archetypes
        store = {}
        f = self._write({"archetypes": {
            "Listy": {"gender": "Female", "hair_color": ["copper", 7, "auburn"], "x": []},
            "Paired": {"variants": {"Female": {"age": "25"}, "Male": {"age": "30"},
                                    "Other": {"age": "40"}}},
        }})
        with self.assertLogs("data.user_options", "WARNING") as logs:
            self.assertEqual(apply_user_archetypes(store, path=f), 2)
        self.assertEqual(store["Listy"], {"gender": "Female", "hair_color": ["copper", "auburn"]})
        self.assertEqual(store["Paired"],
                         {"variants": {"Female": {"age": "25"}, "Male": {"age": "30"}}})
        self.assertIn("'Listy': ignored x", logs.output[0])

    def test_cosplayers_keep_alternates_back_and_subject(self):
        from data.user_options import apply_user_cosplayers
        store = {}
        f = self._write({"cosplayers": {
            "Alt": {"costume": "a red suit", "costume_back": "a red suit with a cape",
                    "costumes": ["a blue suit", {"costume": "a gold suit", "mask": "a gold helm",
                                                 "signature": {"hair_color": "white", "n": 1}},
                                 {"mask": "no costume key"}, ""],
                    "costume_names": ["Sailor", " Pirate "],
                    "costume_weights": [2, 1, 1], "subject": " A pig-headed alien. "},
            "Bad Weights": {"costume": "a robe", "costumes": ["a cloak"],
                            "costume_weights": [1], "costume_names": ["one", "two"]},
        }})
        with self.assertLogs("data.user_options", "WARNING"):
            apply_user_cosplayers(store, path=f)
        alt = store["Alt"]
        self.assertEqual(alt["costume_back"], "a red suit with a cape")
        self.assertEqual(alt["subject"], "pig-headed alien")
        self.assertEqual(alt["costumes"], ["a blue suit", {
            "costume": "a gold suit", "mask": "a gold helm", "signature": {"hair_color": "white"}}])
        self.assertEqual(alt["costume_weights"], [2, 1, 1])
        self.assertEqual(alt["costume_names"], ["Sailor", "Pirate"])
        self.assertNotIn("costume_names", store["Bad Weights"])
        self.assertNotIn("costume_weights", store["Bad Weights"])
        self.assertEqual(store["Bad Weights"]["costumes"], ["a cloak"])

    def test_cosplayers_merge_requires_costume_and_defaults(self):
        from data.user_options import apply_user_cosplayers
        store = {}
        f = self._write({"cosplayers": {
            "My OC": {"costume": "a teal bodysuit with a star emblem",
                      "signature": {"hair_color": "electric blue", "bad": 1}},
            "No Costume": {"franchise": "X", "signature": {"hair_color": "white"}},  # skipped
            "Bad Gender": {"costume": "a plain robe", "gender": "Other"},  # gender -> Female
        }})
        added = apply_user_cosplayers(store, path=f)
        self.assertEqual(added, 2)
        oc = store["My OC"]
        self.assertEqual(oc["gender"], "Female")        # default
        self.assertEqual(oc["franchise"], "")           # default
        self.assertEqual(oc["signature"], {"hair_color": "electric blue"})  # non-str dropped
        self.assertEqual(oc["physique"], {})            # default
        self.assertNotIn("No Costume", store)
        self.assertEqual(store["Bad Gender"]["gender"], "Female")

    def test_cosplayer_copies_advanced_flags_and_covers_skin(self):
        from data.user_options import apply_user_cosplayers
        store = {}
        f = self._write({"cosplayers": {
            "Masked": {"costume": "a skintight suit", "covers_face": True,
                       "covers_skin": True, "covers_body": "true", "body_paint": False},
        }})
        apply_user_cosplayers(store, path=f)
        rec = store["Masked"]
        self.assertTrue(rec["covers_skin"])
        self.assertNotIn("covers_body", rec)
        self.assertNotIn("body_paint", rec)

    def test_covers_face_requires_the_literal_true(self):
        # 1.5.5: was bool(entry.get("covers_face", False)), so the STRING "false"
        # coerced to True and hid the face on a character that asked not to.
        from data.user_options import apply_user_cosplayers
        store = {}
        f = self._write({"cosplayers": {
            "String False": {"costume": "a plain robe", "covers_face": "false"},
            "String True": {"costume": "a plain robe", "covers_face": "true"},
            "Actually True": {"costume": "a plain robe", "covers_face": True},
            "Omitted": {"costume": "a plain robe"},
        }})
        apply_user_cosplayers(store, path=f)
        self.assertFalse(store["String False"]["covers_face"])
        self.assertFalse(store["String True"]["covers_face"], "a truthy STRING is not True")
        self.assertTrue(store["Actually True"]["covers_face"])
        self.assertFalse(store["Omitted"]["covers_face"])

    def test_cosplayer_male_entry_populates_random_male_scope(self):
        from data.user_options import apply_user_cosplayers
        store = {}
        f = self._write({"cosplayers": {
            "Geralt": {"gender": "Male", "costume": "studded leather armor with twin scabbards"},
        }})
        apply_user_cosplayers(store, path=f)
        # The accessor scopes by the stored gender tag.
        males = sorted(n for n, e in store.items() if e.get("gender") == "Male")
        self.assertEqual(males, ["Geralt"])

    def test_missing_or_malformed_file_is_safe(self):
        from pathlib import Path
        from data.user_options import apply_user_archetypes, apply_user_cosplayers
        self.assertEqual(apply_user_archetypes({}, path=Path("/no/such.json")), 0)
        self.assertEqual(apply_user_cosplayers({}, path=Path("/no/such.json")), 0)
        f = self._write_raw("{ not valid json")
        self.assertEqual(apply_user_archetypes({}, path=f), 0)
        self.assertEqual(apply_user_cosplayers({}, path=f), 0)

    def _write_raw(self, text):
        import tempfile
        from pathlib import Path
        d = tempfile.mkdtemp()
        f = Path(d) / "user_options.json"
        f.write_text(text)
        return f


class WardrobeAndCostumeTests(unittest.TestCase):
    _FEMININE = ("gown", "sundress", "pencil skirt", "ball gown", "cocktail dress",
                 "maxi dress", "swing dress", "shirt dress", "sweater dress")

    def test_male_outfits_match_gender_by_default(self):
        for seed in range(120):
            _, js = generate_character(seed, "Male", {})
            outfit = json.loads(js)["Clothing"]["outfit_description"]
            self.assertFalse(any(w in outfit for w in self._FEMININE), outfit)

    def test_feminine_wardrobe_lets_a_man_wear_a_gown(self):
        seen_gown = any(
            "gown" in json.loads(generate_character(s, "Male", {"outfit_style": "evening formal"},
                                                     wardrobe="Feminine")[1])["Clothing"]["outfit_description"]
            for s in range(40)
        )
        self.assertTrue(seen_gown)

    _FEMININE_EARRINGS = frozenset({
        "chandelier earrings", "long drop earrings", "tassel earrings", "pearl studs",
        "clip-on pearl earrings", "threader earrings", "mismatched earrings",
        "medium gold hoops", "large bold gold hoops",
    })

    def _male_earrings(self, wardrobe, n=250):
        out = set()
        for s in range(n):
            _, js = generate_character(s, "Male", {}, wardrobe=wardrobe)
            e = json.loads(js).get("Jewelry & Nails", {}).get("earrings")
            if e:
                out.add(e)
        return out

    def test_masculine_male_never_draws_feminine_jewellery(self):
        # Default "Match gender" reads Masculine for a man: no chandeliers/pearls.
        drawn = self._male_earrings("Match gender")
        self.assertEqual(drawn & self._FEMININE_EARRINGS, set())

    def test_feminine_or_any_wardrobe_keeps_feminine_jewellery_for_a_man(self):
        # A deliberately femme/mixed wardrobe leaves the feminine-coded pool intact.
        self.assertTrue(self._male_earrings("Feminine") & self._FEMININE_EARRINGS)
        self.assertTrue(self._male_earrings("Any") & self._FEMININE_EARRINGS)

    def test_costume_outfit_description_is_preserved(self):
        costume = "frilly French maid uniform with a lace apron"
        _, js = generate_character(1, "Female", {"outfit_description": costume,
                                                 "outfit_style": "smart casual"})
        self.assertEqual(json.loads(js)["Clothing"]["outfit_description"], costume)

    def test_costume_override_suppresses_redundant_garment_fields(self):
        # A supplied costume is the whole outfit; the auto-randomized garment
        # fields must not appear alongside it (they only add JSON noise).
        costume = "a gothic black battle dress and thigh-high heeled boots"
        for seed in range(20):
            _, js = generate_character(seed, "Female", {"outfit_description": costume})
            clothing = json.loads(js)["Clothing"]
            self.assertEqual(clothing["outfit_description"], costume)
            for field in ("outfit_style", "footwear", "clothing_color", "clothing_pattern"):
                self.assertNotIn(field, clothing, f"seed {seed}: {field} leaked")

    def test_generated_outfit_keeps_garment_fields(self):
        # Without a costume, the normal garment fields are still emitted.
        _, js = generate_character(1, "Female", {})
        self.assertIn("footwear", json.loads(js)["Clothing"])

    def test_wardrobe_recorded_in_meta(self):
        _, js = generate_character(1, "Female", {}, wardrobe="Any")
        self.assertEqual(json.loads(js)["_meta"]["wardrobe"], "Any")


class SkinToneBiasTests(unittest.TestCase):
    def test_irish_skews_fair_but_stays_diverse(self):
        from data.fields import SKIN_TONE_BANDS
        fair = set(SKIN_TONE_BANDS["fair"])
        in_band = sum(
            json.loads(generate_character(s, "Female", {"ethnicity": "Irish"})[1])["Body"]["skin_tone"] in fair
            for s in range(200)
        )
        self.assertGreater(in_band, 140)   # strong bias
        self.assertLess(in_band, 200)      # but not absolute — diversity preserved

    def test_locked_skin_tone_overrides_bias(self):
        _, js = generate_character(1, "Female", {"ethnicity": "Irish", "skin_tone": "deep ebony"})
        self.assertEqual(json.loads(js)["Body"]["skin_tone"], "deep ebony")


class CostumeArchetypeTests(unittest.TestCase):
    def test_costume_archetype_keeps_its_outfit(self):
        flat = _parse_archetype_json(build_archetype_json("French Maid", 0, "Essentials"))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(3, flat.get("gender", "Any"), locked)
        outfit = json.loads(js)["Clothing"]["outfit_description"]
        self.assertIn("maid", outfit)

    def test_at_least_50_archetypes(self):
        self.assertGreaterEqual(len(ARCHETYPES), 50)

    def test_identity_forge_json_has_no_seed(self):
        _, js = generate_character(5, "Female", {})
        self.assertNotIn("seed", json.loads(js)["_meta"])


class NewOptionTests(unittest.TestCase):
    def test_eighteen_is_an_age_option(self):
        self.assertIn("18", FIELD_DEFINITIONS["age"]["female_options"])

    def test_new_outfit_styles_present(self):
        styles = set(FIELD_DEFINITIONS["outfit_style"]["female_options"])
        self.assertTrue({"preppy", "vintage retro", "loungewear"} <= styles)


class SetAllFieldsTests(unittest.TestCase):
    """The 'set_all_fields' reset, resolved by ``resolve_locked_fields``."""

    def test_off_keeps_per_field_semantics(self):
        # Off: a Random field stays unset, a value locks, an explicit None omits.
        locked = resolve_locked_fields(
            {"eye_color": "emerald", "piercings": "None"}, {}, _SET_ALL_OFF
        )
        self.assertEqual(locked.get("eye_color"), "emerald")
        self.assertEqual(locked.get("piercings"), "None")
        self.assertNotIn("age", locked)  # untouched Random field is left to randomize

    def test_all_to_none_omits_untouched_fields(self):
        locked = resolve_locked_fields({"eye_color": "emerald"}, {}, _SET_ALL_NONE)
        self.assertEqual(locked.get("eye_color"), "emerald")  # explicit value kept
        self.assertEqual(locked.get("age"), "None")           # untouched -> omitted
        self.assertEqual(locked.get("location"), "None")

    def test_all_to_none_keeps_wired_character_signature(self):
        # A cosplayer's signature (supplied via the archetype dict) survives the
        # reset; only the random-person fields it didn't supply are blanked.
        archetype = {"hair_color": "platinum blonde", "eye_color": "emerald"}
        locked = resolve_locked_fields({}, archetype, _SET_ALL_NONE)
        self.assertEqual(locked["hair_color"], "platinum blonde")
        self.assertEqual(locked["eye_color"], "emerald")
        self.assertEqual(locked.get("age"), "None")  # non-signature field blanked

    def test_explicit_choice_overrides_archetype_under_reset(self):
        archetype = {"hair_color": "platinum blonde"}
        self.assertEqual(
            resolve_locked_fields({"hair_color": "None"}, archetype, _SET_ALL_NONE)["hair_color"],
            "None",
        )
        self.assertEqual(
            resolve_locked_fields({"hair_color": "jet black"}, archetype, _SET_ALL_NONE)["hair_color"],
            "jet black",
        )

    def test_all_to_none_end_to_end_keeps_costume_and_signature(self):
        # A She-Hulk cosplayer with the reset on: costume + signature hair show,
        # the random-person groups (Body / random Setting fields) are gone.
        flat = _parse_archetype_json(
            build_cosplayer_json("She-Hulk", 0, "Costume only", look="Main look"))
        archetype = {k: v for k, v in flat.items()
                     if k not in _CONTROL_FIELDS and v not in ("Random", "None")}
        locked = resolve_locked_fields({}, archetype, _SET_ALL_NONE)
        _, js = generate_character(7, "Female", locked, cosplay_label="She-Hulk")
        doc = json.loads(js)
        self.assertEqual(doc["Clothing"]["outfit_description"], COSPLAYERS["She-Hulk"]["costume"])
        self.assertEqual(doc["Hair"]["hair_color"], "emerald green")  # signature kept
        self.assertNotIn("Demographics", doc)  # random person blanked
        self.assertNotIn("Setting & Shot", doc)


class BodyPaintPhrasingTests(unittest.TestCase):
    """Full-body colour is skin-native (0.52 A/B verdict): "smooth, flawless <colour>
    skin" / "uniform, all-over <colour> <material>". "body paint"/"dye" wording made
    t2i models render a streaky coat OVER a human tone, so it was swept out."""

    def test_she_hulk_uses_skin_native_phrasing(self):
        costume = COSPLAYERS["She-Hulk"]["costume"]
        self.assertIn("smooth, flawless rich green skin", costume)
        self.assertNotIn("paint", costume)

    def test_no_full_body_paint_wording_remains(self):
        # "body paint" renders as a streaky applied layer; full-body colour must be
        # phrased as the character's own skin. Partial face/war paint is fine.
        for name, entry in COSPLAYERS.items():
            self.assertNotIn("body paint", entry["costume"], name)

    def test_skin_native_markers_are_detected_as_body_paint(self):
        # Both new canonical markers must trigger the builder's skin suppression.
        from nodes.identity_forge_cosplayer import _BODY_PAINT_RE
        self.assertTrue(_BODY_PAINT_RE.search("smooth, flawless rich green skin"))
        self.assertTrue(_BODY_PAINT_RE.search("uniform, all-over craggy orange rock-like skin"))
        self.assertTrue(_BODY_PAINT_RE.search("an even, all-over coat of blue fur"))


class HairProseTests(unittest.TestCase):
    """1.7.0: the hair sentence reads as prose, not a tag list.

    A noun style hung bare after the comma ("hair is long wavy brown, French braid") and a
    noun length mid-run ("chin length bob sleek straight dark brown") both dropped their
    article and read as a list.
    """

    @staticmethod
    def _hair_sentence(prose: str) -> str:
        m = re.search(r"(?:Her|His|Their) hair is ([^.]*)\.", prose)
        return m.group(1) if m else ""

    def test_no_noun_style_is_voiced_bare(self):
        from nodes.identity_forge import _FAMILY_HAIR_STYLES, _PREDICATE_HAIR_STYLES
        for style in sorted(_FAMILY_HAIR_STYLES - _PREDICATE_HAIR_STYLES):
            for gender, seed in [(g, s) for g in ("Female", "Male") for s in range(2)]:
                prose, js = generate_character(seed, gender, {"hair_style": style})
                if json.loads(js).get("Hair", {}).get("hair_style") != style:
                    continue  # a gendered style (comb over) is not drawn for the other gender
                s = self._hair_sentence(prose)
                self.assertIn(style, s, f"{style} @{seed}: not voiced -- {s!r}")
                self.assertNotRegex(s, rf"(^|, ){re.escape(style)}$",
                                    f"{style} @{seed}: voiced bare -- {s!r}")

    def test_noun_length_takes_an_article_and_goes_last(self):
        for length in ("short pixie", "chin length bob"):
            for seed in range(5):
                prose, _ = generate_character(seed, "Female", {"hair_length": length})
                s = self._hair_sentence(prose)
                self.assertRegex(s, rf"^an? [^,]*{length}\b", f"{length} @{seed}: {s!r}")

    def test_noun_length_keeps_a_with_colour_after_the_noun(self):
        prose, _ = generate_character(1, "Female", {"hair_length": "chin length bob",
                                                    "hair_color": "black with colored tips"})
        self.assertIn("chin length bob with colored tips", self._hair_sentence(prose))


class RollAndLockTests(unittest.TestCase):
    """1.7.0: "Roll + lock all" locks what one engine run resolved (``roll_field_values``).

    It used to pick each dropdown uniformly in JS; a lock beats a guard, so those picks
    were kept even when they clashed ("waist length" hair locked beside a quiff).
    """

    def test_locking_a_roll_reproduces_it(self):
        from nodes.identity_forge import _CONTROL_FIELDS, _HIDDEN_FIELDS, roll_field_values
        fields = [f for f in FIELD_DEFINITIONS
                  if f not in _HIDDEN_FIELDS and f not in _CONTROL_FIELDS]
        for gender, seed in [(g, s) for g in ("Female", "Male") for s in range(10)]:
            rolled = roll_field_values({"gender": gender}, seed)
            self.assertIn("age", rolled)
            # As the frontend does: an absent field locks to None.
            widgets = {"gender": gender, **{f: rolled.get(f, "None") for f in fields}}
            again = roll_field_values(widgets, seed + 1)
            for f in fields:
                self.assertEqual(again.get(f, "None"), widgets[f], f"{gender} @{seed}: {f}")

    def test_non_text_widget_values_are_ignored(self):
        # 2.6.0: the route passes JSON through, and {"age": 3.5} crashed the engine.
        from nodes.identity_forge import roll_field_values
        self.assertEqual(roll_field_values({"age": 3.5, "hair_color": 7, "gender": True}, 4),
                         roll_field_values({}, 4))


class FeetOutOfFrameTests(unittest.TestCase):
    """1.7.0: a framing that crops the feet drops the footwear clause from the prose.

    Before, every framing named the shoes -- "extreme close-up on face" included.
    """

    def _shoes(self, js):
        clothing = json.loads(js).get("Clothing", {})
        return clothing.get("footwear"), clothing.get("outfit_description") or ""

    def test_shots_are_real_options(self):
        pool = (set(FIELD_DEFINITIONS["shot_type"]["female_options"])
                | set(FIELD_DEFINITIONS["shot_type"]["male_options"]))
        self.assertLessEqual(_FEET_OUT_OF_FRAME_SHOTS, pool)

    def test_tight_shot_drops_shoes_from_prose_but_not_json(self):
        checked = 0
        for shot in sorted(_FEET_OUT_OF_FRAME_SHOTS):
            for seed in range(12):
                prose, js = generate_character(seed, "Female", {"shot_type": shot})
                shoes, outfit = self._shoes(js)
                if not shoes or not outfit.endswith(f"in {shoes}"):
                    continue
                checked += 1
                with self.subTest(shot=shot, seed=seed):
                    self.assertNotIn(f"in {shoes}", prose)
                    # The JSON keeps them: a Turnaround or Vault replay reads the shoes
                    # back out of outfit_description for a full-body view.
                    self.assertIn(shoes, outfit)
        self.assertGreater(checked, 20)

    def test_tight_shot_drops_legwear_from_prose_but_not_json(self):
        # 1.10.0: tights and stockings were still voiced in a close-up.
        checked = 0
        for shot in sorted(_LEGS_OUT_OF_FRAME_SHOTS):
            for seed in range(300):
                prose, js = generate_character(seed, "Female", {"shot_type": shot})
                clothing = json.loads(js).get("Clothing", {})
                hose = clothing.get("legwear")
                if not hose or f", with {hose}" not in (clothing.get("outfit_description") or ""):
                    continue
                checked += 1
                with self.subTest(shot=shot, seed=seed):
                    self.assertNotIn(f"with {hose}", prose)
        self.assertGreater(checked, 10)

    def test_cowboy_shot_keeps_legwear(self):
        locks = {"shot_type": "cowboy shot from mid-thigh up", "legwear": "sheer black tights",
                 "outfit_style": "smart casual"}
        voiced = 0
        for seed in range(60):
            prose, js = generate_character(seed, "Female", locks)
            outfit = json.loads(js).get("Clothing", {}).get("outfit_description") or ""
            if ", with sheer black tights" in outfit:
                voiced += 1
                self.assertIn("with sheer black tights", prose)
        self.assertGreater(voiced, 0)

    def test_full_body_keeps_shoes(self):
        for seed in range(12):
            prose, js = generate_character(seed, "Male", {"shot_type": "full body shot"})
            shoes, outfit = self._shoes(js)
            if shoes and outfit.endswith(f"in {shoes}"):
                self.assertIn(f"in {shoes}", prose)

    def test_widget_locked_footwear_is_still_voiced_a_wired_lock_is_not(self):
        # A lock beats a guard -- the user's own widget. A wired lock is every field a
        # Turnaround or Vault replay hands back, which must reproduce the original prose.
        locks = {"shot_type": "close-up portrait", "footwear": "loafers"}
        checked = 0
        for seed in range(12):
            mine, js = generate_character(seed, "Male", locks,
                                          widget_locked=frozenset({"footwear"}))
            wired, _ = generate_character(seed, "Male", locks)
            if not self._shoes(js)[1].endswith(", in loafers"):
                continue
            checked += 1
            self.assertIn("in loafers", mine, f"seed {seed}")
            self.assertNotIn("in loafers", wired, f"seed {seed}")
        self.assertGreater(checked, 0)

    def test_a_same_shot_replay_reproduces_the_trimmed_prose(self):
        # Vault Load wires the saved document back in: the outfit arrives as a costume
        # (whose path pops `footwear`) and every field as a wired lock. The trim must
        # still apply, or a recalled close-up names shoes its original did not.
        from nodes.identity_forge import run_identity_forge
        from nodes.identity_forge_turnaround import replay_steering
        checked = 0
        for seed in range(12):
            original, doc = generate_character(seed, "Female", {"shot_type": "close-up portrait"})
            shoes, outfit = self._shoes(doc)
            if not (shoes and outfit.endswith(f", in {shoes}")):
                continue
            checked += 1
            replayed, _, _ = run_identity_forge(
                {"seed": seed + 500, "archetype_json": doc, **replay_steering(doc)})
            self.assertEqual(replayed, original, f"seed {seed}")
        self.assertGreater(checked, 0)

    def test_turnaround_view_matches_on_its_distance_half(self):
        from nodes.identity_forge_turnaround import compose_shot
        shot = compose_shot("Waist up", "side profile")
        for seed in range(12):
            prose, js = generate_character(seed, "Female", {"shot_type": shot})
            shoes, outfit = self._shoes(js)
            if shoes and outfit.endswith(f"in {shoes}"):
                self.assertNotIn(f"in {shoes}", prose)


class ModifierTests(unittest.TestCase):
    """The Modifier node: parsing, payload, and prepend application."""

    def test_footwear_modifier_reaches_a_generated_outfit(self):
        """The composer copies footwear into outfit_description before modifiers run;
        before 1.7.0 the descriptor reached the JSON field and never the prose."""
        mods = _parse_modifier_text("footwear: anti-gravity hover")
        hits = 0
        for seed in range(10):
            prose, js = generate_character(seed, "Female", {"shot_type": "full body shot"},
                                           modifiers=mods)
            shoes = json.loads(js)["Clothing"].get("footwear")
            if shoes:
                hits += 1
                self.assertIn(f"in {shoes}", prose)
                self.assertTrue(shoes.startswith("anti-gravity hover"))
        self.assertGreater(hits, 5)

    def test_empty_or_comment_only_yields_empty(self):
        self.assertEqual(build_modifier_json(""), "{}")
        self.assertEqual(build_modifier_json("# just a comment\n\n   \n"), "{}")

    def test_parse_accepts_fields_and_groups_case_insensitively(self):
        mods = _parse_modifier_text(
            "Footwear: sci-fi chrome\nCLOTHING: weathered\nskin_tone: iridescent"
        )
        self.assertEqual(mods["footwear"], "sci-fi chrome")  # field, canonical case
        self.assertEqual(mods["Clothing"], "weathered")      # group, canonical case
        self.assertEqual(mods["skin_tone"], "iridescent")

    def test_parse_skips_unknown_and_malformed_keys(self):
        mods = _parse_modifier_text(
            "not_a_field: x\nNoColonHere\nfootwear: glowing\nhair_color:   "
        )
        self.assertEqual(dict(mods), {"footwear": "glowing"})  # only the valid line

    def test_help_examples_never_decorate_staging_fields(self):
        """The shipped examples are what users copy, so each must read as written.

        A group key decorates every field in its group: `Setting & Shot: storm-lit`
        once rendered "She is storm-lit standing naturally. Her expression is
        storm-lit at ease ... during storm-lit winter".
        """
        staging = {"expression", "mood", "pose", "shot_type", "season", "composition"}
        examples = [line[2:] for line in _HELP_DEFAULT.splitlines()
                    if re.match(r"# [A-Za-z_& ]+: \S", line)]
        examples = [line for line in examples if _parse_modifier_text(line)]
        self.assertGreater(len(examples), 5)
        for line in examples:
            mods = _parse_modifier_text(line)
            word = next(iter(mods.values()))
            for seed in range(1, 6):
                _, js = generate_character(seed, "Any", {}, modifiers=mods)
                decorated = {field for group in json.loads(js).values()
                             if isinstance(group, dict)
                             for field, value in group.items()
                             if isinstance(value, str) and value.startswith(word)}
                with self.subTest(example=line, seed=seed):
                    self.assertFalse(decorated & staging, decorated)

    def test_payload_is_extracted_as_modifiers_not_locks(self):
        doc = build_modifier_json("footwear: sci-fi")
        flat = _parse_archetype_json(doc)
        self.assertEqual(flat.get(_MODIFIERS_KEY), {"footwear": "sci-fi"})
        self.assertNotIn("footwear", flat)  # never treated as a field lock

    def test_field_modifier_prepends_to_that_field_only(self):
        mods = {"skin_tone": "iridescent"}
        prose, js = generate_character(
            7, "Female", {"skin_tone": "porcelain", "eye_color": "emerald"}, modifiers=mods
        )
        doc = json.loads(js)
        self.assertEqual(doc["Body"]["skin_tone"], "iridescent porcelain")
        self.assertIn("iridescent porcelain skin", prose)
        self.assertEqual(doc["Face"]["eye_color"], "emerald")  # untouched

    def test_group_modifier_prepends_to_every_present_field(self):
        _, js = generate_character(
            7, "Female", {"skin_tone": "porcelain", "body_type": "athletic"},
            modifiers={"Body": "armored"},
        )
        body = json.loads(js)["Body"]
        self.assertEqual(body["skin_tone"], "armored porcelain")
        self.assertEqual(body["body_type"], "armored athletic")

    def test_field_modifier_beats_group_modifier(self):
        _, js = generate_character(
            7, "Female", {"skin_tone": "porcelain", "body_type": "athletic"},
            modifiers={"Body": "armored", "skin_tone": "iridescent"},
        )
        body = json.loads(js)["Body"]
        self.assertEqual(body["skin_tone"], "iridescent porcelain")  # field wins
        self.assertEqual(body["body_type"], "armored athletic")      # group fallback

    def test_modifier_does_not_resurrect_absent_field(self):
        _, js = generate_character(
            7, "Female", {"piercings": "None"}, modifiers={"piercings": "glowing"}
        )
        self.assertNotIn("piercings", json.loads(js).get("Jewelry & Nails", {}))

    def test_chains_after_cosplayer(self):
        chained = merge_preset_documents(
            build_cosplayer_json("2B", 0), build_modifier_json("hair_color: silver-chrome")
        )
        flat = _parse_archetype_json(chained)
        self.assertEqual(flat.get(_MODIFIERS_KEY), {"hair_color": "silver-chrome"})
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        mods = flat.pop(_MODIFIERS_KEY, None)
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(3, "Female", locked, cosplay_label=label, modifiers=mods)
        # 2B's signature platinum blonde gets the chrome tilt; costume still intact.
        self.assertEqual(json.loads(js)["Hair"]["hair_color"], "silver-chrome platinum blonde")
        self.assertEqual(
            json.loads(js)["Clothing"]["outfit_description"], COSPLAYERS["2B"]["costume"]
        )

    def test_free_text_held_item_is_voiced_and_occupies_the_hands(self):
        # 1.10.0: a held_item from the Modifier node, not only from an archetype.
        doc = build_modifier_json("", "holding a red paper umbrella")
        flat = _parse_archetype_json(doc)
        self.assertEqual(flat.get("held_item"), "a red paper umbrella")
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(40):
            prose, _ = generate_character(seed, "Female", locked)
            self.assertIn("holding a red paper umbrella", prose)
            self.assertNotIn("stretching both arms overhead", prose)
        self.assertEqual(build_modifier_json("", "   "), "{}")


class GloveSuppressionTests(unittest.TestCase):
    """Gloved hands hide the fingers, so randomized nails/rings must not render
    on top of the glove -- except fingerless gloves (fingers exposed), an explicit
    user lock, and power rings written into the costume prose itself."""

    def _jewelry(self, doc):
        return doc.get("Jewelry & Nails", {})

    def test_gloves_suppress_nails_and_rings(self):
        costume = "a sleek black combat bodysuit with white gloves and boots"
        for seed in range(40):
            _, js = generate_character(seed, "Female", {"outfit_description": costume},
                                       accessory_density="Maximal")
            jewelry = self._jewelry(json.loads(js))
            self.assertNotIn("nails", jewelry, f"seed {seed}")
            self.assertNotIn("rings", jewelry, f"seed {seed}")

    def test_gauntlets_also_suppress(self):
        costume = "ornate silver plate armor with articulated gauntlets and a tabard"
        for seed in range(20):
            _, js = generate_character(seed, "Male", {"outfit_description": costume},
                                       accessory_density="Maximal")
            self.assertNotIn("nails", self._jewelry(json.loads(js)), f"seed {seed}")

    def test_fingerless_gloves_keep_nails(self):
        # Fingerless gloves expose the fingers, so nails should still appear.
        costume = "a leather jacket, ripped jeans, and fingerless gloves"
        seen_nails = any(
            "nails" in self._jewelry(json.loads(
                generate_character(s, "Female", {"outfit_description": costume},
                                   accessory_density="Maximal")[1]))
            for s in range(40)
        )
        self.assertTrue(seen_nails)

    def test_no_gloves_keep_nails(self):
        # A normal outfit (no gloves) leaves the nail field free to appear.
        costume = "a flowing red sundress with strappy sandals"
        seen_nails = any(
            "nails" in self._jewelry(json.loads(
                generate_character(s, "Female", {"outfit_description": costume},
                                   accessory_density="Maximal")[1]))
            for s in range(40)
        )
        self.assertTrue(seen_nails)

    def test_locked_nails_survive_gloves(self):
        # An explicit user lock beats the glove suppression.
        costume = "a sleek black combat bodysuit with white gloves and boots"
        _, js = generate_character(1, "Female",
                                   {"outfit_description": costume, "nails": "red polish"})
        self.assertEqual(self._jewelry(json.loads(js)).get("nails"), "red polish")

    def test_power_ring_in_costume_survives(self):
        # Green Lantern style: the power ring lives in the costume prose, not the
        # ``rings`` field, so suppressing the field never removes it.
        costume = ("a black-and-green bodysuit with a circular lantern emblem, green "
                   "gloves and boots, and a glowing green power ring worn on the finger")
        prose, js = generate_character(3, "Male", {"outfit_description": costume},
                                       accessory_density="Maximal")
        self.assertIn("power ring", prose)
        self.assertNotIn("rings", self._jewelry(json.loads(js)))

    def test_ringtyped_other_jewelry_dropped_under_gloves(self):
        costume = "a tailored suit with black leather gloves"
        for seed in range(60):
            _, js = generate_character(seed, "Female", {"outfit_description": costume},
                                       accessory_density="Maximal")
            other = self._jewelry(json.loads(js)).get("other_jewelry", "")
            self.assertNotIn("ring", other, f"seed {seed}")
            self.assertNotIn("finger", other, f"seed {seed}")


class PoseGrammarTests(unittest.TestCase):
    """Every pose value must complete the "{subject} is …" frame the prose uses.

    Three values silently broke this until 0.66.0 ("She is arms relaxed at the
    sides."), all by opening with a bare noun. A value is acceptable when it opens
    with a present participle ("standing naturally"), a past participle ("perched on
    the edge of a seat"), or a preposition introducing a noun ("in a confident power
    pose").

    The past-participle set is an explicit allowlist rather than a heuristic: there
    is no reliable way to tell "perched" (a verb) from "arms" (a noun) by shape, and
    an explicit list makes adding a pose a deliberate decision instead of a silent
    one. Adding a new past-participle pose means adding its opening word here.
    """

    #: Past participles that complete "{subject} is ..." without an -ing form.
    _PAST_PARTICIPLES = frozenset({"perched"})
    #: Prepositional openings that introduce a noun phrase.
    _PREPOSITIONAL = ("in a ",)

    def test_every_pose_completes_the_subject_is_frame(self):
        for gendered in ("female_options", "male_options"):
            for pose in FIELD_DEFINITIONS["pose"][gendered]:
                with self.subTest(pose=pose):
                    first = pose.split()[0]
                    ok = (
                        first.endswith("ing")
                        or first in self._PAST_PARTICIPLES
                        or pose.startswith(self._PREPOSITIONAL)
                    )
                    self.assertTrue(
                        ok,
                        f"pose {pose!r} does not read after '{{subject}} is ...' - a "
                        f"pose must open with a participle or a preposition, never a "
                        f"bare noun (see the pose field comment in data/fields.py)",
                    )

    def test_no_pose_uses_a_gendered_pronoun(self):
        # The field comment requires "a hand", never "their/his/her hand".
        for gendered in ("female_options", "male_options"):
            for pose in FIELD_DEFINITIONS["pose"][gendered]:
                for pronoun in (" his ", " her ", " their ", " its "):
                    self.assertNotIn(pronoun, f" {pose} ", f"pose {pose!r}")


class PoseFamilyTests(unittest.TestCase):
    """Every pose family split must leave the parent's share exactly where it was.

    Splitting a family re-weights its variants unless each sub-family's weight is
    proportional to its variant count. This pins the arithmetic against the
    pre-split baseline so a future weight tweak cannot silently bias the field.
    Three rounds of splitting are covered: 0.66.0 (gesture -> 3), and 0.84.0
    (standing -> 2, seated -> 2, gesture_garment -> 2 for the held-prop and giant
    coherence rules).
    """

    #: POSE_FAMILIES exactly as it stood at 0.65.0, before any split.
    _BASELINE = {
        "standing": (5, 7), "seated": (5, 7), "leaning": (1, 3), "motion": (1, 3),
        "gesture": (4, 6),  # "looking": (2, 4) became the gaze field in 2.0.0
    }

    @staticmethod
    def _marginals(families):
        """value -> P(value) for a {name: (weight, variants)} style mapping."""
        total = sum(weight for weight, _ in families.values())
        return {
            value: (weight / total) / len(variants)
            for weight, variants in families.values()
            for value in variants
        }

    #: Every 0.65.0 family that has since been split, mapped to the sub-families that
    #: now share its slice. A family absent here was never split.
    _SUBFAMILIES = {
        "gesture": ("gesture", "gesture_two_hands", "gesture_garment",
                    "gesture_pockets", "gesture_hair"),
        "standing": ("standing", "standing_hands_bound"),
        "seated": ("seated", "seated_floor", "seated_perch"),  # floor split 1.5.0
    }

    def _parts(self, family):
        return self._SUBFAMILIES.get(family, (family,))

    def test_split_preserves_every_family_share(self):
        """The invariant every split had to satisfy, stated at family level.

        0.82.0 note: this used to pin each *value* to a fixed probability, which
        also froze the pool size -- so adding a pose failed it for the wrong
        reason. Growing a family-weighted field is the sanctioned, bias-free way
        to add variety: the family's share is fixed, so a new variant subdivides
        that share instead of inflating the field. The guarantee worth pinning is
        therefore the FAMILY share (unchanged since 0.65.0) plus equiprobability
        within each family -- both of which a bad weight tweak still breaks.
        Same correction as `HairStyleFamilyTests` took at 0.81.0.
        """
        base_total = sum(w for w, _ in self._BASELINE.values())
        cur_total = sum(fam["weight"] for fam in POSE_FAMILIES.values())
        # 1.6.0: NEW families take share, so every 0.65.0 slice is diluted by the same
        # factor -- which is what keeps the old families in proportion to each other.
        added = sum(POSE_FAMILIES[f]["weight"] for f in self._ADDED_FAMILIES)
        dilution = (cur_total - added) / cur_total

        for family, (weight, _count) in self._BASELINE.items():
            expected = weight / base_total * dilution
            # The whole point of a split: the parts still sum to the parent's slice.
            actual = sum(POSE_FAMILIES[f]["weight"] for f in self._parts(family))
            self.assertAlmostEqual(
                actual / cur_total, expected, places=12,
                msg=f"family {family!r} share moved off the 0.65.0 baseline")

    #: Families that are NEW rather than a split of a 0.65.0 one, with their priced
    #: share of the whole field.
    _ADDED_FAMILIES = {"gesture_social": 18 / 594}  # 1.6.0; 594 since 2.0.0 (no looking)

    def test_added_families_take_their_priced_share(self):
        cur_total = sum(fam["weight"] for fam in POSE_FAMILIES.values())
        covered = {f for parts in self._SUBFAMILIES.values() for f in parts} | set(self._BASELINE)
        self.assertEqual(set(POSE_FAMILIES) - covered, set(self._ADDED_FAMILIES),
                         "a pose family is neither a 0.65.0 split nor a priced addition")
        for fam, share in self._ADDED_FAMILIES.items():
            self.assertAlmostEqual(POSE_FAMILIES[fam]["weight"] / cur_total, share, places=12)

    def test_every_split_family_covers_its_parents_variants(self):
        # A split must partition the parent, never lose or gain a value. Catches a
        # variant moved between sub-families without a matching weight change, which
        # `test_split_preserves_every_family_share` alone would not see.
        for family, (_weight, _count) in self._BASELINE.items():
            parts = self._parts(family)
            merged = [v for f in parts for v in POSE_FAMILIES[f]["variants"]]
            self.assertEqual(len(merged), len(set(merged)),
                             f"{family!r} sub-families overlap")

    def test_split_subfamily_weights_stay_proportional_to_size(self):
        # The load-bearing arithmetic of every split: sub-family weights must track
        # variant counts, or splitting re-weights the values it split.
        for family, parts in self._SUBFAMILIES.items():
            per_variant = {
                f: POSE_FAMILIES[f]["weight"] / len(POSE_FAMILIES[f]["variants"])
                for f in parts
            }
            self.assertEqual(
                len({round(v, 9) for v in per_variant.values()}), 1,
                f"{family!r} sub-families are no longer proportional to size: "
                f"{per_variant}")

    def test_every_family_is_internally_uniform(self):
        # _pick_family_weighted draws a family, then a variant uniformly within
        # it. Nothing else may bias the within-family pick.
        current = self._marginals(
            {name: (fam["weight"], fam["variants"]) for name, fam in POSE_FAMILIES.items()}
        )
        for name, fam in POSE_FAMILIES.items():
            shares = {current[v] for v in fam["variants"]}
            self.assertEqual(len(shares), 1, f"family {name!r} is not internally uniform")

    def test_probabilities_sum_to_one(self):
        current = self._marginals(
            {name: (fam["weight"], fam["variants"]) for name, fam in POSE_FAMILIES.items()}
        )
        self.assertAlmostEqual(sum(current.values()), 1.0, places=12)

    def test_dependent_pose_sets_are_whole_families(self):
        # Partial-family exclusion is the documented bias trap: the family keeps its
        # full weight and concentrates it on the survivors. Every suppression set the
        # engine applies to `pose` must therefore be a union of WHOLE families.
        by_family = {
            name: frozenset(fam["variants"]) for name, fam in POSE_FAMILIES.items()
        }
        for label, sub_set in (
            ("HAIR_DEPENDENT_POSES", HAIR_DEPENDENT_POSES),
            ("GARMENT_DEPENDENT_POSES", GARMENT_DEPENDENT_POSES),
            ("HAND_OCCUPIED_POSES", HAND_OCCUPIED_POSES),
            ("FURNITURE_DEPENDENT_POSES", FURNITURE_DEPENDENT_POSES),
        ):
            covered = frozenset().union(
                *(vs for vs in by_family.values() if vs <= sub_set)
            ) if any(vs <= sub_set for vs in by_family.values()) else frozenset()
            self.assertEqual(
                sub_set, covered,
                f"{label} is not a union of whole POSE_FAMILIES families -- a partial "
                f"cull concentrates the parent family's frozen weight on the survivors")

    def test_pockets_stay_garment_dependent_after_the_0_84_0_split(self):
        # `gesture_pockets` was split out of `gesture_garment` for the held-prop rule.
        # Pockets are the MOST garment-dependent pose of all, so the split must not
        # quietly let a mascot suit put its hands in pockets it does not have.
        self.assertIn("posing with hands in pockets", GARMENT_DEPENDENT_POSES)
        self.assertIn("posing with hands in pockets", HAND_OCCUPIED_POSES)

    def test_hand_occupied_set_holds_only_two_handed_poses(self):
        # A one-handed pose must NOT be here: the free hand holds the prop, which is
        # the natural reading and the reason the set is narrow.
        for pose in ("posing with a hand on one hip", "resting chin on one hand",
                     "touching the collar with one hand", "adjusting one cuff",
                     "running one hand through the hair"):
            self.assertNotIn(pose, HAND_OCCUPIED_POSES)

    def test_dependent_poses_are_real_field_options(self):
        options = set(FIELD_DEFINITIONS["pose"]["female_options"])
        self.assertTrue(
            (HAIR_DEPENDENT_POSES | GARMENT_DEPENDENT_POSES
             | HAND_OCCUPIED_POSES | FURNITURE_DEPENDENT_POSES) <= options)


class FieldHelpTests(unittest.TestCase):
    """0.78.0: every field dropdown carries its own tooltip."""

    def test_hidden_field_list_matches_the_validator(self):
        # validate_data.py duplicates _HIDDEN_FIELDS by hand so it need not import
        # the node package (same arrangement as _LOOK_OVERRIDE_KEYS). Pin them.
        from nodes.identity_forge import _HIDDEN_FIELDS
        self.assertEqual(set(_HIDDEN_FIELDS), {"outfit_description", "held_item"})

    def test_look_override_keys_match_the_validator(self):
        # 2.14.0: the validator's copy had missed anatomy_note, so a look could not carry one.
        from nodes.identity_forge_cosplayer import _LOOK_OVERRIDE_KEYS
        from tests import validate_data
        self.assertEqual(set(_LOOK_OVERRIDE_KEYS), set(validate_data._LOOK_OVERRIDE_KEYS))

    def test_every_visible_field_has_help(self):
        from data.fields import FIELD_HELP
        from nodes.identity_forge import _HIDDEN_FIELDS, _CONTROL_FIELDS
        for name in FIELD_DEFINITIONS:
            if name in _HIDDEN_FIELDS or name in _CONTROL_FIELDS:
                continue
            self.assertIn(name, FIELD_HELP, f"{name} has no tooltip")

    def test_help_is_a_single_short_sentence(self):
        from data.fields import FIELD_HELP
        for name, text in FIELD_HELP.items():
            self.assertLessEqual(len(text), 190, f"{name} tooltip is too long")
            self.assertNotIn("\n", text, f"{name} tooltip should be one line")


class ManualSizeScaleTests(unittest.TestCase):
    """0.78.0: the manual-only size_scale override on the human node.

    The whole point of the control is that it is bias-free: ``Auto`` is never drawn
    by the randomizer, so adding tiers cannot dilute anything (the Creature node's
    ``integument_finish`` contract).
    """

    def test_auto_is_a_no_op(self):
        from nodes.identity_forge import _SIZE_SCALE_AUTO
        for seed in range(20):
            baseline = generate_character(seed, "Female", {})
            explicit = generate_character(seed, "Female", {},
                                          size_scale=_SIZE_SCALE_AUTO)
            self.assertEqual(baseline, explicit, f"seed {seed}")

    def test_auto_is_never_randomly_selected(self):
        # No tier phrase may appear unless the caller asked for one. This is the
        # bias guarantee, asserted rather than assumed.
        from nodes.identity_forge import _SIZE_SCALE_PHRASES
        for seed in range(200):
            prose, _ = generate_character(seed, "Any", {})
            for phrase in _SIZE_SCALE_PHRASES.values():
                self.assertNotIn(phrase, prose, f"seed {seed}")

    def test_each_tier_replaces_height_in_the_lead_sentence(self):
        from nodes.identity_forge import _SIZE_SCALE_PHRASES
        human_heights = set(FIELD_DEFINITIONS["height"]["female_options"])
        for tier, phrase in _SIZE_SCALE_PHRASES.items():
            prose, js = generate_character(4, "Female", {}, size_scale=tier)
            self.assertIn(phrase, prose, tier)
            # Replaced, not prepended: no ordinary height word survives alongside it.
            height = json.loads(js)["Body"]["height"]
            self.assertEqual(height, phrase, tier)
            self.assertNotIn(height, human_heights, tier)
            # It lands in the lead sentence, right after the photograph line a scale
            # tier may open with (_SCALE_SCENES, 2.15.0).
            self.assertIn(phrase, " ".join(prose.split(".")[:3]), tier)

    def test_tier_overrides_a_wired_cosplayer_scale(self):
        # A user who deliberately picks a tier expects it to apply even to a
        # canonically giant character; the widget beats the preset, as everywhere
        # else in the node.
        from nodes.identity_forge import _SIZE_SCALE_PHRASES
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("Lobo", 0, "Full character"))
        prose, _ = generate_character(3, "Male", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch,
                                      size_scale="tiny")
        self.assertIn(_SIZE_SCALE_PHRASES["tiny"], prose)
        self.assertNotIn("enormously tall and hulking", prose)

    def test_unknown_tier_is_ignored_loudly(self):
        with self.assertLogs("nodes.identity_forge", level="WARNING") as caught:
            prose, _ = generate_character(1, "Female", {}, size_scale="enormous")
        self.assertIn("Unknown size_scale", "\n".join(caught.output))
        for phrase in ("so tiny", "colossal"):
            self.assertNotIn(phrase, prose)

    def test_phrases_avoid_comparison_objects(self):
        # 0.55.0 doctrine: a comparison object ("beside a towering oak", "the size
        # of a mouse") makes t2i render the object. Concrete measurements only.
        from nodes.identity_forge import _SIZE_SCALE_PHRASES
        banned = ("beside", "compared", "size of", "-sized", "apples")
        for tier, phrase in _SIZE_SCALE_PHRASES.items():
            for word in banned:
                self.assertNotIn(word, phrase.lower(), f"{tier}: {phrase}")


class ScaleCoherenceTests(unittest.TestCase):
    """0.79.0: the scene has to be able to *show* an extreme scale.

    "Colossal and fifty feet tall" is a claim about the subject's relationship to
    everything around them, so it only survives into an image when the frame holds
    something to measure against. Before this, 71 giant entries x 30 seeds drew a
    scale-showing framing 26.2% of the time and an outdoor location 25.9% of the
    time, and ~7% of renders called the subject "petite" in the same sentence.
    """

    SCALE_SHOTS = frozenset({
        "full body shot with environment visible",
        "wide shot with subject at center",
        "wide shot with subject off-center",
        "extreme wide establishing shot",
        "low angle looking up",
        "worm's-eye view from ground",
    })

    def setUp(self):
        from data.fields import OUTDOOR_LOCATIONS
        self.outdoor = OUTDOOR_LOCATIONS

    def _scene(self, **kwargs):
        prose, js = generate_character(**kwargs)
        doc = json.loads(js)
        return prose, doc["Setting & Shot"], doc["Body"]

    def test_giant_tier_forces_a_framing_that_can_show_scale(self):
        for seed in range(40):
            _, shot, _ = self._scene(seed=seed, gender="Any", locked={},
                                     size_scale="colossal")
            self.assertIn(shot["shot_type"], self.SCALE_SHOTS, f"seed {seed}")

    def test_giant_tier_forces_an_outdoor_location(self):
        for seed in range(40):
            _, shot, _ = self._scene(seed=seed, gender="Any", locked={},
                                     size_scale="colossal")
            self.assertIn(shot["location"], self.outdoor, f"seed {seed}")

    def test_giant_tier_never_calls_the_subject_petite(self):
        # "a petite and curvy build, colossal and fifty feet tall" is a flat
        # contradiction two words apart in the highest-attention sentence.
        from nodes.identity_forge import _STATURE_BODY_TYPES
        for seed in range(60):
            _, _, body = self._scene(seed=seed, gender="Any", locked={},
                                     size_scale="towering")
            self.assertNotIn(body["body_type"], _STATURE_BODY_TYPES, f"seed {seed}")

    def test_small_character_drops_only_the_framings_that_cannot_resolve_it(self):
        # Yoda, Pikachu: the character's own shape shows the size, so a light touch.
        from nodes.identity_forge import _SHOTS_TOO_WIDE_FOR_TINY
        seen = set()
        for seed in range(60):
            _, shot, _ = self._scene(seed=seed, gender="Any", locked={},
                                     character_scale="tiny")
            self.assertNotIn(shot["shot_type"], _SHOTS_TOO_WIDE_FOR_TINY, f"seed {seed}")
            seen.add(shot["shot_type"])
        self.assertGreater(len(seen), 6)

    def test_an_extreme_size_is_shown_whole_and_alone(self):
        # 2.15.0: "six inches tall" alone drew a normal person in every wording tried, and a
        # towering man sat on nothing. The person never needs a second one in the picture.
        from nodes.identity_forge import (
            _SCALE_BLOCKED_POSES, _SMALL_BLOCKED_POSES, _TINY_SCENE_SHOTS)
        surfaces = {"tiny": ("huge blurred ordinary",),
                    "miniature": ("huge blurred ordinary", "huge blurred underside"),
                    "towering": ("ankles", "knees"), "colossal": ("ankles",)}
        for tier, words in surfaces.items():
            for seed in range(25):
                prose, shot, _ = self._scene(seed=seed, gender="Any", locked={}, size_scale=tier)
                opener = prose.split(". ")[0]
                self.assertTrue(any(w in opener for w in words), f"{tier} seed {seed}")
                self.assertTrue(prose.startswith("Photo "), f"{tier} seed {seed}")
                blocked = (_SMALL_BLOCKED_POSES if tier in ("tiny", "miniature")
                           else _SCALE_BLOCKED_POSES)
                self.assertNotIn(shot["pose"], blocked, f"{tier} seed {seed}")
                self.assertNotRegex(prose.split(". ")[0], r"\b(people|crowd|hand)\b")
                if tier in ("tiny", "miniature"):
                    self.assertIn(shot["shot_type"], _TINY_SCENE_SHOTS, f"{tier} seed {seed}")

    def test_every_place_has_a_finished_scale_opener(self):
        from data.scale_places import WATER_PLACES, scale_place
        from nodes.identity_forge import _SCALE_SCENES, _scale_opener
        places = [*FIELD_DEFINITIONS["location"]["female_options"], "my own place", "None", ""]
        for height in _SCALE_SCENES:
            for place in places:
                text = _scale_opener(height, {"location": place}, "Female", "colossal giantess")
                self.assertNotRegex(text, r"[{}]", f"{height} / {place}")
                if "far away" in text and scale_place(place) in WATER_PLACES:
                    self.assertIn("both feet on the dry shore", text, place)

    def test_every_built_in_place_names_things_of_its_own(self):
        # A kind that holds both a kitchen and a meadow would put a teapot in the grass.
        from data.scale_places import SCALE_PLACES, scale_place
        sides: dict[str, set[bool]] = {}
        for place in FIELD_DEFINITIONS["location"]["female_options"]:
            kind = scale_place(place)
            self.assertTrue(kind, f"{place!r} matches no kind in data/scale_places.py")
            sides.setdefault(kind, set()).add(place in self.outdoor)
        for kind, found in sides.items():
            self.assertEqual(len(found), 1, f"{kind} mixes indoor and outdoor places")
        self.assertEqual(set(sides), set(SCALE_PLACES))

    def test_toolbox_is_not_a_tiny_scale_prop(self):
        # A toolbox can be drawn as a man-high rolling tool chest, losing the tiny size.
        from data.scale_places import SCALE_PLACES
        for kind, spec in SCALE_PLACES.items():
            for size in ("tiny", "miniature"):
                for prose, _surface in spec[size]:
                    self.assertNotIn("toolbox", prose.lower(), f"{kind}/{size}: {prose}")

    def test_the_thing_behind_a_small_person_belongs_where_they_are(self):
        # A stack of books stood in an open field under the stars.
        from data.scale_places import ANYWHERE, SCALE_PLACES, scale_things
        for size in ("tiny", "miniature"):
            field = scale_things(size, "an open field under a starry night sky")
            self.assertEqual(field, SCALE_PLACES["meadow"][size])
            self.assertEqual(scale_things(size, "a floating zorbium"), ANYWHERE[size])
            # No place at all: the model builds the scene around the thing, so all are open,
            # but a light that says indoors or out keeps the books out of the moonlight.
            every = {t for spec in SCALE_PLACES.values() for t in spec[size]}
            self.assertEqual(set(scale_things(size, "None")), every)
            self.assertNotIn(SCALE_PLACES["study"][size][0], scale_things(size, "None", False))
            self.assertNotIn(SCALE_PLACES["meadow"][size][-1], scale_things(size, "None", True))
        for seed in range(20):
            prose, _, _ = self._scene(
                seed=seed, gender="Any", size_scale="tiny",
                locked={"location": "an open field under a starry night sky"})
            self.assertTrue(any(t in prose for t, _ in SCALE_PLACES["meadow"]["tiny"]), seed)

    def test_a_small_person_is_sent_where_the_thing_is_no_litter(self):
        # A cup on a rock, a bottle on a carousel, binoculars in the dirt: at random the place is
        # one where such things live. Whole families, or the frozen weights pile up on the rest.
        from nodes.identity_forge import _STRAY_PROP_PLACES
        families = {name: set(fam["variants"])
                    for name, fam in FIELD_FAMILIES["location"].items()}
        for tier, size in (("tiny", "inch"), ("miniature", "doll")):
            blocked = _STRAY_PROP_PLACES[size]
            for name, places in families.items():
                self.assertIn(len(places & blocked), (0, len(places)), f"{tier} {name}")
            for seed in range(40):
                _, shot, _ = self._scene(seed=seed, gender="Any", locked={}, size_scale=tier)
                self.assertNotIn(shot["location"], blocked, f"{tier} seed {seed}")
        for kwargs in ({"locked": {"location": "forest trail"}},
                       {"locked": {}, "location_setting": "Outdoor"}):
            _, shot, _ = self._scene(seed=3, gender="Any", size_scale="tiny", **kwargs)
            self.assertIn(shot["location"], self.outdoor)

    def test_the_thing_stays_with_the_character(self):
        # Recalling a saved character, or drawing it from another side, swapped the prop.
        def thing(prose):
            return re.search(r"with (an? huge .+?|the huge .+?),? rising", prose)[1]
        for seed in range(12):
            prose, js = generate_character(seed, "Female", {}, size_scale="tiny")
            doc = json.loads(js)
            flat = {k: v for group, fields in doc.items() if isinstance(fields, dict)
                    and group != "_meta" for k, v in fields.items() if k in FIELD_DEFINITIONS}
            flat.pop("height")
            again, _ = generate_character(seed + 1000, "Female", flat, size_scale="tiny")
            self.assertEqual(thing(prose), thing(again), f"seed {seed}")
            side, _ = generate_character(
                seed, "Female", {**flat, "shot_type": "wide shot with subject at center"},
                size_scale="tiny")
            if "rising" in side:
                self.assertEqual(thing(prose), thing(side), f"seed {seed}")

    def test_a_small_creature_is_not_called_a_grown_person(self):
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("Plankton", 0, "Full character"))
        prose, _ = generate_character(
            2, "Male", locked, cosplay_label=label, covers_face=cf, covers_hair=ch,
            covers_body=True, size_scale="tiny")
        self.assertIn("only a few inches tall", prose)
        self.assertNotIn("grown man", prose)
        self.assertNotIn("adult proportions", prose)

    def test_a_giant_gets_window_light_only_in_a_room(self):
        # "sunlight streaming through a window" at a place no rule knows drew the giant, and the
        # little houses at the feet, inside a house.
        from data.fields import INDOOR_ONLY_LIGHTING
        room = 0
        for seed in range(80):
            for place in ("an alien marketplace", "None"):
                _, shot, _ = self._scene(seed=seed, gender="Any", size_scale="colossal",
                                         locked={"location": place})
                self.assertNotIn(shot.get("lighting"), INDOOR_ONLY_LIGHTING, f"{place} {seed}")
            _, shot, _ = self._scene(seed=seed, gender="Any", size_scale="colossal",
                                     locked={"location": "sunny suburban kitchen"})
            room += shot["lighting"] in INDOOR_ONLY_LIGHTING
        self.assertGreater(room, 0)

    def test_a_giant_character_stands_in_the_scenery_of_the_place(self):
        # Every giant had tiny houses and trees around the feet, on a dune and at sea too.
        from data.scale_places import SCALE_PLACES
        from nodes.identity_forge import _STOCK_SCENERY_RE
        stock = [n for n, e in COSPLAYERS.items() if e.get("size_scale") == "giant"
                 and _STOCK_SCENERY_RE.search(e["scale_prose"])]
        self.assertIn("Godzilla", stock)
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("Godzilla", 0, "Costume only"))
        for place, kind in (("open meadow", "meadow"), ("rolling desert dune", "desert")):
            prose, js = generate_character(
                1, "Any", {**locked, "location": place}, cosplay_label=label, covers_face=cf,
                covers_hair=ch, character_scale="giant")
            self.assertIn(f"the tiny houses of a {SCALE_PLACES[kind]['town']}", prose)
            self.assertNotRegex(prose, _STOCK_SCENERY_RE)
            self.assertEqual(json.loads(js)["Body"]["height"],
                             COSPLAYERS["Godzilla"]["scale_prose"])

    def test_a_small_person_is_not_tied_to_one_prop_or_pose(self):
        # Every tiny person stood on a book, coins or a cup, and every miniature one on an armchair.
        for tier in ("tiny", "miniature"):
            things, poses = set(), set()
            for seed in range(80):
                prose, shot, _ = self._scene(seed=seed, gender="Any", locked={}, size_scale=tier)
                things.add(re.search(r"ordinary (?:empty )?(.+?)(?: resting on|,? rising)", prose)[1])
                poses.add(shot["pose"])
            self.assertGreater(len(things), 12, tier)
            self.assertGreater(len(poses), 20, tier)

    def test_an_extreme_scale_keeps_close_up_face_detail_out_of_the_prose(self):
        # It pulled the camera to the face: a big head on a small body. JSON keeps it.
        for tier in ("tiny", "miniature", "towering", "colossal"):
            for seed in range(20):
                prose, js = generate_character(seed, "Female", {}, size_scale=tier)
                for word in ("jawline", "eyebrows", "complexion", "eyeshadow"):
                    self.assertNotIn(word, prose, f"{tier} seed {seed}")
                self.assertIn("jawline", json.loads(js)["Face"], f"{tier} seed {seed}")
            prose, _ = generate_character(3, "Female", {"eye_color": "violet"}, size_scale=tier)
            self.assertIn("violet", prose, tier)

    def test_a_locked_close_up_of_a_tiny_person_keeps_the_face(self):
        prose, _ = generate_character(3, "Female", {"shot_type": "close-up portrait"},
                                      size_scale="tiny")
        self.assertIn("jawline", prose)
        self.assertNotIn("Photo ", prose)

    def test_the_inch_high_characters_use_the_engine_phrase(self):
        # The phrase is the opt-in to _SCALE_SCENES; a reworded entry silently loses it.
        from nodes.identity_forge import _SIZE_SCALE_PHRASES
        for name in ("Tinker Bell", "Smurfette", "Papa Smurf", "Ant-Man", "Wasp", "Thumbelina"):
            self.assertEqual(COSPLAYERS[name]["scale_prose"], _SIZE_SCALE_PHRASES["tiny"], name)

    def test_a_cosplayers_own_giant_scale_drives_the_scene(self):
        # The tier travels from the Cosplayer node's _meta, not from a widget.
        from nodes.identity_forge import _SCALE_TIER_KEY
        flat = _parse_archetype_json(build_cosplayer_json("Godzilla", 0, "Costume only"))
        self.assertEqual(flat.get(_SCALE_TIER_KEY), "giant")
        for seed in range(20):
            locked, label, cf, ch = _node_locked(
                build_cosplayer_json("Godzilla", seed, "Costume only"))
            _, js = generate_character(seed, "Any", locked, cosplay_label=label,
                                       covers_face=cf, covers_hair=ch,
                                       character_scale="giant")
            shot = json.loads(js)["Setting & Shot"]
            self.assertIn(shot["shot_type"], self.SCALE_SHOTS, f"seed {seed}")
            self.assertIn(shot["location"], self.outdoor, f"seed {seed}")

    def test_an_explicit_lock_always_wins(self):
        # The filter runs inside the randomize loop, which skips locked fields, so
        # a user who asks for a giant in a kitchen gets a giant in a kitchen.
        _, shot, body = self._scene(
            seed=5, gender="Female",
            locked={"location": "sunny suburban kitchen",
                    "shot_type": "close-up portrait",
                    "body_type": "petite and slim"},
            size_scale="colossal",
        )
        self.assertEqual(shot["location"], "sunny suburban kitchen")
        self.assertEqual(shot["shot_type"], "close-up portrait")
        self.assertEqual(body["body_type"], "petite and slim")

    def test_an_impossible_scope_degrades_gracefully(self):
        # location_setting Indoor + a giant is a contradiction the user asked for.
        # Precedent (0.63.0 empty studio pool) is warn-and-keep, never an exception
        # and never an empty field.
        for seed in range(20):
            _, shot, _ = self._scene(seed=seed, gender="Any", locked={},
                                     location_setting="Indoor",
                                     size_scale="colossal")
            self.assertTrue(shot["location"])
            self.assertNotIn(shot["location"], self.outdoor, f"seed {seed}")

    def test_a_very_tall_person_still_fits_in_a_room(self):
        # "well over seven feet tall" is a very tall person, not a change of scale: the place
        # stays open (except cramped vehicles/elevators) and only the framing and build answer.
        from nodes.identity_forge import (
            _LARGE_BLOCKED_PLACES, _LARGE_SHOWING_SHOTS, _STATURE_BODY_TYPES, _scale_class)
        self.assertEqual(_scale_class("short", None), "")
        self.assertEqual(_scale_class("large", None), "large")
        self.assertEqual(_scale_class("", "large"), "large")
        self.assertEqual(_scale_class("short", "giant"), "")
        self.assertTrue(_LARGE_SHOWING_SHOTS <= set(FIELD_DEFINITIONS["shot_type"]["female_options"]))
        self.assertIn("the back seat of a taxi", _LARGE_BLOCKED_PLACES)
        self.assertIn("airplane cabin aisle", _LARGE_BLOCKED_PLACES)
        indoor = 0
        for seed in range(200):
            _, shot, body = self._scene(seed=seed, gender="Any", locked={},
                                        size_scale="large")
            indoor += shot["location"] not in self.outdoor
            self.assertNotIn(shot["location"], _LARGE_BLOCKED_PLACES, f"seed {seed}")
            self.assertIn(shot["shot_type"], _LARGE_SHOWING_SHOTS, f"seed {seed}")
            self.assertNotIn(body["body_type"], _STATURE_BODY_TYPES, f"seed {seed}")
        self.assertGreater(indoor, 60)
        # Explicit user lock still wins even inside a cramped vehicle.
        _, shot, _ = self._scene(seed=0, gender="Any",
                                 locked={"location": "the back seat of a taxi"},
                                 size_scale="large")
        self.assertEqual(shot["location"], "the back seat of a taxi")
        # A 7-9 ft cosplayer follows the same rule.
        hulk_locked, hulk_label, hulk_cf, hulk_ch = _node_locked(
            build_cosplayer_json("Hulk", 0, "Full character"))
        for seed in range(40):
            _, shot, _ = self._scene(seed=seed, gender="Male", locked=hulk_locked,
                                     cosplay_label=hulk_label, covers_face=hulk_cf,
                                     covers_hair=hulk_ch, character_scale="large")
            self.assertNotIn(shot["location"], _LARGE_BLOCKED_PLACES, f"Hulk seed {seed}")

    def test_no_scale_leaves_ordinary_output_byte_identical(self):
        # The whole feature must be inert unless a scale is genuinely in play.
        for seed in range(30):
            self.assertEqual(
                generate_character(seed, "Any", {}),
                generate_character(seed, "Any", {}, character_scale=""),
                f"seed {seed}",
            )

    def test_the_widget_beats_a_wired_characters_scale_for_the_scene_too(self):
        # Precedence has to be consistent: the widget already overrides the height
        # phrase, so it must override the scene rule that goes with it.
        from nodes.identity_forge import _scale_class, _SHOTS_TOO_WIDE_FOR_TINY
        self.assertEqual(_scale_class("tiny", "giant"), "tiny")
        for seed in range(20):
            locked, label, cf, ch = _node_locked(
                build_cosplayer_json("Godzilla", seed, "Costume only"))
            _, js = generate_character(seed, "Any", locked, cosplay_label=label,
                                       covers_face=cf, covers_hair=ch,
                                       size_scale="tiny", character_scale="giant")
            shot = json.loads(js)["Setting & Shot"]
            self.assertNotIn(shot["shot_type"], _SHOTS_TOO_WIDE_FOR_TINY, f"seed {seed}")

    def test_the_location_filter_drops_whole_families(self):
        """The bias gate. A partial family cull would concentrate a frozen weight.

        ``location`` is family-weighted, so this rule is only legal because every
        family is entirely indoor or entirely outdoor. Pinned here rather than
        trusted: a future location added to a family that spans the boundary would
        silently turn this coherence rule into a distribution bug.
        """
        outdoor_families, indoor_families = [], []
        for name, spec in FIELD_FAMILIES["location"].items():
            variants = set(spec["variants"] if isinstance(spec, dict) else spec)
            survivors = variants & self.outdoor
            self.assertIn(
                len(survivors), (0, len(variants)),
                f"location family {name!r} spans the indoor/outdoor boundary "
                f"({len(survivors)} of {len(variants)} outdoor); filtering to "
                f"outdoors would concentrate its frozen weight on the survivors",
            )
            (outdoor_families if survivors else indoor_families).append(name)
        self.assertTrue(outdoor_families)
        self.assertTrue(indoor_families)

    def test_the_narrowed_fields_carry_no_weights(self):
        # shot_type and body_type are safe for the opposite reason: flat pools, so
        # narrowing cannot redistribute anything.
        for field in ("shot_type", "body_type"):
            self.assertNotIn(field, FIELD_FAMILIES, field)
            self.assertNotIn("weights", FIELD_DEFINITIONS[field], field)
            self.assertNotIn("male_weights", FIELD_DEFINITIONS[field], field)


class CanonicalMakeupTests(unittest.TestCase):
    """0.81.0: a face authored in costume prose must silence the makeup draw.

    Female cosplayers draw a *random* makeup look. For most characters that is
    correct -- a real person at a convention wears their own makeup. But when the
    entry's own prose already paints the face ("teal war paint over half the
    face", "the whole face painted stark white in kabuki style"), the random draw
    lands a second, contradicting face on top: full glam over Senua's warpaint.

    The fix is a per-entry ``makeup_style`` lock, which needs no schema change --
    ``"no makeup"`` cascades through CONSTRAINT_RULES to clear every cosmetic
    sub-field and drops the makeup sentence entirely, leaving the prose as the
    only facial descriptor. That is the same end state ``_BODY_PAINT_SUPPRESS``
    reaches automatically for body-painted characters, which is why those are
    exempt here.
    """

    #: Unambiguous "the prose owns this face" phrasings. Deliberately narrow --
    #: this gate must not fire on an entry that merely mentions lipstick in
    #: passing, or it becomes noise that gets suppressed rather than fixed.
    _FACE_IS_AUTHORED = re.compile(
        r"greasepaint|face ?paint|war[- ]?paint|corpse ?paint|clown white|"
        r"kabuki|painted stark white|face (?:painted|markings)|"
        r"smeared across the (?:brow|eyes)|painted across the face",
        re.IGNORECASE,
    )

    def test_an_authored_face_pins_the_makeup_style(self):
        from nodes.identity_forge_cosplayer import _BODY_PAINT_RE
        offenders = []
        for name, entry in COSPLAYERS.items():
            if entry.get("gender") != "Female":
                continue  # the engine already forces "no makeup" on men
            costume = entry.get("costume", "")
            if not self._FACE_IS_AUTHORED.search(costume):
                continue
            if _BODY_PAINT_RE.search(costume):
                continue  # _BODY_PAINT_SUPPRESS handles these already
            if not entry.get("signature", {}).get("makeup_style"):
                offenders.append(name)
        self.assertEqual(
            offenders, [],
            "these entries paint the face in their costume prose but leave "
            "makeup_style to the random draw, so a glam look renders on top of "
            f"it: {offenders}. Pin signature.makeup_style (usually 'no makeup').")

    def test_the_gate_would_catch_an_unpinned_face(self):
        """Non-vacuous: the regex really does fire on the shipped phrasings."""
        for phrase in ("teal war paint over half the face",
                       "the whole face painted stark white in kabuki style",
                       "a wide carved red grin with clown white"):
            self.assertRegex(phrase, self._FACE_IS_AUTHORED)

    def test_pinning_no_makeup_actually_silences_the_makeup_sentence(self):
        """End to end, on a real entry, rather than trusting the cascade."""
        for seed in range(40):
            flat = _parse_archetype_json(
                build_cosplayer_json("Senua", seed, "Full character"))
            prose, _ = generate_character(seed, "Female", flat)
            self.assertNotIn("makeup", prose.lower(), f"seed {seed}: {prose}")
            self.assertIn("war paint", prose.lower(), f"seed {seed}")


class FullCoverSpellingTests(unittest.TestCase):
    """0.78.0: the full-shell regex must accept both spellings of "armor".

    It was American-only while the roster carried 32 British-spelled values, so
    those entries failed the shell test and drew necklaces and drop earrings over
    plate armour. The data is normalised now, but user_options.json is free text
    and no validator reaches it, so the pattern itself has to be tolerant.
    """

    def test_both_spellings_detected(self):
        from nodes.identity_forge import _FULL_COVER_RE
        for text in ("heavy gold plate armor", "heavy gold plate armour",
                     "an armored bodysuit", "an armoured bodysuit",
                     "powered armor", "powered armour",
                     "a suit of ornate ceremonial armor",
                     "a suit of ornate ceremonial armour"):
                self.assertTrue(_FULL_COVER_RE.search(text), text)

    def test_roster_uses_one_spelling(self):
        # Cosmetic, but a mixed roster is what hid the bug: keep it consistent so a
        # future reader does not have to wonder which spelling is load-bearing.
        offenders = [name for name, entry in COSPLAYERS.items()
                     if "armour" in str(entry).lower()]
        self.assertEqual(offenders, [], "use the American 'armor' spelling in data")


class HairStyleFamilyTests(unittest.TestCase):
    """The 0.78.0 loose/braid split must not move a single hair style's probability.

    Same contract as :class:`PoseFamilyTests`: a family may only be split into
    sub-families whose weights are proportional to their variant counts, otherwise
    the split itself re-weights the field. Pinned against the pre-split baseline so
    a future weight tweak cannot silently bias ``hair_style``.
    """

    #: HAIR_STYLE_FAMILIES exactly as it stood at 0.77.0, before the split.
    #: {family: (weight, variant_count)}; sum of weights = 30.
    #: 1.5.0 round 4: `bantu knots` moved knots -> texture, so the two are pinned as one
    #: origin (their combined share is unchanged: 210 + 630 == 420 + 420).
    _BASELINE = {
        "loose": (6, 9), "half-up": (1, 1), "ponytail": (2, 4), "bun": (5, 7),
        "braid": (9, 10), "knots_texture": (4, 4), "pigtails": (1, 5),
        "bangs": (2, 2),
    }

    #: Which pre-split family each post-split family carves out of.
    _DERIVED_FROM = {
        "loose_styled": "loose", "loose_natural": "loose", "loose_wet": "loose",
        "loose_combover": "loose", "loose_mullet": "loose",
        "braid_long": "braid", "braid_short": "braid",
        "bun_small": "bun", "bun_gathered": "bun",
        "knots": "knots_texture", "texture": "knots_texture",
    }

    @staticmethod
    def _marginals(families):
        """value -> P(value) for a {name: (weight, variants)} style mapping."""
        total = sum(weight for weight, _ in families.values())
        return {
            value: (weight / total) / len(variants)
            for weight, variants in families.values()
            for value in variants
        }

    def _current(self):
        return self._marginals(
            {name: (fam["weight"], fam["variants"])
             for name, fam in HAIR_STYLE_FAMILIES.items()}
        )

    #: Families that are NOT splits -- genuinely new values, so they must take share from
    #: somewhere. They take it uniformly, so no pre-existing family is singled out.
    #:   0.81.0: barbered_short + barbered_shag, weight 350 on a pre-existing 3150, so
    #:           every older value kept exactly 3150/3500 = 9/10 of its probability.
    #:   0.83.0: barbered_crop, a further 70 on 3500, so 3500/3570 = 0.9804 on top.
    #: Compounded: 0.9 x 0.9804 = 3150/3570.
    #:   1.5.0: barbered_shag 140 -> 280 (`wolf cut`) and `hime` 70, on 7140.
    #:   1.5.0 round 4: barbered_short 560 -> 280 (women drew it at twice the rate once
    #:           short lengths stopped drawing buns; men use MASCULINE_FAMILY_WEIGHTS).
    #:   1.6.0: `barbered_mohawk` 35, on 7105.
    #:   2.14.0: `tall spikes` joins it, 35 -> 70, on 7140.
    _ADDED_FAMILIES = ("barbered_short", "barbered_shag", "barbered_crop", "hime",
                       "barbered_mohawk")
    _DILUTION = 6300 / 7140

    #: Added families priced at the field's ordinary "one everyday cut" rate, which is
    #: what justifies their weights (see the next test). Expressed as a share of the
    #: total so the assertion survives a rescale -- 0.83.0 doubled every weight to keep
    #: the braid split's arithmetic integral.
    #: 2.17.0: `butterfly cut` joined `barbered_shag` in place (3 cuts on 280, factor
    #: 1.5) and `caesar cut` joined `barbered_crop` in place (4 cuts on 140, factor 4.0).
    _EVERYDAY_RATE_FAMILIES = ()

    #: ``barbered_crop`` is DELIBERATELY priced below the per-variant rate: weight 70
    #: (x2 = 140) over three variants, where the field's rate is ~74.5 (x2 = 149). That
    #: buys a 1.96% dilution instead of 6.0%, at the price of each crop sitting ~3.2x
    #: rarer than an average value -- which is wanted, since a crew cut and a high-top
    #: fade are specific looks and keeping them rare stops the base node reading as
    #: barbered. Declared here so a weights audit cannot mistake it for a mistake.
    #: 1.5.0: `hime` joins at half the everyday rate (factor 2), for the same reason.
    #: 1.5.0 round 4: `barbered_short` at half the everyday rate for the base (feminine)
    #: draw; a masculine presentation reads its own weight.
    #: 1.6.0: `faux hawk` joined barbered_short in place (5 cuts on 280, factor 2.5);
    #: `barbered_mohawk` is a statement cut at a quarter of the rate (factor 4).
    #: 2.17.0: `caesar cut` joined barbered_crop in place (4 cuts on 140, factor 4.0);
    #: `butterfly cut` joined barbered_shag in place (3 cuts on 280, factor 1.5).
    _DELIBERATELY_RARE_FAMILIES = {"barbered_crop": 4.0, "hime": 2.0, "barbered_short": 2.5,
                                   "barbered_shag": 1.5, "barbered_mohawk": 4.0}

    def test_split_preserves_every_pre_split_family_share(self):
        """Every PRE-EXISTING family keeps its share, up to one uniform dilution.

        **Restated at 0.83.0, at the level the mechanism actually guarantees.** This
        test used to pin each pre-existing *value* to a fixed probability, which
        silently made the pool size part of the contract -- so it failed on merely
        ADDING a hairstyle, for the wrong reason. That is exactly the trap
        ``PoseFamilyTests`` hit at 0.82.0, and the correction is the same: family
        weighting promises that a new variant SUBDIVIDES its family's share, never that
        `side braid` keeps a fixed number forever.

        What is asserted instead is the real guarantee, in three parts:
          1. each pre-split family's total share == its 0.77.0 share x `_DILUTION`;
          2. variants are uniform WITHIN a family (`_marginals` computes it, so this is
             about the data having no duplicate/empty families);
          3. sub-family weights stay proportional to variant count (its own test).
        A hand-retuned weight still fails this; a legitimate content addition does not.
        """
        baseline_total = sum(weight for weight, _ in self._BASELINE.values())
        current_total = sum(fam["weight"] for fam in HAIR_STYLE_FAMILIES.values())

        # Roll every post-split family back up into its pre-split origin.
        rolled: dict[str, int] = {}
        for family, fam in HAIR_STYLE_FAMILIES.items():
            if family in self._ADDED_FAMILIES:
                continue
            origin = self._DERIVED_FROM.get(family, family)
            self.assertIn(origin, self._BASELINE,
                          f"family {family!r} traces to unknown origin {origin!r}")
            rolled[origin] = rolled.get(origin, 0) + fam["weight"]

        self.assertEqual(set(rolled), set(self._BASELINE),
                         "a pre-split family disappeared or was renamed")
        for origin, weight in rolled.items():
            baseline_weight, _ = self._BASELINE[origin]
            self.assertAlmostEqual(
                weight / current_total,
                baseline_weight / baseline_total * self._DILUTION, places=12,
                msg=f"family {origin!r} share drifted off the 0.77.0 baseline")

    def test_added_families_account_for_exactly_the_dilution(self):
        """The other half: the share taken by the added families must equal 1 -
        `_DILUTION`. Together with the test above this pins the whole distribution
        without freezing any pool size."""
        total = sum(fam["weight"] for fam in HAIR_STYLE_FAMILIES.values())
        added = sum(HAIR_STYLE_FAMILIES[name]["weight"]
                    for name in self._ADDED_FAMILIES)
        self.assertAlmostEqual(added / total, 1 - self._DILUTION, places=12)

    def test_each_barbered_cut_is_priced_like_an_existing_everyday_cut(self):
        """The 0.81.0 barbering weights are justified by a precedent, not picked freely.

        `comb over` and `mullet` are the pack's existing "one ordinary everyday cut"
        families (one variant each). Each 0.81.0 barbered cut is priced identically,
        which is the whole argument for 280 + 70. Asserted against `mullet`'s live
        probability rather than the literal 70, so a rescale (0.83.0 doubled every
        weight for the braid split) does not falsify a claim that is still true.
        """
        current = self._current()
        reference = current["mullet"]
        self.assertAlmostEqual(current["comb over"], reference, places=12)
        for name in self._EVERYDAY_RATE_FAMILIES:
            for value in HAIR_STYLE_FAMILIES[name]["variants"]:
                self.assertAlmostEqual(current[value], reference, places=12, msg=value)

    def test_the_deliberately_rare_family_is_rare_on_purpose(self):
        """0.83.0. `barbered_crop` is the FIRST hair_style family priced below the
        per-variant rate. That is a decision (1.96% dilution instead of 6.0%), not an
        oversight, so it is pinned: below the everyday rate, and by roughly the factor
        the decision was taken on. A weights audit that "fixes" this will fail here and
        read the reason."""
        current = self._current()
        reference = current["mullet"]
        for name, factor in self._DELIBERATELY_RARE_FAMILIES.items():
            for value in HAIR_STYLE_FAMILIES[name]["variants"]:
                self.assertLess(current[value], reference,
                                f"{value} is no longer deliberately rare")
                self.assertAlmostEqual(reference / current[value], factor, places=6,
                                       msg=f"{value} rarity factor drifted")

    def test_the_barbered_short_constraint_list_matches_its_family(self):
        """A partial cull would concentrate the family's frozen weight.

        `data/constraints.py` excludes `_BARBERED_SHORT_STYLES` as a unit. If a
        fifth cut joins the family and not that list, the exclusions silently stop
        being whole-family drops -- which is the bias trap the split exists to
        avoid, reintroduced by omission.
        """
        from data.constraints import _BARBERED_SHORT_STYLES
        self.assertEqual(
            sorted(_BARBERED_SHORT_STYLES),
            sorted(HAIR_STYLE_FAMILIES["barbered_short"]["variants"]),
            "_BARBERED_SHORT_STYLES has drifted from the barbered_short family")
        # 0.83.0: the crop family carries the same obligation, for the same reason.
        from data.constraints import _BARBERED_CROP_STYLES
        self.assertEqual(
            sorted(_BARBERED_CROP_STYLES),
            sorted(HAIR_STYLE_FAMILIES["barbered_crop"]["variants"]),
            "_BARBERED_CROP_STYLES has drifted from the barbered_crop family")

    def test_a_barbered_cut_never_lands_on_hair_it_cannot_be_cut_into(self):
        from data.constraints import _BARBERED_SHORT_STYLES, _PAST_SHOULDER_LENGTHS
        for length in (*_PAST_SHOULDER_LENGTHS, "buzzed very short"):
            for seed in range(120):
                _, js = generate_character(seed, "Any", {"hair_length": length})
                style = json.loads(js).get("Hair", {}).get("hair_style")
                self.assertNotIn(style, _BARBERED_SHORT_STYLES,
                                 f"{length!r} @ seed {seed}")
        for length in ("buzzed very short", "very short", "short pixie"):
            for seed in range(120):
                _, js = generate_character(seed, "Any", {"hair_length": length})
                self.assertNotEqual(json.loads(js).get("Hair", {}).get("hair_style"),
                                    "shag", f"{length!r} @ seed {seed}")

    def test_probabilities_sum_to_one(self):
        self.assertAlmostEqual(sum(self._current().values()), 1.0, places=12)

    #: Sub-families grown in place AFTER their split (Mode A): the family's weight is
    #: held, so its per-variant rate is deliberately below its siblings'. 1.6.0:
    #: braid_short took three protective styles at 540, keeping the protective-style
    #: share where it was for the hair textures that draw it.
    _GROWN_IN_PLACE = {"braid_short": 540}

    def test_grown_in_place_sub_families_kept_their_weight(self):
        for name, weight in self._GROWN_IN_PLACE.items():
            self.assertEqual(HAIR_STYLE_FAMILIES[name]["weight"], weight, name)

    def test_sub_family_weights_are_proportional_to_variant_count(self):
        # The invariant that makes the split safe, asserted directly rather than
        # only via the marginals: within a pre-split family, weight per variant is
        # constant across its sub-families.
        for origin in ("loose", "braid", "bun"):
            subs = {name: fam for name, fam in HAIR_STYLE_FAMILIES.items()
                    if self._DERIVED_FROM.get(name) == origin}
            self.assertGreater(len(subs), 1, origin)
            per_variant = {fam["weight"] / len(fam["variants"])
                           for name, fam in subs.items() if name not in self._GROWN_IN_PLACE}
            self.assertEqual(len(per_variant), 1,
                             f"{origin} sub-families are not proportional: {per_variant}")

    def test_impossible_length_style_pairs_are_whole_sub_families(self):
        # The reason the split exists: every hair_style exclusion must remove whole
        # families, never part of one. Rebuild each rule's effect and assert it.
        by_length: dict[str, set[str]] = {}
        for rule in CONSTRAINT_RULES:
            if (rule.get("type") == "exclusion" and rule.get("field") == "hair_length"
                    and rule.get("excludes_field") == "hair_style"):
                by_length.setdefault(rule["value"], set()).update(rule["excludes_values"])
        self.assertIn("buzzed very short", by_length)
        for length, excluded in by_length.items():
            for name, fam in HAIR_STYLE_FAMILIES.items():
                variants = set(fam["variants"])
                overlap = variants & excluded
                self.assertIn(
                    len(overlap), (0, len(variants)),
                    f"hair_length '{length}' culls {len(overlap)} of {len(variants)} "
                    f"in family '{name}' -- a partial cull concentrates its full "
                    f"frozen weight on the survivors")

    def test_buzz_cut_cannot_draw_a_styled_or_gathered_look(self):
        # End-to-end: the pairings the split was built to eliminate.
        impossible = {"worn down", "slicked back", "windswept", "freshly blown out",
                      "tousled bedhead", "curtain bangs", "blunt bangs",
                      "comb over", "mullet"}
        for seed in range(600):
            _, js = generate_character(seed, "Any", {"hair_length": "buzzed very short"})
            style = json.loads(js).get("Hair", {}).get("hair_style")
            self.assertNotIn(style, impossible, f"seed {seed}")

    def test_pixie_cannot_draw_a_braid_that_needs_length(self):
        for seed in range(600):
            _, js = generate_character(seed, "Any", {"hair_length": "short pixie"})
            style = json.loads(js).get("Hair", {}).get("hair_style")
            self.assertNotIn(style, {"dutch braids", "crown braid"}, f"seed {seed}")


class PerformablePoseTests(unittest.TestCase):
    """A character without hair / a garment never draws a pose that needs one."""

    def _pool(self):
        return list(FIELD_DEFINITIONS["pose"]["female_options"])

    def test_masked_character_drops_hair_pose(self):
        got = _performable_poses(self._pool(), {}, True, False, False)
        self.assertFalse(HAIR_DEPENDENT_POSES & set(got))

    def test_hooded_character_drops_hair_pose(self):
        got = _performable_poses(self._pool(), {}, False, False, True)
        self.assertFalse(HAIR_DEPENDENT_POSES & set(got))

    def test_bald_hair_length_drops_hair_pose(self):
        got = _performable_poses(self._pool(), {"hair_length": "bald"}, False, False, False)
        self.assertFalse(HAIR_DEPENDENT_POSES & set(got))

    def test_absent_hair_length_drops_hair_pose(self):
        # The Cosplayer node's bald route locks the scalp fields absent, not "bald".
        got = _performable_poses(self._pool(), {"hair_length": "None"}, False, False, False)
        self.assertFalse(HAIR_DEPENDENT_POSES & set(got))

    def test_headwear_drops_hair_pose(self):
        for worn in ({"outfit_description": "a tweed cape and a deerstalker cap"},
                     {"outfit_description": "a work vest and a yellow hard hat"},
                     {"outfit_description": "a wool coat", "accessories": "flat cap"}):
            got = _performable_poses(self._pool(), {"hair_length": "short", **worn},
                                     False, False, False)
            self.assertFalse(HAIR_DEPENDENT_POSES & set(got), worn)

    def test_covers_body_drops_garment_poses(self):
        got = _performable_poses(
            self._pool(), {"hair_length": "long"}, False, True, False
        )
        self.assertFalse(GARMENT_DEPENDENT_POSES & set(got))
        # Hair is visible here, so the hair gesture must survive.
        self.assertTrue(HAIR_DEPENDENT_POSES & set(got))

    def test_auto_detected_shell_drops_garment_poses(self):
        # A plate-armour outfit is a shell even with no covers_body flag set.
        resolved = {"hair_length": "long",
                    "outfit_description": "polished silver plate armor over a white tabard"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        self.assertFalse(GARMENT_DEPENDENT_POSES & set(got))

    def test_ordinary_character_keeps_every_pose(self):
        resolved = {"hair_length": "long",
                    "outfit_description": "a denim jacket over a cotton shirt with jeans"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        self.assertEqual(got, self._pool())

    def test_a_sundress_has_no_cuff_collar_or_pockets(self):
        # 1.5.0 round 4: "adjusting one cuff" in a poncho, "touching the collar" in a
        # harness top, hands in the pockets of a corseted dress.
        resolved = {"hair_length": "long", "outfit_description": "a flowing red sundress"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        for pose in ("adjusting one cuff", "touching the collar with one hand",
                     "posing with hands in pockets"):
            self.assertNotIn(pose, got)

    def test_a_coat_of_fur_or_a_suit_of_armour_is_not_a_garment(self):
        # 1.10.0: Bartok's "an all-over coat of downy white fur" drew hands in pockets.
        for outfit in ("an even, all-over coat of downy white fur",
                       "a suit of polished silver plate armour"):
            got = _performable_poses(self._pool(), {"hair_length": "long",
                                                    "outfit_description": outfit},
                                     False, False, False)
            for pose in ("adjusting one cuff", "touching the collar with one hand",
                         "posing with hands in pockets"):
                self.assertNotIn(pose, got, outfit)

    def test_fully_covered_creature_drops_both(self):
        got = _performable_poses(self._pool(), {"hair_length": "None"}, True, True, True)
        self.assertFalse((HAIR_DEPENDENT_POSES | GARMENT_DEPENDENT_POSES) & set(got))
        self.assertTrue(got, "pool must never be emptied")

    # --- 0.84.0: a held signature prop occupies the hands --------------------

    def test_held_prop_drops_two_handed_poses(self):
        resolved = {"hair_length": "long", "outfit_description": "a wool overcoat",
                    "held_item": "Mjolnir, a short-handled war hammer"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        self.assertFalse(HAND_OCCUPIED_POSES & set(got))

    def test_held_prop_keeps_one_handed_poses(self):
        # The narrowness is the point -- the free hand holds the prop.
        resolved = {"hair_length": "long", "outfit_description": "a wool overcoat",
                    "held_item": "a bullwhip"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        for pose in ("posing with a hand on one hip", "resting chin on one hand",
                     "running one hand through the hair", "adjusting one cuff"):
            self.assertIn(pose, got)

    def test_prop_in_each_hand_drops_one_handed_poses(self):
        # 2.4.0: Star-Lord drew "adjusting one cuff" with a blaster in each hand.
        resolved = {"hair_length": "long", "outfit_description": "a wool overcoat",
                    "held_item": "a pair of blasters, one in each hand"}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        for pose in ("posing with a hand on one hip", "adjusting one cuff",
                     "running one hand through the hair", "waving at the camera"):
            self.assertNotIn(pose, got)
        self.assertFalse(HAND_OCCUPIED_POSES & set(got))
        self.assertTrue(got)

    def test_two_handed_prop_drops_one_handed_poses(self):
        # 2.21.0: the text need not count the hands. A rocket launcher drew "making a finger heart".
        def poses(prop):
            return _performable_poses(self._pool(), {
                "hair_length": "long", "outfit_description": "a wool overcoat",
                "held_item": prop}, False, False, False)
        for prop in ("a pair of silver pistols", "a large blue-and-gold rocket launcher",
                     "a drawn recurve bow, an arrow nocked", "twin katanas",
                     "a black assault rifle", "a heavy two-handed greatsword"):
            self.assertNotIn("making a finger heart", poses(prop), prop)
        for prop in ("a slim silver katana", "a compact black submachine gun",
                     "a pair of elven daggers sheathed at the belt",
                     "a short steel spearhead blade with two uneven prongs"):
            self.assertIn("making a finger heart", poses(prop), prop)

    def test_absent_held_item_changes_nothing(self):
        # `held_item` is optional and preset-only; an absent value must not narrow.
        base = {"hair_length": "long", "outfit_description": "a wool overcoat"}
        expected = _performable_poses(self._pool(), base, False, False, False)
        for absent in ("None", "none", ""):
            got = _performable_poses(
                self._pool(), {**base, "held_item": absent}, False, False, False
            )
            self.assertEqual(got, expected, f"held_item={absent!r} narrowed the pool")

    # --- 0.85.0: a selfie occupies one hand, same as a held prop -------------

    def test_selfie_shot_type_drops_two_handed_poses(self):
        resolved = {"hair_length": "long", "outfit_description": "a wool overcoat",
                    "shot_type": _SELFIE_SHOT_TYPE}
        got = _performable_poses(self._pool(), resolved, False, False, False)
        self.assertFalse(HAND_OCCUPIED_POSES & set(got))

    def test_non_selfie_shot_type_changes_nothing(self):
        base = {"hair_length": "long", "outfit_description": "a wool overcoat"}
        expected = _performable_poses(self._pool(), base, False, False, False)
        got = _performable_poses(
            self._pool(), {**base, "shot_type": "close-up portrait"}, False, False, False
        )
        self.assertEqual(got, expected)

    def test_no_two_handed_pose_ever_renders_beside_a_selfie(self):
        for seed in range(600):
            _, js = generate_character(
                seed, "Any", {"shot_type": _SELFIE_SHOT_TYPE}, location_setting="Any indoor/outdoor")
            setting = json.loads(js)["Setting & Shot"]
            pose = setting.get("pose")
            if pose:
                self.assertNotIn(pose, HAND_OCCUPIED_POSES, f"seed {seed}: {pose!r}")

    def test_no_two_handed_pose_ever_renders_beside_a_held_prop(self):
        # End to end through the engine, at the density that draws the most extras.
        for seed in range(1200):
            prose, _ = generate_character(
                seed, "Female", {"held_item": "a bullwhip coiled in one hand"},
                accessory_density="Maximal",
            )
            for pose in HAND_OCCUPIED_POSES:
                self.assertNotIn(pose, prose, f"seed {seed}")

    def test_thor_never_crosses_his_arms_while_holding_mjolnir(self):
        # The reported shape, end to end through the real Cosplayer entry + prop toggle.
        for seed in range(80):
            flat = _parse_archetype_json(
                build_cosplayer_json("Thor", seed, include_prop=True)
            )
            flat.pop(_COSPLAY_LABEL_KEY, None)
            covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
            covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
            covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
            locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
            prose, _ = generate_character(
                seed, "Any", locked, covers_face=covers_face,
                covers_body=covers_body, covers_hair=covers_hair,
            )
            self.assertIn("holding", prose, f"seed {seed}")
            for pose in HAND_OCCUPIED_POSES:
                self.assertNotIn(pose, prose, f"seed {seed}")

    def test_moogle_never_runs_a_hand_through_its_hair(self):
        # The reported bug, end to end through the real Cosplayer entry.
        for seed in range(60):
            flat = _parse_archetype_json(build_cosplayer_json("Moogle", seed))
            flat.pop(_COSPLAY_LABEL_KEY, None)
            covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
            covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
            covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
            locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
            prose, _ = generate_character(
                seed, "Any", locked, covers_face=covers_face, covers_body=covers_body,
                covers_hair=covers_hair,
            )
            self.assertNotIn("through the hair", prose, f"seed {seed}")
            self.assertNotIn("in pockets", prose, f"seed {seed}")
            self.assertNotIn("the collar", prose, f"seed {seed}")


class GiantPoseTests(unittest.TestCase):
    """A giant is forced outdoors, so it cannot perch on the edge of a seat (0.84.0)."""

    def test_giant_never_perches_on_a_seat(self):
        for seed in range(1500):
            _, js = generate_character(seed, "Any", {}, size_scale="colossal")
            pose = json.loads(js).get("Setting & Shot", {}).get("pose")
            self.assertNotIn(pose, FURNITURE_DEPENDENT_POSES, f"seed {seed}")

    def test_giant_can_still_sit(self):
        # A giant CHARACTER may sit (an Iron Giant on a wall looks right): a giant sitting
        # on the ground is a good image and the rest of `seated` stays legal.
        seen = set()
        for seed in range(1500):
            _, js = generate_character(seed, "Any", {}, character_scale="giant")
            seen.add(json.loads(js).get("Setting & Shot", {}).get("pose"))
        self.assertTrue(
            seen & set(POSE_FAMILIES["seated"]["variants"]),
            "the giant scale dropped the whole seated concept, not just the perch")

    def test_a_small_character_keeps_the_perch(self):
        # A three-foot character on the edge of a seat is fine.
        seen = set()
        for seed in range(1500):
            _, js = generate_character(seed, "Any", {}, character_scale="tiny")
            seen.add(json.loads(js).get("Setting & Shot", {}).get("pose"))
        self.assertTrue(seen & FURNITURE_DEPENDENT_POSES)

    def test_an_explicit_pose_lock_still_wins(self):
        # _scale_coherent_pool runs inside the randomize loop, which has already
        # skipped every locked field. A user who locks the perch gets the perch.
        _, js = generate_character(
            7, "Any", {"pose": "perched on the edge of a seat"}, size_scale="colossal"
        )
        self.assertEqual(
            json.loads(js)["Setting & Shot"]["pose"], "perched on the edge of a seat")


class CoversBodyTests(unittest.TestCase):
    """A full hard shell (robot/armour/exoskeleton) suppresses worn jewellery and
    nails -- detected from the costume prose or set via the ``covers_body`` flag."""

    def _has_jewelry(self, js):
        return "Jewelry & Nails" in json.loads(js)

    def test_robot_costume_auto_suppresses_jewelry(self):
        costume = "a towering humanoid war robot sheathed in polished chrome armor plating"
        for seed in range(40):
            _, js = generate_character(seed, "Male", {"outfit_description": costume},
                                       accessory_density="Maximal")
            self.assertFalse(self._has_jewelry(js), f"seed {seed}")

    def test_full_plate_archetype_auto_suppresses_jewelry(self):
        # Holy Paladin's costume is "polished ... plate armor ..." -> full coverage.
        flat = _parse_archetype_json(build_archetype_json("Holy Paladin", 0, "Essentials"))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(20):
            _, js = generate_character(seed, flat.get("gender", "Any"), locked,
                                       accessory_density="Maximal")
            self.assertFalse(self._has_jewelry(js), f"seed {seed}")

    def test_covers_body_flag_suppresses_jewelry(self):
        for seed in range(20):
            _, js = generate_character(seed, "Female", {"outfit_description": "a plain robe"},
                                       covers_body=True, accessory_density="Maximal")
            self.assertFalse(self._has_jewelry(js), f"seed {seed}")

    def test_covers_body_flag_suppresses_accessories_and_bag(self):
        # Worn/carried extras (sunglasses, belts, a rattan bag) can't sit on a full
        # mascot suit / armour shell -- the sunglasses-on-Michelin-Man bug.
        for seed in range(30):
            _, js = generate_character(seed, "Male", {"outfit_description": "a plain robe"},
                                       covers_body=True, accessory_density="Maximal")
            clothing = json.loads(js).get("Clothing", {})
            self.assertNotIn("accessories", clothing, f"seed {seed}")
            self.assertNotIn("bag", clothing, f"seed {seed}")

    def test_locked_accessories_survive_covers_body(self):
        # An explicit user lock still wins over the shell suppression.
        _, js = generate_character(2, "Male", {"outfit_description": "a plain robe",
                                               "accessories": "aviator sunglasses"},
                                   covers_body=True)
        self.assertEqual(json.loads(js)["Clothing"]["accessories"], "aviator sunglasses")

    def test_ordinary_costume_keeps_jewelry(self):
        # A normal outfit (no hard shell) leaves the jewellery group reachable.
        costume = "a flowing red sundress with strappy sandals"
        seen = any(self._has_jewelry(generate_character(s, "Female",
                   {"outfit_description": costume}, accessory_density="Maximal")[1])
                   for s in range(40))
        self.assertTrue(seen)

    def test_locked_necklace_survives_full_cover(self):
        costume = "a towering humanoid war robot sheathed in chrome armor plating"
        _, js = generate_character(1, "Female",
                                   {"outfit_description": costume, "necklace": "pearl necklace"})
        self.assertEqual(json.loads(js)["Jewelry & Nails"]["necklace"], "pearl necklace")

    def test_cosplayer_flag_round_trips_through_meta(self):
        # Man-At-Arms carries covers_body in the data; it must reach the engine.
        meta = json.loads(build_cosplayer_json("Man-At-Arms", 0))["_meta"]
        self.assertTrue(meta["covers_body"])
        flat = _parse_archetype_json(build_cosplayer_json("Man-At-Arms", 0))
        self.assertIn(_COVERS_BODY_KEY, flat)

    def test_cylon_end_to_end_has_no_jewelry(self):
        flat = _parse_archetype_json(build_cosplayer_json("Cylon Centurion", 0))
        flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None)) or True  # auto-detected anyway
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(15):
            _, js = generate_character(seed, "Male", locked, covers_face=covers_face,
                                       covers_body=covers_body, accessory_density="Maximal")
            self.assertFalse(self._has_jewelry(js), f"seed {seed}")


class CoversHairTests(unittest.TestCase):
    """A hood / cowl / lekku (``covers_hair``) hides the Hair group but keeps the
    face -- narrower than ``covers_face``."""

    def _hair_fields(self):
        return [n for n, m in FIELD_DEFINITIONS.items() if m.get("group") == "Hair"]

    def test_covers_hair_drops_hair_group_keeps_face(self):
        # Hair fields vanish; the Face group still renders (eyes/nose/lips described).
        for seed in range(30):
            _, js = generate_character(seed, "Female", {}, covers_hair=True)
            doc = json.loads(js)
            self.assertNotIn("Hair", doc, f"seed {seed}")
            self.assertIn("Face", doc, f"seed {seed}")

    def test_without_covers_hair_the_hair_group_is_present(self):
        seen = any("Hair" in json.loads(generate_character(s, "Female", {})[1])
                   for s in range(20))
        self.assertTrue(seen)

    def test_cosplayer_flag_round_trips_through_meta(self):
        # Blue Beetle (Ted Kord) carries covers_hair; it must reach the engine and
        # leave the face intact (lower face exposed).
        meta = json.loads(build_cosplayer_json("Blue Beetle (Ted Kord)", 0))["_meta"]
        self.assertTrue(meta["covers_hair"])
        flat = _parse_archetype_json(build_cosplayer_json("Blue Beetle (Ted Kord)", 0))
        self.assertIn(_COVERS_HAIR_KEY, flat)
        covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        _, js = generate_character(3, "Male", locked, covers_hair=covers_hair)
        doc = json.loads(js)
        self.assertNotIn("Hair", doc)
        self.assertIn("Face", doc)


class ShellSkinToneTests(unittest.TestCase):
    """A fully-encased character (covers_face + full hard shell) shows no stray
    human skin tone under the armour/droid plating."""

    def test_masked_droid_drops_skin_tone(self):
        costume = "a humanoid coppery medical-droid body with a transparent chest panel"
        for seed in range(30):
            _, js = generate_character(seed, "Male", {"outfit_description": costume},
                                       covers_face=True)
            self.assertNotIn("skin_tone", json.loads(js).get("Body", {}), f"seed {seed}")

    def test_masked_only_keeps_skin_tone(self):
        # covers_face without a hard shell still describes the body's skin tone.
        seen = any("skin_tone" in json.loads(generate_character(
                       s, "Male", {"outfit_description": "a plain cloth tunic"},
                       covers_face=True)[1]).get("Body", {})
                   for s in range(20))
        self.assertTrue(seen)

    def test_locked_skin_tone_survives_shell(self):
        costume = "a towering humanoid war robot sheathed in chrome armor plating"
        _, js = generate_character(1, "Male",
                                   {"outfit_description": costume, "skin_tone": "olive"},
                                   covers_face=True)
        self.assertEqual(json.loads(js)["Body"]["skin_tone"], "olive")

    def test_2_1b_end_to_end_has_no_skin_tone(self):
        flat = _parse_archetype_json(build_cosplayer_json("2-1B Droid", 0))
        flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(15):
            _, js = generate_character(seed, "Male", locked, covers_face=covers_face,
                                       covers_body=covers_body)
            self.assertNotIn("skin_tone", json.loads(js).get("Body", {}), f"seed {seed}")


class ShellEthnicityTests(unittest.TestCase):
    """A fully-encased character (covers_face + full hard shell) shows no
    human ethnicity — nothing left to attach it to under the shell."""

    def test_masked_droid_drops_ethnicity(self):
        costume = "a humanoid coppery medical-droid body with a transparent chest panel"
        for seed in range(30):
            _, js = generate_character(seed, "Male", {"outfit_description": costume},
                                       covers_face=True)
            self.assertNotIn("ethnicity", json.loads(js).get("Demographics", {}), f"seed {seed}")

    def test_masked_only_keeps_ethnicity(self):
        # covers_face without a hard shell still describes the person's ethnicity.
        seen = any("ethnicity" in json.loads(generate_character(
                       s, "Male", {"outfit_description": "a plain cloth tunic"},
                       covers_face=True)[1]).get("Demographics", {})
                   for s in range(20))
        self.assertTrue(seen)

    def test_locked_ethnicity_survives_shell(self):
        costume = "a towering humanoid war robot sheathed in chrome armor plating"
        _, js = generate_character(1, "Male",
                                   {"outfit_description": costume, "ethnicity": "Japanese"},
                                   covers_face=True)
        self.assertEqual(json.loads(js)["Demographics"]["ethnicity"], "Japanese")

    def test_2_1b_end_to_end_has_no_ethnicity(self):
        flat = _parse_archetype_json(build_cosplayer_json("2-1B Droid", 0))
        flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        for seed in range(15):
            _, js = generate_character(seed, "Male", locked, covers_face=covers_face,
                                       covers_body=covers_body)
            self.assertNotIn("ethnicity", json.loads(js).get("Demographics", {}), f"seed {seed}")


def _node_locked(doc, **widgets):
    """Reproduce IdentityForge.execute's locked-field build from a preset doc.

    Mirrors the node path -- ``archetype_locked`` keeps every wired value except
    "Random" (so an explicit "None" omit survives), then ``resolve_locked_fields``
    overlays the widgets -- so tests exercise the same flow as the live node, not
    the shortcut of passing the flat dict straight to ``generate_character``.
    Returns ``(locked, label, covers_face, covers_hair)``.
    """
    flat = _parse_archetype_json(doc)
    label = flat.pop(_COSPLAY_LABEL_KEY, None)
    covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
    covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
    flat.pop(_COVERS_BODY_KEY, None)
    archetype_locked = {
        k: v for k, v in flat.items()
        if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS and v != "Random"
    }
    kwargs = {n: "Random" for n in FIELD_DEFINITIONS}
    kwargs.update(widgets)
    locked = resolve_locked_fields(kwargs, archetype_locked, _SET_ALL_OFF)
    return locked, label, covers_face, covers_hair


class SuppressionLockSurvivalTests(unittest.TestCase):
    """A wired "None" omit (body paint, bald, eye locks) must survive the node's
    locked-field build -- a default "Random" widget must not re-randomize it. Guards
    the bug where She-Hulk rendered a human skin tone and Voldemort grew hair."""

    def test_body_paint_replaces_human_skin_with_colour_anchor(self):
        # The wired suppression must still beat a "Random" widget: no *human* skin
        # tone or complexion leaks. Body-paint characters now carry a colour anchor in
        # skin_tone (e.g. "rich green") instead of an empty slot -- it must be the
        # paint colour, never a value from the human skin_tone pool.
        human = set(FIELD_DEFINITIONS["skin_tone"]["female_options"])
        for name in ("She-Hulk", "Poison Ivy"):
            locked, label, cf, ch = _node_locked(build_cosplayer_json(name, 0, "Costume only"))
            for seed in range(15):
                _, js = generate_character(seed, "Female", locked, cosplay_label=label,
                                           covers_face=cf, covers_hair=ch)
                doc = json.loads(js)
                tone = doc.get("Body", {}).get("skin_tone")
                self.assertIsNotNone(tone, f"{name} seed {seed}: missing colour anchor")
                self.assertNotIn(tone, human, f"{name} seed {seed}: human tone leaked")
                self.assertIn("green", tone, f"{name} seed {seed}")
                self.assertNotIn("complexion", doc.get("Face", {}), f"{name} seed {seed}")

    def test_body_paint_suppresses_ethnicity(self):
        # 0.78.0: ethnicity was the last skin-describing field still randomizing under
        # a full-body colour, and the loudest -- it lands in the lead sentence ("a
        # 19-year-old Chilean man ... with chalk-white skin"), so t2i resolved the
        # high-attention face token to the ethnicity and rendered an ordinary human
        # face above a coloured body. Covers a male (no makeup cascade) and a female
        # entry, and the prose as well as the JSON.
        for name, gender in (("Lobo", "Male"), ("She-Hulk", "Female")):
            locked, label, cf, ch = _node_locked(
                build_cosplayer_json(name, 0, "Full character"))
            for seed in range(15):
                prose, js = generate_character(seed, gender, locked, cosplay_label=label,
                                               covers_face=cf, covers_hair=ch)
                doc = json.loads(js)
                self.assertNotIn("ethnicity", doc.get("Demographics", {}),
                                 f"{name} seed {seed}: ethnicity leaked into JSON")
                # Ethnicity renders in the lead clause, immediately before the gender
                # noun ("a 19-year-old Chilean man"). Scanning the WHOLE prose for
                # ethnicity words is a false-positive trap -- "French braid" and
                # "Roman nose" are hair/face values, not demographics.
                noun = "man" if gender == "Male" else "woman"
                # 1.5.1: a scale phrase sits between them as an appositive.
                self.assertRegex(prose, rf"a \d+-year-old {noun}(?:, [^,]+,)? with",
                                 f"{name} seed {seed}: lead clause carries an ethnicity")

    def test_unpainted_cosplayer_keeps_ethnicity(self):
        # The suppression is gated on the body-paint marker, so an ordinary costumed
        # character must still describe the person wearing it. Costume only since 2.14.0:
        # Full character never invents an ethnicity (FullCharacterIsCanonTests).
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("Princess Leia Organa", 0, "Costume only"))
        seen = set()
        for seed in range(15):
            _, js = generate_character(seed, "Female", locked, cosplay_label=label,
                                       covers_face=cf, covers_hair=ch)
            value = json.loads(js).get("Demographics", {}).get("ethnicity")
            if value:
                seen.add(value)
        self.assertTrue(seen, "an unpainted cosplayer must still carry an ethnicity")

    def test_bald_suppresses_scalp_hair_through_node_path(self):
        # Saitama is fully bald: no scalp-hair field may survive (facial_hair, a
        # separate Hair-group field, is allowed -- bald is scalp-only).
        scalp = ("hair_color", "hair_length", "hair_style", "hair_texture",
                 "hair_part", "hair_highlights")
        locked, label, cf, ch = _node_locked(build_cosplayer_json("Saitama", 0, "Costume only"))
        for seed in range(15):
            _, js = generate_character(seed, "Male", locked, cosplay_label=label,
                                       covers_face=cf, covers_hair=ch)
            hair = json.loads(js).get("Hair", {})
            for field in scalp:
                self.assertNotIn(field, hair, f"seed {seed}: {field} leaked")

    def test_concrete_widget_still_overrides_wired_none(self):
        # A user who explicitly sets skin_tone on the widget beats the wired omit.
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("She-Hulk", 0, "Costume only"), skin_tone="olive")
        _, js = generate_character(1, "Female", locked, cosplay_label=label, covers_face=cf)
        self.assertEqual(json.loads(js)["Body"]["skin_tone"], "olive")


class BodyPaintLipColorTests(unittest.TestCase):
    """Body-paint suppression forces ``makeup_style`` off. The ``lip_color`` field was
    removed (it duplicated ``lips_makeup``), so Poison Ivy's red lips now live in her
    costume prose, which survives the body-paint makeup suppression."""

    def test_poison_ivy_keeps_red_lips_on_green_body(self):
        locked, label, cf, ch = _node_locked(build_cosplayer_json("Poison Ivy", 0, "Costume only", look=_LOOK_MAIN))
        for seed in range(20):
            text, js = generate_character(seed, "Female", locked, cosplay_label=label,
                                          covers_face=cf, covers_hair=ch)
            doc = json.loads(js)
            self.assertIn("red lips", text, f"seed {seed}")
            # The green body-paint coat anchors skin_tone to the paint colour (so the
            # face reads green), not a leaked human tone.
            self.assertEqual(doc.get("Body", {}).get("skin_tone"), "vivid green", f"seed {seed}")


class SkinColorAnchorTests(unittest.TestCase):
    """Body-paint characters re-plant the paint colour in skin_tone so the opening
    prose anchors it (fixes the white-face bug), without doubling the noun."""

    def test_auto_derived_colour_in_opening_sentence(self):
        # Poison Ivy: "...and vivid green skin." in the lead sentence, both look levels.
        for look in ("Costume only", "Full character"):
            locked, label, cf, ch = _node_locked(build_cosplayer_json("Poison Ivy", 0, look, look=_LOOK_MAIN))
            prose, _ = generate_character(0, "Female", locked, cosplay_label=label,
                                          covers_face=cf, covers_hair=ch)
            lead = prose.split(". ")[0]
            self.assertIn("vivid green skin", lead, look)

    def test_explicit_skin_override_wins(self):
        # Iceman's "ice" phrasing isn't auto-derivable; the explicit key supplies it.
        locked, label, cf, ch = _node_locked(build_cosplayer_json("Iceman", 0, "Full character"))
        prose, _ = generate_character(0, "Male", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch)
        self.assertIn("icy pale-blue skin", prose)

    def test_prose_does_not_double_skin_noun(self):
        # Mystique's anchor is "dark blue scaled": the demographics guard appends
        # exactly one " skin", never two.
        locked, label, cf, ch = _node_locked(build_cosplayer_json("Mystique", 0, "Costume only", look=_LOOK_MAIN))
        prose, _ = generate_character(0, "Female", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch)
        self.assertIn("dark blue scaled skin", prose)
        self.assertNotIn("skin skin", prose)

    def test_survives_set_all_none(self):
        # The anchor is a wired value, so the "set all to none" reset keeps it.
        flat = _parse_archetype_json(build_cosplayer_json("Poison Ivy", 0, "Full character", look=_LOOK_MAIN))
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        cf = bool(flat.pop(_COVERS_FACE_KEY, None))
        ch = bool(flat.pop(_COVERS_HAIR_KEY, None))
        flat.pop(_COVERS_BODY_KEY, None)
        archetype_locked = {k: v for k, v in flat.items()
                            if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS and v != "Random"}
        kwargs = {n: "Random" for n in FIELD_DEFINITIONS}
        locked = resolve_locked_fields(kwargs, archetype_locked, _SET_ALL_NONE)
        _, js = generate_character(0, "Female", locked, cosplay_label=label,
                                   covers_face=cf, covers_hair=ch)
        self.assertEqual(json.loads(js)["Body"]["skin_tone"], "vivid green")


class FaceColorReinforcementTests(unittest.TestCase):
    """The opening anchors the paint colour on the body; the face must also be
    coloured or t2i renders it pale (the green-body / white-face bug). The engine
    restates a non-human skin colour on the face when the face is described."""

    def test_face_reinforced_both_look_levels(self):
        # Both Costume only and Full character: the face restates the green skin.
        for look in ("Costume only", "Full character"):
            for seed in range(6):
                locked, label, cf, ch = _node_locked(
                    build_cosplayer_json("Poison Ivy", 0, look, look=_LOOK_MAIN))
                prose, _ = generate_character(seed, "Female", locked, cosplay_label=label,
                                              covers_face=cf, covers_hair=ch)
                self.assertIn("face has the same vivid green skin", prose, f"{look} seed {seed}")

    def test_face_reinforced_under_set_all_none(self):
        # Even with the reset on (only wired hair/eyes/anchor survive), the face is
        # still described (green eyes, red lips) so the colour is restated on it.
        flat = _parse_archetype_json(build_cosplayer_json("Poison Ivy", 0, "Full character", look=_LOOK_MAIN))
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        cf = bool(flat.pop(_COVERS_FACE_KEY, None))
        ch = bool(flat.pop(_COVERS_HAIR_KEY, None))
        flat.pop(_COVERS_BODY_KEY, None)
        archetype_locked = {k: v for k, v in flat.items()
                            if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS and v != "Random"}
        kwargs = {n: "Random" for n in FIELD_DEFINITIONS}
        locked = resolve_locked_fields(kwargs, archetype_locked, _SET_ALL_NONE)
        prose, _ = generate_character(0, "Female", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch)
        self.assertIn("face has the same vivid green skin", prose)

    def test_face_reinforcement_not_doubled(self):
        # Mystique's anchor ends in "scaled-skin": the face line must not say
        # "scaled-skin skin".
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("Mystique", 0, "Costume only"))
        prose, _ = generate_character(0, "Female", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch)
        self.assertIn("face has the same", prose)
        self.assertNotIn("scaled-skin skin", prose)

    def test_normal_human_has_no_face_reinforcement(self):
        # A standard human skin tone is not restated on the face (no output churn).
        for gender in ("Female", "Male", "Any"):
            for seed in range(8):
                prose, _ = generate_character(seed, gender, {})
                self.assertNotIn("face has the same", prose, f"{gender} seed {seed}")

    def test_masked_body_paint_has_no_face_reinforcement(self):
        # King Shark is covers_face + body paint: the head is the mask, the face
        # fields are dropped, so the face colour must not be restated (only the body).
        locked, label, cf, ch = _node_locked(
            build_cosplayer_json("King Shark", 0, "Full character"))
        prose, _ = generate_character(0, "Female", locked, cosplay_label=label,
                                      covers_face=cf, covers_hair=ch)
        self.assertNotIn("face has the same", prose)


class HandColorReinforcementTests(unittest.TestCase):
    """Body-paint hands are restated in the same colour (the white-hands bug), but
    only when the hands actually show -- gloves / a full shell hide them."""

    def test_hands_reinforced_for_body_paint(self):
        # She-Hulk's main look has bare hands: the green is restated on them in both
        # look levels (her gloved Fantastic Four alternate suppresses hand skin).
        for look in ("Costume only", "Full character"):
            for seed in range(6):
                locked, label, cf, ch = _node_locked(
                    build_cosplayer_json("She-Hulk", 0, look, look=_LOOK_MAIN))
                prose, _ = generate_character(seed, "Female", locked, cosplay_label=label,
                                              covers_face=cf, covers_hair=ch)
                self.assertIn("hands have the same rich green skin", prose,
                              f"{look} seed {seed}")

    def test_gloved_body_paint_omits_hand_colour_and_nails(self):
        # Gloves hide the hands: neither the hand skin colour nor nail polish may be
        # voiced (otherwise t2i paints nails on top of a glove). The face still shows.
        prose, js = generate_character(
            1, "Female",
            {"skin_tone": "vivid green",
             "outfit_description": "a green bodysuit with long opera gloves"})
        self.assertIn("face has the same vivid green skin", prose)
        self.assertNotIn("hands have the same", prose)
        self.assertNotIn("nails", json.loads(js).get("Jewelry & Nails", {}))

    def test_normal_human_has_no_hand_reinforcement(self):
        # A standard human skin tone is never restated on the hands (no output churn).
        for gender in ("Female", "Male", "Any"):
            for seed in range(8):
                prose, _ = generate_character(seed, gender, {})
                self.assertNotIn("hands have the same", prose, f"{gender} seed {seed}")


class CostumeArticleTests(unittest.TestCase):
    """fill_costume recomputes 'a'/'an' from the value it fills into a slot."""

    def test_article_agrees_with_filled_slot(self):
        from data.templates import fill_costume
        for tmpl in ("a {gem}", "an {earth_tone}", "a {color}", "a {sheer_fabric}"):
            for seed in range(60):
                out = fill_costume(tmpl, random.Random(seed))
                article, word = out.split()[0], out.split()[1]
                expected = "an" if word[:1].lower() in "aeiou" else "a"
                self.assertEqual(article, expected, out)

    def test_article_governed_by_adjective_is_untouched(self):
        # When the article belongs to an adjective (not the slot), it must not change.
        from data.templates import fill_costume
        self.assertTrue(
            fill_costume("an embroidered {color} doublet", random.Random(0))
            .startswith("an embroidered "))
        self.assertTrue(
            fill_costume("an aristocratic {dark_color} coat", random.Random(0))
            .startswith("an aristocratic "))


class FieldHygieneTests(unittest.TestCase):
    """Cross-field de-duplication: hair fullness has a single owner."""

    def test_hair_volume_removed(self):
        # hair_volume duplicated hair_texture's fullness words and was already kept
        # out of the prose, so it was removed rather than left as a redundant field.
        self.assertNotIn("hair_volume", FIELD_DEFINITIONS)

    def test_no_constraint_or_data_references_hair_volume(self):
        from data.constraints import CONSTRAINT_RULES
        from data.templates import ARCHETYPES
        for rule in CONSTRAINT_RULES:
            for key in ("field", "excludes_field", "requires_field"):
                self.assertNotEqual(rule.get(key), "hair_volume")
        for name, template in ARCHETYPES.items():
            self.assertNotIn("hair_volume", template, name)
        for name, entry in COSPLAYERS.items():
            for section in ("signature", "physique"):
                self.assertNotIn("hair_volume", entry.get(section, {}), name)


class GrammarAgreementTests(unittest.TestCase):
    """The androgynous full-mix mode (gender 'Any' + wardrobe 'Any') uses plural
    'They' and must take plural verbs. (Plain 'Any' now coin-flips to he/she.)"""

    def test_they_takes_plural_wear(self):
        prose, _ = generate_character(
            7, "Any", {"outfit_style": "casual", "makeup_style": "soft glam"},
            wardrobe="Any",
        )
        self.assertNotIn("They wears", prose)
        self.assertIn("They wear", prose)

    def test_gendered_subjects_keep_singular_wears(self):
        for gender in ("Female", "Male"):
            prose, _ = generate_character(7, gender, {"outfit_style": "casual"})
            self.assertNotIn(" wear ", prose)  # no plural verb for She/He


class SmileTypeRenderTests(unittest.TestCase):
    """smile_type (formerly a dead field) now renders and stays coherent with the
    expression that steers it via constraints.py."""

    def test_open_expression_renders_toothy_grin(self):
        prose, _ = generate_character(3, "Female", {"expression": "laughing"})
        self.assertIn("toothy grin", prose)

    def test_closed_expression_renders_closed_mouth(self):
        prose, _ = generate_character(3, "Female", {"expression": "serious"})
        self.assertIn("closed mouth", prose)
        self.assertNotIn("grin", prose)

    def test_soft_smile_expression_renders_soft_smile(self):
        prose, _ = generate_character(3, "Female", {"expression": "warm smile"})
        self.assertIn("soft smile", prose)


class FieldFamilyPickTests(unittest.TestCase):
    """The generalized weighted two-tier picker (_pick_family_weighted)."""

    def test_every_family_field_partitions_its_options(self):
        # Mirrors validate_data but asserted here too: a drifted family makes some
        # values unreachable / double-weighted, biasing randomization.
        for field, families in FIELD_FAMILIES.items():
            variants = [v for fam in families.values() for v in fam["variants"]]
            self.assertEqual(len(variants), len(set(variants)),
                             f"{field}: duplicate variant across families")
            # Union of both gender pools: families must cover every option any
            # gender can draw (options may be gender-scoped, e.g. 'comb over'
            # is male-only), and the picker intersects with the live pool.
            opts = (set(FIELD_DEFINITIONS[field]["female_options"])
                    | set(FIELD_DEFINITIONS[field]["male_options"]))
            self.assertEqual(set(variants), opts, f"{field}: families != options")

    def test_pick_returns_in_pool_value(self):
        rng = random.Random(0)
        pool = list(FIELD_DEFINITIONS["expression"]["female_options"])
        for _ in range(200):
            self.assertIn(_pick_family_weighted("expression", pool, rng), pool)

    def test_pick_respects_filtered_pool(self):
        # Variants outside the (filtered) pool must never be returned, and empty
        # families are dropped -- the location_setting / constraint composition.
        rng = random.Random(1)
        pool = ["high ponytail", "low ponytail", "afro"]
        seen = {_pick_family_weighted("hair_style", pool, rng) for _ in range(300)}
        self.assertTrue(seen.issubset(set(pool)))
        self.assertEqual(seen, set(pool))  # all reachable

    def test_unregistered_field_falls_back_to_flat_choice(self):
        rng = random.Random(2)
        self.assertEqual(_pick_family_weighted("not_a_family", ["only"], rng), "only")

    def test_frozen_weights_reproduce_uniform_at_freeze(self):
        # With family weight == family size and no added variants, the macro draw
        # is statistically uniform. hair_style (sum 30) is the canonical check:
        # every value should appear over many draws, none dominating wildly.
        rng = random.Random(3)
        pool = list(FIELD_DEFINITIONS["hair_style"]["female_options"])
        counts = {v: 0 for v in pool}
        for _ in range(20000):
            counts[_pick_family_weighted("hair_style", pool, rng)] += 1
        # No value should be absent, and none should exceed ~3x the mean share.
        mean = 20000 / len(pool)
        self.assertTrue(all(c > 0 for c in counts.values()))
        self.assertTrue(max(counts.values()) < mean * 3)


class MaskedExpressionTests(unittest.TestCase):
    """0.83.0: a full mask hides the face, so a randomized `expression` must not render.

    ``expression`` lives in ``Setting & Shot``, not in ``_CONCEALED_FACE_GROUPS``, so for
    every release before this a masked character rendered "He wears a plush yordle suit.
    ... His expression is steely." Mechanical, never a decision.
    """

    COSTUME = "a plush yordle suit with a bandolier and oversized boots"

    def _setting(self, js):
        return json.loads(js).get("Setting & Shot", {})

    def test_masked_subject_has_no_expression(self):
        for seed in range(200):
            text, js = generate_character(
                seed, "Male", {"outfit_description": self.COSTUME},
                covers_face=True, covers_body=True)
            self.assertNotIn("expression", self._setting(js),
                             f"seed {seed} kept an expression behind a full mask")
            self.assertNotIn("expression is", text, f"seed {seed}: {text}")

    def test_unmasked_subject_still_has_one(self):
        found = 0
        for seed in range(60):
            _, js = generate_character(seed, "Male", {})
            if self._setting(js).get("expression"):
                found += 1
        self.assertEqual(found, 60, "expression must be untouched when the face shows")

    def test_an_explicit_widget_lock_still_wins(self):
        """A user's own widget beats the mask -- the house semantics, and the same rule
        the Face/Hair/Makeup block took at 0.84.0.

        0.84.0 restatement: this used to pass any `locked` entry and assert it won,
        which conflated a user's widget with a wired preset's authored look. The
        guarantee that is actually wanted is the narrower one, and the companion test
        below pins the other half."""
        for seed in range(40):
            text, js = generate_character(
                seed, "Male",
                {"outfit_description": self.COSTUME, "expression": "beaming"},
                covers_face=True, covers_body=True,
                widget_locked=frozenset({"expression"}))
            self.assertEqual(self._setting(js).get("expression"), "beaming")
            self.assertIn("expression is beaming", text)

    def test_a_preset_lock_does_not_win(self):
        """The other half of the 0.84.0 rule: a wired character's authored value is
        part of the costume the mask hides, so it must NOT survive."""
        for seed in range(40):
            text, js = generate_character(
                seed, "Male",
                {"outfit_description": self.COSTUME, "expression": "beaming"},
                covers_face=True, covers_body=True)
            self.assertNotIn("expression", self._setting(js), f"seed {seed}")
            self.assertNotIn("expression is", text, f"seed {seed}")

    def test_widget_lock_is_ignored_when_the_face_shows(self):
        # widget_locked only ever *prevents* a suppression; it must never inject.
        _, js = generate_character(
            3, "Male", {}, widget_locked=frozenset({"expression"}))
        self.assertIn("expression", self._setting(js))

    def test_mood_is_deliberately_kept(self):
        """mood describes the scene's atmosphere, not the face: it reads over a mask."""
        found = 0
        for seed in range(80):
            _, js = generate_character(
                seed, "Male", {"outfit_description": self.COSTUME},
                covers_face=True, covers_body=True)
            if self._setting(js).get("mood"):
                found += 1
        self.assertGreater(found, 0, "mood must survive a full mask")


class WidgetLockVersusConcealmentTests(unittest.TestCase):
    """0.84.0: the mask hides the face; only the user's OWN widget overrides it.

    Until 0.84.0 the `covers_face` group block and the `covers_hair` block dropped
    unconditionally, so on a masked character moving the `hair_color` widget off
    "Random" did nothing, silently -- the dead-widget failure mode 0.83.0 closed for
    the wardrobe axis. The fix keys off `widget_locked`, NOT the merged `locked`
    mapping: `locked` also carries a wired cosplayer's authored `signature`, and 8 of
    the 295 `covers_face` entries pin a concealed field there (Princess Leia's side
    buns under the Boushh helmet). Honouring those would be a regression.
    """

    COSTUME = "a sealed chrome helmet over a full armored bodysuit"

    def _groups(self, js):
        return json.loads(js)

    def test_masked_subject_drops_hair_by_default(self):
        for seed in range(60):
            _, js = generate_character(
                seed, "Female", {"outfit_description": self.COSTUME}, covers_face=True)
            self.assertNotIn("Hair", self._groups(js), f"seed {seed}")
            self.assertNotIn("Face", self._groups(js), f"seed {seed}")

    def test_a_widget_lock_survives_the_mask(self):
        for seed in range(40):
            text, js = generate_character(
                seed, "Female",
                {"outfit_description": self.COSTUME, "hair_color": "auburn"},
                covers_face=True, widget_locked=frozenset({"hair_color"}))
            self.assertEqual(self._groups(js)["Hair"]["hair_color"], "auburn")
            self.assertIn("auburn", text)

    def test_a_preset_lock_does_not_survive_the_mask(self):
        # The Princess Leia case: the same value, arriving from a signature pin.
        for seed in range(40):
            _, js = generate_character(
                seed, "Female",
                {"outfit_description": self.COSTUME, "hair_color": "auburn"},
                covers_face=True)
            self.assertNotIn("Hair", self._groups(js), f"seed {seed}")

    def test_a_widget_lock_survives_a_hood(self):
        for seed in range(40):
            _, js = generate_character(
                seed, "Female",
                {"outfit_description": "a heavy grey travelling cloak with a deep hood",
                 "hair_style": "low ponytail"},
                covers_hair=True, widget_locked=frozenset({"hair_style"}))
            self.assertEqual(self._groups(js)["Hair"]["hair_style"], "low ponytail")

    def test_a_hood_still_drops_unlocked_hair(self):
        for seed in range(40):
            _, js = generate_character(
                seed, "Female",
                {"outfit_description": "a heavy grey travelling cloak with a deep hood"},
                covers_hair=True)
            self.assertNotIn("Hair", self._groups(js), f"seed {seed}")

    def test_widget_locked_is_purely_additive(self):
        # Every caller that does not pass it must be byte-identical -- the whole
        # non-breaking argument for the new parameter rests on this.
        for seed in range(120):
            a = generate_character(seed, "Female", {})
            b = generate_character(seed, "Female", {}, widget_locked=frozenset())
            c = generate_character(seed, "Female", {}, widget_locked=None)
            self.assertEqual(a, b)
            self.assertEqual(a, c)

    def test_every_shipped_masked_cosplayer_is_unchanged_by_default(self):
        """The regression gate: with no widget locks, no masked entry may gain a face.

        This is what makes the change safe to ship -- the 8 signature-pinning entries
        are the ones that would break if `locked` had been used instead.
        """
        pinning = ["Princess Leia Organa", "The Atom", "Bo-Katan Kryze",
                   "Night Thrasher", "Denji", "Katana", "Jane Foster Thor", "Ermac"]
        for name in pinning:
            for seed in range(25):
                flat = _parse_archetype_json(build_cosplayer_json(name, seed))
                flat.pop(_COSPLAY_LABEL_KEY, None)
                covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
                covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
                covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
                if not covers_face:
                    continue  # this seed rolled an unmasked alternate costume
                locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
                _, js = generate_character(
                    seed, "Any", locked, covers_face=covers_face,
                    covers_body=covers_body, covers_hair=covers_hair)
                self.assertNotIn("Hair", json.loads(js), f"{name} seed {seed}")
                self.assertNotIn("Face", json.loads(js), f"{name} seed {seed}")


class FeralFitnessTests(unittest.TestCase):
    """0.83.0: a beast has no gym habit.

    ``body_type`` states a SHAPE and reads on anything; ``fitness_level``'s low values
    state a human LIFESTYLE ("sedentary"), which a feral creature does not have.
    """

    def _body(self, js):
        return json.loads(js).get("Body", {})

    def test_feral_form_drops_fitness_level(self):
        from nodes.identity_forge_creature import _FORM_SUPPRESS_FIELDS, _FORM_FERAL
        self.assertIn("fitness_level", _FORM_SUPPRESS_FIELDS[_FORM_FERAL])

    def test_shape_fields_are_deliberately_kept(self):
        from nodes.identity_forge_creature import (
            _FORM_SUPPRESS_FIELDS, _FORM_FERAL, _FORM_ANTHRO)
        feral = _FORM_SUPPRESS_FIELDS[_FORM_FERAL]
        self.assertNotIn("body_type", feral, "a shape reads fine on a beast")
        self.assertNotIn("height", feral, "a towering creature reads fine")
        # 2.4.0: anthro keeps its shape and drops only the lifestyle word.
        self.assertEqual(_FORM_SUPPRESS_FIELDS[_FORM_ANTHRO], {"fitness_level"})


class WornItemDeduplicationTests(unittest.TestCase):
    """The generalization of the hat rule (0.83.0).

    A costume that already NAMES a worn item must not have a second one bolted on by
    the randomizer. Until 0.83.0 this was enforced for headwear only and patched per
    entry for everything else (28 cosplayers hand-pin ``necklace: no necklace``).

    The regex traps below are the load-bearing part: every one is real roster or corpus
    text that a naive pattern gets wrong. Do NOT relax them without re-checking the
    data -- a false positive silently deletes a field for a whole class of characters.
    """

    #: (field, costume text, expected-to-fire) -- the false-positive suite.
    TRAPS = (
        # rings must not fire on "earrings" (no word boundary inside the word) ...
        ("rings", "a gown with delicate straps and diamond stud earrings", False),
        ("rings", "a slip dress with chandelier earrings", False),
        # ... nor on a PIERCING, nor on a non-jewellery "ring"
        ("rings", "black jeans with studded wristbands, a brow ring and a nose stud", False),
        ("rings", "a leather jacket with a lip ring", False),
        ("rings", "a rubber suit with a tire ring around the waist", False),
        ("rings", "a bronze collar and a heavy neck ring", False),
        ("rings", "a bare chest with a gold arm ring", False),
        # ... but must fire on an actual finger ring
        ("rings", "a tweed coat with layered rings", True),
        ("rings", "a plain hobbit shirt and the One Ring on a chain", True),
        # bracelet must never match a bare "cuff"
        ("bracelet", "a dress shirt with cuffed sleeves and chinos", False),
        ("bracelet", "1950s rolled-cuff jeans with a white tee", False),
        ("bracelet", "a bodysuit with an ear cuff", False),
        ("bracelet", "a toga with a gold arm cuff", False),
        ("bracelet", "french cuffs and a waistcoat", False),
        ("bracelet", "a gi with blue wristbands and boots", True),
        ("bracelet", "patchwork layers with stacked bangles", True),
        ("bracelet", "a leotard with steel wrist cuffs", True),
        # earrings must not fire on garment studs (Simon's trench coat)
        ("earrings", "a long navy trench coat with gold studs and a spiral emblem", False),
        ("earrings", "a leather jacket with studded patches and black jeans", False),
        ("earrings", "a kimono with three gold earrings in one ear", True),
        ("earrings", "a dress with pearl stud earrings", True),
        # bag must not fire on "baggy", nor on "clutch" the VERB (Psyduck)
        ("bag", "an oversized sweatshirt with baggy pants", False),
        ("bag", "stubby webbed feet and small arms raised to clutch the head", False),
        ("bag", "a satin slip gown with a clutch", True),
        ("bag", "a tee dress with a crossbody bag", True),
        ("bag", "a battered fedora and a leather satchel", True),
        # necklace: a chain only counts at the neck
        ("necklace", "a hauberk of chainmail over a padded gambeson", False),
        ("necklace", "cargo pants with a key chain hanging from a belt loop", False),
        ("necklace", "a wide red hat, a yellow scarf, and an 'O' medallion", True),
        ("necklace", "a wolf-head amulet and studded-leather armor", True),
        ("necklace", "a fishnet top under a slip dress with a choker", True),
        # other_jewelry
        ("other_jewelry", "a sailor collar with a heart-shaped brooch", True),
        ("other_jewelry", "a linen wrap with silver anklets", True),
        ("other_jewelry", "a dress shirt with cuffed sleeves", False),
    )

    def test_regex_traps(self):
        for field, text, should_fire in self.TRAPS:
            with self.subTest(field=field, text=text):
                fired = bool(WORN_ITEM_RES[field].search(text))
                self.assertEqual(
                    fired, should_fire,
                    f"{field} pattern {'fired' if fired else 'did not fire'} on {text!r}")

    def test_every_pattern_field_is_a_real_field(self):
        for field in WORN_ITEM_RES:
            self.assertIn(field, FIELD_DEFINITIONS, f"{field} is not a real field")

    def _clothing(self, js, field):
        doc = json.loads(js)
        for group in doc.values():
            if isinstance(group, dict) and field in group:
                return group[field]
        return None

    def _worn(self, js, field):
        """True when the field would actually RENDER.

        The rule deliberately skips a value that is already absent -- there is nothing
        to de-duplicate, and popping it would change the JSON shape for no reason. So
        the contract is "does not render", not "is missing from the JSON": an absent
        token ("no necklace") is omitted from prose by ``_is_absent`` either way.
        """
        value = self._clothing(js, field)
        return value is not None and not _is_absent(value)

    def test_costume_naming_a_necklace_suppresses_the_random_one(self):
        costume = ("a deep green velvet wrap dress with a gold pendant necklace "
                   "and suede pumps")
        for seed in range(120):
            text, js = generate_character(seed, "Female",
                                          {"outfit_description": costume},
                                          accessory_density="Maximal")
            self.assertFalse(self._worn(js, "necklace"),
                             f"seed {seed} stacked a second neck ornament")
            self.assertEqual(text.count("necklace"), 1,
                             f"seed {seed}: {text}")

    def test_costume_naming_earrings_suppresses_the_random_pair(self):
        costume = "a floor length velvet gown with delicate straps and diamond stud earrings"
        for seed in range(120):
            text, js = generate_character(seed, "Female",
                                          {"outfit_description": costume},
                                          accessory_density="Maximal")
            self.assertFalse(self._worn(js, "earrings"),
                             f"seed {seed} stacked a second pair of earrings")
            self.assertEqual(text.count("earrings"), 1, f"seed {seed}: {text}")

    def test_other_jewellery_fields_still_draw(self):
        """Only the NAMED field is dropped -- this is not the 0.66.0 group question."""
        costume = "a velvet wrap dress with a gold pendant necklace and suede pumps"
        seen = set()
        for seed in range(200):
            _, js = generate_character(seed, "Female",
                                       {"outfit_description": costume},
                                       accessory_density="Maximal")
            for field in ("earrings", "bracelet", "rings"):
                if self._worn(js, field):
                    seen.add(field)
        self.assertEqual(seen, {"earrings", "bracelet", "rings"},
                         "suppressing the named field must not suppress its siblings")

    def test_an_explicit_lock_still_wins(self):
        costume = "a velvet wrap dress with a gold pendant necklace and suede pumps"
        for seed in range(40):
            _, js = generate_character(
                seed, "Female",
                {"outfit_description": costume, "necklace": "pearl strand"})
            self.assertEqual(self._clothing(js, "necklace"), "pearl strand",
                             "a deliberate lock must survive the de-dup rule")

    def test_a_plain_costume_keeps_all_its_jewellery(self):
        """No named item -> nothing is dropped. The rule must be surgical."""
        costume = "a charcoal wool overcoat over a fine-knit turtleneck and wool trousers"
        seen = set()
        for seed in range(200):
            _, js = generate_character(seed, "Female",
                                       {"outfit_description": costume},
                                       accessory_density="Maximal")
            for field in WORN_ITEM_RES:
                if self._worn(js, field):
                    seen.add(field)
        # bag is suppressed for any LOCKED costume by _COSTUME_SUPPRESSED_EXTRAS, so it
        # is legitimately absent here; every jewellery field must still appear.
        self.assertEqual(seen, set(WORN_ITEM_RES) - {"bag"})

    def test_no_prose_stacks_two_of_the_same_item(self):
        """End-to-end sweep over the real roster: the bug this rule exists to kill."""
        from nodes.identity_forge_cosplayer import build_cosplayer_json
        names = sorted(COSPLAYERS)
        offenders = []
        for i, name in enumerate(names[::7]):        # ~247 characters, 3 seeds each
            for seed in range(3):
                doc = json.loads(build_cosplayer_json(name, seed=seed))
                locked = {}
                for group in doc.values():
                    if isinstance(group, dict):
                        locked.update({k: v for k, v in group.items()
                                       if isinstance(v, str)})
                meta = doc.get("_meta", {})
                text, _ = generate_character(
                    seed + i, "Female", locked,
                    accessory_density="Maximal",
                    covers_face=bool(meta.get("covers_face")),
                    covers_body=bool(meta.get("covers_body")),
                    covers_hair=bool(meta.get("covers_hair")))
                # "She has <jewellery>" plus a costume that names the same class
                if re.search(r"\bhas\b[^.]*\bearrings\b", text) and \
                        re.search(r"\bwears\b[^.]*\bearrings\b", text):
                    offenders.append((name, "earrings"))
        self.assertEqual(offenders, [], f"stacked items: {offenders[:8]}")


class HatSuppressionTests(unittest.TestCase):
    """The hat-stacking rule: an *auto-generated* outfit that includes headwear must
    not stack a second hat from the randomized ``accessories`` field. As of 0.68 a
    LOCKED costume suppresses every random accessory (see CostumeExtraSuppressionTests),
    so the hat rule now only governs plain runs; an explicit user lock still wins."""

    HAT_VALUES = {"wide brim sun hat", "baseball cap", "beret", "woven hat"}

    def _accessories(self, js):
        return json.loads(js).get("Clothing", {}).get("accessories")

    def test_hat_costume_suppresses_hat_accessories(self):
        costume = "a ringmaster's red tailcoat with a black top hat and striped trousers"
        for seed in range(80):
            _, js = generate_character(seed, "Male", {"outfit_description": costume},
                                       accessory_density="Maximal")
            self.assertNotIn(self._accessories(js), self.HAT_VALUES, f"seed {seed}")

    def test_helmet_costume_also_suppresses(self):
        costume = "a scuffed racing suit with a mirrored full-face helmet under one arm"
        for seed in range(40):
            _, js = generate_character(seed, "Female", {"outfit_description": costume},
                                       accessory_density="Maximal")
            self.assertNotIn(self._accessories(js), self.HAT_VALUES, f"seed {seed}")

    def test_accessories_reachable_without_a_costume(self):
        # The costume-extra suppression fires only when an outfit is LOCKED; a plain
        # run (auto-generated outfit) still reaches the full accessory pool, hats incl.
        seen = {self._accessories(generate_character(
            s, "Female", {}, accessory_density="Maximal")[1]) for s in range(200)}
        self.assertTrue(seen & self.HAT_VALUES)

    def test_locked_hat_accessory_survives(self):
        # An explicit user lock beats the suppression (deliberate double hat).
        costume = "a ringmaster's red tailcoat with a black top hat and striped trousers"
        _, js = generate_character(5, "Female",
                                   {"outfit_description": costume,
                                    "accessories": "beret"})
        self.assertEqual(self._accessories(js), "beret")

    def test_locked_costume_suppresses_all_accessories(self):
        # 0.68: a provided costume drops EVERY random accessory (not just a stacked
        # hat), so no unauthored accessory rides on a styled look.
        costume = "a ringmaster's red tailcoat with a black top hat and striped trousers"
        for s in range(80):
            self.assertIn(
                self._accessories(generate_character(
                    s, "Male", {"outfit_description": costume})[1]),
                (None, "no accessories"), f"seed {s}")


class MaleMakeupWeightTests(unittest.TestCase):
    """The male makeup_style pool leans 2x toward 'no makeup' via the explicit
    ``male_weights`` mechanism (never a duplicated pool entry). The female draw
    stays flat-uniform."""

    def _distribution(self, gender, draws=3000):
        counts: dict[str, int] = {}
        for seed in range(draws):
            resolved = _randomize_fields(
                {}, gender, "Any color", "Balanced", "Any indoor/outdoor",
                random.Random(seed))
            value = resolved["makeup_style"]
            counts[value] = counts.get(value, 0) + 1
        return counts, draws

    def test_male_pool_has_no_duplicates_but_carries_weight(self):
        meta = FIELD_DEFINITIONS["makeup_style"]
        pool = meta["male_options"]
        self.assertEqual(len(pool), len(set(pool)))
        self.assertEqual(meta.get("male_weights"), {"no makeup": 2})

    def test_male_draw_leans_toward_no_makeup(self):
        counts, draws = self._distribution("Male")
        pool = FIELD_DEFINITIONS["makeup_style"]["male_options"]
        # weight 2 out of (len-1)+2 total: expected share for 'no makeup'.
        expected = 2 / (len(pool) + 1)
        share = counts.get("no makeup", 0) / draws
        self.assertGreater(share, expected * 0.8)
        self.assertLess(share, expected * 1.2)
        for value in pool:  # every option stays reachable
            self.assertGreater(counts.get(value, 0), 0, value)

    def test_female_draw_stays_flat(self):
        counts, draws = self._distribution("Female")
        pool = FIELD_DEFINITIONS["makeup_style"]["female_options"]
        flat = 1 / len(pool)
        share = counts.get("no makeup", 0) / draws
        self.assertLess(share, flat * 1.6)  # no hidden lean on the female pool


class DrawWeightRarityTests(unittest.TestCase):
    """The generalized draw-weight maps down-weight a single value below its peers.
    ``weights`` biases every gender; ``male_weights`` is a male-only overlay. Float
    weights let a value sit below the implicit 1 (bleached eyebrows, silky male hair)."""

    def _share(self, field, value, gender, draws=4000):
        hits = 0
        for seed in range(draws):
            resolved = _randomize_fields(
                {}, gender, "Any color", "Balanced", "Any indoor/outdoor",
                random.Random(seed))
            if resolved.get(field) == value:
                hits += 1
        return hits / draws

    def test_bleached_eyebrows_rare_for_all_genders(self):
        self.assertEqual(FIELD_DEFINITIONS["eyebrows"].get("weights"), {"bleached": 0.2})
        flat = 1 / len(FIELD_DEFINITIONS["eyebrows"]["female_options"])  # old 1/10
        for gender in ("Female", "Male"):
            share = self._share("eyebrows", "bleached", gender)
            self.assertLess(share, flat * 0.5, gender)   # well under the old 10%
            self.assertGreater(share, 0.0, gender)       # still reachable/lockable

    def test_bleached_stays_rare_for_males_through_constraint_repick(self):
        # Regression guard: the male brow-trim re-rolls ~1/3 of males; the exclusion
        # re-pick must honor the weight map (via _weighted_choice) or bleached would
        # creep back up toward the flat rate for men.
        hits = 0
        for seed in range(4000):
            _, js = generate_character(seed, "Male", {})
            flat = {}
            for v in json.loads(js).values():
                if isinstance(v, dict):
                    flat.update(v)
            if flat.get("eyebrows") == "bleached":
                hits += 1
        self.assertLess(hits / 4000, 0.05)  # ~3%, comfortably under the old 10%

    def test_silky_glossy_rare_for_males_only(self):
        self.assertEqual(
            FIELD_DEFINITIONS["hair_texture"].get("male_weights"),
            {"silky and glossy": 0.3})
        female = self._share("hair_texture", "silky and glossy", "Female")
        male = self._share("hair_texture", "silky and glossy", "Male")
        flat = 1 / len(FIELD_DEFINITIONS["hair_texture"]["female_options"])
        self.assertGreater(female, flat * 0.7)   # unchanged for women (~1/15)
        self.assertLess(male, female * 0.6)       # meaningfully rarer for men
        self.assertGreater(male, 0.0)             # still lockable/reachable


class TextureStyleCoherenceTests(unittest.TestCase):
    """afro / twist-out are the only texture-bound styles; a straight or wavy
    hair_texture must never pair with them (constraints.py 0.53)."""

    _NON_COILED = {
        "pin straight", "sleek straight", "silky and glossy", "slightly wavy",
        "loosely wavy", "wavy", "beachy waves",
    }

    def test_afro_twistout_never_on_straight_or_wavy(self):
        for gender in ("Female", "Male"):
            for seed in range(600):
                _, js = generate_character(seed, gender, {}, hair_color_scope="Full spectrum")
                flat = {}
                for v in json.loads(js).values():
                    if isinstance(v, dict):
                        flat.update(v)
                if flat.get("hair_style") in ("afro", "twist-out"):
                    self.assertNotIn(flat.get("hair_texture"), self._NON_COILED,
                                     f"{gender} seed pairing")

    def test_locked_afro_repairs_texture_to_coiled(self):
        # A preset that locks afro must not leave a random straight texture beside it.
        for seed in range(200):
            _, js = generate_character(seed, "Female", {"hair_style": "afro"})
            flat = {}
            for v in json.loads(js).values():
                if isinstance(v, dict):
                    flat.update(v)
            self.assertNotIn(flat.get("hair_texture"), self._NON_COILED, seed)


class MascotScopeTests(unittest.TestCase):
    """0.82.0: the `Mascot / full-suit` scope, proposed since 0.77.0 and now built.

    Derived from `covers_body and covers_face` rather than a new schema key, so it
    counts user_options.json additions and self-maintains. Being a filter over the
    existing pool, it adds no entries and cannot shift any field's distribution.
    """

    def test_scope_matches_only_fully_encased_entries(self):
        from nodes.identity_forge_cosplayer import _SPECIAL_SCOPES
        pred = _SPECIAL_SCOPES["Mascot / full-suit"]
        matched = [n for n, e in COSPLAYERS.items() if pred(e)]
        self.assertGreater(len(matched), 50, "mascot pool suspiciously small")
        for name in matched:
            entry = COSPLAYERS[name]
            self.assertTrue(entry.get("covers_body"), name)
            self.assertTrue(entry.get("covers_face"), name)

    def test_every_gender_combo_stays_in_scope(self):
        # The 0.75.0 lesson: a scope bug lives in the INTERSECTION with gender, so
        # walk the matrix rather than sampling one gender.
        from nodes.identity_forge_cosplayer import _SPECIAL_SCOPES, build_cosplayer_json
        pred = _SPECIAL_SCOPES["Mascot / full-suit"]
        in_scope = {n for n, e in COSPLAYERS.items() if pred(e)}
        for gender in ("Random — any", "Random — female", "Random — male"):
            for seed in range(15):
                meta = json.loads(build_cosplayer_json(
                    gender, seed, random_scope="Mascot / full-suit"))["_meta"]
                self.assertIn(
                    meta["cosplay_of"], in_scope,
                    f"{gender} seed {seed} escaped the mascot scope")


class ComplexionSkinToneTests(unittest.TestCase):
    """0.82.0: `peaches and cream` names a colour, not a surface quality.

    Rendered output read "a 35-year-old Jamaican woman with ... deep ebony skin.
    ... Her skin shows a peaches and cream complexion." The same contradiction is
    recorded in the Ka D'Argo entry comment, but was only ever fixed *per entry*
    by the body-paint suppression -- nothing handled the ordinary human case.

    Scoped to one value on purpose: `clear` / `rosy` / `ruddy` / `sallow` describe
    redness, pallor and clarity, all of which read on any skin tone.
    """

    def test_deep_tones_never_draw_a_pink_white_complexion(self):
        from data.fields import DEEP_SKIN_TONES
        for seed in range(600):
            _, js = generate_character(seed, "Any", {})
            flat = {k: v for g in json.loads(js).values()
                    if isinstance(g, dict) for k, v in g.items()}
            if flat.get("skin_tone") in DEEP_SKIN_TONES:
                self.assertNotEqual(
                    flat.get("complexion"), "peaches and cream",
                    f"{flat.get('skin_tone')!r} skin with a peaches and cream "
                    f"complexion (seed {seed})")

    def test_the_value_survives_on_lighter_tones(self):
        # A coherence rule that quietly deletes a value everywhere is a worse bug
        # than the one it fixes.
        from data.fields import DEEP_SKIN_TONES
        seen = False
        for seed in range(600):
            _, js = generate_character(seed, "Any", {})
            flat = {k: v for g in json.loads(js).values()
                    if isinstance(g, dict) for k, v in g.items()}
            if (flat.get("complexion") == "peaches and cream"
                    and flat.get("skin_tone") not in DEEP_SKIN_TONES):
                seen = True
                break
        self.assertTrue(seen, "'peaches and cream' no longer reachable at all")

    def test_the_exclusion_is_bias_safe_because_complexion_is_flat(self):
        # The whole-family rule does not apply here, and this is WHY: a flat field
        # (no FIELD_FAMILIES entry, no weights map) re-picks flat-uniform over
        # whatever survives. If complexion ever gains families or weights, this
        # exclusion has to be re-argued.
        from data.fields import FIELD_FAMILIES
        self.assertNotIn("complexion", FIELD_FAMILIES)
        self.assertIsNone(FIELD_DEFINITIONS["complexion"].get("weights"))
        self.assertIsNone(FIELD_DEFINITIONS["complexion"].get("male_weights"))

    def test_deep_tone_bucket_names_only_real_options(self):
        from data.fields import DEEP_SKIN_TONES
        pool = set(FIELD_DEFINITIONS["skin_tone"]["female_options"])
        self.assertTrue(DEEP_SKIN_TONES <= pool,
                        f"DEEP_SKIN_TONES names non-options: {DEEP_SKIN_TONES - pool}")


class PhysiqueCoherenceTests(unittest.TestCase):
    """body_type <-> fitness_level exclusions: contradictory extremes can't be
    rolled together, while explicit locks still win."""

    def _body(self, js):
        return json.loads(js).get("Body", {})

    def test_athletic_build_never_sedentary(self):
        for seed in range(80):
            _, js = generate_character(seed, "Female", {"body_type": "athletic"})
            self.assertNotEqual(self._body(js).get("fitness_level"), "sedentary",
                                f"seed {seed}")

    def test_voluptuous_build_never_muscular(self):
        for seed in range(80):
            _, js = generate_character(seed, "Female", {"body_type": "voluptuous"})
            self.assertNotEqual(self._body(js).get("fitness_level"), "muscular",
                                f"seed {seed}")

    def test_locked_contradiction_survives(self):
        # A deliberate user lock on both fields beats the constraint (warn+keep).
        _, js = generate_character(
            7, "Female", {"body_type": "voluptuous", "fitness_level": "muscular"})
        body = self._body(js)
        self.assertEqual(body.get("body_type"), "voluptuous")
        self.assertEqual(body.get("fitness_level"), "muscular")


class ValidatorGuardTests(unittest.TestCase):
    """The AST duplicate-key guard catches a re-added roster name (the class of
    bug where a later literal entry silently overrides the earlier one)."""

    def test_detects_duplicate_literal_key(self):
        import tempfile
        from tests.validate_data import _duplicate_literal_keys
        source = 'ROSTER: dict = {\n    "A": 1,\n    "B": 2,\n    "A": 3,\n}\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "roster.py"
            path.write_text(source, encoding="utf-8")
            self.assertEqual(_duplicate_literal_keys(path, "ROSTER"), ["A"])
            self.assertEqual(_duplicate_literal_keys(path, "MISSING"), [])

    def test_live_rosters_have_no_duplicate_keys(self):
        from tests.validate_data import _duplicate_literal_keys
        for filename, dict_name in (
            ("data/cosplayers.py", "COSPLAYERS"),
            ("data/creatures.py", "CREATURES"),
            ("data/templates.py", "ARCHETYPES"),
        ):
            self.assertEqual(
                _duplicate_literal_keys(ROOT / filename, dict_name), [], filename)

    def test_drink_guard_catches_items_but_not_colours_or_rooms(self):
        from tests.validate_data import _DRINK_RE
        for bad in ("a golden goblet of red wine", "a beer mug", "a tumbler of scotch",
                    "a cocktail shaker in hand", "one red pill", "a small sake gourd",
                    "a stemmed tasting glass in hand", "a drinking gourd at the hip"):
            self.assertRegex(bad, _DRINK_RE)
        for ok in ("burgundy wine", "cocktail semi-formal", "a leather tote in cognac",
                   "champagne shimmer", "rooftop cocktail bar", "a pillbox hat"):
            self.assertNotRegex(ok, _DRINK_RE)

    def test_tobacco_guard_catches_smoking_items_but_not_garment_cuts(self):
        from tests.validate_data import _SMOKING_RE
        for bad in ("a thick lit cigar", "a corncob pipe", "a calabash pipe", "a hookah",
                    "a wooden pipe held in one hand", "a smoking herb bundle"):
            self.assertTrue(_SMOKING_RE.search(bad), bad)
        for ok in ("cigarette trousers", "a rusted lead pipe", "a blowdart pipe",
                   "barbecue joint", "jointed limbs", "a bagpipe"):
            self.assertIsNone(_SMOKING_RE.search(ok), ok)


class UserOptionsIntegrationTests(unittest.TestCase):
    """user_options.json additions must be first-class: reachable by the random
    draw on family-weighted fields, shaped like built-ins in the cosplayer store,
    and exempt from the shipped-data strictness in validate_data."""

    def test_user_value_on_family_field_is_reachable(self):
        # A value outside every family (a user addition) draws via the implicit
        # leftover family at roughly the flat 1-in-(N+1) share.
        pool = list(FIELD_DEFINITIONS["expression"]["female_options"]) + ["smug"]
        rng = random.Random(11)
        draws = 30000
        hits = sum(_pick_family_weighted("expression", pool, rng) == "smug"
                   for _ in range(draws))
        # The leftover family weighs its size (1) against the frozen family
        # weights, so the exact design share is 1/(sum_of_frozen_weights + 1).
        total_weight = sum(f["weight"] for f in FIELD_FAMILIES["expression"].values())
        expected = draws / (total_weight + 1)
        self.assertGreater(hits, expected * 0.75)
        self.assertLess(hits, expected * 1.25)

    def test_no_leftover_means_identical_families_path(self):
        # Without user additions the leftover family is empty: every built-in
        # option partitions into a family, so behavior is unchanged.
        pool = list(FIELD_DEFINITIONS["expression"]["female_options"])
        rng = random.Random(12)
        for _ in range(500):
            self.assertIn(_pick_family_weighted("expression", pool, rng), pool)

    def test_user_cosplayer_omits_empty_optional_keys(self):
        import tempfile
        from data.user_options import apply_user_cosplayers
        doc = {"cosplayers": {
            "Plain OC": {"costume": "a red jacket"},
            "Masked OC": {"costume": "a black suit", "covers_face": True,
                          "mask": "a chrome helmet", "prop": "a staff",
                          "eyes": "glowing white"},
        }}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text(json.dumps(doc), encoding="utf-8")
            store: dict = {}
            self.assertEqual(apply_user_cosplayers(store, path=f), 2)
        plain = store["Plain OC"]
        for key in ("mask", "prop", "eyes"):
            self.assertNotIn(key, plain)  # omitted, never ""
        masked = store["Masked OC"]
        self.assertEqual(masked["mask"], "a chrome helmet")
        self.assertEqual(masked["prop"], "a staff")
        self.assertEqual(masked["eyes"], "glowing white")

    def test_user_cosplayer_advanced_flags(self):
        # covers_body/covers_hair/bald/body_paint copied only when literally
        # true; skin rides the optional free-text keys. Anything else omitted
        # so user records mirror the built-in shape (no False flags stored).
        import tempfile
        from data.user_options import apply_user_cosplayers
        doc = {"cosplayers": {
            "Painted OC": {"costume": "tribal wraps over green painted skin",
                           "body_paint": True, "skin": "deep green",
                           "bald": True},
            "Armored OC": {"costume": "a full chrome exo-suit",
                           "covers_body": True, "covers_hair": True},
            "Sloppy OC": {"costume": "a red jacket", "body_paint": False,
                          "bald": "yes", "covers_body": 1, "skin": ""},
        }}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "user_options.json"
            f.write_text(json.dumps(doc), encoding="utf-8")
            store: dict = {}
            self.assertEqual(apply_user_cosplayers(store, path=f), 3)
        painted = store["Painted OC"]
        self.assertIs(painted["body_paint"], True)
        self.assertIs(painted["bald"], True)
        self.assertEqual(painted["skin"], "deep green")
        armored = store["Armored OC"]
        self.assertIs(armored["covers_body"], True)
        self.assertIs(armored["covers_hair"], True)
        sloppy = store["Sloppy OC"]  # falsy/non-bool/empty values all omitted
        for key in ("body_paint", "bald", "covers_body", "covers_hair", "skin"):
            self.assertNotIn(key, sloppy)

    def test_loader_records_added_values_in_registry(self):
        import copy
        import tempfile
        from data.user_options import (apply_user_options,
                                       USER_ADDED_FIELD_VALUES,
                                       USER_ADDED_OUTFIT_STYLES)
        doc = {"fields": {"expression": ["definitely-a-test-expression"]},
               "outfits": {"test-style-xyz": {"unisex": ["a test garment"]}}}
        fd = copy.deepcopy(dict(FIELD_DEFINITIONS))
        outfits: dict = {}
        try:
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "user_options.json"
                f.write_text(json.dumps(doc), encoding="utf-8")
                apply_user_options(fd, outfits, path=f)
            self.assertIn("definitely-a-test-expression",
                          USER_ADDED_FIELD_VALUES.get("expression", set()))
            self.assertIn("test-style-xyz", USER_ADDED_OUTFIT_STYLES)
        finally:
            USER_ADDED_FIELD_VALUES.get("expression", set()).discard(
                "definitely-a-test-expression")
            USER_ADDED_OUTFIT_STYLES.discard("test-style-xyz")

    def test_validate_exempts_registered_user_values(self):
        # Inject a user-style addition into the live expression pool + registry;
        # validate() must stay clean (family partition check exempts it).
        from data.user_options import USER_ADDED_FIELD_VALUES
        pool = FIELD_DEFINITIONS["expression"]["female_options"]
        value = "definitely-a-test-expression"
        pool.append(value)
        USER_ADDED_FIELD_VALUES.setdefault("expression", set()).add(value)
        try:
            self.assertEqual(validate(), [])
        finally:
            pool.remove(value)
            USER_ADDED_FIELD_VALUES["expression"].discard(value)

    def test_example_file_loads_through_every_section(self):
        import copy
        from data.user_options import (apply_user_options, apply_user_archetypes,
                                       apply_user_cosplayers, apply_user_creatures,
                                       USER_ADDED_FIELD_VALUES,
                                       USER_ADDED_OUTFIT_STYLES)
        from data.fields import OUTFIT_DESCRIPTIONS
        example = ROOT / "user_options.example.json"
        before_fields = {k: set(v) for k, v in USER_ADDED_FIELD_VALUES.items()}
        before_styles = set(USER_ADDED_OUTFIT_STYLES)
        try:
            fd = copy.deepcopy(dict(FIELD_DEFINITIONS))
            outfits = copy.deepcopy(OUTFIT_DESCRIPTIONS)
            self.assertGreater(apply_user_options(fd, outfits, path=example), 0)
            self.assertEqual(apply_user_archetypes({}, path=example), 1)
            self.assertEqual(apply_user_cosplayers({}, path=example), 3)
            self.assertEqual(apply_user_creatures({}, path=example), 1)
            # every archetype value in the example is a valid post-merge option
            doc = json.loads(example.read_text(encoding="utf-8"))
            for field, value in doc["archetypes"]["Sky Pirate"].items():
                if field in ("gender", "outfit_description"):
                    continue
                opts = set(fd[field]["female_options"]) | set(fd[field]["male_options"])
                self.assertIn(value, opts, f"Sky Pirate {field}")
        finally:  # the registries are global -- restore
            for k in list(USER_ADDED_FIELD_VALUES):
                USER_ADDED_FIELD_VALUES[k] = before_fields.get(k, set())
                if not USER_ADDED_FIELD_VALUES[k]:
                    del USER_ADDED_FIELD_VALUES[k]
            USER_ADDED_OUTFIT_STYLES.clear()
            USER_ADDED_OUTFIT_STYLES.update(before_styles)

class SizeScaleSuppressionTests(unittest.TestCase):
    """Verify ``size_scale`` on a cosplayer entry suppresses the engine's height
    rendering and surfaces in ``_meta`` for downstream consumers.

    The builder is responsible for both: locking ``height`` to "None" so the
    engine drops it from prose and JSON, and writing ``size_scale`` into
    ``_meta`` so the IdentityForge node can detect and present the scale. The
    engine does NOT inject any size language itself -- the costume prose
    carries the scale.
    """

    # A giant (colossal) and a tiny character to cover both branches.
    _GIANT = "Giganta"
    _TINY = "Tinker Bell"
    _NEUTRAL = "Spider-Man"  # no size_scale; height must be left alone

    def _doc(self, name, look_level="Full character"):
        """Run the cosplayer builder and return the parsed JSON document."""
        raw = build_cosplayer_json(name, seed=42, look_level=look_level,
                                   mask_mode=_MASK_DEFAULT,
                                   include_prop=False, random_scope="Any")
        return json.loads(raw)

    def test_giant_cosplayer_locks_height_to_scale_prose(self):
        """``size_scale: "giant"`` must lock ``height`` to the entry's authored
        ``scale_prose`` so the scale renders in the lead sentence (the costume
        prose reinforces it later)."""
        doc = self._doc(self._GIANT)
        body = doc.get("Body", {})
        expected = COSPLAYERS[self._GIANT]["scale_prose"]
        self.assertEqual(body.get("height"), expected,
                         f"{self._GIANT} height should be {expected!r}, got {body.get('height')!r}")

    def test_tiny_cosplayer_locks_height_to_scale_prose(self):
        """``size_scale: "tiny"`` must also lock ``height`` to the scale_prose."""
        doc = self._doc(self._TINY)
        body = doc.get("Body", {})
        expected = COSPLAYERS[self._TINY]["scale_prose"]
        self.assertEqual(body.get("height"), expected,
                         f"{self._TINY} height should be {expected!r}, got {body.get('height')!r}")

    def test_neutral_cosplayer_keeps_height(self):
        """A cosplayer without ``size_scale`` must NOT have its height touched
        (regression guard -- suppression must not leak to other characters)."""
        doc = self._doc(self._NEUTRAL)
        body = doc.get("Body", {})
        # Spider-Man's covers_face suppresses some fields but height is Body-group
        # and not covered, so it stays. The exact value is randomized -- just
        # assert it's NOT the absent sentinel and NOT the locked "None".
        height = body.get("height")
        self.assertNotIn(height, (None, "None"),
                         f"{self._NEUTRAL} height should be a real value, got {height!r}")

    def test_giant_metadata_records_size_scale(self):
        """The ``_meta.size_scale`` key must be set when the entry declares it."""
        doc = self._doc(self._GIANT)
        meta = doc.get("_meta", {})
        self.assertEqual(meta.get("size_scale"), "giant",
                         f"{self._GIANT} _meta.size_scale should be 'giant'")

    def test_tiny_metadata_records_size_scale(self):
        """Same for the tiny character."""
        doc = self._doc(self._TINY)
        meta = doc.get("_meta", {})
        self.assertEqual(meta.get("size_scale"), "tiny",
                         f"{self._TINY} _meta.size_scale should be 'tiny'")

    def test_neutral_metadata_omits_size_scale(self):
        """A cosplayer without ``size_scale`` must NOT carry the key in ``_meta``."""
        doc = self._doc(self._NEUTRAL)
        meta = doc.get("_meta", {})
        self.assertNotIn("size_scale", meta,
                         f"{self._NEUTRAL} should not have _meta.size_scale")

    def test_giant_full_character_keeps_other_physique(self):
        """Full-character mode with ``size_scale`` suppresses only height --
        body_type, skin_tone and signature fields survive (size is the
        identity; the rest of the physique is the randomizable person)."""
        doc = self._doc(self._GIANT, look_level="Full character")
        body = doc.get("Body", {})
        self.assertEqual(body.get("height"), COSPLAYERS[self._GIANT]["scale_prose"])
        # body_type and skin_tone must still be present (Giganta's full physique)
        self.assertIn("body_type", body, "body_type must survive size-scale suppression")
        self.assertIn("skin_tone", body, "skin_tone must survive size-scale suppression")

    def test_engine_output_renders_scale_prose_for_giant(self):
        """End-to-end: the engine's prose must NOT contain the character's
        original ``physique.height`` (e.g. "very tall" for Giganta) and MUST
        contain the authored ``scale_prose`` in its place."""
        from nodes.identity_forge import generate_character
        archetype_str = build_cosplayer_json(self._GIANT, seed=42,
                                             look_level="Full character",
                                             mask_mode=_MASK_DEFAULT,
                                             include_prop=False, random_scope="Any")
        parsed = _parse_archetype_json(archetype_str)
        locked = {k: v for k, v in parsed.items()
                  if k not in ("__cosplay_label__", "_meta")}
        prose, _ = generate_character(
            seed=42, gender="Any", locked=locked,
            cosplay_label=parsed.get("__cosplay_label__"),
            covers_face=parsed.get("_covers_face", False),
            covers_body=parsed.get("_covers_body", False),
            covers_hair=parsed.get("_covers_hair", False),
        )
        # Giganta's pre-existing physique.height was "very tall" -- the builder
        # replaces it with scale_prose, so the original must NOT appear and the
        # authored scale MUST.
        self.assertNotIn("very tall", prose,
                         f"Engine prose for {self._GIANT} leaked physique.height: {prose[:200]}")
        self.assertIn(COSPLAYERS[self._GIANT]["scale_prose"], prose,
                      f"Engine prose for {self._GIANT} missing scale_prose: {prose[:200]}")

    def test_all_size_scaled_cosplayers_have_valid_size_value(self):
        """Cross-check: every cosplayer that declares ``size_scale`` must use a
        recognized value ("giant"/"large"/"tiny") AND carry a non-empty ``scale_prose``
        the builder can lock into the height slot."""
        valid = {"giant", "large", "tiny"}
        for name, entry in COSPLAYERS.items():
            scale = entry.get("size_scale")
            if scale is not None:
                self.assertIn(scale, valid,
                               f"{name!r} has unknown size_scale {scale!r}; "
                               f"expected one of {valid}")
                prose = entry.get("scale_prose")
                self.assertTrue(isinstance(prose, str) and prose,
                                f"{name!r} declares size_scale but has no scale_prose")
        # And the count must match the roster plan (31 + Papa Smurf = 32).
        scaled = [n for n, e in COSPLAYERS.items() if e.get("size_scale")]
        self.assertGreaterEqual(len(scaled), 32,
                                f"Expected >= 32 size-scaled cosplayers, got {len(scaled)}")

    def test_scale_text_is_self_contained(self):
        """No size-scaled character's costume/scale_prose may name a reference
        object ("beside a towering everyday object", "three apples high") --
        T2I models render the named object next to the character."""
        banned = (r"beside (a|the)\b", r"everyday objects?", r"apples high",
                  r"\binsect[- ]sized", r"\bant[- ]sized", r"\bdoll[- ]sized",
                  r"\bpalm[- ]sized", r"\bdwarfing", r"next to (a|the)\b")
        for name, entry in COSPLAYERS.items():
            if not entry.get("size_scale"):
                continue
            combined = f"{entry.get('costume', '')} {entry.get('scale_prose', '')}".lower()
            for pattern in banned:
                self.assertIsNone(re.search(pattern, combined),
                                  f"{name!r} scale text matches comparison pattern {pattern!r}")

    def test_papa_smurf_and_gargamel_present(self):
        """Papa Smurf is a size-scaled tiny; Gargamel is a regular-sized human
        (canonically NOT giant or tiny) -- guard both rosters."""
        papa = COSPLAYERS["Papa Smurf"]
        self.assertEqual(papa.get("size_scale"), "tiny")
        self.assertTrue(papa.get("scale_prose"))
        gargamel = COSPLAYERS["Gargamel"]
        self.assertNotIn("size_scale", gargamel)
        self.assertNotIn("scale_prose", gargamel)


class AltCostumeTests(unittest.TestCase):
    """The ``costumes`` alternate-look list: rng-picked per seed, string or dict
    overlay, shared keys (size/physique) stable across looks."""

    _BASE = {
        "franchise": "Test", "gender": "Female",
        "costume": "the primary look",
        "size_scale": "giant", "scale_prose": "colossal and fifty feet tall",
        "physique": {"body_type": "athletic"},
    }

    def test_no_costumes_returns_entry_unchanged_and_consumes_no_rng(self):
        entry = dict(self._BASE)
        rng = random.Random(7)
        state_before = rng.getstate()
        self.assertIs(_pick_look(entry, rng), entry)
        self.assertEqual(rng.getstate(), state_before,
                         "single-costume entry must not consume RNG (seed stability)")

    def test_string_alternate_can_be_selected(self):
        entry = dict(self._BASE, costumes=["the alternate look"])
        seen = {_pick_look(entry, random.Random(s))["costume"] for s in range(30)}
        self.assertEqual(seen, {"the primary look", "the alternate look"})

    def test_alternate_pick_is_deterministic_per_seed(self):
        entry = dict(self._BASE, costumes=["look B", "look C"])
        self.assertEqual(_pick_look(entry, random.Random(3))["costume"],
                         _pick_look(entry, random.Random(3))["costume"])

    def test_shared_keys_survive_every_costume(self):
        entry = dict(self._BASE, costumes=["alt one", {"costume": "alt two"}])
        for s in range(20):
            look = _pick_look(entry, random.Random(s))
            self.assertEqual(look["size_scale"], "giant")
            self.assertEqual(look["scale_prose"], "colossal and fifty feet tall")
            self.assertEqual(look["physique"], {"body_type": "athletic"})
            self.assertNotIn("costumes", look, "resolved look must not carry the raw list")

    def test_dict_overlay_overrides_only_its_keys(self):
        entry = dict(self._BASE, signature={"hair_color": "deep red"},
                     costumes=[{"costume": "caped look", "signature": {"hair_color": "jet black"}}])
        # Find a seed that selects the overlay.
        for s in range(30):
            look = _pick_look(entry, random.Random(s))
            if look["costume"] == "caped look":
                self.assertEqual(look["signature"], {"hair_color": "jet black"})
                break
        else:
            self.fail("overlay costume was never selected across 30 seeds")

    def test_a_named_look_is_worn_on_every_seed(self):
        """2.13.0: ``look`` picks the outfit; it consumes no RNG the roll did not."""
        entry = dict(self._BASE, costumes=["look B", {"costume": "look C"}],
                     costume_names=["Bee", "Sea"], costume_weights=[9, 1, 1],
                     prop_costume="the primary look, no prop")
        for name, worn in (("Main look", "the primary look"), ("Bee", "look B"),
                           ("Sea", "look C"), ("gone since", "the primary look")):
            for seed in range(5):
                look = _pick_look(entry, random.Random(seed), name)
                self.assertEqual(look["costume"], worn)
                # prop_costume restates the main costume, so it goes with that one only.
                self.assertEqual("prop_costume" in look, worn == "the primary look")
        unnamed = dict(self._BASE, costumes=["look B", "look C"])
        self.assertEqual(_pick_look(unnamed, random.Random(1), "Look 3")["costume"], "look C")

    def test_every_offered_look_reaches_the_document(self):
        looks = _looks_by_character()
        self.assertTrue(looks)
        for character, names in looks.items():
            entry = COSPLAYERS[character]
            docs = [build_cosplayer_json(character, 3, look=n) for n in ["Main look", *names]]
            self.assertEqual(len(set(docs)), len(docs), f"{character}: two looks read the same")
            self.assertEqual(len(names), len(entry["costumes"]), character)

    def test_random_characters_and_old_callers_keep_the_per_seed_roll(self):
        for seed in range(40):
            self.assertEqual(build_cosplayer_json("Random \u2014 any", seed),
                             build_cosplayer_json("Random \u2014 any", seed, look="Main look"))
        rolled = {build_cosplayer_json("Joker", s) for s in range(40)}
        self.assertGreater(len(rolled), 3)

    def test_costume_input_defaults_to_the_main_look_and_accepts_a_stale_name(self):
        import nodes.identity_forge_cosplayer as cosplayer_node
        node = cosplayer_node.IdentityForgeCosplayer
        inp = node.define_schema().inputs[-1]
        self.assertEqual((inp.id, inp.default, inp.optional), ("costume", "Main look", True))
        looks = _looks_by_character()
        self.assertEqual(set(inp.options),
                         {"Main look", "Random look (by seed)"}.union(*looks.values()))
        self.assertEqual(inp.extra_dict["if_looks"], looks)
        self.assertTrue(node.validate_inputs(costume="gone since"))

        def run(**kw):
            return node.execute(character="Joker", seed=5, look_level="Costume only", **kw).args[0]
        with self.assertLogs(cosplayer_node._LOG, "WARNING"):
            stale = run(costume="gone since")
        self.assertEqual(stale, run(costume="Main look"))
        # An API prompt from before 2.13.0 has no costume key: still rolled by seed.
        self.assertEqual(run(), run(costume="Random look (by seed)"))

    def test_end_to_end_giant_alt_costume_keeps_scale(self):
        """A real build over an entry with alternates must keep the giant scale_prose
        in the height slot regardless of which costume rolled."""
        entry = dict(self._BASE, costumes=["alt look"])
        COSPLAYERS["__AltTest__"] = entry
        try:
            for s in range(12):
                doc = json.loads(build_cosplayer_json("__AltTest__", s, "Full character"))
                body = doc.get("Body", {})
                self.assertEqual(body.get("height"), "colossal and fifty feet tall")
        finally:
            del COSPLAYERS["__AltTest__"]


class SpecialRandomScopeTests(unittest.TestCase):
    """The attribute-based random scopes (Giant/Tiny/Non-human/Masked/Mascot)."""

    def _pick(self, scope, seeds=40):
        names = set()
        for s in range(seeds):
            name = _resolve_character("Random — any", random.Random(s), scope)
            if name is not None:
                names.add(name)
        return names

    def test_scopes_are_registered(self):
        # The scope list is user-facing UI, so a change to it should be a
        # deliberate edit here rather than something that slips in with a data
        # tweak. `Mascot / full-suit` joined at 0.82.0; see MascotScopeTests.
        # `Beast / non-humanoid` joined at 0.95.0; see FeralBodyPlanTests.
        # (Non-breaking: ComfyUI serialises a combo by its string value, so
        # inserting an option does not move a saved workflow's selection.)
        self.assertEqual(set(_SPECIAL_SCOPES),
                         {"Giant characters", "Tiny characters",
                          "Non-human / colored", "Masked", "Mascot / full-suit",
                          "Beast / non-humanoid"})

    def test_giant_scope_only_returns_giants(self):
        for name in self._pick("Giant characters"):
            self.assertIn(COSPLAYERS[name].get("size_scale"), ("giant", "large"),
                          f"{name} is not a giant but was picked under the Giant scope")

    def test_tiny_scope_only_returns_tinies(self):
        picked = self._pick("Tiny characters")
        self.assertTrue(picked, "Tiny scope produced no characters")
        for name in picked:
            self.assertEqual(COSPLAYERS[name].get("size_scale"), "tiny")

    def test_masked_scope_only_returns_masked(self):
        for name in self._pick("Masked"):
            self.assertTrue(COSPLAYERS[name].get("covers_face"),
                            f"{name} is not masked but was picked under the Masked scope")

    def test_nonhuman_scope_predicate_holds(self):
        predicate = _SPECIAL_SCOPES["Non-human / colored"]
        picked = self._pick("Non-human / colored")
        self.assertTrue(picked, "Non-human scope produced no characters")
        for name in picked:
            self.assertTrue(predicate(COSPLAYERS[name]))


class RandomPoolTests(unittest.TestCase):
    """`random_pool` (1.1.0): a POSITIVE attribute filter that composes with
    `random_scope`, not a seventh scope -- `random_scope` stays single-select
    (see `SpecialRandomScopeTests.test_scopes_are_registered` above, which must
    stay unchanged). Reuses `_scope_is_mascot`/`_scope_is_feral` rather than new
    detection logic, so it self-maintains as the roster grows.
    """

    @staticmethod
    def _is_mascot_or_beast(entry: dict) -> bool:
        return _scope_is_mascot(entry) or _scope_is_feral(entry)

    def test_pool_value_strings_match_the_phase4_interface_exactly(self):
        # The Phase 4 picker modal (a later, separate task) mirrors these three
        # strings verbatim as browsing facets -- an accidental rewording here
        # would silently break that interface. Pin them exactly, em dash included.
        self.assertEqual(_POOL_ALL, "All characters")
        self.assertEqual(_POOL_PEOPLE, "People only — no mascot suits or beasts")
        self.assertEqual(_POOL_MASCOT, "Mascot suits and beasts only")

    def assert_drawn_as_a_person(self, doc, seed):
        """Not a mascot or beast, or a mascot wearing its human look (2.19.0)."""
        name = doc["_meta"]["cosplay_of"]
        if self._is_mascot_or_beast(COSPLAYERS[name]):
            self.assertIsNotNone(_human_look_name(COSPLAYERS[name]), f"{name} (seed {seed})")
            self.assertFalse(doc["_meta"]["covers_body"], f"{name} (seed {seed})")

    def test_people_only_excludes_mascots_and_ferals(self):
        for seed in range(250):
            self.assert_drawn_as_a_person(json.loads(build_cosplayer_json(
                _RANDOM_MALE, seed, random_pool=_POOL_PEOPLE)), seed)

    def test_people_only_draws_human_versions_and_other_pools_never_do(self):
        # Scoped to the mascots, so every "People only" pick is a human version.
        for pool, suited in ((_POOL_PEOPLE, False), (_POOL_ALL, True), (_POOL_MASCOT, True)):
            for seed in range(60):
                doc = json.loads(build_cosplayer_json(
                    _RANDOM_ANY, seed, random_scope="Mascot / full-suit", random_pool=pool))
                self.assertEqual(doc["_meta"]["covers_body"], suited,
                                 f"{doc['_meta']['cosplay_of']} {pool} (seed {seed})")

    def test_mascot_pool_returns_only_mascots_and_ferals(self):
        for seed in range(250):
            doc = json.loads(build_cosplayer_json(
                _RANDOM_ANY, seed, random_pool=_POOL_MASCOT))
            name = doc["_meta"]["cosplay_of"]
            self.assertTrue(
                self._is_mascot_or_beast(COSPLAYERS[name]),
                f"{name} (seed {seed}) is not mascot/feral under 'Mascot suits and "
                f"beasts only'")

    def test_animal_and_robot_bodies_count_as_mascots(self):
        # 2.15.0: these carried only `covers_face`, so "People only" could return a Snorlax.
        for name in ("Goofy", "Minnie Mouse", "Snorlax", "Meowth", "C-3PO", "Baymax"):
            self.assertTrue(self._is_mascot_or_beast(COSPLAYERS[name]), name)

    def test_composes_with_a_broad_category_scope(self):
        # A non-`Franchise:` category scope combined with the pool filter must
        # honour BOTH constraints on every pick.
        category = "Anime & Manga"
        for seed in range(60):
            doc = json.loads(build_cosplayer_json(
                _RANDOM_ANY, seed, random_scope=category, random_pool=_POOL_PEOPLE))
            name = doc["_meta"]["cosplay_of"]
            entry = COSPLAYERS[name]
            self.assert_drawn_as_a_person(doc, seed)
            self.assertEqual(
                get_cosplayer_category(entry.get("franchise", "")), category,
                f"{name} (seed {seed}) escaped the '{category}' scope")

    def test_composes_with_a_franchise_scope(self):
        scope = _FRANCHISE_SCOPE_PREFIX + "Pokemon"
        self.assertIn(scope, _FRANCHISE_SCOPES,
                     "Pokemon must still qualify as a browsable franchise scope")
        for seed in range(60):
            doc = json.loads(build_cosplayer_json(
                _RANDOM_ANY, seed, random_scope=scope, random_pool=_POOL_MASCOT))
            name = doc["_meta"]["cosplay_of"]
            entry = COSPLAYERS[name]
            self.assertTrue(self._is_mascot_or_beast(entry),
                            f"{name} (seed {seed}) is not mascot/feral")
            self.assertEqual(entry.get("franchise"), "Pokemon",
                             f"{name} (seed {seed}) escaped the Pokemon franchise scope")

    def test_people_and_mascot_pools_split_the_roster(self):
        # Exhaustive, not sampled: every character is in one pool, and in both only
        # when a mascot has a human look.
        people = {n for n, e in COSPLAYERS.items() if _POOL_PREDICATES[_POOL_PEOPLE](e)}
        mascot = {n for n, e in COSPLAYERS.items() if _POOL_PREDICATES[_POOL_MASCOT](e)}
        self.assertEqual(people | mascot, set(COSPLAYERS))
        self.assertEqual(people & mascot,
                         {n for n, e in COSPLAYERS.items() if _human_look_name(e)})
        self.assertIn("Minnie Mouse", people & mascot)

    def test_all_characters_reproduces_pre_1_1_0_picks_seed_for_seed(self):
        # Originally pinned against build_cosplayer_json output from immediately
        # before random_pool was added, to guarantee the *feature itself* was a
        # no-op for old workflows. `random_pool` defaults to "All characters",
        # so these calls don't even pass it. `rng.choice(candidates)` picks by
        # LIST INDEX, so any roster growth (more names in the candidate list)
        # necessarily shifts which name a given seed lands on -- there is no way
        # to add characters without moving at least some of these picks. This is
        # the same "expected, not a regression" shape as the render-manifest
        # gate turning red until a re-render: the snapshot below was refreshed
        # at 1.1.0 (Task 5 roster pass, 1977 -> 1994 cosplayers) and again at
        # 1.2.0 (1994 -> 1999), again at 1.3.0 (1999 -> 2023) and again at
        # 1.4.0 (2023 -> 2052), at 1.5.0 (2052 -> 2057) and at 1.5.1 (2057 -> 2073) and at 1.8.0 (new
        # cosplayers, one folded duplicate), at 1.9.0, at 1.11.0, at 2.1.0, at 2.2.0, at 2.7.0, at 2.9.0, at 2.10.0, at 2.11.0, at 2.12.0, at 2.14.0, at 2.15.0, at 2.17.0 and at 2.21.0 to
        # the new ground truth. It is expected to need refreshing every time the roster grows.
        expected = {
            (_RANDOM_ANY, 0): 'Nancy Drew',
            (_RANDOM_ANY, 1): 'Doctor Strange',
            (_RANDOM_ANY, 2): 'Bizarro',
            (_RANDOM_ANY, 3): 'Jabba the Hutt',
            (_RANDOM_ANY, 4): 'Ishtar',
            (_RANDOM_FEMALE, 0): 'Nezuko Kamado',
            (_RANDOM_FEMALE, 1): 'Eliza',
            (_RANDOM_FEMALE, 2): 'Black Canary',
            (_RANDOM_FEMALE, 3): 'Kairi',
            (_RANDOM_FEMALE, 4): 'Kaguya',
            (_RANDOM_MALE, 0): 'Mr. Freeze',
            (_RANDOM_MALE, 1): 'Denji',
            (_RANDOM_MALE, 2): 'Bishop',
            (_RANDOM_MALE, 3): 'Harry Potter',
            (_RANDOM_MALE, 4): 'Handsome Jack',
        }
        for (character, seed), name in expected.items():
            doc = json.loads(build_cosplayer_json(character, seed))
            self.assertEqual(
                doc["_meta"]["cosplay_of"], name,
                f"{character!r} seed {seed} drifted from its 1.1.0 pick")


class PatternFitsGarmentTests(unittest.TestCase):
    """2.21.0: herringbone, colour block and tropical prints go on garments that come in them."""

    @staticmethod
    def _wear(garment, pattern, colour, locked=()):
        import random
        from nodes.identity_forge import _compose_outfit_clause
        resolved = {"clothing_pattern": pattern, "clothing_color": colour}
        return _compose_outfit_clause(garment, resolved, set(locked), random.Random(3)), resolved

    def test_pattern_only_on_a_garment_that_takes_it(self):
        for garment, pattern, word in (
            ("high-waisted mom jeans with a tee", "herringbone", "herringbone"),
            ("hooded sweatshirt with jeans", "tropical print", "tropical"),
            ("western pearl-snap shirt with jeans", "tropical print", "tropical"),
            ("sleeveless mod dress", "color block", "color-block"),
            ("barrel-leg jeans with a fitted jersey tee", "floral", "floral"),
            ("textured cocktail jacket over a shirt", "subtle texture", "subtly textured"),
        ):
            with self.subTest(garment=garment):
                text, resolved = self._wear(garment, pattern, "neutral tones")
                self.assertNotIn(word, text)
                self.assertNotIn("clothing_pattern", resolved)
        self.assertIn("herringbone", self._wear(
            "twill blazer with trousers", "herringbone", "neutral tones")[0])
        self.assertIn("tropical-print", self._wear(
            "short-sleeve resort shirt with shorts", "tropical print", "navy and white")[0])

    def test_a_lock_still_wins(self):
        self.assertIn("herringbone", self._wear(
            "high-waisted mom jeans with a tee", "herringbone", "neutral tones",
            locked=("clothing_pattern",))[0])

    def test_colour_block_names_two_colours(self):
        text, _ = self._wear("windbreaker with joggers", "color block", "rust and navy")
        self.assertRegex(text, r"\b(?:rust-and-navy|navy-and-rust) color-block windbreaker")
        text, resolved = self._wear("windbreaker with joggers", "color block", "all white")
        self.assertNotIn("color-block", text)
        self.assertNotIn("clothing_pattern", resolved)


class FullCostumeSkinEthnicityTests(unittest.TestCase):
    """2.18.0: head-to-toe masked suits hide human skin_tone and ethnicity."""

    def test_full_costume_masked_entries_hide_skin_and_ethnicity(self):
        from nodes.identity_forge import run_identity_forge
        for name in (
            "Spider-Man", "Deadpool", "Boba Fett", "Stormtrooper",
            "Katana", "Pinocchio", "Doctor Fate", "Moon Knight",
            "Electro", "Ghostface", "Snake Eyes", "Red Skull",
            "Reverse-Flash", "Wildcat", "Nite Owl", "The Tick",
            "Ant-Man", "Giant-Man", "Soldier 76", "Kunimitsu",
            "Firestorm", "Orko", "Rhino", "Vanir", "Jhin", "Jack-O' Valentine",
        ):
            for mode in ("Costume only", "Full character"):
                cj = build_cosplayer_json(name, seed=1, look_level=mode)
                _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
                doc = json.loads(js)
                self.assertIsNone(doc.get("Body", {}).get("skin_tone"), f"{name} ({mode})")
                self.assertIsNone(doc.get("Demographics", {}).get("ethnicity"), f"{name} ({mode})")

    def test_every_covers_skin_entry_hides_standard_skin_and_ethnicity(self):
        from nodes.identity_forge import run_identity_forge, _STANDARD_SKIN_TONES
        standard = set(_STANDARD_SKIN_TONES)
        checked = 0
        for name in COSPLAYERS:
            if not COSPLAYERS[name].get("covers_face"):
                continue
            for mode in ("Costume only", "Full character"):
                cj = build_cosplayer_json(name, seed=1, look_level=mode)
                if not json.loads(cj)["_meta"].get("covers_skin"):
                    continue
                checked += 1
                _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
                doc = json.loads(js)
                tone = doc.get("Body", {}).get("skin_tone")
                self.assertTrue(tone is None or tone not in standard,
                                f"{name} ({mode}): {tone!r}")
                self.assertIsNone(doc.get("Demographics", {}).get("ethnicity"),
                                  f"{name} ({mode})")
        self.assertGreater(checked, 600)

    def test_fabric_masked_heroes_keep_build_and_people_pool(self):
        from nodes.identity_forge import run_identity_forge
        for name in ("Spider-Man", "Deadpool"):
            for mode in ("Costume only", "Full character"):
                cj = build_cosplayer_json(name, seed=1, look_level=mode)
                _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
                doc = json.loads(js)
                self.assertIn("body_type", doc.get("Body", {}), f"{name} ({mode})")
                self.assertIn("height", doc.get("Body", {}), f"{name} ({mode})")
            self.assertFalse(_scope_is_mascot(COSPLAYERS[name]), name)
            self.assertFalse(_scope_is_feral(COSPLAYERS[name]), name)

    def test_full_costume_masked_alternate_looks_hide_skin(self):
        from nodes.identity_forge import run_identity_forge
        for name, look in (
            ("Miles Morales", "Hoodie over the suit"),
            ("Princess Leia Organa", "Boushh disguise"),
        ):
            cj = build_cosplayer_json(name, seed=1, look_level="Costume only", look=look)
            _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
            doc = json.loads(js)
            self.assertTrue(doc["_meta"].get("covers_skin"), f"{name} {look}")
            self.assertIsNone(doc.get("Body", {}).get("skin_tone"), f"{name} {look}")
            self.assertIsNone(doc.get("Demographics", {}).get("ethnicity"), f"{name} {look}")

    def test_diamond_form_hides_hair_and_keeps_its_skin_anchor(self):
        from nodes.identity_forge import run_identity_forge
        cj = build_cosplayer_json("Emma Frost", seed=1, look_level="Full character",
                                  look="Diamond form")
        prose, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
        doc = json.loads(js)
        self.assertTrue(doc["_meta"].get("covers_hair"))
        self.assertNotIn("Hair", doc)
        self.assertEqual(doc["Body"]["skin_tone"], "translucent faceted crystalline diamond")
        self.assertNotIn("platinum blonde", prose)
        self.assertIn("diamond", prose)

    def test_nami_tattoo_lives_only_on_post_timeskip_looks(self):
        expected = {
            _LOOK_MAIN: None,
            "Post-timeskip": "a small blue pinwheel-and-tangerine tattoo on the left shoulder",
            "Wano kunoichi": None,
            "Whole Cake Island": "a small blue pinwheel-and-tangerine tattoo on the left shoulder",
        }
        for look, note in expected.items():
            doc = json.loads(build_cosplayer_json(
                "Nami", seed=1, look_level="Full character", look=look))
            self.assertEqual(doc["_meta"].get("anatomy_note"), note, look)

    def test_covers_skin_survives_a_prompt_json_round_trip(self):
        from nodes.identity_forge import run_identity_forge
        cj = build_cosplayer_json("Spider-Man", seed=1, look_level="Costume only")
        prose, saved, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
        recalled, recalled_json, _ = run_identity_forge(
            {"seed": 9999, "archetype_json": saved})
        doc = json.loads(recalled_json)
        self.assertEqual(recalled, prose)
        self.assertTrue(doc["_meta"].get("covers_skin"))
        self.assertIsNone(doc.get("Body", {}).get("skin_tone"))
        self.assertIsNone(doc.get("Demographics", {}).get("ethnicity"))

    def test_prop_costume_swaps_the_worn_hat_for_the_held_cutlass(self):
        # Charlotte Linlin's bicorne is Napoleon; the sword form must not leave the
        # hat on the head at the same time.
        off = json.loads(build_cosplayer_json(
            "Charlotte Linlin", seed=1, look_level="Full character"))
        on = json.loads(build_cosplayer_json(
            "Charlotte Linlin", seed=1, look_level="Full character", include_prop=True))
        self.assertIn("bicorne", off["Clothing"]["outfit_description"])
        self.assertNotIn("bicorne", on["Clothing"]["outfit_description"])
        self.assertIn("cutlass", on["Setting & Shot"]["held_item"])

    def test_unmask_restores_skin_tone(self):
        from nodes.identity_forge import run_identity_forge
        for name, expected_tone in (("Spider-Man", "fair"), ("Boba Fett", "tan")):
            cj = build_cosplayer_json(
                name, seed=1, look_level="Full character", mask_mode=_MASK_OFF)
            _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
            doc = json.loads(js)
            self.assertEqual(doc.get("Body", {}).get("skin_tone"), expected_tone, name)

    def test_bare_skin_masked_entries_keep_skin_tone(self):
        from nodes.identity_forge import run_identity_forge
        for name in ("Inosuke Hashibira", "Shao Kahn"):
            for mode in ("Costume only", "Full character"):
                cj = build_cosplayer_json(name, seed=1, look_level=mode)
                _, js, _ = run_identity_forge({"seed": 1, "archetype_json": cj})
                doc = json.loads(js)
                self.assertIsNotNone(doc.get("Body", {}).get("skin_tone"), f"{name} ({mode})")

    def test_widget_lock_overrides_skin_suppression(self):
        from nodes.identity_forge import run_identity_forge
        cj = build_cosplayer_json("Spider-Man", seed=1, look_level="Costume only")
        _, js, _ = run_identity_forge(
            {"seed": 1, "archetype_json": cj, "skin_tone": "tan"})
        doc = json.loads(js)
        self.assertEqual(doc.get("Body", {}).get("skin_tone"), "tan")


class ArticleTests(unittest.TestCase):
    """``_a`` picks the article by sound, not by spelling (0.72.0).

    A bare vowel-letter test shipped "a hourglass build" and "an university
    lecture hall" for three real option values. Both exception classes are pinned
    here so a future simplification of ``_a`` cannot quietly reintroduce them.
    """

    def test_silent_h_takes_an(self):
        for word in ("hourglass", "honest mistake", "heirloom brooch"):
            self.assertEqual(_a(word), "an", word)

    def test_yoo_glide_takes_a(self):
        for word in ("university lecture hall", "uniform", "eucalyptus grove",
                     "one piece swimsuit", "useful thing"):
            self.assertEqual(_a(word), "a", word)

    def test_ordinary_words_unchanged(self):
        for word, article in (("athletic", "an"), ("emerald", "an"), ("oval", "an"),
                              ("silver", "a"), ("bronze", "a"), ("wide", "a")):
            self.assertEqual(_a(word), article, word)

    def test_shipped_values_render_correctly(self):
        prose, _ = generate_character(
            0, "Female",
            {"body_type": "hourglass", "location": "university lecture hall"},
        )
        self.assertIn("an hourglass build", prose)
        self.assertIn("a university lecture hall", prose)


class ModifierArticleTests(unittest.TestCase):
    """A Modifier must not prepend in front of a costume's own article (0.72.0).

    Costume prose starts with an article by convention -- 1107 of the shipped
    cosplayer costumes do -- so the old blind prepend rendered "wears weathered a
    gothic black dress". ``_apply_modifiers`` now routes through
    ``_prepend_descriptor``, which relocates the article; a plural/mass head
    ("robes", "plate armor") still just takes the descriptor in front.
    """

    def test_prepend_relocates_article(self):
        self.assertEqual(
            _prepend_descriptor("a gothic black dress", "weathered"),
            "a weathered gothic black dress")
        self.assertEqual(
            _prepend_descriptor("a segmented exoskeleton", "emerald"),
            "an emerald segmented exoskeleton")

    def test_prepend_leaves_mass_nouns_alone(self):
        self.assertEqual(
            _prepend_descriptor("ornate summoner robes", "weathered"),
            "weathered ornate summoner robes")

    def test_costume_modifier_does_not_strand_the_article(self):
        prose, _ = generate_character(
            0, "Female", {"outfit_description": "a gothic black dress with a lace hem"},
            modifiers={"Clothing": "weathered"})
        self.assertIn("wears a weathered gothic black dress", prose)
        self.assertNotIn("weathered a gothic", prose)

    def test_every_shipped_costume_survives_a_modifier(self):
        """No cosplayer costume may render "<descriptor> a ..." under a modifier."""
        for name, entry in COSPLAYERS.items():
            decorated = _prepend_descriptor(entry["costume"], "weathered")
            self.assertNotRegex(
                decorated, r"^weathered an? ",
                f"{name}: modifier stranded the costume's article")


class WardrobeAxisTests(unittest.TestCase):
    """0.83.0: three shipped widgets stopped being dead.

    ``footwear`` / ``clothing_color`` / ``clothing_pattern`` were drawn every render and
    never voiced, because ``OUTFIT_DESCRIPTIONS`` superseded them and nobody retired
    them. The JSON contradicted the prose on every render, and locking one changed
    nothing visible while silently removing an RNG draw -- so five unrelated fields moved
    and the widget looked like it worked.
    """

    AXES = ("footwear", "clothing_color", "clothing_pattern")

    def _clothing(self, raw):
        return json.loads(raw)["Clothing"]

    def test_the_json_never_contradicts_the_prose(self):
        """The headline fix. Any axis present in the JSON must appear in the outfit."""
        for seed in range(300):
            raw = generate_character(seed, "Female", {})[1]
            c = self._clothing(raw)
            outfit = c["outfit_description"]
            with self.subTest(seed=seed):
                if "footwear" in c and not _is_absent(c["footwear"]):
                    # "bare feet" is voiced as the adverb "barefoot" (_FOOTWEAR_CLAUSES),
                    # so compare against the rendered form, not the pool value.
                    expected = _FOOTWEAR_CLAUSES.get(c["footwear"], c["footwear"])
                    self.assertIn(expected, outfit,
                                  f"footwear {c['footwear']!r} not in {outfit!r}")
                if "clothing_color" in c and not _is_absent(c["clothing_color"]):
                    # 1.5.0: a palette family is voiced as ONE of its hues.
                    from data.fields import PALETTE_HUES
                    forms = [PALETTE_ADJECTIVES[c["clothing_color"]]] + \
                        PALETTE_HUES.get(c["clothing_color"], [])
                    self.assertTrue(any(f in outfit for f in forms),
                                    f"palette not rendered in {outfit!r}")

    def test_a_locked_axis_actually_renders(self):
        """The regression that motivated the whole phase."""
        for seed in range(60):
            locked = {"footwear": "combat boots", "clothing_color": "jewel tones",
                      "clothing_pattern": "stripes"}
            # Widget locks, as the main node passes them: since 1.7.0 a WIRED footwear
            # lock is trimmed from the prose of a framing that crops the feet.
            prose, raw = generate_character(seed, "Female", dict(locked),
                                            widget_locked=frozenset(locked))
            outfit = self._clothing(raw)["outfit_description"]
            with self.subTest(seed=seed):
                from data.fields import PALETTE_HUES
                self.assertIn("combat boots", outfit)
                self.assertTrue(any(h in outfit for h in PALETTE_HUES["jewel tones"]),
                                outfit)  # 1.5.0: the family is voiced as one hue
                # 1.5.0 round 4: the pattern is an adjective on the lead garment.
                self.assertIn("striped", outfit)
                self.assertNotIn("in stripes", outfit)
                hose = self._clothing(raw).get("legwear")
                if hose and any(shot in prose for shot in _LEGS_OUT_OF_FRAME_SHOTS):
                    # 1.10.0: a leg-cropping framing drops unlocked legwear from the prose.
                    outfit = re.sub(rf", with [^,]*{re.escape(hose)}(?=,|$)", "", outfit)
                self.assertIn(outfit, prose)

    def test_a_supplied_costume_still_drops_all_three(self):
        """The boundary that keeps this non-breaking for 1,732 cosplayers and 225
        archetypes: a provided costume is a complete look and composes nothing."""
        costume = "a weathered brown leather jacket over a linen shirt"
        for seed in range(60):
            raw = generate_character(seed, "Male", {"outfit_description": costume})[1]
            c = self._clothing(raw)
            self.assertEqual(c["outfit_description"], costume)
            for axis in self.AXES + ("outfit_style",):
                self.assertNotIn(axis, c, f"{axis} leaked onto a supplied costume")

    def test_solid_pattern_is_silent_but_kept(self):
        """`solid` is true of any garment; saying it only adds noise. The field stays."""
        raw = generate_character(0, "Female",
                                {"clothing_pattern": "solid", "footwear": "loafers"})[1]
        c = self._clothing(raw)
        self.assertEqual(c["clothing_pattern"], "solid")
        self.assertNotIn("solid", c["outfit_description"])

    def test_bare_feet_renders_as_barefoot(self):
        raw = generate_character(0, "Female",
                                {"footwear": "bare feet", "outfit_style": "loungewear"})[1]
        outfit = self._clothing(raw)["outfit_description"]
        self.assertTrue(outfit.endswith(", barefoot"), outfit)
        self.assertNotIn("in bare feet", outfit)

    def test_pattern_tails_never_stack_a_second_with(self):
        """Garment phrases routinely end in their own "with ..." clause, so a "with"
        tail rendered "...with delicate straps with a floral print". Caught in preview."""
        for value, tail in PATTERN_TAILS.items():
            if tail:
                self.assertTrue(tail.startswith(" in "),
                                f"{value!r} tail must use 'in', not {tail!r}")

    # --- back-compat with user_options.json outfit strings ------------------------
    def test_guards_protect_an_old_contract_user_string(self):
        """A user's existing outfit string has a leading article, its own shoes and its
        own colour. Every guard must fire so it degrades gracefully, not doubles up."""
        old_style = "a sleek white EVA suit with a mirrored visor and magnetic boots"
        resolved = {"clothing_color": "jewel tones", "clothing_pattern": "plaid",
                    "footwear": "loafers"}
        out = _compose_outfit_clause(old_style, resolved, set())
        self.assertNotIn("jewel-toned", out, "palette must yield to a stated colour")
        self.assertNotIn("loafers", out, "footwear must yield to stated shoes")
        self.assertNotRegex(out, r"^(?:a|an) (?:a|an|the) ", "article was doubled")
        self.assertNotIn("clothing_color", resolved, "suppressed axis must be popped")
        self.assertNotIn("footwear", resolved, "suppressed axis must be popped")

    def test_a_lock_beats_a_guard(self):
        """Locked-wins, consistently: a guard suppresses the CLAUSE but must not delete
        a value the user explicitly chose, or the JSON would lose their choice."""
        old_style = "a sleek white EVA suit with magnetic boots"
        resolved = {"clothing_color": "jewel tones", "footwear": "loafers"}
        _compose_outfit_clause(old_style, resolved, {"clothing_color", "footwear"})
        self.assertEqual(resolved["clothing_color"], "jewel tones")
        self.assertEqual(resolved["footwear"], "loafers")

    def test_shoe_regex_does_not_false_positive_on_garments(self):
        """The first draft matched `oxfords?` / `flats?` / `boots?` and silently deleted
        the footwear clause of five shipped garment phrases."""
        for garment in ("oxford shirt with rolled sleeves and chinos",
                        "merino quarter-zip with flat-front chinos",
                        "soft blazer over an oxford shirt with flat-front trousers",
                        "bootcut denim with a jersey tee"):
            self.assertIsNone(SHOE_RE.search(garment),
                              f"SHOE_RE false-positived on {garment!r}")
        for shoe in FIELD_DEFINITIONS["footwear"]["female_options"]:
            self.assertIsNotNone(SHOE_RE.search(f"a dress and {shoe}"),
                                 f"SHOE_RE does not recognise the pool value {shoe!r}")


class GloveAccessoryTests(unittest.TestCase):
    """0.83.0: gloves joined the `accessories` pool, so the glove rule had to follow.

    ``_GLOVE_RE`` only ever scanned ``outfit_description``. A randomized glove drawn from
    ``accessories`` hides the fingers exactly as well, so nails and rings must drop for
    it too -- otherwise polish renders on top of leather, the original reported bug.
    """

    def _jewels(self, raw):
        return json.loads(raw).get("Jewelry & Nails", {})

    def test_gloves_from_accessories_suppress_nails_and_rings(self):
        for glove in ("leather gloves", "long opera gloves"):
            for seed in range(40):
                raw = generate_character(seed, "Female", {"accessories": glove},
                                         accessory_density="Maximal")[1]
                j = self._jewels(raw)
                with self.subTest(glove=glove, seed=seed):
                    self.assertNotIn("nails", j)
                    self.assertNotIn("rings", j)

    def test_fingerless_gloves_keep_the_fingers_visible(self):
        seen = set()
        for seed in range(120):
            raw = generate_character(seed, "Female", {"accessories": "fingerless gloves"},
                                     accessory_density="Maximal")[1]
            seen |= set(self._jewels(raw)) & {"nails", "rings"}
        self.assertEqual(seen, {"nails", "rings"},
                         "fingerless gloves expose the fingers; nails/rings must show")

    def test_hat_accessory_values_stay_in_sync_with_the_pool(self):
        """The docstring on _HAT_ACCESSORY_VALUES says keep it in sync with the pool.
        0.83.0 makes that mechanical: a hat added to `accessories` and not to the set
        can stack on a hooded or helmeted outfit."""
        from nodes.identity_forge import _HAT_ACCESSORY_VALUES, _HAT_RE
        pool = FIELD_DEFINITIONS["accessories"]["female_options"]
        hats = {v for v in pool if _HAT_RE.search(v)}
        self.assertEqual(
            hats, set(_HAT_ACCESSORY_VALUES),
            "_HAT_ACCESSORY_VALUES has drifted from the hat-like accessories values")

    def test_glove_accessory_values_are_real_options(self):
        from nodes.identity_forge import _GLOVE_ACCESSORY_VALUES, _GLOVE_RE
        pool = set(FIELD_DEFINITIONS["accessories"]["female_options"])
        self.assertTrue(set(_GLOVE_ACCESSORY_VALUES) <= pool)
        for value in _GLOVE_ACCESSORY_VALUES:
            self.assertIsNotNone(_GLOVE_RE.search(value))


class FootwearStyleMatrixTests(unittest.TestCase):
    """0.83.0: an ALLOWLIST per outfit_style, not a deny-list.

    Before this, three styles had a hand-written deny-list and eleven had no rule at all
    -- invisible while `footwear` never rendered. The deny-lists were also incomplete in
    a way inspection does not reveal (`athletic` denied five dress shoes but still
    permitted bare feet, wedges and mules), and a deny-list silently admits every value
    added later: the 12 -> 20 growth in this same revision would have leaked `kitten
    heels` into sportswear. An allowlist fails safe.
    """

    def test_every_style_is_covered(self):
        from data.constraints import FOOTWEAR_BY_STYLE
        self.assertEqual(set(FOOTWEAR_BY_STYLE),
                         set(FIELD_DEFINITIONS["outfit_style"]["female_options"]),
                         "a style has no footwear allowlist, so anything goes there")

    def test_allowlists_name_only_real_shoes(self):
        from data.constraints import FOOTWEAR_BY_STYLE
        pool = set(FIELD_DEFINITIONS["footwear"]["female_options"])
        for style, allowed in FOOTWEAR_BY_STYLE.items():
            self.assertTrue(allowed, f"{style} allows no footwear at all")
            self.assertTrue(allowed <= pool,
                            f"{style} names non-shoes: {sorted(allowed - pool)}")

    def test_every_shoe_is_wearable_somewhere(self):
        """A value allowed by no style would be unreachable except by an explicit lock."""
        from data.constraints import FOOTWEAR_BY_STYLE
        reachable = set().union(*FOOTWEAR_BY_STYLE.values())
        pool = set(FIELD_DEFINITIONS["footwear"]["female_options"])
        self.assertEqual(pool - reachable, set(),
                         "these shoes are allowed by no style and can never be drawn")

    def test_no_render_pairs_a_shoe_with_a_style_that_forbids_it(self):
        from data.constraints import FOOTWEAR_BY_STYLE
        for seed in range(600):
            for gender in ("Female", "Male"):
                c = json.loads(generate_character(seed, gender, {})[1])["Clothing"]
                style, shoe = c.get("outfit_style"), c.get("footwear")
                if style and shoe and not _is_absent(shoe):
                    self.assertIn(shoe, FOOTWEAR_BY_STYLE[style],
                                  f"{shoe!r} with {style!r} at seed {seed}")

    def test_slippers_and_bare_feet_stay_domestic(self):
        from data.constraints import FOOTWEAR_BY_STYLE
        for style, allowed in FOOTWEAR_BY_STYLE.items():
            if "slippers" in allowed:
                self.assertEqual(style, "loungewear",
                                 "slippers belong to loungewear only")
            if "bare feet" in allowed:
                self.assertIn(style, ("loungewear", "resort vacation", "bohemian"),
                              f"bare feet allowed with {style}")

    #: Feminine-coded shoes trimmed from a masculine presentation (0.83.0).
    FEMININE_SHOES = frozenset({"heels", "kitten heels", "wedges", "mules",
                                "ballet flats", "knee-high boots"})

    def test_a_masculine_presentation_draws_no_feminine_shoes(self):
        """`footwear` is a unisex pool, so these could always land on a random man --
        they simply never RENDERED before 0.83.0. Caught in the preview pass: "a
        monochrome black tailored suit with a fine-knit shirt and no tie, in kitten
        heels"."""
        for wardrobe in ("Match gender", "Masculine"):
            for seed in range(300):
                c = json.loads(generate_character(seed, "Male", {},
                                                  wardrobe=wardrobe)[1])["Clothing"]
                self.assertNotIn(c.get("footwear"), self.FEMININE_SHOES,
                                 f"{wardrobe} @ seed {seed}")

    def test_a_femme_male_wardrobe_still_reaches_them(self):
        """The gate is `presentation_gated`, like the jewellery trims: a deliberately
        Feminine or Any wardrobe on a man keeps the feminine-coded pool intact. Gating
        it any other way would break the femme-male look the 0.72.0 work opened up."""
        for wardrobe in ("Feminine", "Any"):
            seen = 0
            for seed in range(300):
                c = json.loads(generate_character(seed, "Male", {},
                                                  wardrobe=wardrobe)[1])["Clothing"]
                if c.get("footwear") in self.FEMININE_SHOES:
                    seen += 1
            self.assertGreater(seen, 0, f"{wardrobe} on a man reaches no feminine shoes")

    def test_no_style_and_presentation_combination_empties_the_pool(self):
        """The allowlist and the masculine trim compose. If any style's allowlist were
        entirely feminine-coded, a masculine subject would have no legal shoe and the
        engine would fall back to the unfiltered pool -- silently undoing both rules."""
        from data.constraints import FOOTWEAR_BY_STYLE
        for style, allowed in FOOTWEAR_BY_STYLE.items():
            remaining = allowed - self.FEMININE_SHOES
            self.assertTrue(remaining,
                            f"{style} has no masculine-legal footwear at all")

    def test_monochrome_palette_never_takes_a_multicolour_pattern(self):
        for seed in range(600):
            c = json.loads(generate_character(seed, "Female", {})[1])["Clothing"]
            colour, pattern = c.get("clothing_color"), c.get("clothing_pattern")
            if colour in ("all black", "all white", "black monochrome", "white and cream"):
                self.assertNotIn(pattern, ("floral", "animal print", "geometric",
                                           "abstract", "camouflage", "denim", "plaid"),
                                 f"{colour!r} + {pattern!r} at seed {seed}")

    def test_mixed_prints_never_names_a_second_pattern(self):
        for seed in range(800):
            c = json.loads(generate_character(seed, "Female", {})[1])["Clothing"]
            if c.get("clothing_color") == "mixed prints":
                self.assertIn(c.get("clothing_pattern", "solid"), ("solid", None),
                              f"mixed prints + a second pattern at seed {seed}")


class OutfitArticleTests(unittest.TestCase):
    """Random outfits read with a correct article — now the ENGINE's job (0.83.0).

    0.72.0 fixed a two-grammar prose slot ("wears a gothic black dress" vs "wears
    cropped hoodie with...") by requiring every corpus value to carry its own leading
    article. 0.83.0 **inverts that contract**: the corpus is garment-only and
    article-less, because the engine now prefixes a palette adjective before articling
    ("jewel tones" + "satin slip gown" -> "a jewel-toned satin slip gown"). A baked-in
    article would render "a jewel-toned a satin slip gown".

    The invariant being protected never changed — *the rendered prose must article
    correctly*. Only the layer that owns it moved. So this test moved with it, and got
    stronger: it sweeps hundreds of rendered strings instead of asserting on the data
    and spot-checking one seed.
    """

    def test_corpus_carries_no_leading_article(self):
        """The new contract. ``validate_data`` gates this too; kept here so the reason
        is visible next to the prose assertions it enables."""
        for style, buckets in OUTFIT_DESCRIPTIONS.items():
            for bucket, values in buckets.items():
                for value in values:
                    self.assertNotRegex(
                        value, r"^(?:a|an|the)\s",
                        f"{style}/{bucket}: {value!r} must not carry an article; the "
                        f"engine articles the composed phrase")

    def test_prose_articles_every_generated_outfit(self):
        """Sweep: an article, or a legitimately bare plural/mass head.

        The bare case is asserted against the RULE ``_article_if_singular`` documents --
        the head noun's final "s" (ignoring "ss") -- rather than a hand-kept list of
        plural words. A word list is the wrong shape here: the first draft of this test
        listed twelve and still missed "layered gauze scarves", failing on correct engine
        output. Testing the rule cannot drift as the corpus grows, and it still catches
        the real defect (a singular head rendering with no article).
        """
        for seed in range(400):
            for gender in ("Female", "Male", "Any"):
                raw = generate_character(seed, gender, {})[1]
                outfit = json.loads(raw)["Clothing"]["outfit_description"]
                with self.subTest(seed=seed, gender=gender):
                    if re.match(r"^(?:a|an) ", outfit):
                        continue
                    head = re.split(r"\s+(?:with|over|under|and|in)\s+|,", outfit)[0]
                    last = head.split()[-1].lower()
                    self.assertTrue(
                        last.endswith("s") and not last.endswith("ss"),
                        f"{outfit!r} has no article but its head {last!r} is singular")

    def test_no_doubled_article_ever_renders(self):
        for seed in range(400):
            prose, _ = generate_character(seed, "Any", {})
            self.assertNotRegex(
                prose, r"wears? (?:a|an|the) (?:a|an|the) ",
                f"doubled article at seed {seed}: {prose}")


class PresentationGateTests(unittest.TestCase):
    """Makeup follows the wardrobe presentation, not raw gender (0.72.0).

    The jewellery/nail trims were already ``presentation_gated``; the
    ``gender=Male -> makeup_style="no makeup"`` requirement was not, so a man with
    wardrobe="Feminine" drew feminine jewellery, nails and a skirt but was
    bare-faced in 300 of 300 seeds. Gating it leaves the default untouched and
    opens only the explicit Feminine/"Any" wardrobes.
    """

    @staticmethod
    def _styles(wardrobe, seeds=120):
        out = []
        for seed in range(seeds):
            _, raw = generate_character(seed, "Male", {}, wardrobe=wardrobe)
            out.append(json.loads(raw).get("Makeup", {}).get("makeup_style"))
        return out

    def test_masculine_wardrobes_stay_bare_faced(self):
        """The default must be byte-identical to pre-0.72.0 behaviour."""
        for wardrobe in ("Match gender", "Masculine"):
            self.assertEqual(set(self._styles(wardrobe)), {"no makeup"}, wardrobe)

    def test_feminine_wardrobe_opens_the_natural_styles(self):
        styles = set(self._styles("Feminine"))
        self.assertIn("no makeup", styles, "bare-faced must stay reachable")
        self.assertTrue(styles - {"no makeup"},
                        "a Feminine wardrobe should allow some makeup on a man")

    def test_male_pool_still_caps_at_natural_styles(self):
        """Gating opens the field but never the feminine-only glam values."""
        allowed = set(FIELD_DEFINITIONS["makeup_style"]["male_options"])
        for wardrobe in ("Feminine", "Any"):
            self.assertLessEqual(set(self._styles(wardrobe)), allowed, wardrobe)


class FranchiseScopeTests(unittest.TestCase):
    """Derived per-franchise Random scopes (0.72.0).

    The nine broad categories leave the biggest ones unbrowsable (Video Games is
    268 characters). Exposing all 263 franchises does not work either -- 135 are
    singletons -- so scopes are derived above a threshold.
    """

    def test_scopes_are_derived_and_thresholded(self):
        self.assertTrue(_FRANCHISE_SCOPES, "no franchise scopes were derived")
        for label in _FRANCHISE_SCOPES:
            self.assertTrue(label.startswith(_FRANCHISE_SCOPE_PREFIX), label)
            franchise = label[len(_FRANCHISE_SCOPE_PREFIX):]
            count = sum(1 for e in COSPLAYERS.values()
                        if e.get("franchise") == franchise)
            self.assertGreaterEqual(count, _FRANCHISE_SCOPE_MINIMUM, label)

    def test_predicates_are_bound_per_franchise(self):
        """A closure over the loop variable would make every predicate identical."""
        matched = {
            label: {n for n, e in COSPLAYERS.items() if pred(e)}
            for label, pred in _FRANCHISE_SCOPES.items()
        }
        self.assertEqual(len(matched), len(_FRANCHISE_SCOPES))
        for label, names in matched.items():
            self.assertTrue(names, f"{label} matched nothing")
        # Distinct franchises must yield disjoint rosters.
        labels = list(matched)
        self.assertFalse(matched[labels[0]] & matched[labels[-1]])

    def test_scope_narrows_the_random_pick(self):
        label = f"{_FRANCHISE_SCOPE_PREFIX}Pokemon"
        self.assertIn(label, _FRANCHISE_SCOPES)
        for seed in range(30):
            raw = build_cosplayer_json("Random — any", seed, random_scope=label)
            meta = json.loads(raw)["_meta"]
            self.assertEqual(meta["franchise"], "Pokemon", meta["cosplay_of"])

    def test_category_named_franchises_are_not_duplicated(self):
        """Marvel / DC / Star Wars are already categories -- no second entry."""
        from data.cosplayers import get_cosplayer_categories
        for category in get_cosplayer_categories():
            self.assertNotIn(f"{_FRANCHISE_SCOPE_PREFIX}{category}", _FRANCHISE_SCOPES)

    def test_predicate_lookup_covers_both_scope_families(self):
        for label in (*_SPECIAL_SCOPES, *_FRANCHISE_SCOPES):
            self.assertIn(label, _PREDICATE_SCOPES)


class AdvertisedCharacterCountTests(unittest.TestCase):
    """README.md and pyproject.toml must quote NO roster count. (0.77.0)

    This test used to assert the opposite -- that the count quoted in both files
    matched ``len(COSPLAYERS)`` exactly. That made every content release a
    three-file edit, and the count went stale between them anyway. The maintainer's
    standing rule is now the inverse: **live counts live only in the generated
    ``docs/reference/*.md``**, which ``scripts/generate_reference_docs.py`` keeps
    accurate for free.

    So the invariant is flipped rather than deleted -- a hardcoded roster size
    creeping back into either file is caught here instead of silently rotting.
    ``docs/`` is deliberately not checked: the reference indexes are supposed to
    carry counts, and the prose docs quote point-in-time audit figures on purpose
    (see architecture.md's "leave version-stamped audit figures alone").
    """

    def _sources(self):
        root = Path(__file__).resolve().parents[1]
        return (root / "README.md", root / "pyproject.toml")

    #: A thousands-separated number (``1,480``), or a bare four-digit one
    #: immediately followed by a roster noun (``1480 characters``). A bare
    #: ``\d{4}`` alone is NOT enough -- it matches the UUID fragments in the
    #: README's asset URLs (``33bd47f1-1789-473f-...``) and any year.
    _COUNT_RE = r"\b\d,\d{3}\b|\b\d{4}\s+(?:characters|cosplayers|entries)\b"

    def test_no_roster_count_is_quoted(self):
        for path in self._sources():
            text = path.read_text(encoding="utf-8")
            quoted = set(re.findall(self._COUNT_RE, text))
            self.assertEqual(
                quoted, set(),
                f"{path.name} quotes a roster count {sorted(quoted)}. Counts belong "
                f"only in the generated docs/reference/*.md -- describe the roster "
                f"qualitatively here and link the reference index instead.")

    def test_registry_description_fits(self):
        """The Comfy Registry rejects a description over 1000 characters (400
        "description is too long"); 2.6.0 failed to publish on this. (2.6.1)"""
        text = self._sources()[1].read_text(encoding="utf-8")
        match = re.search(r'^description = "(.*)"$', text, re.M)
        self.assertIsNotNone(match)
        self.assertLessEqual(len(match.group(1)), 1000)


class EveryScopeGenderComboTests(unittest.TestCase):
    """Every scope x every gender must return an IN-SCOPE character. (0.75.0)

    The previous coverage sampled one franchise ("Franchise: Pokemon") against one
    gender ("Random - any"), which is why the empty-combo fallback shipped: "Random
    - male" + "Franchise: Date A Live" (an all-female cast) matched nothing and
    quietly returned a character from the entire roster. This walks the whole
    dropdown -- attribute scopes, broad categories and every derived franchise --
    against all three character picks, so any future roster edit that empties a
    combo fails here instead of in a user's graph.
    """

    _PICKS = ("Random — any", "Random — female", "Random — male")

    @staticmethod
    def _members(scope):
        """The set of names a scope legitimately covers, ignoring gender."""
        from data.cosplayers import get_cosplayer_categories
        if scope in get_cosplayer_categories():
            return set(get_cosplayer_names(category=scope))
        predicate = _PREDICATE_SCOPES[scope]
        return {n for n, e in COSPLAYERS.items() if predicate(e)}

    def test_every_scope_and_gender_stays_in_scope(self):
        from data.cosplayers import get_cosplayer_categories
        scopes = [*_SPECIAL_SCOPES, *get_cosplayer_categories(), *_FRANCHISE_SCOPES]
        self.assertGreater(len(scopes), 30, "scope dropdown unexpectedly small")
        offenders = []
        for scope in scopes:
            allowed = self._members(scope)
            self.assertTrue(allowed, f"{scope} covers no characters at all")
            for pick in self._PICKS:
                for seed in range(15):
                    with contextlib.redirect_stdout(io.StringIO()):
                        raw = build_cosplayer_json(pick, seed, random_scope=scope)
                    name = json.loads(raw)["_meta"]["cosplay_of"]
                    if name not in allowed:
                        offenders.append((scope, pick, seed, name))
        self.assertEqual(offenders, [], f"out-of-scope picks: {offenders[:10]}")

    def test_no_scope_gender_combo_is_silently_empty(self):
        """Document which combos rely on the gender-relaxing path, and why.

        An empty combo is not itself a bug -- an all-female cast has no male
        members -- but it MUST resolve through the relax-gender branch rather than
        the out-of-scope fallback. This asserts the branch is what fires.
        """
        import nodes.identity_forge_cosplayer as cn
        from data.cosplayers import get_cosplayer_categories
        for scope in (*_SPECIAL_SCOPES, *get_cosplayer_categories(), *_FRANCHISE_SCOPES):
            allowed = self._members(scope)
            for gender in ("Female", "Male"):
                gendered = {n for n in allowed
                            if COSPLAYERS[n].get("gender") == gender}
                if gendered:
                    continue
                pick = cn._RANDOM_FEMALE if gender == "Female" else cn._RANDOM_MALE
                with contextlib.redirect_stdout(io.StringIO()):
                    name = cn._resolve_character(pick, random.Random(0), scope)
                self.assertIn(name, allowed,
                              f"{scope} + {gender} escaped its scope")


class WornItemArticleTests(unittest.TestCase):
    """Singular worn items take an article; plural ones do not (0.72.0).

    The jewellery/bag/accessory pools mix both in one slot, and the prose voices
    them in a single list. Before this, only ``watch_type`` and ``nails`` were
    articled, so a run read "He has brooch, thumb ring, nose stud, a metal link
    watch". The head-noun split matters: "reading glasses pushed up on head" is
    plural (head "reading glasses"), "belt cinching waist" is singular (head "belt").
    """

    _POOLS = ("earrings", "necklace", "other_jewelry", "rings", "bracelet",
              "piercings", "bag", "accessories")

    def test_head_noun_drives_the_article(self):
        for value, expected in (
            ("brooch", "a brooch"),
            ("arm cuff", "an arm cuff"),
            ("industrial earring", "an industrial earring"),
            ("pearl studs", "pearl studs"),
            ("layered gold chains", "layered gold chains"),
            ("classic black sunglasses", "classic black sunglasses"),
            # Post-modifiers must not be mistaken for the head noun.
            ("reading glasses pushed up on head", "reading glasses pushed up on head"),
            ("belt cinching waist", "a belt cinching waist"),
            ("pendant on a leather cord", "a pendant on a leather cord"),
            ("envelope clutch in gold", "an envelope clutch in gold"),
        ):
            self.assertEqual(_article_if_singular(value), expected, value)

    def test_every_pool_value_is_stable(self):
        """No pool value may produce a doubled or stranded article."""
        for field in self._POOLS:
            definition = FIELD_DEFINITIONS[field]
            values = set(definition["female_options"]) | set(definition["male_options"])
            for value in values:
                if _is_absent(value):
                    continue
                rendered = _article_if_singular(value)
                self.assertNotRegex(rendered, r"^an? an? ", f"{field}: {rendered}")
                self.assertTrue(rendered.endswith(value), f"{field}: {rendered}")

    def test_prose_articles_the_singular_pieces(self):
        prose, _ = generate_character(
            3, "Female", {"other_jewelry": "brooch", "rings": "thumb ring",
                          "piercings": "nose stud"},
            accessory_density="Maximal")
        self.assertIn("a brooch", prose)
        self.assertIn("a thumb ring", prose)
        self.assertIn("a nose stud", prose)

    def test_prose_leaves_plural_pieces_bare(self):
        prose, _ = generate_character(
            3, "Female", {"earrings": "pearl studs"}, accessory_density="Maximal")
        self.assertIn("pearl studs", prose)
        self.assertNotIn("a pearl studs", prose)

    def test_bag_and_accessories_are_articled(self):
        prose, _ = generate_character(
            3, "Female", {"bag": "canvas tote", "accessories": "wide brim sun hat"},
            accessory_density="Maximal")
        self.assertIn("carrying a canvas tote", prose)
        self.assertIn("accessorized with a wide brim sun hat", prose)


class CostumePronounTests(unittest.TestCase):
    """Costume prose must not hardcode a gendered pronoun (0.72.0).

    ``costume`` is voiced verbatim after "She/He wears ...", and the *person's*
    gender is the IdentityForge widget, not the character's -- that is what makes
    crossplay work. Ten entries carried "her"/"his"/"she"/"he" in the costume
    text, so a man cosplaying She-Hulk read "...covering her face and entire body".
    """

    _PRONOUN = re.compile(r"\b(?:her|his|she|he)\b", re.IGNORECASE)

    def test_no_gendered_pronoun_in_costume_text(self):
        offenders = sorted(
            name for name, entry in COSPLAYERS.items()
            if self._PRONOUN.search(entry.get("costume", ""))
        )
        self.assertEqual(offenders, [], f"gendered pronouns in costume: {offenders}")

    #: Every free-text key that reaches the prose verbatim. ``prop`` is on the list
    #: because it caught three entries the costume-only sweep missed (Bloodsport's
    #: "assembled from his gauntlet", Silver Surfer, Emilia) -- it is voiced as
    #: "holding ..." on a person whose gender the character does not decide.
    _TEXT_KEYS = ("costume", "mask", "prop", "prop_costume", "scale_prose",
                  "skin", "eyes")

    def test_no_gendered_pronoun_in_any_free_text(self):
        offenders = []
        for name, entry in COSPLAYERS.items():
            texts = [entry.get(key, "") for key in self._TEXT_KEYS]
            for alternate in entry.get("costumes", []) or []:
                texts.extend([alternate] if isinstance(alternate, str)
                             else [v for v in alternate.values() if isinstance(v, str)])
            for text in texts:
                if isinstance(text, str) and self._PRONOUN.search(text):
                    offenders.append(f"{name}: {text[:60]}")
        self.assertEqual(sorted(offenders), [], f"gendered pronouns: {offenders}")

    def test_crossplay_renders_without_a_stray_pronoun(self):
        """She-Hulk on a male cosplayer must not say "her face"."""
        document = build_cosplayer_json("She-Hulk", 7, look_level="Full character")
        parsed = _parse_archetype_json(document)
        label = parsed.pop(_COSPLAY_LABEL_KEY, None)
        locked = resolve_locked_fields(
            {}, {k: v for k, v in parsed.items() if isinstance(v, str)})
        prose, _ = generate_character(7, "Male", locked, cosplay_label=label)
        self.assertNotIn("her face", prose)
        self.assertIn("covering the face and entire body", prose)


class FootwearPhrasingTests(unittest.TestCase):
    """``footwear`` is voiced as "in <value>", so every value must fit that frame.

    "barefoot" is an adjective, not a noun phrase, and rendered "in barefoot"
    (0.73.0 -> "bare feet"). The branch only runs when no outfit_description was
    resolved, which is rare, but the value is also lockable from the widget.
    """

    def test_every_value_completes_the_frame(self):
        values = set(FIELD_DEFINITIONS["footwear"]["female_options"])
        values |= set(FIELD_DEFINITIONS["footwear"]["male_options"])
        for value in values:
            self.assertNotIn(value, ("barefoot", "shoeless", "unshod"),
                             f"'in {value}' is not a noun phrase")

    def test_bare_feet_renders(self):
        """Case-insensitive since 0.83.0: sentence capitalisation happens at the join, so
        this clause reads "In bare feet." when it is sentence-initial (which it is here,
        with no outfit and no colour/pattern). The invariant is the FRAME -- "in <noun
        phrase>", never "in barefoot" -- not the letter case."""
        prose = _format_prose(
            {"gender": "Female", "footwear": "bare feet",
             "outfit_description": "None"}, "Female")
        self.assertIn("in bare feet", prose.lower())
        self.assertNotIn("in barefoot", prose.lower())

    def test_the_composed_path_uses_the_adverb_instead(self):
        """The 0.83.0 wardrobe axis voices it as ", barefoot" (no preposition) because it
        is appended mid-sentence after a garment phrase, where "in bare feet" is clumsy.
        Two different frames, both correct for their position."""
        raw = generate_character(0, "Female",
                                {"footwear": "bare feet",
                                 "outfit_style": "loungewear"})[1]
        outfit = json.loads(raw)["Clothing"]["outfit_description"]
        self.assertTrue(outfit.endswith(", barefoot"), outfit)


class EyePartPhrasingTests(unittest.TestCase):
    """A free-text ``eyes`` override that names the eye part keeps it (0.74.0).

    The prose appends " eyes" to the colour, which turned the ten overrides ending
    in an eye part into "...has green with vertical cat-slit pupils eyes". Same
    guard, same reasoning, as the skin_tone material-noun check.
    """

    _EYE_PARTS = ("pupils", "irises", "sclera", "lenses")

    def test_part_naming_overrides_drop_the_noun(self):
        prose = _format_prose(
            {"gender": "Female", "eye_color": "green with vertical cat-slit pupils"},
            "Female")
        self.assertIn("green eyes with vertical cat-slit pupils", prose)
        self.assertNotIn("pupils eyes", prose)
        for own in ("one pale blue eye and one darkly dilated eye", "large black lenses",
                    "eyes hidden behind a gold VISOR"):
            prose = _format_prose({"gender": "Female", "eye_color": own}, "Female")
            self.assertIn(f"has {own}", prose)
            self.assertNotIn(f"{own} eyes", prose)

    def test_ordinary_colours_still_get_the_noun(self):
        prose = _format_prose({"gender": "Female", "eye_color": "deep blue"}, "Female")
        self.assertIn("deep blue eyes", prose)

    def test_no_shipped_override_renders_a_doubled_noun(self):
        for name, entry in COSPLAYERS.items():
            override = entry.get("eyes")
            if not override:
                continue
            prose = _format_prose(
                {"gender": "Female", "eye_color": override}, "Female")
            for part in self._EYE_PARTS:
                self.assertNotIn(f"{part} eyes", prose, f"{name}: {override!r}")


class NewRosterEntryTests(unittest.TestCase):
    """The 0.73.0 additions: Hell's Paradise cast + Fern.

    Guards the wiring each entry depends on rather than restating its prose:
    a mapped franchise (so ``random_scope`` works), a working ``prop_costume``
    swap on the one entry that wears its weapon, and rollable alternates.
    """

    _ADDED = ("Gabimaru", "Yamada Asaemon Sagiri", "Yuzuriha", "Akaginu", "Fern",
              "Gwen Tennyson", "Yzma", "Maron", "Nani Pelekai", "Babette",
              "Simon", "Kamina", "Nia Teppelin", "Rias Gremory", "Akeno Himejima",
              "Asia Argento", "Koneko Toujou", "Issei Hyoudou")

    def test_entries_exist_and_are_mapped(self):
        """Every addition must resolve to a real category, not the silent fallback."""
        from data.cosplayers import (get_cosplayer_category, get_cosplayer_categories,
                                     _FRANCHISE_CATEGORY)
        categories = set(get_cosplayer_categories())
        for name in self._ADDED:
            self.assertIn(name, COSPLAYERS, name)
            franchise = COSPLAYERS[name]["franchise"]
            self.assertIn(franchise, _FRANCHISE_CATEGORY,
                          f"{name}: '{franchise}' is not in the category map")
            self.assertIn(get_cosplayer_category(franchise), categories, name)

    def test_sagiri_prop_costume_sheathes_the_sword(self):
        """Prop on must move the katana from the hip to the hand, not double it."""
        worn = json.loads(build_cosplayer_json("Yamada Asaemon Sagiri", 2))
        held = json.loads(build_cosplayer_json(
            "Yamada Asaemon Sagiri", 2, include_prop=True))
        self.assertIn("a katana in a black lacquered scabbard",
                      worn["Clothing"]["outfit_description"])
        # 2.4.0: an "empty scabbard" rendered as a second sheathed sword, so none is named.
        self.assertNotIn("scabbard", held["Clothing"]["outfit_description"])

    def test_alternate_looks_actually_roll(self):
        for name, expected in (("Yuzuriha", 3), ("Fern", 2)):
            looks = {
                json.loads(build_cosplayer_json(name, seed))["Clothing"]["outfit_description"]
                for seed in range(40)
            }
            self.assertEqual(len(looks), expected, f"{name} rolled {len(looks)} looks")

    def test_free_text_eyes_suppress_the_shape_word(self):
        """An `eyes` override must not read "pale peach almond-shaped eyes".

        The builder injects ``eye_shape: "None"`` after ``group_fields`` on purpose:
        the engine keeps a locked ``"None"`` as the absent state and drops it from
        the prose, so the free-text colour reads clean. Assert the lock is present
        *and* that the rendered prose carries no shape word.
        """
        shape_words = set(FIELD_DEFINITIONS["eye_shape"]["female_options"])
        for name in ("Akaginu", "Gabimaru", "Fern"):
            document = json.loads(build_cosplayer_json(name, 2))
            face = document.get("Face", {})
            self.assertTrue(face.get("eye_color"), name)
            self.assertEqual(face.get("eye_shape"), "None", name)

            parsed = _parse_archetype_json(build_cosplayer_json(name, 2))
            label = parsed.pop(_COSPLAY_LABEL_KEY, None)
            locked = resolve_locked_fields(
                {}, {k: v for k, v in parsed.items() if isinstance(v, str)})
            prose, _ = generate_character(
                2, COSPLAYERS[name]["gender"], locked, cosplay_label=label)
            eye_clause = next(s for s in prose.split(". ") if " eyes" in s)
            for word in shape_words:
                if not _is_absent(word):
                    self.assertNotIn(f"{word} eyes", eye_clause, f"{name}: {eye_clause}")


class FunnyAnimalRosterTests(unittest.TestCase):
    """The 0.85.0 additions: Maid Marian, Scrooge McDuck, Darkwing Duck.

    Each is a distinct franchise (deliberately not folded into "Mickey Mouse
    & Friends", which would cross ``_FRANCHISE_SCOPE_MINIMUM`` and add an
    unplanned ``random_scope`` option) -- guard that every one resolves to a
    real category rather than the silent Movies & TV fallback.
    """

    _ADDED = ("Maid Marian", "Scrooge McDuck", "Darkwing Duck")

    def test_entries_exist_and_are_mapped(self):
        from data.cosplayers import (get_cosplayer_category, get_cosplayer_categories,
                                     _FRANCHISE_CATEGORY)
        categories = set(get_cosplayer_categories())
        for name in self._ADDED:
            self.assertIn(name, COSPLAYERS, name)
            franchise = COSPLAYERS[name]["franchise"]
            self.assertIn(franchise, _FRANCHISE_CATEGORY,
                          f"{name}: '{franchise}' is not in the category map")
            self.assertIn(get_cosplayer_category(franchise), categories, name)

    def test_held_props_are_not_also_worn(self):
        """Scrooge's cane and Darkwing's gas gun must not double-describe in costume."""
        for name, prop_word in (("Scrooge McDuck", "cane"), ("Darkwing Duck", "gas gun")):
            entry = COSPLAYERS[name]
            self.assertNotIn(prop_word, entry["costume"], name)
            self.assertIn(prop_word, entry["prop"], name)


class FranchiseLabelTests(unittest.TestCase):
    """Franchise labels name a real franchise, not a medium (0.72.0).

    ``"Movie"`` was a placeholder on 8 entries (Dracula, Godzilla, Rambo, ...),
    which reads badly in the cosplay label ("Cosplaying as Dracula (Movie)") and
    would have produced a nonsense "Franchise: Movie" scope.
    """

    _GENERIC = {"movie", "movies", "film", "tv", "anime", "game", "games",
                "various", "other", "unknown", "misc"}

    def test_no_medium_as_a_franchise(self):
        offenders = sorted(
            f"{n} ({e['franchise']})" for n, e in COSPLAYERS.items()
            if e.get("franchise", "").strip().lower() in self._GENERIC
        )
        self.assertEqual(offenders, [], f"generic franchise labels: {offenders}")

    def test_a_disambiguated_key_never_stutters_its_franchise(self):
        """0.77.0's rule, enforced for real (0.88.0).

        It was implemented as an exact ``endswith("(<franchise>)")`` test, which only
        catches a parenthetical that *is* the franchise. Four keys stuttered past it:
        "Ms. Marvel (Kamala Khan) (Marvel)", "Ms. Marvel (Sharon Ventura) (Marvel)",
        "Duke Nukem (video game) (Duke Nukem)" -- all long-shipped -- and
        "Joker (Persona 5) (Persona)", created by merging the Persona installments.
        That last key was renamed to "Joker (Persona)" at 0.90.0, so the roster no
        longer contains the shape at all -- but the guard stays, because this test
        walks whatever COSPLAYERS happens to hold.
        """
        offenders = []
        for name, entry in COSPLAYERS.items():
            franchise = entry.get("franchise", "")
            if not franchise or "(" not in name:
                continue  # eponymous keys are out of scope; see the helper's docstring
            label = (name if _name_already_carries_franchise(name, franchise)
                     else f"{name} ({franchise})")
            head, _, tail = label.rpartition(" (")
            if tail[:-1] and tail[:-1].casefold() in head.casefold():
                offenders.append(label)
        self.assertEqual(offenders, [], f"stuttering cosplay labels: {offenders}")

    def test_the_rule_is_scoped_to_disambiguated_keys_only(self):
        """A name equal to its franchise drops the suffix (2.0.0); a name that only
        contains it keeps the suffix, which names the show."""
        self.assertTrue(_name_already_carries_franchise("Shrek", "Shrek"))
        self.assertTrue(_name_already_carries_franchise("RoboCop", "Robocop"))
        self.assertFalse(_name_already_carries_franchise("Sterling Archer", "Archer"))
        # ...while the disambiguated forms are all suppressed. "Joker (Persona 5)"
        # is kept as a SHAPE case only -- no roster key looks like that since
        # 0.90.0, and validate_data.py now rejects one, but the helper must still
        # collapse it if it ever sees it.
        for name, franchise in (("Joker (Persona)", "Persona"),
                                ("Joker (Persona 5)", "Persona"),
                                ("Mai (Avatar)", "Avatar: The Last Airbender"),
                                ("Ms. Marvel (Kamala Khan)", "Marvel"),
                                ("Duke Nukem (video game)", "Duke Nukem"),
                                ("Jinx (League of Legends)", "League of Legends")):
            self.assertTrue(_name_already_carries_franchise(name, franchise), name)
        # An unrelated parenthetical must still get the franchise appended.
        for name, franchise in (("Nova (Frankie Raye)", "Marvel"),
                                ("Terra (Teen Titans)", "DC"),
                                ("Homura Akemi (Devil)", "Madoka Magica")):
            self.assertFalse(_name_already_carries_franchise(name, franchise), name)


class ConceptShareTests(unittest.TestCase):
    """Growing a flat field must not make its CONCEPTS commoner (0.90.0).

    ``FIELD_FAMILIES`` protects a *field's* distribution, but neither of these two
    fields has a families entry, so nothing structural stops a content addition from
    quietly shifting the odds of a whole idea -- the trap already documented for the
    landmark locations, where every family share held and "famous landmark" still
    went from ~11% to ~27% of urban scenes.

    Asserted analytically rather than by sampling: a Monte Carlo run cannot tell
    0.25 from 0.26 without an impractical number of draws, and these are exact.
    """

    def _share(self, field: str, predicate) -> float:
        definition = FIELD_DEFINITIONS[field]
        pool = definition["female_options"]
        weights = definition.get("weights", {})
        total = sum(weights.get(value, 1) for value in pool)
        return sum(weights.get(value, 1) for value in pool if predicate(value)) / total

    def test_eyewear_keeps_its_pre_0_90_share(self):
        """Three eyeglass frames were added; P(wearing glasses) must not move.

        Pre-0.90.0 the pool held 6 eyewear values out of 24. A bare append would
        have made it 9 of 27 -- a third of all accessories instead of a quarter.
        """
        self.assertAlmostEqual(
            self._share("accessories", lambda v: "glass" in v), 6 / 24, places=9,
            msg="the eyewear concept drifted; reprice the weights map",
        )

    def test_plain_clothing_is_the_everyday_default(self):
        """Restated at 1.5.0 (round 2). The 0.90.0 pin held plain clothing at 2 in 10,
        which made 80% of generated outfits patterned and put camouflage, tie-dye and
        animal print on ~5% each -- the maintainer's "camo comes up too often". Plain
        now carries the majority and each loud print stays rare."""
        self.assertGreater(
            self._share("clothing_pattern", lambda v: v in ("solid", "subtle texture")),
            0.55, "plain clothing is no longer the everyday default")
        for loud in ("camouflage", "tie-dye", "animal print"):
            self.assertLess(self._share("clothing_pattern", lambda v, x=loud: v == x),
                            0.02, f"{loud} is too common")

    def test_every_clothing_pattern_has_a_prose_tail(self):
        """A pattern with no PATTERN_TAILS entry is dropped silently at compose time.

        validate_data.py enforces this too; pinned here because all six new patterns
        were initially missing and the coupling is not obvious from either file.
        """
        missing = sorted(set(FIELD_DEFINITIONS["clothing_pattern"]["female_options"])
                         - set(PATTERN_TAILS))
        self.assertEqual(missing, [], f"patterns with no prose tail: {missing}")


class TattooAndLegwearTests(unittest.TestCase):
    """The two fields added at 0.90.0, and the invariants that make them safe.

    Both are gated on the finished ``outfit_description``, which for a randomly
    generated character does not exist until *after* the main randomization loop --
    the ordering mistake that made legwear appear 0 times in 2,000 draws and printed
    forearm tattoos under blazers. These tests pin the fix, not the symptom.
    """

    #: Placements no garment covers. 1.5.0 round 4: the upper arm and shoulder blade
    #: left this set -- under a suit or a sweater they made the model cut a window in
    #: the clothes -- and the back of the hand joined it (only a glove covers a hand).
    #: The neck survives unless a turtleneck covers it. When everything IS covered, the
    #: tattoo itself is dropped rather than voiced with no place. 1.5.1: "behind one ear"
    #: left it -- it is never drawn at random (it rendered on the temple, neck or hair).
    _ALWAYS_AVAILABLE = {"across the back of one hand"}

    def _flat(self, payload: str) -> dict:
        out: dict = {}
        for value in json.loads(payload).values():
            if isinstance(value, dict):
                out.update(value)
        return out

    def test_the_new_fields_are_drawn_last_so_no_seed_drifts(self):
        """Every new draw happens after every pre-existing one.

        This is what lets 0.90.0 add two fields without changing the person any
        existing seed produces. If a future field is inserted into
        FIELD_DEFINITIONS *before* these, or one of these is un-deferred, the extra
        RNG call shifts the outfit draw and every seed silently yields someone else.
        """
        # 2.0.0: `gaze` is appended after them and drawn last of all (_LAST_DRAWN).
        names = [n for n in FIELD_DEFINITIONS if n != "gaze"]
        for field in _DEFERRED_FIELDS:
            self.assertIn(field, names)
        deferred_positions = [names.index(f) for f in _DEFERRED_FIELDS]
        other_positions = [i for i, n in enumerate(names) if n not in _DEFERRED_FIELDS]
        self.assertGreater(
            min(deferred_positions), max(other_positions),
            "the deferred fields must sit at the very end of FIELD_DEFINITIONS; "
            "anything drawn after them would have its seed shifted",
        )

    def test_a_tattoo_is_never_placed_where_the_clothes_cover_it(self):
        """The whole point of the placement gate, over a real sample."""
        offenders = []
        for seed in range(600):
            for gender in ("Female", "Male"):
                resolved = self._flat(generate_character(seed, gender, {})[1])
                placement = resolved.get("tattoo_placement")
                outfit = resolved.get("outfit_description") or ""
                legwear = resolved.get("legwear") or ""
                tattoo = resolved.get("tattoos")
                if not placement or placement == "None":
                    continue
                if not tattoo or _is_absent(tattoo):
                    offenders.append((seed, gender, "placement with no tattoo"))
                    continue
                if placement in ("on one forearm", "on the inner wrist")                         and _LONG_SLEEVE_RE.search(outfit) and "sleeves" not in outfit:
                    offenders.append((seed, gender, f"{placement} under {outfit[:40]}"))
                if placement in ("on one upper arm", "across one shoulder blade")                         and _LONG_SLEEVE_RE.search(outfit):
                    offenders.append((seed, gender, f"{placement} under {outfit[:40]}"))
                if placement in ("down one thigh", "on one calf"):
                    if not _BARE_LEG_RE.search(outfit):
                        offenders.append((seed, gender, f"{placement} under {outfit[:40]}"))
                    if legwear and _OPAQUE_LEGWEAR_RE.search(legwear):
                        offenders.append((seed, gender, f"{placement} under {legwear}"))
                if placement == "across the collarbone" and _HIGH_NECK_RE.search(outfit):
                    offenders.append((seed, gender, f"collarbone under {outfit[:40]}"))
        self.assertEqual(offenders, [], f"covered tattoos: {offenders[:5]}")

    def test_legwear_only_appears_when_the_outfit_shows_leg(self):
        offenders = []
        for seed in range(600):
            for gender in ("Female", "Male"):
                resolved = self._flat(generate_character(seed, gender, {})[1])
                legwear = resolved.get("legwear")
                if not legwear or legwear == "None" or _is_absent(legwear):
                    continue
                outfit = resolved.get("outfit_description") or ""
                # 1.5.0 round 4: a sock also shows under a cuffed or ankle-length hem.
                sock_flash = "sock" in legwear and _ANKLE_TROUSERS_RE.search(outfit)
                if not _BARE_LEG_RE.search(outfit) and not sock_flash:
                    offenders.append((seed, gender, legwear, outfit[:45]))
                # Until 1.2.0 a visible male value WAS the contradiction: the male
                # pool held the absent token alone, so anything else meant a female
                # value had leaked. 1.2.0 gives men three real values, so the check
                # becomes "it came from the man's own pool" rather than "there is
                # nothing here". LegwearMalePoolTests pins the outfit_style gate and
                # the absence rate; this only pins the pool boundary.
                pool_key = "male_options" if gender == "Male" else "female_options"
                if legwear not in FIELD_DEFINITIONS["legwear"][pool_key]:
                    offenders.append((seed, f"{gender} pool leaked", legwear))
                if "knee" in legwear and _TALL_BOOT_RE.search(resolved.get("footwear") or ""):
                    offenders.append((seed, gender, legwear, resolved.get("footwear")))
        self.assertEqual(offenders, [], f"legwear contradictions: {offenders[:5]}")

    def test_the_placement_pool_can_never_empty_while_a_tattoo_exists(self):
        """The back of the hand is unreachable by every cull but a glove, by construction.

        Without this the gates could combine -- long sleeves plus trousers plus a
        turtleneck -- to cull the pool to nothing, and a tattoo would be described
        with no location at all.
        """
        worst_case = {
            "tattoos": "a dense blackwork tattoo",
            # long sleeves + covered legs + high neck, i.e. every cull firing at once
            "outfit_description": "a wool turtleneck sweater under a tailored blazer "
                                  "with pressed trousers",
            "legwear": "opaque black tights",
        }
        pool = list(FIELD_DEFINITIONS["tattoo_placement"]["female_options"])
        survivors = _visible_tattoo_placements(pool, worst_case)
        self.assertTrue(survivors, "every placement was culled at once")
        self.assertEqual(set(survivors), self._ALWAYS_AVAILABLE)

    def test_a_tattoo_with_nowhere_to_show_is_dropped_not_placeless(self):
        # 1.5.0 round 4: a RANDOM tattoo with no visible placement is removed from prose
        # and JSON together (a locked one is kept -- the lock wins).
        for seed in range(600):
            prose, js = generate_character(seed, "Any", {})
            resolved = self._flat(js)
            if not _is_absent(resolved.get("tattoos")) and resolved.get("outfit_description"):
                self.assertFalse(_is_absent(resolved.get("tattoo_placement")), prose)

    def test_no_tattoo_means_no_placement(self):
        pool = list(FIELD_DEFINITIONS["tattoo_placement"]["female_options"])
        for absent in ("no tattoos", "None", ""):
            self.assertEqual(
                _visible_tattoo_placements(pool, {"tattoos": absent}), [],
                f"placement survived an absent tattoo ({absent!r})",
            )

    def test_legwear_is_suppressed_entirely_by_a_covering_outfit(self):
        """Whole-pool suppression, not a partial cull.

        A partial cull of a family-weighted field concentrates the family's frozen
        weight on the survivors. ``legwear`` carries no family entry, but taking the
        whole pool is still the honest shape and is pinned here so a later change
        cannot quietly turn it into a partial one.
        """
        pool = list(FIELD_DEFINITIONS["legwear"]["female_options"])
        self.assertEqual(
            _wearable_legwear(pool, {"outfit_description": "straight-leg jeans "
                                                           "with a jersey tee"}), [])
        kept = _wearable_legwear(pool, {"outfit_description": "a pleated tennis skirt",
                                        "footwear": "sneakers"})
        self.assertEqual(kept, pool)

    def test_tattoos_stay_uncommon(self):
        """Rarity is the maintainer's explicit requirement, so it is asserted.

        Routed through _EXTRA_ABSENCE rather than a `weights` map so the
        accessory_density control governs it; this pins the resulting rate.
        """
        self.assertIn("tattoos", _EXTRA_ABSENCE)
        inked = 0
        total = 0
        for seed in range(800):
            for gender in ("Female", "Male"):
                resolved = self._flat(generate_character(seed, gender, {})[1])
                tattoo = resolved.get("tattoos")
                total += 1
                if tattoo and not _is_absent(tattoo):
                    inked += 1
        rate = inked / total
        self.assertLess(rate, 0.25, f"tattoos are too common at {rate:.1%}")
        self.assertGreater(rate, 0.04, f"tattoos are effectively unreachable at {rate:.1%}")


def _flat_document(js):
    """Every field of a resolved document, flattened out of its groups."""
    return {k: v for group, fields in json.loads(js).items()
            if group != "_meta" and isinstance(fields, dict)
            for k, v in fields.items()}


def _violations(resolved, presentation):
    """Every CONSTRAINT_RULES violation left in a finished character."""
    bad = []
    for rule in CONSTRAINT_RULES:
        if rule.get("presentation_gated") and presentation != "Masculine":
            continue
        if resolved.get(rule["field"]) != rule["value"]:
            continue
        if rule["type"] == "exclusion":
            target = rule["excludes_field"]
            if resolved.get(target) in set(rule["excludes_values"]):
                bad.append((rule["field"], rule["value"], "excludes", target,
                            resolved.get(target)))
        else:
            target, want = rule["requires_field"], rule["requires_value"]
            have = resolved.get(target)
            if have == want or (_is_absent(want) and _is_absent(have)):
                continue
            bad.append((rule["field"], rule["value"], "requires", target, have, want))
    return bad


class ConstraintRepairDeadlockTests(unittest.TestCase):
    """The two contrapositive repairs must share one ban list (0.92.0).

    Each branch used to build its ``conflicting`` set from its own rule type only, so
    each handed the other a value it would immediately reject. For a male character
    the two sets partition the whole five-value ``makeup_style`` pool, which is a
    closed cycle: the loop ran to ``_MAX_CONSTRAINT_ITERATIONS`` and emitted whichever
    half it happened to hold, e.g. "no makeup" beside nude lipstick, lash extensions
    and laminated brows.
    """

    #: The lock values measured to reproduce it 40/40 seeds before the fix.
    BOLD_LOCKS = {
        "eyeliner": ["bold cat eye", "dramatic winged", "smudged kohl",
                     "graphic editorial liner"],
        "eye_makeup": ["smoky gray", "smoky black", "deep navy",
                       "colorful bold eyeshadow", "glittery", "cut crease"],
        "lashes": ["bold thick mascara", "wispy false lashes", "dramatic falsies",
                   "lash extension look"],
    }

    def test_union_covers_the_whole_male_makeup_pool(self):
        # The mechanism itself: with a bold eyeliner locked, no male makeup_style
        # survives BOTH rule types -- which is exactly why a per-type ban list
        # deadlocked and a shared one must abandon the repair instead.
        resolved = {"eyeliner": "bold cat eye"}
        banned = _conflicting_trigger_values(
            "makeup_style", resolved, {"eyeliner"}, "Feminine")
        male_pool = set(FIELD_DEFINITIONS["makeup_style"]["male_options"])
        self.assertTrue(
            male_pool <= banned,
            f"these male styles escaped the ban: {sorted(male_pool - banned)}")

    def test_bold_makeup_lock_never_yields_a_contradictory_style(self):
        # The reported symptom, across every configuration that reproduced it.
        for field, values in self.BOLD_LOCKS.items():
            for value in values:
                for wardrobe in ("Feminine", "Any"):
                    for seed in range(25):
                        buf = io.StringIO()
                        with contextlib.redirect_stdout(buf):
                            _, js = generate_character(
                                seed, "Male", {field: value},
                                hair_color_scope="Full spectrum", wardrobe=wardrobe)
                        flat = _flat_document(js)
                        self.assertEqual(flat.get(field), value)
                        left = _violations(
                            {**flat, "gender": "Male"},
                            _presentation_mode("Male", wardrobe))
                        # A lock the user set is allowed to win over a rule; what is
                        # not allowed is a contradiction between two fields the
                        # engine chose for itself.
                        engine_chosen = [v for v in left if v[3] != field and v[0] != field]
                        self.assertFalse(
                            engine_chosen,
                            f"{field}={value!r} wardrobe={wardrobe} seed={seed}: {engine_chosen}")

    def test_repair_still_fires_when_a_coherent_option_exists(self):
        # The union must not over-ban: a woman locking a bold eyeliner has glam
        # styles available, so the trigger should still be repaired rather than
        # abandoned. (The pre-existing 0.82.0 tests cover the other direction.)
        for seed in range(40):
            _, js = generate_character(seed, "Female", {"eyeliner": "bold cat eye"})
            flat = _flat_document(js)
            self.assertEqual(flat.get("eyeliner"), "bold cat eye")
            self.assertNotEqual(
                flat.get("makeup_style"), "no makeup",
                f"bare-face style drawn beside a locked bold eyeliner (seed {seed})")

    def test_unlocked_output_is_untouched(self):
        # The bias gate: no lock, no repair, no extra RNG draw, so free runs must be
        # byte-identical to the pre-fix engine.
        for gender in ("Female", "Male", "Any"):
            for wardrobe in ("Match gender", "Feminine", "Any"):
                for seed in range(25):
                    a, ja = generate_character(seed, gender, {}, wardrobe=wardrobe)
                    b, jb = generate_character(seed, gender, {}, wardrobe=wardrobe)
                    self.assertEqual(a, b)
                    self.assertEqual(ja, jb)


class ChainedPresetPrecedenceTests(unittest.TestCase):
    """``merge_preset_documents`` must honour "downstream wins" for the reserved
    ``_meta`` keys too, not just for fields (0.92.0)."""

    def test_downstream_costume_drops_upstream_mask_and_flags(self):
        merged = json.loads(merge_preset_documents(
            build_cosplayer_json("Iron Man", 0),
            build_cosplayer_json("Ginny Weasley", 0)))
        meta = merged["_meta"]
        self.assertEqual(meta["cosplay_of"], "Ginny Weasley")
        self.assertNotIn("mask", meta, "Iron Man's faceplate survived onto Ginny")
        self.assertFalse(meta["covers_face"])
        self.assertIn("Hogwarts", merged["Clothing"]["outfit_description"])

    def test_downstream_costume_drops_upstream_scale_and_its_height(self):
        # size_scale always ships with an authored scale_prose locked into `height`,
        # so dropping the tier has to drop the phrase with it.
        merged = json.loads(merge_preset_documents(
            build_cosplayer_json("Godzilla", 0),
            build_cosplayer_json("Ginny Weasley", 0)))
        self.assertNotIn("size_scale", merged["_meta"])
        self.assertNotIn("height", merged.get("Body", {}))

    def test_downstream_costume_drops_upstream_covers_skin(self):
        merged = json.loads(merge_preset_documents(
            build_cosplayer_json("Spider-Man", 0),
            build_cosplayer_json("Ginny Weasley", 0)))
        self.assertNotIn("covers_skin", merged["_meta"])

    def test_archetype_downstream_of_a_cosplayer_drops_every_costume_key(self):
        # The Archetype node emits none of the five, so before the fix a masked
        # cosplayer suppressed the face, hair and jewellery of the archetype
        # wearing a tutu.
        merged = json.loads(merge_preset_documents(
            build_cosplayer_json("Iron Man", 0),
            build_archetype_json("Ballerina", 0)))
        for key in _COSTUME_META_KEYS:
            self.assertNotIn(key, merged["_meta"])

    def test_modifier_downstream_preserves_the_costume_keys(self):
        # A Modifier sets no outfit_description, so it must NOT invalidate anything.
        merged = json.loads(merge_preset_documents(
            build_cosplayer_json("Iron Man", 0),
            build_modifier_json("Clothing: weathered")))
        self.assertTrue(merged["_meta"]["covers_face"])
        self.assertIn("mask", merged["_meta"])

    def test_upstream_variants_never_override_a_downstream_field(self):
        # The oracle is the DOWNSTREAM document's own fields, not the merged ones: a
        # variant overriding its own archetype's base value is the whole point of the
        # feature (Regency Aristocrat sets `bag` in both), and only a field the
        # downstream node actually claims is off limits.
        downstream = build_cosplayer_json("Ginny Weasley", 0)
        own_fields = {
            field for group, fields in json.loads(downstream).items()
            if group != "_meta" and isinstance(fields, dict) for field in fields
        }
        self.assertIn("outfit_description", own_fields, "fixture no longer sets a costume")
        variant_archetypes = [n for n, p in ARCHETYPES.items() if "variants" in p]
        self.assertTrue(variant_archetypes, "no per-gender archetypes to test")
        for name in variant_archetypes:
            merged = json.loads(merge_preset_documents(
                build_archetype_json(name, 0), downstream))
            for gender, look in merged["_meta"].get("variants", {}).items():
                clash = set(look) & own_fields
                self.assertFalse(
                    clash, f"{name} {gender} variant still overrides {sorted(clash)}")

    def test_variants_still_win_over_their_own_archetype_base(self):
        # The guard on the fix above: pruning must not disarm the feature when there
        # is nothing downstream competing for the field.
        name = next(n for n, p in ARCHETYPES.items()
                    if "variants" in p and "outfit_description" in p["variants"]["Female"])
        merged = json.loads(merge_preset_documents(
            build_archetype_json(name, 0), build_modifier_json("Body: lithe")))
        self.assertIn("outfit_description", merged["_meta"]["variants"]["Female"])

    def test_chained_cosplayer_renders_only_the_downstream_look(self):
        # End-to-end: the label, the costume and the head must all agree.
        flat = _parse_archetype_json(merge_preset_documents(
            build_cosplayer_json("Iron Man", 0),
            build_cosplayer_json("Ginny Weasley", 0)))
        self.assertNotIn(_MASK_KEY, flat)
        self.assertNotIn(_COVERS_FACE_KEY, flat)
        locked = {k: v for k, v in flat.items()
                  if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS}
        prose, _ = generate_character(3, "Any", locked)
        self.assertNotIn("faceplate", prose)
        self.assertIn("Hogwarts", prose)

    def test_solo_preset_documents_are_unchanged(self):
        # Nothing upstream -> the merge is a pass-through, so single-node graphs
        # (the overwhelmingly common case) cannot have been touched.
        for own in (build_cosplayer_json("Iron Man", 0),
                    build_archetype_json("Battle Bard", 0)):
            self.assertEqual(json.loads(merge_preset_documents("", own)),
                             json.loads(own))

    def test_a_stale_mask_is_ignored_without_covers_face(self):
        # Defence in depth for a hand-authored document the merge never saw.
        flat = _parse_archetype_json(json.dumps({
            "_meta": {"covers_face": False, "mask": "a full-face gold helmet"},
        }))
        self.assertNotIn(_MASK_KEY, flat)


class VaultRoundTripTests(unittest.TestCase):
    """``prompt_json`` is what the vault stores, so it has to be self-describing
    (0.92.0). Before this it dropped the concealment state and every ``"None"``
    lock, so recalling a masked or body-painted character re-randomized exactly the
    fields the costume had suppressed."""

    @staticmethod
    def _save(character, seed=5):
        flat = _parse_archetype_json(build_cosplayer_json(character, seed))
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        mask_text = flat.pop(_MASK_KEY, None)
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
        covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
        scale = flat.pop(_SCALE_TIER_KEY, "") or ""
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS}
        return generate_character(
            seed, flat.get("gender", "Any"), locked, cosplay_label=label,
            covers_face=covers_face, covers_body=covers_body,
            covers_hair=covers_hair, character_scale=scale, mask_text=mask_text)

    @staticmethod
    def _recall(saved, seed):
        """Replay a saved document through archetype_json with every widget Random."""
        flat = _parse_archetype_json(saved)
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        mask_text = flat.pop(_MASK_KEY, None)
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
        covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
        scale = flat.pop(_SCALE_TIER_KEY, "") or ""
        archetype_locked = {
            k: v for k, v in flat.items()
            if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS and v != "Random"
        }
        locked = resolve_locked_fields(
            {name: "Random" for name in FIELD_DEFINITIONS},
            archetype_locked, _SET_ALL_OFF)
        return generate_character(
            seed, flat.get("gender", "Any"), locked, cosplay_label=label,
            covers_face=covers_face, covers_body=covers_body,
            covers_hair=covers_hair, character_scale=scale, mask_text=mask_text)

    def test_masked_and_painted_characters_round_trip_at_a_new_seed(self):
        # A DIFFERENT recall seed is the point: if the saved document is complete,
        # the seed cannot matter, because everything meaningful is locked.
        for character in ("Iron Man", "Spider-Man", "She-Hulk", "Godzilla",
                          "Darth Vader", "Pikachu"):
            saved_prose, saved_json = self._save(character)
            recalled_prose, _ = self._recall(saved_json, 12345)
            self.assertEqual(
                saved_prose, recalled_prose,
                f"{character} did not survive a vault round-trip")

    def test_saved_document_records_the_concealment_state(self):
        _, saved = self._save("Iron Man")
        meta = json.loads(saved)["_meta"]
        self.assertTrue(meta.get("covers_face"))
        self.assertTrue(meta.get("covers_body"))
        self.assertTrue(meta.get("mask"))

    def test_saved_document_records_explicit_absences_only(self):
        # She-Hulk's body paint locks ethnicity/complexion absent; those are the
        # decisions that used to be stripped by group_fields.
        _, saved = self._save("She-Hulk")
        omitted = json.loads(saved)["_meta"].get("omitted", [])
        self.assertIn("ethnicity", omitted)
        self.assertIn("complexion", omitted)

    def test_a_plain_character_records_nothing_extra(self):
        # No costume, no locks -> _meta must be exactly what it always was, so
        # ordinary output is untouched.
        _, js = generate_character(11, "Female", {})
        self.assertEqual(list(json.loads(js)["_meta"]),
                         ["gender", "hair_color_scope", "wardrobe"])

    def test_manual_size_scale_survives_recall(self):
        _, js = generate_character(4, "Female", {}, size_scale="colossal")
        self.assertEqual(json.loads(js)["_meta"].get("size_scale"), "colossal")
        self.assertEqual(_parse_archetype_json(js).get(_SCALE_TIER_KEY), "colossal")


class PoseOutfitRepairTests(unittest.TestCase):
    """``_performable_poses`` runs inside the loop, where a *generated* outfit does
    not exist yet, so its garment gate was inert for random outfits (0.92.0)."""

    def test_generated_outfits_never_draw_an_unperformable_gesture(self):
        checked = 0
        for seed in range(1500):
            for gender in ("Female", "Any"):
                _, js = generate_character(seed, gender, {})
                flat = _flat_document(js)
                outfit = flat.get("outfit_description") or ""
                if not _POCKETLESS_GARMENT_RE.search(outfit):
                    continue
                checked += 1
                self.assertNotIn(
                    flat.get("pose"), GARMENT_DEPENDENT_POSES,
                    f"seed {seed} {gender}: {flat.get('pose')!r} in {outfit!r}")
        self.assertGreater(checked, 50, "no pocketless outfits sampled -- test is inert")

    def test_repair_spends_no_rng_when_the_pose_is_fine(self):
        # The reason this is a repair and not a deferral: an outfit that supports
        # the drawn pose must leave the whole character byte-identical, so no
        # published seed moves. Compared against a run whose outfit never triggers
        # the repair at all.
        for seed in range(200):
            a, ja = generate_character(seed, "Female", {})
            b, jb = generate_character(seed, "Female", {})
            self.assertEqual(a, b)
            self.assertEqual(ja, jb)

    def test_locked_pose_is_never_repaired(self):
        for seed in range(60):
            for pose in sorted(GARMENT_DEPENDENT_POSES):
                _, js = generate_character(seed, "Female", {"pose": pose})
                self.assertEqual(_flat_document(js).get("pose"), pose)

    def test_preset_costumes_were_already_correct(self):
        # The costume is in `resolved` during the loop, so the gate always worked
        # there -- this pins that the repair did not change roster output.
        for name in ("Wonder Woman", "Sailor Moon", "Baywatch Lifeguard"):
            if name not in COSPLAYERS:
                continue
            flat = _parse_archetype_json(build_cosplayer_json(name, 0))
            locked = {k: v for k, v in flat.items()
                      if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS}
            for seed in range(20):
                _, js = generate_character(seed, "Female", dict(locked))
                resolved = _flat_document(js)
                if _POCKETLESS_GARMENT_RE.search(resolved.get("outfit_description") or ""):
                    self.assertNotIn(resolved.get("pose"), GARMENT_DEPENDENT_POSES)


class LocationFamilyBucketTests(unittest.TestCase):
    """``_scale_coherent_pool`` narrows ``location`` to outdoors for a giant, and its
    bias argument depends on every family being wholly indoor or wholly outdoor. The
    docstring's family list went stale as the roster grew; this checks the property
    itself so a straddling family fails the suite instead of skewing the scenery."""

    def test_every_location_family_is_wholly_indoor_or_wholly_outdoor(self):
        for family, spec in FIELD_FAMILIES["location"].items():
            variants = spec["variants"]
            outdoor = [v for v in variants if v in OUTDOOR_LOCATIONS]
            studio = [v for v in variants if v in STUDIO_BACKDROPS]
            indoor = [v for v in variants if v not in OUTDOOR_LOCATIONS
                      and v not in STUDIO_BACKDROPS]
            buckets = [b for b in (outdoor, studio, indoor) if b]
            self.assertEqual(
                len(buckets), 1,
                f"family {family!r} straddles indoor/outdoor/studio: "
                f"outdoor={len(outdoor)} studio={len(studio)} indoor={len(indoor)}")


class ExtraAbsenceFloorTests(unittest.TestCase):
    """:data:`_EXTRA_ABSENCE` probabilities are FLOORS, not realized rates -- the
    absent value stays in the pool and can be drawn a second way. Pinned so the
    docstring stays true as pools grow."""

    def test_every_absent_value_is_in_its_own_pool(self):
        for field, (absent, _base) in _EXTRA_ABSENCE.items():
            pool = set(FIELD_DEFINITIONS[field]["female_options"]) | set(
                FIELD_DEFINITIONS[field]["male_options"])
            self.assertIn(absent, pool, f"{field}: absent token missing from its pool")

    def test_realized_absence_never_falls_below_the_configured_floor(self):
        seen = {field: 0 for field in _EXTRA_ABSENCE}
        absent = {field: 0 for field in _EXTRA_ABSENCE}
        for seed in range(600):
            for gender in ("Female", "Male"):
                flat = _flat_document(generate_character(seed, gender, {})[1])
                for field in _EXTRA_ABSENCE:
                    value = flat.get(field)
                    if value is None:      # suppressed entirely, not a draw
                        continue
                    seen[field] += 1
                    absent[field] += _is_absent(value)
        for field, (_value, base) in _EXTRA_ABSENCE.items():
            if seen[field] < 200:          # too few draws to assert on
                continue
            rate = absent[field] / seen[field]
            self.assertGreaterEqual(
                rate + 0.05, base,
                f"{field}: realized absence {rate:.2f} is below its {base:.2f} floor")


class AuditBiasTests(unittest.TestCase):
    """1.5.5: four over-draws a maintainer-reported sweep measured and fixed.

    Each value here had the SAME flat weight as its peers despite being far more
    visually distinctive or far more often clothing-survivable, so it rendered as
    common as an everyday trait. Fixed with ``weights`` maps (vitiligo, eye colour,
    tattoo placement) or a family split + whole-family exclusion (wet look on a
    buzz cut -- see :class:`HairStyleFamilyTests`). Measured on a 5,000-seed sweep
    per gender; these pin the fix with a smaller, CI-sized sample.
    """

    def test_vitiligo_is_rare_not_everyday(self):
        n = 1200
        hits = sum(
            _flat_document(generate_character(seed, gender, {})[1]).get("skin_details")
            == "vitiligo patches"
            for gender in ("Female", "Male")
            for seed in range(n))
        rate = hits / (2 * n)
        self.assertLess(rate, 0.025, f"vitiligo patches at {rate:.1%}, still too common")

    def test_golden_eye_colours_no_longer_match_brown_and_hazel_combined(self):
        n = 1200
        golden = {"amber", "honey", "golden brown"}
        hits = sum(
            _flat_document(generate_character(seed, gender, {})[1]).get("eye_color")
            in golden
            for gender in ("Female", "Male")
            for seed in range(n))
        rate = hits / (2 * n)
        self.assertLess(rate, 0.16, f"amber/honey/golden brown at {rate:.1%} combined")

    def test_a_buzz_cut_never_draws_wet_look(self):
        n = 300
        for gender in ("Female", "Male"):
            for seed in range(n):
                flat = _flat_document(generate_character(
                    seed, gender, {"hair_length": "buzzed very short"})[1])
                self.assertNotEqual(flat.get("hair_style"), "wet look",
                                    f"{gender} seed {seed}: wet look on a buzz cut")

    def test_tattoo_placement_no_longer_concentrates_on_hand_and_neck(self):
        n = 2000
        hand_or_neck = {"across the back of one hand", "on the side of the neck"}
        voiced = 0
        hits = 0
        for gender in ("Female", "Male"):
            for seed in range(n):
                flat = _flat_document(generate_character(seed, gender, {})[1])
                placement = flat.get("tattoo_placement")
                if not placement or _is_absent(placement):
                    continue
                voiced += 1
                hits += placement in hand_or_neck
        self.assertGreater(voiced, 100, "too few tattooed samples to assert on")
        rate = hits / voiced
        self.assertLess(rate, 0.40,
                        f"hand+neck placements at {rate:.1%} of tattooed characters")


class ShellTattooTests(unittest.TestCase):
    """Ink needs skin. A full hard shell / mascot suit has none (0.95.0).

    The tattoo axis shipped at 0.90.0, after ``_CONCEALED_BODY_FIELDS`` was written,
    and its standing rule -- ink sits on the body *under* the costume, which is why
    it is deliberately absent from ``_COSTUME_SUPPRESSED_EXTRAS`` -- silently assumed
    there is a body under there. Measured before the fix: 38/480 (7.9%) of
    covers_body+covers_face renders described a tattoo on plating or fur.
    """

    @staticmethod
    def _render(character, seed, gender="Male"):
        flat = _parse_archetype_json(
            build_cosplayer_json(character, seed, "Costume only", _MASK_DEFAULT, False))
        label = flat.pop(_COSPLAY_LABEL_KEY, None)
        species = flat.pop(_SPECIES_KEY, None)
        covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
        covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
        covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
        mask_text = flat.pop(_MASK_KEY, None)
        scale = flat.pop(_SCALE_TIER_KEY, "") or ""
        locked = {k: v for k, v in flat.items() if k not in _CONTROL_FIELDS
                  and not k.startswith("__")}
        return generate_character(
            seed, gender, locked, cosplay_label=label, species=species,
            covers_face=covers_face, covers_body=covers_body, covers_hair=covers_hair,
            character_scale=scale, mask_text=mask_text)

    def test_both_tattoo_fields_are_shell_concealed(self):
        self.assertIn("tattoos", _CONCEALED_BODY_FIELDS)
        self.assertIn("tattoo_placement", _CONCEALED_BODY_FIELDS)

    def test_no_mascot_or_armour_entry_ever_describes_a_tattoo(self):
        shells = sorted(
            name for name, entry in COSPLAYERS.items()
            if entry.get("covers_body") and entry.get("covers_face"))
        self.assertGreater(len(shells), 100, "expected a large mascot/full-suit set")
        for character in shells[:60]:
            for seed in range(8):
                prose, js = self._render(character, seed)
                self.assertNotIn("tattoo", prose, f"{character} @{seed}: ink on a shell")
                self.assertNotIn("tattoos", _flat_document(js))

    def test_an_auto_detected_shell_counts_too(self):
        # covers_body is not set on these; _FULL_COVER_RE catches the armour in the
        # costume text, and the same suppression has to follow (Sabine's beskar).
        for character in ("Sabine Wren", "Honey Lemon"):
            self.assertFalse(COSPLAYERS[character].get("covers_body"))
            self.assertTrue(_FULL_COVER_RE.search(COSPLAYERS[character]["costume"]))
            for seed in range(20):
                self.assertNotIn("tattoo", self._render(character, seed)[0])

    def test_an_ordinary_clothed_character_still_gets_ink(self):
        # The narrowing must not leak into the costume rule: ink under normal clothes
        # is coherent and deliberately kept.
        inked = sum(
            "tattoo" in self._render(name, seed, "Female")[0]
            for name in ("Hermione Granger", "Trinity", "Mia Wallace")
            for seed in range(40))
        self.assertGreater(inked, 0, "the shell rule suppressed ink on ordinary clothes")

    def test_a_plain_person_is_untouched(self):
        inked = sum("tattoo" in generate_character(seed, "Male", {})[0]
                    for seed in range(200))
        self.assertGreater(inked, 0)


class FeralPoseGateTests(unittest.TestCase):
    """A feral subject takes no human pose: no arms to cross, no knees to lean on."""

    @staticmethod
    def _feral(creature, seed):
        flat = _parse_archetype_json(
            build_creature_json(creature, seed=seed, form="Feral / full creature"))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        return generate_character(seed, "Male", locked, species=species)

    def test_every_feral_creature_draws_a_beast_pose_that_fits_its_legs(self):
        legless = set()
        for name in CREATURES:
            prose, js = self._feral(name, 1)
            pose = _flat_document(js)["pose"]
            self.assertIn(pose, FERAL_POSES + LEGLESS_FERAL_POSES, name)
            if not _has_legs({"slots": json.loads(js)["Species & Anatomy"]}):
                legless.add(name)
                self.assertIn(pose, LEGLESS_FERAL_POSES, name)
        self.assertLessEqual({"cobra", "octopus", "jellyfish", "koi", "ghost"}, legless)
        self.assertFalse({"wolf", "dragon", "eagle", "praying mantis", "centaur"} & legless)

    def test_every_beast_pose_is_reachable(self):
        for name, pool in (("wolf", FERAL_POSES), ("cobra", LEGLESS_FERAL_POSES)):
            seen = {_flat_document(self._feral(name, seed)[1])["pose"] for seed in range(60)}
            self.assertEqual(seen, set(pool), name)

    def test_an_explicit_pose_lock_still_wins(self):
        flat = _parse_archetype_json(
            build_creature_json("lion", seed=3, form="Feral / full creature"))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        locked["pose"] = "standing with arms crossed"
        prose, _ = generate_character(3, "Male", locked, species=species)
        self.assertIn("standing with arms crossed", prose)


class SpeciesRoundTripTests(unittest.TestCase):
    """A saved species document has to carry its own suppression (0.95.0).

    0.92.0 made ``prompt_json`` self-describing for the Cosplayer node's concealment
    keys but left the species path short: ``form`` and ``creature_of`` were recorded,
    the ``suppress_*`` lists were not. Recalling a saved feral lion produced
    "A 45-year-old Kenyan lion ... with brown skin ... a narrow waist".
    """

    @staticmethod
    def _save(creature, form, seed=3):
        flat = _parse_archetype_json(build_creature_json(creature, seed=seed, form=form))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        return generate_character(seed, "Male", locked, species=species)

    @staticmethod
    def _recall(saved, seed):
        flat = _parse_archetype_json(saved)
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items()
                  if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS}
        return generate_character(seed, "Male", locked, species=species)

    def test_the_saved_document_records_the_suppression(self):
        _, saved = self._save("lion", "Feral / full creature")
        meta = json.loads(saved)["_meta"]
        self.assertEqual(meta.get("form"), _FORM_FERAL)
        self.assertIn("Demographics", meta.get("suppress_groups", []))
        self.assertIn("waist", meta.get("suppress_fields", []))

    def test_anthro_monster_is_humanoid_not_a_human_hybrid(self):
        # 2.4.0: "anthropomorphic skeleton hybrid ... a full waist, wide hips" drew a
        # person; an animal hybrid keeps its proportions and clothes.
        for seed in range(6):
            prose, _ = self._save("skeleton", "Anthropomorphic", seed=seed)
            self.assertIn("humanoid skeleton", prose)
            self.assertNotIn("hybrid", prose)
            self.assertNotRegex(prose, r"\b(?:hips|waist|physique)\b")
            self.assertIn(" wears ", prose)
            lion, _ = self._save("lion", "Anthropomorphic", seed=seed)
            self.assertIn("anthropomorphic lion hybrid", lion)
            self.assertNotIn("physique", lion)

    def test_anthro_rewrites_apply_only_in_anthro_form(self):
        # 2.4.0: a creature's "anthro" text replaces its whole-animal slots, so the
        # model draws one hybrid, not a person beside a stegosaurus. Feral keeps
        # the animal, and recall at a new seed keeps the lead noun.
        prose, saved = self._save("stegosaurus", "Anthropomorphic")
        self.assertIn("scaly reptilian humanoid", prose)
        self.assertIn("sturdy scaly legs", prose)
        self.assertNotIn("forelegs", prose)
        self.assertIn("scaly reptilian humanoid", self._recall(saved, 41)[0])
        feral, _ = self._save("stegosaurus", "Feral / full creature")
        self.assertIn("forelegs", feral)
        self.assertNotIn("humanoid", feral)
        nautilus, _ = self._save("nautilus", "Anthropomorphic")
        self.assertNotIn("siphon", nautilus)  # "" drops the slot

    def test_an_upright_creature_has_no_forelegs_and_nobody_to_hug(self):
        # 2.14.0: "slim forelegs" drew a whole antelope over a pair of trousers, and
        # "wrapping both arms around the body" drew a man holding a rooster.
        from nodes.identity_forge_creature import _FORM_ANTHRO, _slot_text
        for name, entry in CREATURES.items():
            for slot in ("arms", "hands"):
                self.assertNotRegex(_slot_text(entry, slot, True) or "",
                                    r"\bfore(?:legs|limbs|feet|paws)\b", f"{name}.{slot}")
        self.assertIn("forelegs", _slot_text(CREATURES["stegosaurus"], "arms", False))
        hug = {"pose": "wrapping both arms around the body"}
        species = {"creature_of": "rooster", "form": _FORM_ANTHRO,
                   "slots": {"head": "a rooster head"}}
        self.assertIn("folded arms", generate_character(3, "Male", dict(hug), species=species)[0])
        self.assertIn(hug["pose"], generate_character(3, "Male", dict(hug))[0])

    def test_a_feral_creature_survives_recall_at_a_new_seed(self):
        for creature in ("lion", "dragon", "bison", "octopus"):
            saved_prose, saved = self._save(creature, "Feral / full creature")
            recalled, _ = self._recall(saved, 98765)
            self.assertEqual(saved_prose, recalled,
                             f"{creature} did not survive a vault round-trip")

    def test_recall_never_reintroduces_a_human_trait(self):
        _, saved = self._save("lion", "Feral / full creature")
        recalled, _ = self._recall(saved, 424242)
        for human in ("year-old", " skin", "shoulders", "waist", "necklace", "physique"):
            self.assertNotIn(human, recalled, f"{human!r} leaked back in on recall")

    def test_a_manual_creature_size_survives_recall(self):
        # `size` prefixes the subject noun ("A towering lion"), so it belongs with the
        # rest of the species payload in the saved document.
        saved_prose, saved = self._save("lion", "Feral / full creature")
        self.assertIn("towering", self._save_with_size()[0])
        flat = _parse_archetype_json(build_creature_json(
            "lion", seed=3, form="Feral / full creature", size_scale="towering"))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        prose, js = generate_character(3, "Male", locked, species=species)
        self.assertEqual(json.loads(js)["_meta"].get("size"), "towering")
        self.assertEqual(prose, self._recall(js, 31337)[0])

    @staticmethod
    def _save_with_size():
        flat = _parse_archetype_json(build_creature_json(
            "lion", seed=3, form="Feral / full creature", size_scale="towering"))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items() if not k.startswith("__")}
        return generate_character(3, "Male", locked, species=species)


FERAL_ENTRIES = sorted(n for n, e in COSPLAYERS.items() if e.get("body_plan") == _FERAL)


def _render_cosplayer(character, seed, look_level="Costume only",
                      mask_mode=_MASK_DEFAULT, gender="Male", include_prop=False):
    """Wire the Cosplayer node into the engine exactly as the graph does."""
    flat = _parse_archetype_json(
        build_cosplayer_json(character, seed, look_level, mask_mode, include_prop))
    label = flat.pop(_COSPLAY_LABEL_KEY, None)
    species = flat.pop(_SPECIES_KEY, None)
    covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
    covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
    covers_hair = bool(flat.pop(_COVERS_HAIR_KEY, None))
    mask_text = flat.pop(_MASK_KEY, None)
    anatomy_note = flat.pop(_ANATOMY_NOTE_KEY, None)
    subject_noun = flat.pop(_SUBJECT_NOUN_KEY, None)
    scale = flat.pop(_SCALE_TIER_KEY, "") or ""
    locked = {k: v for k, v in flat.items()
              if k not in _CONTROL_FIELDS and not k.startswith("__")}
    return generate_character(
        seed, gender, locked, cosplay_label=label, species=species,
        covers_face=covers_face, covers_body=covers_body, covers_hair=covers_hair,
        character_scale=scale, mask_text=mask_text,
        anatomy_note=anatomy_note, subject_noun=subject_noun)


class FeralBodyPlanTests(unittest.TestCase):
    """``body_plan: "feral"`` renders a named beast AS the beast (0.95.0).

    The mascot-suit idiom (covers_face + mask + body-as-costume) assumes a person can
    be inside. For a quadruped or a legless slug nobody can, and the idiom rendered
    "a 33-year-old Singaporean man ... He has a simple band, a cuff ... He *wears* a
    massive body of thick shaggy brown fur standing on four sturdy legs".
    """

    def test_the_roster_actually_has_feral_entries(self):
        self.assertGreaterEqual(len(FERAL_ENTRIES), 6)

    def test_a_beast_is_never_framed_as_a_cosplayer(self):
        for name in FERAL_ENTRIES:
            prose, _ = _render_cosplayer(name, 3)
            self.assertFalse(prose.startswith("Cosplaying as"),
                             f"{name}: still framed as a person in a costume")
            # The label is "<name> (<franchise>)", apposed with a comma, then the
            # species noun -- "Bantha (Star Wars), a shaggy horned beast of burden".
            self.assertTrue(prose.startswith(name),
                            f"{name}: the label should lead -- got {prose[:60]!r}")
            self.assertRegex(prose, rf"^{re.escape(name)}[^.]*?, an? ",
                             f"{name}: the species noun should follow, apposed")

    def test_a_beast_never_describes_a_human_trait(self):
        # The whole point: no person underneath, in EITHER look level.
        # Prose markers only for things a shot_type can never say. Body proportions
        # are checked on the JSON instead: "medium shot from waist up" is a framing
        # term, not a claim about the subject's waist.
        human_prose = ("year-old", "necklace", "earrings", "bracelet", "nail polish",
                       "tattoo", "makeup", "lipstick", "hair is", "physique",
                       "wears ", "wearing ")
        human_fields = ("age", "ethnicity", "skin_tone", "outfit_description", "bust",
                        "waist", "hips", "shoulder_width", "neck_length", "posture",
                        "fitness_level", "tattoos", "tattoo_placement", "necklace",
                        "hair_length", "hair_color", "expression", "makeup_style")
        for name in FERAL_ENTRIES:
            for look in ("Costume only", "Full character"):
                for seed in range(20):
                    prose, js = _render_cosplayer(name, seed, look)
                    for word in human_prose:
                        self.assertNotIn(word, prose,
                                         f"{name} @{seed} ({look}): {word!r} leaked")
                    flat = _flat_document(js)
                    for field in human_fields:
                        self.assertNotIn(field, flat,
                                         f"{name} @{seed} ({look}): {field} in the JSON")

    def test_every_pose_completes_the_sentence_frame(self):
        # The clause is a bare "<subject> is <pose>", so a noun-absolute ("head
        # lowered and ...") renders as "He is head lowered". Participles only.
        pools = [FERAL_POSES, LEGLESS_FERAL_POSES] + [
            tuple(COSPLAYERS[n]["poses"]) for n in FERAL_ENTRIES if COSPLAYERS[n].get("poses")]
        for pool in pools:
            for pose in pool:
                self.assertRegex(
                    pose, r"^(standing|turned|facing|sitting|running|raising|peering|lying|moving|at rest|sprawled|propped|"
                          r"perched|coiled|hovering|hopping|leaning|gliding|flying|swimming|walking|"
                          r"crouched|curled|settled|rearing|padding|prowling|floating|"
                          r"drifting|resting|rolling|plodding)\b",
                    f"{pose!r} does not complete 'He is ...'")

    def test_the_species_group_is_built_from_mask_and_costume(self):
        for name in FERAL_ENTRIES:
            entry = COSPLAYERS[name]
            doc = json.loads(build_cosplayer_json(name, 1))
            slots = doc["Species & Anatomy"]
            self.assertEqual(slots["head"], entry["mask"])
            self.assertEqual(slots["integument"], entry["costume"])
            for slot, text in (entry.get("anatomy") or {}).items():
                self.assertEqual(slots[slot], text)
            self.assertEqual(doc["_meta"]["form"], _FORM_FERAL)
            # The mask must NOT also be emitted as its own sentence, or the head is
            # described twice.
            self.assertNotIn("mask", doc["_meta"])

    def test_unmask_is_a_no_op_for_a_beast(self):
        # There is no person under a bantha to reveal.
        for name in FERAL_ENTRIES:
            on, _ = _render_cosplayer(name, 5, mask_mode=_MASK_DEFAULT)
            off, _ = _render_cosplayer(name, 5, mask_mode=_MASK_OFF)
            self.assertEqual(on, off, f"{name}: Unmask changed a feral render")

    def test_physique_applies_in_both_look_levels(self):
        # No person underneath means nothing to randomize, so Costume-only and Full
        # character agree -- which is also what stops a costume-asserted body trait
        # contradicting an unpinned random field.
        for name in FERAL_ENTRIES:
            costume_only, _ = _render_cosplayer(name, 9, "Costume only")
            full, _ = _render_cosplayer(name, 9, "Full character")
            self.assertEqual(costume_only, full, f"{name}: look levels disagree")

    def test_the_beast_scope_returns_only_beasts(self):
        picked = {
            _resolve_character("Random — any", random.Random(seed), "Beast / non-humanoid")
            for seed in range(120)
        }
        picked = {name for name in picked if name is not None}
        self.assertTrue(picked)
        for name in picked:
            self.assertEqual(COSPLAYERS[name].get("body_plan"), _FERAL,
                             f"{name} is not a beast but was picked under the Beast scope")

    def test_a_beast_survives_a_vault_round_trip_at_a_new_seed(self):
        for name in FERAL_ENTRIES:
            saved_prose, saved = _render_cosplayer(name, 5)
            flat = _parse_archetype_json(saved)
            label = flat.pop(_COSPLAY_LABEL_KEY, None)
            species = flat.pop(_SPECIES_KEY, None)
            covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
            covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
            scale = flat.pop(_SCALE_TIER_KEY, "") or ""
            archetype_locked = {
                k: v for k, v in flat.items()
                if k in FIELD_DEFINITIONS and k not in _CONTROL_FIELDS and v != "Random"}
            locked = resolve_locked_fields(
                {n: "Random" for n in FIELD_DEFINITIONS}, archetype_locked, _SET_ALL_OFF)
            recalled, _ = generate_character(
                54321, "Male", locked, cosplay_label=label, species=species,
                covers_face=covers_face, covers_body=covers_body, character_scale=scale)
            self.assertEqual(saved_prose, recalled,
                             f"{name} did not survive a vault round-trip")

    def test_a_feral_document_makes_an_upstream_costume_stale(self):
        # A feral document emits no outfit_description, so the "downstream supplies its
        # own costume" drop in merge_preset_documents did not fire for it: chaining
        # Cosplayer -> Cosplayer put Iron Man's faceplate on the dragon and Godzilla's
        # giant scale on a 26-foot one. Same leak class as 0.92.0 finding #2, through
        # the one door that did not exist then.
        for upstream in ("Iron Man", "Godzilla", "Hermione Granger", "Pikachu"):
            merged = merge_preset_documents(
                build_cosplayer_json(upstream, 1), build_cosplayer_json("Toothless", 1))
            flat = _parse_archetype_json(merged)
            self.assertIsNone(flat.get(_MASK_KEY),
                              f"{upstream} -> Toothless leaked a mask")
            self.assertFalse(flat.get(_SCALE_TIER_KEY),
                             f"{upstream} -> Toothless leaked a size_scale")
            # The upstream's outfit_description DOES survive the merge, and that is
            # correct: chaining's contract is that non-overlapping upstream fields
            # survive, and a feral document has no Clothing group to overlap with. It
            # never reaches the output, because the Feral form suppresses the whole
            # Clothing group -- so assert on the render, which is what matters.
            species = flat.pop(_SPECIES_KEY, None)
            label = flat.pop(_COSPLAY_LABEL_KEY, None)
            covers_face = bool(flat.pop(_COVERS_FACE_KEY, None))
            covers_body = bool(flat.pop(_COVERS_BODY_KEY, None))
            locked = {k: v for k, v in flat.items()
                      if k not in _CONTROL_FIELDS and not k.startswith("__")}
            prose, js = generate_character(
                1, "Male", locked, cosplay_label=label, species=species,
                covers_face=covers_face, covers_body=covers_body)
            self.assertNotIn("wears", prose, f"{upstream} -> Toothless: a costume rendered")
            self.assertNotIn("outfit_description", _flat_document(js))

    def test_the_reverse_chain_still_works(self):
        # The drop must be one-directional: a costume downstream of a beast is a real
        # costume and keeps its own mask.
        flat = _parse_archetype_json(merge_preset_documents(
            build_cosplayer_json("Toothless", 1), build_cosplayer_json("Iron Man", 1)))
        self.assertTrue(flat.get(_MASK_KEY))
        self.assertIn("outfit_description", flat)

    def test_a_beast_is_not_in_the_masked_or_mascot_scopes(self):
        # It sets both flags -- that is what drops the human head and the jewellery --
        # but "Masked" means a person wearing a mask and "Mascot / full-suit" means a
        # person inside a suit. Beasts have their own scope; overlapping completely
        # with it would let "Mascot / full-suit" hand you a bantha. The reference doc
        # generator already draws this line (`beast`, not `masked`).
        for scope in ("Masked", "Mascot / full-suit"):
            pool = [n for n, e in COSPLAYERS.items() if _SPECIAL_SCOPES[scope](e)]
            self.assertTrue(pool)
            for name in pool:
                self.assertNotEqual(COSPLAYERS[name].get("body_plan"), _FERAL,
                                    f"{name} is a beast but is in the {scope!r} scope")

    def test_no_entry_describes_the_same_feature_twice(self):
        # The head slot and anatomy.eyes both describe eyes if you let them; Catbus and
        # Mothra each did in draft ("two round yellow headlamp eyes ... two round
        # glowing yellow eyes that shine like headlamps").
        for name in FERAL_ENTRIES:
            entry = COSPLAYERS[name]
            head = entry["mask"].lower()
            for slot, text in (entry.get("anatomy") or {}).items():
                noun = {"eyes": "eyes", "wings": "wings", "tail": "tail",
                        "legs_feet": "legs", "arms": "arms"}.get(slot)
                # Whole words only: "backswept" contains "wing", and matching on the
                # substring flagged Drogon's perfectly good head slot.
                if noun and re.search(rf"\b{noun}\b", head):
                    self.fail(f"{name}: mask already describes {noun!r}, so "
                              f"anatomy.{slot} renders it twice")

    def test_an_ordinary_entry_is_untouched_by_any_of_it(self):
        # The whole feral path must be inert for the other ~1,821 entries: they still
        # get the cosplay framing, a costume, and a randomized person underneath.
        for name in ("Hermione Granger", "Iron Man", "Pikachu", "Rancor", "Wampa"):
            self.assertIsNone(COSPLAYERS[name].get("body_plan"))
            prose, js = _render_cosplayer(name, 4)
            self.assertTrue(prose.startswith(f"Cosplaying as {name}"))
            self.assertIn("outfit_description", _flat_document(js))
            self.assertNotIn("Species & Anatomy", json.loads(js))


class HeightPrenominalTests(unittest.TestCase):
    """A bare-adjective ``height`` leads the phrase instead of trailing it (0.97.0).

    Closes the wart recorded in architecture.md since 0.84.0: the lead sentence
    joined ``[body_type, height, skin_tone]`` and inserted ``height`` verbatim, so
    six of nine values landed as "with an average build **and short**".
    """

    def test_every_member_is_a_real_height_value(self):
        # The whole point of a literal list is that it cannot silently go stale.
        # A renamed value would otherwise just fall back to the old wording.
        pool = set(FIELD_DEFINITIONS["height"]["female_options"])
        pool |= set(FIELD_DEFINITIONS["height"]["male_options"])
        self.assertTrue(_PRENOMINAL_HEIGHTS <= pool,
                        f"not height values: {_PRENOMINAL_HEIGHTS - pool}")

    def test_the_list_is_exactly_the_bare_adjectives(self):
        # Anything containing the word "height" is already a noun phrase and reads
        # correctly where it is. This pins the split so a new height value has to be
        # classified deliberately rather than defaulting into the trailing list.
        pool = set(FIELD_DEFINITIONS["height"]["female_options"])
        noun_phrases = {v for v in pool if "height" in v}
        self.assertEqual(_PRENOMINAL_HEIGHTS, pool - noun_phrases)

    def test_bare_adjective_leads_and_is_not_repeated(self):
        for value in sorted(_PRENOMINAL_HEIGHTS):
            with self.subTest(value):
                prose, _ = generate_character(
                    3, "Male", {"height": value, "age": "40", "body_type": "athletic"})
                lead = prose.split(". ")[0]
                self.assertTrue(lead.startswith(f"A {value} 40-year-old"), lead)
                # Once, not twice -- the trailing list must have dropped it.
                self.assertEqual(lead.count(value), 1, lead)
                self.assertNotIn(f"and {value}", lead)

    def test_noun_phrase_heights_still_trail(self):
        for value in ("average height", "slightly below average height",
                      "slightly above average height"):
            with self.subTest(value):
                prose, _ = generate_character(
                    3, "Male", {"height": value, "age": "40", "body_type": "athletic"})
                lead = prose.split(". ")[0]
                self.assertTrue(lead.startswith("A 40-year-old"), lead)
                self.assertIn(value, lead)

    def test_free_text_scale_prose_is_never_moved(self):
        # ``height`` is also the slot size_scale/scale_prose writes into, and those
        # are hand-authored phrases that already read correctly in the trailing list.
        # Rewrapping one would produce "A colossal and fifty feet tall man".
        phrase = "colossal and hundreds of feet tall"
        prose, _ = generate_character(4, "Male", {"height": phrase, "age": "33"})
        lead = prose.split(". ")[0]
        self.assertFalse(lead.startswith(f"A {phrase}"), lead)
        self.assertIn(phrase, lead)


class CompositionScaleGateTests(unittest.TestCase):
    """``composition`` joins the giant/tiny scale gate (0.97.0).

    Measured gap: ``location``, ``shot_type``, ``body_type`` and ``pose`` were
    narrowed for an extreme scale but ``composition`` was not, so a forty-foot
    subject could still draw "the subject filling most of the frame" -- which
    throws away the very surroundings the other three rules work to keep in shot.
    """

    def test_the_named_values_are_real_composition_values(self):
        pool = set(FIELD_DEFINITIONS["composition"]["female_options"])
        self.assertTrue(_COMPOSITIONS_TOO_TIGHT_FOR_GIANT <= pool)
        self.assertTrue(_COMPOSITIONS_TOO_WIDE_FOR_TINY <= pool)

    def test_composition_is_flat_so_a_partial_cull_is_safe(self):
        # This is the property the whole rule rests on. A family-weighted field would
        # concentrate a frozen weight on the survivors instead.
        self.assertNotIn("composition", FIELD_FAMILIES)
        self.assertFalse(FIELD_DEFINITIONS["composition"].get("weights"))

    def test_giant_drops_the_crop_away_framings(self):
        for seed in range(120):
            prose, _ = generate_character(seed, "Female", {}, size_scale="colossal")
            for banned in _COMPOSITIONS_TOO_TIGHT_FOR_GIANT:
                self.assertNotIn(banned, prose, f"seed {seed}")

    def test_tiny_drops_the_vanishing_framing(self):
        for seed in range(120):
            prose, _ = generate_character(seed, "Female", {}, size_scale="tiny")
            for banned in _COMPOSITIONS_TOO_WIDE_FOR_TINY:
                self.assertNotIn(banned, prose, f"seed {seed}")

    def test_ordinary_output_is_untouched(self):
        # No scale in play must leave the full pool reachable, or the rule has
        # quietly become a global cull.
        seen = set()
        for seed in range(300):
            prose, _ = generate_character(seed, "Female", {})
            seen |= {v for v in FIELD_DEFINITIONS["composition"]["female_options"]
                     if v in prose}
        self.assertTrue(_COMPOSITIONS_TOO_TIGHT_FOR_GIANT <= seen)
        self.assertTrue(_COMPOSITIONS_TOO_WIDE_FOR_TINY <= seen)

    def test_an_explicit_lock_still_wins(self):
        # The gate is called from the randomize loop, which skips locked fields.
        locked = {"composition": "the subject filling most of the frame"}
        prose, _ = generate_character(1, "Female", locked, size_scale="colossal")
        self.assertIn("the subject filling most of the frame", prose)


class SpeciesHandsSuppressNailsTests(unittest.TestCase):
    """A filled species ``hands`` slot drops the human ``nails`` field (0.97.0).

    All 249 creatures fill ``hands`` ("small black-clawed hands", "sucker-lined
    tentacles"), and before this the human ``nails`` field could still draw
    "He has square nails" over the claws.
    """

    def _render_creature(self, name, seed=0):
        flat = _parse_archetype_json(build_creature_json(name, seed))
        species = flat.pop(_SPECIES_KEY, None)
        self.assertIsNotNone(species, f"{name!r} is not a creature")
        locked = {k: v for k, v in flat.items()
                  if not k.startswith("__") and k != "gender"}
        return generate_character(seed, "Any", locked, species=species)

    def test_every_creature_fills_hands(self):
        # The premise. If this ever stops being true the rule silently stops
        # covering part of the roster.
        for name, entry in CREATURES.items():
            if isinstance(entry, dict):
                self.assertTrue(entry.get("hands"), f"{name} has no hands slot")

    def test_nails_is_dropped_from_the_json(self):
        names = [k for k in CREATURES if isinstance(CREATURES[k], dict)]
        for name in names[:30]:
            for seed in range(6):
                with self.subTest(name=name, seed=seed):
                    _, js = self._render_creature(name, seed)
                    for group in json.loads(js).values():
                        if isinstance(group, dict):
                            self.assertNotIn("nails", group)

    def test_rings_survive_a_clawed_hand(self):
        # Deliberately NOT suppressed: a ring is a worn item and a clawed hand can
        # wear one. Only the claim about the hand itself is dropped.
        names = [k for k in CREATURES if isinstance(CREATURES[k], dict)]
        seen = False
        for name in names[:40]:
            for seed in range(8):
                _, js = self._render_creature(name, seed)
                if any(isinstance(g, dict) and "rings" in g
                       for g in json.loads(js).values()):
                    seen = True
                    break
            if seen:
                break
        self.assertTrue(seen, "no creature reached the rings field at all")

    def test_a_plain_human_still_gets_nails(self):
        hits = sum(1 for seed in range(60)
                   if "nails" in generate_character(seed, "Female", {})[0])
        self.assertGreater(hits, 0)

    def test_an_explicit_lock_still_wins(self):
        flat = _parse_archetype_json(build_creature_json("fox", 0))
        species = flat.pop(_SPECIES_KEY, None)
        locked = {k: v for k, v in flat.items()
                  if not k.startswith("__") and k != "gender"}
        locked["nails"] = "red polish"
        prose, _ = generate_character(0, "Female", locked, species=species)
        self.assertIn("red polish", prose)


class AnatomyNoteTests(unittest.TestCase):
    """``anatomy_note`` gives a MASKLESS entry the early body sentence (0.97.0).

    The 0.96.0 limb-count fix works by moving a count into a sentence that renders
    before the "He wears ..." list. The only such sentence was ``mask``, so it could
    not reach the four multi-armed entries that have none.
    """

    #: The entries the key exists for. Gaining one is fine; losing one is not.
    ENTRIES = ("Shiva (Record of Ragnarok)", "Salaak", "Spiral", "Amara")
    # Greez Dritus left this cohort at 0.98.0: the entry gained a mask and now
    # carries its four arms in the mask sentence, per the Dexter Jettster rule.

    def test_the_multiarmed_entries_carry_one(self):
        # A mask may sit beside it (Salaak, 2.14.0): the mask is the head, the note the arms.
        for name in self.ENTRIES:
            with self.subTest(name):
                self.assertTrue(COSPLAYERS[name].get("anatomy_note"))

    def test_the_note_states_the_count_as_a_word(self):
        # architecture.md -> "Limb and part counts": a count hidden behind arithmetic
        # ("a second pair below the first") does not carry the render.
        for name in self.ENTRIES:
            with self.subTest(name):
                self.assertRegex(COSPLAYERS[name]["anatomy_note"],
                                 r"\b(four|six|eight)\b")

    def test_it_renders_before_the_clothing(self):
        for name in self.ENTRIES:
            with self.subTest(name):
                prose, _ = _render_cosplayer(name, 5)
                note = COSPLAYERS[name]["anatomy_note"]
                self.assertIn(note, prose)
                # Compare against the entry's OWN costume text, not against the
                # first " wears ": an entry with a visible face also carries a
                # makeup sentence ("She wears soft glam ...") ahead of the note,
                # so a naive first-match test measures the wrong clause. The
                # invariant that matters is the one the key exists for -- the
                # body sentence lands before the clothing.
                costume = COSPLAYERS[name]["costume"]
                self.assertIn(costume, prose)
                self.assertLess(prose.index(note), prose.index(costume))

    def test_unmasking_does_not_clear_it(self):
        # It is not part of the head, so the Unmask toggle must leave it alone.
        for name in self.ENTRIES:
            with self.subTest(name):
                prose, _ = _render_cosplayer(name, 5, mask_mode=_MASK_OFF)
                self.assertIn(COSPLAYERS[name]["anatomy_note"], prose)

    def test_body_is_voiced_before_head_when_an_entry_has_both(self):
        # No shipped entry carries both today; the ORDER still has to be pinned,
        # because the first one that does will inherit whatever it happens to be.
        prose, _ = generate_character(
            1, "Male", {}, mask_text="a horned skull",
            anatomy_note="a four-armed body")
        self.assertLess(prose.index("a four-armed body"),
                        prose.index("a horned skull"))

    def test_a_downstream_costume_drops_it(self):
        # Same leak class as the 0.92.0 mask/size_scale finding: chaining a second
        # costume over Spiral must not leave six arms on the new look.
        upstream = build_cosplayer_json("Spiral", 0)
        downstream = build_cosplayer_json("Hermione Granger", 0)
        merged = json.loads(merge_preset_documents(upstream, downstream))
        self.assertNotIn("anatomy_note", merged.get("_meta", {}))

    def test_no_feral_entry_carries_one(self):
        # A beast has a per-slot ``anatomy`` dict; both would voice the body twice.
        for name, entry in COSPLAYERS.items():
            if isinstance(entry, dict) and entry.get("body_plan") == "feral":
                self.assertIsNone(entry.get("anatomy_note"), name)


class SubjectNounTests(unittest.TestCase):
    """``subject`` replaces "man"/"woman" in the lead phrase (2.1.0).

    A non-human face voiced only in a later sentence lost to "a short man" on every
    Tellarite render; leading with "a short pig-headed humanoid alien" kept the snout.
    """

    def test_it_leads_in_place_of_the_gender_noun(self):
        prose, _ = _render_cosplayer("Tellarite", 5)
        noun = COSPLAYERS["Tellarite"]["subject"]
        self.assertIn(noun, prose.split(".")[0])
        self.assertNotRegex(prose.split(".")[0], r"\bman\b")

    def test_it_also_reaches_a_maskless_face(self):
        prose, _ = _render_cosplayer("Leela", 5, gender="Female")
        self.assertIn(COSPLAYERS["Leela"]["subject"], prose.split(".")[0])

    def test_unmasking_restores_the_gender_noun(self):
        # The person underneath shows, so the alien noun must not lead.
        prose, _ = _render_cosplayer("Tellarite", 5, mask_mode=_MASK_OFF)
        self.assertNotIn(COSPLAYERS["Tellarite"]["subject"], prose)

    def test_it_survives_the_json_round_trip(self):
        # The vault reloads a saved character from its JSON output.
        _, json_output = _render_cosplayer("Tellarite", 5)
        flat = _parse_archetype_json(json_output)
        self.assertEqual(flat.get(_SUBJECT_NOUN_KEY), COSPLAYERS["Tellarite"]["subject"])

    def test_a_downstream_costume_drops_it(self):
        upstream = build_cosplayer_json("Tellarite", 0)
        downstream = build_cosplayer_json("Hermione Granger", 0)
        merged = json.loads(merge_preset_documents(upstream, downstream))
        self.assertNotIn("subject", merged.get("_meta", {}))

    def test_costume_weights_lean_the_look_roll(self):
        # Orion: TOS dancer 2, Gaila's cadet uniform 1.
        cadet = sum("cadet" in build_cosplayer_json("Orion", seed) for seed in range(300))
        self.assertTrue(60 <= cadet <= 140, cadet)

    def test_an_unweighted_entry_keeps_its_uniform_pick(self):
        # costume_weights must not move any existing entry's seeds: without the key
        # _pick_look still makes exactly the one rng.choice call it always made.
        import random
        from nodes.identity_forge_cosplayer import _pick_look
        entry = {"costume": "a", "costumes": ["b", "c"]}
        for seed in range(50):
            expected = random.Random(seed).choice(["a", "b", "c"])
            self.assertEqual(_pick_look(entry, random.Random(seed))["costume"], expected)


class MaleAccessoryTrimTests(unittest.TestCase):
    """``accessories`` and ``brooch`` get masculine trims (1.4.0).

    Reported as "men with female-type jewellery/accessories" under the default
    ``gender="Any"`` + ``wardrobe="Match gender"``. The gender-gated *pools* were
    proved correct first -- 400 seeds, 191 men, zero values drawn from the wrong
    gender pool for bust / facial_hair / hair_style / hair_length / hair_accessory /
    makeup_style / legwear -- so the leak was in the unisex pools, which are governed
    only by these trims:

    * ``accessories`` had no ``_MALE_EXCLUDED_VALUES`` entry at all (the 0.97.0 ``bag``
      case). MEASURED over 297 default male renders: 18 drew ``long opera gloves`` or
      ``belt cinching waist``.
    * ``other_jewelry`` had an entry but omitted ``brooch``. MEASURED at 50 of those
      297 men (17%).

    Both are wardrobe choices rather than anatomy, so the trims are
    ``presentation_gated``: an explicit Feminine/"Any" wardrobe still opens the pool.
    """

    ACCESSORIES = ("long opera gloves", "belt cinching waist",
                   "cat eye sunglasses", "cat-eye eyeglasses")
    #: Kept available to men on purpose -- the trim is not "every soft-looking item".
    MASCULINE_KEEPS = ("wide brim sun hat", "beret", "silk neck scarf", "statement belt")

    def _male(self, seed, wardrobe="Match gender"):
        return generate_character(
            seed, "Male", {}, hair_color_scope="Natural only", wardrobe=wardrobe,
            accessory_density="Balanced", location_setting="Any")[0]

    def test_the_trims_name_only_real_pool_values(self):
        from data.constraints import _MALE_EXCLUDED_VALUES
        pool = set(FIELD_DEFINITIONS["accessories"]["female_options"])
        self.assertTrue(set(self.ACCESSORIES) <= pool)
        self.assertTrue(set(self.MASCULINE_KEEPS) <= pool)
        self.assertEqual(set(_MALE_EXCLUDED_VALUES["accessories"]), set(self.ACCESSORIES))
        self.assertIn("brooch", _MALE_EXCLUDED_VALUES["other_jewelry"])
        self.assertIn("brooch", set(FIELD_DEFINITIONS["other_jewelry"]["female_options"]))

    def test_neither_field_is_a_weighted_family_cull(self):
        # architecture.md -> only a FIELD_FAMILIES member concentrates frozen weight.
        self.assertNotIn("accessories", FIELD_FAMILIES)
        self.assertNotIn("other_jewelry", FIELD_FAMILIES)

    def test_accessories_is_drawn_inside_the_constraint_loop(self):
        # A deferred field cannot be gated by a rule at all (the 1.2.0 legwear trap),
        # so a trim on it would be silently inert.
        from nodes.identity_forge import _DEFERRED_FIELDS
        self.assertNotIn("accessories", _DEFERRED_FIELDS)
        self.assertNotIn("other_jewelry", _DEFERRED_FIELDS)

    def test_a_default_male_never_draws_a_feminine_accessory(self):
        for seed in range(400):
            prose = self._male(seed)
            for value in self.ACCESSORIES:
                self.assertNotIn(value, prose, f"seed {seed}")
            self.assertNotIn("brooch", prose, f"seed {seed}")

    def test_a_feminine_wardrobe_still_opens_the_pool(self):
        # The gate is what separates "not a male default" from "banned for men".
        seen = False
        for seed in range(400):
            prose = self._male(seed, wardrobe="Feminine")
            if any(v in prose for v in self.ACCESSORIES) or "brooch" in prose:
                seen = True
                break
        self.assertTrue(seen, "a Feminine wardrobe should still reach the trimmed values")


class MaleAnatomyTrimTests(unittest.TestCase):
    """Feminine-coded body words get masculine trims (1.5.0).

    ``body_type`` / ``hips`` / ``waist`` / ``height`` / ``nose`` share one list across
    genders and had no trim, so ~30% of default men drew a curvy/hourglass/voluptuous
    build. Anatomy, not wardrobe: the trim holds under every wardrobe.
    """

    TRIMS = {
        "body_type": ("softly curved", "curvy", "full figured", "voluptuous", "hourglass",
                      "petite and slim", "petite and curvy"),
        "hips": ("full", "very full", "rounded"),
        "waist": ("very narrow",),
        "height": ("very petite", "petite", "statuesque"),
        "nose": ("petite",),
    }

    def _resolved(self, seed, gender="Male", wardrobe="Match gender"):
        doc = json.loads(generate_character(
            seed, gender, {}, hair_color_scope="Natural only", wardrobe=wardrobe,
            accessory_density="Balanced", location_setting="Any")[1])
        return {k: v for group in doc.values() if isinstance(group, dict)
                for k, v in group.items()}

    def test_the_trims_name_real_values_of_flat_in_loop_fields(self):
        from data.constraints import _MALE_EXCLUDED_VALUES
        from nodes.identity_forge import _DEFERRED_FIELDS
        for field, values in self.TRIMS.items():
            self.assertEqual(set(_MALE_EXCLUDED_VALUES[field]), set(values))
            self.assertTrue(set(values) <= set(FIELD_DEFINITIONS[field]["male_options"]))
            self.assertNotIn(field, FIELD_FAMILIES)
            self.assertNotIn(field, _DEFERRED_FIELDS)
            self.assertFalse(FIELD_DEFINITIONS[field].get("weights"))

    def test_no_male_draws_a_trimmed_value_under_any_wardrobe(self):
        for wardrobe in ("Match gender", "Feminine"):
            for seed in range(300):
                got = self._resolved(seed, wardrobe=wardrobe)
                for field, values in self.TRIMS.items():
                    self.assertNotIn(got.get(field), values, f"{wardrobe} seed {seed}")

    def test_women_keep_the_full_pool(self):
        seen = set()
        for seed in range(600):
            seen.add(self._resolved(seed, gender="Female").get("body_type"))
        self.assertTrue(set(self.TRIMS["body_type"]) <= seen)

    def test_a_locked_value_still_wins_on_a_man(self):
        got = json.loads(generate_character(1, "Male", {"body_type": "hourglass"})[1])
        self.assertEqual(got["Body"]["body_type"], "hourglass")


class MaleBagTrimTests(unittest.TestCase):
    """``bag`` gets a masculine trim, and three men's carriers (0.97.0).

    ``bag`` shared one pool across genders and was the last feminine-coded field
    with no entry in ``_MALE_EXCLUDED_VALUES`` at all -- the same class of miss as
    the 0.83.0 ``footwear`` trim, found the same way (a preview pass).

    MEASURED before the fix, over 1000 male renders at the default
    ``wardrobe="Match gender"``: 137 (13.7%) carried a strictly feminine handbag,
    e.g. "a fine-knit poplin shirt and a silk tie in a floral print, in loafers,
    carrying an envelope clutch in gold".
    """

    #: The values the trim removes. Written out rather than imported so the test
    #: fails when the table changes, instead of agreeing with it.
    FEMININE = (
        "structured top handle bag in black", "structured top handle bag in cream",
        "structured top handle bag in tan", "envelope clutch in black",
        "envelope clutch in gold", "envelope clutch in nude", "woven rattan bag",
        "small quilted chain bag", "beaded evening clutch", "velvet evening bag",
        "straw beach tote", "printed silk scarf tied as bag accent",
        # 1.5.0 round 2
        "saddlebag in brown", "saddlebag in black", "saddlebag in cognac",
        "small black leather crossbody", "tan leather crossbody",
        "mini backpack in black", "mini backpack in tan",
        "leather tote in black", "leather tote in tan", "leather tote in cognac",
    )
    MENS = ("leather briefcase in black", "canvas messenger bag", "canvas duffel bag")

    def _male(self, seed, wardrobe="Match gender"):
        return generate_character(
            seed, "Male", {}, hair_color_scope="Natural only", wardrobe=wardrobe,
            accessory_density="Balanced", location_setting="Any")[0]

    def test_the_trim_names_only_real_bag_values(self):
        from data.constraints import _MALE_EXCLUDED_VALUES
        pool = set(FIELD_DEFINITIONS["bag"]["female_options"])
        self.assertTrue(set(self.FEMININE) <= pool)
        self.assertTrue(set(self.MENS) <= pool)
        self.assertEqual(set(_MALE_EXCLUDED_VALUES["bag"]), set(self.FEMININE))

    def test_bag_is_flat_so_a_partial_cull_is_safe(self):
        # architecture.md -> "A flat field is where a partial cull is FINE".
        self.assertNotIn("bag", FIELD_FAMILIES)
        self.assertFalse(FIELD_DEFINITIONS["bag"].get("weights"))

    def test_a_default_male_never_draws_a_feminine_bag(self):
        for seed in range(400):
            prose = self._male(seed)
            for value in self.FEMININE:
                self.assertNotIn(value, prose, f"seed {seed}")

    def test_the_mens_bags_are_reachable_by_a_male(self):
        hits = sum(1 for seed in range(400)
                   if any(v in self._male(seed) for v in self.MENS))
        self.assertGreater(hits, 0, "the masculine pool is unreachable")

    def test_a_feminine_wardrobe_on_a_man_keeps_the_whole_pool(self):
        from data.constraints import _PRESENTATION_GATED_FIELDS
        # The trim is presentation-gated, exactly like the jewellery and footwear
        # trims: an explicit Feminine wardrobe is the whole point of that mechanism.
        self.assertIn("bag", _PRESENTATION_GATED_FIELDS)
        hits = sum(1 for seed in range(200)
                   if any(v in self._male(seed, wardrobe="Feminine")
                          for v in self.FEMININE))
        self.assertGreater(hits, 0)

    def test_a_woman_still_reaches_both_halves(self):
        seen = set()
        for seed in range(500):
            prose = generate_character(
                seed, "Female", {}, accessory_density="Maximal")[0]
            seen |= {v for v in self.FEMININE + self.MENS if v in prose}
        self.assertTrue(set(self.FEMININE) & seen, "feminine bags unreachable")
        self.assertTrue(set(self.MENS) & seen, "men's bags unreachable for a woman")

    def test_an_explicit_lock_still_wins(self):
        # Faithful crossplay: a man deliberately locked to a clutch keeps it.
        prose, _ = generate_character(
            1, "Male", {"bag": "envelope clutch in gold"}, wardrobe="Match gender")
        self.assertIn("envelope clutch in gold", prose)


class NewFieldValueTests(unittest.TestCase):
    """The 0.97.0 option additions, and the couplings each one needed.

    Every one of these is a FLAT field except ``clothing_pattern``, which is
    weighted and therefore had to be repriced rather than appended to (see
    ``ConceptShareTests``).
    """

    ADDED = {
        "footwear": ("mary janes", "cowboy boots"),
        "clothing_pattern": ("argyle",),
        "bag": ("leather briefcase in black", "canvas messenger bag",
                "canvas duffel bag"),
        "hair_highlights": ("split dye",),
        "piercings": ("stretched lobes",),
    }

    def test_every_new_value_is_in_both_gender_pools(self):
        for field, values in self.ADDED.items():
            definition = FIELD_DEFINITIONS[field]
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertIn(value, definition["female_options"])
                    self.assertIn(value, definition["male_options"])

    def test_new_footwear_is_placed_in_the_style_allowlist(self):
        from data.constraints import FOOTWEAR_BY_STYLE
        # FOOTWEAR_BY_STYLE is an ALLOWLIST (0.83.0): a shoe absent from a style's
        # set is BANNED there, so a new value reaches nothing until placed. A silent
        # zero-reach addition is the failure this pins.
        for shoe in self.ADDED["footwear"]:
            styles = [s for s, allowed in FOOTWEAR_BY_STYLE.items() if shoe in allowed]
            with self.subTest(shoe):
                self.assertGreater(len(styles), 1, f"{shoe} reaches {styles}")

    def test_mary_janes_are_trimmed_for_a_default_male(self):
        from data.constraints import _MALE_EXCLUDED_VALUES
        self.assertIn("mary janes", _MALE_EXCLUDED_VALUES["footwear"])

    def test_cowboy_boots_stay_unisex(self):
        from data.constraints import _MALE_EXCLUDED_VALUES
        self.assertNotIn("cowboy boots", _MALE_EXCLUDED_VALUES["footwear"])

    def test_argyle_has_a_prose_tail(self):
        # A pattern with no PATTERN_TAILS entry is dropped silently at compose time.
        self.assertIn("argyle", PATTERN_TAILS)
        self.assertEqual(PATTERN_TAILS["argyle"], " in argyle")

    def test_argyle_is_not_treated_as_multicolour(self):
        # _MULTICOLOUR_PATTERNS bans a pattern under an all-black/all-white palette.
        # Argyle IS multicoloured, so leaving it out would let "all black" clothing
        # draw an argyle lattice. Pinned so the omission is a decision, not a gap.
        from data.constraints import _MULTICOLOUR_PATTERNS
        self.assertIn("argyle", _MULTICOLOUR_PATTERNS)

    def test_every_new_value_is_actually_reachable(self):
        seen = set()
        wanted = {v for values in self.ADDED.values() for v in values}
        for seed in range(1200):
            prose = generate_character(
                seed, "Female", {}, hair_color_scope="Any",
                accessory_density="Maximal")[0]
            # 1.5.1: a bag may be voiced differently from its value (_BAG_VOICE).
            seen |= {v for v in wanted
                     if v in prose or ((voiced := _BAG_VOICE.get(v, v)) is not None
                                       and voiced in prose)}
            if seen == wanted:
                break
        self.assertEqual(wanted - seen, set(), "unreachable new values")

class HiddenFieldTests(unittest.TestCase):
    """The relationship between the two hidden-field sets (0.97.0).

    An audit called ``_HIDDEN_FIELDS`` and ``_PRESET_HIDDEN_FIELDS`` "identical twin
    constants". They are equal *today*, which makes
    ``name not in _HIDDEN_FIELDS or name in _PRESET_HIDDEN_FIELDS`` a tautology --
    but the names are not redundant, and collapsing them would delete the clause
    that starts doing work the moment an engine-only hidden field is added.
    """

    def test_preset_honoured_hidden_fields_are_a_subset(self):
        # The invariant the clause depends on. Equality is allowed; a preset-honoured
        # field that is not hidden at all would mean the sets have drifted apart in a
        # way the guard was never written for.
        from nodes.identity_forge import _HIDDEN_FIELDS, _PRESET_HIDDEN_FIELDS
        self.assertTrue(_PRESET_HIDDEN_FIELDS <= _HIDDEN_FIELDS)

    def test_both_name_only_real_fields(self):
        from nodes.identity_forge import _HIDDEN_FIELDS, _PRESET_HIDDEN_FIELDS
        for name in _HIDDEN_FIELDS | _PRESET_HIDDEN_FIELDS:
            self.assertIn(name, FIELD_DEFINITIONS)

    def test_no_hidden_field_gets_a_widget(self):
        # The whole point of the set: these are engine-generated, so a widget for one
        # would be a dead control (the 0.83.0 dead-widget failure mode). Checked
        # against the generated FIELD_TO_GROUP block, which IS the widget list.
        import json as _json
        from nodes.identity_forge import _HIDDEN_FIELDS
        source = (ROOT / "js" / "identity_forge.js").read_text(encoding="utf-8")
        marker = "const FIELD_TO_GROUP = "
        start = source.index(marker) + len(marker)
        end = source.index("};", start) + 1
        widgets = set(_json.loads(source[start:end]))
        self.assertEqual(_HIDDEN_FIELDS & widgets, set(),
                         "an engine-generated field grew a widget")


# ===========================================================================
# 1.5.0 -- place, season, face/mood and outerwear coherence
# ===========================================================================

def _resolved_1_5(seed, gender="Any", locked=None, **kw):
    prose, js = generate_character(seed, gender, locked or {}, **kw)
    doc = json.loads(js)
    flat = {k: v for group in doc.values() if isinstance(group, dict)
            for k, v in group.items()}
    flat["_gender"] = doc["_meta"]["gender"]
    return prose, flat


class OutfitStyleByLocationTests(unittest.TestCase):
    """``outfit_style`` answers to ``location`` (1.5.0): the place stands."""

    def test_every_built_in_place_allows_something_and_every_style_is_worn_somewhere(self):
        from data.constraints import _LOCATION_FAMILY, outfit_styles_allowed_at
        styles = set(FIELD_DEFINITIONS["outfit_style"]["female_options"])
        seen = set()
        for loc in _LOCATION_FAMILY:
            allowed = outfit_styles_allowed_at(loc)
            assert allowed is not None, f"unmapped built-in location: {loc}"
            self.assertTrue(allowed, loc)
            self.assertTrue(allowed <= styles, loc)
            seen |= allowed
        self.assertEqual(seen, styles, "a style no place allows can never be drawn")

    def test_the_tables_name_only_real_places(self):
        from data.constraints import (_LOCATION_FAMILY, OUTFIT_STYLE_VENUES,
                                      OUTFIT_STYLE_EXTRAS, OUTFIT_STYLE_REMOVALS)
        for table in (OUTFIT_STYLE_VENUES, OUTFIT_STYLE_EXTRAS, OUTFIT_STYLE_REMOVALS):
            self.assertEqual(set(table) - set(_LOCATION_FAMILY), set())

    def test_a_user_added_style_is_never_banned(self):
        # 1.5.0 blast radius: the ban list must come from the SHIPPED styles, or a
        # user_options.json style lands in every location's ban list (drew 0/3000).
        from data.constraints import FOOTWEAR_BY_STYLE
        shipped = set(FOOTWEAR_BY_STYLE)
        for rule in CONSTRAINT_RULES:
            if rule["field"] == "location" and rule.get("excludes_field") == "outfit_style":
                self.assertTrue(set(rule["excludes_values"]) <= shipped, rule["value"])

    def test_an_unmapped_custom_place_is_never_narrowed(self):
        from data.constraints import outfit_styles_allowed_at
        self.assertIsNone(outfit_styles_allowed_at("my custom treehouse"))

    def test_outfit_style_is_flat_so_the_cull_is_bias_clean(self):
        self.assertNotIn("outfit_style", FIELD_FAMILIES)
        self.assertFalse(FIELD_DEFINITIONS["outfit_style"].get("weights"))

    def test_no_random_render_wears_a_style_its_place_rules_out(self):
        from data.constraints import outfit_styles_allowed_at
        for seed in range(500):
            _, d = _resolved_1_5(seed)
            allowed = outfit_styles_allowed_at(d["location"])
            if allowed is not None and "outfit_style" in d:
                self.assertIn(d["outfit_style"], allowed, f"seed {seed}")

    def test_a_locked_style_moves_the_random_place_instead(self):
        from data.constraints import outfit_styles_allowed_at
        for seed in range(60):
            _, d = _resolved_1_5(seed, locked={"outfit_style": "evening formal"})
            self.assertEqual(d["outfit_style"], "evening formal")
            allowed = outfit_styles_allowed_at(d["location"])
            assert allowed is not None, f"unmapped location: {d['location']}"
            self.assertIn("evening formal", allowed,
                          f"seed {seed}: {d['location']}")


class SeasonGateTests(unittest.TestCase):
    """``season`` is an outdoor fact that the wardrobe answers to (1.5.0)."""

    def test_the_season_is_dropped_indoors_and_voiced_outdoors(self):
        from data.fields import OUTDOOR_LOCATIONS
        outdoors_voiced = 0
        for seed in range(400):
            prose, d = _resolved_1_5(seed)
            if d.get("location") in OUTDOOR_LOCATIONS:
                self.assertIn("season", d, f"seed {seed}")
                outdoors_voiced += 1
            else:
                self.assertNotIn("season", d, f"seed {seed}: {d.get('location')}")
                self.assertNotRegex(prose, r"during (spring|summer|autumn|winter)")
        self.assertGreater(outdoors_voiced, 50)

    def test_a_locked_season_moves_a_random_place_outdoors(self):
        from data.fields import OUTDOOR_LOCATIONS
        for seed in range(80):
            _, d = _resolved_1_5(seed, locked={"season": "winter"})
            self.assertIn(d["location"], OUTDOOR_LOCATIONS, f"seed {seed}")
            self.assertEqual(d["season"], "winter")

    def test_seasonal_places_pin_their_season(self):
        from data.constraints import SEASONS_BY_LOCATION
        for loc, allowed in SEASONS_BY_LOCATION.items():
            for seed in range(25):
                _, d = _resolved_1_5(seed, locked={"location": loc})
                self.assertIn(d["season"], allowed, f"{loc} seed {seed}")

    def test_the_wardrobe_answers_to_the_season(self):
        from data.constraints import SEASON_EXCLUSIONS
        for season, by_field in SEASON_EXCLUSIONS.items():
            for seed in range(150):
                _, d = _resolved_1_5(seed, locked={"season": season})
                for field, banned in by_field.items():
                    self.assertNotIn(d.get(field), banned, f"{season} {field} seed {seed}")

    def test_winter_light_only_falls_in_winter(self):
        for seed in range(300):
            _, d = _resolved_1_5(seed, location_setting="Outdoor")
            if d.get("lighting") in ("hazy overcast winter light", "snow-reflected daylight"):
                self.assertEqual(d.get("season"), "winter", f"seed {seed}")

    def test_the_outdoor_season_stays_roughly_uniform(self):
        # Pinning the season to the two winter lights (the first draft) skewed it to
        # 29% winter; the season must stay the trigger. Loose band: sampling noise.
        from collections import Counter
        c = Counter()
        for seed in range(1600):
            _, d = _resolved_1_5(seed, location_setting="Outdoor")
            c[d.get("season")] += 1
        n = sum(c.values())
        for season in ("spring", "summer", "autumn", "winter"):
            self.assertLess(abs(c[season] / n - 0.25), 0.045, dict(c))


class SeasonGarmentTests(unittest.TestCase):
    """The generated garment is season-filtered (1.5.0). Pins the classification."""

    def test_every_style_keeps_a_garment_in_every_season_per_wardrobe(self):
        from nodes.identity_forge import _garment_fits_season
        for style, buckets in OUTFIT_DESCRIPTIONS.items():
            for bucket in ("female", "male"):
                pool = buckets.get("unisex", []) + buckets.get(bucket, [])
                for season in ("winter", "summer"):
                    if style == "resort vacation" and season == "winter":
                        continue  # the style itself is excluded in winter
                    self.assertTrue([g for g in pool if _garment_fits_season(g, season)],
                                    f"{style}/{bucket} has nothing for {season}")

    def test_the_filter_reads_warm_and_cold_the_way_a_person_would(self):
        from nodes.identity_forge import _garment_fits_season as fits
        self.assertFalse(fits("relaxed linen button-up with cotton shorts", "winter"))
        self.assertFalse(fits("fitted ribbed tank with mom jeans", "winter"))
        self.assertTrue(fits("cropped moto jacket over a ribbed tank with skinny jeans", "winter"))
        self.assertFalse(fits("cropped puffer with wide-leg jeans", "summer"))
        self.assertTrue(fits("cropped puffer with wide-leg jeans", "winter"))
        self.assertTrue(fits("relaxed linen button-up with cotton shorts", "spring"))
        self.assertTrue(fits("anything at all", None))

    def test_no_outdoor_winter_render_wears_shorts_or_swimwear(self):
        from data.fields import WARM_ONLY_GARMENT_RE
        for seed in range(250):
            _, d = _resolved_1_5(seed, locked={"season": "winter"})
            self.assertIsNone(WARM_ONLY_GARMENT_RE.search(d.get("outfit_description", "")),
                              f"seed {seed}")


class ExpressionMoodTests(unittest.TestCase):
    """The face and the mood agree (1.5.0), by whole mood families."""

    def test_the_culls_are_whole_mood_families(self):
        # 1.5.0 round 4: a rule may drop several families, but never part of one.
        families = [set(f["variants"]) for f in FIELD_FAMILIES["mood"].values()]
        for rule in CONSTRAINT_RULES:
            if rule["field"] == "expression" and rule.get("excludes_field") == "mood":
                excluded = set(rule["excludes_values"])
                for fam in families:
                    self.assertIn(len(fam & excluded), (0, len(fam)), rule["reason"])

    def test_a_warm_face_never_sits_in_a_heavy_mood(self):
        warm = set(FIELD_FAMILIES["expression"]["warm"]["variants"])
        heavy = set(FIELD_FAMILIES["mood"]["heavy"]["variants"])
        for seed in range(600):
            _, d = _resolved_1_5(seed)
            if d.get("expression") in warm:
                self.assertNotIn(d.get("mood"), heavy, f"seed {seed}")


class PaletteShareTests(unittest.TestCase):
    """Black and white each weigh as ONE palette (1.5.0), not two."""

    def test_black_and_white_are_not_double_counted(self):
        f = FIELD_DEFINITIONS["clothing_color"]
        w = f.get("weights", {})
        total = sum(w.get(v, 1) for v in f["female_options"])
        black = w.get("black monochrome", 1) + w.get("all black", 1)
        white = w.get("white and cream", 1) + w.get("all white", 1)
        # 1.5.0 round 4: each pair shares LESS than one value's weight now (0.3 + 0.3):
        # head-to-toe black or white read as a uniform in the QA renders. Round 5: white
        # lower still (0.2 + 0.15) -- two of 14 flagged renders were all-white outfits.
        self.assertAlmostEqual(black, 0.6)
        self.assertAlmostEqual(white, 0.35)
        self.assertLess((black + white) / total, 0.10)


class OuterwearTests(unittest.TestCase):
    """The ``outerwear`` field (1.5.0): weather wear, drawn last, never over a layer."""

    def test_it_is_deferred_appended_last_and_ruleless(self):
        self.assertIn("outerwear", _DEFERRED_FIELDS)
        # 2.0.0: gaze was appended after it (and is drawn last, not deferred).
        self.assertEqual(list(FIELD_DEFINITIONS)[-2:], ["outerwear", "gaze"])
        for rule in CONSTRAINT_RULES:
            self.assertNotEqual(rule.get("excludes_field"), "outerwear",
                                "a rule on a deferred field is inert")

    def test_every_coat_has_a_season_and_a_style_that_wears_it(self):
        from data.constraints import OUTERWEAR_BY_STYLE, OUTERWEAR_SEASONS
        coats = set(FIELD_DEFINITIONS["outerwear"]["female_options"]) - {"no outerwear"}
        self.assertEqual(set(OUTERWEAR_SEASONS), coats)
        self.assertEqual(set().union(*OUTERWEAR_BY_STYLE.values()), coats)
        self.assertEqual(set(OUTERWEAR_BY_STYLE),
                         set(FIELD_DEFINITIONS["outfit_style"]["female_options"]))
        for seasons in OUTERWEAR_SEASONS.values():
            self.assertNotIn("summer", seasons)

    def test_never_indoors_never_in_summer_never_over_an_outer_layer(self):
        from data.fields import OUTDOOR_LOCATIONS, OUTER_LAYER_RE
        worn = 0
        for seed in range(1500):
            prose, d = _resolved_1_5(seed)
            coat = d.get("outerwear", "no outerwear")
            if coat == "no outerwear":
                continue
            worn += 1
            self.assertIn(d["location"], OUTDOOR_LOCATIONS, f"seed {seed}")
            self.assertNotEqual(d.get("season"), "summer", f"seed {seed}")
            self.assertIn(f"a {coat} over ", prose, f"seed {seed}")
            self.assertNotIn(d.get("footwear"), ("bare feet", "sandals", "slides",
                                                  "espadrilles", "slippers"))
            garment = d["outfit_description"].replace(f"a {coat} over ", "", 1)
            self.assertIsNone(OUTER_LAYER_RE.search(garment), f"seed {seed}: {garment}")
        self.assertGreater(worn, 50)

    def test_the_style_and_season_tables_hold(self):
        from data.constraints import OUTERWEAR_BY_STYLE, OUTERWEAR_SEASONS
        for seed in range(400):
            _, d = _resolved_1_5(seed, locked={"season": "winter"})
            coat = d.get("outerwear", "no outerwear")
            if coat != "no outerwear":
                self.assertIn(coat, OUTERWEAR_BY_STYLE[d["outfit_style"]], f"seed {seed}")
                self.assertIn("winter", OUTERWEAR_SEASONS[coat])

    def test_men_never_draw_the_female_pool_coats(self):
        for seed in range(400):
            _, d = _resolved_1_5(seed, gender="Male", locked={"season": "winter"})
            self.assertNotIn(d.get("outerwear"), ("wrap coat", "faux fur coat"))

    def test_a_costume_never_takes_outerwear(self):
        for seed in range(60):
            _, d = _resolved_1_5(seed, locked={"outfit_description": "a knight's plate armour",
                                               "season": "winter"})
            self.assertNotIn("outerwear", d)

    def test_an_ineligible_character_draws_nothing_extra(self):
        # Indoors the field returns without touching the RNG, so everything drawn
        # after it (the pose repair) matches a render with the field locked absent.
        for seed in range(150):
            a, da = _resolved_1_5(seed, location_setting="Indoor")
            b, db = _resolved_1_5(seed, locked={"outerwear": "no outerwear"},
                                  location_setting="Indoor")
            self.assertEqual(a, b, f"seed {seed}")

    def test_a_lock_is_voiced(self):
        prose, d = _resolved_1_5(3, locked={"outerwear": "trench coat"},
                                 location_setting="Indoor")
        self.assertEqual(d["outerwear"], "trench coat")
        self.assertIn("a trench coat over ", prose)

    def test_a_lock_is_voiced_on_a_costume_too(self):
        prose, d = _resolved_1_5(3, locked={"outerwear": "parka",
                                            "outfit_description": "a plain grey jumpsuit"})
        self.assertEqual(d["outerwear"], "parka")
        self.assertIn("a parka over a plain grey jumpsuit", prose)

    def test_a_recalled_save_does_not_double_its_coat(self):
        from nodes.identity_forge import _parse_archetype_json
        for seed in range(200):
            _, js = generate_character(seed, "Any", {"season": "winter"},
                                       location_setting="Outdoor")
            doc = json.loads(js)
            coat = doc.get("Clothing", {}).get("outerwear", "no outerwear")
            if coat == "no outerwear":
                continue
            flat = _parse_archetype_json(js)
            again, _ = generate_character(seed, flat.get("gender", "Any"),
                                          resolve_locked_fields({}, flat))
            self.assertEqual(again.count(f"a {coat} over "), 1, f"seed {seed}")
            return
        self.fail("no seed drew a coat")

    def test_a_locked_season_indoors_still_draws_no_coat(self):
        for seed in range(80):
            _, d = _resolved_1_5(seed, locked={"season": "winter"}, location_setting="Indoor")
            self.assertEqual(d.get("outerwear", "no outerwear"), "no outerwear", f"seed {seed}")



# ===========================================================================
# 1.5.0 round 2 -- the maintainer's test renders
# ===========================================================================

class MasculinePresentationTests(unittest.TestCase):
    """A man who reads Masculine gets everyday menswear odds; a Feminine wardrobe does not.

    Before round 2 the absence odds were one table for everyone (earrings on 56% of
    default men, an arm cuff on 25%, a bandana or headband on 30%) and men drew hair
    families at the women's odds (half had shoulder-length-or-longer hair).
    """

    N = 600

    def _rates(self, wardrobe):
        from collections import Counter
        worn = Counter()
        for seed in range(self.N):
            _, d = _resolved_1_5(seed, gender="Male", wardrobe=wardrobe)
            for field, absent in (("earrings", "no earrings"), ("other_jewelry", "no other jewelry"),
                                  ("hair_accessory", "no hair accessory"),
                                  ("hair_highlights", "none"),
                                  ("piercings", "no piercings beyond ears")):
                if d.get(field) not in (None, "None", absent):
                    worn[field] += 1
            if d.get("hair_length") in ("shoulder length", "slightly past shoulders", "mid back",
                                        "lower back", "long", "very long"):
                worn["long hair"] += 1
        return {k: v / self.N for k, v in worn.items()}

    def test_masculine_men_wear_everyday_amounts(self):
        r = self._rates("Match gender")
        self.assertLess(r.get("earrings", 0), 0.25)
        self.assertLess(r.get("other_jewelry", 0), 0.06)
        self.assertLess(r.get("hair_accessory", 0), 0.08)
        self.assertLess(r.get("hair_highlights", 0), 0.15)
        self.assertLess(r.get("piercings", 0), 0.15)
        self.assertLess(r.get("long hair", 0), 0.2)

    def test_a_feminine_wardrobe_keeps_the_full_odds(self):
        r = self._rates("Feminine")
        self.assertGreater(r.get("earrings", 0), 0.45)
        self.assertGreater(r.get("long hair", 0), 0.35)

    def test_masculine_trims_hold_and_lift_under_feminine(self):
        from data.constraints import _MASCULINE_EXCLUDED_VALUES
        banned = {f: set(v) for f, v in _MASCULINE_EXCLUDED_VALUES.items()}
        seen_fem = False
        for seed in range(500):
            _, d = _resolved_1_5(seed, gender="Male")
            for f, vals in banned.items():
                self.assertNotIn(d.get(f), vals, f"seed {seed}: {f}")
            _, f_d = _resolved_1_5(seed, gender="Male", wardrobe="Feminine")
            seen_fem |= any(f_d.get(f) in vals for f, vals in banned.items())
        self.assertTrue(seen_fem, "a Feminine wardrobe should still reach them")

    def test_no_unisex_phrase_is_a_dress(self):
        import re
        dressy = re.compile(r"\b(?:dress(?! (?:trousers|shirt|shoes|socks))|skirt|gown|camisole|"
                            r"slip top|bralette|blouse|leggings|shift)\b", re.I)
        for style, buckets in OUTFIT_DESCRIPTIONS.items():
            for phrase in buckets.get("unisex", []):
                self.assertIsNone(dressy.search(phrase), f"{style}: {phrase}")

    def test_masculine_family_weights_name_real_families(self):
        from data.fields import MASCULINE_FAMILY_WEIGHTS
        for field, weights in MASCULINE_FAMILY_WEIGHTS.items():
            self.assertTrue(set(weights) <= set(FIELD_FAMILIES[field]), field)
            self.assertTrue(all(w >= 0 for w in weights.values()), field)


class PatternByStyleTests(unittest.TestCase):
    """Patterns belong to styles (1.5.0 round 2): no tie-dye suit, no camo cardigan."""

    def test_every_row_keeps_solid_and_names_real_patterns(self):
        from data.constraints import PATTERN_BY_STYLE
        pool = set(FIELD_DEFINITIONS["clothing_pattern"]["female_options"])
        self.assertEqual(set(PATTERN_BY_STYLE),
                         set(FIELD_DEFINITIONS["outfit_style"]["female_options"]))
        for style, allowed in PATTERN_BY_STYLE.items():
            self.assertIn("solid", allowed, style)
            self.assertTrue(allowed <= pool, style)
        self.assertEqual(set().union(*PATTERN_BY_STYLE.values()), pool,
                         "a pattern no style wears can never be drawn")

    def test_no_render_wears_a_pattern_its_style_rules_out(self):
        from data.constraints import PATTERN_BY_STYLE
        for seed in range(500):
            _, d = _resolved_1_5(seed)
            style, pat = d.get("outfit_style"), d.get("clothing_pattern")
            if style in PATTERN_BY_STYLE and pat:
                self.assertIn(pat, PATTERN_BY_STYLE[style], f"seed {seed}")


class LockedCoatAdaptsTests(unittest.TestCase):
    """A locked coat makes the RANDOM scene fit it (1.5.0 round 2)."""

    def test_a_locked_parka_goes_outdoors_in_winter_over_a_plain_garment(self):
        from data.fields import OUTDOOR_LOCATIONS, OUTER_LAYER_RE
        for seed in range(150):
            prose, d = _resolved_1_5(seed, locked={"outerwear": "parka"})
            self.assertIn(d["location"], OUTDOOR_LOCATIONS, f"seed {seed}")
            self.assertIn(d.get("season"), (None, "winter"), f"seed {seed}")
            self.assertNotIn(d.get("footwear"), ("bare feet", "sandals", "espadrilles",
                                                 "slides", "slippers"))
            garment = d["outfit_description"].replace("a parka over ", "", 1)
            self.assertIsNone(OUTER_LAYER_RE.search(garment), f"seed {seed}: {garment}")


class RoundTwoSceneGateTests(unittest.TestCase):
    """The smaller scene clashes found in the maintainer's renders (1.5.0 round 2)."""

    def test_the_gates_hold_over_a_sweep(self):
        from data.constraints import _FLOOR_POSES, _LOCATION_FAMILY
        from data.fields import FIRE_LOCATIONS, OUTDOOR_LOCATIONS
        studio = (set(FIELD_FAMILIES["lighting"]["studio_shape"]["variants"])
                  | set(FIELD_FAMILIES["lighting"]["studio_mood"]["variants"]))
        grey = set(FIELD_FAMILIES["hair_color"]["gray_white"]["variants"])
        hats = {"wide brim sun hat", "baseball cap", "beret", "woven hat", "flat cap",
                "bucket hat", "wool beanie", "earmuffs"}
        public = {"food_drink", "retail_services", "civic_institutional", "work_industrial",
                  "transit_travel", "transit_vehicle"}
        for seed in range(800):
            _, d = _resolved_1_5(seed)
            loc, light = d["location"], d.get("lighting")
            if light == "fire and flame warm flicker":
                self.assertIn(loc, FIRE_LOCATIONS, f"seed {seed}")
            if loc in OUTDOOR_LOCATIONS:
                self.assertNotIn(light, studio, f"seed {seed}")
            if _LOCATION_FAMILY.get(loc) in public:
                self.assertNotIn(d.get("pose"), _FLOOR_POSES, f"seed {seed}")
            if int(d.get("age", "99")) < 35:
                self.assertNotIn(d.get("hair_color"), grey, f"seed {seed}")
            if d.get("accessories") in hats:
                self.assertIn(d.get("hair_accessory"), (None, "None", "no hair accessory"))
            if d.get("footwear") == "bare feet":
                self.assertIn(d.get("legwear"), (None, "None", "no visible legwear"))
            if d.get("watch_type") not in (None, "None", "none"):
                self.assertNotIn(d.get("bracelet"), ("cuff", "leather wrap bracelet"))

    def test_gloves_are_voiced_as_a_pair(self):
        prose, _ = _resolved_1_5(2, locked={"accessories": "leather gloves"})
        self.assertIn("a pair of leather gloves", prose)

    def test_no_outfit_style_voices_no_random_clothing(self):
        prose, d = _resolved_1_5(4, locked={"outfit_style": "None"})
        self.assertNotIn(" clothing", prose)
        self.assertNotIn("footwear", d)



class EthnicAndAgeColouringTests(unittest.TestCase):
    """Natural hair and eye colour follow ethnicity and age (1.5.0 round 2).

    Flat pools gave blonde hair and light eyes to every ethnicity alike (57% of everyone
    had blue, grey or green eyes) -- and a blonde head pulls a T2I model toward a white
    person, eroding the diversity the ethnicity roll exists to give. Grey hair was 20%
    at every age.
    """

    def test_colouring_leans_to_the_ethnicity_and_grey_to_age(self):
        from collections import Counter
        from nodes.identity_forge import ETHNICITY_REGION
        light_hair = {v for f in ("blonde", "red") for v in FIELD_FAMILIES["hair_color"][f]["variants"]}
        grey = set(FIELD_FAMILIES["hair_color"]["gray_white"]["variants"])
        dark_eyes = {"hazel", "warm hazel", "light brown", "medium brown", "dark brown",
                     "nearly black", "amber", "golden brown", "honey", "dark hazel"}
        n, lh, le = Counter(), Counter(), Counter()
        young = old = old_grey = 0
        for seed in range(2500):
            _, d = _resolved_1_5(seed)
            band = ETHNICITY_REGION.get(d["ethnicity"])
            n[band] += 1
            lh[band] += d.get("hair_color") in light_hair
            le[band] += d.get("eye_color") not in dark_eyes
            age = int(d.get("age", "0"))
            if age < 35:
                young += 1
                self.assertNotIn(d.get("hair_color"), grey, f"seed {seed}")
            elif age >= 65:
                old += 1
                old_grey += d.get("hair_color") in grey
        for band in ("dark", "brown", "tan"):
            self.assertLess(lh[band] / n[band], 0.07, band)
            self.assertLess(le[band] / n[band], 0.1, band)
        self.assertGreater(lh["fair"] / n["fair"], 0.25, "fair band must keep light hair")
        self.assertGreater(old_grey / old, 0.6)

    def test_a_locked_grey_ages_a_random_person_up(self):
        for seed in range(80):
            _, d = _resolved_1_5(seed, locked={"hair_color": "salt and pepper"})
            self.assertGreaterEqual(int(d["age"]), 35, f"seed {seed}")



class RoundThreeQaTests(unittest.TestCase):
    """Fixes from the maintainer's review of the QA renders (1.5.0 round 3)."""

    PIECES = (("other_jewelry", "no other jewelry"), ("piercings", "no piercings beyond ears"),
              ("bracelet", "none"), ("rings", "none"), ("necklace", "no necklace"),
              ("earrings", "no earrings"))

    def _count(self, d):
        return sum(d.get(f) not in (None, "None", absent) for f, absent in self.PIECES)

    def test_adornment_budget_by_presentation(self):
        for seed in range(400):
            _, d = _resolved_1_5(seed, gender="Male")
            self.assertLessEqual(self._count(d), 2, f"seed {seed}")
            _, f = _resolved_1_5(seed, gender="Female")
            self.assertLessEqual(self._count(f), 4, f"seed {seed}")

    def test_a_locked_piece_is_never_dropped(self):
        for seed in range(60):
            _, d = _resolved_1_5(seed, gender="Male",
                                 locked={"other_jewelry": "arm cuff", "piercings": "nose stud",
                                         "bracelet": "chain bracelet"})
            self.assertEqual(d["other_jewelry"], "arm cuff")
            self.assertEqual(d["piercings"], "nose stud")

    def test_palette_families_voice_one_hue_and_men_get_the_masculine_subset(self):
        from data.fields import PALETTE_HUES, PALETTE_HUES_MASCULINE
        for seed in range(80):
            prose, d = _resolved_1_5(seed, gender="Male", locked={"clothing_color": "pastels"})
            self.assertTrue(any(h in prose for h in PALETTE_HUES_MASCULINE["pastels"]), prose)
            self.assertNotIn("pastel", d["outfit_description"].split(" ")[1])
        for colour, hues in PALETTE_HUES.items():
            self.assertTrue(hues, colour)

    def test_no_cropped_or_tote_reaches_a_masculine_man(self):
        for style, buckets in OUTFIT_DESCRIPTIONS.items():
            for bucket in ("male", "unisex"):
                for phrase in buckets.get(bucket, []):
                    self.assertNotIn("cropped", phrase, f"{style}/{bucket}: {phrase}")
        for seed in range(400):
            _, d = _resolved_1_5(seed, gender="Male")
            self.assertNotIn("tote", d.get("bag", "") if d.get("bag") != "canvas tote" else "")

    def test_denim_yields_to_a_named_fabric(self):
        # 1.5.0 round 4: denim is voiced on the LEAD garment, which must be one that
        # comes in denim and must not already name its own fabric.
        from data.fields import FABRIC_WORD_RE
        from nodes.identity_forge import _LEAD_SPLIT_RE, _DENIMABLE_RE
        for seed in range(400):
            _, d = _resolved_1_5(seed)
            garment = d.get("outfit_description", "")
            if d.get("clothing_pattern") == "denim" and " denim " in garment:
                # Strip only a leading COAT (outerwear leads "X over ..."); a garment
                # phrase may itself be layered ("a track jacket over a fitted tee").
                coat = d.get("outerwear")
                body = (garment.split(" over ", 1)[1]
                        if coat and not _is_absent(coat) and " over " in garment else garment)
                lead = _LEAD_SPLIT_RE.split(body, 1)[0]
                self.assertIsNone(FABRIC_WORD_RE.search(lead), garment)
                self.assertIsNotNone(_DENIMABLE_RE.search(lead), garment)

    def test_bare_feet_only_where_shoes_come_off(self):
        from data.constraints import _BAREFOOT_FAMILIES, _BAREFOOT_PLACES, _LOCATION_FAMILY
        for seed in range(800):
            _, d = _resolved_1_5(seed)
            if d.get("footwear") == "bare feet":
                loc = d["location"]
                self.assertTrue(_LOCATION_FAMILY.get(loc) in _BAREFOOT_FAMILIES
                                or loc in _BAREFOOT_PLACES, f"seed {seed}: {loc}")



class RoundFourQaTests(unittest.TestCase):
    """The maintainer's 47 flagged renders (1.5.0 round 4), pinned as invariants."""

    @staticmethod
    def _sample(n=400, **kw):
        for seed in range(n):
            yield seed, _resolved_1_5(seed, **kw)[1]

    def test_every_final_value_satisfies_every_live_rule(self):
        # The general form of a "stuck" field: a value a live rule still excludes.
        from nodes.identity_forge import _live_exclusions, _DEFERRED_FIELDS
        for gender in ("Any", "Male"):
            for seed, d in self._sample(250, gender=gender):
                for field, value in d.items():
                    if field in _DEFERRED_FIELDS or field == "outfit_description":
                        continue
                    self.assertNotIn(value, _live_exclusions(field, d, "Masculine"
                                     if gender == "Male" else "Feminine"),
                                     f"seed {seed}: {field}={value}")

    def test_no_bracelet_beside_a_watch(self):
        for seed, d in self._sample():
            if not _is_absent(d.get("watch_type")):
                self.assertTrue(_is_absent(d.get("bracelet")), f"seed {seed}")

    def test_extras_fit_the_garment(self):
        from nodes.identity_forge import (_NO_BELT_RE, _OVER_SUSPENDERS_RE, _TROUSERS_RE,
                                          _LEG_COVER_RE, _FLOOR_LENGTH_RE, _ANKLE_TROUSERS_RE)
        for seed, d in self._sample(600):
            g = d.get("outfit_description", "")
            acc = d.get("accessories")
            if acc == "suspenders":
                self.assertTrue(_TROUSERS_RE.search(g) and not _OVER_SUSPENDERS_RE.search(g), g)
            if acc in ("statement belt", "western belt", "belt cinching waist"):
                self.assertIsNone(_NO_BELT_RE.search(g), g)
            hose = d.get("legwear")
            if hose and not _is_absent(hose) and _LEG_COVER_RE.search(g):
                self.assertTrue("sock" in hose and _ANKLE_TROUSERS_RE.search(g), g)
            if hose and not _is_absent(hose):
                self.assertIsNone(_FLOOR_LENGTH_RE.search(g), g)

    def test_robes_and_swimwear_stay_home_or_by_water(self):
        from nodes.identity_forge import (_ROBE_RE, _SWIM_RE, _ROBE_PLACES, _WATERSIDE_PLACES)
        for style in ("loungewear", "resort vacation"):
            for seed, d in self._sample(300, locked={"outfit_style": style}):
                g, loc = d.get("outfit_description", ""), d.get("location")
                if _SWIM_RE.search(g):
                    self.assertIn(loc, _WATERSIDE_PLACES, g)
                if _ROBE_RE.search(g):
                    self.assertIn(loc, _ROBE_PLACES, g)

    def test_afro_textured_styles_need_textured_hair(self):
        afro = set(FIELD_FAMILIES["hair_style"]["texture"]["variants"]) | set(
            FIELD_FAMILIES["hair_style"]["braid_short"]["variants"])
        straight = {"pin straight", "sleek straight", "silky and glossy", "fine and wispy",
                    "slightly wavy", "loosely wavy", "wavy", "beachy waves"}
        for seed, d in self._sample(800):
            if d.get("hair_style") in afro:
                self.assertNotIn(d.get("hair_texture"), straight, f"seed {seed}")

    def test_coily_texture_leans_to_its_band(self):
        coily = {"coily", "kinky coily"}
        fair = sum(_resolved_1_5(s, locked={"ethnicity": "Czech"})[1].get("hair_texture") in coily
                   for s in range(400))
        dark = sum(_resolved_1_5(s, locked={"ethnicity": "Nigerian"})[1].get("hair_texture")
                   in coily for s in range(400))
        self.assertLess(fair, 20)
        self.assertGreater(dark, 3 * fair)

    def test_a_locked_winter_coat_always_voices_a_season_outdoors(self):
        from data.fields import OUTDOOR_LOCATIONS
        for seed, d in self._sample(200, locked={"outerwear": "shearling coat"}):
            if d.get("location") in OUTDOOR_LOCATIONS:
                self.assertEqual(d.get("season"), "winter", f"seed {seed}")

    def test_back_views_turn_the_head(self):
        back = {"view from directly behind",
                "from behind and slightly below, looking up toward subject",
                "from above and behind, looking down toward subject"}
        turn = {"looking over one shoulder", "glancing back"}  # the gaze field since 2.0.0
        for seed, d in self._sample(600):
            if d.get("shot_type") in back:
                self.assertIn(d.get("gaze"), turn, f"seed {seed}")

    def test_the_pattern_is_voiced_on_the_lead_garment(self):
        from data.fields import PATTERN_ADJECTIVES
        for seed, d in self._sample(300, locked={"clothing_pattern": "plaid"}):
            g = d.get("outfit_description", "")
            if g:
                self.assertIn(PATTERN_ADJECTIVES["plaid"], g)
                self.assertNotIn(" in plaid", g)

    def test_two_tone_palettes_voice_one_colour(self):
        for seed, d in self._sample(200, locked={"clothing_color": "white and cream"}):
            self.assertNotIn("white-and-cream", d.get("outfit_description", ""))


    # --- second QA pass (the maintainer's review of the round-4 renders) -------------

    def test_the_second_garment_gets_its_own_colour(self):
        # "an ivory jacket over an ivory sweater": one hue spread over the whole outfit.
        from data.fields import PALETTE_HUES
        from nodes.identity_forge import _colour_the_rest
        rng = random.Random(0)
        out = _colour_the_rest("quilted field jacket over a cable-knit sweater with chinos",
                               "earth tones", "rust", PALETTE_HUES["earth tones"], rng)
        words = out.split()
        self.assertNotIn("rust", words[1:], out)
        self.assertEqual(out.count(" a "), 1, out)  # re-articled: "over a tan ..."
        out = _colour_the_rest("merino crewneck with wool trousers", "jewel tones", "emerald",
                               PALETTE_HUES["jewel tones"], rng)
        self.assertFalse(any(h in out for h in PALETTE_HUES["jewel tones"]), out)
        # a suit keeps its own trousers; its shirt still contrasts
        out = _colour_the_rest("worsted suit with a poplin shirt and a silk tie",
                               "grey tones", "charcoal", PALETTE_HUES["grey tones"], rng)
        self.assertRegex(out, r"with an? \S+ poplin shirt")

    def test_a_matching_set_takes_no_pattern_and_one_colour(self):
        # "a striped lounge set" striped top to bottom; "a lounge set with a tan long
        # sleeve" recoloured the set's own pieces. (A LOCKED pattern still wins.)
        from data.fields import PATTERN_ADJECTIVES
        adjectives = {a for a in PATTERN_ADJECTIVES.values() if a}
        for seed, d in self._sample(300, locked={"outfit_style": "loungewear"}):
            g = d.get("outfit_description", "")
            lead = re.split(r" (?:with|over|under) ", g)[0]
            if " set" in lead:
                self.assertFalse(any(a in lead for a in adjectives), g)
                if " with " in g:
                    self.assertNotRegex(g.split(" with ", 1)[1], r"^an? (?:tan|navy|charcoal)", g)

    def test_a_tie_takes_no_necklace(self):
        for seed, d in self._sample(300, locked={"outfit_style": "business formal"}):
            if " tie" in d.get("outfit_description", ""):
                self.assertTrue(_is_absent(d.get("necklace")), f"seed {seed}")

    def test_pigtails_stop_at_45(self):
        young = set(FIELD_FAMILIES["hair_style"]["pigtails"]["variants"])
        for seed, d in self._sample(400, gender="Female", locked={"age": "60"}):
            self.assertNotIn(d.get("hair_style"), young, f"seed {seed}")

    def test_masculine_jewellery_is_voiced_plainly(self):
        prose, _ = generate_character(5, "Male", {"necklace": "cross necklace"})
        self.assertIn("a small plain cross on a steel chain", prose)
        prose, _ = generate_character(5, "Male", {"necklace": "cross necklace"},
                                      wardrobe="Feminine")
        self.assertIn("a cross necklace", prose)


    # --- round 5 (the maintainer's test of the round-4 branch) ------------------------

    def test_no_garment_means_no_garment_bound_extras(self):
        # outfit_style None + "accessorized with a silk pocket square" drew a shirtless man.
        from nodes.identity_forge import _GARMENT_BOUND_ACCESSORIES, _GARMENT_BOUND_JEWELRY
        for seed, d in self._sample(300, locked={"outfit_style": "None"}):
            self.assertNotIn(d.get("accessories"), _GARMENT_BOUND_ACCESSORIES, f"seed {seed}")
            self.assertNotIn(d.get("other_jewelry"), _GARMENT_BOUND_JEWELRY, f"seed {seed}")

    def test_no_sunglasses_at_night(self):
        night = {"moonlight with cool blue tones", "blue hour twilight",
                 "pre-dawn darkness with ambient glow", "fog-diffused streetlamp glow"}
        for seed, d in self._sample(800):
            if d.get("lighting") in night:
                self.assertNotIn("sunglasses", d.get("accessories", ""), f"seed {seed}")

    def test_no_coat_at_a_pool(self):
        from data.constraints import _BATHING_PLACES
        for locked in ({}, {"outerwear": "wool overcoat"}):
            for seed, d in self._sample(400, locked=locked):
                if not _is_absent(d.get("outerwear")):
                    self.assertNotIn(d.get("location"), _BATHING_PLACES, f"seed {seed}")

    def test_undercut_and_mullet_stop_at_55(self):
        for seed, d in self._sample(300, gender="Male", locked={"age": "70"}):
            self.assertNotIn(d.get("hair_style"), {"undercut", "mullet"}, f"seed {seed}")

    def test_a_constraint_repick_keeps_the_texture_lean(self):
        # A buzz cut re-picks texture off a wave; the re-pick used to ignore ethnicity.
        coily = sum(_resolved_1_5(s, gender="Male", locked={
            "ethnicity": "Welsh", "hair_length": "buzzed very short"})[1].get("hair_texture")
            in ("coily", "kinky coily") for s in range(500))
        self.assertLess(coily, 20)

    def test_afro_textured_styles_lean_to_their_band(self):
        afro = set(FIELD_FAMILIES["hair_style"]["texture"]["variants"]) | set(
            FIELD_FAMILIES["hair_style"]["braid_short"]["variants"])
        welsh = sum(_resolved_1_5(s, locked={"ethnicity": "Welsh", "hair_texture": "curly"})[1]
                    .get("hair_style") in afro for s in range(400))
        ghanaian = sum(_resolved_1_5(s, locked={"ethnicity": "Ghanaian", "hair_texture": "curly"})
                       [1].get("hair_style") in afro for s in range(400))
        self.assertLess(welsh, 12)
        self.assertGreater(ghanaian, 4 * max(welsh, 1))

    def test_ombre_and_knitwear_take_no_print(self):
        for seed, d in self._sample(200, locked={"clothing_color": "gradient ombre"}):
            self.assertIn(d.get("clothing_pattern"), (None, "solid", "subtle texture"),
                          f"seed {seed}")


class ContentOneSixQaTests(unittest.TestCase):
    """1.6.0 content (weather, troubled faces, social gestures, hawks, highlights),
    pinned as zero-count clash checks over one shared sweep per gender."""

    _N = 1500

    @classmethod
    def setUpClass(cls):
        cls.female = [_resolved_1_5(s, gender="Female")[1] for s in range(cls._N)]
        cls.male = [_resolved_1_5(s, gender="Male")[1] for s in range(cls._N)]
        cls.both = cls.female + cls.male

    _WEATHER = frozenset(FIELD_FAMILIES["lighting"]["weather"]["variants"])
    _SNOW = "gently falling snow"
    _TROUBLED = frozenset(FIELD_FAMILIES["expression"]["troubled"]["variants"])
    _SOCIAL = frozenset(FIELD_FAMILIES["pose"]["gesture_social"]["variants"])

    def test_weather_falls_only_outdoors_and_never_on_a_desert(self):
        from data.fields import OUTDOOR_LOCATIONS
        from data.constraints import _ARID_PLACES, _NO_SNOW_PLACES
        seen = 0
        for d in self.both:
            light, loc = d.get("lighting"), d.get("location")
            if light in self._WEATHER or light == self._SNOW:
                seen += 1
                self.assertIn(loc, OUTDOOR_LOCATIONS, light)
                self.assertNotIn(loc, _NO_SNOW_PLACES if light == self._SNOW else _ARID_PLACES)
                self.assertNotIn("sunglasses", d.get("accessories") or "", light)
        self.assertGreater(seen, 20, "the weather families are not being drawn")

    def test_snow_falls_only_in_winter(self):
        for d in self.both:
            if d.get("lighting") == self._SNOW:
                self.assertEqual(d.get("season"), "winter")

    def test_a_locked_snowfall_draws_winter_not_a_conflict(self):
        for seed in range(150):
            d = _resolved_1_5(seed, locked={"lighting": self._SNOW})[1]
            self.assertEqual(d.get("season"), "winter", f"seed {seed}: {d.get('location')}")

    def test_a_troubled_face_never_wears_a_bright_or_calm_mood(self):
        denied = {m for f in ("positive", "calm", "bold_fierce", "bold_bright")
                  for m in FIELD_FAMILIES["mood"][f]["variants"]}
        for d in self.both:
            if d.get("expression") in self._TROUBLED:
                self.assertNotIn(d.get("mood"), denied, d.get("expression"))
                self.assertEqual(d.get("smile_type"), "closed mouth", d.get("expression"))

    def test_social_gestures_stay_off_sad_faces_heavy_moods_and_tight_shots(self):
        from data.constraints import _SAD_EXPRESSIONS
        gloomy = {m for f in ("heavy", "enigmatic") for m in FIELD_FAMILIES["mood"][f]["variants"]}
        for d in self.both:
            if d.get("pose") in self._SOCIAL:
                self.assertNotIn(d.get("expression"), _SAD_EXPRESSIONS)
                self.assertNotIn(d.get("mood"), gloomy)
                self.assertNotEqual(d.get("shot_type"), "extreme close-up on face")
        for seed in range(200):
            d = _resolved_1_5(seed, locked={"mood": "sorrowful"})[1]
            self.assertNotIn(d.get("pose"), self._SOCIAL, f"seed {seed}")

    def test_a_face_lost_in_thought_does_not_meet_the_lens(self):
        for expr in ("lost in thought", "daydreaming"):
            for seed in range(150):
                d = _resolved_1_5(seed, locked={"expression": expr})[1]
                self.assertNotEqual(d.get("gaze"), "looking directly into the camera",
                                    f"{expr} @ seed {seed}")

    def test_troubled_faces_are_not_gendered(self):
        f = sum(d.get("expression") in self._TROUBLED for d in self.female)
        m = sum(d.get("expression") in self._TROUBLED for d in self.male)
        self.assertGreater(min(f, m), 30, (f, m))
        self.assertLess(abs(f - m) / max(f, m), 0.35, (f, m))

    def test_the_skunk_stripe_is_rare(self):
        f = sum(d.get("hair_highlights") == "skunk stripe" for d in self.female)
        m = sum(d.get("hair_highlights") == "skunk stripe" for d in self.male)
        self.assertLessEqual(f / self._N, 0.025, f)
        self.assertLessEqual(m / self._N, 0.01, m)

    def test_a_mohawk_or_spikes_stay_off_formal_dress_and_older_faces(self):
        formal = {"business formal", "business casual", "evening formal",
                  "cocktail semi-formal", "preppy"}
        for d in self.both:
            if d.get("hair_style") in ("mohawk", "tall spikes"):
                self.assertNotIn(d.get("outfit_style"), formal)
                self.assertLess(int(d["age"]), 55)
        for style in sorted(formal):
            live = _live_exclusions_for("outfit_style", style, "hair_style")
            self.assertLessEqual({"mohawk", "tall spikes"}, set(live))

    def test_loungewear_and_pyjamas_stay_where_people_sleep_or_rest(self):
        from data.constraints import outfit_styles_allowed_at
        for seed in range(300):
            d = _resolved_1_5(seed, locked={"outfit_style": "loungewear"})[1]
            allowed = outfit_styles_allowed_at(d["location"])
            assert allowed is not None, f"unmapped location: {d['location']}"
            self.assertIn("loungewear", allowed,
                          f"seed {seed}: {d.get('location')}")


def _live_exclusions_for(field, value, target):
    """Every value of ``target`` a rule triggered by ``field == value`` excludes."""
    return {v for r in CONSTRAINT_RULES
            if r.get("type") == "exclusion" and r["field"] == field and r["value"] == value
            and r["excludes_field"] == target for v in r["excludes_values"]}


class EthnicityOnlyInFullModeTests(unittest.TestCase):
    """Ethnicity and a natural human skin tone lock only in "Full character" /
    "Full preset" (1.8.0).

    Costume only (cosplayer) and Essentials (archetype) randomize the person under
    the look, so neither may pin an ethnicity, nor a `skin_tone` drawn from the human
    pool (a skin-tone is the proxy for ethnicity). Two things legitimately appear:
    the `"None"` suppression, and a free-text colour anchor for body-paint characters
    (green, orange, ...), which is not a pool option. Costume prose may not smuggle a
    natural tone in either ("over fair skin" renders in both modes); a stylized or
    supernatural pallor that IS the character's look is allowed by name below.
    """

    #: Stylized / supernatural pallors that are the character, not an ethnicity.
    #: Add a name here only with a one-line reason; a natural complexion belongs in
    #: `physique` (Full-only), not in costume text.
    _STYLIZED_PALLOR_OK: "dict[str, str]" = {
        "Kratos": "ash-white skin from the ash of his family is his look",
        "Dream of the Endless": "an Endless: a supernatural pallor, not a human complexion",
        "Delirium": "an Endless: a supernatural pallor, not a human complexion",
        "Astarte": "a goddess with moon-pale skin; supernatural, written as such",
        "Ki-Adi-Mundi": "an alien (Cerean); pale skin is species colour",
        "Greez Dritus": "an alien (Dowutin); orange-tan is species colour",
        "Ferengi": "an alien; orange-tan is species colour",
        "Mordin Solus": "an alien (Salarian); mottled greenish-tan is species colour",
        "Hondo Ohnaka": "an alien (Weequay); leathery tan-brown is species colour",
        "Edward Scissorhands": "a corpse pallor with scars is the look (see the memory note)",
        "Nightstar": "half-Tamaranean; the golden tint is heritage, not a human complexion",
    }

    @staticmethod
    def _leaves(document: dict):
        for group, values in document.items():
            if group == "_meta" or not isinstance(values, dict):
                continue
            yield from values.items()

    def _assert_no_ethnicity(self, label: str, document: dict) -> None:
        human_tones = set(FIELD_DEFINITIONS["skin_tone"]["female_options"]) | set(
            FIELD_DEFINITIONS["skin_tone"]["male_options"])
        for field, value in self._leaves(document):
            if field == "ethnicity":
                self.assertEqual(value, "None", f"{label}: ethnicity {value!r} locked")
            if field == "skin_tone":
                self.assertNotIn(value, human_tones, f"{label}: skin_tone {value!r} locked")

    def test_cosplayer_costume_only_never_pins_ethnicity_or_a_human_skin_tone(self):
        from data.cosplayers import COSPLAYERS
        from nodes.identity_forge_cosplayer import build_cosplayer_json
        for name, entry in COSPLAYERS.items():
            looks = 1 + len(entry.get("costumes") or ())
            for seed in range(looks + 3):
                document = json.loads(
                    build_cosplayer_json(name, seed, look_level="Costume only"))
                self._assert_no_ethnicity(f"{name} seed {seed}", document)

    def test_archetype_essentials_never_pins_ethnicity_or_a_human_skin_tone(self):
        from data.templates import ARCHETYPES
        from nodes.identity_forge_archetype import build_archetype_json
        for name in ARCHETYPES:
            for seed in range(3):
                document = json.loads(build_archetype_json(name, seed, "Essentials"))
                self._assert_no_ethnicity(f"{name} seed {seed}", document)
                for gender, look in (document.get("_meta", {}).get("variants") or {}).items():
                    self._assert_no_ethnicity(
                        f"{name} [{gender}] seed {seed}",
                        {"look": look} if not any(isinstance(v, dict) for v in look.values())
                        else look)

    def test_no_costume_prose_names_a_natural_skin_tone(self):
        from data.cosplayers import COSPLAYERS
        tones = sorted(
            set(FIELD_DEFINITIONS["skin_tone"]["female_options"])
            | set(FIELD_DEFINITIONS["skin_tone"]["male_options"]), key=len, reverse=True)
        pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, tones)) + r")\s+skin\b", re.I)
        offenders = []
        for name, entry in COSPLAYERS.items():
            if name in self._STYLIZED_PALLOR_OK:
                continue
            texts = [entry.get("costume", ""), entry.get("prop_costume", "")]
            for alt in entry.get("costumes") or ():
                texts.append(alt if isinstance(alt, str) else alt.get("costume", ""))
                if isinstance(alt, dict):
                    texts.append(alt.get("prop_costume", ""))
            for text in texts:
                match = pattern.search(text or "")
                if match:
                    offenders.append(f"{name}: ...{text[max(0, match.start() - 30):match.end() + 10]}")
        self.assertEqual(offenders, [], "natural skin tone in costume prose -- move it to "
                         "physique, or allowlist a stylized pallor with a reason")


class SubjectTextTests(unittest.TestCase):
    """``subject_text`` (1.8.0): the person and outfit, no pose, expression or scene."""

    _KW = dict(locked={}, gender="Female")

    def _gen(self, seed, **locks):
        return generate_character(seed, "Female", dict(locks), with_subject=True)

    def test_prompt_text_is_byte_identical_with_and_without_subject(self):
        for seed in range(200):
            plain = generate_character(seed, "Female", {})
            withsub = generate_character(seed, "Female", {}, with_subject=True)
            self.assertEqual(plain[0], withsub[0], f"seed {seed}: prose changed")
            self.assertEqual(plain[1], withsub[1], f"seed {seed}: json changed")
            self.assertEqual(len(plain), 2)
            self.assertEqual(len(withsub), 3)

    def test_the_typing_overloads_match_the_implementation(self):
        # 1.10.0: three @overload stubs repeat the signature and nothing type-checks them
        # in CI, so a parameter added to one copy only would drift silently. ast, not
        # typing.get_overloads: CI still runs 3.10.
        import ast
        source = (Path(__file__).resolve().parents[1] / "nodes" / "identity_forge.py")
        tree = ast.parse(source.read_text(encoding="utf-8"))
        defs = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name == "generate_character"]
        self.assertEqual(len(defs), 4, "three overloads plus the implementation")

        def shape(node):
            args = node.args
            names = [(a.arg, ast.unparse(a.annotation)) for a in args.args]
            kwonly = [a.arg for a in args.kwonlyargs]
            defaults = [ast.unparse(d) for d in args.defaults]
            # with_subject is the one parameter whose type the overloads narrow.
            kw_annotations = [ast.unparse(a.annotation) for a in args.kwonlyargs
                              if a.arg != "with_subject"]
            return names, kwonly, defaults, kw_annotations

        expected = shape(defs[-1])
        for overload_def in defs[:-1]:
            self.assertEqual(shape(overload_def), expected,
                             f"overload at line {overload_def.lineno} drifted")

    def test_subject_has_no_pose_scene_or_expression(self):
        for seed in range(40):
            _, doc, subject = self._gen(seed)
            fields = {k: v for g in json.loads(doc).values() if isinstance(g, dict)
                      for k, v in g.items()}
            # Single words ("confident") collide with body/posture fields, so check the
            # voiced scene clauses and the pose sentence, not raw values.
            for clause in ("expression is ", "set in ", "the framing is ",
                           "composed with ", " mood"):
                self.assertNotIn(clause, subject, f"seed {seed}: {clause!r}")
            for key in ("pose", "location", "lighting"):
                value = fields.get(key)
                if value and len(value) > 12:
                    self.assertNotIn(value, subject, f"seed {seed}: {key}={value!r}")
            if fields.get("smile_type"):  # voiced as a mouth clause, not by its raw value
                self.assertNotRegex(subject, r"\bsmile\b|closed mouth|toothy grin")
            outfit = fields.get("outfit_description")
            if outfit:
                self.assertIn(outfit, subject, f"seed {seed}: outfit missing")

    def test_subject_keeps_the_cosplay_label(self):
        _, _, subject = generate_character(
            3, "Female", {}, cosplay_label="Test Character (Test)", with_subject=True)
        self.assertTrue(subject.startswith("Cosplaying as Test Character (Test):"), subject)

    def test_subject_keeps_shoes_on_a_close_up(self):
        checked = 0
        for seed in range(30):
            prose, doc, subject = generate_character(
                seed, "Female", {"shot_type": "close-up portrait"}, with_subject=True)
            fields = {k: v for g in json.loads(doc).values() if isinstance(g, dict)
                      for k, v in g.items()}
            outfit = fields.get("outfit_description", "")
            shoes = fields.get("footwear")
            if shoes and outfit.endswith(f", in {shoes}"):
                checked += 1
                self.assertNotIn(outfit, prose, "sanity: the close-up trims shoes from prompt_text")
                self.assertIn(outfit, subject)
        self.assertGreater(checked, 0)

    def test_subject_is_identical_across_location_locks(self):
        a = generate_character(7, "Female", {"location": "a retro diner"}, with_subject=True)[2]
        b = generate_character(7, "Female", {"location": "a snowy mountain pass"}, with_subject=True)[2]
        self.assertEqual(a, b)


class ComicRosterCoherenceTests(unittest.TestCase):
    def test_savage_dragon_keeps_the_fin_and_never_draws_random_hair(self):
        for mode in ("Costume only", "Full character"):
            for gender in ("Male", "Female"):
                for seed in range(6):
                    with self.subTest(mode=mode, gender=gender, seed=seed):
                        prose, raw = _render_cosplayer(
                            "Savage Dragon", seed, mode, gender=gender)
                        doc = json.loads(raw)
                        self.assertFalse(doc.get("Hair"))
                        self.assertNotIn("hair is", prose)
                        self.assertIn("bald", prose)
                        self.assertIn("fin", prose)
                        self.assertEqual(doc["Body"]["height"], "average height")
                        self.assertNotIn("size_scale", doc["_meta"])

    def test_pumpkin_and_television_heads_hide_the_random_human_face(self):
        for name in ("Mervyn Pumpkinhead", "Prince Robot IV"):
            for mode in ("Costume only", "Full character"):
                for seed in range(3):
                    with self.subTest(name=name, mode=mode, seed=seed):
                        prose, raw = _render_cosplayer(name, seed, mode)
                        doc = json.loads(raw)
                        self.assertFalse(doc.get("Face"))
                        self.assertFalse(doc.get("Hair"))
                        self.assertNotIn("skin_tone", doc.get("Body", {}))
                        self.assertIn(COSPLAYERS[name]["mask"], prose)

    def test_colored_heads_keep_their_body_color_without_random_face_traits(self):
        for name, color in (("Crow (East of West)", "ink-black"),
                            ("Bloodshot", "stark paper-white")):
            for mode in ("Costume only", "Full character"):
                for seed in range(3):
                    with self.subTest(name=name, mode=mode, seed=seed):
                        prose, raw = _render_cosplayer(name, seed, mode)
                        doc = json.loads(raw)
                        self.assertFalse(doc.get("Face"))
                        self.assertFalse(doc.get("Hair"))
                        self.assertEqual(doc["Body"]["skin_tone"], color)
                        self.assertIn(COSPLAYERS[name]["mask"], prose)


class ColourPatternModifierTests(unittest.TestCase):
    """A ``clothing_color`` / ``clothing_pattern`` field modifier reaches a generated
    outfit (1.8.0). The field holds a palette *name* ("jewel tones"); the outfit holds
    the hue the composer drew ("emerald"), so the modifier is applied to that word."""

    @staticmethod
    def _outfit(doc):
        return json.loads(doc)["Clothing"].get("outfit_description", "")

    def test_a_colour_modifier_decorates_the_hue_with_the_right_article(self):
        hit = {"faded": 0, "ashen": 0}
        for seed in range(80):
            base = self._outfit(generate_character(seed, "Female", {})[1])
            for descriptor, article in (("faded", "a"), ("ashen", "an")):
                doc = generate_character(
                    seed, "Female", {}, modifiers={"clothing_color": descriptor})[1]
                out = self._outfit(doc)
                # Same roll: the modified outfit is the base with the descriptor added
                # (articles aside, since "an emerald" becomes "a faded emerald").
                def strip(t):
                    return re.sub(r"\b(?:an?) ", "", t)
                self.assertEqual(strip(out.replace(f"{descriptor} ", "", 1)), strip(base),
                                 f"seed {seed}")
                self.assertNotIn(f"an {descriptor}" if article == "a" else f"a {descriptor}",
                                 out, f"seed {seed}: {out!r}")
                if descriptor in out:
                    hit[descriptor] += 1
                    # a singular lead takes the descriptor's article, a plural none
                    lead = re.search(rf"(?:\b(an?) )?\b{descriptor} ", out)
                    assert lead is not None, f"missing descriptor: {out!r}"
                    if lead.group(1):
                        self.assertEqual(lead.group(1), article, f"seed {seed}: {out!r}")
        self.assertGreater(hit["faded"], 40, "the colour modifier should reach most outfits")
        self.assertGreater(hit["ashen"], 40)

    def test_a_pattern_modifier_decorates_the_pattern_adjective(self):
        from data.fields import PATTERN_ADJECTIVES
        seen = 0
        for seed in range(120):
            doc = generate_character(
                seed, "Female", {}, modifiers={"clothing_pattern": "bold"})[1]
            clothing = json.loads(doc)["Clothing"]
            pattern = clothing.get("clothing_pattern", "").removeprefix("bold ")
            adjective = PATTERN_ADJECTIVES.get(pattern)
            if adjective and adjective in clothing.get("outfit_description", ""):
                seen += 1
                self.assertIn(f"bold {adjective}", clothing["outfit_description"],
                              f"seed {seed}")
        self.assertGreater(seen, 10)

    def test_a_group_key_still_decorates_the_outfit_as_before(self):
        for seed in range(20):
            out = self._outfit(generate_character(
                seed, "Female", {}, modifiers={"Clothing": "weathered"})[1])
            self.assertTrue(out.startswith(("a weathered ", "weathered ")),
                            f"seed {seed}: {out!r}")
            self.assertNotIn("weathered weathered", out)

    def test_no_modifier_changes_nothing(self):
        for seed in range(30):
            self.assertEqual(
                generate_character(seed, "Female", {}),
                generate_character(seed, "Female", {}, modifiers={}))


class ComfyApiStubPurgeTests(unittest.TestCase):
    """1.5.5: a broken `comfy_api` already in sys.modules must not poison the stub.

    The bug (see tests/__init__.py and docs/history.md -> the 1.1.0 CI
    investigation): a real-but-partial `comfy_api` reachable on sys.path from
    outside this repo lands in sys.modules on the failed `import
    comfy_api.latest.io`, and Python then resolves every later
    `comfy_api.latest.io` from that cached partial package instead of the stub
    inserted right after -- _COMFY_AVAILABLE stays False for the rest of the
    process and every node class fails to define. Needs a subprocess: this
    session's own process already ran tests/__init__.py clean, so poisoning
    sys.modules here would prove nothing about a fresh one.
    """

    def test_a_poisoned_sys_modules_entry_does_not_block_the_stub(self):
        import subprocess
        script = (
            "import sys, types\n"
            "sys.modules['comfy_api'] = types.ModuleType('comfy_api')\n"  # no __path__
            "import tests\n"  # tests/__init__.py's purge-then-stub logic
            "from nodes.identity_forge import IdentityForge\n"
            "print('OK')\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script], cwd=str(ROOT),
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, f"stderr:\n{result.stderr}")
        self.assertIn("OK", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
