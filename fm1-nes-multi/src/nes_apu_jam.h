/* SPDX-License-Identifier: MPL-2.0 */
/* 32-bit fixed-point NES APU for bare-metal M-VAVE FM-1 (replaces PeakRacing/nes/src/nes_apu.c).
 *
 * Improvements over upstream nes_apu.c:
 *   - Pure 32-bit arithmetic (zero 64-bit divisions -> freestanding pi32v2 friendly!)
 *   - Live per-channel Mute Mask (Pulse 1 / Pulse 2 / Triangle / Noise)
 *   - Live BGM note extraction -> lights up FM-1's 27 piano key LEDs in real time!
 *   - Live Pulse 1 duty cycle export -> JAM Mode "SAME NES" clones the exact game timbre!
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
    {0, 1, 0, 0, 0, 0, 0, 0}, /* 12.5% */
    {0, 1, 1, 0, 0, 0, 0, 0}, /* 25%   */
    {0, 1, 1, 1, 1, 0, 0, 0}, /* 50%   */
    {1, 0, 0, 1, 1, 1, 1, 1}, /* 75%   */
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
    if (p->negate) {
        target = (uint16_t)(target - delta - (is_p1 ? 1u : 0u));
    } else {
        target = (uint16_t)(target + delta);
    }
    if (p->sweep_divider == 0 && p->enabled && p->shift > 0 && p->cur_period >= 8 && target <= 0x7FFu) {
        p->cur_period = target;
    }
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

    if (apu->triangle.linear_restart) {
        apu->triangle.linear_counter = apu->triangle.linear_counter_load;
    } else if (apu->triangle.linear_counter > 0) {
        apu->triangle.linear_counter--;
    }
    if (!apu->triangle.len_counter_halt)
        apu->triangle.linear_restart = 0;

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

static void fm1_apu_render_segment(nes_t *nes)
{
    nes_apu_t *apu = &nes->nes_apu;
    uint32_t seg = (uint32_t)(apu->clock_count & 3u);
    uint32_t count = (seg == 3u) ? (NES_APU_SAMPLE_PER_SYNC - 3u * (NES_APU_SAMPLE_PER_SYNC / 4u))
                                 : (NES_APU_SAMPLE_PER_SYNC / 4u);
    uint8_t mute = g_jam.mute_mask;

    pulse_t *p1 = &apu->pulse1;
    uint8_t p1_on = apu->status_pulse1 && p1->length_counter > 0 && p1->cur_period >= 8u && p1->cur_period < 0x800u;
    uint8_t p1_vol = p1_on ? (p1->constant_volume ? p1->envelope_lowers : p1->envelope_volume) : 0u;
    uint32_t p1_inc = p1_on ? (166234u / ((uint32_t)p1->cur_period + 1u)) : 0u;
    const uint8_t *p1_duty = fm1_apu_duty_wave[p1->duty];

    pulse_t *p2 = &apu->pulse2;
    uint8_t p2_on = apu->status_pulse2 && p2->length_counter > 0 && p2->cur_period >= 8u && p2->cur_period < 0x800u;
    uint8_t p2_vol = p2_on ? (p2->constant_volume ? p2->envelope_lowers : p2->envelope_volume) : 0u;
    uint32_t p2_inc = p2_on ? (166234u / ((uint32_t)p2->cur_period + 1u)) : 0u;
    const uint8_t *p2_duty = fm1_apu_duty_wave[p2->duty];

    triangle_t *tri = &apu->triangle;
    uint8_t tri_on = apu->status_triangle && tri->length_counter > 0 && tri->linear_counter > 0 && tri->cur_period >= 2u;
    uint32_t tri_inc = tri_on ? (83117u / ((uint32_t)tri->cur_period + 1u)) : 0u;

    noise_t *noi = &apu->noise;
    uint8_t noi_on = apu->status_noise && noi->length_counter > 0;
    uint8_t noi_vol = noi_on ? (noi->constant_volume ? noi->volume_envelope : noi->envelope_volume) : 0u;
    uint32_t noi_inc = noi_on ? (2659741u / (uint32_t)fm1_apu_noise_period[noi->noise_period]) : 0u;
    uint8_t noi_mode = noi->loop_noise;

    /* Export live BGM notes -> FM-1 27-key LED lightshow & live Pulse 1 duty cloning! */
    {
        uint32_t mel_mask = 0, harm_mask = 0;
        if (p1_on && p1_vol > 0u) {
            int k = jam_period_to_key(p1->cur_period);
            if (k >= 0) mel_mask |= (1u << (uint32_t)k);
            g_jam.bgm_p1_duty = p1->duty;
        }
        if (p2_on && p2_vol > 0u) {
            int k = jam_period_to_key(p2->cur_period);
            if (k >= 0) harm_mask |= (1u << (uint32_t)k);
        }
        if (tri_on) {
            int k = jam_period_to_key((uint32_t)tri->cur_period * 2u);
            if (k >= 0) harm_mask |= (1u << (uint32_t)k);
        }
        g_jam.bgm_led_melody = mel_mask;
        g_jam.bgm_led_harm = harm_mask;
    }

    /* Apply user channel mute buttons (ENV=P1, LFO=P2, ARP=TRI, SEQ=NOISE) */
    if (mute & 1u) p1_vol = 0;
    if (mute & 2u) p2_vol = 0;
    if (mute & 4u) tri_on = 0;
    if (mute & 8u) noi_vol = 0;

    uint32_t p1_ph = p1->phase_acc;
    uint32_t p2_ph = p2->phase_acc;
    uint32_t tr_ph = tri->phase_acc;
    uint32_t n_acc = noi->lfsr_acc;
    uint16_t lfsr  = noi->lfsr;
    uint32_t i;

    for (i = 0; i < count; i++) {
        int32_t s_p1 = p1_vol ? (p1_duty[(p1_ph >> 13) & 7u] ? (int32_t)p1_vol : -(int32_t)p1_vol) : 0;
        int32_t s_p2 = p2_vol ? (p2_duty[(p2_ph >> 13) & 7u] ? (int32_t)p2_vol : -(int32_t)p2_vol) : 0;
        int32_t s_tr = tri_on ? ((int32_t)fm1_apu_tri_wave[(tr_ph >> 11) & 31u] - 7) : 0;
        int32_t s_no = 0;

        p1_ph += p1_inc;
        p2_ph += p2_inc;
        tr_ph += tri_inc;

        if (noi_on) {
            uint32_t steps;
            n_acc += noi_inc;
            steps = n_acc >> 16;
            n_acc &= 0xFFFFu;
            while (steps--) {
                uint16_t fb = (uint16_t)((((lfsr ^ (noi_mode ? (lfsr >> 6) : (lfsr >> 1))) & 1u)) << 14);
                lfsr = (uint16_t)((lfsr >> 1) | fb);
            }
            if (noi_vol)
                s_no = (lfsr & 1u) ? (int32_t)noi_vol : -(int32_t)noi_vol;
        }

        /* Balanced centered signed 16-bit NES mix (headroom left for 6-voice JAM Synth) */
        int32_t mixed = (s_p1 + s_p2) * 320 + s_tr * 420 + s_no * 220;
        jam_ring_push((int16_t)mixed);
    }

    p1->phase_acc = p1_ph;
    p2->phase_acc = p2_ph;
    tri->phase_acc = tr_ph;
    noi->lfsr_acc = n_acc;
    noi->lfsr = lfsr;
}

static void fm1_apu_clock_tick_only(nes_t *nes)
{
    static uint32_t tempo_step;
    uint32_t step = tempo_step++;
    if (nes->nes_apu.mode) {
        uint32_t m = step % 5u;
        if (m == 0u || m == 2u) {
            fm1_apu_clock_env_and_linear(nes);
        } else if (m == 1u || m == 4u) {
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        }
    } else {
        uint32_t m = step & 3u;
        if (m == 0u || m == 2u) {
            fm1_apu_clock_env_and_linear(nes);
        } else {
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        }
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
        if (m == 0u || m == 2u) {
            fm1_apu_clock_env_and_linear(nes);
        } else if (m == 1u || m == 4u) {
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        }
    } else {
        uint32_t m = step & 3u;
        if (m == 0u || m == 2u) {
            fm1_apu_clock_env_and_linear(nes);
        } else if (m == 1u) {
            fm1_apu_clock_len_and_sweep(nes);
            fm1_apu_clock_env_and_linear(nes);
        } else {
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
