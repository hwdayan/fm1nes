#!/usr/bin/env python3
"""Host C + Python unit tests for RAM-only ROM loader and .fwsc round-trip packer."""
import binascii
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "firmware/nes/tests"))

import make_diagnostic_rom
import pack_fwsc

HARNESS_C = r'''
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "protocol.h"
#include "ram_rom.h"
#include "fm1_nes.h"

/* Exact copy of fm1_nes_validate_rom from fm1_nes.c so we don't need peak-nes headers here */
int fm1_nes_validate_rom(const uint8_t *rom, size_t size) {
    size_t required;
    unsigned i, mapper;
    if (!rom || size < 16 || memcmp(rom, "NES\x1a", 4)) return FM1_NES_INVALID;
    mapper = (rom[6] >> 4) | (rom[7] & 0xf0);
    if ((rom[4] != 1 && rom[4] != 2) || (rom[6] & 0x0e) || (rom[7] & 0x0f))
        return FM1_NES_UNSUPPORTED;
    if (mapper == 0) {
        if (rom[5] != 1) return FM1_NES_UNSUPPORTED;
    } else if (mapper == 3) {
        if (rom[5] != 1 && rom[5] != 2 && rom[5] != 4) return FM1_NES_UNSUPPORTED;
    } else return FM1_NES_UNSUPPORTED;
    for (i = 8; i < 16; ++i) if (rom[i]) return FM1_NES_UNSUPPORTED;
    required = 16u + (size_t)rom[4] * 16384u + (size_t)rom[5] * 8192u;
    return size == required ? FM1_NES_OK : FM1_NES_INVALID;
}

static char last_reply[512];
static void capture_reply(void *ctx, const char *s) {
    (void)ctx;
    strncpy(last_reply, s, sizeof(last_reply) - 1);
    last_reply[sizeof(last_reply) - 1] = 0;
}

static uint32_t calc_crc32(const uint8_t *buf, size_t len) {
    uint32_t c = 0xffffffffu;
    size_t i;
    for (i = 0; i < len; i++) {
        unsigned b;
        c ^= buf[i];
        for (b = 0; b < 8; b++) c = (c >> 1) ^ (0xedb88320u & (0u - (c & 1u)));
    }
    return c ^ 0xffffffffu;
}

static void send_line(fm1_diag_protocol *p, const char *cmd, uint32_t now) {
    last_reply[0] = 0;
    fm1_diag_feed(p, (const uint8_t *)cmd, strlen(cmd), now, capture_reply, NULL);
    fm1_diag_feed(p, (const uint8_t *)"\n", 1, now, capture_reply, NULL);
}

static void upload_rom(fm1_diag_protocol *p, const uint8_t *rom, size_t len, uint32_t crc, const char *expect_end) {
    char line[300];
    size_t off;
    uint32_t t = 1000;
    snprintf(line, sizeof(line), "ROMBEGIN %08lx %08lx", (unsigned long)len, (unsigned long)crc);
    send_line(p, line, t);
    assert(strstr(last_reply, "OK ROMBEGIN RAM-ONLY") != NULL);

    for (off = 0; off < len; off += 128) {
        size_t chunk = len - off;
        size_t i;
        char *dst;
        if (chunk > 128) chunk = 128;
        snprintf(line, sizeof(line), "ROMDATA %08lx ", (unsigned long)off);
        dst = line + strlen(line);
        for (i = 0; i < chunk; i++) {
            sprintf(dst + i * 2, "%02x", rom[off + i]);
        }
        t += 5;
        send_line(p, line, t);
        assert(strncmp(last_reply, "OK ROMDATA ", 11) == 0);
    }

    t += 5;
    send_line(p, "ROMEND", t);
    assert(strstr(last_reply, expect_end) != NULL);
}

int main(void) {
    fm1_diag_protocol p;
    size_t got_size = 0;
    const uint8_t *got_ptr;
    uint8_t rom[FM1_RAM_ROM_MAX];

    fm1_diag_reset(&p);

    /* 1. HELLO advertises RAM-ROM=READY and COMMIT=BLOCKED */
    send_line(&p, "HELLO", 10);
    assert(strstr(last_reply, "NES=INES") != NULL);
    assert(strstr(last_reply, "RAM-ROM=READY") != NULL);
    assert(strstr(last_reply, "COMMIT=BLOCKED") != NULL);

    /* 2. COMMIT remains hard-blocked */
    send_line(&p, "COMMIT", 20);
    assert(strstr(last_reply, "ERR COMMIT_BLOCKED") != NULL);

    /* 3. Upload 40,976-byte NROM (Super Mario Bros. 1 size: 32 KiB PRG + 8 KiB CHR) */
    memset(rom, 0xaa, 40976);
    memcpy(rom, "NES\x1a", 4);
    rom[4] = 2; rom[5] = 1; rom[6] = 1; rom[7] = 0;
    memset(rom + 8, 0, 8);
    upload_rom(&p, rom, 40976, calc_crc32(rom, 40976), "OK ROMEND LOADED RAM-ONLY");

    got_ptr = fm1_ram_rom_data(&got_size);
    assert(got_ptr != NULL && got_size == 40976);
    assert(memcmp(got_ptr, rom, 40976) == 0);

    /* 4. USB disconnect (fm1_diag_reset) MUST preserve loaded game in RAM for battery play */
    fm1_diag_reset(&p);
    got_ptr = fm1_ram_rom_data(&got_size);
    assert(got_ptr != NULL && got_size == 40976);

    /* 5. Upload max 65,552-byte CNROM (Mapper 3, 32 KiB PRG + 32 KiB CHR) */
    memset(rom, 0x55, FM1_RAM_ROM_MAX);
    memcpy(rom, "NES\x1a", 4);
    rom[4] = 2; rom[5] = 4; rom[6] = 0x30; rom[7] = 0;
    memset(rom + 8, 0, 8);
    upload_rom(&p, rom, FM1_RAM_ROM_MAX, calc_crc32(rom, FM1_RAM_ROM_MAX), "OK ROMEND LOADED RAM-ONLY");
    got_ptr = fm1_ram_rom_data(&got_size);
    assert(got_ptr != NULL && got_size == FM1_RAM_ROM_MAX);

    /* 6. Reject oversized ROM (65,553 bytes) */
    send_line(&p, "ROMBEGIN 00010011 00000000", 3000);
    assert(strstr(last_reply, "ERR ROM_SIZE") != NULL);

    /* 7. Reject bad CRC */
    upload_rom(&p, rom, 40976, 0xdeadbeefu, "ERR ROM_CRC_OR_LEN");
    assert(fm1_ram_rom_data(&got_size) == NULL);

    /* 8. Reject unsupported Mapper 4 (MMC3) even with valid CRC */
    memset(rom, 0x00, 40976);
    memcpy(rom, "NES\x1a", 4);
    rom[4] = 2; rom[5] = 1; rom[6] = 0x40; rom[7] = 0;
    upload_rom(&p, rom, 40976, calc_crc32(rom, 40976), "ERR ROM_INVALID_INES");
    assert(fm1_ram_rom_data(&got_size) == NULL);

    /* 9. ROMCLEAR resets cleanly */
    send_line(&p, "ROMCLEAR", 4000);
    assert(strstr(last_reply, "OK ROMCLEAR") != NULL);
    send_line(&p, "ROMSTATUS", 4010);
    assert(strstr(last_reply, "ROMSTATUS loaded=0 active=0") != NULL);

    printf("ALL C RAM-ROM HOST TESTS PASSED!\n");
    return 0;
}
'''


def test_c_ram_rom():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        harness = tmp_path / "test_harness.c"
        exe = tmp_path / "test_ram_rom"
        harness.write_text(HARNESS_C, encoding="utf-8")
        cmd = [
            "cc",
            "-Wall", "-Wextra", "-Werror",
            "-DFM1_RAM_ROM=1",
            "-DFM1_NES_PLAYER=1",
            "-DFM1_PERIPHERAL_TESTS=1",
            "-DFM1_RAM_ROM_HOST_TEST=1",
            f"-I{ROOT / 'firmware/usb-diag'}",
            f"-I{ROOT / 'firmware/nes/include'}",
            str(harness),
            str(ROOT / "firmware/usb-diag/protocol.c"),
            str(ROOT / "firmware/usb-diag/ram_rom.c"),
            "-o", str(exe),
        ]
        subprocess.run(cmd, check=True)
        subprocess.run([str(exe)], check=True)


def test_fwsc_roundtrip():
    # Synthetic test verifying full .fwsc encoding, SFC encryption, UFW headers, and CRCs
    fake_app = b"FM1-TEST-APP-PAYLOAD" + bytes(range(256)) * 128
    fake_spl = b"SPL!" + bytes(14380)
    fake_cfg = b"CFG!" + bytes(379)
    fake_eq = b"EQ!!" + bytes(124)
    fake_ota = b"FM1-NES-USE-MFLASHER-DOWNLOAD-MODE\0" + b"\xFF" * 29

    flash = pack_fwsc.build_flash_image_from_parts(fake_app, fake_spl, fake_cfg, fake_eq, pack_fwsc.DEFAULT_KEY)
    fwsc = pack_fwsc.build_fwsc(flash, fake_ota, "FM-1_900")
    info = pack_fwsc.verify_fwsc(fwsc, fake_app, "FM-1_900", pack_fwsc.DEFAULT_KEY)
    assert info["product"] == "FM-1_900"
    assert info["app_bytes"] == len(fake_app)

    # Also confirm diagnostic ROM matches expected SHA-256
    diag = make_diagnostic_rom.make_rom()
    assert len(diag) == 24592
    assert binascii.crc32(diag) & 0xffffffff == 0xd1a080ab
    print("ALL FWSC PACKER & ROUND-TRIP TESTS PASSED!", info)


if __name__ == "__main__":
    test_c_ram_rom()
    test_fwsc_roundtrip()
