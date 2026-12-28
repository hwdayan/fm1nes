/* In-browser NES preview emulator powered by vendored jsnes (MIT).
 * Renders 256x240 framebuffer onto canvas (with optional FM-1 240x240 crop preview)
 * and streams 44.1kHz WebAudio via a lightweight ring buffer.
 */
(function (global) {
  'use strict';

  const SCREEN_W = 256;
  const SCREEN_H = 240;
  const AUDIO_RING_SIZE = 16384; // power of 2

  class Fm1NesPreview {
    constructor(canvas, onFps) {
      this.canvas = canvas;
      this.ctx = canvas.getContext('2d', { alpha: false });
      this.imageData = this.ctx.createImageData(SCREEN_W, SCREEN_H);
      this.onFps = onFps || (() => {});

      this.nes = null;
      this.romBytes = null;
      this.running = false;
      this.rafId = null;
      this.lastTick = 0;
      this.accMs = 0;
      this.fpsCount = 0;
      this.fpsStamp = 0;

      // Audio ring buffer
      this.audioCtx = null;
      this.audioNode = null;
      this.muted = false;
      this.volume = 0.35;
      this.ringL = new Float32Array(AUDIO_RING_SIZE);
      this.ringR = new Float32Array(AUDIO_RING_SIZE);
      this.ringWrite = 0;
      this.ringRead = 0;
      this.ringMask = AUDIO_RING_SIZE - 1;
    }

    initAudio() {
      if (this.audioCtx) {
        if (this.audioCtx.state === 'suspended') {
          this.audioCtx.resume().catch(() => {});
        }
        return;
      }
      const AudioCtx = global.AudioContext || global.webkitAudioContext;
      if (!AudioCtx) return;

      this.audioCtx = new AudioCtx({ sampleRate: 44100 });
      // ScriptProcessorNode works cleanly on both file:// and http://localhost
      const node = this.audioCtx.createScriptProcessor(1024, 0, 2);
      node.onaudioprocess = (ev) => {
        const outL = ev.outputBuffer.getChannelData(0);
        const outR = ev.outputBuffer.getChannelData(1);
        const gain = this.muted ? 0 : this.volume;
        for (let i = 0; i < outL.length; i++) {
          if (this.ringRead !== this.ringWrite) {
            const idx = this.ringRead & this.ringMask;
            outL[i] = this.ringL[idx] * gain;
            outR[i] = this.ringR[idx] * gain;
            this.ringRead = (this.ringRead + 1) & 0x7fffffff;
          } else {
            outL[i] = 0;
            outR[i] = 0;
          }
        }
      };
      node.connect(this.audioCtx.destination);
      this.audioNode = node;
    }

    loadRom(bytes) {
      if (!global.jsnes) {
        throw new Error('找不到 jsnes 核心程式庫 (vendor/jsnes.min.js)');
      }
      this.stop();
      this.romBytes = new Uint8Array(bytes);
      this.ringRead = 0;
      this.ringWrite = 0;

      const self = this;
      this.nes = new global.jsnes.NES({
        sampleRate: 44100,
        onFrame(fb24) {
          const data = self.imageData.data;
          for (let i = 0, j = 0; i < fb24.length; i++, j += 4) {
            const px = fb24[i];
            data[j] = px & 0xff;
            data[j + 1] = (px >>> 8) & 0xff;
            data[j + 2] = (px >>> 16) & 0xff;
            data[j + 3] = 255;
          }
          self.ctx.putImageData(self.imageData, 0, 0);
        },
        onAudioSample(left, right) {
          if (((self.ringWrite - self.ringRead) & 0x7fffffff) < AUDIO_RING_SIZE - 1) {
            const idx = self.ringWrite & self.ringMask;
            self.ringL[idx] = left;
            self.ringR[idx] = right;
            self.ringWrite = (self.ringWrite + 1) & 0x7fffffff;
          }
        }
      });

      // Build binary string safely without spread operator
      let bin = '';
      for (let i = 0; i < bytes.length; i++) {
        bin += String.fromCharCode(bytes[i]);
      }
      this.nes.loadROM(bin);
      // Render initial 2 frames so the preview screen shows immediately
      this.nes.frame();
      this.nes.frame();
    }

    start() {
      if (!this.nes || this.running) return;
      this.initAudio();
      this.running = true;
      this.lastTick = performance.now();
      this.accMs = 0;
      this.fpsCount = 0;
      this.fpsStamp = this.lastTick;

      const stepMs = 1000 / 60;
      const loop = (now) => {
        if (!this.running) return;
        const dt = Math.min(now - this.lastTick, 100);
        this.lastTick = now;
        this.accMs += dt;

        let framesThisTick = 0;
        while (this.accMs >= stepMs && framesThisTick < 3) {
          this.nes.frame();
          this.accMs -= stepMs;
          framesThisTick++;
          this.fpsCount++;
        }

        if (now - this.fpsStamp >= 500) {
          const fps = Math.round((this.fpsCount * 1000) / (now - this.fpsStamp));
          this.onFps(`${fps} FPS`);
          this.fpsCount = 0;
          this.fpsStamp = now;
        }
        this.rafId = requestAnimationFrame(loop);
      };
      this.rafId = requestAnimationFrame(loop);
    }

    stop() {
      this.running = false;
      if (this.rafId) {
        cancelAnimationFrame(this.rafId);
        this.rafId = null;
      }
      this.onFps(this.nes ? 'PAUSED' : 'IDLE');
    }

    reset() {
      if (!this.romBytes) return;
      const wasRunning = this.running;
      this.loadRom(this.romBytes);
      if (wasRunning) this.start();
    }

    setButton(btnCode, pressed) {
      if (!this.nes) return;
      if (pressed) this.nes.buttonDown(1, btnCode);
      else this.nes.buttonUp(1, btnCode);
    }

    setMuted(m) { this.muted = !!m; }
    setVolume(v) { this.volume = Math.max(0, Math.min(1, v)); }
  }

  global.Fm1NesPreview = Fm1NesPreview;
})(window);
