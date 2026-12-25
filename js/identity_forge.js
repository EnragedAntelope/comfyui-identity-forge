import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

/*
 * IdentityForge frontend extension.
 *
 * Data (GROUP_ORDER / FIELD_TO_GROUP / GENDER_POOLS) is generated from
 * data/fields.py by scripts/generate_js_data.py — do not edit the block between
 * the GENERATED DATA markers by hand; rerun that script after changing the fields
 * (CI runs it with --check, and tests/test_js_sync.py guards the same invariant).
 *
 * Features (all degrade gracefully; any failure is caught so the node still
 * works headless):
 *   - Master buttons: set every field to "Random", or lock every field to the
 *     values one engine run resolves (POST /identity_forge/roll).
 *   - Collapsible group sections so the many widgets stay manageable.
 *   - Gender pool-swapping: changing the gender toggle restricts the
 *     gender-divergent dropdowns and resets any now-invalid lock to "Random".
 *
 * Per-field locking needs no JS: selecting a concrete value locks a field,
 * selecting "Random" unlocks it. "Random"/"None" persist through ComfyUI's
 * native widget serialization, so saved workflows round-trip unchanged.
 */

// >>> GENERATED DATA — do not edit by hand. Regenerate: python scripts/generate_js_data.py >>>
const GROUP_ORDER = ["Demographics", "Body", "Face", "Hair", "Makeup", "Jewelry & Nails", "Clothing", "Setting & Shot"];
const FIELD_TO_GROUP = {
  "age": "Demographics",
  "ethnicity": "Demographics",
  "skin_tone": "Body",
  "body_type": "Body",
  "height": "Body",
  "bust": "Body",
  "waist": "Body",
  "hips": "Body",
  "face_shape": "Face",
  "forehead": "Face",
  "cheekbones": "Face",
  "eyebrows": "Face",
  "eye_color": "Face",
  "eye_shape": "Face",
  "nose": "Face",
  "lips": "Face",
  "smile_type": "Face",
  "jawline": "Face",
  "chin": "Face",
  "complexion": "Face",
  "skin_details": "Face",
  "freckles_density": "Face",
  "hair_color": "Hair",
  "hair_length": "Hair",
  "hair_texture": "Hair",
  "hair_style": "Hair",
  "facial_hair": "Hair",
  "hair_accessory": "Hair",
  "makeup_style": "Makeup",
  "eyebrow_makeup": "Makeup",
  "eye_makeup": "Makeup",
  "eyeliner": "Makeup",
  "lashes": "Makeup",
  "contour": "Makeup",
  "highlight": "Makeup",
  "blush": "Makeup",
  "lips_makeup": "Makeup",
  "skin_finish": "Makeup",
  "earrings": "Jewelry & Nails",
  "necklace": "Jewelry & Nails",
  "other_jewelry": "Jewelry & Nails",
  "piercings": "Jewelry & Nails",
  "nails": "Jewelry & Nails",
  "outfit_style": "Clothing",
  "bag": "Clothing",
  "accessories": "Clothing",
  "expression": "Setting & Shot",
  "location": "Setting & Shot",
  "lighting": "Setting & Shot",
  "shot_type": "Setting & Shot",
  "shoulder_width": "Body",
  "neck_length": "Body",
  "posture": "Body",
  "fitness_level": "Body",
  "hair_part": "Hair",
  "hair_highlights": "Hair",
  "rings": "Jewelry & Nails",
  "bracelet": "Jewelry & Nails",
  "watch_type": "Jewelry & Nails",
  "footwear": "Clothing",
  "clothing_color": "Clothing",
  "clothing_pattern": "Clothing",
  "season": "Setting & Shot",
  "mood": "Setting & Shot",
  "pose": "Setting & Shot",
  "composition": "Setting & Shot",
  "tattoos": "Body",
  "legwear": "Clothing",
  "tattoo_placement": "Body",
  "outerwear": "Clothing",
  "gaze": "Setting & Shot"
};
const GENDER_POOLS = {
  "bust": {
    "Female": [
      "Random",
      "very small",
      "small",
      "modest",
      "medium",
      "full",
      "large",
      "very large",
      "generously proportioned",
      "None"
    ],
    "Male": [
      "Random",
      "flat",
      "slightly defined",
      "average",
      "broad",
      "muscular",
      "large",
      "None"
    ],
    "Any": [
      "Random",
      "very small",
      "small",
      "modest",
      "medium",
      "full",
      "large",
      "very large",
      "generously proportioned",
      "flat",
      "slightly defined",
      "average",
      "broad",
      "muscular",
      "None"
    ]
  },
  "hair_length": {
    "Female": [
      "Random",
      "buzzed very short",
      "very short",
      "short pixie",
      "ear length",
      "chin length bob",
      "jaw length",
      "shoulder length",
      "slightly past shoulders",
      "mid back",
      "lower back",
      "long",
      "very long",
      "waist length",
      "hip length",
      "None"
    ],
    "Male": [
      "Random",
      "bald",
      "buzzed very short",
      "very short",
      "short pixie",
      "ear length",
      "chin length bob",
      "jaw length",
      "shoulder length",
      "slightly past shoulders",
      "mid back",
      "lower back",
      "long",
      "very long",
      "waist length",
      "hip length",
      "None"
    ],
    "Any": [
      "Random",
      "buzzed very short",
      "very short",
      "short pixie",
      "ear length",
      "chin length bob",
      "jaw length",
      "shoulder length",
      "slightly past shoulders",
      "mid back",
      "lower back",
      "long",
      "very long",
      "waist length",
      "hip length",
      "bald",
      "None"
    ]
  },
  "hair_style": {
    "Female": [
      "Random",
      "worn down",
      "half up half down",
      "half-up bun",
      "high ponytail",
      "low ponytail",
      "side ponytail",
      "messy bun",
      "sleek bun",
      "top knot",
      "chignon",
      "side braid",
      "fishtail braid",
      "French braid",
      "dutch braids",
      "crown braid",
      "waterfall braid",
      "loose braids",
      "box braids",
      "cornrows",
      "locs",
      "space buns",
      "pigtails",
      "high pigtails",
      "low pigtails",
      "curled pigtails",
      "braided pigtails",
      "bantu knots",
      "afro",
      "twist-out",
      "updo",
      "French twist",
      "slicked back",
      "curtain bangs",
      "blunt bangs",
      "wet look",
      "windswept",
      "freshly blown out",
      "natural and unstyled",
      "tousled bedhead",
      "ballerina bun",
      "braided ponytail",
      "fade",
      "undercut",
      "pompadour",
      "quiff",
      "shag",
      "milkmaid braids",
      "rope braid",
      "braided bun",
      "two-strand twists",
      "bubble ponytail",
      "micro bangs",
      "hair puff",
      "crew cut",
      "textured crop",
      "high-top fade",
      "caesar cut",
      "side-swept bangs",
      "wispy bangs",
      "wolf cut",
      "butterfly cut",
      "hime cut",
      "faux hawk",
      "mohawk",
      "tall spikes",
      "Fulani braids",
      "goddess braids",
      "passion twists",
      "None"
    ],
    "Male": [
      "Random",
      "worn down",
      "half up half down",
      "half-up bun",
      "high ponytail",
      "low ponytail",
      "side ponytail",
      "messy bun",
      "sleek bun",
      "top knot",
      "chignon",
      "side braid",
      "fishtail braid",
      "French braid",
      "dutch braids",
      "crown braid",
      "waterfall braid",
      "loose braids",
      "box braids",
      "cornrows",
      "locs",
      "space buns",
      "pigtails",
      "high pigtails",
      "low pigtails",
      "curled pigtails",
      "braided pigtails",
      "bantu knots",
      "afro",
      "twist-out",
      "updo",
      "French twist",
      "slicked back",
      "curtain bangs",
      "blunt bangs",
      "wet look",
      "windswept",
      "freshly blown out",
      "natural and unstyled",
      "tousled bedhead",
      "ballerina bun",
      "braided ponytail",
      "comb over",
      "mullet",
      "fade",
      "undercut",
      "pompadour",
      "quiff",
      "shag",
      "milkmaid braids",
      "rope braid",
      "braided bun",
      "two-strand twists",
      "bubble ponytail",
      "micro bangs",
      "hair puff",
      "crew cut",
      "textured crop",
      "high-top fade",
      "caesar cut",
      "side-swept bangs",
      "wispy bangs",
      "wolf cut",
      "butterfly cut",
      "faux hawk",
      "mohawk",
      "tall spikes",
      "Fulani braids",
      "goddess braids",
      "passion twists",
      "None"
    ],
    "Any": [
      "Random",
      "worn down",
      "half up half down",
      "half-up bun",
      "high ponytail",
      "low ponytail",
      "side ponytail",
      "messy bun",
      "sleek bun",
      "top knot",
      "chignon",
      "side braid",
      "fishtail braid",
      "French braid",
      "dutch braids",
      "crown braid",
      "waterfall braid",
      "loose braids",
      "box braids",
      "cornrows",
      "locs",
      "space buns",
      "pigtails",
      "high pigtails",
      "low pigtails",
      "curled pigtails",
      "braided pigtails",
      "bantu knots",
      "afro",
      "twist-out",
      "updo",
      "French twist",
      "slicked back",
      "curtain bangs",
      "blunt bangs",
      "wet look",
      "windswept",
      "freshly blown out",
      "natural and unstyled",
      "tousled bedhead",
      "ballerina bun",
      "braided ponytail",
      "fade",
      "undercut",
      "pompadour",
      "quiff",
      "shag",
      "milkmaid braids",
      "rope braid",
      "braided bun",
      "two-strand twists",
      "bubble ponytail",
      "micro bangs",
      "hair puff",
      "crew cut",
      "textured crop",
      "high-top fade",
      "caesar cut",
      "side-swept bangs",
      "wispy bangs",
      "wolf cut",
      "butterfly cut",
      "hime cut",
      "faux hawk",
      "mohawk",
      "tall spikes",
      "Fulani braids",
      "goddess braids",
      "passion twists",
      "comb over",
      "mullet",
      "None"
    ]
  },
  "facial_hair": {
    "Female": [
      "Random",
      "None"
    ],
    "Male": [
      "Random",
      "stubble",
      "short beard",
      "full beard",
      "goatee",
      "mustache",
      "van dyke",
      "soul patch",
      "mutton chops",
      "five o'clock shadow",
      "None"
    ],
    "Any": [
      "Random",
      "stubble",
      "short beard",
      "full beard",
      "goatee",
      "mustache",
      "van dyke",
      "soul patch",
      "mutton chops",
      "five o'clock shadow",
      "None"
    ]
  },
  "hair_accessory": {
    "Female": [
      "Random",
      "hair bow",
      "oversized hair bow",
      "satin ribbon tied in hair",
      "silk headband",
      "knotted headband",
      "padded headband",
      "scrunchie",
      "claw clip",
      "small hair clip",
      "decorative hair pins",
      "jeweled hair comb",
      "thin scarf tied in hair",
      "flower crown",
      "None"
    ],
    "Male": [
      "Random",
      "thin headband",
      "bandana tied over hair",
      "None"
    ],
    "Any": [
      "Random",
      "hair bow",
      "oversized hair bow",
      "satin ribbon tied in hair",
      "silk headband",
      "knotted headband",
      "padded headband",
      "scrunchie",
      "claw clip",
      "small hair clip",
      "decorative hair pins",
      "jeweled hair comb",
      "thin scarf tied in hair",
      "flower crown",
      "thin headband",
      "bandana tied over hair",
      "None"
    ]
  },
  "makeup_style": {
    "Female": [
      "Random",
      "barely there natural makeup",
      "soft natural makeup",
      "fresh-faced dewy look",
      "classic no-makeup makeup",
      "soft everyday glam",
      "soft glam",
      "full glam",
      "bold glam",
      "heavy glam",
      "editorial makeup",
      "vintage 1950s pin-up makeup",
      "mod 1960s eye makeup",
      "gothic dark makeup",
      "club makeup",
      "None"
    ],
    "Male": [
      "Random",
      "barely there natural makeup",
      "soft natural makeup",
      "fresh-faced dewy look",
      "classic no-makeup makeup",
      "None"
    ],
    "Any": [
      "Random",
      "barely there natural makeup",
      "soft natural makeup",
      "fresh-faced dewy look",
      "classic no-makeup makeup",
      "soft everyday glam",
      "soft glam",
      "full glam",
      "bold glam",
      "heavy glam",
      "editorial makeup",
      "vintage 1950s pin-up makeup",
      "mod 1960s eye makeup",
      "gothic dark makeup",
      "club makeup",
      "None"
    ]
  },
  "legwear": {
    "Female": [
      "Random",
      "sheer black tights",
      "opaque black tights",
      "opaque cream tights",
      "fishnet tights",
      "patterned tights",
      "sheer stockings",
      "ribbed knee-high socks",
      "over-the-knee socks",
      "slouchy ankle socks",
      "None"
    ],
    "Male": [
      "Random",
      "ribbed crew socks",
      "athletic crew socks",
      "dark dress socks",
      "None"
    ],
    "Any": [
      "Random",
      "sheer black tights",
      "opaque black tights",
      "opaque cream tights",
      "fishnet tights",
      "patterned tights",
      "sheer stockings",
      "ribbed knee-high socks",
      "over-the-knee socks",
      "slouchy ankle socks",
      "ribbed crew socks",
      "athletic crew socks",
      "dark dress socks",
      "None"
    ]
  },
  "outerwear": {
    "Female": [
      "Random",
      "trench coat",
      "wool overcoat",
      "peacoat",
      "parka",
      "puffer coat",
      "shearling coat",
      "duffle coat",
      "wrap coat",
      "faux fur coat",
      "cape coat",
      "leather jacket",
      "denim jacket",
      "bomber jacket",
      "varsity jacket",
      "chore coat",
      "quilted jacket",
      "waxed field jacket",
      "rain jacket",
      "windbreaker",
      "None"
    ],
    "Male": [
      "Random",
      "trench coat",
      "wool overcoat",
      "peacoat",
      "parka",
      "puffer coat",
      "shearling coat",
      "duffle coat",
      "leather jacket",
      "denim jacket",
      "bomber jacket",
      "varsity jacket",
      "chore coat",
      "quilted jacket",
      "waxed field jacket",
      "rain jacket",
      "windbreaker",
      "None"
    ],
    "Any": [
      "Random",
      "trench coat",
      "wool overcoat",
      "peacoat",
      "parka",
      "puffer coat",
      "shearling coat",
      "duffle coat",
      "wrap coat",
      "faux fur coat",
      "cape coat",
      "leather jacket",
      "denim jacket",
      "bomber jacket",
      "varsity jacket",
      "chore coat",
      "quilted jacket",
      "waxed field jacket",
      "rain jacket",
      "windbreaker",
      "None"
    ]
  }
};
// <<< GENERATED DATA <<<

function isFieldWidget(w) {
  return w && Object.prototype.hasOwnProperty.call(FIELD_TO_GROUP, w.name);
}

function setWidgetValue(node, w, value) {
  if (!w) return;
  w.value = value;
  if (typeof w.callback === "function") {
    try { w.callback(value, app.canvas, node); } catch (e) { /* ignore */ }
  }
}

function lockToRandomValue(node, w) {
  const opts = (w.options && w.options.values) || [];
  const concrete = opts.filter((o) => o !== "Random" && o !== "None");
  if (!concrete.length) return;
  const pick = concrete[Math.floor(Math.random() * concrete.length)];
  setWidgetValue(node, w, pick);
}

// 1.7.0: lock every "Random" field to what ONE engine run resolves (POST /identity_forge/roll),
// so the locks honour the weights and constraints. Picking each dropdown uniformly could lock
// a pair the engine forbids. A field the run left absent locks to "None". Without the route
// (an older server) it falls back to the uniform pick rather than doing nothing.
async function rollAndLockAll(node, fields) {
  const widgets = {};
  for (const w of node.widgets || []) {
    if (w.type !== "button" && w.name !== "seed" && w.value != null) widgets[w.name] = w.value;
  }
  let values = null;
  try {
    const resp = await api.fetchApi("/identity_forge/roll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ widgets, seed: Math.floor(Math.random() * 2 ** 32) }),
    });
    if (resp.ok) values = (await resp.json()).values;
  } catch (e) { /* fall through to the uniform pick */ }
  if (!values) console.warn("[IdentityForge] /identity_forge/roll unavailable; rolling each field uniformly");
  for (const w of fields) {
    if (w.value !== "Random") continue;
    if (!values) { lockToRandomValue(node, w); continue; }
    const opts = (w.options && w.options.values) || [];
    const v = Object.prototype.hasOwnProperty.call(values, w.name) ? values[w.name] : "None";
    if (opts.includes(v)) setWidgetValue(node, w, v);
  }
}

// --- collapse helpers (hide a widget without losing its type) -------------
function hideWidget(w) {
  if (w.__hidden) return;
  w.__hidden = true;
  w.__origType = w.type;
  w.__origComputeSize = w.computeSize;
  w.type = "if_hidden";
  w.computeSize = () => [0, -4];
}

function showWidget(w) {
  if (!w.__hidden) return;
  w.__hidden = false;
  w.type = w.__origType;
  // A widget that never had its own computeSize saved `undefined` here.
  // Reassigning `w.computeSize = undefined` still leaves it as an *own*
  // property (value undefined), which some layout checks treat differently
  // from the property being absent entirely -- delete it instead so a
  // re-expanded widget is indistinguishable from one that was never
  // collapsed.
  if (w.__origComputeSize) {
    w.computeSize = w.__origComputeSize;
  } else {
    delete w.computeSize;
  }
  w.__origType = null;
  w.__origComputeSize = null;
}

function resize(node) {
  if (typeof node.computeSize === "function") {
    const sz = node.computeSize();
    node.setSize([Math.max(node.size[0], sz[0]), sz[1]]);
  }
  node.setDirtyCanvas(true, true);
}

//: The first widget this file adds. Its presence IS the re-entry guard below --
//: a structural check rather than a flag, so it also holds for a node rebuilt by
//: "Fix node (recreate)", which produces a genuinely new node object.
const ALL_RANDOM_LABEL = "🎲 Unlock all (set to Random)";

//: 1.8.0 -- save `widgets_values` in SCHEMA order, so a tool without a browser can read it.
//: ComfyUI saves one value per entry of `node.widgets`, positionally. This file re-sorts
//: the widgets and inserts buttons and headers, so the saved array no longer matched the
//: node's declared inputs. The visual grouping stays (in the Nodes 2.0 renderer array
//: order IS display order); only the SAVED array is written in schema order, marked with
//: a node property so a load can tell it from a pre-1.8.0 interleaved save. The same
//: three helpers live in identity_forge_creature.js and identity_forge_cosplayer.js.
const WIDGET_ORDER_PROPERTY = "if_widget_order";

function serializeInSchemaOrder(node, o) {
  const schema = node.__ifSchemaWidgets;
  if (!schema || !o) return;
  o.widgets_values = schema.map((w) => w.value);
  o.properties = { ...(o.properties || {}), [WIDGET_ORDER_PROPERTY]: "schema" };
}

/** Saved schema-order values expanded into display order, or null for an unmarked save. */
function expandSchemaOrderValues(node, info) {
  const schema = node.__ifSchemaWidgets;
  const values = info?.widgets_values;
  if (!schema || !Array.isArray(values)) return null;
  if (info.properties?.[WIDGET_ORDER_PROPERTY] !== "schema") return null;
  // A widget the save does not reach (a field appended in a later release) keeps its default.
  return (node.widgets || []).map((w) => {
    const i = schema.indexOf(w);
    return i > -1 && i < values.length ? values[i] : w.value;
  });
}

function setupIdentityForge(node) {
  const original = node.widgets ? node.widgets.slice() : [];
  if (!original.length) return;
  // Re-entry guard: onNodeCreated can fire again for the same node on some paths.
  // Without it a second call appends a second pair of master buttons and a second
  // set of group headers, and wraps the gender callback twice. The Cosplayer file
  // has had this since 0.89.0; the other four setups had not (0.97.0).
  if (original.some((w) => w.name === ALL_RANDOM_LABEL)) return;
  node.__ifSchemaWidgets = original;

  const fields = original.filter(isFieldWidget);
  const fieldSet = new Set(fields);
  // Everything that isn't a randomizable field — the seed (and its auto-added
  // control_after_generate widget) and the global controls (gender, wardrobe,
  // hair_color_scope, accessory_density, location_setting) — kept in original
  // schema order. Filtering by "not a field" (rather than a name allow-list)
  // means linked/auto widgets like control_after_generate are never dropped.
  const preFields = original.filter((w) => !fieldSet.has(w));

  // --- master buttons ---
  // "Random" on a field = randomize it each run; any concrete value = lock it.
  const allRandom = node.addWidget("button", ALL_RANDOM_LABEL, null, () => {
    for (const w of fields) setWidgetValue(node, w, "Random");
    resize(node);
  }, { serialize: false });

  const lockAll = node.addWidget("button", "🔒 Roll + lock all fields", null, async () => {
    await rollAndLockAll(node, fields);
    resize(node);
  }, { serialize: false });

  // --- group headers + collapse ---
  const groups = new Map();
  for (const groupName of GROUP_ORDER) groups.set(groupName, []);
  for (const w of fields) {
    const g = FIELD_TO_GROUP[w.name];
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(w);
  }

  const headers = [];
  const ordered = [...preFields, allRandom, lockAll];
  for (const [groupName, groupWidgets] of groups) {
    if (!groupWidgets.length) continue;
    const state = { collapsed: false };
    const header = node.addWidget("button", "▾ " + groupName, null, () => {
      state.collapsed = !state.collapsed;
      header.name = (state.collapsed ? "▸ " : "▾ ") + groupName;
      for (const w of groupWidgets) (state.collapsed ? hideWidget : showWidget)(w);
      resize(node);
    }, { serialize: false });
    headers.push(header);
    ordered.push(header, ...groupWidgets);
  }

  // Safety net: append any original widget we didn't explicitly place, so a
  // future auto-added widget can never silently disappear.
  const placed = new Set(ordered);
  for (const w of original) if (!placed.has(w)) ordered.push(w);

  // Re-order the widget array so headers sit above their groups.
  node.widgets = ordered.filter((w, i) => ordered.indexOf(w) === i);

  // --- gender pool swapping ---
  const genderW = original.find((w) => w.name === "gender");
  if (genderW) {
    const prev = genderW.callback;
    genderW.callback = function (value) {
      if (typeof prev === "function") prev.apply(this, arguments);
      applyGender(node, value);
    };
    applyGender(node, genderW.value);
  }

  resize(node);
}

function applyGender(node, gender) {
  for (const [field, pools] of Object.entries(GENDER_POOLS)) {
    const w = (node.widgets || []).find((x) => x.name === field);
    if (!w || !w.options) continue;
    const opts = pools[gender] || pools["Any"];
    w.options.values = opts.slice();
    if (!opts.includes(w.value)) setWidgetValue(node, w, "Random");
  }
  node.setDirtyCanvas(true, true);
}

/**
 * Fields added in a release AFTER the workflow being loaded was saved, newest
 * release first. Each entry is one release's additions.
 *
 * **Why this exists.** `widgets_values` is a positional array and ComfyUI restores it
 * 1:1 against `node.widgets` -- INCLUDING the buttons and group headers this file
 * inserts, and regardless of `serialize: false`, which is honoured in neither
 * direction. `setupIdentityForge` then re-sorts `node.widgets` into group order, so a
 * field appended at the end of FIELD_DEFINITIONS does NOT land at the end of the
 * array the loader indexes into: `tattoos` sits in Body, at position 25 of 88.
 *
 * The consequence, measured against a real 0.89.0-shaped array on a live instance:
 * 60 of 85 widgets restored one or more slots out. Appending in Python is necessary
 * but NOT sufficient, and a fixture that only compares schema key order cannot see
 * it -- that check passes while the node is broken.
 *
 * The pack learned this the expensive way at 0.89.0, when the Cosplayer node's
 * `franchise_filter` was added with `serialize: false` on the reasoning that a
 * non-serializing widget cannot disturb `widgets_values`. That is true when WRITING
 * and false when READING, and every existing Cosplayer node had to be recreated.
 */
const FIELDS_ADDED_BY_RELEASE = [
  ["gaze"], // 2.0.0
  ["outerwear"], // 1.5.0
  ["tattoos", "tattoo_placement", "legwear"], // 0.90.0
];

/**
 * Pad a legacy `widgets_values` so each value lands on the widget that saved it.
 *
 * Walks releases newest-first, and for each one whose additions exactly account for
 * the shortfall, splices this node's default into the slot every new widget occupies
 * *now*. Length is the only signal available (the array carries no names), so the
 * match has to be exact: a length that corresponds to no known release is left
 * untouched rather than guessed at, because a wrong guess silently scrambles a
 * workflow instead of failing.
 *
 * Deliberately silent. There is no toast, banner or console warning: the values are
 * restored correctly, so there is nothing for the user to act on, and a notice that
 * fires on every load of an older workflow is an irritant.
 */
function padLegacyWidgetValues(node, values) {
  const widgets = node.widgets || [];
  const total = widgets.length;
  if (!Array.isArray(values) || values.length >= total) return values;

  // A workflow N releases old is missing exactly the newest N releases' fields, so
  // grow the missing set newest-first until it accounts for the shortfall, then
  // splice ALL of them in one ascending pass. Padding release by release (the
  // pre-1.5.0 loop) put a newer field that sits AFTER an older one in the wrong
  // slot: the older release's later splices shifted it right.
  const missing = [];
  for (const added of FIELDS_ADDED_BY_RELEASE) {
    missing.push(...added);
    if (values.length + missing.length > total) break;
    if (values.length + missing.length < total) continue;
    const slots = missing.map((name) => widgets.findIndex((w) => w.name === name));
    if (slots.includes(-1)) break;
    const padded = values.slice();
    for (const slot of slots.sort((a, b) => a - b)) {
      padded.splice(slot, 0, widgets[slot]?.value ?? "Random");
    }
    return padded;
  }
  return values;
}

app.registerExtension({
  name: "identity_forge.ui",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "IdentityForge") return;
    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated ? onNodeCreated.apply(this, arguments) : undefined;
      try {
        setupIdentityForge(this);
      } catch (err) {
        console.error("[IdentityForge] frontend setup failed:", err);
      }
      return result;
    };

    const onSerialize = nodeType.prototype.onSerialize;
    nodeType.prototype.onSerialize = function (o) {
      const result = onSerialize ? onSerialize.apply(this, arguments) : undefined;
      try {
        serializeInSchemaOrder(this, o);
      } catch (err) {
        console.error("[IdentityForge] schema-order save failed:", err);
      }
      return result;
    };

    // Must wrap `configure` itself, not `onConfigure`: LiteGraph applies
    // widgets_values and THEN calls onConfigure, so by then the damage is done.
    // `onNodeCreated` has already run at this point, so node.widgets is built and
    // grouped and the new fields can be located by name.
    const configure = nodeType.prototype.configure;
    nodeType.prototype.configure = function (info) {
      try {
        const expanded = expandSchemaOrderValues(this, info);
        if (expanded) {
          info = { ...info, widgets_values: expanded };
        } else if (info && Array.isArray(info.widgets_values)) {
          info = { ...info, widgets_values: padLegacyWidgetValues(this, info.widgets_values) };
        }
      } catch (err) {
        console.error("[IdentityForge] legacy widget mapping failed:", err);
      }
      return configure ? configure.apply(this, [info]) : undefined;
    };
  },
});
