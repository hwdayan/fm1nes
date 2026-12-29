/* SPDX-License-Identifier: MPL-2.0 */
/* Dedicated Real-Time Game Music Performance Engine ("JAM MODE") + 4-Knob DSP FX
 * for M-VAVE FM-1 (44,118 Hz stereo Q23 I2S DMA, 100% integer fixed-point, zero floats).
 *
 * Features:
 *   - 6-voice polyphonic keyboard synthesizer on all 27 piano keys (F3..G5) with +/-2 octaves
 *   - 4 switchable timbres:
 *       0: SAME PULSE  (clones the live duty cycle of the NES game's Pulse 1 melody!)
 *       1: FM BELL     (2-op FM electric piano / bell, classic FM-1 character)
 *       2: SAW LEAD    (detuned dual-saw retro synth lead)
 *       3: WARM TRI    (mellow triangle/sine pad)
 *   - 4 real-time DSP FX knobs (work on both NES BGM & JAM Synth):
 *       KNOB1: Low-Pass Filter Cutoff (0..100)
 *       KNOB2: Lo-Fi Crunch / Drive (0..100)
 *       KNOB3: LFO Vibrato Depth (0..100)
 *       KNOB4: Space Echo Mix (0..100, 185 ms delay line in SRAM)
 *   - Exact NTSC APU period -> FM-1 27-key LED mapper (with automatic octave folding!)
 */
#pragma once
#include <stdint.h>

#define JAM_RING_SIZE     4096u  /* power of 2, ~92 ms @ 44.1 kHz */
#define JAM_RING_MASK     (JAM_RING_SIZE - 1u)
#define JAM_ECHO_LEN      8192u  /* power of 2, ~185 ms @ 44.1 kHz (16 KiB SRAM) */
#define JAM_ECHO_MASK     (JAM_ECHO_LEN - 1u)
#define JAM_MAX_VOICES    6u

enum {
    JAM_VOICE_SAME = 0,
    JAM_VOICE_FM   = 1,
    JAM_VOICE_SAW  = 2,
    JAM_VOICE_TRI  = 3,
    JAM_VOICE_COUNT = 4
};

static const char *const JAM_VOICE_NAMES[JAM_VOICE_COUNT] = {
    "SAME NES",
    "FM BELL ",
    "SAW LEAD",
    "WARM TRI"
};

typedef struct {
    uint8_t  active;
    uint8_t  gate;
    uint8_t  key_idx;      /* 0..26 physical piano key */
    uint8_t  midi_note;    /* MIDI note 29..103 */
    uint32_t phase;        /* 32-bit phase accumulator */
    uint32_t phase2;       /* secondary detuned / modulator phase */
    uint32_t phase_inc;    /* base frequency increment */
    int32_t  env;          /* 0..32767 amplitude envelope */
    int32_t  mod_env;      /* 0..32767 FM modulation decay */
    uint32_t age;          /* for oldest-voice stealing */
} jam_voice_t;

typedef struct {
    volatile uint8_t  jam_active;      /* 0 = GAME MODE, 1 = JAM PERFORMANCE MODE */
    volatile uint8_t  voice_mode;      /* 0..3 (SAME / FM / SAW / TRI) */
    volatile int8_t   octave;          /* -2..+2 */
    volatile uint8_t  mute_mask;       /* bit0=P1, bit1=P2, bit2=TRI, bit3=NOISE (1 = muted) */
    volatile uint8_t  bgm_p1_duty;     /* 0..3 live duty cycle cloned from NES Pulse 1 */
    volatile uint32_t bgm_led_melody;  /* 27-bit key mask for live NES Pulse 1 melody */
    volatile uint32_t bgm_led_harm;    /* 27-bit key mask for live NES Pulse 2 + Triangle */
    volatile uint32_t live_notes;      /* 27-bit snapshot of pressed FM-1 piano keys */

    /* 4 real-time FX knob parameters (0..100) */
    volatile uint8_t  fx_cutoff;       /* KNOB1: default 100 (wide open) */
    volatile uint8_t  fx_crush;        /* KNOB2: default 0 (clean) */
    volatile uint8_t  fx_vib;          /* KNOB3: default 0 (off) */
    volatile uint8_t  fx_echo;         /* KNOB4: default 15 (subtle retro room) */
    volatile uint16_t master_gain;     /* 0..1023 from MASTER pot (default 700) */
    volatile uint8_t  audio_running;   /* 1 when NES/JAM audio is active */

    /* Lock-free SPSC NES BGM ring buffer */
    volatile uint32_t ring_w;
    volatile uint32_t ring_r;

    /* Internal DSP state (ISR-owned) */
    jam_voice_t voices[JAM_MAX_VOICES];
    uint32_t    prev_notes;
    uint32_t    voice_clock;
    int32_t     lp_state;
    uint32_t    lfo_phase;
    uint32_t    crush_cnt;
    int32_t     crush_hold;
    uint32_t    echo_pos;
} jam_engine_t;

static jam_engine_t g_jam;
static int16_t g_nes_ring[JAM_RING_SIZE];
static int16_t g_echo_buf[JAM_ECHO_LEN];

/* Quarter-wave sine table (64 entries, 0..16384 = Q14) -> compact 256-step full sine */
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

/* Base 32-bit phase increments at 44,117.647 Hz for octave 3: C3..B3 (MIDI 48..59).
 * Formula: inc = round(freq * 2^32 / 44117.647). Other octaves shift cleanly by << or >>! */
static const uint32_t JAM_INC_OCT3[12] = {
    12735584u, /* C3  130.81 Hz */
    13492865u, /* C#3 138.59 Hz */
    14295176u, /* D3  146.83 Hz */
    15145193u, /* D#3 155.56 Hz */
    16045753u, /* E3  164.81 Hz */
    16999861u, /* F3  174.61 Hz */
    18010703u, /* F#3 185.00 Hz */
    19081652u, /* G3  196.00 Hz */
    20216281u, /* G#3 207.65 Hz */
    21418379u, /* A3  220.00 Hz */
    22691954u, /* A#3 233.08 Hz */
    24041260u  /* B3  246.94 Hz */
};

static inline uint32_t jam_midi_to_inc(uint8_t midi)
{
    int32_t oct = (int32_t)(midi / 12u) - 4; /* MIDI 48 = C3 -> oct 0 */
    uint32_t semi = (uint32_t)(midi % 12u);
    uint32_t base = JAM_INC_OCT3[semi];
    if (oct >= 0) return base << (uint32_t)oct;
    return base >> (uint32_t)(-oct);
}

/* NTSC NES Pulse timer period thresholds for FM-1 keys 0..26 (F3=53 .. G5=79).
 * Midpoint period between key k and key k+1 (descending order since lower period = higher pitch). */
static const uint16_t JAM_KEY_MID_PERIOD[26] = {
    622, 587, 554, 523, 494, 466, 440, 415, 392, 370, 349, 329, 311,
    293, 277, 261, 246, 233, 219, 207, 195, 184, 174, 164, 155, 146
};

/* Map a NES Pulse timer period (8..2047) to FM-1 piano key index 0..26 (F3..G5).
 * Automatically octave-folds notes below F3 or above G5 so basslines & high leads light up! */
static inline int jam_period_to_key(uint32_t period)
{
    uint32_t i;
    if (period < 16u || period > 2040u)
        return -1;
    /* Fold into F3..G5 range [138..659] by halving/doubling period (= +/- 1 octave) */
    while (period > 659u) period >>= 1;
    while (period < 138u) period <<= 1;
    for (i = 0; i < 26u; i++) {
        if (period >= JAM_KEY_MID_PERIOD[i])
            return (int)i;
    }
    return 26;
}

static void jam_init(void)
{
    uint32_t i;
    g_jam.jam_active = 0;
    g_jam.voice_mode = JAM_VOICE_SAME;
    g_jam.octave = 0;
    g_jam.mute_mask = 0;
    g_jam.bgm_p1_duty = 2; /* 50% square default */
    g_jam.bgm_led_melody = 0;
    g_jam.bgm_led_harm = 0;
    g_jam.live_notes = 0;
    g_jam.fx_cutoff = 100;
    g_jam.fx_crush = 0;
    g_jam.fx_vib = 0;
    g_jam.fx_echo = 15;
    g_jam.master_gain = 720;
    g_jam.audio_running = 0;
    g_jam.ring_w = 0;
    g_jam.ring_r = 0;
    g_jam.prev_notes = 0;
    g_jam.voice_clock = 0;
    g_jam.lp_state = 0;
    g_jam.lfo_phase = 0;
    g_jam.crush_cnt = 0;
    g_jam.crush_hold = 0;
    g_jam.echo_pos = 0;
    for (i = 0; i < JAM_MAX_VOICES; i++) {
        g_jam.voices[i].active = 0;
        g_jam.voices[i].gate = 0;
        g_jam.voices[i].env = 0;
    }
    for (i = 0; i < JAM_RING_SIZE; i++) g_nes_ring[i] = 0;
    for (i = 0; i < JAM_ECHO_LEN; i++) g_echo_buf[i] = 0;
}

static inline uint32_t jam_ring_level(void)
{
    return (uint32_t)(g_jam.ring_w - g_jam.ring_r);
}

static inline void jam_ring_push(int16_t s)
{
    uint32_t w = g_jam.ring_w;
    if ((uint32_t)(w - g_jam.ring_r) >= JAM_RING_SIZE - 4u)
        return; /* drop gracefully if ring is full */
    g_nes_ring[w & JAM_RING_MASK] = s;
    __asm__ volatile("" ::: "memory");
    g_jam.ring_w = w + 1u;
}

static void jam_note_on(uint8_t key_idx)
{
    uint32_t i, slot = 0, best_age = 0xFFFFFFFFu;
    int32_t midi = 53 + (int32_t)key_idx + (int32_t)g_jam.octave * 12;
    if (midi < 29) midi = 29;
    if (midi > 103) midi = 103;

    /* Reuse same key or pick inactive / oldest voice */
    for (i = 0; i < JAM_MAX_VOICES; i++) {
        if (g_jam.voices[i].active && g_jam.voices[i].key_idx == key_idx) {
            slot = i;
            break;
        }
        if (!g_jam.voices[i].active) {
            slot = i;
            best_age = 0;
            break;
        }
        if (g_jam.voices[i].age < best_age) {
            best_age = g_jam.voices[i].age;
            slot = i;
        }
    }
    g_jam.voices[slot].active = 1;
    g_jam.voices[slot].gate = 1;
    g_jam.voices[slot].key_idx = key_idx;
    g_jam.voices[slot].midi_note = (uint8_t)midi;
    g_jam.voices[slot].phase = 0;
    g_jam.voices[slot].phase2 = 0;
    g_jam.voices[slot].phase_inc = jam_midi_to_inc((uint8_t)midi);
    g_jam.voices[slot].env = 4096;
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

/* Render `frames` stereo Q23 samples into `dst` (2 * frames int32_t words).
 * Called directly from fm1_alnk0_irq() at ~44,118 Hz (~5.8 ms per 256-frame half). */
static void jam_render_audio_block(int32_t *dst, uint32_t frames)
{
    static const uint8_t DUTY_THRESH[4] = { 32u, 64u, 128u, 192u };
    uint32_t n, v;
    uint8_t vmode = g_jam.voice_mode;
    uint8_t duty_th = DUTY_THRESH[g_jam.bgm_p1_duty & 3u];
    uint32_t cutoff = g_jam.fx_cutoff;
    uint32_t crush = g_jam.fx_crush;
    uint32_t vib = g_jam.fx_vib;
    uint32_t echo_mix = g_jam.fx_echo;
    int32_t gain = (int32_t)g_jam.master_gain;
    /* LP alpha in Q8: cutoff 0 -> 8 (~200 Hz), cutoff 100 -> 256 (bypass) */
    int32_t lp_alpha = (cutoff >= 98u) ? 256 : (int32_t)(8u + (cutoff * cutoff * 248u) / 10000u);
    uint32_t crush_step = (crush > 5u) ? (1u + (crush / 8u)) : 1u;

    jam_update_keyboard_isr();

    for (n = 0; n < frames; n++) {
        int32_t bgm = 0;
        int32_t synth = 0;
        int32_t sig, echo_rd, out_l, out_r;
        int32_t vib_mod = 0;

        /* 1. Pull NES BGM sample from lock-free ring */
        if (g_jam.audio_running && g_jam.ring_r != g_jam.ring_w) {
            bgm = (int32_t)g_nes_ring[g_jam.ring_r & JAM_RING_MASK];
            g_jam.ring_r++;
        }

        /* 2. LFO vibrato (~5.5 Hz triangle) */
        g_jam.lfo_phase += 535500u; /* ~5.5 Hz @ 44.1 kHz */
        if (vib > 0u) {
            int32_t tri = (int32_t)((g_jam.lfo_phase >> 24) & 0xFFu);
            tri = (tri < 128) ? (tri - 64) : (192 - tri); /* -64..+64 */
            vib_mod = (tri * (int32_t)vib) >> 4; /* subtle pitch bend */
        }

        /* 3. Render active polyphonic JAM synth voices */
        for (v = 0; v < JAM_MAX_VOICES; v++) {
            jam_voice_t *vc = &g_jam.voices[v];
            int32_t sample = 0;
            uint32_t inc;
            if (!vc->active) continue;

            /* Envelope update */
            if (vc->gate) {
                vc->env += 280;
                if (vc->env > 32767) vc->env = 32767;
            } else {
                vc->env -= 14;
                if (vc->env <= 0) {
                    vc->env = 0;
                    vc->active = 0;
                    continue;
                }
            }
            if (vc->mod_env > 1024)
                vc->mod_env -= (vc->mod_env >> 11) + 1;

            inc = vc->phase_inc;
            if (vib_mod != 0)
                inc = (uint32_t)((int32_t)inc + ((int32_t)(inc >> 11) * vib_mod));

            vc->phase += inc;

            if (vmode == JAM_VOICE_SAME) {
                /* Clone live NES Pulse 1 duty cycle */
                sample = ((vc->phase >> 24) < duty_th) ? 12000 : -12000;
            } else if (vmode == JAM_VOICE_FM) {
                /* 2-op FM bell / e-piano: sin(p + mod_idx * sin(2*p)) */
                int32_t mod = jam_sin256(vc->phase >> 23); /* 2:1 ratio */
                int32_t idx = (mod * (vc->mod_env >> 8)) >> 14;
                sample = jam_sin256((vc->phase >> 24) + (uint32_t)idx);
            } else if (vmode == JAM_VOICE_SAW) {
                /* Dual detuned sawtooth lead */
                vc->phase2 += inc + (inc >> 8);
                int32_t s1 = (int32_t)((vc->phase >> 17) & 0x7FFFu) - 16384;
                int32_t s2 = (int32_t)((vc->phase2 >> 17) & 0x7FFFu) - 16384;
                sample = (s1 + s2) >> 1;
            } else {
                /* Warm triangle + sine blend */
                int32_t t = (int32_t)((vc->phase >> 24) & 0xFFu);
                int32_t tri = (t < 128) ? ((t - 64) * 240) : ((192 - t) * 240);
                sample = (tri + jam_sin256(vc->phase >> 24)) >> 1;
            }

            synth += (sample * (vc->env >> 7)) >> 9;
        }

        /* 4. Mix BGM + JAM Synth */
        sig = bgm + synth;

        /* 5. KNOB2: Lo-Fi sample-hold crush */
        if (crush_step > 1u) {
            if (++g_jam.crush_cnt >= crush_step) {
                g_jam.crush_cnt = 0;
                g_jam.crush_hold = sig & ~((int32_t)(crush * 6u));
            }
            sig = g_jam.crush_hold;
        }

        /* 6. KNOB1: Resonant-feel Low-Pass Filter */
        if (lp_alpha < 256) {
            g_jam.lp_state += ((sig - g_jam.lp_state) * lp_alpha) >> 8;
            sig = g_jam.lp_state;
        } else {
            g_jam.lp_state = sig;
        }

        /* 7. KNOB4: Space Echo / Retro Delay Line */
        echo_rd = (int32_t)g_echo_buf[g_jam.echo_pos];
        if (echo_mix > 0u) {
            int32_t fb = sig + ((echo_rd * 45) / 100);
            if (fb > 32767) fb = 32767;
            if (fb < -32768) fb = -32768;
            g_echo_buf[g_jam.echo_pos] = (int16_t)fb;
            out_l = sig + ((echo_rd * (int32_t)echo_mix) / 160);
            /* Slight stereo spread on echo tap */
            out_r = sig + ((g_echo_buf[(g_jam.echo_pos - 768u) & JAM_ECHO_MASK] * (int32_t)echo_mix) / 160);
        } else {
            g_echo_buf[g_jam.echo_pos] = 0;
            out_l = sig;
            out_r = sig;
        }
        g_jam.echo_pos = (g_jam.echo_pos + 1u) & JAM_ECHO_MASK;

        /* 8. Soft clip & scale to Q23 signed stereo (-8388608..8388607) with MASTER pot */
        if (out_l > 30000) out_l = 30000;
        if (out_l < -30000) out_l = -30000;
        if (out_r > 30000) out_r = 30000;
        if (out_r < -30000) out_r = -30000;

        /* Q15 * gain(0..1023) -> shift to Q23 headroom (~50% peak to prevent headphone clipping) */
        dst[2u * n]      = (out_l * gain) >> 3;
        dst[2u * n + 1u] = (out_r * gain) >> 3;
    }
}
