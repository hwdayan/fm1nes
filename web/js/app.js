/* Main UI controller for FM-1 NES Web Workbench */
(function (global) {
  'use strict';

  // Exact 27-key layout of M-VAVE FM-1: MIDI 53 (F3) .. MIDI 79 (G5), slots 14..40.
  // Mapped pad slots from fm1-nes/firmware/nes/src/fm1_stock_keys.c:
  // A=40 (high G), B=38 (high F), Select=19 (first A#), Start=22 (first C#),
  // Up=17 (first G#), Down=16 (first G), Left=14 (lowest F), Right=18 (first A).
  const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const SLOT_TO_PAD = {
    14: { label: '◀', name: 'LEFT', btn: 6 },
    16: { label: '▼', name: 'DOWN', btn: 5 },
    17: { label: '▲', name: 'UP', btn: 4 },
    18: { label: '▶', name: 'RIGHT', btn: 7 },
    19: { label: 'SEL', name: 'SELECT', btn: 2 },
    22: { label: 'STA', name: 'START', btn: 3 },
    38: { label: 'B', name: 'B', btn: 1 },
    40: { label: 'A', name: 'A', btn: 0 }
  };

  const KEYBOARD_TO_SLOT = {
    ArrowLeft: 14, KeyA: 14,
    ArrowDown: 16, KeyS: 16,
    ArrowUp: 17, KeyW: 17,
    ArrowRight: 18, KeyD: 18,
    ShiftLeft: 19, ShiftRight: 19,
    Enter: 22,
    KeyX: 38, KeyJ: 38,
    KeyZ: 40, KeyK: 40
  };

  const $ = (id) => document.getElementById(id);

  let currentRomBytes = null;
  let currentRomName = '';
  let currentReport = null;
  let crop240 = true;

  const slotKeyEls = new Map();

  // 1. Initialize browser API status badge
  const apiBadge = $('browserApiBadge');
  if (global.Fm1SerialClient.isSupported()) {
    apiBadge.textContent = '✅ WebSerial 可用';
    apiBadge.className = 'pill pill-safe';
  } else {
    apiBadge.textContent = '⚠️ 需 Chrome / Edge 才能連 USB';
    apiBadge.className = 'pill pill-warn';
  }

  // 2. Initialize NES preview emulator
  const emulator = new global.Fm1NesPreview($('nesCanvas'), (fps) => {
    $('emuFpsLabel').textContent = fps;
  });

  // 3. Build interactive 27-key M-VAVE FM-1 piano keyboard
  function buildFm1Piano() {
    const host = $('fm1Piano');
    const inner = document.createElement('div');
    inner.className = 'piano-inner';

    const whiteKeys = [];
    const blackKeys = [];
    for (let slot = 14; slot <= 40; slot++) {
      const midi = 53 + (slot - 14);
      const note = NOTE_NAMES[midi % 12];
      const isBlack = note.includes('#');
      if (isBlack) {
        blackKeys.push({ slot, note, whiteIndexBefore: whiteKeys.length });
      } else {
        whiteKeys.push({ slot, note });
      }
    }

    const totalWhites = whiteKeys.length; // 16 white keys from F to high G
    for (const wk of whiteKeys) {
      const el = document.createElement('div');
      const pad = SLOT_TO_PAD[wk.slot];
      el.className = 'key-white' + (pad ? ' mapped' : '');
      el.dataset.slot = String(wk.slot);
      el.innerHTML = pad
        ? `<span class="key-pad-tag">${pad.label}</span><span>${wk.note}</span>`
        : `<span>${wk.note}</span>`;
      bindPianoKey(el, wk.slot, pad);
      inner.appendChild(el);
      slotKeyEls.set(wk.slot, el);
    }

    for (const bk of blackKeys) {
      const el = document.createElement('div');
      const pad = SLOT_TO_PAD[bk.slot];
      el.className = 'key-black' + (pad ? ' mapped' : '');
      el.style.left = `${(bk.whiteIndexBefore / totalWhites) * 100}%`;
      el.dataset.slot = String(bk.slot);
      el.innerHTML = pad
        ? `<span class="key-pad-tag">${pad.label}</span><span>${bk.note}</span>`
        : `<span>${bk.note}</span>`;
      bindPianoKey(el, bk.slot, pad);
      inner.appendChild(el);
      slotKeyEls.set(bk.slot, el);
    }

    host.innerHTML = '';
    host.appendChild(inner);
  }

  function pressSlot(slot, down) {
    const el = slotKeyEls.get(slot);
    if (el) el.classList.toggle('pressed', down);
    const pad = SLOT_TO_PAD[slot];
    if (pad) emulator.setButton(pad.btn, down);
  }

  function bindPianoKey(el, slot, pad) {
    if (!pad) return;
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      pressSlot(slot, true);
    });
    const up = () => pressSlot(slot, false);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }

  window.addEventListener('keydown', (e) => {
    if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
    const slot = KEYBOARD_TO_SLOT[e.code];
    if (slot !== undefined && currentRomBytes) {
      e.preventDefault();
      pressSlot(slot, true);
    }
  });

  window.addEventListener('keyup', (e) => {
    const slot = KEYBOARD_TO_SLOT[e.code];
    if (slot !== undefined) {
      pressSlot(slot, false);
    }
  });

  buildFm1Piano();

  // 4. ROM loading & validation UI
  async function loadRomBytes(bytes, name) {
    currentRomBytes = new Uint8Array(bytes);
    currentRomName = name;
    const report = global.FM1Ines.validateForFm1(currentRomBytes);
    currentReport = report;
    const sha = await global.FM1Ines.sha256Hex(currentRomBytes);

    $('validationBox').classList.remove('hidden');
    const banner = $('validationBanner');
    if (report.fm1Compatible) {
      banner.className = 'validation-banner banner-ok';
      banner.textContent = `✅ 通過 FM-1 嚴格驗證：「${name}」符合 fm1-nes 格式與 64 KiB RAM 上限！`;
    } else if (report.canCleanHeader) {
      banner.className = 'validation-banner banner-warn';
      banner.textContent = report.cleanReason === 'NES2_PLAIN'
        ? `⚠️ 「${name}」遊戲本體相容，但使用了現代檔案庫的 NES 2.0 標頭；點下方按鈕即可安全轉為標準 iNES 1.0！`
        : `⚠️ 「${name}」核心結構相容，但舊版 iNES 標頭含有雜訊，可點下方按鈕清除記憶體副本。`;
    } else if (report.previewCompatible) {
      banner.className = 'validation-banner banner-warn';
      banner.textContent = `⚠️ 「${name}」可在網頁試玩，但未通過 fm1-nes 硬體限制（請見下方詳細檢查）。`;
    } else {
      banner.className = 'validation-banner banner-err';
      banner.textContent = `❌ 「${name}」驗證未通過，不適合傳送到 FM-1。`;
    }

    // Dirty header / plain NES 2.0 cleanup prompt
    const dirtyBar = $('dirtyHeaderBar');
    if (report.canCleanHeader) {
      dirtyBar.classList.remove('hidden');
      if (report.cleanReason === 'NES2_PLAIN') {
        $('dirtyHeaderTitle').textContent = '偵測到純 NTSC 的 NES 2.0 標記（No-Intro 常見格式）';
        $('dirtyHeaderDetail').textContent =
          '遊戲本體就是標準 1985 NROM/CNROM，完全沒用到 NES 2.0 擴充硬體（僅 Byte 7 標記為 0x08）。可一鍵轉成標準 iNES 1.0 副本（不改原檔）。';
        $('btnCleanHeader').textContent = '✨ 轉為標準 iNES 1.0 副本';
      } else {
        $('dirtyHeaderTitle').textContent = '偵測到舊版標頭雜訊（Bytes 8..15 非零）';
        $('dirtyHeaderDetail').textContent =
          `Bytes 8..15 內容為 "${report.dirtyTailAscii}"（常見於早期轉檔工具殘留）。清除只影響瀏覽器內副本，不會改動你的原始檔案。`;
        $('btnCleanHeader').textContent = '✨ 清除記憶體副本標頭雜訊';
      }
    } else {
      dirtyBar.classList.add('hidden');
    }

    // Metadata grid
    const grid = $('romMetaGrid');
    const items = report.validInes ? [
      ['檔案名稱', name],
      ['大小 / RAM 預算', `${report.size.toLocaleString()} B / 65,552 B`],
      ['Mapper', `${report.mapper} (${report.mapperName.split('（')[0]})`],
      ['PRG / CHR', `${report.prgKiB} KiB / ${report.chrKiB} KiB`],
      ['鏡像方式', report.mirroring],
      ['CRC-32 (USB 校驗)', `0x${report.crc32Hex}`],
      ['SHA-256 (前 16 碼)', `${sha.slice(0, 16)}…`]
    ] : [
      ['檔案名稱', name],
      ['檔案大小', `${bytes.length.toLocaleString()} B`]
    ];
    grid.innerHTML = items.map(([k, v]) =>
      `<div class="meta-item"><div class="meta-label">${k}</div><div class="meta-val">${v}</div></div>`
    ).join('');

    // Check list
    $('checkList').innerHTML = report.checks.map((c) => {
      const icon = c.status === 'pass' ? '✅' : c.status === 'warn' ? '⚠️' : '❌';
      return `<li class="${c.status}">${icon} ${c.text}</li>`;
    }).join('');

    // Load into live browser preview emulator
    if (report.previewCompatible) {
      try {
        emulator.loadRom(currentRomBytes);
        $('canvasOverlay').classList.add('hidden');
        $('btnEmuToggle').disabled = false;
        $('btnEmuReset').disabled = false;
        emulator.start();
        $('btnEmuToggle').textContent = '⏸ 暫停';
      } catch (err) {
        $('canvasOverlay').classList.remove('hidden');
        $('canvasOverlay').textContent = `網頁模擬器載入失敗：${err.message}`;
        $('btnEmuToggle').disabled = true;
        $('btnEmuReset').disabled = true;
      }
    } else {
      emulator.stop();
      $('canvasOverlay').classList.remove('hidden');
      $('canvasOverlay').textContent = '此檔案無法在內建模擬器預覽（格式無效或不支援）';
      $('btnEmuToggle').disabled = true;
      $('btnEmuReset').disabled = true;
    }

    updateTransferButton();
  }

  // Drag & drop + file picker
  const dropzone = $('dropzone');
  const fileInput = $('fileInput');
  dropzone.addEventListener('click', () => fileInput.click());
  dropzone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInput.click(); }
  });
  dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.classList.add('dragover'); });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    const file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) readUserFile(file);
  });
  fileInput.addEventListener('change', () => {
    const file = fileInput.files && fileInput.files[0];
    if (file) readUserFile(file);
    fileInput.value = '';
  });

  function readUserFile(file) {
    const reader = new FileReader();
    reader.onload = () => loadRomBytes(new Uint8Array(reader.result), file.name);
    reader.readAsArrayBuffer(file);
  }

  $('btnLoadDiag').addEventListener('click', () => {
    const diag = global.FM1Ines.makeDiagnosticRom(1);
    loadRomBytes(diag, 'diagnostic.nes (fm1-nes 原廠診斷卡帶)');
  });

  $('btnCleanHeader').addEventListener('click', () => {
    if (!currentRomBytes) return;
    const cleaned = global.FM1Ines.cleanLegacyHeader(currentRomBytes);
    loadRomBytes(cleaned, currentRomName.replace(/ \(已清理標頭\)$/, '') + ' (已清理標頭)');
  });

  // Emulator buttons
  $('btnEmuToggle').addEventListener('click', () => {
    if (emulator.running) {
      emulator.stop();
      $('btnEmuToggle').textContent = '▶ 繼續試玩';
    } else {
      emulator.start();
      $('btnEmuToggle').textContent = '⏸ 暫停';
    }
  });

  $('btnEmuReset').addEventListener('click', () => emulator.reset());

  $('btnCropToggle').addEventListener('click', () => {
    crop240 = !crop240;
    $('canvasWrap').classList.toggle('crop-240', crop240);
    $('btnCropToggle').textContent = crop240 ? '🖥 螢幕：FM-1 240×240' : '🖥 螢幕：完整 256×240';
    $('screenModeLabel').textContent = crop240
      ? 'FM-1 LCD 預覽 (240×240 居中裁切)'
      : '完整 NES 輸出 (256×240)';
  });

  let muted = false;
  $('btnMute').addEventListener('click', () => {
    muted = !muted;
    emulator.setMuted(muted);
    $('btnMute').textContent = muted ? '🔇 音效：靜音' : '🔊 音效：開啟';
  });

  $('volumeSlider').addEventListener('input', (e) => {
    emulator.setVolume(Number(e.target.value) / 100);
  });

  // 5. WebSerial Panel
  const serialLogEl = $('serialLog');
  function appendLog(tag, msg) {
    const ts = new Date().toLocaleTimeString('zh-Hant', { hour12: false });
    serialLogEl.textContent += `[${ts}] ${tag.padEnd(4)} | ${msg}\n`;
    serialLogEl.scrollTop = serialLogEl.scrollHeight;
  }

  const serialClient = new global.Fm1SerialClient({
    onLog: appendLog,
    onState(connected) {
      const dot = $('serialDot');
      dot.textContent = connected ? '已連線' : '未連線';
      dot.classList.toggle('connected', connected);
      $('btnSerialConnect').disabled = connected;
      $('btnSerialDisconnect').disabled = !connected;
      document.querySelectorAll('.quick-cmds button').forEach((b) => { b.disabled = !connected; });
      updateTransferButton();
    },
    onCapability(mode, banner) {
      const box = $('deviceCapBox');
      if (mode === 'RAM-ROM') {
        box.innerHTML = `✅ 偵測到 <strong>Plan A 動態 RAM 載入韌體</strong>（零 Flash 寫入）。可直接把通過驗證的 <code>.nes</code> 送進 FM-1 RAM 開玩！`;
      } else if (mode === 'VERIFY-ONLY') {
        box.innerHTML = `ℹ️ 偵測到 <strong>原版 <code>fm1-nes</code> 韌體（VERIFY-ONLY）</strong>。可測試安全 CRC-32 傳檔校驗（不會寫入 Flash，亦不會替換內建遊戲；需刷入後續 Plan A 雲端編譯韌體才能即時換遊戲）。`;
      } else {
        box.innerHTML = `尚未偵測裝置。連線後請點 <code>HELLO</code> 辨識韌體模式。`;
      }
      if (banner) appendLog('INFO', `已識別模式：${mode}`);
      updateTransferButton();
    }
  });

  function updateTransferButton() {
    const btn = $('btnTransferRom');
    const ready = serialClient.connected && currentRomBytes && currentReport && currentReport.fm1Compatible;
    btn.disabled = !ready;
    if (serialClient.mode === 'RAM-ROM') {
      btn.textContent = '🚀 傳送到 FM-1 RAM 並立即開玩（零 Flash 寫入）';
    } else {
      btn.textContent = '🧪 執行安全傳輸 CRC 驗證（BEGIN / DATA / END）';
    }
  }

  $('btnSerialConnect').addEventListener('click', async () => {
    try {
      await serialClient.connect();
    } catch (err) {
      appendLog('ERR', err.message);
    }
  });

  $('btnSerialDisconnect').addEventListener('click', () => serialClient.disconnect());

  document.querySelectorAll('.quick-cmds button').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await serialClient.sendCommand(btn.dataset.cmd, 2000);
      } catch (err) {
        appendLog('ERR', err.message);
      }
    });
  });

  $('btnTransferRom').addEventListener('click', async () => {
    if (!currentRomBytes || !currentReport || !currentReport.fm1Compatible) return;
    const btn = $('btnTransferRom');
    const pWrap = $('progressWrap');
    const pBar = $('progressBar');
    const pText = $('progressText');

    btn.disabled = true;
    pWrap.classList.remove('hidden');
    pBar.style.width = '0%';
    pText.textContent = '開始傳輸...';

    try {
      const res = await serialClient.transferRom(currentRomBytes, (sent, total) => {
        const pct = Math.round((sent / total) * 100);
        pBar.style.width = `${pct}%`;
        pText.textContent = `${sent.toLocaleString()} / ${total.toLocaleString()} bytes (${pct}%)`;
      });
      pText.textContent = res.mode === 'RAM-ROM'
        ? `✅ 傳輸與 CRC 驗證完成，已啟動 FM-1 遊戲！（未寫入 Flash）`
        : `✅ 安全傳輸驗證通過：${res.reply}`;
      appendLog('DONE', pText.textContent);
    } catch (err) {
      pText.textContent = `❌ 傳輸失敗：${err.message}`;
      appendLog('ERR', err.message);
    } finally {
      updateTransferButton();
    }
  });

  $('btnClearLog').addEventListener('click', () => { serialLogEl.textContent = ''; });

  // 6. Persist 4-layer safety checklist in localStorage
  const CHK_STORAGE_KEY = 'fm1_nes_safety_checklist_v1';
  let savedChecks = {};
  try { savedChecks = JSON.parse(localStorage.getItem(CHK_STORAGE_KEY) || '{}'); } catch (_) {}

  document.querySelectorAll('#safetyChecklist input[type="checkbox"]').forEach((cb) => {
    const key = cb.dataset.chk;
    cb.checked = !!savedChecks[key];
    cb.addEventListener('change', () => {
      savedChecks[key] = cb.checked;
      try { localStorage.setItem(CHK_STORAGE_KEY, JSON.stringify(savedChecks)); } catch (_) {}
    });
  });

  appendLog('SYS', 'FM-1 NES Web Workbench 就緒。可先拖放 .nes 檔或載入內建診斷卡帶測試！');
})(window);
