#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
# Adapted from hugelton/felucca-bsp tools/fm1pkg.py
# (Copyright (C) 2026 Leo Kuroshita @kurogedelic, Hügelton Instruments).
"""Build and round-trip verify an M-VAVE FM-1 .fwsc package from app.bin + AC79 SDK files.

Intended for:
  1. Browser emulation in joakimeriksson/fm1-emu (drag-and-drop .fwsc).
  2. Safe flashing via M-Flasher in USB Download Mode (with m-bootloader installed).

Note: Because fm1-nes uses USB CDC (not USB-MIDI OTA), this packer embeds a tiny
non-executable placeholder ota.bin unless --ota is supplied. Always flash via
M-Flasher (USB Download Mode) after backing up your device and installing m-bootloader.
"""
import argparse
import os
import struct
from pathlib import Path

APP_SLOT = 0x8DFBC
FLASH_SIZE = 0x93000
DEFAULT_KEY = 0x980F
FLASH_HDR = bytes.fromhex("20022f104cc900f00f001010a4ff4e5d0b41e0cd781dc856417fb367cf9f")
UFW_CHIP = b"AC791N"


def _crc_table():
    table = []
    for i in range(256):
        c = i << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) if (c & 0x8000) else (c << 1)
        table.append(c & 0xFFFF)
    return table


_CRC_TABLE = _crc_table()


def crc16(data, crc=0):
    for b in data:
        crc = ((crc << 8) & 0xFFFF) ^ _CRC_TABLE[((crc >> 8) ^ b) & 0xFF]
    return crc


def enc(buf, off, size, key=0xFFFF):
    for i in range(size):
        buf[off + i] ^= key & 0xFF
        key = ((key << 1) ^ (0x1021 if (key & 0x8000) else 0)) & 0xFFFF


def sfc(buf, off, size, base, key):
    for i in range(0, size, 32):
        enc(buf, off + i, min(size - i, 32), key ^ ((off + i - base) >> 2))


def chipkey_decode(d):
    thesum = sum(d[:16]) & 0xFF
    thesum = 0xAA if thesum >= 0xE0 else 0x55 if thesum <= 0x10 else thesum
    return sum(1 << i for i in range(16) if (d[16 + i] ^ d[15 - i]) < thesum)


def entry(dcrc, offset, size, flags, resvd, index, name, fill=0xFF):
    if isinstance(name, bytes):
        nm = name
    else:
        nm = name.encode() + b"\0"
        nm = nm + bytes([fill]) * (16 - len(nm))
    body = struct.pack("<HIIBBH16s", dcrc, offset & 0xFFFFFFFF, size & 0xFFFFFFFF, flags, resvd, index, nm)
    return struct.pack("<H", crc16(body)) + body


def key_blob(key):
    d = bytearray([0x10] * 16) + bytearray(16)
    for i in range(16):
        d[16 + i] = d[15 - i] ^ (0x00 if ((key >> i) & 1) else 0xFF)
    assert chipkey_decode(bytes(d)) == key
    return bytes(d) + struct.pack("<H", crc16(d))


def find_sdk_file(sdk_root: Path, rel_candidates, filename_fallback):
    for rel in rel_candidates:
        p = sdk_root / rel
        if p.is_file():
            return p.read_bytes()
    for p in sorted((sdk_root / "cpu" / "wl82").rglob(filename_fallback)):
        if p.is_file():
            return p.read_bytes()
    raise SystemExit(f"pack_fwsc: could not find {filename_fallback} under {sdk_root}")


def build_flash_image(app: bytes, sdk_root: Path, key: int = DEFAULT_KEY) -> bytes:
    spl = find_sdk_file(sdk_root, ["cpu/wl82/tools/uboot.boot"], "uboot.boot")
    cfg_tool = find_sdk_file(sdk_root, ["cpu/wl82/tools/cfg_tool.bin"], "cfg_tool.bin")
    eq = find_sdk_file(sdk_root, ["cpu/wl82/tools/cfg/eq_cfg_hw.bin", "cpu/wl82/tools/eq_cfg_hw.bin"], "eq_cfg_hw.bin")
    return build_flash_image_from_parts(app, spl, cfg_tool, eq, key)


def build_flash_image_from_parts(app: bytes, spl: bytes, cfg_tool: bytes, eq: bytes, key: int = DEFAULT_KEY) -> bytes:
    isd = key_blob(key) + b"[FM1NES]\r\n"
    f = bytearray(b"\xFF" * FLASH_SIZE)

    spl_off = 0xA0
    isd_off = spl_off + len(spl)
    if isd_off + len(isd) > 0x4000:
        raise SystemExit(f"SPL + isd_config exceeds 0x4000 ({isd_off + len(isd)})")
    f[spl_off:spl_off + len(spl)] = spl
    f[isd_off:isd_off + len(isd)] = isd

    top = (
        entry(crc16(spl), spl_off, len(spl), 0x00, 0x00, 0, "uboot.boot")
        + entry(crc16(isd), isd_off, len(isd), 0x02, 0x80, 0, "isd_config.ini")
        + entry(0xFFFF, 0x4000, 0xFFFFFFFF, 0x81, 0xFF, 0, "app_dir_head")
        + entry(0xFFFF, 0xFF000, 0x1000, 0x12, 0x01, 0xFFFF, "key_mac")
    )
    hdr = struct.pack("<H", crc16(FLASH_HDR)) + FLASH_HDR
    head = bytearray(hdr + top)
    for o in range(0, len(head), 32):
        enc(head, o, 32)
    f[0:len(head)] = head

    if len(app) > APP_SLOT:
        raise SystemExit(f"app.bin is {len(app)} B, exceeds slot {APP_SLOT} B")
    padded_app = app + b"\xFF" * (APP_SLOT - len(app))
    blk = 0x120 + APP_SLOT + len(cfg_tool)
    area = bytearray(b"\xFF" * blk)
    area[0x120:0x120 + APP_SLOT] = padded_app
    area[0x120 + APP_SLOT:blk] = cfg_tool

    ents = [
        entry(crc16(padded_app), 0x120, APP_SLOT, 0x82, 0xFF, 0, "app.bin"),
        entry(crc16(cfg_tool), 0x120 + APP_SLOT, len(cfg_tool), 0x82, 0xFF, 0, "cfg_tool.bin"),
        entry(0xFFFF, 0x93000, 352256, 0x12, 0x80, 0, bytes.fromhex("564d00ffffffffffffffffff00800000")),
        entry(0xFFFF, 0, FLASH_SIZE, 0x92, 0x82, 0, bytes.fromhex("5052435400ffffffffffffff434f4445")),
        entry(0xFFFF, 0xE9000, 0x1000, 0x92, 0x80, 0, bytes.fromhex("4254494600ffffffffffffff4155544f")),
        entry(0xFFFF, 0xEA000, 0x12000, 0x92, 0x81, 1, "USR"),
    ]
    area[32:32 + len(b"".join(ents))] = b"".join(ents)
    area[0:32] = entry(crc16(area[32:blk]), 0x02000120, blk, 0x83, 0xFF, 0, "app_area_head")

    eq_e = entry(crc16(eq), 0x40, len(eq), 0x82, 0xFF, 1, "eq_cfg_hw.bin")
    cfg_body = eq_e + eq
    cfg = entry(crc16(cfg_body), 0x20, 0x20 + len(cfg_body), 0x83, 0xFF, 1, "cfg") + cfg_body

    region = bytearray(area + cfg)
    sfc(region, 0, len(region), 0, key)
    f[0x4000:0x4000 + len(region)] = region
    return bytes(f)


def build_fwsc(flash: bytes, ota: bytes, product: str) -> bytes:
    files = [(0, "flash.bin", flash), (100, "ota.bin", ota)]
    off = 0x400
    ents = []
    for i, (typ, name, d) in enumerate(files):
        off = (off + 0xFF) & ~0xFF
        e = bytearray(0x50)
        struct.pack_into("<HHHHIII", e, 0, typ, i, crc16(d), 0, off, len(d), (len(d) + 31) & ~31)
        e[0x40:0x40 + len(name)] = name.encode()
        ents.append((e, off, d))
        off += len(d)
    total = off

    hdr = bytearray(0x40)
    struct.pack_into("<IH", hdr, 4, total, len(files))
    struct.pack_into("<HHH", hdr, 10, 0x0004, 0x0200, 0)
    hdr[16:16 + len(UFW_CHIP)] = UFW_CHIP

    lst = bytearray()
    for e, _, _ in ents:
        x = bytearray(e)
        enc(x, 0, 0x50)
        lst += x

    struct.pack_into("<H", hdr, 2, crc16(lst))
    struct.pack_into("<H", hdr, 0, crc16(hdr[2:0x40]))
    enc(hdr, 0, 0x40)

    logical = bytearray(b"\xFF" * total)
    logical[0:0x40] = hdr
    logical[0x40:0x40 + len(lst)] = lst
    for _, o, d in ents:
        logical[o:o + len(d)] = d

    if len(product) > 20 or any(((ord(c) + i + 1) & 0xFF) == 0x7D for i, c in enumerate(product)):
        raise SystemExit(f"Invalid product string: {product!r}")

    raw = bytearray()
    for i in range(20):
        ch = product[i] if i < len(product) else None
        m = ((ord(ch) + i + 1) & 0xFF) if ch else 0x7D
        raw += logical[i * 0x2F:(i + 1) * 0x2F] + bytes([m])
    raw += logical[20 * 0x2F:]
    return bytes(raw)


def verify_fwsc(fwsc_bytes: bytes, expected_app: bytes, expected_product: str, expected_key: int = DEFAULT_KEY):
    """Independent round-trip parser to prove .fwsc integrity before shipping."""
    # 1. Strip 20 marker bytes and recover product string
    logical = bytearray()
    prod_chars = []
    for i in range(20):
        chunk = fwsc_bytes[i * 0x30:(i + 1) * 0x30]
        assert len(chunk) == 0x30
        logical += chunk[:0x2F]
        m = chunk[0x2F]
        if m != 0x7D:
            prod_chars.append(chr((m - i - 1) & 0xFF))
    logical += fwsc_bytes[20 * 0x30:]
    got_product = "".join(prod_chars)
    assert got_product == expected_product, f"Product mismatch: {got_product!r} != {expected_product!r}"

    # 2. Decrypt UFW header and verify CRCs
    hdr = bytearray(logical[0:0x40])
    enc(hdr, 0, 0x40)
    hcrc, lcrc, total, nfiles = struct.unpack_from("<HHIH", hdr, 0)
    assert crc16(hdr[2:0x40]) == hcrc, "UFW header CRC mismatch"
    assert total == len(logical) and nfiles == 2, f"Unexpected UFW layout: total={total}, nfiles={nfiles}"
    assert hdr[16:16 + len(UFW_CHIP)] == UFW_CHIP, "UFW chip mismatch"

    lst_enc = logical[0x40:0x40 + nfiles * 0x50]
    assert crc16(lst_enc) == lcrc, "UFW entry list CRC mismatch"

    flash = None
    for i in range(nfiles):
        e = bytearray(lst_enc[i * 0x50:(i + 1) * 0x50])
        enc(e, 0, 0x50)
        typ, idx, dcrc, _, off, size, _ = struct.unpack_from("<HHHHIII", e, 0)
        name = e[0x40:0x50].split(b"\0")[0].decode()
        blob = bytes(logical[off:off + size])
        assert crc16(blob) == dcrc, f"UFW file CRC mismatch: {name}"
        if name == "flash.bin":
            flash = blob
    assert flash is not None and len(flash) == FLASH_SIZE

    # 3. Verify JLFS top directory, chip key, and SFC-decrypted app.bin
    top = bytearray(flash[:0xA0])
    for o in range(0, 0xA0, 32):
        enc(top, o, 32)
    assert crc16(top[2:32]) == struct.unpack_from("<H", top, 0)[0], "Flash header CRC mismatch"
    isd_entry = struct.unpack_from("<HHIIBBH16s", top, 64)
    assert crc16(top[66:96]) == isd_entry[0], "isd_config entry CRC mismatch"
    isd_blob = flash[isd_entry[2]:isd_entry[2] + isd_entry[3]]
    assert chipkey_decode(isd_blob[:32]) == expected_key, "Chip key round-trip mismatch"

    area_hdr = bytearray(flash[0x4000:0x4020])
    sfc(area_hdr, 0, 32, 0, expected_key)
    ah = struct.unpack_from("<HHIIBBH16s", area_hdr, 0)
    assert crc16(area_hdr[2:32]) == ah[0] and ah[2] == 0x02000120, "app_area_head invalid"

    area = bytearray(flash[0x4000:0x4000 + ah[3]])
    sfc(area, 0, len(area), 0, expected_key)
    assert crc16(area[32:]) == ah[1], "app_area body CRC mismatch"
    app_ent = struct.unpack_from("<HHIIBBH16s", area, 32)
    assert crc16(area[34:64]) == app_ent[0], "app.bin entry CRC mismatch"
    recovered = bytes(area[app_ent[2]:app_ent[2] + app_ent[3]])
    assert crc16(recovered) == app_ent[1], "app.bin payload CRC mismatch"
    assert recovered[:len(expected_app)] == expected_app, "app.bin bytes mismatch"
    return {"product": got_product, "fwsc_bytes": len(fwsc_bytes), "app_bytes": len(expected_app), "key": hex(expected_key)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--app", type=Path, required=True, help="Compiled fm1-usb-diag.app.bin")
    ap.add_argument("--sdk", type=Path, default=Path(os.environ.get("FM1_SDK_DIR", ".deps/ac79-sdk")), help="AC79 SDK root")
    ap.add_argument("--ota", type=Path, help="Optional ota.bin (defaults to safe 64-byte marker for M-Flasher/fm1-emu use)")
    ap.add_argument("--out", type=Path, required=True, help="Output .fwsc path")
    ap.add_argument("--product", default="FM-1_900", help="FM-1 product identity (default FM-1_900)")
    ap.add_argument("--key", type=lambda s: int(s, 0), default=DEFAULT_KEY)
    ap.add_argument("--verify", action="store_true", help="Run full round-trip verification after writing")
    a = ap.parse_args()

    app_bytes = a.app.read_bytes()
    ota_bytes = a.ota.read_bytes() if a.ota else (b"FM1-NES-USE-MFLASHER-DOWNLOAD-MODE\0" + b"\xFF" * 29)
    flash = build_flash_image(app_bytes, a.sdk, a.key)
    fwsc = build_fwsc(flash, ota_bytes, a.product)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_bytes(fwsc)
    print(f"Wrote {a.out} ({len(fwsc)} bytes, product={a.product}, app={len(app_bytes)} bytes)")
    if a.verify:
        info = verify_fwsc(fwsc, app_bytes, a.product, a.key)
        print("Verified .fwsc round-trip:", info)


if __name__ == "__main__":
    main()
