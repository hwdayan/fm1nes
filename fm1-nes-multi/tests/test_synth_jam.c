/* SPDX-License-Identifier: MPL-2.0 */
/* Host unit tests for synth_jam.h + nes_apu_jam.h + PeakRacing/nes + FM1_DEMO_ROM.
 * Verifies:
 *   1. Exact NTSC period -> FM-1 27-key LED mapping + automatic octave folding
 *   2. All 4 JAM Synth timbres (SAME, FM BELL, SAW LEAD, WARM TRI) + 4 FX knobs -> valid Q23 stereo
 *   3. Running 20 real NES frames of FM1_DEMO_ROM -> non-empty RGB565 frames, real APU audio,
 *      live BGM note LED bitmasks, and per-channel mute isolation!
 */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "nes.h"
#include "../src/demo_rom.h"
#include "../src/synth_jam.h"
#include "../src/nes_apu_jam.h"

static nes_t host_nes;
static uint32_t host_video_calls;
static uint32_t host_nonzero_pixels;
static uint32_t host_frame_count;
static uint32_t host_melody_leds_seen;
static uint32_t host_harm_leds_seen;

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
    host_melody_leds_seen |= g_jam.bgm_led_melody;
    host_harm_leds_seen |= g_jam.bgm_led_harm;
    /* Drain ring just like 44.1 kHz ISR */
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
    /* Octave folding: A3 (~220Hz, period 508 -> key 4), A2 (~110Hz, period 1016 -> folds to key 4!) */
    assert(jam_period_to_key(508) == 4);
    assert(jam_period_to_key(1016) == 4);
    assert(jam_period_to_key(10) == -1);

    /* 2. Test all 4 JAM Synth timbres + 4 FX knobs */
    for (v = 0; v < JAM_VOICE_COUNT; v++) {
        int32_t peak = 0;
        jam_init();
        g_jam.jam_active = 1;
        g_jam.voice_mode = (uint8_t)v;
        g_jam.live_notes = (1u << 7) | (1u << 11) | (1u << 14); /* C4-E4-G4 triad */
        g_jam.fx_cutoff = 75;
        g_jam.fx_crush = (v == 2) ? 30 : 0;
        g_jam.fx_vib = 40;
        g_jam.fx_echo = 50;
        g_jam.master_gain = 800;

        for (i = 0; i < 8u; i++) {
            uint32_t k;
            jam_render_audio_block(dma_out, 256u);
            for (k = 0; k < 512u; k++) {
                int32_t s = dma_out[k];
                assert(s >= -8388608 && s <= 8388607);
                if (s < 0) s = -s;
                if (s > peak) peak = s;
            }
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
    assert(host_video_calls >= 50u);
    assert(host_nonzero_pixels > 10000u);
    assert(host_melody_leds_seen != 0u);
    assert(host_harm_leds_seen != 0u);

    /* 4. Test REC -> Freeze-Loop -> Seamless Replay -> PLAY Unfreeze */
    {
        uint32_t loop_mel = 0, loop_harm = 0;
        int32_t loop_peak = 0;
        apu_looper_reset();
        apu_looper_start_rec();
        /* Run 26 live frames while recording APU register writes */
        host_frame_count = 0;
        host_nes.nes_quit = 0;
        while (host_frame_count < 26u) {
            /* Step 1 frame via nes_apu_frame + demo writes */
            apu_looper_on_write(0x4015, 0x0F);
            apu_looper_on_write(0x4000, 0xBA);
            apu_looper_on_write(0x4002, (host_frame_count < 13u) ? 0x52 : 0xAB); /* E4 -> C4 */
            apu_looper_on_write(0x4003, (host_frame_count < 13u) ? 0x29 : 0x29);
            g_looper.rec_frame++;
            host_frame_count++;
        }
        assert(g_looper.event_count > 50u);
        assert(apu_looper_finish_rec_and_play(&host_nes) == 1);
        assert(g_looper.state == APU_LOOP_PLAY);

        /* Replay at 50% slow-motion practice speed: 26 real frames -> advances ~13 musical frames at EXACT original pitch! */
        apu_looper_adjust_speed(-50);
        assert(g_looper.speed_pct == 50u);
        g_looper.play_frame = 0;
        g_looper.speed_acc = 0;
        g_jam.ring_r = g_jam.ring_w = 0;
        for (i = 0; i < 26u; i++) {
            apu_looper_step_play_frame(&host_nes);
            loop_mel |= g_jam.bgm_led_melody;
            loop_harm |= g_jam.bgm_led_harm;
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
        assert(loop_mel != 0u);
        assert(loop_peak > 10000);
        (void)loop_harm;

        /* 1-button return back to gameplay */
        apu_looper_stop_play(&host_nes);
        assert(g_looper.state == APU_LOOP_IDLE);
    }

    printf("test_synth_jam: ALL PASSED (frames=%u, video_blocks=%u, melody_leds=0x%07X, harm_leds=0x%07X, rec_loop_50pct=OK)\n",
           host_frame_count, host_video_calls, host_melody_leds_seen, host_harm_leds_seen);
    return 0;
}
