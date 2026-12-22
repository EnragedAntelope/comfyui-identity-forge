import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

/*
 * IdentityForge Vault frontend extension (Vault Load node).
 *
 * Adds, all degrading gracefully (every entry point is wrapped so the node still
 * works headless / on older frontends):
 *   - An inline thumbnail preview of the currently selected saved character.
 *   - A "🔄 Refresh" button that re-fetches the saved list without restarting
 *     ComfyUI, preserving the current selection when it still exists.
 *   - A "🗂 Manage Vault…" button opening a gallery modal to browse with
 *     thumbnails, pick (Use), rename, delete, and bulk-delete saved characters.
 *
 * Backend (registered in __init__.py):
 *   GET  /identity_forge/vault/characters        -> { characters: [{name, source_label, created, has_preview}] }
 *   GET  /identity_forge/vault/preview/{name}    -> preview.png
 *   POST /identity_forge/vault/delete  {names}   -> { characters: [...] }
 *   POST /identity_forge/vault/rename  {from,to} -> { name } | { error }
 */

const NODE = "IdentityForgeVaultLoad";
const NO_CHARACTERS = "(no characters saved)";
//: Shown when the vault API could not be reached at all. Distinct from
//: NO_CHARACTERS on purpose: "the server is not answering" and "nothing is saved
//: yet" are different situations that used to render identically, so a failed
//: fetch was indistinguishable from an empty vault.
const VAULT_UNAVAILABLE = "(vault unavailable — press Refresh)";
//: 2.6.0: mirrors _RANDOM in nodes/identity_forge_vault_load.py; last option
//: whenever the vault has entries, so Refresh must keep it.
const RANDOM_CHARACTER = "(random saved character)";
//: First widget this file adds; its presence is the re-entry guard in
//: `setupVaultLoad`. See js/identity_forge.js.
const REFRESH_LABEL = "🔄 Refresh";

function apiURL(route) {
  try {
    if (typeof api.apiURL === "function") return api.apiURL(route);
  } catch (e) { /* ignore */ }
  return route;
}

function previewURL(name, bust) {
  const q = bust ? `?t=${Date.now()}` : "";
  return apiURL(`/identity_forge/vault/preview/${encodeURIComponent(name)}${q}`);
}

/* Returns the character list, or NULL when the vault API could not be reached.
   The null is the point: returning [] on failure made a dead server render as an
   empty vault, so a user with saved characters was told they had none. */
async function fetchCharacters() {
  try {
    const resp = await api.fetchApi("/identity_forge/vault/characters");
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    return Array.isArray(data.characters) ? data.characters : [];
  } catch (e) {
    console.error("[IdentityForge] vault list failed:", e);
    return null;
  }
}

/* ComfyUI has carried a combo's option list on `options.values` throughout, but
   in some builds it is a FUNCTION rather than an array. Assigning straight over it
   works on the common build and breaks on those -- the Cosplayer file
   already routes through a helper for exactly this, and the vault was the odd one
   out. Assigning an array is correct in both cases; reading needs the call. */
function setComboValues(widget, values) {
  if (!widget.options) widget.options = {};
  widget.options.values = values;
}

function getCharacterWidget(node) {
  return (node.widgets || []).find((w) => w.name === "character");
}

function setSelection(node, name) {
  const w = getCharacterWidget(node);
  if (!w) return;
  w.value = name;
  if (typeof w.callback === "function") {
    try { w.callback(name, app.canvas, node); } catch (e) { /* ignore */ }
  }
  updatePreview(node);
  node.setDirtyCanvas(true, true);
}

function updatePreview(node) {
  const el = node.__vaultPreviewEl;
  if (!el) return;
  const w = getCharacterWidget(node);
  const name = w && w.value;
  if (!name || name === NO_CHARACTERS || name === RANDOM_CHARACTER) {
    el.style.display = "none";
    el.removeAttribute("src");
    return;
  }
  el.style.display = "";
  el.src = previewURL(name, true);
}

function applyCharacterList(node, characters) {
  const w = getCharacterWidget(node);
  if (!w) return;
  let list;
  if (characters === null) {
    list = [VAULT_UNAVAILABLE];
  } else {
    const names = characters.map((c) => (typeof c === "string" ? c : c.name));
    list = names.length ? [...names, RANDOM_CHARACTER] : [NO_CHARACTERS];
  }
  setComboValues(w, list);
  // 2.8.0: only a placeholder moves to the first entry. A saved name this vault does
  // not list (a workflow from elsewhere, or a failed fetch) stays put: the node then
  // passes the upstream through with a warning instead of recalling someone else.
  // 2.12.0: nor does a failed fetch move the random pick, which came back as the first entry.
  const placeholder = !w.value || [NO_CHARACTERS, VAULT_UNAVAILABLE].includes(w.value)
    || (w.value === RANDOM_CHARACTER && characters !== null);
  if (!list.includes(w.value) && placeholder) w.value = list[0];
  updatePreview(node);
  node.setDirtyCanvas(true, true);
}

async function refresh(node) {
  applyCharacterList(node, await fetchCharacters());
}

// --------------------------------------------------------------------------
// Manager modal
// --------------------------------------------------------------------------
function styleButton(b, accent) {
  Object.assign(b.style, {
    cursor: "pointer", border: "1px solid #555", borderRadius: "4px",
    padding: "4px 8px", fontSize: "12px", color: "#eee",
    background: accent || "#333",
  });
  return b;
}

function openManager(node) {
  const overlay = document.createElement("div");
  Object.assign(overlay.style, {
    position: "fixed", inset: "0", background: "rgba(0,0,0,0.6)",
    zIndex: "10000", display: "flex", alignItems: "center", justifyContent: "center",
  });
  const panel = document.createElement("div");
  Object.assign(panel.style, {
    background: "#222", color: "#eee", width: "min(900px, 92vw)",
    maxHeight: "85vh", borderRadius: "8px", display: "flex", flexDirection: "column",
    boxShadow: "0 10px 40px rgba(0,0,0,0.5)", font: "13px sans-serif",
  });

  const header = document.createElement("div");
  Object.assign(header.style, {
    display: "flex", alignItems: "center", gap: "8px", padding: "12px 16px",
    borderBottom: "1px solid #444",
  });
  const title = document.createElement("div");
  title.textContent = "🗂 Identity Forge — Vault";
  title.style.fontWeight = "bold";
  title.style.flex = "1";
  const bulkDelete = styleButton(document.createElement("button"), "#5a2222");
  bulkDelete.textContent = "🗑 Delete selected";
  const refreshBtn = styleButton(document.createElement("button"));
  refreshBtn.textContent = "🔄 Refresh";
  const closeBtn = styleButton(document.createElement("button"));
  closeBtn.textContent = "✕ Close";
  header.append(title, bulkDelete, refreshBtn, closeBtn);

  const grid = document.createElement("div");
  Object.assign(grid.style, {
    display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
    gap: "12px", padding: "16px", overflowY: "auto",
  });

  panel.append(header, grid);
  overlay.append(panel);
  document.body.append(overlay);

  const close = () => overlay.remove();
  overlay.addEventListener("click", (e) => { if (e.target === overlay) close(); });
  closeBtn.onclick = close;

  const selected = new Set();

  async function reload() {
    grid.replaceChildren();
    selected.clear();
    const characters = await fetchCharacters();
    applyCharacterList(node, characters);
    // 1.5.5: fetchCharacters() returns null on a failed/unreachable request
    // (applyCharacterList already handles that for the node's combo widget,
    // above). `characters.length` on null threw uncaught here, leaving the
    // modal empty with no message instead of reporting the failure.
    if (!characters || !characters.length) {
      const empty = document.createElement("div");
      empty.textContent = characters
        ? "No saved characters yet."
        : "Vault unavailable — press Refresh.";
      empty.style.opacity = "0.7";
      grid.append(empty);
      return;
    }
    for (const c of characters) grid.append(makeCard(c));
  }

  function makeCard(c) {
    const card = document.createElement("div");
    Object.assign(card.style, {
      border: "1px solid #444", borderRadius: "6px", padding: "8px",
      display: "flex", flexDirection: "column", gap: "6px", background: "#2a2a2a",
    });

    const top = document.createElement("label");
    Object.assign(top.style, { display: "flex", alignItems: "center", gap: "6px" });
    const check = document.createElement("input");
    check.type = "checkbox";
    check.onchange = () => check.checked ? selected.add(c.name) : selected.delete(c.name);
    const nm = document.createElement("span");
    nm.textContent = c.name;
    nm.style.fontWeight = "bold";
    nm.style.overflow = "hidden";
    nm.style.textOverflow = "ellipsis";
    nm.style.whiteSpace = "nowrap";
    top.append(check, nm);

    const thumb = document.createElement("div");
    Object.assign(thumb.style, {
      width: "100%", aspectRatio: "1 / 1", background: "#1a1a1a",
      borderRadius: "4px", overflow: "hidden", display: "flex",
      alignItems: "center", justifyContent: "center", fontSize: "11px", opacity: "0.8",
    });
    if (c.has_preview) {
      const img = document.createElement("img");
      img.src = previewURL(c.name, false);
      Object.assign(img.style, { width: "100%", height: "100%", objectFit: "cover" });
      img.onerror = () => { thumb.textContent = "no preview"; };
      thumb.append(img);
    } else {
      thumb.textContent = "no preview";
    }

    const meta = document.createElement("div");
    meta.style.fontSize = "11px";
    meta.style.opacity = "0.75";
    meta.textContent = [c.source_label, (c.created || "").replace("T", " ")]
      .filter(Boolean).join(" · ");

    const actions = document.createElement("div");
    Object.assign(actions.style, { display: "flex", gap: "6px" });
    const useBtn = styleButton(document.createElement("button"), "#234a23");
    useBtn.textContent = "Use";
    useBtn.style.flex = "1";
    useBtn.onclick = () => { setSelection(node, c.name); close(); };
    const renameBtn = styleButton(document.createElement("button"));
    renameBtn.textContent = "✏";
    renameBtn.title = "Rename";
    renameBtn.onclick = () => doRename(c.name);
    const delBtn = styleButton(document.createElement("button"), "#5a2222");
    delBtn.textContent = "🗑";
    delBtn.title = "Delete";
    delBtn.onclick = () => doDelete([c.name]);
    actions.append(useBtn, renameBtn, delBtn);

    card.append(top, thumb, meta, actions);
    return card;
  }

  async function doDelete(names) {
    if (!names.length) { alert("Select at least one character first."); return; }
    if (!confirm(`Delete ${names.length} character(s)? This cannot be undone.`)) return;
    try {
      // resp.ok was unchecked here while rename DID check it, so a 500 was
      // swallowed: the reload showed the character still present with no
      // explanation, which reads as "the delete button does nothing".
      const resp = await api.fetchApi("/identity_forge/vault/delete", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ names }),
      });
      if (!resp.ok) {
        let detail = `HTTP ${resp.status}`;
        try {
          const data = await resp.json();
          if (data && data.error) detail = data.error;
        } catch (parseError) { /* not JSON - keep the status */ }
        alert(`Delete failed: ${detail}`);
      } else {
        // Deleting the current pick hands the node the first remaining entry.
        const w = getCharacterWidget(node);
        if (w && names.includes(w.value)) w.value = "";
      }
    } catch (e) {
      console.error("[IdentityForge] delete failed:", e);
      alert("Delete failed — see console.");
    }
    await reload();
  }

  async function doRename(from) {
    const to = prompt(`Rename "${from}" to:`, from);
    if (!to || to === from) return;
    try {
      const resp = await api.fetchApi("/identity_forge/vault/rename", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ from, to }),
      });
      const data = await resp.json();
      if (!resp.ok) { alert(data.error || "Rename failed."); return; }
      // Renaming the current pick keeps it picked, under its new name.
      const w = getCharacterWidget(node);
      if (w && w.value === from && data.name) setSelection(node, data.name);
    } catch (e) {
      console.error("[IdentityForge] rename failed:", e);
      alert("Rename failed — see console.");
    }
    await reload();
  }

  bulkDelete.onclick = () => doDelete([...selected]);
  refreshBtn.onclick = reload;
  reload();
}

// --------------------------------------------------------------------------
// Node wiring
// --------------------------------------------------------------------------
function setupVaultLoad(node) {
  // Re-entry guard -- see ALL_RANDOM_LABEL in js/identity_forge.js. Without it a
  // second call adds a second Refresh/Manage pair AND a second DOM preview widget,
  // which is the one that leaves a visibly broken node.
  if ((node.widgets || []).some((w) => w.name === REFRESH_LABEL)) return;
  const refreshW = node.addWidget("button", REFRESH_LABEL, null, () => refresh(node), { serialize: false });
  const manageW = node.addWidget("button", "🗂 Manage Vault…", null, () => {
    try { openManager(node); } catch (err) { console.error("[IdentityForge] manager failed:", err); }
  }, { serialize: false });

  // Inline preview of the current selection (best-effort DOM widget).
  try {
    const img = document.createElement("img");
    Object.assign(img.style, {
      width: "100%", objectFit: "contain", borderRadius: "4px", display: "none",
    });
    img.onerror = () => { img.style.display = "none"; };
    node.__vaultPreviewEl = img;
    node.addDOMWidget("vault_preview", "img", img, { serialize: false });
  } catch (e) {
    // Older frontend without addDOMWidget — preview simply isn't shown.
  }

  const charW = getCharacterWidget(node);
  if (charW) {
    const prev = charW.callback;
    charW.callback = function (value) {
      const r = typeof prev === "function" ? prev.apply(this, arguments) : undefined;
      updatePreview(node);
      return r;
    };
  }

  // Refresh once on creation so a freshly-loaded graph reflects the live vault.
  refresh(node).catch(() => { /* ignore */ });
}

app.registerExtension({
  name: "identity_forge.vault",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE) return;
    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated ? onNodeCreated.apply(this, arguments) : undefined;
      try {
        setupVaultLoad(this);
      } catch (err) {
        console.error("[IdentityForge] vault load setup failed:", err);
      }
      return result;
    };
  },
});
