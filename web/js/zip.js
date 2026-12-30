// SPDX-License-Identifier: MPL-2.0
// Zero-dependency browser ZIP extractor (Central Directory + Store & Deflate via DecompressionStream).
// Handles NES ROM .zip downloads, multi-ROM packs, macOS Finder zips, and GitHub Actions artifact .zip files!

const textDecoder = new TextDecoder("utf-8", { fatal: false });

export function isZipBytes(u8) {
  return u8 && u8.length >= 22 &&
    u8[0] === 0x50 && u8[1] === 0x4B &&
    (u8[2] === 0x03 || u8[2] === 0x05) &&
    (u8[3] === 0x04 || u8[3] === 0x06);
}

async function inflateRaw(compressed) {
  if (typeof DecompressionStream === "undefined") {
    throw new Error("目前瀏覽器不支援內建 ZIP 解壓，請改用新版 Chrome / Edge 或先解壓縮");
  }
  const ds = new DecompressionStream("deflate-raw");
  const writer = ds.writable.getWriter();
  const writePromise = writer.write(compressed).then(() => writer.close());
  const chunks = [];
  const reader = ds.readable.getReader();
  let total = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    chunks.push(value);
    total += value.byteLength;
  }
  await writePromise;
  const out = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) {
    out.set(c, off);
    off += c.byteLength;
  }
  return out;
}

function findEocdOffset(view, len) {
  const minOff = Math.max(0, len - 65557);
  for (let i = len - 22; i >= minOff; i--) {
    if (view.getUint32(i, true) === 0x06054B50) {
      return i;
    }
  }
  return -1;
}

/**
 * Extract matching entries from a ZIP buffer.
 * @param {Uint8Array} u8
 * @param {(baseName: string, fullPath: string) => boolean} [filterFn]
 * @returns {Promise<Array<{ name: string, baseName: string, bytes: Uint8Array }>>}
 */
export async function extractZipEntries(u8, filterFn = null) {
  const view = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  const eocdOff = findEocdOffset(view, u8.byteLength);
  if (eocdOff < 0) {
    throw new Error("無效或損毀的 ZIP 壓縮檔");
  }

  const cdCount = view.getUint16(eocdOff + 10, true);
  const cdOffset = view.getUint32(eocdOff + 16, true);
  const results = [];

  let pos = cdOffset;
  for (let i = 0; i < cdCount && pos + 46 <= u8.byteLength; i++) {
    if (view.getUint32(pos, true) !== 0x02014B50) break;

    const method = view.getUint16(pos + 10, true);
    const compSize = view.getUint32(pos + 20, true);
    const nameLen = view.getUint16(pos + 28, true);
    const extraLen = view.getUint16(pos + 30, true);
    const commentLen = view.getUint16(pos + 32, true);
    const localOff = view.getUint32(pos + 42, true);

    const nameBytes = u8.subarray(pos + 46, pos + 46 + nameLen);
    const fullName = textDecoder.decode(nameBytes);
    pos += 46 + nameLen + extraLen + commentLen;

    // Skip directories and macOS Finder metadata entries
    if (fullName.endsWith("/") || fullName.startsWith("__MACOSX/")) continue;
    const baseName = fullName.split("/").pop() || fullName;
    if (baseName.startsWith("._")) continue;

    if (filterFn && !filterFn(baseName, fullName)) continue;

    if (localOff + 30 > u8.byteLength || view.getUint32(localOff, true) !== 0x04034B50) {
      continue;
    }
    const locNameLen = view.getUint16(localOff + 26, true);
    const locExtraLen = view.getUint16(localOff + 28, true);
    const dataStart = localOff + 30 + locNameLen + locExtraLen;
    if (dataStart + compSize > u8.byteLength) continue;

    const rawSlice = u8.subarray(dataStart, dataStart + compSize);
    let bytes;
    if (method === 0) {
      bytes = rawSlice.slice();
    } else if (method === 8) {
      bytes = await inflateRaw(rawSlice);
    } else {
      continue;
    }
    results.push({ name: fullName, baseName, bytes });
  }
  return results;
}
