"""Creature dataset for IdentityForge — a non-human *form* layer.

Each entry describes a creature as a set of **anatomy slots** that can be worn by
a character: a head, eyes, an integument (skin / fur / scales / chitin / shell), and
optional limbs, tail, wings and extra features. The Creature node picks one creature
(or hybridizes several — a praying-mantis body with a sloth's head) and emits a
``Species & Anatomy`` JSON group plus suppression flags that tell IdentityForge which
human fields to drop. Everything not replaced (a wired costume, the surviving human
body, the scene) still composes.

Schema per entry (keyed by creature name)::

    "praying mantis": {
        "class":      "Insects & Arachnids",  # which "Random - <class>" pool it joins
        "palette":    "emerald",               # default colour, applied to the integument
        "head":       "a triangular mantis head with swiveling antennae",
        "eyes":       "large bulbous compound eyes",
        "integument": "a segmented chitinous exoskeleton",   # colour-free; palette colours it
        "arms":       "raptorial spiked forelimbs",          # optional
        "hands":      "barbed grasping claws",               # optional
        "legs_feet":  "thin spined insectoid legs",          # optional
        "tail":       None,                                   # optional
        "wings":      "a folded pair of translucent wing-cases",  # optional
        "extras":     "a slender segmented abdomen",          # optional
    }

Curation rules (so the data stays coherent with the engine):

* **Slots are prose-ready phrases**, voiced after "... with" / "It has ...". A
  singular slot carries its article ("a triangular mantis head"); a mass/plural slot
  does not ("large compound eyes", "shaggy fur"). They are *not* validated against
  ``data/fields.py`` — the species group is rendered by its own prose path, which is
  what frees non-humans from the human field pools.
* **The integument is colour-free.** Leave the hue out of ``integument`` and put it in
  ``palette`` — the node prepends the palette (and any finish) onto the integument, so a
  user can recolour it ("crimson" instead of "emerald") without fighting baked-in text.
  Texture words (chitinous, scaled, furred, plated) stay in ``integument``.
* **Colour-variable species may add an optional ``palette_pool``** — a list of hues. With
  the node's palette on ``Auto`` it draws a seed-varied colour from this pool instead of
  the single ``palette`` (so a dragon is not always crimson, a wolf not always slate-grey).
  ``palette`` stays as the required fallback and should **lead the pool** so the iconic
  colour remains reachable. Pattern words may ride in an entry ("black-and-orange banded")
  — the article is recomputed from its first word. Skip species whose colour IS the
  identity (raven, panda, orca, skeleton…).
* ``head`` and ``integument`` drive suppression: a creature head hides the human
  Face / Hair / Makeup; a creature integument hides the human skin fields. ``arms`` /
  ``hands`` / ``legs_feet`` have no human field to hide (the body is humanoid under an
  anthro form) — they simply add description.
* **Required slots:** ``class``, ``palette``, ``head``, ``eyes``, ``integument``.
  The rest are optional; set them to ``None`` or omit them when not iconic.
* **Plain ASCII only.** Slot text reaches the prompt, so avoid em/en dashes, smart
  quotes and ellipses (use ``-``, ``'``, ``...``) — some tokenizers mangle them.

This is a curated starter set spanning every class; add more incrementally (here or via
the ``creatures`` section of ``user_options.json``). ``tests/validate_data.py`` checks
the structure.
"""
from __future__ import annotations

#: Class ordering — also the order of the "Random - <class>" pools in the node.
CREATURE_CLASSES: tuple[str, ...] = (
    "Mammals",
    "Birds",
    "Reptiles & Amphibians",
    "Insects & Arachnids",
    "Marine Life",
    "Monsters",
    "Aliens",
    "Mythic & Fantasy",
    "Plant & Fungal",
)

#: The anatomy slots an entry may fill, in natural reading order.
CREATURE_SLOTS: tuple[str, ...] = (
    "head", "eyes", "integument", "arms", "hands", "legs_feet", "wings", "tail", "extras",
)

#: Creature name -> anatomy record. See module docstring for the schema.
CREATURES: dict[str, dict] = {
    # --- Mammals ----------------------------------------------------------
    "sloth": {
        "class": "Mammals", "palette": "grey-brown",
        "palette_pool": ["grey-brown", "tawny beige", "moss-tinged grey"],
        "head": "a sloth's round, sleepy face with a blunt muzzle",
        "eyes": "small dark half-lidded eyes",
        "integument": "a coat of coarse shaggy fur",
        "arms": "long, slow-moving arms",
        "hands": "three-clawed hooked hands",
        "legs_feet": "stout clawed feet",
        "extras": "a faint algae-green tint to the fur",
    },
    "wolf": {
        "class": "Mammals", "palette": "slate-grey",
        "palette_pool": ["slate-grey", "jet black", "snow white", "grizzled grey-and-white",
                         "russet brown"],
        "head": "a lupine head with a long muzzle and upright ears",
        "eyes": "sharp amber eyes",
        "integument": "a dense double coat of fur",
        "arms": "lean muscular arms",
        "hands": "clawed paw-like hands",
        "legs_feet": "digitigrade paws",
        "tail": "a bushy tail",
    },
    "lion": {
        "class": "Mammals", "palette": "tawny gold",
        "palette_pool": ["tawny gold", "pale sand", "ghostly white"],
        "head": "a broad leonine head framed by a thick mane",
        "eyes": "golden predatory eyes",
        "integument": "short tawny fur",
        "arms": "powerful muscular arms",
        "hands": "heavy clawed paws",
        "legs_feet": "muscular digitigrade legs",
        "tail": "a long tufted tail",
    },
    "fox": {
        "class": "Mammals", "palette": "rust-orange",
        "palette_pool": ["rust-orange", "silver-black", "arctic white", "sandy tan"],
        "head": "a slender vulpine head with large pointed ears",
        "eyes": "bright slitted amber eyes",
        "integument": "soft fur with a cream underbelly",
        "arms": "slim agile arms",
        "hands": "small black-clawed hands",
        "legs_feet": "neat black-socked paws",
        "tail": "a long white-tipped brush tail",
    },
    "bear": {
        "class": "Mammals", "palette": "deep brown",
        "palette_pool": ["deep brown", "jet black", "cinnamon brown", "ivory white"],
        "head": "a massive ursine head with a wide snout and small round ears",
        "eyes": "small dark eyes",
        "integument": "a thick rugged coat of fur",
        "arms": "enormous powerful arms",
        "hands": "broad clawed paws",
        "legs_feet": "heavy plantigrade feet",
    },
    "rabbit": {
        "class": "Mammals", "palette": "dove-grey",
        "palette_pool": ["dove-grey", "snow white", "warm brown", "jet black", "pale fawn"],
        "head": "a soft rounded head with tall upright ears",
        "eyes": "large gentle dark eyes",
        "integument": "plush velvety fur",
        "arms": "slender arms",
        "hands": "small soft-padded hands",
        "legs_feet": "powerful elongated hind feet",
        "tail": "a small cotton-puff tail",
    },
    "stag": {
        "class": "Mammals", "palette": "chestnut",
        "palette_pool": ["chestnut", "russet brown", "pale fawn", "ghostly white"],
        "head": "a noble deer head crowned with broad branching antlers",
        "eyes": "deep liquid brown eyes",
        "integument": "sleek short fur",
        "arms": "lithe arms",
        "hands": "slim hands",
        "legs_feet": "slender cloven-hoofed legs",
        "extras": "a velvet sheen along the antlers",
    },

    # --- Birds ------------------------------------------------------------
    "owl": {
        "class": "Birds", "palette": "mottled brown",
        "palette_pool": ["mottled brown", "snowy white", "ash grey", "tawny russet"],
        "head": "a rounded owl head with a sharp hooked beak and a facial disc",
        "eyes": "huge forward-facing golden eyes",
        "integument": "soft barred plumage",
        "arms": "feathered arms",
        "hands": "taloned grasping hands",
        "legs_feet": "feathered legs ending in hooked talons",
        "wings": "broad silent feathered wings",
    },
    "eagle": {
        "class": "Birds", "palette": "umber and white",
        "palette_pool": ["umber and white", "golden brown", "slate grey"],
        "head": "a fierce eagle head with a hooked golden beak",
        "eyes": "piercing pale eyes with a heavy brow",
        "integument": "crisp overlapping feathers",
        "arms": "feathered arms",
        "hands": "powerful taloned hands",
        "legs_feet": "scaled yellow legs with black talons",
        "wings": "vast outstretched wings",
    },
    "raven": {
        "class": "Birds", "palette": "iridescent black",
        "head": "a sleek raven head with a stout black beak",
        "eyes": "glossy black eyes",
        "integument": "smooth dark plumage with an oily sheen",
        "arms": "feathered arms",
        "hands": "slender clawed hands",
        "legs_feet": "wiry scaled feet",
        "wings": "broad black wings",
    },
    "peacock": {
        "class": "Birds", "palette": "jewel-blue and green",
        "palette_pool": ["jewel-blue and green", "pure white"],
        "head": "a delicate head topped with a fan crest of filament feathers",
        "eyes": "bright dark eyes",
        "integument": "shimmering iridescent plumage",
        "arms": "graceful feathered arms",
        "hands": "fine slender hands",
        "legs_feet": "trim scaled feet",
        "tail": "a sweeping train of eyed tail feathers",
    },
    "falcon": {
        "class": "Birds", "palette": "steel-grey",
        "palette_pool": ["steel-grey", "russet-barred brown", "gyr white"],
        "head": "a streamlined falcon head with a notched beak and a dark eye-stripe",
        "eyes": "keen black eyes",
        "integument": "tight aerodynamic plumage",
        "arms": "swept feathered arms",
        "hands": "sharp taloned hands",
        "legs_feet": "yellow scaled feet with black talons",
        "wings": "long pointed wings",
    },

    # --- Reptiles & Amphibians -------------------------------------------
    "gecko": {
        "class": "Reptiles & Amphibians", "palette": "leaf-green",
        "palette_pool": ["leaf-green", "electric blue", "sandy tan", "orange-spotted cream"],
        "head": "a smooth lizard head with a wide jaw",
        "eyes": "large lidless eyes with vertical pupils",
        "integument": "fine pebbled scales",
        "arms": "slim arms",
        "hands": "splayed toe-padded hands",
        "legs_feet": "clinging padded feet",
        "tail": "a long tapering tail",
    },
    "cobra": {
        "class": "Reptiles & Amphibians", "palette": "olive and gold",
        "palette_pool": ["olive and gold", "jet black", "sandy brown",
                         "cream-and-brown banded"],
        "head": "a flat serpentine head with a flaring hood",
        "eyes": "fixed lidless eyes",
        "integument": "smooth overlapping scales",
        "arms": "sinuous arms",
        "hands": "slim scaled hands",
        "legs_feet": "a long coiling serpent's tail in place of legs",
        "extras": "a forked flickering tongue",
    },
    "crocodile": {
        "class": "Reptiles & Amphibians", "palette": "swamp-green",
        "palette_pool": ["swamp-green", "muddy grey", "sandy olive"],
        "head": "a long armored crocodilian head with interlocking teeth",
        "eyes": "raised reptilian eyes set far back",
        "integument": "thick bony-plated hide",
        "arms": "short powerful arms",
        "hands": "stubby clawed hands",
        "legs_feet": "squat clawed feet",
        "tail": "a heavy ridged tail",
    },
    "chameleon": {
        "class": "Reptiles & Amphibians", "palette": "shifting teal",
        "palette_pool": ["shifting teal", "vivid green", "sunset orange",
                         "turquoise-and-yellow"],
        "head": "a knobbed chameleon head with a tall casque",
        "eyes": "independently swiveling turret eyes",
        "integument": "colour-shifting granular scales",
        "arms": "slow deliberate arms",
        "hands": "pincer-like grasping hands",
        "legs_feet": "gripping zygodactyl feet",
        "tail": "a tightly coiled prehensile tail",
    },
    "frog": {
        "class": "Reptiles & Amphibians", "palette": "bright green",
        "palette_pool": ["bright green", "electric blue", "golden yellow",
                         "red-and-black spotted"],
        "head": "a wide-mouthed amphibian head",
        "eyes": "bulging golden eyes set high",
        "integument": "smooth moist glistening skin",
        "arms": "slender arms",
        "hands": "webbed sticky-tipped hands",
        "legs_feet": "long powerful webbed feet",
    },

    # --- Insects & Arachnids ---------------------------------------------
    "praying mantis": {
        "class": "Insects & Arachnids", "palette": "emerald",
        "palette_pool": ["emerald", "orchid pink-and-white", "dried-leaf brown"],
        "head": "a triangular mantis head with swiveling antennae",
        "eyes": "large bulbous compound eyes",
        "integument": "a segmented chitinous exoskeleton",
        "arms": "raptorial spiked forelimbs",
        "hands": "barbed grasping claws",
        "legs_feet": "thin spined insectoid legs",
        "wings": "a folded pair of translucent wing-cases",
        "extras": "a slender segmented abdomen",
    },
    "rhinoceros beetle": {
        "class": "Insects & Arachnids", "palette": "glossy black",
        "palette_pool": ["glossy black", "metallic emerald", "burnished bronze"],
        "head": "an armored beetle head bearing a curved horn",
        "eyes": "small dark bead eyes",
        "integument": "a hard glossy carapace",
        "arms": "stout segmented arms",
        "hands": "hooked gripping claws",
        "legs_feet": "spined clinging legs",
        "wings": "hardened wing-cases over folded flight wings",
    },
    "tarantula": {
        "class": "Insects & Arachnids", "palette": "dusky brown",
        "palette_pool": ["dusky brown", "cobalt blue", "black-and-orange banded"],
        "head": "a low arachnid head clustered with eyes",
        "eyes": "eight glossy black eyes",
        "integument": "a coat of bristled setae over a hard exoskeleton",
        "arms": "long hairy forelimbs",
        "hands": "fanged pedipalp claws",
        "legs_feet": "multiple jointed walking legs",
        "extras": "a bulbous spinneret abdomen",
    },
    "butterfly": {
        "class": "Insects & Arachnids", "palette": "sunset-orange",
        "palette_pool": ["sunset-orange", "sapphire-blue morpho",
                         "black-and-yellow swallowtail", "jade green"],
        "head": "a delicate head with long curled antennae",
        "eyes": "round dark compound eyes",
        "integument": "a fine velvety scaled body",
        "arms": "slender arms",
        "hands": "dainty clawed hands",
        "legs_feet": "thin clinging legs",
        "wings": "large patterned scaled wings",
        "extras": "a coiled proboscis",
    },
    "scorpion": {
        "class": "Insects & Arachnids", "palette": "sand-amber",
        "palette_pool": ["sand-amber", "glossy black", "reddish brown"],
        "head": "a low armored head with grasping mouthparts",
        "eyes": "rows of tiny dark eyes",
        "integument": "a hard segmented exoskeleton",
        "arms": "heavy pincered forelimbs",
        "hands": "serrated claws",
        "legs_feet": "eight spined walking legs",
        "tail": "a raised segmented tail tipped with a stinger",
    },
    "dragonfly": {
        "class": "Insects & Arachnids", "palette": "metallic teal",
        "palette_pool": ["metallic teal", "ruby red", "cobalt blue", "burnished emerald"],
        "head": "a globular head dominated by enormous eyes",
        "eyes": "vast wraparound compound eyes",
        "integument": "a slender iridescent exoskeleton",
        "arms": "spindly arms",
        "hands": "fine bristled claspers",
        "legs_feet": "thin clasping legs",
        "wings": "two pairs of long veined glassy wings",
        "extras": "a long jointed abdomen",
    },

    # --- Marine Life ------------------------------------------------------
    "octopus": {
        "class": "Marine Life", "palette": "mottled coral-red",
        "palette_pool": ["mottled coral-red", "deep purple", "sandy brown", "ghostly white"],
        "head": "a bulbous domed octopus head",
        "eyes": "horizontal slit-pupiled eyes",
        "integument": "soft colour-shifting skin dotted with chromatophores",
        "arms": "long sucker-lined tentacle arms",
        "hands": "curling tentacle tips",
        "legs_feet": "a base of writhing tentacles",
        "extras": "skin that flushes through shifting patterns",
    },
    "shark": {
        "class": "Marine Life", "palette": "steel-blue",
        "palette_pool": ["steel-blue", "slate grey", "sandy bronze"],
        "head": "a streamlined shark head with rows of jagged teeth",
        "eyes": "flat black lidless eyes",
        "integument": "rough denticled grey skin",
        "arms": "muscular arms",
        "hands": "clawed webbed hands",
        "legs_feet": "powerful finned legs",
        "tail": "a tall crescent tail fin",
        "extras": "a row of dorsal and gill slits",
    },
    "anglerfish": {
        "class": "Marine Life", "palette": "abyssal black",
        "head": "a huge-jawed anglerfish head bristling with needle teeth",
        "eyes": "tiny milky eyes",
        "integument": "loose dark scaleless skin",
        "arms": "stubby fin-like arms",
        "hands": "spined webbed hands",
        "legs_feet": "short finned legs",
        "extras": "a glowing bioluminescent lure on a stalk",
    },
    "jellyfish": {
        "class": "Marine Life", "palette": "translucent rose",
        "palette_pool": ["rose", "cyan", "violet", "amber", "milky white",
                         "soft pink", "pale blue", "lilac"],
        "head": "a translucent domed bell of a head",
        "eyes": "no distinct eyes, only faint light-sensing rims",
        "integument": "gelatinous translucent flesh",
        "arms": "trailing frilled oral arms",
        "hands": "drifting tentacle fingers",
        "legs_feet": "a curtain of stinging tentacles",
        "extras": "a soft internal bioluminescent glow",
    },
    "crab": {
        "class": "Marine Life", "palette": "brick-red",
        "palette_pool": ["brick-red", "vivid blue", "sandy tan", "olive green"],
        "head": "a low carapaced head with stalked eyes",
        "eyes": "eyes on swiveling stalks",
        "integument": "a hard calcified shell",
        "arms": "asymmetric clawed arms",
        "hands": "one oversized crushing claw and one fine pincer",
        "legs_feet": "jointed sideways-walking legs",
    },
    "manta ray": {
        "class": "Marine Life", "palette": "ink-blue and white",
        "head": "a flat broad head flanked by curling cephalic fins",
        "eyes": "wide-set dark eyes",
        "integument": "smooth countershaded skin",
        "arms": "broad wing-like arms",
        "hands": "fused fin-tips",
        "legs_feet": "a tapering finned lower body",
        "tail": "a long whip-thin tail",
    },

    # --- Monsters ---------------------------------------------------------
    "zombie": {
        "class": "Monsters", "palette": "ashen grey-green",
        "palette_pool": ["ashen grey-green", "mottled livid purple-grey", "rotting umber"],
        "head": "a gaunt rotting head with a slack jaw",
        "eyes": "clouded sunken eyes",
        "integument": "decayed mottled flesh stretched over bone",
        "arms": "stiff wasted arms",
        "hands": "skeletal clutching hands",
        "legs_feet": "shuffling withered legs",
        "extras": "exposed sinew and torn skin",
    },
    "vampire": {
        "class": "Monsters", "palette": "corpse-pale",
        "head": "a gaunt aristocratic head with a widow's peak and pointed ears",
        "eyes": "blood-red eyes",
        "integument": "cold porcelain-pale skin",
        "arms": "lean elegant arms",
        "hands": "long clawed fingers",
        "legs_feet": "slender legs",
        "extras": "a pair of needle fangs",
    },
    "werewolf": {
        "class": "Monsters", "palette": "charcoal",
        "palette_pool": ["charcoal", "grizzled grey", "russet brown", "jet black"],
        "head": "a snarling wolfen head with a bristling ruff",
        "eyes": "burning yellow eyes",
        "integument": "coarse bristling fur over corded muscle",
        "arms": "huge hunched arms",
        "hands": "great clawed hands",
        "legs_feet": "powerful digitigrade hind legs",
        "tail": "a thick lupine tail",
    },
    "demon": {
        "class": "Monsters", "palette": "ember-red",
        "palette_pool": ["ember-red", "obsidian black", "bruised violet", "deep crimson"],
        "head": "a horned demonic head with a fanged grin",
        "eyes": "slitted glowing eyes",
        "integument": "cracked smoldering hide",
        "arms": "brawny clawed arms",
        "hands": "taloned hands",
        "legs_feet": "cloven hooves on backward-jointed legs",
        "tail": "a long barbed tail",
        "wings": "a pair of leathery bat wings",
    },
    "eldritch horror": {
        "class": "Monsters", "palette": "void-violet",
        "palette_pool": ["void-violet", "abyssal green-black", "oil-slick iridescent black"],
        "head": "an asymmetric head wreathed in writhing tendrils",
        "eyes": "too many eyes scattered across the flesh",
        "integument": "shifting non-euclidean flesh that the gaze slides off",
        "arms": "branching tentacular limbs",
        "hands": "grasping suckered tendrils",
        "legs_feet": "a roiling mass of tentacles",
        "extras": "a faint halo of warped space",
    },
    "gargoyle": {
        "class": "Monsters", "palette": "weathered stone-grey",
        "palette_pool": ["weathered stone-grey", "moss-stained granite", "dark basalt",
                         "pale limestone"],
        "head": "a grotesque horned head carved in stone",
        "eyes": "blank hollow eyes",
        "integument": "rough weathered stone skin",
        "arms": "heavy carved arms",
        "hands": "blunt clawed stone hands",
        "legs_feet": "squat taloned stone feet",
        "wings": "folded stone wings",
    },
    "slime": {
        "class": "Monsters", "palette": "translucent lime",
        "palette_pool": ["lime green", "cyan", "rose", "amber", "violet",
                         "bubblegum pink", "aqua", "tangerine"],
        "head": "a soft rounded head that holds its shape only loosely",
        "eyes": "two simple dark spots for eyes",
        "integument": "a translucent gelatinous body",
        "arms": "fluid dripping arms",
        "hands": "blunt amorphous hands",
        "legs_feet": "a wobbling gelatinous base",
        "extras": "small objects suspended within the jelly",
    },

    # --- Aliens -----------------------------------------------------------
    "grey alien": {
        "class": "Aliens", "palette": "ash-grey",
        "head": "an oversized smooth cranium tapering to a small chin",
        "eyes": "huge opaque black almond eyes",
        "integument": "smooth hairless rubbery skin",
        "arms": "thin elongated arms",
        "hands": "long four-fingered hands",
        "legs_feet": "spindly legs",
    },
    "insectoid xeno": {
        "class": "Aliens", "palette": "obsidian black",
        "palette_pool": ["obsidian black", "chitinous bronze", "bone-pale"],
        "head": "an elongated ridged carapace head with no visible eyes",
        "eyes": "a smooth eyeless domed crown",
        "integument": "a biomechanical chitinous shell",
        "arms": "double-jointed clawed arms",
        "hands": "bladed talon hands",
        "legs_feet": "digitigrade clawed legs",
        "tail": "a long bladed segmented tail",
        "extras": "dorsal vent tubes",
    },
    "reptilian alien": {
        "class": "Aliens", "palette": "venom-green",
        "palette_pool": ["venom-green", "ochre-scaled brown", "slate grey"],
        "head": "a ridged saurian head with a frill",
        "eyes": "vertical-slit golden eyes",
        "integument": "fine iridescent scales",
        "arms": "wiry scaled arms",
        "hands": "three-clawed hands",
        "legs_feet": "digitigrade clawed legs",
        "tail": "a tapering reptilian tail",
    },
    "energy being": {
        "class": "Aliens", "palette": "electric cyan",
        "palette_pool": ["electric cyan", "electric blue", "plasma violet", "solar gold",
                         "ember orange", "emerald green", "magenta", "crimson"],
        "head": "a head of coalesced glowing plasma",
        "eyes": "two brighter cores where eyes would be",
        "integument": "a body of luminous semi-transparent energy",
        "arms": "trailing arms of streaming light",
        "hands": "hands that flare and dissipate at the fingertips",
        "legs_feet": "a tapering tail of light instead of legs",
        "extras": "a constant crackle of arcing sparks",
    },
    "biomechanical alien": {
        "class": "Aliens", "palette": "gunmetal and chrome",
        "palette_pool": ["gunmetal and chrome", "black and copper", "bone-white and steel"],
        "head": "a sleek fused organic-metal head with sensor slits",
        "eyes": "a glowing horizontal optical band",
        "integument": "ridged metal plating grown over grey flesh",
        "arms": "piston-jointed mechanical arms",
        "hands": "articulated steel digits",
        "legs_feet": "hydraulic reverse-jointed legs",
        "extras": "exposed cabling and softly pulsing lights",
    },
    "crystalline alien": {
        "class": "Aliens", "palette": "amethyst",
        "palette_pool": ["amethyst", "emerald", "sapphire blue", "ruby red", "citrine gold",
                         "rose quartz", "aquamarine", "obsidian black"],
        "head": "a faceted angular crystal head",
        "eyes": "glowing geometric eye-facets",
        "integument": "a body of translucent growing crystal",
        "arms": "sharp prismatic arms",
        "hands": "blade-like crystal fingers",
        "legs_feet": "faceted crystalline legs",
        "extras": "light refracting through the body",
    },

    # --- Mythic & Fantasy -------------------------------------------------
    "dragon": {
        "class": "Mythic & Fantasy", "palette": "crimson",
        "palette_pool": ["crimson", "emerald", "obsidian black", "burnished gold", "ice-blue",
                         "bone-white"],
        "head": "a horned draconic head with a long snout and back-swept horns",
        "eyes": "slit-pupiled molten eyes",
        "integument": "overlapping armored scales",
        "arms": "powerful clawed arms",
        "hands": "great taloned hands",
        "legs_feet": "muscular clawed legs",
        "tail": "a long spined tail",
        "wings": "vast leathery membranous wings",
    },
    "naga": {
        "class": "Mythic & Fantasy", "palette": "jade",
        "palette_pool": ["jade", "cobalt blue", "golden ochre", "emerald-banded black"],
        "head": "a regal serpent-browed head crowned with a small hood",
        "eyes": "golden slit-pupiled eyes",
        "integument": "smooth jeweled scales over a human torso",
        "arms": "graceful arms",
        "hands": "ringed slender hands",
        "legs_feet": "a long coiling serpent's tail in place of legs",
    },
    "centaur": {
        "class": "Mythic & Fantasy", "palette": "chestnut",
        "palette_pool": ["chestnut", "jet black", "dapple grey", "palomino gold"],
        "head": "a human head with a flowing mane",
        "eyes": "warm dark eyes",
        "integument": "a human torso joined to a horse's hide",
        "arms": "strong arms",
        "hands": "broad hands",
        "legs_feet": "the four hooved legs of a horse",
        "tail": "a long horse's tail",
    },
    "gryphon": {
        "class": "Mythic & Fantasy", "palette": "gold and brown",
        "palette_pool": ["gold and brown", "white-and-grey", "tawny-and-slate"],
        "head": "an eagle's head with a hooked beak and tufted crest",
        "eyes": "fierce golden eyes",
        "integument": "feathered forequarters blending into a lion's pelt",
        "arms": "feathered taloned forelimbs",
        "hands": "eagle talons",
        "legs_feet": "a lion's powerful hind legs",
        "tail": "a tufted leonine tail",
        "wings": "great feathered wings",
    },
    "minotaur": {
        "class": "Mythic & Fantasy", "palette": "dark umber",
        "palette_pool": ["dark umber", "coal black", "russet brown"],
        "head": "a broad bovine head with heavy curved horns and a ring-pierced nose",
        "eyes": "deep-set dark eyes",
        "integument": "short coarse hide over a massive frame",
        "arms": "tremendous muscular arms",
        "hands": "thick blunt-nailed hands",
        "legs_feet": "cloven-hoofed digitigrade legs",
        "tail": "a tufted tail",
    },
    "merfolk": {
        "class": "Mythic & Fantasy", "palette": "aqua and pearl",
        "palette_pool": ["aqua and pearl", "coral-and-gold", "deep teal-and-silver"],
        "head": "a comely head with finned ears and pearl-strung hair",
        "eyes": "large sea-green eyes",
        "integument": "a human torso scaled below into shimmering fish-skin",
        "arms": "smooth arms with faint fin-ridges",
        "hands": "webbed hands",
        "legs_feet": "a long iridescent fish tail in place of legs",
        "extras": "translucent fins along the forearms",
    },
    "satyr": {
        "class": "Mythic & Fantasy", "palette": "earthy brown",
        "palette_pool": ["earthy brown", "chestnut", "dark umber"],
        "head": "a human head with small curling ram's horns and pointed ears",
        "eyes": "mischievous amber eyes",
        "integument": "a human torso above shaggy goat-furred legs",
        "arms": "lean arms",
        "hands": "calloused hands",
        "legs_feet": "cloven-hoofed digitigrade goat legs",
        "tail": "a short flicking tail",
    },
    "harpy": {
        "class": "Mythic & Fantasy", "palette": "dusky brown",
        "palette_pool": ["dusky brown", "storm grey", "russet"],
        "head": "a fierce human head with a feathered crest",
        "eyes": "wild raptor-bright eyes",
        "integument": "a human torso edged in feathers",
        "arms": "feathered wing-arms",
        "hands": "clawed wing-fingers",
        "legs_feet": "scaled bird legs ending in great talons",
        "wings": "broad feathered wings in place of arms",
    },

    # --- Plant & Fungal ---------------------------------------------------
    "treant": {
        "class": "Plant & Fungal", "palette": "mossy bark-brown",
        "palette_pool": ["mossy bark-brown", "silver-barked grey", "dark oak umber"],
        "head": "a head of knotted bark with a face in the grain",
        "eyes": "deep-set glowing sap-amber eyes",
        "integument": "rough living bark wrapped in moss",
        "arms": "branching wooden arms",
        "hands": "twig-fingered hands",
        "legs_feet": "root-bundled legs",
        "extras": "small leaves and lichen sprouting along the limbs",
    },
    "mushroom folk": {
        "class": "Plant & Fungal", "palette": "spotted scarlet",
        "palette_pool": ["spotted scarlet", "pale porcelain", "honey-amber", "dusky violet"],
        "head": "a broad domed mushroom cap for a head",
        "eyes": "small dark dot eyes beneath the cap",
        "integument": "a soft spongy fibrous body",
        "arms": "stubby fungal arms",
        "hands": "soft rounded hands",
        "legs_feet": "a stout pale stipe-like base",
        "extras": "a faint drift of spores",
    },
    "carnivorous plant": {
        "class": "Plant & Fungal", "palette": "venus-green and red",
        "palette_pool": ["venus-green and red", "deep maroon", "chartreuse green"],
        "head": "a great hinged trap-jaw head fringed with teeth-like cilia",
        "eyes": "no eyes, only sensing trigger-hairs",
        "integument": "waxy veined plant flesh",
        "arms": "coiling vine arms",
        "hands": "snapping bud-traps",
        "legs_feet": "a writhing root base",
        "extras": "beads of glistening nectar",
    },
    "cactus folk": {
        "class": "Plant & Fungal", "palette": "sage-green",
        "palette_pool": ["sage-green", "dusty blue-green"],
        "head": "a rounded cactus head topped with a crown of small flowers",
        "eyes": "simple dark dot eyes",
        "integument": "thick ribbed succulent skin studded with spines",
        "arms": "upraised branching arms",
        "hands": "blunt spined hands",
        "legs_feet": "a stout rooted base",
    },
    "flower folk": {
        "class": "Plant & Fungal", "palette": "blossom-pink",
        "palette_pool": ["blossom-pink", "lilac", "ivory white", "deep crimson"],
        "head": "a head haloed by a wide blooming flower",
        "eyes": "bright dew-glistening eyes",
        "integument": "smooth petal-soft green skin",
        "arms": "slender leaf-edged arms",
        "hands": "delicate petal-tipped hands",
        "legs_feet": "vine-wrapped legs",
        "extras": "leaves and buds curling from the shoulders",
    },

    # --- Mammals (more) ---------------------------------------------------
    "tiger": {
        "class": "Mammals", "palette": "burnt orange",
        "palette_pool": ["burnt orange", "snow white", "pale golden"],
        "head": "a broad tiger head with white cheek ruffs and a pink nose",
        "eyes": "intense amber eyes",
        "integument": "short fur marked with bold dark stripes",
        "arms": "heavily muscled arms",
        "hands": "wide clawed paws",
        "legs_feet": "powerful digitigrade legs",
        "tail": "a long striped tail",
    },
    "elephant": {
        "class": "Mammals", "palette": "slate-grey",
        "palette_pool": ["slate-grey", "dusty brown-grey", "pale ash"],
        "head": "a great elephantine head with broad ears, curved tusks and a long trunk",
        "eyes": "small wise dark eyes",
        "integument": "thick wrinkled leathery hide",
        "arms": "massive heavy arms",
        "hands": "broad blunt-nailed hands",
        "legs_feet": "pillar-like columnar legs",
    },
    "gorilla": {
        "class": "Mammals", "palette": "blue-black",
        "palette_pool": ["blue-black", "charcoal with a silver saddle"],
        "head": "a heavy-browed gorilla head with a flat broad nose and a sagittal crest",
        "eyes": "deep-set brown eyes",
        "integument": "coarse dark fur over a barrel chest",
        "arms": "enormous long-reaching arms",
        "hands": "huge knuckled hands",
        "legs_feet": "short powerful legs with grasping feet",
    },
    "bat": {
        "class": "Mammals", "palette": "dusky brown",
        "palette_pool": ["dusky brown", "jet black", "russet red"],
        "head": "a snub-nosed bat head with enormous upright ears",
        "eyes": "small beady black eyes",
        "integument": "fine velvety fur",
        "arms": "membrane-webbed wing-arms",
        "hands": "long clawed wing-fingers",
        "legs_feet": "small hooked clinging feet",
        "wings": "broad leathery membranous wings",
    },
    "raccoon": {
        "class": "Mammals", "palette": "salt-and-pepper grey",
        "head": "a pointed raccoon head with a black bandit mask and rounded ears",
        "eyes": "bright curious dark eyes",
        "integument": "dense grizzled fur",
        "arms": "nimble arms",
        "hands": "dexterous five-fingered paws",
        "legs_feet": "plantigrade clawed feet",
        "tail": "a long ringed bushy tail",
    },

    # --- Birds (more) -----------------------------------------------------
    "parrot": {
        "class": "Birds", "palette": "scarlet and blue",
        "palette_pool": ["scarlet and blue", "emerald green", "blue and gold", "dove-grey"],
        "head": "a bright macaw head with a heavy curved beak and a bare cheek patch",
        "eyes": "pale ringed eyes",
        "integument": "vivid multicolour plumage",
        "arms": "brilliantly feathered arms",
        "hands": "zygodactyl clawed hands",
        "legs_feet": "grey scaled grasping feet",
        "wings": "broad colourful wings",
        "tail": "long sweeping tail feathers",
    },
    "swan": {
        "class": "Birds", "palette": "pure white",
        "palette_pool": ["pure white", "jet black"],
        "head": "an elegant swan head on a long curved neck with a black-knobbed orange bill",
        "eyes": "calm dark eyes",
        "integument": "immaculate downy plumage",
        "arms": "graceful feathered arms",
        "hands": "slender webbed hands",
        "legs_feet": "black webbed feet",
        "wings": "great arching white wings",
    },
    "vulture": {
        "class": "Birds", "palette": "sooty brown",
        "head": "a bald wrinkled vulture head with a hooked beak and a feathered ruff",
        "eyes": "cold hooded eyes",
        "integument": "ragged dark plumage",
        "arms": "broad feathered arms",
        "hands": "blunt taloned hands",
        "legs_feet": "scaly grey legs",
        "wings": "wide ragged-edged wings",
    },
    "penguin": {
        "class": "Birds", "palette": "black and white",
        "head": "a sleek penguin head with a tapered beak",
        "eyes": "small bright eyes",
        "integument": "dense countershaded waterproof plumage",
        "arms": "stiff flipper arms",
        "hands": "rounded flipper tips",
        "legs_feet": "short orange webbed feet",
    },

    # --- Reptiles & Amphibians (more) ------------------------------------
    "iguana": {
        "class": "Reptiles & Amphibians", "palette": "mint-green",
        "palette_pool": ["mint-green", "teal-blue", "sandy grey", "burnt orange"],
        "head": "a blunt iguana head with a dewlap and a spiny crest",
        "eyes": "round lidded eyes",
        "integument": "pebbled scales with a serrated dorsal crest",
        "arms": "lean scaled arms",
        "hands": "long-clawed hands",
        "legs_feet": "splayed clawed feet",
        "tail": "a very long banded tail",
    },
    "komodo dragon": {
        "class": "Reptiles & Amphibians", "palette": "muddy grey-brown",
        "head": "a heavy komodo head with a wide jaw and a forked tongue",
        "eyes": "small cold reptilian eyes",
        "integument": "rough beaded armored hide",
        "arms": "thick muscular arms",
        "hands": "heavy curved-clawed hands",
        "legs_feet": "sprawling powerful legs",
        "tail": "a long heavy muscular tail",
    },
    "tortoise": {
        "class": "Reptiles & Amphibians", "palette": "earthy olive",
        "head": "a wrinkled tortoise head with a hooked beak and a slow blink",
        "eyes": "ancient hooded eyes",
        "integument": "a domed scute-patterned shell over leathery skin",
        "arms": "stumpy scaled arms",
        "hands": "blunt clawed hands",
        "legs_feet": "thick elephantine feet",
    },
    "salamander": {
        "class": "Reptiles & Amphibians", "palette": "black and gold",
        "head": "a smooth salamander head with a wide gentle mouth",
        "eyes": "glossy round dark eyes",
        "integument": "moist glistening skin with bold warning blotches",
        "arms": "short soft arms",
        "hands": "delicate four-fingered hands",
        "legs_feet": "splayed soft feet",
        "tail": "a long flattened tail",
    },

    # --- Insects & Arachnids (more) --------------------------------------
    "ant": {
        "class": "Insects & Arachnids", "palette": "reddish black",
        "palette_pool": ["reddish black", "jet black", "fiery red"],
        "head": "a heart-shaped ant head with elbowed antennae and strong mandibles",
        "eyes": "small compound eyes",
        "integument": "a hard segmented exoskeleton",
        "arms": "wiry segmented arms",
        "hands": "pincer-tipped hands",
        "legs_feet": "six thin clinging legs",
        "extras": "a constricted waist and a rounded gaster",
    },
    "wasp": {
        "class": "Insects & Arachnids", "palette": "black and yellow",
        "head": "an angular wasp head with long antennae and sharp mandibles",
        "eyes": "large kidney-shaped compound eyes",
        "integument": "a smooth banded exoskeleton",
        "arms": "slim segmented arms",
        "hands": "spined grasping claws",
        "legs_feet": "long dangling legs",
        "wings": "two pairs of narrow glassy wings",
        "tail": "a tapered abdomen tipped with a stinger",
    },
    "centipede": {
        "class": "Insects & Arachnids", "palette": "rust-red",
        "head": "a flat centipede head with long antennae and venom-fang forcipules",
        "eyes": "simple clustered eyes",
        "integument": "a long ribbon of armored segments",
        "arms": "the foremost pair of legs raised like arms",
        "hands": "hooked claw-tips",
        "legs_feet": "dozens of paired skittering legs",
        "extras": "an elongated many-segmented body",
    },
    "moth": {
        "class": "Insects & Arachnids", "palette": "dusty taupe",
        "palette_pool": ["dusty taupe", "pale luna green", "rosy pink-and-cream"],
        "head": "a fuzzy moth head with broad feathered antennae",
        "eyes": "round dark compound eyes",
        "integument": "a thickly furred body",
        "arms": "fuzzy slender arms",
        "hands": "small clinging claws",
        "legs_feet": "thin furred legs",
        "wings": "large soft scaled wings with eyespot markings",
    },

    # --- Marine Life (more) ----------------------------------------------
    "dolphin": {
        "class": "Marine Life", "palette": "pale grey",
        "head": "a smooth dolphin head with a long beak and a fixed smile",
        "eyes": "bright intelligent eyes",
        "integument": "sleek rubbery countershaded skin",
        "arms": "streamlined flipper arms",
        "hands": "fused fin-hands",
        "legs_feet": "a powerful finned lower body",
        "tail": "broad horizontal tail flukes",
        "extras": "a curved dorsal fin",
    },
    "orca": {
        "class": "Marine Life", "palette": "black and white",
        "head": "a blunt powerful orca head with a sharp-toothed grin",
        "eyes": "dark eyes set in white patches",
        "integument": "glossy black-and-white rubbery skin",
        "arms": "heavy flipper arms",
        "hands": "broad paddle-hands",
        "legs_feet": "a thick finned lower body",
        "tail": "wide muscular tail flukes",
        "extras": "a tall dorsal fin",
    },
    "eel": {
        "class": "Marine Life", "palette": "olive-green",
        "palette_pool": ["olive-green", "charcoal grey", "silvery"],
        "head": "a snake-like eel head with a wide gaping jaw",
        "eyes": "small fixed eyes",
        "integument": "smooth slick scaleless skin",
        "arms": "sinuous arms edged with a fin",
        "hands": "slim webbed hands",
        "legs_feet": "a long ribbon-finned serpentine body",
        "extras": "a faint electric shimmer",
    },
    "lobster": {
        "class": "Marine Life", "palette": "deep blue-black",
        "palette_pool": ["deep blue-black", "mottled rust", "vivid blue"],
        "head": "a low armored head with long whip antennae and stalked eyes",
        "eyes": "small eyes on short stalks",
        "integument": "a hard jointed carapace",
        "arms": "heavy unequal clawed arms",
        "hands": "a crusher claw and a pincer claw",
        "legs_feet": "many jointed walking legs",
        "tail": "a fan-tipped segmented tail",
    },

    # --- Monsters (more) -------------------------------------------------
    "ghost": {
        "class": "Monsters", "palette": "pale spectral white",
        "palette_pool": ["pale spectral white", "faint spectral blue", "cold spectral green"],
        "head": "a translucent sorrowful face that drifts in and out of focus",
        "eyes": "hollow glowing eyes",
        "integument": "a semi-transparent vaporous form",
        # 2.4.0: "trailing wispy arms" drew a third arm; the count anchors it.
        "arms": "two wispy arms",
        "hands": "fading translucent hands",
        "legs_feet": "a dissolving misty trail instead of legs",
        "extras": "a cold ectoplasmic glow",
    },
    "mummy": {
        "class": "Monsters", "palette": "dusty bandage-beige",
        "head": "a withered head wrapped in cracked aged bandages",
        "eyes": "dry hollow eye sockets with a faint glow",
        "integument": "layers of frayed embalming wrappings over desiccated flesh",
        "arms": "stiff bound arms",
        "hands": "bandage-wrapped clutching hands",
        "legs_feet": "shuffling wrapped legs",
        "extras": "trailing loose bandage ends",
    },
    "flesh golem": {
        "class": "Monsters", "palette": "sallow green-grey",
        # "livid patchwork pale" was in the pool and stuttered against the integument
        # below -- "livid patchwork pale patchwork stitched skin". A palette value
        # carries the COLOUR only; the pattern rides in the slot text.
        "palette_pool": ["sallow green-grey", "livid pale", "bruised grey"],
        "head": "a heavy stitched-together head, waxen and slack, the skin seamed with coarse black sutures across the brow and jaw, mismatched features set crooked, and iron bolts driven into the neck",
        "eyes": "dull asymmetric eyes",
        "integument": "patchwork stitched skin over a hulking frame",
        "arms": "huge mismatched arms",
        "hands": "broad sutured hands",
        "legs_feet": "thick stitched legs",
        "extras": "crude stitching and iron staples",
    },
    "lich": {
        "class": "Monsters", "palette": "bone-white and sickly green",
        "head": "a skeletal crowned skull wreathed in cold flame",
        "eyes": "twin points of green soul-fire in the sockets",
        "integument": "dry skin shrunken tight over ancient bone",
        "arms": "gaunt skeletal arms",
        "hands": "bony ring-laden fingers",
        "legs_feet": "skeletal robed legs",
        "extras": "a faint aura of necrotic frost",
    },

    # --- Aliens (more) ---------------------------------------------------
    "fungal alien": {
        "class": "Aliens", "palette": "bruised violet",
        "palette_pool": ["bruised violet", "pallid ochre", "phosphorescent green"],
        "head": "a soft head crowned with pulsing fungal caps and gills",
        "eyes": "clusters of simple light-sensing ocelli",
        "integument": "spongy mycelial flesh threaded with glowing veins",
        "arms": "soft branching arms",
        "hands": "frond-tipped hands",
        "legs_feet": "a root-like spreading base",
        "extras": "drifting clouds of luminous spores",
    },
    "hive drone": {
        "class": "Aliens", "palette": "amber and black",
        "palette_pool": ["amber and black", "jade and black"],
        "head": "a smooth chitin-plated drone head with sensory antennae",
        "eyes": "huge faceted hexagonal eyes",
        "integument": "a resinous segmented carapace",
        "arms": "four slender working arms",
        "hands": "fine multi-jointed manipulators",
        "legs_feet": "digitigrade insectoid legs",
        "wings": "a folded pair of gossamer wings",
    },
    "blob alien": {
        "class": "Aliens", "palette": "translucent cyan",
        "palette_pool": ["cyan", "lime green", "rose", "amber", "violet", "magenta",
                         "aqua", "pale pink", "lilac", "acid green"],
        "head": "a featureless rounded head that ripples constantly",
        "eyes": "dark spots that surface and submerge as eyes",
        "integument": "a semi-fluid translucent gelatinous body",
        "arms": "pseudopod arms that form and melt",
        "hands": "blunt shifting protrusions",
        "legs_feet": "a flowing amorphous base",
        "extras": "swallowed motes drifting inside",
    },

    # --- Mythic & Fantasy (more) -----------------------------------------
    "phoenix": {
        "class": "Mythic & Fantasy", "palette": "fiery orange-gold",
        "palette_pool": ["fiery orange-gold", "deep crimson-and-gold", "blue-white flame"],
        "head": "a regal bird head with a golden beak and a crest of flame-feathers",
        "eyes": "burning ember eyes",
        "integument": "radiant plumage that smoulders at the edges",
        "arms": "fiery feathered arms",
        "hands": "golden taloned hands",
        "legs_feet": "scaled legs wreathed in low flame",
        "wings": "great wings of living fire",
        "tail": "a streaming tail of ember-feathers",
    },
    "unicorn": {
        "class": "Mythic & Fantasy", "palette": "pearl-white",
        "head": "a fine equine head bearing a single spiral horn",
        "eyes": "deep violet eyes",
        "integument": "a gleaming opalescent coat",
        "arms": "graceful arms",
        "hands": "slender hands",
        "legs_feet": "four slim feathered hooves",
        "tail": "a long silken tail",
        "extras": "a faint shimmering aura",
    },
    "kitsune": {
        "class": "Mythic & Fantasy", "palette": "white and gold",
        "palette_pool": ["white and gold", "russet red", "midnight black"],
        "head": "a delicate fox head with large upright ears",
        "eyes": "sly golden eyes",
        "integument": "soft luxurious fur",
        "arms": "slim graceful arms",
        "hands": "small black-clawed hands",
        "legs_feet": "neat digitigrade paws",
        "tail": "several flowing fox tails",
        "extras": "wisps of foxfire",
    },
    "sphinx": {
        "class": "Mythic & Fantasy", "palette": "sandstone-gold",
        "head": "a serene human head framed by a pharaonic headdress",
        "eyes": "knowing kohl-lined eyes",
        "integument": "a human face and chest joined to a lion's pelt",
        "arms": "feline-clawed forelimbs",
        "hands": "padded clawed paws",
        "legs_feet": "a lion's powerful haunches",
        "tail": "a tufted lion's tail",
        "wings": "great folded feathered wings",
    },
    "fairy": {
        "class": "Mythic & Fantasy", "palette": "luminous green",
        "palette_pool": ["luminous green", "lavender glow", "rose-gold shimmer",
                         "moonlight silver"],
        "head": "a delicate elfin head with pointed ears and an antenna-thin circlet",
        "eyes": "large luminous eyes",
        "integument": "smooth faintly glowing skin dusted with pollen",
        "arms": "slender arms",
        "hands": "tiny fine-fingered hands",
        "legs_feet": "dainty bare feet",
        "wings": "iridescent insect-like fairy wings",
        "extras": "a trail of glittering pixie dust",
    },
    "cyclops": {
        "class": "Mythic & Fantasy", "palette": "ruddy tan",
        "palette_pool": ["ruddy tan", "slate grey", "olive"],
        "head": "a heavy brutish head with a single great central eye",
        "eyes": "one enormous staring eye",
        "integument": "thick weathered skin over a giant's frame",
        "arms": "tree-trunk arms",
        "hands": "huge blunt-fingered hands",
        "legs_feet": "massive heavy legs",
    },
    "hydra": {
        "class": "Mythic & Fantasy", "palette": "bog-green",
        "palette_pool": ["bog-green", "swamp brown", "slate grey"],
        "head": "several serpentine heads writhing on long necks",
        "eyes": "many pairs of slitted yellow eyes",
        "integument": "slick overlapping reptilian scales",
        "arms": "clawed reptilian arms",
        "hands": "webbed taloned hands",
        "legs_feet": "squat powerful clawed legs",
        "tail": "a long thrashing tail",
    },

    # --- Plant & Fungal (more) -------------------------------------------
    "pumpkin head": {
        "class": "Plant & Fungal", "palette": "harvest orange",
        "palette_pool": ["harvest orange", "ghostly pale white", "deep moss green"],
        "head": "a carved pumpkin for a head with a flickering grin",
        "eyes": "glowing candle-lit eye holes",
        "integument": "a body of woven vine and dried cornhusk",
        "arms": "gnarled vine arms",
        "hands": "twiggy clawed hands",
        "legs_feet": "root-bound legs",
        "extras": "a curling stem and trailing leaves",
    },
    "bramble folk": {
        "class": "Plant & Fungal", "palette": "thorny dark green",
        "head": "a head woven of tangled thorny branches with a hollow face",
        "eyes": "small glinting eyes deep in the briar",
        "integument": "a body of dense interlaced thorned vines",
        "arms": "whip-like thorny arms",
        "hands": "barbed grasping tendrils",
        "legs_feet": "a creeping root-and-bramble base",
        "extras": "blooming dark roses among the thorns",
    },
    "lotus folk": {
        "class": "Plant & Fungal", "palette": "serene pink-jade",
        "palette_pool": ["serene pink-jade", "white-and-jade", "blue-and-jade"],
        "head": "a calm head crowned with a great lotus blossom",
        "eyes": "tranquil half-closed eyes",
        "integument": "smooth jade-green skin beaded with water",
        "arms": "graceful arms trailing lotus leaves",
        "hands": "soft petal-fingered hands",
        "legs_feet": "legs rooted in a broad lily-pad base",
        "extras": "floating petals drifting around the body",
    },

    # --- Mammals (expansion) ---------------------------------------------
    "horse": {
        "class": "Mammals", "palette": "chestnut",
        "palette_pool": ["chestnut", "jet black", "dapple grey", "palomino gold", "bay brown"],
        "head": "an equine head with a long muzzle, flared nostrils, and upright ears",
        "eyes": "large dark liquid eyes",
        "integument": "a sleek short-haired coat",
        "arms": "lean muscular arms",
        "hands": "blunt hoof-like hands",
        "legs_feet": "long hooved legs",
        "tail": "a long flowing tail",
    },
    "cat": {
        "class": "Mammals", "palette": "tabby grey",
        "palette_pool": ["tabby grey", "jet black", "ginger orange", "calico patched",
                         "smoky cream"],
        "head": "a sleek feline head with tufted ears and long whiskers",
        "eyes": "slit-pupiled green eyes",
        "integument": "soft short fur",
        "arms": "lithe arms",
        "hands": "soft paws with retractable claws",
        "legs_feet": "neat digitigrade paws",
        "tail": "a long expressive tail",
    },
    "rat": {
        "class": "Mammals", "palette": "dusty brown",
        "palette_pool": ["dusty brown", "charcoal grey", "pure white",
                         "black-and-white piebald"],
        "head": "a pointed rodent head with round ears and a twitching nose",
        "eyes": "small dark beady eyes",
        "integument": "short coarse fur",
        "arms": "scrawny clever arms",
        "hands": "tiny dexterous pink-fingered hands",
        "legs_feet": "small clawed feet",
        "tail": "a long scaly hairless tail",
    },
    "hedgehog": {
        "class": "Mammals", "palette": "earthy brown",
        "palette_pool": ["earthy brown", "cream-and-brown banded", "salt-and-pepper grey"],
        "head": "a small pointed-snouted head",
        "eyes": "tiny bright black eyes",
        "integument": "a back of stiff protective quills over soft fur",
        "arms": "stubby arms",
        "hands": "small clawed digging hands",
        "legs_feet": "short clawed feet",
        "extras": "a soft pale belly",
    },
    "panda": {
        "class": "Mammals", "palette": "black and white",
        "head": "a round bear head with dark eye-patches and rounded ears",
        "eyes": "small dark eyes",
        "integument": "thick plush patched fur",
        "arms": "stout arms",
        "hands": "broad padded paws with a false thumb",
        "legs_feet": "heavy plantigrade feet",
    },

    # --- Birds (expansion) -----------------------------------------------
    "flamingo": {
        "class": "Birds", "palette": "rosy pink",
        "palette_pool": ["rosy pink", "coral orange", "pale blush"],
        "head": "a small head on a very long S-curved neck with a black-tipped down-bent bill",
        "eyes": "pale round eyes",
        "integument": "fine soft plumage",
        "arms": "feathered arms",
        "hands": "slender clawed hands",
        "legs_feet": "extremely long stilt-like legs with webbed feet",
        "wings": "broad wings tipped in black",
    },
    "crow": {
        "class": "Birds", "palette": "glossy black",
        "head": "a sleek corvid head with a straight pointed beak",
        "eyes": "sharp clever dark eyes",
        "integument": "smooth iridescent feathers",
        "arms": "feathered arms",
        "hands": "slim clawed hands",
        "legs_feet": "wiry scaled feet",
        "wings": "broad rounded wings",
    },
    "toucan": {
        "class": "Birds", "palette": "black and white",
        "head": "a rounded head dominated by an enormous rainbow-banded curved bill",
        "eyes": "pale blue ringed eyes",
        "integument": "neat sleek plumage",
        "arms": "feathered arms",
        "hands": "small clawed hands",
        "legs_feet": "grey zygodactyl feet",
        "wings": "short rounded wings",
    },
    "ostrich": {
        "class": "Birds", "palette": "dusty grey-brown",
        "head": "a small flat head on an immensely long bare neck",
        "eyes": "huge long-lashed dark eyes",
        "integument": "a body of loose fluffy plumage",
        "arms": "small feathered arms",
        "hands": "two-clawed hands",
        "legs_feet": "enormously long powerful two-toed legs",
        "wings": "decorative plumed wings",
    },

    # --- Reptiles & Amphibians (expansion) -------------------------------
    "python": {
        "class": "Reptiles & Amphibians", "palette": "tan and brown",
        "palette_pool": ["tan and brown", "golden albino yellow", "charcoal-patterned grey"],
        "head": "a broad wedge-shaped serpent head with heat-sensing pits",
        "eyes": "fixed lidless eyes with vertical pupils",
        "integument": "smooth glossy patterned scales",
        "arms": "sinuous arms",
        "hands": "slim scaled hands",
        "legs_feet": "an enormously long coiling constrictor's body in place of legs",
        "extras": "a slow flickering forked tongue",
    },
    "sea turtle": {
        "class": "Reptiles & Amphibians", "palette": "olive green",
        "head": "a beaked turtle head with a gentle expression",
        "eyes": "wise dark eyes",
        "integument": "a streamlined patterned shell over leathery skin",
        "arms": "broad flipper arms",
        "hands": "fused flipper-hands",
        "legs_feet": "paddle-like rear flippers",
        "extras": "a smooth countershaded underside",
    },
    "axolotl": {
        "class": "Reptiles & Amphibians", "palette": "pale pink",
        "palette_pool": ["pale pink", "mottled charcoal", "golden albino", "leucistic white"],
        "head": "a wide-smiling axolotl head fringed with feathery external gills",
        "eyes": "tiny lidless dark eyes",
        "integument": "smooth translucent amphibian skin",
        "arms": "slender arms",
        "hands": "delicate four-fingered hands",
        "legs_feet": "small soft webbed feet",
        "tail": "a long finned tail",
    },
    "monitor lizard": {
        "class": "Reptiles & Amphibians", "palette": "muddy grey-green",
        "head": "a long heavy lizard head with a flickering forked tongue",
        "eyes": "alert reptilian eyes",
        "integument": "loose beaded scaled hide",
        "arms": "muscular scaled arms",
        "hands": "strong curved-clawed hands",
        "legs_feet": "sprawling clawed legs",
        "tail": "a long heavy tail",
    },

    # --- Insects & Arachnids (expansion) ---------------------------------
    "honeybee": {
        "class": "Insects & Arachnids", "palette": "amber and black",
        "head": "a fuzzy bee head with branched antennae",
        "eyes": "large dark compound eyes",
        "integument": "a fuzzy banded body",
        "arms": "slim segmented arms",
        "hands": "pollen-brushed clawed hands",
        "legs_feet": "six fuzzy legs with pollen baskets",
        "wings": "two pairs of small clear wings",
        "tail": "a fuzzy abdomen tipped with a stinger",
    },
    "grasshopper": {
        "class": "Insects & Arachnids", "palette": "leaf green",
        "palette_pool": ["leaf green", "sandy brown"],
        "head": "an angular grasshopper head with long antennae",
        "eyes": "rounded compound eyes",
        "integument": "a slender segmented exoskeleton",
        "arms": "short folded forelimbs",
        "hands": "clinging clawed grips",
        "legs_feet": "huge powerful spring-loaded hind legs",
        "wings": "folded narrow wings",
    },
    "firefly": {
        "class": "Insects & Arachnids", "palette": "black and amber",
        "head": "a small beetle head with thread-like antennae",
        "eyes": "round dark eyes",
        "integument": "a soft-shelled segmented body",
        "arms": "thin segmented arms",
        "hands": "small clinging claws",
        "legs_feet": "six thin legs",
        "wings": "delicate folded wing-cases",
        "extras": "a glowing bioluminescent lantern in the lower abdomen",
    },
    "snail": {
        "class": "Insects & Arachnids", "palette": "soft grey",
        "palette_pool": ["soft grey", "amber-and-brown banded"],
        "head": "a soft head with two long retractable eye-stalks and feeler tentacles",
        "eyes": "tiny eyes on the tips of long stalks",
        "integument": "soft moist glistening flesh",
        "arms": "slow soft arms",
        "hands": "blunt soft tips",
        "legs_feet": "a single gliding muscular foot leaving a glistening trail",
        "extras": "a large coiled spiral shell on the back",
    },

    # --- Marine Life (expansion) -----------------------------------------
    "squid": {
        "class": "Marine Life", "palette": "pearly mauve",
        "palette_pool": ["pearly mauve", "deep red", "translucent silver"],
        "head": "a streamlined torpedo-shaped mantle and head",
        "eyes": "large intelligent eyes",
        "integument": "smooth colour-shifting skin",
        "arms": "eight sucker-lined arms and two long feeding tentacles",
        "hands": "curling tentacle tips",
        "legs_feet": "a base of writhing tentacles",
        "extras": "a pair of triangular fins",
    },
    "seahorse": {
        "class": "Marine Life", "palette": "sunny yellow",
        "palette_pool": ["sunny yellow", "coral orange", "charcoal", "seafoam green"],
        "head": "a horse-like head with a tubular snout and a bony crown",
        "eyes": "independently swiveling eyes",
        "integument": "a ringed bony-plated body",
        "arms": "tiny fluttering arms",
        "hands": "delicate curled hands",
        "legs_feet": "a long prehensile coiling tail in place of legs",
        "wings": "a rapidly fluttering dorsal fin",
    },
    "pufferfish": {
        "class": "Marine Life", "palette": "sandy beige",
        "palette_pool": ["sandy beige", "golden spotted", "olive-green"],
        "head": "a round blunt head with a small beaked mouth",
        "eyes": "big round eyes",
        "integument": "an inflatable spine-studded skin",
        "arms": "small fin-like arms",
        "hands": "stubby webbed hands",
        "legs_feet": "short finned legs",
        "extras": "a body that puffs into a spiny sphere when alarmed",
    },
    "whale": {
        "class": "Marine Life", "palette": "slate blue-grey",
        "head": "a massive smooth head with a long baleen-lined jaw",
        "eyes": "small gentle eyes set far apart",
        "integument": "smooth rubbery countershaded skin",
        "arms": "enormous flipper arms",
        "hands": "broad fused flippers",
        "legs_feet": "a vast finned lower body",
        "tail": "huge horizontal tail flukes",
        "extras": "a pleated throat and a blowhole",
    },

    # --- Monsters (expansion) --------------------------------------------
    "skeleton": {
        "class": "Monsters", "palette": "bone white",
        "head": "a grinning bare skull",
        "eyes": "empty dark sockets with faint glints of light",
        "integument": "a frame of dry bare bones",
        "arms": "bare bony arms",
        "hands": "skeletal clutching hands",
        "legs_feet": "fleshless bone legs",
        "extras": "an exposed rattling ribcage",
    },
    "wraith": {
        "class": "Monsters", "palette": "shadow black",
        "head": "a hooded void where a face should be",
        "eyes": "two cold pinpoints of pale light",
        "integument": "a body of tattered drifting shadow and cold mist",
        "arms": "long ragged spectral arms",
        "hands": "skeletal grasping claws",
        "legs_feet": "a trailing shroud of darkness instead of legs",
        "extras": "a chill aura that dims nearby light",
    },
    "goblin": {
        "class": "Monsters", "palette": "sickly green",
        "palette_pool": ["sickly green", "muddy yellow-green", "ashen grey-green"],
        "head": "a small hook-nosed head with huge pointed ears and a wide fanged grin",
        "eyes": "sharp yellow eyes",
        "integument": "warty leathery hide",
        "arms": "wiry grasping arms",
        "hands": "long-fingered clawed hands",
        "legs_feet": "splayed clawed feet",
        "extras": "crooked jagged teeth",
    },
    "troll": {
        "class": "Monsters", "palette": "mossy grey-green",
        "palette_pool": ["mossy grey-green", "river-stone grey", "muddy brown"],
        "head": "a lumpen brutish head sheathed in the same warty hide, with a heavy brow and underbite tusks",
        "eyes": "small dull eyes",
        "integument": "thick warty rubbery hide",
        "arms": "enormous long dangling arms",
        "hands": "huge knuckled hands",
        "legs_feet": "squat powerful legs",
        "extras": "patches of moss and lichen growing on the skin",
    },
    "orc": {
        "class": "Monsters", "palette": "moss green",
        "palette_pool": ["moss green", "grey-green", "ash grey", "olive drab",
                         "dark forest green", "muddy umber"],
        "head": "a heavy-jawed brutish head with jutting lower tusks and a broad flat nose",
        "eyes": "fierce deep-set amber eyes",
        "integument": "tough weathered hide crossed with old battle scars",
        "arms": "hugely muscled arms",
        "hands": "broad thick-nailed hands",
        "legs_feet": "thick powerful legs",
        "extras": "notched ears and crude bone jewelry",
    },

    # --- Aliens (expansion) ----------------------------------------------
    "cephalopod alien": {
        "class": "Aliens", "palette": "deep violet",
        "palette_pool": ["deep violet", "bioluminescent teal", "mottled crimson"],
        "head": "a tall domed cranium with a beaked underside",
        "eyes": "huge horizontal-slit eyes",
        "integument": "smooth glistening colour-shifting skin",
        "arms": "a ring of long suckered tentacle arms",
        "hands": "fine curling tentacle tips",
        "legs_feet": "a gliding base of muscular tentacles",
        "extras": "skin that pulses with shifting bioluminescent patterns",
    },
    "plant alien": {
        "class": "Aliens", "palette": "verdant teal",
        "palette_pool": ["verdant teal", "magenta-veined green", "amber"],
        "head": "a head of folded petal-like fronds around a central pod",
        "eyes": "clusters of glassy seed-like eyes",
        "integument": "a body of fibrous vine and leaf woven over a sap-filled core",
        "arms": "branching tendril arms",
        "hands": "grasping leaf-bud hands",
        "legs_feet": "a spreading root-like base",
        "extras": "drifting motes of glowing pollen",
    },
    "android": {
        "class": "Aliens", "palette": "matte white and chrome",
        "palette_pool": ["matte white and chrome", "gloss black and gold", "gunmetal grey"],
        "head": "a smooth synthetic head with sculpted features and fine seam-lines",
        "eyes": "softly glowing optical lenses",
        "integument": "a sleek panelled synthetic shell over articulated joints",
        "arms": "precise mechanical arms",
        "hands": "articulated five-fingered hands",
        "legs_feet": "balanced servo-driven legs",
        "extras": "faint status lights running along the spine",
    },
    "porcelain cyborg": {
        "class": "Aliens", "palette": "porcelain white",
        "palette_pool": ["porcelain white", "electric blue", "neon magenta", "teal",
                         "amber", "violet", "rose gold", "jade green"],
        "head": "a face of smooth porcelain panels edged in bold black linework",
        "eyes": "mismatched glowing nonstandard eyes in shifting neon hues",
        "integument": "interlocking ceramic plating fused with fluid blob-like cybernetic "
                      "components and embedded micro-circuitry",
        "arms": "segmented porcelain-and-chrome arms with exposed actuators",
        "hands": "delicate jointed porcelain fingers tipped with metal",
        "legs_feet": "smooth panelled legs traced with glowing seam-lines",
        "extras": "a faint neon glow pulsing through the circuitry",
    },
    "chrome-flesh cyborg": {
        "class": "Aliens", "palette": "chrome and pale flesh",
        "palette_pool": ["chrome and pale flesh", "gunmetal and bronze",
                         "brushed steel and copper", "black chrome and neon",
                         "titanium and gold"],
        "head": "a half-metallic face where polished implants merge with organic skin "
                "and glowing circuit-scars",
        "eyes": "one human eye and one luminous mechanical optic",
        "integument": "interwoven layers of reflective metal and flesh laced with "
                      "holographic tattoos",
        "arms": "one organic arm and one fully cybernetic chrome arm",
        "hands": "a flesh hand and an articulated steel hand",
        "legs_feet": "reinforced cybernetic legs with visible pistons",
        "extras": "digital scars and softly glowing implant lines",
    },

    # --- Mythic & Fantasy (expansion) ------------------------------------
    "pegasus": {
        "class": "Mythic & Fantasy", "palette": "pearl white",
        "palette_pool": ["pearl white", "storm grey", "jet black"],
        "head": "a noble equine head with a flowing forelock",
        "eyes": "gentle dark eyes",
        "integument": "a gleaming short-haired coat",
        "arms": "graceful arms",
        "hands": "slim hands",
        "legs_feet": "four feathered hooves",
        "wings": "great feathered wings",
        "tail": "a long silken tail",
    },
    "chimera": {
        "class": "Mythic & Fantasy", "palette": "tawny and ash",
        "head": "a maned lion head flanked by a snarling goat head",
        "eyes": "fierce golden eyes",
        "integument": "a patchwork hide of lion fur and goat hair",
        "arms": "powerful clawed forelimbs",
        "hands": "heavy clawed paws",
        "legs_feet": "muscular clawed legs",
        "tail": "a hissing serpent in place of a tail",
        "wings": "leathery folded wings",
    },
    "manticore": {
        "class": "Mythic & Fantasy", "palette": "blood red",
        "palette_pool": ["blood red", "tawny brown"],
        "head": "a near-human leonine face furred to the jaw, with three rows of teeth",
        "eyes": "cruel amber eyes",
        "integument": "a dense lion-like pelt",
        "arms": "muscular clawed arms",
        "hands": "great clawed paws",
        "legs_feet": "powerful clawed legs",
        "tail": "a long scorpion tail bristling with venom spikes",
        "wings": "vast bat-like wings",
    },
    "cerberus": {
        "class": "Mythic & Fantasy", "palette": "charcoal black",
        "head": "three snarling hound heads on thick muscular necks",
        "eyes": "many pairs of burning red eyes",
        "integument": "a short coarse coat over corded muscle",
        "arms": "heavy clawed forelimbs",
        "hands": "broad clawed paws",
        "legs_feet": "powerful digitigrade legs",
        "tail": "a lashing serpent-tipped tail",
        "extras": "drool that hisses where it falls",
    },
    "yeti": {
        "class": "Mythic & Fantasy", "palette": "snow white",
        "head": "a broad apish head framed in the same shaggy fur, with a heavy brow and a wide flat nose",
        "eyes": "deep-set pale blue eyes",
        "integument": "a thick shaggy coat of long fur",
        "arms": "enormous powerful arms",
        "hands": "huge clawed hands",
        "legs_feet": "great clawed feet",
        "extras": "frost clinging to the fur",
    },

    # --- Plant & Fungal (expansion) --------------------------------------
    "cordyceps thrall": {
        "class": "Plant & Fungal", "palette": "ashen grey",
        "head": "a head split by a bloom of pale branching fungal stalks",
        "eyes": "eyes clouded over and overgrown",
        "integument": "decayed skin riddled with bursting fungal growths",
        "arms": "stiff overgrown arms",
        "hands": "clutching hands sprouting hyphae",
        "legs_feet": "shuffling root-bound legs",
        "extras": "puffs of drifting spores",
    },
    "mandrake": {
        "class": "Plant & Fungal", "palette": "muddy tan",
        "head": "a gnarled root-bulb head with a screaming knothole face",
        "eyes": "hollow knot eyes",
        "integument": "a body of twisted taproot wrapped in soil and leaves",
        "arms": "forked root arms",
        "hands": "clawing rootlet fingers",
        "legs_feet": "a tangle of dangling roots",
        "extras": "a crown of broad green leaves",
    },
    "sunflower folk": {
        "class": "Plant & Fungal", "palette": "leaf green",
        "head": "a head haloed by a great bright golden sunflower with a dark seeded center",
        "eyes": "small dark seed-like eyes",
        "integument": "a sturdy stalk-like body with broad leaves",
        "arms": "leafy arms",
        "hands": "petal-fringed hands",
        "legs_feet": "a rooted stem base",
        "extras": "a face that turns to follow the light",
    },

    # --- Additional forms across classes ----------------------------------
    "moss golem": {
        "class": "Plant & Fungal", "palette": "mossy green",
        "head": "a boulder-like head crusted with moss and lichen",
        "eyes": "deep-set glowing green eyes",
        "integument": "a craggy stone body bound with creeping moss",
        "arms": "thick mossy stone arms",
        "hands": "blunt rocky hands",
        "legs_feet": "heavy root-bound stone legs",
        "extras": "tiny ferns sprouting from the shoulders",
    },
    "pitcher plant folk": {
        "class": "Plant & Fungal", "palette": "veined maroon",
        "head": "a tall hooded pitcher-shaped head with a slick rim",
        "eyes": "small glistening eyes set on the hood",
        "integument": "a waxy tubular plant body",
        "arms": "slender vine arms",
        "hands": "curling tendril hands",
        "legs_feet": "a rooted bulbous base",
        "extras": "a faint sweet nectar sheen",
    },
    "fern folk": {
        "class": "Plant & Fungal", "palette": "deep forest green",
        "head": "a head crowned with unfurling fern fronds",
        "eyes": "gentle dark eyes",
        "integument": "a slender stem-like body wrapped in fronds",
        "arms": "frond-draped arms",
        "hands": "delicate leaflet hands",
        "legs_feet": "rooted tendril feet",
    },
    "bamboo folk": {
        "class": "Plant & Fungal", "palette": "jade green",
        "head": "a segmented bamboo-stalk head with leafy sprigs",
        "eyes": "narrow calm eyes",
        "integument": "a tall jointed bamboo-cane body",
        "arms": "straight cane arms",
        "hands": "splayed leaf hands",
        "legs_feet": "rooted cane legs",
    },
    "heron": {
        "class": "Birds", "palette": "slate blue-grey",
        "palette_pool": ["slate blue-grey", "pure white", "silvery grey"],
        "head": "a sleek heron head with a long dagger beak and a trailing crest",
        "eyes": "sharp yellow eyes",
        "integument": "smooth grey plumage",
        "arms": "long folded wing-arms",
        "hands": "slim grasping hands",
        "legs_feet": "long stilt-like legs with splayed toes",
        "wings": "broad grey flight wings",
    },
    "hummingbird": {
        "class": "Birds", "palette": "iridescent emerald",
        "palette_pool": ["iridescent emerald", "ruby-throated green", "sapphire blue",
                         "iridescent violet"],
        "head": "a tiny hummingbird head with a needle-thin bill",
        "eyes": "bright bead-like eyes",
        "integument": "shimmering iridescent plumage",
        "arms": "blur-fast wing-arms",
        "hands": "delicate clawed hands",
        "legs_feet": "tiny perching feet",
        "wings": "a pair of whirring iridescent wings",
    },
    "cockatoo": {
        "class": "Birds", "palette": "white with a sulphur crest",
        "palette_pool": ["white with a sulphur crest", "salmon pink", "smoky black"],
        "head": "a crested cockatoo head with a curved beak",
        "eyes": "round dark eyes",
        "integument": "soft white plumage",
        "arms": "feathered arms",
        "hands": "zygodactyl gripping hands",
        "legs_feet": "scaly grey perching feet",
        "wings": "broad white wings",
        "extras": "a raised expressive yellow crest",
    },
    "newt": {
        "class": "Reptiles & Amphibians", "palette": "olive and orange",
        "head": "a smooth newt head with a wide gentle mouth",
        "eyes": "small glossy black eyes",
        "integument": "moist smooth amphibian skin",
        "arms": "slender clawless arms",
        "hands": "soft webbed hands",
        "legs_feet": "short webbed feet",
        "tail": "a flattened swimming tail",
    },
    "gila monster": {
        "class": "Reptiles & Amphibians", "palette": "black and coral",
        "head": "a blunt gila-monster head with a heavy jaw",
        "eyes": "small dark beady eyes",
        "integument": "beaded bumpy banded scales",
        "arms": "stout muscular arms",
        "hands": "strong clawed hands",
        "legs_feet": "sprawling clawed feet",
        "tail": "a thick fat-storing tail",
    },
    "horned lizard": {
        "class": "Reptiles & Amphibians", "palette": "desert tan",
        "head": "a flat horned-lizard head fringed with sharp spines",
        "eyes": "small alert eyes",
        "integument": "rough spiny pebbled scales",
        "arms": "short spiny arms",
        "hands": "clawed grasping hands",
        "legs_feet": "splayed clawed feet",
    },
    "lynx": {
        "class": "Mammals", "palette": "silvery grey",
        "palette_pool": ["silvery grey", "sandy tawny", "smoky blue-grey"],
        "head": "a tufted-eared lynx head with a ruffed face",
        "eyes": "pale piercing green eyes",
        "integument": "thick spotted winter fur",
        "arms": "powerful furred arms",
        "hands": "padded clawed hands",
        "legs_feet": "broad snow-padded paws",
        "tail": "a short black-tipped tail",
    },
    "otter": {
        "class": "Mammals", "palette": "warm brown",
        "palette_pool": ["warm brown", "dark chocolate", "silvery river-grey"],
        "head": "a sleek round otter head with bristling whiskers",
        "eyes": "bright dark eyes",
        "integument": "dense water-repellent fur",
        "arms": "lithe webbed arms",
        "hands": "dexterous webbed hands",
        "legs_feet": "webbed paddling feet",
        "tail": "a thick tapering rudder tail",
    },
    "nautilus": {
        "class": "Marine Life", "palette": "cream and russet",
        "head": "a hooded nautilus head ringed with slender tentacles",
        "eyes": "simple pinhole eyes",
        # 2.4.0: placed on the back, or the shell vanished and only a person was left.
        "integument": "a tiger-striped coiled spiral shell carried on the back like a snail's, over soft pale flesh",
        "arms": "many small grasping tentacle-arms",
        "hands": "clusters of fine tentacle tips",
        "extras": "a gentle jet-propulsion siphon",
        # 2.4.0: in Anthropomorphic form a whole nautilus rendered beside a person.
        "anthro": {
            "head": "a head shaped like a coiled nautilus shell, slender tentacles around the mouth",
            "integument": "smooth skin banded with tiger stripes",
            "arms": "two slender arms",
            "hands": "hands with fine tentacle-tip fingers",
            "extras": "",
        },
    },
    "djinn": {
        "class": "Mythic & Fantasy", "palette": "smokeless blue flame",
        "head": "a regal horned djinn head wreathed in curling smoke",
        "eyes": "glowing molten-gold eyes",
        "integument": "a body of swirling smoke over ember-lit skin",
        "arms": "powerful smoke-wreathed arms",
        "hands": "broad ringed hands",
        "legs_feet": "a coiling trail of smoke instead of legs",
        "extras": "drifting embers and a faint heat-haze",
        "palette_pool": ["smokeless blue flame", "ember orange", "violet smoke", "emerald vapor"],
    },
    "gaseous alien": {
        "class": "Aliens", "palette": "luminous cyan",
        "head": "a diffuse glowing core suggesting a head within a gas cloud",
        "eyes": "scattered points of brighter light for eyes",
        "integument": "a shifting translucent cloud of luminous gas",
        # 2.4.0: "tendrils ... for arms" rendered a third arm.
        "arms": "two arms of condensing vapor",
        "hands": "wisps that gather into hand-like shapes",
        "extras": "a slow internal aurora",
        "palette_pool": ["luminous cyan", "rose nebula", "amber haze", "violet plasma", "pale green glow"],
        # 2.4.0: "humanoid gaseous alien" rendered a grey alien beside a gas cloud.
        "anthro": {
            "subject": "humanoid figure made entirely of glowing gas",
            "head": "a head of dense glowing vapor with no solid face",
            "integument": "a translucent body of swirling luminous gas",
        },
    },

    # --- Mammals (0.44 expansion) ------------------------------------------
    "hyena": {
        "class": "Mammals", "palette": "sandy brown with dark spots",
        "palette_pool": ["sandy brown with dark spots", "grey-brown with dark stripes",
                         "pale tan with faint spots"],
        "head": "a broad hyena head with rounded ears and powerful crushing jaws",
        "eyes": "sharp amber eyes",
        "integument": "coarse mottled fur with a bristling neck mane",
        "arms": "sloped muscular forelimbs",
        "hands": "blunt-clawed paws",
        "legs_feet": "sturdy digitigrade paws",
        "tail": "a short bushy tail",
    },
    "kangaroo": {
        "class": "Mammals", "palette": "reddish tan",
        "palette_pool": ["reddish tan", "silvery grey", "dark charcoal brown"],
        "head": "a slender kangaroo head with long upright ears",
        "eyes": "large dark eyes",
        "integument": "short dense fur",
        "arms": "short muscular forearms",
        "hands": "small clawed paws",
        "legs_feet": "massive powerful hind legs built for leaping",
        "tail": "a thick muscular balancing tail",
    },
    "goat": {
        "class": "Mammals", "palette": "white and brown patched",
        "palette_pool": ["white and brown patched", "solid black", "grey and white",
                         "chestnut brown"],
        "head": "a narrow goat head with curved ridged horns and a short beard",
        "eyes": "pale rectangular-pupiled eyes",
        "integument": "coarse shaggy fur",
        "arms": "slender sturdy forelegs",
        "hands": "small cloven-hooved forefeet",
        "legs_feet": "sure-footed cloven hooves",
        "tail": "a short upturned tail",
    },
    "giraffe": {
        "class": "Mammals", "palette": "tan with brown patches",
        "head": "a small elongated head with short skin-covered horns",
        "eyes": "large long-lashed eyes",
        "integument": "short coat patterned in irregular brown patches over tan",
        "arms": "extremely long slender forelegs",
        "hands": "broad cloven-hooved forefeet",
        "legs_feet": "long slender cloven-hooved legs",
        "tail": "a long tufted tail",
        "extras": "an exceptionally long flexible neck",
    },
    "red panda": {
        "class": "Mammals", "palette": "rusty red and cream",
        "head": "a round face with white markings and small rounded ears",
        "eyes": "small dark eyes",
        "integument": "dense soft rust-red fur with a cream underbelly",
        "arms": "short nimble arms",
        "hands": "dexterous clawed paws with a false thumb",
        "legs_feet": "short sturdy legs with plantigrade paws",
        "tail": "a long bushy ringed tail",
    },
    "boar": {
        "class": "Mammals", "palette": "dark bristled brown",
        "palette_pool": ["dark bristled brown", "grizzled grey", "reddish brown"],
        "head": "a heavy tusked boar head with a broad snout",
        "eyes": "small deep-set eyes",
        "integument": "coarse bristling hide",
        "arms": "stocky muscular forelegs",
        "hands": "cloven-hooved forefeet",
        "legs_feet": "sturdy cloven-hooved legs",
        "tail": "a short curled tail",
    },
    "koala": {
        "class": "Mammals", "palette": "ash grey",
        "palette_pool": ["ash grey", "brownish grey", "silvery grey"],
        "head": "a round fuzzy-eared head with a large leathery nose",
        "eyes": "small dark drowsy eyes",
        "integument": "thick soft wool-like fur",
        "arms": "long strong climbing arms",
        "hands": "clawed gripping paws with opposable digits",
        "legs_feet": "clawed gripping feet",
        "tail": "a vestigial stub tail",
    },

    # --- Birds (0.44 expansion) --------------------------------------------
    "rooster": {
        "class": "Birds", "palette": "iridescent black and orange",
        "palette_pool": ["iridescent black and orange", "pure white",
                         "speckled brown and black", "golden and black"],
        "head": "a proud head crowned with a bright red comb and dangling wattles",
        "eyes": "sharp orange eyes",
        "integument": "glossy layered plumage",
        "arms": "compact feathered arms",
        "hands": "spurred clawed hands",
        "legs_feet": "scaled spurred feet",
        "tail": "sweeping arched tail plumes",
    },
    "crane": {
        "class": "Birds", "palette": "pure white",
        "palette_pool": ["pure white", "soft grey", "grey with a crimson crown"],
        "head": "an elegant slender head with a bare patch of colour at the crown",
        "eyes": "clear amber eyes",
        "integument": "sleek smooth plumage",
        "arms": "long elegant feathered arms",
        "hands": "slender clawed hands",
        "legs_feet": "long stilt-like wading legs",
        "wings": "broad graceful wings",
        "tail": "delicate trailing tail plumes",
    },

    # --- Reptiles & Amphibians (0.44 expansion) -----------------------------
    "raptor": {
        "class": "Reptiles & Amphibians", "palette": "mottled green and brown",
        "palette_pool": ["mottled green and brown", "sandy tan with dark stripes",
                         "slate grey with pale banding"],
        "head": "a narrow predatory head with rows of serrated teeth",
        "eyes": "keen forward-facing eyes",
        "integument": "fine feather-like scales along a lean muscular frame",
        "arms": "short powerful clawed arms",
        "hands": "sharp sickle-clawed hands",
        "legs_feet": "long powerful legs with a curved killing claw",
        "tail": "a long stiff balancing tail",
    },
    "triceratops": {
        "class": "Reptiles & Amphibians", "palette": "slate grey-green",
        "palette_pool": ["slate grey-green", "earthy brown", "mottled olive"],
        "head": "a massive head crowned with a bony frill and three long horns",
        "eyes": "small deep-set eyes",
        "integument": "thick pebbled hide",
        "arms": "sturdy pillar-like forelegs",
        "hands": "broad clawed forefeet",
        "legs_feet": "massive column-like hind legs",
        "tail": "a thick heavy tail",
    },

    # --- Marine Life (0.44 expansion) ---------------------------------------
    "koi": {
        "class": "Marine Life", "palette": "white and orange",
        "palette_pool": ["white and orange", "solid gold", "black and calico patched",
                         "platinum white"],
        "head": "a rounded fish head with barbels at the mouth",
        "eyes": "large glassy eyes",
        "integument": "smooth overlapping scales",
        "arms": "small pectoral fins",
        "hands": "delicate fin edges",
        "tail": "a broad flowing tail fin",
        "extras": "long trailing ornamental fins",
    },
    "mantis shrimp": {
        "class": "Marine Life", "palette": "iridescent blue and green",
        "palette_pool": ["iridescent blue and green", "vivid orange and violet",
                         "peacock teal and magenta"],
        "head": "a compact armored head with large complex stalked eyes",
        "eyes": "huge multicoloured compound eyes",
        "integument": "a segmented iridescent exoskeleton",
        "arms": "powerful raptorial striking claws",
        "hands": "clubbed smashing appendages",
        "legs_feet": "rows of paddling swimmerets",
        "tail": "a broad armored tail fan",
    },

    # --- Insects & Arachnids (0.44 expansion) -------------------------------
    "ladybug": {
        "class": "Insects & Arachnids", "palette": "red with black spots",
        "palette_pool": ["red with black spots", "orange with black spots",
                         "yellow with black spots"],
        "head": "a tiny rounded head with short clubbed antennae",
        "eyes": "small compound eyes",
        "integument": "a smooth domed spotted exoskeleton shell",
        "arms": "slender jointed forelimbs",
        "hands": "tiny gripping claws",
        "legs_feet": "six slender jointed legs",
        "wings": "a hard spotted shell concealing sheer flight wings",
    },

    # --- Mythic & Fantasy (0.44 expansion) ----------------------------------
    "gorgon": {
        "class": "Mythic & Fantasy", "palette": "ashen grey-green",
        "head": "a striking feminine head crowned with a writhing mass of living serpents",
        "eyes": "stone-cold petrifying eyes",
        "integument": "scaled ashen-toned skin",
        "arms": "elegant scaled arms",
        "hands": "clawed hands",
        "legs_feet": "sinuous scaled legs",
        "extras": "a low continuous hiss from the serpent hair",
    },
    "oni": {
        "class": "Mythic & Fantasy", "palette": "crimson red",
        "palette_pool": ["crimson red", "deep blue", "forest green", "ashen grey"],
        "head": "a fearsome horned head with a wide fanged snarl",
        "eyes": "burning yellow eyes",
        "integument": "thick tough hide",
        "arms": "massive muscular arms",
        "hands": "huge clawed hands",
        "legs_feet": "powerful clawed legs",
        "extras": "a tattered tiger-striped loincloth",
    },
    "tengu": {
        "class": "Mythic & Fantasy", "palette": "deep red",
        "head": "a proud head with a long protruding nose or a hooked beak",
        "eyes": "piercing golden eyes",
        "integument": "weathered reddish skin",
        "arms": "feathered muscular arms",
        "hands": "taloned hands",
        "legs_feet": "clawed birdlike feet",
        "wings": "great black-feathered wings",
        "extras": "a tokin cap and a feathered fan",
    },
    "kraken": {
        "class": "Mythic & Fantasy", "palette": "deep abyssal purple",
        "palette_pool": ["deep abyssal purple", "inky black", "bruised green-grey"],
        "head": "a colossal bulbous head with a sharp parrot-like beak",
        "eyes": "enormous lidless eyes",
        "integument": "thick barnacle-crusted rubbery skin",
        "arms": "massive writhing tentacled arms lined with suckers",
        "hands": "sucker-lined tentacle tips",
        "extras": "trailing curtains of kelp and barnacles",
    },
    "wendigo": {
        "class": "Mythic & Fantasy", "palette": "frost-pale grey",
        "head": "a gaunt skeletal head with antlers and a torn mouth",
        "eyes": "hollow glowing eyes",
        "integument": "desiccated skin stretched tight over bone",
        "arms": "unnaturally long emaciated arms",
        "hands": "long clawed skeletal hands",
        "legs_feet": "long clawed emaciated legs",
        "extras": "a faint icy mist clinging to the frame",
    },
    "dryad": {
        "class": "Mythic & Fantasy", "palette": "pale bark brown",
        "palette_pool": ["pale bark brown", "silver birch white", "mossy green-brown"],
        "head": "a serene feminine head crowned with a tangle of small leafy twigs",
        "eyes": "deep forest-green eyes",
        "integument": "smooth bark-textured skin dappled with moss",
        "arms": "slender branch-like arms",
        "hands": "elegant twig-fingered hands",
        "legs_feet": "root-textured legs",
        "extras": "small leaves and blossoms threaded through the hair",
    },
    "ghoul": {
        "class": "Mythic & Fantasy", "palette": "sickly grey-green",
        "head": "a gaunt hollow-cheeked head with a jaw full of jagged teeth",
        "eyes": "sunken glassy eyes",
        "integument": "sallow decaying skin stretched over a lean frame",
        "arms": "wiry sinewy arms",
        "hands": "long blackened claws",
        "legs_feet": "crouched sinewy legs",
        "extras": "a faint charnel reek",
    },
    "banshee": {
        "class": "Mythic & Fantasy", "palette": "spectral pale grey",
        "head": "a mournful wailing head framed by streaming hair",
        "eyes": "hollow weeping eyes",
        "integument": "translucent wisp-thin spectral skin",
        "arms": "trailing wispy arms",
        "hands": "long tapering ghostly fingers",
        "extras": "a tattered trailing grey shroud and a faint keening wail",
    },

    # === 0.67.0 additions ================================================
    # Integuments stay colour-free (palette supplies the hue; the node reflows
    # the article). Pattern/texture words ride in the integument; markings that
    # are NOT the palette (a cardinal's black mask) stay in head/extras.
    # --- Mammals ---
    "leopard": {
        "class": "Mammals", "palette": "tawny gold",
        "palette_pool": ["tawny gold", "smoky black", "pale desert gold"],
        "head": "a sleek feline head with small rounded ears and long white whiskers",
        "eyes": "pale green predatory eyes",
        "integument": "short dense fur patterned with dark rosettes",
        "arms": "lean powerful arms",
        "hands": "heavy soft-padded paws with retractable claws",
        "legs_feet": "muscular digitigrade legs",
        "tail": "a long low-slung spotted tail",
    },
    "zebra": {
        "class": "Mammals", "palette": "black-and-white",
        "head": "an equine head with a stiff upright mane and large rounded ears",
        "eyes": "large dark eyes",
        "integument": "a sleek boldly striped coat",
        "arms": "lean muscular arms",
        "hands": "blunt hoof-like hands",
        "legs_feet": "slender hooved legs",
        "tail": "a tufted black-tipped tail",
    },
    "rhinoceros": {
        "class": "Mammals", "palette": "slate grey",
        "palette_pool": ["slate grey", "muddy brown"],
        "head": "a massive rhino head with a great curved nose horn and a smaller second horn",
        "eyes": "small deep-set eyes",
        "integument": "thick folded armor-plated hide",
        "arms": "enormously thick arms",
        "hands": "broad three-toed hands",
        "legs_feet": "stump-like pillar legs",
        "tail": "a thin tufted tail",
    },
    "hippopotamus": {
        "class": "Mammals", "palette": "slate grey",
        "palette_pool": ["slate grey", "muddy pinkish-brown"],
        "head": "an enormous blunt hippo head with a vast tooth-lined gape and tiny ears",
        "eyes": "small eyes set high on the head",
        "integument": "smooth barrel-bodied hide",
        "arms": "thick stubby arms",
        "hands": "broad blunt-toed hands",
        "legs_feet": "short pillar legs",
        "tail": "a small flat paddle tail",
    },
    "chimpanzee": {
        "class": "Mammals", "palette": "black",
        "palette_pool": ["black", "dark brown"],
        "head": "an expressive chimp face with prominent brows, large ears and a broad flat nose",
        "eyes": "deep-set brown eyes",
        "integument": "a coat of coarse shaggy hair with a bare-skinned face and hands",
        "arms": "long powerful arms",
        "hands": "large dexterous hands with opposable thumbs",
        "legs_feet": "short bowed legs with grasping feet",
    },
    "squirrel": {
        "class": "Mammals", "palette": "russet-brown",
        "palette_pool": ["russet-brown", "silver grey", "jet black", "tawny red"],
        "head": "a small rounded rodent head with tufted ears and a twitching nose",
        "eyes": "large bright black eyes",
        "integument": "soft dense fur",
        "arms": "small nimble arms",
        "hands": "tiny clawed grasping paws",
        "legs_feet": "quick clawed feet",
        "tail": "a huge bushy plume of a tail",
    },
    "camel": {
        "class": "Mammals", "palette": "sandy tan",
        "palette_pool": ["sandy tan", "fawn brown", "cream"],
        "head": "a long-faced camel head with a split upper lip and heavy lashes",
        "eyes": "heavy-lidded long-lashed eyes",
        "integument": "shaggy sun-bleached fur",
        "arms": "long knobby-kneed arms",
        "hands": "broad two-toed padded hands",
        "legs_feet": "long callused legs",
        "extras": "one or two humped ridges along the back",
    },
    # --- Birds ---
    "dove": {
        "class": "Birds", "palette": "soft dove grey",
        "palette_pool": ["soft dove grey", "pure white", "warm fawn"],
        "head": "a small rounded dove head with a short slender beak",
        "eyes": "gentle dark eyes ringed in pale skin",
        "integument": "smooth soft plumage",
        "arms": "feathered arms",
        "hands": "small clawed hands",
        "legs_feet": "short pink scaled legs",
        "wings": "broad softly rounded wings",
    },
    "mallard duck": {
        "class": "Birds", "palette": "iridescent bottle-green",
        "palette_pool": ["iridescent bottle-green", "mottled brown"],
        "head": "a rounded duck head with a broad flat orange bill",
        "eyes": "small dark eyes",
        "integument": "sleek water-repellent plumage",
        "arms": "feathered arms",
        "hands": "webbed clawed hands",
        "legs_feet": "webbed orange feet",
        "wings": "compact wings with a blue speculum patch",
        "tail": "a short upturned tail",
    },
    "cardinal": {
        "class": "Birds", "palette": "vivid crimson",
        "head": "a crested songbird head with a black face mask and a short conical orange beak",
        "eyes": "small dark eyes",
        "integument": "sleek close-packed plumage",
        "arms": "feathered arms",
        "hands": "small clawed hands",
        "legs_feet": "slim scaled legs",
        "wings": "rounded wings",
        "extras": "a tall pointed head crest",
    },
    "kingfisher": {
        "class": "Birds", "palette": "brilliant azure-blue",
        "palette_pool": ["brilliant azure-blue", "turquoise"],
        "head": "a large-headed kingfisher head with a long dagger-like beak",
        "eyes": "small dark eyes",
        "integument": "sleek close-packed plumage",
        "arms": "feathered arms",
        "hands": "tiny clawed hands",
        "legs_feet": "short red scaled legs",
        "wings": "short rounded wings",
        "extras": "a bright rufous-orange breast",
    },
    # --- Reptiles & Amphibians ---
    "tyrannosaurus rex": {
        "class": "Reptiles & Amphibians", "palette": "mottled olive-green",
        "palette_pool": ["mottled olive-green", "greyish brown", "dark slate"],
        "head": "a massive tyrannosaur head with bone-crushing jaws and rows of serrated teeth",
        "eyes": "small forward-facing predatory eyes",
        "integument": "pebbled scaly hide with a sparse bristle of feathers",
        "arms": "tiny two-clawed forelimbs",
        "hands": "small two-fingered claws",
        "legs_feet": "enormous powerful bird-like legs with taloned feet",
        "tail": "a long heavy counterbalancing tail",
    },
    "rattlesnake": {
        "class": "Reptiles & Amphibians", "palette": "sandy tan",
        "palette_pool": ["sandy tan", "dusty brown", "olive grey"],
        "head": "a broad triangular pit-viper head with heat-sensing pits",
        "eyes": "vertical-slit eyes",
        "integument": "keeled diamond-patterned scales",
        "arms": "sinuous scaled arms",
        "hands": "slim scaled hands",
        "legs_feet": "a thick coiling serpentine lower body",
        "tail": "a buzzing segmented rattle at the tail tip",
        "extras": "a forked flickering tongue",
    },
    "alligator": {
        "class": "Reptiles & Amphibians", "palette": "dark olive",
        "palette_pool": ["dark olive", "blackish grey"],
        "head": "a broad flat alligator head with a rounded snout and jagged teeth",
        "eyes": "raised golden slit-pupiled eyes",
        "integument": "bony armored osteoderm-ridged hide",
        "arms": "short muscular arms",
        "hands": "clawed webbed hands",
        "legs_feet": "short sprawling clawed legs",
        "tail": "a long powerful keeled tail",
    },
    # --- Marine Life ---
    "seal": {
        "class": "Marine Life", "palette": "silver-grey",
        "palette_pool": ["silver-grey", "spotted dark grey", "sandy brown"],
        "head": "a round whiskered seal head with large nostrils",
        "eyes": "huge liquid dark eyes",
        "integument": "sleek smooth blubbery skin",
        "arms": "short flipper arms",
        "hands": "clawed flipper-hands",
        "legs_feet": "hind flippers fused into a finned lower body",
        "extras": "stiff sensitive whiskers",
    },
    "starfish": {
        "class": "Marine Life", "palette": "coral orange",
        "palette_pool": ["coral orange", "deep red", "sandy beige", "royal blue"],
        "head": "a smooth domed head marked with a central madreporite",
        "eyes": "simple eye-spots at the tip of each arm",
        "integument": "tough pebbled star-patterned skin",
        "arms": "several tapering radial arms lined with tube feet",
        "hands": "tube-foot-tipped arm ends",
        "legs_feet": "tapering radial lower limbs lined with tube feet",
        "extras": "the slow regrowth of any lost arm",
    },
    "clownfish": {
        "class": "Marine Life", "palette": "bright orange",
        "palette_pool": ["bright orange", "inky black-and-white"],
        "head": "a small rounded fish head with a blunt snout",
        "eyes": "round dark eyes",
        "integument": "smooth scaleless skin marked with bold white bands edged in black",
        "arms": "small fin-like arms",
        "hands": "webbed fin-hands",
        "legs_feet": "a finned lower body",
        "tail": "a rounded fan tail",
    },
    "narwhal": {
        "class": "Marine Life", "palette": "mottled blue-grey",
        "palette_pool": ["mottled blue-grey", "pale spotted grey"],
        "head": "a rounded narwhal head with a single long spiralled ivory tusk",
        "eyes": "small dark eyes",
        "integument": "smooth cetacean skin",
        "arms": "short flipper arms",
        "hands": "paddle-like flipper hands",
        "legs_feet": "a tapering finned lower body",
        "tail": "wide horizontal tail flukes",
    },
    # --- Insects & Arachnids ---
    "scarab beetle": {
        "class": "Insects & Arachnids", "palette": "iridescent emerald",
        "palette_pool": ["iridescent emerald", "metallic gold", "glossy black", "burnished copper"],
        "head": "a compact beetle head with clubbed antennae and toothed mandibles",
        "eyes": "small round compound eyes",
        "integument": "a hard glossy domed carapace",
        "arms": "spined digging forelimbs",
        "hands": "toothed rake-like claws",
        "legs_feet": "six spined clawed legs",
        "wings": "hardened wing-cases over folded flight wings",
    },
    "cicada": {
        "class": "Insects & Arachnids", "palette": "olive-brown",
        "palette_pool": ["olive-brown", "glossy black with green veining"],
        "head": "a broad blunt cicada head with short bristle antennae",
        "eyes": "wide-set bulbous red eyes",
        "integument": "a stout chitinous body",
        "arms": "stout clasping forelimbs",
        "hands": "small clawed grips",
        "legs_feet": "six clinging clawed legs",
        # 2.4.0: "held roof-like" alone rendered the wings across the chest.
        "wings": "large clear veined membranous wings folded roof-like over the back",
        "extras": "a loud droning song from the abdomen",
        # 2.4.0: in Anthropomorphic form a giant cicada rendered behind a shirt.
        "anthro": {
            "subject": "insectoid humanoid",
            "head": "a human-sized cicada head with short bristle antennae",
            "integument": "a chitinous exoskeleton over the torso",
            "arms": "two clasping insect arms",
            "legs_feet": "two jointed insect legs",
        },
    },
    # --- Monsters ---
    "ogre": {
        "class": "Monsters", "palette": "mottled green-grey",
        "palette_pool": ["mottled green-grey", "muddy brown", "greyish tan"],
        "head": "a huge brutish head with a heavy jutting jaw, a tusked underbite and cauliflower ears",
        "eyes": "small piggish eyes",
        "integument": "thick warty leathery hide",
        "arms": "enormously thick muscled arms",
        "hands": "great filthy-nailed hands",
        "legs_feet": "tree-trunk legs with broad flat feet",
        "extras": "a rank hunched bulk",
    },
    # --- Mythic & Fantasy ---
    "basilisk": {
        "class": "Mythic & Fantasy", "palette": "venomous green",
        "palette_pool": ["venomous green", "coal black", "sickly yellow"],
        "head": "a crested serpent-king head with a comb-like crown of spines",
        "eyes": "deadly petrifying eyes",
        "integument": "glossy overlapping serpentine scales",
        "arms": "sinuous clawed arms",
        "hands": "sharp taloned hands",
        "legs_feet": "a long coiling serpentine lower body",
        "extras": "a venomous forked tongue",
    },
    "wyvern": {
        "class": "Mythic & Fantasy", "palette": "slate grey",
        "palette_pool": ["slate grey", "forest green", "rust red", "bone white"],
        "head": "a horned draconic head with a narrow fanged snout",
        "eyes": "slit-pupiled amber eyes",
        "integument": "tough overlapping scales",
        "arms": "wings that double as clawed forelimbs",
        "hands": "hooked wing-claws",
        "legs_feet": "two powerful taloned hind legs",
        "tail": "a long tail tipped with a venomous barb",
        "wings": "broad leathery bat-like wings",
    },
    "leprechaun": {
        "class": "Mythic & Fantasy", "palette": "ruddy freckled",
        # 2.2.0: the palette supplies "ruddy freckled", so the integument must not repeat
        # it. The beard is the folklore look; the gallery tile is pinned Male
        # (render_gallery._GALLERY_GENDER) since creature slots have no gender gate.
        "head": "a wizened impish face with a ruddy grin, pointed ears and a ginger beard",
        "eyes": "twinkling green eyes",
        "integument": "skin",
        "arms": "wiry little arms",
        "hands": "nimble small hands",
        "legs_feet": "short bandy legs",
        "extras": "a diminutive stature and a mischievous air",
    },
    "mothman": {
        "class": "Mythic & Fantasy", "palette": "charcoal grey",
        "palette_pool": ["charcoal grey", "dark brown"],
        "head": "a hunched neckless head dominated by two enormous eyes",
        "eyes": "huge glowing red eyes",
        "integument": "a body covered in short dark moth-like fur",
        "arms": "clawed arms",
        "hands": "clawed grasping hands",
        "legs_feet": "digitigrade clawed legs",
        "wings": "vast dark moth-like wings",
        "extras": "a faint dusting of scales shed from the wings",
    },
    "chupacabra": {
        # 2.11.0. The 1990s Puerto Rican cryptid: a hunched, hairless reptilian biped
        # with a ridge of quills down the spine and fangs. Not the later mangy-dog
        # sightings, which the wolf and hyena already render.
        "class": "Mythic & Fantasy", "palette": "grey-green",
        "palette_pool": ["grey-green", "ashen grey", "dusky olive"],
        "head": "a narrow hairless reptilian head with a lipless fanged mouth and a "
                "forked tongue",
        "eyes": "large slanted glowing red eyes",
        "integument": "leathery pebbled hairless skin",
        "arms": "thin sinewy arms",
        "hands": "long three-clawed hands",
        "legs_feet": "powerful digitigrade kangaroo-like hind legs",
        "extras": "a ridge of long sharp quills running down the spine",
    },
    "kelpie": {
        "class": "Mythic & Fantasy", "palette": "waterlogged black",
        "palette_pool": ["waterlogged black", "kelp green", "storm grey"],
        "head": "a sleek equine head with a mane like dripping waterweed",
        "eyes": "cold pale drowning eyes",
        "integument": "a slick, streaming hide",
        "arms": "powerful dripping arms",
        "hands": "webbed clawed hands",
        "legs_feet": "hooved legs trailing river-weed",
        "tail": "a long streaming waterweed tail",
        "extras": "constant rivulets of water running from the coat",
    },

    # === 0.87.0: weighted into the SMALLEST classes ========================
    # Mythic & Fantasy (the largest at 34) deliberately gets nothing, so this
    # pass improves class balance rather than skewing it further. Every
    # `integument` here is colour-free: colour lives in palette/palette_pool.

    # --- Aliens ----------------------------------------------------------
    "radial alien": {
        # A genuinely new BODY PLAN, not another humanoid variant: five-fold
        # symmetry means there is no front, so nothing else in the class reads
        # like it.
        "class": "Aliens", "palette": "pale coral",
        "palette_pool": ["pale coral", "deep violet", "chalk white", "dusty rose"],
        "head": "a domed central crown ringed by five sensory lobes, with no face and no front",
        "eyes": "five unblinking lidless eyes spaced evenly around the crown",
        "integument": "a smooth rubbery hide over a five-fold radially symmetric body",
        "arms": "five identical tapering limbs radiating from the trunk",
        "hands": "clusters of small prehensile finger-tendrils at each limb tip",
        "legs_feet": "a ring of stubby muscular pads that walk in any direction",
        "extras": "slow rotating movement with no forward facing",
    },
    "avian alien": {
        # The one vertebrate silhouette the class lacks.
        "class": "Aliens", "palette": "iridescent indigo",
        "palette_pool": ["iridescent indigo", "ash grey", "bronze-sheened green",
                         "bone white"],
        "head": "a narrow crested head tapering into a long keratinous beak",
        "eyes": "large side-set eyes with vertical slit pupils",
        "integument": "a sleek covering of fine overlapping quills",
        "arms": "long jointed arms folded like furled wings",
        "hands": "three-fingered grasping claws",
        "legs_feet": "backward-jointed legs ending in scaled grasping talons",
        "wings": "sweeping quilled wings that fold flat along the back",
        "tail": "a stiff fan of long steering quills",
    },

    # --- Plant & Fungal ---------------------------------------------------
    "kelp folk": {
        # Aquatic growth habit: no overlap with moss golem, fern folk or
        # bramble folk, all of which are terrestrial.
        "class": "Plant & Fungal", "palette": "deep olive",
        "palette_pool": ["deep olive", "amber brown", "dark bottle green"],
        "head": "a head of long streaming kelp blades over a smooth stipe-like skull",
        "eyes": "flat glossy eyes like water-worn pebbles",
        "integument": "a slick rubbery body of broad kelp blades layered over a fibrous stalk",
        "arms": "long ribboning frond arms",
        "hands": "splayed blade-tipped hands",
        "legs_feet": "a gripping holdfast of tangled root-like anchors",
        "extras": "clusters of gas-filled floats along the shoulders",
    },
    "lichen folk": {
        # Crustose growth: a flat, encrusting habit nothing else in the roster
        # has, and distinct from moss golem's stone-and-moss build.
        "class": "Plant & Fungal", "palette": "pale sage",
        "palette_pool": ["pale sage", "sulphur yellow", "chalky grey-green",
                         "rust orange"],
        "head": "a flattened head crusted with ruffled foliose plates",
        "eyes": "small sunken eyes set deep in the crust",
        "integument": "a body encrusted in flaking, papery lichen plates over a "
                      "slow-growing frame",
        "arms": "stiff branching arms furred with crustose growth",
        "hands": "blunt scaled hands rimmed with curling margins",
        "legs_feet": "squat spreading feet fused to whatever they stand on",
        "extras": "tiny cup-shaped fruiting bodies scattered across the shoulders",
    },

    # --- Insects & Arachnids ---------------------------------------------
    "stag beetle": {
        # Mandible-forward: rhinoceros beetle and scarab beetle are HORNED,
        # which is a different head entirely.
        "class": "Insects & Arachnids", "palette": "deep mahogany",
        "palette_pool": ["deep mahogany", "glossy jet", "burnished copper"],
        "head": "a broad armored head carrying enormous branched antler-like mandibles",
        "eyes": "small bulbous compound eyes set wide",
        "integument": "a thick lacquered carapace",
        "arms": "short heavily plated arms",
        "hands": "hooked gripping claws",
        "legs_feet": "spurred clinging legs",
        "wings": "hardened wing-cases over folded flight wings",
    },
    "stick insect": {
        # Camouflage and limb elongation - a body plan nothing else covers.
        "class": "Insects & Arachnids", "palette": "twig brown",
        "palette_pool": ["twig brown", "leaf green", "lichen grey"],
        "head": "a tiny elongated head with long fine antennae",
        "eyes": "minute dark eyes set far back",
        "integument": "an extremely elongated twig-like body of knobbled segments",
        "arms": "impossibly long thin arms held out straight",
        "hands": "delicate hooked claspers",
        "legs_feet": "spindly stilt legs that fold flat against the body",
        "extras": "a slow swaying motion that mimics a branch in the wind",
    },

    # --- Monsters ---------------------------------------------------------
    "jiangshi": {
        # Stiff-armed Qing-robed hopping undead: not a vampire (aristocratic,
        # fanged, fluid) and not a zombie (shambling, rotted).
        "class": "Monsters", "palette": "pale greenish-white",
        # The palette is prepended to `integument` only, never to `head`, so a
        # creature's FACE has no colour anchor at all - the creature-layer
        # equivalent of the green-body/pale-face bug. "corpse face" rendered as
        # a healthy woman wearing a paper slip. Pallor has to be carried by
        # colour-FREE words in the head slot itself (bloodless, waxen, sunken);
        # naming a colour here would break the colour-free slot convention.
        "head": "a bloodless, waxen corpse face, sunken and hollow-cheeked, small fangs at the slack lips, a long yellow paper talisman pasted down the brow",
        "eyes": "clouded milky eyes with no life in them",
        # 2.4.0: palette + "stiff, desiccated corpse skin" voiced "greyed
        # corpse-blue stiff, desiccated corpse skin"; the palette needs "skin" first.
        "integument": "skin, stiff and desiccated, drawn tight over the bones like a corpse",
        "arms": "arms locked straight out in front and held rigid",
        "hands": "hooked stiffened fingers with long dark nails",
        "legs_feet": "stiff unbending legs that move in short hops",
        "extras": "a long queue braid and a faint drifting chill",
    },
    "hag": {
        # The crone archetype. Banshee is Mythic & Fantasy and incorporeal.
        "class": "Monsters", "palette": "sallow grey-green",
        "palette_pool": ["sallow grey-green", "bruised purple-grey", "bog brown"],
        "head": "a hunched crone's head with a hooked nose, jutting chin and matted hair",
        "eyes": "small yellowed eyes glittering under heavy lids",
        "integument": "deeply furrowed warty skin sagging from the frame",
        "arms": "gnarled knotted arms",
        "hands": "long bony fingers ending in cracked talons",
        "legs_feet": "bowed spindly legs with splayed clawed feet",
        "extras": "a permanent stoop and a mouthful of broken teeth",
    },

    # --- Birds ------------------------------------------------------------
    "shoebill": {
        # The class has no massive-billed wader.
        "class": "Birds", "palette": "slate grey",
        "head": "a heavy head dominated by an enormous clog-shaped hooked bill",
        "eyes": "pale staring forward-set eyes",
        "integument": "coarse loose plumage",
        "arms": "long feathered arms",
        "hands": "clawed grasping hands",
        "legs_feet": "very long stilt legs ending in broad splayed toes",
        "wings": "huge broad soaring wings",
        "extras": "a motionless statue-still stance",
    },
    "puffin": {
        # No auk in the class, and the silhouette is unmistakable.
        "class": "Birds", "palette": "black and white",
        "head": "a rounded head with a tall deep triangular bill banded in bright colour",
        "eyes": "small dark eyes ringed with red rims and grey face patches",
        "integument": "dense waterproof plumage",
        "arms": "short stubby feathered arms",
        "hands": "small clawed hands",
        "legs_feet": "short webbed orange feet set far back",
        "wings": "short rapid whirring wings",
    },

    # --- Marine Life ------------------------------------------------------
    "nudibranch": {
        # Frilled soft body: nothing else in the class is a shell-less sea slug.
        "class": "Marine Life", "palette": "electric blue and orange",
        "palette_pool": ["electric blue and orange", "shocking pink and yellow",
                         "white with crimson tips", "violet with gold trim"],
        "head": "a soft blunt head crowned with a pair of feathery rhinophore antennae",
        "eyes": "tiny simple eyespots at the base of the antennae",
        "integument": "a soft shell-less body covered in waving finger-like cerata",
        "arms": "boneless rippling arms fringed with frills",
        "hands": "soft flanged paddle-hands",
        "legs_feet": "a broad gliding muscular foot",
        "extras": "a plume of gills flowering from the back",
    },
    "walrus": {
        # Seal is present; a tusked pinniped is a different shape entirely.
        "class": "Marine Life", "palette": "ruddy brown",
        "palette_pool": ["ruddy brown", "pale pink-grey", "weathered tan"],
        "head": "a massive whiskered head with two long downward tusks",
        "eyes": "small deep-set bloodshot eyes",
        "integument": "thick wrinkled blubbery hide",
        "arms": "enormously heavy flipper arms",
        "hands": "broad clawed flipper-hands",
        "legs_feet": "short hind flippers under a bulky lower body",
        "extras": "a dense bristling moustache of stiff whiskers",
    },

    # --- Mammals ----------------------------------------------------------
    "pangolin": {
        # New INTEGUMENT ground: overlapping keratin scales, which nothing else
        # in the class has.
        "class": "Mammals", "palette": "warm bronze",
        "palette_pool": ["warm bronze", "dark olive brown", "pale sand"],
        "head": "a small tapered head with a narrow toothless snout and tiny ears",
        "eyes": "small dark eyes with heavy protective lids",
        "integument": "an armour of large overlapping keratin scales",
        "arms": "short powerful digging arms",
        "hands": "long curved excavating claws",
        "legs_feet": "sturdy plantigrade hind feet",
        "tail": "a long heavy scaled prehensile tail",
        "extras": "an extremely long sticky tongue",
    },

    # --- Reptiles & Amphibians -------------------------------------------
    "pteranodon": {
        # The class's first prehistoric flyer, and the first to use the wings
        # slot: raptor, T. rex and triceratops are all grounded.
        "class": "Reptiles & Amphibians", "palette": "bone white",
        "palette_pool": ["bone white", "slate blue-grey", "sandy ochre"],
        "head": "a long toothless beaked head balanced by a great backswept crest",
        "eyes": "keen forward-set eyes above the beak",
        "integument": "a taut hide covered in fine pycnofibres",
        "arms": "elongated wing-arms with one vastly extended finger",
        "hands": "three small hooked free claws at the wing's leading edge",
        "legs_feet": "slim clawed hind legs",
        "wings": "enormous leathery membrane wings spanning far beyond the body",
    },

    # ======================================================================
    # Added 0.90.0. Spread deliberately across classes rather than piling into
    # Mammals: the creature list is picked uniformly, so a class-heavy batch
    # shifts what a plain "Random" tends to produce even though no per-entry
    # weight exists. Each palette_pool leads with the animal's own colouring and
    # carries COLOUR ONLY -- patterns ride in the slot text, per the 0.88.0 flesh
    # golem fix ("livid patchwork pale patchwork stitched skin").
    # ======================================================================
    "capybara": {
        "class": "Mammals",
        "palette": "coarse tawny brown",
        "palette_pool": ["coarse tawny brown", "reddish russet", "dark grey-brown"],
        "head": "a blunt barrel-shaped head with a squared muzzle and small rounded ears",
        "eyes": "small placid dark eyes set high on the skull",
        "integument": "coarse sparse bristly hair",
        "arms": "short sturdy forelimbs",
        "hands": "broad partially webbed forefeet",
        "legs_feet": "stout hind legs with webbed toes",
    },
    "platypus": {
        "class": "Mammals",
        "palette": "dark umber",
        "palette_pool": ["dark umber", "warm chestnut", "slate brown"],
        "head": "a low flattened head ending in a broad soft leathery bill",
        "eyes": "tiny bright eyes tucked into folds behind the bill",
        "integument": "dense waterproof velvet fur",
        "arms": "short paddling forelimbs",
        "hands": "wide webbed forefeet whose webbing folds back to bare digging claws",
        "legs_feet": "webbed hind feet, the ankles carrying a sharp spur",
        "tail": "a broad flat rudder tail",
    },
    "lemur": {
        "class": "Mammals",
        "palette": "soft ash grey",
        "palette_pool": ["soft ash grey", "warm russet", "sooty black and cream"],
        "head": "a small foxlike head with a slender muzzle and tall rounded ears",
        "eyes": "enormous round amber eyes ringed in dark markings",
        "integument": "thick plush fur",
        "arms": "long slender arms",
        "hands": "narrow grasping hands with long fingers",
        "legs_feet": "powerful springing hind legs",
        "tail": "a very long tail banded in alternating rings",
    },
    "skunk": {
        "class": "Mammals",
        "palette": "glossy black",
        "palette_pool": ["glossy black", "deep brown-black", "smoky charcoal"],
        "head": "a small wedge-shaped head with a pointed snout and tiny ears",
        "eyes": "small glinting dark eyes",
        "integument": "coarse glossy fur split by a bold white stripe from crown to tail",
        "arms": "short digging forelimbs",
        "hands": "clawed forepaws built for turning earth",
        "legs_feet": "low padded hind feet",
        "tail": "an enormous plumed tail carried high",
    },
    "beaver": {
        "class": "Mammals",
        "palette": "rich chestnut",
        "palette_pool": ["rich chestnut", "dark walnut", "warm honey brown"],
        "head": "a broad blunt head with small round ears and prominent orange incisors",
        "eyes": "small dark eyes set forward",
        "integument": "dense oiled double-layered fur",
        "arms": "short muscular forelimbs",
        "hands": "nimble clawed forepaws",
        "legs_feet": "large webbed hind feet",
        "tail": "a wide flat scaly paddle tail",
    },
    "moose": {
        "class": "Mammals",
        "palette": "dark bark brown",
        "palette_pool": ["dark bark brown", "greyed umber", "near-black brown"],
        "head": "a long heavy head with a drooping overhanging muzzle and a hanging throat dewlap",
        "eyes": "small dark eyes set wide",
        "integument": "coarse hollow guard hair over a woolly underlayer",
        "arms": "immensely long powerful arms",
        "hands": "cloven-hoofed hands",
        "legs_feet": "towering stilt-like hind legs ending in cloven hooves",
        "extras": "vast palmate antlers spreading in broad flattened blades",
    },
    "bison": {
        "class": "Mammals",
        "palette": "deep umber",
        "palette_pool": ["deep umber", "smoky chocolate", "dusty tawny"],
        "head": "a massive low-slung head carried below a humped shoulder, with short upcurved horns",
        "eyes": "small dark eyes behind a shaggy forelock",
        "integument": "a shaggy mane of long hair over the head and shoulders, short coat behind",
        "arms": "enormously thick, heavily muscled arms",
        "hands": "broad cloven-hoofed hands",
        "legs_feet": "massive pillar legs on cloven hooves under a huge humped, barrel-chested body",
        "tail": "a short tufted tail",
    },
    "wolverine": {
        "class": "Mammals",
        "palette": "dark chocolate",
        "palette_pool": ["dark chocolate", "blackish brown", "grizzled sable"],
        "head": "a broad heavy-jawed head with small rounded ears set low",
        "eyes": "small dark deep-set eyes",
        "integument": "thick frost-resistant fur with a pale band sweeping along each flank",
        "arms": "short immensely powerful forelimbs",
        "hands": "wide clawed paws with long curved claws",
        "legs_feet": "stocky hind legs on broad snowshoe paws",
        "tail": "a thick bushy tail",
    },
    "alpaca": {
        "class": "Mammals",
        "palette": "creamy fawn",
        "palette_pool": ["creamy fawn", "warm rose-grey", "deep chocolate"],
        "head": "a small blunt head under a heavy topknot of fleece, with tall spear-shaped ears",
        "eyes": "large gentle dark eyes with long lashes",
        "integument": "an immensely thick crimped fleece standing out from the body",
        "arms": "slender forelimbs lost in fleece",
        "hands": "two-toed padded feet",
        "legs_feet": "long slim hind legs on soft two-toed pads",
    },
    "meerkat": {
        "class": "Mammals",
        "palette": "sandy tan",
        "palette_pool": ["sandy tan", "pale silver-fawn", "warm ochre"],
        "head": "a small pointed head with a dark mask around the eyes and low crescent ears",
        "eyes": "dark forward-set eyes ringed in black",
        "integument": "short fine fur banded faintly across the back",
        "arms": "slim forelimbs held tucked when upright",
        "hands": "long-clawed digging hands",
        "legs_feet": "slender hind legs built for standing sentry upright",
        "tail": "a thin tapering tail used as a prop",
    },
    "poison dart frog": {
        "class": "Reptiles & Amphibians",
        "palette": "vivid crimson",
        "palette_pool": ["vivid crimson", "electric cobalt", "acid yellow", "emerald"],
        "head": "a small smooth blunt-nosed head",
        "eyes": "large glossy black domed eyes",
        "integument": "smooth wet-looking skin blazoned with bold contrasting blotches",
        "arms": "tiny slender arms",
        "hands": "small round adhesive toe pads",
        "legs_feet": "short folded hind legs with clinging toe discs",
    },
    "pelican": {
        "class": "Birds",
        "palette": "chalky white",
        "palette_pool": ["chalky white", "soft dove grey", "warm buff"],
        "head": "a small head on a long folded neck, carrying an enormous straight bill with a slack throat pouch",
        "eyes": "pale ringed eyes set close beside the bill",
        "integument": "dense water-shedding plumage",
        "arms": "long feathered arms",
        "hands": "broad webbed clawed hands",
        "legs_feet": "short set-back legs on fully webbed feet",
        "wings": "very long broad soaring wings",
    },
    "magpie": {
        "class": "Birds",
        "palette": "iridescent black",
        "palette_pool": ["iridescent black", "oil-slick blue-black", "sooty charcoal"],
        "head": "a neat rounded head with a straight stout bill",
        "eyes": "bright inquisitive dark eyes",
        "integument": "crisp plumage in bold black and white blocks with a green-blue sheen on the wing",
        "arms": "neat feathered arms",
        "hands": "small sharp-clawed hands",
        "legs_feet": "slim dark legs with grasping toes",
        "tail": "a very long graduated wedge tail",
        "wings": "short rounded wings",
    },
    "kiwi": {
        "class": "Birds",
        "palette": "muted earth brown",
        "palette_pool": ["muted earth brown", "greyed olive", "warm russet"],
        "head": "a small round head tapering into a very long slender probing bill",
        "eyes": "tiny dark eyes almost hidden in the plumage",
        "integument": "shaggy hairlike plumage more like coarse fur than feathers",
        "arms": "short shaggy feathered arms",
        "hands": "small three-clawed hands",
        "legs_feet": "short powerful splayed legs with heavy clawed toes",
    },
    "dodo": {
        # 2.11.0. The massive hooked bill and the bare face are the anatomy no other
        # bird here carries; plump flightless body, stub wings and a curled tail tuft.
        "class": "Birds", "palette": "dove grey",
        "palette_pool": ["dove grey", "ash brown", "slate grey"],
        "head": "a large round head with bare wrinkled skin around the eyes and a huge "
                "heavy hooked bill",
        "eyes": "small pale yellow eyes",
        "integument": "soft loose downy plumage over a round plump body",
        "arms": "short stubby feathered arms with small vestigial wing tufts",
        "hands": "small three-fingered hands",
        "legs_feet": "short thick yellow legs with heavy clawed toes",
        "tail": "a small curled tuft of pale tail plumes",
    },
    "emu": {
        "class": "Birds",
        "palette": "dusty grey-brown",
        "palette_pool": ["dusty grey-brown", "sooty charcoal", "sun-bleached fawn"],
        "head": "a small bare-skinned head on a very long neck, with a short flat bill",
        "eyes": "large orange-brown eyes",
        "integument": "loose shaggy double-shafted plumage hanging like coarse hair",
        "arms": "small shaggy feathered arms",
        "hands": "three-clawed hands",
        "legs_feet": "immensely long powerful three-toed running legs",
    },
    "hammerhead shark": {
        "class": "Marine Life",
        "palette": "slate grey",
        "palette_pool": ["slate grey", "bronzed olive", "pale ash grey"],
        "head": "a broad flattened hammer-shaped head with the eyes set at the outer tips of the crossbar",
        "eyes": "wide-spaced eyes at the ends of the head lobes",
        "integument": "rough sandpaper skin, pale beneath and dark above",
        "arms": "muscular finned arms",
        "hands": "clawed webbed hands",
        "legs_feet": "a tall sickle dorsal fin above and paired pelvic fins below",
        "tail": "a powerful asymmetric sweeping tail fin",
    },
    "goblin shark": {
        # Closes its 0.98.0 backlog case: protrusible slingshot jaws hung below
        # a blade snout are head anatomy no shipped fish has (anglerfish owns
        # the lure, pufferfish the inflation, hammerhead the crossbar).
        "class": "Marine Life",
        "palette": "flabby pale rose",
        "palette_pool": ["flabby pale rose", "bruised grey-pink", "muddy salmon"],
        "head": "dramatically protruding slingshot jaws snapped forward past a long flattened blade-like snout, lined with slender needle teeth",
        "eyes": "small dark deepsea eyes",
        "integument": "loose soft skin of the deep shelf",
        "arms": "soft finned arms",
        "hands": "webbed clawed hands",
        "legs_feet": "a low rounded dorsal fin above small pelvic fins",
        "tail": "a short asymmetric tail fin with a long lower lobe",
    },
    "cuttlefish": {
        "class": "Marine Life",
        "palette": "mottled sand",
        "palette_pool": ["mottled sand", "shifting bronze", "chalky white", "deep maroon"],
        "head": "a broad blunt mantle above a compact head set between the eyes",
        "eyes": "flat metallic eyes with W-shaped pupils",
        "integument": "smooth skin flickering with travelling bands of colour",
        "arms": "eight short suckered arms and two long retractable feeding tentacles",
        "hands": "clubbed tentacle tips lined with grasping suckers",
        "legs_feet": "a rippling skirt of fin running the whole length of the body",
    },
    "kappa": {
        "class": "Mythic & Fantasy",
        "palette": "mossy green",
        "palette_pool": ["mossy green", "algal olive", "wet slate grey"],
        "head": "a beaked turtle-like head with a shallow water-filled dish set into the crown, ringed by lank hair",
        "eyes": "round yellow unblinking eyes",
        "integument": "damp pebbled amphibian skin over a hard shell on the back",
        "arms": "long thin sinewy arms",
        "hands": "webbed clawed hands",
        "legs_feet": "short bowed legs on webbed feet",
        "extras": "a broad ridged shell carried across the back",
    },
    "qilin": {
        "class": "Mythic & Fantasy",
        "palette": "burnished gold",
        "palette_pool": ["burnished gold", "jade green", "cinnabar red", "pearl white"],
        "head": "a maned dragon-like head with a single backswept antler-horn and trailing whiskers",
        "eyes": "burning amber eyes under heavy brows",
        "integument": "overlapping scales along the body giving way to a flowing mane",
        "arms": "powerful deerlike forelimbs wreathed in curling flame",
        "hands": "cloven golden hooves",
        "legs_feet": "muscular hind legs on cloven hooves",
        "tail": "a long plumed oxlike tail",
    },
    "selkie": {
        "class": "Mythic & Fantasy",
        "palette": "wet seal grey",
        "palette_pool": ["wet seal grey", "dappled silver", "dark storm brown"],
        "head": "a smooth rounded head between seal and human, with large nostrils and swept-back features",
        "eyes": "enormous liquid black eyes",
        "integument": "sleek water-beaded pelt drawn like a cloak over the shoulders",
        "arms": "slender arms half-sheathed in pelt",
        "hands": "webbed tapering fingers",
        "legs_feet": "legs merging into a broad seal flipper",
        "tail": "a short splayed fluke",
    },
    "thunderbird": {
        "class": "Mythic & Fantasy",
        "palette": "storm-cloud grey",
        "palette_pool": ["storm-cloud grey", "deep indigo", "copper bronze"],
        "head": "a fierce crested raptor head with a heavy hooked beak",
        "eyes": "blazing white eyes crackling with light",
        "integument": "vast layered plumage with arcing light flickering between the feathers",
        "arms": "colossal wing-arms",
        "hands": "outspread primary feathers like reaching fingers",
        "legs_feet": "heavy scaled legs ending in enormous talons",
        "tail": "a broad fanned storm tail",
        "wings": "immense thunderhead wings spanning far beyond the body",
    },
    "jackalope": {
        "class": "Mythic & Fantasy",
        "palette": "sandy brown",
        "palette_pool": ["sandy brown", "soft grey-fawn", "warm cinnamon"],
        "head": "a hare head with tall upright ears and a twitching split lip",
        "eyes": "large wary amber eyes set to the sides",
        "integument": "soft dense hare fur",
        "arms": "short forelimbs",
        "hands": "small furred forepaws",
        "legs_feet": "long powerful leaping hind legs",
        "tail": "a short white puff tail",
        "extras": "a pair of branched pronghorn antlers rising between the ears",
    },
    "dullahan": {
        "class": "Monsters",
        "palette": "grave-pale",
        "palette_pool": ["grave-pale", "waxen grey", "bloodless ivory"],
        "head": "no head upon the shoulders at all, only a severed stump, the grinning head carried under one arm",
        "eyes": "darting eyes in the carried head, lit from within",
        "integument": "cold bloodless skin over a rider frame",
        "arms": "one arm cradling the severed head",
        "hands": "gauntleted hands",
        "legs_feet": "high riding boots",
        "extras": "a long black mantle and a whip of knotted spine",
    },
    "stone golem": {
        "class": "Monsters",
        "palette": "granite grey",
        "palette_pool": ["granite grey", "red sandstone", "veined marble white"],
        "head": "a blunt carved head of fitted stone blocks with a rough-hewn brow and no mouth",
        "eyes": "two sunken sockets lit by a dull inner glow",
        "integument": "fissured masonry skin seamed with moss and old mortar",
        "arms": "immense boulder-jointed arms",
        "hands": "huge slab hands",
        "legs_feet": "squat pillar legs on flat block feet",
    },

    # ======================================================================
    # Added 0.93.0. Sifted from a ~600-name animal list; almost all of it was
    # already represented (breeds, juveniles, colour morphs, generic fish) or
    # too close to a shipped entry to read differently in an image -- cheetah
    # against leopard, porcupine against hedgehog, armadillo against pangolin,
    # yak against bison, coyote against wolf. What survived is the set that
    # brings anatomy the roster does not own yet; each entry names the incumbent
    # it had to beat. Spread across five classes for the same reason as the
    # 0.90.0 batch: "Random - any" picks uniformly, so a class-heavy batch
    # shifts what a plain Random tends to produce.
    # ======================================================================

    # --- Mammals ----------------------------------------------------------
    "aardvark": {
        # Long tubular snout on a digging body: pangolin is armoured and
        # earless, hedgehog is a spine-ball, boar leads with tusks.
        "class": "Mammals",
        "palette": "dull pinkish grey",
        "palette_pool": ["dull pinkish grey", "dusty clay brown", "pale sandy buff"],
        "head": "a narrow arching head drawn out into a long tubular snout beneath tall upright rabbit-like ears",
        "eyes": "small weak dark eyes set far back",
        "integument": "sparse bristly hide wrinkled loose over the shoulders",
        "arms": "short immensely powerful digging arms",
        "hands": "broad spade-like hands with heavy flat claws",
        "legs_feet": "sturdy plantigrade hind legs",
        "tail": "a thick tapering muscular tail",
        "extras": "a high-arched hunched back and nostrils fringed with stiff bristles",
    },
    "orangutan": {
        # The class had no red ape: gorilla is black and slab-shouldered,
        # chimpanzee is bare-faced and short-haired. Flanged cheeks, curtain
        # hair and arm span carry this one.
        "class": "Mammals",
        "palette": "rust red",
        "palette_pool": ["rust red", "dark auburn", "faded ginger"],
        "head": "a broad domed ape head with wide flaring cheek pads and a jutting lipped muzzle",
        "eyes": "small close-set dark eyes under a low brow",
        "integument": "shaggy hair hanging in long curtains from the arms and shoulders",
        "arms": "vastly long arms reaching past the knees",
        "hands": "long hooked grasping hands with short thumbs",
        "legs_feet": "short bowed legs on grasping prehensile feet",
        "extras": "a pendulous throat pouch below the jaw",
    },
    "mandrill": {
        # No palette_pool on purpose: the face IS the colour, so it is written
        # into the head rather than left to a recolourable palette. Reads
        # nothing like the other primates even at a glance.
        "class": "Mammals",
        "palette": "olive brown",
        "head": "a long-muzzled primate head with a bare face, deep blue ridged furrows flanking a scarlet stripe down the snout",
        "eyes": "close-set amber eyes under a heavy brow",
        "integument": "coarse fur that grows longest across the shoulders",
        "arms": "long powerful forelimbs",
        "hands": "broad leathery hands",
        "legs_feet": "sturdy legs on long dark feet",
        "tail": "a short upright stub tail",
        "extras": "a flaring white-and-gold mane and a jutting yellow beard",
    },
    "mole": {
        # Outward-turned spade hands and eyes reduced to pinpricks: no other
        # creature in the set is built by and for burrowing. The ears are
        # stated positively (openings sealed flush in the fur): an earlier
        # "no visible ears" clause drew ears on the render -- t2i lands a
        # negation as the thing it excludes (architecture.md, Never negate).
        "class": "Mammals",
        "palette": "blue-black",
        "palette_pool": ["blue-black", "slate grey", "warm sepia brown"],
        "head": "a blunt wedge-shaped head with the ear openings sealed flush beneath the fur, tapering to a naked pink snout",
        "eyes": "eyes reduced to pinpricks buried in the fur",
        "integument": "velvet fur so short and dense it lies flat in any direction over a cylindrical tubular body",
        "arms": "short barrel-thick arms turned outward from the shoulders",
        "hands": "enormous outward-facing spade hands with pale flat claws",
        "legs_feet": "small weak hind feet",
        "tail": "a short bare bristled tail",
        "extras": "a fringe of stiff whiskers constantly testing the air",
    },
    "naked mole rat": {
        # Sits beside the mole on purpose: the mole owns velvet fur and spade
        # hands; this owns bare folded hide and chisel incisors that live
        # outside the mouth - eusocial-digger anatomy nothing else carries.
        "class": "Mammals",
        "palette": "wrinkled pink",
        "palette_pool": ["wrinkled pink", "pale yellowish grey", "dusky flesh tone"],
        "head": "a tubular wrinkled head ending in a blunt snout, with two broad chisel incisors jutting out past the closed lips",
        "eyes": "pinprick eyes sunk so deep under the folded skin they read as faint dark slits",
        "integument": "loose bare skin folded into deep wrinkles along a cylindrical tubular body",
        "arms": "short scrawny limbs held close to the body",
        "hands": "small wrinkle-knuckled grasping hands",
        "legs_feet": "thin bowed legs on small narrow feet",
        "tail": "a pencil-thin hairless tail",
        "extras": "stiff whisker bristles sprouting along the muzzle and flanks",
    },

    # --- Birds ------------------------------------------------------------
    "albatross": {
        # The class's first open-ocean glider. Eagle is a raptor, pelican is a
        # pouch, swan is a neck; none of them is a wingspan.
        "class": "Birds",
        "palette": "chalk white",
        "palette_pool": ["chalk white", "smoky sooty grey", "pale ash"],
        "head": "a large pale head with a long hooked bill plated in horny sections and tube-shaped nostrils along its ridge",
        "eyes": "dark eyes set in a smudge of shadow",
        "integument": "water-shedding plumage packed dense against the wind",
        "arms": "extraordinarily long slender wing-arms",
        "hands": "narrow feathered wingtips",
        "legs_feet": "short webbed feet set far back",
        "wings": "immense narrow gliding wings spanning far beyond arm's reach",
        "extras": "a stiff-legged rolling waddle on land",
    },
    "cassowary": {
        # Third ratite, but the only ornamented one: emu and ostrich are drab
        # and bare-headed, and neither carries a casque, wattles or the claw.
        # No palette_pool -- the blue-and-scarlet head is the identity and is
        # written into the head slot, leaving the plumage its fixed black.
        "class": "Birds",
        "palette": "glossy black",
        "head": "a small head carrying a tall bony helmet casque above a bare cobalt-blue face and neck",
        "eyes": "hard staring amber eyes",
        "integument": "drooping plumage more like coarse hair than feathers",
        "arms": "short vestigial wing-arms",
        "hands": "stiff bare quill spines where flight feathers should be",
        "legs_feet": "immensely powerful scaled legs on three toes tipped by a long inner dagger claw",
        "extras": "two scarlet wattles hanging from the throat",
    },

    # --- Reptiles & Amphibians -------------------------------------------
    "snapping turtle": {
        # The class's two chelonians are a streamlined sea turtle and a domed
        # tortoise; this is the swamp version -- keeled, algae-crusted, beaked,
        # and unable to withdraw the head it leads with.
        "class": "Reptiles & Amphibians",
        "palette": "muddy brown",
        "palette_pool": ["muddy brown", "black-green", "weathered grey"],
        "head": "a massive unretractable head with jaws set in a hooked horned beak",
        "eyes": "small pale eyes high on the skull",
        "integument": "a ridged shell crusted with algae above pebbled hide",
        "arms": "short heavily muscled forelimbs",
        "hands": "broad webbed hands with thick curved claws",
        "legs_feet": "squat splayed hind legs on clawed feet",
        "tail": "a long thick tail ridged with a sawtooth crest",
        "extras": "a warty neck ringed with fleshy tubercles",
    },

    # --- Insects & Arachnids ---------------------------------------------
    "cockroach": {
        # The three shipped beetles are domed and horned; this is the opposite
        # silhouette -- flattened low under a shield, antennae first.
        "class": "Insects & Arachnids",
        "palette": "chestnut brown",
        "palette_pool": ["chestnut brown", "oily black", "pale amber"],
        "head": "a small head with a broad chewing mouth tucked under a flat glossy shield of a pronotum",
        "eyes": "dark kidney-shaped compound eyes",
        "integument": "a flattened glossy exoskeleton",
        "arms": "thin spined forelimbs",
        "hands": "hooked grasping claws",
        "legs_feet": "long bristled sprinting legs with clinging pads",
        "wings": "a pair of leathery wing-cases lying flat along the back",
        "extras": "a pair of very long whipping antennae and short rear cerci",
    },

    # --- Marine Life ------------------------------------------------------
    "lionfish": {
        # Pufferfish is a spined sphere and anglerfish is a lure; neither is a
        # fan. The plumed venomous fins are the whole silhouette here.
        "class": "Marine Life",
        "palette": "russet red",
        "palette_pool": ["russet red", "burnt maroon", "warm amber brown"],
        "head": "a broad spined head with a wide fringed mouth and feathered tentacles above the eyes",
        "eyes": "large gold-flecked eyes ringed with skin flaps",
        "integument": "banded skin over a body bristling with needle spines",
        "arms": "arms trailing long fanned plumes of striped fin",
        "hands": "spread hands webbed into feathered pectoral fans",
        "legs_feet": "legs sheathed in venomous spined fin",
        "tail": "a rounded trailing tail fin",
        "extras": "a crown of erect venomous dorsal spines",
    },
    "horseshoe crab": {
        # Not a crab: no claws leading, no spiral shell, no segmented tail fan.
        # A hinged shield, ranked eyes and a rigid spike -- the class's only
        # living fossil.
        "class": "Marine Life",
        "palette": "dark bronze",
        "palette_pool": ["dark bronze", "olive brown", "weathered slate"],
        # 2.2.0: "drawn low over the face" rendered a plain man, and a "shell in place of
        # a head" rendered a man wearing it as a hat, and a negated "no human head" was
        # ignored. Lead with a positive "<creature> head", like the other arthropods.
        "head": "a faceless horseshoe crab head, a broad flat chitin dome with no face, "
                "no mouth and no human features",
        "eyes": "a pair of kidney-shaped compound eyes set wide on the shell above smaller simple eyes ranked along its ridge",
        # 2.2.0: free-floating parts ("two shields", "a plated abdomen", "the rear
        # shield") rendered as a second whole crab held at the side; anchor each to the body.
        "integument": "a smooth hinged chitin carapace covering the back and chest",
        "arms": "segmented chitin arms",
        "hands": "small pincers in place of hands",
        "legs_feet": "chitin-plated legs, with a row of short spiny walking legs along each side of the belly",
        "tail": "a long rigid spike of a tail trailing from the lower back",
        "extras": "stacked book gills along the underside of the torso",
    },

    # ======================================================================
    # Added 0.94.0. Sifted from a ~390-name insect list that resolved into
    # twelve anatomies, ten of which already ship -- 59 butterflies, 42 moths
    # and 53 beetles are wing patterns and pronotal horns on three bodies the
    # class already owns, and castes (queen/soldier/worker), nymphs and named
    # localities are not forms at all. The three real holes it exposed:
    #   * Diptera -- 22 fly names and not one true fly on the roster.
    #   * Hemiptera -- 17 true-bug names and no piercing rostrum anywhere.
    #   * Larvae -- no larval body plan at all, though the class ships both
    #     adults (butterfly, moth) whose larvae are a different animal.
    # Six entries close them. This batch is single-class by necessity (the
    # source list is all insects) and that is acceptable here for the reason
    # the spread rule exists: Insects was the smallest non-Alien class at 20
    # against Mammals' 48, so 20 -> 26 moves the classes closer to even rather
    # than skewing "Random - any".
    # ======================================================================

    "caterpillar": {
        # The class's first larval body plan. Butterfly and moth are the same
        # animal three weeks later and share nothing with this: no wings, no
        # hard shell, a soft ringed tube walking on fleshy prolegs.
        "class": "Insects & Arachnids",
        "palette": "leaf green",
        "palette_pool": ["leaf green", "deep black", "burnt orange", "chalky blue-green"],
        "head": "a small blunt glossy head capsule with stubby antennae and a chewing mouth",
        "eyes": "a curved row of six tiny simple eyes along each cheek",
        "integument": "a soft segmented body ringed with fleshy folds and tufts of bristle",
        "arms": "short hooked true legs held close to the front segments",
        "hands": "tiny clasping claws",
        "legs_feet": "rows of fleshy gripping prolegs tipped with hooks",
        "tail": "a curved horn rising from the rear segment",
        "extras": "a pair of large false eyespots staring from the shoulders",
    },
    "housefly": {
        # No true fly on the roster before this. Wasp is the nearest winged
        # insect and is the opposite build: banded, waisted, four wings, sting
        # at the back. This is squat and bristled, two wings, and the head is
        # almost entirely eye.
        "class": "Insects & Arachnids",
        "palette": "gunmetal grey",
        "palette_pool": ["gunmetal grey", "dark blue-black", "metallic green"],
        "head": "a small head crowned with a bristled crest above a fleshy sponging proboscis",
        "eyes": "enormous red-brown compound eyes wrapping the whole head in thousands of facets",
        "integument": "a bristled thorax and a banded abdomen under fine hairs",
        "arms": "thin bristled forelimbs that rub constantly together",
        "hands": "clawed grips fringed with sticky adhesive pads",
        "legs_feet": "spindly bristled legs that grip even an upside-down surface",
        "wings": "a single pair of clear veined wings folded flat over the back",
        "extras": "a pair of knobbed halteres whirring where the second wings should be",
    },
    "mosquito": {
        # The second Diptera earns its place on mouthparts, which is where the
        # order's anatomy actually lives: the housefly sponges and is squat,
        # this pierces and is spindly. Nothing else on the roster leads with a
        # needle or carries a translucent abdomen.
        "class": "Insects & Arachnids",
        "palette": "dusty grey-brown",
        "palette_pool": ["dusty grey-brown", "pale straw", "dark slate"],
        "head": "a long rigid dark needle proboscis held out ahead, several times the length of the small rounded head it springs from, flanked by two feathery plumed antennae",
        "eyes": "large dark wraparound eyes",
        "integument": "a slender scaled body with an abdomen translucent enough to show what it holds",
        "arms": "impossibly thin forelimbs",
        "hands": "small clinging claws",
        "legs_feet": "very long trailing legs hanging below the body",
        "wings": "a narrow pair of scaled wings blurring with a high whine",
        "extras": "a hunched forward stance with the abdomen tilted up behind the needle",
    },
    "antlion": {
        # The larva, which is what the name means colloquially and the only
        # form anyone pictures. Stag beetle is the mandible incumbent and loses
        # on everything else: glossy, hard-shelled, antlered, walking forward.
        # This is flat, sand-crusted, smooth-sickled and reverses into ground.
        "class": "Insects & Arachnids",
        "palette": "sand beige",
        "palette_pool": ["sand beige", "dusty ochre", "grey-brown"],
        "head": "a flat wedge of a head carrying two enormous curved sickle jaws spanning wider than the head itself",
        "eyes": "small clustered black eyes at the base of the jaws",
        "integument": "a flat bristled hide crusted with clinging sand",
        "arms": "short bristled forelimbs built for shovelling",
        "hands": "flat digging claws",
        "legs_feet": "short backward-set legs made for reversing into loose ground",
        "tail": "a broad tapering abdomen that anchors below the surface",
        "extras": "sand grains caught throughout the bristles",
    },
    "assassin bug": {
        # The class's first true bug, and the rostrum is the point: a folding
        # dagger beak is a head no beetle, wasp or mantis has. The grasping
        # forelimbs are deliberately NOT written as raptorial -- that is the
        # praying mantis's line and the two should not converge.
        "class": "Insects & Arachnids",
        "palette": "brick red",
        "palette_pool": ["brick red", "deep black", "dull olive"],
        "head": "a narrow cone of a head with a short curved dagger of a beak folded back beneath it",
        "eyes": "round bulging eyes set wide on a slender neck",
        "integument": "a hard-shelled body with a spined thorax and a flanged flattened abdomen",
        "arms": "grasping forelimbs sticky with fine gripping hairs",
        "hands": "hooked clasping claws",
        "legs_feet": "long thin stalking legs",
        "wings": "a pair of hardened forewings crossed flat over the back",
        "extras": "a ridged crest running the length of the thorax",
    },
    "caddisfly larva": {
        # A wholly new INTEGUMENT: armour the creature builds rather than grows.
        # Snail's shell is secreted and hermit crab's is scavenged whole; this
        # is a mosaic cemented grain by grain. Named for the larva because the
        # adult is a drab moth-shape and the case is the entire identity.
        "class": "Insects & Arachnids",
        "palette": "silt grey",
        "palette_pool": ["silt grey", "warm sand", "mossy green"],
        "head": "a hard dark head capsule with short jaws peering from the mouth of the case",
        "eyes": "tiny black eyespots either side of the head capsule",
        "integument": "a soft segmented grub body sealed inside a tube case built from sand grains, twig scraps and shell fragments",
        "arms": "short hooked forelimbs reaching out of the case",
        "hands": "small grasping claws",
        "legs_feet": "short clawed legs that drag the whole case along",
        "tail": "a sealed tapering end to the case",
        "extras": "a mosaic of pebbles, cut leaf sections and grit cemented over every surface",
    },

    # --- Mammals (additions) ----------------------------------------------
    "okapi": {
        "class": "Mammals",
        "palette": "rich chestnut",
        "palette_pool": ["rich chestnut", "dark chocolate"],
        "head": "an elongated equine head with large upright ears and a dark prehensile tongue",
        "eyes": "large dark gentle eyes",
        "integument": "short dense velvety fur",
        "arms": "slender chestnut forelegs",
        "hands": "small cloven-hoof-like forefeet",
        "legs_feet": "slender legs with bold horizontal black-and-white zebra stripes from the knee down",
        "tail": "a short tail with a tuft of dark hair",
        "extras": "white stockings on the upper legs fading into the striped lower legs",
    },
    "star-nosed mole": {
        "class": "Mammals",
        "palette": "dusky brown",
        "palette_pool": ["dusky brown", "dark grey-brown"],
        "head": "a nose ringed by a vivid pink starburst of 22 fleshy tentacles, set on an otherwise blunt cylindrical head",
        "eyes": "tiny bead-like eyes nearly hidden in fur",
        "integument": "dense velvety water-repellent fur",
        "arms": "short powerful forelimbs with broad spaded hands",
        "hands": "large turned-out spade-shaped claws for digging",
        "legs_feet": "short stout clawed feet",
        "tail": "a short thick bare tail",
        "extras": "the nose tentacles glistening with moisture, in constant motion tasting the air",
    },

    # --- 1.2.0 ------------------------------------------------------------
    "tardigrade": {
        # No incumbent body: `caterpillar` is a legless-soft segmented tube and
        # `centipede` is linear and many-legged. Eight stubby clawed legs on a
        # plump barrel with a radial terminal mouth is neither.
        "class": "Insects & Arachnids",
        "palette": "translucent amber",
        "palette_pool": ["translucent amber", "milky white", "mossy olive",
                         "dusty rose"],
        "head": "a blunt headless-looking front end with a round radial mouth ringed by rasping stylets",
        "eyes": "two tiny simple eyespots set far apart",
        "integument": "a plump wrinkled segmented cuticle",
        "arms": "short stubby forelimbs held close to the body",
        "hands": "blunt paws tipped with four curved claws each",
        "legs_feet": "squat telescoping legs ending in clawed pads",
        "extras": "a barrel-shaped body drawn into visible rings, moving in a slow deliberate lumber",
    },
    "ocean sunfish": {
        # The fish class ships "the ones with a shape". This is the most extreme
        # fish shape there is: a vertical disc with no tail at all, which every
        # shipped fish (anglerfish, pufferfish, seahorse, koi, lionfish,
        # clownfish) has. No palette_pool -- the silver-grey IS the animal.
        "class": "Marine Life",
        "palette": "mottled silver-grey",
        "head": "a blunt vertical head merging straight into the body, with a small puckered beak-like mouth",
        "eyes": "large round staring eyes set high on the flanks",
        "integument": "thick rough rubbery hide",
        "arms": "tall narrow fin-like arms raised high",
        "hands": "stiff rounded fin tips",
        "legs_feet": "a matching tall narrow fin below in place of legs",
        "extras": "a towering flattened disc of a body ending abruptly in a stiff ruffled rudder instead of a tail",
    },
    "saiga antelope": {
        # Horn shape is an accepted axis here (goat vs stag), but this entry is
        # about the NOSE: a bulbous downturned proboscis nothing in the roster
        # has. An elephant's trunk is a different structure entirely.
        "class": "Mammals",
        "palette": "sandy fawn",
        "palette_pool": ["sandy fawn", "pale winter cream", "dusty grey-brown"],
        "head": "a narrow antelope head dominated by a bulbous downturned proboscis nose hanging over the mouth, with short ridged amber horns rising straight up",
        "eyes": "large dark set-wide eyes",
        "integument": "short dense woolly fur",
        "arms": "slim sinewy forelegs",
        "hands": "small neat cloven forefeet",
        "legs_feet": "long slender legs ending in cloven hooves",
        "tail": "a very short tufted tail",
    },
    "markhor": {
        # Horn GEOMETRY, the axis that already separates goat (curved) from stag
        # (branched). Nothing in the roster spirals.
        "class": "Mammals",
        "palette": "pale grizzled grey",
        "palette_pool": ["pale grizzled grey", "reddish brown", "dark winter brown"],
        "head": "a heavy goat head carrying a pair of enormous corkscrew-spiralled horns twisting straight up, with a long shaggy chin beard",
        "eyes": "amber rectangular-pupiled eyes",
        "integument": "long shaggy fur with a flowing neck ruff",
        "arms": "powerful short forelegs",
        "hands": "hard cloven forefeet",
        "legs_feet": "muscular legs ending in gripping cloven hooves",
        "tail": "a short upturned tail",
    },
    "secretary bird": {
        # A combination the class does not hold: the raptors (eagle, falcon,
        # vulture) perch, and the long-legged waders (heron, crane, shoebill)
        # have no hooked raptor head.
        "class": "Birds",
        "palette": "pale grey and black",
        "head": "a small hooked raptor head with a bare orange-red face mask and a crest of long black quills fanning back from the crown",
        "eyes": "keen forward-set dark eyes",
        "integument": "sleek close-lying plumage",
        "arms": "long feathered arms",
        "hands": "clawed grasping hands",
        "legs_feet": "extraordinarily long crane-like legs in black feathered breeches, ending in short blunt stamping toes",
        "wings": "broad black-tipped wings",
        "tail": "two long central tail plumes trailing well past the rest",
    },
    "proboscis monkey": {
        # The nose is the whole silhouette. `mandrill` is facial COLOUR; the
        # other primates (orangutan, chimpanzee, gorilla) have no such feature.
        # The nose LEADS the head slot -- and therefore the whole joined anatomy
        # sentence -- because it did not render when it sat mid-clause behind
        # "a primate head with".
        "class": "Mammals",
        "palette": "warm russet orange",
        "head": "an enormous fleshy pendulous nose drooping far down past the mouth, on a "
                "primate head framed by a pale ruff",
        "eyes": "small close-set dark eyes",
        # Colour-free per the schema: the hue lives in `palette` so the node can
        # recolour it. "russet fur paling to grey" baked both in and rendered as
        # "warm russet orange short russet fur paling to grey at the limbs".
        "integument": "short dense fur paling at the limbs",
        "arms": "long slender arms",
        "hands": "narrow leathery grasping hands with partly webbed fingers",
        "legs_feet": "sturdy legs ending in long gripping partly webbed toes",
        "tail": "a long thick pale tail",
        "extras": "a heavy rounded pot belly",
    },
    # --- 1.5.0, each render-tested against its nearest incumbent before shipping ---
    # (`arachne` was tested too and declined: the anthropomorphic form rendered a man
    # in a suit in front of a giant spider, twice -- see suggested-additions.md.)
    # Owl front, bear back. Distinct from `gryphon` (eagle/lion, winged) by the
    # flightless bear bulk and the round owl facial disc.
    "owlbear": {
        "class": "Mythic & Fantasy",
        "palette": "brown-and-cream barred",
        "palette_pool": ["brown-and-cream barred", "snowy white-and-grey",
                         "dark umber", "tawny-and-black"],
        "head": "a great horned owl's head with a round feathered facial disc, a hooked "
                "beak and tall ear tufts, on the massive hulking body of a grizzly bear",
        "eyes": "huge round unblinking owl eyes",
        "integument": "shaggy grizzly fur turning to layered feathers across the head, "
                      "neck and shoulders",
        "arms": "massive grizzly bear forelimbs",
        "hands": "huge curved bear claws",
        "legs_feet": "heavy bear hind legs with broad clawed paws",
        "tail": "a stubby feathered tail",
    },
    # The full-curl horn is the whole identity: `goat` has curved ridged horns and
    # `markhor` corkscrews straight up, so the curl leads the head slot.
    "bighorn ram": {
        "class": "Mammals",
        "palette": "warm grey-brown",
        "palette_pool": ["warm grey-brown", "pale sandy fawn", "dark chocolate brown"],
        "head": "massive ridged horns curling back and down around the ears in a full "
                "spiral, on a broad blunt-nosed sheep head",
        "eyes": "golden rectangular-pupiled eyes",
        "integument": "a dense short coat with a pale rump patch",
        "arms": "sturdy forelegs",
        "hands": "hard cloven forefeet",
        "legs_feet": "muscular legs ending in cloven hooves",
        "tail": "a short dark tail",
    },
    # --- 1.8.0 ---------------------------------------------------------------
    "stegosaurus": {
        "class": "Reptiles & Amphibians", "palette": "mottled olive",
        "palette_pool": ["mottled olive", "earthy brown", "slate grey-green"],
        "head": "a small low narrow dinosaur head with a toothless beaked snout",
        "eyes": "small dark eyes set on the sides of the head",
        "integument": "a double row of broad upright diamond-shaped bony plates running "
                      "down the back over thick pebbled hide",
        "arms": "short sturdy forelegs",
        "hands": "broad blunt-toed forefeet",
        "legs_feet": "tall massive hind legs",
        "tail": "a heavy tail ending in four long horizontal bony spikes",
        # 2.4.0: in Anthropomorphic form a whole stegosaurus rendered beside a person.
        "anthro": {
            "subject": "scaly reptilian humanoid",
            "head": "a stegosaurus-like dinosaur head with a toothless beaked snout",
            "integument": "a double row of broad upright diamond-shaped bony plates running "
                          "down the spine over thick pebbled hide",
            "arms": "thick scaly arms",
            "hands": "broad blunt-clawed hands",
            "legs_feet": "sturdy scaly legs",
            "tail": "a short tail ending in four bony spikes",
        },
    },
    "ankylosaurus": {
        # 2.11.0. The armoured dinosaur: a broad low body under a fused shell of bony
        # plates and a heavy club at the tail tip. Stegosaurus carries upright plates
        # and tail spikes; triceratops the frill and horns. Anthro block from the
        # start, after the 2.4.0 stegosaurus render (a whole dinosaur beside a person).
        "class": "Reptiles & Amphibians", "palette": "sandy olive",
        "palette_pool": ["sandy olive", "earthy brown", "slate grey-green"],
        "head": "a broad low wedge-shaped dinosaur head with a short beak and small "
                "horns jutting from the back corners of the skull",
        "eyes": "small dark eyes set deep under bony brows",
        "integument": "a broad shell of fused bony armour plates and studs across the "
                      "back over thick pebbled hide",
        "arms": "short massive forelegs",
        "hands": "broad hoof-like forefeet",
        "legs_feet": "short thick column-like hind legs",
        "tail": "a heavy stiff tail ending in a huge round bony club",
        "extras": "rows of short blunt spikes along the flanks",
        "anthro": {
            "subject": "scaly reptilian humanoid",
            "head": "an ankylosaurus-like dinosaur head with a short beak and small horns "
                    "at the back corners of the skull",
            "integument": "a shell of fused bony armour plates and studs across the back "
                          "and shoulders over thick pebbled hide",
            "arms": "thick armoured scaly arms",
            "hands": "broad blunt-clawed hands",
            "legs_feet": "sturdy scaly legs",
            "tail": "a short heavy tail ending in a round bony club",
        },
    },

    # ======================================================================
    # 1.11.0. Each one names the body the roster could not already render.
    # ======================================================================
    "frilled lizard": {
        # The neck frill: no lizard on the roster has an erectile ruff around the jaws.
        "class": "Reptiles & Amphibians", "palette": "sandy tan",
        "palette_pool": ["sandy tan", "rust brown", "charcoal grey"],
        "head": "a lizard head ringed by a huge fan-like neck frill spread wide like an "
                "open umbrella around the jaws, its edges veined in orange and red",
        "eyes": "sharp golden reptilian eyes",
        "integument": "fine dry pebbled scales",
        "arms": "lean scaled arms",
        "hands": "long-toed clawed hands",
        "legs_feet": "long running legs with clawed feet",
        "tail": "a long whip-thin tail",
        "extras": "a gaping bright yellow mouth",
    },
    "quetzalcoatl": {
        # A feathered serpent: dragon and wyvern are scaled, naga is bare-scaled, and the
        # thunderbird is a bird. Scales turning to plumage is the new integument.
        "class": "Mythic & Fantasy", "palette": "emerald green",
        "palette_pool": ["emerald green", "turquoise", "jade and gold"],
        "head": "a fanged serpent head crowned with a fan of long iridescent quetzal plumes",
        "eyes": "fierce obsidian-black eyes",
        "integument": "glossy scales that overlap into long iridescent feathers along the body",
        "arms": "feather-fringed arms",
        "hands": "taloned hands",
        "legs_feet": "a long coiling feathered serpent body in place of legs",
        "wings": "a pair of broad feathered wings",
        "tail": "a tail ending in a fan of trailing plumes",
    },
    "leafy sea dragon": {
        # Seahorse has bony rings; this body is covered in leaf-shaped camouflage lobes.
        "class": "Marine Life", "palette": "olive yellow",
        "palette_pool": ["olive yellow", "golden amber", "rust orange"],
        "head": "a long tubular-snouted head sprouting leafy kelp-like fronds",
        "eyes": "small swiveling eyes",
        "integument": "a slender ridged body covered in leaf-shaped kelp-like lobes",
        "arms": "thin leaf-fringed arms",
        "hands": "delicate frond-tipped hands",
        "legs_feet": "a long tapering frond-sprouting tail in place of legs",
        "wings": "tiny translucent fluttering fins",
    },
    "giant isopod": {
        # A pill-bug body: arched overlapping segments over many paired legs. The horseshoe
        # crab's is a two-part hinged shield and the cockroach's a flat wing-cased back.
        "class": "Marine Life", "palette": "pale lilac grey",
        "palette_pool": ["pale lilac grey", "dusky pink", "sand beige"],
        "head": "a broad flat armored head with two pairs of short antennae",
        "eyes": "large faceted compound eyes set wide on the head",
        "integument": "overlapping armored segments arched over the back like plated shingles",
        "arms": "short jointed arms",
        "hands": "small hooked claws",
        "legs_feet": "seven pairs of jointed walking legs beneath the segmented shell",
        "tail": "a broad fan-shaped tail plate",
    },

    # ======================================================================
    # 2.10.0. Each one names the body the roster could not already render.
    # ======================================================================
    "woolly mammoth": {
        # The elephant's body under a long shaggy coat, with a domed skull and
        # spiral tusks; the elephant is bare wrinkled hide.
        "class": "Mammals", "palette": "russet brown",
        "palette_pool": ["russet brown", "dark chestnut", "golden tawny"],
        "head": "a high-domed mammoth head with huge spiral tusks curving up and inward "
                "and a long hairy trunk",
        "eyes": "small dark eyes half hidden in shaggy hair",
        "integument": "a thick coat of long shaggy hair over a dense woolly undercoat",
        "arms": "massive shaggy arms",
        "hands": "broad blunt-nailed hands",
        "legs_feet": "pillar-like shaggy legs",
        "extras": "a high sloping hump at the shoulders",
    },
    "saber-toothed cat": {
        # The fangs: no big cat on the roster has the two long blades past the chin.
        "class": "Mammals", "palette": "tawny",
        "palette_pool": ["tawny", "sandy fawn", "dusky brown"],
        "head": "a broad heavy-jawed big-cat head with two huge curved saber fangs "
                "hanging well below the chin",
        "eyes": "intense golden eyes",
        "integument": "short coarse fur with faint dappled spots",
        "arms": "massively muscled forelimbs",
        "hands": "wide clawed paws",
        "legs_feet": "powerful digitigrade legs",
        "tail": "a short bobbed tail",
    },
    "water elemental": {
        # A body of moving water: the crystalline alien is solid and the gaseous
        # alien a cloud.
        "class": "Mythic & Fantasy", "palette": "aquamarine",
        "palette_pool": ["aquamarine", "deep ocean blue", "glacial teal"],
        "head": "a smooth head of flowing water with a cresting wave sweeping back for hair",
        "eyes": "two softly glowing points of light deep within the water",
        "integument": "a translucent body of flowing, rippling water",
        "arms": "arms of streaming water",
        "hands": "dripping hands of water",
        "legs_feet": "a swirling waterspout in place of legs",
        "extras": "droplets and spray flung off the body",
    },

    # ======================================================================
    # 2.12.0. Each one names the body the roster could not already render.
    # ======================================================================
    "cockatrice": {
        # A rooster's head on a dragon's body: the rooster is all bird, the basilisk
        # all reptile.
        "class": "Mythic & Fantasy", "palette": "bronze-green",
        "palette_pool": ["bronze-green", "rust red", "ashen black"],
        "head": "a rooster's head with a jagged red comb, long red wattles, and a hooked beak",
        "eyes": "baleful glowing yellow eyes",
        "integument": "glossy feathers over the neck and chest giving way to dragon scales",
        "arms": "a pair of leathery bat-like wings in place of arms",
        "hands": "single hooked claws at the wing joints",
        "legs_feet": "scaled rooster legs with long curved spurs",
        "tail": "a long serpentine scaled tail ending in a barbed point",
    },
    "hippocampus": {
        # Horse above, fish below: the seahorse is a fish and the kelpie keeps its hooves.
        "class": "Mythic & Fantasy", "palette": "pearl and sea-green",
        "palette_pool": ["pearl and sea-green", "deep blue and silver", "coral and gold"],
        "head": "a noble horse's head with a mane of flowing translucent fins",
        "eyes": "large dark liquid eyes",
        "integument": "a sleek wet coat blending into shimmering fish scales",
        "arms": "strong scaled arms with fins at the elbows",
        "hands": "webbed finned hands",
        "legs_feet": "a long coiling scaled fish tail with wide forked fins in place of legs",
    },
    "mimic": {
        # A treasure chest that bites. Nothing else here is furniture.
        "class": "Monsters", "palette": "weathered oak and iron",
        "palette_pool": ["weathered oak and iron", "dark mahogany and brass", "mossy grey and rusted iron"],
        "head": "a wooden treasure chest for a head, the domed lid gaping open as a mouth full "
                "of jagged fangs with a long lolling red tongue",
        "eyes": "a cluster of glowing yellow eyes in the darkness under the lid",
        "integument": "a hide of wooden planks bound with riveted metal bands",
        "arms": "long sinewy arms of splintered wood",
        "hands": "clawed splintery hands",
        "legs_feet": "stubby clawed plank-like legs",
        "extras": "gold coins and jewels spilling from the open jaws",
    },
    "tapir": {
        # The short drooping snout and the white saddle; the elephant's trunk is long and
        # the aardvark's snout is a tube.
        "class": "Mammals", "palette": "black with a white saddle",
        "palette_pool": ["black with a white saddle", "dark reddish brown", "slate grey"],
        "head": "a long-faced head with a short fleshy drooping trunk-like snout and small "
                "rounded white-tipped ears",
        "eyes": "small gentle dark eyes",
        "integument": "short sleek hair over a heavy rounded body",
        "arms": "stout smooth arms",
        "hands": "broad four-toed hands with hoof-like nails",
        "legs_feet": "short sturdy legs with splayed hoofed toes",
        "tail": "a tiny stub of a tail",
    },
    "sea serpent": {
        # The sailor's-map serpent: coils, a dragon's head and a sail of fins. The eel has
        # no crest and the python no fins.
        "class": "Mythic & Fantasy", "palette": "deep teal",
        "palette_pool": ["deep teal", "storm grey", "emerald and gold"],
        "head": "a long dragon-like head with webbed fin-ears, barbels, and needle teeth",
        "eyes": "luminous pale green eyes",
        "integument": "wet overlapping scales with a pale ridged underbelly",
        "arms": "short finned arms",
        "hands": "webbed clawed hands",
        "legs_feet": "an enormously long body rising in looping coils in place of legs",
        "tail": "a tapering tail with a leaf-shaped fin",
        "extras": "a tall spiny sail-like fin running down the back",
    },
    "imp": {
        # Small, thin and gleeful, against the demon's bulk and the goblin's bare back.
        "class": "Mythic & Fantasy", "palette": "brick red",
        "palette_pool": ["brick red", "sooty purple", "burnt orange"],
        "head": "a round head with an impish pointed grin, huge pointed ears, and two stubby horns",
        "eyes": "wide gleeful yellow eyes",
        "integument": "smooth leathery skin",
        "arms": "skinny long arms",
        "hands": "nimble clawed hands",
        "legs_feet": "spindly digitigrade legs with clawed feet",
        "tail": "a long thin tail ending in a spade-shaped tip",
        "extras": "a pair of tiny bat wings far too small for flight",
    },
    "piranha": {
        # The underbite of interlocking teeth on a flat disc of a fish.
        "class": "Marine Life", "palette": "silver with a red belly",
        "palette_pool": ["silver with a red belly", "gunmetal black", "olive gold"],
        "head": "a blunt deep-jawed fish head with a jutting underbite of interlocking "
                "triangular razor teeth",
        "eyes": "round staring red eyes",
        "integument": "glittering fine scales",
        "arms": "short finned arms",
        "hands": "webbed hands",
        "legs_feet": "scaled legs with fin-fringed feet",
        "tail": "a broad notched tail fin",
        "extras": "a stiff dorsal fin along the back",
    },
}


# ===========================================================================
# Lookups (mirror data/cosplayers.py so the node code reads the same way)
# ===========================================================================

def get_creature_names() -> list[str]:
    """Return the sorted list of available creature names."""
    return sorted(CREATURES.keys())


def get_creature(name: str) -> dict:
    """Return the anatomy record for ``name`` (empty dict if unknown)."""
    return CREATURES.get(name, {})


def get_creature_names_by_class(creature_class: str) -> list[str]:
    """Return sorted creature names belonging to ``creature_class``.

    Used for the node's "Random - <class>" scoping (only-a-monster /
    only-an-insect / etc.). An unknown class yields an empty list.
    """
    return sorted(
        name for name, entry in CREATURES.items()
        if entry.get("class") == creature_class
    )


# Merge optional user-supplied creatures (./user_options.json, "creatures"
# section) so custom forms survive a git pull. Imported late to avoid a cycle.
from .user_options import apply_user_creatures  # noqa: E402

apply_user_creatures(CREATURES)
