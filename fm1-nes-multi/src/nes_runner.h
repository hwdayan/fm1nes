/* SPDX-License-Identifier: MPL-2.0 */
/* Bare-metal NES Emulator Runner on felucca-bsp + PeakRacing/nes (Apache-2.0).
 *
 * v3.0 Highlights:
 *   - ZERO-BLOCKING Full-Frame 240x240 ASYNC SPI1 DMA (115.2 KB @ 30 MHz) + Audio-Priority Auto-Skip
 *   - 2-Step PLAY in JAM Studio: 1st press pauses music (SEL button LED blinks to prompt resume!),
 *     2nd press returns straight to live gameplay; press SEL while paused to resume loop!
 *   - Top-Note Priority LED Polyphony Filter (K3: 1 highest melody default / 2 / 3 / ALL),
 *     while player's 27-key JAM Synth ALWAYS supports full 6-voice polyphony!
 *   - Exact 2x2 田-grid voice layout (ENV/LFO/ARP/SEQ), per-voice 10 waveforms + 8-bit/16-bit/Float!
 *   - 35%..150% pitch-preserving tempo, 1-press FX / RAW Bypass, Long-press REC (0.7s) clear!
 */
#pragma once
#include <stdint.h>
#include "nes.h"
#include "synth_jam.h"
#include "ui_menu.h"

static nes_t g_nes;
static uint8_t g_nes_chr_ram[8192];
static uint16_t g_lcd_dma_buf[240u * 240u] __attribute__((aligned(4)));
static uint8_t g_lcd_dma_busy;
static uint8_t g_lcd_frame_armed;
static uint8_t g_nes_paused;
static uint8_t g_glo_open;
static uint8_t g_glo_sel;
static uint8_t g_rec_held;
static uint8_t g_rec_long_handled;
static uint32_t g_rec_down_ms;
static uint32_t g_rec_clear_flash_until;
static uint32_t g_fx_toast_until;
static uint32_t g_nes_frames;
static uint8_t g_nes_exit_reason; /* 0=home, 1=ota, 2=cart_sync */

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

void *nes_malloc(int n) { (void)n; return (void *)0; }
void nes_free(void *p) { (void)p; }
void *nes_memcpy(void *d, const void *s, size_t n) { return memcpy(d, s, (unsigned)n); }
void *nes_memset(void *d, int c, size_t n) { return memset(d, c, (unsigned)n); }
int nes_memcmp(const void *a, const void *b, size_t n) { return memcmp(a, b, (unsigned)n); }
int nes_initex(nes_t *n) { (void)n; return 0; }
int nes_deinitex(nes_t *n) { (void)n; return 0; }
int nes_sound_output(uint8_t *b, size_t len) { (void)b; (void)len; return 0; }

static void nes_lcd_dma_flush(void)
{
    if (g_lcd_dma_busy) {
        uint32_t t0 = g_ms;
        while (!(FM1_LCD_SPI_CON & 0x8000u) && (uint32_t)(g_ms - t0) < 65u)
            fm1_wdt_feed();
        (void)fm1_lcd_done();
        g_lcd_dma_busy = 0;
    }
    g_lcd_frame_armed = 0;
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

static void nes_stamp_box(uint32_t x0, uint32_t y0, uint32_t w, uint32_t h, uint16_t fill_be, uint16_t rim_be)
{
    uint32_t dy, dx;
    for (dy = 0; dy < h; dy++) {
        uint16_t *row = g_lcd_dma_buf + (y0 + dy) * 240u + x0;
        for (dx = 0; dx < w; dx++) {
            int border = (dy == 0u || dy == h - 1u || dx == 0u || dx == w - 1u);
            row[dx] = border ? rim_be : fill_be;
        }
    }
}

/* ---- ZERO-BLOCKING Full-Frame 240x240 ASYNC SPI1 DMA Streamer ---- */
int nes_draw(int x1, int y1, int x2, int y2, nes_color_t *pixels)
{
    uint32_t rows, r;
    (void)x1; (void)x2;

    if (g_jam.jam_active || g_glo_open || g_nes_paused ||
        g_looper.state == APU_LOOP_PLAY || g_looper.state == APU_LOOP_PAUSED)
        return 0;
    if (y1 < 0 || y2 < y1 || (uint32_t)y1 >= 240u)
        return 0;
    rows = (uint32_t)(y2 - y1 + 1);
    if (rows > 120u) rows = 120u;

    if (y1 == 0) {
        if (g_lcd_dma_busy) {
            if (!(FM1_LCD_SPI_CON & 0x8000u)) {
                g_lcd_frame_armed = 0;
                return 0;
            }
            (void)fm1_lcd_done();
            g_lcd_dma_busy = 0;
        }
        if (g_jam.audio_running && jam_ring_level() < 900u && (g_nes_frames & 7u) != 0u) {
            g_lcd_frame_armed = 0;
            return 0;
        }
        for (r = 0; r < rows; r++) {
            const uint32_t *src = (const uint32_t *)(pixels + r * 256u + 8u);
            uint32_t *dst = (uint32_t *)(g_lcd_dma_buf + r * 240u);
            uint32_t w;
            for (w = 0; w < 120u; w++)
                dst[w] = src[w];
        }
        g_lcd_frame_armed = 1u;
        return 0;
    }

    if (y1 == 120 && g_lcd_frame_armed) {
        g_lcd_frame_armed = 0;
        for (r = 0; r < rows; r++) {
            const uint32_t *src = (const uint32_t *)(pixels + r * 256u + 8u);
            uint32_t *dst = (uint32_t *)(g_lcd_dma_buf + (120u + r) * 240u);
            uint32_t w;
            for (w = 0; w < 120u; w++)
                dst[w] = src[w];
        }
        if (g_looper.state == APU_LOOP_REC) {
            uint16_t red_be = ((g_nes_frames >> 3) & 1u) ? (uint16_t)0x00F8u : (uint16_t)0x0060u;
            nes_stamp_box(6u, 6u, 11u, 11u, red_be, 0xFFFFu);
        } else if ((int32_t)(g_rec_clear_flash_until - g_ms) > 0) {
            uint16_t clr_be = ((g_nes_frames >> 2) & 1u) ? (uint16_t)0xFFFFu : (uint16_t)0x0000u;
            nes_stamp_box(6u, 6u, 11u, 11u, clr_be, 0xFFFFu);
        }
        if ((int32_t)(g_fx_toast_until - g_ms) > 0) {
            uint16_t fx_be = g_jam.fx_bypass ? (uint16_t)0x0842u : (uint16_t)0xE007u;
            nes_stamp_box(222u, 6u, 12u, 12u, fx_be, 0xFFFFu);
        }

        if (fm1_lcd_window(0, 0, 240u, 240u) != 0)
            return 0;
        fm1_lcd_send_data(g_lcd_dma_buf, 240u * 240u * 2u);
        g_lcd_dma_busy = 1u;
    }
    return 0;
}

static void fm1_set_key_led_levels(uint32_t id, int full, int mid, int dim);

/* Top-Note Priority LED Polyphony Filter:
 * Keeps only the highest `cap` notes from `lead | sec` (highest note = FULL bright melody,
 * lower kept notes = MID glow). Default cap = 1 (single clearest highest melody key!). */
static void nes_filter_top_leds(uint32_t lead, uint32_t sec, uint32_t cap,
                                uint32_t *out_full, uint32_t *out_mid)
{
    uint32_t combined = lead | sec;
    uint32_t kept = 0, full_m = 0, mid_m = 0;
    int k;
    if (cap >= 4u) cap = 27u; /* ALL */
    for (k = 26; k >= 0 && kept < cap; k--) {
        uint32_t bit = 1u << (uint32_t)k;
        if (combined & bit) {
            if (kept == 0u || (lead & bit))
                full_m |= bit;
            else
                mid_m |= bit;
            kept++;
        }
    }
    *out_full = full_m;
    *out_mid  = mid_m;
}

static uint32_t nes_active_led_cap(void)
{
    uint8_t tgt = g_jam.fx_target % FX_TGT_COUNT;
    if (tgt == FX_TGT_JAM || tgt == FX_TGT_DRUM)
        tgt = FX_TGT_ALL;
    return (uint32_t)jam_pct_to_led_cap(g_jam.p0[tgt][2]);
}

static void nes_update_leds(void)
{
    uint32_t i;
    uint32_t notes = fm1_in.notes;
    uint8_t m = g_jam.mute_mask;
    int clear_flash = ((int32_t)(g_rec_clear_flash_until - g_ms) > 0);
    int can_sel_resume = (g_jam.jam_active && g_looper.state == APU_LOOP_PAUSED && g_looper.loop_frames >= 6u);

    /* Function buttons 0..13 */
    for (i = 0; i < 14u; i++) {
        int full = 0, mid = 0, dim = 0;
        if (i == 12u) { /* PLAY: JAM STUDIO active */
            full = g_jam.jam_active ? 1 : 0;
            dim  = g_jam.jam_active ? 0 : 1;
        } else if (i == 3u) { /* SEL: BLINKS brightly when loop is PAUSED to prompt instant resume! */
            if (can_sel_resume) full = (int)((g_nes_frames >> 3) & 1u);
            else dim = g_jam.jam_active ? 1 : 0;
        } else if (i == 2u) { /* FX: FULL = FX ON, DIM = RAW Original Bypass */
            full = !g_jam.fx_bypass;
            dim  = g_jam.fx_bypass ? 1 : 0;
        } else if (i == 6u) { /* EDIT: P2 Shaping page */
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
            if (clear_flash) full = (int)((g_nes_frames >> 1) & 1u);
            else if (g_looper.state == APU_LOOP_REC) full = (int)((g_nes_frames >> 3) & 1u);
            else if (g_looper.state == APU_LOOP_PLAY) full = 1;
            else if (g_looper.loop_frames >= 6u) { mid = 1; dim = 1; }
            else dim = 1;
        }
        fm1_set_key_led_levels(i, full, mid, dim);
    }

    /* 27 Piano Keys (14..40) */
    if (g_jam.jam_active) {
        uint32_t lead = (g_looper.state == APU_LOOP_PLAY) ? g_jam.bgm_led_lead : 0u;
        uint32_t sec  = (g_looper.state == APU_LOOP_PLAY) ? g_jam.bgm_led_sec  : 0u;
        uint32_t sfx  = (g_looper.state == APU_LOOP_PLAY) ? g_jam.bgm_led_sfx  : 0u;
        uint32_t f_mask = 0, m_mask = 0;

        nes_filter_top_leds(lead, sec, nes_active_led_cap(), &f_mask, &m_mask);

        for (i = 0; i < 27u; i++) {
            uint32_t bit = 1u << i;
            int is_full = (f_mask & bit) != 0u;
            int is_mid  = (m_mask & bit) != 0u;
            int is_sfx  = g_cfg.sfx_led && ((sfx & bit) != 0u);
            int is_usr  = g_cfg.player_led && ((notes & bit) != 0u);
            int full = is_full || is_usr;
            int mid  = !full && is_mid;
            int dim  = !full && (is_mid || is_sfx);
            fm1_set_key_led_levels(14u + i, full, mid, dim);
        }
    } else {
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

static int fm1_glo_apply_delta(uint32_t row, int32_t delta)
{
    if (delta == 0) return 0;
    if (row == 0u) {
        int32_t v = ((int32_t)g_cfg.theme + delta) % (int32_t)THEME_COUNT;
        if (v < 0) v += (int32_t)THEME_COUNT;
        g_cfg.theme = (uint8_t)v;
        return 2;
    } else if (row == 1u) {
        int32_t v = ((int32_t)g_cfg.lang + delta) % (int32_t)LANG_COUNT;
        if (v < 0) v += (int32_t)LANG_COUNT;
        g_cfg.lang = (uint8_t)v;
        return 2;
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
    int can_resume = (g_looper.loop_frames >= 6u);
    nes_lcd_dma_flush();
    g_jam.jam_active = 1u;
    g_nes_paused = is_loop ? 0u : 1u;
    ui_jam_draw_full(is_loop, can_resume, g_looper.speed_pct);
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
        } else if (ota_dec[2] == FM1_MIDI_CMD_CART_ENTRY && d >= 8u) {
            extern void fm1_reply_cart_entry(uint8_t idx);
            fm1_reply_cart_entry(ota_dec[6]);
        } else if (ota_dec[2] == FM1_MIDI_CMD_CART_READ && d >= 13u) {
            extern void fm1_reply_cart_read(uint32_t offset, uint16_t len);
            uint32_t roff = fm1_cart_rd32(ota_dec + 6u);
            uint16_t rlen = (uint16_t)(ota_dec[10] | ((uint16_t)ota_dec[11] << 8));
            fm1_reply_cart_read(roff, rlen);
        } else if (ota_dec[2] == FM1_MIDI_CMD_CART_CLEAR) {
            nes_lcd_dma_flush();
            g_nes_exit_reason = 3u;
            n->nes_quit = 1;
            return;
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

    notes = fm1_in.notes;
    g_jam.live_notes = notes;

    if ((g_nes_frames & 7u) == 0u) {
        int32_t pot = fm1_adc_read(FM1_ADC_MASTER);
        if (pot >= 0 && pot <= 1023)
            g_jam.master_gain = (uint16_t)pot;
    }

    pressed = fm1_input_edges(&released);
    s     = fm1_enc_take(0); /* SELECT */
    s_alg = fm1_enc_take(1); /* ALGORITHM */
    s_pre = fm1_enc_take(6); /* PRESETS */

    /* ---- GLO SETTINGS OVERLAY ---- */
    if (g_glo_open) {
        int32_t delta = s_alg + fm1_enc_take(2) + s_pre;
        (void)fm1_enc_take(3); (void)fm1_enc_take(4); (void)fm1_enc_take(5);
        if (pressed & (1u << 0u)) s -= 1;
        if (pressed & (1u << 1u)) s += 1;
        if (pressed & (1u << 12u)) delta += 1;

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
        if (pressed & ((1u << 7u) | (1u << 8u))) {
            g_glo_open = 0u;
            if (g_jam.jam_active)
                ui_jam_draw_full(g_looper.state == APU_LOOP_PLAY, g_looper.loop_frames >= 6u, g_looper.speed_pct);
            else
                fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
        }
        n->nes_cpu.joypad.joypad = 0;
        nes_update_leds();
        return;
    }

    /* ---- NORMAL GAME / JAM STUDIO CONTROLS ---- */
    if (pressed & (1u << 8u)) { /* HOME: return to menu */
        nes_lcd_dma_flush();
        apu_looper_stop_play(n);
        g_nes_paused = 0u;
        g_nes_exit_reason = 0u;
        n->nes_quit = 1;
        return;
    }

    if (pressed & (1u << 7u)) { /* GLO: open Global Settings */
        nes_lcd_dma_flush();
        g_glo_open = 1u;
        g_glo_sel = 0u;
        ui_glo_draw_full(g_glo_sel);
        nes_update_leds();
        return;
    }

    /* PLAY Button:
     *   - In Game Mode: enters JAM Studio (resumes last loop if present, else pauses cleanly).
     *   - In JAM Studio while LOOP ON: 1st press PAUSES music (SEL button blinks to resume!).
     *   - In JAM Studio while PAUSED:  2nd press RETURNS directly to live gameplay! */
    if (pressed & (1u << 12u)) {
        if (!g_jam.jam_active) {
            if (g_looper.state == APU_LOOP_REC) {
                int ok = apu_looper_finish_rec_and_play(n);
                nes_enter_jam_studio(ok);
            } else {
                int resumed = apu_looper_resume_last(n);
                nes_enter_jam_studio(resumed);
            }
        } else if (g_looper.state == APU_LOOP_PLAY) {
            /* 1st press PLAY in JAM Studio: pause music & stay in JAM Studio (SEL LED blinks!) */
            apu_looper_pause_play();
            g_nes_paused = 1u;
            g_jam.ring_r = g_jam.ring_w; /* stop stale NES audio immediately */
            g_jam.bgm_led_lead = g_jam.bgm_led_sec = g_jam.bgm_led_sfx = 0;
            ui_jam_draw_header(0);
            ui_jam_draw_tempo(g_looper.speed_pct, 0);
            ui_jam_draw_footer(0, 1);
        } else {
            /* 2nd press PLAY (already PAUSED): return to live gameplay! */
            nes_return_to_game(n);
        }
    }

    /* SEL Button (btn 3): Resume paused Freeze-Loop cleanly! */
    if (pressed & (1u << 3u)) {
        if (g_jam.jam_active && g_looper.state == APU_LOOP_PAUSED) {
            if (apu_looper_resume_paused(n)) {
                g_nes_paused = 0u;
                ui_jam_draw_header(1);
                ui_jam_draw_tempo(g_looper.speed_pct, 1);
                ui_jam_draw_footer(1, 1);
            }
        }
    }

    /* REC Button: Short-Press = Record / Lock Loop / Re-record; Long-Press (>= 700 ms) = CLEAR Recording! */
    if (pressed & (1u << 13u)) {
        g_rec_held = 1u;
        g_rec_down_ms = g_ms;
        g_rec_long_handled = 0u;
    }
    if (g_rec_held && !g_rec_long_handled && ((fm1_in.buttons & (1u << 13u)) != 0u)) {
        if ((uint32_t)(g_ms - g_rec_down_ms) >= 700u) {
            g_rec_long_handled = 1u;
            apu_looper_clear(n);
            g_rec_clear_flash_until = g_ms + 500u;
            if (g_jam.jam_active) {
                g_nes_paused = 1u;
                g_jam.ring_r = g_jam.ring_w;
                g_jam.bgm_led_lead = g_jam.bgm_led_sec = g_jam.bgm_led_sfx = 0;
                ui_jam_draw_header(0);
                ui_jam_draw_tempo(100u, 0);
                ui_jam_draw_footer(0, 0);
            }
        }
    }
    if (released & (1u << 13u)) {
        g_rec_held = 0u;
        if (!g_rec_long_handled) {
            if (g_jam.jam_active || g_looper.state == APU_LOOP_PLAY || g_looper.state == APU_LOOP_PAUSED || g_nes_paused) {
                nes_return_to_game(n);
                apu_looper_start_rec();
            } else if (g_looper.state == APU_LOOP_IDLE) {
                apu_looper_start_rec();
            } else if (g_looper.state == APU_LOOP_REC) {
                if (apu_looper_finish_rec_and_play(n))
                    nes_enter_jam_studio(1);
            }
        }
    }

    /* FX Button (btn 2): Instant 1-Press FX ON <-> RAW Original Bypass in BOTH Game & JAM Studio! */
    if (pressed & (1u << 2u)) {
        g_jam.fx_bypass ^= 1u;
        g_fx_toast_until = g_ms + 900u;
        if (g_jam.jam_active) {
            ui_jam_draw_header(g_looper.state == APU_LOOP_PLAY);
            ui_jam_draw_all_knobs();
        }
    }

    /* EDIT Button (btn 6): toggle P1 (Wave/Bit/LEDs/Space) <-> P2 (LPF/ATK/REL/VOL) */
    if (pressed & (1u << 6u)) {
        g_jam.knob_page ^= 1u;
        if (g_jam.jam_active) {
            ui_jam_draw_target_bar();
            ui_jam_draw_all_knobs();
        }
    }

    /* PRESETS encoder (or SAVE button): step Player JAM Synth through all 10 waveforms directly! */
    if ((pressed & (1u << 9u)) || s_pre != 0) {
        int32_t step = (s_pre != 0) ? s_pre : 1;
        int32_t cur_w = (int32_t)jam_pct_to_wave(g_jam.p0[FX_TGT_JAM][0], 0);
        int32_t nxt_w = (cur_w + step) % (int32_t)WAVE_COUNT;
        if (nxt_w < 0) nxt_w += (int32_t)WAVE_COUNT;
        g_jam.p0[FX_TGT_JAM][0] = (uint8_t)(nxt_w * 10 + 5);
        if (g_jam.jam_active && g_jam.fx_target == FX_TGT_JAM && g_jam.knob_page == 0u)
            ui_jam_draw_knob(0);
    }

    if (pressed & (1u << 0u)) { /* OCT- */
        if (g_jam.octave > -2) {
            g_jam.octave--;
            if (g_jam.jam_active) ui_jam_draw_target_bar();
        }
    }
    if (pressed & (1u << 1u)) { /* OCT+ */
        if (g_jam.octave < 2) {
            g_jam.octave++;
            if (g_jam.jam_active) ui_jam_draw_target_bar();
        }
    }

    /* 2x2 田字 Per-Channel Mute Buttons (ENV=LEAD, LFO=HARM, ARP=BASS, SEQ=DRUM) */
    if (pressed & (1u << 4u))  { g_jam.mute_mask ^= 1u; if (g_jam.jam_active) ui_jam_draw_channel(0); }
    if (pressed & (1u << 5u))  { g_jam.mute_mask ^= 2u; if (g_jam.jam_active) ui_jam_draw_channel(1); }
    if (pressed & (1u << 10u)) { g_jam.mute_mask ^= 4u; if (g_jam.jam_active) ui_jam_draw_channel(2); }
    if (pressed & (1u << 11u)) { g_jam.mute_mask ^= 8u; if (g_jam.jam_active) ui_jam_draw_channel(3); }

    /* SELECT encoder (enc 0): Pitch-Preserving Practice Tempo (35%..150%) */
    if (s != 0 && g_looper.state == APU_LOOP_PLAY) {
        apu_looper_adjust_speed(s * 5);
        if (g_jam.jam_active) ui_jam_draw_tempo(g_looper.speed_pct, 1);
    }

    /* ALGORITHM encoder (enc 1): Select Target (ALL/LEAD/HARM/BASS/DRUM/JAM) & highlight 2x2 田-grid! */
    if (s_alg != 0) {
        uint8_t old_t = g_jam.fx_target;
        int32_t nt = ((int32_t)old_t + s_alg) % (int32_t)FX_TGT_COUNT;
        if (nt < 0) nt += (int32_t)FX_TGT_COUNT;
        g_jam.fx_target = (uint8_t)nt;
        if (g_jam.jam_active) {
            if (old_t >= 1u && old_t <= 4u) ui_jam_draw_channel(old_t - 1u);
            if (g_jam.fx_target >= 1u && g_jam.fx_target <= 4u) ui_jam_draw_channel(g_jam.fx_target - 1u);
            ui_jam_draw_target_bar();
            ui_jam_draw_all_knobs();
        }
    }

    /* 4 Right Knobs (enc 2..5 = K1..K4) */
    for (k = 0; k < 4; k++) {
        int32_t dk = fm1_enc_take((uint32_t)(2 + k));
        if (dk != 0) {
            uint8_t tgt = g_jam.fx_target % FX_TGT_COUNT;
            if (g_jam.knob_page) {
                g_jam.p1[tgt][k] = nes_clamp_u8((int32_t)g_jam.p1[tgt][k] + dk * 4);
                if (g_jam.jam_active) ui_jam_draw_knob((uint32_t)k);
            } else {
                int32_t step = (k == 0) ? 10 : ((k == 1) ? 34 : ((k == 2 && tgt < 4) ? 26 : 5));
                uint8_t was_byp = g_jam.fx_bypass;
                g_jam.p0[tgt][k] = nes_clamp_u8((int32_t)g_jam.p0[tgt][k] + dk * step);
                /* Sync ALL/voice LED cap cleanly when turning K3 on a tonal voice */
                if (k == 2 && tgt < 4)
                    g_jam.p0[FX_TGT_ALL][2] = g_jam.p0[tgt][2];
                if (was_byp && !(k == 2 && tgt < 4)) {
                    g_jam.fx_bypass = 0u;
                    g_fx_toast_until = g_ms + 900u;
                    if (g_jam.jam_active) {
                        ui_jam_draw_header(g_looper.state == APU_LOOP_PLAY);
                        ui_jam_draw_all_knobs();
                    }
                } else if (g_jam.jam_active) {
                    ui_jam_draw_knob((uint32_t)k);
                }
            }
        }
    }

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
        while (jam_ring_level() > 2205u && !n->nes_quit && (uint32_t)(g_ms - guard_t0) < 40u) {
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

    while ((g_looper.state == APU_LOOP_PLAY || g_looper.state == APU_LOOP_PAUSED ||
            g_nes_paused || g_glo_open) && !n->nes_quit) {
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
    g_lcd_frame_armed = 0;
    g_rec_held = 0;
    g_rec_long_handled = 0;
    g_rec_clear_flash_until = 0;
    g_fx_toast_until = 0;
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
