/* Exact iNES 1.0 validator, CRC-32, SHA-256, and original diagnostic ROM generator.
 * Validation rules mirror Keitark/fm1-nes firmware/nes/src/fm1_nes.c (fm1_nes_validate_rom)
 * and firmware/usb-diag/protocol.c (CRC-32 polynomial 0xedb88320).
 */
(function (global) {
  'use strict';

  const MAPPER_NAMES = {
    0: 'NROM（無 Bank 切換，如超級瑪利歐 1）',
    1: 'MMC1（如薩爾達、洛克人 2）',
    2: 'UxROM（如魂斗羅、惡魔城、洛克人 1）',
    3: 'CNROM（如大金剛、馬戲團）',
    4: 'MMC3（如超級瑪利歐 2/3、星之卡比）',
    7: 'AxROM',
    9: 'MMC2',
    11: 'Color Dreams',
    66: 'GxROM'
  };

  // Standard IEEE 802.3 CRC-32 (exact match to protocol.c crc_byte)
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
    return '(需 HTTPS 或 localhost 才支援 WebCrypto SHA-256)';
  }

  // Exact port of fm1-nes/firmware/nes/tests/make_diagnostic_rom.py::make_rom()
  function makeDiagnosticRom(prgBanks = 1) {
    const code = [];
    const labels = {};
    const fixups = [];
    const emit = (...vals) => { for (const v of vals) code.push(v & 0xff); };
    const write = (addr, val) => emit(0xa9, val, 0x8d, addr & 0xff, (addr >> 8) & 0xff);
    const label = (name) => { labels[name] = code.length; };
    const branch = (op, name) => { emit(op, 0); fixups.push([code.length - 1, name, false]); };
    const jump = (name) => { emit(0x4c, 0, 0); fixups.push([code.length - 2, name, true]); };

    emit(0x78, 0xd8, 0xa2, 0xff, 0x9a); // SEI, CLD, LDX #$ff, TXS
    write(0x2000, 0); write(0x2001, 0); write(0x4017, 0x40);
    emit(0xa9, 0x5a, 0x85, 0x00); // CPU diagnostic mailbox $00 = $5a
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
    out[0] = 0x4e; out[1] = 0x45; out[2] = 0x53; out[3] = 0x1a; // "NES\x1a"
    out[4] = prgBanks;
    out[5] = 1;

    const prg = out.subarray(16, 16 + prgLen);
    prg.fill(0xea);
    prg.set(code, 0);
    // NMI, RESET, IRQ vectors -> $8000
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
      add('fail', '檔案長度小於 16 bytes，不是有效的 iNES 檔案。');
      return {
        validInes: false,
        fm1Compatible: false,
        previewCompatible: false,
        canCleanHeader: false,
        checks
      };
    }

    const hasMagic = bytes[0] === 0x4e && bytes[1] === 0x45 && bytes[2] === 0x53 && bytes[3] === 0x1a;
    if (!hasMagic) {
      add('fail', '檔案開頭不是 "NES\\x1A"（可能壓縮成 .zip 或非標準 .nes 檔）。');
      return {
        validInes: false,
        fm1Compatible: false,
        previewCompatible: false,
        canCleanHeader: false,
        checks
      };
    }
    add('pass', 'iNES 魔數標頭 "NES\\x1A" 正確');

    const prgBanks = bytes[4];
    const chrBanks = bytes[5];
    const flags6 = bytes[6];
    const flags7 = bytes[7];
    const isNes2 = (flags7 & 0x0c) === 0x08;
    const hasBattery = !!(flags6 & 0x02);
    const hasTrainer = !!(flags6 & 0x04);
    const fourScreen = !!(flags6 & 0x08);
    const isVsOrPc10 = (flags7 & 0x03) !== 0;
    const mirroring = (flags6 & 0x01) ? '垂直鏡像 (Vertical)' : '水平鏡像 (Horizontal)';
    const mapper = (flags6 >> 4) | (flags7 & 0xf0);
    const mapperName = MAPPER_NAMES[mapper] || `Mapper ${mapper}`;

    let dirtyTailBytes = 0;
    let tailAscii = '';
    for (let i = 8; i < 16; i++) {
      if (bytes[i] !== 0) dirtyTailBytes++;
      tailAscii += (bytes[i] >= 32 && bytes[i] <= 126) ? String.fromCharCode(bytes[i]) : '.';
    }

    // Check whether a NES 2.0 header actually uses any extended hardware features
    // (submapper/mapper MSB, PRG/CHR size MSB, PRG/CHR RAM, PAL/non-NTSC timing, misc)
    const nes2Extensions = [];
    if (isNes2) {
      if (bytes[8] !== 0) nes2Extensions.push(`Byte 8 子 Mapper/高階 Mapper=0x${bytes[8].toString(16)}`);
      if (bytes[9] !== 0) nes2Extensions.push(`Byte 9 PRG/CHR 擴充容量=0x${bytes[9].toString(16)}`);
      if (bytes[10] !== 0) nes2Extensions.push(`Byte 10 PRG-RAM=0x${bytes[10].toString(16)}`);
      if (bytes[11] !== 0) nes2Extensions.push(`Byte 11 CHR-RAM=0x${bytes[11].toString(16)}`);
      const timing = bytes[12] & 0x03;
      // 0 = NTSC, 2 = Multi-region (NTSC+PAL compatible, e.g. "(World)" dumps)
      if (timing === 1) nes2Extensions.push('Byte 12 為純 PAL 制式 (0x01)');
      else if (timing === 3) nes2Extensions.push('Byte 12 為 Dendy 制式 (0x03)');
      else if ((bytes[12] & 0xfc) !== 0) nes2Extensions.push(`Byte 12 保留位元非零 (0x${bytes[12].toString(16)})`);
      if (bytes[13] !== 0 || bytes[14] !== 0) {
        nes2Extensions.push(`Bytes 13..14 擴充旗標非零`);
      }
      if (bytes[15] !== 0 && bytes[15] !== 1) {
        nes2Extensions.push(`Byte 15 特殊週邊裝置=0x${bytes[15].toString(16)}`);
      }
    }
    const isPlainNes2 = isNes2 && !isVsOrPc10 && nes2Extensions.length === 0;

    const expectedSize = 16 + (hasTrainer ? 512 : 0) + prgBanks * 16384 + chrBanks * 8192;
    const sizeMatch = bytes.length === expectedSize;
    if (sizeMatch) {
      add('pass', `檔案大小與標頭相符（${bytes.length.toLocaleString()} bytes）`);
    } else {
      add('fail', `檔案大小不符：實際 ${bytes.length} bytes，標頭預期 ${expectedSize} bytes`);
    }

    const mapperOk = mapper === 0 || mapper === 3;
    if (mapperOk) {
      add('pass', `Mapper ${mapper}（${mapperName}）為 fm1-nes 原生支援`);
    } else if (mapper === 2) {
      add('warn', `Mapper 2（UxROM）：網頁模擬器可玩，但 fm1-nes 原版驗證器目前僅放行 Mapper 0 / 3`);
    } else {
      add('fail', `Mapper ${mapper}（${mapperName}）：fm1-nes 目前不支援`);
    }

    const prgOk = prgBanks === 1 || prgBanks === 2;
    if (prgOk) {
      add('pass', `PRG ROM = ${prgBanks * 16} KiB（符合 16 / 32 KiB 限制）`);
    } else {
      add('fail', `PRG ROM = ${prgBanks * 16} KiB（fm1-nes 僅支援 16 或 32 KiB）`);
    }

    const chrOk = mapper === 0
      ? chrBanks === 1
      : mapper === 3
        ? (chrBanks === 1 || chrBanks === 2 || chrBanks === 4)
        : false;
    if (chrOk) {
      add('pass', `CHR ROM = ${chrBanks * 8} KiB（符合 Mapper ${mapper} 規範）`);
    } else if (chrBanks === 0) {
      add('fail', '此卡帶使用 CHR RAM（0 KiB CHR ROM），fm1-nes 目前不支援');
    } else {
      add('fail', `CHR ROM = ${chrBanks * 8} KiB（超出 Mapper ${mapper} 規範）`);
    }

    const flagsOk = !hasBattery && !hasTrainer && !fourScreen && (flags7 & 0x0f) === 0;
    if (flagsOk) {
      add('pass', '無 Trainer、無存檔電池、標準 iNES 1.0 標頭');
    } else if (isPlainNes2 && !hasBattery && !hasTrainer && !fourScreen) {
      add('warn', '標頭為現代檔案庫（如 No-Intro）加上的 NES 2.0 標記，但遊戲本體未用到任何 NES 2.0 擴充硬體，可安全轉成標準 iNES 1.0');
    } else {
      const reasons = [];
      if (isNes2) reasons.push(`NES 2.0 格式${nes2Extensions.length ? `（${nes2Extensions.join('、')}）` : ''}`);
      if (isVsOrPc10) reasons.push('VS / PlayChoice-10 機台格式');
      if (hasTrainer) reasons.push('含 512B Trainer');
      if (hasBattery) reasons.push('含電池存檔 SRAM');
      if (fourScreen) reasons.push('4-Screen 鏡像');
      if (!isNes2 && (flags7 & 0x0f)) reasons.push('Flags7 低 4 bit 非零');
      add('fail', `標頭旗標不符 fm1-nes 限制：${reasons.join('、')}`);
    }

    const tailOk = dirtyTailBytes === 0;
    if (tailOk) {
      add('pass', '標頭保留位元組 Bytes 8..15 全為 0x00');
    } else {
      add('warn', `標頭 Bytes 8..15 含有非零資料（"${tailAscii}"），原版 fm1-nes 驗證器會拒絕`);
    }

    const ramBudgetOk = bytes.length <= 65552;
    if (ramBudgetOk) {
      add('pass', `容量 ${(bytes.length / 1024).toFixed(1)} KiB ≤ FM-1 64 KiB RAM 槽位上限（免寫 Flash）`);
    } else {
      add('fail', `容量 ${(bytes.length / 1024).toFixed(1)} KiB 超過 FM-1 64 KiB RAM 槽位上限`);
    }

    const fm1Compatible = sizeMatch && mapperOk && prgOk && chrOk && flagsOk && tailOk && ramBudgetOk;
    // Allow safe one-click header normalization in memory when:
    // (a) Plain NTSC NES 2.0 (no extended hardware features at all, just bit 3 of byte 7 set), OR
    // (b) Legacy iNES 1.0 header with dirty bytes 8..15 (e.g. "DiskDude!")
    const baseHardwareOk = sizeMatch && mapperOk && prgOk && chrOk && !hasBattery && !hasTrainer && !fourScreen && !isVsOrPc10 && ramBudgetOk;
    const canConvertNes2 = baseHardwareOk && isPlainNes2;
    const canCleanLegacy = baseHardwareOk && !isNes2 && (!tailOk || (flags7 & 0x0f) !== 0);
    const canCleanHeader = canConvertNes2 || canCleanLegacy;
    const previewCompatible = sizeMatch && !hasTrainer && (mapper === 0 || mapper === 1 || mapper === 2 || mapper === 3 || mapper === 4);

    return {
      validInes: true,
      fm1Compatible,
      previewCompatible,
      canCleanHeader,
      cleanReason: canConvertNes2 ? 'NES2_PLAIN' : (canCleanLegacy ? 'LEGACY_DIRTY' : null),
      dirtyTailAscii: tailAscii,
      prgKiB: prgBanks * 16,
      chrKiB: chrBanks * 8,
      mapper,
      mapperName,
      mirroring,
      size: bytes.length,
      crc32: crc32(bytes),
      crc32Hex: hex32(crc32(bytes)),
      checks
    };
  }

  function cleanLegacyHeader(bytes) {
    const copy = new Uint8Array(bytes);
    // Clear bytes 7 low nibble (if legacy garbage like DiskDude! touched byte 7) and bytes 8..15
    copy[7] = copy[7] & 0xf0;
    for (let i = 8; i < 16; i++) copy[i] = 0;
    return copy;
  }

  global.FM1Ines = {
    crc32,
    hex32,
    sha256Hex,
    makeDiagnosticRom,
    validateForFm1,
    cleanLegacyHeader
  };
})(window);
