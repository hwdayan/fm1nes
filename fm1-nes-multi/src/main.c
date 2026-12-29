/* SPDX-License-Identifier: MPL-2.0 */
/* FM-1 NES Multi-Cartridge & Jam Synth Firmware (Milestone 1: Bare-Metal Base + Menu + WebMIDI OTA + Cart Sync).
 *
 * Built on felucca-bsp (MPL-2.0, zero JieLi RTOS / zero proprietary SDK .a libraries).
 * Flash safety policy:
 *   - Never touches 0x00000..0x03FFF (bootloader) or 0xFF000..0xFFFFF (key_mac).
 *   - App code runs in standard slot 0x04000..0x92FFF (100% compatible with V15 / thefirmwarehub).
 *   - Persistent Multi-Game Cartridge Pack lives in 0x97000..0xDFFFF (292 KiB plain XIP).
 *   - Standard M-UPGRADE / WebMIDI OTA staging lives in 0xE0000..0xE4FFF.
 */
#include <stdint.h>

#define FELUCCA_CDC              0
#define FELUCCA_OTA              1
#define FELUCCA_ID               "FM-1_7500001"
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
#include "fm1_flash.h"
#include "libc.c"
#include "usb.c"
#include "ota.c"

#include "cart_pack.h"
#include "ui_menu.h"

extern uint32_t _data_start[], _data_end[], _data_load[], _bss_start[], _bss_end[];
extern uint32_t _rt_start[], _rt_end[], _rt_load[];

/* Physical FM-1 front-panel button IDs (0..13) */
enum {
    BTN_OCT_DN = 0, BTN_OCT_UP = 1,
    BTN_FX     = 2, BTN_SEL    = 3, BTN_ENV = 4, BTN_LFO = 5, BTN_EDIT = 6, BTN_GLO = 7,
    BTN_HOME   = 8, BTN_SAVE   = 9, BTN_ARP = 10, BTN_SEQ = 11, BTN_PLAY = 12, BTN_REC = 13
};

static volatile uint32_t g_ms;
static uint8_t g_flash_ok;
static uint32_t g_boots_ok;
static fm1_cart_state_t g_cart;
static ui_menu_state_t g_ui;

/* Two-boot crash guard in .noinit (same safety pattern as felucca-bsp hwtest) */
static volatile struct {
    uint32_t magic;
    uint32_t pending;
    uint32_t failed;
} g_guard __attribute__((section(".noinit")));

void fm1_alnk0_irq(void) {} /* Milestone 2 will attach NES APU + Jam Synth 44.1 kHz DMA ISR here */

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
extern void isr_timer5(void);

/* ---- Standard WebMIDI OTA hooks (compatible with thefirmwarehub & stock V15 rollback) ---- */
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

static void cart_send_info(void)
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

    ota_deadline = g_ms + 180000u;
    nsec = (total + 4095u) / 4096u;
    ui_draw_progress("SYNC GAMES", "ERASING CART...", 5u, COL_GOLD);

    /* Erase sector 0 first so an interrupted sync never leaves stale RES1 magic */
    if (fl_erase4k(FM1_CART_FLASH_BASE, &took) != 0) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 7u);
        return;
    }

    /* Pull payload in 512-byte chunks via standard ota_read, writing sector-by-sector.
     * Sector 0 holds the 32-byte RES1 header at [0..31] + payload[0..4063] at [32..4095].
     * We write sectors 1..nsec-1 first, keep sector 0's payload until CRC passes, then commit sector 0! */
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
                return;
            }
            off += chunk;
        }
        crc = fm1_cart_crc32_step(crc, g_sync_sec + dst_off, take);

        if (s == 0u) {
            /* Write payload portion [32..4095] of sector 0 now; leave [0..31] 0xFF until commit */
            if (fl_write(FM1_CART_FLASH_BASE + FM1_RES_HEAD_SIZE, g_sync_sec + FM1_RES_HEAD_SIZE, take) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
                return;
            }
        } else {
            if (fl_erase4k(FM1_CART_FLASH_BASE + sec_base, &took) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 7u);
                return;
            }
            if (fl_write(FM1_CART_FLASH_BASE + sec_base, g_sync_sec, take) != 0) {
                cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
                return;
            }
        }

        ui_draw_progress("SYNC GAMES", "WRITING FLASH...", 10u + ((s + 1u) * 80u) / nsec, COL_MINT);
    }

    if (crc != payload_crc) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 22u);
        return;
    }

    /* Build and write 32-byte RES1 commit header LAST */
    for (off = 0; off < FM1_RES_HEAD_SIZE; off++)
        head[off] = 0;
    fm1_cart_wr32(head + 0u, FM1_RES_MAGIC);
    fm1_cart_wr32(head + 4u, payload_len);
    fm1_cart_wr32(head + 8u, payload_crc);
    fm1_cart_wr32(head + 28u, fm1_cart_crc32(head, 28u));

    if (fl_write(FM1_CART_FLASH_BASE, head, FM1_RES_HEAD_SIZE) != 0) {
        cart_sync_notify(FM1_CART_SYNC_FAIL | 8u);
        return;
    }

    /* Refresh plain XIP cache and validate */
    (void)fl_plain_window_init();
    if (fm1_cart_parse((const uint8_t *)(uintptr_t)FM1_CART_XIP_BASE, FM1_CART_FLASH_SIZE, &g_cart) != 0) {
        /* Fallback: invalidate sector 0 on parse mismatch */
        (void)fl_erase4k(FM1_CART_FLASH_BASE, &took);
        cart_sync_notify(FM1_CART_SYNC_FAIL | 22u);
        return;
    }

    ui_draw_progress("SYNC DONE!", "GAMES SAVED!", 100u, COL_MINT);
    cart_sync_notify(FM1_CART_SYNC_OK);
    fm1_delay_ms(600);
}

static void refresh_cart_from_flash(void)
{
    if (g_flash_ok && fl_plain_window_init() == 0) {
        (void)fm1_cart_parse((const uint8_t *)(uintptr_t)FM1_CART_XIP_BASE, FM1_CART_FLASH_SIZE, &g_cart);
    } else {
        g_cart.valid = 0;
        g_cart.count = 0;
    }
}

static void set_led_mid_key(uint32_t id, int on)
{
    uint32_t p, r;
    for (p = 0; p < FM1_NCOL; p++) {
        for (r = 1u; r < 5u; r++) {
            if (FM1_KEYMAP[r][p] == (int8_t)id) {
                if (on)
                    fm1_led_mid[p] |= (uint8_t)(1u << r);
                else
                    fm1_led_mid[p] &= (uint8_t)~(1u << r);
            }
        }
    }
}

static void update_menu_leds(uint32_t now)
{
    uint32_t i;
    uint32_t notes = fm1_in.notes;
    uint32_t wave_key = (now / 110u) % 27u;

    for (i = 0; i < 14u; i++) {
        int lit = 0;
        if (i == BTN_PLAY) lit = 1;
        else if (i == BTN_FX && g_ui.jam_preview) lit = 1;
        else if ((fm1_in.buttons >> i) & 1u) lit = 1;
        fm1_led_key(i, lit);
        set_led_mid_key(i, 0);
    }
    for (i = 0; i < 27u; i++) {
        int pressed = (int)((notes >> i) & 1u);
        fm1_led_key(14u + i, pressed);
        /* In JAM LED test preview, show a gentle chasing mid-glow guide note while pressed keys shine full-bright! */
        set_led_mid_key(14u + i, g_ui.jam_preview && (i == wave_key || i == ((wave_key + 4u) % 27u)));
    }
}

static void app_main(void)
{
    uint32_t last_usb_check = 0;
    uint32_t dirty = 1u;

    flash_jedec = fl_jedec();
    g_flash_ok = (flash_jedec == 0x856014u || flash_jedec == 0xB36014u);
    if (g_flash_ok)
        ota_boot_cleanup();
    refresh_cart_from_flash();

    fm1_lcd_init();
    fm1_input_init();
    fm1_adc_init();
    usb_start();
    fm1_timer5_start(isr_timer5, 4);
    fm1_guard_lock_top();
    fm1_irq_enable_all();
    fm1_lcd_backlight(1);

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

        if (usb.uboot_req) {
            usb_detach();
            fm1_delay_ms(30);
            fm1_enter_uboot();
        }

        /* Service standard M-UPGRADE handshakes + custom Cartridge Sync commands */
        d = ota_service();
        if (d >= 7u) {
            uint8_t cmd = ota_dec[2];
            if (cmd == FM1_MIDI_CMD_CART_INFO) {
                cart_send_info();
            } else if (cmd == FM1_MIDI_CMD_CART_SYNC && d >= 15u) {
                uint32_t plen = fm1_cart_rd32(ota_dec + 6u);
                uint32_t pcrc = fm1_cart_rd32(ota_dec + 10u);
                cart_handle_sync(plen, pcrc);
                g_ui.selected = 0;
                g_ui.scroll = 0;
                dirty = 1u;
            }
        }

        if (usb.ota_req) {
            usb.ota_req = 0;
            if (g_flash_ok)
                ota_session();
            dirty = 1u;
        }

        if (!g_boots_ok && now > 2000u) {
            g_boots_ok = 1u;
            g_guard.pending = 0;
            g_guard.failed = 0;
        }

        /* Navigation: SELECT encoder (enc 0), OCT-/OCT+ buttons */
        total = ui_total_items(&g_cart);
        step = fm1_enc_take(0);
        pressed = fm1_input_edges(&released);
        if (pressed & (1u << BTN_OCT_DN)) step -= 1;
        if (pressed & (1u << BTN_OCT_UP)) step += 1;

        if (step != 0 && total > 1u) {
            int32_t next = (int32_t)g_ui.selected + step;
            while (next < 0) next += (int32_t)total;
            while (next >= (int32_t)total) next -= (int32_t)total;
            g_ui.selected = (uint8_t)next;
            if (g_ui.selected < g_ui.scroll)
                g_ui.scroll = g_ui.selected;
            else if (g_ui.selected >= g_ui.scroll + UI_VISIBLE_ROWS)
                g_ui.scroll = (uint8_t)(g_ui.selected - UI_VISIBLE_ROWS + 1u);
            dirty = 1u;
        }

        if (pressed & (1u << BTN_FX)) {
            g_ui.jam_preview ^= 1u;
            ui_draw_footer(&g_ui);
        }

        if (pressed & (1u << BTN_PLAY)) {
            if (g_ui.jam_preview) {
                g_ui.jam_preview = 0;
                ui_draw_footer(&g_ui);
            } else {
                ui_draw_progress("MILESTONE 1", "NES ENGINE NEXT!", 100u, COL_SKY);
                fm1_delay_ms(900);
                dirty = 1u;
            }
        }

        if (g_ui.last_notes != fm1_in.notes) {
            g_ui.last_notes = fm1_in.notes;
            ui_draw_mini_piano(g_ui.last_notes);
        }

        if (now - last_usb_check >= 250u) {
            uint8_t cur_usb = usb.config ? 1u : 0u;
            last_usb_check = now;
            if (cur_usb != g_ui.usb_ok) {
                g_ui.usb_ok = cur_usb;
                ui_draw_header(&g_ui, &g_cart);
            }
        }

        update_menu_leds(now);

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
    fm1_guard_enable(FM1_GUARD_STACK | FM1_GUARD_WRITE | FM1_GUARD_BUS | FM1_GUARD_PC);
    app_main();
    for (;;)
        ;
}
