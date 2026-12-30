/* SPDX-License-Identifier: MPL-2.0 */
/* FAMICOM JAM STUDIO v3.0 Real-Time Performance Synth & Per-Voice FX Engine:
 *   - Player 27-key Synth ALWAYS supports full 6-voice polyphony!
 *   - 10 Tonal Waveforms per voice (ORIG / 12%SQ / 25%SQ / 50%SQ / TRI / SAW / SINE / FM BELL / ORGAN / BYTEBEAT)
 *   - 5 Drum Waveforms (ORIG / METAL / KICK / CRUSH / BYTEBEAT)
 *   - 3 Bit/Texture Engines per voice: 8-BIT (retro grit) / 16-BIT (punchy arcade) / FLOAT (silky hi-fi!)
 *   - Top-Note LED Polyphony Filter (K3: TOP1 highest melody default / TOP2 / TOP3 / ALL)
 *   - Master Stereo Schroeder Reverb + Space Echo + 1-Press FX / RAW Original Bypass
 *   - 100% division-free 44.1 kHz ISR inner loop for rock-solid 60 Hz NES gameplay!
 */
#pragma once
#include <stdint.h>
#include "ui_theme.h"

#define JAM_RING_SIZE     4096u  /* ~92 ms @ 44.1 kHz */
#define JAM_RING_MASK     (JAM_RING_SIZE - 1u)
#define JAM_ECHO_LEN      8192u  /* ~185 ms stereo space echo (16 KiB SRAM) */
#define JAM_ECHO_MASK     (JAM_ECHO_LEN - 1u)
#define JAM_MAX_VOICES    6u

#define REV_L0 1117u
#define REV_L1 1277u
#define REV_R0 1187u
#define REV_R1 1361u

/* 10 Selectable Tonal Waveforms (shared by LEAD, HARM, BASS, and Player JAM Synth!) */
enum {
    WAVE_ORIG    = 0, /* Original NES channel (or SAME NES pulse for JAM) */
    WAVE_SQ12    = 1, /* Crisp 12.5% chip pulse */
    WAVE_SQ25    = 2, /* Classic 25% Famicom pulse */
    WAVE_SQ50    = 3, /* Hollow 50% square */
    WAVE_TRI     = 4, /* Warm flute-like triangle+sine */
    WAVE_SAW     = 5, /* Fat dual-detuned sawtooth */
    WAVE_SINE    = 6, /* Pure smooth sine */
    WAVE_FMBELL  = 7, /* 2-op FM glassy electric bell */
    WAVE_ORGAN   = 8, /* 3-harmonic drawbar organ */
    WAVE_BYTEB   = 9, /* ByteBeat / Caterpillar chiptune harmonic weave */
    WAVE_COUNT   = 10
};

/* 5 Drum Waveforms */
enum {
    DWAVE_ORIG   = 0,
    DWAVE_METAL  = 1,
    DWAVE_KICK   = 2,
    DWAVE_CRUSH  = 3,
    DWAVE_BYTEB  = 4,
    DWAVE_COUNT  = 5
};

/* 3 Audio Resolution / Texture Modes */
enum {
    BIT_8     = 0, /* Crisp 8-bit quantization */
    BIT_16    = 1, /* Punchy 16-bit arcade clarity */
    BIT_FLOAT = 2  /* Silky anti-aliased warm hi-fi float-feel */
};

/* FX Targets cycled via ALGORITHM knob (enc 1) */
enum {
    FX_TGT_ALL   = 0,
    FX_TGT_LEAD  = 1,
    FX_TGT_HARM  = 2,
    FX_TGT_BASS  = 3,
    FX_TGT_DRUM  = 4,
    FX_TGT_JAM   = 5,
    FX_TGT_COUNT = 6
};

static const char *const FX_TGT_NAMES[FX_TGT_COUNT][LANG_COUNT] = {
    { "全體",   "ALL",  "全体"  },
    { "主旋律", "LEAD", "主旋律" },
    { "和聲",   "HARM", "ハモリ" },
    { "低音",   "BASS", "ベース" },
    { "鼓組",   "DRUM", "ドラム" },
    { "主奏",   "JAM",  "リード" }
};

static const char *const WAVE_NAMES[WAVE_COUNT][LANG_COUNT] = {
    { "原曲",   "ORIG",   "原曲"   },
    { "12%方",  "12%SQ",  "12%矩"  },
    { "25%方",  "25%SQ",  "25%矩"  },
    { "50%方",  "50%SQ",  "50%矩"  },
    { "三角笛", "TRI",    "三角笛" },
    { "鋸齒波", "SAW",    "ノコ"   },
    { "純弦波", "SINE",   "サイン" },
    { "FM鐘琴", "FMBELL", "FMベル" },
    { "拉桿琴", "ORGAN",  "オルガン" },
    { "毛蟲B",  "BYTEB",  "バイトB" }
};

static const char *const DWAVE_NAMES[DWAVE_COUNT][LANG_COUNT] = {
    { "原曲鼓", "ORIG",  "原曲"   },
    { "金屬鈸", "METAL", "メタル" },
    { "厚大鼓", "KICK",  "キック" },
    { "碎拍8b", "CRUSH", "8b砕"   },
    { "毛蟲拍", "BYTEB", "バイト" }
};

static const char *const BIT_NAMES[3] = { "8-BIT", "16-BIT", "FLOAT" };

static const char *const LED_CAP_NAMES[4][LANG_COUNT] = {
    { "1最高", "TOP1", "最高1" },
    { "2燈",   "TOP2", "2灯"   },
    { "3燈",   "TOP3", "3灯"   },
    { "全燈",  "ALL",  "全灯"  }
};

/* Knob Labels for P1 (Main Wave/Bit/LEDs/Space) & P2 (EDIT LPF/ATK/REL/VOL) */
static const char *const P0_KNOB_LABELS[4][LANG_COUNT] = {
    { "波形", "WAVE",  "波形" },
    { "質地", "BIT",   "質感" },
    { "燈數", "LEDS",  "灯数" },
    { "空間", "SPACE", "空間" }
};
static const char *const P0_JAM_LABELS[4][LANG_COUNT] = {
    { "波形", "WAVE",  "波形" },
    { "質地", "BIT",   "質感" },
    { "顫音", "VIB",   "ビブ" },
    { "空間", "SPACE", "空間" }
};
static const char *const P0_DRUM_LABELS[4][LANG_COUNT] = {
    { "波形", "WAVE",  "波形" },
    { "質地", "BIT",   "質感" },
    { "力度", "SNAP",  "パンチ" },
    { "空間", "ROOM",  "空間" }
};
static const char *const P1_KNOB_LABELS[4][LANG_COUNT] = {
    { "濾波", "LPF", "LPF"  },
    { "起音", "ATK", "起音" },
    { "延音", "REL", "延音" },
    { "音量", "VOL", "音量" }
};

static inline uint8_t jam_pct_to_wave(uint8_t pct, uint8_t is_drum)
{
    uint32_t cnt = is_drum ? DWAVE_COUNT : WAVE_COUNT;
    uint32_t idx = ((uint32_t)pct * cnt) / 101u;
    if (idx >= cnt) idx = cnt - 1u;
    return (uint8_t)idx;
}

static inline uint8_t jam_pct_to_bit(uint8_t pct)
{
    if (pct < 34u) return BIT_8;
    if (pct < 67u) return BIT_16;
    return BIT_FLOAT;
}

static inline uint8_t jam_pct_to_led_cap(uint8_t pct)
{
    /* Returns 1, 2, 3, or 4 (4 = ALL) */
    if (pct < 26u) return 1u;
    if (pct < 51u) return 2u;
    if (pct < 76u) return 3u;
    return 4u;
}

typedef struct {
    uint8_t  active;
    uint8_t  gate;
    uint8_t  key_idx;
    uint8_t  midi_note;
    uint32_t phase;
    uint32_t phase2;
    uint32_t phase_inc;
    int32_t  env;
    int32_t  mod_env;
    uint32_t age;
} jam_voice_t;

typedef struct {
    volatile uint8_t  jam_active;      /* 0 = GAME MODE, 1 = JAM STUDIO */
    volatile uint8_t  fx_bypass;       /* 1 = 100% RAW ORIGINAL NES SOUND (FX button toggles!), 0 = FX ON */
    volatile uint8_t  knob_page;       /* 0 = P1 WAVE/BIT/LEDS/SPACE, 1 = P2 EDIT LPF/ATK/REL/VOL */
    volatile uint8_t  fx_target;       /* 0..5 (ALL/LEAD/HARM/BASS/DRUM/JAM) */
    volatile int8_t   octave;          /* -2..+2 */
    volatile uint8_t  mute_mask;       /* bit0=LEAD, bit1=HARM, bit2=BASS, bit3=DRUM */
    volatile uint8_t  bgm_p1_duty;     /* live NES Pulse 1 duty cycle */

    /* 3-tier LED lightshow masks (27-bit F3..G5) */
    volatile uint32_t bgm_led_lead;    /* Pulse 1 melody */
    volatile uint32_t bgm_led_sec;     /* Pulse 2 + Triangle */
    volatile uint32_t bgm_led_sfx;     /* Sweep SFX */
    volatile uint32_t live_notes;      /* 27-bit player keyboard snapshot */

    /* Per-target 2-page knob matrices (0..100):
     *   p0[tgt][0..3] = [WAVE, BIT(8b/16b/Flt), LEDS(or VIB/SNAP), SPACE]
     *   p1[tgt][0..3] = [LPF, ATK/GRIT, REL/ECHO, VOL] */
    volatile uint8_t  p0[FX_TGT_COUNT][4];
    volatile uint8_t  p1[FX_TGT_COUNT][4];

    volatile uint16_t master_gain;     /* 0..1023 from MASTER pot */
    volatile uint8_t  audio_running;

    /* Lock-free SPSC rings: dry NES mix + per-channel reverb/echo wet send */
    volatile uint32_t ring_w;
    volatile uint32_t ring_r;

    /* Per-channel APU filter & float-smoothing state (main-loop owned) */
    int32_t     ch_lp[4];
    int32_t     ch_flt[4];
    uint32_t    ch_byte_t[4];

    /* ISR-owned 6-voice polyphonic synth & master DSP state */
    jam_voice_t voices[JAM_MAX_VOICES];
    uint32_t    prev_notes;
    uint32_t    voice_clock;
    int32_t     jam_lp;
    int32_t     jam_flt;
    int32_t     master_lp;
    int32_t     master_flt;
    uint32_t    lfo_phase;
    uint32_t    echo_pos;
    uint32_t    rev_p0, rev_p1, rev_p2, rev_p3;
    int32_t     rev_lp_l, rev_lp_r;
} jam_engine_t;

static jam_engine_t g_jam;
static int16_t g_nes_ring_dry[JAM_RING_SIZE];
static int16_t g_nes_ring_wet[JAM_RING_SIZE];
static int16_t g_echo_buf[JAM_ECHO_LEN];
static int16_t g_rev_l0[REV_L0], g_rev_l1[REV_L1], g_rev_r0[REV_R0], g_rev_r1[REV_R1];

/* Quarter-wave sine table (Q14) */
static const int16_t JAM_SIN_Q[65] = {
        0,   402,   804,  1205,  1606,  2006,  2404,  2801,
     3196,  3590,  3981,  4370,  4756,  5139,  5520,  5897,
     6270,  6639,  7005,  7366,  7723,  8076,  8423,  8765,
     9102,  9434,  9760, 10080, 10394, 10702, 11003, 11297,
    11585, 11866, 12140, 12406, 12665, 12916, 13160, 13395,
    13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978,
    15137, 15286, 15426, 15557, 15679, 15791, 15893, 15986,
    16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379,
    16384
};

static inline int32_t jam_sin256(uint32_t idx)
{
    uint32_t p = idx & 255u;
    if (p < 64u)  return  JAM_SIN_Q[p];
    if (p < 128u) return  JAM_SIN_Q[128u - p];
    if (p < 192u) return -JAM_SIN_Q[p - 128u];
    return -JAM_SIN_Q[256u - p];
}

/* Shared 10-waveform synthesizer oscillator (phase in 0..255 cycle, fine 24-bit subphase)
 * Used by BOTH the 6-voice Player JAM Synth AND per-voice NES APU replacement! */
static inline int32_t jam_osc_wave(uint8_t wave, uint32_t ph32, uint32_t ph2_32,
                                   uint8_t duty_th, int32_t mod_env, int32_t grit)
{
    uint32_t p8 = ph32 >> 24;
    if (wave == WAVE_ORIG) {
        return (p8 < duty_th) ? 12000 : -12000;
    } else if (wave == WAVE_SQ12) {
        return (p8 < 32u) ? 12400 : -12400;
    } else if (wave == WAVE_SQ25) {
        return (p8 < 64u) ? 12000 : -12000;
    } else if (wave == WAVE_SQ50) {
        return (p8 < 128u) ? 11500 : -11500;
    } else if (wave == WAVE_TRI) {
        int32_t t = (int32_t)(p8 & 0xFFu);
        int32_t tri = (t < 128) ? ((t - 64) * 235) : ((192 - t) * 235);
        return (tri + jam_sin256(p8)) >> 1;
    } else if (wave == WAVE_SAW) {
        int32_t s1 = (int32_t)((ph32 >> 17) & 0x7FFFu) - 16384;
        int32_t s2 = (int32_t)((ph2_32 >> 17) & 0x7FFFu) - 16384;
        return (s1 + s2) >> 1;
    } else if (wave == WAVE_SINE) {
        return (jam_sin256(p8) * 210) >> 8;
    } else if (wave == WAVE_FMBELL) {
        int32_t mod = jam_sin256(ph32 >> 23);
        int32_t depth = 18 + grit;
        int32_t idx = (mod * ((mod_env >> 8) * depth)) >> 20;
        return jam_sin256(p8 + (uint32_t)idx);
    } else if (wave == WAVE_ORGAN) {
        int32_t h1 = jam_sin256(p8);
        int32_t h2 = jam_sin256(ph32 >> 23) >> 1;
        int32_t h3 = jam_sin256((ph32 * 3u) >> 24) >> 2;
        return (h1 + h2 + ((h3 * (32 + grit)) >> 7)) >> 1;
    } else {
        /* WAVE_BYTEB: Musical pitch-tracked ByteBeat ("毛蟲B") harmonic weave!
         * Combines fundamental square + bitwise XOR overtone texture for rich Giantbeat-like timbre */
        uint32_t b = (p8 ^ (p8 >> 1) ^ ((p8 * 3u) >> 2)) & 0xFFu;
        int32_t bb = ((int32_t)b - 128) * 95;
        int32_t fund = jam_sin256(p8) >> 1;
        return (bb + fund) >> 1;
    }
}

/* Apply 8-BIT / 16-BIT / FLOAT texture cleanly (zero division!) */
static inline int32_t jam_apply_bit_texture(int32_t x, uint8_t bit_mode, int32_t *flt_state)
{
    if (bit_mode == BIT_8) {
        /* Crisp 8-bit chiptune step quantization */
        *flt_state = x;
        return (x >> 9) << 9;
    } else if (bit_mode == BIT_FLOAT) {
        /* Silky anti-aliased warm hi-fi float-feel glide + gentle harmonic bloom */
        int32_t sm = *flt_state + (((x - *flt_state) * 145) >> 8);
        *flt_state = sm;
        return sm;
    }
    *flt_state = x;
    return x; /* BIT_16: full punchy 16-bit clarity */
}

static const uint32_t JAM_INC_OCT3[12] = {
    12735584u, 13492865u, 14295176u, 15145193u, 16045753u, 16999861u,
    18010703u, 19081652u, 20216281u, 21418379u, 22691954u, 24041260u
};

static inline uint32_t jam_midi_to_inc(uint8_t midi)
{
    int32_t oct = (int32_t)(midi / 12u) - 4;
    uint32_t base = JAM_INC_OCT3[midi % 12u];
    return (oct >= 0) ? (base << (uint32_t)oct) : (base >> (uint32_t)(-oct));
}

static const uint16_t JAM_KEY_MID_PERIOD[26] = {
    622, 587, 554, 523, 494, 466, 440, 415, 392, 370, 349, 329, 311,
    293, 277, 261, 246, 233, 219, 207, 195, 184, 174, 164, 155, 146
};

static inline int jam_period_to_key(uint32_t period)
{
    uint32_t i;
    if (period < 16u || period > 2040u) return -1;
    while (period > 659u) period >>= 1;
    while (period < 138u) period <<= 1;
    for (i = 0; i < 26u; i++) {
        if (period >= JAM_KEY_MID_PERIOD[i]) return (int)i;
    }
    return 26;
}

static inline int32_t jam_soft_clip(int32_t x)
{
    if (x > 28000) return 28000 + ((x - 28000) >> 3);
    if (x < -28000) return -28000 + ((x + 28000) >> 3);
    return x;
}

static void jam_init(void)
{
    uint32_t i;
    g_jam.jam_active = 0;
    g_jam.fx_bypass = 1; /* Boot with 100% pure raw NES sound; press FX or turn any knob to engage! */
    g_jam.knob_page = 0;
    g_jam.fx_target = FX_TGT_LEAD; /* Default to LEAD so K1 waveform & K3 LED cap are immediately obvious! */
    g_jam.octave = 0;
    g_jam.mute_mask = 0;
    g_jam.bgm_p1_duty = 2;
    g_jam.bgm_led_lead = 0;
    g_jam.bgm_led_sec = 0;
    g_jam.bgm_led_sfx = 0;
    g_jam.live_notes = 0;

    /* P1 (Main Page): [WAVE, BIT(8b/16b/Flt), LEDS(default 0=TOP1 highest melody!) / VIB, SPACE] */
    /* ALL  */ g_jam.p0[FX_TGT_ALL][0]  = 0;  g_jam.p0[FX_TGT_ALL][1]  = 50; g_jam.p0[FX_TGT_ALL][2]  = 0;  g_jam.p0[FX_TGT_ALL][3]  = 25;
    /* LEAD */ g_jam.p0[FX_TGT_LEAD][0] = 0;  g_jam.p0[FX_TGT_LEAD][1] = 50; g_jam.p0[FX_TGT_LEAD][2] = 0;  g_jam.p0[FX_TGT_LEAD][3] = 35;
    /* HARM */ g_jam.p0[FX_TGT_HARM][0] = 0;  g_jam.p0[FX_TGT_HARM][1] = 50; g_jam.p0[FX_TGT_HARM][2] = 0;  g_jam.p0[FX_TGT_HARM][3] = 40;
    /* BASS */ g_jam.p0[FX_TGT_BASS][0] = 0;  g_jam.p0[FX_TGT_BASS][1] = 50; g_jam.p0[FX_TGT_BASS][2] = 0;  g_jam.p0[FX_TGT_BASS][3] = 30;
    /* DRUM */ g_jam.p0[FX_TGT_DRUM][0] = 0;  g_jam.p0[FX_TGT_DRUM][1] = 0;  g_jam.p0[FX_TGT_DRUM][2] = 25; g_jam.p0[FX_TGT_DRUM][3] = 25;
    /* JAM  */ g_jam.p0[FX_TGT_JAM][0]  = 0;  g_jam.p0[FX_TGT_JAM][1]  = 85; g_jam.p0[FX_TGT_JAM][2]  = 15; g_jam.p0[FX_TGT_JAM][3]  = 40;

    /* P2 (EDIT Page): [LPF, ATK/GRIT, REL/ECHO, VOL] */
    for (i = 0; i < FX_TGT_COUNT; i++) {
        g_jam.p1[i][0] = 96;
        g_jam.p1[i][1] = 15;
        g_jam.p1[i][2] = 35;
        g_jam.p1[i][3] = 85;
    }
    g_jam.p1[FX_TGT_ALL][0] = 100; g_jam.p1[FX_TGT_ALL][2] = 15; g_jam.p1[FX_TGT_ALL][3] = 100;
    g_jam.p1[FX_TGT_JAM][1] = 10;  g_jam.p1[FX_TGT_JAM][2] = 40; g_jam.p1[FX_TGT_JAM][3] = 80;

    g_jam.master_gain = 720;
    g_jam.audio_running = 0;
    g_jam.ring_w = g_jam.ring_r = 0;
    g_jam.prev_notes = 0;
    g_jam.voice_clock = 0;
    g_jam.jam_lp = g_jam.jam_flt = g_jam.master_lp = g_jam.master_flt = 0;
    g_jam.lfo_phase = 0;
    g_jam.echo_pos = 0;
    g_jam.rev_p0 = g_jam.rev_p1 = g_jam.rev_p2 = g_jam.rev_p3 = 0;
    g_jam.rev_lp_l = g_jam.rev_lp_r = 0;
    for (i = 0; i < 4u; i++) { g_jam.ch_lp[i] = 0; g_jam.ch_flt[i] = 0; g_jam.ch_byte_t[i] = 0; }
    for (i = 0; i < JAM_MAX_VOICES; i++) {
        g_jam.voices[i].active = 0;
        g_jam.voices[i].gate = 0;
        g_jam.voices[i].env = 0;
    }
    for (i = 0; i < JAM_RING_SIZE; i++) { g_nes_ring_dry[i] = 0; g_nes_ring_wet[i] = 0; }
    for (i = 0; i < JAM_ECHO_LEN; i++) g_echo_buf[i] = 0;
    for (i = 0; i < REV_L0; i++) g_rev_l0[i] = 0;
    for (i = 0; i < REV_L1; i++) g_rev_l1[i] = 0;
    for (i = 0; i < REV_R0; i++) g_rev_r0[i] = 0;
    for (i = 0; i < REV_R1; i++) g_rev_r1[i] = 0;
}

static inline uint32_t jam_ring_level(void)
{
    return (uint32_t)(g_jam.ring_w - g_jam.ring_r);
}

static inline void jam_ring_push_pair(int16_t dry, int16_t wet)
{
    uint32_t w = g_jam.ring_w;
    if ((uint32_t)(w - g_jam.ring_r) >= JAM_RING_SIZE - 4u)
        return;
    g_nes_ring_dry[w & JAM_RING_MASK] = dry;
    g_nes_ring_wet[w & JAM_RING_MASK] = wet;
    __asm__ volatile("" ::: "memory");
    g_jam.ring_w = w + 1u;
}

/* Player keyboard ALWAYS supports full 6-voice polyphony! */
static void jam_note_on(uint8_t key_idx)
{
    uint32_t i, slot = 0, best_age = 0xFFFFFFFFu;
    int32_t midi = 53 + (int32_t)key_idx + (int32_t)g_jam.octave * 12;
    if (midi < 29) midi = 29;
    if (midi > 103) midi = 103;
    for (i = 0; i < JAM_MAX_VOICES; i++) {
        if (g_jam.voices[i].active && g_jam.voices[i].key_idx == key_idx) { slot = i; break; }
        if (!g_jam.voices[i].active) { slot = i; best_age = 0; break; }
        if (g_jam.voices[i].age < best_age) { best_age = g_jam.voices[i].age; slot = i; }
    }
    g_jam.voices[slot].active = 1;
    g_jam.voices[slot].gate = 1;
    g_jam.voices[slot].key_idx = key_idx;
    g_jam.voices[slot].midi_note = (uint8_t)midi;
    g_jam.voices[slot].phase = 0;
    g_jam.voices[slot].phase2 = 0;
    g_jam.voices[slot].phase_inc = jam_midi_to_inc((uint8_t)midi);
    g_jam.voices[slot].env = (g_jam.p1[FX_TGT_JAM][1] < 15u) ? 4096 : 256;
    g_jam.voices[slot].mod_env = 32767;
    g_jam.voices[slot].age = ++g_jam.voice_clock;
}

static void jam_note_off(uint8_t key_idx)
{
    uint32_t i;
    for (i = 0; i < JAM_MAX_VOICES; i++) {
        if (g_jam.voices[i].active && g_jam.voices[i].key_idx == key_idx)
            g_jam.voices[i].gate = 0;
    }
}

static void jam_update_keyboard_isr(void)
{
    uint32_t cur = g_jam.jam_active ? g_jam.live_notes : 0u;
    uint32_t diff = cur ^ g_jam.prev_notes;
    if (diff) {
        uint32_t k;
        for (k = 0; k < 27u; k++) {
            uint32_t bit = 1u << k;
            if (diff & bit) {
                if (cur & bit) jam_note_on((uint8_t)k);
                else jam_note_off((uint8_t)k);
            }
        }
        g_jam.prev_notes = cur;
    }
}

/* Render `frames` stereo Q23 samples into `dst` (44.1 kHz ALNK0 DMA ISR).
 * 100% division-free inner loop! */
static void jam_render_audio_block(int32_t *dst, uint32_t frames)
{
    static const uint8_t DUTY_THRESH[4] = { 32u, 64u, 128u, 192u };
    uint32_t n, v;
    uint8_t bypass = g_jam.fx_bypass;
    uint8_t duty_th = DUTY_THRESH[g_jam.bgm_p1_duty & 3u];
    int32_t gain = (int32_t)g_jam.master_gain;

    jam_update_keyboard_isr();

    /* Ultra-fast pure raw bypass path in Game Mode (zero filter/reverb CPU!) */
    if (bypass && !g_jam.jam_active) {
        int32_t any_voice = 0;
        for (v = 0; v < JAM_MAX_VOICES; v++)
            if (g_jam.voices[v].active) { any_voice = 1; break; }
        if (!any_voice) {
            for (n = 0; n < frames; n++) {
                int32_t dry = 0;
                if (g_jam.audio_running && g_jam.ring_r != g_jam.ring_w) {
                    dry = (int32_t)g_nes_ring_dry[g_jam.ring_r & JAM_RING_MASK];
                    g_jam.ring_r++;
                }
                int32_t out = (dry * gain) >> 3;
                dst[2u * n]      = out;
                dst[2u * n + 1u] = out;
            }
            return;
        }
    }

    uint8_t j_wave = jam_pct_to_wave(g_jam.p0[FX_TGT_JAM][0], 0);
    uint8_t j_bit  = bypass ? BIT_16 : jam_pct_to_bit(g_jam.p0[FX_TGT_JAM][1]);
    uint32_t j_vib = bypass ? 0u : g_jam.p0[FX_TGT_JAM][2];
    uint32_t j_spc = bypass ? 0u : g_jam.p0[FX_TGT_JAM][3];

    uint8_t m_bit  = bypass ? BIT_16 : jam_pct_to_bit(g_jam.p0[FX_TGT_ALL][1]);
    uint32_t m_spc = bypass ? 0u : g_jam.p0[FX_TGT_ALL][3];
    uint32_t m_lpf = bypass ? 100u : g_jam.p1[FX_TGT_ALL][0];
    uint32_t m_eco = bypass ? 0u : g_jam.p1[FX_TGT_ALL][2];

    uint32_t j_lpf = bypass ? 100u : g_jam.p1[FX_TGT_JAM][0];
    int32_t atk_step = 420 - (int32_t)g_jam.p1[FX_TGT_JAM][1] * 4;
    if (atk_step < 12) atk_step = 12;
    int32_t rel_step = 65 - (((int32_t)g_jam.p1[FX_TGT_JAM][2] * 156) >> 8);
    if (rel_step < 3) rel_step = 3;
    int32_t syn_gain_q8 = (((int32_t)g_jam.p1[FX_TGT_JAM][3] * (int32_t)g_cfg.jam_vol) * 256) / 10000;
    int32_t j_grit = 24 + ((int32_t)g_jam.p1[FX_TGT_JAM][1] >> 1);

    int32_t m_alpha = (m_lpf >= 97u) ? 256 : (int32_t)(18u + (m_lpf * m_lpf * 238u) / 10000u);
    int32_t j_alpha = (j_lpf >= 97u) ? 256 : (int32_t)(20u + (j_lpf * j_lpf * 236u) / 10000u);

    int32_t j_spc_q8 = (int32_t)((j_spc * 256u) / 100u);
    uint32_t rev_mix = m_spc + (j_spc >> 2);
    if (rev_mix > 100u) rev_mix = 100u;
    int32_t rev_mix_q8 = (int32_t)((rev_mix * 232u) / 100u);
    uint32_t echo_mix = m_eco + (m_spc >> 2) + (j_spc >> 3);
    if (echo_mix > 100u) echo_mix = 100u;
    int32_t echo_mix_q8 = (int32_t)((echo_mix * 165u) / 100u);

    for (n = 0; n < frames; n++) {
        int32_t bgm_dry = 0, bgm_wet = 0, synth = 0;
        int32_t vib_mod = 0;

        if (g_jam.audio_running && g_jam.ring_r != g_jam.ring_w) {
            uint32_t ri = g_jam.ring_r & JAM_RING_MASK;
            bgm_dry = (int32_t)g_nes_ring_dry[ri];
            bgm_wet = bypass ? 0 : (int32_t)g_nes_ring_wet[ri];
            g_jam.ring_r++;
        }

        g_jam.lfo_phase += 535500u;
        if (j_vib > 0u) {
            int32_t tri = (int32_t)((g_jam.lfo_phase >> 24) & 0xFFu);
            tri = (tri < 128) ? (tri - 64) : (192 - tri);
            vib_mod = (tri * (int32_t)j_vib) >> 4;
        }

        /* 6-voice polyphonic player synth */
        for (v = 0; v < JAM_MAX_VOICES; v++) {
            jam_voice_t *vc = &g_jam.voices[v];
            uint32_t inc;
            int32_t sample;
            if (!vc->active) continue;

            if (vc->gate) {
                vc->env += atk_step;
                if (vc->env > 32767) vc->env = 32767;
            } else {
                vc->env -= rel_step;
                if (vc->env <= 0) { vc->env = 0; vc->active = 0; continue; }
            }
            if (vc->mod_env > 1024)
                vc->mod_env -= (vc->mod_env >> 11) + 1;

            inc = vc->phase_inc;
            if (vib_mod != 0)
                inc = (uint32_t)((int32_t)inc + ((int32_t)(inc >> 11) * vib_mod));
            vc->phase += inc;
            vc->phase2 += inc + (inc >> 9);
            sample = jam_osc_wave(j_wave, vc->phase, vc->phase2, duty_th, vc->mod_env, j_grit);
            synth += (sample * (vc->env >> 7)) >> 9;
        }

        synth = (synth * syn_gain_q8) >> 8;
        synth = jam_apply_bit_texture(synth, j_bit, &g_jam.jam_flt);
        if (j_alpha < 256) {
            g_jam.jam_lp += ((synth - g_jam.jam_lp) * j_alpha) >> 8;
            synth = g_jam.jam_lp;
        } else {
            g_jam.jam_lp = synth;
        }

        int32_t dry = bgm_dry + synth;
        if (m_bit != BIT_16)
            dry = jam_apply_bit_texture(dry, m_bit, &g_jam.master_flt);

        if (m_alpha < 256) {
            g_jam.master_lp += ((dry - g_jam.master_lp) * m_alpha) >> 8;
            dry = g_jam.master_lp;
        } else {
            g_jam.master_lp = dry;
        }

        int32_t rev_l = 0, rev_r = 0;
        if (rev_mix_q8 > 0) {
            int32_t rev_in = bgm_wet + ((synth * j_spc_q8) >> 8);
            int32_t d0 = g_rev_l0[g_jam.rev_p0], d1 = g_rev_l1[g_jam.rev_p1];
            int32_t d2 = g_rev_r0[g_jam.rev_p2], d3 = g_rev_r1[g_jam.rev_p3];
            g_jam.rev_lp_l += (((d0 + d1) >> 1) - g_jam.rev_lp_l) >> 2;
            g_jam.rev_lp_r += (((d2 + d3) >> 1) - g_jam.rev_lp_r) >> 2;
            int32_t fb_in = rev_in >> 2;
            g_rev_l0[g_jam.rev_p0] = (int16_t)jam_soft_clip(fb_in + ((d0 * 182) >> 8));
            g_rev_l1[g_jam.rev_p1] = (int16_t)jam_soft_clip(fb_in + ((d1 * 176) >> 8));
            g_rev_r0[g_jam.rev_p2] = (int16_t)jam_soft_clip(fb_in + ((d2 * 180) >> 8));
            g_rev_r1[g_jam.rev_p3] = (int16_t)jam_soft_clip(fb_in + ((d3 * 174) >> 8));
            if (++g_jam.rev_p0 >= REV_L0) g_jam.rev_p0 = 0;
            if (++g_jam.rev_p1 >= REV_L1) g_jam.rev_p1 = 0;
            if (++g_jam.rev_p2 >= REV_R0) g_jam.rev_p2 = 0;
            if (++g_jam.rev_p3 >= REV_R1) g_jam.rev_p3 = 0;
            rev_l = (g_jam.rev_lp_l * rev_mix_q8) >> 8;
            rev_r = (g_jam.rev_lp_r * rev_mix_q8) >> 8;
        }

        int32_t echo_l = 0, echo_r = 0;
        if (echo_mix_q8 > 0) {
            int32_t echo_in = bgm_wet + ((synth * j_spc_q8) >> 8);
            int32_t echo_rd = (int32_t)g_echo_buf[g_jam.echo_pos];
            int32_t fb = jam_soft_clip((echo_in >> 1) + ((echo_rd * 112) >> 8));
            g_echo_buf[g_jam.echo_pos] = (int16_t)fb;
            echo_l = (echo_rd * echo_mix_q8) >> 8;
            echo_r = ((int32_t)g_echo_buf[(g_jam.echo_pos - 768u) & JAM_ECHO_MASK] * echo_mix_q8) >> 8;
            g_jam.echo_pos = (g_jam.echo_pos + 1u) & JAM_ECHO_MASK;
        }

        int32_t out_l = jam_soft_clip(dry + rev_l + echo_l);
        int32_t out_r = jam_soft_clip(dry + rev_r + echo_r);
        if (out_l > 30000) out_l = 30000;
        if (out_l < -30000) out_l = -30000;
        if (out_r > 30000) out_r = 30000;
        if (out_r < -30000) out_r = -30000;

        dst[2u * n]      = (out_l * gain) >> 3;
        dst[2u * n + 1u] = (out_r * gain) >> 3;
    }
}
