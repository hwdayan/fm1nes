/* WebSerial client for Keitark/fm1-nes USB CDC diagnostic & RAM-ROM transport.
 * Wire contract (firmware/usb-diag/protocol.c):
 *   - LF-only ('\n') line termination. NEVER send '\r' (CR causes fail-closed abort).
 *   - Max DATA chunk = 128 raw bytes (256 hex chars -> line length 270 <= 270).
 *   - SAFETY LOCK: This client NEVER emits COMMIT or UBOOT CONFIRM automatically.
 */
(function (global) {
  'use strict';

  // 20 raw bytes -> "ROMDATA 00000000 <40 hex>\n" = 58 bytes total (< 64B single USB Bulk OUT packet, no ZLP/split)
  const MAX_CHUNK_BYTES = 20;

  class Fm1SerialClient {
    constructor(handlers) {
      this.onLog = handlers.onLog || (() => {});
      this.onState = handlers.onState || (() => {});
      this.onCapability = handlers.onCapability || (() => {});

      this.port = null;
      this.reader = null;
      this.writer = null;
      this.connected = false;
      this.rxBuf = '';
      this.pendingResolvers = [];
      this.mode = 'UNKNOWN'; // UNKNOWN | VERIFY-ONLY | RAM-ROM
      this.encoder = new TextEncoder();
      this.decoder = new TextDecoder();
    }

    static isSupported() {
      return typeof navigator !== 'undefined' && 'serial' in navigator;
    }

    async connect() {
      if (!Fm1SerialClient.isSupported()) {
        throw new Error('目前瀏覽器不支援 WebSerial，請使用桌面版 Google Chrome 或 Microsoft Edge。');
      }
      this.port = await navigator.serial.requestPort();
      await this.port.open({ baudRate: 115200 });
      this.writer = this.port.writable.getWriter();
      this.reader = this.port.readable.getReader();
      this.connected = true;
      this.mode = 'UNKNOWN';
      this.onState(true);
      this.onLog('SYS', '已建立 USB CDC 連線（LF-only 安全模式）');
      this._readLoop();
      // Auto-probe firmware identity safely via HELLO
      try {
        await this.sendCommand('HELLO', 1500, (l) => l.startsWith('FM1DIAG/1'));
      } catch (e) {
        this.onLog('WARN', '未收到 HELLO 回應（若剛插上線請手動再點一次 HELLO）');
      }
    }

    async disconnect() {
      this.connected = false;
      try { if (this.reader) { await this.reader.cancel(); this.reader.releaseLock(); } } catch (_) {}
      try { if (this.writer) { this.writer.releaseLock(); } } catch (_) {}
      try { if (this.port) { await this.port.close(); } } catch (_) {}
      this.reader = null;
      this.writer = null;
      this.port = null;
      this.mode = 'UNKNOWN';
      this.onState(false);
      this.onCapability('UNKNOWN', null);
      this.onLog('SYS', '已中斷 USB 連線');
    }

    async _readLoop() {
      try {
        while (this.connected && this.reader) {
          const { value, done } = await this.reader.read();
          if (done) break;
          if (!value) continue;
          this.rxBuf += this.decoder.decode(value, { stream: true });
          let idx;
          while ((idx = this.rxBuf.indexOf('\n')) !== -1) {
            const line = this.rxBuf.slice(0, idx).replace(/\r/g, '');
            this.rxBuf = this.rxBuf.slice(idx + 1);
            this._handleLine(line);
          }
        }
      } catch (err) {
        if (this.connected) {
          this.onLog('ERR', `連線中斷：${err.message}`);
          await this.disconnect();
        }
      }
    }

    _handleLine(line) {
      if (!line) return;
      // Avoid flooding DOM with hundreds of OK ROMDATA lines during upload
      if (!line.startsWith('OK ROMDATA ') && !line.startsWith('OK DATA ')) {
        this.onLog('RX', line);
      }

      if (line.startsWith('FM1DIAG/1')) {
        if (line.includes('RAM-ROM=READY')) {
          this.mode = 'RAM-ROM';
          this.onCapability('RAM-ROM', line);
        } else {
          this.mode = 'VERIFY-ONLY';
          this.onCapability('VERIFY-ONLY', line);
        }
      }

      // Skip periodic heartbeat comments when waiting for command replies
      if (line.startsWith('# ')) return;
      for (let i = 0; i < this.pendingResolvers.length; i++) {
        const entry = this.pendingResolvers[i];
        if (!entry.matcher || entry.matcher(line)) {
          this.pendingResolvers.splice(i, 1);
          entry.resolve(line);
          return;
        }
      }
    }

    async sendCommand(cmd, timeoutMs = 3000, matcher = null, quiet = false) {
      if (!this.connected || !this.writer) {
        throw new Error('尚未連接 FM-1');
      }
      // Hard safety guard: never allow COMMIT or UBOOT CONFIRM from web UI
      const trimmed = cmd.replace(/[\r\n]/g, '');
      if (/^(COMMIT|UBOOT\s+CONFIRM)/i.test(trimmed)) {
        throw new Error('安全鎖定：本網頁禁止傳送 COMMIT 或 UBOOT CONFIRM');
      }

      if (!quiet) this.onLog('TX', trimmed);
      const replyPromise = new Promise((resolve, reject) => {
        const entry = {
          matcher,
          resolve: (line) => {
            clearTimeout(timer);
            resolve(line);
          }
        };
        const timer = setTimeout(() => {
          const idx = this.pendingResolvers.indexOf(entry);
          if (idx >= 0) this.pendingResolvers.splice(idx, 1);
          reject(new Error(`指令逾時：${trimmed.slice(0, 32)}`));
        }, timeoutMs);
        this.pendingResolvers.push(entry);
      });

      // Strictly LF-only ('\n') in a single <=60-byte USB packet (no multi-packet burst race)
      const payload = this.encoder.encode(trimmed + '\n');
      await this.writer.write(payload);
      return replyPromise;
    }

    async transferRom(bytes, onProgress) {
      if (!this.connected) throw new Error('請先連接 FM-1');
      const total = bytes.length;
      const crcHex = global.FM1Ines.hex32(global.FM1Ines.crc32(bytes));
      const lenHex = global.FM1Ines.hex32(total);
      const isOkOrErr = (prefix) => (line) => line.startsWith(prefix) || line.startsWith('ERR ');

      // 1. Always stop running NES first so CPU is 100% idle and USB CDC is clean
      try {
        await this.sendCommand('TEST STOP', 2000, isOkOrErr('OK TEST'));
      } catch (_) {}

      for (let attempt = 0; attempt < 20; attempt++) {
        await new Promise((r) => setTimeout(r, 120));
        try {
          const st = await this.sendCommand('TEST STATUS', 1500, (l) => l.startsWith('TEST STATUS '));
          if (st.includes('busy=0')) break;
        } catch (_) {
          break;
        }
      }
      // Flush any remaining queued peripheral event lines
      await new Promise((r) => setTimeout(r, 250));

      // 2. Always verify firmware capability via HELLO before deciding mode
      if (this.mode !== 'RAM-ROM') {
        for (let attempt = 0; attempt < 3; attempt++) {
          try {
            await this.sendCommand('HELLO', 2000, (l) => l.startsWith('FM1DIAG/1'));
            break;
          } catch (_) {
            await new Promise((r) => setTimeout(r, 200));
          }
        }
      }

      const isRamRom = this.mode === 'RAM-ROM';
      if (!isRamRom) {
        this.onLog('WARN', '目前裝置未回報 RAM-ROM=READY，將執行安全驗證傳輸 (VERIFY-ONLY)');
      } else {
        this.onLog('SYS', `開始寫入 FM-1 64 KiB RAM 槽位（${total.toLocaleString()} bytes，CRC=0x${crcHex}）...`);
      }

      const beginCmd = isRamRom
        ? `ROMBEGIN ${lenHex} ${crcHex}`
        : `BEGIN ${lenHex} ${crcHex}`;
      const dataPrefix = isRamRom ? 'ROMDATA' : 'DATA';
      const endCmd = isRamRom ? 'ROMEND' : 'END';
      const beginOk = isRamRom ? 'OK ROMBEGIN' : 'OK BEGIN';
      const dataOk = isRamRom ? 'OK ROMDATA ' : 'OK DATA ';
      const endOk = isRamRom ? 'OK ROMEND' : 'OK VERIFIED';

      const beginResp = await this.sendCommand(beginCmd, 3000, isOkOrErr(beginOk));
      if (!beginResp.startsWith('OK ')) {
        throw new Error(`裝置拒絕開始傳輸：${beginResp}`);
      }

      let chunkIdx = 0;
      for (let off = 0; off < total; off += MAX_CHUNK_BYTES) {
        const end = Math.min(off + MAX_CHUNK_BYTES, total);
        let hex = '';
        for (let i = off; i < end; i++) {
          hex += bytes[i].toString(16).padStart(2, '0');
        }
        const cmd = `${dataPrefix} ${global.FM1Ines.hex32(off)} ${hex}`;
        let resp;
        try {
          resp = await this.sendCommand(cmd, 4000, isOkOrErr(dataOk), true);
        } catch (err) {
          // Probe device state so we immediately see if FM-1 is alive or dropped a byte
          this.onLog('WARN', `在 0x${global.FM1Ines.hex32(off)} 逾時，正在查詢 FM-1 狀態...`);
          try {
            await this.writer.write(this.encoder.encode('\n'));
            await new Promise((r) => setTimeout(r, 80));
            await this.sendCommand('ROMSTATUS', 1500, (l) => l.startsWith('ROMSTATUS'));
          } catch (_) {
            this.onLog('ERR', '裝置無回應（USB CDC 可能已斷線或重開）');
          }
          throw err;
        }
        if (!resp.startsWith('OK ')) {
          throw new Error(`傳輸中斷於 0x${global.FM1Ines.hex32(off)}：${resp}`);
        }
        chunkIdx++;
        if (chunkIdx % 128 === 0 || end === total) {
          this.onLog('INFO', `已寫入 ${end.toLocaleString()} / ${total.toLocaleString()} bytes`);
        }
        if (onProgress) onProgress(end, total);
      }

      const endResp = await this.sendCommand(endCmd, 4000, isOkOrErr(endOk));
      if (!endResp.startsWith('OK ')) {
        throw new Error(`CRC 校驗失敗：${endResp}`);
      }

      if (isRamRom) {
        await this.sendCommand('TEST NES', 3000, isOkOrErr('OK TEST'));
      }
      return { mode: this.mode, reply: endResp };
    }
  }

  global.Fm1SerialClient = Fm1SerialClient;
})(window);
