/* SPDX-License-Identifier: MPL-2.0 */
/* FM-1 NES Multi-Cartridge & FAMICOM JAM STUDIO v2.0 Firmware.
 *
 * Built on felucca-bsp (MPL-2.0) + PeakRacing/nes (Apache-2.0).
 * Zero JieLi RTOS, zero proprietary SDK .a libraries.
 *
 * Flash safety policy:
 *   - Never touches 0x00000..0x03FFF (m-bootloader) or 0xFF000..0xFFFFF (key_mac).
 *   - App code runs in standard slot 0x04000..0x92FFF (100% compatible with V15 / thefirmwarehub).
 *   - Persistent Multi-Game Cartridge Pack lives in 0x97000..0xDFFFF (292 KiB plain XIP).
 *   - Standard M-UPGRADE / WebMIDI OTA staging lives in 0xE0000..0xE4FFF.
 */
#include <stdint.h>

#define FELUCCA_CDC              0
#define FELUCCA_OTA              1
#define SXQ                      128u
#define FELUCCA_ID               "FM-1_7500010"
#define FELUCCA_USB_MANUFACTURER "FM-1 NES"
#define FELUCCA_USB_PRODUCT      "FM-1 NES Multi"
#define RING_PUBLISH()           __asm__ volatile("" ::: "memory")

/* Only allow runtime flash writes in Cartridge Store (292 KiB) and OTA Staging (20 KiB). */
#define FM1_FLASH_WRITE_REGIONS(X) \
    X(0x00097000u, 0x000E0000u)    \
    X(0x000E0000u, 0x000E5000u)

static uint32_t flash_jedec;
#define OTA_FLASH_ID() (flash_jedec)

#include "fm1_time.h"
#include "fm1_sys.h"
#include "fm1_irq.h"
#include "fm1_guard.h"
#include "fm1_timer.h"
#include "fm1_input.h"
#include "fm1_adc.h"
#include "fm1_lcd.h"
#include "fm1_audio.h"
#include "fm1_flash.h"
#include "fm1_clock.h"
#include "libc.c"
#include "usb.c"
#include "ota.c"

#include "cart_pack.h"
_Static_assert(FM1_CART_XIP_BASE == FM1_XIP(FM1_CART_FLASH_BASE), "Cart XIP base must match FM1_XIP(0x97000)");
#include "synth_jam.h"
#include "ui_menu.h"
#include "demo_rom.h"
#include "nes_apu_jam.h"

extern uint32_t _data_start[], _data_end[], _data_load[], _bss_start[], _bss_end[];
extern uint32_t _rt_start[], _rt_end[], _rt_load[];
extern void isr_timer5(void);
extern void isr_alnk0(void);

/* Physical FM-1 front-panel button IDs (0..13) */
enum {
    BTN_OCT_DN = 0, BTN_OCT_UP = 1,
    BTN_FX     = 2, BTN_SEL    = 3, BTN_ENV = 4, BTN_LFO = 5, BTN_EDIT = 6, BTN_GLO = 7,
    BTN_HOME   = 8, BTN_SAVE   = 9, BTN_ARP = 10, BTN_SEQ = 11, BTN_PLAY = 12, BTN_REC = 13
};

static volatile uint32_t g_ms;
static uint8_t g_flash_ok;
static uint8_t g_audio_ok;
static uint32_t g_boots_ok;
static fm1_cart_state_t g_cart;
static ui_menu_state_t g_ui;

/* 44.1 kHz double-buffered stereo Q23 DMA buffer: 256 stereo frames = 512 words per half (~5.8 ms) */
#define AUDIO_HALF_FRAMES 256u
#define AUDIO_HALF_WORDS  (AUDIO_HALF_FRAMES * 2u)
static int32_t g_audio_dma[AUDIO_HALF_WORDS * 2u] __attribute__((aligned(4)));

/* Two-boot crash guard in .noinit */
static volatile struct {
    uint32_t magic;
    uint32_t pending;
    uint32_t failed;
} g_guard __attribute__((section(".noinit")));

void fm1_alnk0_irq(void)
{
    uint8_t p = fm1_audio_pending();
    fm1_audio_ack_aux(p);
    if (p & FM1_AUDIO_HALF) {
        uint32_t half = fm1_audio_free_half();
        jam_render_audio_block(&g_audio_dma[half * AUDIO_HALF_WORDS], AUDIO_HALF_FRAMES);
        fm1_audio_ack_half();
    }
}

void fm1_timer5_irq(void)
{
    static uint32_t sub, last, acc;
    uint32_t t = fm1_ticks();
    fm1_timer5_ack();
    fm1_input_tick();
    acc += t - last;
    last = t;
    while (acc >= 1000u * FM1_TICKS_PER_US) {
        acc -= 1000u * FM1_TICKS_PER_US;
        g_ms++;
    }
    if (++sub == 5u) {
        sub = 0;
        usb_poll();
    }
}

static void audio_pause_for_flash(void)
{
    g_jam.audio_running = 0;
    if (g_audio_ok) {
        fm1_irq_off();
        fm1_audio_stop();
        fm1_irq_on();
    }
}

static void audio_resume_after_flash(void)
{
    if (g_audio_ok) {
        int rc;
        fm1_irq_off();
        rc = fm1_audio_init_checked(g_audio_dma, AUDIO_HALF_WORDS * 2u, AUDIO_HALF_WORDS,
                                    FM1_AUDIO_RATE, isr_alnk0, 5);
        fm1_irq_on();
        g_audio_ok = (rc == FM1_AUDIO_OK);
    }
}

/* O(1) precomputed 41-key hardware LED lookup table (eliminates 2,296 loop iterations per frame!) */
static uint8_t g_led_col[41];
static uint8_t g_led_bit[41];

static void fm1_led_lut_init(void)
{
    uint32_t i, p, r;
    for (i = 0; i < 41u; i++) { g_led_col[i] = 0xFFu; g_led_bit[i] = 0u; }
    for (p = 0; p < FM1_NCOL; p++) {
        for (r = 1u; r < 5u; r++) {
            int8_t id = FM1_KEYMAP[r][p];
            if (id >= 0 && id < 41) {
                g_led_col[(uint32_t)id] = (uint8_t)p;
                g_led_bit[(uint32_t)id] = (uint8_t)(1u << r);
            }
        }
    }
}

static void fm1_set_key_led_levels(uint32_t id, int full, int mid, int dim)
{
    if (id >= 41u) return;
    uint8_t p = g_led_col[id];
    uint8_t bit = g_led_bit[id];
    if (p >= FM1_NCOL) return;
    if (full) fm1_led[p] |= bit;     else fm1_led[p] &= (uint8_t)~bit;
    if (mid)  fm1_led_mid[p] |= bit; else fm1_led_mid[p] &= (uint8_t)~bit;
    if (dim)  fm1_led_dim[p] |= bit; else fm1_led_dim[p] &= (uint8_t)~bit;
}

/* ---- Standard WebMIDI OTA hooks ---- */
static uint32_t ota_now_ms(void) { return g_ms; }
static void ota_idle(void) { fm1_wdt_feed(); }
static int ota_in_area(uint32_t off, uint32_t n) { return FL_IN(off, n, OTA_AREA, OTA_AREA + OTA_AREA_LEN); }

static int ota_erase(uint32_t off)
{
    uint32_t took;
    if (!ota_in_area(off, 0x1000u) || (off & 0xFFFu))
        return -8;
    return fl_erase4k(off, &took);
}

static int ota_prog(uint32_t off, const void *p, uint32_t n)
{
    if (!ota_in_area(off, n))
        return -8;
    return fl_write(off, p, n);
}

static int ota_fread(uint32_t off, void *p, uint32_t n)
{
    return fl_read(off, p, n);
}

static void ota_show(uint32_t step, int32_t code)
{
    static const char *const NAMES[] = {
        "STARTING...", "READING PKG...", "VERIFY BOOT...", "STAGING LOADER...", "CONFIRMING...", "RESTARTING!"
    };
    if (step < 9u) {
        uint32_t pct = (step >= 5u) ? 100u : (step * 20u);
        ui_draw_progress("OTA UPDATE", NAMES[step < 6u ? step : 0u], pct, COL_SKY);
    } else if (code == 1) {
        ui_draw_progress("OTA UPDATE", "DRY RUN OK", 100u, COL_MINT);
        fm1_delay_ms(1200);
    } else {
        ui_draw_progress("OTA FAILED", "SAFE - RETRY", 100u, COL_RED);
        fm1_delay_ms(1500);
    }
}

static void ota_commit(const uint8_t *parm)
{
    g_guard.pending = 0;
    g_guard.failed = 0;
    usb_detach();
    fm1_delay_ms(30);
    fm1_clock_restore();
    fm1_enter_update(parm);
}

static void fm1_fault(const fm1_crash_t *c)
{
    (void)c;
    fm1_lcd_fill_rect(0, 0, 240, 240, COL_RED);
    fm1_delay_ms(1200);
    fm1_reboot();
}

/* ---- Live WebMIDI Cartridge Pack Sync (cmd 0x44, zero reboot) ---- */
static uint8_t g_sync_sec[4096];

void fm1_reply_cart_info(void)
{
    uint8_t body[12];
    uint16_t max_kb = (uint16_t)(FM1_CART_MAX_PAYLOAD / 1024u);
    body[0] = FM1_CART_VERSION;
    body[1] = g_cart.valid ? g_cart.count : 0u;
    body[2] = (uint8_t)max_kb;
    body[3] = (uint8_t)(max_kb >> 8);
    fm1_cart_wr32(body + 4u, g_cart.valid ? g_cart.payload_len : 0u);
    fm1_cart_wr32(body + 8u, g_cart.valid ? g_cart.payload_crc : 0u);
    ota_send_msg(FM1_MIDI_CMD_CART_INFO, body, sizeof body);
}

void fm1_reply_cart_entry(uint8_t idx)
{
    /* 32-byte reply (exact max for ota_send_msg):
     *   [0]=idx, [1]=mapper (0xFF=invalid), [2..5]=size, [6..9]=crc32, [10..13]=offset, [14..31]=title[18] */
    uint8_t body[32];
    uint32_t i;
    for (i = 0; i < sizeof body; i++) body[i] = 0;
    body[0] = idx;
    if (g_cart.valid && idx < g_cart.count) {
        const fm1_cart_entry_t *e = &g_cart.hdr.entries[idx];
        body[1] = e->mapper;
        fm1_cart_wr32(body + 2u, e->size);
        fm1_cart_wr32(body + 6u, e->crc32);
        fm1_cart_wr32(body + 10u, e->offset);
        for (i = 0; i < 18u && e->title[i]; i++)
            body[14u + i] = (uint8_t)e->title[i];
    } else {
        body[1] = 0xFFu;
    }
    ota_send_msg(FM1_MIDI_CMD_CART_ENTRY, body, sizeof body);
}

/* Stream up to 256 bytes of cartridge XIP Flash back to the web app (cmd 0x47)
 * so users can delete a single game, reorder, append new games, or preview existing games! */
static uint8_t g_rd_msg[7u + 6u + 256u];
static uint8_t g_rd_wire[2u + 320u];

void fm1_reply_cart_read(uint32_t offset, uint16_t req_len)
{
    uint32_t n = req_len, i, s = 0, body_len, w;
    if (n > 256u) n = 256u;
    if (!g_cart.valid || !g_cart.payload_ptr || offset >= g_cart.payload_len)
        n = 0u;
    else if (n > g_cart.payload_len - offset)
        n = g_cart.payload_len - offset;

    body_len = 6u + n;
    g_rd_msg[0] = 0;
    g_rd_msg[1] = 0x59;
    g_rd_msg[2] = (uint8_t)FM1_MIDI_CMD_CART_READ;
    g_rd_msg[3] = (uint8_t)(body_len & 0xFFu);
    g_rd_msg[4] = (uint8_t)(body_len >> 8);
    g_rd_msg[5] = 0;
    fm1_cart_wr32(g_rd_msg + 6u, offset);
    g_rd_msg[10] = (uint8_t)(n & 0xFFu);
    g_rd_msg[11] = (uint8_t)(n >> 8);
    for (i = 0; i < n; i++)
        g_rd_msg[12u + i] = g_cart.payload_ptr[offset + i];
    for (i = 0; i < body_len; i++)
        s += g_rd_msg[6u + i];
    g_rd_msg[6u + body_len] = (uint8_t)~s;

    g_rd_wire[0] = 0xF0;
    w = 1u + ota_pack7(g_rd_msg, 7u + body_len, g_rd_wire + 1u);
    g_rd_wire[w++] = 0xF7;
    (void)ota_wire_send(g_rd_wire, w);
}

static void cart_handle_clear(void)
{
    uint32_t took = 0;
    uint8_t rc = 0;
    if (g_flash_ok) {
        audio_pause_for_flash();
        ui_draw_progress("CLEAR CART", "ERASING...", 50u, COL_GOLD);
        if (fl_erase4k(FM1_CART_FLASH_BASE, &took) == 0) {
            g_cart.valid = 0;
            g_cart.count = 0;
            g_cart.payload_len = 0;
            g_cart.payload_crc = 0;
            g_cart.payload_ptr = 0;
            rc = 1;
        }
        audio_resume_after_flash();
    }
    ota_send_msg(FM1_MIDI_CMD_CART_CLEAR, &rc, 1u);
}

static void cart_sync_notify(uint32_t code)
{
    uint8_t dummy[8];
    ota_try_ms = 500u;
    (void)ota_read(code, dummy, 8u);
    ota_try_ms = 5000u;
}

static void cart_handle_sync(uint32_t payload_len, uint32_t payload_crc)
{
    uint32_t total = FM1_RES_HEAD_SIZE + payload_len;
    uint32_t nsec, s, off, crc = 0, took = 0;
    uint8_t head[FM1_RES_HEAD_SIZE];

    if (!g_flash_ok) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 7u);
        return;
    }
    if (payload_len < sizeof(fm1_cart_header_t) || payload_len > FM1_CART_MAX_PAYLOAD) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 20u);
        return;
    }
    if (g_cart.valid && g_cart.payload_len == payload_len && g_cart.payload_crc == payload_crc) {
        cart_sync_notify(FM1_CART_SYNC_OK);
        return;
    }

    audio_pause_for_flash();
    ota_deadline = g_ms + 180000u;
    nsec = (total + 4095u) / 4096u;
    ui_draw_progress("SYNC GAMES", "ERASING CART...", 5u, COL_GOLD);

    if (fl_erase4k(FM1_CART_FLASH_BASE, &took) != 0) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 7u);
        audio_resume_after_flash();
        return;
    }

    for (s = 0; s < nsec; s++) {
        uint32_t sec_base = s * 4096u;
        uint32_t dst_off = (s == 0u) ? FM1_RES_HEAD_SIZE : 0u;
        uint32_t pay_off = (s == 0u) ? 0u : (sec_base - FM1_RES_HEAD_SIZE);
        uint32_t take = 4096u - dst_off;
        uint32_t i;
        if (pay_off >= payload_len)
            break;
        if (take > payload_len - pay_off)
            take = payload_len - pay_off;

        for (i = 0; i < 4096u; i++)
            g_sync_sec[i] = 0xFFu;

        for (off = 0; off < take; ) {
            uint32_t chunk = (take - off > 512u) ? 512u : (take - off);
            if (ota_read(pay_off + off, g_sync_sec + dst_off + off, chunk) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 2u);
                audio_resume_after_flash();
                return;
            }
            off += chunk;
        }
        crc = fm1_cart_crc32_step(crc, g_sync_sec + dst_off, take);

        if (s == 0u) {
            if (fl_write(FM1_CART_FLASH_BASE + FM1_RES_HEAD_SIZE, g_sync_sec + FM1_RES_HEAD_SIZE, take) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
                audio_resume_after_flash();
                return;
            }
        } else {
            if (fl_erase4k(FM1_CART_FLASH_BASE + sec_base, &took) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 7u);
                audio_resume_after_flash();
                return;
            }
            if (fl_write(FM1_CART_FLASH_BASE + sec_base, g_sync_sec, take) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
                audio_resume_after_flash();
                return;
            }
        }
        ui_draw_progress("SYNC GAMES", "WRITING FLASH...", 10u + ((s + 1u) * 80u) / nsec, COL_MINT);
    }

    if (crc != payload_crc) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 22u);
        audio_resume_after_flash();
        return;
    }

    for (off = 0; off < FM1_RES_HEAD_SIZE; off++)
        head[off] = 0;
    fm1_cart_wr32(head + 0u, FM1_RES_MAGIC);
    fm1_cart_wr32(head + 4u, payload_len);
    fm1_cart_wr32(head + 8u, payload_crc);
    fm1_cart_wr32(head + 28u, fm1_cart_crc32(head, 28u));

    if (fl_write(FM1_CART_FLASH_BASE, head, FM1_RES_HEAD_SIZE) != 0) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
        audio_resume_after_flash();
        return;
    }

    (void)fl_plain_window_init();
    if (fm1_cart_parse((const uint8_t *)(uintptr_t)FM1_CART_XIP_BASE, FM1_CART_FLASH_SIZE, &g_cart) != 0) {
        (void)fl_erase4k(FM1_CART_FLASH_BASE, &took);
        cart_sync_notify(FM1_CART_SYNC_FAIL | 23u);
        audio_resume_after_flash();
        return;
    }

    ui_draw_progress("SYNC DONE!", "GAMES SAVED!", 100u, COL_MINT);
    cart_sync_notify(FM1_CART_SYNC_OK);
    audio_resume_after_flash();
    fm1_delay_ms(600);
}

/* Include NES Runner after ota / cart / LED helpers are declared */
#include "nes_runner.h"

static void refresh_cart_from_flash(void)
{
    if (g_flash_ok && fl_plain_window_init() == 0) {
        (void)fm1_cart_parse((const uint8_t *)(uintptr_t)FM1_CART_XIP_BASE, FM1_CART_FLASH_SIZE, &g_cart);
    } else {
        g_cart.valid = 0;
        g_cart.count = 0;
    }
}

static void update_menu_leds(uint32_t now, uint8_t menu_glo)
{
    uint32_t i;
    uint32_t notes = fm1_in.notes;
    uint32_t wave_key = (now / 110u) % 27u;

    for (i = 0; i < 14u; i++) {
        int lit = 0, dim = 0;
        if (i == BTN_PLAY) lit = 1;
        else if (i == BTN_FX && g_ui.jam_preview) lit = 1;
        else if (i == BTN_GLO) { lit = menu_glo ? 1 : 0; dim = menu_glo ? 0 : 1; }
        else if ((fm1_in.buttons >> i) & 1u) lit = 1;
        fm1_set_key_led_levels(i, lit, 0, dim);
    }
    for (i = 0; i < 27u; i++) {
        int pressed = (int)((notes >> i) & 1u);
        int chase = g_ui.jam_preview && (i == wave_key || i == ((wave_key + 4u) % 27u));
        fm1_set_key_led_levels(14u + i, pressed, !pressed && chase, 0);
    }
}

static void app_main(void)
{
    uint32_t last_usb_check = 0;
    uint32_t dirty = 1u;
    uint8_t menu_glo = 0u;
    uint8_t menu_glo_sel = 0u;

    jam_init();
    fm1_led_lut_init();
    flash_jedec = fl_jedec();
    g_flash_ok = (flash_jedec == 0x856014u || flash_jedec == 0xB36014u ||
                  (((flash_jedec & 0xFFu) == 0x14u) && (flash_jedec >> 16) != 0u && (flash_jedec >> 16) != 0xFFu));
    if (g_flash_ok)
        ota_boot_cleanup();
    refresh_cart_from_flash();

    fm1_lcd_init();
    fm1_lcd_baud(1); /* 30 MHz SPI1 @ 60 MHz LSB (2.5x faster than default 12 MHz!) */
    fm1_input_init();
    fm1_adc_init();
    g_audio_ok = (fm1_audio_init_checked(g_audio_dma, AUDIO_HALF_WORDS * 2u, AUDIO_HALF_WORDS,
                                         FM1_AUDIO_RATE, isr_alnk0, 5) == FM1_AUDIO_OK);
    usb_start();
    fm1_timer5_start(isr_timer5, 4);
    fm1_guard_lock_top();
    fm1_lcd_backlight(1);
    fm1_irq_enable_all();

    g_ui.selected = 0;
    g_ui.scroll = 0;
    g_ui.usb_ok = usb.config ? 1u : 0u;
    g_ui.jam_preview = 0;
    g_ui.last_notes = 0;

    ui_draw_full_menu(&g_ui, &g_cart);
    dirty = 0;

    for (;;) {
        uint32_t now = g_ms;
        uint32_t pressed, released, total, d;
        int32_t step;

        fm1_wdt_feed();
        usb_retry(now);

        /* Let users audition JAM Synth right on the menu when FX preview is toggled! */
        g_jam.live_notes = fm1_in.notes;
        g_jam.jam_active = g_ui.jam_preview;

        if (usb.uboot_req) {
            audio_pause_for_flash();
            usb_detach();
            fm1_delay_ms(30);
            fm1_clock_restore();
            fm1_enter_uboot();
        }

        d = ota_service();
        if (d >= 7u) {
            uint8_t cmd = ota_dec[2];
            if (cmd == FM1_MIDI_CMD_CART_INFO) {
                fm1_reply_cart_info();
            } else if (cmd == FM1_MIDI_CMD_CART_ENTRY && d >= 8u) {
                fm1_reply_cart_entry(ota_dec[6]);
            } else if (cmd == FM1_MIDI_CMD_CART_READ && d >= 13u) {
                uint32_t roff = fm1_cart_rd32(ota_dec + 6u);
                uint16_t rlen = (uint16_t)(ota_dec[10] | ((uint16_t)ota_dec[11] << 8));
                fm1_reply_cart_read(roff, rlen);
            } else if (cmd == FM1_MIDI_CMD_CART_CLEAR) {
                cart_handle_clear();
                g_ui.selected = 0;
                g_ui.scroll = 0;
                menu_glo = 0;
                dirty = 1u;
            } else if (cmd == FM1_MIDI_CMD_CART_SYNC && d >= 15u) {
                uint32_t plen = fm1_cart_rd32(ota_dec + 6u);
                uint32_t pcrc = fm1_cart_rd32(ota_dec + 10u);
                cart_handle_sync(plen, pcrc);
                g_ui.selected = 0;
                g_ui.scroll = 0;
                menu_glo = 0;
                dirty = 1u;
            }
        }

        if (usb.ota_req) {
            usb.ota_req = 0;
            if (g_flash_ok) {
                audio_pause_for_flash();
                ota_session();
                audio_resume_after_flash();
            }
            menu_glo = 0;
            dirty = 1u;
        }

        if (!g_boots_ok && now > 2000u) {
            g_boots_ok = 1u;
            g_guard.pending = 0;
            g_guard.failed = 0;
        }

        step = fm1_enc_take(0);
        pressed = fm1_input_edges(&released);
        if (pressed & (1u << BTN_OCT_DN)) step -= 1;
        if (pressed & (1u << BTN_OCT_UP)) step += 1;

        /* ---- Menu GLO Settings Overlay ---- */
        if (menu_glo) {
            int32_t delta = fm1_enc_take(1) + fm1_enc_take(2) + fm1_enc_take(6);
            (void)fm1_enc_take(3); (void)fm1_enc_take(4); (void)fm1_enc_take(5);
            if (pressed & (1u << BTN_PLAY)) delta += 1;
            if (step != 0) {
                uint8_t old_sel = menu_glo_sel;
                int32_t nxt = ((int32_t)menu_glo_sel + step) % (int32_t)UI_GLO_ROWS;
                if (nxt < 0) nxt += (int32_t)UI_GLO_ROWS;
                menu_glo_sel = (uint8_t)nxt;
                if (menu_glo_sel != old_sel) {
                    ui_glo_draw_row(old_sel, 0);
                    ui_glo_draw_row(menu_glo_sel, 1);
                }
            }
            if (delta != 0) {
                int rc = fm1_glo_apply_delta(menu_glo_sel, delta > 0 ? 1 : -1);
                if (rc == 2) ui_glo_draw_full(menu_glo_sel);
                else if (rc == 1) ui_glo_draw_row(menu_glo_sel, 1);
            }
            if (pressed & ((1u << BTN_GLO) | (1u << BTN_HOME))) {
                menu_glo = 0u;
                dirty = 1u;
            }
            update_menu_leds(now, 1u);
            if (dirty) {
                ui_draw_full_menu(&g_ui, &g_cart);
                dirty = 0;
            }
            continue;
        }

        /* Drain unused encoders on main menu */
        (void)fm1_enc_take(1); (void)fm1_enc_take(2); (void)fm1_enc_take(3);
        (void)fm1_enc_take(4); (void)fm1_enc_take(5); (void)fm1_enc_take(6);

        if (pressed & (1u << BTN_GLO)) {
            menu_glo = 1u;
            menu_glo_sel = 0u;
            ui_glo_draw_full(menu_glo_sel);
            continue;
        }

        total = ui_total_items(&g_cart);
        if (step != 0 && total > 1u) {
            uint8_t old_sel = g_ui.selected;
            uint8_t old_scroll = g_ui.scroll;
            int32_t next = (int32_t)g_ui.selected + step;
            while (next < 0) next += (int32_t)total;
            while (next >= (int32_t)total) next -= (int32_t)total;
            g_ui.selected = (uint8_t)next;
            if (g_ui.selected < g_ui.scroll)
                g_ui.scroll = g_ui.selected;
            else if (g_ui.selected >= g_ui.scroll + UI_VISIBLE_ROWS)
                g_ui.scroll = (uint8_t)(g_ui.selected - UI_VISIBLE_ROWS + 1u);
            /* Zero-flicker 2-row diff redraw! */
            ui_menu_move_sel(old_sel, old_scroll, &g_ui, &g_cart);
        }

        if (pressed & (1u << BTN_FX)) {
            g_ui.jam_preview ^= 1u;
            ui_draw_footer(&g_ui);
        }

        if (pressed & (1u << BTN_PLAY)) {
            const uint8_t *rom_ptr = FM1_DEMO_ROM;
            uint32_t rom_sz = FM1_DEMO_ROM_SIZE;
            int rc;
            g_ui.jam_preview = 0;
            g_jam.jam_active = 0;
            if (g_cart.valid && g_ui.selected < g_cart.count) {
                rom_ptr = fm1_cart_rom_ptr(&g_cart, g_ui.selected, &rom_sz);
            }
            rc = nes_run_rom_xip(rom_ptr, rom_sz);
            if (rc == 1 && g_flash_ok) {
                usb.ota_req = 0;
                audio_pause_for_flash();
                ota_session();
                audio_resume_after_flash();
            } else if (rc == 2) {
                uint32_t plen = fm1_cart_rd32(ota_dec + 6u);
                uint32_t pcrc = fm1_cart_rd32(ota_dec + 10u);
                cart_handle_sync(plen, pcrc);
                g_ui.selected = 0;
                g_ui.scroll = 0;
            } else if (rc == 3) {
                cart_handle_clear();
                g_ui.selected = 0;
                g_ui.scroll = 0;
            } else if (rc < 0) {
                ui_draw_progress("ROM ERROR", "UNSUPPORTED MAPPER", 100u, COL_RED);
                fm1_delay_ms(1200);
            }
            dirty = 1u;
        }

        if (g_ui.last_notes != fm1_in.notes) {
            uint32_t prev = g_ui.last_notes;
            g_ui.last_notes = fm1_in.notes;
            /* Zero-flicker per-key diff redraw! */
            ui_draw_mini_piano_diff(prev, g_ui.last_notes);
        }

        if (now - last_usb_check >= 250u) {
            uint8_t cur_usb = usb.config ? 1u : 0u;
            last_usb_check = now;
            if (cur_usb != g_ui.usb_ok) {
                g_ui.usb_ok = cur_usb;
                ui_draw_header(&g_ui, &g_cart);
            }
        }

        update_menu_leds(now, 0u);

        if (dirty) {
            ui_draw_full_menu(&g_ui, &g_cart);
            dirty = 0;
        }
    }
}

void fm1_cstart(void)
{
    uint32_t *s, *d;
    fm1_time_init();
    fm1_wdt_arm(0x0D);
    if (g_guard.magic != 0x4E455331u || g_guard.pending > 1u || g_guard.failed > 1u) {
        g_guard.magic = 0x4E455331u;
        g_guard.failed = 0;
        g_guard.pending = 0;
    }
    if (g_guard.pending)
        g_guard.failed++;
    g_guard.pending = 1u;
    if (g_guard.failed >= 2u) {
        g_guard.failed = 0;
        g_guard.pending = 0;
        fm1_enter_uboot();
    }
    fm1_irq_init();
    for (d = _bss_start; d < _bss_end; d++)
        *d = 0;
    for (s = _data_load, d = _data_start; d < _data_end; s++, d++)
        *d = *s;
    for (s = _rt_load, d = _rt_start; d < _rt_end; s++, d++)
        *d = *s;
    /* Raise core rails, enable stock DC-DC & restore M-VAVE 360 MHz CPU / 60 MHz LSB */
    fm1_vdc14_raise(7);
    fm1_sysvdd_raise(15);
    (void)fm1_power_stock();
    (void)fm1_clock_stock();
    fm1_guard_enable(FM1_GUARD_STACK | FM1_GUARD_WRITE | FM1_GUARD_BUS | FM1_GUARD_PC);
    app_main();
    for (;;)
        ;
}
