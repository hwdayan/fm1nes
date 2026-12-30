/* SPDX-License-Identifier: MPL-2.0 */
/* Dedicated Real-Time Game Music Performance Engine ("FAMICOM JAM STUDIO")
 * + Per-Voice Tailored FX + Master Stereo Schroeder Reverb + Space Echo + 6-Voice Synth
 * for M-VAVE FM-1 (44,118 Hz stereo Q23 I2S DMA, 100% integer fixed-point, zero floats).
 */
#pragma once
#include <stdint.h>
#include "ui_theme.h"

#define JAM_RING_SIZE     4096u  /* ~92 ms @ 44.1 kHz */
#define JAM_RING_MASK     (JAM_RING_SIZE - 1u)
#define JAM_ECHO_LEN      8192u  /* ~185 ms stereo space echo (16 KiB SRAM) */
#define JAM_ECHO_MASK     (JAM_ECHO_LEN - 1u)
#define JAM_MAX_VOICES    6u

/* Stereo Schroeder Reverb comb line lengths (prime-ish, L/R decorrelated, ~9.8 KiB SRAM) */
#define REV_L0 1117u
#define REV_L1 1277u
#define REV_R0 1187u
#define REV_R1 1361u

enum {
    JAM_VOICE_SAME  = 0,
    JAM_VOICE_CHIP  = 1,
    JAM_VOICE_FM    = 2,
    JAM_VOICE_SAW   = 3,
    JAM_VOICE_TRI   = 4,
    JAM_VOICE_ORGAN = 5,
    JAM_VOICE_COUNT = 6
};

static const char *const JAM_VOICE_NAMES[JAM_VOICE_COUNT][LANG_COUNT] = {
    { "同原曲", "SAME NES", "原曲同音" },
    { "晶片12%", "CHIP 12%", "チップ"  },
    { "FM鐘琴", "FM BELL",  "FMベル"  },
    { "鋸齒波", "SAW LEAD", "ノコギリ" },
    { "溫潤笛", "WARM TRI", "フルート" },
    { "復古琴", "ORGAN",    "オルガン" }
};

/* FX Targets cycled via ALGORITHM knob (enc 1) */
enum {
    FX_TGT_ALL  = 0,
    FX_TGT_LEAD = 1,
    FX_TGT_HARM = 2,
    FX_TGT_BASS = 3,
    FX_TGT_DRUM = 4,
    FX_TGT_JAM  = 5,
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

/* Tailored musical knob labels per target (K1..K4) */
static const char *const FX_KNOB_LABELS[FX_TGT_COUNT][4][LANG_COUNT] = {
    /* ALL */
    { { "濾波", "LPF",  "フィルタ" }, { "碎裂", "CRSH", "クラッシュ" }, { "殘響", "REVB", "リバーブ" }, { "回音", "ECHO", "エコー" } },
    /* LEAD */
    { { "濾波", "WARM", "フィルタ" }, { "厚度", "GRIT", "太さ" },      { "殘響", "REVB", "リバーブ" }, { "回音", "ECHO", "エコー" } },
    /* HARM */
    { { "濾波", "WARM", "フィルタ" }, { "厚度", "GRIT", "太さ" },      { "殘響", "REVB", "リバーブ" }, { "回音", "ECHO", "エコー" } },
    /* BASS */
    { { "低通", "SUB",  "ロー" },    { "飽和", "FAT",  "ドライブ" },  { "加重", "BOOM", "ブースト" }, { "俐落", "PUNCH","パンチ" } },
    /* DRUM */
    { { "明度", "CRSP", "明るさ" },  { "力度", "SNAP", "パンチ" },    { "殘響", "ROOM", "ルーム" },   { "回音", "ECHO", "エコー" } },
    /* JAM */
    { { "濾波", "LPF",  "フィルタ" }, { "顫音", "VIB",  "ビブラート" }, { "殘響", "REVB", "リバーブ" }, { "回音", "ECHO", "エコー" } }
};

/* EDIT Page (Synth Shaping K1..K4) labels */
static const char *const SYNTH_KNOB_LABELS[4][LANG_COUNT] = {
    { "起音", "ATK",  "アタック" },
    { "延音", "REL",  "リリース" },
    { "厚度", "DETN", "デチューン" },
    { "音量", "VOL",  "音量" }
};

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
    volatile uint8_t  knob_page;       /* 0 = FX PAGE, 1 = EDIT SYNTH PAGE */
    volatile uint8_t  fx_target;       /* 0..5 (ALL/LEAD/HARM/BASS/DRUM/JAM) */
    volatile uint8_t  voice_mode;      /* 0..5 (6 synth timbres) */
    volatile int8_t   octave;          /* -2..+2 */
    volatile uint8_t  mute_mask;       /* bit0=LEAD, bit1=HARM, bit2=BASS, bit3=DRUM */
    volatile uint8_t  bgm_p1_duty;     /* live NES Pulse 1 duty cycle */

    /* 3-tier LED lightshow masks (27-bit F3..G5) */
    volatile uint32_t bgm_led_lead;    /* Pulse 1 melody -> FULL bright */
    volatile uint32_t bgm_led_sec;     /* Pulse 2 + Triangle -> MID glow */
    volatile uint32_t bgm_led_sfx;     /* Sweep SFX -> DIM glow (or OFF via GLO) */
    volatile uint32_t live_notes;      /* 27-bit player keyboard snapshot */

    /* Per-target FX knobs [target 0..5][knob 0..3] (0..100) */
    volatile uint8_t  fx[FX_TGT_COUNT][4];

    /* EDIT Synth Shaping knobs (0..100) */
    volatile uint8_t  syn_atk;         /* K1: Attack speed (0=snappy .. 100=slow pad) */
    volatile uint8_t  syn_rel;         /* K2: Release tail (0=tight .. 100=long piano sustain) */
    volatile uint8_t  syn_detune;      /* K3: Detune / FM mod depth */
    volatile uint8_t  syn_vol;         /* K4: Synth lead volume (0..100, default 75) */

    volatile uint16_t master_gain;     /* 0..1023 from MASTER pot */
    volatile uint8_t  audio_running;

    /* Lock-free SPSC rings: dry NES mix + per-channel reverb/echo wet send */
    volatile uint32_t ring_w;
    volatile uint32_t ring_r;

    /* Per-channel APU filter state (main-loop owned) */
    int32_t     ch_lp[4];

    /* ISR-owned synth & master DSP state */
    jam_voice_t voices[JAM_MAX_VOICES];
    uint32_t    prev_notes;
    uint32_t    voice_clock;
    int32_t     jam_lp;
    int32_t     master_lp;
    uint32_t    lfo_phase;
    uint32_t    crush_cnt;
    int32_t     crush_hold;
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
    g_jam.fx_bypass = 1; /* Boot with 100% authentic raw NES sound; press FX or turn any FX knob to engage! */
    g_jam.knob_page = 0;
    g_jam.fx_target = FX_TGT_ALL;
    g_jam.voice_mode = JAM_VOICE_SAME;
    g_jam.octave = 0;
    g_jam.mute_mask = 0;
    g_jam.bgm_p1_duty = 2;
    g_jam.bgm_led_lead = 0;
    g_jam.bgm_led_sec = 0;
    g_jam.bgm_led_sfx = 0;
    g_jam.live_notes = 0;

    /* Foolproof musical sweet-spot defaults (always sounds rich out of the box!) */
    /* ALL: LPF=100, CRSH=0, REVB=20, ECHO=12 */
    g_jam.fx[FX_TGT_ALL][0] = 100; g_jam.fx[FX_TGT_ALL][1] = 0;
    g_jam.fx[FX_TGT_ALL][2] = 20;  g_jam.fx[FX_TGT_ALL][3] = 12;
    /* LEAD: WARM=100, GRIT=0, REVB=35, ECHO=25 */
    g_jam.fx[FX_TGT_LEAD][0] = 100; g_jam.fx[FX_TGT_LEAD][1] = 0;
    g_jam.fx[FX_TGT_LEAD][2] = 35;  g_jam.fx[FX_TGT_LEAD][3] = 25;
    /* HARM: WARM=90, GRIT=0, REVB=40, ECHO=20 */
    g_jam.fx[FX_TGT_HARM][0] = 90;  g_jam.fx[FX_TGT_HARM][1] = 0;
    g_jam.fx[FX_TGT_HARM][2] = 40;  g_jam.fx[FX_TGT_HARM][3] = 20;
    /* BASS: SUB=85, FAT=20, BOOM=30, PUNCH=50 (kept dry so never muddy!) */
    g_jam.fx[FX_TGT_BASS][0] = 85;  g_jam.fx[FX_TGT_BASS][1] = 20;
    g_jam.fx[FX_TGT_BASS][2] = 30;  g_jam.fx[FX_TGT_BASS][3] = 50;
    /* DRUM: CRSP=100, SNAP=20, ROOM=30, ECHO=10 */
    g_jam.fx[FX_TGT_DRUM][0] = 100; g_jam.fx[FX_TGT_DRUM][1] = 20;
    g_jam.fx[FX_TGT_DRUM][2] = 30;  g_jam.fx[FX_TGT_DRUM][3] = 10;
    /* JAM Synth: LPF=95, VIB=15, REVB=45, ECHO=30 */
    g_jam.fx[FX_TGT_JAM][0] = 95;   g_jam.fx[FX_TGT_JAM][1] = 15;
    g_jam.fx[FX_TGT_JAM][2] = 45;   g_jam.fx[FX_TGT_JAM][3] = 30;

    /* EDIT Synth Shaping defaults */
    g_jam.syn_atk = 10;
    g_jam.syn_rel = 35;
    g_jam.syn_detune = 30;
    g_jam.syn_vol = 75;

    g_jam.master_gain = 720;
    g_jam.audio_running = 0;
    g_jam.ring_w = g_jam.ring_r = 0;
    g_jam.prev_notes = 0;
    g_jam.voice_clock = 0;
    g_jam.jam_lp = g_jam.master_lp = 0;
    g_jam.lfo_phase = 0;
    g_jam.crush_cnt = 0;
    g_jam.crush_hold = 0;
    g_jam.echo_pos = 0;
    g_jam.rev_p0 = g_jam.rev_p1 = g_jam.rev_p2 = g_jam.rev_p3 = 0;
    g_jam.rev_lp_l = g_jam.rev_lp_r = 0;
    for (i = 0; i < 4u; i++) g_jam.ch_lp[i] = 0;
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
    g_jam.voices[slot].env = (g_jam.syn_atk < 15u) ? 4096 : 256;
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
 * 100% division-free inner loop (all gains precomputed in Q8) for ultra-low CPU overhead! */
static void jam_render_audio_block(int32_t *dst, uint32_t frames)
{
    static const uint8_t DUTY_THRESH[4] = { 32u, 64u, 128u, 192u };
    uint32_t n, v;
    uint8_t bypass = g_jam.fx_bypass;
    uint8_t vmode = g_jam.voice_mode % JAM_VOICE_COUNT;
    uint8_t duty_th = DUTY_THRESH[g_jam.bgm_p1_duty & 3u];
    int32_t gain = (int32_t)g_jam.master_gain;

    jam_update_keyboard_isr();

    /* Ultra-fast pure raw bypass path when not playing JAM Synth (saves ~25% CPU in Game Mode!) */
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

    /* Master FX knobs */
    uint32_t m_lpf  = bypass ? 100u : g_jam.fx[FX_TGT_ALL][0];
    uint32_t m_crsh = bypass ? 0u   : g_jam.fx[FX_TGT_ALL][1];
    uint32_t m_revb = bypass ? 0u   : g_jam.fx[FX_TGT_ALL][2];
    uint32_t m_echo = bypass ? 0u   : g_jam.fx[FX_TGT_ALL][3];

    /* JAM Synth own FX + EDIT shaping knobs */
    uint32_t j_lpf  = bypass ? 100u : g_jam.fx[FX_TGT_JAM][0];
    uint32_t j_vib  = bypass ? 0u   : g_jam.fx[FX_TGT_JAM][1];
    uint32_t j_revb = bypass ? 0u   : g_jam.fx[FX_TGT_JAM][2];
    uint32_t j_echo = bypass ? 0u   : g_jam.fx[FX_TGT_JAM][3];

    /* Precompute all Q8 scales OUTSIDE the 44.1 kHz sample loop (ZERO integer divides per sample!) */
    int32_t atk_step = 420 - (int32_t)g_jam.syn_atk * 4;
    if (atk_step < 12) atk_step = 12;
    int32_t rel_step = 65 - (((int32_t)g_jam.syn_rel * 156) >> 8);
    if (rel_step < 3) rel_step = 3;
    int32_t detune_amt = (int32_t)g_jam.syn_detune;
    int32_t syn_gain_q8 = (((int32_t)g_jam.syn_vol * (int32_t)g_cfg.jam_vol) * 256) / 10000;

    int32_t m_alpha = (m_lpf >= 97u) ? 256 : (int32_t)(18u + (m_lpf * m_lpf * 238u) / 10000u);
    int32_t j_alpha = (j_lpf >= 97u) ? 256 : (int32_t)(20u + (j_lpf * j_lpf * 236u) / 10000u);
    uint32_t crush_step = (m_crsh > 5u) ? (1u + (m_crsh / 9u)) : 1u;

    int32_t j_revb_q8 = (int32_t)((j_revb * 256u) / 100u);
    int32_t j_echo_q8 = (int32_t)((j_echo * 256u) / 100u);
    uint32_t rev_mix = m_revb + (j_revb >> 2);
    if (rev_mix > 100u) rev_mix = 100u;
    int32_t rev_mix_q8 = (int32_t)((rev_mix * 232u) / 100u);
    uint32_t echo_mix = m_echo + (j_echo >> 2);
    if (echo_mix > 100u) echo_mix = 100u;
    int32_t echo_mix_q8 = (int32_t)((echo_mix * 170u) / 100u);

    for (n = 0; n < frames; n++) {
        int32_t bgm_dry = 0, bgm_wet = 0, synth = 0;
        int32_t vib_mod = 0;

        if (g_jam.audio_running && g_jam.ring_r != g_jam.ring_w) {
            uint32_t ri = g_jam.ring_r & JAM_RING_MASK;
            bgm_dry = (int32_t)g_nes_ring_dry[ri];
            bgm_wet = bypass ? 0 : (int32_t)g_nes_ring_wet[ri];
            g_jam.ring_r++;
        }

        /* 5.5 Hz triangle LFO for JAM Synth vibrato */
        g_jam.lfo_phase += 535500u;
        if (j_vib > 0u) {
            int32_t tri = (int32_t)((g_jam.lfo_phase >> 24) & 0xFFu);
            tri = (tri < 128) ? (tri - 64) : (192 - tri);
            vib_mod = (tri * (int32_t)j_vib) >> 4;
        }

        /* Render 6 polyphonic JAM Synth voices */
        for (v = 0; v < JAM_MAX_VOICES; v++) {
            jam_voice_t *vc = &g_jam.voices[v];
            int32_t sample = 0;
            uint32_t inc;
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

            if (vmode == JAM_VOICE_SAME) {
                sample = ((vc->phase >> 24) < duty_th) ? 11500 : -11500;
            } else if (vmode == JAM_VOICE_CHIP) {
                sample = ((vc->phase >> 24) < 32u) ? 12000 : -12000;
            } else if (vmode == JAM_VOICE_FM) {
                int32_t mod = jam_sin256(vc->phase >> 23);
                int32_t depth = 16 + detune_amt;
                int32_t idx = (mod * ((vc->mod_env >> 8) * depth)) >> 20;
                sample = jam_sin256((vc->phase >> 24) + (uint32_t)idx);
            } else if (vmode == JAM_VOICE_SAW) {
                uint32_t d_inc = inc + ((inc >> 11) * (uint32_t)(2 + (detune_amt >> 2)));
                vc->phase2 += d_inc;
                int32_t s1 = (int32_t)((vc->phase >> 17) & 0x7FFFu) - 16384;
                int32_t s2 = (int32_t)((vc->phase2 >> 17) & 0x7FFFu) - 16384;
                sample = (s1 + s2) >> 1;
            } else if (vmode == JAM_VOICE_TRI) {
                int32_t t = (int32_t)((vc->phase >> 24) & 0xFFu);
                int32_t tri = (t < 128) ? ((t - 64) * 235) : ((192 - t) * 235);
                sample = (tri + jam_sin256(vc->phase >> 24)) >> 1;
            } else {
                int32_t h1 = jam_sin256(vc->phase >> 24);
                int32_t h2 = jam_sin256(vc->phase >> 23) >> 1;
                int32_t h3 = jam_sin256((vc->phase * 3u) >> 24) >> 2;
                sample = (h1 + h2 + ((h3 * (30 + detune_amt)) >> 7)) >> 1;
            }
            synth += (sample * (vc->env >> 7)) >> 9;
        }

        /* Apply JAM Synth own filter & volume (Q8 bit-shift, zero division!) */
        synth = (synth * syn_gain_q8) >> 8;
        if (j_alpha < 256) {
            g_jam.jam_lp += ((synth - g_jam.jam_lp) * j_alpha) >> 8;
            synth = g_jam.jam_lp;
        } else {
            g_jam.jam_lp = synth;
        }

        /* Dry sum */
        int32_t dry = bgm_dry + synth;

        /* Master Lo-Fi Tape Crunch (K2) */
        if (crush_step > 1u) {
            if (++g_jam.crush_cnt >= crush_step) {
                g_jam.crush_cnt = 0;
                g_jam.crush_hold = dry & ~((int32_t)(m_crsh * 5u));
            }
            dry = g_jam.crush_hold;
        }

        /* Master Warm Low-Pass Filter (K1) */
        if (m_alpha < 256) {
            g_jam.master_lp += ((dry - g_jam.master_lp) * m_alpha) >> 8;
            dry = g_jam.master_lp;
        } else {
            g_jam.master_lp = dry;
        }

        /* Master Stereo Schroeder Reverb Tank (skipped completely when bypassed or mix == 0!) */
        int32_t rev_l = 0, rev_r = 0;
        if (rev_mix_q8 > 0) {
            int32_t rev_in = bgm_wet + ((synth * j_revb_q8) >> 8);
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

        /* Master Stereo Space Echo (skipped completely when bypassed or mix == 0!) */
        int32_t echo_l = 0, echo_r = 0;
        if (echo_mix_q8 > 0) {
            int32_t echo_in = bgm_wet + ((synth * j_echo_q8) >> 8);
            int32_t echo_rd = (int32_t)g_echo_buf[g_jam.echo_pos];
            int32_t fb = jam_soft_clip((echo_in >> 1) + ((echo_rd * 115) >> 8));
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
