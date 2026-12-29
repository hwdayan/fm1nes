/* SPDX-License-Identifier: MPL-2.0 */
/* Cute pastel-retro 240x240 boot menu & status UI for FM-1 NES Multi-Cart. */
#pragma once
#include <stdint.h>
#ifndef FM1_LCD_WIDTH
#include "fm1_lcd.h"
#endif
#include "font5x7.h"
#include "cart_pack.h"

/* RGB565 Pastel-Retro Console Palette (inspired by Famicom + Kawaii Web UI) */
enum {
    COL_BG       = 0x18E5, /* deep cozy navy-plum #181C28 */
    COL_CARD     = 0x2968, /* slate card #282C40 */
    COL_SEL_BG   = 0xFB4C, /* warm coral-pink highlight #FF6860 */
    COL_SEL_TXT  = 0x18E5, /* dark ink on highlight */
    COL_HEADER   = 0xE269, /* Famicom crimson-coral #E04C48 */
    COL_CREAM    = 0xFFBC, /* warm cream text #FFF7E0 */
    COL_MUTED    = 0x9CD5, /* soft lavender-grey #9C9CA8 */
    COL_MINT     = 0x67B3, /* mint green #60F498 */
    COL_GOLD     = 0xFEA8, /* coin gold #FFD440 */
    COL_SKY      = 0x5E5F, /* pastel sky #58C8FF */
    COL_RED      = 0xF948, /* alert red */
    COL_KEY_W    = 0xEF7D, /* piano white key */
    COL_KEY_B    = 0x39E9, /* piano black key */
    COL_KEY_ON   = 0xFEA8  /* lit key gold */
};

#define UI_VISIBLE_ROWS 5u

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

static void ui_draw_header(const ui_menu_state_t *ui, const fm1_cart_state_t *cart)
{
    fm1_lcd_fill_rect(0, 0, 240, 34, COL_HEADER);
    fm1_lcd_fill_rect(0, 34, 240, 2, COL_GOLD);
    ui_draw_text(10, 10, "FM-1 NES MULTI", COL_CREAM, COL_HEADER, 2);

    /* Status strip under header */
    fm1_lcd_fill_rect(0, 36, 240, 20, COL_BG);
    if (cart && cart->valid) {
        ui_draw_text(10, 42, "CART:", COL_MUTED, COL_BG, 1);
        ui_draw_u32(42, 42, cart->count, COL_MINT, COL_BG, 1);
        ui_draw_text(62, 42, "GAMES", COL_MUTED, COL_BG, 1);
    } else {
        ui_draw_text(10, 42, "CART: EMPTY (SYNC WEB)", COL_GOLD, COL_BG, 1);
    }

    /* USB-MIDI indicator dot + label */
    fm1_lcd_fill_rect(176, 41, 56, 11, COL_CARD);
    fm1_lcd_fill_rect(180, 44, 5, 5, ui->usb_ok ? COL_MINT : COL_RED);
    ui_draw_text(188, 43, ui->usb_ok ? "MIDI" : "WAIT", ui->usb_ok ? COL_MINT : COL_MUTED, COL_CARD, 1);
}

static void ui_draw_row(uint32_t row_idx, uint32_t item_idx, int is_sel, const fm1_cart_state_t *cart)
{
    uint32_t y = 60u + row_idx * 24u;
    uint16_t bg = is_sel ? COL_SEL_BG : COL_CARD;
    uint16_t fg = is_sel ? COL_SEL_TXT : COL_CREAM;
    uint16_t sub = is_sel ? COL_SEL_TXT : COL_SKY;
    char num[4];

    fm1_lcd_fill_rect(8, y, 224, 21, bg);
    if (is_sel)
        ui_draw_frame_rect(8, y, 224, 21, COL_CREAM);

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
        ui_draw_text(44, y + 7u, "BUILT-IN DEMO", fg, bg, 1);
        ui_draw_text(184, y + 7u, "READY", sub, bg, 1);
    }
}

static void ui_draw_mini_piano(uint32_t notes)
{
    /* 27 chromatic keys F3..G5 drawn as a cute mini keyboard bar at y=184..210 */
    static const uint8_t is_black[27] = {
        0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0,1,0,1,0, 0,1,0,1,0, 0,1,0
    };
    uint32_t i, x = 12u;
    fm1_lcd_fill_rect(8, 182, 224, 30, COL_CARD);
    for (i = 0; i < 27u; i++) {
        uint32_t on = (notes >> i) & 1u;
        uint16_t col = on ? COL_KEY_ON : (is_black[i] ? COL_KEY_B : COL_KEY_W);
        uint32_t h = is_black[i] ? 15u : 22u;
        fm1_lcd_fill_rect(x, 186u, 7u, h, col);
        x += 8u;
    }
}

static void ui_draw_footer(const ui_menu_state_t *ui)
{
    fm1_lcd_fill_rect(0, 216, 240, 24, COL_CARD);
    fm1_lcd_fill_rect(0, 216, 240, 2, COL_MINT);
    if (ui->jam_preview) {
        ui_draw_text(10, 224, "JAM LED TEST  PLAY:MENU", COL_GOLD, COL_CARD, 1);
    } else {
        ui_draw_text(8, 224, "SEL:MOVE  PLAY:GO  FX:JAM", COL_CREAM, COL_CARD, 1);
    }
}

static void ui_draw_full_menu(const ui_menu_state_t *ui, const fm1_cart_state_t *cart)
{
    uint32_t total = ui_total_items(cart);
    uint32_t r;
    fm1_lcd_fill_rect(0, 0, 240, 240, COL_BG);
    ui_draw_header(ui, cart);
    for (r = 0; r < UI_VISIBLE_ROWS; r++) {
        uint32_t idx = (uint32_t)ui->scroll + r;
        if (idx < total)
            ui_draw_row(r, idx, idx == ui->selected, cart);
        else
            fm1_lcd_fill_rect(8, 60u + r * 24u, 224, 21, COL_BG);
    }
    ui_draw_mini_piano(ui->last_notes);
    ui_draw_footer(ui);
}

static void ui_draw_progress(const char *title, const char *subtitle, uint32_t pct, uint16_t bar_col)
{
    uint32_t w;
    if (pct > 100u) pct = 100u;
    w = (pct * 196u) / 100u;
    fm1_lcd_fill_rect(16, 78, 208, 86, COL_CARD);
    ui_draw_frame_rect(16, 78, 208, 86, bar_col);
    ui_draw_text(26, 90, title, COL_CREAM, COL_CARD, 2);
    ui_draw_text(26, 114, subtitle, COL_MUTED, COL_CARD, 1);
    fm1_lcd_fill_rect(22, 134, 196, 14, COL_BG);
    if (w)
        fm1_lcd_fill_rect(22, 134, w, 14, bar_col);
}
