#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Generate a tiny, 100% original 24,592-byte NROM-128 .nes demo ROM (src/demo_rom.h).

The demo ROM runs a real 6502 loop on NES hardware/emulators:
  - Draws a colorful animated scrolling retro tile grid on the PPU
  - Plays a cheerful 8-bit chiptune loop on Pulse 1 (melody), Pulse 2 (harmony),
    Triangle (bass), and Noise (rhythm) so users can test gameplay & JAM LED piano mode
    immediately out of the box before syncing their own .nes files!
"""
import argparse
from pathlib import Path

# NTSC NES Pulse period = round(1789773 / (16 * freq) - 1)
# C4=261.63(427), D4=293.66(380), E4=329.63(338), F4=349.23(319),
# G4=392.00(284), A4=440.00(253), B4=493.88(225), C5=523.25(213),
# D5=587.33(190), E5=659.25(169), G5=783.99(142)
P1_NOTES = [
    338, 338, 338, 427, 338, 284, 569, 427,  # E4 E4 E4 C4 E4 G4 G3 C4
    284, 338, 253, 225, 253, 284, 213, 190,  # G4 E4 A4 B4 A4 G4 C5 D5
    169, 213, 253, 284, 253, 338, 380, 427,  # E5 C5 A4 G4 A4 E4 D4 C4
    338, 284, 213, 169, 190, 213, 284, 338,  # E4 G4 C5 E5 D5 C5 G4 E4
]
P2_NOTES = [
    427, 427, 427, 508, 427, 338, 677, 508,
    338, 427, 319, 284, 319, 338, 253, 225,
    213, 253, 319, 338, 319, 427, 452, 508,
    427, 338, 253, 213, 225, 253, 338, 427,
]
# Triangle period is half of Pulse for same pitch (Triangle plays 1 octave lower -> same period = 1 octave below!)
TRI_NOTES = [
    427, 427, 338, 338, 284, 284, 427, 427,
    319, 319, 284, 284, 253, 253, 284, 284,
    427, 427, 338, 338, 319, 319, 284, 284,
    253, 253, 284, 284, 427, 427, 427, 427,
]


class Asm6502:
    def __init__(self, org=0xC000):
        self.org = org
        self.buf = bytearray()
        self.labels = {}
        self.fixups = []

    @property
    def pc(self):
        return self.org + len(self.buf)

    def label(self, name):
        self.labels[name] = self.pc

    def emit(self, *bs):
        self.buf.extend(bs)

    def emit_abs(self, op, target):
        self.buf.append(op)
        if isinstance(target, str):
            self.fixups.append(("abs", len(self.buf), target))
            self.buf.extend((0, 0))
        else:
            self.buf.extend((target & 0xFF, (target >> 8) & 0xFF))

    def emit_rel(self, op, target):
        self.buf.append(op)
        self.fixups.append(("rel", len(self.buf), target))
        self.buf.append(0)

    def finish(self):
        for kind, pos, name in self.fixups:
            addr = self.labels[name]
            if kind == "abs":
                self.buf[pos] = addr & 0xFF
                self.buf[pos + 1] = (addr >> 8) & 0xFF
            else:
                delta = addr - (self.org + pos + 1)
                assert -128 <= delta <= 127, f"Branch out of range for {name}: {delta}"
                self.buf[pos] = delta & 0xFF
        return bytes(self.buf)


def build_demo_nes() -> bytes:
    header = bytes([
        ord("N"), ord("E"), ord("S"), 0x1A,
        1,  # 1x 16 KiB PRG-ROM
        1,  # 1x 8 KiB CHR-ROM
        1,  # Vertical mirroring, Mapper 0
        0,
        0, 0, 0, 0, 0, 0, 0, 0,
    ])

    a = Asm6502(0xC000)

    # Zero-page vars:
    # $00 = frame counter, $01 = note index (0..31), $02 = scroll_x, $03 = nmi flag
    a.label("reset")
    a.emit(0x78, 0xD8)              # SEI; CLD
    a.emit(0xA2, 0xFF, 0x9A)        # LDX #$FF; TXS
    a.emit(0xA9, 0x00)              # LDA #$00
    a.emit_abs(0x8D, 0x2000)        # STA PPUCTRL
    a.emit_abs(0x8D, 0x2001)        # STA PPUMASK
    a.emit(0x85, 0x00, 0x85, 0x01, 0x85, 0x02, 0x85, 0x03)

    # Wait 2 vblanks
    a.label("vb1")
    a.emit_abs(0x2C, 0x2002)        # BIT PPUSTATUS
    a.emit_rel(0x10, "vb1")         # BPL vb1
    a.label("vb2")
    a.emit_abs(0x2C, 0x2002)
    a.emit_rel(0x10, "vb2")

    # Load palette at $3F00
    a.emit_abs(0x2C, 0x2002)
    a.emit(0xA9, 0x3F); a.emit_abs(0x8D, 0x2006)
    a.emit(0xA9, 0x00); a.emit_abs(0x8D, 0x2006)
    a.emit(0xA2, 0x00)
    a.label("pal_loop")
    a.emit_abs(0xBD, "palette")     # LDA palette,X
    a.emit_abs(0x8D, 0x2007)        # STA PPUDATA
    a.emit(0xE8, 0xE0, 0x20)        # INX; CPX #$20
    a.emit_rel(0xD0, "pal_loop")

    # Fill nametable 0 ($2000..$23BF) with retro music-wave / checkerboard pattern
    a.emit_abs(0x2C, 0x2002)
    a.emit(0xA9, 0x20); a.emit_abs(0x8D, 0x2006)
    a.emit(0xA9, 0x00); a.emit_abs(0x8D, 0x2006)
    a.emit(0xA0, 0x00)              # LDY #0 (row 0..29)
    a.label("nt_row")
    a.emit(0xA2, 0x00)              # LDX #0 (col 0..31)
    a.label("nt_col")
    a.emit(0x8A)                    # TXA
    a.emit(0x45, 0x04)              # EOR $04 (dummy zero)
    a.emit(0x29, 0x03)              # AND #$03
    a.emit(0x18, 0x69, 0x01)        # CLC; ADC #1 (tiles 1..4)
    a.emit_abs(0x8D, 0x2007)        # STA PPUDATA
    a.emit(0xE8, 0xE0, 0x20)        # INX; CPX #32
    a.emit_rel(0xD0, "nt_col")
    a.emit(0xC8, 0xC0, 0x1E)        # INY; CPY #30
    a.emit_rel(0xD0, "nt_row")

    # Fill attribute table ($23C0..$23FF) with varied palettes
    a.emit(0xA2, 0x00)
    a.label("attr_loop")
    a.emit(0x8A, 0x29, 0x03)        # TXA; AND #3
    a.emit(0x0A, 0x0A)              # ASL; ASL
    a.emit(0x09, 0x55)              # ORA #$55
    a.emit_abs(0x8D, 0x2007)
    a.emit(0xE8, 0xE0, 0x40)
    a.emit_rel(0xD0, "attr_loop")

    # Enable APU channels: Pulse 1, Pulse 2, Triangle, Noise
    a.emit(0xA9, 0x0F); a.emit_abs(0x8D, 0x4015)
    a.emit(0xA9, 0x40); a.emit_abs(0x8D, 0x4017)  # Disable frame IRQ

    # Enable NMI + background rendering
    a.emit(0xA9, 0x80); a.emit_abs(0x8D, 0x2000)
    a.emit(0xA9, 0x0E); a.emit_abs(0x8D, 0x2001)

    # Main loop: wait for NMI each frame
    a.label("main_loop")
    a.emit(0xA5, 0x03)              # LDA nmi_flag
    a.emit_rel(0xF0, "main_loop")   # BEQ main_loop
    a.emit(0xA9, 0x00, 0x85, 0x03)  # nmi_flag = 0

    # Increment frame counter; play next note every 12 frames (~125 BPM 8th notes)
    a.emit(0xE6, 0x00)              # INC frame_cnt
    a.emit(0xA5, 0x00)
    a.emit(0xC9, 0x0C)              # CMP #12
    a.emit_rel(0xD0, "main_loop")
    a.emit(0xA9, 0x00, 0x85, 0x00)  # frame_cnt = 0

    # Trigger Pulse 1, Pulse 2, Triangle, Noise for step X = note_idx
    a.emit(0xA6, 0x01)              # LDX note_idx

    # Pulse 1 (50% duty, constant vol 10)
    a.emit(0xA9, 0xBA); a.emit_abs(0x8D, 0x4000)
    a.emit(0xA9, 0x00); a.emit_abs(0x8D, 0x4001)
    a.emit_abs(0xBD, "p1_lo"); a.emit_abs(0x8D, 0x4002)
    a.emit_abs(0xBD, "p1_hi"); a.emit(0x09, 0x28); a.emit_abs(0x8D, 0x4003)

    # Pulse 2 (25% duty, constant vol 7)
    a.emit(0xA9, 0x77); a.emit_abs(0x8D, 0x4004)
    a.emit(0xA9, 0x00); a.emit_abs(0x8D, 0x4005)
    a.emit_abs(0xBD, "p2_lo"); a.emit_abs(0x8D, 0x4006)
    a.emit_abs(0xBD, "p2_hi"); a.emit(0x09, 0x28); a.emit_abs(0x8D, 0x4007)

    # Triangle bass
    a.emit(0xA9, 0xFF); a.emit_abs(0x8D, 0x4008)
    a.emit_abs(0xBD, "tri_lo"); a.emit_abs(0x8D, 0x400A)
    a.emit_abs(0xBD, "tri_hi"); a.emit(0x09, 0x28); a.emit_abs(0x8D, 0x400B)

    # Noise hi-hat every 2nd step
    a.emit(0x8A, 0x29, 0x01)        # TXA; AND #1
    a.emit_rel(0xD0, "skip_hat")
    a.emit(0xA9, 0x16); a.emit_abs(0x8D, 0x400C)
    a.emit(0xA9, 0x03); a.emit_abs(0x8D, 0x400E)
    a.emit(0xA9, 0x10); a.emit_abs(0x8D, 0x400F)
    a.label("skip_hat")

    # Advance note_idx (0..31)
    a.emit(0xE8, 0x8A, 0x29, 0x1F, 0x85, 0x01)  # INX; TXA; AND #$1F; STA note_idx
    a.emit_abs(0x4C, "main_loop")

    # NMI: smooth scroll + set nmi_flag
    a.label("nmi")
    a.emit(0x48)                    # PHA
    a.emit(0xE6, 0x02)              # INC scroll_x
    a.emit_abs(0x2C, 0x2002)        # BIT PPUSTATUS
    a.emit(0xA5, 0x02); a.emit_abs(0x8D, 0x2005)  # scroll X
    a.emit(0xA9, 0x00); a.emit_abs(0x8D, 0x2005)  # scroll Y
    a.emit(0xA9, 0x01, 0x85, 0x03)  # nmi_flag = 1
    a.emit(0x68, 0x40)              # PLA; RTI

    a.label("irq")
    a.emit(0x40)                    # RTI

    a.label("palette")
    a.emit(
        0x0F, 0x21, 0x29, 0x30,  # BG0: deep navy, sky, mint, white
        0x0F, 0x16, 0x27, 0x38,  # BG1: coral, gold, cream
        0x0F, 0x14, 0x24, 0x34,  # BG2: violet, pink, pastel rose
        0x0F, 0x1A, 0x2A, 0x3A,  # BG3: forest, lime, soft mint
        0x0F, 0x16, 0x27, 0x30,
        0x0F, 0x16, 0x27, 0x30,
        0x0F, 0x16, 0x27, 0x30,
        0x0F, 0x16, 0x27, 0x30,
    )
    a.label("p1_lo"); a.emit(*(n & 0xFF for n in P1_NOTES))
    a.label("p1_hi"); a.emit(*((n >> 8) & 0x07 for n in P1_NOTES))
    a.label("p2_lo"); a.emit(*(n & 0xFF for n in P2_NOTES))
    a.label("p2_hi"); a.emit(*((n >> 8) & 0x07 for n in P2_NOTES))
    a.label("tri_lo"); a.emit(*(n & 0xFF for n in TRI_NOTES))
    a.label("tri_hi"); a.emit(*((n >> 8) & 0x07 for n in TRI_NOTES))

    code = a.finish()
    prg = bytearray(b"\xEA" * 16384)
    prg[0:len(code)] = code
    # 6502 vectors at $FFFA..$FFFF (offset 0x3FFA..0x3FFF in 16K PRG)
    for off, name in ((0x3FFA, "nmi"), (0x3FFC, "reset"), (0x3FFE, "irq")):
        addr = a.labels[name]
        prg[off] = addr & 0xFF
        prg[off + 1] = (addr >> 8) & 0xFF

    # 8 KiB CHR-ROM with 5 cute geometric music/retro tiles
    chr_rom = bytearray(8192)
    tiles = [
        # Tile 0: blank
        ([0] * 8, [0] * 8),
        # Tile 1: retro bordered block
        ([0x7E, 0x81, 0xA5, 0x81, 0x99, 0x81, 0x7E, 0x00],
         [0x00, 0x7E, 0x5A, 0x7E, 0x66, 0x7E, 0x00, 0x00]),
        # Tile 2: eighth-note music icon
        ([0x0C, 0x0E, 0x0B, 0x08, 0x38, 0x78, 0x30, 0x00],
         [0x04, 0x06, 0x05, 0x04, 0x18, 0x38, 0x10, 0x00]),
        # Tile 3: pixel star / sparkle
        ([0x18, 0x18, 0x7E, 0xFF, 0x7E, 0x18, 0x18, 0x00],
         [0x00, 0x18, 0x3C, 0x7E, 0x3C, 0x18, 0x00, 0x00]),
        # Tile 4: equalizer wave bar
        ([0x00, 0x00, 0x18, 0x3C, 0x7E, 0xFF, 0xFF, 0x00],
         [0x00, 0x18, 0x24, 0x42, 0x81, 0xFF, 0x7E, 0x00]),
    ]
    for tid, (p0, p1) in enumerate(tiles):
        base = tid * 16
        chr_rom[base:base + 8] = bytes(p0)
        chr_rom[base + 8:base + 16] = bytes(p1)

    rom = header + bytes(prg) + bytes(chr_rom)
    assert len(rom) == 24592
    return rom


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--header", type=Path, required=True)
    ap.add_argument("--nes", type=Path, default=None)
    a = ap.parse_args()

    rom = build_demo_nes()
    if a.nes:
        a.nes.parent.mkdir(parents=True, exist_ok=True)
        a.nes.write_bytes(rom)

    lines = [
        "/* SPDX-License-Identifier: MPL-2.0 */",
        "/* Auto-generated built-in 24,592-byte NROM-128 Chiptune Jam Demo ROM. */",
        "#pragma once",
        "#include <stdint.h>",
        f"#define FM1_DEMO_ROM_SIZE {len(rom)}u",
        "static const uint8_t FM1_DEMO_ROM[FM1_DEMO_ROM_SIZE] = {",
    ]
    for i in range(0, len(rom), 16):
        chunk = ", ".join(f"0x{b:02X}" for b in rom[i:i + 16])
        lines.append(f"    {chunk},")
    lines.append("};")
    a.header.parent.mkdir(parents=True, exist_ok=True)
    a.header.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Generated {a.header} ({len(rom)} bytes)")


if __name__ == "__main__":
    main()
