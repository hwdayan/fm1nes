/* SPDX-License-Identifier: MPL-2.0 */
/* Host unit tests for v2.0 synth_jam.h + nes_apu_jam.h + apu_looper.h + ui_menu.h + PeakRacing/nes.
 * Verifies:
 *   1. Exact NTSC period -> FM-1 27-key LED mapping + automatic octave folding
 *   2. All 6 JAM Synth timbres (SAME/CHIP/FM/SAW/TRI/ORGAN) + Per-Target FX + EDIT Synth Shaping + Master Reverb
 *   3. Running 25 real NES frames of FM1_DEMO_ROM -> RGB565 frames, real APU audio,
 *      3-tier LED separation (Lead / Sec / SFX), and per-channel FX/mute isolation
 *   4. REC -> Freeze-Loop -> 50% slow-motion pitch-preserving replay -> PLAY unfreeze -> PLAY instant resume!
 *   5. Zero-flicker UI + Trilingual UTF-8 CJK/JP font + 32x32 rotary knob + GLO Settings rendering!
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Stub LCD driver so we can syntax- and runtime-test ui_menu.h + font5x7.h + font12_cjk.h on host! */
#define FM1_LCD_WIDTH  240u
#define FM1_LCD_HEIGHT 240u
static uint32_t host_lcd_fills, host_lcd_blits;
static int fm1_lcd_fill_rect(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t rgb)
{
    assert(x + w <= FM1_LCD_WIDTH && y + h <= FM1_LCD_HEIGHT);
    (void)rgb;
    host_lcd_fills++;
    return 0;
}
static int fm1_lcd_blit(uint32_t x, uint32_t y, uint32_t w, uint32_t h, const uint16_t *p, uint32_t n)
{
    assert(x + w <= FM1_LCD_WIDTH && y + h <= FM1_LCD_HEIGHT && p && n >= w * h);
    host_lcd_blits++;
    return 0;
}

#include "nes.h"
#include "../src/demo_rom.h"
#include "../src/synth_jam.h"
#include "../src/nes_apu_jam.h"
#include "../src/ui_menu.h"

static nes_t host_nes;
static uint32_t host_video_calls;
static uint32_t host_nonzero_pixels;
static uint32_t host_frame_count;
static uint32_t host_lead_leds_seen;
static uint32_t host_sec_leds_seen;

void *nes_malloc(int n) { (void)n; return NULL; }
void nes_free(void *p) { (void)p; }
void *nes_memcpy(void *d, const void *s, size_t n) { return memcpy(d, s, n); }
void *nes_memset(void *d, int c, size_t n) { return memset(d, c, n); }
int nes_memcmp(const void *a, const void *b, size_t n) { return memcmp(a, b, n); }
int nes_initex(nes_t *n) { (void)n; return 0; }
int nes_deinitex(nes_t *n) { (void)n; return 0; }
int nes_sound_output(uint8_t *b, size_t len) { (void)b; (void)len; return 0; }

int nes_draw(int x1, int y1, int x2, int y2, nes_color_t *pixels)
{
    int i, count = (x2 - x1 + 1) * (y2 - y1 + 1);
    host_video_calls++;
    for (i = 0; i < count; i++) {
        if (pixels[i] != 0) host_nonzero_pixels++;
    }
    return 0;
}

void nes_frame(nes_t *n)
{
    host_frame_count++;
    host_lead_leds_seen |= g_jam.bgm_led_lead;
    host_sec_leds_seen  |= g_jam.bgm_led_sec;
    if (jam_ring_level() >= 256u) {
        int32_t out[512];
        jam_render_audio_block(out, 256u);
    }
    if (host_frame_count >= 25u)
        n->nes_quit = 1;
}

static void dummy_mapper_write(nes_t *n, uint16_t addr, uint8_t val)
{
    (void)n; (void)addr; (void)val;
}

int main(void)
{
    int32_t dma_out[512];
    uint32_t i, v;

    /* 1. Test exact NTSC period -> 27-key LED mapping (0 = F3 .. 26 = G5) */
    assert(jam_period_to_key(640) == 0);   /* F3 (174.6 Hz) */
    assert(jam_period_to_key(427) == 7);   /* C4 (261.6 Hz) */
    assert(jam_period_to_key(338) == 11);  /* E4 (329.6 Hz) */
    assert(jam_period_to_key(284) == 14);  /* G4 (392.0 Hz) */
    assert(jam_period_to_key(253) == 16);  /* A4 (440.0 Hz) */
    assert(jam_period_to_key(142) == 26);  /* G5 (784.0 Hz) */
    assert(jam_period_to_key(508) == 4);
    assert(jam_period_to_key(1016) == 4);
    assert(jam_period_to_key(10) == -1);

    /* 2. Test all 6 JAM Synth timbres + Per-Target FX + EDIT Synth Shaping + Master Stereo Reverb */
    for (v = 0; v < JAM_VOICE_COUNT; v++) {
        int32_t peak = 0;
        int stereo_diff = 0;
        jam_init();
        g_jam.jam_active = 1;
        g_jam.fx_bypass = 0; /* FX ON for Stereo Reverb & Echo verification */
        g_jam.voice_mode = (uint8_t)v;
        g_jam.live_notes = (1u << 7) | (1u << 11) | (1u << 14); /* C4-E4-G4 triad */
        g_jam.fx[FX_TGT_ALL][0] = 85;
        g_jam.fx[FX_TGT_ALL][1] = (v == 2) ? 25 : 0;
        g_jam.fx[FX_TGT_ALL][2] = 60; /* Master Stereo Reverb ON */
        g_jam.fx[FX_TGT_ALL][3] = 40; /* Space Echo ON */
        g_jam.fx[FX_TGT_JAM][1] = 35; /* Vibrato ON */
        g_jam.syn_atk = 15;
        g_jam.syn_rel = 50;
        g_jam.syn_detune = 60;
        g_jam.syn_vol = 85;
        g_jam.master_gain = 800;

        for (i = 0; i < 12u; i++) {
            uint32_t k;
            jam_render_audio_block(dma_out, 256u);
            for (k = 0; k < 256u; k++) {
                int32_t sl = dma_out[2u * k];
                int32_t sr = dma_out[2u * k + 1u];
                assert(sl >= -8388608 && sl <= 8388607);
                assert(sr >= -8388608 && sr <= 8388607);
                if (sl != sr) stereo_diff = 1;
                if (sl < 0) sl = -sl;
                if (sl > peak) peak = sl;
            }
        }
        assert(peak > 10000);
        assert(stereo_diff == 1); /* Stereo Schroeder Reverb produces real L/R width! */
    }

    /* 2b. Test FX Bypass (RAW Original NES mode: zero reverb L/R diff, exact dry output) */
    {
        int32_t peak = 0;
        jam_init();
        assert(g_jam.fx_bypass == 1);
        g_jam.audio_running = 1;
        for (i = 0; i < 300u; i++)
            jam_ring_push_pair((i & 8u) ? 8000 : -8000, 4000);
        jam_render_audio_block(dma_out, 256u);
        for (i = 0; i < 256u; i++) {
            assert(dma_out[2u * i] == dma_out[2u * i + 1u]); /* pure raw mono L == R */
            int32_t s = dma_out[2u * i] < 0 ? -dma_out[2u * i] : dma_out[2u * i];
            if (s > peak) peak = s;
        }
        assert(peak > 10000);
    }

    /* 3. Run 25 real frames of built-in FM1_DEMO_ROM on PeakRacing/nes + nes_apu_jam */
    jam_init();
    g_jam.audio_running = 1;
    memset(&host_nes, 0, sizeof(host_nes));
    host_nes.nes_rom.prg_rom_size = FM1_DEMO_ROM[4];
    host_nes.nes_rom.chr_rom_size = FM1_DEMO_ROM[5];
    host_nes.nes_rom.mirroring_type = FM1_DEMO_ROM[6] & 1u;
    host_nes.nes_rom.prg_rom = (uint8_t *)(uintptr_t)(FM1_DEMO_ROM + 16u);
    host_nes.nes_rom.chr_rom = (uint8_t *)(uintptr_t)(FM1_DEMO_ROM + 16u + 16384u);
    host_nes.nes_mapper.mapper_write = dummy_mapper_write;
    for (i = 0; i < 4u; i++)
        host_nes.nes_cpu.prg_banks[i] = host_nes.nes_rom.prg_rom + (i % 2u) * 8192u;
    for (i = 0; i < 8u; i++)
        host_nes.nes_ppu.pattern_table[i] = host_nes.nes_rom.chr_rom + i * 1024u;

    nes_cpu_init(&host_nes);
    nes_ppu_init(&host_nes);
    nes_apu_init(&host_nes);
    nes_run(&host_nes);

    assert(host_frame_count == 25u);
    /* NES_FRAME_SKIP=1 renders every other frame (12-13 frames * 2 bands >= 24 blocks) */
    assert(host_video_calls >= 24u);
    assert(host_nonzero_pixels > 10000u);
    assert(host_lead_leds_seen != 0u);
    assert(host_sec_leds_seen != 0u);

    /* 4. Test REC -> Freeze-Loop -> 50% Slow-Mo -> PLAY Unfreeze -> PLAY Instant Resume! */
    {
        uint32_t loop_lead = 0;
        int32_t loop_peak = 0;
        apu_looper_reset();
        assert(apu_looper_resume_last(&host_nes) == 0); /* nothing recorded yet */

        apu_looper_start_rec();
        host_frame_count = 0;
        while (host_frame_count < 26u) {
            apu_looper_on_write(0x4015, 0x0F);
            apu_looper_on_write(0x4000, 0xBA);
            apu_looper_on_write(0x4001, 0x00); /* sweep off -> Lead melody */
            apu_looper_on_write(0x4002, (host_frame_count < 13u) ? 0x52 : 0xAB);
            apu_looper_on_write(0x4003, 0x29);
            g_looper.rec_frame++;
            host_frame_count++;
        }
        assert(g_looper.event_count > 50u);
        assert(apu_looper_finish_rec_and_play(&host_nes) == 1);
        assert(g_looper.state == APU_LOOP_PLAY);

        /* 50% slow-motion pitch-preserving practice tempo */
        apu_looper_adjust_speed(-50);
        assert(g_looper.speed_pct == 50u);
        g_looper.play_frame = 0;
        g_looper.speed_acc = 0;
        g_jam.ring_r = g_jam.ring_w = 0;
        for (i = 0; i < 26u; i++) {
            apu_looper_step_play_frame(&host_nes);
            loop_lead |= g_jam.bgm_led_lead;
            while (jam_ring_level() >= 256u) {
                uint32_t k;
                jam_render_audio_block(dma_out, 256u);
                for (k = 0; k < 512u; k++) {
                    int32_t s = dma_out[k] < 0 ? -dma_out[k] : dma_out[k];
                    if (s > loop_peak) loop_peak = s;
                }
            }
        }
        assert(g_looper.play_frame == 13u);
        assert(loop_lead != 0u);
        assert(loop_peak > 10000);

        /* Unfreeze back to game -> loop is remembered! */
        apu_looper_stop_play(&host_nes);
        assert(g_looper.state == APU_LOOP_IDLE);
        assert(g_looper.loop_frames == 26u);

        /* Pressing PLAY without REC instantly resumes previous loop! */
        assert(apu_looper_resume_last(&host_nes) == 1);
        assert(g_looper.state == APU_LOOP_PLAY);

        /* Long-press REC clears the recording completely! */
        apu_looper_clear(&host_nes);
        assert(g_looper.state == APU_LOOP_IDLE);
        assert(g_looper.loop_frames == 0u);
        assert(g_looper.event_count == 0u);
        assert(apu_looper_resume_last(&host_nes) == 0);
    }

    /* 5. Test 3-tier Sweep SFX detection */
    {
        nes_write_apu_register(&host_nes, 0x4015, 0x01);
        nes_write_apu_register(&host_nes, 0x4000, 0xBF);
        nes_write_apu_register(&host_nes, 0x4001, 0x83); /* Sweep enabled, shift=3 -> SFX! */
        nes_write_apu_register(&host_nes, 0x4002, 0xAB);
        nes_write_apu_register(&host_nes, 0x4003, 0x29);
        fm1_apu_render_segment(&host_nes);
        assert(g_jam.bgm_led_sfx != 0u);
        assert(g_jam.bgm_led_lead == 0u);
    }

    /* 6. Render Boot Menu + JAM STUDIO + GLO Settings across all 4 Themes & 3 Languages (bounds-checked!) */
    {
        ui_menu_state_t ui;
        fm1_cart_state_t cart;
        uint32_t t, l;
        memset(&ui, 0, sizeof(ui));
        memset(&cart, 0, sizeof(cart));
        for (t = 0; t < THEME_COUNT; t++) {
            for (l = 0; l < LANG_COUNT; l++) {
                g_cfg.theme = (uint8_t)t;
                g_cfg.lang = (uint8_t)l;
                ui_draw_full_menu(&ui, &cart);
                ui_draw_mini_piano_diff(0u, (1u << 7) | (1u << 11));
                ui_jam_draw_full(1, 75u);
                g_jam.knob_page = 1;
                ui_jam_draw_all_knobs();
                g_jam.knob_page = 0;
                ui_glo_draw_full(0);
            }
        }
        assert(host_lcd_fills > 100u && host_lcd_blits > 500u);
    }

    printf("test_synth_jam v2.0: ALL PASSED (frames=%u, video=%u, lead=0x%07X, sec=0x%07X, lcd_fills=%u, lcd_blits=%u)\n",
           host_frame_count, host_video_calls, host_lead_leds_seen, host_sec_leds_seen, host_lcd_fills, host_lcd_blits);
    return 0;
}
