"""What shows an extreme size in each kind of place.

A size only reads in a render when the picture holds a thing of KNOWN size, and it only makes
sense when that thing belongs where the person is. Each kind of place names its own things:

* ``words``     -- what identifies the place, matched from the start of a word. The same words
                   read a built-in location and one the user typed, so "an open field under a
                   starry night sky" is a meadow. A trailing ``\\b`` also ends the word.
* ``tiny``      -- hand-sized things that rise behind a person a few inches tall.
* ``miniature`` -- waist-high things that rise behind a two-foot person; :func:`_under` is a
                   seat or table seen from below.
* ``town``      -- the settlement around a giant's feet, "a whole tiny <town>". Whole, because two
                   or three loose buildings look like toys. A place without one gets a plain town.
* ``giant``     -- a room's or studio's own things instead of a town.

Each thing names the surface it belongs on, and the person stands on that surface too. The thing
must be PART of the place, not something left behind in it: a teacup belongs on a cafe table, a
picnic basket on a picnic blanket, a pine cone on a forest floor. A cup on a rock, a stool or a
bench is litter, however real the surface. First match wins, so a narrower kind goes above a
broader one. Render-test every new thing: docs/architecture.md -> "data/scale_places.py" says
what failed.
"""
from __future__ import annotations

import re


def _on(surface: str, *things: str) -> tuple[tuple[str, str], ...]:
    return tuple((f"a huge blurred ordinary {t} resting on the {surface} behind, rising out of "
                  "the top of the picture", surface) for t in things)


def _under(*seats: str) -> tuple[tuple[str, str], ...]:
    return tuple((f"the huge blurred underside of an ordinary empty {s} rising out of the top of "
                  "the picture behind", "ground") for s in seats)


_ROOM = {"giant": "all the tables and chairs in the room", "indoors": True}
# "Paper coffee cup" alone was often drawn as a mug wrapped in paper.
_CUP = "takeaway coffee cup with a plastic lid"
_CAFE = _on("cafe table", _CUP, "teacup", "glass of lemonade")
_PICNIC = _on("picnic blanket", "wicker picnic basket", "glass of lemonade", "red thermos flask",
              "bowl of strawberries")
_DESK = _on("wooden desk", "stack of books", "desk lamp", "desk globe", "cup of pencils",
            "stapler", "coffee mug")
_SNACKS = _on("seat", "bucket of popcorn", "paper soda cup with a straw")
_SUITCASE = _on("floor", "suitcase")
# A suitcase lying down is only knee-high to a two-foot person.
_TALL_SUITCASE = _on("floor", "tall upright suitcase")
_CHECKOUT = _on("checkout counter", "paper grocery bag", "cash register")


def _sport(words: str, ball: str) -> dict:
    return {"words": words, "tiny": _on("ground", ball), "miniature": _under("wooden bench")}


SCALE_PLACES: dict[str, dict] = {
    # An outdoor place whose name holds an indoor word goes above the rooms.
    "lot": {
        "words": r"parking lot|gas station|racetrack|drive-in|skate park|stadium|football"
                 r"|playing field|construction|traffic",
        "tiny": _on("ground", "traffic cone"),
        "miniature": _under("wooden bench") + _on("ground", "traffic cone")},
    "bus stop": {
        "words": r"bus stop",
        "tiny": _on("wooden bench", "backpack"),
        "miniature": _under("wooden bench"), "town": "city"},
    "fair": {
        "words": r"street food|marketplace|bazaar|(?:night|street|flea|christmas) market"
                 r"|rooftop cocktail|opera house forecourt|amusement park|theme park",
        "tiny": _CAFE,
        "miniature": _under("cafe table", "wooden bench")},
    "fire escape": {
        "words": r"fire escape|balcony",
        "tiny": _CAFE,
        "miniature": _under("folding chair", "wooden chair"), "town": "city"},
    "reflecting pool": {
        "words": r"taj mahal|reflecting pool",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench"), "town": "old stone town"},
    "heritage": {
        "words": r"castle(?! (?:great )?hall)|ruin|amphitheater|colosseum|acropolis|great wall"
                 r"|machu picchu|angkor|petra|giza|pyramid|spanish steps|charles bridge|jemaa|riad"
                 r"|zocalo|greek island|monument\b(?! valley)",
        "tiny": _PICNIC,
        "miniature": _under("stone bench", "cafe table"), "town": "old stone town"},
    "vineyard": {
        "words": r"vineyard",
        "tiny": _on("wooden table", "wine glass", "wine bottle"),
        "miniature": _under("wooden bench", "picnic table"), "town": "country town"},
    # --- indoors ---
    "studio": {
        "words": r"(?:grey|white|black|gray|studio) (?:studio )?backdrop|green screen"
                 r"|photography studio|television studio|camera store",
        "tiny": _on("wooden table", "camera", "desk lamp"),
        "miniature": _under("bar stool", "folding chair", "armchair"),
        "giant": "tiny studio lights and a tiny camera tripod", "indoors": True},
    "bath": {
        "words": r"bathroom|spa\b|sauna|shower",
        "tiny": _on("bathroom counter", "rubber duck", "shampoo bottle"),
        "miniature": _on("floor", "laundry basket") + _under("wooden stool"), **_ROOM},
    "laundry": {
        "words": r"laundry|laundromat|dry cleaner",
        "tiny": _on("washing machine", "bottle of laundry detergent", "stack of folded towels"),
        "miniature": _on("floor", "laundry basket") + _under("folding chair"), **_ROOM},
    "cafe": {
        "words": r"bakery|ice cream|coffee|cafe\b|tea house|tea room|patisserie|candy|juice bar",
        "tiny": _on("wooden table", "teapot", _CUP, "teacup"),
        "miniature": _under("cafe table", "wooden chair", "bar stool"), **_ROOM},
    "bar": {
        "words": r"pub\b|bar\b|gastropub|cocktail|nightclub|speakeasy|tavern|saloon|brewery"
                 r"|karaoke|winery",
        "tiny": _on("bar top", "wine glass", "beer mug", "cocktail glass"),
        "miniature": _under("bar stool", "cafe table", "wooden chair"), **_ROOM},
    "diner": {
        "words": r"diner\b|greasy spoon|taqueria|food court|cafeteria|barbecue joint",
        "tiny": _on("diner table", "glass ketchup bottle", "salt shaker", "coffee mug"),
        "miniature": _under("dining table", "bar stool", "wooden chair"), **_ROOM},
    "kitchen": {
        "words": r"kitchen|dining|breakfast|restaurant|bistro|ramen",
        "tiny": _on("wooden table", "teapot", "coffee mug", "glass milk bottle",
                    "ceramic cookie jar", "bowl of fruit", "pepper grinder"),
        "miniature": _under("wooden chair", "dining table", "bar stool"), **_ROOM},
    "playroom": {
        "words": r"playroom|nursery|toy",
        "tiny": _on("floor", "stack of wooden toy blocks", "teddy bear"),
        "miniature": _under("wooden chair", "armchair"), **_ROOM},
    "salon": {
        "words": r"salon|barber|tattoo",
        "tiny": _on("counter", "spray bottle", "hair dryer"),
        "miniature": _under("wooden chair", "bar stool"), **_ROOM},
    "boutique": {
        "words": r"boutique|closet|dressing room|perfume",
        "tiny": _on("dressing table", "perfume bottle", "table lamp"),
        "miniature": _under("wooden chair", "armchair"), **_ROOM},
    "antiques": {
        "words": r"antique|thrift|second-hand|attic",
        "tiny": _on("wooden table", "table lamp", "alarm clock", "teapot"),
        "miniature": _under("wooden chair", "armchair", "rocking chair"), **_ROOM},
    "tailor": {
        "words": r"tailor|sewing|dress forms",
        "tiny": _on("wooden work table", "spool of thread", "desk lamp"),
        "miniature": _under("wooden chair", "wooden stool"), **_ROOM},
    "art": {
        "words": r"painting|pottery|art supply|artist",
        "tiny": _on("wooden work table", "jar of paintbrushes", "coffee mug"),
        "miniature": _under("wooden stool", "wooden chair"), **_ROOM},
    "cinema": {
        "words": r"movie|cinema",
        "tiny": _SNACKS,
        "miniature": _under("cinema seat"), **_ROOM},
    "arcade": {
        "words": r"arcade",
        "tiny": _SNACKS,
        "miniature": _under("bar stool", "metal stool"), **_ROOM},
    "circus": {
        "words": r"circus|big top",
        "tiny": _SNACKS,
        "miniature": _under("folding chair", "wooden bench"), **_ROOM},
    "music": {
        "words": r"music room|record|backstage",
        "tiny": _on("wooden table", "metronome", "desk lamp", "record player"),
        "miniature": _under("wooden chair", "wooden stool"), **_ROOM},
    "stage": {
        "words": r"theater|theatre|stage\b|auditorium",
        "tiny": _on("theater seat", "bucket of popcorn", "leather handbag"),
        "miniature": _under("theater seat", "folding chair"), **_ROOM},
    "casino": {
        "words": r"casino|poker|card table",
        "tiny": _on("green felt card table", "stack of poker chips", "cocktail glass"),
        "miniature": _under("bar stool", "wooden chair"), **_ROOM},
    "billiards": {
        "words": r"billiard|pool hall|snooker",
        "tiny": _on("green felt billiard table", "billiard ball"),
        "miniature": _under("bar stool", "wooden chair"), **_ROOM},
    "bowling": {
        "words": r"bowling",
        "tiny": _on("floor", "bowling pin", "bowling ball"),
        "miniature": _under("folding chair", "wooden bench"), **_ROOM},
    "gym": {
        "words": r"gym|yoga|dojo|boxing|wrestling|trampoline|dance studio|rink|swimming pool",
        "tiny": _on("wooden bench", "water bottle", "backpack"),
        "miniature": _under("wooden bench"), **_ROOM},
    "laboratory": {
        "words": r"laborator|lab\b",
        "tiny": _on("laboratory bench", "glass beaker", "coffee mug"),
        "miniature": _under("metal stool", "office chair"), **_ROOM},
    "medical": {
        "words": r"hospital|clinic|doctor|dentist|emergency room|pharmacy",
        "tiny": _on("counter", "pill bottle", "bottle of cough syrup"),
        "miniature": _under("metal stool", "folding chair"), **_ROOM},
    "palace": {
        "words": r"palace(?! garden| courtyard)|throne|great hall|ballroom|opera",
        "tiny": _on("polished wooden table", "wine glass", "brass candlestick"),
        "miniature": _under("wooden chair", "armchair"), **_ROOM},
    "church": {
        "words": r"cathedral|chapel|church\b",
        "tiny": _on("wooden table", "brass candlestick", "stack of books"),
        "miniature": _under("wooden church pew", "wooden chair"), **_ROOM},
    "worship": {
        "words": r"mosque|synagogue|temple hall|shrine",
        "tiny": _on("wooden table", "brass candlestick", "stack of books"),
        "miniature": _under("wooden chair"), **_ROOM},
    "stable": {
        "words": r"stable|barn\b",
        "tiny": _on("floor", "metal bucket"),
        "miniature": _under("wooden stool", "wooden bench"), **_ROOM},
    "parking": {
        "words": r"parking garage",
        "tiny": _on("ground", "traffic cone"),
        "miniature": _on("ground", "traffic cone") + _under("shopping cart"),
        "giant": "tiny parked cars", "indoors": True},
    "supermarket": {
        "words": r"grocery|supermarket|shopping mall|big box",
        "tiny": _CHECKOUT,
        "miniature": _under("shopping cart"), **_ROOM},
    "workshop": {
        "words": r"workshop|garage|factory|warehouse|machine shop|hardware|repair|basement"
                 r"|blacksmith|hangar|glassblowing|print shop|wheelhouse|key cutting",
        "tiny": _on("workbench", "paint can", "coffee mug", "red thermos flask"),
        "miniature": _under("metal stool", "workbench", "wooden stool"), **_ROOM},
    "observatory": {
        "words": r"observatory dome",
        "tiny": _DESK,
        "miniature": _under("metal stool", "wooden stool"), **_ROOM},
    "lantern room": {
        "words": r"lantern room",
        "tiny": _on("wooden table", "enamel mug", "desk lamp"),
        "miniature": _under("metal stool", "wooden chair"), **_ROOM},
    "elevator": {
        "words": r"elevator|cruise ship",
        "tiny": _SUITCASE,
        "miniature": _TALL_SUITCASE, "giant": "an ordinary suitcase", "indoors": True},
    "vehicle": {
        "words": r"subway|taxi|airplane|train\b(?! station)|cable car|ferry\b(?! terminal)",
        "tiny": _SUITCASE + _on("seat", "backpack"),
        "miniature": _TALL_SUITCASE, "giant": "all the seats", "indoors": True},
    "hotel": {
        "words": r"hotel\b(?! conference)|motel|airport lounge",
        "tiny": _SUITCASE + _on("wooden table", "table lamp"),
        "miniature": _TALL_SUITCASE + _under("armchair", "luggage cart"), **_ROOM},
    "station": {
        "words": r"airport|train station|bus station|terminal|departure",
        "tiny": _SUITCASE + _on("seat", "backpack"),
        "miniature": _TALL_SUITCASE + _under("luggage cart"), **_ROOM},
    "greenhouse": {
        "words": r"greenhouse|glasshouse|conservatory|flower shop|sunroom",
        "tiny": _on("wooden table", "watering can", "spray bottle"),
        "miniature": _under("garden bench", "garden chair"), **_ROOM},
    "shop": {
        "words": r"store\b|shop\b|market|bodega|deli\b|butcher",
        "tiny": _CHECKOUT,
        "miniature": _under("wooden stool", "wooden chair"), **_ROOM},
    "study": {
        "words": r"library|bookstore|bookshel",
        "tiny": _DESK,
        "miniature": _under("reading table", "wooden chair", "armchair"), **_ROOM},
    "school": {
        "words": r"classroom|school|lecture|dormitory",
        "tiny": _DESK,
        "miniature": _under("school chair", "wooden desk"), **_ROOM},
    "office": {
        "words": r"office|co-working|cubicle|newsroom|conference|control room|police|bank lobby",
        "tiny": _DESK,
        "miniature": _under("office chair", "wooden desk"), **_ROOM},
    "museum": {
        "words": r"museum|gallery|planetarium|aquarium|city hall",
        "tiny": _DESK,
        "miniature": _under("wooden bench"), **_ROOM},
    "courtroom": {
        "words": r"prison|courtroom",
        "tiny": _DESK,
        "miniature": _under("wooden desk", "wooden chair"), **_ROOM},
    "home": {
        "words": r"living room|parlor|den\b|bedroom|hallway|cabin interior|mudroom|penthouse"
                 r"|apartment",
        "tiny": _on("wooden table", "table lamp", "alarm clock", "teacup", "teapot",
                    "scented candle in a glass jar"),
        "miniature": _under("armchair", "wooden chair", "rocking chair"), **_ROOM},
    # --- outdoors ---
    "snow": {
        "words": r"snow|ski\b|frozen|icy|arctic|tundra|winter",
        "tiny": _on("ground", "pine cone")
                + _on("picnic table", "enamel mug", "red thermos flask"),
        "miniature": _under("wooden bench", "picnic table"), "town": "ski village"},
    "camp": {
        "words": r"camp(?!us)",
        "tiny": _on("picnic table", "camping lantern", "enamel mug", "enamel camp kettle",
                    "vintage portable radio")
                + _on("ground", "pine cone"),
        "miniature": _under("folding camp chair", "picnic table"), "town": "village"},
    "coast": {
        "words": r"coast|sea cave|moher|sea cliff|basalt|lighthouse",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "fishing village"},
    "water": {
        "words": r"yacht|boat|ship\b|harbor|harbour|dock\b|pier\b|marina|canal\b|karst waters"
                 r"|promenade",
        "tiny": _CAFE,
        "miniature": _under("wooden bench", "cafe table"), "town": "seaside town"},
    "poolside": {
        "words": r"poolside|cabana",
        "tiny": _on("poolside table", "cocktail glass", "bottle of sunscreen", "glass of lemonade"),
        "miniature": _under("beach chair")},
    "beach": {
        "words": r"beach|tide|sea(?:side|front)?\b|shore|ocean|island",
        "tiny": _on("sand", "conch shell", "coconut", "plastic beach bucket")
                + _on("beach towel", "bottle of sunscreen", "vintage portable radio"),
        "miniature": _under("beach chair", "folding camp chair"), "town": "seaside town"},
    "corral": {
        "words": r"rodeo|paddock|ranch\b|corral",
        "tiny": _on("ground", "metal bucket"),
        "miniature": _under("wooden bench"), "town": "country town"},
    "pumpkin patch": {
        "words": r"pumpkin",
        "tiny": _on("ground", "pumpkin"),
        "miniature": _under("wooden bench"), "town": "country town"},
    "farm": {
        "words": r"wheat|farm|orchard|dirt road|lavender|flower field",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "country town"},
    "basketball": _sport(r"basketball", "basketball"),
    "tennis": _sport(r"tennis", "tennis ball"),
    "soccer": _sport(r"soccer", "soccer ball"),
    "baseball": _sport(r"baseball", "baseball"),
    "golf": _sport(r"golf", "golf ball"),
    "garden": {
        "words": r"garden|backyard|allotment",
        "tiny": _on("garden table", "teapot", "teacup", "glass of lemonade")
                + _on("ground", "watering can"),
        "miniature": _under("garden bench", "garden chair", "picnic table"), "town": "village"},
    "graveyard": {
        "words": r"churchyard|graveyard|cemetery|headstone",
        "tiny": _on("stone step", "candle lantern"),
        "miniature": _under("wooden bench"), "town": "village"},
    "park": {
        "words": r"park\b|lawn",
        "tiny": _PICNIC,
        "miniature": _under("park bench", "wooden bench")},
    "jungle": {
        "words": r"jungle|rainforest|mangrove|bamboo|torii|rice paddies",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench"), "town": "village"},
    "forest": {
        "words": r"forest|woods|grove|redwood|trail",
        "tiny": _on("ground", "acorn", "pine cone") + _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "village"},
    "desert": {
        "words": r"desert|dune|canyon|salt flats|uluru|cappadocia|wasteland|monument valley",
        "tiny": _PICNIC,
        "miniature": _under("folding camp chair"), "town": "desert town"},
    "savanna": {
        "words": r"savanna",
        "tiny": _PICNIC,
        "miniature": _under("folding camp chair"), "town": "village"},
    "mountain": {
        "words": r"mountain|cliff|rocky?\b|volcan|geyser|cave|plateau|overlook\b|valley|foothills",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "mountain village"},
    "meadow": {
        "words": r"meadow|field|moor\b|grass|prairie|pasture|hillside|archery",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "country town"},
    "plaza": {
        "words": r"square|plaza|rooftop|bridge\b|courtyard|terrace|fountain|eiffel|observatory"
                 r"|walkway|waterfront",
        "tiny": _CAFE,
        "miniature": _under("park bench", "cafe table") + _on("ground", "metal trash can")},
    "street": {
        "words": r"street|city|alley|crosswalk|crossing|boulevard|pedestrian|downtown|sidewalk"
                 r"|town\b|village",
        "tiny": _CAFE,
        "miniature": _under("park bench", "cafe table")
                     + _on("ground", "fire hydrant", "metal trash can", "mailbox"), "town": "city"},
    "lake": {
        "words": r"lake|river|waterfall|falls|pool|hot spring|pond|stream\b|creek",
        "tiny": _PICNIC,
        "miniature": _under("wooden bench", "picnic table"), "town": "mountain village"},
}

INDOOR_PLACES: frozenset[str] = frozenset(
    kind for kind, spec in SCALE_PLACES.items() if spec.get("indoors"))

#: Kinds where a giant's feet need solid ground named, or the model stands them on the water.
WATER_PLACES: frozenset[str] = frozenset(
    {"water", "coast", "beach", "lake", "reflecting pool"})

#: A place whose words say nothing: a laid table is at home in any of them.
ANYWHERE: dict[str, tuple[tuple[str, str], ...]] = {
    "tiny": _on("wooden table", "teapot", "teacup", "enamel mug"),
    "miniature": _under("wooden table", "wooden chair", "wooden bench"),
}

_PATTERNS = {kind: re.compile(rf"\b(?:{spec['words']})", re.IGNORECASE)
             for kind, spec in SCALE_PLACES.items()}


def scale_place(location: str) -> str:
    """The kind of place ``location`` names, or ``""`` when its words say nothing."""
    return next((kind for kind, rx in _PATTERNS.items() if rx.search(location)), "")


def scale_things(size: str, location: str,
                 indoors: bool | None = None) -> tuple[tuple[str, str], ...]:
    """What may rise behind a ``tiny`` / ``miniature`` person at ``location``, each with the
    surface that it and the person are on.

    With no location at all the model invents the scene around the thing, so every kind's
    things are open; ``indoors`` is what the light says about that scene, if it says anything
    (no books in the moonlight).
    """
    if location in ("", "None"):
        return tuple(dict.fromkeys(
            t for kind, spec in SCALE_PLACES.items()
            if indoors is None or (kind in INDOOR_PLACES) == indoors for t in spec[size]))
    return SCALE_PLACES.get(scale_place(location), ANYWHERE)[size]
