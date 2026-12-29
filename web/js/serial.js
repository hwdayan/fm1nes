/* Unified WebSerial (Desktop Chrome/Edge) + WebUSB CDC (Android Chrome) client
 * for FM-1 NES RAM-ROM firmware.
 * Wire contract (firmware/usb-diag/protocol.c & ram_rom.c):
 *   - LF-only ('\n') line termination. NEVER send '\r'.
 *   - 20 raw bytes -> 58-byte line (< 64B USB Bulk OUT packet, no ZLP/split).
 *   - SAFETY LOCK: Only transmits to devices reporting FM1DIAG/1 ... RAM-ROM=READY.
 *     NEVER emits COMMIT or UBOOT CONFIRM.
 */
(function (global) {
  'use strict';

  const MAX_CHUNK_BYTES = 20;
  const FM1_VID = 0x3654;
  const FM1_PID = 0x5155;

  class Fm1SerialClient {
    constructor(handlers) {
      this.onLog = handlers.onLog || (() => {});
      this.onState = handlers.onState || (() => {});
      this.onCapability = handlers.onCapability || (() => {});

      this.transport = null; // 'serial' | 'usb'
      // WebSerial handles
      this.port = null;
      this.reader = null;
      this.writer = null;
      // WebUSB handles
      this.usbDevice = null;
      this.usbCtrlIf = 0;
      this.usbDataIf = 1;
      this.usbEpOut = 2;
      this.usbEpIn = 3;

      this.connected = false;
      this.rxBuf = '';
      this.pendingResolvers = [];
      this.mode = 'UNKNOWN'; // UNKNOWN | VERIFY-ONLY | RAM-ROM | UNSUPPORTED
      this.encoder = new TextEncoder();
      this.decoder = new TextDecoder();
    }

    static transportKind() {
      if (typeof navigator === 'undefined') return null;
      if ('serial' in navigator) return 'serial';
      if ('usb' in navigator) return 'usb';
      return null;
    }

    static isSupported() {
      return Fm1SerialClient.transportKind() !== null;
    }

    async connect() {
      const kind = Fm1SerialClient.transportKind();
      if (!kind) {
        throw new Error('目前瀏覽器不支援 USB 連線，請用電腦版 Chrome / Edge 或 Android Chrome。');
      }
      if (kind === 'serial') {
        await this._connectSerial();
      } else {
        await this._connectWebUsb();
      }

      // Auto-probe firmware identity safely via HELLO (read-only)
      try {
        await this.sendCommand('HELLO', 1800, (l) => l.startsWith('FM1DIAG/1'));
      } catch (e) {
        this.mode = 'UNSUPPORTED';
        this.onCapability('UNSUPPORTED', null);
        this.onLog('WARN', '未偵測到紅白機專用韌體（未收到 FM1DIAG/1 回應）');
      }
    }

    async _connectSerial() {
      this.port = await navigator.serial.requestPort();
      await this.port.open({ baudRate: 115200 });
      this.writer = this.port.writable.getWriter();
      this.reader = this.port.readable.getReader();
      this.transport = 'serial';
      this.connected = true;
      this.mode = 'UNKNOWN';
      this.rxBuf = '';
      this.onState(true);
      this.onLog('SYS', '已透過 WebSerial 連線（電腦模式）');
      this._readLoopSerial();
    }

    async _connectWebUsb() {
      const device = await navigator.usb.requestDevice({
        filters: [
          { vendorId: FM1_VID, productId: FM1_PID },
          { classCode: 0x02 } // CDC Communications Class fallback
        ]
      });
      await device.open();
      if (!device.configuration) {
        await device.selectConfiguration(1);
      }

      // Locate CDC Control (class 0x02) and CDC Data (class 0x0A) interfaces + Bulk endpoints
      let ctrlIf = 0;
      let dataIf = 1;
      let epOut = 2;
      let epIn = 3;
      const ifaces = device.configuration.interfaces || [];
      for (const iface of ifaces) {
        const alt = iface.alternate || (iface.alternates && iface.alternates[0]);
        if (!alt) continue;
        if (alt.interfaceClass === 0x02) {
          ctrlIf = iface.interfaceNumber;
        } else if (alt.interfaceClass === 0x0a) {
          dataIf = iface.interfaceNumber;
          for (const ep of alt.endpoints || []) {
            if (ep.type === 'bulk' && ep.direction === 'out') epOut = ep.endpointNumber;
            if (ep.type === 'bulk' && ep.direction === 'in') epIn = ep.endpointNumber;
          }
        }
      }

      await device.claimInterface(ctrlIf);
      if (dataIf !== ctrlIf) {
        await device.claimInterface(dataIf);
      }

      // Standard CDC ACM SET_LINE_CODING (115200 8N1)
      try {
        await device.controlTransferOut(
          { requestType: 'class', recipient: 'interface', request: 0x20, value: 0, index: ctrlIf },
          new Uint8Array([0x00, 0xc2, 0x01, 0x00, 0x00, 0x00, 0x08])
        );
      } catch (_) {}

      // Standard CDC ACM SET_CONTROL_LINE_STATE (DTR=1, RTS=1 -> activates fm1_cdc_ready!)
      await device.controlTransferOut({
        requestType: 'class',
        recipient: 'interface',
        request: 0x22,
        value: 0x0003,
        index: ctrlIf
      });

      this.usbDevice = device;
      this.usbCtrlIf = ctrlIf;
      this.usbDataIf = dataIf;
      this.usbEpOut = epOut;
      this.usbEpIn = epIn;
      this.transport = 'usb';
      this.connected = true;
      this.mode = 'UNKNOWN';
      this.rxBuf = '';
      this.onState(true);
      this.onLog('SYS', `已透過 WebUSB CDC 連線（Android 模式，EP OUT=${epOut} IN=${epIn}）`);
      this._readLoopWebUsb();
    }

    async disconnect() {
      this.connected = false;
      if (this.transport === 'serial') {
        try { if (this.reader) { await this.reader.cancel(); this.reader.releaseLock(); } } catch (_) {}
        try { if (this.writer) { this.writer.releaseLock(); } } catch (_) {}
        try { if (this.port) { await this.port.close(); } } catch (_) {}
      } else if (this.transport === 'usb' && this.usbDevice) {
        try {
          await this.usbDevice.controlTransferOut({
            requestType: 'class',
            recipient: 'interface',
            request: 0x22,
            value: 0x0000,
            index: this.usbCtrlIf
          });
        } catch (_) {}
        try { await this.usbDevice.releaseInterface(this.usbDataIf); } catch (_) {}
        if (this.usbCtrlIf !== this.usbDataIf) {
          try { await this.usbDevice.releaseInterface(this.usbCtrlIf); } catch (_) {}
        }
        try { await this.usbDevice.close(); } catch (_) {}
      }
      this.reader = null;
      this.writer = null;
      this.port = null;
      this.usbDevice = null;
      this.transport = null;
      this.mode = 'UNKNOWN';
      this.onState(false);
      this.onCapability('UNKNOWN', null);
      this.onLog('SYS', '已中斷 USB 連線');
    }

    _feedBytes(uint8) {
      this.rxBuf += this.decoder.decode(uint8, { stream: true });
      let idx;
      while ((idx = this.rxBuf.indexOf('\n')) !== -1) {
        const line = this.rxBuf.slice(0, idx).replace(/\r/g, '');
        this.rxBuf = this.rxBuf.slice(idx + 1);
        this._handleLine(line);
      }
    }

    async _readLoopSerial() {
      try {
        while (this.connected && this.reader) {
          const { value, done } = await this.reader.read();
          if (done) break;
          if (value) this._feedBytes(value);
        }
      } catch (err) {
        if (this.connected) {
          this.onLog('ERR', `連線中斷：${err.message}`);
          await this.disconnect();
        }
      }
    }

    async _readLoopWebUsb() {
      try {
        while (this.connected && this.usbDevice) {
          const res = await this.usbDevice.transferIn(this.usbEpIn, 64);
          if (!this.connected) break;
          if (res.status === 'ok' && res.data && res.data.byteLength > 0) {
            const bytes = new Uint8Array(res.data.buffer, res.data.byteOffset, res.data.byteLength);
            this._feedBytes(bytes);
          } else if (res.status === 'stall') {
            await this.usbDevice.clearHalt('in', this.usbEpIn);
          }
        }
      } catch (err) {
        if (this.connected) {
          this.onLog('ERR', `WebUSB 連線中斷：${err.message}`);
          await this.disconnect();
        }
      }
    }

    async _writeRaw(bytes) {
      if (this.transport === 'serial') {
        await this.writer.write(bytes);
      } else if (this.transport === 'usb') {
        const res = await this.usbDevice.transferOut(this.usbEpOut, bytes);
        if (res.status !== 'ok') {
          throw new Error(`WebUSB 寫入失敗 (${res.status})`);
        }
      } else {
        throw new Error('尚未連接 FM-1');
      }
    }

    _handleLine(line) {
      if (!line) return;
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
      if (!this.connected) {
        throw new Error('尚未連接 FM-1');
      }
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

      const payload = this.encoder.encode(trimmed + '\n');
      await this._writeRaw(payload);
      return replyPromise;
    }

    async transferRom(bytes, onProgress) {
      if (!this.connected) throw new Error('請先連接 FM-1');

      if (this.mode !== 'RAM-ROM') {
        for (let attempt = 0; attempt < 2; attempt++) {
          try {
            await this.sendCommand('HELLO', 1500, (l) => l.startsWith('FM1DIAG/1'));
            if (this.mode === 'RAM-ROM') break;
          } catch (_) {
            await new Promise((r) => setTimeout(r, 150));
          }
        }
      }

      if (this.mode !== 'RAM-ROM') {
        throw new Error('這台裝置還沒裝「紅白機專用韌體」喔！為了保護你的機器，已安全阻擋傳送。');
      }

      const total = bytes.length;
      const crcHex = global.FM1Ines.hex32(global.FM1Ines.crc32(bytes));
      const lenHex = global.FM1Ines.hex32(total);
      const isOkOrErr = (prefix) => (line) => line.startsWith(prefix) || line.startsWith('ERR ');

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
      await new Promise((r) => setTimeout(r, 250));

      this.onLog('SYS', `開始寫入 FM-1 64 KiB RAM 槽位（${total.toLocaleString()} bytes，CRC=0x${crcHex}）...`);

      const beginResp = await this.sendCommand(`ROMBEGIN ${lenHex} ${crcHex}`, 3000, isOkOrErr('OK ROMBEGIN'));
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
        const cmd = `ROMDATA ${global.FM1Ines.hex32(off)} ${hex}`;
        let resp;
        try {
          resp = await this.sendCommand(cmd, 4000, isOkOrErr('OK ROMDATA '), true);
        } catch (err) {
          this.onLog('WARN', `在 0x${global.FM1Ines.hex32(off)} 逾時，正在查詢 FM-1 狀態...`);
          try {
            await this._writeRaw(this.encoder.encode('\n'));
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

      const endResp = await this.sendCommand('ROMEND', 4000, isOkOrErr('OK ROMEND'));
      if (!endResp.startsWith('OK ')) {
        throw new Error(`CRC 校驗失敗：${endResp}`);
      }

      await this.sendCommand('TEST NES', 3000, isOkOrErr('OK TEST'));
      return { mode: this.mode, reply: endResp };
    }
  }

  global.Fm1SerialClient = Fm1SerialClient;
})(window);
