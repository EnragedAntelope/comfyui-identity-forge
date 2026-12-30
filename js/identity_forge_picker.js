import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

/*
 * Identity Forge roster picker — Phase 4b (1.1.0).
 *
 * A searchable modal over the whole roster (cosplayers, archetypes, creatures),
 * attached to the three preset nodes' primary combo: IdentityForgeCosplayer's
 * `character`, IdentityForgeArchetype's `archetype`, IdentityForgeCreature's
 * `creature`. Ported from comfyui-stylebook's js/stylebook_gallery.js (the
 * picker dialog shape, the debounced search input, the focus trap, the
 * bulk-data lazy-fetch pattern) with everything sprite/atlas-related dropped:
 * this pack ships text-first cards, with images an explicit opt-in.
 *
 * Data comes from js/identity_forge_roster.json (scripts/generate_js_data.py),
 * a flat array of ~3000 entries tagged by `kind`. It is fetched lazily as
 * `.json`, never imported as `.js` -- ComfyUI globs **\/*.js under a pack's web
 * directory and imports every hit at app start, so a ~1MB module here would be
 * a startup tax on every user regardless of whether they use this pack's
 * character-name nodes at all.
 *
 * Search: case-insensitive, over each entry's own fields plus its `haystack`, with
 * every whitespace-split query token required (AND, order-independent) --
 * the one deliberate improvement over stylebook's single-substring match.
 * The tab and the query compose: a query is filtered *within* the active tab,
 * and the "All" tab is what searches every kind at once. This replaced the
 * original "a query spans every tab, tabs only apply to an empty box"
 * behaviour, which silently threw away the category the user had chosen the
 * moment they typed -- there was no way to search inside one kind at all.
 * Discoverability of the other kinds is kept by two additions rather than by
 * overriding the tab: while filtering, each tab shows its own match count
 * (so "Creatures (7)" is visible from the Cosplayers tab), and a tab whose
 * count is zero under the current query/facet renders dimmed. When the active
 * tab has no matches but another does, the empty state says so and offers a
 * one-click switch to "All".
 *
 * Scope note (also destined for the docs, by a later task): this searches
 * *roster entries* -- named cosplayers, archetypes, creatures -- not the
 * randomizable field pools on the main IdentityForge node. Said in the
 * modal's footer, which is visible in every state including the empty one.
 *
 * The trigger button is a floating DOM element positioned over the node's
 * canvas rect, tracked by a single shared requestAnimationFrame loop. It is
 * never added to `node.widgets`, so it can never occupy a `widgets_values`
 * slot -- unlike a `serialize: false` widget, which the 0.89.0 franchise_filter
 * incident (see WIDGETS_ADDED_BY_RELEASE in identity_forge_cosplayer.js) showed
 * still consumes one on *read*, forcing every existing node to be recreated.
 * random_pool (Task 2, 1.1.0) already occupies the trailing slot that scheme
 * would need next; this button deliberately never enters that bookkeeping at
 * all, so it adds no row to any repair table.
 *
 * Every failure here is caught so the node still works with no picker at all.
 */

// --- roster data (lazy .json fetch) -----------------------------------------

const ROSTER_FILE = "identity_forge_roster.json";
//: 2.21.0: {character: [main look's text, each alternate's text...]}, same order as
//: the entry's `looks`. Its own file, so only opening a looks view pays for it.
const LOOKS_FILE = "identity_forge_looks.json";
const MAIN_LOOK = "Main look"; // the costume widget's first option, verbatim

function assetURL(relative) {
  try {
    return new URL(relative, import.meta.url).href;
  } catch (_) {
    return relative;
  }
}

let roster = null; // sorted array, once loaded
let rosterPromise = null;

/**
 * Compare two roster names the way a person browsing alphabetically expects
 * (numeric-aware, accent/case-insensitive), falling back to code-point order
 * if Intl is unavailable -- a frontend failure here must degrade, not break.
 */
const compareNames = (() => {
  try {
    const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
    return (a, b) => collator.compare(a.name, b.name) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
  } catch (_) {
    return (a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
  }
})();

/**
 * Fetch the roster index, once. Copies loadBulkData's retry semantics from
 * stylebook_gallery.js: the promise is nulled on failure so a later retry
 * (the placeholder's "Try again" button) actually re-fetches instead of
 * re-resolving the same rejection for the rest of the session.
 */
function loadRoster() {
  if (roster) return Promise.resolve(roster);
  if (!rosterPromise) {
    rosterPromise = fetch(assetURL("./" + ROSTER_FILE))
      .then((response) => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then((data) => {
        if (!Array.isArray(data)) throw new Error("roster is not an array");
        roster = data.slice().sort(compareNames);
        return roster;
      })
      .catch((error) => {
        rosterPromise = null;
        throw error;
      });
  }
  return rosterPromise;
}

let looksPromise = null;

/** What every look wears, fetched once; a failed fetch gives {} and is retried next time. */
function loadLooks() {
  if (!looksPromise) {
    looksPromise = fetch(assetURL("./" + LOOKS_FILE))
      .then((response) => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .catch((error) => {
        console.warn("[IdentityForgePicker] could not load the looks text", error);
        looksPromise = null;
        return {};
      });
  }
  return looksPromise;
}

// --- kinds -------------------------------------------------------------------

const KIND_LABEL = { cosplayer: "Cosplayers", archetype: "Archetypes", creature: "Creatures" };
//: Gallery folder names differ from the roster's `kind` strings (the cosplay
//: gallery folder is "cosplay", not "cosplayer") -- see gallery/cosplay/publish.py's
//: GALLERY_KIND / REL_DIR.
//: "look" is no roster kind: it is the gallery of alternate looks (2.21.0).
const KIND_GALLERY_FOLDER = {
  cosplayer: "cosplay", archetype: "archetypes", creature: "creatures", look: "looks",
};
const TAB_ALL = "__all__";
const TABS = [TAB_ALL, "cosplayer", "archetype", "creature"];

function tabLabel(tab) {
  return tab === TAB_ALL ? "All" : KIND_LABEL[tab] || tab;
}

// --- search: word-start, multi-token AND, case-insensitive -------------------
//
// 2.5.0: a token matches where a WORD starts in the description ("bow" finds
// "bow tie" and "bowler hat", no longer "elbow" or "rainbow"), or anywhere in
// the entry's name. A quoted phrase ("bow tie") is one token. SEARCH_ALSO widens
// a few words to their synonyms and to the compounds the roster really uses
// (scripts measured: "suit" alone missed 235 "bodysuit" entries under word-start).
// Directional on purpose: "pants" finds trousers, "jeans" does not find slacks.

const SEARCH_ALSO = {
  pants: ["trousers", "slacks", "jeans", "sweatpants", "breeches"],
  trousers: ["pants", "slacks"],
  suit: ["bodysuit", "jumpsuit", "catsuit", "supersuit", "tracksuit", "spacesuit", "swimsuit", "wetsuit", "plugsuit", "batsuit", "exosuit"],
  sword: ["longsword", "greatsword", "broadsword", "katana", "sabre", "saber", "rapier", "scimitar", "cutlass"],
  coat: ["waistcoat", "tailcoat", "overcoat", "greatcoat", "raincoat", "trenchcoat", "longcoat"],
  dress: ["minidress", "sundress", "gown"],
  skirt: ["miniskirt", "overskirt"],
  shirt: ["sweatshirt", "undershirt", "overshirt"],
  glasses: ["sunglasses", "spectacles", "eyeglasses"],
  gun: ["shotgun", "handgun", "minigun", "railgun", "pistol", "rifle", "revolver", "blaster"],
  band: ["headband", "armband", "wristband", "hairband"],
  sweater: ["jumper", "pullover"],
  sneakers: ["trainers"],
  trainers: ["sneakers"],
  gray: ["grey"],
  grey: ["gray"],
  blonde: ["blond"],
  armor: ["armour"],
  armour: ["armor"],
  color: ["colour"],
  colour: ["color"],
  mustache: ["moustache"],
  moustache: ["mustache"],
  saber: ["sabre"],
  sabre: ["saber"],
  robot: ["android", "droid", "cyborg", "mech"],
};

// Accents and special letters fold to their plain-keyboard form on both sides,
// so a typed "día" or "DÍA" still finds Dia de los Muertos, and "pokémon" finds Pokemon.
const FOLD_EXTRA = { "ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i" };

function fold(text) {
  return String(text || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
    .replace(/[øæœßłđðþı]/g, (c) => FOLD_EXTRA[c]);
}

const foldedEntries = new WeakMap(); // entry -> { name, haystack }, folded once

/** Everything a search reads: the fields the entry already carries, then its `haystack`. */
function searchText(entry) {
  return [entry.name, entry.franchise, entry.category, entry.gender, entry.haystack].filter(Boolean).join(" ");
}

function foldedEntry(entry) {
  let f = foldedEntries.get(entry);
  if (!f) {
    f = { name: fold(entry.name), haystack: fold(searchText(entry)) };
    foldedEntries.set(entry, f);
  }
  return f;
}

function tokenize(query) {
  const tokens = [];
  for (const m of fold(query).matchAll(/"([^"]*)"|(\S+)/g)) {
    const token = (m[1] ?? m[2]).trim().replace(/\s+/g, " ");
    if (token) tokens.push(token);
  }
  return tokens;
}

const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const tokenPatterns = new Map(); // token -> RegExp, built once per distinct token

function tokenPattern(token) {
  let re = tokenPatterns.get(token);
  if (!re) {
    const words = [token, ...(SEARCH_ALSO[token] || [])].map(escapeRegExp);
    // 2.8.0: "boots" also finds a lone "boot". The singular must end its word, so
    // "pants" never reaches "panther"; "glasses" gains only "glasse", never "glass".
    if (/[a-z]{3}s$/.test(token) && !token.endsWith("ss")) {
      words.push(escapeRegExp(token.slice(0, -1)) + "(?![a-z0-9])");
    }
    re = new RegExp("(?:^|[^a-z0-9])(?:" + words.join("|") + ")");
    tokenPatterns.set(token, re);
  }
  return re;
}

function matchesQuery(entry, tokens) {
  if (!tokens.length) return true;
  const { name, haystack } = foldedEntry(entry);
  return tokens.every((token) => name.includes(token) || tokenPattern(token).test(haystack));
}

/** The one alternate look a search named, unless it also fits the entry's own name. */
function lookNamedBy(query, entry) {
  const tokens = tokenize(query);
  const all = (text) => tokens.every((token) => fold(text).includes(token));
  if (!tokens.length || all(entry.name)) return null;
  const named = (entry.looks || []).filter(all);
  return named.length === 1 ? named[0] : null;
}

// --- trait facets -------------------------------------------------------------
//
// Mirrors nodes/identity_forge_cosplayer.py's _SPECIAL_SCOPES keys and the three
// random_pool values verbatim, so browsing here and randomizing on the Cosplayer
// node share one vocabulary. Do not rename any of these strings.
//
// Each cosplayer entry in the roster index carries a `traits` list of structured
// flags ("giant", "tiny", "masked", "mascot", "beast", "nonhuman") emitted by
// scripts/generate_js_data.py from the same schema keys the backend predicates
// read; tests/test_js_sync.py keeps the two equal. Facets read the flags and
// never the prose `haystack` -- a substring search over costume text put Poison
// Ivy ("tiny leaves") under Tiny. Trait facets match cosplayers only, because
// the Cosplayer node's random_scope / random_pool are their stated purpose.
const FACET_ALL = "All characters";
const FACET_GIANT = "Giant characters";
const FACET_TINY = "Tiny characters";
const FACET_NONHUMAN = "Non-human / colored";
const FACET_MASKED = "Masked";
const FACET_MASCOT = "Mascot / full-suit";
const FACET_BEAST = "Beast / non-humanoid";
const FACET_PEOPLE = "People only — no mascot suits or beasts";
const FACET_MASCOT_POOL = "Mascot suits and beasts only";

//: Picker only (2.13.0): characters whose `costume` dropdown offers other outfits.
const FACET_LOOKS = "Has alternate looks";

const FACETS = [
  FACET_ALL, FACET_LOOKS, FACET_GIANT, FACET_TINY, FACET_NONHUMAN, FACET_MASKED,
  FACET_MASCOT, FACET_BEAST, FACET_PEOPLE, FACET_MASCOT_POOL,
];

function hasTrait(entry, ...traits) {
  if (entry.kind !== "cosplayer") return false;
  const have = entry.traits || [];
  return traits.some((t) => have.includes(t));
}

// Gender filter (2.1.0). An entry with no single gender (creatures, "Any"
// archetypes) suits either choice, so it stays visible under both.
const GENDER_ANY = "Any gender";
const GENDERS = [GENDER_ANY, "Female", "Male"];

function matchesGender(entry, gender) {
  return gender === GENDER_ANY || !entry.gender || entry.gender === "Any" || entry.gender === gender;
}

// Franchise filter (2.2.0). Only cosplayers carry a franchise, so picking one
// narrows to cosplayers. 2.5.0: a type-to-filter box (there are hundreds of
// franchises) with the franchises as suggestions. Text that names a franchise
// exactly keeps only that one; any other text keeps every franchise containing it
// ("star" -> Star Wars and Star Trek). Empty means all.
const FRANCHISE_ALL = "";
let pickerSerial = 0; // unique datalist ids, one per picker

function franchiseMatcher(text, entries) {
  const q = fold(text).trim();
  if (!q) return null;
  const exact = entries.some((e) => e.franchise && fold(e.franchise) === q);
  return exact
    ? (e) => Boolean(e.franchise) && fold(e.franchise) === q
    : (e) => Boolean(e.franchise) && fold(e.franchise).includes(q);
}

function franchiseGroups(entries) {
  const groups = new Map();
  for (const e of entries) {
    if (!e.franchise) continue;
    const category = e.category || "Other";
    if (!groups.has(category)) groups.set(category, new Set());
    groups.get(category).add(e.franchise);
  }
  const byText = (a, b) => a.localeCompare(b, undefined, { sensitivity: "base" });
  return [...groups.keys()].sort(byText).map((c) => [c, [...groups.get(c)].sort(byText)]);
}

const FACET_PREDICATES = {
  [FACET_ALL]: () => true,
  [FACET_LOOKS]: (e) => Boolean(e.looks?.length),
  [FACET_GIANT]: (e) => hasTrait(e, "giant"),
  [FACET_TINY]: (e) => hasTrait(e, "tiny"),
  [FACET_MASKED]: (e) => hasTrait(e, "masked"),
  [FACET_MASCOT]: (e) => hasTrait(e, "mascot"),
  [FACET_BEAST]: (e) => hasTrait(e, "beast"),
  [FACET_NONHUMAN]: (e) => hasTrait(e, "nonhuman"),
  [FACET_PEOPLE]: (e) => e.kind === "cosplayer" && !hasTrait(e, "mascot", "beast"),
  [FACET_MASCOT_POOL]: (e) => hasTrait(e, "mascot", "beast"),
};

/** Trait chips shown on a card. "mascot" implies "masked" -- show the more specific one only. */
function traitChips(entry) {
  const chips = [];
  if (hasTrait(entry, "mascot")) chips.push("mascot");
  else if (hasTrait(entry, "masked")) chips.push("masked");
  if (hasTrait(entry, "beast")) chips.push("beast");
  if (hasTrait(entry, "giant")) chips.push("giant");
  if (hasTrait(entry, "tiny")) chips.push("tiny");
  return chips;
}

// --- opt-in thumbnails --------------------------------------------------------
//
// Text-first, zero image payload by default. Enabling "Show preview images"
// fetches the gallery manifest for a kind and lazy-loads <img> tags via
// IntersectionObserver. 2.3.0: both go through the pack's own server routes
// (nodes/gallery_cache.py), which fetch the gh-pages gallery and keep it on
// disk -- ComfyUI's --offline CSP allows only the page's own origin, and the
// cache also keeps previews showing after the network goes away. Gallery
// manifests are deployment output on gh-pages, not source artifacts on main.

const GH_PAGES_GALLERY_ROOT = "https://enragedantelope.github.io/comfyui-identity-forge/gallery/";
const PREVIEW_PREF_KEY = "identity_forge.picker.show_previews";

/** The public gallery page (the "Open the full gallery" links). */
function galleryFolderURL(kind) {
  return GH_PAGES_GALLERY_ROOT + KIND_GALLERY_FOLDER[kind] + "/";
}

/** The same folder through the server's cache, on ComfyUI's own origin. */
function galleryCacheURL(kind) {
  return api.apiURL("/identity_forge/gallery/" + KIND_GALLERY_FOLDER[kind] + "/");
}

function galleryImageURL(kind, relative) {
  return galleryCacheURL(kind) + relative.split("/").map(encodeURIComponent).join("/");
}

function formatMegabytes(bytes) {
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function loadPreviewPref() {
  try {
    return window.localStorage.getItem(PREVIEW_PREF_KEY) === "1";
  } catch (_) {
    return false;
  }
}

function savePreviewPref(value) {
  try {
    window.localStorage.setItem(PREVIEW_PREF_KEY, value ? "1" : "0");
  } catch (_) {
    /* best-effort; the toggle simply resets next session */
  }
}

// --- starred entries (2.6.0) -------------------------------------------------
// A per-browser favourites list, keyed "kind:name" so one set serves every
// picker. localStorage can be missing or throw (private window, blocked site
// data); stars then last only until the page reloads.

const STARRED_KEY = "identity_forge.picker.starred";
let starred = null;

function starKey(entry) {
  return entry.kind + ":" + entry.name;
}

function starredSet() {
  if (starred) return starred;
  starred = new Set();
  try {
    const saved = JSON.parse(window.localStorage.getItem(STARRED_KEY) || "[]");
    if (Array.isArray(saved)) for (const key of saved) if (typeof key === "string") starred.add(key);
  } catch (_) { /* unreadable or blocked storage: start empty */ }
  return starred;
}

function toggleStar(entry) {
  const set = starredSet();
  const key = starKey(entry);
  if (set.has(key)) set.delete(key);
  else set.add(key);
  try {
    window.localStorage.setItem(STARRED_KEY, JSON.stringify([...set]));
  } catch (_) { /* best-effort, see above */ }
  return set.has(key);
}

//: kind -> Promise<Map<name, image-relative-path>>, held ONLY while a fetch
//: for that kind is in flight -- cleared the instant it settles, success or
//: failure, via `.finally()`. This is deliberately NOT a cache of the
//: resolved value (an earlier revision was, and that had two problems: (1)
//: it overwrote itself with the bare Map once the fetch resolved, so every
//: *second* call to loadManifest() for an already-loaded kind returned a
//: non-Promise -- the sole call site unconditionally chains `.then()` on the
//: result, so that threw `TypeError: ...then is not a function` inside
//: open()'s try/catch, silently breaking the dialog open for that kind until
//: a full page reload reset the module-level cache; (2) even fixed to always
//: return a Promise, an indefinite JS-level cache never expires for the life
//: of the tab, defeating GitHub Pages' own freshness contract for this file
//: -- confirmed via `curl -I` on the live manifest: `Cache-Control:
//: max-age=600` plus an `ETag`. A long-lived ComfyUI tab could show a stale
//: manifest forever with no way to force a refresh short of reloading the
//: whole page. Letting every call past the in-flight window issue a plain
//: `fetch()` again hands both problems to the browser's own HTTP cache,
//: which already does this correctly: within the 10-minute window it serves
//: the response from cache with no network round trip; past it, the
//: `ETag` lets the server answer 304 instead of re-sending the body. The
//: in-flight Promise is still cached (not skipped entirely) so that
//: `renderGrid()` firing once per currently-visible kind -- on open, every
//: tab switch, every debounced keystroke, every facet change -- can't fire
//: duplicate concurrent requests for the same kind while one is already on
//: the wire. See the 1.1.0 fix-round report (bug 3) for the full history.
//: Never surfaces an error: a failed or offline fetch resolves (not rejects)
//: to an empty Map so cards silently stay text-only, and (per the above) the
//: very next call retries on its own -- no separate retry bookkeeping needed.
const manifestFetches = new Map();

function loadManifest(kind) {
  if (manifestFetches.has(kind)) return manifestFetches.get(kind);
  const promise = fetch(galleryCacheURL(kind) + "manifest.json")
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json();
    })
    .then((data) => {
      const map = new Map();
      for (const entry of (data && data.entries) || []) {
        if (entry && entry.has_image && entry.image) map.set(entry.name, entry.image);
      }
      return map;
    })
    .catch(() => new Map())
    .finally(() => {
      manifestFetches.delete(kind);
    });
  manifestFetches.set(kind, promise);
  return promise;
}

// --- widget plumbing (same pattern as every other js/*.js file here) --------

function findWidget(node, name) {
  return (node.widgets || []).find((w) => w.name === name);
}

function setWidgetValue(node, widget, value) {
  if (!widget) return;
  widget.value = value;
  if (typeof widget.callback === "function") {
    try {
      widget.callback(value, app.canvas, node);
    } catch (error) {
      console.error("[IdentityForgePicker] widget callback failed", error);
    }
  }
}

// --- the dialog ---------------------------------------------------------------

const CSS_MARKER = "data-identity-forge-picker-css";

function injectCSS() {
  if (document.querySelector("[" + CSS_MARKER + "]")) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = assetURL("./identity_forge_picker.css");
  link.setAttribute(CSS_MARKER, "1");
  document.head.appendChild(link);
}

class IdentityForgePicker {
  /**
   * @param {object} config
   *   title                 dialog heading
   *   kind                  "cosplayer" | "archetype" | "creature" -- the only
   *                          kind selectable from this attachment point
   *   node                  the node this picker is attached to
   *   targetWidgetName      the combo widget the picker writes into
   *   franchiseFilterWidgetName  optional -- re-synced after a pick so the
   *                          "current selection is always reachable" rule holds
   */
  constructor(config) {
    this.config = config;
    this.query = "";
    this.activeTab = config.kind;
    this.facet = FACET_ALL;
    this.gender = GENDER_ANY;
    this.franchise = FRANCHISE_ALL;
    this.starredOnly = false;
    this.showPreviews = loadPreviewPref();
    this.focusIndex = 0;
    this.visible = [];
    this.overlay = null;
    this.previousFocus = null;
    this.imageObserver = null;
    this.looksEntry = null; // the character whose looks view covers the grid
    this._place = null; // where the grid was scrolled to, see placeNow()
  }

  /** The node's own pick -- also while queueEach() is putting other names in the widget. */
  currentPick() {
    if (this._queueing) return this._queueing.pick;
    return findWidget(this.config.node, this.config.targetWidgetName)?.value;
  }

  /**
   * Where the grid is scrolled to: the first card showing and how far it sits from the
   * grid's top edge. A card rather than a pixel count, so it survives a resized window
   * (other column count) and a list that lost an entry above it.
   */
  placeNow() {
    const grid = this.grid;
    if (!grid || !this.visible.length) return null;
    const top = grid.getBoundingClientRect().top;
    let first = 0;
    if (grid.scrollTop > 0) {
      while (first < this.visible.length - 1
        && grid.children[first].getBoundingClientRect().bottom <= top) first += 1;
    }
    const focused = this.visible[this.focusIndex];
    return {
      pick: this.currentPick(),
      key: starKey(this.visible[first]),
      offset: grid.children[first].getBoundingClientRect().top - top,
      scrollTop: grid.scrollTop,
      focused: focused ? starKey(focused) : null,
    };
  }

  goTo(place) {
    const grid = this.grid;
    const tile = grid.children[this.visible.findIndex((e) => starKey(e) === place.key)];
    if (!tile) grid.scrollTop = place.scrollTop;
    else grid.scrollTop += tile.getBoundingClientRect().top - grid.getBoundingClientRect().top - place.offset;
  }

  open() {
    if (this.overlay) return;
    this.previousFocus = document.activeElement;
    // 2.5.0: reopen on the node's current pick. 2.21.0: but where the picker was left,
    // when that pick has not changed since (see close()).
    this._opening = true;
    try {
      this.build();
      document.body.appendChild(this.overlay);
    } catch (error) {
      console.error("[IdentityForgePicker] failed to open", error);
      this.close();
      return;
    }
    requestAnimationFrame(() => {
      try {
        // Selected, so a restored query is visible yet replaced by the first keystroke.
        if (this.searchInput) {
          this.searchInput.focus();
          this.searchInput.select();
        }
      } catch (_) { /* ignore */ }
    });
    // The dialog appears immediately; the fetch happens inside a frame that
    // already exists, rather than behind an unresponsive button.
    this.ensureData();
  }

  ensureData() {
    if (roster) {
      this.renderGrid();
      return;
    }
    this.renderTabs();
    this.showPlaceholder("Loading roster…");
    const opened = this.overlay;
    loadRoster().then(
      () => {
        if (this.overlay !== opened) return;
        this.renderGrid();
      },
      (error) => {
        if (this.overlay !== opened) return;
        console.error("[IdentityForgePicker] could not load the roster index", error);
        this.showPlaceholder(
          "Could not load the roster index. Check that the pack's js/ folder is complete, then try again.",
          () => this.ensureData(),
        );
      },
    );
  }

  showPlaceholder(message, onRetry) {
    if (!this.grid) return;
    this.grid.replaceChildren();
    this._focused = null;
    const box = document.createElement("div");
    box.className = "if-picker-empty";
    box.textContent = message;
    if (onRetry) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "if-picker-btn";
      retry.textContent = "Try again";
      retry.addEventListener("click", onRetry);
      box.append(document.createElement("br"), retry);
    }
    this.grid.appendChild(box);
    if (this.count) this.count.textContent = "";
    this.visible = [];
  }

  close() {
    // A looks view stored the grid's place when it opened over it.
    if (!this.looksEntry) this._place = this.placeNow() || this._place;
    else if (this._place) this._place.pick = this.currentPick();
    this.looksEntry = null;
    this.looksPanel = null;
    if (this.imageObserver) {
      this.imageObserver.disconnect();
      this.imageObserver = null;
    }
    if (this.overlay && this.overlay.parentNode) {
      this.overlay.parentNode.removeChild(this.overlay);
    }
    this.overlay = null;
    this.grid = null;
    this.tabs = null;
    this.count = null;
    this.searchInput = null;
    this._focused = null;
    if (this._searchTimer) {
      clearTimeout(this._searchTimer);
      this._searchTimer = null;
    }
    // The search, tab and facet deliberately SURVIVE close() (1.5.0): search for
    // "princess", pick one, reopen, and the same filtered view is waiting. The
    // state lives on this per-node picker instance and nowhere else, so a page
    // reload or a reloaded workflow (new node objects, new pickers) always starts
    // unfiltered -- nothing is written to storage. build() writes the state back
    // into the rebuilt controls, which is what keeps the 1.1.0 fix intact: the box
    // must never read empty while the grid is still narrowed by an old query.
    this.focusIndex = 0;
    try {
      if (this.previousFocus && this.previousFocus.focus) this.previousFocus.focus();
    } catch (_) { /* ignore */ }
  }

  build() {
    const overlay = document.createElement("div");
    overlay.className = "if-picker-overlay";

    const dialog = document.createElement("div");
    dialog.className = "if-picker-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", this.config.title);

    const header = document.createElement("div");
    header.className = "if-picker-header";

    const search = document.createElement("input");
    search.type = "search";
    search.className = "if-picker-search";
    search.placeholder = "Search by name, franchise, trait…";
    search.spellcheck = false;
    search.autocomplete = "off";
    search.setAttribute("aria-label", "Search the roster by name, franchise, or trait");
    search.addEventListener("input", (event) => {
      this.query = event.target.value || "";
      this.scheduleRender();
    });
    search.value = this.query; // restore the surviving query (see close())
    this.searchInput = search;

    const count = document.createElement("span");
    count.className = "if-picker-count";
    count.setAttribute("aria-live", "polite");
    this.count = count;

    const facet = document.createElement("select");
    facet.className = "if-picker-facet";
    facet.setAttribute("aria-label", "Filter by trait");
    for (const value of FACETS) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      facet.appendChild(option);
    }
    facet.value = this.facet;
    facet.addEventListener("change", () => {
      this.facet = facet.value;
      this.focusIndex = 0;
      this.renderGrid();
    });
    this.facetSelect = facet;

    const genderSelect = document.createElement("select");
    genderSelect.className = "if-picker-facet";
    genderSelect.setAttribute("aria-label", "Filter by gender");
    for (const value of GENDERS) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      genderSelect.appendChild(option);
    }
    genderSelect.value = this.gender;
    genderSelect.addEventListener("change", () => {
      this.gender = genderSelect.value;
      this.focusIndex = 0;
      this.renderGrid();
    });
    this.genderSelect = genderSelect;

    const franchiseInput = document.createElement("input");
    franchiseInput.type = "search";
    franchiseInput.className = "if-picker-facet if-picker-franchise";
    franchiseInput.placeholder = "Franchise...";
    franchiseInput.spellcheck = false;
    franchiseInput.autocomplete = "off";
    franchiseInput.setAttribute("aria-label", "Filter by franchise (type part of a name)");
    const franchiseList = document.createElement("datalist");
    franchiseList.id = "if-picker-franchises-" + ++pickerSerial;
    franchiseInput.setAttribute("list", franchiseList.id);
    franchiseInput.value = this.franchise;
    franchiseInput.addEventListener("input", () => {
      this.franchise = franchiseInput.value;
      this.scheduleRender();
    });
    this.franchiseInput = franchiseInput;
    this.franchiseList = franchiseList;
    this.fillFranchiseOptions();

    const previewLabel = document.createElement("label");
    previewLabel.className = "if-picker-preview-toggle";
    const previewCheckbox = document.createElement("input");
    previewCheckbox.type = "checkbox";
    previewCheckbox.checked = this.showPreviews;
    previewCheckbox.addEventListener("change", () => {
      this.showPreviews = previewCheckbox.checked;
      savePreviewPref(this.showPreviews);
      const entry = this.looksEntry;
      this.renderGrid(entry ? this._place : this.placeNow()); // closes a looks view
      if (entry) this.showLooks(entry);
      previewCheckbox.focus();
    });
    previewLabel.append(previewCheckbox, document.createTextNode(" Show preview images"));
    this.previewCheckbox = previewCheckbox;

    const starredLabel = document.createElement("label");
    starredLabel.className = "if-picker-preview-toggle";
    starredLabel.title = "Star an entry with the star on its card (or the S key).";
    const starredCheckbox = document.createElement("input");
    starredCheckbox.type = "checkbox";
    starredCheckbox.checked = this.starredOnly;
    starredCheckbox.addEventListener("change", () => {
      this.starredOnly = starredCheckbox.checked;
      this.focusIndex = 0;
      this.renderGrid();
    });
    starredLabel.append(starredCheckbox, document.createTextNode(" Starred only"));
    this.starredCheckbox = starredCheckbox;

    const close = document.createElement("button");
    close.type = "button";
    close.className = "if-picker-btn if-picker-close";
    close.textContent = "Close";
    close.setAttribute("aria-label", "Close (" + this.config.title + ")");
    close.addEventListener("click", () => this.close());

    // 2.5.0: queue one run per matching character, so a filtered set can be
    // cycled through in one go. Shown only while filtering (never the whole roster).
    const queueAll = document.createElement("button");
    queueAll.type = "button";
    queueAll.className = "if-picker-btn if-picker-queue-all";
    queueAll.title = "Queue one run for each matching entry, then put your current pick back.";
    queueAll.addEventListener("click", () => this.queueEach());
    this.queueAllButton = queueAll;

    // 2.8.0: the lighter option - one run with one random matching entry, no prompt.
    const queueRandom = document.createElement("button");
    queueRandom.type = "button";
    queueRandom.className = "if-picker-btn if-picker-queue-random";
    queueRandom.textContent = "Queue random";
    queueRandom.title = "Queue one run with a random matching entry, then put your current pick back.";
    queueRandom.addEventListener("click", () => {
      const entries = this.queueableEntries();
      if (entries.length) this.queueEach([entries[Math.floor(Math.random() * entries.length)]], false);
    });
    this.queueRandomButton = queueRandom;

    // 2.5.0: trait and franchise filters match cosplayers only, and creatures carry
    // no gender, so a node shows only the filters that can narrow what it can pick.
    const kind = this.config.kind;
    header.append(
      search,
      ...(kind === "cosplayer" ? [facet] : []),
      ...(kind !== "creature" ? [genderSelect] : []),
      ...(kind === "cosplayer" ? [franchiseInput, franchiseList] : []),
      count, queueAll, queueRandom, starredLabel, previewLabel, close,
    );

    const notice = document.createElement("div");
    notice.className = "if-picker-notice";
    notice.textContent =
      "Enabling previews has the ComfyUI server fetch images from this project's GitHub Pages site " +
      "(enragedantelope.github.io) and keep them on disk, so they still show offline. Nothing else phones home. ";
    const clearCache = document.createElement("button");
    clearCache.type = "button";
    clearCache.className = "if-picker-btn if-picker-clear-cache";
    clearCache.textContent = "Clear cached previews";
    clearCache.addEventListener("click", async () => {
      try {
        const resp = await api.fetchApi("/identity_forge/gallery/cache/clear", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        clearCache.textContent = resp.ok ? "Cached previews cleared" : "Could not clear the cache";
      } catch (_) {
        clearCache.textContent = "Could not clear the cache";
      }
    });
    // Best-effort size readout; the button works without it.
    api
      .fetchApi("/identity_forge/gallery/cache")
      .then((resp) => (resp.ok ? resp.json() : null))
      .then((data) => {
        if (data && typeof data.bytes === "number" && data.bytes > 0) {
          clearCache.textContent = "Clear cached previews (" + formatMegabytes(data.bytes) + ")";
        }
      })
      .catch(() => {});
    notice.append(clearCache);

    const links = document.createElement("div");
    links.className = "if-picker-links";
    for (const kind of ["cosplayer", "archetype", "creature"]) {
      const a = document.createElement("a");
      a.href = galleryFolderURL(kind);
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = "Open the full " + KIND_LABEL[kind].toLowerCase() + " gallery ↗";
      links.appendChild(a);
    }

    const tabs = document.createElement("div");
    tabs.className = "if-picker-tabs";
    tabs.setAttribute("role", "tablist");
    this.tabs = tabs;

    const grid = document.createElement("div");
    grid.className = "if-picker-grid";
    grid.setAttribute("role", "listbox");
    grid.tabIndex = 0;
    this.grid = grid;

    const footer = document.createElement("div");
    footer.className = "if-picker-footer";
    footer.textContent =
      "Searches roster entries (cosplayers, archetypes, creatures) — not the randomizable "
      + "field pools on the main node. Words match from their start; \"quote a phrase\"; "
      + "a few words also find synonyms (pants finds trousers). "
      + "Arrow keys move, Enter selects, S stars, Escape closes."
      + (kind === "cosplayer" ? " V shows every look of a character, L queues them all." : "");

    dialog.append(header, notice, links, tabs, grid, footer);
    overlay.appendChild(dialog);

    overlay.addEventListener("mousedown", (event) => {
      if (event.target === overlay) this.close();
    });
    overlay.addEventListener("click", (event) => event.stopPropagation());
    overlay.addEventListener("keydown", (event) => this.onKeyDown(event), true);

    this.overlay = overlay;
  }

  focusableElements() {
    if (!this.overlay) return [];
    return Array.from(
      this.overlay.querySelectorAll('input, select, a[href], button, [tabindex]:not([tabindex="-1"])'),
    ).filter((el) => !el.disabled && el.tabIndex >= 0 && !el.closest(".if-picker-hidden"));
  }

  onKeyDown(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      // stopImmediatePropagation, not just stopPropagation: defense in depth
      // against any other capture-phase listener attached to this same
      // overlay element. (The reported "Escape deletes the node" bug traced
      // to something this handler cannot reach at all -- LiteGraph's own
      // ghost-node-placement cancel, which fires at the window/document level
      // strictly before an overlay-level listener ever runs, so no amount of
      // stopping propagation *here* could have prevented it. The actual fix
      // is gating the trigger button on `node.flags.ghost`, see
      // setupPickerButton/updateButtonPosition. This still stands on its own
      // merits for the dialog's normal, non-ghost operation.)
      event.stopImmediatePropagation();
      if (this.looksEntry) this.closeLooks();
      else this.close();
      return;
    }

    if (event.key === "Tab") {
      const focusable = this.focusableElements();
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement;
      const outside = !this.overlay.contains(active);
      if (event.shiftKey && (active === first || outside)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (active === last || outside)) {
        event.preventDefault();
        first.focus();
      }
      return;
    }

    if (this.looksEntry) return; // its buttons and the header keep their own keys

    // 2.13.0: a header control keeps its own keys. Enter on a focused tab or button used
    // to pick the highlighted character instead, and arrows in a list moved the grid.
    const control = event.target.closest?.("input, select, button, a, [role=tab]");
    if (control && !this.grid.contains(control)) {
      if (control !== this.searchInput) return;
      const caretKey = /^(ArrowLeft|ArrowRight|Home|End)$/.test(event.key);
      if (caretKey && this.searchInput.value) return; // moves the text cursor
      // Moving into the results hands the keyboard to them, so every arrow works there.
      if (/^(Arrow|Home$|End$)/.test(event.key) && this.visible.length) this.grid.focus();
    }

    const columns = this.columnCount();
    const lastIndex = this.visible.length - 1;
    let next = null;

    if (event.key === "ArrowRight") next = this.focusIndex + 1;
    else if (event.key === "ArrowLeft") next = this.focusIndex - 1;
    else if (event.key === "ArrowDown") next = this.focusIndex + columns;
    else if (event.key === "ArrowUp") next = this.focusIndex - columns;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = lastIndex;
    else if ((event.key === "s" || event.key === "S") && !/^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName)) {
      const entry = this.visible[this.focusIndex];
      if (entry) {
        event.preventDefault();
        event.stopPropagation();
        toggleStar(entry);
        this.renderGrid(this.placeNow());
      }
      return;
    } else if ((event.key === "l" || event.key === "L") && !/^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName)) {
      const entry = this.visible[this.focusIndex];
      if (entry && this.looksWidget(entry)) {
        event.preventDefault();
        event.stopPropagation();
        this.queueLooks(entry, this.grid.children[this.focusIndex]?.querySelector(".if-picker-queue-looks"));
      }
      return;
    } else if ((event.key === "v" || event.key === "V") && !/^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName)) {
      const entry = this.visible[this.focusIndex];
      if (entry?.looks?.length) {
        event.preventDefault();
        event.stopPropagation();
        this.showLooks(entry);
      }
      return;
    } else if (event.key === "Enter") {
      const entry = this.visible[this.focusIndex];
      if (entry) {
        event.preventDefault();
        event.stopPropagation();
        this.select(entry);
      }
      return;
    } else {
      return;
    }

    if (next === null || lastIndex < 0) return;
    event.preventDefault();
    event.stopPropagation();
    this.focusIndex = Math.min(Math.max(next, 0), lastIndex);
    this.highlight();
  }

  columnCount() {
    if (!this.grid) return 1;
    const width = this.grid.clientWidth || 220;
    return Math.max(1, Math.floor(width / 210));
  }

  /** Outline the focused card. `block` scrolls it into view; null leaves the grid where it is. */
  highlight(block = "nearest") {
    if (!this.grid) return;
    const next = this.visible.length ? this.grid.children[this.focusIndex] || null : null;
    if (this._focused === next) {
      if (block && next && next.scrollIntoView) next.scrollIntoView({ block });
      return;
    }
    if (this._focused) {
      this._focused.classList.remove("focused");
      this._focused.setAttribute("aria-selected", "false");
    }
    this._focused = next;
    if (next) {
      next.classList.add("focused");
      next.setAttribute("aria-selected", "true");
      if (block && next.scrollIntoView) next.scrollIntoView({ block });
    }
  }

  renderTabs(matching) {
    if (!this.tabs) return;
    this.tabs.replaceChildren();
    // Counts are shown only while a query or facet is narrowing the roster:
    // with nothing typed they would just restate each kind's total, and the
    // information the user actually lost when tabs started scoping the search
    // is "how many matches are in the tab I'm not looking at".
    const filtering = this.isFiltering();
    const counts = filtering ? this.tabCounts(matching || this.matchingEntries()) : null;
    for (const tab of TABS) {
      const button = document.createElement("div");
      button.tabIndex = 0;
      const active = tab === this.activeTab;
      const count = counts ? counts[tab] : null;
      button.className = "if-picker-tab" + (active ? " active" : "") + (count === 0 ? " empty" : "");
      button.dataset.tab = tab;
      button.textContent = tabLabel(tab) + (counts ? " (" + count + ")" : "");
      button.setAttribute("role", "tab");
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          button.click();
        }
      });
      button.addEventListener("click", () => {
        // The query is deliberately left untouched -- clearing it here was a
        // bug (1.1.0 fix round). Tab and query compose, so a tab click while
        // searching re-scopes the same search to another category rather
        // than discarding what was typed.
        this.activeTab = tab;
        this.focusIndex = 0;
        this.renderTabs();
        this.renderGrid();
      });
      this.tabs.appendChild(button);
    }
  }

  /**
   * Everything matching the current query + facet, across every kind --
   * deliberately NOT tab-scoped. This is what feeds the per-tab counts, so
   * the Cosplayers tab can still say how many creatures the same query hits.
   */
  matchingEntries() {
    if (!roster) return [];
    const tokens = tokenize(this.query);
    let list = tokens.length ? roster.filter((entry) => matchesQuery(entry, tokens)) : roster;
    if (this.facet !== FACET_ALL) {
      const predicate = FACET_PREDICATES[this.facet] || FACET_PREDICATES[FACET_ALL];
      list = list.filter(predicate);
    }
    if (this.gender !== GENDER_ANY) {
      list = list.filter((entry) => matchesGender(entry, this.gender));
    }
    const inFranchise = franchiseMatcher(this.franchise, roster);
    if (inFranchise) list = list.filter(inFranchise);
    if (this.starredOnly) {
      const set = starredSet();
      list = list.filter((entry) => set.has(starKey(entry)));
    }
    return list;
  }

  /** Fill the franchise suggestions (category as the label); a no-op until the roster has loaded. */
  fillFranchiseOptions() {
    const list = this.franchiseList;
    if (!list || !roster || list.options.length) return;
    for (const [category, names] of franchiseGroups(roster)) {
      for (const name of names) {
        const option = document.createElement("option");
        option.value = name;
        option.label = category;
        list.appendChild(option);
      }
    }
  }

  /** Re-render shortly after typing stops, so each keystroke does not rebuild the grid. */
  scheduleRender() {
    this.focusIndex = 0;
    if (this._searchTimer) clearTimeout(this._searchTimer);
    this._searchTimer = setTimeout(() => {
      this._searchTimer = null;
      this.renderGrid();
    }, 80);
  }

  /** The visible entries this node can take -- what "Queue each" runs. */
  queueableEntries() {
    return this.visible.filter((entry) => entry.kind === this.config.kind);
  }

  /** The `costume` widget when `entry` has looks this node can queue, else null. */
  looksWidget(entry) {
    if (entry.kind !== this.config.kind || !entry.looks?.length) return null;
    return findWidget(this.config.node, "costume") || null;
  }

  /** Queue the main look and every alternate of one character (2.19.0). */
  queueLooks(entry, button) {
    const looks = [MAIN_LOOK, ...entry.looks];
    if (!confirm("Queue " + looks.length + " runs, one for each look of " + entry.name + "?")) return;
    return this.queueEach(looks.map(() => entry), false, looks, button);
  }

  /**
   * Queue one run per matching entry, then restore the node's own pick.
   * Each app.queuePrompt() call snapshots the graph, so setting the widget and
   * awaiting the call in turn gives one job per character. `looks`, when given, is
   * the costume each run wears. Progress shows on `button`.
   */
  async queueEach(entries = this.queueableEntries(), ask = true, looks = null, button = this.queueAllButton) {
    const node = this.config.node;
    const widget = findWidget(node, this.config.targetWidgetName);
    const costume = looks && findWidget(node, "costume");
    if (!entries.length || !widget || this._queueing) return;
    if (typeof app.queuePrompt !== "function") {
      alert("This ComfyUI frontend does not expose app.queuePrompt, so runs cannot be queued from here.");
      return;
    }
    const noun = entries.length === 1 ? "run" : "runs";
    if (ask && !confirm("Queue " + entries.length + " " + noun + ", one for each matching entry?")) return;
    const original = widget.value;
    const originalLook = costume?.value;
    this._queueing = { pick: original };
    if (button) {
      button.dataset.label = button.dataset.label || button.textContent;
      // Keep the button's width, so the count cannot re-wrap its row and move the grid.
      button.style.minWidth = button.offsetWidth + "px";
    }
    let queued = 0;
    try {
      for (const entry of entries) {
        widget.value = entry.name;
        if (costume) costume.value = looks[queued];
        // false = ComfyUI was already building another prompt and only queued ours
        // for later, when the widget would hold a different name. Stop rather than
        // queue the wrong character.
        if ((await app.queuePrompt(0, 1)) === false) break;
        queued += 1;
        if (button) button.textContent = "Queued " + queued + " / " + entries.length;
      }
    } catch (error) {
      console.error("[IdentityForgePicker] queueing failed", error);
    } finally {
      setWidgetValue(node, widget, original); // resets `costume` to this character's list
      if (costume) costume.value = originalLook;
      this.resyncFranchiseFilter();
      if (typeof node.setDirtyCanvas === "function") node.setDirtyCanvas(true, true);
      this._queueing = null;
      if (button === this.queueAllButton) delete button?.dataset.label; // updateQueueButton() labels it
      else if (button) setTimeout(() => { button.textContent = button.dataset.label; }, 1500);
      if (queued < entries.length) {
        alert("Queued " + queued + " of " + entries.length + " runs; the rest were not queued.");
      }
      this.updateQueueButton();
    }
  }

  updateQueueButton() {
    const button = this.queueAllButton;
    if (!button) return;
    if (this._queueing) {
      if (!button.textContent) button.style.display = "none"; // reopened while queueing
      return;
    }
    button.style.minWidth = "";
    const n = this.isFiltering() ? this.queueableEntries().length : 0;
    button.style.display = n ? "" : "none";
    button.textContent = "Queue each (" + n + ")";
    if (this.queueRandomButton) this.queueRandomButton.style.display = n > 1 ? "" : "none";
  }

  /** Re-run franchise_filter's callback so the node's pick stays in its combo list. */
  resyncFranchiseFilter() {
    if (!this.config.franchiseFilterWidgetName) return;
    const filterWidget = findWidget(this.config.node, this.config.franchiseFilterWidgetName);
    if (filterWidget && typeof filterWidget.callback === "function") {
      filterWidget.callback(filterWidget.value);
    }
  }

  /** The grid's contents: the query/facet matches, narrowed to the active tab. */
  visibleEntries(matching) {
    const list = matching || this.matchingEntries();
    return this.activeTab === TAB_ALL ? list : list.filter((entry) => entry.kind === this.activeTab);
  }

  /** Match count per tab under the current query + facet, TAB_ALL being the total. */
  tabCounts(matching) {
    const counts = { [TAB_ALL]: 0, cosplayer: 0, archetype: 0, creature: 0 };
    for (const entry of matching || []) {
      counts[TAB_ALL] += 1;
      if (counts[entry.kind] !== undefined) counts[entry.kind] += 1;
    }
    return counts;
  }

  /** True while anything is narrowing the roster -- when the counts are worth showing. */
  isFiltering() {
    return Boolean(tokenize(this.query).length) || this.facet !== FACET_ALL
      || this.gender !== GENDER_ANY || Boolean(String(this.franchise).trim()) || this.starredOnly;
  }

  /** Rebuild the cards. `place` (see placeNow) keeps the scroll position; without it, the top. */
  renderGrid(place = null) {
    if (!this.grid) return;
    if (!roster) return; // ensureData() is showing the placeholder
    if (this.looksEntry) this.closeLooks(false); // a changed search or filter shows its results
    this.fillFranchiseOptions();
    this.grid.replaceChildren();
    this._focused = null;

    const matching = this.matchingEntries();
    this.visible = this.visibleEntries(matching);
    this.renderTabs(matching);

    // Kind badges only matter where the tab strip does not already say it.
    // Any tab other than "All" now scopes the grid to a single kind, query or
    // not, so the badge is redundant there.
    this._showKind = this.activeTab === TAB_ALL;

    if (this.count) {
      this.count.textContent = this.visible.length + (this.visible.length === 1 ? " result" : " results");
    }
    this.updateQueueButton();

    const current = this.currentPick();
    let reveal = false;
    if (this._opening) {
      this._opening = false;
      if (this._place && this._place.pick === current) {
        place = this._place;
      } else {
        const index = this.visible.findIndex((e) => e.kind === this.config.kind && e.name === current);
        if (index > -1) {
          this.focusIndex = index;
          reveal = true;
        }
      }
    }
    if (place) {
      const find = (key) => this.visible.findIndex((e) => starKey(e) === key);
      const index = find(place.focused);
      // Gone from the list (just unstarred): the card that took its place.
      this.focusIndex = index > -1 ? index : Math.max(0, Math.min(this.focusIndex, this.visible.length - 1));
    }

    if (!this.visible.length) {
      const empty = document.createElement("div");
      empty.className = "if-picker-empty";
      // The tab now scopes the search, so "nothing here" is only half the
      // answer -- say whether the same query hits another category, and make
      // getting there one click rather than a hunt across the tab strip.
      const elsewhere = this.activeTab === TAB_ALL ? 0 : matching.length;
      if (this.starredOnly && !starredSet().size) {
        empty.textContent = "Nothing starred yet. Click the star on a card (or press S) to keep it here.";
      } else if (this.query && this.activeTab === TAB_ALL) {
        empty.textContent = 'Nothing matches "' + this.query + '".';
      } else if (this.query) {
        empty.textContent = 'No ' + tabLabel(this.activeTab).toLowerCase()
          + ' match "' + this.query + '"'
          + (elsewhere ? ' — ' + elsewhere + ' match' + (elsewhere === 1 ? "" : "es")
            + ' in other categories.' : ".");
      } else {
        empty.textContent = "Nothing in this category"
          + (elsewhere ? " — " + elsewhere + " match" + (elsewhere === 1 ? "" : "es")
            + " in other categories." : ".");
      }
      if (elsewhere) {
        const showAll = document.createElement("button");
        showAll.type = "button";
        showAll.className = "if-picker-btn";
        showAll.textContent = "Search all categories";
        showAll.addEventListener("click", () => {
          this.activeTab = TAB_ALL;
          this.focusIndex = 0;
          this.renderGrid();
        });
        empty.append(document.createElement("br"), showAll);
      }
      this.grid.appendChild(empty);
      return;
    }

    if (this.imageObserver) {
      this.imageObserver.disconnect();
      this.imageObserver = null;
    }
    if (this.showPreviews && typeof IntersectionObserver !== "undefined") {
      this.imageObserver = new IntersectionObserver(
        (entries, observer) => {
          for (const observed of entries) {
            if (!observed.isIntersecting) continue;
            const img = observed.target;
            const src = img.getAttribute("data-src");
            if (src) {
              img.src = src;
              img.removeAttribute("data-src");
            }
            observer.unobserve(img);
          }
        },
        { rootMargin: "200px 0px", threshold: 0.01 },
      );
    }

    const fragment = document.createDocumentFragment();
    this.visible.forEach((entry, index) => {
      const tile = this.buildTile(entry, index);
      if (entry.kind === this.config.kind && entry.name === current) tile.classList.add("current");
      fragment.appendChild(tile);
    });
    this.grid.appendChild(fragment);
    this.highlight(place ? null : reveal ? "center" : "nearest");
    if (place) this.goTo(place);

    if (this.showPreviews) {
      // One manifest fetch per kind actually shown, not per card.
      const kindsShown = new Set(this.visible.map((e) => e.kind));
      for (const kind of kindsShown) {
        loadManifest(kind).then((map) => {
          if (!this.overlay || !map.size) return;
          this.applyManifest(kind, map);
        });
      }
    }
  }

  /** Wire up <img data-src> once a kind's manifest resolves, for cards already on screen. */
  applyManifest(kind, map) {
    if (!this.grid) return;
    for (const el of this.grid.querySelectorAll('[data-if-kind="' + kind + '"] .if-picker-art')) {
      const name = el.getAttribute("data-if-name");
      const relative = map.get(name);
      if (!relative || el.querySelector("img")) continue;
      const img = document.createElement("img");
      img.alt = "";
      img.setAttribute("data-src", galleryImageURL(kind, relative));
      img.loading = "lazy";
      el.replaceChildren(img);
      if (this.imageObserver) this.imageObserver.observe(img);
      else img.src = img.getAttribute("data-src"); // no IO support: load eagerly rather than never
    }
  }

  buildTile(entry, index) {
    const selectable = entry.kind === this.config.kind;
    const tile = document.createElement("div");
    tile.className = "if-picker-tile" + (selectable ? "" : " if-picker-tile-disabled");
    tile.setAttribute("role", "option");
    tile.setAttribute("aria-selected", "false");
    tile.setAttribute("aria-disabled", selectable ? "false" : "true");
    tile.tabIndex = -1;
    tile.dataset.ifKind = entry.kind;
    tile.dataset.ifName = entry.name;

    const art = document.createElement("div");
    art.className = "if-picker-art";
    art.dataset.ifName = entry.name;
    art.setAttribute("aria-hidden", "true");
    const glyph = document.createElement("span");
    glyph.className = "if-picker-glyph";
    glyph.textContent = (entry.name || "?").charAt(0).toUpperCase();
    art.appendChild(glyph);

    const name = document.createElement("div");
    name.className = "if-picker-name";
    name.textContent = entry.name;

    const sub = document.createElement("div");
    sub.className = "if-picker-sub";
    const bits = [entry.franchise ?? "", entry.category ?? ""].filter(Boolean);
    if (this._showKind) bits.unshift(KIND_LABEL[entry.kind]);
    sub.textContent = bits.join(" · ");

    const chips = document.createElement("div");
    chips.className = "if-picker-chips";
    for (const chip of traitChips(entry)) {
      const span = document.createElement("span");
      span.className = "if-picker-chip";
      span.textContent = chip;
      chips.appendChild(span);
    }
    if (entry.looks?.length) {
      const seeLooks = document.createElement("button");
      seeLooks.type = "button";
      seeLooks.tabIndex = -1; // keyboard users press V on the focused card instead
      seeLooks.className = "if-picker-chip if-picker-chip-btn if-picker-see-looks";
      seeLooks.textContent = "See " + (entry.looks.length + 1) + " looks";
      seeLooks.title = MAIN_LOOK + ", " + entry.looks.join(", ") + " (or press V).";
      seeLooks.addEventListener("click", (event) => {
        event.stopPropagation(); // looking is not picking
        this.focusIndex = index;
        this.showLooks(entry);
      });
      chips.appendChild(seeLooks);
    }
    if (this.looksWidget(entry)) {
      const queueLooks = document.createElement("button");
      queueLooks.type = "button";
      queueLooks.tabIndex = -1; // keyboard users press L on the focused card instead
      queueLooks.className = "if-picker-chip if-picker-chip-btn if-picker-queue-looks";
      queueLooks.textContent = "Queue all looks";
      queueLooks.title = "Queue one run for each look of " + entry.name +
        ", the main one included (or press L), then put your current pick back.";
      queueLooks.addEventListener("click", (event) => {
        event.stopPropagation(); // queueing is not picking
        this.queueLooks(entry, queueLooks);
      });
      chips.appendChild(queueLooks);
    }

    const star = document.createElement("button");
    star.type = "button";
    star.tabIndex = -1; // keyboard users press S on the focused card instead
    star.className = "if-picker-star";
    const paintStar = (on) => {
      star.textContent = String.fromCharCode(on ? 0x2605 : 0x2606); // filled / outline star
      star.classList.toggle("on", on);
      star.setAttribute("aria-pressed", on ? "true" : "false");
      star.setAttribute("aria-label", (on ? "Unstar " : "Star ") + entry.name);
    };
    paintStar(starredSet().has(starKey(entry)));
    star.addEventListener("click", (event) => {
      event.stopPropagation(); // starring is not picking
      paintStar(toggleStar(entry));
      if (this.starredOnly) this.renderGrid(this.placeNow());
    });

    tile.append(art, star, name, sub, chips);

    if (!selectable) {
      tile.title = "Browsing only — open the " + KIND_LABEL[entry.kind].slice(0, -1)
        + " node to pick this entry.";
    }

    tile.addEventListener("click", () => this.select(entry));
    tile.addEventListener("mouseenter", (event) => {
      // Cards sliding under a still pointer (keyboard scrolling) are not a hover.
      const at = event.screenX + "," + event.screenY;
      if (at === this._pointerAt) return;
      this._pointerAt = at;
      this.focusIndex = index;
      this.highlight(null); // a hover never scrolls: it moved the grid under the pointer
    });
    return tile;
  }

  /**
   * One character's looks side by side, in place of the grid (2.21.0): what each wears,
   * its gallery picture when previews are on and one exists, and a button to wear or
   * queue just that look. Back (or Escape) returns to the same spot in the grid.
   */
  showLooks(entry) {
    this._place = this.placeNow();
    this.looksEntry = entry;
    const costume = this.looksWidget(entry); // null when this node cannot wear it
    const names = [MAIN_LOOK, ...entry.looks];
    const button = (text, className, onClick) => {
      const el = document.createElement("button");
      el.type = "button";
      el.className = "if-picker-btn" + (className ? " " + className : "");
      el.textContent = text;
      el.addEventListener("click", () => onClick(el));
      return el;
    };

    const panel = document.createElement("div");
    panel.className = "if-picker-looks";
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", "Looks of " + entry.name);

    const bar = document.createElement("div");
    bar.className = "if-picker-looks-bar";
    const back = button("Back to results", "if-picker-looks-back", () => this.closeLooks());
    const title = document.createElement("strong");
    title.textContent = entry.name;
    const count = document.createElement("span");
    count.className = "if-picker-count";
    count.textContent = names.length + " looks";
    bar.append(back, title, count);
    if (costume) bar.append(button("Queue all looks", "", (el) => this.queueLooks(entry, el)));

    const list = document.createElement("div");
    list.className = "if-picker-looks-list";
    const cards = names.map((look) => {
      const card = document.createElement("div");
      card.className = "if-picker-look";
      if (costume && this.currentPick() === entry.name && costume.value === look) card.classList.add("current");
      const name = document.createElement("div");
      name.className = "if-picker-look-name";
      name.textContent = look;
      const text = document.createElement("div");
      text.className = "if-picker-look-text";
      card.append(name);
      if (costume) {
        const actions = document.createElement("div");
        actions.className = "if-picker-look-actions";
        actions.append(
          button("Use this look", "", () => this.select(entry, look)),
          button("Queue this look", "", (el) => this.queueEach([entry], false, [look], el)),
        );
        card.append(actions);
      }
      card.append(text);
      list.append(card);
      return card;
    });

    panel.append(bar, list);
    this.looksPanel = panel;
    this.grid.classList.add("if-picker-hidden");
    this.grid.after(panel);
    back.focus();

    const shown = () => this.looksPanel === panel;
    loadLooks().then((texts) => {
      if (!shown()) return;
      const own = texts[entry.name] || [];
      cards.forEach((card, i) => {
        card.querySelector(".if-picker-look-text").textContent = own[i] || "";
      });
    });
    if (!this.showPreviews) return;
    const arts = cards.map((card) => {
      const art = document.createElement("div");
      art.className = "if-picker-look-art";
      art.textContent = "No picture yet";
      card.prepend(art);
      return art;
    });
    const paint = (i, kind, relative) => {
      if (!relative) return;
      const img = document.createElement("img");
      img.alt = entry.name + ", " + names[i];
      img.src = galleryImageURL(kind, relative);
      arts[i].replaceChildren(img);
    };
    loadManifest("cosplayer").then((map) => shown() && paint(0, "cosplayer", map.get(entry.name)));
    loadManifest("look").then((map) => {
      if (!shown()) return;
      entry.looks.forEach((look, i) => paint(i + 1, "look", map.get(entry.name + " - " + look)));
    });
  }

  /** Back to the grid, where it was. `restore` false: a rebuild of the grid follows. */
  closeLooks(restore = true) {
    this.looksPanel?.remove();
    this.looksPanel = null;
    this.looksEntry = null;
    this.grid.classList.remove("if-picker-hidden");
    if (!restore) return;
    if (this._place) this.goTo(this._place);
    this.grid.focus();
  }

  select(entry, look = lookNamedBy(this.query, entry)) {
    if (entry.kind !== this.config.kind) return; // not valid for this node's combo
    this.focusIndex = Math.max(0, this.visible.indexOf(entry)); // where a reopened picker starts
    try {
      const node = this.config.node;
      const widget = findWidget(node, this.config.targetWidgetName);
      setWidgetValue(node, widget, entry.name);
      // 2.13.0: found by one outfit's name ("hoth snowsuit"), so wear that one.
      if (look) setWidgetValue(node, findWidget(node, "costume"), look);
      // Respect franchise_filter: a pick made outside the active filter must
      // stay reachable afterward (filteredOptions' "current selection is
      // always reachable" rule). Re-invoking the filter's own callback with
      // its own current value recomputes that rule with the new selection,
      // reusing the exact logic in identity_forge_cosplayer.js rather than
      // duplicating it.
      this.resyncFranchiseFilter();
      if (typeof node.setDirtyCanvas === "function") node.setDirtyCanvas(true, true);
    } catch (error) {
      console.error("[IdentityForgePicker] selection failed", error);
    }
    this.close();
  }
}

// --- trigger button: a DOM overlay, never in node.widgets --------------------
//
// A shared requestAnimationFrame loop tracks every attached button's screen
// position from its node's canvas rect (node.pos/size against app.canvas's
// pan/zoom), so it stays visually anchored to the node without ever touching
// node.widgets or widgets_values. If app.canvas does not expose the expected
// shape (older/unknown frontend, or a headless test harness), the button is
// still created and clickable -- it simply is not position-tracked.
//
// Anchored to the node's TITLE BAR (fix round 2), not below the node's
// bottom edge (the original placement). The bottom edge is exactly where the
// LAST widget's dropdown expands, and a native combo's own popup lives in a
// separate, high stacking context this button's z-index cannot reliably
// out-rank -- confirmed live with "Nodes 2.0 BETA" toggled on in a real
// ComfyUI instance: opening `random_pool`'s dropdown put this button's
// z-index-100 box directly over the dropdown's own z-index-3000 popup at the
// exact click target, so a real click there opened the picker instead of
// selecting the dropdown option. That is misdirected input, not a cosmetic
// glitch, and no z-index this button could plausibly claim is guaranteed to
// beat every native popup's own stacking context in every ComfyUI frontend
// version. Moving the button to the title bar removes the collision class
// entirely, because no widget's dropdown ever expands upward into the title
// bar -- there is nowhere left for the two to overlap.

const TRIGGER_BUTTON_SIZE = 22; // fixed CSS px; never scaled with zoom, so it stays legible at any zoom level
const TRIGGER_BUTTON_MARGIN = 4;

const activeButtons = [];
let tickingButtons = false;

function updateButtonPosition(node, button) {
  const canvas = app.canvas;
  if (!canvas || !canvas.canvas || typeof canvas.canvas.getBoundingClientRect !== "function") return;
  if (!node.pos || !node.size || (node.flags && (node.flags.collapsed || node.flags.ghost))) {
    // `flags.ghost`: LiteGraph's own "still following the mouse, not yet
    // placed" state for a node just spawned from the node-search palette
    // (double-click canvas -> type a name -> Enter, with no click yet to
    // commit it). Hiding the button here is the real fix for a critical
    // 1.1.0 bug: a DOM overlay button is clickable even while the node
    // underneath is still a ghost, and if a user opened the picker from
    // that state and then pressed Escape, LiteGraph's OWN "cancel node
    // placement" handler (bound at the window/document level, ahead of
    // this dialog's own overlay-level Escape handler in the capture order,
    // so nothing this file does to its own keydown listener can outrun it)
    // deleted the still-ghost node -- confirmed live via Playwright: the
    // dialog stayed open (this file's handler never even ran) and the node
    // vanished. Making the trigger unusable during ghost mode closes the
    // actual hole rather than trying to win an unwinnable propagation race
    // against a framework-level shortcut. The click handler in
    // setupPickerButton carries the same `node.flags.ghost` guard directly
    // (belt-and-suspenders, and the only guard at all on a frontend where
    // this position-tracking loop never starts in the first place).
    button.style.display = "none";
    return;
  }
  // 2.15.0: only a node of the graph on screen. One in another workflow tab, or in a
  // subgraph that is not open, kept its button floating over whatever was shown instead.
  // The button is compared, not the node: the frontend may hand back a proxy of the node.
  const shown = canvas.graph;
  if (shown && typeof shown.getNodeById === "function"
      && shown.getNodeById(node.id)?.__identityForgePickerButton !== button) {
    button.style.display = "none";
    return;
  }
  const rect = canvas.canvas.getBoundingClientRect();
  const scale = (canvas.ds && canvas.ds.scale) || 1;
  const offset = (canvas.ds && canvas.ds.offset) || [0, 0];
  // node.pos is the top-left of the node's BODY, i.e. the boundary between
  // the title bar (above it) and the widget area (below it) -- the title
  // bar itself occupies the titleHeight graph-units immediately above
  // node.pos[1]. Read LiteGraph's own constant defensively (a bare
  // `LiteGraph` global reference would throw in this ES module if the
  // frontend ever stops exposing it) with the long-standing 30 default as
  // the fallback.
  const titleHeight = (typeof window !== "undefined" && window.LiteGraph && window.LiteGraph.NODE_TITLE_HEIGHT) || 30;
  const nodeScreenRight = rect.left + (node.pos[0] + node.size[0] + offset[0]) * scale;
  const bodyScreenTop = rect.top + (node.pos[1] + offset[1]) * scale;
  const titleBarScreenTop = bodyScreenTop - titleHeight * scale;
  const titleBarScreenHeight = titleHeight * scale;
  button.style.display = "flex";
  button.style.left = (nodeScreenRight - TRIGGER_BUTTON_SIZE - TRIGGER_BUTTON_MARGIN) + "px";
  button.style.top = (titleBarScreenTop + (titleBarScreenHeight - TRIGGER_BUTTON_SIZE) / 2) + "px";
}

function ensureButtonTicking() {
  if (tickingButtons) return;
  tickingButtons = true;
  const tick = () => {
    for (let i = activeButtons.length - 1; i >= 0; i--) {
      const entry = activeButtons[i];
      if (!entry.button.isConnected) {
        activeButtons.splice(i, 1);
        continue;
      }
      try {
        updateButtonPosition(entry.node, entry.button);
      } catch (_) { /* ignore -- the button just stops tracking */ }
    }
    if (activeButtons.length) requestAnimationFrame(tick);
    else tickingButtons = false;
  };
  requestAnimationFrame(tick);
}

/** Node-instance re-entry guard: onNodeCreated can fire again for the same node. */
function alreadyAttached(node) {
  return Boolean(node.__identityForgePickerAttached);
}

const NODE_CONFIG = {
  IdentityForgeCosplayer: {
    kind: "cosplayer",
    targetWidgetName: "character",
    franchiseFilterWidgetName: "franchise_filter",
    title: "Identity Forge — browse cosplay roster",
    buttonLabel: "🔍 Browse roster…",
  },
  IdentityForgeArchetype: {
    kind: "archetype",
    targetWidgetName: "archetype",
    title: "Identity Forge — browse archetypes",
    buttonLabel: "🔍 Browse archetypes…",
  },
  IdentityForgeCreature: {
    kind: "creature",
    targetWidgetName: "creature",
    title: "Identity Forge — browse creatures",
    buttonLabel: "🔍 Browse creatures…",
  },
};

function setupPickerButton(node, config) {
  if (alreadyAttached(node)) return;
  if (!findWidget(node, config.targetWidgetName)) return; // schema doesn't match; nothing to attach to
  node.__identityForgePickerAttached = true;

  try {
    injectCSS();
  } catch (error) {
    console.error("[IdentityForgePicker] stylesheet injection failed", error);
  }

  const picker = new IdentityForgePicker({ ...config, node });

  const button = document.createElement("button");
  button.type = "button";
  button.className = "if-picker-trigger-btn";
  // Icon-only: the button now lives in the node's title bar (fix round 2),
  // which has no room for the full "🔍 Browse roster…" label the original
  // bottom-anchored placement could afford. The full text survives as the
  // accessible name (aria-label) and the native hover tooltip (title).
  button.textContent = "🔍";
  button.setAttribute("aria-label", config.buttonLabel);
  button.title = config.buttonLabel;
  button.setAttribute("aria-haspopup", "dialog");
  button.style.position = "fixed";
  button.style.width = TRIGGER_BUTTON_SIZE + "px";
  button.style.height = TRIGGER_BUTTON_SIZE + "px";
  button.style.alignItems = "center";
  button.style.justifyContent = "center";
  // Deliberately modest, not the overlay dialog's own 10000: a full modal
  // legitimately belongs above everything, but this is just a trigger sitting
  // on the node's title bar. Kept modest even after the fix-round-2
  // repositioning (which is the real fix for the confirmed "Nodes 2.0"
  // click-misdirection collision -- see updateButtonPosition's comment) as
  // continued defense in depth, since no title bar is guaranteed collision-free
  // in every current or future ComfyUI frontend.
  button.style.zIndex = "100";
  button.style.display = "none";
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    // Belt-and-suspenders alongside the ghost check in updateButtonPosition:
    // that check hides the button once the position-tracking loop's next
    // frame runs, but a click landing in the same frame the node became a
    // ghost (or on a frontend where the loop never starts at all -- see the
    // guard around `activeButtons.push` below) would still reach here.
    if (node.flags && node.flags.ghost) return;
    picker.open();
  });
  // Never dragged onto the canvas as a node-move gesture.
  button.addEventListener("pointerdown", (event) => event.stopPropagation());
  button.addEventListener("mousedown", (event) => event.stopPropagation());

  document.body.appendChild(button);
  node.__identityForgePickerButton = button;

  if (app.canvas && app.canvas.canvas && typeof app.canvas.canvas.getBoundingClientRect === "function") {
    activeButtons.push({ node, button });
    ensureButtonTicking();
  }

  const previousRemoved = node.onRemoved;
  node.onRemoved = function () {
    try {
      button.remove();
    } catch (_) { /* ignore */ }
    const idx = activeButtons.findIndex((entry) => entry.node === node);
    if (idx > -1) activeButtons.splice(idx, 1);
    return previousRemoved ? previousRemoved.apply(this, arguments) : undefined;
  };
}

app.registerExtension({
  name: "identity_forge.picker.ui",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    const config = NODE_CONFIG[nodeData?.name];
    if (!config) return;
    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onCreated ? onCreated.apply(this, arguments) : undefined;
      try {
        setupPickerButton(this, config);
      } catch (error) {
        console.error("[IdentityForgePicker] frontend setup failed", error);
      }
      return result;
    };
  },
});

// Exported for tests only -- not used by the extension itself. The reset
// helpers clear this module's singleton caches (roster data, gallery
// manifests) between test cases, since a jsdom test file imports this module
// once and would otherwise leak state -- e.g. a later "failed fetch" test
// silently passing because an earlier test already populated `roster`.
export const __testing = {
  IdentityForgePicker,
  tokenize,
  matchesQuery,
  searchText,
  lookNamedBy,
  FACET_PREDICATES,
  FACETS,
  FRANCHISE_ALL,
  traitChips,
  loadRoster,
  loadManifest,
  setWidgetValue,
  galleryFolderURL,
  ROSTER_FILE,
  LOOKS_FILE,
  updateButtonPosition,
  TRIGGER_BUTTON_SIZE,
  __resetForTests() {
    roster = null;
    rosterPromise = null;
    looksPromise = null;
    manifestFetches.clear();
    starred = null;
  },
};
