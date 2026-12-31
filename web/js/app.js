// SPDX-License-Identifier: MPL-2.0
// FM-1 8-Bit Pocket — Multi-Game Persistent Flash Cartridge + Live Preview + 1-Click WebMIDI OTA & V15 Rollback

import {
  CART_MAX_GAMES,
  CART_MAX_PAYLOAD,
  sanitizeTitle,
  calcCartBytes,
  requestMidiAccess,
  detectFm1Device,
  inspectFwscPackage,
  syncCartridgeToFm1,
  readRomFromFm1,
  clearCartridgeOnFm1,
  flashFwscOverMidi
} from "./cartpack.js?v=30";
import { isZipBytes, extractZipEntries } from "./zip.js?v=30";
import { crc32 } from "./fm1ota.js";
import { WEB_I18N } from "./i18n.js?v=43";
import { FM1Showcase3D } from "./showcase3d.js?v=30";
import { initOceanStage } from "./ocean_stage.js?v=30";

const $ = (id) => document.getElementById(id);
const MAPPER_NAMES = { 0: "NROM", 2: "UxROM", 3: "CNROM" };
const ONLINE_FW_URL = "./firmware/fm1-nes-multi.fwsc";
const ONLINE_META_URL = "./firmware/latest.json";

/* ---- Trilingual i18n (synced with manual.html via fm1_manual_lang) ---- */
let curLang = "zh";
let onlineMeta = null;
let showcase = null;
let stageMode = "3d"; // "3d" | "emu"
let scAudioOn = false;
let scRecording = false;

function T(key, ...args) {
  const dict = WEB_I18N[curLang] || WEB_I18N.zh;
  const val = dict[key] ?? WEB_I18N.zh[key] ?? key;
  return typeof val === "function" ? val(...args) : val;
}

function applyLang(lang) {
  if (!WEB_I18N[lang]) lang = "zh";
  curLang = lang;
  document.documentElement.lang = lang === "zh" ? "zh-Hant" : lang;
  document.title = T("page_title");
  try { localStorage.setItem("fm1_manual_lang", lang); } catch (_) {}

  document.querySelectorAll(".lang-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.lang === lang);
  });

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    const dict = WEB_I18N[curLang] || WEB_I18N.zh;
    if (dict[key] !== undefined && typeof dict[key] === "string") {
      el.innerHTML = dict[key];
    }
  });

  const mLink = $("manualLink");
  if (mLink) mLink.href = `manual.html?lang=${curLang}`;

  if (onlineMeta && onlineMeta.productId) {
    $("fwOnlineDesc").textContent = T("fw_nes_ver", onlineMeta.productId, onlineMeta.commit || "latest");
  }

  // Update dynamic labels
  const isJamTab = $("tabJamGuide").classList.contains("active");
  $("kbTip").textContent = isJamTab ? T("kb_tip_jam") : T("kb_tip_pad");

  if (stageMode === "3d") {
    $("screenModeLabel").textContent = T("screen_3d");
    $("btnStageToggle").textContent = T("btn_to_emu");
    $("btnScSound").textContent = scAudioOn ? T("sc_sound_off") : T("sc_sound_on");
  } else if (state.playingId) {
    const g = state.games.find((x) => x.id === state.playingId);
    if (g) $("screenModeLabel").textContent = T("screen_playing", g.title);
    $("btnEmuToggle").textContent = emu.running ? T("btn_pause") : T("btn_resume");
    $("btnStageToggle").textContent = T("btn_to_3d");
  } else {
    $("screenModeLabel").textContent = T("screen_preview");
    $("btnEmuToggle").textContent = T("btn_play");
    $("btnStageToggle").textContent = T("btn_to_3d");
  }
  if (showcase) showcase.setLang(lang);

  if (!state.hasCustomSyncMsg) setSyncMsg(T("sync_msg_default"));
  if (!state.hasCustomFwMsg) setFwMsg("");

  renderCartList();
  updateDeviceUi();
}

/* ---- Lightweight IndexedDB ROM Cache (instant reload of previously synced FM-1 games!) ---- */
function openRomDb() {
  return new Promise((resolve) => {
    if (!window.indexedDB) return resolve(null);
    const req = indexedDB.open("fm1_nes_rom_cache", 1);
    req.onupgradeneeded = () => {
      if (!req.result.objectStoreNames.contains("roms")) req.result.createObjectStore("roms");
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => resolve(null);
  });
}
async function cachePutRom(key, bytes) {
  try {
    const db = await openRomDb();
    if (!db) return;
    await new Promise((res) => {
      const tx = db.transaction("roms", "readwrite");
      tx.objectStore("roms").put(bytes, key);
      tx.oncomplete = tx.onerror = () => res();
    });
    db.close();
  } catch (_) {}
}
async function cacheGetRom(key) {
  try {
    const db = await openRomDb();
    if (!db) return null;
    const val = await new Promise((res) => {
      const tx = db.transaction("roms", "readonly");
      const r = tx.objectStore("roms").get(key);
      r.onsuccess = () => res(r.result ? new Uint8Array(r.result) : null);
      r.onerror = () => res(null);
    });
    db.close();
    return val;
  } catch (_) { return null; }
}

const state = {
  games: [],           // { id, title, fileName, bytes|null, mapper, mapperName, size, crc32, onDevice, deviceOffset }
  nextId: 1,
  playingId: null,
  midiAccess: null,
  device: null,
  cartDirty: false,
  busy: false,
  crop240: true,
  hasCustomSyncMsg: false,
  hasCustomFwMsg: false
};

const emu = new window.Fm1NesPreview($("nesCanvas"), (fpsText) => {
  $("emuFpsLabel").textContent = fpsText;
});

function padCode(name) {
  const C = window.jsnes && window.jsnes.Controller;
  if (!C) return 0;
  const map = {
    A: C.BUTTON_A, B: C.BUTTON_B, SELECT: C.BUTTON_SELECT, START: C.BUTTON_START,
    UP: C.BUTTON_UP, DOWN: C.BUTTON_DOWN, LEFT: C.BUTTON_LEFT, RIGHT: C.BUTTON_RIGHT
  };
  return map[name] ?? 0;
}

/* ---- Interactive 27-Key FM-1 Piano Visualizer ---- */
const NOTE_NAMES = ["F", "F#", "G", "G#", "A", "A#", "B", "C", "C#", "D", "D#", "E"];
const PAD_KEYS = {
  0:  { pad: "LEFT",   label: "◀",   cls: "key-dpad" },
  2:  { pad: "DOWN",   label: "▼",   cls: "key-dpad" },
  3:  { pad: "UP",     label: "▲",   cls: "key-dpad" },
  4:  { pad: "RIGHT",  label: "▶",   cls: "key-dpad" },
  5:  { pad: "SELECT", label: "SEL", cls: "key-sys"  },
  8:  { pad: "START",  label: "STA", cls: "key-sys"  },
  24: { pad: "B",      label: "B",   cls: "key-ab"   },
  26: { pad: "A",      label: "A",   cls: "key-ab"   }
};

function buildPiano() {
  const wrap = $("fm1Piano");
  wrap.innerHTML = "";
  const whiteRow = document.createElement("div");
  whiteRow.className = "piano-whites";
  const blackRow = document.createElement("div");
  blackRow.className = "piano-blacks";

  let whiteIdx = 0;
  for (let i = 0; i < 27; i++) {
    const note = NOTE_NAMES[i % 12];
    const isBlack = note.includes("#");
    const padInfo = PAD_KEYS[i];
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = isBlack ? "pkey pkey-black" : "pkey pkey-white";
    if (padInfo) btn.classList.add("pkey-mapped", padInfo.cls);
    btn.dataset.keyIdx = String(i);
    btn.innerHTML = padInfo
      ? `<span class="pk-badge">${padInfo.label}</span>`
      : `<span class="pk-note">${note}</span>`;

    if (padInfo) {
      const press = (e) => {
        e.preventDefault();
        btn.classList.add("active");
        emu.setButton(padCode(padInfo.pad), true);
      };
      const release = (e) => {
        e.preventDefault();
        btn.classList.remove("active");
        emu.setButton(padCode(padInfo.pad), false);
      };
      btn.addEventListener("pointerdown", press);
      btn.addEventListener("pointerup", release);
      btn.addEventListener("pointerleave", release);
      btn.addEventListener("pointercancel", release);
    }

    if (isBlack) {
      btn.style.left = `calc(${(whiteIdx / 16) * 100}% - 2.6%)`;
      blackRow.appendChild(btn);
    } else {
      whiteRow.appendChild(btn);
      whiteIdx++;
    }
  }
  wrap.appendChild(whiteRow);
  wrap.appendChild(blackRow);
}

/* ---- Unified Pad Input State (Syncs Keyboard, Slide D-Pad, Touch Buttons & Visual LEDs!) ---- */
const PAD_NAMES = ["UP", "DOWN", "LEFT", "RIGHT", "A", "B", "START", "SELECT"];
const padSources = Object.fromEntries(PAD_NAMES.map((p) => [p, new Set()]));
const PAD_TO_PIANO_IDX = { LEFT: 0, DOWN: 2, UP: 3, RIGHT: 4, SELECT: 5, START: 8, B: 24, A: 26 };

function setPadSource(padName, sourceId, isDown) {
  const set = padSources[padName];
  if (!set) return;
  const prev = set.size > 0;
  if (isDown) set.add(sourceId);
  else set.delete(sourceId);
  const next = set.size > 0;
  if (prev !== next) {
    emu.setButton(padCode(padName), next);
  }
  const el = document.querySelector(`#touchPad [data-pad="${padName}"]`);
  if (el) el.classList.toggle("pressed", next);
  const pIdx = PAD_TO_PIANO_IDX[padName];
  if (pIdx !== undefined) {
    const pKey = document.querySelector(`#fm1Piano [data-key-idx="${pIdx}"]`);
    if (pKey) pKey.classList.toggle("active", next);
  }
}

/* ---- Keyboard Play Bindings (Ergonomic two-hand layouts: WASD + J/K, or Arrows + Z/X) ---- */
const KB_MAP = {
  ArrowLeft: "LEFT", KeyA: "LEFT",
  ArrowRight: "RIGHT", KeyD: "RIGHT",
  ArrowUp: "UP", KeyW: "UP",
  ArrowDown: "DOWN", KeyS: "DOWN",
  KeyJ: "B", KeyZ: "B",
  KeyK: "A", KeyX: "A", Space: "A",
  Enter: "START",
  ShiftRight: "SELECT", ShiftLeft: "SELECT", Tab: "SELECT"
};

window.addEventListener("keydown", (e) => {
  if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
  const pad = KB_MAP[e.code];
  if (!pad || stageMode !== "emu") return;
  e.preventDefault();
  setPadSource(pad, `kb:${e.code}`, true);
});

window.addEventListener("keyup", (e) => {
  const pad = KB_MAP[e.code];
  if (!pad) return;
  setPadSource(pad, `kb:${e.code}`, false);
});

window.addEventListener("blur", () => {
  PAD_NAMES.forEach((p) => {
    const toClear = Array.from(padSources[p]).filter((s) => s.startsWith("kb:"));
    toClear.forEach((s) => setPadSource(p, s, false));
  });
});

/* ---- Cartridge Playlist Management ---- */
function setSyncMsg(msg, kind = "", isCustom = false) {
  state.hasCustomSyncMsg = isCustom;
  const el = $("syncMsg");
  el.textContent = msg;
  el.className = "dock-msg" + (kind ? ` msg-${kind}` : "");
}

function setFwMsg(msg, kind = "", isCustom = false) {
  state.hasCustomFwMsg = isCustom;
  const el = $("fwMsg");
  el.textContent = msg;
  el.className = "dock-msg" + (kind ? ` msg-${kind}` : "") + (msg ? "" : " hidden");
}

function renderCartList() {
  const listEl = $("gameList");
  const devCart = state.device && state.device.isNesMulti ? state.device.cart : null;
  const legacyDeviceOnly = devCart && devCart.count > 0 && (!devCart.entries || devCart.entries.length === 0) && state.games.length === 0;

  const usedBytes = legacyDeviceOnly
    ? devCart.usedBytes
    : (state.games.length ? calcCartBytes(state.games) : 0);
  const displayCount = legacyDeviceOnly ? devCart.count : state.games.length;
  const pct = Math.min(100, (usedBytes / CART_MAX_PAYLOAD) * 100);
  const usedKb = (usedBytes / 1024).toFixed(1);
  const maxKb = Math.floor(CART_MAX_PAYLOAD / 1024);
  const freeKb = Math.max(0, Math.floor((CART_MAX_PAYLOAD - usedBytes) / 1024));

  $("capLabel").textContent = T("cap_label", usedKb, maxKb, displayCount);
  $("capHint").textContent = freeKb >= 40
    ? T("cap_more", Math.floor(freeKb / 32))
    : (freeKb > 0 ? T("cap_rem", freeKb) : T("cap_full"));
  $("capFill").style.width = `${pct.toFixed(1)}%`;
  $("capFill").classList.toggle("cap-warn", pct > 85);

  const canClearDevice = devCart && devCart.count > 0 && state.games.length === 0 && state.cartDirty;
  const syncBtn = $("btnSyncCart");
  if (canClearDevice) {
    syncBtn.textContent = T("btn_sync_clear");
    syncBtn.disabled = state.busy;
  } else if (state.cartDirty && devCart) {
    syncBtn.textContent = T("btn_sync_apply", state.games.length);
    syncBtn.disabled = state.busy || state.games.length === 0 || usedBytes > CART_MAX_PAYLOAD;
  } else {
    syncBtn.textContent = T("btn_sync_default");
    syncBtn.disabled = state.busy || state.games.length === 0 || usedBytes > CART_MAX_PAYLOAD;
  }

  if (state.games.length === 0) {
    if (legacyDeviceOnly) {
      listEl.innerHTML = `
        <div class="empty-cart">
          <div>${T("legacy_title", devCart.count, usedKb)}</div>
          <div class="empty-sub">${T("legacy_sub")}</div>
        </div>`;
    } else {
      listEl.innerHTML = `
        <div class="empty-cart" id="emptyCartDrop">
          <div class="empty-fruits" aria-hidden="true">
            <svg class="fruit-svg" width="26" height="26" viewBox="0 0 32 32">
              <circle cx="16" cy="16" r="13" fill="#e86430" stroke="#17181a" stroke-width="2.4"/>
              <circle cx="16" cy="16" r="9.5" fill="#fce1a1"/>
              <path d="M16 6.5 V25.5 M6.5 16 H25.5 M9.3 9.3 L22.7 22.7 M22.7 9.3 L9.3 22.7" stroke="#e86430" stroke-width="2"/>
            </svg>
            <svg class="fruit-svg" width="58" height="52" viewBox="0 0 64 56">
              <path d="M24 11 C21 4, 28 3, 32 9 C36 3, 43 4, 40 11 Z" fill="#479263" stroke="#17181a" stroke-width="2.6" stroke-linejoin="round"/>
              <rect x="6" y="9" width="52" height="36" rx="9" fill="#e86430" stroke="#17181a" stroke-width="2.8"/>
              <path d="M14 14 H50" stroke="#f5a280" stroke-width="3" stroke-linecap="round"/>
              <rect x="15" y="17" width="34" height="21" rx="5" fill="#64a3cc" stroke="#17181a" stroke-width="2.4"/>
              <path d="M16 32 H48 V36.5 H16 Z" fill="#34679e"/>
              <ellipse cx="30" cy="25" rx="7" ry="4" fill="#f1b84d" stroke="#17181a" stroke-width="1.8"/>
              <circle cx="30" cy="25" r="1.5" fill="#fbfaf2"/>
              <circle cx="42" cy="22" r="2" fill="#fce1a1"/>
              <rect x="16" y="45" width="32" height="8" rx="3.5" fill="#f1b84d" stroke="#17181a" stroke-width="2.6"/>
              <line x1="23" y1="46.5" x2="23" y2="51.5" stroke="#c78b22" stroke-width="2"/>
              <line x1="32" y1="46.5" x2="32" y2="51.5" stroke="#c78b22" stroke-width="2"/>
              <line x1="41" y1="46.5" x2="41" y2="51.5" stroke="#c78b22" stroke-width="2"/>
            </svg>
            <svg class="fruit-svg" width="26" height="26" viewBox="0 0 32 32">
              <path d="M16 3 L19.5 11 L28 12 L21.5 18 L23.5 27 L16 22.5 L8.5 27 L10.5 18 L4 12 L12.5 11 Z" fill="#f1b84d" stroke="#17181a" stroke-width="2.3" stroke-linejoin="round"/>
              <circle cx="16" cy="16.5" r="4" fill="#fce1a1"/>
            </svg>
          </div>
          <div>${T("empty_title")}</div>
          <div class="empty-sub">${T("empty_sub")}</div>
        </div>`;
      const ec = $("emptyCartDrop");
      if (ec) ec.addEventListener("click", () => $("fileInput").click());
    }
    return;
  }

  const cartColors = [
    { body: "#f1b84d", leaf: "#479263", dot: "#64a3cc" },
    { body: "#479263", leaf: "#f1b84d", dot: "#e86430" },
    { body: "#e86430", leaf: "#479263", dot: "#f1b84d" },
    { body: "#64a3cc", leaf: "#f1b84d", dot: "#e86430" }
  ];

  listEl.innerHTML = "";
  state.games.forEach((g, idx) => {
    const row = document.createElement("div");
    row.className = "game-row" + (g.id === state.playingId ? " is-playing" : "");

    const cc = cartColors[idx % cartColors.length];
    const cartIcon = document.createElement("span");
    cartIcon.innerHTML = `<svg class="fruit-svg" width="28" height="26" viewBox="0 0 32 30" aria-hidden="true">
      <path d="M16 4 C19 1, 22 3, 19 6 Z" fill="${cc.leaf}" stroke="#17181a" stroke-width="1.8"/>
      <rect x="3" y="5" width="26" height="19" rx="5" fill="${cc.body}" stroke="#17181a" stroke-width="2.2"/>
      <rect x="8" y="24" width="16" height="4" rx="2" fill="#f1b84d" stroke="#17181a" stroke-width="2"/>
      <rect x="8" y="9" width="16" height="11" rx="2.5" fill="#fbfaf2" stroke="#17181a" stroke-width="1.8"/>
      <circle cx="16" cy="14.5" r="3" fill="${cc.dot}"/>
    </svg>`;

    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.className = "game-title-input";
    titleInput.value = g.title;
    titleInput.maxLength = 18;
    titleInput.title = T("title_input_tip");
    titleInput.addEventListener("change", () => {
      g.title = sanitizeTitle(titleInput.value);
      titleInput.value = g.title;
      state.cartDirty = true;
      renderCartList();
    });

    const tag = document.createElement("span");
    tag.className = "game-tag" + (g.onDevice ? " game-tag-dev" : "");
    tag.textContent = `${g.onDevice ? "📟 " : ""}${Math.ceil(g.size / 1024)}K · ${g.mapperName}`;

    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "icon-btn icon-play";
    playBtn.title = g.bytes ? T("tip_play_local") : T("tip_play_dev");
    playBtn.textContent = g.id === state.playingId ? "🔊" : "▶";
    playBtn.addEventListener("click", () => previewGame(g.id));

    const upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "icon-btn";
    upBtn.title = T("tip_up");
    upBtn.textContent = "↑";
    upBtn.disabled = idx === 0;
    upBtn.addEventListener("click", () => {
      if (idx === 0) return;
      [state.games[idx - 1], state.games[idx]] = [state.games[idx], state.games[idx - 1]];
      state.cartDirty = true;
      renderCartList();
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "icon-btn icon-del";
    delBtn.title = T("tip_del");
    delBtn.textContent = "✕";
    delBtn.addEventListener("click", () => {
      state.games = state.games.filter((x) => x.id !== g.id);
      state.cartDirty = true;
      if (state.playingId === g.id) {
        emu.stop();
        state.playingId = null;
        $("canvasOverlay").classList.remove("hidden");
        $("btnEmuToggle").disabled = true;
        $("btnEmuReset").disabled = true;
        $("btnEmuToggle").textContent = T("btn_play");
        $("screenModeLabel").textContent = T("screen_preview");
      }
      renderCartList();
      if (g.onDevice) {
        setSyncMsg(T("sync_msg_removed", g.title), "", true);
      }
    });

    row.append(cartIcon, titleInput, tag, playBtn, upBtn, delBtn);
    listEl.appendChild(row);
  });
}

async function ensureGameBytes(g) {
  if (g.bytes) return g.bytes;
  if (g.crc32) {
    const cached = await cacheGetRom(`${g.crc32}_${g.size}`);
    if (cached && cached.length === g.size) {
      g.bytes = cached;
      return cached;
    }
  }
  if (!g.onDevice || !g.deviceOffset) {
    throw new Error(T("err_no_bytes", g.title));
  }
  const access = state.midiAccess || await ensureMidi(false);
  if (!access) throw new Error(T("err_connect_first"));
  setSyncMsg(T("sync_msg_reading", g.title, Math.ceil(g.size / 1024)), "", true);
  const bytes = await readRomFromFm1(access, g.deviceOffset, g.size, (pct) => {
    setSyncMsg(T("sync_msg_reading_pct", g.title, pct), "", true);
  });
  g.bytes = bytes;
  if (g.crc32) await cachePutRom(`${g.crc32}_${g.size}`, bytes);
  return bytes;
}

async function previewGame(gameId) {
  const g = state.games.find((x) => x.id === gameId);
  if (!g) return;
  try {
    const bytes = await ensureGameBytes(g);
    setStageMode("emu");
    emu.loadRom(bytes);
    emu.setVolume(Number($("volumeSlider").value) / 100);
    emu.start();
    state.playingId = g.id;
    $("canvasOverlay").classList.add("hidden");
    $("btnEmuToggle").disabled = false;
    $("btnEmuReset").disabled = false;
    $("btnEmuToggle").textContent = T("btn_pause");
    $("screenModeLabel").textContent = T("screen_playing", g.title);
    renderCartList();
  } catch (err) {
    setSyncMsg(T("err_preview_fail", err.message), "err", true);
  }
}

function addRomBytes(rawBytes, fileName) {
  const v = window.FM1Ines.validateForFm1(rawBytes);
  let bytes = rawBytes;
  let info = v;
  let autoFixed = false;

  if (!v.fm1Compatible && v.canCleanHeader) {
    bytes = window.FM1Ines.cleanLegacyHeader(rawBytes);
    info = window.FM1Ines.validateForFm1(bytes);
    autoFixed = true;
  }

  if (!info.fm1Compatible) {
    const firstFail = info.checks.find((c) => c.status === "fail");
    setSyncMsg(T("err_cant_add", fileName, firstFail ? firstFail.text : T("err_unsupported")), "err", true);
    return false;
  }

  if (state.games.length >= CART_MAX_GAMES) {
    setSyncMsg(T("err_max_games", CART_MAX_GAMES), "err", true);
    return false;
  }

  const romCrc = crc32(bytes);
  const candidate = {
    id: state.nextId++,
    title: sanitizeTitle(fileName),
    fileName,
    bytes,
    mapper: info.mapper,
    mapperName: info.mapperName,
    size: bytes.length,
    crc32: romCrc,
    onDevice: false,
    deviceOffset: 0
  };

  const nextTotal = calcCartBytes([...state.games, candidate]);
  if (nextTotal > CART_MAX_PAYLOAD) {
    setSyncMsg(T("err_no_space", fileName, (bytes.length / 1024).toFixed(0)), "err", true);
    return false;
  }

  state.games.push(candidate);
  state.cartDirty = true;
  cachePutRom(`${romCrc}_${bytes.length}`, bytes);
  renderCartList();
  previewGame(candidate.id);
  setSyncMsg(
    autoFixed
      ? T("ok_added_fix", candidate.title)
      : T("ok_added", candidate.title, (bytes.length / 1024).toFixed(0), info.mapperName),
    "ok",
    true
  );
  return true;
}

async function handleFiles(fileList) {
  const files = Array.from(fileList || []);
  let pendingFw = null;

  for (const f of files) {
    const buf = new Uint8Array(await f.arrayBuffer());
    const lower = f.name.toLowerCase();

    if (lower.endsWith(".fwsc")) {
      pendingFw = { bytes: buf, name: f.name, sourceZip: null };
      continue;
    }

    if (lower.endsWith(".zip") || isZipBytes(buf)) {
      try {
        const entries = await extractZipEntries(buf, (base) => {
          const b = base.toLowerCase();
          return b.endsWith(".nes") || b.endsWith(".fwsc");
        });
        const nesEntries = entries.filter((e) => e.baseName.toLowerCase().endsWith(".nes"));
        const fwEntries = entries.filter((e) => e.baseName.toLowerCase().endsWith(".fwsc"));

        if (nesEntries.length > 0) {
          let added = 0;
          for (const e of nesEntries) {
            if (addRomBytes(e.bytes, e.baseName)) added++;
          }
          if (added > 1) {
            setSyncMsg(T("ok_zip_multi", f.name, added), "ok", true);
          }
        } else if (fwEntries.length > 0) {
          pendingFw = { bytes: fwEntries[0].bytes, name: fwEntries[0].baseName, sourceZip: f.name };
        } else {
          setSyncMsg(T("err_zip_empty", f.name), "err", true);
        }
      } catch (err) {
        setSyncMsg(T("err_zip_fail", f.name, err.message), "err", true);
      }
      continue;
    }

    addRomBytes(buf, f.name);
  }

  if (pendingFw) {
    const fromTxt = pendingFw.sourceZip ? T("fw_from_zip", pendingFw.sourceZip) : "";
    setFwMsg(T("fw_detected", pendingFw.name, fromTxt), "ok", true);
    if (window.confirm(T("fw_confirm_drop", pendingFw.name, fromTxt))) {
      await runFirmwareBytes(pendingFw.bytes, pendingFw.name, T("fw_lbl_drop"), { mode: "drop" });
    }
  }
}

async function loadDeviceGamesIntoPlaylist(cart, force = false) {
  if (!cart || !cart.entries || cart.entries.length === 0) {
    renderCartList();
    return;
  }
  if (!force && state.games.length > 0 && state.cartDirty) {
    renderCartList();
    return;
  }
  const loaded = [];
  for (const e of cart.entries) {
    const cached = e.crc32 ? await cacheGetRom(`${e.crc32}_${e.size}`) : null;
    loaded.push({
      id: state.nextId++,
      title: e.title,
      fileName: `${e.title}.nes`,
      bytes: (cached && cached.length === e.size) ? cached : null,
      mapper: e.mapper,
      mapperName: MAPPER_NAMES[e.mapper] || `M${e.mapper}`,
      size: e.size,
      crc32: e.crc32 || 0,
      onDevice: true,
      deviceOffset: e.offset || 0
    });
  }
  state.games = loaded;
  state.cartDirty = false;
  renderCartList();
  setSyncMsg(T("sync_msg_loaded", loaded.length), "ok", true);
}

/* ---- WebMIDI Connection, Cartridge Sync, and Firmware / V15 Rollback ---- */
function updateDeviceUi() {
  const btn = $("btnMidiConnect");
  const lbl = $("btnMidiLabel") || btn;
  const line = $("deviceStatusLine");
  renderCartList();

  if (!navigator.requestMIDIAccess) {
    lbl.textContent = T("btn_need_chrome");
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_no_midi");
    return;
  }

  if (!state.device) {
    lbl.textContent = T("btn_connect_idle");
    btn.className = "px-btn b-mint";
    line.textContent = T("dev_idle");
    return;
  }

  const d = state.device;
  if (d.isNesMulti) {
    lbl.textContent = T("badge_online", d.id);
    btn.className = "px-btn b-mint";
    line.textContent = T("dev_connected_multi", d.id);
  } else if (d.isOpen) {
    lbl.textContent = T("badge_open", d.id);
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_connected_open", d.id);
  } else if (d.isMvaveLoader) {
    lbl.textContent = T("badge_loader", d.id);
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_connected_mvave_loader", d.id);
  } else if (d.isStock) {
    lbl.textContent = T("badge_stock", d.id);
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_connected_stock", d.id);
  } else if (d.isLoader) {
    lbl.textContent = T("badge_loader", d.id);
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_connected_loader", d.id);
  } else if (d.isFeluccaBase) {
    lbl.textContent = T("badge_online", d.id);
    btn.className = "px-btn b-mint";
    line.textContent = T("dev_connected_felucca", d.id);
  } else {
    lbl.textContent = T("badge_warn", d.id);
    btn.className = "px-btn b-yellow";
    line.textContent = T("dev_connected_unknown", d.id);
  }
}

async function ensureMidi(silent = false, forceLoadCart = false) {
  try {
    state.midiAccess = await requestMidiAccess();
    const found = await detectFm1Device(state.midiAccess);
    state.device = found.device;
    if (state.device && state.device.isNesMulti && state.device.cart) {
      await loadDeviceGamesIntoPlaylist(state.device.cart, forceLoadCart);
    }
    updateDeviceUi();
    if (!state.device && !silent) {
      const msg = found.ports.length
        ? T("err_not_found_ports", found.ports.join(", "))
        : T("err_not_found_zero");
      setSyncMsg(msg, "err", true);
      $("deviceStatusLine").textContent = msg;
    }
    return state.midiAccess;
  } catch (err) {
    if (!silent) setSyncMsg(T("err_midi_fail", err.message), "err", true);
    return null;
  }
}

async function onSyncCart() {
  if (state.busy) return;
  const devCart = state.device && state.device.isNesMulti ? state.device.cart : null;
  const isClearAll = state.games.length === 0 && devCart && devCart.count > 0;
  if (state.games.length === 0 && !isClearAll) return;

  const access = state.midiAccess || await ensureMidi(false);
  if (!access) return;

  state.busy = true;
  renderCartList();
  $("syncProgressWrap").classList.remove("hidden");
  $("syncProgressBar").style.width = "4%";

  try {
    if (isClearAll) {
      setSyncMsg(T("sync_msg_clearing"), "", true);
      await clearCartridgeOnFm1(access);
      $("syncProgressBar").style.width = "100%";
      state.cartDirty = false;
      setSyncMsg(T("sync_msg_cleared"), "ok", true);
    } else {
      for (let i = 0; i < state.games.length; i++) {
        const g = state.games[i];
        if (!g.bytes) {
          setSyncMsg(T("sync_msg_pulling", g.title, i + 1, state.games.length), "", true);
          await ensureGameBytes(g);
        }
      }
      setSyncMsg(T("sync_msg_writing"), "", true);
      const res = await syncCartridgeToFm1(access, state.games, (pct) => {
        $("syncProgressBar").style.width = `${pct}%`;
        setSyncMsg(T("sync_msg_writing_pct", pct), "", true);
      });
      for (const g of state.games) {
        if (g.bytes) {
          g.crc32 = crc32(g.bytes);
          await cachePutRom(`${g.crc32}_${g.bytes.length}`, g.bytes);
        }
      }
      $("syncProgressBar").style.width = "100%";
      state.cartDirty = false;
      setSyncMsg(T("sync_msg_done", res.count, (res.payloadLen / 1024).toFixed(1)), "ok", true);
    }

    const refreshed = await detectFm1Device(access);
    if (refreshed.device) {
      state.device = refreshed.device;
      if (state.device.isNesMulti && state.device.cart) {
        await loadDeviceGamesIntoPlaylist(state.device.cart, true);
      }
      updateDeviceUi();
    }
  } catch (err) {
    setSyncMsg(`❌ ${err.message}`, "err", true);
  } finally {
    state.busy = false;
    renderCartList();
  }
}

function setFwButtonsDisabled(disabled) {
  $("btnFlashOnline").disabled = disabled;
  $("btnFlashMulti").disabled = disabled;
  $("btnFlashV15").disabled = disabled;
}

function formatFlashError(err) {
  switch (err && err.code) {
    case "not_fm1": return T("guard_block_not_fm1", err.detail);
    case "corrupt_ufw":
    case "missing_parts": return T("guard_block_corrupt", err.message);
    case "modified_stock": return T("guard_block_modified_stock", err.detail);
    case "sha_mismatch": return T("guard_block_sha");
    case "open": return T("guard_block_open", err.detail);
    case "foreign": return T("guard_block_mvave_loader", err.detail);
    case "lost": return T("err_ota_lost");
    case "stopped": return T("err_ota_stopped");
    case "noloader": return T("err_ota_noloader");
    case "noreturn": return T("err_ota_noreturn");
    case "mismatch": return T("err_ota_mismatch", err.detail);
    default: return T("fw_interrupted", err ? err.message : String(err));
  }
}

async function runFirmwareBytes(bytes, displayName, label, opts = {}) {
  if (!bytes || state.busy) return;
  const mode = opts.mode || "any"; // "online" | "multi" | "v15" | "drop"

  // ---- STAGE 0: Strict Pre-Flight Package Verification (0 bytes sent to FM-1!) ----
  let pkg;
  try {
    pkg = await inspectFwscPackage(bytes, { expectedSha256: opts.expectedSha256 });
  } catch (err) {
    setFwMsg(formatFlashError(err), "err", true);
    return;
  }

  // Package-side safety locks per button
  if (mode === "online") {
    if (!pkg.isOurMulti || !pkg.hasFeluccaLoader) {
      setFwMsg(T("guard_block_online_invalid"), "err", true);
      return;
    }
  } else if (mode === "multi") {
    if (pkg.isStockId) {
      setFwMsg(T("guard_block_wrong_multi", pkg.product), "err", true);
      return;
    }
    if (!pkg.hasFeluccaLoader) {
      setFwMsg(T("guard_block_no_felucca_multi", pkg.product), "err", true);
      return;
    }
    if (!pkg.isOurMulti && !window.confirm(T("guard_confirm_non_multi_local", pkg.product))) {
      return;
    }
  } else if (mode === "v15") {
    if (pkg.stockVerified) {
      if (!window.confirm(T("guard_confirm_v15_verified", pkg.product))) return;
    } else if (pkg.hasFeluccaLoader) {
      if (!window.confirm(T("guard_confirm_v15_other_felucca", pkg.product))) return;
    } else {
      if (!window.confirm(T("guard_confirm_v15_unverified", pkg.product))) return;
    }
  } else if (mode === "drop") {
    if (!pkg.stockVerified && !pkg.hasFeluccaLoader) {
      if (!window.confirm(T("guard_confirm_v15_unverified", pkg.product))) return;
    }
  }

  // ---- STAGE 1: Device-side Pre-Flight Check (Non-Felucca / M-VAVE Open / Foreign Loader) ----
  const access = await ensureMidi(false);
  if (!access) return;

  const dev = state.device;
  if (dev) {
    if (dev.isOpen && !pkg.isStockId) {
      setFwMsg(T("guard_block_open", dev.id), "err", true);
      return;
    }
    if (dev.isMvaveLoader && !pkg.isStockId) {
      setFwMsg(T("guard_block_mvave_loader", dev.id), "err", true);
      return;
    }
    const isRecognizedSafeHost = dev.isNesMulti || dev.isStock || dev.isFeluccaBase || dev.isLoader || (dev.isOpen && pkg.isStockId);
    if (!isRecognizedSafeHost) {
      if (!window.confirm(T("guard_confirm_unknown_dev", dev.id, pkg.product))) {
        return;
      }
    }
  }

  state.busy = true;
  renderCartList();
  setFwButtonsDisabled(true);
  $("fwProgressWrap").classList.remove("hidden");
  $("fwProgressBar").style.width = "3%";
  setFwMsg(T("fw_preparing", label, `${displayName} · ${pkg.product}`), "", true);

  const stepLabels = {
    start: T("step_start"),
    verify: T("step_verify"),
    loader: T("step_loader"),
    mode: T("step_mode"),
    write: T("step_write"),
    reboot: T("step_reboot"),
    resume: T("step_resume"),
    done: T("step_done")
  };

  try {
    const installedId = await flashFwscOverMidi(
      access,
      bytes,
      (msg) => setFwMsg(msg, "", true),
      (pct) => { $("fwProgressBar").style.width = `${pct}%`; },
      { pkg, stepLabels }
    );
    $("fwProgressBar").style.width = "100%";
    setFwMsg(T("fw_done", installedId), "ok", true);
    const found = await detectFm1Device(access);
    state.device = found.device;
    if (state.device && state.device.isNesMulti && state.device.cart) {
      await loadDeviceGamesIntoPlaylist(state.device.cart, true);
    }
    updateDeviceUi();
  } catch (err) {
    setFwMsg(formatFlashError(err), "err", true);
  } finally {
    state.busy = false;
    setFwButtonsDisabled(false);
    renderCartList();
  }
}

async function runOnlineFirmwareFlash() {
  if (state.busy) return;
  setFwButtonsDisabled(true);
  setFwMsg(T("fw_fetching"), "", true);
  try {
    // Always fetch latest.json metadata first so we can verify exact SHA-256 of the downloaded .fwsc!
    let expectedSha = onlineMeta && onlineMeta.sha256 ? onlineMeta.sha256 : null;
    try {
      const mr = await fetch(`${ONLINE_META_URL}?t=${Date.now()}`, { cache: "no-store" });
      if (mr.ok) {
        const meta = await mr.json();
        if (meta && meta.productId) {
          onlineMeta = meta;
          if (meta.sha256) expectedSha = meta.sha256;
        }
      }
    } catch (_) {}

    const resp = await fetch(`${ONLINE_FW_URL}?t=${Date.now()}`, { cache: "no-store" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const bytes = new Uint8Array(await resp.arrayBuffer());
    if (bytes.length < 16384) throw new Error("Invalid firmware package");
    setFwButtonsDisabled(false);
    const verName = onlineMeta && onlineMeta.productId ? `fm1-nes-multi.fwsc (${onlineMeta.productId})` : "fm1-nes-multi.fwsc";
    await runFirmwareBytes(bytes, verName, T("fw_lbl_online"), { mode: "online", expectedSha256: expectedSha });
  } catch (_) {
    setFwButtonsDisabled(false);
    setFwMsg(T("fw_fetch_fail"), "err", true);
  }
}

async function runFirmwareFlash(file, label, mode = "any") {
  if (!file || state.busy) return;
  let bytes = new Uint8Array(await file.arrayBuffer());
  let displayName = file.name;

  if (file.name.toLowerCase().endsWith(".zip") || isZipBytes(bytes)) {
    try {
      setFwMsg(T("fw_unzipping", file.name), "", true);
      const fwEntries = await extractZipEntries(bytes, (base) => base.toLowerCase().endsWith(".fwsc"));
      if (fwEntries.length === 0) {
        setFwMsg(T("fw_no_fwsc_in_zip", file.name), "err", true);
        return;
      }
      bytes = fwEntries[0].bytes;
      displayName = fwEntries[0].baseName;
    } catch (err) {
      setFwMsg(T("err_zip_fail", file.name, err.message), "err", true);
      return;
    }
  }
  await runFirmwareBytes(bytes, displayName, label, { mode });
}

async function fetchOnlineMeta() {
  try {
    const r = await fetch(`${ONLINE_META_URL}?t=${Date.now()}`, { cache: "no-store" });
    if (!r.ok) return;
    const meta = await r.json();
    if (meta && meta.productId) {
      onlineMeta = meta;
      $("fwOnlineDesc").textContent = T("fw_nes_ver", meta.productId, meta.commit || "latest");
    }
  } catch (_) {}
}

/* ---- Wire DOM Events ---- */
document.querySelectorAll(".lang-btn").forEach((btn) => {
  btn.addEventListener("click", () => applyLang(btn.dataset.lang));
});

$("btnPickRom").addEventListener("click", () => $("fileInput").click());
$("fileInput").addEventListener("change", (e) => {
  handleFiles(e.target.files);
  e.target.value = "";
});

// Drag & Drop anywhere on the page
const dz = $("dropzone");
["dragenter", "dragover"].forEach((ev) => {
  document.body.addEventListener(ev, (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
});
["dragleave", "drop"].forEach((ev) => {
  document.body.addEventListener(ev, (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
  });
});
document.body.addEventListener("drop", (e) => {
  if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
    handleFiles(e.dataTransfer.files);
  }
});

// Emulator controls
$("btnEmuToggle").addEventListener("click", () => {
  if (emu.running) {
    emu.stop();
    $("btnEmuToggle").textContent = T("btn_resume");
  } else {
    emu.start();
    $("btnEmuToggle").textContent = T("btn_pause");
  }
});
$("btnEmuReset").addEventListener("click", () => {
  if (state.playingId) previewGame(state.playingId);
});
$("btnCropToggle").addEventListener("click", () => {
  state.crop240 = !state.crop240;
  $("canvasWrap").classList.toggle("crop-240", state.crop240);
  $("btnCropToggle").textContent = state.crop240 ? "🖼 240×240" : "🖼 256×240";
});
$("btnMute").addEventListener("click", () => {
  emu.setMuted(!emu.muted);
  $("btnMute").textContent = emu.muted ? "🔇" : "🔊";
});
$("volumeSlider").addEventListener("input", (e) => {
  emu.setVolume(Number(e.target.value) / 100);
});

// Guide tabs (Gamepad vs JAM Mode)
$("tabPadGuide").addEventListener("click", () => {
  $("tabPadGuide").classList.add("active");
  $("tabJamGuide").classList.remove("active");
  $("padGuideBody").classList.remove("hidden");
  $("jamGuideBody").classList.add("hidden");
  $("kbTip").textContent = T("kb_tip_pad");
});
$("tabJamGuide").addEventListener("click", () => {
  $("tabJamGuide").classList.add("active");
  $("tabPadGuide").classList.remove("active");
  $("padGuideBody").classList.add("hidden");
  $("jamGuideBody").classList.remove("hidden");
  $("kbTip").textContent = T("kb_tip_jam");
});

// WebMIDI & Firmware buttons
$("btnMidiConnect").addEventListener("click", () => ensureMidi(false, true));
$("btnSyncCart").addEventListener("click", onSyncCart);
$("btnFlashOnline").addEventListener("click", runOnlineFirmwareFlash);

$("btnFlashMulti").addEventListener("click", () => $("fwMultiInput").click());
$("fwMultiInput").addEventListener("change", (e) => {
  const f = e.target.files && e.target.files[0];
  e.target.value = "";
  if (f) runFirmwareFlash(f, T("fw_lbl_local"), "multi");
});

$("btnFlashV15").addEventListener("click", () => $("fwV15Input").click());
$("fwV15Input").addEventListener("change", (e) => {
  const f = e.target.files && e.target.files[0];
  e.target.value = "";
  if (f) runFirmwareFlash(f, T("fw_lbl_v15"), "v15");
});

// Prevent accidental tab close / page reload while writing to FM-1 Flash!
window.addEventListener("beforeunload", (e) => {
  if (!state.busy) return;
  e.preventDefault();
  e.returnValue = T("beforeunload_warn");
  return e.returnValue;
});

/* ---- 3D Showcase ↔ NES Emulator Stage Switcher ---- */
function setStageMode(mode) {
  stageMode = mode;
  const wrap = $("canvasWrap");
  const scStage = $("showcaseStage");
  const emuBar = $("emuBar");
  const nesCanvas = $("nesCanvas");
  const overlay = $("canvasOverlay");

  if (mode === "3d") {
    if (emu.running) {
      emu.stop();
      $("btnEmuToggle").textContent = T("btn_resume");
    }
    wrap.classList.add("mode-3d");
    wrap.classList.remove("crop-240");
    scStage.classList.remove("hidden");
    emuBar.classList.add("hidden");
    if ($("touchPad")) $("touchPad").classList.add("hidden");
    nesCanvas.classList.add("hidden");
    overlay.classList.add("hidden");
    $("screenModeLabel").textContent = T("screen_3d");
    $("btnStageToggle").textContent = T("btn_to_emu");
    $("emuFpsLabel").classList.add("hidden");
    if (showcase) {
      showcase.resize();
      showcase.start();
    }
  } else {
    if (showcase) {
      showcase.setAudioEnabled(false);
      scAudioOn = false;
      $("btnScSound").classList.remove("is-on");
      $("btnScSound").textContent = T("sc_sound_on");
      showcase.stop();
    }
    wrap.classList.remove("mode-3d");
    wrap.classList.toggle("crop-240", state.crop240);
    scStage.classList.add("hidden");
    emuBar.classList.remove("hidden");
    nesCanvas.classList.remove("hidden");
    if ($("touchPad")) $("touchPad").classList.remove("hidden");
    if (!state.playingId) overlay.classList.remove("hidden");
    $("btnStageToggle").textContent = T("btn_to_3d");
    $("screenModeLabel").textContent = state.playingId
      ? T("screen_playing", (state.games.find((x) => x.id === state.playingId) || {}).title || "")
      : T("screen_preview");
    $("emuFpsLabel").classList.remove("hidden");
    $("emuFpsLabel").textContent = state.playingId ? "60 FPS" : "READY";
  }
}

function initShowcase3D() {
  const mount = $("showcaseMount");
  if (!mount) return;
  try {
    showcase = new FM1Showcase3D(mount, {
      lang: curLang,
      onCaption: (cap) => {
        $("scCapTag").textContent = cap.tag;
        $("scCapTxt").textContent = cap.text;
      }
    });
    showcase.start();
    window.addEventListener("resize", () => {
      if (stageMode === "3d" && showcase) showcase.resize();
    });
  } catch (err) {
    console.warn("3D Showcase fallback:", err);
    setStageMode("emu");
  }
}

$("btnStageToggle").addEventListener("click", () => {
  setStageMode(stageMode === "3d" ? "emu" : "3d");
});

$("btnScSound").addEventListener("click", () => {
  if (!showcase) return;
  scAudioOn = !scAudioOn;
  showcase.setAudioEnabled(scAudioOn);
  $("btnScSound").classList.toggle("is-on", scAudioOn);
  $("btnScSound").textContent = scAudioOn ? T("sc_sound_off") : T("sc_sound_on");
});

/* ---- Built-In Open-Source Demo Cartridges (Mobile & Desktop 1-Click Play!) ---- */
async function loadBuiltinDemo(url, fileName, displayTitle, msgKey = "demo_loaded") {
  try {
    setSyncMsg(T("demo_loading", displayTitle), "", true);
    const existing = state.games.find((g) => g.fileName === fileName && g.bytes);
    if (existing) {
      await previewGame(existing.id);
      setSyncMsg(T(msgKey, displayTitle), "ok", true);
      if ($("dropzone")) $("dropzone").scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    const resp = await fetch(`${url}?v=41`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const bytes = new Uint8Array(await resp.arrayBuffer());
    const added = addRomBytes(bytes, fileName);
    if (added) {
      setSyncMsg(T(msgKey, displayTitle), "ok", true);
      if ($("dropzone")) $("dropzone").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (err) {
    setSyncMsg(T("demo_fail", err.message), "err", true);
  }
}

if ($("btnDemoPinball")) {
  $("btnDemoPinball").addEventListener("click", () => {
    loadBuiltinDemo("./roms/jamtendo-pinball.nes", "JAM PINBALL.nes", "JAM PINBALL", "demo_loaded");
  });
}
if ($("btnDemoSub")) {
  $("btnDemoSub").addEventListener("click", () => {
    loadBuiltinDemo("./roms/jamtendo-sub.nes", "JAM SUBMARINE.nes", "JAM SUBMARINE", "demo_loaded_sub");
  });
}

/* ---- Continuous Slide/Drag Mobile D-Pad + Multi-Touch Buttons ---- */
const dpadEl = $("tpadDpad");
const thumbEl = $("tpadThumb");
if (dpadEl) {
  let activeDpadPtr = null;
  const DIRS = ["UP", "DOWN", "LEFT", "RIGHT"];

  const updateDpadFromPoint = (clientX, clientY) => {
    const r = dpadEl.getBoundingClientRect();
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    const dx = clientX - cx;
    const dy = clientY - cy;
    const dist = Math.hypot(dx, dy);
    const maxR = r.width * 0.44;
    const dead = r.width * 0.13;

    // Move visual thumb indicator smoothly
    if (thumbEl) {
      const cl = Math.min(18, dist * 0.35);
      const ang = Math.atan2(dy, dx);
      thumbEl.style.transform = dist > 2 ? `translate(${(Math.cos(ang) * cl).toFixed(1)}px, ${(Math.sin(ang) * cl).toFixed(1)}px)` : "";
    }

    const wanted = new Set();
    if (dist >= dead) {
      // Generous 8-way sector mapping: sliding finger across cardinal & diagonal feels natural!
      const deg = (Math.atan2(dy, dx) * 180) / Math.PI; // -180..+180 (0=right, 90=down, -90=up)
      if (deg >= -67.5 && deg <= 67.5) wanted.add("RIGHT");
      if (deg >= 112.5 || deg <= -112.5) wanted.add("LEFT");
      if (deg >= 22.5 && deg <= 157.5) wanted.add("DOWN");
      if (deg <= -22.5 && deg >= -157.5) wanted.add("UP");
    }
    DIRS.forEach((d) => setPadSource(d, "dpad", wanted.has(d)));
  };

  const clearDpad = () => {
    activeDpadPtr = null;
    dpadEl.classList.remove("is-sliding");
    if (thumbEl) thumbEl.style.transform = "";
    DIRS.forEach((d) => setPadSource(d, "dpad", false));
  };

  dpadEl.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    activeDpadPtr = e.pointerId;
    try { dpadEl.setPointerCapture(e.pointerId); } catch (_) {}
    dpadEl.classList.add("is-sliding");
    updateDpadFromPoint(e.clientX, e.clientY);
  });
  dpadEl.addEventListener("pointermove", (e) => {
    if (activeDpadPtr !== e.pointerId) return;
    e.preventDefault();
    updateDpadFromPoint(e.clientX, e.clientY);
  });
  dpadEl.addEventListener("pointerup", (e) => {
    if (activeDpadPtr !== e.pointerId) return;
    e.preventDefault();
    clearDpad();
  });
  dpadEl.addEventListener("pointercancel", (e) => {
    if (activeDpadPtr !== e.pointerId) return;
    clearDpad();
  });
  dpadEl.addEventListener("contextmenu", (e) => e.preventDefault());
}

document.querySelectorAll("#touchPad button[data-pad]").forEach((btn) => {
  const padName = btn.getAttribute("data-pad");
  let downAt = 0;
  let relTimer = null;
  const down = (e) => {
    e.preventDefault();
    if (relTimer) { clearTimeout(relTimer); relTimer = null; }
    downAt = performance.now();
    setPadSource(padName, "touch", true);
  };
  const up = (e) => {
    e.preventDefault();
    const elapsed = performance.now() - downAt;
    const wait = Math.max(0, 48 - elapsed);
    const finish = () => {
      relTimer = null;
      setPadSource(padName, "touch", false);
    };
    if (wait > 0) {
      if (relTimer) clearTimeout(relTimer);
      relTimer = setTimeout(finish, wait);
    } else {
      finish();
    }
  };
  btn.addEventListener("pointerdown", down);
  btn.addEventListener("pointerup", up);
  btn.addEventListener("pointercancel", up);
  btn.addEventListener("pointerleave", up);
  btn.addEventListener("contextmenu", (e) => e.preventDefault());
});

// Boot init: ocean stage + honor ?lang= or saved preference
initOceanStage({
  stageEl: $("worldStage"),
  bgCanvas: $("bgAmbientCanvas"),
  bannerCanvas: $("oceanCanvas"),
  coinsEl: $("hudCoins"),
  clockEl: $("hudClock")
});
buildPiano();
const qsLang = new URLSearchParams(location.search).get("lang");
let initLang = "zh";
try { initLang = qsLang || localStorage.getItem("fm1_manual_lang") || "zh"; } catch (_) { initLang = qsLang || "zh"; }
applyLang(initLang);
initShowcase3D();
fetchOnlineMeta();
