/* SPDX-License-Identifier: MPL-2.0 */
/* APU Register Event Recorder & Seamless Freeze-Looper ("REC" button in FM-1 NES Multi).
 *
 * Captures live writes to NES APU registers ($4000..$4017) into a 32 KiB SRAM buffer
 * (up to 8,192 events ~= 20-40 seconds of NES music). When stopped (2nd REC press),
 * freezes the 6502/PPU game safely in place and loops the real APU register stream
 * indefinitely with full 27-key LED lightshow, per-channel mute, and JAM Synth!
 * Press PLAY (or REC again) to unfreeze and return to gameplay immediately.
 */
#pragma once
#include <stdint.h>
#include "nes.h"

#define APU_LOOP_MAX_EVENTS 8192u /* 8192 * 4B = 32 KiB SRAM */

enum {
    APU_LOOP_IDLE   = 0,
    APU_LOOP_REC    = 1,
    APU_LOOP_PLAY   = 2,
    APU_LOOP_PAUSED = 3
};

typedef struct {
    uint16_t frame;
    uint8_t  reg;   /* 0..23 -> $4000 + reg */
    uint8_t  val;
} apu_loop_ev_t;

typedef struct {
    uint8_t       state;            /* APU_LOOP_IDLE / REC / PLAY */
    uint8_t       replaying;        /* 1 while feeding events back to APU (don't re-record) */
    uint8_t       speed_pct;        /* 40..150 (100 = normal speed, pitch-preserving!) */
    uint16_t      speed_acc;        /* fractional accumulator for tempo scaling */
    uint8_t       shadow_regs[24];  /* continuously tracks latest $4000..$4017 writes */
    uint8_t       init_regs[24];    /* snapshot taken at REC start for clean loop wrap */
    uint32_t      event_count;
    uint32_t      rec_frame;
    uint32_t      loop_frames;
    uint32_t      play_frame;
    uint32_t      play_idx;
    nes_apu_t     saved_apu;        /* pre-freeze APU state restored on return to game */
} apu_looper_t;

static apu_looper_t g_looper;
static apu_loop_ev_t g_loop_events[APU_LOOP_MAX_EVENTS];

static void apu_looper_reset(void)
{
    uint32_t i;
    g_looper.state = APU_LOOP_IDLE;
    g_looper.replaying = 0;
    g_looper.speed_pct = 100u;
    g_looper.speed_acc = 0u;
    g_looper.event_count = 0;
    g_looper.rec_frame = 0;
    g_looper.loop_frames = 0;
    g_looper.play_frame = 0;
    g_looper.play_idx = 0;
    for (i = 0; i < 24u; i++) {
        g_looper.shadow_regs[i] = 0;
        g_looper.init_regs[i] = 0;
    }
}

static inline void apu_looper_on_write(uint16_t addr, uint8_t data)
{
    if (addr < 0x4000u || addr > 0x4017u)
        return;
    uint8_t r = (uint8_t)(addr - 0x4000u);
    if (g_looper.replaying)
        return;
    g_looper.shadow_regs[r] = data;
    if (g_looper.state == APU_LOOP_REC && r != 0x14u && r != 0x16u) {
        if (g_looper.event_count < APU_LOOP_MAX_EVENTS && g_looper.rec_frame < 65535u) {
            apu_loop_ev_t *ev = &g_loop_events[g_looper.event_count++];
            ev->frame = (uint16_t)g_looper.rec_frame;
            ev->reg = r;
            ev->val = data;
        }
    }
}

static void apu_looper_start_rec(void)
{
    uint32_t i;
    for (i = 0; i < 24u; i++)
        g_looper.init_regs[i] = g_looper.shadow_regs[i];
    g_looper.event_count = 0;
    g_looper.rec_frame = 0;
    g_looper.loop_frames = 0;
    g_looper.state = APU_LOOP_REC;
}

static void apu_looper_apply_init(nes_t *n)
{
    /* Restore channel enable & timbre baseline cleanly at frame 0 of each loop cycle */
    static const uint8_t INIT_ORDER[] = {
        0x15u, 0x17u,
        0x00u, 0x01u, 0x02u, 0x03u,
        0x04u, 0x05u, 0x06u, 0x07u,
        0x08u, 0x0Au, 0x0Bu,
        0x0Cu, 0x0Eu
    };
    uint32_t i;
    g_looper.replaying = 1;
    for (i = 0; i < (uint32_t)(sizeof(INIT_ORDER) / sizeof(INIT_ORDER[0])); i++) {
        uint8_t r = INIT_ORDER[i];
        nes_write_apu_register(n, (uint16_t)(0x4000u + r), g_looper.init_regs[r]);
    }
    g_looper.replaying = 0;
}

/* Stop recording and enter Freeze-Loop playback. Returns 1 if loop started, 0 if empty/cancelled. */
static int apu_looper_finish_rec_and_play(nes_t *n)
{
    if (g_looper.state != APU_LOOP_REC)
        return 0;
    if (g_looper.rec_frame < 6u) {
        g_looper.state = APU_LOOP_IDLE;
        return 0;
    }
    g_looper.loop_frames = g_looper.rec_frame;
    g_looper.saved_apu = n->nes_apu;
    g_looper.play_frame = 0;
    g_looper.play_idx = 0;
    g_looper.speed_acc = 100u; /* fire frame 0 immediately */
    g_looper.state = APU_LOOP_PLAY;
    apu_looper_apply_init(n);
    return 1;
}

static void apu_looper_adjust_speed(int32_t delta_pct)
{
    int32_t v = (int32_t)g_looper.speed_pct + delta_pct;
    if (v < 35) v = 35;
    if (v > 150) v = 150;
    g_looper.speed_pct = (uint8_t)v;
}

/* Provided by nes_apu_jam.h: render 1/4 frame of audio at exact original pitch without advancing length/env */
static void fm1_apu_render_segment(nes_t *nes);
static void fm1_apu_clock_tick_only(nes_t *nes);

/* Step one real-time 60 Hz output frame of Freeze-Loop playback at g_looper.speed_pct (40%..150%).
 * Pitch stays 100% original because audio oscillators always render at 44.1 kHz,
 * while register events & note envelopes advance at the user-chosen practice tempo! */
static void apu_looper_step_play_frame(nes_t *n)
{
    uint32_t q;
    if (g_looper.state != APU_LOOP_PLAY || g_looper.loop_frames == 0u)
        return;

    g_looper.speed_acc = (uint16_t)(g_looper.speed_acc + g_looper.speed_pct);
    while (g_looper.speed_acc >= 100u) {
        g_looper.speed_acc -= 100u;

        if (g_looper.play_frame == 0u) {
            g_looper.play_idx = 0;
            apu_looper_apply_init(n);
        }

        g_looper.replaying = 1;
        while (g_looper.play_idx < g_looper.event_count &&
               g_loop_events[g_looper.play_idx].frame == g_looper.play_frame) {
            const apu_loop_ev_t *ev = &g_loop_events[g_looper.play_idx++];
            nes_write_apu_register(n, (uint16_t)(0x4000u + ev->reg), ev->val);
        }
        g_looper.replaying = 0;

        /* Advance envelopes, length counters & sweeps in sync with musical tempo */
        for (q = 0; q < 4u; q++)
            fm1_apu_clock_tick_only(n);

        g_looper.play_frame++;
        if (g_looper.play_frame >= g_looper.loop_frames)
            g_looper.play_frame = 0;
    }

    /* Always render 1 full NTSC frame (735 samples) at constant 44.1 kHz & 100% original pitch! */
    for (q = 0; q < 4u; q++) {
        fm1_apu_render_segment(n);
        n->nes_apu.clock_count++;
    }
}

/* Resume the previously recorded Freeze-Loop without re-recording. Returns 1 if resumed, 0 if none exists. */
static int apu_looper_resume_last(nes_t *n)
{
    if (g_looper.loop_frames < 6u || g_looper.event_count == 0u)
        return 0;
    g_looper.saved_apu = n->nes_apu;
    g_looper.play_frame = 0;
    g_looper.play_idx = 0;
    g_looper.speed_acc = 100u; /* fire frame 0 immediately */
    g_looper.state = APU_LOOP_PLAY;
    apu_looper_apply_init(n);
    return 1;
}

/* Pause active Freeze-Loop in-place (keeps saved_apu & play_frame so SEL can resume seamlessly!). */
static void apu_looper_pause_play(void)
{
    if (g_looper.state == APU_LOOP_PLAY)
        g_looper.state = APU_LOOP_PAUSED;
}

/* Resume a paused Freeze-Loop immediately on SEL press. Returns 1 if resumed. */
static int apu_looper_resume_paused(nes_t *n)
{
    if (g_looper.state == APU_LOOP_PAUSED && g_looper.loop_frames >= 6u) {
        g_looper.state = APU_LOOP_PLAY;
        return 1;
    }
    if (g_looper.state == APU_LOOP_IDLE && g_looper.loop_frames >= 6u)
        return apu_looper_resume_last(n);
    return 0;
}

/* Unfreeze and restore live game APU state seamlessly (keeps loop_frames for quick PLAY resume). */
static void apu_looper_stop_play(nes_t *n)
{
    if (g_looper.state == APU_LOOP_PLAY || g_looper.state == APU_LOOP_PAUSED) {
        n->nes_apu = g_looper.saved_apu;
    }
    g_looper.state = APU_LOOP_IDLE;
    g_looper.replaying = 0;
}

/* Long-press REC: completely clear any recorded loop and restore APU if currently looping/paused. */
static void apu_looper_clear(nes_t *n)
{
    if ((g_looper.state == APU_LOOP_PLAY || g_looper.state == APU_LOOP_PAUSED) && n) {
        n->nes_apu = g_looper.saved_apu;
    }
    g_looper.state = APU_LOOP_IDLE;
    g_looper.replaying = 0;
    g_looper.event_count = 0;
    g_looper.rec_frame = 0;
    g_looper.loop_frames = 0;
    g_looper.play_frame = 0;
    g_looper.play_idx = 0;
    g_looper.speed_pct = 100u;
    g_looper.speed_acc = 0u;
}
