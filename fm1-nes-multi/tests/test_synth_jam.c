/* SPDX-License-Identifier: MPL-2.0 */
/* Host unit tests for v3.0 synth_jam.h + nes_apu_jam.h + apu_looper.h + ui_menu.h + PeakRacing/nes.
 * Verifies:
 *   1. Exact NTSC period -> FM-1 27-key LED mapping + automatic octave folding
 *   2. All 10 JAM Synth waveforms (including ByteBeat) + 8-BIT/16-BIT/FLOAT textures + Master Stereo Reverb
 *   3. FX Bypass (RAW mono) vs FX ON (per-voice waveform swap + Stereo Reverb)
 *   4. Running 25 real NES frames of FM1_DEMO_ROM -> RGB565 frames, real APU audio, 3-tier LEDs
 *   5. REC -> Freeze-Loop -> 35% slow-mo -> 1st PLAY Pause -> SEL Resume -> Long-press REC Clear!
 *   6. All 5 Nintendo Themes x 3 Languages full UI render (Boot Menu + 2x2 田-grid JAM Studio + GLO)!
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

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
    uint32_t i, w, b;

    /* 1. Exact NTSC period -> 27-key LED mapping */
    assert(jam_period_to_key(640) == 0);
    assert(jam_period_to_key(427) == 7);
    assert(jam_period_to_key(338) == 11);
    assert(jam_period_to_key(284) == 14);
    assert(jam_period_to_key(253) == 16);
    assert(jam_period_to_key(142) == 26);
    assert(jam_period_to_key(508) == 4);
    assert(jam_period_to_key(1016) == 4);
    assert(jam_period_to_key(10) == -1);

    /* 2. Test all 10 JAM Synth waveforms x 3 Bit textures (8-BIT / 16-BIT / FLOAT) + Stereo Reverb */
    for (w = 0; w < WAVE_COUNT; w++) {
        for (b = 0; b < 3u; b++) {
            int32_t peak = 0;
            int stereo_diff = 0;
            jam_init();
            g_jam.jam_active = 1;
            g_jam.fx_bypass = 0;
            g_jam.p0[FX_TGT_JAM][0] = (uint8_t)(w * 10u + 5u);
            g_jam.p0[FX_TGT_JAM][1] = (uint8_t)(b * 40u + 10u);
            g_jam.p0[FX_TGT_JAM][2] = 25; /* Vibrato */
            g_jam.p0[FX_TGT_JAM][3] = 50; /* Space */
            g_jam.p0[FX_TGT_ALL][3] = 45; /* Master Stereo Reverb */
            /* 4-note chord verifies player ALWAYS has full polyphony! */
            g_jam.live_notes = (1u << 7) | (1u << 11) | (1u << 14) | (1u << 19);
            g_jam.master_gain = 800;

            for (i = 0; i < 10u; i++) {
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
            assert(stereo_diff == 1);
        }
    }

    /* 2b. Test FX Bypass (RAW Original NES mode: pure mono L == R) */
    {
        int32_t peak = 0;
        jam_init();
        assert(g_jam.fx_bypass == 1);
        g_jam.audio_running = 1;
        for (i = 0; i < 300u; i++)
            jam_ring_push_pair((i & 8u) ? 8000 : -8000, 4000);
        jam_render_audio_block(dma_out, 256u);
        for (i = 0; i < 256u; i++) {
            assert(dma_out[2u * i] == dma_out[2u * i + 1u]);
            int32_t s = dma_out[2u * i] < 0 ? -dma_out[2u * i] : dma_out[2u * i];
            if (s > peak) peak = s;
        }
        assert(peak > 10000);
    }

    /* 3. Run 25 real frames of built-in FM1_DEMO_ROM with per-voice ByteBeat / FM replacement! */
    jam_init();
    g_jam.audio_running = 1;
    g_jam.fx_bypass = 0;
    g_jam.p0[FX_TGT_LEAD][0] = 75; /* FM Bell on Lead */
    g_jam.p0[FX_TGT_BASS][0] = 55; /* Saw on Bass */
    g_jam.p0[FX_TGT_DRUM][0] = 85; /* ByteBeat on Drum */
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
    assert(host_video_calls >= 24u);
    assert(host_nonzero_pixels > 10000u);
    assert(host_lead_leds_seen != 0u);
    assert(host_sec_leds_seen != 0u);

    /* 4. Test REC -> 35% Slow-Mo Floor -> 1st PLAY Pause -> SEL Resume -> Long-Press REC Clear! */
    {
        apu_looper_reset();
        apu_looper_start_rec();
        host_frame_count = 0;
        while (host_frame_count < 26u) {
            apu_looper_on_write(0x4015, 0x0F);
            apu_looper_on_write(0x4000, 0xBA);
            apu_looper_on_write(0x4001, 0x00);
            apu_looper_on_write(0x4002, (host_frame_count < 13u) ? 0x52 : 0xAB);
            apu_looper_on_write(0x4003, 0x29);
            g_looper.rec_frame++;
            host_frame_count++;
        }
        assert(apu_looper_finish_rec_and_play(&host_nes) == 1);
        assert(g_looper.state == APU_LOOP_PLAY);

        /* Tempo lower bound is now 35%! */
        apu_looper_adjust_speed(-100);
        assert(g_looper.speed_pct == 35u);

        /* 1st PLAY pauses in place */
        apu_looper_pause_play();
        assert(g_looper.state == APU_LOOP_PAUSED);

        /* SEL resumes seamlessly! */
        assert(apu_looper_resume_paused(&host_nes) == 1);
        assert(g_looper.state == APU_LOOP_PLAY);

        /* Long-press REC clears recording completely */
        apu_looper_clear(&host_nes);
        assert(g_looper.state == APU_LOOP_IDLE);
        assert(g_looper.loop_frames == 0u);
        assert(apu_looper_resume_last(&host_nes) == 0);
    }

    /* 5. Render Boot Menu + 2x2 田-grid JAM Studio (P1 & P2, Loop & Paused) + GLO across ALL 5 Nintendo Themes x 3 Languages! */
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
                ui_jam_draw_full(1, 1, 35u);
                ui_jam_draw_full(0, 1, 35u); /* Paused with SEL:Resume pill */
                g_jam.knob_page = 1;
                ui_jam_draw_all_knobs();
                g_jam.knob_page = 0;
                ui_glo_draw_full(0);
            }
        }
        assert(host_lcd_fills > 200u && host_lcd_blits > 1000u);
    }

    printf("test_synth_jam v3.0: ALL PASSED (5 themes x 3 langs, 10 waves x 3 bit modes, 35%% tempo, SEL resume, fills=%u, blits=%u)\n",
           host_lcd_fills, host_lcd_blits);
    return 0;
}
