/* SPDX-License-Identifier: MPL-2.0 */
/* Zero-Flicker 5-Nintendo-Theme Trilingual 240x240 UI for FM-1 NES Multi v3.0:
 *   - Boot Game Selector Menu (zero-flicker 2-row diff & per-key mini-piano diff)
 *   - Full-Screen JAM STUDIO v3.0 (exact 2x2 田-grid matching ENV/LFO/ARP/SEQ, 35-150% tempo,
 *     per-voice K1 Wave / K2 8b-16b-Float / K3 Top-Note LEDs / K4 Space, SEL resume prompt!)
 *   - GLO Global Settings Overlay (5 Nintendo Themes / 3 Languages / SFX LED / Key LED / Jam Mix)
 */
#pragma once
#include <stdint.h>
#ifndef FM1_LCD_WIDTH
#include "fm1_lcd.h"
#endif
#include "ui_theme.h"
#include "font5x7.h"
#include "cart_pack.h"
#include "synth_jam.h"

#define COL_BG      (ui_th()->bg)
#define COL_CARD    (ui_th()->card)
#define COL_CARD2   (ui_th()->card2)
#define COL_HEADER  (ui_th()->header)
#define COL_ACCENT  (ui_th()->accent)
#define COL_SEL_BG  (ui_th()->sel_bg)
#define COL_SEL_TXT (ui_th()->sel_txt)
#define COL_CREAM   (ui_th()->text)
#define COL_MUTED   (ui_th()->muted)
#define COL_GOLD    (ui_th()->hi2)
#define COL_SKY     (ui_th()->hi3)
#define COL_MINT    (ui_th()->hi4)
#define COL_RED     ((uint16_t)0xF948u)

#define UI_VISIBLE_ROWS 5u
#define UI_GLO_ROWS     5u

typedef struct {
    uint8_t  selected;
    uint8_t  scroll;
    uint8_t  usb_ok;
    uint8_t  jam_preview;
    uint32_t last_notes;
    uint16_t batt_adc;
} ui_menu_state_t;

static uint32_t ui_total_items(const fm1_cart_state_t *cart)
{
    return (cart && cart->valid && cart->count > 0u) ? (uint32_t)cart->count : 1u;
}

static void ui_fmt_pct(char *buf, uint32_t val)
{
    uint32_t n = 0;
    if (val >= 100u) buf[n++] = (char)('0' + (val / 100u) % 10u);
    if (val >= 10u)  buf[n++] = (char)('0' + (val / 10u) % 10u);
    buf[n++] = (char)('0' + (val % 10u));
    buf[n++] = '%';
    buf[n] = '\0';
}

static void ui_fmt_u32(char *buf, uint32_t val)
{
    uint32_t n = 0;
    if (val >= 100u) buf[n++] = (char)('0' + (val / 100u) % 10u);
    if (val >= 10u)  buf[n++] = (char)('0' + (val / 10u) % 10u);
    buf[n++] = (char)('0' + (val % 10u));
    buf[n] = '\0';
}

/* =========================================================================
 * 1. BOOT GAME SELECTOR MENU (ZERO-FLICKER PARTIAL REDRAW)
 * ========================================================================= */
static void ui_draw_header(const ui_menu_state_t *ui, const fm1_cart_state_t *cart)
{
    const fm1_theme_t *th = ui_th();
    fm1_lcd_fill_rect(0, 0, 240, 32, th->header);
    fm1_lcd_fill_rect(0, 32, 240, 2, th->accent);
    ui_draw_utf8(10, 10, ui_s(STR_TITLE), 0xFFFFu, th->header);

    fm1_lcd_fill_rect(0, 34, 240, 22, th->bg);
    if (cart && cart->valid) {
        ui_draw_utf8(10, 39, ui_s(STR_CART), th->muted, th->bg);
        ui_draw_text(44, 42, ":", th->muted, th->bg, 1);
        ui_draw_u32(52, 42, cart->count, th->hi4, th->bg, 1);
    } else {
        ui_draw_utf8(10, 39, ui_s(STR_EMPTY), th->hi2, th->bg);
    }

    fm1_lcd_fill_rect(176, 39, 56, 13, th->card);
    ui_draw_frame_rect(176, 39, 56, 13, th->accent_dk);
    fm1_lcd_fill_rect(181, 43, 5, 5, ui->usb_ok ? th->hi4 : COL_RED);
    ui_draw_text(190, 42, ui->usb_ok ? "MIDI" : "WAIT", ui->usb_ok ? th->hi4 : th->muted, th->card, 1);
}

static void ui_draw_row(uint32_t row_idx, uint32_t item_idx, int is_sel, const fm1_cart_state_t *cart)
{
    const fm1_theme_t *th = ui_th();
    uint32_t y = 58u + row_idx * 24u;
    uint16_t bg  = is_sel ? th->sel_bg : th->card;
    uint16_t fg  = is_sel ? th->sel_txt : th->text;
    uint16_t sub = is_sel ? th->sel_txt : th->hi3;
    char num[4];

    fm1_lcd_fill_rect(8, y, 224, 21, bg);
    ui_draw_frame_rect(8, y, 224, 21, is_sel ? th->accent : th->accent_dk);

    num[0] = (char)('0' + ((item_idx + 1u) / 10u));
    num[1] = (char)('0' + ((item_idx + 1u) % 10u));
    num[2] = '.';
    num[3] = '\0';
    ui_draw_text(14, y + 7u, is_sel ? ">" : " ", fg, bg, 1);
    ui_draw_text(22, y + 7u, num, sub, bg, 1);

    if (cart && cart->valid && item_idx < cart->count) {
        const fm1_cart_entry_t *e = &cart->hdr.entries[item_idx];
        char name[19];
        uint32_t i;
        for (i = 0; i < 18u && e->title[i]; i++)
            name[i] = e->title[i];
        name[i] = '\0';
        ui_draw_text(44, y + 7u, name, fg, bg, 1);
        ui_draw_u32(194, y + 7u, (e->size + 1023u) / 1024u, sub, bg, 1);
        ui_draw_text(216, y + 7u, "K", sub, bg, 1);
    } else {
        ui_draw_utf8(44, y + 4u, ui_s(STR_DEMO), fg, bg);
        ui_draw_text(184, y + 7u, "READY", sub, bg, 1);
    }
}

static void ui_menu_move_sel(uint8_t old_sel, uint8_t old_scroll,
                             const ui_menu_state_t *ui, const fm1_cart_state_t *cart)
{
    uint32_t total = ui_total_items(cart);
    if (ui->scroll != old_scroll) {
        uint32_t r;
        for (r = 0; r < UI_VISIBLE_ROWS; r++) {
            uint32_t idx = (uint32_t)ui->scroll + r;
            if (idx < total)
                ui_draw_row(r, idx, idx == ui->selected, cart);
            else
                fm1_lcd_fill_rect(8, 58u + r * 24u, 224, 21, ui_th()->bg);
        }
    } else if (ui->selected != old_sel) {
        if (old_sel >= ui->scroll && old_sel < ui->scroll + UI_VISIBLE_ROWS)
            ui_draw_row((uint32_t)(old_sel - ui->scroll), old_sel, 0, cart);
        if (ui->selected >= ui->scroll && ui->selected < ui->scroll + UI_VISIBLE_ROWS)
            ui_draw_row((uint32_t)(ui->selected - ui->scroll), ui->selected, 1, cart);
    }
}

static void ui_draw_mini_piano_key(uint32_t i, int on)
{
    static const uint8_t is_black[27] = {
        0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0
    };
    const fm1_theme_t *th = ui_th();
    uint32_t x = 12u + i * 8u;
    uint16_t col = on ? th->hi2 : (is_black[i] ? th->key_b : th->key_w);
    uint32_t h = is_black[i] ? 15u : 22u;
    fm1_lcd_fill_rect(x, 186u, 7u, h, col);
}

static void ui_draw_mini_piano(uint32_t notes)
{
    const fm1_theme_t *th = ui_th();
    uint32_t i;
    fm1_lcd_fill_rect(8, 182, 224, 30, th->card);
    ui_draw_frame_rect(8, 182, 224, 30, th->accent_dk);
    for (i = 0; i < 27u; i++)
        ui_draw_mini_piano_key(i, (int)((notes >> i) & 1u));
}

static void ui_draw_mini_piano_diff(uint32_t old_notes, uint32_t new_notes)
{
    uint32_t diff = old_notes ^ new_notes;
    uint32_t i;
    if (!diff) return;
    for (i = 0; i < 27u; i++) {
        if (diff & (1u << i))
            ui_draw_mini_piano_key(i, (int)((new_notes >> i) & 1u));
    }
}

static void ui_draw_footer(const ui_menu_state_t *ui)
{
    const fm1_theme_t *th = ui_th();
    fm1_lcd_fill_rect(0, 216, 240, 24, th->card);
    fm1_lcd_fill_rect(0, 216, 240, 2, th->accent);
    if (ui->jam_preview) {
        ui_draw_text(10, 224, "SYNTH TEST   FX:OFF", th->hi2, th->card, 1);
    } else {
        ui_draw_text(8, 224, "SEL:MOVE PLAY:GO GLO:SET", th->text, th->card, 1);
    }
}

static void ui_draw_full_menu(const ui_menu_state_t *ui, const fm1_cart_state_t *cart)
{
    uint32_t total = ui_total_items(cart);
    uint32_t r;
    fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
    ui_draw_header(ui, cart);
    for (r = 0; r < UI_VISIBLE_ROWS; r++) {
        uint32_t idx = (uint32_t)ui->scroll + r;
        if (idx < total)
            ui_draw_row(r, idx, idx == ui->selected, cart);
        else
            fm1_lcd_fill_rect(8, 58u + r * 24u, 224, 21, ui_th()->bg);
    }
    ui_draw_mini_piano(ui->last_notes);
    ui_draw_footer(ui);
}

/* =========================================================================
 * 2. FULL-SCREEN VISUAL JAM STUDIO v3.0 (2x2 田-GRID + PER-VOICE K1..K4)
 * ========================================================================= */
static uint16_t ui_jam_target_col(uint8_t tgt)
{
    const fm1_theme_t *th = ui_th();
    if (tgt == FX_TGT_LEAD) return th->hi1;
    if (tgt == FX_TGT_HARM) return th->hi2;
    if (tgt == FX_TGT_BASS) return th->hi3;
    if (tgt == FX_TGT_DRUM) return th->hi4;
    if (tgt == FX_TGT_JAM)  return th->hi1;
    return th->accent;
}

static void ui_jam_draw_header(int is_loop)
{
    const fm1_theme_t *th = ui_th();
    uint16_t badge_bg = is_loop ? th->hi4 : th->hi2;
    uint16_t badge_fg = th->sel_txt;
    uint16_t fx_bg    = g_jam.fx_bypass ? th->card2 : th->hi4;
    uint16_t fx_fg    = g_jam.fx_bypass ? th->muted : th->sel_txt;

    fm1_lcd_fill_rect(0, 0, 240, 24, th->header);
    fm1_lcd_fill_rect(0, 24, 240, 2, th->accent);
    ui_draw_utf8(7, 6, ui_s(STR_JAM_TITLE), 0xFFFFu, th->header);

    /* FX ON / RAW pill */
    fm1_lcd_fill_rect(116, 4, 42, 16, fx_bg);
    ui_draw_frame_rect(116, 4, 42, 16, th->accent);
    ui_draw_text(g_jam.fx_bypass ? 128 : 122, 9, g_jam.fx_bypass ? "RAW" : "FX ON", fx_fg, fx_bg, 1);

    /* LOOP ON / PAUSED pill */
    fm1_lcd_fill_rect(163, 4, 71, 16, badge_bg);
    ui_draw_utf8_center(163, 71, 6, ui_s(is_loop ? STR_LOOP_ON : STR_PAUSED), badge_fg, badge_bg);
}

static void ui_jam_draw_tempo(uint32_t speed_pct, int is_loop)
{
    const fm1_theme_t *th = ui_th();
    uint32_t pct = (speed_pct <= 35u) ? 0u : ((speed_pct >= 150u) ? 100u : ((speed_pct - 35u) * 100u) / 115u);
    char sbuf[8];

    fm1_lcd_fill_rect(6, 29, 86, 69, th->card);
    ui_draw_frame_rect(6, 29, 86, 69, th->accent_dk);

    fm1_lcd_fill_rect(10, 33, 22, 11, th->accent);
    ui_draw_text(12, 35, "SEL", th->sel_txt, th->accent, 1);
    ui_draw_utf8(36, 32, ui_s(STR_TEMPO), th->text, th->card);

    ui_draw_knob32(10, 54, pct, th->card, th->card2, th->accent_dk, is_loop ? th->hi4 : th->muted, th->text);

    if (is_loop) {
        ui_fmt_pct(sbuf, speed_pct);
        ui_draw_text(46, 61, sbuf, th->text, th->card, 1);
        ui_draw_text(46, 76, "35-150", th->muted, th->card, 1);
    } else {
        ui_draw_text(48, 61, "---", th->muted, th->card, 1);
        ui_draw_text(46, 76, "35-150", th->muted, th->card, 1);
    }
}

/* Exact 2x2 田字 Four Voices matching physical ENV / LFO / ARP / SEQ buttons! */
static void ui_jam_draw_channel(uint32_t ch)
{
    static const char *const CAPS[4] = { "ENV", "LFO", "ARP", "SEQ" };
    static const uint8_t STRS[4] = { STR_CH_LEAD, STR_CH_HARM, STR_CH_BASS, STR_CH_DRUM };
    const fm1_theme_t *th = ui_th();
    uint16_t ch_cols[4];
    uint32_t c = ch & 3u;
    uint32_t col = c & 1u, row = c >> 1;
    uint32_t x = 96u + col * 70u;
    uint32_t y = 29u + row * 36u;
    int muted = (g_jam.mute_mask >> c) & 1u;
    int is_alg = (g_jam.fx_target == (uint8_t)(c + 1u));
    uint16_t col_hi, bg;

    ch_cols[0] = th->hi1; ch_cols[1] = th->hi2; ch_cols[2] = th->hi3; ch_cols[3] = th->hi4;
    col_hi = muted ? th->muted : ch_cols[c];
    bg = muted ? th->bg : th->card;

    fm1_lcd_fill_rect(x, y, 68, 33, bg);
    ui_draw_frame_rect(x, y, 68, 33, is_alg ? th->accent : (muted ? th->accent_dk : col_hi));
    if (is_alg)
        ui_draw_frame_rect(x + 1u, y + 1u, 66, 31, th->accent);

    /* Keycap badge */
    fm1_lcd_fill_rect(x + 4u, y + 4u, 22, 10, muted ? th->card2 : col_hi);
    ui_draw_text(x + 6u, y + 6u, CAPS[c], muted ? th->muted : th->sel_txt, muted ? th->card2 : col_hi, 1);

    /* ALG-selected indicator dot in top-right */
    if (is_alg)
        fm1_lcd_fill_rect(x + 58u, y + 6u, 5, 5, th->accent);

    /* Channel label (or MUTED) */
    ui_draw_utf8_center(x + 2u, 64u, y + 17u, ui_s(muted ? STR_MUTED : STRS[c]), muted ? th->muted : th->text, bg);
}

static void ui_jam_draw_target_bar(void)
{
    const fm1_theme_t *th = ui_th();
    uint8_t lang = g_cfg.lang % LANG_COUNT;
    uint8_t tgt  = g_jam.fx_target % FX_TGT_COUNT;
    uint16_t tcol = ui_jam_target_col(tgt);
    char oct_s[6];

    fm1_lcd_fill_rect(6, 102, 228, 19, th->card);
    ui_draw_frame_rect(6, 102, 228, 19, tcol);

    fm1_lcd_fill_rect(9, 105, 22, 13, tcol);
    ui_draw_text(11, 108, "ALG", th->sel_txt, tcol, 1);
    ui_draw_utf8(35, 105, FX_TGT_NAMES[tgt][lang], tcol, th->card);

    oct_s[0] = 'O'; oct_s[1] = 'C'; oct_s[2] = 'T';
    oct_s[3] = (g_jam.octave >= 0) ? '+' : '-';
    oct_s[4] = (char)('0' + (g_jam.octave >= 0 ? g_jam.octave : -g_jam.octave));
    oct_s[5] = '\0';
    ui_draw_text(106, 108, oct_s, th->muted, th->card, 1);

    /* EDIT page pill on right */
    {
        uint16_t pbg = g_jam.knob_page ? th->hi1 : th->card2;
        uint16_t pfg = g_jam.knob_page ? th->sel_txt : th->text;
        fm1_lcd_fill_rect(146, 104, 85, 15, pbg);
        ui_draw_frame_rect(146, 104, 85, 15, th->accent);
        ui_draw_utf8_center(146, 85, 105, ui_s(g_jam.knob_page ? STR_P1_TAG : STR_P0_TAG), pfg, pbg);
    }
}

static void ui_jam_draw_knob(uint32_t k)
{
    static const char *const KN[4] = { "K1", "K2", "K3", "K4" };
    const fm1_theme_t *th = ui_th();
    uint8_t lang = g_cfg.lang % LANG_COUNT;
    uint8_t tgt  = g_jam.fx_target % FX_TGT_COUNT;
    uint32_t idx = k & 3u;
    uint32_t col_x = 10u + idx * 56u;
    uint8_t val = g_jam.knob_page ? g_jam.p1[tgt][idx] : g_jam.p0[tgt][idx];
    uint16_t arc = g_jam.knob_page ? th->hi1 : (g_jam.fx_bypass ? th->muted : ui_jam_target_col(tgt));
    const char *lbl;
    const char *vstr;
    char vbuf[12];

    if (g_jam.knob_page) {
        lbl = P1_KNOB_LABELS[idx][lang];
        ui_fmt_u32(vbuf, val);
        vstr = vbuf;
    } else {
        if (tgt == FX_TGT_JAM)       lbl = P0_JAM_LABELS[idx][lang];
        else if (tgt == FX_TGT_DRUM) lbl = P0_DRUM_LABELS[idx][lang];
        else                         lbl = P0_KNOB_LABELS[idx][lang];

        if (idx == 0u) {
            uint8_t w = jam_pct_to_wave(val, tgt == FX_TGT_DRUM);
            vstr = (tgt == FX_TGT_DRUM) ? DWAVE_NAMES[w][lang] : WAVE_NAMES[w][lang];
        } else if (idx == 1u) {
            vstr = BIT_NAMES[jam_pct_to_bit(val)];
        } else if (idx == 2u) {
            if (tgt == FX_TGT_JAM || tgt == FX_TGT_DRUM) {
                ui_fmt_pct(vbuf, val);
                vstr = vbuf;
            } else {
                vstr = LED_CAP_NAMES[jam_pct_to_led_cap(val) - 1u][lang];
            }
        } else {
            ui_fmt_pct(vbuf, val);
            vstr = vbuf;
        }
    }

    fm1_lcd_fill_rect(col_x, 128, 52, 78, th->card);
    /* Top label: K1 + short param name */
    ui_draw_text(col_x + 1u, 131, KN[idx], th->muted, th->card, 1);
    ui_draw_utf8(col_x + 16u, 128, lbl, th->text, th->card);

    /* 32x32 rotary knob */
    ui_draw_knob32(col_x + 10u, 145, val, th->card, th->card2, th->accent_dk, arc, th->text);

    /* Crisp value pill at bottom */
    fm1_lcd_fill_rect(col_x + 1u, 182, 50, 19, th->card2);
    ui_draw_utf8_center(col_x + 1u, 50u, 185u, vstr,
                        (g_jam.fx_bypass && !g_jam.knob_page) ? th->muted : th->text, th->card2);
}

static void ui_jam_draw_all_knobs(void)
{
    const fm1_theme_t *th = ui_th();
    uint32_t k;
    fm1_lcd_fill_rect(6, 125, 228, 84, th->card);
    ui_draw_frame_rect(6, 125, 228, 84, g_jam.knob_page ? th->hi1 : (g_jam.fx_bypass ? th->muted : th->accent));
    for (k = 0; k < 4u; k++)
        ui_jam_draw_knob(k);
}

static void ui_jam_draw_footer(int is_loop, int can_resume)
{
    const fm1_theme_t *th = ui_th();
    fm1_lcd_fill_rect(0, 213, 240, 2, th->accent);
    fm1_lcd_fill_rect(0, 215, 240, 25, th->card);

    /* Left pill: PLAY:STOP (when looping) or PLAY:GAME (when paused) */
    {
        uint16_t pbg = is_loop ? th->hi2 : th->hi4;
        fm1_lcd_fill_rect(6, 219, 74, 17, pbg);
        ui_draw_utf8_center(6, 74, 221, ui_s(is_loop ? STR_BOT_PAUSE : STR_BOT_GAME), th->sel_txt, pbg);
    }

    /* Middle pill: [SEL:繼續] highlighted when paused with a saved loop, else [REC:錄/清] */
    if (!is_loop && can_resume) {
        fm1_lcd_fill_rect(84, 219, 70, 17, th->accent);
        ui_draw_utf8_center(84, 70, 221, ui_s(STR_BOT_RESUME), th->sel_txt, th->accent);
    } else {
        fm1_lcd_fill_rect(84, 219, 70, 17, th->hi1);
        ui_draw_utf8_center(84, 70, 221, ui_s(STR_REC_LOOP), 0xFFFFu, th->hi1);
    }

    fm1_lcd_fill_rect(158, 219, 36, 17, th->card2);
    ui_draw_text(170, 224, "FX", th->text, th->card2, 1);

    fm1_lcd_fill_rect(198, 219, 36, 17, th->accent);
    ui_draw_text(207, 224, "GLO", th->sel_txt, th->accent, 1);
}

static void ui_jam_draw_full(int is_loop, int can_resume, uint32_t speed_pct)
{
    uint32_t ch;
    fm1_lcd_fill_rect(0, 0, 240, 240, ui_th()->bg);
    ui_jam_draw_header(is_loop);
    ui_jam_draw_tempo(speed_pct, is_loop);
    for (ch = 0; ch < 4u; ch++)
        ui_jam_draw_channel(ch);
    ui_jam_draw_target_bar();
    ui_jam_draw_all_knobs();
    ui_jam_draw_footer(is_loop, can_resume);
}

/* =========================================================================
 * 3. GLO GLOBAL SETTINGS OVERLAY (5 NINTENDO THEMES / LANG / LEDS / MIX)
 * ========================================================================= */
static void ui_glo_draw_row(uint32_t row, int is_sel)
{
    static const uint8_t LABELS[UI_GLO_ROWS] = {
        STR_GLO_THEME, STR_GLO_LANG, STR_GLO_SFX, STR_GLO_PLED, STR_GLO_JVOL
    };
    const fm1_theme_t *th = ui_th();
    uint8_t lang = g_cfg.lang % LANG_COUNT;
    uint32_t y = 40u + row * 33u;
    uint16_t bg = is_sel ? th->sel_bg : th->card;
    uint16_t fg = is_sel ? th->sel_txt : th->text;
    uint16_t vcol = is_sel ? th->sel_txt : th->hi2;
    char vbuf[16];
    const char *vstr = vbuf;

    fm1_lcd_fill_rect(8, y, 224, 28, bg);
    ui_draw_frame_rect(8, y, 224, 28, is_sel ? th->accent : th->accent_dk);

    ui_draw_text(14, y + 10u, is_sel ? ">" : " ", fg, bg, 1);
    ui_draw_utf8(24, y + 8u, ui_s(LABELS[row]), fg, bg);

    if (row == 0u) {
        vstr = THEME_NAMES[g_cfg.theme % THEME_COUNT][lang];
    } else if (row == 1u) {
        vstr = LANG_NAMES[lang];
    } else if (row == 2u) {
        vstr = ui_s(g_cfg.sfx_led ? STR_DIM : STR_OFF);
    } else if (row == 3u) {
        vstr = ui_s(g_cfg.player_led ? STR_ON : STR_OFF);
    } else {
        ui_fmt_pct(vbuf, g_cfg.jam_vol);
        vstr = vbuf;
    }
    ui_draw_utf8_center(130u, 96u, y + 8u, vstr, vcol, bg);
}

static void ui_glo_draw_full(uint32_t sel)
{
    const fm1_theme_t *th = ui_th();
    uint32_t r;
    fm1_lcd_fill_rect(0, 0, 240, 240, th->bg);
    fm1_lcd_fill_rect(0, 0, 240, 30, th->header);
    fm1_lcd_fill_rect(0, 30, 240, 2, th->accent);
    ui_draw_utf8(10, 9, ui_s(STR_GLO_TITLE), 0xFFFFu, th->header);

    for (r = 0; r < UI_GLO_ROWS; r++)
        ui_glo_draw_row(r, r == sel);

    fm1_lcd_fill_rect(0, 212, 240, 2, th->accent);
    fm1_lcd_fill_rect(0, 214, 240, 26, th->card);
    ui_draw_text(8, 223, "SEL:MOVE  PLAY:CHG  GLO:OK", th->text, th->card, 1);
}

/* =========================================================================
 * 4. MODAL PROGRESS CARD (OTA / SYNC / ERROR)
 * ========================================================================= */
static void ui_draw_progress(const char *title, const char *subtitle, uint32_t pct, uint16_t bar_col)
{
    const fm1_theme_t *th = ui_th();
    uint32_t w;
    if (pct > 100u) pct = 100u;
    w = (pct * 196u) / 100u;
    fm1_lcd_fill_rect(16, 78, 208, 86, th->card);
    ui_draw_frame_rect(16, 78, 208, 86, bar_col);
    ui_draw_text(26, 90, title, th->text, th->card, 2);
    ui_draw_text(26, 114, subtitle, th->muted, th->card, 1);
    fm1_lcd_fill_rect(22, 134, 196, 14, th->bg);
    if (w)
        fm1_lcd_fill_rect(22, 134, w, 14, bar_col);
}
