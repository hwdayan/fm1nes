/* SPDX-License-Identifier: MPL-2.0 */
/* 32-bit fixed-point NES APU for bare-metal M-VAVE FM-1 (v3.0):
 *   - Q24 exact NTSC pitch (< 0.005 cents) @ 44,117.647 Hz, 734 samples/frame
 *   - Per-voice 10-waveform replacement (ORIG / 12%SQ / 25%SQ / 50%SQ / TRI / SAW / SINE / FMBELL / ORGAN / BYTEB)
 *   - Per-voice 8-BIT / 16-BIT / FLOAT texture engine + LPF + VOL + Space send (Bass stays dry & punchy!)
 *   - Ultra-fast 100% authentic RAW bypass path when g_jam.fx_bypass == 1!
 */
#pragma once
#include "nes.h"
#include "synth_jam.h"
#include "apu_looper.h"

static const uint8_t fm1_apu_len_table[32] = {
    10, 254, 20,  2, 40,  4, 80,  6, 160,  8, 60, 10, 14, 12, 26, 14,
    12,  16, 24, 18, 48, 20, 96, 22, 192, 24, 72, 26, 16, 28, 32, 30
};

static const uint8_t fm1_apu_duty_wave[4][8] = {
    {0, 1, 0, 0, 0, 0, 0, 0},
    {0, 1, 1, 0, 0, 0, 0, 0},
    {0, 1, 1, 1, 1, 0, 0, 0},
    {1, 0, 0, 1, 1, 1, 1, 1},
};

static const uint8_t fm1_apu_tri_wave[32] = {
    15, 14, 13, 12, 11, 10,  9,  8,  7,  6,  5,  4,  3,  2,  1,  0,
     0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, 14, 15
};

static const uint16_t fm1_apu_noise_period[16] = {
    4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068
};

static void fm1_apu_clock_pulse_env(pulse_t *p)
{
    if (p->envelope_restart) {
        p->envelope_restart = 0;
        p->envelope_volume = 15;
        p->envelope_divider = p->envelope_lowers;
    } else if (p->envelope_divider == 0) {
        p->envelope_divider = p->envelope_lowers;
        if (p->envelope_volume > 0) p->envelope_volume--;
        else if (p->len_counter_halt) p->envelope_volume = 15;
    } else {
        p->envelope_divider--;
    }
}

static void fm1_apu_clock_pulse_sweep(pulse_t *p, int is_p1)
{
    uint16_t target = p->cur_period;
    uint16_t delta = target >> p->shift;
    target = p->negate ? (uint16_t)(target - delta - (is_p1 ? 1u : 0u)) : (uint16_t)(target + delta);
    if (p->sweep_divider == 0 && p->enabled && p->shift > 0 && p->cur_period >= 8 && target <= 0x7FFu)
        p->cur_period = target;
    if (p->sweep_divider == 0 || p->sweep_reload) {
        p->sweep_divider = p->period;
        p->sweep_reload = 0;
    } else {
        p->sweep_divider--;
    }
}

static void fm1_apu_clock_env_and_linear(nes_t *nes)
{
    nes_apu_t *apu = &nes->nes_apu;
    fm1_apu_clock_pulse_env(&apu->pulse1);
    fm1_apu_clock_pulse_env(&apu->pulse2);
    if (apu->triangle.linear_restart) apu->triangle.linear_counter = apu->triangle.linear_counter_load;
    else if (apu->triangle.linear_counter > 0) apu->triangle.linear_counter--;
    if (!apu->triangle.len_counter_halt) apu->triangle.linear_restart = 0;

    if (apu->noise.envelope_restart) {
        apu->noise.envelope_restart = 0;
        apu->noise.envelope_volume = 15;
        apu->noise.envelope_divider = apu->noise.volume_envelope;
    } else if (apu->noise.envelope_divider == 0) {
        apu->noise.envelope_divider = apu->noise.volume_envelope;
        if (apu->noise.envelope_volume > 0) apu->noise.envelope_volume--;
        else if (apu->noise.len_counter_halt) apu->noise.envelope_volume = 15;
    } else {
        apu->noise.envelope_divider--;
    }
}

static void fm1_apu_clock_len_and_sweep(nes_t *nes)
{
    nes_apu_t *apu = &nes->nes_apu;
    if (!apu->pulse1.len_counter_halt && apu->pulse1.length_counter > 0) apu->pulse1.length_counter--;
    if (!apu->pulse2.len_counter_halt && apu->pulse2.length_counter > 0) apu->pulse2.length_counter--;
    if (!apu->triangle.len_counter_halt && apu->triangle.length_counter > 0) apu->triangle.length_counter--;
    if (!apu->noise.len_counter_halt && apu->noise.length_counter > 0) apu->noise.length_counter--;
    fm1_apu_clock_pulse_sweep(&apu->pulse1, 1);
    fm1_apu_clock_pulse_sweep(&apu->pulse2, 0);
}

static inline int32_t ch_alpha_from_pct(uint8_t pct)
{
    if (pct >= 96u) return 256;
    return 24 + (((int32_t)pct * (int32_t)pct * 232) / 10000);
}

static void fm1_apu_render_segment(nes_t *nes)
{
    nes_apu_t *apu = &nes->nes_apu;
    uint32_t seg = (uint32_t)(apu->clock_count & 3u);
    uint32_t count = (seg >= 2u) ? 184u : 183u;
    uint8_t mute = g_jam.mute_mask;
    uint8_t bypass = g_jam.fx_bypass;

    pulse_t *p1 = &apu->pulse1;
    uint8_t p1_on = apu->status_pulse1 && p1->length_counter > 0 && p1->cur_period >= 8u && p1->cur_period < 0x800u;
    uint8_t p1_vol = p1_on ? (p1->constant_volume ? p1->envelope_lowers : p1->envelope_volume) : 0u;
    uint32_t p1_inc = p1_on ? (42538800u / ((uint32_t)p1->cur_period + 1u)) : 0u;
    const uint8_t *p1_duty = fm1_apu_duty_wave[p1->duty];
    uint8_t p1_is_sfx = (p1->enabled && p1->shift > 0u);

    pulse_t *p2 = &apu->pulse2;
    uint8_t p2_on = apu->status_pulse2 && p2->length_counter > 0 && p2->cur_period >= 8u && p2->cur_period < 0x800u;
    uint8_t p2_vol = p2_on ? (p2->constant_volume ? p2->envelope_lowers : p2->envelope_volume) : 0u;
    uint32_t p2_inc = p2_on ? (42538800u / ((uint32_t)p2->cur_period + 1u)) : 0u;
    const uint8_t *p2_duty = fm1_apu_duty_wave[p2->duty];
    uint8_t p2_is_sfx = (p2->enabled && p2->shift > 0u);

    triangle_t *tri = &apu->triangle;
    uint8_t tri_on = apu->status_triangle && tri->length_counter > 0 && tri->linear_counter > 0 && tri->cur_period >= 2u;
    uint32_t tri_inc = tri_on ? (21269400u / ((uint32_t)tri->cur_period + 1u)) : 0u;

    noise_t *noi = &apu->noise;
    uint8_t noi_on = apu->status_noise && noi->length_counter > 0;
    uint8_t noi_vol = noi_on ? (noi->constant_volume ? noi->volume_envelope : noi->envelope_volume) : 0u;
    uint32_t noi_inc = noi_on ? (2658677u / (uint32_t)fm1_apu_noise_period[noi->noise_period]) : 0u;
    uint8_t noi_mode = noi->loop_noise;

    /* Extract 3-tier LED note bitmasks (Lead / Secondary / Sweep SFX) */
    {
        uint32_t lead_m = 0, sec_m = 0, sfx_m = 0;
        if (p1_on && p1_vol > 0u) {
            int k = jam_period_to_key(p1->cur_period);
            if (k >= 0) {
                if (p1_is_sfx) sfx_m |= (1u << (uint32_t)k);
                else lead_m |= (1u << (uint32_t)k);
            }
            if (!p1_is_sfx) g_jam.bgm_p1_duty = p1->duty;
        }
        if (p2_on && p2_vol > 0u) {
            int k = jam_period_to_key(p2->cur_period);
            if (k >= 0) {
                if (p2_is_sfx) sfx_m |= (1u << (uint32_t)k);
                else sec_m |= (1u << (uint32_t)k);
            }
        }
        if (tri_on) {
            int k = jam_period_to_key((uint32_t)tri->cur_period * 2u);
            if (k >= 0) sec_m |= (1u << (uint32_t)k);
        }
        g_jam.bgm_led_lead = lead_m;
        g_jam.bgm_led_sec  = sec_m;
        g_jam.bgm_led_sfx  = sfx_m;
    }

    if (mute & 1u) p1_vol = 0;
    if (mute & 2u) p2_vol = 0;
    if (mute & 4u) tri_on = 0;
    if (mute & 8u) noi_vol = 0;

    uint32_t p1_ph = p1->phase_acc, p2_ph = p2->phase_acc, tr_ph = tri->phase_acc;
    uint32_t n_acc = noi->lfsr_acc;
    uint16_t lfsr  = noi->lfsr;
    uint32_t i;

    /* Ultra-fast 100% pure original NES path when FX Bypass is ON */
    if (bypass) {
        int32_t p1_amp = (int32_t)p1_vol * 340;
        int32_t p2_amp = (int32_t)p2_vol * 320;
        int32_t no_amp = (int32_t)noi_vol * 240;
        for (i = 0; i < count; i++) {
            int32_t s_p1 = p1_amp ? (p1_duty[(p1_ph >> 21) & 7u] ? p1_amp : -p1_amp) : 0;
            int32_t s_p2 = p2_amp ? (p2_duty[(p2_ph >> 21) & 7u] ? p2_amp : -p2_amp) : 0;
            int32_t s_tr = tri_on ? ((int32_t)fm1_apu_tri_wave[(tr_ph >> 19) & 31u] - 7) * 420 : 0;
            int32_t s_no = 0;
            p1_ph += p1_inc; p2_ph += p2_inc; tr_ph += tri_inc;
            if (noi_on) {
                uint32_t steps;
                n_acc += noi_inc;
                steps = n_acc >> 16;
                n_acc &= 0xFFFFu;
                while (steps--) {
                    uint16_t fb = (uint16_t)((((lfsr ^ (noi_mode ? (lfsr >> 6) : (lfsr >> 1))) & 1u)) << 14);
                    lfsr = (uint16_t)((lfsr >> 1) | fb);
                }
                if (no_amp) s_no = (lfsr & 1u) ? no_amp : -no_amp;
            }
            int32_t dry = s_p1 + s_p2 + s_tr + s_no;
            if (dry > 30000) dry = 30000;
            if (dry < -30000) dry = -30000;
            jam_ring_push_pair((int16_t)dry, 0);
        }
        p1->phase_acc = p1_ph; p2->phase_acc = p2_ph; tri->phase_acc = tr_ph;
        noi->lfsr_acc = n_acc; noi->lfsr = lfsr;
        return;
    }

    /* Per-voice waveform, texture (8-bit/16-bit/Float), LPF, VOL & Space send! */
    uint8_t w_p1 = jam_pct_to_wave(g_jam.p0[FX_TGT_LEAD][0], 0);
    uint8_t b_p1 = jam_pct_to_bit(g_jam.p0[FX_TGT_LEAD][1]);
    int32_t s_p1_w = ((int32_t)g_jam.p0[FX_TGT_LEAD][3] * 256) / 100;
    int32_t a_p1 = ch_alpha_from_pct(g_jam.p1[FX_TGT_LEAD][0]);
    int32_t v_p1 = ((int32_t)g_jam.p1[FX_TGT_LEAD][3] * 380) / 100;

    uint8_t w_p2 = jam_pct_to_wave(g_jam.p0[FX_TGT_HARM][0], 0);
    uint8_t b_p2 = jam_pct_to_bit(g_jam.p0[FX_TGT_HARM][1]);
    int32_t s_p2_w = ((int32_t)g_jam.p0[FX_TGT_HARM][3] * 256) / 100;
    int32_t a_p2 = ch_alpha_from_pct(g_jam.p1[FX_TGT_HARM][0]);
    int32_t v_p2 = ((int32_t)g_jam.p1[FX_TGT_HARM][3] * 360) / 100;

    uint8_t w_tr = jam_pct_to_wave(g_jam.p0[FX_TGT_BASS][0], 0);
    uint8_t b_tr = jam_pct_to_bit(g_jam.p0[FX_TGT_BASS][1]);
    int32_t a_tr = ch_alpha_from_pct(g_jam.p1[FX_TGT_BASS][0]);
    int32_t v_tr = ((int32_t)g_jam.p1[FX_TGT_BASS][3] * (380 + (int32_t)g_jam.p0[FX_TGT_BASS][3] * 3)) / 100;

    uint8_t w_no = jam_pct_to_wave(g_jam.p0[FX_TGT_DRUM][0], 1);
    uint8_t b_no = jam_pct_to_bit(g_jam.p0[FX_TGT_DRUM][1]);
    int32_t s_no_w = ((int32_t)g_jam.p0[FX_TGT_DRUM][3] * 256) / 100;
    int32_t a_no = ch_alpha_from_pct(g_jam.p1[FX_TGT_DRUM][0]);
    int32_t v_no = ((int32_t)g_jam.p1[FX_TGT_DRUM][3] * (200 + (int32_t)g_jam.p0[FX_TGT_DRUM][2] * 2)) / 100;

    /* If ALL target selects a global waveform != ORIG, allow overriding ORIG channels smoothly! */
    uint8_t w_all = jam_pct_to_wave(g_jam.p0[FX_TGT_ALL][0], 0);
    if (w_all != WAVE_ORIG) {
        if (w_p1 == WAVE_ORIG) w_p1 = w_all;
        if (w_p2 == WAVE_ORIG) w_p2 = w_all;
        if (w_tr == WAVE_ORIG) w_tr = w_all;
    }

    int32_t lp0 = g_jam.ch_lp[0], lp1 = g_jam.ch_lp[1], lp2 = g_jam.ch_lp[2], lp3 = g_jam.ch_lp[3];
    int32_t f0 = g_jam.ch_flt[0], f1 = g_jam.ch_flt[1], f2 = g_jam.ch_flt[2], f3 = g_jam.ch_flt[3];
    uint32_t bt = g_jam.ch_byte_t[3];

    for (i = 0; i < count; i++) {
        int32_t s_p1 = 0, s_p2 = 0, s_tr = 0, s_no = 0;

        if (p1_vol) {
            if (w_p1 == WAVE_ORIG)
                s_p1 = (p1_duty[(p1_ph >> 21) & 7u] ? (int32_t)p1_vol : -(int32_t)p1_vol) * v_p1;
            else {
                int32_t osc = jam_osc_wave(w_p1, p1_ph << 8, (p1_ph << 8) + (p1_ph << 1), 128u, 22000, 32);
                s_p1 = ((osc * (int32_t)p1_vol) >> 15) * v_p1;
            }
        }
        if (p2_vol) {
            if (w_p2 == WAVE_ORIG)
                s_p2 = (p2_duty[(p2_ph >> 21) & 7u] ? (int32_t)p2_vol : -(int32_t)p2_vol) * v_p2;
            else {
                int32_t osc = jam_osc_wave(w_p2, p2_ph << 8, (p2_ph << 8) + (p2_ph << 1), 128u, 20000, 28);
                s_p2 = ((osc * (int32_t)p2_vol) >> 15) * v_p2;
            }
        }
        if (tri_on) {
            if (w_tr == WAVE_ORIG)
                s_tr = ((int32_t)fm1_apu_tri_wave[(tr_ph >> 19) & 31u] - 7) * v_tr;
            else {
                int32_t osc = jam_osc_wave(w_tr, tr_ph << 8, (tr_ph << 8) + (tr_ph << 1), 128u, 18000, 24);
                s_tr = (osc * v_tr) >> 11;
            }
        }

        p1_ph += p1_inc;
        p2_ph += p2_inc;
        tr_ph += tri_inc;

        if (noi_on) {
            uint32_t steps;
            uint8_t mode = (w_no == DWAVE_METAL) ? 1u : noi_mode;
            n_acc += noi_inc;
            steps = n_acc >> 16;
            n_acc &= 0xFFFFu;
            while (steps--) {
                uint16_t fb = (uint16_t)((((lfsr ^ (mode ? (lfsr >> 6) : (lfsr >> 1))) & 1u)) << 14);
                lfsr = (uint16_t)((lfsr >> 1) | fb);
            }
            if (noi_vol) {
                if (w_no == DWAVE_KICK) {
                    /* Thumpy retro kick-toned low percussion */
                    int32_t k = jam_sin256((bt >> 3) & 0xFFu);
                    s_no = (((k >> 1) + ((lfsr & 1u) ? 4096 : -4096)) * (int32_t)noi_vol) >> 15;
                    s_no *= v_no;
                } else if (w_no == DWAVE_CRUSH) {
                    s_no = ((lfsr & 3u) ? (int32_t)noi_vol : -(int32_t)noi_vol) * v_no;
                } else if (w_no == DWAVE_BYTEB) {
                    uint32_t b = ((bt >> 2) ^ (bt >> 5) ^ lfsr) & 0xFFu;
                    s_no = ((((int32_t)b - 128) * (int32_t)noi_vol) >> 7) * v_no;
                } else {
                    s_no = ((lfsr & 1u) ? (int32_t)noi_vol : -(int32_t)noi_vol) * v_no;
                }
            }
            bt++;
        }

        /* Per-channel 8-bit / 16-bit / Float texture + LPF + warm bass saturation */
        s_p1 = jam_apply_bit_texture(s_p1, b_p1, &f0);
        s_p2 = jam_apply_bit_texture(s_p2, b_p2, &f1);
        s_tr = jam_apply_bit_texture(s_tr, b_tr, &f2);
        s_no = jam_apply_bit_texture(s_no, b_no, &f3);

        if (a_p1 < 256) { lp0 += ((s_p1 - lp0) * a_p1) >> 8; s_p1 = lp0; } else lp0 = s_p1;
        if (a_p2 < 256) { lp1 += ((s_p2 - lp1) * a_p2) >> 8; s_p2 = lp1; } else lp1 = s_p2;
        if (a_tr < 256) { lp2 += ((s_tr - lp2) * a_tr) >> 8; s_tr = lp2; } else lp2 = s_tr;
        if (s_tr > 7500) s_tr = 7500 + ((s_tr - 7500) >> 2);
        if (s_tr < -7500) s_tr = -7500 + ((s_tr + 7500) >> 2);
        if (a_no < 256) { lp3 += ((s_no - lp3) * a_no) >> 8; s_no = lp3; } else lp3 = s_no;

        int32_t dry = s_p1 + s_p2 + s_tr + s_no;
        int32_t wet = ((s_p1 * s_p1_w) + (s_p2 * s_p2_w) + (s_no * s_no_w)) >> 8;

        if (dry > 30000) dry = 30000;
        if (dry < -30000) dry = -30000;
        if (wet > 30000) wet = 30000;
        if (wet < -30000) wet = -30000;
        jam_ring_push_pair((int16_t)dry, (int16_t)wet);
    }

    g_jam.ch_lp[0] = lp0; g_jam.ch_lp[1] = lp1; g_jam.ch_lp[2] = lp2; g_jam.ch_lp[3] = lp3;
    g_jam.ch_flt[0] = f0; g_jam.ch_flt[1] = f1; g_jam.ch_flt[2] = f2; g_jam.ch_flt[3] = f3;
    g_jam.ch_byte_t[3] = bt;
    p1->phase_acc = p1_ph; p2->phase_acc = p2_ph; tri->phase_acc = tr_ph;
    noi->lfsr_acc = n_acc; noi->lfsr = lfsr;
}

static void fm1_apu_clock_tick_only(nes_t *nes)
{
    static uint32_t tempo_step;
    uint32_t step = tempo_step++;
    if (nes->nes_apu.mode) {
        uint32_t m = step % 5u;
        if (m == 0u || m == 2u) fm1_apu_clock_env_and_linear(nes);
        else if (m == 1u || m == 4u) { fm1_apu_clock_len_and_sweep(nes); fm1_apu_clock_env_and_linear(nes); }
    } else {
        uint32_t m = step & 3u;
        if (m == 0u || m == 2u) fm1_apu_clock_env_and_linear(nes);
        else { fm1_apu_clock_len_and_sweep(nes); fm1_apu_clock_env_and_linear(nes); }
    }
}

void nes_apu_init(nes_t *nes)
{
    nes->nes_apu.status = 0;
    nes->nes_apu.noise.lfsr = 1;
}

void nes_apu_frame(nes_t *nes)
{
    uint32_t step = (uint32_t)nes->nes_apu.clock_count;
    if (nes->nes_apu.mode) {
        uint32_t m = step % 5u;
        if (m == 0u || m == 2u) fm1_apu_clock_env_and_linear(nes);
        else if (m == 1u || m == 4u) { fm1_apu_clock_len_and_sweep(nes); fm1_apu_clock_env_and_linear(nes); }
    } else {
        uint32_t m = step & 3u;
        if (m == 0u || m == 2u) fm1_apu_clock_env_and_linear(nes);
        else if (m == 1u) { fm1_apu_clock_len_and_sweep(nes); fm1_apu_clock_env_and_linear(nes); }
        else {
            if (!nes->nes_apu.irq_inhibit_flag) {
                nes->nes_apu.frame_interrupt = 1;
                nes_cpu_irq(nes);
            }
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        }
    }
    fm1_apu_render_segment(nes);
    nes->nes_apu.clock_count++;
}

uint8_t nes_read_apu_register(nes_t *nes, uint16_t address)
{
    uint8_t data = 0;
    if (address == 0x4015u) {
        data = nes->nes_apu.status & 0xC0u;
        if (nes->nes_apu.pulse1.length_counter) data |= 1u;
        if (nes->nes_apu.pulse2.length_counter) data |= 2u;
        if (nes->nes_apu.triangle.length_counter) data |= 4u;
        if (nes->nes_apu.noise.length_counter) data |= 8u;
        if (nes->nes_apu.dmc.load_counter) data |= 16u;
        nes->nes_apu.frame_interrupt = 0;
        nes->nes_cpu.irq_pending = 0;
    }
    return data;
}

void nes_write_apu_register(nes_t *nes, uint16_t address, uint8_t data)
{
    nes_apu_t *apu = &nes->nes_apu;
    apu_looper_on_write(address, data);
    switch (address) {
    case 0x4000u: apu->pulse1.control0 = data; break;
    case 0x4001u: apu->pulse1.control1 = data; apu->pulse1.sweep_reload = 1; break;
    case 0x4002u:
        apu->pulse1.timer_low = data;
        apu->pulse1.cur_period = (uint16_t)((apu->pulse1.timer_high << 8) | apu->pulse1.timer_low);
        break;
    case 0x4003u:
        apu->pulse1.control3 = data;
        if (apu->status_pulse1) apu->pulse1.length_counter = fm1_apu_len_table[apu->pulse1.len_counter_load];
        apu->pulse1.cur_period = (uint16_t)((apu->pulse1.timer_high << 8) | apu->pulse1.timer_low);
        apu->pulse1.envelope_restart = 1;
        apu->pulse1.phase_acc = 0;
        break;
    case 0x4004u: apu->pulse2.control0 = data; break;
    case 0x4005u: apu->pulse2.control1 = data; apu->pulse2.sweep_reload = 1; break;
    case 0x4006u:
        apu->pulse2.timer_low = data;
        apu->pulse2.cur_period = (uint16_t)((apu->pulse2.timer_high << 8) | apu->pulse2.timer_low);
        break;
    case 0x4007u:
        apu->pulse2.control3 = data;
        if (apu->status_pulse2) apu->pulse2.length_counter = fm1_apu_len_table[apu->pulse2.len_counter_load];
        apu->pulse2.cur_period = (uint16_t)((apu->pulse2.timer_high << 8) | apu->pulse2.timer_low);
        apu->pulse2.envelope_restart = 1;
        apu->pulse2.phase_acc = 0;
        break;
    case 0x4008u: apu->triangle.control0 = data; break;
    case 0x400Au:
        apu->triangle.timer_low = data;
        apu->triangle.cur_period = (uint16_t)((apu->triangle.timer_high << 8) | apu->triangle.timer_low);
        break;
    case 0x400Bu:
        apu->triangle.control3 = data;
        if (apu->status_triangle) apu->triangle.length_counter = fm1_apu_len_table[apu->triangle.len_counter_load];
        apu->triangle.cur_period = (uint16_t)((apu->triangle.timer_high << 8) | apu->triangle.timer_low);
        apu->triangle.linear_restart = 1;
        break;
    case 0x400Cu: apu->noise.control0 = data; break;
    case 0x400Eu: apu->noise.control2 = data; break;
    case 0x400Fu:
        apu->noise.control3 = data;
        if (apu->status_noise) apu->noise.length_counter = fm1_apu_len_table[apu->noise.len_counter_load];
        apu->noise.envelope_restart = 1;
        break;
    case 0x4010u: apu->dmc.control0 = data; break;
    case 0x4011u: apu->dmc.control1 = data; break;
    case 0x4012u: apu->dmc.sample_address = data; break;
    case 0x4013u: apu->dmc.sample_length = data; break;
    case 0x4015u:
        apu->status = data;
        if (!apu->status_pulse1) apu->pulse1.length_counter = 0;
        if (!apu->status_pulse2) apu->pulse2.length_counter = 0;
        if (!apu->status_triangle) apu->triangle.length_counter = 0;
        if (!apu->status_noise) apu->noise.length_counter = 0;
        break;
    case 0x4017u:
        apu->frame_counter = data;
        if (apu->irq_inhibit_flag) {
            apu->frame_interrupt = 0;
            nes->nes_cpu.irq_pending = 0;
        }
        if (apu->mode) {
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        }
        break;
    default:
        break;
    }
}
