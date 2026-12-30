// SPDX-License-Identifier: MPL-2.0
// Original Joyful 8-Bit Chiptune Synthesizer (100% original composition, zero copyrighted melodies)
// Drives both speaker playback and MediaStream recording for the 3D FM-1 Showcase!

const MIDI_TO_HZ = (m) => 440 * Math.pow(2, (m - 69) / 12);

// FM-1 27-key range: key 0 = F3 (MIDI 53) .. key 26 = G5 (MIDI 79)
export const KEY_TO_MIDI = (k) => 53 + k;
export const MIDI_TO_KEY = (m) => Math.max(0, Math.min(26, m - 53));

// Cheerful 32-step (2-bar, 16th-note) original 1985-style adventure parade loop in C major!
// Progression: C -> Am -> F -> G7 (bright, bouncy, joyful — totally original melody!)
const LEAD_SEQ = [
  72,  0, 76, 79,  76,  0, 72,  0,   74,  0, 77, 74,  72,  0, 69,  0,
  72, 74, 76,  0,  79,  0, 81, 79,   77, 76, 74,  0,  79,  0, 76,  0
];
const HARM_SEQ = [
  64,  0, 67, 72,  67,  0, 64,  0,   65,  0, 69, 65,  64,  0, 60,  0,
  65,  0, 69,  0,  72,  0, 72,  0,   71, 67, 65,  0,  71,  0, 67,  0
];
const BASS_SEQ = [
  48,  0, 55,  0,  48,  0, 55,  0,   45,  0, 52,  0,  45,  0, 52,  0,
  41,  0, 48,  0,  41,  0, 48,  0,   43,  0, 50,  0,  43, 47, 50,  0
];
const DRUM_SEQ = [
  1, 0, 2, 0,  3, 0, 2, 0,   1, 0, 2, 1,  3, 0, 2, 0,
  1, 0, 2, 0,  3, 0, 2, 0,   1, 0, 2, 1,  3, 2, 3, 2
]; // 1=kick, 2=hat, 3=snare

// Player JAM showcase patterns (32 steps each!)
// 1. Clumsy imitation (misses timing & hits funny adjacent wrong notes on steps 3, 11, 22!)
const CLUMSY_SEQ = [
  72,  0,  0, 75,  76,  0, 72,  0,    0, 74,  0, 78,  72,  0,  0, 68,
  72,  0, 75,  0,  79,  0, 82,  0,   77,  0, 73,  0,  79,  0, 76,  0
];
// 2. OCT- Alberti bass accompaniment (classic C-G-E-G, A-E-C-E, F-C-A-C, G-D-B-D in low octave!)
const ALBERTI_SEQ = [
  55, 62, 59, 62,  55, 62, 59, 62,   57, 64, 60, 64,  57, 64, 60, 64,
  53, 60, 57, 60,  53, 60, 57, 60,   55, 62, 59, 62,  55, 59, 62, 59
];
// 3. Same-octave playful counterpoint (answers lead in the gaps!)
const COUNTER_SEQ = [
  0,  67,  0,  0,  72, 74,  0, 76,    0, 69,  0,  0,  69, 71, 72, 74,
  0,  69,  0, 72,   0, 76,  0,  0,   74,  0, 71, 74,   0, 77, 74, 72
];
// 4. OCT+ sparkling high ornamental runs & trills!
const ORNAMENT_SEQ = [
  76, 79, 84, 79,  83, 84, 79, 76,   77, 81, 84, 81,  79, 76, 72, 76,
  77, 79, 81, 84,  86, 84, 81, 79,   83, 81, 79, 77,  79, 81, 83, 84
];

export class ChiptuneEngine {
  constructor() {
    this.ctx = null;
    this.master = null;
    this.streamDest = null;
    this.noiseBuf = null;
    this.enabled = false;
    this.tempoScale = 1.0;
    this.leadMuted = false;
    this.playerMode = "off"; // "off" | "clumsy" | "fluent" | "alberti" | "counter" | "ornament"
    this.step = 0;
    this.stepAccum = 0;
    this.activeLeadKey = -1;
    this.activeHarmKey = -1;
    this.activePlayerKey = -1;
    this.lastMistakeAt = 0;
    this.pulseLevel = 0;
  }

  ensureContext() {
    if (this.ctx) {
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
      return this.ctx;
    }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    this.ctx = new AC();
    this.master = this.ctx.createGain();
    this.master.gain.value = 0.24;
    this.master.connect(this.ctx.destination);

    try {
      this.streamDest = this.ctx.createMediaStreamDestination();
      this.master.connect(this.streamDest);
    } catch (_) {
      this.streamDest = null;
    }

    // Short noise buffer for crisp 8-bit drums
    const len = this.ctx.sampleRate * 0.2;
    this.noiseBuf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const ch = this.noiseBuf.getChannelData(0);
    for (let i = 0; i < len; i++) ch[i] = Math.random() * 2 - 1;
    return this.ctx;
  }

  setEnabled(on) {
    this.enabled = Boolean(on);
    if (this.enabled) this.ensureContext();
  }

  getAudioStream() {
    this.ensureContext();
    return this.streamDest ? this.streamDest.stream : null;
  }

  playTone(midi, type, dur, vol, detune = 0) {
    if (!this.enabled || !this.ctx || !midi) return;
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(MIDI_TO_HZ(midi), t);
    if (detune) osc.detune.setValueAtTime(detune, t);
    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0008, t + dur);
    osc.connect(g);
    g.connect(this.master);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  playDrum(kind) {
    if (!this.enabled || !this.ctx || !kind) return;
    const t = this.ctx.currentTime;
    if (kind === 1) {
      // Punchy 8-bit kick
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(140, t);
      osc.frequency.exponentialRampToValueAtTime(42, t + 0.08);
      g.gain.setValueAtTime(0.32, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.09);
      osc.connect(g);
      g.connect(this.master);
      osc.start(t);
      osc.stop(t + 0.1);
    } else if (this.noiseBuf) {
      const src = this.ctx.createBufferSource();
      src.buffer = this.noiseBuf;
      const flt = this.ctx.createBiquadFilter();
      flt.type = kind === 2 ? "highpass" : "bandpass";
      flt.frequency.value = kind === 2 ? 5200 : 1800;
      const g = this.ctx.createGain();
      const dur = kind === 2 ? 0.03 : 0.08;
      g.gain.setValueAtTime(kind === 2 ? 0.08 : 0.17, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + dur);
      src.connect(flt);
      flt.connect(g);
      g.connect(this.master);
      src.start(t);
      src.stop(t + dur + 0.01);
    }
  }

  playJumpSfx() {
    if (!this.enabled || !this.ctx) return;
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = "square";
    osc.frequency.setValueAtTime(280, t);
    osc.frequency.exponentialRampToValueAtTime(680, t + 0.11);
    g.gain.setValueAtTime(0.11, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
    osc.connect(g);
    g.connect(this.master);
    osc.start(t);
    osc.stop(t + 0.13);
  }

  playRecBeep(hi = false) {
    this.playTone(hi ? 84 : 76, "sine", 0.09, 0.16);
  }

  tick(dt, nowSec) {
    // Base tempo: 132 BPM -> 16th note = 0.1136 s
    const stepDur = (60 / 132 / 4) / Math.max(0.4, this.tempoScale);
    this.stepAccum += dt;
    this.pulseLevel = Math.max(0, this.pulseLevel - dt * 4.5);

    if (this.stepAccum < stepDur) return null;
    this.stepAccum -= stepDur;
    const s = this.step;
    this.step = (this.step + 1) % 32;

    const lead = LEAD_SEQ[s];
    const harm = HARM_SEQ[s];
    const bass = BASS_SEQ[s];
    const drum = DRUM_SEQ[s];

    if (lead && !this.leadMuted) {
      this.playTone(lead, "square", stepDur * 1.45, 0.13);
      this.activeLeadKey = MIDI_TO_KEY(lead);
      this.pulseLevel = 1.0;
    } else if (!lead) {
      this.activeLeadKey = -1;
    }

    if (harm) {
      this.playTone(harm, "square", stepDur * 1.2, 0.065);
      this.activeHarmKey = MIDI_TO_KEY(harm);
    } else {
      this.activeHarmKey = -1;
    }

    if (bass) {
      this.playTone(bass, "triangle", stepDur * 1.6, 0.22);
    }
    if (drum) {
      this.playDrum(drum);
      if (drum === 1) this.pulseLevel = Math.max(this.pulseLevel, 0.85);
    }

    // Player JAM Voice!
    let pNote = 0;
    let isWrong = false;
    if (this.playerMode === "clumsy") {
      pNote = CLUMSY_SEQ[s];
      isWrong = pNote > 0 && (s === 3 || s === 11 || s === 15 || s === 18 || s === 22 || s === 26);
      if (pNote) {
        this.playTone(pNote, "sawtooth", stepDur * 1.2, isWrong ? 0.17 : 0.13, isWrong ? -18 : 0);
        if (isWrong) this.lastMistakeAt = nowSec;
      }
    } else if (this.playerMode === "fluent") {
      pNote = LEAD_SEQ[s];
      if (pNote) this.playTone(pNote, "triangle", stepDur * 1.5, 0.19, 4);
    } else if (this.playerMode === "alberti") {
      pNote = ALBERTI_SEQ[s];
      if (pNote) this.playTone(pNote, "sawtooth", stepDur * 1.1, 0.15);
    } else if (this.playerMode === "counter") {
      pNote = COUNTER_SEQ[s];
      if (pNote) this.playTone(pNote, "square", stepDur * 1.35, 0.15, 6);
    } else if (this.playerMode === "ornament") {
      pNote = ORNAMENT_SEQ[s];
      if (pNote) this.playTone(pNote, "sine", stepDur * 1.05, 0.20, 3);
    }

    // Map player note visibly onto the 27-key FM-1 piano (keeping OCT- on lower keys & OCT+ on upper keys!)
    if (pNote) {
      let visKey = MIDI_TO_KEY(pNote);
      if (this.playerMode === "alberti") visKey = Math.max(0, Math.min(11, pNote - 53));
      else if (this.playerMode === "ornament") visKey = Math.max(15, Math.min(26, pNote - 60));
      this.activePlayerKey = visKey;
    } else {
      this.activePlayerKey = -1;
    }

    return { step: s, lead, harm, bass, drum, pNote, isWrong };
  }
}
