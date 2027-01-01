# Release history (1.5.0 and later)

Per-release investigation notes -- measured numbers, what was tried, what was declined
and why -- moved out of `docs/architecture.md` at 1.5.5 because the accumulated
releases had grown to about half that file's length. This file is a log: read it to
understand why a specific release did what it did. `docs/architecture.md` is the
reference: current data schemas, conventions and the gotchas cheat-sheet, independent
of which release introduced them.

Earlier releases (pre-1.5.0) are not here -- `git log` and the release PRs are the
record for those; nothing before 1.5.0 was long enough to justify moving.

## 1.5.0 — the place, the weather and the face decide what is plausible

Measured first, over 3,000–6,000 default renders on 1.4.0: `outfit_style` had no rule tying it
to `location` (evening gowns in an emergency room, loungewear in a machine shop), `season` had
**no rule at all** (~8% of renders wore sandals, shorts or a sun hat "during winter", or a beanie
in summer), `expression` and `mood` contradicted each other in 5.4%, and 30% of default men drew
a feminine-coded `body_type`. `docs/worklog/` holds the sweep; the tests named below pin each fix.

### `outfit_style` answers to the place (1.5.0)

`location` is the trigger, so the place stands and the style adapts — the lighting and
composition doctrine. Data lives in `data/constraints.py`: a per-family allowlist
(`OUTFIT_STYLES_BY_LOCATION_FAMILY`), `OUTFIT_STYLE_VENUES` for places narrower than their family
(gyms, shop floors, beaches), then `OUTFIT_STYLE_EXTRAS` / `OUTFIT_STYLE_REMOVALS`;
`outfit_styles_allowed_at()` resolves one place. A location the family map does not know (a
`user_options.json` addition) returns `None` and gets no rule, so custom places are never
narrowed. `outfit_style` is flat, so every re-pick is uniform over the survivors. The realized
style mix moves the way the base node's brief says it should — streetwear/casual ~12% each,
evening formal ~1%, loungewear and resort ~2% — which is realism, not bias: lock a style and the
random location re-rolls to somewhere it is worn. `utility workwear` joined as the 15th style
because workshops, docks, farms and building sites had nothing plausible to draw.
**Archetypes:** some archetype style/location pairs disagree with the table, because an
archetype's `outfit_style` is a proxy that steers accessories under a supplied costume. In Full
lock level both are locked, so the rule only logs; in Essentials the location is free and is
steered to a venue that fits. Pinned by `OutfitStyleByLocationTests`.

### The season is an outdoor fact (1.5.0)

Three layers, in rule order. **(1)** every built-in indoor or studio location *requires*
`season = "None"`, so indoors the season is dropped from prose and JSON at zero RNG cost, and
every season rule below is outdoors-only for free; a locked season moves a random location
outdoors (the requirement branch's contrapositive). `validate_data.py` now accepts `"None"` as a
requirement value — it is every widget's omit token. **(2)** `SEASONS_BY_LOCATION` pins seven
seasonal places (cherry blossom = spring, snowy pine forest = winter, …). **(3)** the season gates
what is worn (`SEASON_EXCLUSIONS` → footwear, accessories, bag, `outfit_style`), and
`_garment_fits_season` drops warm-only garment phrases in winter and cold-only ones in summer
(regexes beside `COLOUR_WORD_RE` in `data/fields.py`, read only against the engine's own corpus).

Two traps. **Direction matters for bias:** the first draft let the two winter lights pin the
season, which skewed outdoor seasons to 29% winter / 21.5% summer, because 2 of the 17
`daylight` variants dragged the season. Flipped so the season is the trigger (a winter light
drawn out of season is re-picked alone — the mixture property), the seasons measure uniform.
**Never trigger a rule on `season = "None"`:** with a locked scarf, the exclusion's
contrapositive re-rolls a season the indoor requirement pins straight back, and the two repairs
ping-pong to the iteration cap. Indoor-only exclusions are keyed on each indoor *location*
instead, whose contrapositive moves the place. Pinned by `SeasonGateTests`, `SeasonGarmentTests`.

### `outerwear`: weather wear, drawn last (1.5.0)

A deferred field appended at the end of `FIELD_DEFINITIONS` (the `legwear` template:
`_DEFERRED_FIELDS`, `_COSTUME_SUPPRESSED_EXTRAS`, a pool filter instead of a rule). The coat
LEADS the clause ("a trench coat over a pastel sweatshirt with shorts ..."): trailing it read
as the shorts being under the coat. `_eligible_outerwear` returns `no outerwear` **without
touching the RNG** unless the garment is engine-generated, the place is not a built-in
interior (a *locked* season survives indoors, so the season alone is not enough), the season
is voiced and not summer, the footwear is not open (bare feet, sandals, slides), and the
garment has no outer layer of its own (`OUTER_LAYER_RE`); a light layer (`LIGHT_LAYER_RE`:
blazer, cardigan, tailored jacket) takes a coat only in winter. A character who cannot wear
a coat draws what it drew before the field existed; `outerwear` resolves before
`tattoo_placement` (`_DEFERRED_ORDER`) so a coat hides sleeve-covered ink. A coat the user
LOCKS onto a supplied costume is voiced too (never JSON-only), unless a recalled vault
save's text already names it. A `user_options.json` coat with no season row fails open.
`OUTERWEAR_BY_STYLE` (allowlist, validated both ways like `FOOTWEAR_BY_STYLE`) and
`OUTERWEAR_SEASONS` (heavy = winter, mid = the cold half, light = spring/autumn) narrow the pool;
winter outdoors always gets one, spring/autumn half the time. Measured over 4,000: 0 indoors,
0 in summer, 83% winter outdoors, 31% spring/autumn, 9.4% overall. Why a field rather than coats
in the garment corpus: 37% of corpus phrases already carry a layer, and a field adds the lock
and the outfit × coat variety that fixed pairings cannot. Vault recall of an older character is
unaffected — its saved `outfit_description` is the composed clause, which takes the costume
path. Pinned by `OuterwearTests`.

**The legacy `widgets_values` repair had a latent multi-release bug.** Both
`padLegacyWidgetValues` and `padLegacyCosplayerValues` padded one release at a time, so a
workflow two releases old got a newer widget one slot late whenever it sits *after* an older
one — never exercised while the main node's table had one release. `outerwear` (slot 79) sits
after `legwear` (78) and `tattoos` (25), so 1.5.0 would have hit it. Both now grow the missing set
newest-first and splice it in one ascending pass; the jsdom suite pins a 1.4.0 and a 0.89.0
array.

### The face and the mood agree (1.5.0)

A warm face drops the whole `heavy` mood family; a sad face (`melancholic`, `solemn`,
`wistful`, `brooding`, `weary`) drops the whole `positive` family — whole families only, so the
survivors stay proportional. 5.4% → 0.6%; the rest is a sad face with `triumphant`, which is a
partial cull of `bold` and was left. Pinned by `ExpressionMoodTests`.

### The male anatomy trim, and palette double-counting (1.5.0)

The body half of the 1.4.0 "men with female body parts" report: `body_type`, `hips`, `waist`,
`height` and `nose` share one list across genders and had no trim — 30% of default men drew a
curvy/hourglass/voluptuous build and "petite" was in 35% of male prose. Added to
`_MALE_EXCLUDED_VALUES` as anatomy (not presentation-gated); all five fields are flat.
`clothing_color` carried black twice and white twice, so 36% of generated outfits were black or
white; each pair now weighs as one value, six everyday palettes joined, and `PaletteShareTests`
pins the pair weights.

### The picker keeps its filter for the session (1.5.0)

Search, tab and facet now survive close/reopen on the per-node picker instance and are written
back into the rebuilt controls (the search text pre-selected, so typing replaces it). That keeps
the 1.1.0 invariant — the box never reads empty over a narrowed grid — while matching Stylebook's
"remembers my filter" behaviour. Nothing is persisted, so a reload or a new workflow starts clean.

### Round 2: what the maintainer's test renders found (1.5.0)

A 49-image test batch, read against its PNG metadata (so locks were known, not guessed).

**Men read feminine through RANDOM draws, not locks.** Three causes, all fixed on the
wardrobe PRESENTATION (a man with a Feminine/"Any" wardrobe keeps the full odds — that is
the crossplay switch):

- **One absence table for everyone.** `_EXTRA_ABSENCE` forces the absent value with a base
  probability, and the rest is uniform over the pool, so the realized rate is
  `(1 - base) * (n - 1) / n`. For men that put earrings on 56%, a necklace on 54%, an arm cuff
  on 25%, a facial piercing on 37%, highlights on 41%, a bandana or headband on 30%.
  `_EXTRA_ABSENCE_MASCULINE` (engine) holds everyday men's rates; `_maybe_absent` reads it for
  a Masculine presentation. Same RNG shape, only the threshold moves.
- **Men drew hair families at the women's odds** (`braid_long` alone was a fifth of the
  mass, and all fifteen lengths were flat). `MASCULINE_FAMILY_WEIGHTS` (fields.py) re-weights
  whole families for a Masculine presentation in `_pick_family_weighted`, and `hair_length`
  gained `masculine_weights` (a new draw-weight map beside `weights` / `male_weights`, read
  by `_weighted_choice`). Measured: long hair 50% -> 11%.
- **Trims were missing.** Presentation-gated `_MASCULINE_EXCLUDED_VALUES` (feminine braids,
  chignon, blowout, bangs, "short pixie") beside the structural hair trims, and the wardrobe
  trims grew (saddlebags, small crossbodies, mini backpacks, flats, platform boots, delicate
  and jewelled pendants, a medusa piercing). Seven "unisex" outfit phrases were dresses,
  camisoles or leggings and moved to the female bucket (a man was rendered in a tiered dress).
  `presentation` is threaded through `_randomize_fields`, `_repick` and the deferred draw;
  `generate_character` computes it before the fill.

**Patterns and palettes.** Every pattern weighed 8/15 of `solid`, so 80% of outfits were
patterned and camouflage/tie-dye/animal print were ~5% each. Plain now carries ~70%, and
`PATTERN_BY_STYLE` (allowlist, validated both ways) keeps each pattern to the styles that wear
it; `PALETTE_DENIED_BY_STYLE` keeps ombre / mixed prints / bold primaries off tailored dress.
The new palettes are two-tone ("blue and white", "burgundy and grey", "camel and cream"): a
single-hue palette read as one colour head to toe.

**A locked coat now adapts the random scene.** Rules triggered by `outerwear` only ever fire
on a lock (a random coat is drawn after the loop), which is exactly when they are needed: the
place goes outdoors (every interior is a whole location family), the season, shoes and style
follow the coat, and `_resolve_outfit_description` drops garments with their own outer layer.

**Scene gates.** `fire and flame warm flicker` rendered literal flames (a lavender field, an
airplane cabin): split into its own `artificial_fire` family at the family's own rate and
gated as a fixture (`FIRE_LOCATIONS`). The `studio_shape` family is excluded outdoors (whole
family). `seated` split into `seated` / `seated_floor` (proportional) so public and formal
places drop the floor poses whole, and `_repair_pose` now honours live exclusions
(`_live_exclusions`) instead of re-opening them. Also: grey hair needs age 35+ (whole
`gray_white` family), a comb over needs short hair, a hat requires no hair accessory, sun
hats stay outdoors, barefoot means no legwear, a watch excludes the watch-like bracelets, a
high-top fade needs coily hair, paired accessories are voiced as "a pair of", and
`outfit_style: None` no longer voices a random "earth tones houndstooth clothing, in flats".
Pinned by `MasculinePresentationTests`, `PatternByStyleTests`, `LockedCoatAdaptsTests`,
`RoundTwoSceneGateTests`.

**Natural colouring follows ethnicity and age (round 2, found in the QA renders).** Eye
colour was flat (57% of everyone drew blue, grey or green eyes) and natural hair ignored
ethnicity, so blonde Sudanese and Tibetan men and blue-eyed Somali men were common -- and a
blonde head pulls a T2I model toward rendering a white person, quietly eroding the
diversity the ethnicity roll exists to give. `_bias_hair_color` / `_bias_eye_color` add the
same soft, per-band lean the skin tone already had (`_HAIR_INBAND_PROBABILITY`,
`_EYE_INBAND_PROBABILITY`): light hair is now ~2-4% outside the fair and olive bands, light
eyes ~5%, and the fair band keeps its blondes. Grey hair was 20% at every age; it is now
drawn by age at the pool (`_GREY_BY_AGE`: 0 under 35, ~78% at 65+). **Decide it at the draw,
not with a rule:** the first version excluded grey under 35 with a constraint, and every
re-pick it forced ignored the ethnicity lean (light hair stayed ~10%); a locked grey still
ages a random person up through a grey -> `age` rule. Also: streetwear and casual caps stay
out of formal rooms, dense freckles stay off deep skin, and the three places named for their
sunlight are never lit by night. Pinned by `EthnicAndAgeColouringTests`.

**Round 3: the maintainer's review of the QA renders.** Three causes behind "still strange
for straight men", each measured before the fix:

- **Palette families rendered as colour-blocking.** A family adjective ("bold
  primary-colored", "pastel", "jewel-toned", "navy-and-white") made the model paint several
  colours across one garment: rainbow knits, a patchwork safari jacket. `PALETTE_HUES` now
  resolves a family to ONE named hue per render, voiced on the lead garment
  (`_compose_outfit_clause`, which gained `rng` and `presentation`); a Masculine presentation
  draws from `PALETTE_HUES_MASCULINE` (no blush pink, lavender or butter yellow), and the loud
  palettes carry `masculine_weights`. Whole-look palettes (all black, all white) keep their
  adjective. The JSON still records the family.
- **Independent odds still stacked.** Each adornment's rate was realistic, but they are
  independent, so one man could draw chains, a thumb ring, a wrap bracelet and an earring.
  `_cap_adornments` (after the constraint loop, no RNG) holds a Masculine presentation to 2
  pieces and a Feminine one to 4, dropping the least everyday first and never a lock.
- **Menswear that renders feminine.** "Cropped" puffers and harringtons rendered
  belly-out on men (rewritten or moved to the female bucket); leather totes rendered as purses
  (trimmed; two backpacks joined the bag pool); "layered gold chains", "posing with a hand on
  one hip" and "kneeling gracefully" are masculine-trimmed, with `MASCULINE_FAMILY_WEIGHTS`
  keeping each pose family's survivors at their old rate; the `playful` expression family is
  halved for men. `clothing_pattern` also carries `masculine_weights` (floral, paisley, polka
  dot, animal, tie-dye, abstract made rare): a floral knit with flares read as costume on a man.
  The `longline knit vest` phrase became a plain sweater vest -- it rendered as a dress over jeans.

Also: bare feet and slippers only where shoes come off (home, water, soft ground, the
barefoot studios); `denim` yields to a garment that names its own fabric
(`FABRIC_WORD_RE`); pocket squares need a tailored style and evening clutches an evening
style; formal suits lose fingerless gloves and casual hats. Review fixes in the same pass:
the grey -> age rule covers only the three age-greys (white and silver are also dye and
fiction -- the first version aged every white-haired anime character past 35), Full spectrum
drops only the age-greys under 35, `_live_exclusions` is now the one union helper both the
constraint loop and `_repair_pose` use, and the Welder / Glassblower archetypes' locked fire
light is legal at their workshops. Pinned by `RoundThreeQaTests`.

**Round 4: the maintainer's 47 flagged renders.** Every one reproduced byte-for-byte from
the branch, so the fixes are by cause, not by image. Measured after: a coherence sweep of
~10k characters (defaults, Male, Female, each style and five locked coats) finds 0
violations of any class below, and a final-state check -- no unlocked field holds a value a
live rule excludes -- finds 0 stuck values in 6,600.

- **Extras that the finished garment cannot carry** (`_fit_extras_to_garment`, after the
  outfit is composed, no RNG). Suspenders need trousers with nothing over them (they
  rendered over a double-breasted jacket and with swimwear); belts stay off suits, gowns,
  robes, hoodies and track pants; lapel pins and pocket squares need lapels; opera gloves
  need a dress; a waist chain needs a bare midriff, a body chain a bare torso, an arm cuff a
  bare upper arm, an anklet a bare ankle over an open shoe, a brooch a jacket, cardigan or
  dress. It writes the field's ABSENT token rather than popping it, so a Turnaround or
  Vault replay pins the absence instead of re-rolling a different extra into the gap.
- **Tattoos where the clothes leave skin.** A covered placement did not hide the ink -- the
  model cut a window in the suit or tore off a sleeve. The upper arm needs short sleeves,
  the shoulder blade a bare back, the neck no turtleneck; the back of a hand always shows
  (only a glove covers it). A random tattoo with no visible placement is dropped.
- **Legwear.** Trousers win over a tunic or dress in the same phrase; a floor-length hem or
  a garment that already names its hosiery takes none; no tights outdoors in summer; the
  youthful values stop at 45; no socks with espadrilles, boat shoes or sandals. Men's socks
  also show where they really do: under a cuffed or ankle-length hem over a low shoe.
  `LEGWEAR_BY_STYLE` now covers the women's values (fishnets on an evening gown).
- **One wrist, one thing.** A watch excludes every bracelet (they stacked on one wrist);
  opera gloves exclude both.
- **Extras belong to a style and a place.** `EXTRAS_DENIED_BY_STYLE` (bag, accessories, hair
  accessory, necklace, bracelet, watch, rings, earrings, piercings) plus body jewellery by
  style: a bucket hat with a sequined cocktail top, a flower crown with a gown, a briefcase
  with coveralls. By place: no bag at home, no gloves, beanie, bucket hat or sunglasses
  indoors (a studio sweep keeps them), no dress shoes on rough ground, candle and lamp
  light outdoors only at a patio. `warm candlelight` split out of `artificial_open` as its
  own family (88, share-preserving) with a fixture allowlist, `CANDLE_LOCATIONS` -- it lit
  a trampoline park. Men's earrings are studs; a thumb ring, statement belt, canvas tote,
  ankle boots (rendered heeled) and a zigzag part are masculine trims. A masculine
  presentation also VOICES its jewellery plainly (`_MASCULINE_JEWELRY_CLAUSES`: "a small
  plain cross on a steel chain", "a small gold stud in one ear") because "a cross necklace"
  rendered as a glittering diamond-cut chain; the values and JSON are unchanged. Men's
  necklace absence rose 0.72 -> 0.8. From the QA renders: a braided ponytail, a thin
  headband and a silk neck scarf read feminine on men (trimmed); a tie rules out a
  necklace and a neck tattoo; pigtails and space buns stop at 45 and leave business and
  evening dress; mod and gothic makeup stop at 55; a pixie takes no half-up.
- **Hair.** Gathered styles need length (ear length and a bob: no ponytail, bun, updo, long
  braid or pigtails; jaw length: no updo, long braid or pigtails; a pixie: no bun).
  Afro-textured styles (`texture`, `braid_short`) need textured hair; a buzz shows no wave;
  a high-top fade needs tight coils; the parting follows the style; no highlights on grey
  hair or a buzz; hair accessories need hair to hold; no windswept hair indoors. To keep
  every cull whole-family, `bantu knots` moved `knots` -> `texture` (210 / 630) and `box
  braids` moved `braid_long` -> `braid_short` (1350 / 540), both share-preserving, and
  `barbered_short`'s base weight fell 560 -> 280 (women drew it twice as often once short
  lengths stopped drawing buns; men read `MASCULINE_FAMILY_WEIGHTS`).
- **Ethnicity lean.** Coily textures stay open 8% of the time outside the `dark` band (the
  flat draw gave them to 13% of Czech, Japanese and Hungarian characters). In the darker
  bands natural hair is black 60% of the time, else dark or medium brown or chestnut. The
  skin band `tan` lost `east_asian` and `pacific` (a Japanese man in caramel skin was in
  band), Sudanese moved to `dark`, and the in-band probability rose 0.8 -> 0.9.
- **One body.** The build word binds waist, hips, neck, shoulders, chest, fitness and height
  ("a plus size build ... a very fit physique ... a narrow waist").
- **Makeup.** Each look binds its details (pin-up liner and red lip, gothic dark lip, soft
  glam without falsies, natural without glitter or heavy contour); stage looks leave
  workwear, loungewear, sportswear and business dress, religious sites and workshops; club
  and editorial looks stop at 55.
- **Frame and pose.** Close-ups drop full-body poses; a selfie drops strides and power
  poses; a back view requires a head turn; an overhead shot drops the horizon compositions;
  the cuff, collar and pocket gestures need a garment that has one.
- **Face and mood.** A whole-family matrix per expression family. `bold` split into
  `bold_bright` (self-assured, triumphant) and `bold_fierce` (weights x5, shares exact), so
  a smile can still be self-assured. Every mood lands between 3% and 6%.
- **One colour flooded the outfit** (found in the round-4 QA renders themselves: ivory on
  ivory, a rust suit with a rust shirt and tie). Round 3's single hue binds to the lead
  garment and the model spreads it everywhere, so `_colour_the_rest` now colours each later
  garment: a tonal palette with its other hues at a contrasting lightness, a two-colour
  palette with its pair, an accent palette with a contrasting neutral. A set stays one
  colour and takes no pattern (a striped lounge set striped top to bottom); a suit keeps its
  trousers but its shirt contrasts. The four all-one-colour palettes weigh 0.3.
- **Colour and pattern.** The pattern is an ADJECTIVE on the lead garment
  (`PATTERN_ADJECTIVES`): a tail landed on the last noun, so "chinos in stripes". Knitwear
  takes only solid, texture, stripes, argyle or geometric; self-patterned fabrics
  (seersucker, tweed) take none; `white and cream` is voiced as one hue (it rendered a
  two-colour block); "midnight" and similar count as colour words; business formal loses
  jewel tones and edgy loses pastels.
- **Garments.** Robes and swimwear only at home or by water; a coat never goes over a
  two-layer garment or a summer top; youthful phrases stop at 45; a dress re-picks away
  from men's lace-ups. Phrase fixes: "broomstick skirt" drew a broom, several men's
  phrases had no bottoms, "high-waisted wide trousers" read as a skirt, longline hoodies
  read as dresses.
- **Age and skin.** No laugh lines under 30 or "porcelain smooth" from 50; dense freckles on
  fair skin only; scars and a neck birthmark weigh 0.3 (they rendered as wounds).
- **Two engine bugs.** A locked coat that moved an indoor scene outdoors left the season
  blank (72 of 100 locked winter coats) -- it is now redrawn and the rules re-run.
  `_repair_pose` passed no presentation, so the masculine pose trims and family weights
  were skipped on every repair.

**Round 5: the maintainer's test of the round-4 branch** (14 flags, "overall much better"):
- A constraint re-pick bypassed the ethnicity lean -- a buzz cut re-picks `hair_texture` off
  a wave, and a Welsh man came back coily. `_repick` now applies the same skin, eye, hair
  colour and texture leans as the draw (Welsh men coily: 0.5%); out-of-band coily 0.08 -> 0.03.
  The Afro-textured STYLES (`texture`, `braid_short` families) lean the same way, since the
  texture gate allows them on "curly" hair every band draws (two-strand twists on a
  70-year-old Welsh man): open 5% of the time outside the dark band, at the draw and on
  re-picks, whole families.
- outfit_style None voiced "accessorized with a silk pocket square" and nothing else, so the
  model drew a bare chest: garment-bound extras go when there is no garment.
- No sunglasses under night light; no coat (random or locked) at a pool or hot spring; an
  ombre palette takes no print and a knit lead takes no mixed-print or ombre palette;
  all-one-colour palettes leave business dress and workwear and weigh less (all white 0.15,
  men 0.1); a corset top is a bare top for the season filter and, with vinyl and harness
  pieces, a young look past 45; cornrows, locs and twists need tighter curls than a loose
  curl; an undercut and a mullet stop at 55; chiffon and lace dresses are "lined" (one
  rendered see-through); a men's boho knit-and-flares phrase became straight-leg corduroys.
- The two "unisex" phrases that carry a tie (a pressed suit with a slim tie, a satin-lapel
  dinner suit with a bow tie) moved to the men's buckets: a Feminine wardrobe drew a woman
  in a suit and tie. A suit and tie stays reachable for women under a Masculine or Any
  wardrobe.
- **Decided (maintainer, round 5): `outfit_style` None stays silent.** It voices no
  clothing at all -- it exists for users who write their own clothing prompt -- so with
  nothing else in the prompt the model may render a person undressed (a bathroom selfie
  did). Only garment-bound extras are dropped with it.

Pinned by `RoundFourQaTests`. The sweeps behind the numbers are `docs/worklog/sweep_r4.py`,
`dist_r4.py` and `invariant_r4.py` (gitignored, local).

## 1.5.1 — the maintainer's 33 flagged renders (idforge-927-concern)

Every flagged prompt was reproduced exactly (33/33) by executing the PNG's whole node chain
(Creature -> Cosplayer -> Archetype -> IdentityForge) against the working tree, and the
wording fixes were A/B-rendered on the maintainer's own Krea2 graph at the original seeds.

### A preset may not lock a pair the engine forbids

Both sides locked means `_apply_constraints` can only warn and keep both, so the clash renders
every time: the Farmer in an indoor market stall under golden-hour sun, the Astronomer with a
moon painted inside a planetarium. A scan found 97 archetypes locking such a pair (place vs
light, expression vs mood, hair length vs style, male-pool hair on a Male variant, sunglasses
indoors). Two mechanisms:

- **Fixed values** are data bugs, fixed in `data/templates.py`.
- **Independent list picks** (a location list beside a lighting list) now agree:
  `_resolve_list_values` picks each list among the alternatives that `lock_clash()`
  (`data/constraints.py`) accepts against everything already settled, base look first, then
  each variant with its gender. Still one draw per list. Presentation-gated rules are skipped
  (they depend on the wardrobe control at run time).

`tests/validate_data.py` gates it (`_archetype_lock_clashes`), mirroring the resolver and
walking every list branch. `outfit_style` is skipped under a costume: it is not voiced there.
A new constraint rule can make an existing preset clash -- run the validator after adding one.

### Encased means no human body

A masked, fully shelled character (`covers_face` and a full shell) voiced the wearer's age,
build and proportions ("a short 38-year-old Korean man with a slender build ... a slightly
defined chest"), and the model drew a man inside Chopper and a bare torso inside Megatron.
`_ENCASED_HIDDEN_FIELDS` (was `_CONCEALED_SHELL_SKIN_FIELDS`) now drops every randomized body
field; an entry's own `physique`, its `scale_prose` and widget locks still speak. The shell
regex wants `robot`/`droid`, so "robotic body" and "astromech body" never matched: Megatron,
Chopper, Ultron, Bumblebee and Genji gained `covers_body`. An adjectival scale phrase is now
an appositive ("a man, colossal and over thirty feet tall, with a stocky build").

### Skin tone and ethnicity lean both ways

The out-of-band skin draw reopened the whole spectrum (a Kenyan in porcelain, an Icelandic
woman in warm brown); it now stays within two steps of the band (`_NEAR_BAND`). And a locked
skin tone left ethnicity flat, so a locked "pale" came back Sudanese or Ethiopian about one
time in six; `_bias_ethnicity` leans the ethnicity draw toward the tone with the same odds.
Measured over 3,000 seeds per case: 0% of draws beyond the near band, locked or not.

### Words the model misreads

Any `tie` token drew a necktie: "tie-front top", "tie-dye", even "tie-dyed". Render-tested
replacements: "front-knot", "sash waist", "lace-up back", and the `tie-dye` pattern voiced as
"psychedelic spiral-dyed" (the option value is unchanged, so saved workflows keep working).
"Behind one ear" never rendered there (a temple patch, the neck, a ponytail), so it is no
longer drawn at random. A "rescue can" became a canteen clipped to a swimsuit: the Lifeguard
carries "a red torpedo rescue buoy slung from a strap over one shoulder".

### Garments that leave a person bare, and gendered costumes

A male-only costume under a Female lock rendered a topless woman (Lifeguard). Lifeguard,
Surfer, Boxer, Pro Wrestler, Sumo Wrestler and Berserker Barbarian now carry per-gender
variants; so do Renaissance Noble, News Anchor, Court Jester, Celestial Cleric, Angelic Being,
Pop Star, 1960s Mod, 1950s Sock Hop, Cheerleader, Flight Attendant, Corporate Executive,
Trial Lawyer and Orchestra Conductor (makeup, a doublet or a necktie on the other gender).
Watchmaker and Sommelier lost their ties. In the generated wardrobe: a denim vest now has a
tee under it, the harness pieces became jackets, mesh tops name the opaque layer beneath, and
the fishnet-top phrase became a slip dress over a band tee.

### Scene gates

- Place-named lights: "harsh desert sun" only at arid places, "dappled sunlight through
  forest canopy" only under trees, "snow-reflected daylight" never in desert or tropical
  places, and no clear-sky light on the rainy street. The `venue_rig` family (club strobes,
  gels) joins the outdoor studio-rig exclusion (whole families).
- Winter outdoors takes no flats, ballet flats or slippers, and no loungewear (it never
  takes a coat). Nobody stands in the back seat of a taxi.
- Hair: no barbered short cut (pompadour, quiff, fade, undercut) at shoulder length; no bandana on a buzz or crew cut (it rendered round the neck).
- `outfit_style` None (maintainer, 1.5.1): it says nothing about clothing at all -- and
  nothing that implies there is none. A bag, a cap or glasses with no garment beside them
  read "wearing nothing but" and drew bare chests, so bag, accessories and legwear go absent
  too (a lock is still voiced), and a tattoo only lands on a hand, wrist or neck.
- Build: a petite build is not tall; a very petite frame has no very broad shoulders;
  edgy alternative stops at 60. Bleached brows need a Full-spectrum hair scope. Flannel,
  seersucker and gingham count as patterned fabrics.

### Variety (from the maintainer's wildcard folder)

Seven landmarks inside the existing landmark families (family weights unchanged): Giza,
Petra, the Taj Mahal, Angkor Wat, the Great Wall, Machu Picchu and Victoria Falls -- the
landmark set leaned European and North American, with little from Africa and nothing from the
Middle East. Garments the wardrobe never produced: cargo shorts, a pearl-snap western shirt,
a raglan baseball tee, a denim skirt, a sweater dress, a peplum top, a mock-neck knit, tweed
with corduroy, a camp-collar shirt with Bermuda shorts, a guayabera, a leather mini skirt, a
basketball jersey.

Pinned by `tests/test_revision_151.py`. Local tools (gitignored): `docs/worklog/repro_graph.py`
(reproduce a flagged PNG), `render_test.py` (A/B wording on the maintainer's graph),
`clash_report.py`, `edit_arch.py`.

### Gender-neutral roles coin-flip (1.5.1, maintainer-approved)

A soft `gender` lean decides the gender whenever the widget is "Any", so a leaning
archetype rendered ONE gender every time under Random -- every Firefighter a man, every
Teacher a woman. Roles whose name is gender-neutral and whose look has an authentic
other-gender version now set `gender: "Any"`: the old lean's look moved verbatim into its
variant (beard, makeup, hair, feminine-coded build), the other variant was authored, and a
proof script confirmed each lean look resolves byte-identically to before. Unisex costumes
stay on the base (`_COSTUMES` plus a costume-less variants block). Leans remain only where
the concept itself is gendered (Leading Man, Gent, Dandy, Teddy Boy, Rude Boy, Suburban
Dad, Flapper, Geisha, Nun, Tuareg's men's veil and similar). One-sided variant blocks
gained their other half: a men's agbada look for Aso-Ebi with Gele, a women's gondolier.

### Roster (1.5.1)

The Inhuman Royal Family and the Eternals from maintainer-supplied descriptions: Gorgon
(hooves via `anatomy_note`), Karnak (enlarged cranium under a hood), Triton (scaled body,
face visible), Maximus, Lockjaw (`body_plan: "feral"`, a five-foot-tall bulldog), Ikaris,
Thena, Makkari, Sprite, Druig, Ajak, `Gilgamesh (Marvel)` (bare `Gilgamesh` is Fate's),
Zuras, Starfox, Kro and Arishem (colossal). Black Bolt rewritten (cowl, glide-wings, no
hair), Crystal onto the black-and-yellow classic, Medusa gained the classic masked look
as an alternate. Declined: Ahura (a black-and-silver bodysuit with white hair reads as a
generic look beside Black Bolt).

### Samples, ages and gallery pins (1.5.1)

- An archetype's `age` lock now survives Essentials (`_is_essential`): authors lock age
  only where the look implies a life stage, and dropping it drew a 70-year-old cheerleader.
  Cheerleader, 1950s Sock Hop and E-Girl / E-Boy gained young-adult ages.
- Essentials also keeps the Body group for the archetypes in `BODY_IS_THE_LOOK`
  (`data/templates.py`): Sumo Wrestler, Dwarven Blacksmith, Halfling Rogue. Their
  costumes state the build ("on an enormous, heavyweight frame"), so a randomized body
  contradicted the sentence -- the female sumo sample led with "a softly curved build,
  narrow shoulders". An opt-in list, not a costume regex: most "tall" in costume text is a
  hat or boots.
- A costume that holds something takes no both-hands pose. `_performable_poses` already
  dropped `HAND_OCCUPIED_POSES` for a Cosplayer `held_item`; `_HAND_PROP_RE` now reads the
  same thing in `outfit_description` ("a clipboard in one hand", "a helmet under one arm",
  ", holding a diploma"). "Stretching both arms overhead" with a clipboard drew the clipboard
  floating beside her. It matches held forms only -- "trousers held up by braces", "a belt
  carrying a sword" and "a clip holding the hair" occupy no hand. A prop that should stay
  put whatever the pose is anchored instead (the yoga mat is on a carry strap now).
- `full body shot` and both `wide shot` values joined the tight-composition exclusion that
  already covered `full body shot with environment visible`: "wide shot ... composed with a
  tight crop and little headroom" rendered waist-up (Sommelier, Sumo). `composition` is
  flat, so the partial cull is bias-safe.
- Sumo: "mawashi belt" in a dojo rendered a knotted karate belt; "sumo mawashi, the wide
  wrestling loincloth" drew the wrap. Seven body wordings were A/B'd on the female sample's
  seed ("obese", a weight, the lead build phrase, a sumo-stable location); none drew a much
  heavier woman and several drew a slimmer one, so the size ceiling is the model's.
- Gallery samples use front-facing body framings only (`_GALLERY_SHOTS`), a coin-flip
  entry's sample can be pinned to one gender (`_GALLERY_GENDER`, Cheerleader female), and
  an entry whose defining feature needs one pose can pin it (`_GALLERY_POSE`, Black Bolt's
  arms raised so the underarm wings spread). All live in `scripts/render_gallery.py`;
  none changes what the node emits.

## 1.5.2 — idforge-928-concern

Every flagged prompt was replayed from its PNG's node chain against the working tree, and each
wording fix was A/B-rendered on the maintainer's Krea2 graph at the original KSampler seed.

### A possessive person in a costume is a second person

The Female sumo costume ended "on a very large, heavy sumo wrestler's body". Every render drew
a big man standing behind the woman, and he took the size words. That is why the 1.5.1 note
above called body size a model ceiling: the seven wordings tried there all kept the
possessive. Worded like Big Bertha ("worn on an enormously large, powerfully heavyset body of
immense girth"), the same three seeds drew one heavy woman and no second figure. On the
gallery pipeline (raw checkpoint + turbo LoRA, "professional photograph" prefix) the same
words still drew a lean body for both genders, so the size ceiling there is real. Rule: a
costume describes the body without naming who it belongs to ("a wrestler's", "a dancer's").

### Words that draw objects

The `tie-dye` class again, fixed the same way: the value (and JSON) stays, only the words
change, via `_OBJECT_TOKEN_CLAUSES` in `nodes/identity_forge.py`. "money piece highlights"
drew a fan of banknotes, "feathered brows" drew feathers along the neckline and in the hair
(it was voiced for 17% of default women), and "birthmark on neck" beside a collarbone tattoo
drew a red paint splash. A Modifier on exactly those fields ("eyebrow_makeup: bold") turns the
value into "bold feathered" before the prose is built, so the table misses it and the old
words come back. That is a known gap, left open because it needs a hand-written modifier on
one of three values.

Costume wording found by the same review:
- **An unworn item has nowhere to go.** "Heavy gloves tucked in a hip pocket" drew one glove
  hanging out of it (1940s Factory Worker; Farmer and Stonemason had the same phrase). "A
  surgical mask pulled down under the chin, a face shield pushed up" hung both off the back
  of the head (ER Nurse). The mask alone still dangled from one ear, so both are gone.
  "Goggles pushed up on the forehead" says where they sit and has not been reported.
- **Named boots in a waist-up frame hang from the belt.** Country Star's "a tooled leather
  belt, and embroidered cowboy boots" drew a boot at the hip when the model cropped at the
  thigh. "On her feet" and "tucked into" did the same, and only dropping the boots fixed it.
  "belt, and boots" appears in dozens of costumes, but this is the only report so far.
- **"White and {metal} robes" is two robes.** The Angelic Being rendered half white, half
  brass-brown. "A single flowing white robe trimmed in {metal}" keeps the metal as trim.
- **A mask needs a place too.** "a ball gown with gold thread and an ornate feathered mask"
  put the mask on the bodice, and the male "filigree half-mask" floated at the chest in the
  gallery sample. "worn over the eyes" put the male mask on the face. The feathered masks
  land on the forehead or the side of the head, which still reads as worn. The Surgeon's
  "a hanging mask" was dropped, for the ER Nurse reason. A full-face mask is different: the
  Plague Doctor's beaked mask hung on the cane, and "worn over the face" still left it
  beside the head, because the randomized face prose wins. "Pushed up onto the top of the
  head", with the cane gone and a shirt named under the robe, rendered on the hat.
- **Goggles plus a necklace draw two pairs of goggles.** A Mad Scientist with goggles on
  the forehead and a statement necklace grew a second pair at the neck. Without the
  necklace, one pair rendered. "A single pair ... resting on the forehead" moved the only
  pair to the neck. `_fit_extras_to_garment` now drops an unlocked necklace under goggles,
  the same way it already does under a tie.
- **Name every garment, or the model supplies skin.** "Utility straps" on the Cyberpunk
  Netrunner rendered as suspenders. With them removed, the jacket was the only garment
  named, and the gallery sample came back bare under the open jacket. It was never
  published. The costume now names the top and trousers. This is the 1.5.1
  missing-top rule again, and it applies to any edit that removes a clause from a costume.
- **A vague garment gets invented.** "A floor-length tailored cape over evening tailoring"
  named no garment under the cape, and the render filled it with a grey dress of the cape's
  colour. The phrase now says "a slim black evening suit".

### Garment-bound extras, tightened

`_fit_extras_to_garment` now checks two extras against a stricter garment test:
- **Pocket square:** needs `_POCKET_SQUARE_RE` (suit, tuxedo, blazer, sport coat, tailcoat,
  dinner jacket, any `*-lapel`). `_LAPEL_RE`'s bare "coat"/"jacket" let one onto a wrap coat
  over a velvet dress (it rendered as a silk scarf in the hand) and onto harrington and
  collarless jackets. The lapel pin keeps `_LAPEL_RE`.
- **Opera gloves:** a dress qualifies only under an evening or cocktail style. Otherwise the
  garment must be a gown. `_DRESS_RE` matched "a smocked mini sundress" (vintage retro, in a
  taxi) and only one glove rendered.

Both drops write the absent token and use no RNG, so no other field shifts. A diff of 800
default Female seeds, old against new, changed only where a fix applied.

### Men's earrings

Default men wore earrings 15.5% of the time, a third of them diamond studs, which read as
feminine, and ear-cartilage piercings 4.7%. `diamond studs` joined the masculine earring trim,
which is presentation-gated: a Feminine wardrobe still reaches it, measured 25 in 600. The
`_EXTRA_ABSENCE_MASCULINE` odds went from 0.8 to 0.9 for earrings and from 0.9 to 0.95 for
piercings, and the voiced studs say "plain". Measured after: 6.9% studs, 2.2% ear piercings.
A locked diamond stud on a male preset is kept (50/50). The odds change shifts men's seeds
from the earring draw onward.

### Not a bug: a Random archetype replaces the picked cosplayer

The "Arishem renders as someone random" report reproduced exactly from the PNG: the Archetype
node downstream of the Cosplayer was set to `Random`, rolled "Judge", and the downstream
preset's costume wins by design (`merge_preset_documents`). Recreating the nodes changed
nothing. The renders came right when that Archetype node went back to `None`.

## 1.5.3 — idforge-929-concern

Six renders were read against their prompts; every flagged symptom traced to the prose.

### A costume-text mask hides the mouth

Kitana's mask ("a blue face mask covering the mouth and nose") lives in the costume, so the
entry is not `covers_face` and the prose still voiced "petite and defined lips ... a soft
smile ... glossy lip colour". The model drew that mouth and pulled the mask under the chin.
`_LOWER_FACE_COVER_RE` (identity_forge.py) matches a mask/veil/scarf/muzzle worn over the
mouth, nose or lower face and pops `lips`, `smile_type`, `nose`, `lips_makeup`,
`facial_hair` and `expression` (a widget lock survives, the `covers_face` rule). A pulled-down
mask and an upper-face half mask do not match. The pop is value-independent, so replays agree.

### Cosplay jewellery follows the look level

Four of five renders carried jewellery the costume never names (Chewbacca's signet ring,
Shao Kahn's ring, Kitana's bracelet, a stud on a 1940s detective). `_JEWELRY_SUPPRESS` in the
Cosplayer builder locks it absent with `override=False`, so an entry's own signature pin
survives: **Full character** drops all random jewellery and nails (it is the canon
character); **Costume only** keeps it (a person wearing the costume) unless the head is
masked and not unmasked. A widget on the Identity Forge node always wins. Men's random
earrings went from 10% to 5% (`_EXTRA_ABSENCE_MASCULINE`).

### Furred shells and stated muscle

Chewbacca had no `covers_body` and "all-over long shaggy brown fur" matches neither the shell
nor the body-paint marker, so he drew a human body and a ring. Wicket, Chief Chirpa and Wampa
had the same gap. All four now carry `covers_body`; Chewbacca and Wicket-class entries with an
all-over fur coat should use the canonical "an even, all-over coat of ..." wording and a
`skin` key when the colour anchor would otherwise voice "brown skin". A costume that says
"muscular" now pins `fitness_level: muscular` (`_MUSCLE_RE`, `override=False`; 42 entries)
so Shao Kahn's bare muscular chest no longer sits beside "a lightly active physique". His
skull helmet now says its faceplate covers the face; Daredevil's suit names sleeves, gloves,
bracers, belt, knee pads and boots, and his cowl leaves the jaw bare.

### Words without a noun

Voice-only fixes; option values are unchanged. `_OBJECT_TOKEN_CLAUSES` gained "a delicate
gemstone ring" (the bare value drew a loose stone), "a simple band ring", "stacked thin band
rings", "a cuff bracelet" and "a prominent brow ridge" (was "brow ridge forehead"). A
masculine presentation voices "elegant" neck as "a long neck". "A petite ... woman with a
petite and slim build" says petite once. Gathered hair (`_GATHERED_HAIR_STYLES`: half-up,
ponytail, buns, space buns, pigtails) reads "hair is <length colour>, worn in a ballerina
bun" so the style is not a second hairdo.

### Not fixed

The two-women render (#01432) is unproven: the prompt had one woman, the hair phrase and
selfie framing are the suspects, and the hair wording above is the only change made for it.
Ethnicity over 300 seeds per gender (`docs/worklog/ethnicity_929.py`) is flat across 88
values, the top at 3.3%, so the six European faces were chance.

## 1.5.4 — idforge-929-concern, second batch

A second batch of renders against the 1.5.3 code; each flagged symptom was traced to the prose and the
fix A/B-rendered at the maintainer's seeds before it went into data.

### A lower-face mask hides the jaw too

`_LOWER_FACE_HIDDEN_FIELDS` gained `jawline` and `chin`. Under Sub-Zero's, Ibuki's and Kaneki's
masks the prose still said "a sharp and defined jawline, a pointed chin", and the model drew a
bare jaw and slid the mask down. Poses ("lifting the chin") and makeup ("jawline contour") are
other fields and stay.

### Masks lead the costume and say where they sit

Sub-Zero, Kakashi, Ibuki, Kaneki, Nezuko, Rage and the Titania mask alternate put the mask FIRST
in the costume with a worn position ("pulled up over the nose and mouth", "worn over the eyes").
Trailing list items landed on the neck, chest or crown. Sub-Zero is now the canon rigid metallic
guard with ice-crystal vents, frost mist and icy forearms (a plain "cloth mask" drew a surgical
mask). Silk's makeshift alternate is opaque webbing over a grey base layer (it drew sheer web
over bare skin) and its mask now matches `_LOWER_FACE_COVER_RE`. Shao Kahn's helmet says
"bone-white skull mask covering the whole face"; Daredevil's cowl has "blank dark-red eye
panels sewn flush into the leather" ("lenses" drew red safety glasses).

### The colour anchor keeps a fur, scale or hide material

`_body_paint_skin_color` captured the colour and dropped the material, so Beast voiced "blue
skin" in the lead and on the face while the costume said "a coat of blue fur": the model drew a
fur JACKET over blue skin. The anchor now returns "blue fur" for fur, scales and hide (an
explicit `skin` key still wins), and Beast's costume says "uniform, all-over thick blue fur"
(no garment word, same body-paint marker). Many roster entries voiced "<colour> skin" over fur,
hide, scales or plating before this; their prose (and `skin_tone` in the JSON) now names the
material.

### Ewoks: name the species, describe the face

"a small round face ... large dark eyes ... soft fur" drew a teddy bear. Chief Chirpa's and
Wicket's masks now say "the flat, wrinkled face of an elderly Ewok" (Chirpa), a flat face with a
short snout, small glossy all-black eyes with no visible whites and a mouth hidden in coarse
grizzled fur. Chirpa keeps the pinkish-brown snout from the maintainer's reference photos.
Wicket's wording is from memory of the film, not a reference image.

### Colossus, Zangief, the Namors

Colossus rendered a human face on steel plates through three A/B rounds; an early face
sentence (`anatomy_note`) did not move it because the voiced jaw, nose, lips and brows still
described a man. He is now `covers_face` with a steel head as the mask (hair sculpted in steel).
Zangief's "a red mohawk" lost to the random hair sentence; "bald" in his costume drops the
scalp-hair fields (`_BALD_RE`), leaving the mohawk as the only hair. The canon ankle wings on
Namor, Namora and Namorita are KEPT (the pack is model-agnostic, so a Krea2 turbo limit does not
remove canon): they now say "a small white feathered wing sprouting from the outer side of each
bare ankle", but Krea2 turbo still draws them on the back or shoulders because the ankles sit
below almost every framing.

### Daredevil's collar, Nezuko's muzzle

"A high protective collar" drew a neck brace; "a plain mock-neck collar of the same red
leather" drew a roll collar. Nezuko's "muzzle clenched across the mouth" vanished in full-body
framing; "a bamboo muzzle tube gripped between the teeth across the mouth, a red cord running
from both ends around the back of the head" renders in the maintainer's graph. The gallery
pipeline (no prompt enhancer) still draws a stock cosplay photo without the muzzle, so her tile
shows none: a gallery-pipeline limit, not a prose one. Costume text avoids pronouns (crossplay).

### Beast's head, Daredevil's DD, ankle wings again

Beast rendered an ordinary man's face inside blue fur: the random face, jaw and hair were still
voiced. He is now `covers_face` with a `mask` that names "Hank McCoy, the X-Men's Beast" and
describes the comics face (mostly human shape, broad flat nose, heavy brow ridge, wide jaw, fine
blue fur, yellow eyes, canines resting over the lower lip, high swept-back ears, wild dark mane);
the costume adds the long arms and oversized clawed hands and feet. A first feline-muzzle mask
drew a werewolf; naming the character and the human-ape face shape did not. Daredevil's
"double-D emblem" drew one D; "a raised red 'DD' monogram ... two capital Ds interlocked, the
vertical spine of the second D passing through the open center of the first" draws the nested
pair. The ankle wings (Namor, Namora, Namorita) moved into `anatomy_note` ("feathered ankles: a
small white feather fan on each ankle bone, sticking out sideways just above the foot like the
winged heels of Hermes, each fan the size of a hand") with "bare feet" in the costume. That
drew feathers at the ankles and none on the back on four seeds. Wordings that said "wings" drew
back wings as well, and mentioning the back ("the shoulders and back are plain") drew them
there: never name the place you do not want.

### Not changed

Kakashi's forehead protector "pulled down over the left eye" still does not show (the random
hair covers it); random hair, beards, ages and Costume-only jewellery are the person under the
costume, by design. Zangief's scars read as a rash in one seed.

## 1.5.5 — an audit, four over-draws fixed, and a committed sweep gate

The maintainer flagged one symptom ("vitiligo pops too much") during a full-repo audit; the
same technique — a 5,000-seed-per-gender sweep of `generate_character(seed, gender, {})`,
flattened and counted per field value — found three more. All four share a cause: a value
that reads as visually loud, or survives almost every outfit, had the SAME flat weight (1) as
its ordinary peers.

- **`skin_details: "vitiligo patches"`** — 4.1–4.3% of ALL characters (flat weight, same as
  `"mole above lip"`), as common as an everyday mark despite being a far more distinctive
  trait. Weighted to 0.3, matching the existing scar weights in the same field. ~1.3% after.
- **`eye_color`: amber / honey / golden brown** — ~24% combined (flat weight 1 each over 23
  values), as common as dark + medium brown together. A "warm gold" look that visually reads
  as one family despite being three separate pool entries. Weighted to 0.3 / 0.5 / 0.6. ~12–14%
  after. Applies through `_bias_eye_color`'s ethnicity-conditional narrowing too, since
  `_weighted_choice` / `_repick` weigh whatever pool they are handed, not just the unconditional
  draw.
- **`hair_style: "wet look"` on a buzz cut** — 34% of buzzed women, 20% of buzzed men. Declined
  at 1.5.1 as a partial cull (excluding it alone would have dumped the old 9-variant
  `loose_natural` family's weight onto "natural and unstyled"). Un-blocked by splitting
  `loose_natural` into `loose_wet` (just "wet look") and `loose_natural` (just "natural and
  unstyled") — each keeps the pre-split per-variant rate exactly (280/2 = 140 either way) — so
  the exclusion now drops a whole family instead of a partial one. 0% after; see
  [[identity-forge-family-weight-rule]].
- **`tattoo_placement`: hand + neck** — ~55–60% of tattooed characters (both survive almost
  every outfit per `_visible_tattoo_placements`'s coverage gate, so a flat draw concentrates on
  them). Weighted to 0.25 each. ~35% after.

Reviewed and left alone: shot_type's three from-behind values (~11% of prompts) and indoor
lighting's studio-rig values (bokeh, lantern light, spotlights — drawing at the same rate as
practical light, as designed). Neither was a maintainer complaint, and the sweep found nothing
disproportionate about either once measured.

**`scripts/sweep_marginals.py`** is new: the AGENTS.md coherence checklist has always asked for
"a before/after sweep of every field's marginals" before shipping a new value, phrase or rule,
but every session wrote its own throwaway version — including the one that found the bugs
above. `--write` commits `tests/fixtures/marginals_baseline.json`
({gender: {field: {value: count}}} over 4,000 seeds/gender); `--check` re-sweeps and fails if
any value's share moved past a binomial-tolerance z-score (catches a new/removed value too,
since a missing baseline entry floors at a near-zero prior); `--report` prints 2x-mean outliers
for a by-eye scan. Both `--write` and `--check` refuse to run against a local
`user_options.json` (same class of trap `generate_js_data.py` documents — the baseline is
`{value: count}`, so a private addition's value string would be swept straight into a committed
file). Wired into CI after the gallery `--check` step, ~30s.

**Vault hardening**, all from reading `nodes/identity_forge_vault_save.py` /
`identity_forge_vault_load.py` end to end rather than from a specific bug report:

- `save_character`'s overwrite used to `shutil.rmtree` the old entry BEFORE writing the new
  one, so a write failure partway through (a locked preview file, a full disk) silently lost
  the old save. Now builds the new entry in a scratch dir outside `vault_root` (never listed —
  `list_characters` only scans `vault_root` itself), then swaps it in by rename, with the old
  entry only ever touched after every new file has written successfully.
- `save_character` now refuses a blank (`""` or literal `"{}"`) `character_json` instead of
  silently writing `"{}"` over a good existing save — a disconnected or momentarily-empty
  upstream wire used to be able to wipe a saved character.
- `IdentityForgeVaultLoad` gained a `fingerprint_inputs` override: the selected entry's
  `character.json` mtime + size now folds into the node's cache key, so an Overwrite,
  rename or delete that leaves the `character` widget unchanged still invalidates ComfyUI's
  cache. Before this, recalling the same name twice after an Overwrite could serve the OLD
  character from cache.
- `sanitize_name` now suffixes a Windows-reserved device name (`NUL`, `CON`, `COM1`, …,
  regardless of case or any extension that follows) — confirmed on a Windows dev machine that a
  save named `NUL` would otherwise target the null device, not an ordinary folder.
- Several crash-on-malformed-entry fixes, all the same shape (an access that assumed a dict
  sat outside the try/except that would have caught it): `_source_label` on a non-dict
  top-level `_meta`; `_entry_info` on a non-dict `meta.json` (this one took down the WHOLE
  `/identity_forge/vault/characters` listing, not just the malformed entry); `load_character`'s
  unwrapped `character.json` read. Also: `delete_characters` now checks `_is_entry` instead of
  `is_dir()` (a decoy directory that happened to sanitize to a requested name could be deleted);
  the HTTP delete route now type-checks `names` (an unchecked string iterated character by
  character); the rename route now also catches `OSError`, not just `ValueError`.
- `js/identity_forge_vault.js`'s Manage Vault modal dereferenced `null` when the vault API was
  unreachable (a separate code path from the node's own combo widget, which already degraded
  gracefully) — now shows "Vault unavailable" instead of leaving the grid silently empty.

**Smaller fixes:** `data/user_options.py`'s `covers_face` flag used `bool(...)`, so the STRING
`"false"` coerced to `True` and hid the face on a character that asked not to — now `is True`,
matching the other advanced flags in the same function. `tests/__init__.py` now purges any
`comfy_api*` entries from `sys.modules` before inserting the stub path (closes the local-only,
CI-harmless false-alarm this file has documented since the 1.1.0 investigation).
`OUTERWEAR_SEASONS`'s `dict.fromkeys()` now iterates `sorted()` frozensets, so the
`CONSTRAINT_RULES` built from it stop depending on `PYTHONHASHSEED` (latent, not currently
reachable — only one `outerwear` value is ever active and it is never re-picked mid-loop, but a
future rule that re-picks a deferred field through this list would have seen a different legal
set from one process to the next).

**Docs:** `docs/history.md` split out of `docs/architecture.md` (this file) — the 1.5.0–1.5.4
sections had grown to about half that file's length. `AGENTS.md`'s release list and known-gaps
section trimmed to match its own long-standing "one line, no paragraphs" rule. `SECURITY.md`'s
"no network calls" corrected (the opt-in gallery-picker thumbnails are the one exception) and a
note added about `--enable-cors-header` exposing the vault's mutating routes to cross-origin
requests. `README.md`: the Stylebook pairing section said `prose`, the actual output is named
`prompt_text`; a note that a seed reproduces a character only within one installed version (a
release can change pools/weights/rules), and that Vault Save/Load is how to keep a specific
character across updates.

## 1.6.0 — content only: field values, the outfit corpus and new archetypes

A review mined third-party wildcard packs (DGirls, TheLook, a hairstyle list, an expression
list, a nested natural-language pack) for gaps. Most of what they offer already ships: the
locations include the landmarks, the hairstyle lists are mostly length x texture x colour (which
the engine composes from separate fields), and much of the rest is glamour or NSFW. What was a
real gap shipped; the engine and UX findings from the same review are the 1.7.0 backlog in
`docs/suggested-additions.md`. Shares below are from 2,000 seeds per gender.

**Bias rules applied to every addition.** New values carry the same weight for every
presentation (no `male_weights` on emotions or gestures). New hair colours join existing
families, so `_bias_hair_color` weights them by ethnicity automatically; `burgundy` is a dye and
joined `vivid`, so it draws only under Full spectrum or a lock. New braids joined `braid_short`
and inherit `_AFRO_BRAIDS` and the texture gates. New archetypes lock no `skin_tone`, and the
skin locks on `Korean Hanbok`, `Chinese Qipao` and `Vietnamese Ao Dai` were removed: in Full
preset they pinned the palest tones of the ethnicity's band (Ao Dai's `fair` sat outside it), and
unlocked, `_bias_skin_tone` draws the band's whole range. Essentials (the default) already drops
ethnicity and skin, so a cultural look goes on anyone there.

**Weather is a `lighting` family, not a field or a location variant.** Lighting already owned
hour, weather and light, and a separate field would need a widget, the JS legacy repair, and a
rule against every sunny lighting value. Weather-in-location multiplies places x weather and
dilutes each place. Two new families: `weather` (light rain, a fine drizzle, low fog) and
`snowfall`. They are outdoor-only, rain and fog skip arid places and the two sun-named places,
snow joins `_WINTER_LIGHTING` (so it forces winter, and a locked snow with a random season
resolves to winter) and stays off `_NO_SNOW_PLACES`, and all four exclude sunglasses. `weather`
is priced at three quarters of the window/artificial rate because the full rate put weather on
about 12% of outdoor renders; it now lands on 9–11%, snow on well under 1%.

**Expression.** A new `troubled` family (teary-eyed, frowning, worried, anxious, heartbroken):
the heavy mood is about 22% of renders but had three faces to wear it. It denies the positive,
calm and bold moods, its faces are closed-mouth, and it lands on about 7–8% of both genders.
`playful` gained winking, pouting and deadpan; `reactive` gained wide-eyed with shock, startled,
bewildered and flustered (both Mode A, family share unchanged). Two values were renamed before
shipping because the prose templates read them badly: `deadpan stare` became `deadpan` ("Her
expression is deadpan") and `hands clasped behind the head` became `clasping both hands behind
the head` ("He is clasping ...").

**Pose.** Weights rescaled x2 so the grown families divide evenly (no change to relative
shares). New: `gesture_social` (peace sign, thumbs up, waving, finger heart), priced below the
gesture rate and about 1.5% of renders, excluded by sad faces, heavy and enigmatic moods and an
extreme close-up. "Lost in thought" and "daydreaming" no longer draw "looking directly into the
camera" (the cheap part of the gaze idea; the field itself is deferred). Floor poses gained
seiza and side-saddle; side-saddle is trimmed from masculine presentation.

**Hair.** `faux hawk` grows `barbered_short` in place; `mohawk` is its own family at a quarter
of the everyday rate (about 0.6%), so the formal-dress and age-55+ gates drop it whole.
`hair_highlights` gained babylights, grown-out roots and a skunk stripe, and its first
`weights` entry holds the stripe to about 1.4% of women and 0.1% of men.

**Outfits.** The corpus gained entries filling the thinnest cells first (cocktail, evening,
business-formal and bohemian unisex; edgy and bohemian menswear), plus the shapes the corpus
had none of: ruffles, puff sleeves, Bardot and square necks, a cowl-neck slip, a corset top with
jeans, a bow-neck blouse. Pyjamas are `loungewear`, which is already limited to homes, hotel
suites, a hospital room and an airplane aisle; onesies and kigurumi were skipped as costume.

**Archetypes.** Metalhead; Wedding Groom (with four alternate gowns for Bridal Portrait,
append-only so existing seeds keep the original); Lehenga & Sherwani (the
sherwani half of the 1.5.0 "Saree + Sherwani" request); RCMP Mountie; Royal Guard; Evzone Guard (male, like
the real guard); Yukata (summer-locked, distinct from Geisha); Hanfu (distinct
from the qipao); Kebaya; Muay Thai Fighter (age and a standing pose locked, since both
survive Essentials); Dressage Rider; Fly-Fishing Angler; Highwayman. Metal slots were fixed to
gold or silver where the garment is only ever made in those (zari thread, a topknot crown).
Garment looks are named for the garment (Yukata, not Japanese Yukata): Essentials, the
default, puts the look on anyone, and the picker still finds them by ethnicity. Shipped names
keep their prefix, since nothing maps a renamed archetype for saved workflows.

**Declined:** see `docs/suggested-additions.md` → "Field options — declined (1.6.0)".

## 1.7.0 — engine and UX fixes from the 1.6.0 review

Five fixes the 1.6.0 review queued. None of them moves a draw, so a seed resolves the same
values as on 1.6.0; the prose wording changes where noted.

**"Roll + lock all" locks one engine roll.** The button used to pick each dropdown uniformly
in JS. A lock beats a guard, so the engine kept every pick, clashes included: over 50 such
rolls the engine logged 799 lock conflicts ("waist length" hair locked beside a quiff). The
button now posts the node's widgets and a fresh seed to `POST /identity_forge/roll`, which runs
the node's own path (`run_identity_forge`, factored out of `execute`) and returns every resolved
field. Each `Random` field locks to that value, and a field the run left absent locks to `None`.
The same 50 rolls log one conflict, and a test pins that re-running a locked roll reproduces it
field for field. The route is read-only and shares the vault routes' JSON content-type check.
Without it (an older server) the button falls back to the uniform pick and warns in the console.

**A framing that crops the feet no longer names the shoes.** Extreme close-up through cowboy
shot (`_FEET_OUT_OF_FRAME_SHOTS`) drop the footwear clause from the prose; full-body framings
keep it. The JSON keeps `footwear` in its `outfit_description`, because a Turnaround or Vault
replay reads the shoes from there and may re-frame to full body. Turnaround's composed shot
("medium shot from waist up, side profile") matches on its distance half. Footwear the user
locked on the widget is still voiced; a wired lock is not, because a Vault Load replay wires
every field back in (and hands the outfit back as a costume, whose path pops `footwear`), and
a test pins that a same-shot replay reproduces the trimmed prose. Measured: from about 14% of
tight framings to none.

**Hair reads as prose.** Every noun style now gets a connector, as the gathered styles already
had since 1.5.3: "worn in a fade", "worn in a French braid", "with curtain bangs", "with a wet
look". Styles that are already predicates ("worn down", "slicked back") keep their words, and a
free-text style outside the families is voiced as written. The two noun lengths go last behind
an article ("a sleek straight dark brown chin length bob"). Before, about 58% of hair sentences
ended in a bare noun ("hair is very short loosely curled jet black, fade"); now none do.

**A footwear or legwear modifier reaches a generated outfit.** The composed `outfit_description`
voices those values verbatim, but `_apply_modifiers` decorated only the field, so the prose
showed the plain shoes. The decorated value now replaces its last whole-phrase occurrence in the
composed outfit. Colour and pattern are rewritten when composed, so they are left as a backlog
item. The Modifier node's help example used group keys (`Makeup`, `Setting & Shot`) that
decorate every field in the group, staging fields included ("galaxy-glitter smiling"); it now
shows field keys and says what a group key does.

**`generate_character` is keyword-only from `widget_locked`.** It was documented so, but had
no `*`, and `execute` passes the parameters before it positionally: one inserted mid-signature
would silently shift every argument after it.

## 1.8.0 — facets read flags, ethnicity locks only in Full, `subject_text`, and a reachability gate

**Picker trait facets read structured flags, not prose.** The Tiny / Giant / Masked / Mascot /
Non-human / Beast facets matched words in the costume, so Poison Ivy ("tiny leaves") showed as
Tiny and a green-skinned human as Non-human. `scripts/generate_js_data.py` now emits a `traits`
list per cosplayer, computed from the same data the backend's `_SPECIAL_SCOPES` predicates read
(`size_scale`, `covers_face`, `covers_body`, `mask`, `body_plan`, the body-paint marker).
`RosterTraitsMatchBackendScopes` compares the committed roster's traits with those predicates, so
the picker and the Random scope cannot disagree. Facets apply to cosplayers only; archetypes and
creatures carry no traits.

**Ethnicity and skin tone lock only in Full character / Full preset.** A signature `skin_tone`
and costume prose that named a natural skin tone ("over fair skin") locked both under Essentials,
which promises a Costume-only lock. They moved to `physique` (Full only) or out of the prose;
Essentials archetypes no longer keep `skin_tone` from the Body group. Stylized or supernatural
pallors (Kratos, Dream of the Endless, a Ferengi and similar) stay in the costume and are listed,
each with its reason, in `_STYLIZED_PALLOR_OK` in `tests/test_engine.py`. The regex sweep over
costume prose is the test that keeps new entries honest.

**`subject_text` output.** A new last output: the person and their outfit, with no pose, smile or
scene, so it can feed a prompt that has its own scene. The prose output is byte-identical with
and without it (200 seeds pinned). Shoes stay on close-ups, unlike the prose; the cosplay label
stays.

**Colour and pattern modifiers reach a generated outfit.** `_compose_outfit_clause` records the
hue and pattern adjective it voiced; `_apply_modifiers` decorates that word, with the right
article ("an emerald" becomes "a faded emerald"). A group key still decorates as before.

**Roster.** New cosplayers: Megamind, Alita with a Motorball alternate, Sesshomaru, Raya,
Barbie with the pink cowboy and 1959 swimsuit looks, Minion, and Lord Fanny and Ragged Robin
(The Invisibles, a new franchise in the DC category; Ragged Robin's Volume 2 leather look is
an alternate). Effie Trinket was rewritten rather than duplicated: the Reaping look is the
primary and the Catching Fire liquid-gold look the alternate; the unverified grey Mockingjay
alternate was dropped. "Julia Carpenter" and "Spider-Woman (Julia Carpenter)" were one
character listed twice, so they are now one entry with the classic suit as an alternate
(a saved workflow naming "Julia Carpenter" falls back to a random pick). Three archetypes
(American Football Player, Scuba Diver, Thai Classical Dancer) and one creature
(stegosaurus). Canon was written from knowledge plus the maintainer's hooks, not from reference
images. Anxiety was declined (see `docs/suggested-additions.md`).
The football archetype is gated to the two park locations because no stadium location exists;
adding one is a field-value change and was left out.

**Reachability.** Every value in a field pool that no gender draws under default widgets is now
listed by `python scripts/sweep_marginals.py --unreachable` and must match
`tests/fixtures/unreachable_by_design.json`, each with a reason: the control widgets, the vivid
hair colours (Natural scope), `bleached` eyebrows (Full spectrum), the four studio backdrops
(Studio setting), `thin headband` (removed for men in 1.5.0) and `behind one ear` (lock-only
since 1.5.1). `test_sweep_marginals` fails on a new accidental gate and on a stale exception.
A value only one gender draws is a gendered coherence filter, so it is not listed.

**Coherence checklist for this release.** Items 1-6 were run for each new value, phrase and
entry. Hidden items: the football helmet is held, the dive mask is pushed up on the forehead and
the fins are on the feet (full-body framing only). Masculine defaults: the wetsuit and the pads
read for either gender, so no single-gender costume ships without variants. Gating: the sweep
baseline did not move (`--check` clean at 4,000 seeds per gender), and `ethnicity` and
`skin_tone` stay flat across genders in `--report`. The Random cosplayer pick stays uniform; the
roster only grew.

**Saved widget order readable without a browser.** ComfyUI writes `widgets_values` positionally,
one entry per `node.widgets` item, buttons included. `IdentityForge` and `IdentityForgeCreature`
re-sort their widgets under headers and `IdentityForgeCosplayer` splices `franchise_filter` in
after `character`, so a headless tool mapped the array onto the wrong inputs. Each now saves the
schema widgets only, marks the save `properties.if_widget_order = "schema"`, and expands a marked
save back into display order on load; unmarked (pre-1.8.0) saves take the legacy path unchanged.
Read in the installed frontend bundle rather than assumed: a widget added with
`{serialize: false}` carries it in `options` only, so it still takes a positional slot, and
restoration indexes `widgets_values` over every such widget. The jsdom suite pins serialize,
round trip, a pre-1.8.0 interleaved save, and a marked save one field short. **Not run live:**
the server loads a separate installed copy of the pack, so the Playwright check in both
renderers is left for the maintainer after pulling the branch there.

**CI.** `ci.yml` is callable, every job has a 30-minute cap, and a Windows leg runs the suite
with autocrlf off. `publish_action.yml` runs it first and `publish-node` needs it, with no new
write scope.

## 1.9.0 - independent-comics curation and maintenance

**Canon before supplied AI descriptions.** Mervyn Pumpkinhead uses the comic look in
[Todd Klein's published panel](https://kleinletters.com/LetteringImages/MervP.jpg):
orange carved pumpkin head, a thin scarecrow frame, white shirt, denim bib overalls,
green bow tie and work gloves. The optional broom is supported by
[Netflix's character reference](https://www.netflix.com/tudum/articles/the-sandman-merv-pumpkinhead-mark-hamill-clip).
He is human-scale, not a giant, and the pumpkin head and wooden body use the existing
head/body concealment flags. `Merv Pumpkinhead` is an alias, not a duplicate entry.

Prince Robot IV earns the Saga entry on the television head and cavalry uniform,
shown together on [Fiona Staples' Saga #12 cover](https://imagecomics.com/comics/releases/saga-12).
Its screen can show color bars; an extra held gun would misrepresent the character's
transforming hand, so none was invented. The worn military look and artificial head
remain separate for Unmask.

Crow's look follows [Nick Dragotta's original drawing](https://www.2dgalleries.com/art/crow-from-east-of-west-93778?lang=en)
and [Image's free East of West #1](https://imagecomics.com/read/east-of-west):
ink-black skin, extremely long white hair, an ivory marking across the eyes, a
layered pale collar and necklaces, pale arm bands, white loin panels and boots.
The supplied black face wrap and striped tactical bodysuit were not supported by
that artwork. Her optional props are paired short knives; no permanent magic aura
was invented. She files under `East of West`, separate from Eric Draven's `The Crow`.

Bloodshot uses [Barry Windsor-Smith's classic omnibus cover](https://valiantentertainment.com/comics/bloodshot/bloodshot-classic-omnibus-vol-1-hc/):
paper-white skin, red eyes, short black hair with a white temple streak, an open
shell-loaded dark vest, an exposed red chest disc, olive military trousers and
combat boots. Paired pistols are optional. The supplied exact height and weight
were not corroborated, so he retains normal human scale with a tall, muscular
build. For both Crow and Bloodshot, random human face and hair sentences washed
out their defining colors in the first samples. Their actual heads now use the
existing authored-head field (`mask` with `covers_face`), as other nonhuman heads
already do; this does not invent a worn face covering. Their body skin color also
stays explicit in the costume text.
The final samples kept Bloodshot's shell loops and white temple streak, and
Crow's white eye-mask pattern after explicit painted-makeup wording.

**Savage Dragon.** The [official profile](https://wiki.savagedragon.com/profiles/characters/Dragon/)
lists green eyes, a bald head and a disproportionately massive upper body. It gives
5'10" without the fin and 6'6" to its tip, so the old `very tall` physique was wrong
and a giant tier would be wrong too. The fin leads the anatomy sentence; the head is
authored separately to suppress random human facial traits, and `bald: True` also
suppresses any random hair. The white tank top, jeans and utility belt follow the
official art. No generic weapon or healing aura was added. The entry now files under
`Savage Dragon`, rather than the publisher-level `Image` bucket.

**Other silhouettes were gated by rendering.** Morris Dancer uses a coherent
[EFDSS Cotswold kit](https://www.efdss.org/learning/resources/beginners-guides/34-english-folk-costume/2462-efdss-section-3-cotswold-morris):
white shirt and trousers, crossed colored baldrics, rosettes, a floral straw hat,
shin bell pads and handkerchiefs. The review image preserved those features and
stays distinct from Court Jester's motley. A barreleye candidate had new anatomy
on paper, but its render lost the transparent dome and put ordinary eyes on the
outside of the fish head. It was removed before review; the remaining case and
render gate live in `docs/suggested-additions.md`. The Corinthian also stays a
candidate until exposed tooth-lined eye sockets render correctly; a suit and
sunglasses alone do not earn an entry. Existing Sandman characters were not
duplicated to fill out the cast.

**Gallery manifests have one owner.** Removed the stale deployment snapshots from
`main` for every gallery and ignored their paths. The publisher already rebuilds each
manifest from the staged images on `gh-pages`; it never copied these snapshots, and
the picker already fetched the live site. Local preview instructions are in
[gallery/README.md](../gallery/README.md). `gallery/render_manifest.json` remains the
tracked render-hash gate. Exercising each real manifest generator against a temporary
images directory proved the deleted snapshots are unnecessary.

**Pyright contracts.** `generate_character` has overloads for its default pair,
`with_subject=True` triple, and a dynamic boolean. The runtime parameters and engine
body are unchanged. Parsed presets and archetype templates now admit their existing
nested metadata and list alternatives in their annotations. Tests narrow optional
values before indexing or membership checks; diagnostics are fixed at their source,
without diagnostic suppression. The Random character snapshot is refreshed for the
curated roster; the field-marginals baseline remains unchanged.

**Validation.** The full dependency-free Python suite passed (the image test that
requires Pillow was skipped by that interpreter). The frontend suite, Ruff and
focused Pyright check passed. Reference docs, JS data, frontend fixtures, release
stamps and gallery hashes are current. The field-marginals baseline and reachability
gate passed, as did the public-safety and maintainer documentation checks. Review
renders were published to the galleries at merge.

## 1.10.0 - engine and tooling: expression sheets, a free-text prop, and a publish gate

Random characters do not move: `sweep_marginals.py --check` reports no drift against the
4000-seed baseline. Four cosplay entries do: the garment-regex fix below changes their pose
pool (Bartok, Lola Bunny, Tellarite and Tasmanian Devil, each "a coat of" fur or hair).
Found by diffing `resolve_prose` for every gallery entry against the previous release;
`render_gallery.py --check` cannot see it, because `entry_hash` covers the entry's data,
not the engine's prose. Hashing the resolved prose instead would catch an engine change
too, but it marks every record stale, so it waits for the 2.0.0 re-render.

**Those four re-renders exposed bad entries, repaired here.** Each had its defining
anatomy in the costume text, which a t2i model reads as a person in clothes:

- Bartok drew a man in a shirt holding a small bat. A foot-tall upright bat nobody can be
  inside is the feral case (architecture.md -> "Animal characters split four ways"), so
  it is now `body_plan: "feral"`, tiny, with its own upright poses.
- Lola Bunny drew a human face in a blonde wig with no ears; Tasmanian Devil drew a
  man's bare face over a shaggy suit. Both now follow their Looney Tunes siblings Bugs
  and Daffy: the head, ears and jaw live in `mask` with `covers_face` + `covers_body`.
- Tellarite drew a plain man in a tweed overcoat: the snout was lost and "a shaggy coat
  of thick facial and body hair" drew a garment. Four rewordings failed (an authored
  head; head plus `covers_body`; the canonical porcine description; a beardless boar
  head): each drew a human or a generic ridged alien, never the snout and tusks. The
  entry keeps its 1.9.0 text and tile, and the attempts are logged in
  `docs/suggested-additions.md` for 1.11.0.

**Expression Sheet node.** The backlog asked for a re-run like Turnaround that "releases"
`smile_type` and `mood` per view. Releasing would need a seed per view and could land two
views on the same face, so each view instead pins a curated (expression, mood, smile_type)
triple. Tests check every triple's values are still live options and that no triple pairs
values a live rule excludes (a lock beats a rule, so the engine would otherwise voice a
contradiction). A `covers_face` character has no visible expression and emits one view.
The node reuses the Turnaround's replay helpers rather than copying them.

**Free-text `held_item`.** It lives on the Modifier node as an optional box, so the main
node's schema is unchanged. It is emitted as an ordinary `held_item` lock, which means the
existing "holding ..." voicing and the hands-occupied pose gate already apply; downstream
wins in `merge_preset_documents`, so it replaces an upstream Cosplayer prop. The input is
appended after `upstream`, keeping saved workflows' `widgets_values` order.

**Legwear in a tight shot.** The 1.7.0 rule drops the shoes from the prose when the framing
crops the feet. Legwear now follows for the framings that also crop the legs; the cowboy
shot is the one feet-cropping framing that still shows the thighs, so it keeps them. Prose
only, no draw, the JSON keeps the value, and a widget lock still voices it.

**The pockets gap was mostly stale.** AGENTS.md listed `_POCKETED_RE` as an allowlist that
lets a pocketless costume draw a pockets gesture. Measured over every cosplay entry
(8,340 renders), 47 drew a pockets gesture and all but one were legitimate. The one bug was
a body, not a garment: Bartok's "coat of downy white fur" matched `coat`. In the roster
"a coat of ..." is always fur, feathers or paint and "a suit of ..." is armour, so the
collar, cuff and pocket regexes now refuse a garment word followed by "of". The gap is
removed from the known-gaps list.

**Typing overloads kept, guarded.** A review suggested dropping the three
`generate_character` overloads. Removing them broke pyright at `execute`, which unpacks the
triple. They stay, and a test now compares each overload's parameters, annotations, keyword-
only arguments and defaults with the implementation by `ast` (CI runs Python 3.10, which
cannot introspect overloads), so a signature change that skips the stubs fails.

**Gallery publish gate.** The render loop now records `"published": false` for a new
image and flips it to `true` only after `publish_kind` succeeds; `--check` fails on a record
still marked unpublished. A missing key counts as published, so earlier records pass.
`--publish-pending` publishes those images without re-rendering. The six 1.9.0 images
thought to be unpublished were already on `gh-pages`; the mismatch was a git quotepath
artifact on "Dia de los Muertos".

## 1.11.0 - roster release: new cosplayers, retro archetypes, a drive-in, and four declines

Random characters move through one change only: a new location value, `the parking lot of
a retro drive-in diner with classic cars`, joins the `urban_outdoor` family. Family weights
are frozen, so the family's share is unchanged, and the marginals sweep shows no other share
moving (`sweep_marginals.py --check` reported only the new value, at about 0.6%, before
`--write`). Per seed the move is wider: every seed that draws the family re-picks within a
longer list, so it can land on a different street place, and its outfit, lighting and pose
then re-resolve to fit. A main-vs-branch diff of 1500 seeds per gender changed 225 of 4500
characters (5%), every one of them with a moved location; 17 landed on the drive-in. A location
cannot be lock-only: the validator requires the families to partition the options with
positive weights, and the engine draws any leftover value. The value is also in
`OUTDOOR_LOCATIONS`, the neon-signage venues and the floor-free places (an asphalt lot
takes no floor pose).

**New roster, each render-gated.** Cosplay: Miles Morales, Spider-Punk, Sylvie, Doc
Brown (the 1985 radiation suit), Elle Woods, Vecna (reopened on the mascot-suit route: a
full prosthetic body), Enid Sinclair, Messmer the Impaler, Laios Touden, Himmel, Jin
Sakai, Charlie Morningstar, Angel Dust, and Birdie the Early Bird (the backlog row closed:
the aviator cap, pigtails and flight suit are what the other bird mascots lack).
Archetypes: 1970s Fast-Food Crew, Carhop, Bellhop, Mail Carrier, Roller Derby,
Majorette, Mountaineer, Zoot Suit, Lounge Singer, 1950s Gas Station Attendant and Rodeo
Rider. Creatures: frilled lizard, quetzalcoatl, leafy sea dragon and giant isopod.

**Gallery framing pins.** `render_gallery.py` gained `_GALLERY_SHOT`, alongside the
gender and pose pins: a sample whose defining feature sits below mid-thigh must not draw a
cowboy shot. Carhop (roller skates, pinned female) and Zoot Suit (the knee-length drape)
use it. A test checks every pin names a real archetype and an allowed gallery framing.

**Carhop.** The first tile drew the male variant in a cowboy shot, so the skates never
showed. A pastel dress alone read drab, so the women's `outfit_description` is now a
seed-picked list: a bright `{team_color}` dress with white trim and apron, or a
`{pastel}`-and-white candy stripe. The location moved from an indoor diner to the new
drive-in lot, under golden-hour or neon light.

**Repairs.** Lola Bunny's costume names fur on the arms and legs and "furry tan rabbit
paws for hands"; with fur on the limbs alone, the render still drew bare human hands. The costume's "covering her bare
arms" became "the bare arms": costume text stays pronoun-free so crossplay reads
correctly (`CostumePronounTests`). Tellarite ships the canon text (a full latex
prosthetic head with snout, tusks and beard, on the mascot route) at the maintainer's
call. It still renders a ridged brow and a beard with no snout, no worse than the 1.9.0
text, and it drops the "shaggy coat of hair" that drew an overcoat. The snout stays open
in `docs/suggested-additions.md`.

**Declined on the render bar** (one rewording each, reasons in
`docs/suggested-additions.md`): The Corinthian (the eye-socket mouths never drew),
Feyd-Rautha (the chalk-white hairless head never held), the women's pachuca variant of
Zoot Suit (a cropped vest twice; the archetype ships men's only), the barreleye (the
transparent dome never drew), and the vampire squid (the webbed cloak never showed; a red
squid already ships through `squid`'s palette). Verso, Rockabilly and the thorny devil
were declined before rendering as near-duplicates of shipped entries.

**Render-script gotcha.** A render can fail with `OSError: [Errno 22] Invalid argument`
on the output PNG when that file is open in a viewer. Move the old image aside before
re-rendering an entry someone may be looking at.

## 2.0.0 - the seed epoch: every seed-moving change at once

**Seeds break in this release, on purpose.** A given seed resolves to a different person
in 2.0.0 than in 1.11.0, for every gender. Every
change that had to move seeds was held back into this one release so the break happens
once. Over 4000 seeds per gender against 1.11.0, every seed changed at least one field
(gaze on all of them, by construction; pose, outfit and age on most). The per-item numbers
below are each step diffed against the step before it, measured with the same 4000 seeds.

**`gaze`, a new widget.** The `looking` family of `pose` (seven values) moved into its own
field, appended last in the schema and drawn last with `pose` (see architecture.md -> "pose
and gaze draw last"). A character can now stand one way and look another, and the gaze is
gated: a view from behind turns the head back over the shoulder, a selfie and a social
gesture look at the lens, walking toward the camera never glances back, lost-in-thought
never stares into the lens, and warm or intense expressions do not look down. Step diff:
4000/4000 seeds per gender changed (gaze on all; pose on 7742 of 8000, because `pose` now
draws after the outfit; outfit on 7061, because pose no longer consumes a draw mid-loop).
Shares over 1000 seeds per gender: looking into the camera 31.1%, off past the camera
21.1%, tilting the head 14.9%, lifting the chin 12.0%, over one shoulder 11.7%, glancing
back 7.2%, looking down thoughtfully 1.9% (the turn-back share is mostly forced by
from-behind framings). First weights gave 23% turn-back gazes; the two were lowered.
0 live-rule violations for pose or gaze. A save that locked a `looking` pose migrates to a
gaze lock. The Expression Sheet gained a `gaze` input; a Turnaround that pins the stance
states no gaze.

**`pose` is deferred, and `_repair_pose` is retired.** The 0.92.0 repair existed only
because moving the pose draw would move seeds; in the epoch release the clean fix is
allowed. Pose now draws after the generated outfit, so the pocket/collar gesture gate reads
the real garment, and its rules are live (the from-behind pose rule was rewritten as an
allowlist of back-readable poses).

**Women's hair length and the oldest ages.** The three shortest women's lengths were
weighted to 0.4 (9.7% of women over 4000 seeds, down from 22.1%); `75` and `80` joined `age`,
weighted so 60+ holds near 16% (first tuning gave 14.4%; retuned to 16.1%). Step diff:
3995/4000 female and 3898/4000 male seeds changed (a new age option shifts the weighted
index for every seed).

**Studio lighting needs a studio.** A portrait rig (`studio_shape`) no longer lights an
everyday interior; it stays legal in a studio, outdoors, and in the listed interiors that
own one (`_STUDIO_LIT_INTERIORS`). The first cut gated the whole studio family and caused
48 archetype lock clashes, so the family was split: `studio_shape` (the rigs) is gated,
`studio_mood` (low-key, colour gels and similar) is not. Indoor rig lighting fell from
32.6% to 1.7% of indoor renders; mood lighting rose from 14.4% to 20.7%. Step diff: about
1936/4000 female and 1882/4000 male seeds changed.

**Per-garment variation slots.** Seven corpus phrases in the thinnest style x gender cells
carry `{slot}` words (knit weight, chino cut, skirt length, tee fit, work canvas), filled
from their own seed stream so a slot moves no other draw; season and age gates apply per
value, and a leg-cropping framing drops the skirt length from the prose. Two slot values
were changed before shipping so every value answers every garment guard the same way
(`ribbed` -> `rib-knit`, `moleskin` -> `twill`); validate_data.py now enforces that. Step
diff: 59/4000 female and 115/4000 male seeds changed a field (the outfit text, plus the
gates that read it: legwear, tattoo placement, pose, gaze, pattern), 47 female seeds
changed prose only (the length trim).

**Turnaround back views (`costume_back`).** The first known gap from 1.x: a back view drew
the chest emblem. Entries may now carry an opt-in `costume_back`, swapped in for back and
rear-three-quarter views. The first entries are Superman, Batman, Spider-Man, The Flash,
Captain America and Wonder Woman; verified that the back views swap the text for all six in
both Costume only and Full character, and every other view is unchanged.

**Prose-only items.** An eponymous entry no longer reads "Name (Name)" (93 entries, e.g.
Sailor Moon, Mulan, Bayonetta). A noun expression takes an article ("her expression is a
bright smile"); 16.6% of random characters draw one.

**The gallery hash covers resolved prose.** `entry_hash` now hashes what the entry renders
from rather than the entry dict, so an engine change marks its images stale (it could not
before; see architecture.md -> "The gallery render pipeline"). Its first run marked every
entry stale, because every entry's prose moved with the seeds.

**No full gallery re-render (maintainer decision).** The plan was to re-render the whole
roster once. It was dropped: no entry's own text changed, only the random person and scene
around it plus a gaze clause, the same incidental drift 0.90.0 and 0.97.0 accepted, and
`costume_back` only reaches Turnaround back views, which the gallery never renders. Three
samples were rendered and published (Superman, Carhop, owlbear); every other record was
accepted as-is with the new `render_gallery.py --rehash`, which moves only the recorded
hash. From here the prose hash flags any entry whose text changes.

## 2.1.0 - droids render as droids, a lead noun for non-human faces, Orion, a picker gender filter

**Random characters are unchanged.** Every change is a roster entry's own text, a new
roster entry, or the picker UI. Two knock-ons for the Cosplayer node's random picks: the
three droids and Pac-Man leave the `Masked` scope and the "People only" `random_pool` for `Beast /
non-humanoid`, and the new entries grow the candidate list, so a fixed seed under any
`Random - ...` choice can now pick a different character (as at every roster release).

**R2-D2, BB-8 and Gonk Droid moved to `body_plan: "feral"`.** The maintainer saw a man
posing beside R2-D2 in the gallery. The published BB-8 tile showed the same thing, and Gonk
showed a man's head out of a grey box. All three were suit entries whose prompt led "a short
man with a stocky build ... He wears a ... droid body": a famous name makes the model draw the
machine as an object, and the sentence then adds a person next to it. As feral entries
("R2-D2 (Star Wars), a three-legged astromech droid, ...") all three rendered as the droid
alone on the first seed. Chopper and Lumiere stay suit entries: both rendered correctly
because their long descriptions win, and neither tile is wrong. The feral route was written
for animals, so this opens it to non-humanoid machines with a cosplay-only
`creature_class: "Machines"`; see architecture.md -> "Writing a feral entry". The Claptrap
and Wrecking Ball declines rested on the old "a machine is not a beast" reading, and are
marked lapsed in suggested-additions.md.

The look level was considered as the switch ("Costume only" = a person in an R2-D2 costume,
"Full character" = R2-D2 itself) and not built: the person-in-costume reading is exactly the
render that failed.

**Blue Beetle (Ted Kord) rewritten.** The entry said black cowl, black gloves and boots and
"large round black goggles", and rendered a black hood with black swim goggles. Canon
(Wikipedia plus figure references) is a light-blue suit with dark navy gloves, trunks, boots and
cowl, a dark beetle shape across the chest and shoulders, and yellow goggles. A maintainer-
supplied description added white lenses and antenna lines on the cowl; no source backed either,
so neither was used. The first render drew the right suit on a heavy 55-year-old; one
`--reroll` gave the published tile.

**More machines and enchanted objects.** Claptrap, WALL-E, Dalek, Johnny 5, Codsworth and
Mrs. Potts ship on the feral route, and Cogsworth on the suit route beside Lumiere (arms and
legs where a person's are). Every one rendered as the machine or object alone on its first
seed, with no person in frame. Wrecking Ball, BD-1, the Mouse Droid and K-9 were declined;
see suggested-additions.md.

**The sd-character-finder survey.** The catalogue (Danbooru, e621 and AnimaDex tags with a
popularity rank) was ranked against the roster. Its unmatched top is mostly large uniform or
gacha casts the backlog already closes, so the survivors ship: the first Touhou entries (Reimu
Hakurei, Marisa Kirisame, Sakuya Izayoi, Yukari Yakumo), Black Rock Shooter, Noriaki Kakyoin,
Mash Kyrielight, Edelgard (her Part II emperor look), Shantae, Catra (the 2018 reboot, its own
franchise beside the 1985 She-Ra) and Kasane Teto as worn looks; Toriel, Undyne, Doraemon,
Hello Kitty, Kuromi, Meta Knight, King Dedede, Monokuma and Tony Tony Chopper on the mascot
route (the last two with the Pikachu scale pin); Snoopy and Kyubey on the feral route. The
Hololive VTubers were left out at the maintainer's call; Domo-kun, the maintainer's own pick, joins on the mascot route. Two authoring notes: a body-colour
clause needs a material noun ("a coat of blue fur"), or the colour capture runs on to the
next comma and voices "a red skin"; Doraemon uses the `skin` key instead. A feral pose
sentence follows "He is", so it cannot say "its back".

**Unmask on a droid.** The question was whether "Unmask (show face)" should put a person
inside a droid. It already does for a suit entry (C-3PO, Lumiere, Cogsworth): a cosplayer
with the helmet off. It stays a no-op on a feral entry, because a human head on R2-D2's body
is the Gonk render this release removed. The mask tooltip now says so.

**Roster picker gender filter.** A Female / Male select beside the trait facet. Entries with no
single gender (creatures, "Any" archetypes) stay visible under both choices. Like the facet,
it survives closing the picker and resets on reload.

**The lead noun (`subject`).** The Tellarite repair from 1.11.0 stayed open because the
snout never rendered: the prompt led "a short man with a stocky build" and the mask
sentence that followed lost to it every time. A new optional `subject` key replaces
"man"/"woman" in that lead (architecture.md -> "The lead noun: `subject`"). With
"pig-headed humanoid alien" the Tellarite drew the snout and beard on the first seed. The
same test ran on every masked or mascot entry whose published tile showed a person, each
trial at the gallery seed beside the published tile:

- *Kept:* Kuiil, Unkar Plutt, Ithorian, Nien Nunb, Bothan, Kilowog, Larfleeze, Ponda Baba
  (with a walrus-led mask rewrite), Mynock, Krampus, Ainz, Spinal, Witch-King, Orko, Vivi,
  and the mascots that had drawn a person holding a plush: Pikachu, Jigglypuff, Gengar,
  SpongeBob, Mr. Krabs, Eeyore, Piglet, Sackboy, Kool-Aid Man, Mr. Peanut, Rosie the
  Robot, White Rabbit, Ultros and Voldo. Gardevoir ships with one from the start.
- *Moved to the feral route instead:* Pac-Man. With the noun it was still a person in a
  yellow suit; as the character itself ("a round yellow arcade character") it rendered as
  the arcade Pac-Man alone on both seeds. A cartoon version with arms, gloves and red shoes
  rendered as well; the arcade disc is the better-known look, and a feral entry has no
  alternates. A person-in-a-Pac-Man-suit option was not kept: that is the render that failed.
- *Kept, with a new mask:* the noun alone still drew a plain man for Red Skull and a
  human face for Moon Knight. Rewritten as "a full-head red latex Red Skull mask" and "a
  full-head white cloth mask wrapping his whole face", both rendered right on both seeds.
  Porco Rosso, as "a pig's head instead of a human head", gets the ears and snout on one
  seed of two; nothing tried did better.
- *Obscure aliens:* several Star Wars species are close to unknown to the model. They keep
  the noun and the most specific description sources support; that is where they land.

**One eye is a model limit.** Allen the Alien and Leela are cyclopes, and every render drew
two eyes. Tried, two seeds each: the noun ("one-eyed cyclops alien", "cyclops woman"); an
eye phrase saying "no other eyes"; a latex cyclops mask; a cyclops face prosthetic on Leela
(which also dropped her purple hair); a close-up framing. All failed. A bare prompt ("a
photo of a big orange cyclops alien with one huge eye in the middle of his face") drew one
eye on both seeds, so the model can do it, but the same prompt prefixed with "Cosplaying as
Allen the Alien (Invincible):", or lengthened to the gallery's detail, drew two again. Both
entries keep the cyclops noun and their best text; Leela's costume no longer lists "a single
large central eye" as something she wears.

**Two-colour eyes.** An `eyes` override is voiced as "She has <eyes>", so "one blue and one
yellow" read "one blue and one yellow eyes". Catra, Frankie Stein and Ragna now say "one
blue eye and one yellow eye" in full.

**Orion.** The TOS dancer (jewelled two-piece, veils, bangles, green skin) is the canonical
look; Gaila's red Starfleet cadet dress (Kelvin films) is the alternate. The new
`costume_weights` key leans the pick 2:1 toward the dancer (measured: about a third of seeds
draw the cadet), without moving any other entry's seeds (architecture.md -> "Weighted
alternate looks").

**The survey's second tier.** Hilda, Gloria, Iono, Gardevoir (mascot), Byleth, Nagito
Komaeda, Chiaki Nanami, Jonathan Joestar, Tamamo no Mae, Falin Touden, Senshi, Suletta
Mercury, the four RWBY leads, Wild Tiger and Barnaby, Nanoha and Fate, Ragna and Noel,
Arcueid Brunestud and Serval. Kiana Kaslana and Caesar Zeppeli were declined (no one stable
outfit, colours not verifiable); see suggested-additions.md.

## 2.2.0 - Cyberpunk roster, Volcana, period court dress, a picker franchise filter

**Random characters move through the outfit corpus and one new location** (below). Four new phrases (three in
`edgy alternative`, one in `vintage retro`) change which outfit a fixed seed draws in those
two styles; field marginals still match the committed baseline (`sweep_marginals.py
--check`). Nine creature gallery tiles whose outfit draw moved were re-rendered.

**Cyberpunk entries checked against Danbooru tag counts and the wiki, not the brief.**
- David Martinez wore a red bomber; canon is the yellow EMT jacket with the glowing blue
  collar. Panam Palmer and Rebecca were rebuilt the same way (Rebecca's tagged skin is
  chalk-white with seam lines, her eyes green on red sclera; the huge cyberarms are a
  weighted alternate).
- New: Maine, Kiwi, Talia Yang (Edgerunners 2), Adam Smasher (a full-body suit entry, the
  C-3PO precedent), Song So Mi (green gown primary, netrunner alternate at weight 1 of 3).
- The brief's Maine (buzzcut, yellow optics) and Pilar (white pompadour, pink skin) did not
  match the sources; Maine follows the tags (flattop, red shades), Pilar was declined.

**Volcana (DC)** ships with fair skin and red-orange hair; the brief's olive skin is not in
the sources.

**A costume that names earrings or a necklace now suppresses the random one**
(`_COSTUME_JEWELRY_RES` in the Cosplayer node), so Volcana's gold hoops no longer sit beside
a second pair in Costume-only mode. Full character already dropped random jewellery, so no
gallery tile moved.

**An eyes override must not end in an eye part.** Kiwi's "feline red, yellow-sclera" dropped
the noun "eyes" (`_EYE_PART_RE`); the adjectives were reordered.

**Period court dress.** Rococo Courtier, Medieval Monarch, Ottoman Court and Heian Court were
added from a 15-prompt historical-costume list; the rest were existing looks under other
names (see suggested-additions.md -> "Archetypes - declined"). Ancient Roman Patrician gained
a Female variant (stola and palla). The new looks lock "no tattoos", and `_is_essential` now
keeps a `tattoos` lock in Essentials: before this a Heian court lady drew a modern script
tattoo. No older archetype locks tattoos, so nothing else moved.

**Picker franchise filter.** The roster picker gains a franchise select beside the gender
filter, grouped by category, kept for the session like the other filters.

**The outfit wildcards were mostly not usable.** The punk and pinup packs are lingerie worn
as outerwear, with footwear and fabric jargon built into each line; they break the corpus
contract and would tilt women's outfits toward sexualized looks. Four phrases were taken,
with pattern words (tartan, leopard, gingham) removed because the `pattern` field owns them.

**Render-review fixes.** Adam Smasher drew a human face over the armor ("a very tall man"
led the prompt); a `subject` of "towering armored cyborg" fixed it. Talia Yang's mandible
mask, last in a long costume list, was dropped; it now leads the costume. The leprechaun's
integument repeated its palette ("ruddy freckled ruddy freckled skin", the only creature
that did) and its gallery seed drew a woman with the folklore beard; the integument is now
plain "skin" and the gallery tile is pinned Male (`_GALLERY_GENDER`). The node itself still
gives a female leprechaun the beard: creature slots have no gender gate.

**A `gilded palace throne room` location.** Rococo Courtier and Ottoman Court were using a
grand hotel suite and a European castle courtyard as stand-ins. The value joins the
`civic_institutional` family (frozen family weight, so the family's share is unchanged; the
new value draws about 0.5% of random characters) and the formal-room rules: dressy outfit
styles, no athletic wear, no casual headwear, candlelight allowed. Medieval Monarch stays in
the cathedral, where coronations happen. Every seed that draws the civic family re-picks
within a longer list, so 94 gallery samples whose prompt moved were re-rendered, and the
marginals baseline was rewritten.

**Period looks lock tattoos and piercings.** Renaissance Noble, Victorian Lady, Victorian
Dandy, Gibson Girl, Regency Aristocrat, Greek Goddess, Egyptian Pharaoh, Roman Centurion,
Medieval Peasant, Musketeer and Highwayman now lock "no tattoos" and "no piercings beyond
ears", as the four new court looks do. Bracelets and rings are left free: pharaohs and
nobles wore them. Warrior and living-tradition looks (Gladiator, Viking Shieldmaiden,
Samurai, the cultural-dress archetypes) are unchanged.

**Maintainer render review of the re-rendered tiles.** Each fix names what the render
lacked, because the model only draws what the prose says:
- Darth Vader drew bare hands: the costume never named the suit, gloves or boots. They are
  named now, and `covers_body` drops the wearer's skin and build.
- Reverse-Flash had no mask (none was written); a yellow cowl with red ear bolts now mirrors
  The Flash entry, with `covers_face` and a `costume_back`.
- The Maxx and the Tusken Raider showed a human face inside the mask: the prose led with "a
  ... man with ... skin". Both take `covers_body` and a `subject` lead noun, and the Tusken
  mask says the head is fully wrapped with no skin showing ("a bandage-wrapped face" drew a
  face). "Unmask (show face)" still shows the face.
- Tatsumaki's "faint" aura, last in the list, did not render; the glow now leads. Her dress
  is canon (long sleeves, high collar, leg slits, not a sleeveless cocktail dress), and her
  age (28) and pale skin are pinned.
- The horseshoe crab drew a plain man ("drawn low over the face"), then a man wearing the
  shell as a hat ("a shell in place of a head"). A negated "no human head at all" was
  ignored on most seeds, so the head now leads positively ("a faceless horseshoe crab
  head"), like the other arthropods. Body parts with no place on a biped ("two smooth
  shields", "a plated abdomen", "the rear shield") rendered as a second whole crab held at
  the side; each is now anchored (carapace over back and chest, tail from the lower back,
  gills under the torso). Chitin arms and pincers for hands; the tile is rerolled once.
- Three creature tiles were rerolled without a data change (`--reroll`, recorded in the
  manifest): the biomechanical alien ("biomechanical" is a Giger style token and restyled
  a gilded palace around it), the ocean sunfish (drew a woman holding a fish) and the
  crystalline alien (a hoodie hid the translucent body).

## 2.3.0 - offline picker previews, Outfit Sheet, Age Progression, Aztec Noble, more back views

**Picker previews survive `--offline`.** ComfyUI's `--offline` adds a CSP that blocks the
browser from fetching github.io, so the picker's thumbnails silently showed nothing. Checked in
ComfyUI's `server.py`: the policy is a response header, so it binds the browser only. The pack's
server now fetches the manifest and images and serves them from ComfyUI's own origin, caching
them under the user directory. Measured before choosing the design: the published galleries
total a few hundred MiB (about 100 KiB an image), so the cache is lazy, never a full mirror;
GitHub Pages returns ETags and honours `If-None-Match`, and image filenames are stable across
re-renders, so revalidation is cheap. Verified on an isolated ComfyUI started with `--offline`:
a direct github.io fetch was blocked, the cached routes served the manifest and a JPEG, and
unlisted, traversal and unknown-kind paths returned 404. Design and safety rules:
architecture.md -> "Superseded in 2.3.0: previews go through a server-side cache".

**Outfit Sheet and Age Progression.** Both replay a resolved `prompt_json` like the Turnaround,
but they change fields other fields depend on. The first Outfit Sheet draft overrode only the
Clothing group and skipped nearly every style: makeup, jewellery and hair accessories are
style-gated, so a casual look's ponytail or a formal look's earrings refused the next style.
Overriding is the wrong tool; the nodes now ask `lock_clash` what each pin refuses and release
those fields for a redraw (architecture.md -> "Sheets that change the person"). Three more
conflict sources turned up in seed sweeps and are covered the same way: a locked season under
a studio backdrop, a close-up framing against a locked composition or pose, and pinned grey hair
against locked highlights. A 20-year-old also briefly gained laugh lines, because the natural
hair colour was drawn from a replay that kept the old skin detail; both paths now share one
helper. Final sweep: every studio-backdrop sheet and every age sheet kept all its views with no
engine conflicts; keep-scene sheets usually keep 3 to 4 of 6 styles, by design. The first
example render looked grey in four of six outfits: each style replayed with one fixed seed, so
every character drew the same few outfits per style (40 characters, four casual looks). The
seed now hashes the character, and an `outfit_seed` input re-dresses the same person; measured
after, 36 to 40 distinct outfits per style over 40 characters and a grey share matching plain
random characters.

**Period archetypes.** Edo, Victorian and Regency were proposed and dropped: Samurai, Geisha,
Victorian Lady, Victorian Dandy and Regency Aristocrat already ship. Silk Road was declined as a
blend of Mongolian Deel, Ottoman Court and Hanfu. Aztec Noble is new (Codex Mendoza and
Florentine Codex dress: huipil and cueitl, or tilmatli and maxtlatl with a quetzal headdress).

**Gallery samples.** The first Aztec Noble tile, rendered at the gallery's default
`Essentials` lock level, drew a random ethnicity; the look needs `Full preset`, now a per-entry
gallery pin (`_GALLERY_LOCK_LEVEL` in `scripts/render_gallery.py`). The Ancient Roman Patrician
sample is pinned Male (the toga is the expected look; the node still offers both). Example
workflows for the two new nodes ship in `example_workflows/`, built in the real frontend on an
isolated instance and reloaded to confirm what they execute. `--publish-pending` ignored
`--dry-run` and pushed; it now only lists what it would publish.

**More `costume_back` entries,** starting with caped and back-emblem heroes (Survey Corps
wings, Gotei 13 captains' haori, capes for Thor, Doctor Strange, Shazam, Supergirl, Robin,
Saitama and Vision, plus suit backs for Captain Marvel and Green Lantern). Each is checked by
rendering the Turnaround's back view text, never by parsing the front costume. Test renders of
six back views (Thor, Doctor Strange, Saitama, Levi, Byakuya, Superman) showed the cape or back
emblem and no chest emblem; Byakuya's kanji is not the right glyph (a model text limit).

Random characters are unchanged: no field pool, weight or draw order moved (verified by hashing
the prose of several hundred seeds before and after, and the Turnaround and Expression Sheet
output over the shared-helper refactor). The Archetype node's `Random` pick moves on some seeds,
as with every archetype addition, because it chooses from a longer list.

## 2.4.0 - archetype scene coherence, creatures as one hybrid, gallery render fixes

**Figure Skater was set off the ice.** It locked "roller skating rink" or "dance studio with
mirrors", so a skater in blades stood among mirrors and barres, sometimes on a wood floor. It
now locks "indoor ice rink". Its pose was never locked, so the random pool drew "walking
mid-stride" on blades; it now locks four standing poses. Hockey Goalie and Roller Derby (also
on blades or wheels) got the same treatment. A pose lock is Setting & Shot, so it holds in
Essentials as well as Full preset. Both rinks already ban floor poses (kneel, crouch, sit), so
"crouching low" could never draw there and is not in the lists.

**The goalie rendered in black and white.** Its pads drew from `{color}` and its jersey named
no colour; a charcoal draw on white ice under cool LED light left nothing colourful in the
prompt, and the model went monochrome. Pads and jersey now share one `{team_color}` draw.

**More pose locks.** Carhop skates the order out, so motion stays, but the drive-in lot does
not ban floor poses: it now locks two posed and two mid-step poses. Scuba Diver wears fins, so
standing poses only. Samurai drew lounging, wall-leaning and hair-touching poses in armour and
a horned helm; it now locks warrior stances and seiza, and moved from a photo studio (with
three-point lighting) to the Mount Fuji foothills in overcast daylight.

**Nothing to lean on in an open landscape.** A new rule drops the whole `leaning` and
`seated_perch` pose families at a curated list of open places (beach, dunes, meadow, moor,
fields, salt flats, savanna, frozen lake, the Fuji foothills and similar). Places with rails,
rocks or benches (piers, canyons, parks, the lighthouse) are left out. Whole families only, so
the marginals baseline holds; random seeds that land in one of those places draw a new pose
(the pool shrinks before the draw), everything else is unchanged.

**A man keeps a locked eyeliner.** Emo, Indie Sleaze and 1980s New Wave lock eyeliner, but a
man's "no makeup" default hid it. The engine now voices a LOCKED `eye_makeup` or `eyeliner`
on a bare face (`_BARE_FACE_KEEPS`); lips, blush and contour stay hidden, and random men lock
nothing, so their prose is unchanged. Done in the engine, not the data: a Male-variant
`makeup_style` lock clashed with the archetype's own presentation gate.

**1980s New Wave women drew a 1950s face.** The Female variant locked no `makeup_style`, so a
random "pin-up" could draw beside the 80s hair and eyeliner. It now picks bold glam or
editorial makeup.

**Four new venues.** "wrestling ring under arena lights" (leisure_fitness; stage, studio-lit
and venue-light allowlists so Pro Wrestler's locked spotlight holds), "outdoor tennis court
with a net" and "racetrack pit lane" (urban_outdoor, no floor poses) and "racecourse paddock
with a white rail" (nature_outdoor, race-day dress allowed). Pro Wrestler and Luchador left
the school gym, Tennis Player the city park, Race Car Driver the parking garage (lighting to
midday sun), Jockey the meadow. A family-weighted add only re-splits its family, so overall
location shares hold; seeds inside those three families can land on a different place.

**A furnished interior is not a backdrop.** "the subject small against open negative space"
is the seamless-sweep look, and indoors the model dropped the room for it: 1980s New Wave and
Indie Sleaze both rendered a nightclub as a blank wall. It is now excluded at every interior
except the photography studio; it falls from about 11% to under 3% of random characters and
stays at outdoor places and backdrops. The engine filters the pool before drawing, so every
indoor composition draw re-indexes, not only the excluded one.

**Indie Sleaze men read as drag.** Its four costumes were unisex (`_COSTUMES`), so a man drew
the metallic disco bodysuit with opaque tights, plus the locked smoky eyeshadow. The costumes
moved into variants (men get the three jeans-and-jacket looks) and the eyeshadow is hers only;
he keeps the smudged liner.

**Gallery samples.** Maasai, Tuareg and Sami Gakti render at Full preset, like Aztec Noble:
at Essentials their sample drew a German woman, a Chinese man and so on. The node is
unchanged (ethnicity locks only at Full preset, 1.8.0). Silver Surfer's sample is pinned
standing; seated, the board fused into his shoulder. Ahsoka Tano's is pinned standing too;
seated with two sabers, she drew a third hand. Sabrina Spellman's costume now names
colours; with none, a midday render came back black and white (the goalie cause).

**Location vs `outfit_style` clashes: audited, left alone.** Many archetypes lock a
location whose style rule refuses their own locked style (Bridal Portrait in a chapel, Opera
Singer at an amphitheater). Both locks are kept, so the prompt and image are unaffected; the
only symptom is an INFO log line. Most pairings are true to life and the style rule is aimed
at random people, so neither side was changed.

**Gallery cost.** Of the tiles these changes touched, those that lost the blank-backdrop
composition or changed location were re-rendered; tiles whose only change was one harmless
composition swapping for another were accepted with `--rehash`.

**Yoda drew a man under the robe.** The entry had no `covers_face`, so at Full character
the node filled a random human face, hair and beard, and human hands. He now takes Grogu's
treatment: `covers_face` + `covers_body`, a `mask` for the head (worded "a smooth wrinkled
chin", since "no beard" summons one), the all-over green skin marker, and a `subject` so
the lead reads "a wizened green alien Jedi Master" instead of "a man". A scan of unmasked
entries whose costume names an alien head found two more drawing random hair: Ahsoka Tano
(over her montrals) and Piccolo (hair and stubble). Both now set `bald: True`, which clears
scalp and facial hair. The rest of that scan already suppress hair or are human-faced.

**A prop in each hand leaves no free hand.** A held prop already dropped the two-handed
poses, on the reading that the free hand holds it, but a dual prop ("one in each hand",
"in the other") left one-handed poses in: Star-Lord "adjusting one cuff" with a blaster in
each hand drew a third hand. `ONE_HAND_POSES` now drops too when the prop text says both
hands are full. Only cosplay renders with the prop switched on move.

**Render fixes from the gallery review.** Bayonetta's prop was "four handguns, one in each
hand" (two of the four are on her heels in canon) and drew a fan of guns and half-arms; it
is a pair now. Bane's "tactical vest" drew a modern plate carrier on an average man: he is
hulking, in a white-trimmed luchador mask, with the Venom tubes routed down the arm, since
"into the back of the head" never rendered. The Imperial Royal Guard drew bare human hands
and a random man's skin: it gains crimson gloves and `covers_body`. The Praetorian Guard
showed skin between plates and an open-faced helmet: a full undersuit and an enclosed
helmet. Bayonetta and the Praetorian are pinned standing in the gallery, like Ahsoka.
An "empty scabbard" in a `prop_costume` renders as a sheathed sword beside the drawn one
(Yamada Asaemon Sagiri held two), so Sagiri's and Kirito's prop looks drop the scabbard
rather than describe it as empty. Roronoa Zoro's three swords are canon (Santoryu), but his
text named only the sash, bandana and earrings, so he rendered shirtless: it now names the
white T-shirt, black trousers and boots. Kirito's twin swords drew in one hand: they are
"one in each hand" now, and he and Zoro are pinned standing (seated, the drawn sword went to
the floor). Blue Beetle (Jaime Reyes) drew a random muscular man's bare arms and mouth under
foam armor: he gains `covers_body`, an enclosed helmet, the scarab pack with its legs over
the shoulders, and a lean build. Three more drew a random man under the costume: The
Spectre (bare-chested in trunks; his white is a bodysuit, and his face is now a chalk-white
mask under the hood), Bib Fortuna (now `covers_face` with a Twi'lek head and a `subject`),
and the TIE Pilot (open helmet and bare hands; now an enclosed helmet, gloves and
`covers_body`). Zoro holding his sword reads as three swords with two more at the hip, so
his prop look drops the sheathed pair.

A second review round: X-23 is recoloured to canon (jet black hair, pale skin) and her
claws lead the costume, two per fist, since a trailing clause never rendered. Baraka drew
a human face and hand-held swords: he is `covers_face` with a Tarkatan head, a `subject`,
and blades that grow out of the forearms. Maz Kanata unmasked drew a random woman: her
alien face is a mask now, with a `subject`. Black Panther's "panther mask" drew a bare
face: an enclosed helmet, gloves and `covers_body`. King Dedede's mallet is held in both
hands (one hand drew a third arm). Krusty's red nose and The Spectre's neck are named
where they render. Rosie's "single caster in place of legs" drew legs: her base is
described as the cone skirt on wheels it is. The Praetorian and Imperial Royal Guard
helmets still drew an open face: the Praetorian's names a solid faceplate, and the Royal
Guard needed a `subject` ("faceless crimson-helmeted guard") before the helmet closed.
A third round: the TIE Pilot's face still showed between lenses and mask, fixed the same
way; the Praetorian drew bare hands under its gauntlets and gains `covers_body`; Baraka's
blades, named last, drew short knives behind the arms, so they lead the costume now.
Bayonetta drew a curly bob in a sleeveless leotard: rebuilt from her first-game look
(beehive, butterfly-wing glasses, full catsuit, white gloves, Umbra Watch). Her hair in
the costume's opening words went grey and read as something she "wears"; named last as
"a beehive of hair", the way Marge Simpson's is, it came out black.

**Creatures rendered as people in clothes.** On the turbo Krea2 setup the anthro creature
tiles drew a person with a skeleton print, a mole nose, or a whole animal standing beside
them. Anthropomorphic is meant to stay a clothed hybrid, so nothing is stripped;
three things changed instead. Monsters and Aliens lead with "humanoid skeleton", not
"anthropomorphic skeleton hybrid", and drop the human proportions their slots already
replace; every Anthro creature drops `fitness_level` ("a sedentary nautilus"). The gallery
renderer gained the optional Krea2T Enhancer (text_scale 1.5), which fixed the skeleton,
flesh golem and mole outright. Prompt rewording, the LoRA at half strength, more steps and
a higher cfg made no difference. A few animals still rendered whole beside a person, so a
creature entry may carry an `anthro` block: replacement slot text for that form, plus a
lead noun. Nautilus (a shell-shaped head), gaseous alien ("humanoid figure made entirely
of glowing gas") and stegosaurus ("scaly reptilian humanoid") now render as one figure;
the cicada is one figure with its wings behind, though its head and legs still dominate.
Jiangshi, the ghost (two arms, not three) and the gaseous alien's arms were reworded too.

**Locations written before a better one existed.** Audited every archetype's locked location
against the current pool. Moved where a matching place now exists and the engine reports no new
conflict: Swashbuckling Pirate (cocktail lounge to a harbour, lighting candlelight to golden
hour), Gladiator (museum gallery to the Colosseum exterior, lighting to midday sun), Chef
(home kitchen to commercial kitchen), Veterinarian (doctor's room to a veterinary exam room),
Boxer (weight room to a boxing gym), Glassblower and Dwarven Blacksmith (factory floor to their
own studio and forge), Florist, Potter, Tailor, Martial Artist and Kendo Practitioner (to a
flower shop, ceramics studio, tailor's workroom and dojo). Egyptian Pharaoh stays in the museum
hall: the Giza plateau adds clashes with its locked spotlight and evening-formal style.

Random characters move through the open-landscape pose rule, the indoor composition rule and
the new venues; the marginals baseline was rewritten for those three.

## 2.5.0 - picker search

**Substring search was noisy.** "bow" matched every "elbow-length" glove and "rainbow", "hat"
matched "that", "red" matched "layered". Tokens now match from a word's start (a name still
matches anywhere). Measured on the roster: "bow" 167 to 111 entries, "hat" 224 to 149, "red"
1378 to 770. Word-start alone lost real compounds ("suit" missed 235 "bodysuit" entries,
"sword" missed longswords), so `SEARCH_ALSO` lists the compounds the roster actually uses, plus
a few synonyms (pants/trousers, gray/grey). One-way on purpose, so a specific word stays
specific. A matcher on word endings was rejected: it brought "necklace" for "lace", "earring"
for "ring" and "ponytail" for "tail".

**Accents fold** on both sides (Unicode NFD, plus a few letters NFD keeps, such as ø and ß), so a plain US keyboard finds Día de los Muertos.

**Description text that was not searched:** `eyes`, the alternate looks in `costumes`,
`subject`, `skin`, `costume_back`, `prop_costume` and `anatomy` now go into the roster index.

**The franchise dropdown** was a native select of hundreds of names that only jumped by first
letter. It is a type-to-filter box with the franchises as suggestions. It and the trait facet
only match cosplayers, so the Archetype and Creature pickers no longer show them (nor gender on
Creature, whose entries have none).

**Lost place after a pick.** Reopening rebuilt the grid at the top. It now scrolls to, and
outlines, the entry the node holds.

**Queue each** queues one run per matching entry through `app.queuePrompt`, setting the widget
before each call and restoring the pick after. It shows only while filtering, so the whole
roster cannot be queued by accident, and asks for confirmation with the count.

Frontend only plus the generated roster index: no schema, data or seed change.

## 2.6.0 - audit fixes, Scene Sheet, picker stars, random vault pick

**Framing pins replayed clashes.** The Expression Sheet pinned a close-up and kept the
character's own pose ("standing with arms crossed" in a head-and-shoulders view), and the
one-view paths of Age Progression and the Outfit Sheet returned before releasing anything.
Measured before the fix: 314 of 400 expression views and 200 of 300 one-view replays voiced a
value the framing refuses. `pin_framing()` now does it for every sheet; 0 after.

**The Outfit Sheet never busted the cache.** Its `outfit_seed` auto-advances, which is the
ComfyUI#11905 case, but it had no `fingerprint_inputs`. Fixed, and
`tests/test_node_contracts.py` now walks every node class for this and for tooltips on every
input and output (the main node and the preset outputs had none).

**User presets lost data.** A user archetype dropped list values and `variants`; a user
cosplayer dropped `costumes`, `costume_weights`, `costume_back` and `subject`. All are kept
now (weights only when they fit the look count), and anything ignored is logged by key
instead of vanishing. `data/user_options.py` logs instead of printing.

**Smaller fixes.** The gallery cache retried the network on every request once offline with
a stale copy (it now backs off by touching the copy) and accepted any `image/*` (now raster
only, so no SVG). The roll route returned a 500 on a numeric widget value. A case-only vault
rename was a no-op on Windows, and the 120-character name cut could leave a trailing dot. The
three galleries' `style.css` and `gallery.js` copies are one set in `gallery/shared/`. Ruff is
pinned in `pyproject.toml` to the CI version, and the example workflows are checked against
the node schemas.

**Additions.** The Scene Sheet node (one person in several places, dressed for each by
default; see architecture.md -> "Sheets that change the person"), starred favourites in the
picker, a seeded `(random saved character)` on Vault Load, and example workflows for the
Turnaround, Expression Sheet and Scene Sheet (derived from the Outfit Sheet one and
re-serialized by a real frontend).

Random characters unchanged: no data or engine draw changed.

## 2.6.1 - Registry description length

2.6.0 merged and tagged but never reached the Comfy Registry: naming the Scene Sheet in
the `pyproject.toml` description took it past the Registry's 1000-character limit, and
the publish run failed with `400 description is too long` (CI on `main` was green, so
nothing earlier caught it). The description is trimmed, and
`AdvertisedCharacterCountTests.test_registry_description_fits` now fails CI before a
merge instead. 2.6.1 is the first Registry release carrying the 2.6.0 changes.

## 2.7.0 - a roster batch, Sheena's three looks, and a people gallery

**The batch.** A candidate list was compared against the
roster by name and franchise. Most of it was gacha and deep-cut entries, or classes the
backlog already closes; the shortlist that passed the iconic-and-specific bar shipped:
Sheena Fujibayashi, Velvet Crowe, Judith (Tales series), Seras Victoria and Integra
Hellsing, Rinoa Heartilly, Y'shtola Rhul, Lunafreya, Cindy Aurum, The Boss and EVA (Metal
Gear), KOS-MOS, Perona, Celestia Ludenberg, Hitori Gotoh, Chisato Nishikigi, Tira,
Gwenpool and Heather Mason. Visual canon came from Danbooru tag co-occurrence
(`related_tag` / `counts`), not memory.

**Sheena's default kimono is purple, not blue.** The supplied outfit tags said "blue
kimono"; Danbooru has the purple tag on her posts and the blue one on none, so the entry
follows the posts. Her two alternates are her other title looks: the red beach swimsuit (a
string alternate) and the purple harem outfit with the short braided-bun hair (a dict
alternate that also moves the hair).

**Eight more after a canon check.** Kula Diamond, Parasoul, Cerebella, Miriam
(Bloodstained), Mina Ashido (hero costume), Alisa Bosconovitch, Beatrix (Final Fantasy) and
Evie Frye were held for the maintainer's descriptions, then cross-checked against Danbooru
before shipping. The descriptions were wrong in places the tags settle: Parasoul wears a
black turtleneck sweater dress and a cross necklace (not a military minidress) and her eyes
are tagged yellow over red; Miriam has short dark hair (no braids); Cerebella has dark skin,
teal hair and argyle stockings; Kula's bodysuit is purple under a red cropped jacket and
chaps. Evie Frye has almost no tagged art, so her entry follows the description. Cerebella's
aqua lipstick was dropped because no `lips_makeup` value carries it and a costume clause
would contradict the random lip colour. Her living hat's arms did not render at the
gallery's enhancer text_scale 1.5 or at 3.0; the 3.0 tile (dark skull hat, harlequin
diamonds) is the one kept, and the arms are left as a model limit.

**No tobacco or drugs.** Integra Hellsing's first tile showed her canonical cigar, which
breaks the maintainer's standing rule. Her prop is gone, Popeye's corncob pipe became an
open can of spinach and Sherlock Holmes' calabash pipe a brass magnifying glass, and
`tests/validate_data.py` now rejects tobacco and drug words in every cosplayer, archetype,
creature, slot and field string ("cigarette trousers" stays legal as a garment cut).

**Nose prose.** A nose value with a trailing clause read "a wide with flared nostrils
nose"; the noun now goes before the clause ("a wide nose with flared nostrils"). That is a
prose-only change on 157 existing tiles, so they were accepted with
`render_gallery.py --rehash` rather than re-rendered.

**Pyra and Mythra corrected.** Re-sourced while checking the Xenoblade entries: Pyra's
costume now leads with the green cross-shaped core crystal and the red-and-black bodysuit,
short shorts and thighhighs, with crimson eyes and a short red bob; the Mythra overlay
carries the white dress, golden eyes and hip-length blonde hair. `Mythra` is an alias.

**Alicent Hightower declined.** Her look is a green Westerosi court gown; Cersei's gowns
and the Medieval Monarch archetype already cover that silhouette, and the seven-pointed
star pendant is too small to carry the character. Lucky Chloe, Kana Arima and Akko Kagari
were skipped by the maintainer.

**The people gallery.** The pack began as a random-person generator, but the galleries only
showed roster entries, because an image is filed under an entry name. `gallery/people/`
files it under a fixed seed instead: each sample is the plain Identity Forge node at its
schema defaults plus a gender, and its card shows the seed and the full prompt with a copy
button. The samples ride the existing render gate (`PEOPLE` in `scripts/render_gallery.py`,
hashed over the prose like every other tile), so an engine change that moves a seed is
reported stale. They deliberately take no gallery pins: the front-facing shot pin would
make the card's seed lie about the prompt, so the seeds were scouted to draw front-facing,
body-showing framings instead.

A "same seed, one lock changed" row was considered and dropped: locking an early-drawn
field (age) re-rolls nearly everything after it, so the pair would show two different
people and teach the wrong thing. A late field (the location setting) does keep the
person, which is worth a note in the usage docs if the row is ever wanted.

## 2.7.1 - downstream nodes cache again

Contributed by sobakasu in PR #20. The seeded nodes (Identity Forge, Archetype, Cosplayer,
Creature), the Outfit Sheet and a random Vault Load pick returned `float("nan")` from
`fingerprint_inputs` as a workaround for ComfyUI#11905. That was wrong: ComfyUI builds a
node's cache key from every ancestor's fingerprint (`comfy_execution/caching.py`,
`get_node_signature`), and NaN never equals itself, so the sampler, VAE decode and everything
else downstream re-ran on every queue even with a fixed seed. The old comment claiming identical
output kept downstream cached described a cache ComfyUI does not have. A seed value is already
part of the key, so an auto-advanced seed re-runs the node without any override.

Vault Load keeps a fingerprint, now `(picked entry, its mtime+size)` for a random pick too, so a
save or delete that moves the pick still re-runs. `tests/test_node_contracts.py` now fails any
node that returns NaN. Random characters unchanged.

## 2.8.0 - a vault pick that survives, and two picker backlog items

**Vault Load no longer fails validation on a name this vault lacks.** The node's docstring has
always promised that a missing entry logs a warning and passes the upstream through, but
ComfyUI checks a combo value against the live option list before `execute()` runs, so the
prompt was rejected first ("Value not in list"). The common way in: build a workflow on an
empty vault (the widget holds `(no characters saved)`), save a character, queue again without
pressing Refresh. A shared workflow naming someone else's save failed the same way. ComfyUI
skips its combo check for any input a `validate_inputs` override names, so the node now
names `character` and accepts it; `execute()` already handled the rest.

**Refresh no longer swaps the pick for another character.** The frontend replaced any value
missing from the list with the first entry, on every refresh, including the one that runs when
a workflow loads. A deleted or foreign name silently recalled a different saved person, a
failed fetch replaced the pick with the "vault unavailable" placeholder, and renaming the
current pick in Manage Vault moved the node to the first entry. Now only a placeholder moves
to the first entry, a rename follows the pick, and deleting the pick hands the node the first
remaining entry.

**Picker backlog.** Both open picker items from the 2.5.0 review shipped. A plural query also
finds the lone singular ("boots" finds "boot"), but only as a whole word, so "pants" never
reaches "panther", and a word ending in "ss" gains nothing ("glasses" never becomes "glass", the
trap the backlog named). **Queue random** sits beside Queue each and queues one run with one
random matching entry, without the confirm prompt; it shows while filtering with two or more
matches. Random characters unchanged.

## 2.9.0 - fighting-game batch, Devil Jin, nothing voiced under a blindfold

**Roster.** A pass over the fighting-game franchises for characters that are neither shipped
nor already closed in `docs/suggested-additions.md`: Nightmare (Soul Calibur), Kunimitsu
(Tekken), Geese Howard and Benimaru Nikaido (The King of Fighters, Benimaru in his XV
look, checked against the official render), Jax Briggs, Kenshi, Cyrax, Noob Saibot and
Nitara (Mortal Kombat), Hakumen and Jin Kisaragi (BlazBlue). **Devil Jin** ships as a
`costumes` alternate on `Jin Kazama`, the Evil Ryu call (a powered-up state of a shipped
look). Canon came from wiki summaries (the fandom wikis block fetching) and Danbooru tag
counts; Wikipedia settled Nightmare's helmet and claw arm and Geese's uwagi and red hakama.
The candidates this pass looked at and did not ship are recorded in the backlog, either
closed with a reason or left under consideration where the outfit could not be verified.

**A blindfold hides the eyes.** A costume naming a blindfold still drew a random eye colour,
eye shape and eye makeup, so 2B, Gojo Satoru and Illidan Stormrage read "emerald almond eyes"
and mascara under the cloth: the hidden-item class from the coherence checklist, which
invites the model to drop the blindfold to show what the prompt describes. The Cosplayer
node now locks those five fields absent when the costume names a blindfold, the same
fill-the-gaps-only route `bald` and `clean-shaven` take, so an entry's own signature eye
colour still stands. `tests/test_blindfold.py` covers it. The three affected gallery tiles
were re-rendered. Random characters unchanged (the Cosplayer node's Random pick moves, as
with any roster addition).

## 2.10.0 - the parked fighters, a roster batch, and an ASCII Dia de los Muertos

**Roster.** The fighters parked at 2.9.0 ship, settled from official art and reference
images: King and Chizuru Kagura (The King of Fighters), Setsuka in her Soulcalibur VI look,
and Pai Chan and Sarah Bryant (Virtua Fighter, a new franchise). Kage-Maru is declined (the
hooded-ninja shape). Around them, a pass for missing franchises and thin ones: Jessica
Albert (Dragon Quest), Kenshiro, Kenshin Himura, Lupin III's gang (Lupin, Jigen, Goemon),
Tengen Uzui, Ulquiorra Cifer, Seto Kaiba, Hiei and Kurama, Zero (Mega Man), Corvo Attano,
Sam Fisher, Neytiri, Demona, Candyman, Hannibal Lecter, Jigsaw, Valak, the Lone Ranger,
Tintin and Captain Haddock, Asterix and Obelix. Jigen's hat brim shades the brow rather
than covering the eyes, so the 2.9.0 blindfold rule did not need widening. Mugen is
declined (generic without the sword).

**Feyd-Rautha, retried.** Declined at 1.11.0 when the `bald` flag drew hair and the white
skin was ignored. The 2.1.0 `subject` lead noun ("pale hairless Harkonnen man") now carries
the look, with the white-skin marker and bleached eyebrows locked.

**Archetypes and creatures.** Shrine Maiden, Ballroom Dancer (Standard and Latin, both
genders) and Circus Strongman (its build stated in the costume, so it joins
`BODY_IS_THE_LOOK`). Spartan Hoplite is declined as Roman Centurion again. Creatures:
woolly mammoth, saber-toothed cat and water elemental, each a body the roster lacked; fire
elemental (`djinn`) and Krampus (a cosplay entry) are declined.

**Dia de los Muertos is plain ASCII.** ComfyUI's own dropdown search matches characters
literally, so typing "dia" never found the accented name (the picker already folded
accents). The key is now `Dia de los Muertos`; `ARCHETYPE_ALIASES` maps the old name, and
the Archetype node's new `validate_inputs` lets a workflow saved with it queue (naming the
input skips ComfyUI's combo check, so the node checks the rest itself, and a linked input,
whose value is unknown at validation, passes). The costume's "Catrin" and Opera Singer's
"pique" lost their accents too. `validate_data.py` now fails a non-ASCII roster name.

Random characters unchanged (marginals match the baseline); the Random picks on the
Cosplayer, Archetype and Creature nodes move, as with any roster addition.

## 2.11.0 - the rest of Oh My Goddess!, Kaiju No. 8, and more capes from behind

**Roster.** Oh My Goddess! had Belldandy and Urd; it gains Peorth (the leather coat off
the shoulders, the rose), Lind (the white Valkyrie uniform, the single wing, the battle-axe),
Hild (white hair on dark skin, red star marks, a black-and-gold gown) and Mara (the TV
navy coat and maroon-lined cape), each settled from Danbooru reference images and tag
counts. Skuld (child-bodied) and Keiichi (ordinary dress) are declined. Lucifer Morningstar
joins Hazbin Hotel. Kaiju No. 8 is a new franchise: the kaiju form on the mascot route
(skull mask, black plating, cyan seams; `Kafka Hibino` is an alias) and Mina Ashiro.

**Archetypes and creatures.** Hula Dancer (both genders, on the beach at golden hour) and
Folklorico Dancer (the Jalisco dress). Casino Dealer is declined as `Bartender` again;
Golfer and Baseball Player wait for a venue release. Creatures: dodo, ankylosaurus (with an
`anthro` block) and chupacabra.

**`costume_back` for the rest of the capes.** The caped or cloaked entries (Batgirl,
Batwoman, Black Adam, Omni-Man, Spawn, Mary Marvel, Moon Knight, Raven, M. Bison,
Megamind, Huntress, Ruby Rose, Cassandra Cain, Alan Scott) get a back text, so a Turnaround
back view draws the cape rather than the chest emblem. Back text is outside the gallery
prose hash, so no tile went stale.

Random characters unchanged; the Random picks on the Cosplayer, Archetype and Creature
nodes move, as with any roster addition.

## 2.11.1 - the pack's own recreate is gone

ComfyUI-Manager fixed its "Fix node (recreate)" duplicate-node bug upstream
(Comfy-Org/ComfyUI-Manager#3126, Manager `main` and 4.6), so `js/identity_forge_recreate.js`,
its menu override and its jsdom test are removed. Its link-reconnect line was a YARA
`$socket3` match that flagged every release from 1.9.0 on; the `bind` call in
`js/identity_forge_cosplayer.js` that matched `$socket4` is now a `.call`, so the gallery
cache's `urlopen` (a real, previously cleared request) is the only finding left.

Checked live on frontend 1.61.21 with Manager's fixed `node_fixer.js`: one node left, both
links kept, widgets reset to defaults. The hidden-widget socket bug comfyui-sceneweaver 0.11.1
fixed (`isParkedSocket`) does not reproduce here: with every group collapsed, a wired input
dragged off and moved to another node. architecture.md -> "Fix node (recreate)" has why.

Random characters unchanged.

## 2.12.0 - El Hazard, more iconic looks, and Full character adds nothing random to a face

A whole-repo review: every roster table, the preset builders, the prose of every entry, and the
open backlog.

**Random beards and tattoos on canon characters.** `Full character` is the canon character, but
it still let the engine draw facial hair for any man whose entry did not name it, and a tattoo
for anyone. Goku, Captain America and Robin could all draw a beard. The builder now locks
`clean shaven` for a man whose face shows and `no tattoos` for everyone, unless the `signature`
says otherwise, and the bearded characters that had never pinned one (Worf, Zangief, Hellboy,
Papa Smurf and others) now do. The first version locked `facial_hair` on every entry and staled
most of the gallery: a lock skips a draw, so women's and masked characters' poses, light and
places all moved for nothing. `Costume only` is untouched; the wearer's own beard is theirs.

**Eye phrases without the noun.** An `eyes` value ending in an eye part dropped the noun and
never got one back ("He has yellow with vertical cat-slit pupils"), and one ending in a detail
got it in the wrong place ("golden with concentric red rings eyes"). `_eye_phrase` puts it after
the colour.

**Vault Load kept a random pick only while the server answered.** A refresh that failed with
`(random saved character)` picked, then one that worked, left the first saved character picked.

**Entry fixes.** Hair, skin and beard details checked against canon across the roster, costumes
that named no colour given their own, archetype `{fur}` phrases that said "hide" twice, and
Minnie Mouse, Swamp Thing and the Grinch moved to the mascot route (the last two rendered as a
bare human face over the body). Binary, Nova (Frankie Raye) and SHODAN were written as "a body
of energy" or a "silhouette", which renders an unclothed figure; each now names a full suit.
A character made of light still needs a garment in the text. Goro and Sheeva carry their four arms
in an `anatomy_note`; named only in the costume, Goro rendered with two.

**Characters.** The El Hazard cast (Ifurita, the three Priestesses, Rune Venus, Queen Diva,
Galus), and a batch of recognisable gaps: Lina Inverse, Deedlit, Ryoko, Utena Tenjou, Maetel,
Captain Harlock, D, Clare, Phoenix Wright, Zagreus, Raiden (Metal Gear), Isaac Clarke, Amaterasu,
Black Swan, Delenn, G'Kar, E.T., Gizmo and the Pale Man.

**Alternate looks.** Well-known characters that had one costume gained a second (Batman, Superman,
Wonder Woman, Spider-Man, Goku, Sailor Moon, Lara Croft, Zelda, Link, Belle, Elsa and others),
weighted so the main look stays the common one.

**Archetypes and creatures.** Swiss Guard, Peking Opera Performer, Byzantine Court, Winged Hussar,
Conquistador, Puritan Settler, Suffragette and Biplane Ace; cockatrice, hippocampus, mimic, tapir,
sea serpent, imp and piranha.

**Gallery.** Tiles whose entry changed were re-rendered, as were the ones that showed a wrong
beard. The other men's tiles were already clean-shaven images; their hash was accepted with
`--rehash` (the 2.0.0 precedent).

Random characters unchanged on the plain node. On the Cosplayer node the Random picks move, as with
any roster addition. A `Full character` seed keeps the person, costume, place and light but can
draw a different pose or gaze (they are drawn after tattoos, whose draw is now skipped); a man who
gained the clean-shaven lock moves more, place and light included.

## 2.13.0 - choosing the costume

**The `costume` dropdown.** Characters with several outfits rolled one per seed, and the only way
to get a given one was to re-roll until it came up. Every alternate now has a name and the
Cosplayer node lists them under `character`, only while such a character is picked. The default
for a new node is the main look: someone who picks Princess Leia Organa expects the white gown,
and a random outfit is one click away. Saved workflows and API prompts keep the per-seed roll, so
nothing already made changes. Design in architecture.md -> "Choosing a look".

Naming them turned up two entries (Pebbles Flintstone, Bamm-Bamm Rubble) that listed their main
outfit twice as a makeshift weight; they use `costume_weights` now (so a random look on those two
can move) and the validator rejects a repeated look.

Titania's main look named orange-toned skin; she is human in the comics, so the clause is gone.
The error only showed once every tile rendered the main look.

**Picker.** Cards show how many other looks a character has, a filter lists those characters, and
a search that names one look picks the character wearing it. Fixed: Enter on a focused tab,
button, list or checkbox in the picker chose the highlighted character instead of working the
control, and arrow keys in the search box moved the grid instead of the text cursor. Arrows from
the search box now hand the keyboard to the results.

**`costume_back`.** Back emblems (Naruto's spiral, the Uchiha fan, Edward's serpent cross, Terry's
star, the Survey Corps wings), the ninja turtles' shells, the remaining famous capes, and a plain
back for the best-known chest emblems (Fantastic Four, Green Lanterns, the Incredibles), so a
Turnaround back view stops repeating the front.

**Checked live** on frontend 1.62.3 in both renderers: the row appears and disappears with the
character, the choice survives a save and reload, and a pre-2.13.0 save loads on the random look.

**Gallery.** Tiles now pin the main look; those that had rolled an alternate were re-rendered.

Random characters unchanged, on every node.

## 2.14.0 - Full character is the canon character, and new places

**Canon ages.** `Full character` locks an age that fits: a default adult range, or the character's
group in `data/cosplay_ages.py`. A character the source puts under 18 is always exactly 18. The
earlier plan was a range in `_meta` applied after the draw, to keep the later picks; a plain lock
from its own random stream is far simpler, and every tile's text moves in this release anyway.

**Nothing invented about the person.** `Full character` used to fill whatever the entry left out
with random ethnicity, hair, makeup, face and body. Those now go unsaid, and the entry's own pins
win. The mouth, expression, pose and scene still vary. A test requires every built-in entry with
visible human skin to state its `skin_tone`.

**Heads and faces sweep.** Many non-human characters were an ordinary human face above the right
costume, and signature face paint, scars and brow ridges sat at the end of the clothes list, where
image models ignore them. Non-human heads moved to `mask`; everything on a human-shaped face moved
to `anatomy_note`. "He wears a completely bald head" is gone the same way: a bald head belongs in
`anatomy_note` with `bald: True`. Which one to use: cosplayer-notes.md -> "Non-human heads and
painted faces".

**What "unsaid" costs.** With nothing invented, a trait the entry forgets is left to the image
model, so the entries were measured for it: which ones never mention hair, skin or eyes. Most gaps
were harmless (sunglasses, a helmet), but Rei Ayanami had no red eyes and Morpheus was not bald,
because `bald: True` only removes the hair and says nothing. Signature eyes and bald or
non-human heads are now stated. Say `bald`: "a smooth hairless green head" still rendered with
hair on Martian Manhunter, while every "bald head" rendered bald.

**Spiky hair.** `tall spikes` is a new `hair_style`. Goku, Vegeta, Cloud, Gon and Hitsugaya were
pinned to `windswept` or to no style at all, and rendered with neat short hair. It shares the
mohawk's family, rarity and limits (not on a buzz cut, past the shoulders, with formal dress or
from 55), so ordinary random people rarely draw it.

**Thin costume text.** A sweep of the shortest costumes fixed entries that were wrong or missed
the signature item: Gambit's cowl, the Vault Dweller's Pip-Boy (rendered as a TV set in his arms),
Misato's red jacket, Invincible's mask, Giyu's split haori, Yuji's red hood, Vega's matador
trousers and claw, Giorno's curls.

**Creatures drawn beside a person.** Every creature tile was looked at. Many showed a whole
animal next to, held by or hovering over a clothed human (emu, giraffe, rooster, saiga
antelope), or a person in a costume hat (ladybug, snail, crab, lobster). Three causes:

- Text that describes the animal's own body ("eight walking legs", a single gliding foot, a
  coiling body). Those creatures now have an `anthro` block (the 2.4.0 fix;
  architecture.md) with two arms and two legs.
- "Forelegs", "forelimbs", "forefeet" and "forepaws" on an upright creature.
  `_UPRIGHT_WORDS` in `nodes/identity_forge_creature.py` now says arms, hands and paws
  in the Anthropomorphic form, for every creature.
- The pose "wrapping both arms around the body", drawn as someone hugging the animal. A
  creature now voices it as "standing with folded arms"; the field value is unchanged.
  "Holding both hands loosely clasped" is reworded too: it drew a pole in the hands and a
  second pair of arms (bamboo folk).

Traps found by rendering: "caterpillar humanoid" still draws the whole animal, "armored" or
"plates" draws a man in armor ("chitin in place of skin" works), and "no human face" often
draws one. "<Animal>-headed humanoid" is the lead noun that replaces the human head; for insects,
"insectoid alien humanoid" with a "housefly-like head". "Hooves" and "hoof-tipped hands" can bring
the four-legged body back (zebra, okapi). A swapped head drops the lead noun, since a goat with a
sloth's head is no longer goat-headed. Feral and Subtle text is unchanged, bar the wolverine's head.

**New characters.** Kei and Yuri (Dirty Pair). The age rule also reopened characters declined
for being children: Anya Forger, Beatrice, M3GAN, Klee, Remilia, Flandre and Cirno join as
18-year-olds (architecture.md -> "A child character ships only as an adult of 18").

**Rey.** "Space buns" drew two buns on the sides of the head. She now has the three buns in a
row down the back, the crossed tan wraps, and two alternate looks (the grey training outfit with
half-up hair, the white hooded outfit with the yellow lightsaber). A look may now carry its own
`anatomy_note`: the node always read it, but the validator rejected it.

**Places.** New locations in every family but the home, food and shop ones: sports grounds, a ski
slope, a rodeo arena, a churchyard, a campsite, a yacht deck, a ballroom, a big top, an opera
foyer, a glasshouse, a hangar, a fire station, a stable, a subway platform, a carousel, a gas
station and more landmarks. Each is registered for season, outfits, footwear, poses and light.
Painted-face archetypes (clown, mime, Catrina, Peking opera, geisha) lead with the paint and draw no
random makeup, as Kabuki Actor already did; last in the clothes list, the paint barely rendered.
Archetypes that borrowed a stand-in (the Rodeo Rider's amphitheater, the Fighter Pilot's nowhere)
moved to the real place. New archetypes: Golfer and Baseball Player. Grand and glass-roofed
interiors (cathedral, palace, ballroom, glasshouse) no longer draw fluorescent or LED ceiling
light.

**Seeds.** The new places move random characters on every node, and the new names move the
Cosplayer node's Random pick. A `Costume only` cosplayer changes
only through the scene; `Full character` seeds move more. Family weights are unchanged, so no kind
of place became more likely.

**Gallery.** The changed archetypes, creatures and people were re-rendered, and so were the new
characters and those whose hair, head or skin clearly changed (spiky hair, Gambit, Freddy Krueger
and others). The other cosplay tiles were not: their new text was accepted with `--rehash`, so
some still show the older look. To redraw one,
`python scripts/render_gallery.py --entry "NAME" --save-originals --publish`.

## 2.15.0 - Subtle and Feral creatures, fuller costumes, and a new character batch

**Subtle hybrid shows the creature.** Sampled after 2.14.0, a Subtle centaur and stone golem were
plain people and a wolf was a tail. The form drops the creature's head and skin and used to list its
arms and legs instead, which sleeves and trousers contradict. Every creature now has a `subtle` line
(ears, horns, a patch of scales) spoken early, with only hands, wings and tail after it. Naming more
of the body is worse, not better: the model then draws the whole animal beside the person, so front
feet written as hands ("wide webbed forefeet") are dropped too.

**Feral stops describing a person.** A Feral wolf sat "with elbows on knees", a shark stood on two
legs, and a sunflower folk was an undressed person with petals. Feral now draws an animal pose, drops
the human build and an animal's upright arm and hand wording, and says "sunflower creature". The
person-shaped creatures (`PERSON_BODIED`: vampire, orc, fairy, centaur) went the other way: they keep
their clothes and limbs, and are called "adult fairy woman", because a fairy with no stated age and a
"delicate elfin head" rendered as a child.
See architecture.md -> "Feral must stop describing a person".

A centaur, satyr, naga or merfolk in "tailored trousers, in espadrilles" was drawn as a clothed person
beside the animal. In both the Feral and Anthropomorphic forms, a creature that is an animal from the
waist down now wears only the upper half of a generated outfit, without shoes, and no longer sits "with
elbows on knees". See architecture.md -> "An animal below the waist wears no trousers".

**Turnaround framing.** Turnaround pinned its framing without letting go of what that framing
refuses, so a head-and-shoulders view could also ask for "the subject small against open negative
space". Measured over 300 views: 60 pose and 42 composition clashes before, none after. The other
sheets already used `pin_framing`; Turnaround omits the field instead of redrawing it, because its
composed shot text matches no rule.

**Costumes.** The shortest costume lines were rewritten from reference images. New looks for
well-known characters: Daenerys (winter coat), Aragorn (King of Gondor), Ichigo (Bankai), Gohan (Great
Saiyaman), Riku (Keyblade Master), Draco (black suit), Angel (Archangel), Falcon (Captain America),
Princess Fiona (ogre form), and Kei and Yuri in **Dirty Pair Flash**. Mystique gets
the white comic gown as an alternate. Snake Eyes is the 1985 visor commando with the
1982 balaclava and goggles as the alternate, and Miles Morales's hoodie is now its own look. More
characters have a `costume_back`.

**Views from behind.** `costume_back` was a Turnaround feature, so the main node set to "view from
directly behind" still described the chest emblem. The swap moved into the engine and covers every
node with a framing. Sampling it showed the mask was the other half: a mask text that names its eye
lenses turned Miles Morales's head round and left hair at the nape, and Electro's star mask and chest
bolts drew him from the front. `mask_back` gives the mask its own text from behind.

**Gallery audit.** Every published cosplay tile was viewed against its current text. Most of the
wrong ones were old renders of text that has since been fixed, and were drawn again. The rest had a head,
face or hair feature at the end of the costume text, where the model ignores it: B.A. Baracus's
mohawk, Mr. Spock's ears, Marv's bandages, Rogue's white streak. Those moved to `anatomy_note`, which
is spoken before the clothes. A character whose own beard or mustache is described there no longer
also gets the stock "a neatly groomed mustache". Blackheart is now the comic's demon, not a woman.

**New characters.** Film and television (Lonette from Cool World, Dick Tracy, Jeannie, Lily Munster,
Alex DeLarge, Austin Powers, Offred, Mork, B.A. Baracus and others), cartoons (Daria, Invader Zim,
Penelope Pitstop, Space Ghost and others), anime (Senku, Pegasus Seiya, Chi and others) and games
(Kazuma Kiryu, Professor Layton, Adam Jensen, Joanna Dark, Kim Kitsuragi and others).

**Vault.** One saved file with invalid text no longer breaks the whole Vault Load list.

**Frontend.** The picker button of a node in another tab or subgraph stayed on screen over the open
graph in Nodes 2.0. The main node has a Help page (`js/docs/IdentityForge.md`); the others use the page
ComfyUI builds from their tooltips, which a hand-written file would replace. The Registry listing has
an icon and a banner (`docs/images/`).

**Seeds.** Random people are unchanged. The Cosplayer and Creature nodes' Random picks, Feral poses, and
the clothes and poses of creatures that are animals below the waist move.

**Dirty Pair Flash.** Kei and Yuri each gain a "Flash uniform" look (the 1994 redesign), written from
the official cover art: Kei's sleeveless red jacket and two-tone hair, Yuri's white and red bolero
and lilac hair. Both are 17 in that series, so the look locks 18. Kei's blonde bangs are an
`anatomy_note`, because no hair colour value holds two colours. Random characters unchanged.

Characters the source puts under 18 render as adults of 18, with the canon outfits and builds
the source shows.

A mascot described as clothes can also come out as a person looking through a costume. Jake the Dog,
Kirby, Meowth and the Duolingo Owl kept a human face whatever the mask text said, so they are now drawn as the
animal itself (`body_plan: "feral"`).

"People only" could return a Snorlax: some mascots and robots (Goofy, Charizard, Meowth, Bowser,
SpongeBob, C-3PO) carried only `covers_face`, and the filter needs `covers_body` too. They are now
marked, which also drops the stated human age from them. Minnie Mouse was marked but drew a woman in
face paint; naming a closed oversized mascot head fixed it, and the person-in-the-costume version
stays available through the mask switch (**Unmask**), so no character sits on both sides of the filter.

**Giants look giant.** The BFG, Giganta, Mothra and the other giants said
"fifty feet tall" and were drawn at a normal size. Sampled wording that works puts tiny houses, trees
and people around the feet, and calls a person a "colossal giant". Titania stands head and shoulders
above the people near her, not house-high.

**Every size on the `size_scale` control shows.** A size in words drew a normal person however it was
put. Two causes. The paragraph of face detail pulls the camera to the face, so the four extreme tiers
(`tiny`, `miniature`, `towering`, `colossal`) leave randomly drawn face, makeup and jewellery detail out
of the prose (a locked value is still said, and the JSON keeps all of it). And nothing in the picture had
a known size, so each tier now opens with a line that gives it one. For the small tiers the camera rests on the
ground and one everyday thing rises out of the frame behind the person: small things for `tiny` (a teapot,
a backpack, a camping lantern), furniture for `miniature` (a bar stool, a park bench). It suits the place and
the seed picks it. For the giants it is small cars or rooftops at the feet. The first version stood tiny
people on a book, coins or a coffee cup and miniature ones on an armchair; the size showed, but every
picture looked the same, so the object moved to the background and the place, light and floor poses came
back. The person is always alone and whole in the frame, and a towering one stands (one was sitting on
nothing). A giant hand or a second person
rendered well too and was rejected: a character must be able to have the picture to themselves.
"Miniature", "macro photograph" and "tiny figure" made people look like plastic dolls, so the text says
"real, living" and the inch-high costumes no longer mention a figure. Tinker Bell, the Smurfs, Ant-Man and
the other inch-high characters use the `tiny` text, so nothing forces flowers into their scenes. Small
characters whose own shape shows the size (Yoda, Pikachu) are unchanged.

**A black outfit no longer turns the photo black and white.** The `black monochrome` palette was voiced as
"monochrome black", which the model read as the style of the photo. It now says "jet-black".

**One face, one mask.** A full cowl written inside the costume, with eyes and hair also described,
drew Wolverine's bare face under the cowl's own eyes. He and the Rocketeer now use `covers_face` +
`mask`. A domino mask in the costume text is fine. A sealed helmet described by its visor or eye lenses
has the same problem: Black Manta, Alphonse Elric, Bo-Katan and others showed a person's face inside it.
Those now say the head is sealed in, with solid material over the nose, mouth and jaw, and most replace
"man" or "woman" with a `subject` such as "faceless masked commando". The most reliable wording
puts the helmet "in place of a head" and says what is below the visor ("only blank metal"): V,
War Machine, Zero, Reaper and the Scout Trooper needed it.

**Gloves have to be named.** Costumes that never mention hands drew bare ones, so characters who wear
gloves in canon (Boba Fett, Deadpool, Judge Dredd and others) now say so.

**Duplicates.** Dupli-Kate has her numbered comic suit and a "Three duplicates" look, and Multiple Man
is new with the same. Quasar's classic red, blue and gold costume is his main look.

## 2.16.0 - The size objects belong in the scene

2.15.0 made every size on `size_scale` show, with one object of known size per picture. Two complaints
followed: the same objects over and over (a backpack, a coffee cup or a water bottle was in more than half
of all tiny pictures), and objects that made no sense (a stack of books in an open field at night, a
lighthouse with no sea, people standing on water).

**What was tried first and rejected.** A version that replaced the object with terrain (roots, floorboards,
boulders, treetops) lost the size: on the same seeds, tiny people read as tiny in about 1 picture of 8
instead of 8 of 8, and with `location` on `None` never. Terrain has no known size. So the mechanism stays
and the objects changed.

**Every kind of place has its own things** (`data/scale_places.py`). A place is sorted by the words in its
name, so a location typed by the user is read like a built-in one. With `location` on `None` every kind's
things are open, because the model builds the scene around the thing. A place whose words say nothing
("on the moon") gets a wooden table with a teapot, a teacup or a mug: the table explains the thing.

**Each thing names the surface it is on, and the person stands there too.** The first native list still put
everything on the ground: a teacup on a living-room floor, a coffee cup on a harbor dock, popcorn in the dust
of a rodeo. Now the camera, the person and the wine glass are all on the bar top. Only what always lies
there is on the ground: a pine cone in a forest, a shell on a beach, a tennis ball on a court.

**And the thing is part of the place.** A real surface was still not enough: a water bottle on a carousel
bench, a cup on a stool, a cup on a rock, binoculars in the dirt and one huge potted plant were all rejected. So
the countryside gets a picnic (a basket, lemonade, strawberries and a flask on a blanket), a city gets a
cafe table, a garden a garden table, and nothing that grows or crawls is used. Most outdoor places and public
halls simply have no small things of their own, so a random tiny person is now drawn in a home, a cafe,
a shop, a workplace or a studio, and a random two-foot person anywhere but the countryside. This drops whole
location families, as giants already do. A locked place or `location_setting` still wins.

**A giant stands in a whole town.** Two cottages and a lighthouse at the feet look like toys, a barn and
a tractor too, and trees alone never show the size. "A whole tiny fishing village around the giant's feet" looks
like a landscape, so every outdoor place names its own town (a ski village, a desert town, an old stone
town, a city). The parked cars of 2.15.0 are gone: on a ball court they were toys, and on a street the
giant looked like a big man beside them. On the water's edge the feet are on dry shore. A giant locked indoors has
the head almost touching the ceiling, and window light no longer turns a typed marketplace into a room.

**Seven to nine feet is `large`, not `giant`.** Hulk, Hagrid, Chewbacca and the others of that height could never be drawn
indoors. They now use the `large` tier: whole-body framing, no petite build, any location.

**The thing stays with the character.** It was picked by the seed, so recalling a saved character or
drawing it from another side could swap it. It is now picked by the character and the scene.

**A small creature is not "a grown man".** Plankton and Jiminy Cricket open as what they are.

Not changed on purpose: the inch-high characters keep the engine's `tiny` phrase as their opt-in (tagging
them by tier instead would shrink a saved Yoda to a few inches), and a colossal character's own scenery
stays as written, except that "the tiny houses and trees" become those of the place. Random characters
without a size are byte-identical.

## 2.17.0 - Scale refinements and curated roster additions

**Two scale fixes from 2.16.0 renders.**
- Replaced `"toolbox"` with `"red thermos flask"` in `SCALE_PLACES["workshop"]["tiny"]` (`data/scale_places.py`):
  a toolbox can be drawn as a man-high rolling tool chest, erasing the tiny scale cue.
- Split `LOCATION_FAMILIES["transit_travel"]` (20 variants) proportionally 12:8 into `transit_travel`
  (spacious hubs, hotels, garages; weight 7749) and `transit_vehicle` (cramped vehicles, cabins,
  airplanes, taxis, elevators; weight 5166), rescaling all `LOCATION_FAMILIES` weights x5 to preserve
  exact integer weights and unchanged top-level shares. `_LARGE_BLOCKED_PLACES` keeps random `large`
  (7-9 ft) characters out of `transit_vehicle` while explicit user locks still win.

**Main node additions (`data/fields.py`, `data/constraints.py`, `data/scale_places.py`).**
- `hair_style`: `half-up bun` (`half-up`), `butterfly cut` (`barbered_shag`, masculine-excluded),
  and `caesar cut` (`barbered_crop`, `"no part"` required).
- `outerwear`: `varsity jacket`, `chore coat`, and female-only `cape coat`, gated in `OUTERWEAR_SEASONS`
  and `OUTERWEAR_BY_STYLE`.
- `location`: 9 new venues and landmarks across `food_drink` (jazz club),
  `work_industrial` (observatory dome, lighthouse lantern room), `urban_outdoor` (winter Christmas
  market), `nature_outdoor` (outdoor archery range, wooden covered bridge), `urban_landmark`
  (Sagrada Familia plaza, Gyeongbokgung Palace courtyard), and `nature_landmark`
  (Milford Sound fjord overlook). Added indoor `observatory` and `lantern room` kinds to
  `data/scale_places.py`, narrowed `palace` regex to prevent polarity collisions,
  and added `archery` to `meadow`.

**Roster additions.**
- 10 archetypes (`Basketball Player`, `Soccer Player`, `Volleyball Player`, `Archer`,
  `Cricket Player`, `Sushi Chef`, `Barbershop Quartet Singer`, `Bowler`, `Cat Burglar`,
  `Motorcycle Stunt Daredevil`).
- 13 anatomically distinct creatures (`aye-aye`, `babirusa`, `jerboa`, `hornbill`, `spoonbill`,
  `frigatebird`, `spinosaurus`, `parasaurolophus`, `sawfish`, `clockwork automaton`, `ice elemental`,
  `peryton`, `coral folk`), each with `subtle` accents and `anthro` overrides for non-humanoid species.
- 16 alternate looks (`costumes` with `costume_names` and `costume_weights: [2, 1]`) on existing
  flagship characters (Kazuya Mishima, Tifa Lockhart, Cloud Strife, Vegeta, Princess Peach, Bayonetta,
  Nami, Roronoa Zoro, Mai Shiranui, Nina Williams, Ada Wong, Hulk, She-Hulk, Black Widow, Yoshimitsu,
  and Sara Pezzini's `NYPD Detective` look).
- 22 new canon-accurate cosplayers spanning fighting games (Leroy Smith, Shermie, B. Jenet,
  Rugal Bernstein with Omega Rugal alternate, Ash Crimson, Kotal Kahn, Ashrah, Nightwolf,
  G (Street Fighter), F.A.N.G, Haohmaru, Big Band), comics/cartoons/movies (Kuzco, Kronk, Freakazoid,
  Harvey Birdman, Zorak), and mascots (The Burger King, Smokey Bear, Lucky the Leprechaun,
  Franken Berry, Jack Box), with corresponding `data/cosplay_ages.py` groups and `_CATEGORY_FRANCHISES`
  mappings. Character builds and descriptions were aligned more closely to canon on Nami, Tifa
  Lockhart, Mai Shiranui, Sara Pezzini, B. Jenet, Bayonetta, She-Hulk (also `muscular`), and
  Nina Williams.

**Dedup & lighting polish.** Removed an accidental duplicate `Sara Pezzini (Witchblade)` entry (the
existing `Sara Pezzini` ships under `Witchblade` and gained the `NYPD Detective` alt instead), dropped
two near-duplicate draft locations before they shipped (`brewery taproom` next to `brewery tank room`,
`Lake Louise` next to `alpine glacier lake`), and locked `Basketball Player`, `Barbershop Quartet Singer`,
and `Cat Burglar` to single indoor/outdoor places matching their lighting lists.

**QA review pass.** Freakazoid keeps its towering hair in `anatomy_note` alone (`covers_hair`,
no hair-length pin), Harvey Birdman sets `covers_hair` under the cowl, the new props and held
items read cleanly after "holding", and the new creatures' `subtle` lines stop repeating the
appended hands, wings, tail or eye colour (aye-aye, jerboa, frigatebird, peryton), with wording
fixes to hornbill, frigatebird, sawfish and ice elemental. The gallery gate is current: the new
entries and the characters whose gallery-visible build changed were rendered and published,
the 15 inch-high tiles redrawn after 2.16.0 (`temp/small-gallery-tiles`) are folded into the
manifest, and the rest of the shared-pool prose drift was accepted with `--rehash`.

Random characters move because of the new `hair_style`, `outerwear`, and `location` options and the
`transit_vehicle` split.

## 2.18.0 - Full-costume skin suppression, canon audit, and curated additions

**Full-costume skin and ethnicity suppression (`covers_skin`).** Masked characters covered head-to-toe in cloth, spandex, leather, or flight suits (`Spider-Man`, `Deadpool`, `Boba Fett`, `Stormtrooper`, `Doctor Fate`, `Moon Knight`, and ~67 more) previously emitted random human `skin_tone` and `ethnicity` in `Costume only` mode, and `encased` entries without a `faceless` subject (`Katana`, `Pinocchio`) kept `physique.skin_tone` in `Full character`. Added a dedicated `covers_skin` meta flag and `_SKIN_HIDDEN_FIELDS = {"skin_tone", "ethnicity"}` in `nodes/identity_forge.py` (without setting `covers_body`, so non-shell heroes keep visible build/height and stay in `"People only"`). Added conservative `_covers_all_skin` auto-detection in `nodes/identity_forge_cosplayer.py` (24 unambiguous entries) plus explicit `"covers_skin": True` on 49 additional masked full-coverage entries and two masked alternate looks (`Miles Morales`'s hoodie and `Princess Leia Organa`'s Boushh disguise); `Unmask (show face)` restores `skin_tone` and `ethnicity`, and bare-skin / open-jaw masked entries (`Inosuke Hashibira`, `Shao Kahn`) remain unaffected. Review added the remaining obvious full-coverage misses (`Ghostface`, `Red Skull`, `Snake Eyes`, `Cobra Commander`, `Cheshire`, `Electro`, `Taskmaster`, `Carnage`, `Reverse-Flash`, `Wildcat`, `Nite Owl`, `The Tick`, `Ant-Man`, `Giant-Man`, `Soldier 76`, `Kunimitsu`, `Firestorm`, `Orko`, `Rhino`, `Vanir`, `Jhin`, `Jack-O' Valentine`), scoped `Nami`'s post-timeskip tattoo to its post-timeskip looks, made `Emma Frost`'s `Diamond form` hide the hair group, closed the dome and helmet wordings for `Mysterio` and `Princess Leia Organa`'s Boushh disguise (with sleeves on the Boushh undersuit), resealed the cowl/helmet wordings and coverage for `Reverse-Flash`, `Wildcat`, `Nite Owl`, `The Tick`, `Kunimitsu`, `Jack-O' Valentine` and `Snake Eyes`, and gave `Charlotte Linlin` the stock giant wording and a `colossal giantess` subject.

**Canon audit & alternate looks (28 existing characters).** Fixed canon inaccuracies: `Mitsuri Kanroji` (plain white haori, lime-green teal-striped socks, open-chest dark uniform, whip-like pink Nichirin katana, lime-green braid tips), `Black Canary` (removed wrong blue domino mask), `Captain Marvel` (eye color brown to bright blue), `Quiet` (removed non-canon burn scars; added butterfly parasite markings and sniper rifle), `Nico Minoru` (duplicate choker wording), `Kaine` (twin reversed swords and lunar tear flower), `Rangiku Matsumoto` (white waist sash with 10th Division lieutenant armband and Haineko), `Mary Jane Watson` (replaced generic placeholder with red-heart crop top/jeans look), and `Catwoman` (goggles). Added canon-checked alternate looks (`costumes`, `costume_names`, `costume_weights`) across `Nami`, `Boa Hancock`, `Miss Fortune`, `She-Hulk`, `Emma Frost` (incl. crystalline `Diamond form` using `body_paint`), `Psylocke`, `Rogue`, `Gamora`, `Black Canary`, `Captain Marvel` (1977 Ms. Marvel & Binary), `Ms. Marvel (Kamala Khan)`, `Kaine`, `Mileena` (MKX Kahnum & MK1 royal princess), `Black Cat`, `Rangiku Matsumoto`, `Quiet` (XOF & Sniper Wolf), `Wonder Woman` (Rebirth battle skirt), `Storm` (90s white & Classic 1975), `Mary Jane Watson` (Jackpot & Spinneret), `Vixen` (JL Detroit), `Elastigirl` (Devtech & Glory Days), `Killer Frost` (Rebirth JLA), `Princess Aura` (Scarlet Mongo gown), `C.C.` (Black Knights & Pilot suit), `Caitlin Fairchild` (Classic Gen13), and `Nico Minoru` (Midnight Suns).

**Curated new additions (15 characters).** Added `Dexter's Mom`, `Karolina Dean`, `Maddie Fenton`, `Drew Saturday`, `Chedra Bodzak`, `Super Sonico` (with `Stage idol` alternate), `Empowered`, `Yuki Mori`, `Ishtar` (`Fate/Grand Order`), `Francis Drake` (`Fate/EXTRA`), `Iroha`, `Vanessa Z. Schneider`, `Hekapoo`, `Charlotte Linlin` (`giant` scale, `ELDER`), and `Honey` (`Space Dandy`), mapping 8 new franchises in `_CATEGORY_FRANCHISES` and adding 6 entries to `data/cosplay_ages.py` with exact ages pinned for `Super Sonico` (18) and `Drew Saturday` (38). Review pulled canonical details from the reference art: `Francis Drake`'s bright blue eyes and crimson-and-black open coat with white trousers, `Maddie Fenton`'s blue rubber jumpsuit with black gloves, boots and belt, red-lens goggles, auburn hair, violet eyes and slim build, `Charlotte Linlin`'s white cape and dark blue heels (her prop toggle swaps the `Napoleon` hat for the cutlass), and source physiques for `Drew Saturday` (average height, slender pear-shape hips) and `Ishtar` (full hips); `Dexter's Mom` is a tall hourglass figure with a very large bust and very full hips. Confirmed `Ginormica` and `Go Go Tomago` already ship (no duplicates added). Recorded declined candidates (nudity/minimal-garment, ordinary modern dress, duplicate Witchblade armor silhouette, and list-survey deep cuts) in `docs/suggested-additions.md`.

Random characters (plain node) are unchanged; Cosplayer Random picks move due to the 15 new characters.

## 2.19.0 - One mask toggle, canon faces, and queueing every look

**Mask-only looks folded into the toggle.** Looks named for a mask were checked one by one.
Same outfit with or without the mask, so the look is gone and the `mask` toggle does it:
`Spider-Gwen` (`Masked`), `Gabimaru` (`Masked`), `Big Bertha` (`No mask`). Really different
outfits, so renamed: `Medusa` `Masked metallic suit` to `Metallic violet suit`, and the Pink
Guard's `Triangle mask` / `Square mask` to `Triangle soldier` / `Square manager` (the shapes are
ranks: circle worker, triangle soldier, square manager). `Medusa`'s old name still loads, in
saved workflows and API prompts (`_RENAMED_LOOKS`). **Changed on purpose:**
`Spider-Gwen` and `Gabimaru` now wear the mask by default, because "Default" means mask on for
every other character; pick *Unmasked (show face)* for the bare face. New key
`unmasked_costume` covers a mask that lives in the costume text.

**Clearer toggle wording.** The dropdown reads *Default (mask on, if any)* / *Unmasked (show
face)*. Only the label changed (`getOptionLabel`); the stored values are the old ones.

**The canon face under the mask.** *Full character* unmasked showed a random face on Batman or
Boba Fett. Masked entries now carry the secret identity's hair, eyes and facial hair in
`physique`, plus `unmasked_face` for scars and burns, and fitting ages for the sealed suits
(Darth Vader, Iron Man, Isaac Clarke and others). Checked against the characters' wiki
infoboxes; a few rest on general knowledge, and a trait no source gives is left random.
Characters whose face is never shown (Judge Dredd, V, the Stormtrooper) stay random. Measured
by comparing the prose of the whole roster before and after, masked and unmasked, in both look
levels: only the intended entries moved.

**Queue all looks.** A picker card with alternate looks has a button (and the L key) that queues
one run per look, then restores the character and costume.

**Catwoman.** The `Golden Age gown` look is replaced by the definitive `Golden Age` one: short-sleeved
purple dress, open-faced purple cat-eared cap, high-collared green cape, green gloves and boots, wavy dark
hair past the shoulders.

**One Pink Guard.** The roster had `Pink Guard` and `Pink Guard (Squid Game)`. The second one's
text (closer to the show, with the rank looks) now ships as `Pink Guard`. The suffixed name is
gone with no alias, by the maintainer's choice; a workflow that saved it must pick again.

**Human versions of the mascots.** For a full mascot suit *Costume only* and *Full character*
look nearly the same, because the suit hides the person. Well-known mascots people really dress
up as (Minnie Mouse, Hello Kitty, Pikachu, Sonic and others) have a `Human version` look: an
ordinary person in the character's clothes, with an ears headband or hat and makeup.
*Costume only* was not redefined for them: it means "random person in the costume" everywhere
else, and every saved mascot workflow would have changed. For the same reason a seed roll (*Random look
(by seed)*, a Random character) never picks a human version; choose it by name or with *Queue all
looks*. The exception is `random_pool` on *People only*: that filter now includes these mascots and
draws the human version. See architecture.md -> "Choosing a look".

**Looks redrawn from reference art.** `Titania`, `Poison Ivy` and `Binary` were checked against
comic pages and game screenshots, not descriptions, and every look was test-rendered.
- `Titania`: the main look was a purple-and-white suit found in none of the art. It is now the 1984 one (purple
  mask, purple long-sleeved suit with spiked arms, jagged gold belt, purple boots), with blue eyes
  and copper hair. Looks: `Wrestling leotard`, `Spiked armor` (Black Bolt #8), `Gamma Flight`,
  `Street glam` (She-Hulk #1, 2022). The Gamma Flight uniform is black and green, not purple and gold.
- `Poison Ivy`: `Arkham` was a leaf bodice; it is now the Arkham Asylum inmate shirt. New `Silver Age` and
  `New 52` (human skin, from `physique`, which the green paint overrides elsewhere), `Queen Ivy` and
  `Road trip`. Left out as repeats of a shipped look: Post-Crisis (the Silver Age leaves again), The Long
  Halloween, Hush / Gotham City Sirens (`Classic leaf leotard`) and Rebirth (the main look).
- `Binary`: the main look is Carol Danvers' form (Uncanny X-Men #164), now with white flame-edged
  gloves and boots; the being made from her power
  (Captain Marvel #34, 2021) is the look `Energy being`. Captain Marvel's own look of that name showed neither,
  so it is now `Cosmic power-up`; the old name still loads.
- `Spider-Woman (Julia Carpenter)`: the main look is the classic suit from the comics (white-lensed
  half mask, spider emblem, long white gloves and thigh-high boots); the old main look is `Web-line suit`.
  Copper hair and blue eyes, not brown and brown.
- Removed as near-copies of the main look: `Living vines` (Poison Ivy) and `Purple leotard`
  (Titania). Titania's `Spiked wrestler` is replaced by the new main look. A
  workflow that saved one of these gets the main look and a log line.

Random characters (plain node) are unchanged. *Random look (by seed)* picks differently for
`Spider-Gwen`, `Gabimaru`, `Big Bertha`, `Titania`, `Poison Ivy` and `Binary`, whose number of looks
changed, and for Julia Carpenter, whose two looks swapped places. A Random Cosplayer pick shifts because the roster has one entry fewer, and under
*People only* also because the mascots with a human version joined.

## 2.20.0 - canon ethnicity, and looks that change the body

### Why Wednesday came out East Asian

`Full character` locked her pale skin and black hair and said nothing about ethnicity, so the model
chose a face per seed. Five wordings over three seeds: "Caucasian" and "Spanish" both fixed the seed
that failed, and "Spanish" is the canon reading through Gomez. The gap was roster-wide, so the fix is
a table (`data/cosplay_ethnicity.py`), not one entry. A before/after diff of every character, look,
level and mask state showed the ethnicity word as the only change, in `Full character` only.

### Emma Frost's Diamond form and Gamora

Emma was our wording. The crystal was the last clause of the garment list, so the head kept blonde
hair and human skin in three of three seeds. It now uses the Colossus pattern: the head is a `mask` of cut
diamond with the hair carved from it, plus a per-look `subject`. Gamora was green in nine of nine
renders with the old and the new wording, so the misses there were the model. Her skin now leads the
sentence in all three looks instead of sitting between the boots and the hair, which is the strongest
place the text can give it.

### Giganta

Every look is a two-hundred-foot giantess: above the thirty-metre animated size and inside the
"several hundred feet" the comics give her. Where the published art and a written description
disagreed, the art won: the 2006 catsuit has long black sleeves and gold boots, and the
1960s look is a blonde in a leopard one-piece.

Costume text about her size was not enough: seated, crouching or leaning, she filled the frame and read
as a large woman beside small houses. A pinned standing pose plus "a whole tiny town around the feet, its
rooftops only reaching the ankles" showed the size in every seed tried. The pose sits in `physique`, so
it applies to every look and only in `Full character`.

### Looks

Reference art decided each one. Red She-Hulk (Betty Ross) is her own entry because she is a different
person. Her Fear Itself look follows the art (glowing runes and a runed greatsword); no published image
shows a horned gold armor. Characters that gained their first alternate look roll it in workflows saved
before 2.13.0, as before.

An empty `prop` on a look means empty hands (Red Harpy has no use for the entry's sword).

### Declined

See `docs/suggested-additions.md` -> "Decided against".

## 2.20.1 - faster characters, faster tests

CI took 12 to 22 minutes per run, nearly all of it the unittest step (10 to 20 minutes on each leg).

**Cause.** The suite is seed sweeps (about 145,000 generated characters), so its cost is the cost of
`generate_character`. Profiling put about 90% of that in `_apply_constraints` and
`_live_exclusions`, which walked all 4,347 constraint rules for every pass and every re-pick, though a
character triggers a few dozen. The list had grown with the location rules (3,358 of them).

**Fix.** `data/constraints.py` indexes the rules by trigger, field and target. Rules still fire in
list order, including ones armed or disarmed by an earlier rule in the same pass, so no seed
moves: 23,976 characters (plain, every wardrobe, 6,000 random lock sets, and every cosplayer,
archetype and creature) gave identical prose, JSON and warnings before and after. The gallery hashes and
marginals baseline did not change either. `tests/test_rule_index.py` compares the index with a plain scan.

**Also.** `scripts/run_tests.py` runs the suite on every core. `render_gallery.py` builds each node's
schema once instead of three times per roster entry. Of 1,137 tests, two went: one repeated the full
gallery check another test makes, one was a copy of a vault test. No seed count was lowered.
CI no longer runs on a push to `main`: 37 of the last 40 pushes bumped the version, so the publish
gate ran the same jobs on the same commit.

**Declined.** Running only the tests a diff touches: a value in `data/` can move any field of any
character, so the diff cannot say which sweeps are safe to skip. Sharing generated characters between
tests: over half the calls repeat, but several tests patch the data tables, and a stale shared result
would hide a real failure.

## 2.21.0 - the picker keeps your place, a view of every look, more looks

### The picker lost its place

Reported: after **Queue all looks** the list scrolled by itself, and closing and reopening the picker
sometimes went back to the start. Reproduced in Chromium against the old code:

- **The jump on queueing** came from focus. Re-highlighting the card, or a `mouseenter` fired because
  the list moved under a still pointer, scrolled that card fully into view: 60 to 240 px on the button,
  up to about 100 px on a plain hover near an edge.
- **The reset on reopening** was the grid being rebuilt from the top and then scrolled only if the node's
  current pick was in the filtered list. 8,000 to 13,800 px went to 0.
- The preview toggle and the star had the same cause.

After the fix all of these measure 0 px. How it works is in docs/architecture.md -> "Keeping the place".

### Seeing a look before rendering it

The picker's **See looks** view and the `gallery/looks/` page show every alternate look with its outfit
text, and its picture once rendered. The renders are optional (`OPTIONAL_KINDS`): 292 looks predated the
gallery, and a red build until all were rendered would have blocked every release.

### Size limits

Asked and measured: nothing in the nodes is near a limit. Numbers are in docs/architecture.md -> "How
large the roster can grow". The picker's search index was the only budget nearly used up (99.7% of
1.5 MB); dropping the text it repeated brought it to 1.39 MB before this release's additions.

### Looks and characters

27 well-known characters gained their first alternate look (weights 2 to 1, so the main look still leads
the per-seed roll). Workflows that roll the look by seed can now draw it, as in 2.20.0. Ten characters were added:
Karl Heisenberg, Plain Doll, Obanai Iguro, Gyomei Himejima, Okarun, Dolores Umbridge, Thranduil,
Gabrielle, Melinoe and Pomni.

**Checked against the character wikis, then corrected.** The first draft was written while the wikis
were unreachable, and the pictures showed how far a search summary can be trusted: 26 of the
35 new texts changed, some wrong and some only thin. The ones that would have rendered as someone else: Doc Brown's
2015 coat goes with yellow trousers and a red shirt, Dolores Umbridge wears a tweed dress with a
burgundy velvet bow, Tiana's collar is yellow, the Plain Doll's neck scarf is red, transformed Okarun is
barefoot in a ragged red-lined coat, Katara's Painted Lady robe is maroon, and Katniss's breastplate is
blue-black. **Look at pictures before writing a costume.** Two looks were swapped for ones a picture
confirms: Loki wears the prison jumpsuit, and Cersei the crimson gown with the brass breastplate.

Han Solo's parka is dark brown (maintainer's note): the garment is brown and only the blue lighting on
set makes it look navy. Pictures from the maintainer settled Rapunzel's short hair (a pale lavender-pink gown and a
tiara, not the purple dress a summary gave) and Eowyn's white gown.

The same check cleared two parked candidates: Melinoe (Hades II), and Nico Robin after the timeskip as an
alternate look. Eleven's season 3 clothes are plaid shirts and plain tees, so that one was declined.

Nothing was added to the archetypes or creatures: the candidates all fell under an existing
"Decided against" bar.

### More cuts and cloths in random outfits

46 more outfit phrases carry a slot, so one phrase now comes in several cuts or cloths ("a floor-length
satin gown", "... velvet gown"). Measured over 5,000 seeds: 4,507 characters are identical, 489 change only
the cut or cloth, 4 change something that follows from it (a pose or a tattoo placement).

### New makeup, colour pairs and patterns, and prints kept off leather

Four colour pairs, three patterns, five eyeshadows, three lip colours and fourteen garments joined the main node,
weighted so the everyday values stay the common ones (each new colour pair about 3%, black lipstick 0.4% of
women). Black lipstick needs a gothic, editorial or club makeup look **and** streetwear, edgy, cocktail or evening
clothes: with the makeup rule alone, 38 of 53 landed on everyday clothes (a cashmere crewneck, mom jeans). A `wine`
lipstick was dropped before release as too close to `berry` and `deep red`. **Every seed from before this release
draws a different random character**, and most gallery images of archetypes, creatures and people no longer
match their text.

Found on the way: a print landed on leather, suede, vinyl or corduroy in 63 of 5,000 characters ("a plaid
leather biker jacket"); `PRINTLESS_LEAD_RE` stops it. `PATTERN_LEAD_RES` keeps herringbone,
tropical prints and colour blocks on garments that come in them (herringbone mom jeans and a tropical-print hoodie
were drawn), and a colour block names two colours. A locked pattern still goes on anything. Jeans take no print either. The Outfit Sheet stood a character up in the back seat of a
taxi; where a kept place refuses the pinned pose they now keep their own.

### The second batch: 143 characters, and 37 looks for characters already here

Asked for by the maintainer, by name for Grand Theft Auto, Jujutsu Kaisen, the fighting games, the Absolute
DC cast and Kingdom Come. Every costume was written from pictures on the character wikis, not from a summary.

- **Grand Theft Auto is a new franchise.** Its cast wears everyday clothes, which the roster's usual bar
  (Jessica Jones) turns away; the maintainer asked for them. The Grand Theft Auto VI cast (Jason, Lucia, Mandy,
  Boobie Ike, Bae-Luxe, Roxy Rashad) comes from the official artwork and screenshots on the wiki. Four supporting
  men in plain shirts (Cal Hampton, Dre'Quan Priest, Raul Bautista, Brian Heder) were drafted and dropped.
- **Two declines were reversed.** Rain wears his purple-and-gold hooded court dress, not the 1990s recoloured
  ninja. Superman's Kingdom Come look carries his age and grey hair since a look may set its own
  `physique` (2.20.0), which is what made it a repeat of the main look before.
- **`Cassandra Cain` / Absolute, `Scorpion` / Mortal Kombat 1 and `Suguru Geto` / Student years** each
  replace `subject` or `physique`. Without that the unmasked look still said "faceless", kept the hidden hair of
  the masked one, or stayed 33 years old at school.
- **Uraume (Jujutsu Kaisen) was left out**: their gender is not stated in canon and an entry needs one.

### Big Barda, and the DC Bombshells looks

Barda's main text ("a cape with cosmic designs", no helmet) matched no version of her. It now has the blue
scale mail on the arms and legs, the gold plate, the red cape and the winged helmet with a red crest.

**DC Bombshells** is DC's 1940s pin-up line (statues from 2013, variant covers, a comic). Its designs are full
redesigns, so thirteen characters gained one. All were written from pictures. Batgirl, Harley
Quinn and Catwoman first rested on costume guides, and the 2014 covers showed all three texts partly wrong
(Batgirl's yellow is a bust panel, Harley wears green denim shorts).

The same pictures showed two main costumes were wrong: Power Girl's cape is red, not blue (her belt is drawn
red or blue; the text keeps red), and Zatanna's waistcoat is gold, not red. Power Girl also gained four earlier outfits
and Big Barda her red training two-piece.

### The person, not only the costume

Every new character's body, eyes, hair and ethnicity was compared with the wiki's fact box, and each masked one was
read with the mask off in `Full character`. Nineteen had no eye colour, hair or scar recorded under the mask (Black Mask's
burned skull, Mayuri's blue hair and gold ear cones, Spider-Man 2099's red eyes, The Lizard's Curt Connors). Also wrong:
Wiccan, Havok and Elsa Bloodstone's eyes, Ocean Master and Red Guardian's hair, the heights of Superboy, Lucia and Carl
Johnson, and the Absolute Catwoman, who is a brown-skinned Cuban woman with short black curls. **A face under a mask is invisible
in every default render, so nothing but this check finds it.** A head that is the character (Doomsday, Dormammu, Jogo,
Red Tornado) has nobody underneath and records no face.

`DC (Teen Titans)` held three characters while the other Titans sat in `DC`; the two are one franchise now.

### Props, powers and builds

A second pass over the roster asked three things of each character:

- **Is the object they are known for a `prop`?** Added for Toji, Choso, Mayuri, Batman Beyond, Carrie Kelley,
  Spider-Ham, Lady Deadpool, Jason and Lucia. Lady Deadpool wears her katanas, so she has a `prop_costume` without them.
- **Is the power in the picture?** A light effect, as the last words of the costume, for Isla, Claudio, Azwel, Geras,
  Kolin, Kashimo, Jogo, Captain Atom, Red Tornado, Havok, Clea and Wiccan. **A power at the hands lost them to "hands
  clasped" or "hands in pockets" in about one picture in six**, older characters included; `_HAND_POWER_RE` now drops
  those poses (tests/test_revision_151.py). Some cosplayers' poses move for it.
- **Is the build right?** Power Girl, Big Barda, Mandy, Blue Mary, Vanessa, Mature, Luong, Eliza and Lucia Morgan. Of the older
  adults, Lady Dimitrescu, Poison, Crimson Viper, Rose, Christie, Baiken, Selvaria Bles, Ragyo Kiryuin and EVE were
  "slender"; Laura Matsuda and Rainbow Mika had no bust. The Street Fighter wiki lists official measurements.

The two Real Dimez wear their outfits from the official art; Bae-Luxe keeps the studio jacket as the main look. The
picker index passed the 1.5 MB its test allowed, so the limit is 2 MB (architecture.md -> "How large the roster can grow").

### Back views, the picker's speed, and long render runs

- 127 more costumes say what their back looks like (`costume_back`), and 19 masks (`mask_back`): the chest emblems, badges
  and long coats left on the list. A costume whose emblem is on a belt, a shoulder or a hat was left alone.
- The picker skips cards that are off screen (architecture.md -> "Off-screen cards are not laid out").
- `render_gallery.py` was run against a stand-in ComfyUI that died and came back. It lost the job, raced through the rest
  of the list as failures, and a half-written manifest read as empty; architecture.md -> "A long run looks after itself".

### The older characters' props, powers and builds

The same three questions, put to the 2,366 characters that were already here:

- **Props** for about 200, only where the official art nearly always shows the thing: most of Overwatch had no weapon,
  and nor did Boba Fett, the Punisher, Loki, four of the Demon Slayer swordsmen or the Survey Corps. Reaper and Soldier 76
  had theirs written into the clothes. A look the prop does not suit switches it off (`prop: ""`).
- **Powers** at the hands of 23: Scarlet Witch, Doctor Strange, Starfire, Captain Marvel, Shego, Elsa, Katara,
  Palpatine, Natsu, Azula and others. Jean Grey as Phoenix and Dark Phoenix has the firebird
  behind her, and a "no fire" look of each; Marvel Girl, Magneto and Raven stay plain on purpose.
- **Builds**: a bust for 49 adult women drawn or measured that way (the Dead or Alive and One Piece wikis list official
  figures; characters who may be minors were left alone), and `muscular` for 17 men such as Hulk, Broly and Zangief.
- **A pair of pistols, a rifle, a bow or a launcher fills both hands**, but the engine only knew it from the words "in
  each hand", so Pharah could draw "making a finger heart". `_TWO_HANDED_PROP_RE` drops the one-handed poses. This moves
  the pose of some characters who already had such a prop.

**A hat is in the way of the hair.** Sherlock Holmes, Ness and the Construction Worker drew "running one hand through the
hair" in a cap or a hard hat. `_performable_poses` now reads headwear in the outfit and the accessories as hidden hair.

**No alcohol either.** The rule was "no tobacco, alcohol or drugs", but the check knew only tobacco and drugs. Gone:
Malory Archer's scotch, the Sea Captain's pipe (now a spyglass), the Winemaker's tasting glass (now grapes), the Tribal
Shaman's smoking herbs (now a rattle), Haohmaru's sake gourd (now a plain gourd), and the
beer mug, wine glasses, cocktail glasses and pill bottle that showed the size of a tiny person. The maintainer kept
the Sommelier's wine and the Bartender's shaker (`_DRINK_ALLOWED`) and the bars, pubs, nightclub and vineyard among the
locations.

### What to render first

The riskiest new wording. If these come out well, start the long run:

```bash
python scripts/render_gallery.py --kind cosplay --missing --stale --save-originals \
  --entry "Isla" --entry "Azwel" --entry "Geras" --entry "Kolin" --entry "Jogo" --entry "Hajime Kashimo" \
  --entry "Captain Atom" --entry "Red Tornado" --entry "Clea" --entry "Wiccan" --entry "Doctor Strange" \
  --entry "Elsa" --entry "Katara" --entry "Shoto Todoroki" --entry "Emperor Palpatine" --entry "Yusuke Urameshi" \
  --entry "Tracer" --entry "Zarya" --entry "Junkrat" --entry "Inosuke Hashibira" --entry "Renji Abarai" \
  --entry "Kurumi Tokisaki" --entry "Venti" --entry "Tintin" --entry "Pyra" --entry "Kurapika" --entry "Quan Chi" \
  --entry "Power Girl" --entry "Mandy (GTA VI)" --entry "Big Barda" --entry "Boa Hancock" --entry "Hulk" \
  --entry "Bae-Luxe" --entry "Roxy Rashad" --entry "Doomsday" --entry "Mikasa Ackerman" --entry "Jean Grey"
python scripts/render_gallery.py --kind people --stale --save-originals
```

The first is 37 characters: powers at the hands, hard-to-hold props, builds. The second is the 23 people, which carry the
new makeup, patterns and garments.

### Looks that had been parked for a picture

The maintainer supplied pictures for most of the parked looks: Mr. Knight, Elektra as Daredevil, Ryu and Ken in
Street Fighter 6, and Kazuya in Tekken 8 and Tekken 6. Robbie Reyes is an entry of his own, being a different
person from Johnny Blaze.

- The "Malice" picture is Polaris possessed by Malice, whose hosts wear a cameo choker, so the look is on Polaris.
- The Tekken 6 picture sent for Nina shows Anna, in her leopard coat.
- The Invisible Woman's own Malice, Nina in Tekken 8, and Jason and Lucia's store robbery come from the wikis.
- Big Barda does wear an eyepatch in Kingdom Come. The one panel found shows her from the shoulders up, so the look
  names nothing below the breastplate.
