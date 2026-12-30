/* SPDX-License-Identifier: MPL-2.0 */
/* Persistent Multi-Game NES Cartridge Pack for M-VAVE FM-1 (0x97000..0xE0000, 292 KiB).
 *
 * Flash layout at CART_FLASH_BASE (0x97000, plain unencrypted XIP at 0x02097000):
 *   [0..31]    32-byte RES1 commit header (compatible with felucca-bsp loader res.bin
 *              and fm1ota.js RES_REQ 0x44 live WebMIDI sync):
 *                u32 magic   = 0x31534552 ("RES1")
 *                u32 length  = payload byte length (excluding this 32-byte header)
 *                u32 crc32   = IEEE CRC-32 of payload[0..length-1]
 *                u32 rsv[4]  = 0
 *                u32 hcrc32  = IEEE CRC-32 of bytes [0..27]
 *   [32..]     Cartridge Pack payload:
 *                fm1_cart_header_t (magic "F1N1", version 1, count 1..16, entries[16])
 *                Concatenated raw iNES 1.0 ROM files (4-byte aligned offsets from payload start)
 */
#pragma once
#include <stdint.h>

#define FM1_CART_FLASH_BASE   0x00097000u
#define FM1_CART_FLASH_END    0x000E0000u
#define FM1_CART_FLASH_SIZE   (FM1_CART_FLASH_END - FM1_CART_FLASH_BASE) /* 292 KiB */
/* FM-1 XIP window maps physical flash 0x4000 at CPU 0x02000000 (felucca-bsp fm1_xip.h: FM1_XIP) */
#define FM1_CART_XIP_BASE     (0x02000000u + FM1_CART_FLASH_BASE - 0x4000u)

#define FM1_RES_MAGIC         0x31534552u /* "RES1" */
#define FM1_RES_HEAD_SIZE     32u
#define FM1_CART_MAGIC        0x314E3146u /* "F1N1" */
#define FM1_CART_VERSION      1u
#define FM1_CART_MAX_GAMES    16u
#define FM1_CART_TITLE_LEN    24u

#define FM1_CART_MAX_PAYLOAD  (FM1_CART_FLASH_SIZE - FM1_RES_HEAD_SIZE)

/* WebMIDI SysEx protocol constants (compatible with fm1ota.js / fm1_resources.py):
 *   cmd 0x44: [u32 payload_len, u32 payload_crc32] -> device pulls payload via cmd 0x30 reads
 *             and finishes by reading 0xC0000000 (RES_OK) or 0xCF000000 | err (RES_FAIL).
 *   cmd 0x45: [] -> device replies [u8 version, u8 count, u16 max_kb, u32 used_bytes, u32 crc32]
 */
#define FM1_MIDI_CMD_CART_SYNC   0x44u
#define FM1_MIDI_CMD_CART_INFO   0x45u
#define FM1_MIDI_CMD_CART_ENTRY  0x46u
#define FM1_MIDI_CMD_CART_READ   0x47u
#define FM1_MIDI_CMD_CART_CLEAR  0x48u
#define FM1_CART_SYNC_OK         0xC0000000u
#define FM1_CART_SYNC_FAIL       0xCF000000u

typedef struct {
    char     title[FM1_CART_TITLE_LEN]; /* NUL-terminated ASCII title */
    uint32_t offset;                    /* byte offset from start of payload (after 32B RES1 head) */
    uint32_t size;                      /* raw .nes ROM byte size */
    uint32_t crc32;                     /* IEEE CRC-32 of ROM bytes */
    uint8_t  mapper;                    /* iNES mapper number (0, 2, 3, ...) */
    uint8_t  flags;                     /* bit 0: vertical mirror, bit 1: CHR RAM */
    uint16_t reserved;
} fm1_cart_entry_t;

typedef struct {
    uint32_t         magic;
    uint16_t         version;
    uint16_t         count;
    uint32_t         total_bytes;
    uint32_t         reserved;
    fm1_cart_entry_t entries[FM1_CART_MAX_GAMES];
} fm1_cart_header_t;

typedef struct {
    uint8_t  valid;
    uint8_t  count;
    uint32_t payload_len;
    uint32_t payload_crc;
    const uint8_t *payload_ptr;
    fm1_cart_header_t hdr;
} fm1_cart_state_t;

static uint32_t fm1_cart_rd32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void fm1_cart_wr32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

static uint32_t fm1_cart_crc32_step(uint32_t crc, const uint8_t *p, uint32_t n)
{
    uint32_t i, b;
    crc = ~crc;
    for (i = 0; i < n; i++) {
        crc ^= p[i];
        for (b = 0; b < 8u; b++)
            crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t)(-(int32_t)(crc & 1u)));
    }
    return ~crc;
}

static uint32_t fm1_cart_crc32(const uint8_t *p, uint32_t n)
{
    return fm1_cart_crc32_step(0u, p, n);
}

/* Validate a complete RES1 + F1N1 cartridge region in memory/XIP.
 * Returns 0 on success, negative error code on invalid/empty flash. */
static int fm1_cart_parse(const uint8_t *region, uint32_t region_cap, fm1_cart_state_t *out)
{
    uint32_t magic, plen, pcrc, hcrc, i;
    const uint8_t *pay;
    const fm1_cart_header_t *ch;

    out->valid = 0;
    out->count = 0;
    out->payload_len = 0;
    out->payload_crc = 0;
    out->payload_ptr = 0;

    if (!region || region_cap < FM1_RES_HEAD_SIZE + sizeof(fm1_cart_header_t))
        return -1;

    magic = fm1_cart_rd32(region + 0u);
    plen  = fm1_cart_rd32(region + 4u);
    pcrc  = fm1_cart_rd32(region + 8u);
    hcrc  = fm1_cart_rd32(region + 28u);

    if (magic != FM1_RES_MAGIC)
        return -2;
    if (fm1_cart_crc32(region, 28u) != hcrc)
        return -3;
    if (plen < sizeof(fm1_cart_header_t) || plen > region_cap - FM1_RES_HEAD_SIZE)
        return -4;

    pay = region + FM1_RES_HEAD_SIZE;
    if (fm1_cart_crc32(pay, plen) != pcrc)
        return -5;

    ch = (const fm1_cart_header_t *)pay;
    if (ch->magic != FM1_CART_MAGIC || ch->version != FM1_CART_VERSION)
        return -6;
    if (ch->count == 0u || ch->count > FM1_CART_MAX_GAMES)
        return -7;
    if (ch->total_bytes != plen)
        return -8;

    for (i = 0; i < ch->count; i++) {
        const fm1_cart_entry_t *e = &ch->entries[i];
        if (e->size < 16u || e->offset < sizeof(fm1_cart_header_t))
            return -9;
        if (e->offset > plen || e->size > plen - e->offset)
            return -10;
        /* Verify iNES magic "NES\x1A" */
        if (pay[e->offset] != 'N' || pay[e->offset + 1u] != 'E' ||
            pay[e->offset + 2u] != 'S' || pay[e->offset + 3u] != 0x1Au)
            return -11;
    }

    out->hdr = *ch;
    for (i = 0; i < out->hdr.count; i++)
        out->hdr.entries[i].title[FM1_CART_TITLE_LEN - 1u] = '\0';
    out->valid = 1;
    out->count = (uint8_t)ch->count;
    out->payload_len = plen;
    out->payload_crc = pcrc;
    out->payload_ptr = pay;
    return 0;
}

static const uint8_t *fm1_cart_rom_ptr(const fm1_cart_state_t *st, uint32_t idx, uint32_t *size_out)
{
    if (!st || !st->valid || idx >= st->count)
        return 0;
    if (size_out)
        *size_out = st->hdr.entries[idx].size;
    return st->payload_ptr + st->hdr.entries[idx].offset;
}
