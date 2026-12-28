/* RAM-only dynamic iNES ROM slot for M-VAVE FM-1.
 * Strictly zero flash operations: received bytes are stored in static SRAM BSS,
 * verified by IEEE 802.3 CRC-32 and fm1_nes_validate_rom(), and played from RAM.
 */
#include "ram_rom.h"
#include "fm1_nes.h"
#include <stdio.h>
#include <string.h>

#ifdef FM1_PERIPHERAL_TESTS
#include "peripherals.h"
#endif

static uint8_t ram_rom_buf[FM1_RAM_ROM_MAX];
static uint32_t ram_rom_len;
static uint32_t ram_rom_expected_crc;
static uint32_t ram_rom_received;
static uint32_t ram_rom_crc;
static uint32_t ram_rom_last_ms;
static uint32_t ram_rom_loaded_len;
static uint32_t ram_rom_loaded_crc;
static unsigned ram_rom_is_active;
static unsigned ram_rom_loaded;

static int can_write_slot(void) {
#if defined(FM1_PERIPHERAL_TESTS) && !defined(FM1_RAM_ROM_HOST_TEST)
    return fm1_peripheral_idle();
#else
    return 1;
#endif
}

static int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int parse_hex32(const char *s, uint32_t *out) {
    unsigned i;
    uint32_t v = 0;
    for (i = 0; i < 8; i++) {
        int d = hex_digit(s[i]);
        if (d < 0) return 0;
        v = (v << 4) | (unsigned)d;
    }
    *out = v;
    return 1;
}

static uint32_t crc32_byte(uint32_t c, uint8_t b) {
    unsigned i;
    c ^= b;
    for (i = 0; i < 8; i++) {
        c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1u)));
    }
    return c;
}

const uint8_t *fm1_ram_rom_data(size_t *size) {
    if (!ram_rom_loaded || ram_rom_is_active || !ram_rom_loaded_len) {
        if (size) *size = 0;
        return NULL;
    }
    if (size) *size = (size_t)ram_rom_loaded_len;
    return ram_rom_buf;
}

void fm1_ram_rom_abort_active(void) {
    ram_rom_is_active = 0;
    ram_rom_len = 0;
    ram_rom_received = 0;
    ram_rom_crc = 0;
    ram_rom_expected_crc = 0;
}

int fm1_ram_rom_active(void) {
    return ram_rom_is_active != 0;
}

void fm1_ram_rom_tick(uint32_t now, fm1_ram_rom_reply reply, void *ctx) {
    if (ram_rom_is_active && (uint32_t)(now - ram_rom_last_ms) > 10000u) {
        fm1_ram_rom_abort_active();
        reply(ctx, "ERR ROM_TIMEOUT ABORTED\n");
    }
}

int fm1_ram_rom_command(const char *line, uint32_t now, fm1_ram_rom_reply reply, void *ctx) {
    char out[96];
    uint32_t a, b;
    size_t n = strlen(line), i;

    if (!strcmp(line, "ROMSTATUS")) {
        snprintf(out, sizeof(out), "ROMSTATUS loaded=%u active=%u bytes=%lu max=%u crc=%08lx\n",
                 ram_rom_loaded, ram_rom_is_active,
                 (unsigned long)(ram_rom_is_active ? ram_rom_received : ram_rom_loaded_len),
                 (unsigned)FM1_RAM_ROM_MAX,
                 (unsigned long)ram_rom_loaded_crc);
        reply(ctx, out);
        return 1;
    }

    if (!strcmp(line, "ROMCLEAR")) {
        if (!can_write_slot()) {
            reply(ctx, "ERR ROM_BUSY_STOP_NES_FIRST\n");
            return 1;
        }
        fm1_ram_rom_abort_active();
        ram_rom_loaded = 0;
        ram_rom_loaded_len = 0;
        ram_rom_loaded_crc = 0;
        reply(ctx, "OK ROMCLEAR\n");
        return 1;
    }

    if (n == 26 && !memcmp(line, "ROMBEGIN ", 9) && line[17] == ' ' &&
        parse_hex32(line + 9, &a) && parse_hex32(line + 18, &b)) {
        if (!can_write_slot()) {
            reply(ctx, "ERR ROM_BUSY_STOP_NES_FIRST\n");
            return 1;
        }
        fm1_ram_rom_abort_active();
        if (a < 16u || a > FM1_RAM_ROM_MAX) {
            reply(ctx, "ERR ROM_SIZE\n");
            return 1;
        }
        ram_rom_loaded = 0;
        ram_rom_loaded_len = 0;
        ram_rom_loaded_crc = 0;
        ram_rom_len = a;
        ram_rom_expected_crc = b;
        ram_rom_received = 0;
        ram_rom_crc = 0xffffffffu;
        ram_rom_is_active = 1;
        ram_rom_last_ms = now;
        reply(ctx, "OK ROMBEGIN RAM-ONLY\n");
        return 1;
    }

    if (n >= 19 && n <= 273 && !memcmp(line, "ROMDATA ", 8) && line[16] == ' ' &&
        ((n - 17) & 1u) == 0 && parse_hex32(line + 8, &a)) {
        size_t count = (n - 17) / 2;
        if (!ram_rom_is_active || !can_write_slot() || a != ram_rom_received ||
            count == 0 || count > (size_t)(ram_rom_len - ram_rom_received)) {
            fm1_ram_rom_abort_active();
            reply(ctx, "ERR ROM_DATA_STATE\n");
            return 1;
        }
        for (i = 17; i < n; i++) {
            if (hex_digit(line[i]) < 0) {
                fm1_ram_rom_abort_active();
                reply(ctx, "ERR ROM_DATA_HEX\n");
                return 1;
            }
        }
        for (i = 17; i < n; i += 2) {
            uint8_t byte = (uint8_t)((hex_digit(line[i]) << 4) | hex_digit(line[i + 1]));
            ram_rom_buf[ram_rom_received++] = byte;
            ram_rom_crc = crc32_byte(ram_rom_crc, byte);
        }
        ram_rom_last_ms = now;
        snprintf(out, sizeof(out), "OK ROMDATA %08lx\n", (unsigned long)ram_rom_received);
        reply(ctx, out);
        return 1;
    }

    if (!strcmp(line, "ROMEND")) {
        if (!ram_rom_is_active || !can_write_slot() ||
            ram_rom_received != ram_rom_len ||
            (ram_rom_crc ^ 0xffffffffu) != ram_rom_expected_crc) {
            fm1_ram_rom_abort_active();
            reply(ctx, "ERR ROM_CRC_OR_LEN\n");
            return 1;
        }
        if (fm1_nes_validate_rom(ram_rom_buf, (size_t)ram_rom_received) != FM1_NES_OK) {
            fm1_ram_rom_abort_active();
            reply(ctx, "ERR ROM_INVALID_INES\n");
            return 1;
        }
        ram_rom_loaded_len = ram_rom_received;
        ram_rom_loaded_crc = ram_rom_expected_crc;
        ram_rom_is_active = 0;
        ram_rom_loaded = 1;
        reply(ctx, "OK ROMEND LOADED RAM-ONLY\n");
        return 1;
    }

    return 0;
}
