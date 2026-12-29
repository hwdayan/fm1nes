/* SPDX-License-Identifier: MPL-2.0 */
/* Host unit tests for fm1-nes-multi cart_pack.h and UI font bounds.
 * Build & run: cc -std=c11 -O1 -Wall -Wextra -Werror tests/test_cart_pack.c -o /tmp/test_cart_pack && /tmp/test_cart_pack */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/cart_pack.h"

static uint8_t region_buf[FM1_CART_FLASH_SIZE];

static void build_valid_pack(void)
{
    fm1_cart_header_t hdr;
    uint8_t rom1[32];
    uint8_t rom2[48];
    uint32_t off1, off2, plen, pcrc;

    memset(region_buf, 0xFF, sizeof(region_buf));
    memset(&hdr, 0, sizeof(hdr));
    memset(rom1, 0x11, sizeof(rom1));
    memset(rom2, 0x22, sizeof(rom2));
    rom1[0] = 'N'; rom1[1] = 'E'; rom1[2] = 'S'; rom1[3] = 0x1A;
    rom2[0] = 'N'; rom2[1] = 'E'; rom2[2] = 'S'; rom2[3] = 0x1A;

    off1 = (uint32_t)sizeof(fm1_cart_header_t);
    off2 = off1 + (uint32_t)sizeof(rom1);
    plen = off2 + (uint32_t)sizeof(rom2);

    hdr.magic = FM1_CART_MAGIC;
    hdr.version = FM1_CART_VERSION;
    hdr.count = 2;
    hdr.total_bytes = plen;

    strcpy(hdr.entries[0].title, "SUPER MARIO");
    hdr.entries[0].offset = off1;
    hdr.entries[0].size = sizeof(rom1);
    hdr.entries[0].crc32 = fm1_cart_crc32(rom1, sizeof(rom1));
    hdr.entries[0].mapper = 0;

    strcpy(hdr.entries[1].title, "BALLOON FIGHT");
    hdr.entries[1].offset = off2;
    hdr.entries[1].size = sizeof(rom2);
    hdr.entries[1].crc32 = fm1_cart_crc32(rom2, sizeof(rom2));
    hdr.entries[1].mapper = 0;

    memcpy(region_buf + FM1_RES_HEAD_SIZE, &hdr, sizeof(hdr));
    memcpy(region_buf + FM1_RES_HEAD_SIZE + off1, rom1, sizeof(rom1));
    memcpy(region_buf + FM1_RES_HEAD_SIZE + off2, rom2, sizeof(rom2));

    pcrc = fm1_cart_crc32(region_buf + FM1_RES_HEAD_SIZE, plen);
    memset(region_buf, 0, FM1_RES_HEAD_SIZE);
    fm1_cart_wr32(region_buf + 0, FM1_RES_MAGIC);
    fm1_cart_wr32(region_buf + 4, plen);
    fm1_cart_wr32(region_buf + 8, pcrc);
    fm1_cart_wr32(region_buf + 28, fm1_cart_crc32(region_buf, 28));
}

int main(void)
{
    fm1_cart_state_t st;
    uint32_t sz = 0;
    const uint8_t *p;

    /* 1. Standard IEEE CRC-32 check vector "123456789" -> 0xCBF43926 */
    assert(fm1_cart_crc32((const uint8_t *)"123456789", 9) == 0xCBF43926u);

    /* 2. Empty erased flash must be rejected cleanly */
    memset(region_buf, 0xFF, sizeof(region_buf));
    assert(fm1_cart_parse(region_buf, sizeof(region_buf), &st) == -2);
    assert(st.valid == 0);

    /* 3. Valid 2-game pack parses cleanly */
    build_valid_pack();
    assert(fm1_cart_parse(region_buf, sizeof(region_buf), &st) == 0);
    assert(st.valid == 1);
    assert(st.count == 2);
    assert(strcmp(st.hdr.entries[0].title, "SUPER MARIO") == 0);
    assert(strcmp(st.hdr.entries[1].title, "BALLOON FIGHT") == 0);
    p = fm1_cart_rom_ptr(&st, 1, &sz);
    assert(p != NULL && sz == 48 && p[0] == 'N' && p[3] == 0x1A && p[4] == 0x22);

    /* 4. Single bit flip in payload rejected by CRC-32 */
    region_buf[FM1_RES_HEAD_SIZE + sizeof(fm1_cart_header_t) + 10] ^= 0x01;
    assert(fm1_cart_parse(region_buf, sizeof(region_buf), &st) == -5);
    assert(st.valid == 0);

    /* 5. Header corruption rejected by header CRC-32 */
    build_valid_pack();
    region_buf[4] ^= 0x01;
    assert(fm1_cart_parse(region_buf, sizeof(region_buf), &st) == -3);

    printf("test_cart_pack: ALL PASSED (max cart payload = %u KiB)\n",
           (unsigned)(FM1_CART_MAX_PAYLOAD / 1024u));
    return 0;
}
