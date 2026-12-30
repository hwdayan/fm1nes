/* SPDX-License-Identifier: MPL-2.0 */
/* Bare-metal NES Emulator Runner on felucca-bsp + PeakRacing/nes (Apache-2.0).
 *
 * v2.0 Highlights:
 *   - Single-shot 57.6 KiB ASYNC SPI1 DMA @ 30 MHz + 360 MHz stock CPU -> 100% full-speed gameplay, zero crackle!
 *   - Smart PLAY button: resumes last REC loop (or pauses game) into full-screen Famicom JAM STUDIO;
 *     press PLAY again to jump right back to live gameplay!
 *   - 3-Tier Voice-Separated Piano LEDs: Lead=FULL, Harm+Bass=MID, Sweep SFX=DIM/OFF, Player Keys=OFF/ON (via GLO)!
 *   - Per-Channel Tailored FX (ALGORITHM selects ALL/LEAD/HARM/BASS/DRUM/JAM) + EDIT Synth Page + GLO Setup!
 */
#pragma once
#include <stdint.h>
#include "nes.h"
#include "synth_jam.h"
#include "ui_menu.h"

static nes_t g_nes;
static uint8_t g_nes_chr_ram[8192];
static uint16_t g_lcd_dma_buf[240u * 120u] __attribute__((aligned(4)));
static uint8_t g_lcd_dma_busy;
static uint8_t g_nes_paused;
static uint8_t g_glo_open;
static uint8_t g_glo_sel;
static uint32_t g_nes_frames;
static uint8_t g_nes_exit_reason; /* 0=home, 1=ota, 2=cart_sync */

/* Physical FM-1 piano key bit indices (0 = F3 .. 26 = G5) matching fm1-nes Famicom layout */
enum {
    PAD_KEY_LEFT   = 0,  /* F3  */
    PAD_KEY_DOWN   = 2,  /* G3  */
    PAD_KEY_UP     = 3,  /* G#3 */
    PAD_KEY_RIGHT  = 4,  /* A3  */
    PAD_KEY_SELECT = 5,  /* A#3 */
    PAD_KEY_START  = 8,  /* C#4 */
    PAD_KEY_B      = 24, /* F5  */
    PAD_KEY_A      = 26  /* G5  */
};

/* Required PeakRacing/nes memory & stub hooks */
void *nes_malloc(int n) { (void)n; return (void *)0; }
void nes_free(void *p) { (void)p; }
void *nes_memcpy(void *d, const void *s, size_t n) { return memcpy(d, s, (unsigned)n); }
void *nes_memset(void *d, int c, size_t n) { return memset(d, c, (unsigned)n); }
int nes_memcmp(const void *a, const void *b, size_t n) { return memcmp(a, b, (unsigned)n); }
int nes_initex(nes_t *n) { (void)n; return 0; }
int nes_deinitex(nes_t *n) { (void)n; return 0; }
int nes_sound_output(uint8_t *b, size_t len) { (void)b; (void)len; return 0; }

/* Always finish any in-flight async ST7789 DMA before issuing another LCD command or Flash op! */
static void nes_lcd_dma_flush(void)
{
    if (g_lcd_dma_busy) {
        (void)fm1_lcd_done();
        g_lcd_dma_busy = 0;
    }
}

/* ---- Mappers (direct XIP Flash pointers, zero ROM copy) ---- */
static void fm1_mapper_nrom_write(nes_t *n, uint16_t addr, uint8_t val)
{
    (void)n; (void)addr; (void)val;
}

static void fm1_mapper_cnrom_write(nes_t *n, uint16_t addr, uint8_t val)
{
    uint32_t i, bank;
    (void)addr;
    if (!n->nes_rom.chr_rom_size) return;
    bank = (uint32_t)val % (uint32_t)n->nes_rom.chr_rom_size;
    for (i = 0; i < 8u; i++)
        n->nes_ppu.pattern_table[i] = n->nes_rom.chr_rom + bank * 8192u + i * 1024u;
}

static void fm1_mapper_uxrom_write(nes_t *n, uint16_t addr, uint8_t val)
{
    uint32_t bank;
    (void)addr;
    if (!n->nes_rom.prg_rom_size) return;
    bank = (uint32_t)val % (uint32_t)n->nes_rom.prg_rom_size;
    n->nes_cpu.prg_banks[0] = n->nes_rom.prg_rom + bank * 16384u;
    n->nes_cpu.prg_banks[1] = n->nes_rom.prg_rom + bank * 16384u + 8192u;
}

/* ---- Single-Shot 57.6 KiB ASYNC SPI1 DMA Frame Streamer (30 MHz SPI, 0 byte-swap) ---- */
int nes_draw(int x1, int y1, int x2, int y2, nes_color_t *pixels)
{
    uint32_t y_end, rows, r;
    (void)x1; (void)x2;

    /* Never overwrite full-screen JAM STUDIO or GLO Settings UI! */
    if (g_jam.jam_active || g_glo_open || g_nes_paused || g_looper.state == APU_LOOP_PLAY)
        return 0;
    if (y1 < 0 || y2 < y1 || (uint32_t)y1 >= 240u)
        return 0;

    y_end = ((uint32_t)y2 + 1u > 240u) ? 240u : (uint32_t)y2 + 1u;
    rows = y_end - (uint32_t)y1;
    if (rows > 120u) rows = 120u;

    /* Wait for previous band's async DMA to finish before refilling g_lcd_dma_buf */
    nes_lcd_dma_flush();

    /* Fast 32-bit word copy: center-crop 240 px out of 256 px NES scanline (+8 offset) */
    for (r = 0; r < rows; r++) {
        const uint32_t *src = (const uint32_t *)(pixels + r * 256u + 8u);
        uint32_t *dst = (uint32_t *)(g_lcd_dma_buf + r * 240u);
        uint32_t w;
        for (w = 0; w < 120u; w++)
            dst[w] = src[w];
    }

    /* While recording BGM loop in live gameplay, stamp a tiny zero-flicker blinking REC dot in top-left */
    if (g_looper.state == APU_LOOP_REC && y1 == 0 && rows >= 18u) {
        uint16_t dot = ((g_nes_frames >> 3) & 1u) ? (uint16_t)0x00F8u : (uint16_t)0x0060u; /* byte-swapped red */
        uint16_t rim = 0xFFFFu;
        uint32_t dy, dx;
        for (dy = 6u; dy < 16u; dy++) {
            for (dx = 6u; dx < 16u; dx++) {
                int border = (dy == 6u || dy == 15u || dx == 6u || dx == 15u);
                g_lcd_dma_buf[dy * 240u + dx] = border ? rim : dot;
            }
        }
    }

    if (fm1_lcd_window(0, (uint32_t)y1, 240u, rows) != 0)
        return 0;

    /* Fire non-blocking hardware DMA (57,600 B @ 30 MHz = 15.3 ms) and return to 6502/APU immediately! */
    fm1_lcd_send_data(g_lcd_dma_buf, rows * 480u);
    g_lcd_dma_busy = 1u;
    return 0;
}

/* Helper provided by main.c for 3-level LEDs (full / mid / dim) */
static void fm1_set_key_led_levels(uint32_t id, int full, int mid, int dim);

static void nes_update_leds(void)
{
    uint32_t i;
    uint32_t notes = fm1_in.notes;
    uint32_t lead = g_jam.bgm_led_lead;
    uint32_t sec  = g_jam.bgm_led_sec;
    uint32_t sfx  = g_jam.bgm_led_sfx;
    uint8_t m = g_jam.mute_mask;

    /* Function buttons 0..13 */
    for (i = 0; i < 14u; i++) {
        int full = 0, dim = 0;
        if (i == 12u) { /* PLAY: JAM STUDIO active */
            full = g_jam.jam_active ? 1 : 0;
            dim  = g_jam.jam_active ? 0 : 1;
        } else if (i == 2u) { /* FX */
            full = g_jam.jam_active ? 1 : 0;
        } else if (i == 6u) { /* EDIT: Synth Shaping page */
            full = (g_jam.jam_active && g_jam.knob_page) ? 1 : 0;
            dim  = (g_jam.jam_active && !g_jam.knob_page) ? 1 : 0;
        } else if (i == 7u) { /* GLO: Global Settings */
            full = g_glo_open ? 1 : 0;
            dim  = g_glo_open ? 0 : 1;
        } else if (i == 4u) { /* ENV = LEAD */
            full = !(m & 1u);
        } else if (i == 5u) { /* LFO = HARM */
            full = !(m & 2u);
        } else if (i == 10u) { /* ARP = BASS */
            full = !(m & 4u);
        } else if (i == 11u) { /* SEQ = DRUM */
            full = !(m & 8u);
        } else if (i == 8u) { /* HOME */
            dim = 1;
        } else if (i == 13u) { /* REC */
            if (g_looper.state == APU_LOOP_REC) full = (int)((g_nes_frames >> 3) & 1u);
            else if (g_looper.state == APU_LOOP_PLAY) full = 1;
            else dim = 1;
        }
        fm1_set_key_led_levels(i, full, 0, dim);
    }

    /* 27 Piano Keys (14..40) */
    if (g_jam.jam_active) {
        /* 3-Tier Voice-Separated Guide LEDs:
         *   Lead Melody = FULL bright
         *   Secondary (Harm + Bass) = MID glow
         *   SFX (Sweep slides) = DIM glow (or OFF via GLO)
         *   Player's own fingers = OFF by default (or ON via GLO) */
        for (i = 0; i < 27u; i++) {
            uint32_t bit = 1u << i;
            int is_lead = (lead & bit) != 0u;
            int is_sec  = (sec & bit) != 0u;
            int is_sfx  = g_cfg.sfx_led && ((sfx & bit) != 0u);
            int is_usr  = g_cfg.player_led && ((notes & bit) != 0u);
            int full = is_lead || is_usr;
            int mid  = !full && is_sec;
            int dim  = !full && !mid && is_sfx;
            fm1_set_key_led_levels(14u + i, full, mid, dim);
        }
    } else {
        /* GAME MODE: highlight gamepad keys softly + full-bright when pressed! */
        static const uint32_t PAD_MASK =
            (1u << PAD_KEY_LEFT) | (1u << PAD_KEY_DOWN) | (1u << PAD_KEY_UP) | (1u << PAD_KEY_RIGHT) |
            (1u << PAD_KEY_SELECT) | (1u << PAD_KEY_START) | (1u << PAD_KEY_B) | (1u << PAD_KEY_A);
        for (i = 0; i < 27u; i++) {
            uint32_t bit = 1u << i;
            int pressed = (notes & bit) != 0u;
            int is_pad  = (PAD_MASK & bit) != 0u;
            fm1_set_key_led_levels(14u + i, pressed, 0, !pressed && is_pad);
        }
    }
}

static uint8_t nes_clamp_u8(int32_t v)
{
    if (v < 0) return 0;
    if (v > 100) return 100;
    return (uint8_t)v;
}

/* Shared GLO Global Settings adjuster (used both in Menu and inside Game/JAM Studio) */
static int fm1_glo_apply_delta(uint32_t row, int32_t delta)
{
    if (delta == 0) return 0;
    if (row == 0u) {
        int32_t v = ((int32_t)g_cfg.theme + delta) % (int32_t)THEME_COUNT;
        if (v < 0) v += (int32_t)THEME_COUNT;
        g_cfg.theme = (uint8_t)v;
        return 2; /* full redraw (theme changed!) */
    } else if (row == 1u) {
        int32_t v = ((int32_t)g_cfg.lang + delta) % (int32_t)LANG_COUNT;
        if (v < 0) v += (int32_t)LANG_COUNT;
        g_cfg.lang = (uint8_t)v;
        return 2; /* full redraw (language changed!) */
    } else if (row == 2u) {
        g_cfg.sfx_led ^= 1u;
        return 1;
    } else if (row == 3u) {
        g_cfg.player_led ^= 1u;
        return 1;
    } else {
        int32_t v = (int32_t)g_cfg.jam_vol + delta * 10;
        if (v < 50) v = 50;
        if (v > 150) v = 150;
        g_cfg.jam_vol = (uint8_t)v;
        return 1;
    }
}

static void nes_enter_jam_studio(int is_loop)
{
    nes_lcd_dma_flush();
    g_jam.jam_active = 1u;
    g_nes_paused = is_loop ? 0u : 1u;
    ui_jam_draw_full(is_loop, g_looper.speed_pct);
}

static void nes_return_to_game(nes_t *n)
{
    nes_lcd_dma_flush();
    apu_looper_stop_play(n);
    g_nes_paused = 0u;
    g_jam.jam_active = 0u;
    fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
}

static void nes_service_controls(nes_t *n)
{
    uint32_t pressed, released, notes, d;
    int32_t s, s_alg, s_pre, k;

    fm1_wdt_feed();
    usb_retry(g_ms);

    /* Keep USB-MIDI OTA & Cart Sync responsive even while playing! */
    if (usb.uboot_req) {
        nes_lcd_dma_flush();
        g_jam.audio_running = 0;
        usb_detach();
        fm1_delay_ms(30);
        fm1_clock_restore();
        fm1_enter_uboot();
    }
    d = ota_service();
    if (d >= 7u) {
        if (ota_dec[2] == FM1_MIDI_CMD_CART_INFO) {
            extern void fm1_reply_cart_info(void);
            fm1_reply_cart_info();
        } else if (ota_dec[2] == FM1_MIDI_CMD_CART_SYNC && d >= 15u) {
            nes_lcd_dma_flush();
            g_nes_exit_reason = 2u;
            n->nes_quit = 1;
            return;
        }
    }
    if (usb.ota_req) {
        nes_lcd_dma_flush();
        g_nes_exit_reason = 1u;
        n->nes_quit = 1;
        return;
    }

    /* Update live keyboard snapshot for 44.1 kHz JAM Synth ISR */
    notes = fm1_in.notes;
    g_jam.live_notes = notes;

    /* MASTER pot volume (read every 4 frames = 15 Hz) */
    if ((g_nes_frames & 3u) == 0u) {
        int32_t pot = fm1_adc_read(FM1_ADC_MASTER);
        if (pot >= 0 && pot <= 1023)
            g_jam.master_gain = (uint16_t)pot;
    }

    /* Consume front-panel edges & encoders */
    pressed = fm1_input_edges(&released);
    s     = fm1_enc_take(0); /* SELECT */
    s_alg = fm1_enc_take(1); /* ALGORITHM */
    s_pre = fm1_enc_take(6); /* PRESETS */

    /* ---- GLO SETTINGS OVERLAY MODE ---- */
    if (g_glo_open) {
        int32_t delta = s_alg + fm1_enc_take(2) + s_pre;
        (void)fm1_enc_take(3); (void)fm1_enc_take(4); (void)fm1_enc_take(5);
        if (pressed & (1u << 0u)) s -= 1; /* OCT- */
        if (pressed & (1u << 1u)) s += 1; /* OCT+ */
        if (pressed & (1u << 12u)) delta += 1; /* PLAY changes value */

        if (s != 0) {
            uint8_t old_sel = g_glo_sel;
            int32_t nxt = ((int32_t)g_glo_sel + s) % (int32_t)UI_GLO_ROWS;
            if (nxt < 0) nxt += (int32_t)UI_GLO_ROWS;
            g_glo_sel = (uint8_t)nxt;
            if (g_glo_sel != old_sel) {
                ui_glo_draw_row(old_sel, 0);
                ui_glo_draw_row(g_glo_sel, 1);
            }
        }
        if (delta != 0) {
            int rc = fm1_glo_apply_delta(g_glo_sel, delta > 0 ? 1 : -1);
            if (rc == 2) ui_glo_draw_full(g_glo_sel);
            else if (rc == 1) ui_glo_draw_row(g_glo_sel, 1);
        }
        if (pressed & ((1u << 7u) | (1u << 8u))) { /* GLO or HOME exits overlay */
            g_glo_open = 0u;
            if (g_jam.jam_active)
                ui_jam_draw_full(g_looper.state == APU_LOOP_PLAY, g_looper.speed_pct);
            else
                fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
        }
        n->nes_cpu.joypad.joypad = 0;
        nes_update_leds();
        return;
    }

    /* ---- NORMAL GAME / JAM STUDIO CONTROLS ---- */
    if (pressed & (1u << 8u)) { /* HOME: return to game menu */
        nes_lcd_dma_flush();
        apu_looper_stop_play(n);
        g_nes_paused = 0u;
        g_nes_exit_reason = 0u;
        n->nes_quit = 1;
        return;
    }

    if (pressed & (1u << 7u)) { /* GLO: open Global Settings overlay */
        nes_lcd_dma_flush();
        g_glo_open = 1u;
        g_glo_sel = 0u;
        ui_glo_draw_full(g_glo_sel);
        nes_update_leds();
        return;
    }

    if (pressed & (1u << 12u)) { /* PLAY: smart Freeze-Loop / Pause <-> Game toggle! */
        if (g_jam.jam_active || g_looper.state == APU_LOOP_PLAY || g_nes_paused) {
            nes_return_to_game(n);
        } else {
            if (g_looper.state == APU_LOOP_REC) {
                int ok = apu_looper_finish_rec_and_play(n);
                nes_enter_jam_studio(ok);
            } else {
                int resumed = apu_looper_resume_last(n);
                nes_enter_jam_studio(resumed);
            }
        }
    }

    if (pressed & (1u << 13u)) { /* REC: record BGM -> lock Freeze-Loop + JAM STUDIO -> re-record! */
        if (g_jam.jam_active || g_looper.state == APU_LOOP_PLAY || g_nes_paused) {
            /* Return to game & immediately start recording a fresh new loop */
            nes_return_to_game(n);
            apu_looper_start_rec();
        } else if (g_looper.state == APU_LOOP_IDLE) {
            apu_looper_start_rec();
        } else if (g_looper.state == APU_LOOP_REC) {
            if (apu_looper_finish_rec_and_play(n)) {
                nes_enter_jam_studio(1);
            }
        }
    }

    if (pressed & (1u << 6u)) { /* EDIT: toggle K1..K4 between FX Page & Synth Shaping Page */
        g_jam.knob_page ^= 1u;
        if (g_jam.jam_active) {
            ui_jam_draw_voice_and_target();
            ui_jam_draw_all_knobs();
        }
    }

    if ((pressed & (1u << 2u)) || s_pre != 0) { /* FX button or PRESETS encoder: cycle 6 synth voices */
        int32_t step = (s_pre != 0) ? s_pre : 1;
        int32_t vm = ((int32_t)g_jam.voice_mode + step) % (int32_t)JAM_VOICE_COUNT;
        if (vm < 0) vm += (int32_t)JAM_VOICE_COUNT;
        g_jam.voice_mode = (uint8_t)vm;
        if (g_jam.jam_active) ui_jam_draw_voice_and_target();
    }

    if (pressed & (1u << 0u)) { /* OCT- */
        if (g_jam.octave > -2) {
            g_jam.octave--;
            if (g_jam.jam_active) ui_jam_draw_voice_and_target();
        }
    }
    if (pressed & (1u << 1u)) { /* OCT+ */
        if (g_jam.octave < 2) {
            g_jam.octave++;
            if (g_jam.jam_active) ui_jam_draw_voice_and_target();
        }
    }

    /* 4 Per-Channel Mute Keycaps (ENV=LEAD, LFO=HARM, ARP=BASS, SEQ=DRUM) */
    if (pressed & (1u << 4u))  { g_jam.mute_mask ^= 1u; if (g_jam.jam_active) ui_jam_draw_channel(0); }
    if (pressed & (1u << 5u))  { g_jam.mute_mask ^= 2u; if (g_jam.jam_active) ui_jam_draw_channel(1); }
    if (pressed & (1u << 10u)) { g_jam.mute_mask ^= 4u; if (g_jam.jam_active) ui_jam_draw_channel(2); }
    if (pressed & (1u << 11u)) { g_jam.mute_mask ^= 8u; if (g_jam.jam_active) ui_jam_draw_channel(3); }

    /* SELECT encoder (enc 0): Pitch-Preserving Practice Tempo (40%..150%) */
    if (s != 0 && g_looper.state == APU_LOOP_PLAY) {
        apu_looper_adjust_speed(s * 5);
        if (g_jam.jam_active) ui_jam_draw_tempo(g_looper.speed_pct, 1);
    }

    /* ALGORITHM encoder (enc 1): Select Per-Voice FX Target (ALL/LEAD/HARM/BASS/DRUM/JAM) */
    if (s_alg != 0) {
        int32_t nt = ((int32_t)g_jam.fx_target + s_alg) % (int32_t)FX_TGT_COUNT;
        if (nt < 0) nt += (int32_t)FX_TGT_COUNT;
        g_jam.fx_target = (uint8_t)nt;
        g_jam.knob_page = 0u; /* auto-show FX Page when picking an FX target */
        if (g_jam.jam_active) {
            ui_jam_draw_voice_and_target();
            ui_jam_draw_all_knobs();
        }
    }

    /* 4 Right Knobs (enc 2..5 = KNOB1..KNOB4) -> partial redraw ONLY the turned knob! */
    for (k = 0; k < 4; k++) {
        int32_t dk = fm1_enc_take((uint32_t)(2 + k));
        if (dk != 0) {
            if (g_jam.knob_page) {
                if (k == 0)      g_jam.syn_atk    = nes_clamp_u8((int32_t)g_jam.syn_atk + dk * 4);
                else if (k == 1) g_jam.syn_rel    = nes_clamp_u8((int32_t)g_jam.syn_rel + dk * 4);
                else if (k == 2) g_jam.syn_detune = nes_clamp_u8((int32_t)g_jam.syn_detune + dk * 4);
                else             g_jam.syn_vol    = nes_clamp_u8((int32_t)g_jam.syn_vol + dk * 4);
            } else {
                uint8_t tgt = g_jam.fx_target % FX_TGT_COUNT;
                g_jam.fx[tgt][k] = nes_clamp_u8((int32_t)g_jam.fx[tgt][k] + dk * 4);
            }
            if (g_jam.jam_active)
                ui_jam_draw_knob((uint32_t)k);
        }
    }

    /* Map piano keys to NES Joypad 1 ONLY when in GAME MODE (in JAM STUDIO keys play the 6-voice synth!) */
    if (g_jam.jam_active || g_nes_paused) {
        n->nes_cpu.joypad.joypad = 0;
    } else {
        n->nes_cpu.joypad.L1  = (notes >> PAD_KEY_LEFT) & 1u;
        n->nes_cpu.joypad.D1  = (notes >> PAD_KEY_DOWN) & 1u;
        n->nes_cpu.joypad.U1  = (notes >> PAD_KEY_UP) & 1u;
        n->nes_cpu.joypad.R1  = (notes >> PAD_KEY_RIGHT) & 1u;
        n->nes_cpu.joypad.SE1 = (notes >> PAD_KEY_SELECT) & 1u;
        n->nes_cpu.joypad.ST1 = (notes >> PAD_KEY_START) & 1u;
        n->nes_cpu.joypad.B1  = (notes >> PAD_KEY_B) & 1u;
        n->nes_cpu.joypad.A1  = (notes >> PAD_KEY_A) & 1u;
    }

    nes_update_leds();
}

static void nes_pace_audio_frame(nes_t *n)
{
    if (!n->nes_quit && g_jam.audio_running) {
        uint32_t guard_t0 = g_ms;
        while (jam_ring_level() > 2205u && !n->nes_quit && (g_ms - guard_t0) < 40u) {
            fm1_wdt_feed();
            g_jam.live_notes = fm1_in.notes;
        }
    }
}

void nes_frame(nes_t *n)
{
    g_nes_frames++;
    if (g_looper.state == APU_LOOP_REC) {
        g_looper.rec_frame++;
        if (g_looper.event_count >= APU_LOOP_MAX_EVENTS - 32u) {
            if (apu_looper_finish_rec_and_play(n))
                nes_enter_jam_studio(1);
        }
    }
    nes_service_controls(n);
    nes_pace_audio_frame(n);

    /* Frozen JAM STUDIO / Pause / GLO sub-loop:
     *   - If Loop is playing: steps APU looper at 40%..150% tempo & paces 44.1 kHz audio
     *   - If Paused or GLO open: idles cleanly while 44.1 kHz JAM Synth ISR stays 100% live! */
    while ((g_looper.state == APU_LOOP_PLAY || g_nes_paused || g_glo_open) && !n->nes_quit) {
        g_nes_frames++;
        if (g_looper.state == APU_LOOP_PLAY) {
            apu_looper_step_play_frame(n);
            nes_service_controls(n);
            nes_pace_audio_frame(n);
        } else {
            nes_service_controls(n);
            fm1_delay_ms(16);
        }
    }
}

/* Validate and run an iNES 1.0 ROM directly from XIP Flash (zero ROM copy into RAM). */
static int nes_run_rom_xip(const uint8_t *rom, uint32_t size)
{
    uint32_t mapper, prg_cnt, chr_cnt, req, i;
    if (!rom || size < 16u || rom[0] != 'N' || rom[1] != 'E' || rom[2] != 'S' || rom[3] != 0x1Au)
        return -1;

    prg_cnt = rom[4];
    chr_cnt = rom[5];
    mapper  = (uint32_t)((rom[6] >> 4) | (rom[7] & 0xF0u));
    if (prg_cnt == 0u || (mapper != 0u && mapper != 2u && mapper != 3u))
        return -2;
    if (rom[6] & 0x04u)
        return -3;
    req = 16u + prg_cnt * 16384u + chr_cnt * 8192u;
    if (size < req)
        return -4;

    memset(&g_nes, 0, sizeof(g_nes));
    memset(g_nes_chr_ram, 0, sizeof(g_nes_chr_ram));

    g_nes.nes_rom.prg_rom_size = (uint8_t)prg_cnt;
    g_nes.nes_rom.chr_rom_size = (uint8_t)chr_cnt;
    g_nes.nes_rom.mapper_number = (uint8_t)mapper;
    g_nes.nes_rom.mirroring_type = rom[6] & 1u;
    g_nes.nes_rom.four_screen = (rom[6] >> 3) & 1u;
    g_nes.nes_rom.prg_rom = (uint8_t *)(uintptr_t)(rom + 16u);
    g_nes.nes_rom.chr_rom = chr_cnt ? (uint8_t *)(uintptr_t)(rom + 16u + prg_cnt * 16384u) : g_nes_chr_ram;

    if (mapper == 3u)      g_nes.nes_mapper.mapper_write = fm1_mapper_cnrom_write;
    else if (mapper == 2u) g_nes.nes_mapper.mapper_write = fm1_mapper_uxrom_write;
    else                   g_nes.nes_mapper.mapper_write = fm1_mapper_nrom_write;

    if (mapper == 2u && prg_cnt >= 2u) {
        g_nes.nes_cpu.prg_banks[0] = g_nes.nes_rom.prg_rom;
        g_nes.nes_cpu.prg_banks[1] = g_nes.nes_rom.prg_rom + 8192u;
        g_nes.nes_cpu.prg_banks[2] = g_nes.nes_rom.prg_rom + (prg_cnt - 1u) * 16384u;
        g_nes.nes_cpu.prg_banks[3] = g_nes.nes_rom.prg_rom + (prg_cnt - 1u) * 16384u + 8192u;
    } else {
        for (i = 0; i < 4u; i++)
            g_nes.nes_cpu.prg_banks[i] = g_nes.nes_rom.prg_rom + (i % (prg_cnt * 2u)) * 8192u;
    }

    for (i = 0; i < 8u; i++)
        g_nes.nes_ppu.pattern_table[i] = g_nes.nes_rom.chr_rom + i * 1024u;

    nes_cpu_init(&g_nes);
    nes_ppu_init(&g_nes);
    nes_apu_init(&g_nes);
    apu_looper_reset();

    g_jam.ring_r = g_jam.ring_w = 0;
    g_jam.bgm_led_lead = 0;
    g_jam.bgm_led_sec  = 0;
    g_jam.bgm_led_sfx  = 0;
    g_jam.audio_running = 1;
    g_jam.jam_active = 0;
    g_nes_paused = 0;
    g_glo_open = 0;
    g_lcd_dma_busy = 0;
    g_nes_frames = 0;
    g_nes_exit_reason = 0;

    fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
    nes_run(&g_nes);

    nes_lcd_dma_flush();
    apu_looper_reset();
    g_jam.audio_running = 0;
    g_jam.jam_active = 0;
    g_nes_paused = 0;
    g_glo_open = 0;
    g_jam.bgm_led_lead = 0;
    g_jam.bgm_led_sec  = 0;
    g_jam.bgm_led_sfx  = 0;
    return (int)g_nes_exit_reason;
}
