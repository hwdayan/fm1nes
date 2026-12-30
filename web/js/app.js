// SPDX-License-Identifier: MPL-2.0
// FM-1 紅白機小玩家 — Multi-Game Persistent Flash Cartridge + Live Preview + WebMIDI OTA & V15 Rollback

import {
  CART_MAX_GAMES,
  CART_MAX_PAYLOAD,
  sanitizeTitle,
  calcCartBytes,
  requestMidiAccess,
  detectFm1Device,
  syncCartridgeToFm1,
  readRomFromFm1,
  clearCartridgeOnFm1,
  flashFwscOverMidi
} from "./cartpack.js?v=15";
import { isZipBytes, extractZipEntries } from "./zip.js?v=15";
import { crc32 } from "./fm1ota.js";

const $ = (id) => document.getElementById(id);

const MAPPER_NAMES = { 0: "NROM", 2: "UxROM", 3: "CNROM" };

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
  crop240: true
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

/* ---- Keyboard Play Bindings ---- */
const KB_MAP = {
  ArrowLeft: "LEFT", KeyA: "LEFT",
  ArrowRight: "RIGHT", KeyD: "RIGHT",
  ArrowUp: "UP", KeyW: "UP",
  ArrowDown: "DOWN", KeyS: "DOWN",
  KeyZ: "A", KeyJ: "A", Space: "A",
  KeyX: "B", KeyK: "B",
  Enter: "START",
  ShiftRight: "SELECT", ShiftLeft: "SELECT", Tab: "SELECT"
};

window.addEventListener("keydown", (e) => {
  if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
  const pad = KB_MAP[e.code];
  if (!pad || !state.playingId) return;
  e.preventDefault();
  emu.setButton(padCode(pad), true);
});

window.addEventListener("keyup", (e) => {
  const pad = KB_MAP[e.code];
  if (!pad) return;
  emu.setButton(padCode(pad), false);
});

/* ---- Cartridge Playlist Management ---- */
function setSyncMsg(msg, kind = "") {
  const el = $("syncMsg");
  el.textContent = msg;
  el.className = "dock-msg" + (kind ? ` msg-${kind}` : "");
}

function setFwMsg(msg, kind = "") {
  const el = $("fwMsg");
  el.textContent = msg;
  el.className = "dock-msg" + (kind ? ` msg-${kind}` : "");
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

  $("capLabel").textContent = `已用 ${usedKb} / ${maxKb} KB（${displayCount} 款遊戲）`;
  $("capHint").textContent = freeKb >= 40
    ? `還可再塞約 ${Math.floor(freeKb / 32)} 款遊戲`
    : (freeKb > 0 ? `剩餘 ${freeKb} KB` : "容量已滿！");
  $("capFill").style.width = `${pct.toFixed(1)}%`;
  $("capFill").classList.toggle("cap-warn", pct > 85);

  const canClearDevice = devCart && devCart.count > 0 && state.games.length === 0 && state.cartDirty;
  const syncBtn = $("btnSyncCart");
  if (canClearDevice) {
    syncBtn.textContent = "🗑️ 清空 FM-1 卡帶（移除所有已裝遊戲）";
    syncBtn.disabled = state.busy;
  } else if (state.cartDirty && devCart) {
    syncBtn.textContent = `🚀 套用變更到 FM-1（同步這 ${state.games.length} 款遊戲！）`;
    syncBtn.disabled = state.busy || state.games.length === 0 || usedBytes > CART_MAX_PAYLOAD;
  } else {
    syncBtn.textContent = "🚀 同步這批遊戲到 FM-1（關機不遺失！）";
    syncBtn.disabled = state.busy || state.games.length === 0 || usedBytes > CART_MAX_PAYLOAD;
  }

  if (state.games.length === 0) {
    if (legacyDeviceOnly) {
      listEl.innerHTML = `
        <div class="empty-cart">
          <div class="empty-emoji">📟</div>
          <div>FM-1 內已有 <strong>${devCart.count} 款遊戲</strong>（共 <strong>${usedKb} KB</strong>）</div>
          <div class="empty-sub">目前 FM-1 韌體較舊無法回傳遊戲清單；請先升級到 <strong>v3.2（FM-1_7500010）</strong>，連上後就會直接列出每款名稱並支援單獨刪除！</div>
        </div>`;
    } else {
      listEl.innerHTML = `
        <div class="empty-cart">
          <div class="empty-emoji">🕹️</div>
          <div>直接把 <code>.nes</code> 或 <code>.zip</code> 拖進來就能排清單！</div>
          <div class="empty-sub">連上 FM-1 後也會自動載入裡面已裝的遊戲，支援單獨刪除、改名、排序與追加新遊戲！</div>
        </div>`;
    }
    return;
  }

  listEl.innerHTML = "";
  state.games.forEach((g, idx) => {
    const row = document.createElement("div");
    row.className = "game-row" + (g.id === state.playingId ? " is-playing" : "");

    const num = document.createElement("span");
    num.className = "game-num";
    num.textContent = String(idx + 1).padStart(2, "0");

    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.className = "game-title-input";
    titleInput.value = g.title;
    titleInput.maxLength = 18;
    titleInput.title = "顯示在 FM-1 螢幕上的英文名稱（最多 18 字）";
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
    playBtn.title = g.bytes ? "在網頁試玩這款遊戲" : "從 FM-1 讀回並在網頁試玩";
    playBtn.textContent = g.id === state.playingId ? "🔊" : "▶";
    playBtn.addEventListener("click", () => previewGame(g.id));

    const upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "icon-btn";
    upBtn.title = "往上移";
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
    delBtn.title = "刪除這款遊戲（按下方同步鍵即可寫回 FM-1）";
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
      }
      renderCartList();
      if (g.onDevice) {
        setSyncMsg(`🗑️ 已從清單移除「${g.title}」—— 按下方藍色／綠色按鈕即可正式更新 FM-1！`, "");
      }
    });

    row.append(num, titleInput, tag, playBtn, upBtn, delBtn);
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
    throw new Error(`找不到「${g.title}」的 ROM 資料（請確認 FM-1 已升級至 v3.2 韌體）`);
  }
  const access = state.midiAccess || await ensureMidi(false);
  if (!access) throw new Error("請先連接 FM-1 才能讀回這顆遊戲");
  setSyncMsg(`📥 正在從 FM-1 讀取「${g.title}」（${Math.ceil(g.size / 1024)} KB）...`, "");
  const bytes = await readRomFromFm1(access, g.deviceOffset, g.size, (pct) => {
    setSyncMsg(`📥 讀取「${g.title}」進度 ${pct}%...`, "");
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
    emu.loadRom(bytes);
    emu.setVolume(Number($("volumeSlider").value) / 100);
    emu.start();
    state.playingId = g.id;
    $("canvasOverlay").classList.add("hidden");
    $("btnEmuToggle").disabled = false;
    $("btnEmuReset").disabled = false;
    $("btnEmuToggle").textContent = "⏸ 暫停";
    $("screenModeLabel").textContent = `試玩：${g.title}`;
    renderCartList();
  } catch (err) {
    setSyncMsg(`網頁試玩失敗：${err.message}`, "err");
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
    setSyncMsg(`❌ 無法加入 ${fileName}：${firstFail ? firstFail.text : "格式不支援"}`, "err");
    return false;
  }

  if (state.games.length >= CART_MAX_GAMES) {
    setSyncMsg(`❌ 最多只能放 ${CART_MAX_GAMES} 款遊戲喔！`, "err");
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
    setSyncMsg(`❌ 空間不夠放 ${fileName}（需 ${(bytes.length / 1024).toFixed(0)} KB，已超出 291 KB 上限）`, "err");
    return false;
  }

  state.games.push(candidate);
  state.cartDirty = true;
  cachePutRom(`${romCrc}_${bytes.length}`, bytes);
  renderCartList();
  previewGame(candidate.id);
  setSyncMsg(
    autoFixed
      ? `✅ 已加入「${candidate.title}」（自動修正 NES 2.0 標頭完成！）`
      : `✅ 已加入「${candidate.title}」（${(bytes.length / 1024).toFixed(0)} KB・${info.mapperName}）`,
    "ok"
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
            setSyncMsg(`🎉 已從 ${f.name} 自動解壓並加入 ${added} 款遊戲！`, "ok");
          }
        } else if (fwEntries.length > 0) {
          pendingFw = { bytes: fwEntries[0].bytes, name: fwEntries[0].baseName, sourceZip: f.name };
        } else {
          setSyncMsg(`❌ ${f.name} 裡面找不到 .nes 或 .fwsc 檔案喔！`, "err");
        }
      } catch (err) {
        setSyncMsg(`❌ 解壓 ${f.name} 失敗：${err.message}`, "err");
      }
      continue;
    }

    addRomBytes(buf, f.name);
  }

  if (pendingFw) {
    const fromTxt = pendingFw.sourceZip ? `（已自動從 ${pendingFw.sourceZip} 解壓）` : "";
    setFwMsg(`📦 已偵測到韌體 ${pendingFw.name}${fromTxt}！`, "ok");
    if (window.confirm(`偵測到 FM-1 韌體檔「${pendingFw.name}」${fromTxt}\n\n要立即透過 WebMIDI 刷入 FM-1 嗎？`)) {
      await runFirmwareBytes(pendingFw.bytes, pendingFw.name, "拖入韌體包");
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
  setSyncMsg(`📟 已讀取 FM-1 內現有的 ${loaded.length} 款遊戲（可單獨點 ✕ 刪除、↑ 排序，或直接拖進新遊戲追加！）`, "ok");
}

/* ---- WebMIDI Connection, Cartridge Sync, and Firmware / V15 Rollback ---- */
function updateDeviceUi() {
  const btn = $("btnMidiConnect");
  const line = $("deviceStatusLine");
  renderCartList();

  if (!navigator.requestMIDIAccess) {
    btn.textContent = "⚠️ 需用 Chrome / Edge";
    line.textContent = "目前瀏覽器不支援 WebMIDI（請改用電腦版或 Android 版 Chrome / Edge）";
    return;
  }

  if (!state.device) {
    btn.textContent = "🔌 連接 FM-1（WebMIDI）";
    btn.className = "badge badge-sky badge-btn";
    line.textContent = "尚未偵測到 FM-1 —— 插上 USB 線後點右上角「連接 FM-1」";
    return;
  }

  const d = state.device;
  if (d.isNesMulti) {
    btn.textContent = `🟢 已連線：${d.id}`;
    btn.className = "badge badge-mint badge-btn";
    line.textContent = `已連線 FM-1 紅白機多遊戲版（${d.id}）— 可直接同步遊戲或刷回 V15！`;
  } else if (d.isStock) {
    btn.textContent = `🟡 官方韌體：${d.id}`;
    btn.className = "badge badge-sun badge-btn";
    line.textContent = `已連線原廠 FM-1（${d.id}）— 可直接在下方刷入「紅白機多遊戲版 .fwsc」！`;
  } else if (d.isLoader) {
    btn.textContent = `🟠 更新模式：${d.id}`;
    btn.className = "badge badge-sun badge-btn";
    line.textContent = `FM-1 目前在更新載入模式（${d.id}）— 請在下方選取 .fwsc 繼續刷入！`;
  } else {
    btn.textContent = `🟢 已連線：${d.id}`;
    btn.className = "badge badge-mint badge-btn";
    line.textContent = `已連線 FM-1（${d.id} / ${d.name}）— 支援 WebMIDI 刷入多遊戲版或回退 V15！`;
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
      const portInfo = found.ports.length
        ? `（瀏覽器看到 MIDI 埠：${found.ports.join("、")}，但沒有收到 FM-1 回應）`
        : "（瀏覽器目前看到 0 個 USB-MIDI 裝置 — 若還是舊版 CDC 韌體請先用 M-Flasher 刷入 fm1-nes-multi.fwsc，或試著拔線重插／重開 Chrome）";
      setSyncMsg(`找不到 FM-1 ${portInfo}`, "err");
      $("deviceStatusLine").textContent = `未偵測到 FM-1 ${portInfo}`;
    }
    return state.midiAccess;
  } catch (err) {
    if (!silent) setSyncMsg(`WebMIDI 連線失敗：${err.message}`, "err");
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
      setSyncMsg("🗑️ 正在清空 FM-1 卡帶空間...", "");
      await clearCartridgeOnFm1(access);
      $("syncProgressBar").style.width = "100%";
      state.cartDirty = false;
      setSyncMsg("🎉 已清空 FM-1 內的所有已裝遊戲！", "ok");
    } else {
      // Pull back bytes of any kept on-device games not yet in browser cache!
      for (let i = 0; i < state.games.length; i++) {
        const g = state.games[i];
        if (!g.bytes) {
          setSyncMsg(`📥 正在從 FM-1 備份保留的「${g.title}」(${i + 1}/${state.games.length})...`, "");
          await ensureGameBytes(g);
        }
      }
      setSyncMsg("📡 正在透過 WebMIDI 寫入多遊戲卡帶到 FM-1 Flash（約 5～15 秒，請勿拔線）...", "");
      const res = await syncCartridgeToFm1(access, state.games, (pct) => {
        $("syncProgressBar").style.width = `${pct}%`;
        setSyncMsg(`🚀 寫入進度 ${pct}%（請勿拔線）...`, "");
      });
      // Cache all synced ROMs so future reconnects are 100% instant!
      for (const g of state.games) {
        if (g.bytes) {
          g.crc32 = crc32(g.bytes);
          await cachePutRom(`${g.crc32}_${g.bytes.length}`, g.bytes);
        }
      }
      $("syncProgressBar").style.width = "100%";
      state.cartDirty = false;
      setSyncMsg(`🎉 同步成功！已永久寫入 ${res.count} 款遊戲（${(res.payloadLen / 1024).toFixed(1)} KB），現在就能拔線開玩！`, "ok");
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
    setSyncMsg(`❌ ${err.message}`, "err");
  } finally {
    state.busy = false;
    renderCartList();
  }
}

async function runFirmwareBytes(bytes, displayName, label) {
  if (!bytes || state.busy) return;
  const access = await ensureMidi(false);
  if (!access) return;

  state.busy = true;
  renderCartList();
  $("btnFlashMulti").disabled = true;
  $("btnFlashV15").disabled = true;
  $("fwProgressWrap").classList.remove("hidden");
  $("fwProgressBar").style.width = "3%";
  setFwMsg(`⏳ 準備刷入 ${label}（${displayName}）...`, "");

  try {
    const installedId = await flashFwscOverMidi(
      access,
      bytes,
      (msg) => setFwMsg(msg, ""),
      (pct) => { $("fwProgressBar").style.width = `${pct}%`; }
    );
    $("fwProgressBar").style.width = "100%";
    setFwMsg(`🎉 刷入完成！FM-1 目前版本：${installedId}`, "ok");
    const found = await detectFm1Device(access);
    state.device = found.device;
    updateDeviceUi();
  } catch (err) {
    setFwMsg(`❌ 刷入中斷：${err.message}`, "err");
  } finally {
    state.busy = false;
    $("btnFlashMulti").disabled = false;
    $("btnFlashV15").disabled = false;
    renderCartList();
  }
}

async function runFirmwareFlash(file, label) {
  if (!file || state.busy) return;
  let bytes = new Uint8Array(await file.arrayBuffer());
  let displayName = file.name;

  if (file.name.toLowerCase().endsWith(".zip") || isZipBytes(bytes)) {
    try {
      setFwMsg(`📦 正在自動解壓 ${file.name}...`, "");
      const fwEntries = await extractZipEntries(bytes, (base) => base.toLowerCase().endsWith(".fwsc"));
      if (fwEntries.length === 0) {
        setFwMsg(`❌ ${file.name} 裡面找不到 .fwsc 韌體檔！`, "err");
        return;
      }
      bytes = fwEntries[0].bytes;
      displayName = `${fwEntries[0].baseName} (自動解壓)`;
    } catch (err) {
      setFwMsg(`❌ 解壓 ${file.name} 失敗：${err.message}`, "err");
      return;
    }
  }
  await runFirmwareBytes(bytes, displayName, label);
}

/* ---- Wire DOM Events ---- */
$("btnPickRom").addEventListener("click", () => $("fileInput").click());
$("fileInput").addEventListener("change", (e) => {
  handleFiles(e.target.files);
  e.target.value = "";
});

$("btnAddDemo").addEventListener("click", () => {
  const rom = window.FM1Ines.makeDiagnosticRom(1);
  addRomBytes(rom, "DEMO CHECKER.nes");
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
    $("btnEmuToggle").textContent = "▶ 繼續";
  } else {
    emu.start();
    $("btnEmuToggle").textContent = "⏸ 暫停";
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
  $("kbTip").textContent = "方向鍵 / WASD・Z=A・X=B・Enter=開始";
});
$("tabJamGuide").addEventListener("click", () => {
  $("tabJamGuide").classList.add("active");
  $("tabPadGuide").classList.remove("active");
  $("padGuideBody").classList.add("hidden");
  $("jamGuideBody").classList.remove("hidden");
  $("kbTip").textContent = "在 FM-1 遊戲中按 PLAY 即可進入！";
});

// WebMIDI & Firmware buttons
$("btnMidiConnect").addEventListener("click", () => ensureMidi(false, true));
$("btnSyncCart").addEventListener("click", onSyncCart);

$("btnFlashMulti").addEventListener("click", () => $("fwMultiInput").click());
$("fwMultiInput").addEventListener("change", (e) => {
  const f = e.target.files && e.target.files[0];
  e.target.value = "";
  if (f) runFirmwareFlash(f, "紅白機多遊戲版");
});

$("btnFlashV15").addEventListener("click", () => $("fwV15Input").click());
$("fwV15Input").addEventListener("change", (e) => {
  const f = e.target.files && e.target.files[0];
  e.target.value = "";
  if (f) runFirmwareFlash(f, "官方 V15 / 自訂韌體");
});

// Boot init
buildPiano();
renderCartList();
updateDeviceUi();
