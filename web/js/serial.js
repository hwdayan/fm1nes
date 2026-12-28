/* WebSerial client for Keitark/fm1-nes USB CDC diagnostic & RAM-ROM transport.
 * Wire contract (firmware/usb-diag/protocol.c):
 *   - LF-only ('\n') line termination. NEVER send '\r' (CR causes fail-closed abort).
 *   - Max DATA chunk = 128 raw bytes (256 hex chars -> line length 270 <= 270).
 *   - SAFETY LOCK: This client NEVER emits COMMIT or UBOOT CONFIRM automatically.
 */
(function (global) {
  'use strict';

  const MAX_CHUNK_BYTES = 128;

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
        await this.sendCommand('HELLO', 1500);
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
      this.onLog('RX', line);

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
      if (this.pendingResolvers.length > 0) {
        const resolver = this.pendingResolvers.shift();
        resolver(line);
      }
    }

    async sendCommand(cmd, timeoutMs = 2000) {
      if (!this.connected || !this.writer) {
        throw new Error('尚未連接 FM-1');
      }
      // Hard safety guard: never allow COMMIT or UBOOT CONFIRM from web UI
      const trimmed = cmd.replace(/[\r\n]/g, '');
      if (/^(COMMIT|UBOOT\s+CONFIRM)/i.test(trimmed)) {
        throw new Error('安全鎖定：本網頁禁止傳送 COMMIT 或 UBOOT CONFIRM');
      }

      this.onLog('TX', trimmed);
      const replyPromise = new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          const idx = this.pendingResolvers.indexOf(onLine);
          if (idx >= 0) this.pendingResolvers.splice(idx, 1);
          reject(new Error(`指令逾時：${trimmed}`));
        }, timeoutMs);
        const onLine = (line) => {
          clearTimeout(timer);
          resolve(line);
        };
        this.pendingResolvers.push(onLine);
      });

      // Strictly LF-only ('\n')
      await this.writer.write(this.encoder.encode(trimmed + '\n'));
      return replyPromise;
    }

    async transferRom(bytes, onProgress) {
      if (!this.connected) throw new Error('請先連接 FM-1');
      const total = bytes.length;
      const crcHex = global.FM1Ines.hex32(global.FM1Ines.crc32(bytes));
      const lenHex = global.FM1Ines.hex32(total);

      // Stop running NES first and wait for worker to become idle (busy=0)
      try {
        await this.sendCommand('TEST STOP', 1500);
      } catch (_) {}

      const isRamRom = this.mode === 'RAM-ROM';
      if (isRamRom) {
        for (let attempt = 0; attempt < 15; attempt++) {
          await new Promise((r) => setTimeout(r, 120));
          try {
            const st = await this.sendCommand('TEST STATUS', 1000);
            if (st.includes('busy=0')) break;
          } catch (_) {
            break;
          }
        }
      }
      const beginCmd = isRamRom
        ? `ROMBEGIN ${lenHex} ${crcHex}`
        : `BEGIN ${lenHex} ${crcHex}`;
      const dataPrefix = isRamRom ? 'ROMDATA' : 'DATA';
      const endCmd = isRamRom ? 'ROMEND' : 'END';

      const beginResp = await this.sendCommand(beginCmd, 2500);
      if (!beginResp.startsWith('OK ')) {
        throw new Error(`裝置拒絕開始傳輸：${beginResp}`);
      }

      for (let off = 0; off < total; off += MAX_CHUNK_BYTES) {
        const end = Math.min(off + MAX_CHUNK_BYTES, total);
        let hex = '';
        for (let i = off; i < end; i++) {
          hex += bytes[i].toString(16).padStart(2, '0');
        }
        const cmd = `${dataPrefix} ${global.FM1Ines.hex32(off)} ${hex}`;
        const resp = await this.sendCommand(cmd, 2500);
        if (!resp.startsWith('OK ')) {
          throw new Error(`傳輸中斷於 0x${global.FM1Ines.hex32(off)}：${resp}`);
        }
        if (onProgress) onProgress(end, total);
      }

      const endResp = await this.sendCommand(endCmd, 3000);
      if (!endResp.startsWith('OK ')) {
        throw new Error(`CRC 校驗失敗：${endResp}`);
      }

      if (isRamRom) {
        await this.sendCommand('TEST NES', 2500);
      }
      return { mode: this.mode, reply: endResp };
    }
  }

  global.Fm1SerialClient = Fm1SerialClient;
})(window);
