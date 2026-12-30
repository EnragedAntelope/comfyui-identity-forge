/**
 * jsdom smoke tests for js/identity_forge_picker.js -- the roster search modal
 * (Phase 4b, 1.1.0).
 *
 * Follows the harness pattern in tests/frontend/cosplayer.test.mjs:9-29:
 * installDom() -> dynamic-import the module -> __getExtension(name) ->
 * createNode / createNodeTwice. Fetches are stubbed with a local `fetch`
 * override (there is no shared fetch stub in ./stubs, unlike api.fetchApi,
 * because this module deliberately never uses api.fetchApi -- see the
 * gh-pages absolute-URL requirement in the task brief).
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { installDom, resetDom } from "./dom.mjs";
import { app, __getExtension } from "./stubs/app.js";
import { createNode, createNodeTwice, makeFakeNode } from "./fake_node.mjs";

installDom();

const pickerModule = await import("../../js/identity_forge_picker.js");
await import("../../js/identity_forge_cosplayer.js"); // needed for the franchise_filter test
const { __testing } = pickerModule;
const pickerExt = __getExtension("identity_forge.picker.ui");
const cosplayerExt = __getExtension("identity_forge.cosplayer.ui");

// The real, generated roster -- these tests assert against actual data
// (brief: "qipa must find Chun-Li", etc.), not a synthetic fixture.
const REAL_ROSTER = JSON.parse(readFileSync(
  fileURLToPath(new URL("../../js/identity_forge_roster.json", import.meta.url)),
  "utf-8",
));

function installFetchStub(handler) {
  const calls = [];
  const previous = global.fetch;
  global.fetch = async (url, opts) => {
    const href = String(url);
    calls.push(href);
    return handler(href, opts);
  };
  return { calls, restore: () => { global.fetch = previous; } };
}

function rosterOkHandler(url) {
  if (url.endsWith("identity_forge_roster.json")) {
    return { ok: true, json: async () => REAL_ROSTER };
  }
  if (url.includes("/identity_forge/gallery/")) {
    return { ok: true, json: async () => ({ entries: [] }) };
  }
  return { ok: false, status: 404 };
}

function flush() {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

test("registered as identity_forge.picker.ui", () => {
  assert.ok(pickerExt, "expected app.registerExtension with name identity_forge.picker.ui");
});

// --- attachment / re-entry guard --------------------------------------------

for (const nodeId of ["IdentityForgeCosplayer", "IdentityForgeArchetype", "IdentityForgeCreature"]) {
  test(`attaches a trigger button to ${nodeId}`, async () => {
    resetDom();
    const node = await createNode(pickerExt, nodeId);
    assert.equal(document.querySelectorAll(".if-picker-trigger-btn").length, 1);
    assert.ok(node.__identityForgePickerAttached);
  });
}

test("re-entry guard: onNodeCreated firing twice adds exactly one button, not two", async () => {
  resetDom();
  await createNodeTwice(pickerExt, "IdentityForgeCosplayer");
  assert.equal(
    document.querySelectorAll(".if-picker-trigger-btn").length,
    1,
    "a second onNodeCreated call must not add a second trigger button",
  );
});

test("does not attach to an unrelated node type", async () => {
  resetDom();
  await createNode(pickerExt, "IdentityForge");
  assert.equal(document.querySelectorAll(".if-picker-trigger-btn").length, 0);
});

test("the trigger button never occupies a widgets_values slot", async () => {
  resetDom();
  const node = await createNode(pickerExt, "IdentityForgeCosplayer");
  // The button must never be pushed into node.widgets at all -- not even
  // with serialize:false, which the 0.89.0 franchise_filter incident showed
  // still consumes a widgets_values slot on read.
  assert.ok(
    !node.widgets.some((w) => w.name === "🔍 Browse roster…" || w === node.__identityForgePickerButton),
    "the trigger button must not be a member of node.widgets",
  );
});

test("legacy widgets_values regression: attaching the button never shifts widget values", async () => {
  resetDom();
  // A minimal LiteGraph-shaped configure(), exactly like cosplayer.test.mjs's
  // createConfigurableNode helper: assign each widgets_values[i] onto
  // node.widgets[i] positionally, across every widget in node.widgets.
  class FakeNodeType {}
  FakeNodeType.prototype.configure = function (info) {
    const values = info?.widgets_values || [];
    (this.widgets || []).forEach((w, i) => {
      if (i < values.length) w.value = values[i];
    });
  };
  await pickerExt.beforeRegisterNodeDef(FakeNodeType, { name: "IdentityForgeCosplayer" });
  const node = makeFakeNode("IdentityForgeCosplayer");
  FakeNodeType.prototype.onNodeCreated.call(node);

  // The button attaches via onNodeCreated, never touching node.widgets, so a
  // full-length legacy widgets_values array (one entry per real schema
  // widget) must still map straight across with no shift at all.
  const saved = node.widgets.map((w) => `saved-${w.name}`);
  FakeNodeType.prototype.configure.call(node, { widgets_values: saved });
  for (const [i, w] of node.widgets.entries()) {
    assert.equal(w.value, saved[i], `${w.name} must hold its saved value unshifted`);
  }
  // The fixture's schema-only widget count (no franchise_filter here, since
  // identity_forge_cosplayer.js's own extension is not applied in this test)
  // must be exactly what the picker leaves behind: it must not append itself,
  // or anything else, to node.widgets.
  assert.equal(node.widgets.length, 9, "the button must not appear in node.widgets at all");
});

// --- search: substring, multi-token AND, cross-tab --------------------------

test("substring and two-token queries match plausible, non-empty sets in the real roster", () => {
  const cases = [
    ["qipa", "Chun-Li"],
    ["beard", null],
    ["skirt", null],
    ["tatt", null],
    ["female pirate", null],
    ["red cape", null],
  ];
  for (const [query, expectName] of cases) {
    const tokens = __testing.tokenize(query);
    const results = REAL_ROSTER.filter((e) => __testing.matchesQuery(e, tokens));
    assert.ok(results.length > 0, `"${query}" should return a non-empty, plausible result set`);
    if (expectName) {
      assert.ok(
        results.some((e) => e.name === expectName),
        `"${query}" should find ${expectName}`,
      );
    }
  }
});

async function openPicker(kind = "cosplayer", targetWidgetName = "character") {
  const node = makeFakeNode(
    kind === "cosplayer" ? "IdentityForgeCosplayer"
      : kind === "archetype" ? "IdentityForgeArchetype" : "IdentityForgeCreature",
  );
  const picker = new __testing.IdentityForgePicker({ kind, targetWidgetName, title: "test", node });
  picker.open();
  await flush();
  return picker;
}

function tabButton(picker, tab) {
  return Array.from(picker.tabs.children).find((el) => el.dataset.tab === tab);
}

test("a query is scoped to the active tab, and the All tab is what searches every kind", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    // "armor" matches cosplayer, archetype AND creature entries in the real
    // roster. The active tab defaults to "cosplayer" (this node's own kind).
    picker.query = "armor";
    picker.renderGrid();
    assert.ok(picker.visible.length > 0, "sanity: the query matches cosplayers");
    assert.ok(
      picker.visible.every((e) => e.kind === "cosplayer"),
      "a query on the Cosplayers tab must not leak archetype/creature matches into the grid",
    );

    tabButton(picker, "__all__").click();
    const kinds = new Set(picker.visible.map((e) => e.kind));
    assert.ok(kinds.has("cosplayer") && kinds.has("archetype") && kinds.has("creature"),
      "the All tab must search every kind at once");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("switching tabs mid-search re-scopes the same query to the clicked category", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    picker.query = "armor";
    picker.renderGrid();

    tabButton(picker, "archetype").click();
    assert.equal(picker.query, "armor", "the query must survive the tab click");
    assert.ok(picker.visible.length > 0, "sanity: archetypes match this query too");
    assert.ok(
      picker.visible.every((e) => e.kind === "archetype"),
      "after clicking Archetypes, only archetype matches may show",
    );

    tabButton(picker, "creature").click();
    assert.ok(
      picker.visible.every((e) => e.kind === "creature"),
      "and clicking Creatures re-scopes the same query again",
    );
    picker.close();
  } finally {
    stub.restore();
  }
});

test("the trait facet composes with both the tab and the query", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    picker.activeTab = "__all__";
    picker.facet = "Giant characters";
    picker.renderGrid();
    const facetOnly = picker.visible.length;
    assert.ok(facetOnly > 0, "sanity: the giant facet matches something");
    assert.ok(
      picker.visible.every((e) => e.kind === "cosplayer" && (e.traits || []).includes("giant")),
      "facet must hold on the All tab, and trait facets match cosplayers only",
    );

    // Trait facets are cosplayer-only, so another kind's tab is empty under one...
    picker.activeTab = "creature";
    picker.renderGrid();
    assert.equal(picker.visible.length, 0, "no creature matches a trait facet");

    // ...and the cosplayer tab shows exactly the facet's matches.
    picker.activeTab = "cosplayer";
    picker.renderGrid();
    assert.equal(picker.visible.length, facetOnly);
    picker.activeTab = "__all__";
    picker.query = "zzzz-no-such-character";
    picker.renderGrid();
    assert.equal(picker.visible.length, 0, "the query narrows the facet too");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("the gender filter keeps that gender plus entries that suit either", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    picker.activeTab = "__all__";
    picker.renderGrid();
    const all = picker.visible.length;
    picker.gender = "Male";
    picker.renderGrid();
    assert.ok(picker.visible.length > 0 && picker.visible.length < all);
    assert.ok(picker.visible.every((e) => !e.gender || e.gender === "Any" || e.gender === "Male"),
      "no Female-only entry under Male");
    assert.ok(picker.visible.some((e) => e.kind === "creature"), "genderless creatures stay");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("starring a card keeps it under Starred only, persists, and never picks it (2.6.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  window.localStorage.removeItem("identity_forge.picker.starred");
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    const widget = picker.config.node.widgets.find((w) => w.name === picker.config.targetWidgetName);
    const before = widget.value;
    const tile = picker.grid.children[1];
    const name = tile.dataset.ifName;
    tile.querySelector(".if-picker-star").click();
    assert.equal(widget.value, before, "the star click must not select the entry");
    assert.equal(tile.querySelector(".if-picker-star").getAttribute("aria-pressed"), "true");
    assert.deepEqual(JSON.parse(window.localStorage.getItem("identity_forge.picker.starred")),
      [picker.config.kind + ":" + name]);

    picker.starredCheckbox.click();
    assert.deepEqual(picker.visible.map((e) => e.name), [name]);
    assert.ok(picker.isFiltering());

    // A fresh session reads the stars back from storage.
    __testing.__resetForTests();
    picker.close();
    const again = await openPicker();
    again.starredOnly = true;
    again.renderGrid();
    assert.deepEqual(again.visible.map((e) => e.name), [name]);
    again.grid.children[0].querySelector(".if-picker-star").click(); // unstar
    assert.equal(again.visible.length, 0);
    assert.match(again.grid.textContent, /Nothing starred yet/);
    again.close();
  } finally {
    window.localStorage.removeItem("identity_forge.picker.starred");
    stub.restore();
  }
});

test("the franchise box suggests every franchise, keeps an exact name only, and part of a name broadly", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    const franchises = new Set(REAL_ROSTER.filter((e) => e.franchise).map((e) => e.franchise));
    assert.equal(picker.franchiseList.options.length, franchises.size, "one suggestion per franchise");
    assert.ok(picker.franchiseList.options[0].label, "suggestions carry their category");

    const input = picker.franchiseInput;
    input.value = "star wars";
    input.dispatchEvent(new window.Event("input"));
    picker.renderGrid();
    assert.ok(picker.visible.length > 0);
    assert.ok(picker.visible.every((e) => e.franchise === "Star Wars"), "an exact name (any case) keeps that franchise only");

    picker.franchise = "star";
    picker.renderGrid();
    const hit = new Set(picker.visible.map((e) => e.franchise));
    assert.ok(hit.has("Star Wars") && hit.has("Star Trek"), "part of a name keeps every franchise containing it");

    picker.close();
    picker.open();
    await flush();
    assert.equal(picker.franchiseInput.value, "star", "the text survives a reopen");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("archetype and creature pickers hide the cosplayer-only filters", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    for (const [kind, widget, gender] of [["archetype", "archetype", true], ["creature", "creature", false]]) {
      const picker = await openPicker(kind, widget);
      const header = picker.overlay.querySelector(".if-picker-header");
      assert.ok(!header.contains(picker.franchiseInput), kind + ": no franchise box");
      assert.ok(!header.contains(picker.facetSelect), kind + ": no trait facet");
      assert.equal(header.contains(picker.genderSelect), gender, kind + ": gender only where entries have one");
      picker.close();
    }
    const cos = await openPicker();
    const header = cos.overlay.querySelector(".if-picker-header");
    assert.ok(header.contains(cos.franchiseInput) && header.contains(cos.facetSelect) && header.contains(cos.genderSelect));
    cos.close();
  } finally {
    stub.restore();
  }
});

test("search matches from a word's start, quoted phrases, and the SEARCH_ALSO synonyms", () => {
  const find = (q) => REAL_ROSTER.filter((e) => __testing.matchesQuery(e, __testing.tokenize(q)));
  const elbowOnly = (e) => /elbow|rainbow/.test(e.haystack) && !/(^|[^a-z0-9])bow/.test(e.haystack)
    && !e.name.toLowerCase().includes("bow");
  assert.ok(REAL_ROSTER.some(elbowOnly), "sanity: some entries mention bow only inside elbow/rainbow");
  assert.ok(!find("bow").some(elbowOnly), '"bow" must not match inside "elbow" or "rainbow"');
  assert.ok(find("man").some((e) => e.name === "Batman"), "a name still matches anywhere");
  assert.deepEqual(__testing.tokenize('red "bow tie"'), ["red", "bow tie"]);
  for (const q of ["dia de los", "día", "DÍA"]) {
    assert.ok(find(q).some((e) => e.name === "Dia de los Muertos"), `"${q}" finds Dia de los Muertos`);
  }
  assert.equal(__testing.tokenize("Øyvind Straße")[1], "strasse");
  assert.ok(find('"bow tie"').length > 0 && find('"bow tie"').length < find("bow").length);
  const trousersOnly = REAL_ROSTER.filter((e) => /(^|[^a-z0-9])trousers/.test(e.haystack) && !/pants/.test(e.haystack));
  assert.ok(trousersOnly.length > 0, "sanity");
  const pants = new Set(find("pants"));
  assert.ok(trousersOnly.every((e) => pants.has(e)), '"pants" finds trousers');
  assert.ok(find("suit").some((e) => /bodysuit/.test(e.haystack) && !/(^|[^a-z0-9])suit/.test(e.haystack)),
    '"suit" finds bodysuits');
});

test("a plural query also finds the lone singular, and only as a whole word (2.8.0)", () => {
  const find = (q) => REAL_ROSTER.filter((e) => __testing.matchesQuery(e, __testing.tokenize(q)));
  const lone = (word) => (e) => new RegExp("(^|[^a-z0-9])" + word + "([^a-z0-9]|$)").test(e.haystack);
  const bootOnly = REAL_ROSTER.filter((e) => lone("boot")(e) && !/boots/.test(e.haystack));
  assert.ok(bootOnly.length > 0, "sanity: some entries say boot, never boots");
  assert.ok(bootOnly.every((e) => find("boots").includes(e)), '"boots" finds a lone "boot"');
  const pantherOnly = (e) => /panther/.test(e.haystack) && !/pant/.test(e.haystack.replace(/panther/g, ""))
    && !/trousers|slacks|jeans|sweatpants|breeches/.test(e.haystack) && !e.name.toLowerCase().includes("pants");
  assert.ok(!find("pants").some(pantherOnly), '"pants" must not reach "panther"');
  assert.ok(!find("glasses").some((e) => lone("glass")(e) && !/glasses|sunglasses|spectacles|eyeglasses/.test(e.haystack)
    && !e.name.toLowerCase().includes("glasses")), '"glasses" must not find "glass"');
});

test("reopening lands on the node's current pick, marked, instead of the top of the list", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    const target = picker.visible[40];
    picker.select(target);
    picker.open();
    await flush();
    assert.equal(picker.visible[picker.focusIndex].name, target.name);
    const tile = picker.grid.children[picker.focusIndex];
    assert.ok(tile.classList.contains("current") && tile.classList.contains("focused"));
    picker.close();
  } finally {
    stub.restore();
  }
});

// jsdom has no layout, so give the grid a simple one: one card per row, 100px each.
function fakeLayout(picker) {
  const { grid } = picker;
  const rect = (top) => ({ top, bottom: top + 100 });
  grid.getBoundingClientRect = () => rect(50);
  const scrolls = [];
  for (const [i, tile] of [...grid.children].entries()) {
    tile.getBoundingClientRect = () => rect(50 + i * 100 - grid.scrollTop);
    tile.scrollIntoView = () => scrolls.push(i);
  }
  return scrolls;
}

test("hovering a card outlines it and never scrolls the grid (2.21.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    const scrolls = fakeLayout(picker);
    const hover = (i, y) => picker.grid.children[i].dispatchEvent(
      new window.MouseEvent("mouseenter", { screenX: 5, screenY: y }));
    hover(7, 10);
    assert.equal(picker.focusIndex, 7);
    assert.ok(picker.grid.children[7].classList.contains("focused"));
    hover(8, 10); // same pointer position: the card moved, not the mouse
    assert.equal(picker.focusIndex, 7);
    assert.deepEqual(scrolls, []);
    picker.grid.focus();
    picker.grid.dispatchEvent(new window.KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    assert.deepEqual(scrolls, [8], "the keyboard still scrolls to the card it moves to");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("the picker reopens where it was left, also during a queue, until the pick changes (2.21.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  const layoutOnRender = (picker) => {
    // The rebuilt tiles need the layout before renderGrid() measures them.
    const build = picker.buildTile.bind(picker);
    picker.buildTile = (entry, i) => {
      const tile = build(entry, i);
      tile.getBoundingClientRect = () => ({ top: i * 100 - picker.grid.scrollTop, bottom: (i + 1) * 100 - picker.grid.scrollTop });
      return tile;
    };
  };
  try {
    const picker = await openPicker();
    layoutOnRender(picker);
    const widget = picker.config.node.widgets.find((w) => w.name === "character");
    widget.value = "None";
    picker.renderGrid();
    picker.grid.scrollTop = 3030;
    picker.close();
    picker.open();
    await flush();
    assert.equal(picker.grid.scrollTop, 3030, "no pick, so nothing but the place to go back to");

    let release;
    app.queuePrompt = () => new Promise((resolve) => { release = resolve; });
    const run = picker.queueEach([picker.visible[2]], false);
    assert.equal(widget.value, picker.visible[2].name);
    picker.close();
    picker.open();
    await flush();
    assert.equal(picker.grid.scrollTop, 3030, "the queue's stand-in name is not the pick");
    release(true);
    await run;

    picker.starredOnly = false;
    picker.grid.dispatchEvent(new window.KeyboardEvent("keydown", { key: "s", bubbles: true }));
    assert.equal(picker.grid.scrollTop, 3030, "starring keeps the place");

    picker.close();
    widget.value = picker.visible[5].name; // picked in the dropdown instead
    picker.open();
    await flush();
    assert.equal(picker.visible[picker.focusIndex].name, widget.value);
    assert.equal(picker.grid.scrollTop, 0, "a new pick is revealed instead");
    picker.close();
  } finally {
    delete app.queuePrompt;
    stub.restore();
  }
});

test("the looks view shows, wears and queues each look, and goes back to the grid (2.21.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const LOOKS = JSON.parse(readFileSync(
    fileURLToPath(new URL("../../js/identity_forge_looks.json", import.meta.url)), "utf-8"));
  const entry = REAL_ROSTER.find((e) => e.name === "Batman");
  const stub = installFetchStub((url) => {
    if (url.endsWith(__testing.LOOKS_FILE)) return { ok: true, json: async () => LOOKS };
    if (url.includes("/gallery/looks/")) {
      const image = "images/sub dir/x.webp";
      return { ok: true, json: async () => ({ entries: [{ name: "Batman - " + entry.looks[1], has_image: true, image }] }) };
    }
    return rosterOkHandler(url);
  });
  const seen = [];
  try {
    const picker = await openPicker();
    const { widgets } = picker.config.node;
    const character = widgets.find((w) => w.name === "character");
    const costume = widgets.find((w) => w.name === "costume");
    character.value = "None";
    picker.showPreviews = true;
    picker.query = "batman";
    picker.renderGrid();
    const see = () => picker.grid.querySelector('[data-if-name="Batman"] .if-picker-see-looks').click();
    see();
    for (let i = 0; i < 4; i++) await flush();
    assert.ok(picker.grid.classList.contains("if-picker-hidden"));
    assert.equal(character.value, "None", "looking is not picking");
    const cards = [...picker.looksPanel.querySelectorAll(".if-picker-look")];
    assert.deepEqual(cards.map((c) => c.querySelector(".if-picker-look-name").textContent), ["Main look", ...entry.looks]);
    assert.deepEqual(cards.map((c) => c.querySelector(".if-picker-look-text").textContent), LOOKS.Batman);
    assert.match(cards[2].querySelector("img").src, /gallery\/looks\/images\/sub%20dir\/x\.webp$/);
    assert.equal(cards[1].querySelector("img"), null);

    const [, queue] = cards[2].querySelectorAll("button");
    app.queuePrompt = async () => { seen.push([character.value, costume.value]); return true; };
    queue.click();
    await flush();
    assert.deepEqual(seen, [["Batman", entry.looks[1]]]);
    assert.equal(character.value, "None");

    const escape = () => document.activeElement.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    escape();
    assert.ok(picker.overlay, "Escape leaves the looks view, not the picker");
    assert.equal(picker.looksPanel, null);
    assert.ok(!picker.grid.classList.contains("if-picker-hidden"));

    see();
    picker.query = "robin";
    picker.renderGrid();
    assert.equal(picker.looksPanel, null, "a new search shows its results");
    picker.query = "batman";
    picker.renderGrid();
    picker.focusIndex = picker.visible.indexOf(entry);
    picker.grid.focus();
    picker.grid.dispatchEvent(new window.KeyboardEvent("keydown", { key: "v", bubbles: true }));
    picker.looksPanel.querySelectorAll(".if-picker-look")[2].querySelector("button").click();
    assert.equal(picker.overlay, null);
    assert.deepEqual([character.value, costume.value], ["Batman", entry.looks[1]]);
  } finally {
    delete app.queuePrompt;
    stub.restore();
  }
});

test("another node's picker shows a character's looks without buttons to wear them (2.21.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = new __testing.IdentityForgePicker({
      title: "t", kind: "creature", targetWidgetName: "creature", node: { widgets: [{ name: "creature", value: "None" }] },
    });
    picker.open();
    await flush();
    picker.showLooks(REAL_ROSTER.find((e) => e.name === "Batman"));
    assert.ok(picker.looksPanel.querySelectorAll(".if-picker-look").length > 1);
    assert.equal(picker.looksPanel.querySelectorAll(".if-picker-look button").length, 0);
    picker.close();
  } finally {
    stub.restore();
  }
});

test("Queue each queues one run per matching entry, then restores the pick", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  const seen = [];
  try {
    const picker = await openPicker();
    assert.equal(picker.queueAllButton.style.display, "none", "hidden with no filter: never the whole roster");
    const widget = picker.config.node.widgets.find((w) => w.name === "character");
    widget.value = "None";
    app.queuePrompt = async () => { seen.push(widget.value); return true; };
    picker.franchise = "Star Wars";
    picker.tabs.querySelector('[data-tab="__all__"]').click(); // mixed kinds: only cosplayers queue
    const expected = picker.visible.filter((e) => e.kind === "cosplayer").map((e) => e.name);
    assert.ok(expected.length > 1);
    assert.equal(picker.queueAllButton.textContent, "Queue each (" + expected.length + ")");
    await picker.queueEach();
    assert.deepEqual(seen, expected);
    assert.equal(widget.value, "None", "the original pick is put back");
    picker.close();
  } finally {
    delete app.queuePrompt;
    stub.restore();
  }
});

test("Queue all looks queues every look of one character, then restores both widgets (2.19.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  const originalConfirm = globalThis.confirm;
  const asked = [];
  const seen = [];
  try {
    const picker = await openPicker();
    const { node } = picker.config;
    const character = node.widgets.find((w) => w.name === "character");
    const costume = node.widgets.find((w) => w.name === "costume");
    character.value = "Batman";
    costume.value = "Classic blue and grey";
    app.queuePrompt = async () => { seen.push([character.value, costume.value]); return true; };
    const entry = REAL_ROSTER.find((e) => e.kind === "cosplayer" && e.looks?.length > 1);
    const plain = REAL_ROSTER.find((e) => e.kind === "cosplayer" && !e.looks);
    assert.equal(picker.buildTile(plain, 0).querySelector(".if-picker-queue-looks"), null);
    const button = picker.buildTile(entry, 0).querySelector(".if-picker-queue-looks");

    globalThis.confirm = (text) => { asked.push(text); return false; };
    button.click();
    await flush();
    assert.deepEqual(seen, [], "declining queues nothing");
    assert.match(asked[0], new RegExp("Queue " + (entry.looks.length + 1) + " runs"));

    globalThis.confirm = () => true;
    button.click();
    for (let i = 0; i <= entry.looks.length + 1; i++) await flush();
    assert.deepEqual(seen, ["Main look", ...entry.looks].map((look) => [entry.name, look]));
    assert.equal(character.value, "Batman");
    assert.equal(costume.value, "Classic blue and grey", "the look is put back too");
    picker.close();
  } finally {
    globalThis.confirm = originalConfirm;
    delete app.queuePrompt;
    stub.restore();
  }
});

test("Queue random queues one matching entry without asking, then restores the pick (2.8.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  const seen = [];
  const originalConfirm = globalThis.confirm;
  globalThis.confirm = () => { throw new Error("Queue random must not ask"); };
  try {
    const picker = await openPicker();
    assert.equal(picker.queueRandomButton.style.display, "none", "hidden with no filter");
    const widget = picker.config.node.widgets.find((w) => w.name === "character");
    widget.value = "None";
    app.queuePrompt = async () => { seen.push(widget.value); return true; };
    picker.franchise = "Star Wars";
    picker.renderGrid();
    assert.equal(picker.queueRandomButton.style.display, "");
    const names = picker.queueableEntries().map((e) => e.name);
    picker.queueRandomButton.click();
    await new Promise((resolve) => setTimeout(resolve, 0));
    assert.equal(seen.length, 1);
    assert.ok(names.includes(seen[0]), "the pick comes from the filtered set");
    assert.equal(widget.value, "None", "the original pick is put back");
    picker.close();
  } finally {
    globalThis.confirm = originalConfirm;
    delete app.queuePrompt;
    stub.restore();
  }
});

test("while filtering, every tab shows its own match count so other kinds stay discoverable", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    // Nothing typed: plain labels, no counts.
    assert.equal(tabButton(picker, "creature").textContent, "Creatures");

    picker.query = "armor";
    picker.renderGrid();
    const tokens = __testing.tokenize("armor");
    const expected = REAL_ROSTER.filter((e) => __testing.matchesQuery(e, tokens));
    const creatures = expected.filter((e) => e.kind === "creature").length;
    assert.equal(tabButton(picker, "creature").textContent, `Creatures (${creatures})`,
      "the Creatures tab must report its own match count while the Cosplayers tab is active");
    assert.equal(tabButton(picker, "__all__").textContent, `All (${expected.length})`);
    picker.close();
  } finally {
    stub.restore();
  }
});

test("a tab with no matches is marked empty, and the dead-end state offers a switch to All", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker("creature", "creature");
    picker.activeTab = "creature";
    // A franchise name: cosplayer matches only, never a generic creature.
    picker.query = "chun-li";
    picker.renderGrid();
    assert.equal(picker.visible.length, 0, "sanity: no creature matches this query");
    assert.ok(tabButton(picker, "creature").className.includes("empty"), "the active tab is a dead end");
    assert.ok(!tabButton(picker, "cosplayer").className.includes("empty"), "but cosplayers do match");

    const message = picker.grid.querySelector(".if-picker-empty");
    assert.ok(/in other categories/.test(message.textContent),
      `the empty state must point at the other categories, got: ${message.textContent}`);
    const showAll = message.querySelector("button");
    assert.ok(showAll, "and offer a one-click switch");
    showAll.click();
    assert.equal(picker.activeTab, "__all__");
    assert.ok(picker.visible.some((e) => e.name === "Chun-Li"), "which shows the matches it promised");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("an empty query is scoped to the active tab", async () => {
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const node = makeFakeNode("IdentityForgeCosplayer");
    const picker = new __testing.IdentityForgePicker({
      kind: "cosplayer",
      targetWidgetName: "character",
      title: "test",
      node,
    });
    resetDom();
    picker.open();
    await flush();
    picker.query = "";
    picker.renderGrid();
    assert.ok(picker.visible.length > 0);
    assert.ok(
      picker.visible.every((e) => e.kind === "cosplayer"),
      "with no query, only the active tab's kind should be visible",
    );
    picker.close();
  } finally {
    stub.restore();
  }
});

// --- selecting sets the combo through the node's normal setter --------------

async function nodeWithFranchiseFilter() {
  class FakeNodeType {}
  await cosplayerExt.beforeRegisterNodeDef(FakeNodeType, { name: "IdentityForgeCosplayer" });
  await pickerExt.beforeRegisterNodeDef(FakeNodeType, { name: "IdentityForgeCosplayer" });
  const node = makeFakeNode("IdentityForgeCosplayer");
  FakeNodeType.prototype.onNodeCreated.call(node);
  return node;
}

test("selecting an entry sets the combo's value via the node's normal setter", async () => {
  resetDom();
  const node = await nodeWithFranchiseFilter();
  const character = node.widgets.find((w) => w.name === "character");
  let callbackValue = null;
  character.callback = (value) => { callbackValue = value; };

  const picker = new __testing.IdentityForgePicker({
    kind: "cosplayer",
    targetWidgetName: "character",
    franchiseFilterWidgetName: "franchise_filter",
    title: "test",
    node,
  });
  picker.select({ kind: "cosplayer", name: "Iron Man" });

  assert.equal(character.value, "Iron Man");
  assert.equal(callbackValue, "Iron Man", "the widget's own callback must fire, not a bare value assignment");
});

test("respects franchise_filter: a pick outside the active filter stays reachable", async () => {
  resetDom();
  const node = await nodeWithFranchiseFilter();
  const character = node.widgets.find((w) => w.name === "character");
  const filter = node.widgets.find((w) => w.name === "franchise_filter");

  filter.callback("Guilty Gear");
  assert.ok(!character.options.values.includes("Iron Man"), "sanity: Iron Man is filtered out by Guilty Gear");

  const picker = new __testing.IdentityForgePicker({
    kind: "cosplayer",
    targetWidgetName: "character",
    franchiseFilterWidgetName: "franchise_filter",
    title: "test",
    node,
  });
  picker.select({ kind: "cosplayer", name: "Iron Man" });

  assert.equal(character.value, "Iron Man");
  assert.ok(
    character.options.values.includes("Iron Man"),
    "the picked character must stay reachable in the combo despite the active franchise filter",
  );
});

test("selecting an entry of a different kind than the node's own is a no-op", async () => {
  resetDom();
  const node = await nodeWithFranchiseFilter();
  const character = node.widgets.find((w) => w.name === "character");
  const before = character.value;

  const picker = new __testing.IdentityForgePicker({
    kind: "cosplayer",
    targetWidgetName: "character",
    franchiseFilterWidgetName: "franchise_filter",
    title: "test",
    node,
  });
  picker.select({ kind: "archetype", name: "Elven Ranger" });

  assert.equal(character.value, before, "a foreign-kind entry must never be written into this node's combo");
});

// --- failed fetch degrades to a retry-able placeholder -----------------------

test("a failed data fetch degrades to a retry-able placeholder and never throws", async () => {
  resetDom();
  __testing.__resetForTests();
  let shouldFail = true;
  const stub = installFetchStub((url) => {
    if (url.endsWith("identity_forge_roster.json")) {
      if (shouldFail) return Promise.reject(new Error("network down"));
      return { ok: true, json: async () => REAL_ROSTER };
    }
    return { ok: true, json: async () => ({ entries: [] }) };
  });
  try {
    const node = makeFakeNode("IdentityForgeCosplayer");
    const picker = new __testing.IdentityForgePicker({
      kind: "cosplayer",
      targetWidgetName: "character",
      title: "test",
      node,
    });
    assert.doesNotThrow(() => picker.open());
    await flush();
    const empty = picker.grid.querySelector(".if-picker-empty");
    assert.ok(empty, "a failed fetch must show a placeholder, not an empty or broken grid");
    const retry = picker.grid.querySelector("button");
    assert.ok(retry, "the placeholder must offer a retry control");

    shouldFail = false;
    retry.dispatchEvent(new window.Event("click"));
    await flush();
    assert.ok(picker.visible.length > 0, "retrying after the network recovers must actually retry, not repeat the failure");
    picker.close();
  } finally {
    stub.restore();
  }
});

// --- thumbnails: opt-in, default off -----------------------------------------

test("thumbnails stay off (no gallery fetch) until the preview toggle is enabled", async () => {
  resetDom();
  __testing.__resetForTests();
  try {
    window.localStorage.removeItem("identity_forge.picker.show_previews");
  } catch (_) { /* ignore */ }
  const stub = installFetchStub(rosterOkHandler);
  try {
    const node = makeFakeNode("IdentityForgeCosplayer");
    const picker = new __testing.IdentityForgePicker({
      kind: "cosplayer",
      targetWidgetName: "character",
      title: "test",
      node,
    });
    picker.open();
    await flush();
    assert.ok(
      !stub.calls.some((u) => u.includes("/identity_forge/gallery/") || u.includes("github.io")),
      "no gallery manifest request must happen before the toggle is enabled",
    );

    picker.previewCheckbox.checked = true;
    picker.previewCheckbox.dispatchEvent(new window.Event("change"));
    await flush();
    assert.ok(
      stub.calls.some((u) => u.startsWith("/identity_forge/gallery/") && u.includes("manifest.json")),
      "enabling the toggle must fetch the manifest for the visible kind(s) through the server's cache",
    );
    // 2.3.0: --offline's CSP allows only ComfyUI's own origin, so nothing may go to GitHub.
    assert.ok(
      !stub.calls.some((u) => u.includes("github.io")),
      "the browser must never fetch the gallery from GitHub directly",
    );
    picker.close();
  } finally {
    stub.restore();
  }
});

test("preview images load from the server's cache route, path segments encoded", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const node = makeFakeNode("IdentityForgeCosplayer");
    const picker = new __testing.IdentityForgePicker({
      kind: "cosplayer",
      targetWidgetName: "character",
      title: "test",
      node,
    });
    picker.open();
    await flush();
    const art = picker.grid.querySelector('[data-if-kind="cosplayer"] .if-picker-art');
    assert.ok(art, "a cosplayer card must be on screen");
    const name = art.getAttribute("data-if-name");
    picker.applyManifest("cosplayer", new Map([[name, "images/" + name + " #1.jpeg"]]));
    const src = art.querySelector("img").getAttribute("data-src");
    assert.equal(
      src,
      "/identity_forge/gallery/cosplay/images/" + encodeURIComponent(name + " #1.jpeg"),
    );
    picker.close();
  } finally {
    stub.restore();
  }
});

// --- trait facet vocabulary ---------------------------------------------------

test("trait facets mirror the six _SPECIAL_SCOPES values plus Task 2's three random_pool values", () => {
  const expected = [
    "All characters",
    "Has alternate looks", // picker only (2.13.0), no backend scope
    "Giant characters",
    "Tiny characters",
    "Non-human / colored",
    "Masked",
    "Mascot / full-suit",
    "Beast / non-humanoid",
    "People only — no mascot suits or beasts",
    "Mascot suits and beasts only",
  ];
  assert.deepEqual(__testing.FACETS, expected);
});

test("facet predicates match real entries with the corresponding trait word", () => {
  const kingShark = REAL_ROSTER.find((e) => e.name === "King Shark");
  const teemo = REAL_ROSTER.find((e) => e.name === "Teemo");
  assert.ok(__testing.FACET_PREDICATES["Giant characters"](kingShark));
  assert.ok(__testing.FACET_PREDICATES["Mascot / full-suit"](teemo));
  assert.ok(!__testing.FACET_PREDICATES["People only — no mascot suits or beasts"](teemo));
  assert.ok(__testing.FACET_PREDICATES["Mascot suits and beasts only"](teemo));
});

test('"Non-human / colored" reads the nonhuman flag, whatever wording the costume uses', () => {
  const sheHulk = REAL_ROSTER.find((e) => e.name === "She-Hulk");
  assert.ok(sheHulk, "sanity: She-Hulk exists in the real roster");
  assert.ok(__testing.FACET_PREDICATES["Non-human / colored"](sheHulk));
});

test("a costume that merely says 'tiny' is not Tiny: facets read traits, not prose", () => {
  const ivy = {
    kind: "cosplayer", name: "Poison Ivy-style", haystack: "poison ivy tiny leaves entwined in the hair",
  };
  assert.ok(!__testing.FACET_PREDICATES["Tiny characters"](ivy));
  assert.ok(!__testing.FACET_PREDICATES["Non-human / colored"](ivy));
  const real = { ...ivy, traits: ["tiny"] };
  assert.ok(__testing.FACET_PREDICATES["Tiny characters"](real));
  assert.deepEqual(__testing.traitChips(real), ["tiny"]);
  // Trait facets are cosplayer-only; an archetype whose prose says "giant" never matches.
  const arch = { kind: "archetype", name: "X", haystack: "giant tiny beast", traits: ["giant"] };
  assert.ok(!__testing.FACET_PREDICATES["Giant characters"](arch));
  assert.ok(!__testing.FACET_PREDICATES["People only — no mascot suits or beasts"](arch));
});

// --- bug 1 (critical): the trigger button must be inert while its node is a
// LiteGraph "ghost" (spawned from the node-search palette, still following
// the mouse, not yet placed) -- clicking it in that state, then pressing
// Escape, let LiteGraph's own "cancel node placement" shortcut delete the
// node from underneath an open dialog. Verified live via Playwright before
// this fix (see the 1.1.0 fix-round report); this pins the click-side guard,
// which holds regardless of whether the position-tracking rAF loop is
// running (it never runs at all under this jsdom harness).

test("the trigger button does nothing while its node is still a LiteGraph ghost (unplaced)", async () => {
  resetDom();
  const node = await createNode(pickerExt, "IdentityForgeCosplayer");
  node.flags = { ghost: true };
  const button = node.__identityForgePickerButton;
  button.click();
  assert.equal(
    document.querySelector('[role="dialog"]'),
    null,
    "clicking the trigger while the node is an unplaced ghost must not open the picker",
  );
});

test("the trigger button works normally once the node is no longer a ghost", async () => {
  resetDom();
  const node = await createNode(pickerExt, "IdentityForgeCosplayer");
  node.flags = { ghost: false };
  const button = node.__identityForgePickerButton;
  button.click();
  assert.ok(
    document.querySelector('[role="dialog"]'),
    "a placed (non-ghost) node's trigger button must still open the picker",
  );
});

// --- fix round 2: the trigger button must sit in the node's title bar, -----
// --- not below the node's bottom edge -- a real, confirmed bug -------------
//
// A bottom-anchored button (the original placement) sat exactly where the
// LAST widget's own dropdown expands. Confirmed live with "Nodes 2.0 BETA"
// toggled on in a real ComfyUI instance: opening random_pool's native
// dropdown put the button (z-index 100) over the dropdown's own popup
// (z-index 3000, its own stacking context) at the actual click point, so a
// real click there opened the picker instead of selecting the dropdown
// option -- misdirected input, not a cosmetic glitch. The fix anchors the
// button to the title bar instead, where no widget dropdown ever expands.

test("the trigger button is positioned in the node's title bar, above node.pos[1] -- not below node.size[1]", () => {
  const previousCanvas = app.canvas;
  try {
    const rect = { left: 0, top: 0 };
    app.canvas = {
      setDirty() {},
      canvas: { getBoundingClientRect: () => rect },
      ds: { scale: 1, offset: [0, 0] },
    };
    const node = { pos: [100, 200], size: [300, 400], flags: {} };
    const button = { style: {} };

    __testing.updateButtonPosition(node, button);

    assert.equal(button.style.display, "flex", "a placed, non-ghost, non-collapsed node's button must be shown");
    const top = parseFloat(button.style.top);
    const left = parseFloat(button.style.left);
    // The body (widget area) starts at node.pos[1] = 200 screen px (scale 1,
    // zero offset). The title bar sits ABOVE that boundary, so the button's
    // top must be strictly less than 200 -- and specifically must not be
    // anywhere near node.pos[1] + node.size[1] (600), which is where the
    // original, buggy bottom-anchored placement put it.
    assert.ok(top < 200, `button top (${top}) must be above the node body, i.e. in the title bar, not at/below it`);
    assert.ok(
      top < 200 - __testing.TRIGGER_BUTTON_SIZE,
      "the button must fit entirely above the body boundary, not straddle it",
    );
    assert.ok(
      Math.abs(top - 600) > 50,
      "sanity: this must not be anywhere near the old bottom-anchored position (node.pos[1] + node.size[1] = 600)",
    );
    // Horizontally within the node's own width, biased toward the right edge
    // (title-bar icon convention) -- node spans screen x in [100, 400].
    assert.ok(left >= 100 && left + __testing.TRIGGER_BUTTON_SIZE <= 400, "the button must sit within the node's own width");
    assert.ok(left > 100 + 150, "the button must be biased toward the right edge of the title bar, not the left");
  } finally {
    app.canvas = previousCanvas;
  }
});

test("the trigger button still hides for a ghost or collapsed node in its new title-bar position", () => {
  const previousCanvas = app.canvas;
  try {
    app.canvas = {
      setDirty() {},
      canvas: { getBoundingClientRect: () => ({ left: 0, top: 0 }) },
      ds: { scale: 1, offset: [0, 0] },
    };
    const button = { style: {} };
    __testing.updateButtonPosition({ pos: [0, 0], size: [100, 100], flags: { ghost: true } }, button);
    assert.equal(button.style.display, "none", "a ghost node's button must stay hidden");

    const button2 = { style: {} };
    __testing.updateButtonPosition({ pos: [0, 0], size: [100, 100], flags: { collapsed: true } }, button2);
    assert.equal(button2.style.display, "none", "a collapsed node's button must stay hidden");

    // 2.15.0: a node of another workflow tab or a closed subgraph is not in the shown graph.
    const button3 = { style: {} };
    const node = { id: 7, pos: [0, 0], size: [100, 100], flags: {}, __identityForgePickerButton: button3 };
    app.canvas.graph = { getNodeById: () => undefined };
    __testing.updateButtonPosition(node, button3);
    assert.equal(button3.style.display, "none", "a node outside the shown graph must not show its button");
    app.canvas.graph = { getNodeById: () => ({ id: 7 }) }; // another node reusing the id
    __testing.updateButtonPosition(node, button3);
    assert.equal(button3.style.display, "none", "another node with the same id is not this one");
    app.canvas.graph = { getNodeById: (id) => (id === 7 ? node : undefined) };
    __testing.updateButtonPosition(node, button3);
    assert.equal(button3.style.display, "flex", "a node in the shown graph shows its button");
  } finally {
    app.canvas = previousCanvas;
  }
});

// --- bug 3 (moderate): loadManifest() must stay a Promise on repeat calls, ---
// --- and must not cache the resolved value indefinitely (fix-round follow-up) --
//
// The original fix kept loadManifest() returning a Promise forever by never
// unwrapping the cache entry -- correct as far as it went, but it meant a
// kind's manifest was fetched exactly once per page load and then served
// from an indefinite, never-expiring JS-level cache for the rest of the
// tab's lifetime, defeating the live gh-pages manifest's own HTTP freshness
// contract (`Cache-Control: max-age=600` + an `ETag`, confirmed via `curl -I`
// against the real URL). The revised fix caches only the in-flight Promise
// (to dedupe concurrent calls) and clears it the instant it settles, so the
// browser's own HTTP cache -- not this file -- decides whether a later call
// needs the network at all.

test("loadManifest() dedupes concurrent calls but does not cache the resolved value", async () => {
  __testing.__resetForTests();
  const stub = installFetchStub((url) => {
    if (url.includes("manifest.json")) {
      return {
        ok: true,
        json: async () => ({
          entries: [{ name: "Chun-Li", has_image: true, image: "images/Chun-Li.jpeg" }],
        }),
      };
    }
    return { ok: false, status: 404 };
  });
  try {
    // Two calls issued before either has resolved (renderGrid() calling this
    // once per visible kind on the same render) must share one fetch, not
    // fire a duplicate concurrent request.
    const concurrentA = __testing.loadManifest("cosplayer");
    const concurrentB = __testing.loadManifest("cosplayer");
    assert.equal(typeof concurrentA.then, "function", "must return a thenable");
    assert.equal(concurrentA, concurrentB, "concurrent calls for the same kind must share the same in-flight promise");
    await concurrentA;
    const callsAfterFirstResolve = stub.calls.filter((u) => u.includes("manifest.json")).length;
    assert.equal(callsAfterFirstResolve, 1, "two concurrent calls must produce exactly one fetch");

    // The original regression: after resolving, the cache used to hold the
    // bare resolved Map instead of a Promise, so this next call returned a
    // non-Promise and `.then()` on it threw synchronously.
    const afterResolve = __testing.loadManifest("cosplayer");
    assert.equal(
      typeof afterResolve.then,
      "function",
      "a call after the in-flight fetch has resolved must still return a thenable, not the raw resolved value",
    );
    const map = await afterResolve;
    assert.equal(map.get("Chun-Li"), "images/Chun-Li.jpeg");

    // The freshness fix: that call must have gone back to `fetch()` rather
    // than replaying a cached value forever -- the browser's own HTTP cache
    // (Cache-Control/ETag from the live gh-pages response) is what should
    // make this cheap, not an indefinite cache at this layer.
    const callsAfterSecondResolve = stub.calls.filter((u) => u.includes("manifest.json")).length;
    assert.equal(
      callsAfterSecondResolve,
      2,
      "a call after the previous fetch already settled must issue a fresh fetch, not replay a stale cached value",
    );
  } finally {
    stub.restore();
  }
});

// --- bug 4 (minor): the query must survive a tab click ----------------------
// Still true after tab/query composition landed; what changed is that the
// surviving query is now re-applied *inside* the clicked tab rather than
// overriding it (see the re-scoping test above).

test("switching tabs preserves the current search query rather than discarding it", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = await openPicker();
    picker.query = "tatt";
    picker.renderGrid();
    assert.ok(picker.visible.length > 0 && picker.visible.length < REAL_ROSTER.length,
      "sanity: the query narrowed the grid");

    tabButton(picker, "archetype").click();

    assert.equal(picker.query, "tatt", "the query must survive a tab click");
    assert.ok(
      picker.visible.length < REAL_ROSTER.filter((e) => e.kind === "archetype").length,
      "the grid must still reflect the query, not reset to the clicked tab's full list",
    );
    picker.close();
  } finally {
    stub.restore();
  }
});

// --- 1.5.0: the filter survives close/reopen within a session ----------------
// Bug 6 (1.1.0) was the box reading empty while the grid stayed narrowed. The fix
// then was to reset everything on close; 1.5.0 keeps the filter instead (Stylebook
// parity) and restores it INTO the controls, so box, facet, tab and grid still agree.

function newCosplayerPicker() {
  return new __testing.IdentityForgePicker({
    kind: "cosplayer",
    targetWidgetName: "character",
    title: "test",
    node: makeFakeNode("IdentityForgeCosplayer"),
  });
}

test("closing and reopening keeps the search, facet and tab, and the controls show them", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = newCosplayerPicker();
    picker.open();
    await flush();
    picker.query = "princess";
    picker.facet = "Masked";
    picker.activeTab = "__all__"; // TAB_ALL
    picker.renderGrid();
    const narrowed = picker.visible.map((e) => e.name);

    picker.close();
    picker.open();
    await flush();

    assert.equal(picker.searchInput.value, "princess", "the reopened box must show the kept query");
    assert.equal(picker.query, "princess");
    assert.equal(picker.facetSelect.value, "Masked", "the facet control must show the kept facet");
    assert.equal(picker.activeTab, "__all__");
    assert.deepEqual(picker.visible.map((e) => e.name), narrowed,
      "the grid must be the same filtered view the controls describe");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("a card names its alternate looks, and the facet and search find them (2.13.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = newCosplayerPicker();
    picker.open();
    await flush();
    picker.facet = "Has alternate looks";
    picker.renderGrid();
    assert.ok(picker.visible.length > 1 && picker.visible.every((e) => e.looks.length));
    picker.query = "red hood";
    picker.renderGrid();
    assert.ok(picker.visible.some((e) => e.name === "Joker"), "look names are searchable");
    const card = picker.grid.querySelector('[data-if-name="Joker"]');
    const chip = card.querySelector(".if-picker-see-looks");
    assert.match(chip.textContent, /^See \d+ looks$/);
    assert.match(chip.title, /Red Hood/);
    picker.close();
  } finally {
    stub.restore();
  }
});

test("a search that names one outfit picks that outfit with the character (2.13.0)", () => {
  const { lookNamedBy } = __testing;
  const leia = REAL_ROSTER.find((e) => e.name === "Princess Leia Organa");
  const joker = REAL_ROSTER.find((e) => e.name === "Joker");
  assert.equal(lookNamedBy("hoth snowsuit", leia), "Hoth snowsuit");
  assert.equal(lookNamedBy("arkham", joker), "Arkham");
  assert.equal(lookNamedBy("joker", joker), null, "the character's own name asks for no look");
  assert.equal(lookNamedBy("the killing joke", joker), null, "two looks fit, so neither is assumed");
  assert.equal(lookNamedBy("purple", joker), null);
  assert.equal(lookNamedBy("", joker), null);
  assert.equal(lookNamedBy("hood", { name: "No looks" }), null);
});

test("header controls keep their own keys; the search box hands arrows to the grid (2.13.0)", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const picker = newCosplayerPicker();
    let selected = 0;
    picker.select = () => { selected += 1; };
    picker.open();
    await flush();
    const press = (el, key) => {
      const event = new window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
      el.dispatchEvent(event);
      return event.defaultPrevented;
    };
    const controls = [picker.facetSelect, picker.genderSelect, picker.franchiseInput,
      picker.starredCheckbox, picker.overlay.querySelector(".if-picker-close"),
      picker.overlay.querySelector("a")];
    for (const el of controls) {
      for (const key of ["Enter", "ArrowDown", "Home"]) {
        assert.equal(press(el, key), false, `${el.tagName} must keep ${key}`);
      }
    }
    const tab = picker.tabs.querySelector('[data-tab="creature"]');
    press(tab, "Enter");
    assert.equal(picker.activeTab, "creature", "Enter on a tab switches to it");
    assert.equal(selected, 0, "and never picks a character");
    assert.equal(picker.focusIndex, 0);

    picker.searchInput.value = "a";
    assert.equal(press(picker.searchInput, "ArrowLeft"), false, "moves the text cursor");
    assert.equal(press(picker.searchInput, "ArrowDown"), true);
    assert.equal(document.activeElement, picker.grid);
    const at = picker.focusIndex;
    assert.ok(at > 0);
    assert.equal(press(picker.grid, "ArrowRight"), true);
    assert.equal(picker.focusIndex, at + 1);
    press(picker.searchInput, "Enter");
    assert.equal(selected, 1, "Enter in the search box still picks");
    picker.close();
  } finally {
    stub.restore();
  }
});

test("a fresh picker (reloaded workflow or page) always starts unfiltered", async () => {
  resetDom();
  __testing.__resetForTests();
  const stub = installFetchStub(rosterOkHandler);
  try {
    const first = newCosplayerPicker();
    first.open();
    await flush();
    first.query = "princess";
    first.renderGrid();
    first.close();

    const picker = newCosplayerPicker();
    picker.open();
    await flush();
    assert.equal(picker.searchInput.value, "");
    assert.equal(picker.query, "");
    assert.equal(picker.facet, "All characters");
    assert.ok(picker.visible.every((e) => e.kind === "cosplayer") && picker.visible.length > 1,
      "a new picker shows the default view for its node's kind");
    picker.close();
  } finally {
    stub.restore();
  }
});
