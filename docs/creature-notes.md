# Creature node — design notes & known limitations

Reference notes for the **Identity Forge Creature** node. These are intentional
trade-offs, not bugs — recorded so behaviour is predictable and future changes are
informed.

## Scope: generic anatomies, not named characters

Every creature here is a **generic type** — `bison`, `lion`, `dragon`. There is no name
and no franchise key, and the roster's bar is *anatomy, not species*: two animals a
viewer cannot tell apart in a render are one entry (see
[architecture.md](architecture.md)). That is deliberate, and it is why a **named
fictional beast does not belong here**: Appa would file as a bison with a `palette`,
losing the six legs and the arrow marking that make him Appa. Named beasts are roster
entries carrying `body_plan: "feral"` on the **Cosplayer** node instead — see
[cosplayer-notes.md → "Named beasts"](cosplayer-notes.md). Hybridizing a generic
creature is what this node is for; naming one is not.

## How it works

The Creature node emits a grouped-JSON document with a **`Species & Anatomy`** group
(a `{slot: prose}` map) plus a `_meta` block carrying the `form` and the
`suppress_groups` / `suppress_fields` lists. It wires into Identity Forge's
`archetype_json` socket like the other preset nodes. Identity Forge renders the
anatomy through a dedicated **species prose path** and **suppresses** the human fields
the creature replaces — generalizing the cosplayer `covers_face` mechanism.

A creature is stored as anatomy **slots**: `head`, `eyes`, `integument` (skin / fur /
scales / chitin / shell), and optional `arms`, `hands`, `legs_feet`, `tail`, `wings`,
`extras`. Picking one creature fills every slot it defines; each slot can also be
overridden to **Follow base / Random / a specific creature**, so a praying-mantis body
with a sloth's head is `creature = praying mantis` + `head = sloth`.

### Only one vs mix everything

The **`creature`** dropdown is the whole scoping control:

- `None` — node off (emits `{}`, passes its upstream through).
- `Random — any` — pick across **every** class.
- `Random — <class>` — stay within one class (only a monster / only an insect / only
  an alien / …). The nine classes are Mammals, Birds, Reptiles & Amphibians, Insects
  & Arachnids, Marine Life, Monsters, Aliens, Mythic & Fantasy, Plant & Fungal.
- a specific creature name.

### Forms & suppression

`form` decides how much of the human is replaced:

- **Anthropomorphic** (default) — humanoid silhouette, so a wired costume still fits.
  Drops the human **Demographics**; a creature head additionally hides **Face / Hair /
  Makeup**, an integument hides the **skin** fields. Build / height / proportions stay.
- **Feral / full creature** — a true beast. Also drops **Clothing / Makeup / Jewellery**
  and the humanoid proportions (bust / waist / hips / shoulders / neck / posture), the human
  build, and an animal's arm and hand wording; height remains. A creature in
  `PERSON_BODIED` (vampire, orc, fairy, centaur) is shaped like a person, so it keeps its
  clothes, build, arms and hands.
- A creature that is an animal from the waist down (centaur, naga, merfolk, satyr) wears only
  the upper half of a random outfit and no shoes, in either form. Lock a garment to override.
- **Subtle hybrid** - keeps the human face, skin and clothes, and adds the creature's ears,
  horns or skin texture plus its hands, wings and tail. Suppresses nothing. The `subtle`
  line names head accents only: the hands, wings and tail slots are appended after it, and
  the human face keeps its own eyes, so naming a limb or an eye colour in `subtle` repeats
  or contradicts the rest of the sentence.
- **Random** — rolls one of the three with the seed.

### Detail & free text

`palette` recolours the integument: **Auto** uses the creature's own colour — except
colour-variable species (most of the roster: dragons, wolves, parrots, chameleons,
demons, blobs…), which ship a `palette_pool` and draw a **seed-varied** hue from it,
so they aren't the same colour every run; **Random** rolls any colour with the seed; or
pick a specific colour. `integument_finish` adds a surface (matte / glossy / iridescent /
slimy / bioluminescent…); `size_scale` scales the subject (tiny … towering). The
**`more_features`** box takes `slot: phrase` lines (override a slot verbatim) or bare
lines (extra features), for unlimited detail without more widgets.

### Layout & bulk slot buttons

The headline `creature` / `form` / `seed` widgets sit on top, with the eight hybrid-slot
dropdowns and the detail dropdowns under collapsible **`Hybrid slots`** / **`Detail`**
headers (click a header to collapse it). The sections start **expanded** — collapsing a
widget on first paint can desync the DOM-positioned widgets below it (a detail combo could
render outside the node frame until a relayout), so the node is shown fully laid-out up
front. The `Hybrid slots` group also carries two bulk-set buttons, **`Slots: all Follow base`**
and **`Slots: all Random`**, to set all eight overrides at once (Follow base stays the default).

### Chaining presets

The node has an optional **`upstream`** input, so it chains with the others. The node
closest to Identity Forge wins on overlap. The headline combo is **Cosplayer →
Creature → Identity Forge**: the costume (a different JSON group) survives, the body
becomes the creature, and the prose reads *Cosplaying as Superman: an anthropomorphic
praying-mantis hybrid with a sloth's head, …*. Order barely matters — costume and
anatomy live in different groups, and the suppression flags simply union (a masked
cosplayer + an integument creature drop both the face and the skin).

## Known limitations

1. **Slot text is not validated against the human fields.** The species group has its
   own prose path, so slot phrases are free-form (this is what frees non-humans from
   the human option pools). `tests/validate_data.py` checks structure, not wording.

2. **Hybrid coherence is the author's job.** Nothing stops a chimera that reads oddly
   (a jellyfish head on crab legs); the slots are combined as given. That freedom is
   the point.

3. **Render quality varies by model.** Anthropomorphic and hybrid forms are harder for
   some checkpoints than realistic humans. Lean on a checkpoint that knows the
   creature, and use `form`/`palette` to steer. On Krea2 with a turbo LoRA, the
   Krea2T Enhancer node (text_scale around 1.5) between the LoRA and the sampler made
   the model draw the creature instead of a person in clothes. A few non-humanoid
   animals carry their own Anthropomorphic wording so they render as one figure
   rather than a person beside the whole animal.

4. **Feral form vs a wired costume.** Feral drops Clothing (except for the person-shaped
   creatures above), so a costume wired in front of a feral beast is intentionally discarded (a feral dragon is not wearing a
   suit). Use **Anthropomorphic** to keep the costume.

5. **Subtle never gives a creature face.** By design: a `head` pick adds that creature's
   ears or horns, and an `eyes` or `integument` pick is ignored. Use **Anthropomorphic**
   when you want a creature head or skin.

6. **One preset socket on Identity Forge.** As with the other presets, chain through
   the `upstream` inputs rather than competing for the single `archetype_json` socket.

7. **A defining trait can lead its slot and still not render.** Every filled slot is
   joined into one sentence, so the ordering rule is real -- the distinguishing feature
   has to be the grammatical subject of its slot, not a detail hung off a generic body
   part (`docs/architecture.md` -> "A creature's defining trait must lead its slot").
   `proboscis monkey` is the case that established it, and also the case where the
   reorder alone was not enough: the enormous pendulous nose is confirmed absent across
   three seeds with the composed prose verified correct. Left as accurate data and an
   accepted model limitation rather than watered down.

## Extending the creature set

Add your own without editing the source (survives `git pull`) via the `creatures`
section of `user_options.json` — see `user_options.example.json`. Required keys:
`class` (one of the nine), `palette`, and the core slots `head` / `eyes` /
`integument`; the limb / tail / wing / extras slots are optional. Leave the colour
**out** of `integument` (the `palette` is prepended onto it, so a recolour stays
clean). Keep slot text plain ASCII (no em dashes / smart quotes) so text-to-image
tokenizers don't mangle it. Run `python tests/validate_data.py` to check the
structure.

Contributions are welcome, too: open an issue or PR suggesting a creature for the
built-in set.
