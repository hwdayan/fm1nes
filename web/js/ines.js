/* Exact iNES 1.0 validator, CRC-32, SHA-256, and demo ROM generator for FM-1 NES Multi.
 * Supports Mapper 0 (NROM), Mapper 2 (UxROM + CHR-RAM), and Mapper 3 (CNROM),
 * with safe in-memory normalization of plain NTSC/Multi-region NES 2.0 headers.
 */
(function (global) {
  'use strict';

  const CART_MAX_SINGLE_ROM = 298320; // 292 KiB - 32B RES1 - 656B F1N1 header

  const MAPPER_NAMES = {
    0: 'NROM',
    1: 'MMC1',
    2: 'UxROM',
    3: 'CNROM',
    4: 'MMC3',
    7: 'AxROM',
    9: 'MMC2',
    11: 'Color Dreams',
    66: 'GxROM'
  };

  function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) {
      c ^= bytes[i];
      for (let b = 0; b < 8; b++) {
        c = (c >>> 1) ^ (0xedb88320 & (-(c & 1)));
      }
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  function hex32(n) {
    return (n >>> 0).toString(16).padStart(8, '0');
  }

  async function sha256Hex(bytes) {
    if (global.crypto && global.crypto.subtle) {
      const digest = await global.crypto.subtle.digest('SHA-256', bytes);
      return Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, '0'))
        .join('');
    }
    return '';
  }

  function makeDiagnosticRom(prgBanks = 1) {
    const code = [];
    const labels = {};
    const fixups = [];
    const emit = (...vals) => { for (const v of vals) code.push(v & 0xff); };
    const write = (addr, val) => emit(0xa9, val, 0x8d, addr & 0xff, (addr >> 8) & 0xff);
    const label = (name) => { labels[name] = code.length; };
    const branch = (op, name) => { emit(op, 0); fixups.push([code.length - 1, name, false]); };
    const jump = (name) => { emit(0x4c, 0, 0); fixups.push([code.length - 2, name, true]); };

    emit(0x78, 0xd8, 0xa2, 0xff, 0x9a);
    write(0x2000, 0); write(0x2001, 0); write(0x4017, 0x40);
    emit(0xa9, 0x5a, 0x85, 0x00);
    write(0x2006, 0x3f); write(0x2006, 0x00);
    for (const v of [0x0f, 0x21, 0x30, 0x16]) write(0x2007, v);
    write(0x2005, 0); write(0x2005, 0);
    write(0x4015, 1); write(0x4000, 0xbf);
    write(0x4002, 0xfd); write(0x4003, 0x08);
    write(0x2001, 0x0a);

    label('poll');
    write(0x4016, 1); write(0x4016, 0);
    emit(0xa9, 0, 0x85, 2, 0xa2, 8);
    label('bit');
    emit(0xad, 0x16, 0x40, 0x4a, 0x66, 2, 0xca);
    branch(0xd0, 'bit');
    emit(0xa5, 2, 0x85, 1);
    jump('poll');

    for (const [off, name, absolute] of fixups) {
      if (absolute) {
        const val = labels[name] + 0x8000;
        code[off] = val & 0xff;
        code[off + 1] = (val >> 8) & 0xff;
      } else {
        const rel = labels[name] - (off + 1);
        code[off] = rel & 0xff;
      }
    }

    const prgLen = prgBanks * 16384;
    const chrLen = 8192;
    const out = new Uint8Array(16 + prgLen + chrLen);
    out[0] = 0x4e; out[1] = 0x45; out[2] = 0x53; out[3] = 0x1a;
    out[4] = prgBanks;
    out[5] = 1;

    const prg = out.subarray(16, 16 + prgLen);
    prg.fill(0xea);
    prg.set(code, 0);
    prg[prgLen - 6] = 0x00; prg[prgLen - 5] = 0x80;
    prg[prgLen - 4] = 0x00; prg[prgLen - 3] = 0x80;
    prg[prgLen - 2] = 0x00; prg[prgLen - 1] = 0x80;

    const chr = out.subarray(16 + prgLen);
    chr.set([0xaa, 0x55, 0xaa, 0x55, 0xaa, 0x55, 0xaa, 0x55], 0);
    chr.set([0x00, 0x00, 0xff, 0xff, 0x00, 0x00, 0xff, 0xff], 8);
    return out;
  }

  function validateForFm1(bytes) {
    const checks = [];
    const add = (status, text) => checks.push({ status, text });

    if (!bytes || bytes.length < 16) {
      add('fail', '檔案太小，不是有效的 .nes 檔');
      return { validInes: false, fm1Compatible: false, previewCompatible: false, canCleanHeader: false, checks };
    }

    const hasMagic = bytes[0] === 0x4e && bytes[1] === 0x45 && bytes[2] === 0x53 && bytes[3] === 0x1a;
    if (!hasMagic) {
      add('fail', '開頭不是 NES 檔（是不是壓縮成 .zip 了？）');
      return { validInes: false, fm1Compatible: false, previewCompatible: false, canCleanHeader: false, checks };
    }

    const prgBanks = bytes[4];
    const chrBanks = bytes[5];
    const flags6 = bytes[6];
    const flags7 = bytes[7];
    const isNes2 = (flags7 & 0x0c) === 0x08;
    const hasTrainer = !!(flags6 & 0x04);
    const isVsOrPc10 = (flags7 & 0x03) !== 0;
    const mirroring = (flags6 & 0x01) ? 'Vertical' : 'Horizontal';
    const mapper = (flags6 >> 4) | (flags7 & 0xf0);
    const mapperName = MAPPER_NAMES[mapper] || `Mapper ${mapper}`;

    let dirtyTailBytes = 0;
    for (let i = 8; i < 16; i++) {
      if (bytes[i] !== 0) dirtyTailBytes++;
    }

    // Plain NES 2.0 check (No-Intro NTSC / Multi-region without exotic extensions)
    const nes2Extensions = [];
    if (isNes2) {
      if (bytes[8] !== 0) nes2Extensions.push('子 Mapper');
      if (bytes[9] !== 0) nes2Extensions.push('擴充容量');
      const timing = bytes[12] & 0x03;
      if (timing === 1) nes2Extensions.push('純 PAL 制式');
      else if (timing === 3) nes2Extensions.push('Dendy 制式');
      if (bytes[15] !== 0 && bytes[15] !== 1) nes2Extensions.push('特殊週邊');
    }
    const isPlainNes2 = isNes2 && !isVsOrPc10 && nes2Extensions.length === 0;

    const expectedSize = 16 + (hasTrainer ? 512 : 0) + prgBanks * 16384 + chrBanks * 8192;
    const sizeMatch = bytes.length >= expectedSize && bytes.length <= expectedSize + 64;
    if (!sizeMatch) add('fail', `檔案大小不符（實際 ${bytes.length} B，預期 ${expectedSize} B）`);

    // FM-1 NES Multi supports Mapper 0 (NROM), Mapper 2 (UxROM + CHR-RAM), Mapper 3 (CNROM)
    const mapperOk = mapper === 0 || mapper === 2 || mapper === 3;
    if (!mapperOk) add('fail', `Mapper ${mapper}（${mapperName}）目前尚未支援，支援 Mapper 0 / 2 / 3`);

    const prgOk = prgBanks >= 1 && prgBanks <= 16;
    if (!prgOk) add('fail', `PRG 容量 ${prgBanks * 16} KB 超出範圍`);

    const chrOk = mapper === 2
      ? chrBanks === 0
      : mapper === 0
        ? (chrBanks === 0 || chrBanks === 1)
        : mapper === 3
          ? (chrBanks >= 1 && chrBanks <= 8)
          : false;
    if (!chrOk) add('fail', `CHR 容量 (${chrBanks * 8} KB) 不符合 Mapper ${mapper}`);

    const budgetOk = expectedSize <= CART_MAX_SINGLE_ROM;
    if (!budgetOk) add('fail', `單檔 ${(expectedSize / 1024).toFixed(0)} KB 超過 FM-1 卡帶空間上限 (291 KB)`);

    if (hasTrainer) add('fail', '不支援含 512B Trainer 的舊版 ROM');

    const cleanFlagsOk = !hasTrainer && !isVsOrPc10 && (flags7 & 0x0f) === 0;
    const tailOk = dirtyTailBytes === 0;
    const baseOk = sizeMatch && mapperOk && prgOk && chrOk && !hasTrainer && !isVsOrPc10 && budgetOk;

    const fm1Compatible = baseOk && cleanFlagsOk && tailOk;
    const canCleanHeader = baseOk && (!cleanFlagsOk || !tailOk) && (!isNes2 || isPlainNes2);
    const previewCompatible = sizeMatch && !hasTrainer && (mapper === 0 || mapper === 1 || mapper === 2 || mapper === 3 || mapper === 4);

    return {
      validInes: true,
      fm1Compatible,
      previewCompatible,
      canCleanHeader,
      prgKiB: prgBanks * 16,
      chrKiB: chrBanks * 8,
      mapper,
      mapperName,
      mirroring,
      size: expectedSize,
      crc32: crc32(bytes.subarray(0, expectedSize)),
      crc32Hex: hex32(crc32(bytes.subarray(0, expectedSize))),
      checks
    };
  }

  function cleanLegacyHeader(bytes) {
    const prgBanks = bytes[4];
    const chrBanks = bytes[5];
    const expectedSize = 16 + prgBanks * 16384 + chrBanks * 8192;
    const copy = new Uint8Array(bytes.subarray(0, Math.min(bytes.length, expectedSize)));
    copy[7] = copy[7] & 0xf0;
    for (let i = 8; i < 16; i++) copy[i] = 0;
    return copy;
  }

  global.FM1Ines = {
    CART_MAX_SINGLE_ROM,
    crc32,
    hex32,
    sha256Hex,
    makeDiagnosticRom,
    validateForFm1,
    cleanLegacyHeader
  };
})(window);
