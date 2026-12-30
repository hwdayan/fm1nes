// SPDX-License-Identifier: MPL-2.0
// Multi-Game Flash Cartridge packer & WebMIDI sync + Firmware/V15 OTA installer for FM-1 NES Multi.
// Binary layout matches fm1-nes-multi/src/cart_pack.h byte-for-byte.

import { Updater, crc32, IS_MVAVE_LOADER, hasLoader, pack7, parseFrame } from "./fm1ota.js";
import { productOf, logicalImage, checkUfw, ufwEntries, sha256hex, stockChecksum } from "./fm1pkg.js";

export const CART_FLASH_SIZE = 0x49000;          // 292 KiB (0x97000..0xE0000)
export const RES_HEAD_SIZE = 32;
export const CART_MAX_PAYLOAD = CART_FLASH_SIZE - RES_HEAD_SIZE; // 298,976 B
export const CART_MAX_GAMES = 16;
export const CART_TITLE_LEN = 24;
export const CART_ENTRY_SIZE = 40;
export const CART_HEADER_SIZE = 16 + CART_MAX_GAMES * CART_ENTRY_SIZE; // 656 B

const RES_MAGIC = 0x31534552;  // "RES1"
const CART_MAGIC = 0x314E3146; // "F1N1"
const CART_VERSION = 1;

export function sanitizeTitle(raw) {
  const base = String(raw || "GAME")
    .replace(/\.nes$/i, "")
    .replace(/\([^)]*\)/g, " ")
    .replace(/\[[^\]]*\]/g, " ")
    .toUpperCase()
    .replace(/[^A-Z0-9 .\-_!:+]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return (base || "NES GAME").slice(0, 18);
}

export function calcCartBytes(games) {
  let off = CART_HEADER_SIZE;
  for (const g of games) {
    off = (off + 3) & ~3;
    off += g.bytes ? g.bytes.length : (g.size || 0);
  }
  return off;
}

/**
 * Pack an array of { title, bytes, mapper } into the exact RES1 + F1N1 binary image
 * accepted by fm1-nes-multi's Flash store (0x97000..0xE0000) and fm1ota.js installRes().
 */
export function buildCartRegion(games) {
  if (!games || games.length === 0) throw new Error("卡帶清單是空的！");
  if (games.length > CART_MAX_GAMES) throw new Error(`最多只能放 ${CART_MAX_GAMES} 款遊戲`);

  const payloadLen = calcCartBytes(games);
  if (payloadLen > CART_MAX_PAYLOAD) {
    throw new Error(`總容量 ${(payloadLen / 1024).toFixed(1)} KB 超過上限 ${(CART_MAX_PAYLOAD / 1024).toFixed(0)} KB`);
  }

  const region = new Uint8Array(RES_HEAD_SIZE + payloadLen);
  const payload = region.subarray(RES_HEAD_SIZE);
  const dv = new DataView(payload.buffer, payload.byteOffset, payload.byteLength);

  // fm1_cart_header_t (16 bytes + 16 * 40 bytes = 656 bytes)
  dv.setUint32(0, CART_MAGIC, true);
  dv.setUint16(4, CART_VERSION, true);
  dv.setUint16(6, games.length, true);
  dv.setUint32(8, payloadLen, true);
  dv.setUint32(12, 0, true);

  let dataOff = CART_HEADER_SIZE;
  for (let i = 0; i < games.length; i++) {
    const g = games[i];
    dataOff = (dataOff + 3) & ~3;
    const entryBase = 16 + i * CART_ENTRY_SIZE;
    const title = sanitizeTitle(g.title);
    for (let c = 0; c < Math.min(title.length, CART_TITLE_LEN - 1); c++) {
      payload[entryBase + c] = title.charCodeAt(c) & 0x7F;
    }
    payload[entryBase + Math.min(title.length, CART_TITLE_LEN - 1)] = 0;

    dv.setUint32(entryBase + 24, dataOff, true);
    dv.setUint32(entryBase + 28, g.bytes.length, true);
    dv.setUint32(entryBase + 32, crc32(g.bytes), true);
    payload[entryBase + 36] = g.mapper & 0xFF;
    payload[entryBase + 37] = (g.bytes[6] & 0x01) | (g.bytes[5] === 0 ? 2 : 0);
    dv.setUint16(entryBase + 38, 0, true);

    payload.set(g.bytes, dataOff);
    dataOff += g.bytes.length;
  }

  // 32-byte RES1 commit header
  const rdv = new DataView(region.buffer, region.byteOffset, RES_HEAD_SIZE);
  const payloadCrc = crc32(payload);
  rdv.setUint32(0, RES_MAGIC, true);
  rdv.setUint32(4, payloadLen, true);
  rdv.setUint32(8, payloadCrc, true);
  rdv.setUint32(28, crc32(region.subarray(0, 28)), true);

  return { region, payloadLen, payloadCrc };
}

export async function requestMidiAccess() {
  if (!navigator.requestMIDIAccess) {
    throw new Error("這個瀏覽器不支援 WebMIDI（請用電腦版或 Android 版 Chrome / Edge）");
  }
  return await navigator.requestMIDIAccess({ sysex: true });
}

const CMD_CART_INFO = 0x45;
const CMD_CART_ENTRY = 0x46;
const CMD_CART_READ = 0x47;
const CMD_CART_CLEAR = 0x48;

function buildSysEx(cmd, payload = []) {
  let s = 0;
  for (const b of payload) s += b;
  return [0xF0, ...pack7([0x00, 0x59, cmd, payload.length & 0xFF, payload.length >> 8, 0, ...payload, ~s & 0xFF]), 0xF7];
}

async function queryCmd(link, cmd, payload = [], timeoutMs = 450) {
  link.drain();
  if (!link.send(buildSysEx(cmd, payload))) return null;
  const end = Date.now() + timeoutMs;
  while (Date.now() < end) {
    const p = await link.read(Math.max(10, end - Date.now()));
    if (!p) break;
    const f = parseFrame(p);
    if (f && f.cmd === cmd) return f.body;
  }
  return null;
}

async function readDeviceCart(link) {
  const infoBody = await queryCmd(link, CMD_CART_INFO, [], 600);
  if (!infoBody || infoBody.length < 12) return null;
  const version = infoBody[0];
  const count = infoBody[1];
  const maxKb = infoBody[2] | (infoBody[3] << 8);
  const usedBytes = (infoBody[4] | (infoBody[5] << 8) | (infoBody[6] << 16) | (infoBody[7] << 24)) >>> 0;
  const crc = (infoBody[8] | (infoBody[9] << 8) | (infoBody[10] << 16) | (infoBody[11] << 24)) >>> 0;

  const entries = [];
  let titlesSupported = count === 0;
  let readSupported = false;
  for (let i = 0; i < count; i++) {
    const eb = await queryCmd(link, CMD_CART_ENTRY, [i], 300);
    if (!eb || eb.length < 26 || eb[1] === 0xFF) {
      break;
    }
    titlesSupported = true;
    const mapper = eb[1];
    const size = (eb[2] | (eb[3] << 8) | (eb[4] << 16) | (eb[5] << 24)) >>> 0;
    let romCrc = 0, offset = 0, titleSlice;
    if (eb.length >= 32) {
      // v3.2+ 32-byte format includes crc32 & payload offset for direct Flash read-back!
      romCrc = (eb[6] | (eb[7] << 8) | (eb[8] << 16) | (eb[9] << 24)) >>> 0;
      offset = (eb[10] | (eb[11] << 8) | (eb[12] << 16) | (eb[13] << 24)) >>> 0;
      titleSlice = eb.slice(14, 32);
      readSupported = offset >= CART_HEADER_SIZE;
    } else {
      titleSlice = eb.slice(6, 26);
    }
    const z = titleSlice.indexOf(0);
    const title = String.fromCharCode(...titleSlice.slice(0, z < 0 ? titleSlice.length : z)).trim() || `GAME ${i + 1}`;
    entries.push({ idx: i, title, size, mapper, crc32: romCrc, offset });
  }
  return { version, count, maxKb: maxKb || 291, usedBytes, crc, entries, titlesSupported, readSupported };
}

export async function readRomFromFm1(access, offset, size, onProgress) {
  const up = new Updater(access);
  allowAllUsbPorts(up);
  const dev = await up.findAny((id) => /^FM-1_750/.test(id.text));
  if (!dev) throw new Error("找不到已連線的 FM-1，請確認傳輸線已插好。");
  try {
    const out = new Uint8Array(size);
    let pos = 0;
    while (pos < size) {
      const want = Math.min(256, size - pos);
      const curOff = (offset + pos) >>> 0;
      const req = [
        curOff & 0xFF, (curOff >>> 8) & 0xFF, (curOff >>> 16) & 0xFF, (curOff >>> 24) & 0xFF,
        want & 0xFF, (want >>> 8) & 0xFF
      ];
      let body = null;
      for (let retry = 0; retry < 3 && !body; retry++) {
        const res = await queryCmd(dev.link, CMD_CART_READ, req, 700);
        if (res && res.length >= 6) {
          const rOff = (res[0] | (res[1] << 8) | (res[2] << 16) | (res[3] << 24)) >>> 0;
          const rLen = res[4] | (res[5] << 8);
          if (rOff === curOff && rLen === want && res.length >= 6 + rLen) {
            body = res;
          }
        }
      }
      if (!body) {
        throw new Error("從 FM-1 讀取舊遊戲資料失敗（請確認已升級至 v3.2 韌體）");
      }
      out.set(body.slice(6, 6 + want), pos);
      pos += want;
      if (onProgress) onProgress(Math.round((pos / size) * 100));
    }
    return out;
  } finally {
    dev.link.close();
  }
}

export async function clearCartridgeOnFm1(access) {
  const up = new Updater(access);
  allowAllUsbPorts(up);
  const dev = await up.findAny((id) => /^FM-1_750/.test(id.text));
  if (!dev) throw new Error("找不到已連線的 FM-1，請確認傳輸線已插好。");
  try {
    const res = await queryCmd(dev.link, CMD_CART_CLEAR, [], 2500);
    if (!res || res.length < 1 || res[0] !== 1) {
      throw new Error("清空 FM-1 卡帶失敗（請確認已升級至 v3.2 韌體）");
    }
    return true;
  } finally {
    dev.link.close();
  }
}

export async function detectFm1Device(access) {
  const up = new Updater(access);
  const allPorts = up.ports();
  let dev = await up.findAny();
  // Fallback: macOS CoreMIDI often caches custom/space-separated port names (e.g. "USB MIDI Device",
  // "M-VAVE", or a prior firmware's name) that aren't in PORT_NAMES. Probe remaining USB MIDI ports!
  if (!dev) {
    for (const name of allPorts) {
      if (/^iac\b|network|session|virtual|through|thru/i.test(name)) continue;
      if (up.askable(name)) continue;
      up.allow(name);
      dev = await up.find(null, name);
      if (dev) break;
    }
  }
  if (!dev) return { device: null, ports: allPorts };
  const isNesMulti = /^FM-1_750/.test(dev.id.text);
  const isStock = /^FM-1_0\d\d$/.test(dev.id.text) && dev.id.text !== "FM-1_099";
  const isOpen = Boolean(dev.id.open);
  const isLoader = /^ota-/i.test(dev.id.model);
  const isMvaveLoader = IS_MVAVE_LOADER(dev.id);
  const isFeluccaBase = !isOpen && !isStock && !isLoader && (isNesMulti || /^FM-1_\d{7,}$/.test(dev.id.text));
  let cart = null;
  if (isNesMulti) {
    try { cart = await readDeviceCart(dev.link); } catch (_) { cart = null; }
  }
  const info = {
    name: dev.name,
    id: dev.id.text,
    model: dev.id.model,
    version: dev.id.version,
    isLoader,
    isMvaveLoader,
    isNesMulti,
    isStock,
    isOpen,
    isFeluccaBase,
    cart
  };
  dev.link.close();
  return { device: info, ports: allPorts };
}

function allowAllUsbPorts(up) {
  for (const name of up.ports()) {
    if (!/^iac\b|network|session|virtual|through|thru/i.test(name)) {
      up.allow(name);
    }
  }
}

export async function syncCartridgeToFm1(access, games, onProgress) {
  const { region, payloadLen } = buildCartRegion(games);
  const up = new Updater(access);
  allowAllUsbPorts(up);
  const dev = await up.findAny((id) => /^FM-1_750/.test(id.text));
  if (!dev) {
    const ports = up.ports();
    const portHint = ports.length ? `（目前看到的 MIDI 埠：${ports.join("、")}）` : "（瀏覽器目前沒看到任何 USB-MIDI 裝置）";
    throw new Error(`找不到「FM-1 紅白機多遊戲版」${portHint}。請確認 FM-1 已刷入 fm1-nes-multi.fwsc 並開機插線！`);
  }
  const product = dev.id.text;
  dev.link.close();

  const code = await up.installRes(region, product, (pct) => {
    if (onProgress) onProgress(Math.min(100, Math.round(pct)));
  });
  if (code !== 0) {
    throw new Error(`卡帶寫入失敗（錯誤碼 ${code}），FM-1 本體安全無損，請重試一次。`);
  }
  return { count: games.length, payloadLen };
}

function pkgErr(code, msg, detail = "") {
  const e = new Error(msg);
  e.code = code;
  e.detail = detail;
  return e;
}

/**
 * Full pre-flight safety verification of an FM-1 .fwsc package BEFORE any byte is sent to hardware:
 *   1. Extracts & validates product ID (must be FM-1_*)
 *   2. Unwraps logical UFW image and verifies header, part table, and part CRC-16 checksums
 *   3. Verifies both flash.bin (type 0) and ota.bin (type 100) are present and sized safely
 *   4. Verifies pinned official M-VAVE V15 / V16 SHA-256 checksums via stockChecksum()
 *   5. Optionally verifies expected online release SHA-256 checksum
 *   6. Detects whether the package carries a safe FELUCCA-LOADER-1 boot-preserving updater
 */
export async function inspectFwscPackage(fwscBytes, opts = {}) {
  if (!fwscBytes || fwscBytes.length < 4096) {
    throw pkgErr("corrupt_ufw", "檔案太小，不是有效的 FM-1 .fwsc 韌體檔");
  }
  let product;
  try {
    product = productOf(fwscBytes);
  } catch (err) {
    throw pkgErr("corrupt_ufw", err.message);
  }
  if (!/^FM-1_[A-Za-z0-9]+$/.test(product)) {
    throw pkgErr("not_fm1", `此檔案識別碼為「${product || "未知"}」，並非 FM-1 專用韌體！`, product);
  }

  const image = logicalImage(fwscBytes);
  try {
    checkUfw(image);
  } catch (err) {
    throw pkgErr("corrupt_ufw", err.message);
  }

  const parts = ufwEntries(image);
  const flashPart = parts[0];
  const otaPart = parts[100];
  if (!flashPart || !otaPart || flashPart.len < 16384 || flashPart.len > 0x100000 || otaPart.len < 4096) {
    throw pkgErr("missing_parts", "韌體缺少必要的 flash.bin 或 ota.bin 分區，已中止刷寫以保護 FM-1。");
  }

  const sha256 = await sha256hex(fwscBytes);
  if (opts.expectedSha256 && sha256 !== String(opts.expectedSha256).toLowerCase()) {
    throw pkgErr("sha_mismatch", "下載的韌體 SHA-256 雜湊值不符（可能傳輸損毀），已中止刷寫！", product);
  }

  let stockVerified = false;
  try {
    stockVerified = stockChecksum(product, fwscBytes.length, sha256);
  } catch (err) {
    throw pkgErr("modified_stock", err.message, product);
  }

  const isStockId = /^FM-1_0\d\d$/.test(product) && product !== "FM-1_099";
  const isOurMulti = /^FM-1_750/.test(product);
  const hasFeluccaLoader = hasLoader(image);

  return {
    product,
    image,
    sha256,
    size: fwscBytes.length,
    isFm1: true,
    isOurMulti,
    isStockId,
    stockVerified,
    hasFeluccaLoader,
    flashLen: flashPart.len,
    otaLen: otaPart.len
  };
}

const DEFAULT_STEP_LABELS = {
  start: "1/4 通知 FM-1 準備更新...",
  verify: "1/4 驗證韌體檔案中...",
  loader: "2/4 FM-1 正在重開進入更新模式（約 3 秒）...",
  mode: "3/4 連線成功，開始寫入 Flash...",
  write: "3/4 正在寫入韌體（請勿拔線！）...",
  reboot: "4/4 寫入完成，等待 FM-1 重新開機...",
  done: "🎉 刷入完成！"
};

export async function flashFwscOverMidi(access, fwscBytes, onStatus, onProgress, opts = {}) {
  const pkg = opts.pkg || await inspectFwscPackage(fwscBytes, opts);
  const { product, image, sha256 } = pkg;
  const labels = opts.stepLabels || DEFAULT_STEP_LABELS;
  const up = new Updater(access);
  allowAllUsbPorts(up);

  const onStep = (stage, a, b, pct) => {
    if (onStatus) onStatus(labels[stage] || DEFAULT_STEP_LABELS[stage] || stage);
    if (stage === "verify" && onProgress) {
      onProgress(Math.min(20, 5 + Math.round((a || 0) * 0.4)));
    } else if (stage === "loader" && onProgress) {
      onProgress(25);
    } else if (stage === "write" && onProgress) {
      if (typeof pct === "number") {
        onProgress(25 + Math.round(pct * 0.65));
      } else if (b) {
        onProgress(Math.min(90, 25 + Math.round((b / image.length) * 65)));
      }
    } else if (stage === "reboot" && onProgress) {
      onProgress(95);
    } else if (stage === "done" && onProgress) {
      onProgress(100);
    }
  };

  // Check if already waiting in OTA loader mode (safe resume support!)
  const existingOta = await up.find((id) => /^ota-/i.test(id.model));
  if (existingOta) {
    if (!pkg.isStockId && IS_MVAVE_LOADER(existingOta.id)) {
      const loaderId = existingOta.id.text;
      existingOta.link.close();
      throw pkgErr("foreign", `FM-1 目前停在原廠更新模式 (${loaderId})，請先選原廠 V15/V16 完成還原。`, loaderId);
    }
    existingOta.link.close();
    if (onStatus) onStatus(labels.resume || "偵測到 FM-1 已在更新模式，自動接續寫入中...");
    const ok = await up.resume(image, onStep, product);
    if (!ok) {
      throw pkgErr("lost", "更新模式續傳中斷，請重新插拔 USB 再按一次安裝。");
    }
    return product;
  }

  return await up.install(image, product, onStep, sha256);
}
