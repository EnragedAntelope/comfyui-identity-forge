# Roster backlog

Three sections, and only three:

1. **[Under consideration](#under-consideration)** — candidates with a real case behind them.
2. **[Decided against](#decided-against)** — closed, with the reason. Do not re-propose.
3. **[Still to consider](#still-to-consider)** — open questions with no decision yet.

This file is a **backlog**, not a changelog. It does not record which release something
shipped in — `git log` does that. Reusable rules learned while curating live in
[architecture.md → "Adding a character — curation checklist"](architecture.md), not here.

**Before adding anything, grep the live keys.** `validate_data.py` catches an exact
repeated dict key and a same-franchise pair where one name extends the other *and* their
costumes overlap >= 40% (this caught "Violet" + "Violet Parr"). Neither catches a
duplicate filed under a genuinely different name.

**The bar:** genuinely iconic, broadly recognizable, and with a real canonical *worn
look*. No deep cuts. A character with no describable garments is not a roster entry —
that is what the Creature node is for.

---

## Under consideration

**Engine and UX backlog** (found in the 1.6.0 review; its five fixes shipped in 1.7.0, and the
tight-shot legwear, free-text `held_item` and expression-sheet rows in 1.10.0, see
`docs/history.md`):

The gaze field and the noun-expression article both shipped in 2.0.0; the two items from the
2.5.0 picker-search review (Queue random, plural search) shipped in 2.8.0. Nothing open here.

The fighting-game candidates parked at 2.9.0 shipped in 2.10.0 (King, Chizuru Kagura,
Setsuka, Pai Chan, Sarah Bryant), settled from reference images; Kage-Maru is declined below.

**Settled at 2.21.0 from reference images:** Melinoe (Hades II) and Nico Robin after the timeskip shipped.
Eleven's season 3 look is declined: plaid shirts and plain tees, ordinary modern dress.

**Researched and skipped — do not re-survey.** Valorant, Apex Legends,
Monster Hunter, Skyrim, Splatoon, FNAF, Among Us, Minecraft, Mortal Shell. Each is an armoured,
abstract or mascot silhouette
that would render as something generic without the name doing the work — the same
reason Ryze, Swain and Viktor were declined below.

> **Destiny left that list at 1.2.0**, on a character rather than a franchise
> argument. The skip reasoning is about *Guardians* — helmeted, armoured, generic
> without the name. `Mara Sov` is none of those: the Awoken Queen is bare-faced, with
> pale lilac-grey skin, white-silver hair and an ornate white-and-gold gown-armour
> with a rayed crown headdress, and reads as herself at silhouette scale. The rest of
> the franchise stays skipped.
>
> This also removed a real contradiction. `_CATEGORY_FRANCHISES` mapped `Destiny`,
> `Skyrim` and `Five Nights at Freddy's` while this list said all three were skipped
> and no entry used any of them. 1.2.0 deleted the `Skyrim` and FNAF mappings and made
> `Destiny` live, and the new bidirectional gate in `tests/validate_data.py` means the
> map can no longer disagree with the roster in either direction.

> **Animal Crossing, Undertale and Cuphead were removed from that list at 0.98.0 and
> shipped**, on the same argument as Warhammer 40K below: the skip treated whole
> settings as uniform silhouettes, but these three shipped characters whose look reads
> without the name doing the work — skull-grin faces on bare bone (`Sans`, `Papyrus`,
> the Jack Skellington route), a porcelain cup head AS the mascot mask (`Cuphead`), and
> a tartan-dress shih tzu (`Isabelle`).

> **Warhammer 40K was removed from that list at 0.88.0 and shipped.** The original skip
> treated the whole setting as uniformly armoured silhouettes. That is true of two of the
> four that shipped (`Space Marine`, `Sister of Battle`, which take the settled
> `covers_face` + `mask` route), but not the other two: `Tech-Priest` is hooded robes and
> augmetics and `Commissar` is a greatcoat and peaked cap — cloth silhouettes that read
> correctly without the name doing the work. That is the new argument; the rest of the
> skipped list still stands on the old one.

---

## Decided against

Closed with a reason. Reopen only with a **new** argument, not a repeat of the request.

### Engine and UX

| Candidate | Why |
|---|---|
| A negative and/or tags output | Maintainer: not needed. (The subject/scene half of the same row shipped at 1.8.0 as `subject_text`.) |
| An on-node readout of the resolved prompt | Maintainer: not needed. |
| Saved picker searches (a remembered list of frequent filters) (2.5.0) | Maintainer: not wanted. |
| Hair-colour and era filters in the picker (2.5.0) | Maintainer: not wanted; word search covers them. |
| A pair / group node (two or more resolved characters in one prompt) (2.3.0 plan) | Maintainer: deferred, not refused. Most current t2i models blend or swap traits between two described people in one prompt, so the output would not match the characters. Reopen if models hold separate subjects reliably. |

### Individual characters

| Candidate | Why |
|---|---|
| She-Hulk in the S.H.I.E.L.D. catsuit, Future Foundation suit, A-Force kit, all-purple swimsuit, black-and-gold containment suit | **Declined at 2.20.0 (looks).** Generic team uniforms or a recolour of the shipped leotard / Fantastic Four look. No published art of the containment suit could be found; reopen with a source image. |
| Giganta as frail Doris Zuel in a lab coat, the 1944 college blouse and skirt, prison jumpsuit | **Declined at 2.20.0 (looks).** Ordinary clothes on an ordinary-sized woman; every Giganta look is a giantess. |
| Red She-Hulk in horned gold-and-crimson armor, the rockabilly and tactical game outfits | **Declined at 2.20.0 (looks).** No published art of the armor; the game outfits are ordinary clothes or a recolour of the main suit. |
| Absolute Joker, Black Canary, Penguin, Lois Lane, John Stewart, Hal Jordan, Two-Face | **Declined at 2.20.0 (looks).** Plain clothes, or the same split suit Two-Face already wears. |
| Absolute Green Arrow | **Declined as a look at 2.20.0.** He is a different person; a new entry would need its own case. |
| Batman (Flashpoint), Captain America (Nomad) | **Declined at 2.20.0 (looks).** The first repeats the main look with a longer coat; no clear reference was found for the second. (Superman's Kingdom Come look, declined here too, shipped at 2.21.0 with his older face.) |
| Absolute Cheetah, Brainiac, Mr. Freeze, Alan Scott, Guy Gardner, Jessica Cruz, Ra's al Ghul, Firefly | **Declined at 2.21.0.** Plain clothes, a monster with nothing worn, or no full picture found. |
| Big Barda, Kingdom Come | **Parked at 2.21.0 (looks).** No source found for the eyepatch often given to her there (that is the Ame-Comi pirate figure). Reopen with a picture. |
| Big Barda in the Birds of Prey, New 52 and Dawn of DC armor | **Declined at 2.21.0 (looks).** Each is her main armor with small changes. |
| Bombshells Supergirl, Stargirl, Raven | **Declined at 2.21.0 (looks).** Pin-up and burlesque outfits on characters this roster lists as teenagers. Not a sourcing problem. |
| Bombshells Enchantress, Hawkgirl, Power Girl, Poison Ivy | **Parked at 2.21.0 (looks).** Real designs with thin sources; Poison Ivy's is lingerie. Reopen with a picture. |
| Power Girl: chained armor, S-shield leotard, grey armor, red leather jacket; Tanya Spears | **Parked at 2.21.0.** Seen in one line-up drawing; the first four sit close to her main or New 52 look, and Tanya is a character of her own. |
| Kingdom Come Shazam, Power Girl, Aquaman, Spectre | **Declined at 2.21.0 (looks).** Too close to the main look, or no clear full-body picture. |
| Mr. Knight, Elektra as Daredevil, Malice, Robbie Reyes, Ryu and Ken in Street Fighter 6, Nina and Kazuya in Tekken 8 | **Parked at 2.21.0 (looks).** Good candidates, but no full-body picture could be checked. Reopen with one. |
| Druuna, Princess Teegra (Fire and Ice) | **Declined at 2.18.0.** Defined by nudity / tattered scraps or a minimal fur string-bikini with no stable SFW worn look; same bar as Naga the Serpent, Cutie Honey and Record of Ragnarok. |
| Kate (Inner Workings), Zhalia Moon (Huntik: Secrets & Seekers), Alex Wilder, Gertrude Yorkes, Molly Hayes, Chase Stein (Marvel Runaways) | **Declined at 2.18.0.** Ordinary modern streetwear / casual teen dress once the name is gone (the Jessica Jones bar). `Nico Minoru` and `Karolina Dean` carry the Runaways. |
| Masane Amaha (Witchblade) | **Declined at 2.18.0.** Bio-mechanical Witchblade armor spiraling from a right-arm gauntlet with a red eye gem duplicates the shipped `Sara Pezzini` silhouette in different colours. |
| Linda Flynn-Fletcher, Trudy Proud, Roxanne Ritchi, Janice Templeton, Linda Gunderson, Gloria, Stella, Mei Mei, Peg Pete, Rebecca Cunningham, Gazelle, Disgust, Aunt Fanny, Ice Age animals, Leina Vance, Ryobi, Yomi, Satellizer el Bridget, Raynare, Volume, Hailey Scott, Claire Harvey, Kazuki Kazami, Frolaytia, Kanaka, Mary Steinberg, Rebecca Bluegarden, Xenovia, Angela Balzac, Reigen Arataka, Gautaman | **Declined at 2.18.0.** Ordinary modern dress, generic animals / funny-animal mascots, school-uniform repeats, lingerie/ecchi-only looks, or deep cuts below the roster's recognition bar. (`Sheryl Nome` was already declined at 2.15.0; `Ginormica` and `Go Go Tomago` already ship.) |
| Zira, Lestat, Rose DeWitt, Sheryl Nome, Yuko Ichihara, Powerline, the Prince of Persia, the Gatchaman team, Haruhi Suzumiya, Mrs. Doubtfire, the Tramp | **Declined at 2.15.0.** Each is ordinary or period dress, has no one stable look, or repeats a shipped silhouette once the name is gone. |
| Katsuhiko Jinnai, Makoto Mizuhara, Nanami Jinnai, Princess Fatora, Alielle Relryle, Nahato, Kiriya, Masamichi Fujisawa (El Hazard: The Magnificent World) | **Declined at 2.12.0.** Makoto, Nanami and Jinnai wear ordinary school clothes and Fujisawa a teacher's suit; Fatora is Rune Venus's palace look on Makoto's double, and the rest are supporting robes. The Priestesses, Ifurita, Rune Venus, Queen Diva and Galus shipped and carry the setting. |
| Ura, the Bugrom soldiers (El Hazard) | **Declined at 2.12.0.** Ura is a cat worn as armour with no look of its own; a Bugrom is the giant-insect silhouette the Creature node already covers. |
| Naga the Serpent, Cutie Honey (2.12.0) | A string-bikini costume and a transformation defined by nudity. Off the roster's bar whatever the recognition. |
| Leonidas, Westley, Satine, Teal'c, Nicholas D. Wolfwood (2.12.0) | Each is a shipped archetype or a plain suit once the name is gone (Spartan, a black-masked swashbuckler, a showgirl, green fatigues, a black suit with a prop). |
| Rei Ayanami (plugsuit), Scarlet Witch (extra look) as `costumes` alternates (2.12.0) | Rei's own entry covers the plugsuit question; another Wanda look adds a red outfit to a red outfit. |
| Alicent Hightower (House of the Dragon) | **Declined at 2.7.0.** A green Westerosi court gown: Cersei's gowns and the Medieval Monarch archetype already cover the silhouette, and the star pendant is too small to carry her. |
| Lucky Chloe, Kana Arima, Akko Kagari | **Skipped by the maintainer at 2.7.0.** |
| Anxiety (Inside Out) | **Declined at 1.8.0 on the render bar.** The look is a teal turtleneck, high trousers and boots over bright orange skin, and the model could not hold it: two renders kept pale human skin (the orange only reached the hair) and spread the teal from the sweater onto the trousers and boots, so the tile read as a pale redhead in a teal outfit. Body-paint wording that works for a single-colour figure (Megamind's blue) fails when a second saturated costume colour is present. Reopen with a costume that is not a second saturated colour, or if the model's skin-colour handling changes. |
| Kliff (Crimson Desert) | **Revisited and DECLINED at 1.4.0.** The original reason was wrong: Kliff is a *fixed* protagonist (set face, body and voice, the Geralt model), not a vendor-built one -- only his hair, facial hair, tattoos and outfit *colours* are customizable. The decline stands on the other half: his equipment and clothing are explicitly "highly customizable", so there is still no single canonical outfit to describe, and what is left -- a bearded man in fantasy leathers -- is the silhouette `Geralt` and `Conan the Barbarian` already carry. Reopen only if a marketing-canonical outfit becomes the settled default look. |
| Alt Cunningham, Goro Takemura, Rogue, Hanako Arasaka, Kerry Eurodyne, Dorio, Faraday (Cyberpunk 2077 / Edgerunners) | **Considered and declined by the maintainer at 2.2.0.** Proposed as the rest of the Cyberpunk cast after the 2.2.0 batch; not wanted. Do not re-propose without a new reason. |
| Pilar (Cyberpunk: Edgerunners) | **Declined at 2.2.0 on sources.** The brief (white pompadour, pink skin, pointed ears) contradicts the wiki (black mohawk, golden robotic hands, goggle cyberware to the chin) and tag counts were too thin to settle it. Reopen with a reference image. |
| Marinette Dupain-Cheng, Adrien Agreste (civilian) | Ordinary modern teen dress. Their transformed looks (Ladybug, Cat Noir) carry them. |
| Jessica Jones, Marion Ravenwood, Baby Houseman, Frankie Foster, Peggy Hill, Luanne Platter | Everyday modern dress. Fails the "iconic *and* specific outfit" bar that admitted Trinity, Mia Wallace and Sandy Olsson. |
| Shanna / "Shana the She-Devil" | The available description conflates her with **Red Sonja**, who already ships. |
| Alice Abernathy | *Resident Evil* films only; `Resident Evil` is registered under Video Games, so she would file in the wrong category, and a `Resident Evil (film)` franchise is not worth the split. |
| Bard (League of Legends) | A floating cosmic spirit with a chime-and-bell body. No worn garments at all. |
| Sylas, Braum, Udyr, Volibear, Rammus, Malphite, Blitzcrank | Either shirtless with no describable garment, or a non-humanoid construct better served by the Creature node. |
| Ryze, Swain, Viktor, Singed, Twisted Fate, Graves | Real looks, but each is a coat-and-trousers silhouette that would render as a generic robed or long-coated man without the name doing the work. |
| Lulu, Veigar, Poppy, Kennen | Scope, not shape. **Teemo** already covers the yordle concept; four more would push League past every other franchise for no new visual ground. |
| Adam, Heracles, Raiden Tameemon, Zeus (Record of Ragnarok) | Fight bare-chested in plain shorts or a loincloth. No describable worn look. |
| Thor, Poseidon, Hermes (Record of Ragnarok) | The names collide with far better-known Marvel/DC keys already shipping, and these designs are not distinctive enough to earn a disambiguated key. |
| Qin Shi Huang, Nikola Tesla, Sasaki Kojiro, Beelzebub, Hajun | Deep cuts outside the series' own audience. |
| Shadow, Amy Rose, Tails, Knuckles (Sonic) | `Dr. Eggman` shipped at 0.88.0 as the one clean case — a plain human in a red coat. The other four are each another two-tone furry mascot silhouette, which is the ride-along 0.85.0 closed the funny-animal class against. |
| Sakura Kinomoto (Cardcaptor Sakura) | Closed unshipped. Four other Sakuras already ship, and the magical-girl-in-a-school-uniform shape is well covered. |
| Elphaba (Wicked) | `Wicked Witch of the West` already ships under The Wizard of Oz and carries the green-skinned witch silhouette. A second one is a variant, not a new look. |
| Chie Satonaka, Yukiko Amagi, Rise Kujikawa, Yukari Takeba, Fuuka Yamagishi (Persona) | School uniform plus one coloured jacket. That is the exact shape flagged below as the roster's softest already-shipped entries — adding five more of it would move the bar, not meet it. The Persona entries that shipped at 0.88.0 all have a distinct non-uniform silhouette. |
| Scout, Soldier (Team Fortress 2) | The seven that shipped each carry a silhouette that reads alone. Scout is a backwards baseball cap over a t-shirt and Soldier is a generic helmeted soldier — both need the franchise name to do the work. |
| The rest of the Guilty Gear cast — Potemkin, Faust, Chipp Zanuff, Nagoriyuki, Ramlethal, Axl Low | The curated eleven already cover every distinct silhouette in the cast. This is the League ceiling applied early: a franchise stops where more entries stop adding new visual ground. |
| Ork Boyz, Necrons (Warhammer 40,000) | No worn look — a hulking green brute and a skeletal metal automaton. Both are shapes a person fits inside, so they are the mascot-suit case rather than the feral one, and neither adds a silhouette the four shipped 40K entries lack. (The old wording filed them "the same call as Appa and Simba"; Appa shipped at 0.95.0 and Simba did not — see the quadruped row below for the test that separates them.) |
| Chaos Space Marines, Aeldari Farseers (Warhammer 40,000) | More armour. The four that shipped were chosen because two of them are cloth; these would re-add exactly the silhouette the original skip was right about. |
| The `Reincarnation Coliseum` cast — Kouji Mikagami, Zayd, Mary, Alice, Suzu | Closed as a **whole property** at 0.97.0. A 2022 ecchi harem manga with four English volumes and **no anime adaptation**; the bar the roster enforces is "genuinely iconic, broadly recognizable", and this is a deep cut by a wide margin — Valorant, Apex Legends and Destiny were skipped on stronger cases than it has. The designs are also revealing fantasy armour, which is the silhouette the "Researched and skipped" list closes against. Do not re-survey without a *new* argument, e.g. an anime adaptation with real reach. |
| Suiko (One Punch Man) | A hoodie over a sports top and black trousers. Tan skin, short black hair and a beauty mark are the only markers, and none of them survives as a silhouette — the render is "a woman in a hoodie". Fails the same bar as Jessica Jones and Marion Ravenwood. `Captain Mizuki` shipped from the same request because the three gold medals and the shot put carry her. |

| Krieg (Borderlands) | Near-duplicate of the shipped `Psycho (Borderlands)`, which already carries the bandage mask, the strap harness and the buzz axe. `Zer0` and `Sir Hammerlock` shipped from the same request because neither overlaps anything on the roster. |
| Maya (Borderlands) | `Lilith (Borderlands)` already carries the glowing blue Siren tattoos down one arm, which is the whole visual identity of the class - and unlike `Amara` (shipped 0.98.0 on the strength of her six arms), Maya has no feature Lilith lacks. |

| Faith Lehane, Willow Rosenberg, Cordelia Chase, Anya Jenkins (Buffy the Vampire Slayer) | All four wear similar modern clothing to the shipped `Buffy Summers` (tank tops, jackets, jeans). The only differentiators are hair color and minor style variations, which is not enough visual distinction to earn a separate entry. The roster enforces a uniqueness bar, and these fail it — they would render as "a woman in a leather jacket" without the name doing the work. |
| Kaguya Shinomiya, Chika Fujiwara, Miko Iino, Ai Hayasaka (Kaguya-sama: Love Is War) | All four wear the same school uniform; only hair color and style differ. This is the exact pattern the uniqueness bar closes against — same costume with cosmetic variations would render as identical silhouettes without the name doing the work. |
| Tohru, Kobayashi, Kanna Kamui, Elma, Lucoa (Miss Kobayashi's Dragon Maid) | All five have dragon features (horns, tails, scales); only hair color and minor dragon styling differ. This is the same uniformity pattern the roster rejects — they would render as "a person with dragon horns" without sufficient visual distinction between them. |
| Pussy Galore (James Bond) | Shipped then pulled before release (1.0.0). The name is a persistent editorial liability for a project with no comedic intent, and the costume — a generic tweed riding jacket, jodhpurs and a crop — has no silhouette distinct enough to carry the character without the name doing the work anyway (the same bar that closes Jessica Jones/Marion Ravenwood above). `Honey Ryder` and `James Bond` remain the franchise's two shipped entries. |
| Officer Big Mac (McDonald's, 1.1.0 survey) | Same oversized sesame-seed-bun head as the shipped `Mayor McCheese`, differing only by a police uniform — a costume swap on an identical silhouette, exactly the near-duplicate case `validate_data.py:424-459` exists to catch. |
| Fry Guys (McDonald's, 1.1.0 survey) | Fuzzy spheres with legs; no readable human-wearable silhouette. |
| Prince Barin (Flash Gordon, 1.1.0 survey) | Green Arborian leathers read as generic Robin Hood. |
| Dr. Hans Zarkov (Flash Gordon, 1.1.0 survey) | A lab coat and wild hair is a generic mad scientist; nothing survives without the name doing the work. |
| Dale Arden (Flash Gordon, 1.1.0 survey) | No single canonical costume that reads at silhouette scale. |
| Den (Heavy Metal, 1981 "Den" segment, 1.1.0 survey) | A bald, musclebound barbarian in a plain loincloth reads as a generic sword-and-sorcery barbarian — the roster already has a `Conan the Barbarian` entry — rather than a Heavy-Metal-specific silhouette. |
| Loc-Nar (Heavy Metal, 1.1.0 survey) | A glowing orb narrator with no wearable human silhouette at all (the Fry Guys case). |
| Herman Munster (1.1.0 retro/camp survey) | Near-identical to the already-shipped `Frankenstein's Monster` (green skin, flat-topped head, neck bolts, ill-fitting black suit) — the character's whole joke IS that he looks like Frankenstein's Monster. Two near-identical silhouettes is exactly the near-duplicate case this survey exists to catch. |
| 1966 Batman villains (1.1.0 retro/camp survey) | DC is heavily covered already in the roster; no specific candidate was researched further, per the brief's own guidance. |
| Diabolik / Fantômas (1.1.0 retro/camp survey) | A black full-face bodysuit duplicates multiple existing black-bodysuit/full-cover incumbents already shipped in the roster. |
| The Prisoner's Rover (1.1.0 retro/camp survey) | Not a wearable human silhouette (a giant weather-balloon prop — the Fry Guys/Loc-Nar case). |
| Tokusatsu (Ultraman, Kamen Rider, Super Sentai) / kaiju (Mothra, King Ghidorah) (1.1.0 retro/camp survey) | Ultraman, Godzilla, Mothra, and King Ghidorah all already ship in the roster; no new specific, well-known, non-duplicative candidate was surveyed strongly enough to add this round. Revisit with a specific named character if requested. |
| Rocky (Project Hail Mary) | **Authored, render-gated, and cut on the gate.** A radially symmetric pentagonal stone body with five identical limbs and no face is genuinely unlike anything in `creatures.py`, which is why it was drafted. It does not render: across three seeds with the prose verified correct (limb count in `anatomy_note`, a faceless dome in `mask`, both worded positively), two came back as a **person** -- one an ordinary man with brown skin, one a humanoid rock-man with a human face -- and the third as a faceless stone idol that was still bipedal, not radial. A radial body plan with no face is outside what the current model will hold, and the fix would have meant softening the text into something that renders but is no longer the character. Closing the property: `Ryland Grace` was already declined above, so nothing from it ships and the franchise is unmapped. Reopen only with a model that can hold a non-bilateral body. |
| Ryland Grace (Project Hail Mary) | A coloured jumpsuit, wire-rimmed glasses and sandy hair. Renders as "a man in a yellow jumpsuit" without the name doing the work — the bar that closed Jessica Jones, Marion Ravenwood and Dr. Hans Zarkov, and the roster already ships a long run of jumpsuit entries. `Rocky` carries the property alone, the `Captain Mizuki` / `Bill Cipher` pattern. |
| Black Orchid — the classic purple-bodysuit look | Near-duplicate of the shipped `Huntress` (a dark purple-and-black bodysuit, a flowing purple cape and a black domino mask); only the chest emblem differs. Shipped in the Gaiman / Justice League Dark plant-elemental form instead. |
| Maya (Killer Instinct) — the 1996 jungle look as a separate entry | Standalone it duplicates `Shanna the She-Devil` and `Sheena, Queen of the Jungle`. Ships as a `costumes` alternate on the modern entry, which carries its own `signature` because the hair changes between looks. |
| Orchid — the 1994 look as a separate entry | Same call; ships as a `costumes` alternate, with the leotard's canonical printed lettering kept. |
| Rash (Battletoads) | A green anthropomorphic toad in shades and a black vest. The funny-animal mascot ride-along closed at 0.85.0 (the Shadow/Tails/Knuckles call), and the `frog` creature already renders the body. Nothing here reopens it. |
| Jago (Killer Instinct) | The closest call in the cast, but a bare chest under a hood with wrapped forearms is the covered martial-artist silhouette (`Jin Kazama`, `Hwoarang`, `Paul Phoenix` class) and needs the name to read. |
| Fulgore (Killer Instinct) | "Chrome robot with glowing red eyes" is what a model draws unprompted, and `Ultron` already ships exactly that. The samurai crest and spine reactor do not survive at silhouette scale. |
| Sabrewulf (Killer Instinct) | The `werewolf` creature renders him and `The Wolf Man` already ships the two-legged wolf silhouette. The differentiator is bandaged forearms — same-silhouette-plus-one-accessory, the Officer Big Mac call. |
| Aganos (Killer Instinct) | The `stone golem` creature renders him. Fails the 0.95.0 feral test: brings no body `data/creatures.py` cannot draw. |
| Riptor (Killer Instinct) | The `raptor` creature renders her. Same test. |
| Kan-Ra (Killer Instinct) | `The Mummy` ships and the `mummy` creature exists; a bandaged desiccated sorcerer adds no new silhouette. |
| ARIA (Killer Instinct) | A faceless silver android — the `android` and `porcelain cyborg` creatures plus `Vision` and `Ultron` cover it, and her three-bodied nature is not renderable in one frame. |
| TJ Combo (Killer Instinct) | A boxer. `Rocky Balboa` carries that silhouette; chrome arm implants are not enough on top of it. |
| Tusk (Killer Instinct) | A long-haired barbarian with a greatsword. `Conan the Barbarian` ships, and the backlog already closed `Den (Heavy Metal)` on this exact ground. |
| Mira (Killer Instinct) | One more vampire in red and black; the roster is well covered. |
| Eagle (Killer Instinct) | Thunder's brother in near-identical Nez Perce dress. Duplicates the shipped `Thunder (Killer Instinct)`. |
| Kilgore (Killer Instinct) | A Fulgore prototype — a loadout swap on an already-declined design. |
| Shadow Jago, Shin Hisako (Killer Instinct) | Recolours of Jago and Hisako. The Miraculous / Power Rangers case. |
| Jim Raynor, Tychus Findlay (StarCraft) | Bulky powered marine armor. `Master Chief`, the four Warhammer 40,000 entries and `Samus Aran` already carry that silhouette; a cigar and an open faceplate are not a new shape. |
| Zergling, Hydralisk, Ultralisk (StarCraft) | Non-humanoid bio-beasts with no worn look — Creature-node ground, and `insectoid xeno` / `hive drone` already render them. |
| Garrosh Hellscream (World of Warcraft) | A second orc. `Thrall` carries the tusked-orc silhouette. |
| Anduin Wrynn, Varian Wrynn, Kel'Thuzad, Medivh (World of Warcraft) | A plate-armored king and robed wizards — both shapes are heavily covered across Fantasy & Literature and Video Games. |
| Deathwing, Ragnaros (World of Warcraft) | Not humanoid-wearable; the Loc-Nar / Fry Guys case. |

| Ingrid (Street Fighter) | A deep cut -- one crossover game plus a handheld port -- and the look is a schoolgirl-style blouse, pleated skirt, gloves and tights: the shape the Persona row closes against. Silver hair and two gold hairpins do not carry it without the name. |
| Gill (Street Fighter) | His standard outfit is a loincloth, so there is no describable worn look (the Record of Ragnarok bar). The red/blue split body is the whole identity, and two competing descriptions of the same trait are the documented render failure -- the `Ming the Merciless` case. |
| Dan Hibiki, Evil Ryu, Violent Ken, Shin Akuma (Street Fighter) | Recolours or powered-up states of the shipped `Ryu` / `Ken Masters` / `Akuma` gi silhouettes -- the Shadow Jago call. **Evil Ryu ships as a `costumes` alternate on `Ryu`** (torn black gi, red aura, glowing red eyes), which is the shape rule 2 asks for. |
| Seth, Dee Jay, Necro, Hakan (Street Fighter) | Bare-chested fighters whose remaining garment is trousers; the body alone does not separate them from shipped fighters. |
| Reina (Tekken) | **Declined at 2.9.0.** Her outfit is a hooded zip-up sports jacket: ordinary modern dress, the Jessica Jones bar. The purple-tipped black bob does not carry her without the name. |
| Armor King (Tekken) | **Declined at 2.9.0.** The shipped `King` jaguar-mask wrestler in darker colours: same silhouette plus one accessory. |
| Sektor (Mortal Kombat) | **Declined at 2.9.0.** A recolour of the shipped `Cyrax`: the Power Rangers case. (Rain, declined with him, shipped at 2.21.0 in his purple-and-gold court dress.) |
| Havik, Kollector, Kronika, Motaro, Onaga, Kintaro, Erron Black (Mortal Kombat) | **Declined at 2.21.0.** Bodies rather than outfits, or a shape the roster has (a cowboy, a four-armed brute). |
| Ed, Gen, Makoto, Gouken, Necalli, Zeku, Birdie, Urien (Street Fighter) | **Declined at 2.21.0.** A plain gi, bare skin, or a repeat of a shipped shape. |
| Krohnen, Yashiro, Goenitz, Robert, Angel, Vice, Preecha, Ralf, Clark, Kim, Orochi (King of Fighters) | **Declined at 2.21.0.** Ordinary or repeated dress next to the thirteen that shipped. |
| Pyrrha, Hwang, Z.W.E.I., Algol (Soul Calibur) | **Declined at 2.21.0.** Pyrrha repeats Sophitia; the rest are deep cuts. |
| Panda, Yuki, Hakari, Utahime, Hanami, Mai, Uraume (Jujutsu Kaisen); Kobeni, Asa, Yoshida, Kishibe (Chainsaw Man) | **Declined at 2.21.0.** Panda is the Creature node's; the others wear a plain uniform or suit, and Uraume's gender is not stated in canon. |
| Niko Bellic, Michael, Franklin, Raul, Brian, Boobie Ike, Dre'Quan, Real Dimez (Grand Theft Auto) | **Declined at 2.21.0.** Everyday clothes that say nothing without the name. The eight that shipped are the ones with a look people copy, or were asked for. |
| Man-Bat, Parasite, Bleez, Ragman, Elongated Man, Trigon, Steppenwolf, Faora, Mirror Master, Inque, Vigilante, Gentleman Ghost, Blue Devil, Mongul (DC) | **Declined at 2.21.0.** Creature bodies, deep cuts, or a repeat of a shipped shape. |
| Longshot, Echo, Hulkling, Mordo, Brother Voodoo, Shalla-Bal, Batroc, Malekith, Surtur, Toad, Lilandra, Collector, Grandmaster, Ghost, Hope Summers, Warpath, Cassandra Nova, Hercules, Wonder Man (Marvel) | **Declined at 2.21.0.** Deep cuts or a repeat of a shipped shape next to the 37 that shipped. |
| Erron Black (Mortal Kombat) | **Declined at 2.9.0.** A duster, wide-brimmed hat and bandana: a generic gunslinger that needs the name to read. |
| Eddy Gordo, Fei Long, Joe Higashi, Ryo Sakazaki, Akira Yuki | **Declined at 2.9.0.** Bare-chested or plain-gi fighters, the same bar as the Street Fighter rows above. |
| Kage-Maru (Virtua Fighter) | **Declined at 2.10.0.** A masked ninja in a dark gi: the hooded-ninja shape the Sektor/Rain row already closes. |
| Mugen (Samurai Champloo) | **Declined at 2.10.0.** A red short-sleeved jacket over grey shorts with geta; without the sword on his back, the look reads as a generic samurai. |
| Q, Twelve, JP, Rashid, Sodom (Street Fighter) | Q's trench coat, fedora and featureless mask duplicate the shipped `Rorschach`; Twelve has no worn look at all; JP is an older man in a long coat who needs the name; Rashid and Sodom are narrower cuts whose shapes the roster already carries. |
| Bastion, Orisa, Echo (Overwatch) | Humanoid machines with no worn garments -- the Fulgore call. |
| Wrecking Ball (Overwatch) | Re-decided at 2.1.0 on the feral route and still declined: a hamster pilot inside a ball mech is two subjects in one frame, and Overwatch is already one of the roster's largest game franchises. |
| BD-1, Mouse Droid (Star Wars), K-9 (Doctor Who) | Considered with the 2.1.0 machine batch. BD-1 is a game-only deep cut; the MSE-6 is a plain black box on wheels; K-9 would render as a generic boxy robot dog. Star Wars and Doctor Who keep their droids in R2-D2, BB-8, Gonk, Chopper and the Dalek. |
| Hololive VTubers (Gawr Gura and others) | From the 2.1.0 survey, whose other survivors shipped. Avatars of real performers (maintainer's call). |
| Kiana Kaslana (Honkai Impact 3rd), Caesar Zeppeli (JoJo) | From the 2.1.0 survey second tier. Kiana has no one stable outfit (each battlesuit is a different look) and Caesar's outfit colours could not be verified across the manga and anime; the defining items alone (a headband, fingerless gloves) render as a generic man. |
| The rest of the Overwatch cast (Sigma, Baptiste, Sojourn, Ramattra, Mauga, Lifeweaver, Illari, Venture, Juno, Hazard, Freja, Wuyang) | Real looks, but each repeats a silhouette the curated set already carries (armoured soldier, robed omnic, tattooed brawler, sci-fi ranger). Overwatch stops where new entries stop adding visual ground. |
| Aether (Genshin Impact) | The same kit and silhouette as the shipped `Lumine` in the other gender; the node's own gender control already crossplays. |
| Keqing, Nilou, Eula, Xiao, Diluc (Genshin Impact) | Each is a well-drawn anime fantasy look, but the differentiator against a shipped neighbour is hair colour and elemental trim. `Mona`, `Wanderer` and `Arlecchino` shipped because a hat, a hat-and-veil and a pair of X-shaped pupils survive at silhouette scale. |
| Paimon, Nahida, Qiqi (Genshin Impact) | **Looked at again at 2.14.0**, when child characters became allowed as 18-year-olds, and still declined. Paimon is a floating companion and floating never renders; Qiqi is the jiangshi look the roster already has; Nahida is one more white-and-green elemental dress. `Klee` shipped. |
| Hoshimi Miyabi, Jane Doe, Burnice White, Nicole Demara (Zenless Zone Zero) | Animal-eared or tactical anime women whose silhouettes are covered several times over. `Ellen Joe` (shark tail and maid uniform) and `Von Lycaon` (a wolf in a butler's tailcoat) shipped because the body itself is the look. |
| Rover, The Shorekeeper, Lingyang, Encore, Yinlin, Carlotta (Wuthering Waves) | Not shipped in the 1.4.0 curation: the protagonist coat and the rest read as fantasy-RPG neighbours of entries already on the roster, and `Encore` is a child-bodied design. `Jinhsi`, `Changli` and `Camellya` carry the franchise. |
| Tachy, Raven, Lily, Adam (Stellar Blade) | `EVE (Stellar Blade)` carries the franchise. Tachy and Raven are further armoured bodysuits on EVE's silhouette; Lily is a goggled engineer in a jumpsuit and Adam a generic scavenger. |
| Sylvia (KonoSuba: Legend of Crimson) | A film-only antagonist whose worn look -- a crimson leather dress, white gloves and stockings, with elf ears -- renders as a generic elf woman in a red dress without the name doing the work. |
| Yunyun, Wiz, Chris / Eris, Beldia (KonoSuba) | Yunyun's Crimson Demon outfit without Megumin's hat and staff reads as a generic anime girl; Wiz is a plain robed shopkeeper; Chris/Eris is a thief outfit or a generic goddess gown; Beldia is black plate armour whose one distinguishing trait, a carried head, does not render. |
| Ian Lightfoot (Onward) | A hoodie and jeans on a blue elf; `Barley Lightfoot` carries the film (the Captain Mizuki pattern). |
| The Corinthian (The Sandman) | **Declined at 1.11.0 on the render bar.** The mouths in his eye sockets ([Netflix's cast reference](https://www.netflix.com/tudum/galleries/the-sandman-cast-gallery)) are the only thing that separates him from a man in a cream suit, and the model would not draw them. An anatomy note left the random eye colour and shape in the prose, so the retry used an `eyes` override ("two small gaping mouths lined with sharp white teeth for eyes"), which drew ordinary eyes, and the platinum hair aged him past seventy despite a pinned age of 33. Without the sockets the look is ordinary modern dress. |
| Feyd-Rautha (Dune: Part Two) | **Declined at 1.11.0 on the render bar.** The chalk-white hairless head is the whole look; the black armour alone is any villain. Two wordings failed: the `bald` flag drew hair, and a "smooth shaved bald head" costume clause drew a dark-skinned man with the white skin ignored. |
| Verso (Clair Obscur: Expedition 33) | Long dark hair, a full beard and a heavy dark fur-trimmed coat with a sword: a near-duplicate of the shipped `Gustave` from the same game. Nothing in the look separates the two at silhouette scale. |
| Skuld, Keiichi Morisato (Oh My Goddess!) | **Declined at 2.11.0, again at 2.14.0.** Skuld is a fourth goddess in the same marked-face robe; Keiichi wears ordinary modern dress. Belldandy, Urd, Peorth, Lind, Hild and Mara carry the franchise. |
| Loona, Vaggie (Helluva Boss / Hazbin Hotel) | **Declined at 2.11.0.** Loona is a funny-animal hellhound (the furry class the Creature node's anthro route already covers); Vaggie's look could not be settled from a reference worth trusting. Lucifer joined Charlie, Alastor and Angel Dust. |
| Proxima the Broodseeker, and the Mortal Shell / Mortal Shell 2 shells | Full-plate knights under closed or horned helmets -- the armoured silhouette the "Researched and skipped" list closes against -- from a niche soulslike series. |
| Kokushibo (Demon Slayer) | **Declined at 2.21.0.** Six eyes stacked in three pairs are the whole look, and extra eyes have failed the render bar before (The Corinthian). Without them he is a samurai in a purple kimono. |

### Whole classes

| Class | Why |
|---|---|
| The rest of the gacha rosters -- Genshin Impact, Zenless Zone Zero, Wuthering Waves | Curated hard at 1.4.0 (four, two and three entries respectively, chosen individually rather than to a quota). Most remaining designs differ from a shipped neighbour by hair colour and elemental trim -- the Kaguya-sama / Dragon Maid uniformity bar -- and a full roster would let one game steer the Video Games share the way the League decline describes. Reopen only with a character-level argument. |
| Akumatized Miraculous villains (Volpina, Antibug, Style Queen, Timebreaker, Miracle Queen…) | Mostly one-episode designs. **Chat Blanc** is the exception and ships as an *alternate* on Cat Noir, not a separate entry. |
| The kwamis (Tikki, Plagg, Wayzz…) | Palm-sized floating creatures with no worn look. Re-checked against the 0.95.0 feral test and still closed: each is a simple coloured blob with a head, which is not a body `data/creatures.py` cannot render, and at palm scale nothing distinguishing survives. |
| Quadrupeds with no worn look — Nala, Simba, Baloo, Shere Khan, Yogi Bear, Tom & Jerry, Courage | **Reason replaced at 0.95.0, verdict unchanged for these seven.** The old reason ("the Creature node already covers this ground exactly") was wrong, and `Appa`, `Momo`, `Luna` and `Reptar` shipped at 0.95.0 under `body_plan: "feral"`. The real test is the mirror of the creature roster's *anatomy, not species* bar: **does the beast bring a body `data/creatures.py` cannot render?** These seven do not — `lion`, `bear`, `tiger` and `cat` render them and the name changes nothing a model draws, so by the 0.93.0 rule the difference is a `palette` and a `size_scale`. Appa (six legs, brown arrow) and Catbus (twelve legs, lit windows) do. See [architecture.md → "Animal characters split four ways"](architecture.md). |
| The full ~170-champion League roster | Offered and declined. ~155 adds would make League the largest franchise in the pack and take Video Games to ~28%, letting one game steer the global Random pool. The curated 15 → 38 expansion is where it stops. |
| The rest of the Pixar gap — Monsters Inc., Ratatouille, Turning Red | Closed unshipped at 0.88.0. Sulley and Mike are mascot-suit shapes already covered ~50 times over; Remy is an ordinary rat and Mei's red panda form an ordinary red panda, both of which `data/creatures.py` already renders, so they fail the 0.95.0 feral test too. None brings new visual ground. |
| Power Rangers | Closed unshipped. This is the Miraculous case at its worst — a whole cast in the same suit in different colours, where the shared mechanics are the risk and no single entry earns its place. |
| Gravity Falls; Hocus Pocus | Closed unshipped at 0.88.0 when the row they shared with Encanto was split. Encanto had four distinct silhouettes; these two are ordinary modern dress and period costume respectively, carried by the ensemble rather than by any one look. `Bill Cipher` ships at 0.98.0 as the exception that carries the franchise (the Captain Mizuki pattern): a one-eyed dream demon is neither modern dress nor period costume. The closure still stands for the human cast. |

### Creature-node animals — the recurring rejects

> **barreleye (1.11.0, render-tested and declined).** [MBARI's observation](https://www.mbari.org/news/researchers-solve-mystery-of-deep-sea-fish-with-tubular-eyes-and-transparent-head/) shows tubular eyes inside a transparent head dome, and that dome is the only thing that separates it from the generic fish closed below. Two renders lost it: the first drew ordinary external fish eyes; the retry led the head phrase with the dome and put the eyes inside it, and drew green eyes on an opaque fish head, on legs. Revisit only with a model that holds the anatomy.

> **vampire squid (1.11.0, render-tested and declined).** The webbed cloak joining its arms is the anatomy that separates it from `squid`, and neither render showed it. The first drew a woman in a scaly mushroom-shaped hat; the retry named the animal in the head phrase and drew a squid-headed alien with red eyes, still with a human-shaped face and the arms hidden. A red squid already ships through `squid`'s palette pool.

> **arachne / drider (1.5.0, render-tested and declined).** The spider-taur was built with its lower body leading the first slot and rendered twice; both times the anthropomorphic form produced an ordinary man in a suit standing in front of a giant spider. The Creature node keeps a humanoid body under that form by design, and only the centaur survives it (a horse body is too strongly learned to lose). `owlbear` and `bighorn ram` passed the same test against `owl` / `bear` / `gryphon` and `goat` / `markhor` and shipped.

Two lists were sifted against the creature roster: ~600 animals at 0.93.0 (ten shipped)
and ~390 insects at 0.94.0 (six shipped). These are the closed rejects from both. The bar
they were judged against (**anatomy, not species**) lives in
[architecture.md → "creatures.py — non-human form layer"](architecture.md).

| Pattern | Why |
|---|---|
| Breeds and cultivars — ~40 dog breeds, ~11 cat breeds, 7 horse breeds, 3 cows | A breed is a colour and a size, not an anatomy. `palette` and `size_scale` already cover that ground on the entry that ships. |
| Juveniles — the ~50 `baby *` / cub / pup / kit / fawn / gosling names | Not a form. Scale is a node widget (`size_scale`), so a "baby elephant" is the elephant entry rendered tiny. |
| Colour and region morphs — arctic/black/white/gray wolf, red/gray squirrel, brown/black/polar bear, african/asian elephant | Exactly what `palette_pool` exists for. Wolf's pool already carries five of these. |
| Generic fish — bass, cod, carp, trout, tuna, perch, minnow, snapper, tilapia, ~25 more | One fish-shaped fish. The class ships the ones with a *shape*: anglerfish, pufferfish, seahorse, koi, and now lionfish. |
| Small drab bugs — aphid, gnat, midge, tick, mite, weevil, earwig, silverfish, thrips-scale insects | Nothing legible survives at figure scale. |
| Snake and small-lizard variants — garter, corn, milk, king, rat, boa, copperhead; skink, anole, bearded dragon | Cobra, python and rattlesnake carry the snake anatomy; the lizard slot is held by gecko, iguana, chameleon, monitor and horned lizard. |
| Songbirds — sparrow, robin, finch, wren, starling, oriole, chickadee, canary, budgie, ~15 more | One small perching bird. Cardinal has it. |

Near misses, closed with the incumbent that beat them: **cheetah** (leopard), **jaguar /
panther / cougar / bobcat** (leopard, lynx, tiger), **armadillo** (pangolin owns the
armoured-plate integument), **porcupine** (hedgehog owns spines), **anteater** (aardvark
shipped instead — one long-snouted myrmecophage is enough), **yak / water buffalo / ox**
(bison), **coyote / jackal / african wild dog** (wolf, fox, hyena), **badger / weasel /
mink / ferret** (otter, wolverine, skunk hold the mustelids), **manatee / dugong /
sea lion** (seal, walrus, whale), **turkey** (rooster's wattles, peacock's fan),
**woodpecker** (kingfisher already carries a dagger-billed crested bird), **jumping /
orb-weaver / widow spiders** (tarantula), **luna moth** (moth, and it is a palette),
**millipede** (centipede), **hermit crab** (crab plus a shell), **sea urchin** (hedgehog
and pufferfish own the spine-ball), **swordfish / marlin / sailfish** and **betta**
(thinner differentiators than lionfish, which took the fish slot), **wombat / wallaby**
(koala, kangaroo), **opossum** (raccoon, rat), **gibbon** (orangutan shipped instead),
**dog** (wolf), **thorny devil** (horned lizard already owns the spiny desert lizard),
**fire elemental** (2.10.0: `djinn` already renders a body of smoke over ember-lit skin),
**Krampus** (2.10.0: ships as a cosplay entry).

**The insect list (0.94.0)** resolved into twelve anatomies, and the ~390 names spent
themselves on ten the class already owns. Its rejection patterns, on top of the ones
above:

| Pattern | Why |
|---|---|
| 59 butterflies and 42 moths — monarch, swallowtail, morpho, admiral, atlas, luna, cecropia, hawk, tiger… | One body, repainted. Wing colour is `palette_pool` and wing *pattern* is slot text; neither is a new entry. `butterfly` and `moth` already carry the two silhouettes. |
| 53 beetles — Hercules, Japanese, click, darkling, longhorn, jewel, dung, June, ground, diving, ~40 more | Three beetles ship (rhinoceros, stag, scarab) chosen for three different pronotal/mandible shapes. The rest are size, gloss and host plant. `jewel`/`metallic`/`golden` beetles are the `iridescent` and `metallic` integument finishes. |
| Castes and life stages — queen / worker / soldier / winged ant and termite, `* nymph`, `* larva`, `butterfly pupa`, male / female mosquito | A caste is not a form, and the node has no caste axis. Where a *larva* is genuinely a different animal it ships on its own (caterpillar, antlion, caddisfly larva at 0.94.0) — the rest are the adult, smaller. |
| Named localities and hosts — American / German / Oriental cockroach, European / Chinese mantis, Colorado potato / asparagus / cucumber beetle, tomato / tobacco hornworm | The name records where it was found or what it eats. Neither renders. |
| The remaining flies — crane, hover, robber, bot, blow, bluebottle, deer, horse, stable, drain, tsetse, ~12 more | `housefly` and `mosquito` ship the order's two mouthparts (sponging and piercing). Everything else is a fly with different leg length. |
| The remaining true bugs — stink, shield, squash, boxelder, milkweed, seed, plant, bed, kissing, leaf-footed | `assassin bug` carries the rostrum, which is what makes a true bug one. A shield-shaped back is already the cockroach's and the beetles'. |
| Bees and wasps — mason, leafcutter, sweat, mining, carpenter, digger, orchard; yellowjacket, mud dauber, potter, sand, spider, ichneumon, three hornets | `honeybee` and `wasp` hold both. The differences are nesting behaviour and gloss. |

Insect near misses, with the incumbent: **damselfly** (dragonfly), **leaf insect** (stick
insect — planar vs linear mimicry is not enough), **katydid / camel / cave / Jerusalem /
mole cricket** (grasshopper; and mole cricket's spade hands are now the `mole`'s),
**treehopper / thorn bug** (a second Hemipteran in one batch, and `assassin bug` took the
slot), **water strider** (leg length is its only feature — the flying-squirrel-patagium
case), **mayfly / stonefly / lacewing / dobsonfly / scorpionfly / snakefly** (dragonfly
holds the lace-winged silhouette; dobsonfly's mandibles are the stag beetle's),
**giant water bug** (assassin bug's beak plus the mantis's grasp), **weevil** (the snout
is real, but it is a small drab beetle — closed under that row above), **earwig**
(forceps, same row), **termite** (an ant at figure scale), **flea / louse / bed bug**
(nothing survives the scale), **grub / maggot / mealworm** (caterpillar shipped as the
soft segmented larva; these are it without the legs, bristles or horn), **glasswing
butterfly** (the `translucent` finish), **death's-head hawkmoth** (a marking on `moth`).

### Already ship under another name — check before proposing

| Proposed as | Actually ships as |
|---|---|
| "The Wolfman" | **The Wolf Man** (Universal Monsters) |
| "Magic" (Limbo sorceress) | **Magik**, including the blue demon-form alternate |
| "Catwoman 1940s" | **Catwoman**, which has alternate looks incl. the Golden Age purple dress and green cape |
| Sue Storm | **Invisible Woman** |
| Ghost-Spider | **Spider-Gwen** |
| Kurisu (Steins;Gate) | **Makise Kurisu** |
| Evelynn, Seraphine, Akali | Already on the roster — they were *refined*, not duplicated |
| Queen Marika (Elden Ring) | **Queen Marika the Eternal** — refined at 0.96.0 (the two uneven braids), not duplicated |
| Ragyo Kiryuin (Kill la Kill) | Already on the roster — refined at 0.96.0 (swan-feather boa, rainbow underlight) |
| Leon S. Kennedy (Resident Evil) | **Ships**, and has since long before it was proposed. |
| Furiosa (Mad Max) | **Imperator Furiosa** — the `Mad Max` franchise exists and `Immortan Joe` joined it at 0.97.0. |
| Gomez Addams (The Addams Family) | **Ships**, in a six-entry Addams family. |
| Frank-N-Furter (1.1.0 retro/camp survey) | **Dr. Frank-N-Furter** (The Rocky Horror Picture Show) — identical character, no add needed. |
| The Fourth Doctor (1.1.0 retro/camp survey) | **Ships verbatim** (Doctor Who) — the long multicoloured scarf, floppy hat, tweed coat description in the candidate matches the existing entry exactly. |
| Captain Nemo (1.1.0 retro/camp survey) | **Ships** under Twenty Thousand Leagues Under the Sea — same character (Victorian submariner uniform, turban, diving helmet prop), no add needed. |
| Racing Driver (1.11.0 plan) | **Race Car Driver** archetype |
| Kirin (1.11.0 plan) | **qilin** creature |
| Nudibranch (1.11.0 plan) | **nudibranch** creature, under the same name |
| Vintage deep-sea diver (0.98.0 render session) | **Deep Sea Diver** archetype — its first costume is the brass-and-canvas suit with the helmet under one arm. The backlog row was never closed. |

> **Those three came from an external audit at 0.97.0 that reported them "verified
> absent" by grep.** Four of its five character proposals were already on the roster;
> only `The Invisible Man` and `Ash Williams` were real gaps, and both shipped. The
> lesson is the one rule 2 already states — **grep the live keys** — and it applies to
> a report just as much as to a request. Nothing in an audit is a roster fact until it
> has been checked against `data/cosplayers.py`.
| "Tuareg desert robes" | Was a costume alternate on the **Desert Nomad** archetype. Promoted to its own `Tuareg` archetype at 0.96.0 and the Desert Nomad alternate re-pointed at a generic Saharan traveller, so the look ships once. |

### Field options — declined (0.97.0)

An external audit proposed fourteen new widget values. Five shipped (`mary janes`,
`cowboy boots`, `argyle`, `split dye`, `stretched lobes`, plus the three men's `bag`
values that had to accompany the masculine `bag` trim). These did not, and the reasons
are reusable — **most of them are the roster's own bars pointed at the option pools.**

| Candidate | Why |
|---|---|
| `ethnicity`: Belgian, Swiss, Kurdish, Albanian, Bosnian, Latvian, Lithuanian, Estonian, Belarusian | **Two independent reasons, either sufficient.** (1) None is visually distinguishable from a shipped neighbour in a T2I render — Belgian draws what Dutch and French draw. That is the same "the name would be doing the work" bar that declined Ryze, Swain and Scout. (2) `ethnicity` is a **flat 92-value field** already ~30% European; nine more takes Europe to ~35%, which is exactly the concentration the pack refuses everywhere else. A field whose values steer skin tone and facial features is the last place to let one region gain share for free. |
| `skin_details`: heterochromia | **Wrong field.** It is an eye trait, not a skin mark. `eye_color` renders as `"{value} eyes"`, so putting it there emits "heterochromia eyes"; putting it in `skin_details` puts it in the complexion sentence. It would need its own handling to ship at all, which makes it a feature, not an option. |
| `hair_style`: victory rolls | **Theme, not arithmetic.** `hime cut` and `wolf cut` shipped at 1.5.0 once their families were priced; victory rolls stays out because it dates a random person to 1940s pin-up, which the `Pin-up Model` and `1940s Swing Dancer` archetypes already carry deliberately. |
| `legwear`: thigh-high stockings with garter belt | Asserts a **visible undergarment** against most `outfit_style` values, and shifts the pack's tone on a random roll rather than on a deliberate one. `sheer stockings` and `over-the-knee socks` already hold the silhouette. |
| `footwear`: riding boots | `knee-high boots` is the same tall polished shaft. |
| `footwear`: flip-flops | `sandals` is the generic beach shoe and already reaches `resort vacation`. |

### Field options — declined (1.2.0)

`footwear` (22 -> 25), `piercings` (12 -> 14) and `composition` (8 -> 9) all grew this
pass; `legwear` gained its three men's values. These were considered alongside them and
did not ship. All four fields are FLAT, so the growth re-picks uniform and concentrates
nothing — the arithmetic is in [architecture.md](architecture.md).

| Candidate | Why |
|---|---|
| `composition`: framed by a foreground element | **Violates the field's own load-bearing rule.** `data/fields.py` states composition may "never [name] a physical object (0.63.0 deleted doorway / window / foliage framing from `shot_type` for exactly that reason — an object in the frame that the model has to invent)". Wording it generically as "element" evades the word-level test without answering the rule: the model still has to invent the object. Its sibling, `a strong diagonal across the frame`, shipped — it is pure layout. |
| `skin_details`: a third scar value, freckled shoulders, sun-weathered creases | Saturated at 12. Two scars already ship, and `freckles_density` and `laugh lines` own the other two proposals outright. |
| `nails` (22), `bag` (29), `eye_color` (23) | Saturated. Another polish colour dilutes the **shape** variety that is what actually carries `nails`; the same argument holds for the other two. |
| `accessories`: anything | The season gate exists since 1.5.0, so a seasonal value is no longer blocked — but the field carries the eyewear `weights` map, so any addition must reprice it to hold eyewear at 25% (`ConceptShareTests`). |
| `outfit_style`: western, grunge | **Overlap (1.5.0 maintainer call).** Western is `casual` plus `cowboy boots` and the `vintage retro` western-yoke shirt; grunge is `edgy alternative` / `streetwear` and the `1990s Grunge` archetype. `utility workwear` shipped instead, because the location gate left workshops and docks with no plausible style. |

### Field options — declined (1.6.0)

From the third-party wildcard packs mined at 1.6.0. What shipped is in docs/history.md → "1.6.0".

| Candidate | Why |
|---|---|
| `expression`: ahegao, eyes rolled back, aroused, screaming, funny face, "resting face" | Sexual, grotesque or a joke rather than a face a believable person wears in a portrait. |
| `hair_color`: blue-black | `raven black` already is the natural blue-black, and as a dye name it renders visibly blue. `burgundy` shipped instead, in `vivid`. |
| `hair_style`: side-shaved | Its gates would duplicate the undercut's, and `undercut` already draws the silhouette. |
| `hair_style`: finger waves, beehive, old-Hollywood waves | Date a random person to a period, the same bar that declined victory rolls. The period archetypes carry them deliberately. |
| `hair_style`: curly bob, long shag | Already composed from `hair_length` x `hair_texture`. |
| `outfit_description`: onesies, kigurumi | Costume, not loungewear. Pyjamas shipped under `loungewear` instead. |
| A `weather` widget, or weather baked into location names | Weather shipped as a `lighting` family; history.md → "1.6.0" has the reasoning. |
| Camera makes, film stock, colour grading, art style, skin-realism detail | Rendering style, not the person. They belong to `comfyui-stylebook`. |

### Archetypes — declined

| Candidate | Why |
|---|---|
| Saree (half of the 1.5.0 "Saree + Sherwani" pair) | **Already ships.** `Bollywood Heroine` carries a chiffon sari, a silk sari with its pallu and a lehenga. The sherwani was the real gap and ships in `Lehenga & Sherwani`. |
| Techwear / Gorpcore | **Cyberpunk Netrunner already is a techwear look** — its costume is literally "a {dark_color} techwear jacket with {color} LED trim, utility straps, and a sleek visor". Stripping the sci-fi trim to leave shell-jacket-and-cargo-trousers is not a second silhouette, it is the same one with less to draw. |
| A dark/gothic counterpart to Kawaii Street Fashion | Declined on two counts. The pastel silhouette is already `Kawaii Street Fashion` (ruffled blouse, tiered skirt, platform Mary-Janes) and the dark one is already `1990s Goth`, so the candidate sits between two shipped entries rather than beside them. The maintainer also rejected the subculture's usual name outright. **Do not re-propose it under a synonym.** |
| Zoot Suit women's (pachuca) variant (1.11.0 plan) | **Declined at 1.11.0 on the render bar; `Zoot Suit` ships men's only.** The long drape jacket and the watch chain are the whole look. Both wordings failed: the first (a long-line jacket over a short pleated skirt) did not read as a zoot suit, and the retry (fingertip-length drape jacket, pegged trousers) drew a sleeveless cropped vest with no chain. |
| Renaissance noblewoman, Victorian lady, Edwardian lady, Greek noblewoman, Steampunk aristocrat (2.2.0 historical list) | **Already ship** as `Renaissance Noble`, `Victorian Lady`, `Gibson Girl`, `Greek Goddess` and `Steampunk Inventor`. Baroque gentleman, Rococo marquise and Georgian gentleman were folded into the new `Rococo Courtier`. |
| Edo, Victorian and Regency period looks (2.3.0 plan) | **Already ship** as `Samurai`, `Geisha`, `Stealth Ninja`, `Victorian Lady`, `Victorian Dandy` and `Regency Aristocrat`. `Aztec Noble` shipped from the same list. |
| Silk Road merchant (2.3.0 plan) | A blend of `Mongolian Deel`, `Ottoman Court` and `Hanfu` with no silhouette of its own; the name would be doing the work. |
| Mughal noblewoman, Belle Epoque gown, "cinematic period costume" (2.2.0 historical list) | Mughal court dress overlaps `Lehenga & Sherwani`; a Belle Epoque gown sits between `Victorian Lady` and `Gibson Girl`; "cinematic period costume" is a style, not a look. |
| Casino Dealer (2.11.0 plan) | The waistcoat, white shirt and bow tie are `Bartender` again; the card table is the place, not the look. |
| Spartan Hoplite (2.10.0 plan) | The bronze breastplate, red cloak and crested helm are `Roman Centurion` and `Gladiator` again; only the round shield would differ. |
| Rockabilly (1.11.0 plan) | Sits between two shipped entries: `1950s Greaser` carries the cuffed jeans, leather jacket and pompadour, and `Pin-up Model` the halter dress, victory rolls and red lip. A third entry would be a blend of the two, not a new look. |

---

## Still to consider

Open. No decision has been made either way.

| # | Question | Where it stands |
|---|---|---|
| 2 | **Costume text that asserts a body trait against an unpinned random field.** A costume reading "on a hulking frame" can render beside "a very slim build" in the same sentence, because `physique` applies only in Full-character mode while `costume` renders in both. | Measured at 0.90.0, **33 entries** (`Colossus`, `Gollum`, `Jabba the Hutt`, `Space Marine`, `Brook`, …). Not swept, for two reasons. First, the `signature` / `physique` split is *deliberate* — the schema says physique is Full-mode-only, so a randomly-built person wearing the costume is the intended behaviour, and most of the 33 are mascot suits where the suit supplies the bulk regardless of the wearer. Second, a naive regex reported **171** and was wrong: "tiny" on `Trinity` and `Neo` is their *sunglasses*, "enormous" on `Edna Mode` is her *lashes*. Requiring the adjective to modify a body noun cut it to 33. **If this is ever taken up, measure it again from scratch — do not trust the 171.** The four entries fixed at 0.90.0 (`Dexter Jettster`, `Figrin D'an`, `Ithorian`, plus the new Fallout/GoT entries) pin the trait in `signature`, which applies in both modes; that is the pattern to follow. |
| 16 | **Outfits that name no colour.** A costume or archetype outfit with no colour word leaves the prompt colourless when the place and light are muted too, and the model can render black and white (Hockey Goalie and Sabrina Spellman, both fixed in 2.4.0). | Many cosplay costumes and a few archetype outfits still name none; most say "dark" or rely on hair and skin. Fix per entry with canon colours when a render comes back grey; do not bulk-insert colours. |
| 13 | **Two values stay reachable only through a lock or a narrow style.** No men's garment bares the back, so a man's shoulder-blade tattoo never shows by default; `dark dress socks` shows only under a cuffed or ankle-length hem (smart casual, vintage retro). | Both are true to life; both used to be reached only through false positives (`dress` matching "dress shirt"). Revisit only if a render asks for them. |

**Closed at 2.4.0 - rows 10 and 15.** The location vs `outfit_style` clashes were audited and left alone (both locks are kept, nothing renders differently; most pairs are true to life), and four venues shipped for the archetypes that had none (wrestling ring, tennis court, pit lane, racecourse paddock). See docs/history.md -> "2.4.0".

**Closed at 2.0.0 - rows 11, 12 and 14, the gaze field and the noun-expression article.** Ages 75 and 80 joined `age` (60+ held near 16%), the three shortest women's lengths were weighted down (about 10% of women), a portrait rig no longer lights an everyday interior, the `looking` poses became the `gaze` field, and a noun expression takes an article. See docs/history.md -> "2.0.0".

**Closed at 1.11.0 - Birdie the Early Bird (was row 5).** Shipped on the mascot-suit route. The aviator cap with goggles, the orange pigtails and the pink flight suit are the silhouette detail the roster's other bird mascots lack, and the render held all three.

**Closed at 1.5.0 round 4 — rows 3, 6 and 8.** The pockets gesture now needs a garment that
HAS pockets (an allowlist the other way round), so a harness over a bare chest cannot put its
hands in them; the female `legwear` pool is style-gated (the roster prose drift is the same
won't-fix as the 1.4.0 mask prose); and the sad face under `triumphant` is gone since `bold`
split into two whole families. See docs/history.md -> "Round 4".

**Closed at 1.5.0 — floor poses in public places (was row 7) and studio lights outdoors (was row 9)**, both after the maintainer's test renders: `seated` split into chair and floor sub-families so public places drop the floor half whole, and the `studio_shape` family is excluded outdoors. See docs/history.md → "Round 2".

**Closed at 1.5.0 — the softest shipped entries (was row 1).** Both were re-verified against canon and turned out *wrong*, not merely soft: `Hitagi Senjougahara`'s Naoetsu uniform is a pink shirt, purple tie and purple skirt with black stockings (the entry had a generic white blouse and navy skirt), and `Chizuru Mizuhara`'s rental-date look is a pink blouse with a white bib collar and red ribbon over a white pleated skirt (the entry had a generic knit and tartan). Both were corrected; Hitagi gained her stapler and Chizuru her real-name campus disguise as an alternate. Lesson: review a "soft" entry by re-sourcing it, not by judging the text.

**Closed at 1.2.0 — the `composition` x `location` gate (was row 4).** `composition`
is now gated against the PLACE as well as the camera: both sky values assert open sky
and an indoor `location` has none, so the two are excluded at every indoor location, and
a void backdrop loses `leading lines drawing the eye to the subject` as well (a seamless
sweep has no lines to lead with). Deliberately kept at a backdrop: `the subject small
against open negative space`, which is exactly what a sweep does.

The row asked for the incoherence to be measured properly first. It did not need the
render theory: both values *assert* open sky as a fact about the frame, which an interior
contradicts outright — the same incoherence the 0.64.0 `location` -> `lighting` rules
remove, under the same doctrine that **`location` is the trigger** so the place stands and
the composition adapts. The counter-example the row asked for was obtained analytically:
both sky values remain reachable outdoors, and the six survivors at an indoor location
re-pick uniform (`composition` is FLAT — absent from `FIELD_FAMILIES`, no `weights` map),
so nothing concentrates. See `docs/architecture.md` -> "Composition answers to the place,
not only the camera".

**Closed at 0.97.0 — three engine questions that had been measured and left.** All three
were carried in AGENTS.md rather than in this table, and all three shipped together:

* **`composition` was not narrowed by the giant/tiny scale gate**, so a forty-foot subject
  could still draw "the subject filling most of the frame". Closed: `composition` is a FLAT
  field, so the partial cull the fix needs is the cheap kind. 0/300 bad draws at each tier
  after the change, full pool still reachable with no scale in play.
* **A filled `hands` slot did not suppress the human `nails` field**, so every one of the 249
  creatures could draw "square nails" over its own claws. Closed: `nails` only, never `rings`
  — a clawed hand can still *wear* a ring. 0/600 creature JSONs carry `nails` after.
* **The four multi-armed entries with no `mask`** could not use the 0.96.0 limb-count fix,
  which needs a sentence that renders before the clothing. Closed by `anatomy_note`, the
  optional body sentence the 0.96.0 note said this would take.

Each cost is the one that was priced when they were deferred: the published gallery images for
the affected entries are no longer literal reproductions of current output, and `--check`
cannot see it because `entry_hash` covers the entry dict, not the prose. Taken deliberately.
Reasoning in [architecture.md](architecture.md).

**Closed at 0.88.0 — the creature face-colour question (was #2).** The proposal was an engine
change restating `palette` on the `head` slot, mirroring `_format_prose`. Measurement killed it:
**186 of 209 creature heads are anatomically fused animal heads** (muzzle, beak, mandibles,
carapace, ruff), where head and body are one continuous material and the model carries the
integument colour across unaided — which is why the roster renders correctly today. Only 23 heads
are human-shaped, and of those 5 already name a colour, 6 name a non-skin material or have no face
at all (`radial alien`, `wraith`), and 3 *should* have a human face (`centaur`, `satyr`, `sphinx`).
The real risk set was six entries, fixed as data at 0.88.0 by adding colour-free material words to
`flesh golem`, `troll`, `manticore` and `yeti` (`ghost` and `leprechaun` already self-described).
**Do not re-propose the engine change from the "systemic" premise** — it was measured and it is not.

**Closed at 0.85.0:** Maid Marian, Scrooge McDuck and Darkwing Duck shipped — the funny-animal
question resolved at exactly those three, not an open-ended class. `Robin Hood (1973)`,
`DuckTales` and `Darkwing Duck` are registered as their own Disney sub-franchises (not folded
into `Mickey Mouse & Friends`, which would have crossed `_FRANCHISE_SCOPE_MINIMUM` and added an
unplanned `random_scope` option). A further funny-animal batch needs a fresh case, same as any
other candidate.

**Closed at 0.95.0 — the fictional-animal question.** Settled as a mechanism
(`body_plan: "feral"`) rather than an admit/exclude list: six misfiled entries were
retrofitted (`Bantha`, `Tauntaun`, `Loth-Cat`, `Bulbasaur`, `Eevee`, `Jabba the Hutt`)
and 22 shipped (Appa, Momo, Toothless, Falkor, Buckbeak, Fawkes, Aragog, Chocobo,
Cactuar, Drogon, Ghost the Direwolf, Shelob, Fell Beast, Arcanine, Gyarados, Lapras,
Catbus, Haku, Luna, Mothra, King Ghidorah, Reptar). The admission test is in
[architecture.md → "Animal characters split four ways"](architecture.md) and it is
narrow on purpose — it is the creature roster's own *anatomy, not species* bar pointed
the other way, so it admits Appa and Catbus and keeps Simba, Baloo, Sven, Epona and
Shadowfax closed. **A new beast needs a written case that the creature roster cannot
already render its body.** Deferred with reasons, not declined: `Smaug` (belongs to
*The Hobbit*; a one-entry sub-franchise split is not yet worth it) and Sailor Moon's
`Artemis` (the key is taken by the Greek goddess, and a rename is not free on the
gallery side).
