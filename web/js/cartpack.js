// SPDX-License-Identifier: MPL-2.0
// Multi-Game Flash Cartridge packer & WebMIDI sync + Firmware/V15 OTA installer for FM-1 NES Multi.
// Binary layout matches fm1-nes-multi/src/cart_pack.h byte-for-byte.

import { Updater, crc32, IS_MVAVE_LOADER, pack7, parseFrame } from "./fm1ota.js";
import { productOf, logicalImage, checkUfw, sha256hex } from "./fm1pkg.js";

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
    off += g.bytes.length;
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
  for (let i = 0; i < count; i++) {
    const eb = await queryCmd(link, CMD_CART_ENTRY, [i], 280);
    if (!eb || eb.length < 26 || eb[1] === 0xFF) {
      break;
    }
    titlesSupported = true;
    const mapper = eb[1];
    const size = (eb[2] | (eb[3] << 8) | (eb[4] << 16) | (eb[5] << 24)) >>> 0;
    const rawTitle = eb.slice(6, 26);
    const z = rawTitle.indexOf(0);
    const title = String.fromCharCode(...rawTitle.slice(0, z < 0 ? 20 : z)).trim() || `GAME ${i + 1}`;
    entries.push({ idx: i, title, size, mapper });
  }
  return { version, count, maxKb: maxKb || 291, usedBytes, crc, entries, titlesSupported };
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
  let cart = null;
  if (isNesMulti) {
    try { cart = await readDeviceCart(dev.link); } catch (_) { cart = null; }
  }
  const info = {
    name: dev.name,
    id: dev.id.text,
    model: dev.id.model,
    version: dev.id.version,
    isLoader: /^ota-/i.test(dev.id.model),
    isNesMulti,
    isStock: /^FM-1_0\d\d$/.test(dev.id.text),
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

const STEP_LABELS = {
  start: "1/4 通知 FM-1 準備更新...",
  verify: "1/4 驗證韌體檔案中...",
  loader: "2/4 FM-1 正在重開進入更新模式（約 3 秒）...",
  mode: "3/4 連線成功，開始寫入 Flash...",
  write: "3/4 正在寫入韌體（請勿拔線！）...",
  reboot: "4/4 寫入完成，等待 FM-1 重新開機...",
  done: "🎉 刷入完成！"
};

export async function flashFwscOverMidi(access, fwscBytes, onStatus, onProgress) {
  const product = productOf(fwscBytes);
  const image = logicalImage(fwscBytes);
  checkUfw(image);
  const sha = await sha256hex(fwscBytes);
  const up = new Updater(access);
  allowAllUsbPorts(up);

  const onStep = (stage, a, b, pct) => {
    if (onStatus) onStatus(STEP_LABELS[stage] || stage);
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

  // Check if already waiting in OTA loader mode (resume support!)
  const existingOta = await up.find((id) => /^ota-/i.test(id.model));
  if (existingOta) {
    const isStockPkg = /^FM-1_0\d\d$/.test(product) && product !== "FM-1_099";
    if (!isStockPkg && IS_MVAVE_LOADER(existingOta.id)) {
      existingOta.link.close();
      throw new Error("FM-1 目前停在原廠更新模式，請先選原廠 V15 檔完成還原。");
    }
    existingOta.link.close();
    if (onStatus) onStatus("偵測到 FM-1 已在更新模式，接續寫入中...");
    await up.resume(image, onStep, product);
    return product;
  }

  return await up.install(image, product, onStep, sha);
}
