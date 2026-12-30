// SPDX-License-Identifier: MPL-2.0
// 4 Original Joyful 8-Bit Chiptune Soundtracks with authentic NES 25% & 12.5% PeriodicWave Pulse synthesis!
// 100% original compositions (zero copyrighted melodies, 100% YouTube Content-ID safe).

const MIDI_TO_HZ = (m) => 440 * Math.pow(2, (m - 69) / 12);
export const MIDI_TO_KEY = (m) => Math.max(0, Math.min(26, m - 53));

// Build authentic NES Pulse duty-cycle PeriodicWaves (12.5%, 25%, 50%) via Fourier series!
function createPulseWave(ctx, duty) {
  const N = 32;
  const real = new Float32Array(N);
  const imag = new Float32Array(N);
  for (let n = 1; n < N; n++) {
    // Fourier coefficients of a rectangular pulse wave of width `duty`
    imag[n] = (2 / (n * Math.PI)) * Math.sin(n * Math.PI * duty);
  }
  return ctx.createPeriodicWave(real, imag, { disableNormalization: false });
}

/* ============================================================================
 * 4 DISTINCT ORIGINAL 64-STEP (4-BAR) 8-BIT GAME SOUNDTRACKS
 * Each track includes:
 *   - lead (64 steps), harm (64 steps), bass (64 steps), drum (64 steps)
 *   - clumsy (funny off-beat/wrong-note tries), alberti (OCT- bass), counter (mid improv), ornament (OCT+ runs)
 * ============================================================================ */
export const TRACKS = [
  /* ---- TRACK 0: 🍄 陽光水管大冒險 (Sunny Platformer Bounce, 148 BPM, C Major) ---- */
  {
    id: "sunny",
    icon: "🍄",
    names: { zh: "A 陽光冒險", en: "A Sunny Hop", ja: "A 太陽の冒険" },
    bpm: 148,
    leadDuty: "p25",
    harmDuty: "p12",
    lead: [
      // Bar 1 (C): syncopated bouncy hook!
      76, 0, 79, 0,  84, 0, 79, 76,   72, 0, 74, 76,  79, 0, 0, 0,
      // Bar 2 (F -> G): playful upward hop
      77, 0, 81, 0,  79, 0, 76, 72,   74, 76, 77, 0,  79, 0, 0, 0,
      // Bar 3 (Am -> F): bright high leap
      81, 0, 84, 0,  83, 81, 79, 0,   77, 0, 81, 0,   79, 0, 76, 0,
      // Bar 4 (Dm7 -> G7 -> C turnaround)
      74, 76, 77, 79, 81, 0, 79, 0,   83, 0, 79, 74,  72, 0, 0, 0
    ],
    harm: [
      72, 0, 76, 0,  79, 0, 76, 72,   67, 0, 71, 72,  76, 0, 0, 0,
      72, 0, 77, 0,  76, 0, 72, 67,   71, 72, 74, 0,  74, 0, 0, 0,
      76, 0, 81, 0,  79, 76, 76, 0,   72, 0, 77, 0,   76, 0, 72, 0,
      69, 72, 74, 76, 77, 0, 74, 0,   77, 0, 74, 71,  67, 0, 0, 0
    ],
    bass: [
      48, 0, 0, 55,  48, 0, 52, 55,   48, 0, 55, 0,   52, 0, 55, 0,
      53, 0, 0, 48,  53, 0, 57, 53,   55, 0, 50, 0,   55, 0, 59, 55,
      57, 0, 0, 52,  55, 0, 52, 0,    53, 0, 57, 0,   52, 0, 48, 0,
      50, 0, 53, 0,  55, 0, 50, 0,    55, 0, 59, 55,  48, 0, 55, 0
    ],
    drum: [
      1, 0, 2, 0,  3, 0, 2, 1,   1, 0, 2, 0,  3, 0, 2, 2,
      1, 0, 2, 0,  3, 0, 2, 1,   1, 0, 2, 0,  3, 2, 3, 2,
      1, 0, 2, 0,  3, 0, 2, 1,   1, 0, 2, 0,  3, 0, 2, 2,
      1, 0, 2, 1,  3, 0, 2, 0,   1, 2, 3, 2,  1, 0, 3, 2
    ],
    clumsy: [
      76, 0, 0, 78,  84, 0, 79, 0,    0, 72, 0, 75,   79, 0, 0, 0,
      77, 0, 82, 0,  79, 0, 0, 72,    74, 0, 78, 0,   79, 0, 0, 0,
      81, 0, 83, 0,  83, 0, 79, 0,    77, 0, 82, 0,   79, 0, 76, 0,
      74, 0, 77, 0,  80, 0, 79, 0,    83, 0, 78, 0,   72, 0, 0, 0
    ],
    wrongSteps: new Set([3, 11, 18, 26, 34, 42, 52, 58]),
    alberti: [
      55, 62, 59, 62, 55, 62, 59, 62,  55, 62, 59, 62, 55, 59, 62, 59,
      53, 60, 57, 60, 53, 60, 57, 60,  55, 62, 59, 62, 55, 62, 59, 62,
      57, 64, 60, 64, 55, 62, 59, 62,  53, 60, 57, 60, 55, 62, 59, 62,
      53, 60, 57, 60, 55, 62, 59, 62,  55, 59, 62, 59, 55, 60, 59, 60
    ],
    counter: [
      0, 72, 0, 76,  0, 79, 0, 0,     0, 76, 0, 0,    0, 74, 76, 79,
      0, 72, 0, 77,  0, 76, 0, 0,     0, 0, 74, 76,   0, 77, 79, 83,
      0, 76, 0, 81,  0, 0, 76, 79,    0, 72, 0, 77,   0, 76, 0, 72,
      0, 0, 74, 0,   0, 77, 0, 79,    0, 77, 76, 74,  0, 76, 79, 0
    ],
    ornament: [
      79, 81, 84, 86, 84, 81, 79, 76,  79, 84, 83, 84, 86, 84, 79, 76,
      77, 81, 84, 81, 79, 83, 86, 83,  79, 81, 83, 84, 86, 84, 83, 79,
      81, 84, 88, 84, 83, 86, 83, 79,  81, 84, 81, 77, 79, 84, 79, 76,
      77, 79, 81, 83, 84, 86, 88, 86,  84, 83, 81, 79, 84, 86, 84, 0
    ]
  },

  /* ---- TRACK 1: 🎪 快樂馬戲團遊行 (Joyful Circus Parade, 154 BPM, F Major) ---- */
  {
    id: "circus",
    icon: "🎪",
    names: { zh: "B 快樂馬戲", en: "B Circus Pop", ja: "B サーカス" },
    bpm: 154,
    leadDuty: "p12",
    harmDuty: "p25",
    lead: [
      // Bar 1 (F): comedic ragtime bounce with chromatic slide!
      77, 0, 81, 0,  84, 0, 81, 0,    80, 81, 84, 0,  86, 0, 84, 0,
      // Bar 2 (C7 -> F): circus hop-hop-hop!
      82, 0, 79, 0,  76, 0, 79, 0,    81, 0, 77, 0,   72, 0, 0, 0,
      // Bar 3 (Bb -> F): cheerful parade climb
      74, 77, 82, 0, 86, 0, 82, 0,    77, 81, 84, 0,  81, 0, 77, 0,
      // Bar 4 (G7 -> C7 -> F tada!)
      79, 80, 81, 82, 84, 0, 79, 0,   82, 0, 76, 0,   77, 0, 0, 0
    ],
    harm: [
      72, 0, 77, 0,  81, 0, 77, 0,    77, 0, 81, 0,   82, 0, 81, 0,
      79, 0, 76, 0,  72, 0, 76, 0,    77, 0, 72, 0,   69, 0, 0, 0,
      70, 74, 77, 0, 82, 0, 77, 0,    72, 77, 81, 0,  77, 0, 72, 0,
      74, 75, 76, 77, 79, 0, 76, 0,   76, 0, 72, 0,   72, 0, 0, 0
    ],
    bass: [
      // Classic oom-pah circus bass!
      53, 0, 60, 0,  48, 0, 60, 0,    53, 0, 60, 0,   57, 0, 60, 0,
      48, 0, 55, 0,  52, 0, 55, 0,    53, 0, 60, 0,   53, 52, 50, 48,
      46, 0, 53, 0,  50, 0, 53, 0,    53, 0, 60, 0,   57, 0, 53, 0,
      55, 0, 59, 0,  48, 0, 55, 0,    52, 0, 55, 0,   53, 0, 48, 0
    ],
    drum: [
      1, 0, 3, 0,  1, 0, 3, 2,   1, 0, 3, 0,  1, 2, 3, 2,
      1, 0, 3, 0,  1, 0, 3, 2,   1, 0, 3, 0,  3, 2, 3, 2,
      1, 0, 3, 0,  1, 0, 3, 2,   1, 0, 3, 0,  1, 2, 3, 2,
      1, 0, 3, 2,  1, 0, 3, 0,   1, 2, 3, 2,  1, 0, 3, 0
    ],
    clumsy: [
      77, 0, 0, 82,  84, 0, 81, 0,    80, 0, 85, 0,   86, 0, 84, 0,
      82, 0, 78, 0,  76, 0, 79, 0,    0, 80, 77, 0,   72, 0, 0, 0,
      74, 0, 83, 0,  86, 0, 82, 0,    77, 0, 85, 0,   81, 0, 77, 0,
      79, 0, 81, 0,  83, 0, 79, 0,    82, 0, 75, 0,   77, 0, 0, 0
    ],
    wrongSteps: new Set([3, 10, 18, 25, 34, 42, 52, 58]),
    alberti: [
      53, 60, 57, 60, 53, 60, 57, 60,  53, 60, 57, 60, 53, 60, 57, 60,
      55, 62, 58, 62, 55, 60, 58, 60,  53, 60, 57, 60, 53, 57, 60, 57,
      58, 65, 62, 65, 58, 65, 62, 65,  53, 60, 57, 60, 53, 60, 57, 60,
      55, 62, 59, 62, 55, 60, 58, 60,  55, 58, 60, 58, 53, 57, 60, 57
    ],
    counter: [
      0, 72, 0, 77,  0, 81, 0, 77,    0, 0, 77, 79,   0, 81, 0, 77,
      0, 76, 0, 79,  0, 82, 0, 76,    0, 77, 0, 72,   0, 74, 76, 77,
      0, 0, 77, 82,  0, 82, 0, 77,    0, 0, 77, 81,   0, 84, 0, 81,
      0, 0, 79, 0,   0, 82, 0, 84,    0, 79, 77, 76,  0, 77, 81, 0
    ],
    ornament: [
      81, 84, 86, 84, 81, 84, 86, 84,  81, 82, 84, 86, 89, 86, 84, 81,
      82, 84, 86, 82, 79, 82, 84, 82,  81, 84, 86, 84, 81, 77, 81, 84,
      82, 86, 89, 86, 82, 86, 89, 86,  84, 86, 89, 86, 84, 81, 84, 86,
      83, 84, 86, 88, 89, 86, 84, 82,  84, 82, 79, 82, 84, 86, 89, 0
    ]
  },

  /* ---- TRACK 2: ⚔️ 像素勇者草原 (Heroic Overworld March, 140 BPM, Bb Major) ---- */
  {
    id: "hero",
    icon: "⚔️",
    names: { zh: "C 勇者草原", en: "C Hero Quest", ja: "C 勇者の草原" },
    bpm: 140,
    leadDuty: "p25",
    harmDuty: "p25",
    lead: [
      // Bar 1 (Bb): heroic fanfare gallop!
      70, 0, 0, 77,  77, 0, 74, 77,   82, 0, 81, 79,  77, 0, 0, 0,
      // Bar 2 (Eb -> F): soaring adventure lift
      79, 0, 82, 0,  86, 0, 84, 82,   81, 0, 77, 79,  81, 0, 0, 0,
      // Bar 3 (Gm -> Eb): brave stride
      82, 0, 86, 0,  84, 0, 82, 79,   77, 79, 82, 0,  84, 0, 82, 0,
      // Bar 4 (Cm7 -> F7 -> Bb fanfare resolve!)
      79, 0, 82, 84, 86, 0, 84, 0,    81, 0, 84, 81,  82, 0, 0, 0
    ],
    harm: [
      65, 0, 0, 70,  70, 0, 70, 74,   77, 0, 77, 74,  74, 0, 0, 0,
      74, 0, 79, 0,  82, 0, 79, 79,   77, 0, 72, 74,  77, 0, 0, 0,
      79, 0, 82, 0,  79, 0, 77, 74,   74, 74, 79, 0,  79, 0, 77, 0,
      75, 0, 79, 79, 81, 0, 79, 0,    77, 0, 77, 75,  74, 0, 0, 0
    ],
    bass: [
      46, 0, 46, 46, 53, 0, 46, 0,    46, 0, 50, 0,   53, 0, 50, 46,
      51, 0, 51, 51, 58, 0, 51, 0,    53, 0, 48, 0,   53, 0, 57, 53,
      55, 0, 55, 55, 50, 0, 55, 0,    51, 0, 55, 0,   58, 0, 55, 51,
      48, 0, 51, 0,  53, 0, 48, 0,    53, 0, 57, 53,  46, 0, 53, 0
    ],
    drum: [
      1, 0, 2, 1,  3, 0, 2, 1,   1, 0, 2, 0,  3, 0, 2, 2,
      1, 0, 2, 1,  3, 0, 2, 1,   1, 0, 2, 0,  3, 2, 3, 2,
      1, 0, 2, 1,  3, 0, 2, 1,   1, 0, 2, 0,  3, 0, 2, 2,
      1, 0, 2, 1,  3, 0, 2, 1,   3, 2, 3, 2,  1, 0, 3, 0
    ],
    clumsy: [
      70, 0, 0, 76,  77, 0, 74, 0,    82, 0, 80, 0,   77, 0, 0, 0,
      79, 0, 83, 0,  86, 0, 84, 0,    81, 0, 76, 0,   81, 0, 0, 0,
      82, 0, 85, 0,  84, 0, 82, 0,    77, 0, 83, 0,   84, 0, 82, 0,
      79, 0, 82, 0,  85, 0, 84, 0,    81, 0, 83, 0,   82, 0, 0, 0
    ],
    wrongSteps: new Set([3, 10, 18, 26, 34, 42, 52, 58]),
    alberti: [
      58, 65, 62, 65, 58, 65, 62, 65,  58, 65, 62, 65, 58, 62, 65, 62,
      55, 63, 58, 63, 55, 63, 58, 63,  53, 60, 57, 60, 53, 60, 57, 60,
      55, 62, 58, 62, 55, 62, 58, 62,  55, 63, 58, 63, 55, 63, 58, 63,
      55, 63, 60, 63, 53, 60, 57, 60,  53, 57, 60, 57, 58, 62, 65, 62
    ],
    counter: [
      0, 74, 77, 0,  0, 79, 0, 0,     0, 77, 0, 0,    0, 74, 77, 82,
      0, 75, 0, 79,  0, 82, 0, 0,     0, 77, 0, 0,    0, 77, 79, 81,
      0, 79, 0, 82,  0, 79, 0, 0,     0, 0, 79, 82,   0, 79, 0, 77,
      0, 75, 0, 0,   0, 81, 0, 79,    0, 77, 79, 81,  0, 77, 82, 0
    ],
    ornament: [
      77, 82, 86, 82, 77, 82, 86, 82,  84, 86, 89, 86, 84, 82, 77, 82,
      79, 82, 87, 82, 84, 86, 89, 86,  84, 81, 84, 86, 89, 86, 84, 81,
      82, 86, 89, 86, 84, 86, 84, 82,  79, 82, 87, 82, 84, 86, 84, 82,
      79, 82, 84, 86, 89, 86, 84, 81,  84, 86, 84, 81, 82, 86, 89, 0
    ]
  },

  /* ---- TRACK 3: ⭐ 星星糖果樂園 (Kawaii Star Candy Pop, 144 BPM, G Major) ---- */
  {
    id: "candy",
    icon: "⭐",
    names: { zh: "D 星星樂園", en: "D Star Candy", ja: "D 星のキャンディ" },
    bpm: 144,
    leadDuty: "p12",
    harmDuty: "p25",
    lead: [
      // Bar 1 (G -> D): sparkling kawaii pastel bounce!
      79, 83, 86, 0,  83, 0, 79, 0,   81, 79, 78, 79, 81, 0, 0, 0,
      // Bar 2 (Em -> C): sweet gliding skips
      76, 79, 83, 0,  81, 0, 79, 0,   76, 79, 84, 0,  83, 0, 81, 0,
      // Bar 3 (G -> B7 -> Em): dreamy high star chime!
      79, 83, 86, 88, 86, 0, 83, 0,   81, 83, 84, 0,  83, 0, 79, 0,
      // Bar 4 (Am7 -> D7 -> G sparkle!)
      81, 0, 84, 0,   83, 81, 79, 0,  78, 81, 86, 0,  79, 0, 0, 0
    ],
    harm: [
      74, 79, 83, 0,  79, 0, 74, 0,   78, 74, 74, 74, 78, 0, 0, 0,
      71, 76, 79, 0,  76, 0, 74, 0,   72, 76, 79, 0,  79, 0, 76, 0,
      74, 79, 83, 83, 83, 0, 79, 0,   76, 79, 79, 0,  79, 0, 76, 0,
      76, 0, 79, 0,   79, 76, 74, 0,  74, 78, 81, 0,  74, 0, 0, 0
    ],
    bass: [
      55, 0, 59, 0,  62, 0, 59, 0,    50, 0, 54, 0,   57, 0, 54, 0,
      52, 0, 55, 0,  59, 0, 55, 0,    48, 0, 52, 0,   55, 0, 52, 0,
      55, 0, 59, 0,  62, 0, 59, 0,    52, 0, 55, 0,   59, 0, 52, 0,
      57, 0, 52, 0,  50, 0, 54, 0,    50, 0, 57, 54,  55, 0, 50, 0
    ],
    drum: [
      1, 0, 2, 2,  3, 0, 2, 0,   1, 0, 2, 2,  3, 0, 2, 2,
      1, 0, 2, 2,  3, 0, 2, 0,   1, 0, 2, 2,  3, 2, 3, 2,
      1, 0, 2, 2,  3, 0, 2, 0,   1, 0, 2, 2,  3, 0, 2, 2,
      1, 0, 2, 1,  3, 0, 2, 2,   1, 2, 3, 2,  1, 0, 2, 0
    ],
    clumsy: [
      79, 0, 85, 0,  83, 0, 79, 0,    81, 0, 77, 0,   81, 0, 0, 0,
      76, 0, 82, 0,  81, 0, 79, 0,    76, 0, 85, 0,   83, 0, 81, 0,
      79, 0, 86, 87, 86, 0, 83, 0,    81, 0, 85, 0,   83, 0, 79, 0,
      81, 0, 83, 0,  83, 0, 79, 0,    78, 0, 85, 0,   79, 0, 0, 0
    ],
    wrongSteps: new Set([2, 10, 18, 26, 35, 42, 50, 58]),
    alberti: [
      55, 62, 59, 62, 55, 62, 59, 62,  54, 62, 57, 62, 54, 62, 57, 62,
      55, 64, 59, 64, 55, 64, 59, 64,  55, 64, 60, 64, 55, 64, 60, 64,
      55, 62, 59, 62, 55, 62, 59, 62,  55, 64, 59, 64, 55, 64, 59, 64,
      57, 64, 60, 64, 54, 62, 57, 62,  54, 57, 62, 57, 55, 59, 62, 59
    ],
    counter: [
      0, 0, 79, 83,  0, 86, 0, 83,    0, 78, 0, 0,    0, 79, 81, 83,
      0, 0, 79, 83,  0, 79, 0, 76,    0, 0, 79, 84,   0, 81, 0, 79,
      0, 0, 79, 0,   0, 83, 0, 86,    0, 0, 79, 83,   0, 79, 0, 76,
      0, 76, 0, 79,  0, 0, 78, 81,    0, 0, 83, 81,   0, 79, 83, 0
    ],
    ornament: [
      83, 86, 91, 86, 83, 86, 91, 86,  86, 88, 90, 88, 86, 83, 81, 86,
      83, 86, 88, 86, 83, 81, 79, 83,  84, 86, 88, 91, 88, 86, 84, 83,
      86, 88, 91, 88, 86, 83, 86, 91,  88, 86, 84, 83, 81, 83, 86, 83,
      84, 86, 88, 86, 84, 83, 81, 83,  86, 88, 90, 88, 91, 86, 83, 0
    ]
  }
];

export class ChiptuneEngine {
  constructor() {
    this.ctx = null;
    this.master = null;
    this.streamDest = null;
    this.noiseBuf = null;
    this.waves = null;
    this.enabled = false;
    this.trackIdx = 0;
    this.tempoScale = 1.0;
    this.leadMuted = false;
    this.playerMode = "off";
    this.step = 0;
    this.stepAccum = 0;
    this.activeLeadKey = -1;
    this.activeHarmKey = -1;
    this.activePlayerKey = -1;
    this.lastMistakeAt = 0;
    this.pulseLevel = 0;
  }

  get track() {
    return TRACKS[this.trackIdx] || TRACKS[0];
  }

  setTrack(idx) {
    this.trackIdx = ((idx % TRACKS.length) + TRACKS.length) % TRACKS.length;
    this.step = 0;
    this.stepAccum = 0;
    return this.track;
  }

  nextTrack() {
    return this.setTrack(this.trackIdx + 1);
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
    this.master.gain.value = 0.25;
    this.master.connect(this.ctx.destination);

    this.waves = {
      p12: createPulseWave(this.ctx, 0.125),
      p25: createPulseWave(this.ctx, 0.25),
      p50: createPulseWave(this.ctx, 0.50)
    };

    try {
      this.streamDest = this.ctx.createMediaStreamDestination();
      this.master.connect(this.streamDest);
    } catch (_) {
      this.streamDest = null;
    }

    const len = Math.floor(this.ctx.sampleRate * 0.2);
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

  playTone(midi, waveOrType, dur, vol, detune = 0) {
    if (!this.enabled || !this.ctx || !midi) return;
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();

    if (this.waves && this.waves[waveOrType]) {
      osc.setPeriodicWave(this.waves[waveOrType]);
    } else {
      osc.type = waveOrType;
    }
    osc.frequency.setValueAtTime(MIDI_TO_HZ(midi), t);
    if (detune) osc.detune.setValueAtTime(detune, t);

    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.006);
    g.gain.setValueAtTime(vol * 0.82, t + dur * 0.55);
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
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(155, t);
      osc.frequency.exponentialRampToValueAtTime(44, t + 0.075);
      g.gain.setValueAtTime(0.32, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.085);
      osc.connect(g);
      g.connect(this.master);
      osc.start(t);
      osc.stop(t + 0.095);
    } else if (this.noiseBuf) {
      const src = this.ctx.createBufferSource();
      src.buffer = this.noiseBuf;
      const flt = this.ctx.createBiquadFilter();
      flt.type = kind === 2 ? "highpass" : "bandpass";
      flt.frequency.value = kind === 2 ? 5800 : 1950;
      const g = this.ctx.createGain();
      const dur = kind === 2 ? 0.026 : 0.075;
      g.gain.setValueAtTime(kind === 2 ? 0.075 : 0.16, t);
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
    if (this.waves && this.waves.p25) osc.setPeriodicWave(this.waves.p25);
    else osc.type = "square";
    osc.frequency.setValueAtTime(300, t);
    osc.frequency.exponentialRampToValueAtTime(720, t + 0.095);
    g.gain.setValueAtTime(0.10, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.11);
    osc.connect(g);
    g.connect(this.master);
    osc.start(t);
    osc.stop(t + 0.12);
  }

  playRecBeep(hi = false) {
    this.playTone(hi ? 86 : 77, "sine", 0.08, 0.15);
  }

  tick(dt, nowSec) {
    const tr = this.track;
    const stepDur = (60 / tr.bpm / 4) / Math.max(0.4, this.tempoScale);
    this.stepAccum += dt;
    this.pulseLevel = Math.max(0, this.pulseLevel - dt * 4.5);

    if (this.stepAccum < stepDur) return null;
    this.stepAccum -= stepDur;
    const s = this.step;
    this.step = (this.step + 1) % tr.lead.length;

    const lead = tr.lead[s];
    const harm = tr.harm[s];
    const bass = tr.bass[s];
    const drum = tr.drum[s];

    if (lead && !this.leadMuted) {
      this.playTone(lead, tr.leadDuty, stepDur * 1.38, 0.145);
      this.activeLeadKey = MIDI_TO_KEY(lead);
      this.pulseLevel = 1.0;
    } else if (!lead) {
      this.activeLeadKey = -1;
    }

    if (harm) {
      this.playTone(harm, tr.harmDuty, stepDur * 1.15, 0.068);
      this.activeHarmKey = MIDI_TO_KEY(harm);
    } else {
      this.activeHarmKey = -1;
    }

    if (bass) {
      this.playTone(bass, "triangle", stepDur * 1.45, 0.25);
    }
    if (drum) {
      this.playDrum(drum);
      if (drum === 1) this.pulseLevel = Math.max(this.pulseLevel, 0.85);
    }

    // Player JAM Voice!
    let pNote = 0;
    let isWrong = false;
    if (this.playerMode === "clumsy") {
      pNote = tr.clumsy[s];
      isWrong = pNote > 0 && tr.wrongSteps.has(s);
      if (pNote) {
        this.playTone(pNote, "p12", stepDur * 1.1, isWrong ? 0.17 : 0.13, isWrong ? -24 : 0);
        if (isWrong) this.lastMistakeAt = nowSec;
      }
    } else if (this.playerMode === "fluent") {
      pNote = tr.lead[s];
      if (pNote) this.playTone(pNote, "p25", stepDur * 1.45, 0.175, 5);
    } else if (this.playerMode === "alberti") {
      pNote = tr.alberti[s];
      if (pNote) this.playTone(pNote, "p25", stepDur * 1.05, 0.145);
    } else if (this.playerMode === "counter") {
      pNote = tr.counter[s];
      if (pNote) this.playTone(pNote, "p12", stepDur * 1.25, 0.15, 6);
    } else if (this.playerMode === "ornament") {
      pNote = tr.ornament[s];
      if (pNote) this.playTone(pNote, "p12", stepDur * 0.95, 0.165, 4);
    }

    if (pNote) {
      let visKey = MIDI_TO_KEY(pNote);
      if (this.playerMode === "alberti") visKey = Math.max(0, Math.min(11, pNote - 53));
      else if (this.playerMode === "ornament") visKey = Math.max(15, Math.min(26, pNote - 64));
      this.activePlayerKey = visKey;
    } else {
      this.activePlayerKey = -1;
    }

    return { step: s, lead, harm, bass, drum, pNote, isWrong };
  }
}
