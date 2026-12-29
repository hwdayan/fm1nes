/* Cute minimal controller for FM-1 紅白機小玩家 */
(function (global) {
  'use strict';

  const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const SLOT_TO_PAD = {
    14: { label: '◀', btn: 6 },
    16: { label: '▼', btn: 5 },
    17: { label: '▲', btn: 4 },
    18: { label: '▶', btn: 7 },
    19: { label: 'SEL', btn: 2 },
    22: { label: 'STA', btn: 3 },
    38: { label: 'B', btn: 1 },
    40: { label: 'A', btn: 0 }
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
  let currentReport = null;
  let crop240 = true;
  const slotKeyEls = new Map();

  // 1. Browser USB badge (Desktop WebSerial or Android WebUSB)
  const apiBadge = $('browserApiBadge');
  const transportKind = global.Fm1SerialClient.transportKind();
  if (transportKind === 'serial') {
    apiBadge.textContent = '✨ 電腦 USB 直傳';
    apiBadge.className = 'badge badge-sky';
  } else if (transportKind === 'usb') {
    apiBadge.textContent = '📱 手機 USB 直傳';
    apiBadge.className = 'badge badge-sky';
  } else {
    apiBadge.textContent = '⚠️ 請用 Chrome / Edge';
    apiBadge.className = 'badge badge-sun';
  }

  // 2. NES preview emulator
  const emulator = new global.Fm1NesPreview($('nesCanvas'), (fps) => {
    $('emuFpsLabel').textContent = fps;
  });

  // 3. Cute 27-key FM-1 piano
  function buildFm1Piano() {
    const host = $('fm1Piano');
    const inner = document.createElement('div');
    inner.className = 'piano-inner';

    const whiteKeys = [];
    const blackKeys = [];
    for (let slot = 14; slot <= 40; slot++) {
      const midi = 53 + (slot - 14);
      const note = NOTE_NAMES[midi % 12];
      if (note.includes('#')) {
        blackKeys.push({ slot, note, whiteIndexBefore: whiteKeys.length });
      } else {
        whiteKeys.push({ slot, note });
      }
    }

    const totalWhites = whiteKeys.length;
    for (const wk of whiteKeys) {
      const el = document.createElement('div');
      const pad = SLOT_TO_PAD[wk.slot];
      el.className = 'key-white' + (pad ? ' mapped' : '');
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
    if (slot !== undefined) pressSlot(slot, false);
  });

  buildFm1Piano();

  // 4. Load & auto-normalize ROM cleanly
  function setDockMsg(text, kind = '') {
    const el = $('dockMsg');
    el.textContent = text;
    el.className = 'dock-msg' + (kind ? ` ${kind}` : '');
  }

  function loadRomBytes(bytes, name) {
    let working = new Uint8Array(bytes);
    let report = global.FM1Ines.validateForFm1(working);
    let autoNormalized = false;

    // Automatically clean harmless NES 2.0 / legacy header tags in memory so users never get stuck!
    if (!report.fm1Compatible && report.canCleanHeader) {
      working = global.FM1Ines.cleanLegacyHeader(working);
      report = global.FM1Ines.validateForFm1(working);
      autoNormalized = true;
    }

    currentRomBytes = working;
    currentReport = report;

    const pill = $('romStatusPill');
    const shortName = name.replace(/\.nes$/i, '');
    if (report.fm1Compatible) {
      pill.className = 'rom-pill ok';
      pill.textContent = autoNormalized
        ? `✅ ${shortName}（已自動轉成 FM-1 相容格式！）`
        : `✅ ${shortName}（FM-1 可玩！）`;
    } else if (report.previewCompatible) {
      pill.className = 'rom-pill warn';
      pill.textContent = `😅 ${shortName}（網頁可玩，但 Mapper ${report.mapper} 尚不支援 FM-1）`;
    } else {
      pill.className = 'rom-pill err';
      pill.textContent = `❌ ${shortName}（格式不符，請選 .nes 檔案）`;
    }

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
        $('btnEmuToggle').disabled = true;
        $('btnEmuReset').disabled = true;
      }
    } else {
      emulator.stop();
      $('canvasOverlay').classList.remove('hidden');
      $('btnEmuToggle').disabled = true;
      $('btnEmuReset').disabled = true;
    }

    updateTransferButton();
  }

  // Drag & drop anywhere on console card + buttons
  const dropzone = $('dropzone');
  const fileInput = $('fileInput');
  $('btnPickRom').addEventListener('click', () => fileInput.click());
  $('canvasOverlay').addEventListener('click', () => fileInput.click());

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
    loadRomBytes(global.FM1Ines.makeDiagnosticRom(1), '測試卡帶');
  });

  // Emulator controls
  $('btnEmuToggle').addEventListener('click', () => {
    if (emulator.running) {
      emulator.stop();
      $('btnEmuToggle').textContent = '▶ 繼續';
    } else {
      emulator.start();
      $('btnEmuToggle').textContent = '⏸ 暫停';
    }
  });

  $('btnEmuReset').addEventListener('click', () => emulator.reset());

  $('btnCropToggle').addEventListener('click', () => {
    crop240 = !crop240;
    $('canvasWrap').classList.toggle('crop-240', crop240);
    $('btnCropToggle').textContent = crop240 ? '🖼 240×240' : '🖼 完整畫面';
    $('screenModeLabel').textContent = crop240 ? 'FM-1 螢幕預覽' : '完整紅白機畫面';
  });

  let muted = false;
  $('btnMute').addEventListener('click', () => {
    muted = !muted;
    emulator.setMuted(muted);
    $('btnMute').textContent = muted ? '🔇' : '🔊';
  });

  $('volumeSlider').addEventListener('input', (e) => {
    emulator.setVolume(Number(e.target.value) / 100);
  });

  // 5. WebSerial dock
  const serialLogEl = $('serialLog');
  function appendLog(tag, msg) {
    const ts = new Date().toLocaleTimeString('zh-Hant', { hour12: false });
    serialLogEl.textContent += `[${ts}] ${tag.padEnd(4)} | ${msg}\n`;
    serialLogEl.scrollTop = serialLogEl.scrollHeight;
  }

  const serialClient = new global.Fm1SerialClient({
    onLog: appendLog,
    onState(connected) {
      $('btnSerialConnect').classList.toggle('hidden', connected);
      $('btnSerialDisconnect').classList.toggle('hidden', !connected);
      document.querySelectorAll('.drawer-links button[data-cmd]').forEach((b) => { b.disabled = !connected; });
      if (connected) {
        setDockMsg('🔍 正在確認 FM-1 專用韌體...');
      } else {
        setDockMsg('接上 USB 線點「連接 FM-1」，傳完就能拔線帶著玩！');
      }
      updateTransferButton();
    },
    onCapability(mode) {
      if (mode === 'RAM-ROM') {
        setDockMsg('✅ 已確認紅白機專用韌體！點右邊按鈕送進 FM-1 開玩 🎮', 'ok');
      } else if (mode === 'VERIFY-ONLY' || mode === 'UNSUPPORTED') {
        setDockMsg('🛡️ 這台裝置還沒裝「紅白機專用韌體」喔！已自動鎖定傳送以保護原機，請先用 M-Flasher 備份並刷入專用 .fwsc。', 'err');
      }
      updateTransferButton();
    }
  });

  function updateTransferButton() {
    const ready = serialClient.connected && serialClient.mode === 'RAM-ROM' &&
      currentRomBytes && currentReport && currentReport.fm1Compatible;
    $('btnTransferRom').disabled = !ready;
  }

  $('btnSerialConnect').addEventListener('click', async () => {
    try {
      await serialClient.connect();
    } catch (err) {
      setDockMsg(`連線失敗：${err.message}`, 'err');
      appendLog('ERR', err.message);
    }
  });

  $('btnSerialDisconnect').addEventListener('click', () => serialClient.disconnect());

  document.querySelectorAll('.drawer-links button[data-cmd]').forEach((btn) => {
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

    btn.disabled = true;
    pWrap.classList.remove('hidden');
    pBar.style.width = '0%';
    setDockMsg('🚀 傳送遊戲中，請先不要拔線喔...');

    try {
      const res = await serialClient.transferRom(currentRomBytes, (sent, total) => {
        const pct = Math.round((sent / total) * 100);
        pBar.style.width = `${pct}%`;
        setDockMsg(`🚀 傳送中 ${pct}%...`);
      });
      pBar.style.width = '100%';
      setDockMsg(
        res.mode === 'RAM-ROM'
          ? '🎉 傳好了！FM-1 已經開玩，現在可以拔掉 USB 線囉！'
          : '✅ 驗證傳送完成！',
        'ok'
      );
    } catch (err) {
      setDockMsg(`😅 傳送中斷了：${err.message}（再試一次就好）`, 'err');
      appendLog('ERR', err.message);
    } finally {
      updateTransferButton();
    }
  });

  $('btnClearLog').addEventListener('click', () => { serialLogEl.textContent = ''; });
  appendLog('SYS', 'FM-1 紅白機小玩家就緒！');
})(window);
