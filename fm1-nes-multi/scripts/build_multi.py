#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Build fm1-nes-multi (app.bin + PeakRacing/nes + felucca-bsp ota.bin + .fwsc package).

Audits:
  - loader.elf lives 100% in SRAM (zero XIP sections, zero XIP calls/branches)
  - app.elf .ram_text (flash driver) contains zero calls or direct branches into XIP
  - app.bin starts at 0x02000120 and fits inside APP_SLOT (0x8DFBC)
"""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
sys.path.insert(0, str(HERE))
import fm1pkg_make  # noqa: E402
import lz4blk  # noqa: E402

APP_XIP = 0x02000120
LOADER_LOAD = 0x01C0A800
LOADER_NAME = b"usb_hid_ota.bin"
DEFAULT_PRODUCT = "FM-1_7500003"


def run(cmd, capture=False):
    res = subprocess.run(list(map(str, cmd)), capture_output=capture, text=capture, check=True)
    return res.stdout if capture else ""


def crc16(data, c=0):
    for b in data:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) if (c & 0x8000) else (c << 1)
        c &= 0xFFFF
    return c


def ldr_head(dcrc, a, b, attr, name):
    body = struct.pack("<HIIBBH16s", dcrc, a, b, attr, 0, 0, name)
    return struct.pack("<H", crc16(body)) + body


def ldr_wrap(image):
    blocks = bytearray()
    for i in range(0, len(image), 4096):
        raw = image[i:i + 4096]
        comp = lz4blk.compress(raw)
        if len(comp) > 4096 or lz4blk.decompress(comp) != raw:
            raise SystemExit(f"loader block {i // 4096} failed LZ4 round-trip")
        blocks += struct.pack("<II", len(comp), len(raw)) + comp
    inner = ldr_head(crc16(image), len(image), LOADER_LOAD, 0, LOADER_NAME)
    body = inner + bytes(blocks)
    return ldr_head(crc16(body), 0x20, len(body), 0x41, LOADER_NAME) + body


def build_loader(tc: Path, bsp: Path, out: Path) -> Path:
    ldr_dir = out / "loader"
    ldr_dir.mkdir(parents=True, exist_ok=True)
    cc = [tc / "pi32v2/bin/clang", "-target", "pi32v2"]
    flags = [
        "-Os", "-ffunction-sections", "-fno-builtin",
        "-Wall", "-Werror", "-Wno-unused-function",
        "-DLDR_SLOT_SWITCH=1",
        f"-I{bsp / 'chip'}", f"-I{bsp / 'boards/fm1'}",
    ]
    run([*cc, "-c", bsp / "loader/crt0_ldr.S", "-o", ldr_dir / "crt0_ldr.o"])
    run([*cc, *flags, "-c", bsp / "loader/loader.c", "-o", ldr_dir / "loader.o"])
    elf = ldr_dir / "loader.elf"
    run([tc / "pi32v2/bin/ld", "--gc-sections", "-e", "_start", "-T", bsp / "loader/loader.ld",
         ldr_dir / "crt0_ldr.o", ldr_dir / "loader.o", "-o", elf])

    hdr = run([tc / "common/bin/objdump", "-h", elf], capture=True)
    for ln in hdr.splitlines():
        p = ln.split()
        if len(p) > 4 and p[1].startswith(".") and int(p[2], 16) > 0 and int(p[3], 16) >= 0x02000000:
            raise SystemExit(f"AUDIT FAIL: loader section {p[1]} at 0x{p[3]} is in XIP!")

    dis = run([tc / "common/bin/objdump", "-d", "-mcpu=r3", "-mattr=+fprev1", elf], capture=True)
    for ln in dis.splitlines():
        if re.search(r"\b(?:call|goto)\b", ln):
            m = re.search(r": ([0-9a-f]+) >", ln)
            if m and not (0x01C00000 <= int(m.group(1), 16) < 0x01C80000):
                raise SystemExit(f"AUDIT FAIL: loader jumps outside RAM: {ln}")

    raw_bin = ldr_dir / "loader.bin"
    run([tc / "common/bin/objcopy", "-O", "binary", "-j", ".text", elf, raw_bin])
    img = raw_bin.read_bytes()
    if not img or len(img) > 0x14000:
        raise SystemExit(f"loader.bin invalid size: {len(img)}")
    ota_path = ldr_dir / "ota.bin"
    ota_path.write_bytes(ldr_wrap(img))
    print(f"[OK] loader: raw={len(img)} B, ota.bin={ota_path.stat().st_size} B (100% SRAM audited)")
    return ota_path


def build_app(tc: Path, bsp: Path, peak_nes: Path, out: Path) -> Path:
    app_dir = out / "app"
    app_dir.mkdir(parents=True, exist_ok=True)
    cc = [tc / "pi32v2/bin/clang", "-target", "pi32v2"]
    inc_flags = [
        f"-I{PROJ / 'src/nes_shim'}",
        f"-I{peak_nes / 'inc'}",
        f"-I{bsp / 'chip'}",
        f"-I{bsp / 'boards/fm1'}",
        f"-I{PROJ / 'src'}",
    ]
    app_flags = [
        "-Os", "-ffunction-sections", "-fno-builtin",
        "-Wall", "-Werror", "-Wno-unused-function",
        *inc_flags,
    ]
    nes_flags = [
        "-O2", "-ffunction-sections", "-fno-builtin",
        "-Wall", "-Wno-unused-function", "-Wno-unused-variable",
        *inc_flags,
    ]
    run([*cc, "-c", bsp / "chip/crt0.S", "-o", app_dir / "crt0.o"])
    run([*cc, "-c", bsp / "chip/fm1_vec.S", "-o", app_dir / "vec.o"])
    run([*cc, "-c", bsp / "chip/fm1_isr.S", "-o", app_dir / "isr.o"])
    run([*cc, *app_flags, "-c", PROJ / "src/main.c", "-o", app_dir / "main.o"])

    # Compile PeakRacing/nes core (Apache-2.0): CPU + PPU + main loop (APU is our 32-bit nes_apu_jam.h)
    nes_objs = []
    for name in ("nes.c", "nes_cpu.c", "nes_ppu.c"):
        obj = app_dir / (name + ".o")
        run([*cc, *nes_flags, "-c", peak_nes / "src" / name, "-o", obj])
        nes_objs.append(obj)

    elf = app_dir / "fm1-nes-multi.elf"
    run([tc / "pi32v2/bin/ld", "--gc-sections", "-e", "_start", "-T", PROJ / "app.ld",
         app_dir / "crt0.o", app_dir / "vec.o", app_dir / "isr.o", app_dir / "main.o", *nes_objs,
         "-o", elf])

    # Audit .ram_text for zero XIP calls/branches
    ram_dis = run([tc / "common/bin/objdump", "-d", "-mcpu=r3", "-mattr=+fprev1", "-j", ".ram_text", elf], capture=True)
    for ln in ram_dis.splitlines():
        if re.search(r"\b(?:call|goto)\b", ln):
            m = re.search(r": ([0-9a-f]+) >", ln)
            if m and not (0x01C00000 <= int(m.group(1), 16) < 0x01C80000):
                raise SystemExit(f"AUDIT FAIL: .ram_text jumps outside RAM: {ln}")

    run([tc / "common/bin/objcopy", "-O", "binary", "-j", ".text", elf, app_dir / "text.bin"])
    run([tc / "common/bin/objcopy", "-O", "binary", "-j", ".data", elf, app_dir / "data.bin"])
    run([tc / "common/bin/objcopy", "-O", "binary", "-j", ".ram_text", elf, app_dir / "rt.bin"])

    syms = run([tc / "common/bin/objdump", "-t", elf], capture=True)
    start = int(re.search(r"^([0-9a-f]+) .*\s_start$", syms, re.M).group(1), 16)
    load = int(re.search(r"^([0-9a-f]+) .*\s_data_load$", syms, re.M).group(1), 16)
    rt_load = int(re.search(r"^([0-9a-f]+) .*\s_rt_load$", syms, re.M).group(1), 16)
    bss_end = int(re.search(r"^([0-9a-f]+) .*\s_bss_end$", syms, re.M).group(1), 16)
    assert start == APP_XIP, f"_start={hex(start)} != {hex(APP_XIP)}"

    img = bytearray((app_dir / "text.bin").read_bytes())
    data = (app_dir / "data.bin").read_bytes()
    rt = (app_dir / "rt.bin").read_bytes()
    for at, part in sorted([(rt_load, rt), (load, data)]):
        if part:
            assert at - APP_XIP >= len(img), "sections overlap"
            img += b"\xff" * (at - APP_XIP - len(img)) + part
    img += b"\xff" * (-len(img) % 4)
    if len(img) > fm1pkg_make.APP_SLOT:
        raise SystemExit(f"app.bin too large: {len(img)} > {fm1pkg_make.APP_SLOT}")

    app_bin = out / "fm1-nes-multi.bin"
    app_bin.write_bytes(img)
    ram_used = bss_end - 0x01C08000
    print(f"[OK] app: {len(img)} B ({len(img)/1024:.1f} KiB / {fm1pkg_make.APP_SLOT/1024:.1f} KiB), "
          f"RAM={ram_used/1024:.1f} KiB / 368.0 KiB, bss_end={hex(bss_end)} (.ram_text audited)")
    return app_bin


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toolchain", type=Path, default=Path(os.environ.get("JIELI_TOOLCHAIN", "/opt/jieli")))
    ap.add_argument("--bsp", type=Path, required=True, help="Path to felucca-bsp checkout")
    ap.add_argument("--peak-nes", type=Path, required=True, help="Path to PeakRacing/nes checkout")
    ap.add_argument("--sdk", type=Path, required=True, help="Path to JieLi AC79 SDK checkout")
    ap.add_argument("--out", type=Path, default=PROJ / "build")
    ap.add_argument("--product", default=DEFAULT_PRODUCT)
    ap.add_argument("--res", type=Path, default=None, help="Optional RES1 cartridge pack to bundle inside .fwsc")
    a = ap.parse_args()

    if a.out.exists():
        shutil.rmtree(a.out)
    a.out.mkdir(parents=True, exist_ok=True)

    ota_bin = build_loader(a.toolchain, a.bsp, a.out)
    app_bin = build_app(a.toolchain, a.bsp, a.peak_nes, a.out)

    fm1pkg_make.SDK = a.sdk
    flash = fm1pkg_make.flash_image(app_bin.read_bytes(), fm1pkg_make.KEY)
    res_bytes = a.res.read_bytes() if a.res else None
    pkg = fm1pkg_make.ufw(flash, ota_bin.read_bytes(), a.product, res=res_bytes, res_base=0x97000 if res_bytes else 0)
    fwsc_path = a.out / "fm1-nes-multi.fwsc"
    fwsc_path.write_bytes(pkg)
    print(f"[OK] package: {fwsc_path} ({len(pkg)} B, product={a.product})")


if __name__ == "__main__":
    main()
