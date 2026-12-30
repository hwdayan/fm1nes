/* SPDX-License-Identifier: MPL-2.0 */
/* Bare-metal NES Emulator Runner on felucca-bsp + PeakRacing/nes (Apache-2.0).
 *
 * Supports:
 *   - Mapper 0 (NROM-128 / NROM-256, CHR-ROM or 8 KiB CHR-RAM)
 *   - Mapper 2 (UxROM: up to 256 KiB PRG-ROM direct from XIP Flash + 8 KiB CHR-RAM!)
 *   - Mapper 3 (CNROM: 8..64 KiB bank-switched CHR-ROM)
 *   - Fast direct ST7789 RGB565 DMA streaming (zero byte-swap, centered 240x240 crop)
 *   - One-button JAM MODE toggle (PLAY button): live BGM + light-up 27-key LEDs + 6-voice synth!
 */
#pragma once
#include <stdint.h>
#include "nes.h"
#include "synth_jam.h"
#include "ui_menu.h"

static nes_t g_nes;
static uint8_t g_nes_chr_ram[8192];
static uint8_t g_nes_hud_dirty;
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

/* ---- Compact 28px JAM / REC-LOOP HUD strip at bottom of screen (y = 212..239) ---- */
static void nes_draw_jam_hud(void)
{
    uint8_t m = g_jam.mute_mask;
    char oct_s[6];
    fm1_lcd_fill_rect(0, 212, 240, 2, (g_looper.state == APU_LOOP_REC) ? COL_RED : COL_GOLD);
    fm1_lcd_fill_rect(0, 214, 240, 26, COL_BG);

    /* Left: Mode badge (REC / LOOP / JAM) + voice name + octave */
    if (g_looper.state == APU_LOOP_REC) {
        fm1_lcd_fill_rect(4, 217, 28, 11, COL_RED);
        ui_draw_text(6, 219, "REC", COL_CREAM, COL_RED, 1);
        ui_draw_text(36, 219, "BGM ", COL_GOLD, COL_BG, 1);
        ui_draw_u32(60, 219, g_looper.rec_frame / 60u, COL_CREAM, COL_BG, 1);
        ui_draw_text(74, 219, "S  REC:LOCK", COL_MUTED, COL_BG, 1);
    } else if (g_looper.state == APU_LOOP_PLAY) {
        fm1_lcd_fill_rect(4, 217, 28, 11, COL_MINT);
        ui_draw_text(6, 219, "LOOP", COL_SEL_TXT, COL_MINT, 1);
        ui_draw_text(36, 219, JAM_VOICE_NAMES[g_jam.voice_mode % JAM_VOICE_COUNT], COL_MINT, COL_BG, 1);
    } else {
        fm1_lcd_fill_rect(4, 217, 26, 11, COL_SEL_BG);
        ui_draw_text(6, 219, "JAM", COL_SEL_TXT, COL_SEL_BG, 1);
        ui_draw_text(34, 219, JAM_VOICE_NAMES[g_jam.voice_mode % JAM_VOICE_COUNT], COL_MINT, COL_BG, 1);
    }

    if (g_looper.state != APU_LOOP_REC) {
        oct_s[0] = 'O'; oct_s[1] = 'C'; oct_s[2] = 'T';
        oct_s[3] = (g_jam.octave >= 0) ? '+' : '-';
        oct_s[4] = (char)('0' + (g_jam.octave >= 0 ? g_jam.octave : -g_jam.octave));
        oct_s[5] = '\0';
        ui_draw_text(90, 219, oct_s, COL_SKY, COL_BG, 1);

        /* Right: 4 channel mute pills (P1 P2 TR NS) */
        ui_draw_text(134, 219, "P1", (m & 1u) ? COL_MUTED : COL_GOLD, COL_BG, 1);
        ui_draw_text(154, 219, "P2", (m & 2u) ? COL_MUTED : COL_GOLD, COL_BG, 1);
        ui_draw_text(174, 219, "TR", (m & 4u) ? COL_MUTED : COL_GOLD, COL_BG, 1);
        ui_draw_text(194, 219, "NS", (m & 8u) ? COL_MUTED : COL_GOLD, COL_BG, 1);
    }

    /* Bottom mini FX bar: LP / CR / VB / EC (or SPD + PLAY:GAME when frozen in LOOP!) */
    if (g_looper.state == APU_LOOP_PLAY) {
        ui_draw_text(6, 230, "SPD:", COL_SKY, COL_BG, 1);
        ui_draw_u32(30, 230, g_looper.speed_pct, COL_GOLD, COL_BG, 1);
        ui_draw_text(49, 230, "%", COL_GOLD, COL_BG, 1);
        ui_draw_text(62, 230, "LP:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(80, 230, g_jam.fx_cutoff, COL_CREAM, COL_BG, 1);
        ui_draw_text(106, 230, "EC:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(124, 230, g_jam.fx_echo, COL_CREAM, COL_BG, 1);
        ui_draw_text(154, 230, "PLAY:GAME", COL_MINT, COL_BG, 1);
    } else {
        ui_draw_text(6, 230, "LP:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(24, 230, g_jam.fx_cutoff, COL_CREAM, COL_BG, 1);
        ui_draw_text(62, 230, "CR:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(80, 230, g_jam.fx_crush, COL_CREAM, COL_BG, 1);
        ui_draw_text(118, 230, "VB:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(136, 230, g_jam.fx_vib, COL_CREAM, COL_BG, 1);
        ui_draw_text(174, 230, "EC:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(192, 230, g_jam.fx_echo, COL_CREAM, COL_BG, 1);
    }
}

/* ---- Direct ST7789 RGB565 scanline streamer (NES_COLOR_SWAP=1 -> zero byte swap!) ---- */
int nes_draw(int x1, int y1, int x2, int y2, nes_color_t *pixels)
{
    uint32_t hud_on = g_jam.jam_active || (g_looper.state != APU_LOOP_IDLE);
    uint32_t max_y = hud_on ? 212u : 240u;
    uint32_t y_end, rows, r;
    (void)x1; (void)x2;
    if (y1 < 0 || y2 < y1 || (uint32_t)y1 >= max_y)
        return 0;
    y_end = ((uint32_t)y2 + 1u > max_y) ? max_y : (uint32_t)y2 + 1u;
    rows = y_end - (uint32_t)y1;

    if (fm1_lcd_window(0, (uint32_t)y1, 240u, rows) != 0)
        return 0;
    for (r = 0; r < rows; r++) {
        /* pixels is in SRAM (nes_draw_data), 256 px wide -> crop center 240 px (offset +8) */
        const uint8_t *src = (const uint8_t *)(pixels + r * 256u + 8u);
        fm1_lcd_send_data(src, 480u);
        if (fm1_lcd_done() != 0)
            return 0;
    }
    return 0;
}

/* Helper provided by main.c for 3-level LEDs (full / mid / dim) */
static void fm1_set_key_led_levels(uint32_t id, int full, int mid, int dim);

static void nes_update_leds(void)
{
    uint32_t i;
    uint32_t notes = fm1_in.notes;
    uint32_t mel = g_jam.bgm_led_melody;
    uint32_t harm = g_jam.bgm_led_harm;
    uint8_t m = g_jam.mute_mask;

    /* Function buttons 0..13 */
    for (i = 0; i < 14u; i++) {
        int full = 0, dim = 0;
        if (i == 12u) { /* PLAY = JAM MODE indicator */
            full = g_jam.jam_active ? 1 : 0;
            dim  = g_jam.jam_active ? 0 : 1;
        } else if (i == 2u) { /* FX */
            full = g_jam.jam_active ? 1 : 0;
        } else if (i == 4u) { /* ENV = P1 active */
            full = !(m & 1u);
        } else if (i == 5u) { /* LFO = P2 active */
            full = !(m & 2u);
        } else if (i == 10u) { /* ARP = TRI active */
            full = !(m & 4u);
        } else if (i == 11u) { /* SEQ = NOISE active */
            full = !(m & 8u);
        } else if (i == 8u) { /* HOME */
            dim = 1;
        } else if (i == 13u) { /* REC: BGM Freeze-Looper LED (blink=REC, solid=LOOP, dim=ready) */
            if (g_looper.state == APU_LOOP_REC) full = (int)((g_nes_frames >> 3) & 1u);
            else if (g_looper.state == APU_LOOP_PLAY) full = 1;
            else dim = 1;
        }
        fm1_set_key_led_levels(i, full, 0, dim);
    }

    /* 27 Piano Keys (14..40) */
    if (g_jam.jam_active) {
        /* JAM MODE: BGM melody = MID glow, harmony/bass = DIM glow, player pressed keys = FULL bright! */
        for (i = 0; i < 27u; i++) {
            uint32_t bit = 1u << i;
            int pressed = (notes & bit) != 0u;
            int is_mel  = (mel & bit) != 0u;
            int is_harm = (harm & bit) != 0u;
            fm1_set_key_led_levels(14u + i, pressed, !pressed && is_mel, !pressed && !is_mel && is_harm);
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

static void nes_service_controls(nes_t *n)
{
    uint32_t pressed, released, notes, d;
    int32_t s;

    fm1_wdt_feed();
    usb_retry(g_ms);

    /* Keep USB-MIDI OTA & Cart Sync responsive even while playing! */
    if (usb.uboot_req) {
        g_jam.audio_running = 0;
        usb_detach();
        fm1_delay_ms(30);
        fm1_enter_uboot();
    }
    d = ota_service();
    if (d >= 7u) {
        if (ota_dec[2] == FM1_MIDI_CMD_CART_INFO) {
            /* Answered by helper in main.c */
            extern void fm1_reply_cart_info(void);
            fm1_reply_cart_info();
        } else if (ota_dec[2] == FM1_MIDI_CMD_CART_SYNC && d >= 15u) {
            g_nes_exit_reason = 2u;
            n->nes_quit = 1;
            return;
        }
    }
    if (usb.ota_req) {
        g_nes_exit_reason = 1u;
        n->nes_quit = 1;
        return;
    }

    /* Update live keyboard snapshot for 44.1 kHz JAM Synth ISR */
    notes = fm1_in.notes;
    g_jam.live_notes = notes;

    /* MASTER pot volume (read every 4 frames = 15 Hz, fast & clean) */
    if ((g_nes_frames & 3u) == 0u) {
        int32_t pot = fm1_adc_read(FM1_ADC_MASTER);
        if (pot >= 0 && pot <= 1023)
            g_jam.master_gain = (uint16_t)pot;
    }

    /* Front-panel button edges */
    pressed = fm1_input_edges(&released);
    if (pressed & (1u << 8u)) { /* HOME: return to game menu */
        apu_looper_stop_play(n);
        g_nes_exit_reason = 0u;
        n->nes_quit = 1;
        return;
    }
    if (pressed & (1u << 13u)) { /* REC: 1st press = record BGM, 2nd press = freeze game & loop + JAM, 3rd = back to game! */
        if (g_looper.state == APU_LOOP_IDLE) {
            apu_looper_start_rec();
            g_nes_hud_dirty = 1u;
        } else if (g_looper.state == APU_LOOP_REC) {
            if (apu_looper_finish_rec_and_play(n)) {
                g_jam.jam_active = 1u;
            }
            g_nes_hud_dirty = 1u;
        } else {
            apu_looper_stop_play(n);
            g_jam.jam_active = 0u;
            g_nes_hud_dirty = 1u;
        }
    }
    if (pressed & (1u << 12u)) { /* PLAY: 1-button return to game if looping, else toggle JAM MODE! */
        if (g_looper.state == APU_LOOP_PLAY) {
            apu_looper_stop_play(n);
            g_jam.jam_active = 0u;
        } else {
            g_jam.jam_active ^= 1u;
        }
        g_nes_hud_dirty = 1u;
    }
    if (pressed & (1u << 2u)) { /* FX: cycle JAM timbre (SAME / FM / SAW / TRI) */
        g_jam.voice_mode = (uint8_t)((g_jam.voice_mode + 1u) % JAM_VOICE_COUNT);
        g_nes_hud_dirty = 1u;
    }
    if (pressed & (1u << 0u)) { /* OCT- */
        if (g_jam.octave > -2) { g_jam.octave--; g_nes_hud_dirty = 1u; }
    }
    if (pressed & (1u << 1u)) { /* OCT+ */
        if (g_jam.octave < 2) { g_jam.octave++; g_nes_hud_dirty = 1u; }
    }
    /* Per-channel BGM Mute toggles (ENV=P1, LFO=P2, ARP=TRI, SEQ=NOISE) */
    if (pressed & (1u << 4u))  { g_jam.mute_mask ^= 1u; g_nes_hud_dirty = 1u; }
    if (pressed & (1u << 5u))  { g_jam.mute_mask ^= 2u; g_nes_hud_dirty = 1u; }
    if (pressed & (1u << 10u)) { g_jam.mute_mask ^= 4u; g_nes_hud_dirty = 1u; }
    if (pressed & (1u << 11u)) { g_jam.mute_mask ^= 8u; g_nes_hud_dirty = 1u; }

    /* Left encoders SELECT (enc 0) & ALGORITHM (enc 1): Pitch-preserving Loop Tempo (40%..150%)! */
    s = fm1_enc_take(0) + fm1_enc_take(1);
    if (s != 0 && g_looper.state == APU_LOOP_PLAY) {
        apu_looper_adjust_speed(s * 5);
        g_nes_hud_dirty = 1u;
    }

    /* PRESETS encoder (enc 6) also switches JAM timbre */
    s = fm1_enc_take(6);
    if (s != 0) {
        int32_t vm = ((int32_t)g_jam.voice_mode + s) % (int32_t)JAM_VOICE_COUNT;
        if (vm < 0) vm += (int32_t)JAM_VOICE_COUNT;
        g_jam.voice_mode = (uint8_t)vm;
        g_nes_hud_dirty = 1u;
    }

    /* 4 Right Knobs (enc 2..5 = KNOB1..KNOB4): Cutoff / Crunch / Vibrato / Space Echo */
    if ((s = fm1_enc_take(2)) != 0) { g_jam.fx_cutoff = nes_clamp_u8((int32_t)g_jam.fx_cutoff + s * 4); g_nes_hud_dirty = 1u; }
    if ((s = fm1_enc_take(3)) != 0) { g_jam.fx_crush  = nes_clamp_u8((int32_t)g_jam.fx_crush  + s * 5); g_nes_hud_dirty = 1u; }
    if ((s = fm1_enc_take(4)) != 0) { g_jam.fx_vib    = nes_clamp_u8((int32_t)g_jam.fx_vib    + s * 5); g_nes_hud_dirty = 1u; }
    if ((s = fm1_enc_take(5)) != 0) { g_jam.fx_echo   = nes_clamp_u8((int32_t)g_jam.fx_echo   + s * 5); g_nes_hud_dirty = 1u; }

    /* Map piano keys to NES Joypad 1 ONLY when in GAME MODE (in JAM MODE keys play the synth!) */
    if (g_jam.jam_active) {
        n->nes_cpu.joypad.joypad = 0;
    } else {
        n->nes_cpu.joypad.L1 = (notes >> PAD_KEY_LEFT) & 1u;
        n->nes_cpu.joypad.D1 = (notes >> PAD_KEY_DOWN) & 1u;
        n->nes_cpu.joypad.U1 = (notes >> PAD_KEY_UP) & 1u;
        n->nes_cpu.joypad.R1 = (notes >> PAD_KEY_RIGHT) & 1u;
        n->nes_cpu.joypad.SE1 = (notes >> PAD_KEY_SELECT) & 1u;
        n->nes_cpu.joypad.ST1 = (notes >> PAD_KEY_START) & 1u;
        n->nes_cpu.joypad.B1 = (notes >> PAD_KEY_B) & 1u;
        n->nes_cpu.joypad.A1 = (notes >> PAD_KEY_A) & 1u;
    }

    if ((g_jam.jam_active || g_looper.state != APU_LOOP_IDLE) && g_nes_hud_dirty) {
        nes_draw_jam_hud();
        g_nes_hud_dirty = 0;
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
        if ((g_looper.rec_frame % 60u) == 0u)
            g_nes_hud_dirty = 1u; /* update elapsed seconds counter */
        if (g_looper.event_count >= APU_LOOP_MAX_EVENTS - 32u) {
            if (apu_looper_finish_rec_and_play(n))
                g_jam.jam_active = 1u;
            g_nes_hud_dirty = 1u;
        }
    }
    nes_service_controls(n);
    nes_pace_audio_frame(n);

    /* Freeze-Loop sub-loop: 6502 CPU & PPU stay frozen while APU loops BGM + JAM Synth runs live! */
    while (g_looper.state == APU_LOOP_PLAY && !n->nes_quit) {
        g_nes_frames++;
        apu_looper_step_play_frame(n);
        nes_service_controls(n);
        nes_pace_audio_frame(n);
    }
}

/* Validate and run an iNES 1.0 ROM directly from XIP Flash (zero ROM copy into RAM).
 * Returns exit reason: 0=HOME back to menu, 1=OTA requested, 2=Cart Sync requested, <0=unsupported ROM. */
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
    if (rom[6] & 0x04u) /* trainer not supported */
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

    if (mapper == 3u) {
        g_nes.nes_mapper.mapper_write = fm1_mapper_cnrom_write;
    } else if (mapper == 2u) {
        g_nes.nes_mapper.mapper_write = fm1_mapper_uxrom_write;
    } else {
        g_nes.nes_mapper.mapper_write = fm1_mapper_nrom_write;
    }

    /* Map PRG banks ($8000..$FFFF): UxROM fixes last 16 KiB at $C000..$FFFF */
    if (mapper == 2u && prg_cnt >= 2u) {
        g_nes.nes_cpu.prg_banks[0] = g_nes.nes_rom.prg_rom;
        g_nes.nes_cpu.prg_banks[1] = g_nes.nes_rom.prg_rom + 8192u;
        g_nes.nes_cpu.prg_banks[2] = g_nes.nes_rom.prg_rom + (prg_cnt - 1u) * 16384u;
        g_nes.nes_cpu.prg_banks[3] = g_nes.nes_rom.prg_rom + (prg_cnt - 1u) * 16384u + 8192u;
    } else {
        for (i = 0; i < 4u; i++)
            g_nes.nes_cpu.prg_banks[i] = g_nes.nes_rom.prg_rom + (i % (prg_cnt * 2u)) * 8192u;
    }

    /* Map CHR banks (8 x 1 KiB): ROM or 8 KiB writable CHR-RAM */
    for (i = 0; i < 8u; i++)
        g_nes.nes_ppu.pattern_table[i] = g_nes.nes_rom.chr_rom + i * 1024u;

    nes_cpu_init(&g_nes);
    nes_ppu_init(&g_nes);
    nes_apu_init(&g_nes);
    apu_looper_reset();

    /* Reset audio ring & start audio playback */
    g_jam.ring_r = g_jam.ring_w = 0;
    g_jam.bgm_led_melody = 0;
    g_jam.bgm_led_harm = 0;
    g_jam.audio_running = 1;
    g_nes_frames = 0;
    g_nes_hud_dirty = 1;
    g_nes_exit_reason = 0;

    fm1_lcd_fill_rect(0, 0, 240, 240, COL_BG);
    nes_run(&g_nes);

    apu_looper_reset();
    g_jam.audio_running = 0;
    g_jam.jam_active = 0;
    g_jam.bgm_led_melody = 0;
    g_jam.bgm_led_harm = 0;
    return (int)g_nes_exit_reason;
}
