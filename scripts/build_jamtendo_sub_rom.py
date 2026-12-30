#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES side-scrolling homebrew cartridge:
  "Jamtendo: Yellow Submarine" (web/roms/jamtendo-sub.nes)
Features:
  - True 60 FPS hardware horizontal side-scrolling across 2 full Nametables ($2000 + $2400 = 512px loop!)
  - Giant Underwater Pineapple House, [Brick][?][Brick] + Sky Vine, Double Emerald Warp Pipes, Kelp Forests
  - Hero Yellow Submarine (4-way D-Pad + A Bubble Torpedo + B Turbo Boost)
  - Winged Reef Fish enemies, Spinning Golden Coins (+10 / +50 pts), Fixed 4-bubble pool
  - Pinned Sprite HUD (4-digit Score + 3 Hearts + blinking START/OVER prompt)
  - Genuine 4-channel NES APU Music (Pulse1 Lead + Pulse2 Harmony + Triangle Bass + Noise Drums)
Format: iNES 1.0, Mapper 0 (NROM-128: 16 KiB PRG-ROM + 8 KiB CHR-ROM = 24,592 bytes, Vertical Mirroring)
"""

import os
import struct

# ==============================================================================
# 1. TWO-PASS 6502 ASSEMBLER
# ==============================================================================
OPCODES = {
    ("LDA", "imm"): 0xA9, ("LDX", "imm"): 0xA2, ("LDY", "imm"): 0xA0,
    ("ADC", "imm"): 0x69, ("SBC", "imm"): 0xE9, ("AND", "imm"): 0x29,
    ("ORA", "imm"): 0x09, ("EOR", "imm"): 0x49, ("CMP", "imm"): 0xC9,
    ("CPX", "imm"): 0xE0, ("CPY", "imm"): 0xC0,
    ("LDA", "zp"):  0xA5, ("LDX", "zp"):  0xA6, ("LDY", "zp"):  0xA4,
    ("STA", "zp"):  0x85, ("STX", "zp"):  0x86, ("STY", "zp"):  0x84,
    ("ADC", "zp"):  0x65, ("SBC", "zp"):  0xE5, ("AND", "zp"):  0x25,
    ("ORA", "zp"):  0x05, ("EOR", "zp"):  0x45, ("CMP", "zp"):  0xC5,
    ("CPX", "zp"):  0xE4, ("CPY", "zp"):  0xC4, ("INC", "zp"):  0xE6,
    ("DEC", "zp"):  0xC6, ("ASL", "zp"):  0x06, ("LSR", "zp"):  0x46,
    ("ROL", "zp"):  0x26, ("ROR", "zp"):  0x66, ("BIT", "zp"):  0x24,
    ("LDA", "zpx"): 0xB5, ("LDY", "zpx"): 0xB4, ("STA", "zpx"): 0x95,
    ("STY", "zpx"): 0x94, ("ADC", "zpx"): 0x75, ("SBC", "zpx"): 0xF5,
    ("CMP", "zpx"): 0xD5, ("INC", "zpx"): 0xF6, ("DEC", "zpx"): 0xD6,
    ("LDX", "zpy"): 0xB6, ("STX", "zpy"): 0x96,
    ("LDA", "abs"): 0xAD, ("LDX", "abs"): 0xAE, ("LDY", "abs"): 0xAC,
    ("STA", "abs"): 0x8D, ("STX", "abs"): 0x8E, ("STY", "abs"): 0x8C,
    ("ADC", "abs"): 0x6D, ("SBC", "abs"): 0xED, ("AND", "abs"): 0x2D,
    ("ORA", "abs"): 0x0D, ("EOR", "abs"): 0x4D, ("CMP", "abs"): 0xCD,
    ("INC", "abs"): 0xEE, ("DEC", "abs"): 0xCE, ("BIT", "abs"): 0x2C,
    ("JMP", "abs"): 0x4C, ("JSR", "abs"): 0x20,
    ("LDA", "abx"): 0xBD, ("LDY", "abx"): 0xBC, ("STA", "abx"): 0x9D,
    ("ADC", "abx"): 0x7D, ("SBC", "abx"): 0xFD, ("CMP", "abx"): 0xDD,
    ("LDA", "aby"): 0xB9, ("LDX", "aby"): 0xBE, ("STA", "aby"): 0x99,
    ("ADC", "aby"): 0x79, ("SBC", "aby"): 0xF9, ("CMP", "aby"): 0xD9,
    ("LDA", "iny"): 0xB1, ("STA", "iny"): 0x91,
    ("CLC", "imp"): 0x18, ("SEC", "imp"): 0x38, ("CLI", "imp"): 0x58,
    ("SEI", "imp"): 0x78, ("CLD", "imp"): 0xD8, ("SED", "imp"): 0xF8,
    ("TAX", "imp"): 0xAA, ("TXA", "imp"): 0x8A, ("TAY", "imp"): 0xA8,
    ("TYA", "imp"): 0x98, ("TXS", "imp"): 0x9A, ("TSX", "imp"): 0xBA,
    ("INX", "imp"): 0xE8, ("DEX", "imp"): 0xCA, ("INY", "imp"): 0xC8,
    ("DEY", "imp"): 0x88, ("PHA", "imp"): 0x48, ("PLA", "imp"): 0x68,
    ("RTS", "imp"): 0x60, ("RTI", "imp"): 0x40, ("NOP", "imp"): 0xEA,
    ("ASL", "imp"): 0x0A, ("LSR", "imp"): 0x4A, ("ROL", "imp"): 0x2A,
    ("ROR", "imp"): 0x6A,
    ("BPL", "rel"): 0x10, ("BMI", "rel"): 0x30, ("BVC", "rel"): 0x50,
    ("BVS", "rel"): 0x70, ("BCC", "rel"): 0x90, ("BCS", "rel"): 0xB0,
    ("BNE", "rel"): 0xD0, ("BEQ", "rel"): 0xF0,
}

class Asm6502:
    def __init__(self, origin=0xC000):
        self.origin = origin
        self.ops = []
        self.labels = {}

    def label(self, name):
        self.ops.append(("LABEL", name))

    def emit(self, mnem, mode="imp", arg=None):
        self.ops.append(("OP", mnem, mode, arg))

    def bytes(self, data):
        self.ops.append(("BYTES", bytes(data)))

    def assemble(self, size=0x4000):
        pc = self.origin
        for item in self.ops:
            kind = item[0]
            if kind == "LABEL":
                if item[1] in self.labels:
                    raise ValueError(f"Duplicate label {item[1]}")
                self.labels[item[1]] = pc
            elif kind == "BYTES":
                pc += len(item[1])
            elif kind == "OP":
                _, mnem, mode, _ = item
                if (mnem, mode) not in OPCODES:
                    raise ValueError(f"Unsupported op {(mnem, mode)}")
                pc += 1 + (0 if mode == "imp" else (1 if mode in ("imm", "zp", "zpx", "zpy", "iny", "rel") else 2))

        out = bytearray()
        pc = self.origin
        def eval_arg(arg):
            if isinstance(arg, int):
                return arg
            if isinstance(arg, str):
                if arg.startswith("<"):
                    return self.labels[arg[1:]] & 0xFF
                if arg.startswith(">"):
                    return (self.labels[arg[1:]] >> 8) & 0xFF
                return self.labels[arg]
            raise ValueError(f"Bad arg {arg}")

        for item in self.ops:
            kind = item[0]
            if kind == "LABEL":
                continue
            elif kind == "BYTES":
                out.extend(item[1])
                pc += len(item[1])
            elif kind == "OP":
                _, mnem, mode, arg = item
                out.append(OPCODES[(mnem, mode)])
                pc += 1
                if mode == "imp":
                    pass
                elif mode == "rel":
                    diff = eval_arg(arg) - (pc + 1)
                    if diff < -128 or diff > 127:
                        raise ValueError(f"Branch out of range for {mnem} {arg}: {diff}")
                    out.append(diff & 0xFF)
                    pc += 1
                elif mode in ("imm", "zp", "zpx", "zpy", "iny"):
                    out.append(eval_arg(arg) & 0xFF)
                    pc += 1
                else:
                    v = eval_arg(arg)
                    out.append(v & 0xFF)
                    out.append((v >> 8) & 0xFF)
                    pc += 2

        if len(out) > size - 6:
            raise ValueError(f"PRG overflow: {len(out)} > {size - 6}")
        out.extend(b"\xFF" * (size - 6 - len(out)))
        out.extend(struct.pack("<HHH", self.labels["nmi"], self.labels["reset"], self.labels["irq"]))
        return bytes(out)


# ==============================================================================
# 2. 8x8 NES CHR-ROM TILE BUILDER
# ==============================================================================
def encode_tile(rows):
    assert len(rows) == 8
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y, row in enumerate(rows):
        assert len(row) == 8
        b0 = 0
        b1 = 0
        for ch in row:
            v = 0 if ch == "." else int(ch)
            b0 = (b0 << 1) | (v & 1)
            b1 = (b1 << 1) | ((v >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0 + p1)

FONT_5X7 = {
    "0": ["01110","10001","10011","10101","11001","10001","01110"],
    "1": ["00100","01100","00100","00100","00100","00100","01110"],
    "2": ["01110","10001","00001","00110","01000","10000","11111"],
    "3": ["01110","10001","00001","00110","00001","10001","01110"],
    "4": ["00010","00110","01010","10010","11111","00010","00010"],
    "5": ["11111","10000","11110","00001","00001","10001","01110"],
    "6": ["00110","01000","10000","11110","10001","10001","01110"],
    "7": ["11111","00001","00010","00100","01000","01000","01000"],
    "8": ["01110","10001","10001","01110","10001","10001","01110"],
    "9": ["01110","10001","10001","01111","00001","00010","01100"],
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "M": ["10001","11011","10101","10101","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "!": ["00100","00100","00100","00100","00100","00000","00100"],
}

def make_font_tile(ch):
    g = FONT_5X7[ch]
    rows = []
    for y in range(8):
        r = []
        for x in range(8):
            fg = (1 <= x <= 5 and y < 7 and g[y][x - 1] == "1")
            sh = (2 <= x <= 6 and 1 <= y <= 7 and g[y - 1][x - 2] == "1")
            r.append("2" if fg else ("3" if sh else "."))
        rows.append("".join(r))
    return encode_tile(rows)

def build_chr_rom():
    bg = [bytes(16)] * 256
    sp = [bytes(16)] * 256

    # --- BG TILES ---
    bg[0x01] = encode_tile([
        "........",
        ".111....",
        "........",
        "....11..",
        "........",
        "........",
        "........",
        "........",
    ])
    bg[0x02] = encode_tile([
        "33333333",
        "32222223",
        "31113113",
        "31113113",
        "33333333",
        "32322223",
        "31311113",
        "31311113",
    ])
    bg[0x03] = encode_tile([
        "33333333",
        "31111113",
        "31222113",
        "31112113",
        "31121113",
        "31111113",
        "31121113",
        "33333333",
    ])
    bg[0x04] = encode_tile([
        "...323..",
        "..3213..",
        ".31213..",
        "..3123..",
        "...3213.",
        "...3123.",
        "..3213..",
        "...323..",
    ])
    bg[0x05] = encode_tile([
        "..323...",
        "32123...",
        ".332323.",
        "...3213.",
        "...323..",
        ".32123..",
        "..3323..",
        "...323..",
    ])
    # Warp Pipe
    bg[0x06] = encode_tile([
        "33333333",
        "32211111",
        "32211111",
        "32211111",
        "33333333",
        ".3221111",
        ".3221111",
        ".3221111",
    ])
    bg[0x07] = encode_tile([
        "33333333",
        "11111113",
        "11111113",
        "11111113",
        "33333333",
        "1111113.",
        "1111113.",
        "1111113.",
    ])
    bg[0x08] = encode_tile([
        ".3221111",
        ".3221111",
        ".3221111",
        ".3221111",
        ".3221111",
        ".3221111",
        ".3221111",
        ".3221111",
    ])
    bg[0x09] = encode_tile([
        "1111113.",
        "1111113.",
        "1111113.",
        "1111113.",
        "1111113.",
        "1111113.",
        "1111113.",
        "1111113.",
    ])
    # Giant Pineapple House
    bg[0x0A] = encode_tile([
        "....33..",
        "...3213.",
        ".332213.",
        "3212113.",
        ".311113.",
        "..32113.",
        "...3113.",
        "....3333",
    ])
    bg[0x0B] = encode_tile([
        "..33....",
        ".3123...",
        ".312233.",
        ".3112123",
        ".311113.",
        ".31123..",
        ".3113...",
        "3333....",
    ])
    bg[0x0C] = encode_tile([
        "..333333",
        ".3212121",
        ".3121212",
        "32121233",
        "31212300",
        "32121302",
        "31212300",
        "32121233",
    ])
    bg[0x0D] = encode_tile([
        "333333..",
        "2121213.",
        "1212123.",
        "33212123",
        "00312123",
        "00321213",
        "00312123",
        "33212123",
    ])
    bg[0x0E] = encode_tile([
        "31212121",
        "32121233",
        "31212300",
        "32121302",
        ".3121300",
        ".3212300",
        "..312300",
        "..333333",
    ])
    bg[0x0F] = encode_tile([
        "12121213",
        "33212123",
        "00312123",
        "00321213",
        "0031213.",
        "0032123.",
        "003213..",
        "333333..",
    ])
    # Coral Rock Pillar (0x10) & Mossy Brick Top (0x11) & Ocean Wave Cap (0x12)
    bg[0x10] = encode_tile([
        ".333333.",
        "32111113",
        "31121113",
        "31111213",
        "31211113",
        "31111113",
        "31112113",
        "33333333",
    ])
    bg[0x11] = encode_tile([
        "33333333",
        "22122122",
        "11111111",
        "33333333",
        "31131113",
        "31131113",
        "33333333",
        "31111313",
    ])
    bg[0x12] = encode_tile([
        "2222....",
        ".1111222",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ])

    # --- SPRITE TILES (Pattern Table 1) ---
    # Hero Yellow Submarine (2x2): 0x00..0x05
    sp[0x00] = encode_tile([
        "......33",
        ".....311",
        ".....313",
        "....3313",
        "...31111",
        ".2311111",
        "22311300",
        "22311300",
    ])
    sp[0x01] = encode_tile([
        "3.......",
        "13......",
        "........",
        "33......",
        "1133....",
        "111133..",
        "1111123.",
        "11111223",
    ])
    sp[0x02] = encode_tile([
        "22311300",
        ".2311111",
        "...31111",
        "....3222",
        ".....333",
        "........",
        "........",
        "........",
    ])
    sp[0x03] = encode_tile([
        "11111223",
        "1111123.",
        "111133..",
        "2223....",
        "333.....",
        "........",
        "........",
        "........",
    ])
    sp[0x04] = encode_tile([
        "......33",
        ".....311",
        ".....313",
        "....3313",
        "...31111",
        "..311111",
        ".2311300",
        "22311300",
    ])
    sp[0x05] = encode_tile([
        ".2311300",
        "..311111",
        "...31111",
        "....3222",
        ".....333",
        "........",
        "........",
        "........",
    ])

    # Chubby Winged Red-Orange Reef Fish (2x2): 0x10..0x13
    sp[0x10] = encode_tile([
        ".....333",
        "....3111",
        "..331111",
        ".3223111",
        "32233112",
        "31111122",
        "31111122",
        ".3111112",
    ])
    sp[0x11] = encode_tile([
        "3.......",
        "13......",
        "1133..33",
        "11113313",
        "21111313",
        "22111313",
        "21111313",
        "11113313",
    ])
    sp[0x12] = encode_tile([
        "..322222",
        "...33333",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ])
    sp[0x13] = encode_tile([
        "2233..33",
        "33......",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ])

    # Spinning Coin (0x20, 0x21), Bubble Torpedo (0x22), Ambient Bubble (0x23), Heart (0x24)
    sp[0x20] = encode_tile([
        "..3333..",
        ".312213.",
        "31221113",
        "31211113",
        "31211113",
        "31111113",
        ".311113.",
        "..3333..",
    ])
    sp[0x21] = encode_tile([
        "...33...",
        "..3213..",
        "..3213..",
        "..3213..",
        "..3213..",
        "..3113..",
        "..3113..",
        "...33...",
    ])
    sp[0x22] = encode_tile([
        "..3333..",
        ".322113.",
        "32211113",
        "32111113",
        "31111113",
        ".311113.",
        "..3333..",
        "........",
    ])
    sp[0x23] = encode_tile([
        ".333....",
        "32113...",
        "31113...",
        ".333....",
        "........",
        "........",
        "........",
        "........",
    ])
    sp[0x24] = encode_tile([
        "........",
        ".33..33.",
        "31233113",
        "31111113",
        ".311113.",
        "..3113..",
        "...33...",
        "........",
    ])

    # Sprite Font at ASCII codes 0x30..0x5F (for pinned floating HUD + START!/OVER!)
    for ch in FONT_5X7:
        sp[ord(ch)] = make_font_tile(ch)

    return b"".join(bg) + b"".join(sp)


# ==============================================================================
# 3. 4-CHANNEL NES APU MUSIC DATA
# ==============================================================================
def pulse_period(midi):
    if midi == 0:
        return 0
    freq = 440.0 * (2.0 ** ((midi - 69) / 12.0))
    return max(8, min(0x7FF, int(round(1789773.0 / (16.0 * freq))) - 1))

def tri_period(midi):
    if midi == 0:
        return 0
    freq = 440.0 * (2.0 ** ((midi - 69) / 12.0))
    return max(8, min(0x7FF, int(round(1789773.0 / (32.0 * freq))) - 1))

MELODY_MIDI = [
    76, 79, 84, 79, 81, 79, 76, 74,
    72, 74, 76, 79, 74, 0,  79, 0,
    76, 79, 84, 83, 81, 79, 77, 76,
    74, 76, 79, 74, 72, 0,  72, 0,
]
HARM_MIDI = [
    72, 76, 79, 76, 77, 76, 72, 71,
    67, 71, 72, 76, 71, 0,  74, 0,
    72, 76, 79, 79, 77, 76, 74, 72,
    71, 72, 74, 71, 67, 0,  67, 0,
]
BASS_MIDI = [
    60, 0,  67, 0,  65, 0,  67, 0,
    60, 0,  64, 0,  67, 62, 67, 0,
    60, 0,  67, 0,  65, 0,  62, 0,
    67, 0,  62, 0,  60, 67, 60, 0,
]
NOISE_PAT = [
    1, 0, 2, 0, 1, 1, 2, 0,
    1, 0, 2, 0, 1, 0, 2, 1,
    1, 0, 2, 0, 1, 1, 2, 0,
    1, 0, 2, 0, 2, 1, 2, 0,
]


# ==============================================================================
# 4. 6502 SIDE-SCROLLING GAME PROGRAM
# ==============================================================================
def build_nametable_pair():
    """Build two seamless 32x30 underwater Nametables ($2000 & $2400 = 512px wide world!)."""
    nt0 = bytearray(960); attr0 = bytearray(64)
    nt1 = bytearray(960); attr1 = bytearray(64)

    def set_t(nt, cx, cy, tile):
        nt[cy * 32 + cx] = tile

    def set_a(attr, bx, by, pal):
        idx = (by >> 1) * 8 + (bx >> 1)
        shift = ((by & 1) << 2) | ((bx & 1) << 1)
        attr[idx] = (attr[idx] & ~(3 << shift)) | ((pal & 3) << shift)

    # Shared top shimmering waves & continuous terracotta brick seabed across BOTH nametables!
    for nt, attr in ((nt0, attr0), (nt1, attr1)):
        for cx in range(0, 32, 2):
            set_t(nt, cx, 1, 0x12)
        for cx in range(32):
            set_t(nt, cx, 26, 0x11 if (cx % 7 == 0) else 0x02)
            set_t(nt, cx, 27, 0x02)
            set_t(nt, cx, 28, 0x02)
            set_t(nt, cx, 29, 0x02)
        for bx in range(16):
            set_a(attr, bx, 13, 1)
            set_a(attr, bx, 14, 1)

    # --- NAMETABLE 0 ($2000): Giant Underwater Pineapple House + [Brick][?][Brick] + Sky Vine ---
    for cx, cy in [(4,6),(12,9),(24,6),(28,11),(16,15)]:
        set_t(nt0, cx, cy, 0x01)
    # Giant Pineapple House (Cols 6..7, Rows 20..25)
    set_t(nt0, 6, 20, 0x0A); set_t(nt0, 7, 20, 0x0B)
    set_t(nt0, 6, 21, 0x0A); set_t(nt0, 7, 21, 0x0B)
    set_a(attr0, 3, 10, 2)
    set_t(nt0, 6, 22, 0x0C); set_t(nt0, 7, 22, 0x0D)
    set_t(nt0, 6, 23, 0x0C); set_t(nt0, 7, 23, 0x0D)
    set_t(nt0, 6, 24, 0x0E); set_t(nt0, 7, 24, 0x0F)
    set_t(nt0, 6, 25, 0x0E); set_t(nt0, 7, 25, 0x0F)
    set_a(attr0, 3, 11, 1); set_a(attr0, 3, 12, 1)

    # Floating [Brick][?][Brick] + Climbing Sky Vine (Cols 18..20, Row 16)
    set_t(nt0, 18, 16, 0x02)
    set_t(nt0, 19, 16, 0x03)
    set_t(nt0, 20, 16, 0x02)
    set_a(attr0, 9, 8, 3); set_a(attr0, 10, 8, 1)
    for vy in range(6, 16):
        set_t(nt0, 19, vy, 0x05)
        set_a(attr0, 9, vy >> 1, 2)

    # Emerald Warp Pipe (Cols 26..27, Rows 22..25)
    set_t(nt0, 26, 22, 0x06); set_t(nt0, 27, 22, 0x07)
    for r in (23, 24, 25):
        set_t(nt0, 26, r, 0x08); set_t(nt0, 27, r, 0x09)
    set_a(attr0, 13, 11, 2); set_a(attr0, 13, 12, 2)

    # Kelp
    for kx, kh in [(2, 4), (12, 3), (14, 5), (22, 4), (30, 3)]:
        for s in range(kh):
            set_t(nt0, kx, 25 - s, 0x04)
            set_a(attr0, kx >> 1, (25 - s) >> 1, 2)

    # --- NAMETABLE 1 ($2400): Coral Reef Arch + Golden ?-Block Staircase + Tall Warp Pipe ---
    for cx, cy in [(6,7),(15,6),(26,8),(10,14),(22,13)]:
        set_t(nt1, cx, cy, 0x01)
    # Coral Rock Mound Left (Cols 4..7, Rows 22..25)
    for r in (22, 23, 24, 25):
        for c in (4, 5, 6, 7):
            if r == 22 and c in (4, 7): continue
            set_t(nt1, c, r, 0x10)
    set_a(attr1, 2, 11, 1); set_a(attr1, 3, 11, 1)
    set_a(attr1, 2, 12, 1); set_a(attr1, 3, 12, 1)

    # Floating Golden ?-Block Trio (Cols 12..16, Row 14)
    set_t(nt1, 12, 14, 0x03)
    set_t(nt1, 13, 14, 0x02)
    set_t(nt1, 14, 14, 0x03)
    set_t(nt1, 15, 14, 0x02)
    set_t(nt1, 16, 14, 0x03)
    set_a(attr1, 6, 7, 3); set_a(attr1, 7, 7, 3); set_a(attr1, 8, 7, 3)

    # Tall Emerald Warp Pipe (Cols 20..21, Rows 20..25)
    set_t(nt1, 20, 20, 0x06); set_t(nt1, 21, 20, 0x07)
    for r in range(21, 26):
        set_t(nt1, 20, r, 0x08); set_t(nt1, 21, r, 0x09)
    set_a(attr1, 10, 10, 2); set_a(attr1, 10, 11, 2); set_a(attr1, 10, 12, 2)

    # Short Pipe (Cols 26..27, Rows 23..25)
    set_t(nt1, 26, 23, 0x06); set_t(nt1, 27, 23, 0x07)
    for r in (24, 25):
        set_t(nt1, 26, r, 0x08); set_t(nt1, 27, r, 0x09)
    set_a(attr1, 13, 11, 2); set_a(attr1, 13, 12, 2)

    # Kelp
    for kx, kh in [(2, 5), (10, 4), (16, 3), (24, 4), (30, 5)]:
        for s in range(kh):
            set_t(nt1, kx, 25 - s, 0x04)
            set_a(attr1, kx >> 1, (25 - s) >> 1, 2)

    return bytes(nt0 + attr0), bytes(nt1 + attr1)


def build_prg_rom():
    a = Asm6502(0xC000)

    ZP_NMI_FLAG  = 0x00
    ZP_FRAME     = 0x01
    ZP_PAD       = 0x02
    ZP_PAD_PREV  = 0x03
    ZP_PAD_NEW   = 0x04
    ZP_STATE     = 0x05  # 0=title, 1=playing, 2=gameover
    ZP_SUB_X     = 0x06
    ZP_SUB_Y     = 0x07
    ZP_HP        = 0x08
    ZP_INVULN    = 0x09
    ZP_BUL_ACT   = 0x0A
    ZP_BUL_X     = 0x0B
    ZP_BUL_Y     = 0x0C
    ZP_RNG       = 0x0D
    ZP_SC0       = 0x0E
    ZP_SC1       = 0x0F
    ZP_SC2       = 0x10
    ZP_SC3       = 0x11
    ZP_SCROLL_X  = 0x12
    ZP_SCROLL_NT = 0x13  # 0 or 1 ($2000 or $2400)
    ZP_MUS_TICK  = 0x14
    ZP_MUS_STEP  = 0x15
    ZP_SFX_COIN  = 0x16
    ZP_SFX_HURT  = 0x17
    ZP_TMP0      = 0x18
    ZP_TMP1      = 0x19
    ZP_PTR_LO    = 0x1A
    ZP_PTR_HI    = 0x1B

    ZP_FISH_X    = 0x20  # 3 fish
    ZP_FISH_Y    = 0x23
    ZP_FISH_SPD  = 0x26
    ZP_COIN_X    = 0x29  # 2 coins
    ZP_COIN_Y    = 0x2B
    ZP_BUB_X     = 0x2D  # 4 fixed bubbles
    ZP_BUB_Y     = 0x31

    OAM_BUF      = 0x0200

    # ---- RESET ----
    a.label("reset")
    a.emit("SEI"); a.emit("CLD")
    a.emit("LDX", "imm", 0x40); a.emit("STX", "abs", 0x4017)
    a.emit("LDX", "imm", 0xFF); a.emit("TXS")
    a.emit("INX")
    a.emit("STX", "abs", 0x2000)
    a.emit("STX", "abs", 0x2001)
    a.emit("STX", "abs", 0x4010)

    a.label("vbl1")
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl1")

    a.emit("LDX", "imm", 0x00)
    a.label("clr_ram")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abx", 0x0000); a.emit("STA", "abx", 0x0100)
    a.emit("STA", "abx", 0x0300); a.emit("STA", "abx", 0x0400)
    a.emit("STA", "abx", 0x0500); a.emit("STA", "abx", 0x0600)
    a.emit("STA", "abx", 0x0700)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "abx", OAM_BUF)
    a.emit("INX"); a.emit("BNE", "rel", "clr_ram")

    a.label("vbl2")
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl2")

    # Load Palettes
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0x00)
    a.label("pal_loop")
    a.emit("LDA", "abx", "palette_data"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 32); a.emit("BNE", "rel", "pal_loop")

    # Upload BOTH Nametables ($2000 and $2400 -> 2048 bytes continuous!)
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", "<nametable0_data"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nametable0_data"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDX", "imm", 0x08)  # 8 x 256 = 2048 bytes ($2000-$27FF)!
    a.emit("LDY", "imm", 0x00)
    a.label("nt_loop")
    a.emit("LDA", "iny", ZP_PTR_LO); a.emit("STA", "abs", 0x2007)
    a.emit("INY"); a.emit("BNE", "rel", "nt_loop")
    a.emit("INC", "zp", ZP_PTR_HI)
    a.emit("DEX"); a.emit("BNE", "rel", "nt_loop")

    # Enable 4 APU channels
    a.emit("LDA", "imm", 0x0F); a.emit("STA", "abs", 0x4015)

    # Seed RNG & entities
    a.emit("LDA", "imm", 0xA7); a.emit("STA", "zp", ZP_RNG)
    a.emit("JSR", "abs", "init_entities")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_STATE)

    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2005); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x1E); a.emit("STA", "abs", 0x2001)

    # ---- MAIN LOOP ----
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_FLAG)
    a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_NMI_FLAG)

    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_bubbles")

    a.emit("LDA", "zp", ZP_STATE)
    a.emit("BEQ", "rel", "state_title")
    a.emit("CMP", "imm", 0x01)
    a.emit("BEQ", "rel", "state_play")
    a.emit("JMP", "abs", "state_gameover")

    # -- STATE 0: TITLE (Gentle 30px/sec underwater cruise!) --
    a.label("state_title")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01)
    a.emit("BNE", "rel", "title_bob")
    a.emit("JSR", "abs", "scroll_step")
    a.label("title_bob")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x07)
    a.emit("BNE", "rel", "title_chk")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x10)
    a.emit("BEQ", "rel", "title_up")
    a.emit("INC", "zp", ZP_SUB_Y); a.emit("JMP", "abs", "title_chk")
    a.label("title_up")
    a.emit("DEC", "zp", ZP_SUB_Y)
    a.label("title_chk")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x90)
    a.emit("BEQ", "rel", "title_drw")
    a.emit("JSR", "abs", "start_new_game")
    a.label("title_drw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 2: GAME OVER --
    a.label("state_gameover")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x90)
    a.emit("BEQ", "rel", "go_drw")
    a.emit("JSR", "abs", "start_new_game")
    a.label("go_drw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 1: PLAYING (Full 60 FPS hardware side-scrolling!) --
    a.label("state_play")
    a.emit("JSR", "abs", "scroll_step")
    # Extra scroll speed when B turbo boost is held!
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40)
    a.emit("BEQ", "rel", "chk_inv")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01)
    a.emit("BNE", "rel", "chk_inv")
    a.emit("JSR", "abs", "scroll_step")

    a.label("chk_inv")
    a.emit("LDA", "zp", ZP_INVULN)
    a.emit("BEQ", "rel", "move_sub")
    a.emit("DEC", "zp", ZP_INVULN)

    a.label("move_sub")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40)
    a.emit("BEQ", "rel", "chk_up")
    a.emit("INC", "zp", ZP_TMP0)

    a.label("chk_up")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x08)
    a.emit("BEQ", "rel", "chk_down")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "st_up")
    a.emit("LDA", "imm", 32)
    a.label("st_up"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("chk_down")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x04)
    a.emit("BEQ", "rel", "chk_left")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 184); a.emit("BCC", "rel", "st_dn")
    a.emit("LDA", "imm", 184)
    a.label("st_dn"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("chk_left")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x02)
    a.emit("BEQ", "rel", "chk_right")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 12); a.emit("BCS", "rel", "st_lt")
    a.emit("LDA", "imm", 12)
    a.label("st_lt"); a.emit("STA", "zp", ZP_SUB_X)

    a.label("chk_right")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x01)
    a.emit("BEQ", "rel", "chk_shoot")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 224); a.emit("BCC", "rel", "st_rt")
    a.emit("LDA", "imm", 224)
    a.label("st_rt"); a.emit("STA", "zp", ZP_SUB_X)

    # Shoot Bubble Torpedo (A)
    a.label("chk_shoot")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x80)
    a.emit("BEQ", "rel", "upd_bul")
    a.emit("LDA", "zp", ZP_BUL_ACT); a.emit("BNE", "rel", "upd_bul")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 14); a.emit("STA", "zp", ZP_BUL_X)
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 4);  a.emit("STA", "zp", ZP_BUL_Y)
    a.emit("LDA", "imm", 0x16); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)

    a.label("upd_bul")
    a.emit("LDA", "zp", ZP_BUL_ACT); a.emit("BEQ", "rel", "upd_fish")
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("CLC"); a.emit("ADC", "imm", 5)
    a.emit("BCS", "rel", "kill_bul")
    a.emit("CMP", "imm", 246); a.emit("BCS", "rel", "kill_bul")
    a.emit("STA", "zp", ZP_BUL_X); a.emit("JMP", "abs", "upd_fish")
    a.label("kill_bul")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_BUL_ACT)

    # Update 3 Fish Enemies
    a.label("upd_fish")
    a.emit("LDX", "imm", 0x00)
    a.label("fish_loop")
    a.emit("LDA", "zpx", ZP_FISH_X)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_SPD)
    a.emit("BCS", "rel", "fish_ok_x")
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 40)
    a.emit("STA", "zpx", ZP_FISH_Y)
    a.emit("LDA", "imm", 244)
    a.label("fish_ok_x")
    a.emit("STA", "zpx", ZP_FISH_X)

    # Bullet vs Fish
    a.emit("LDA", "zp", ZP_BUL_ACT); a.emit("BEQ", "rel", "fish_sub")
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_X)
    a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("CMP", "imm", 22); a.emit("BCS", "rel", "fish_sub")
    a.emit("LDA", "zp", ZP_BUL_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("CMP", "imm", 20); a.emit("BCS", "rel", "fish_sub")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_FISH_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 40)
    a.emit("STA", "zpx", ZP_FISH_Y)
    a.emit("LDA", "imm", 0x05); a.emit("JSR", "abs", "add_tens")
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "zp", ZP_SFX_COIN)
    a.emit("JMP", "abs", "fish_next")

    # Sub vs Fish
    a.label("fish_sub")
    a.emit("LDA", "zp", ZP_INVULN); a.emit("BNE", "rel", "fish_next")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_X)
    a.emit("CLC"); a.emit("ADC", "imm", 12); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "fish_next")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 10); a.emit("CMP", "imm", 20); a.emit("BCS", "rel", "fish_next")
    a.emit("LDA", "imm", 70); a.emit("STA", "zp", ZP_INVULN)
    a.emit("LDA", "imm", 14); a.emit("STA", "zp", ZP_SFX_HURT)
    a.emit("DEC", "zp", ZP_HP)
    a.emit("LDA", "zp", ZP_HP); a.emit("BNE", "rel", "fish_next")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_STATE)

    a.label("fish_next")
    a.emit("INX"); a.emit("CPX", "imm", 0x03)
    a.emit("BEQ", "rel", "fish_done")
    a.emit("JMP", "abs", "fish_loop")
    a.label("fish_done")

    # Update 2 Coins
    a.emit("LDX", "imm", 0x00)
    a.label("coin_loop")
    a.emit("LDA", "zpx", ZP_COIN_X); a.emit("SEC"); a.emit("SBC", "imm", 0x01)
    a.emit("BCS", "rel", "coin_ok_x")
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 40)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.emit("LDA", "imm", 246)
    a.label("coin_ok_x"); a.emit("STA", "zpx", ZP_COIN_X)

    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_X)
    a.emit("CLC"); a.emit("ADC", "imm", 6); a.emit("CMP", "imm", 20); a.emit("BCS", "rel", "coin_next")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 6); a.emit("CMP", "imm", 20); a.emit("BCS", "rel", "coin_next")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 40)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.emit("LDA", "imm", 0x01); a.emit("JSR", "abs", "add_tens")
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "zp", ZP_SFX_COIN)

    a.label("coin_next")
    a.emit("INX"); a.emit("CPX", "imm", 0x02); a.emit("BNE", "rel", "coin_loop")

    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # ---- SUBROUTINE: scroll_step (Seamless 512px hardware horizontal scroll!) ----
    a.label("scroll_step")
    a.emit("INC", "zp", ZP_SCROLL_X)
    a.emit("BNE", "rel", "sc_done")
    a.emit("LDA", "zp", ZP_SCROLL_NT)
    a.emit("EOR", "imm", 0x01)
    a.emit("STA", "zp", ZP_SCROLL_NT)
    a.label("sc_done")
    a.emit("RTS")

    # ---- SUBROUTINE: init_entities ----
    a.label("init_entities")
    a.emit("LDA", "imm", 48);  a.emit("STA", "zp", ZP_SUB_X)
    a.emit("LDA", "imm", 104); a.emit("STA", "zp", ZP_SUB_Y)
    a.emit("LDA", "imm", 3);   a.emit("STA", "zp", ZP_HP)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zp", ZP_INVULN)
    a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("STA", "zp", ZP_SC0); a.emit("STA", "zp", ZP_SC1)
    a.emit("STA", "zp", ZP_SC2); a.emit("STA", "zp", ZP_SC3)
    a.emit("LDA", "imm", 200); a.emit("STA", "zp", ZP_FISH_X + 0)
    a.emit("LDA", "imm", 240); a.emit("STA", "zp", ZP_FISH_X + 1)
    a.emit("LDA", "imm", 150); a.emit("STA", "zp", ZP_FISH_X + 2)
    a.emit("LDA", "imm", 66);  a.emit("STA", "zp", ZP_FISH_Y + 0)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_FISH_Y + 1)
    a.emit("LDA", "imm", 162); a.emit("STA", "zp", ZP_FISH_Y + 2)
    a.emit("LDA", "imm", 2);   a.emit("STA", "zp", ZP_FISH_SPD + 0)
    a.emit("LDA", "imm", 3);   a.emit("STA", "zp", ZP_FISH_SPD + 1)
    a.emit("LDA", "imm", 2);   a.emit("STA", "zp", ZP_FISH_SPD + 2)
    a.emit("LDA", "imm", 160); a.emit("STA", "zp", ZP_COIN_X + 0)
    a.emit("LDA", "imm", 230); a.emit("STA", "zp", ZP_COIN_X + 1)
    a.emit("LDA", "imm", 84);  a.emit("STA", "zp", ZP_COIN_Y + 0)
    a.emit("LDA", "imm", 142); a.emit("STA", "zp", ZP_COIN_Y + 1)
    a.emit("LDA", "imm", 44);  a.emit("STA", "zp", ZP_BUB_X + 0)
    a.emit("LDA", "imm", 96);  a.emit("STA", "zp", ZP_BUB_X + 1)
    a.emit("LDA", "imm", 172); a.emit("STA", "zp", ZP_BUB_X + 2)
    a.emit("LDA", "imm", 218); a.emit("STA", "zp", ZP_BUB_X + 3)
    a.emit("LDA", "imm", 180); a.emit("STA", "zp", ZP_BUB_Y + 0)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_BUB_Y + 1)
    a.emit("LDA", "imm", 156); a.emit("STA", "zp", ZP_BUB_Y + 2)
    a.emit("LDA", "imm", 88);  a.emit("STA", "zp", ZP_BUB_Y + 3)
    a.emit("RTS")

    a.label("start_new_game")
    a.emit("JSR", "abs", "init_entities")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_STATE)
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "zp", ZP_SFX_COIN)
    a.emit("RTS")

    a.label("add_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("at_carry")
    a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "at_done")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("LDY", "zp", ZP_SC1); a.emit("CPY", "imm", 10); a.emit("BCC", "rel", "at_carry")
    a.emit("LDY", "imm", 0); a.emit("STY", "zp", ZP_SC1)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("LDY", "zp", ZP_SC0); a.emit("CPY", "imm", 10); a.emit("BCC", "rel", "at_carry")
    a.emit("LDY", "imm", 9); a.emit("STY", "zp", ZP_SC0)
    a.emit("JMP", "abs", "at_carry")
    a.label("at_done")
    a.emit("STA", "zp", ZP_SC2)
    a.emit("RTS")

    a.label("next_rng")
    a.emit("LDA", "zp", ZP_RNG); a.emit("LSR")
    a.emit("BCC", "rel", "rng_ok"); a.emit("EOR", "imm", 0xB8)
    a.label("rng_ok"); a.emit("STA", "zp", ZP_RNG); a.emit("RTS")

    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 0x08)
    a.label("pad_lp")
    a.emit("LDA", "abs", 0x4016); a.emit("LSR"); a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX"); a.emit("BNE", "rel", "pad_lp")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("EOR", "imm", 0xFF)
    a.emit("AND", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_NEW)
    a.emit("RTS")

    a.label("update_bubbles")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "bub_end")
    a.emit("LDX", "imm", 0x00)
    a.label("bub_lp")
    a.emit("DEC", "zpx", ZP_BUB_Y)
    a.emit("DEC", "zpx", ZP_BUB_X)  # Drift gently left with ocean scroll!
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("CMP", "imm", 28); a.emit("BCS", "rel", "bub_nx")
    a.emit("LDA", "imm", 196); a.emit("STA", "zpx", ZP_BUB_Y)
    a.label("bub_nx")
    a.emit("INX"); a.emit("CPX", "imm", 0x04); a.emit("BNE", "rel", "bub_lp")
    a.label("bub_end"); a.emit("RTS")

    # ---- 4-CHANNEL NES APU MUSIC ENGINE ----
    a.label("update_music")
    a.emit("LDA", "zp", ZP_SFX_COIN); a.emit("BEQ", "rel", "chk_hsfx")
    a.emit("DEC", "zp", ZP_SFX_COIN); a.emit("CMP", "imm", 10); a.emit("BCS", "rel", "sc1")
    a.emit("LDA", "imm", 0x89); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x54); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mclk")
    a.label("sc1")
    a.emit("LDA", "imm", 0x8A); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x70); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mclk")

    a.label("chk_hsfx")
    a.emit("LDA", "zp", ZP_SFX_HURT); a.emit("BEQ", "rel", "mclk")
    a.emit("DEC", "zp", ZP_SFX_HURT)
    a.emit("LDA", "imm", 0x1A); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x10); a.emit("STA", "abs", 0x400F)

    a.label("mclk")
    a.emit("INC", "zp", ZP_MUS_TICK); a.emit("LDA", "zp", ZP_MUS_TICK)
    a.emit("CMP", "imm", 11); a.emit("BCS", "rel", "mgo"); a.emit("RTS")
    a.label("mgo")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_MUS_TICK)
    a.emit("LDX", "zp", ZP_MUS_STEP)

    # Pulse 1
    a.emit("LDA", "abx", "mel_hi"); a.emit("CMP", "imm", 0xFF); a.emit("BEQ", "rel", "p1r")
    a.emit("LDY", "imm", 0x86); a.emit("STY", "abs", 0x4000)
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4001)
    a.emit("LDA", "abx", "mel_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "mel_hi"); a.emit("STA", "abs", 0x4003)
    a.emit("JMP", "abs", "dp2")
    a.label("p1r"); a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4000)

    # Pulse 2
    a.label("dp2")
    a.emit("LDA", "zp", ZP_SFX_COIN); a.emit("BNE", "rel", "dtri")
    a.emit("LDA", "abx", "harm_hi"); a.emit("CMP", "imm", 0xFF); a.emit("BEQ", "rel", "p2r")
    a.emit("LDY", "imm", 0x44); a.emit("STY", "abs", 0x4004)
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4005)
    a.emit("LDA", "abx", "harm_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "harm_hi"); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "dtri")
    a.label("p2r"); a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4004)

    # Triangle
    a.label("dtri")
    a.emit("LDA", "abx", "bass_hi"); a.emit("CMP", "imm", 0xFF); a.emit("BEQ", "rel", "trir")
    a.emit("LDA", "imm", 0x98); a.emit("STA", "abs", 0x4008)
    a.emit("LDA", "abx", "bass_lo"); a.emit("STA", "abs", 0x400A)
    a.emit("LDA", "abx", "bass_hi"); a.emit("STA", "abs", 0x400B)
    a.emit("JMP", "abs", "dnz")
    a.label("trir"); a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4008)

    # Noise
    a.label("dnz")
    a.emit("LDA", "abx", "noise_tbl"); a.emit("BEQ", "rel", "madv")
    a.emit("CMP", "imm", 0x02); a.emit("BEQ", "rel", "nsn")
    a.emit("LDA", "imm", 0x11); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)
    a.emit("JMP", "abs", "madv")
    a.label("nsn")
    a.emit("LDA", "imm", 0x14); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x07); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x10); a.emit("STA", "abs", 0x400F)

    a.label("madv")
    a.emit("INX"); a.emit("TXA"); a.emit("AND", "imm", 0x1F); a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("RTS")

    # ---- DRAW ALL SPRITES (Sub + Bullet + Fish + Coins + Bubbles + Pinned Floating HUD!) ----
    a.label("draw_sprites")
    # 0..3: Submarine
    a.emit("LDA", "zp", ZP_INVULN); a.emit("AND", "imm", 0x04); a.emit("BEQ", "rel", "sub_vis")
    a.emit("LDA", "imm", 0xFE)
    a.emit("STA", "abs", OAM_BUF + 0); a.emit("STA", "abs", OAM_BUF + 4)
    a.emit("STA", "abs", OAM_BUF + 8); a.emit("STA", "abs", OAM_BUF + 12)
    a.emit("JMP", "abs", "draw_bul")
    a.label("sub_vis")
    a.emit("LDY", "imm", 0x00)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04); a.emit("BEQ", "rel", "sfok")
    a.emit("LDY", "imm", 0x04)
    a.label("sfok")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "abs", OAM_BUF + 0)
    a.emit("STY", "abs", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "abs", OAM_BUF + 3)

    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "abs", OAM_BUF + 4)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", OAM_BUF + 5)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 6)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 7)

    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 8)
    a.emit("TYA"); a.emit("BEQ", "rel", "sbl0")
    a.emit("LDA", "imm", 0x05); a.emit("JMP", "abs", "sbls")
    a.label("sbl0"); a.emit("LDA", "imm", 0x02)
    a.label("sbls"); a.emit("STA", "abs", OAM_BUF + 9)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 10)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "abs", OAM_BUF + 11)

    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 12)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "abs", OAM_BUF + 13)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 14)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 15)

    # 4: Bubble Torpedo (OAM+16)
    a.label("draw_bul")
    a.emit("LDA", "zp", ZP_BUL_ACT); a.emit("BEQ", "rel", "bhide")
    a.emit("LDA", "zp", ZP_BUL_Y); a.emit("STA", "abs", OAM_BUF + 16)
    a.emit("LDA", "imm", 0x22);    a.emit("STA", "abs", OAM_BUF + 17)
    a.emit("LDA", "imm", 0x02);    a.emit("STA", "abs", OAM_BUF + 18)
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("STA", "abs", OAM_BUF + 19)
    a.emit("JMP", "abs", "dfish")
    a.label("bhide"); a.emit("LDA", "imm", 0xFE); a.emit("STA", "abs", OAM_BUF + 16)

    # 5..16: 3 Fish (OAM+20..67)
    a.label("dfish")
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 20)
    a.label("dflp")
    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x10);      a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("STA", "aby", OAM_BUF + 3)

    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("STA", "aby", OAM_BUF + 4)
    a.emit("LDA", "imm", 0x11);      a.emit("STA", "aby", OAM_BUF + 5)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 6)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 7)

    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 8)
    a.emit("LDA", "imm", 0x12);      a.emit("STA", "aby", OAM_BUF + 9)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 10)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("STA", "aby", OAM_BUF + 11)

    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 12)
    a.emit("LDA", "imm", 0x13);      a.emit("STA", "aby", OAM_BUF + 13)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 14)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 15)

    a.emit("TYA"); a.emit("CLC"); a.emit("ADC", "imm", 16); a.emit("TAY")
    a.emit("INX"); a.emit("CPX", "imm", 0x03); a.emit("BNE", "rel", "dflp")

    # 17..18: 2 Coins (OAM+68..75)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "cf0")
    a.emit("LDA", "imm", 0x21); a.emit("JMP", "abs", "cfs")
    a.label("cf0"); a.emit("LDA", "imm", 0x20)
    a.label("cfs"); a.emit("STA", "zp", ZP_TMP1)

    a.emit("LDA", "zp", ZP_COIN_Y + 0); a.emit("STA", "abs", OAM_BUF + 68)
    a.emit("LDA", "zp", ZP_TMP1);       a.emit("STA", "abs", OAM_BUF + 69)
    a.emit("LDA", "imm", 0x02);         a.emit("STA", "abs", OAM_BUF + 70)
    a.emit("LDA", "zp", ZP_COIN_X + 0); a.emit("STA", "abs", OAM_BUF + 71)

    a.emit("LDA", "zp", ZP_COIN_Y + 1); a.emit("STA", "abs", OAM_BUF + 72)
    a.emit("LDA", "zp", ZP_TMP1);       a.emit("STA", "abs", OAM_BUF + 73)
    a.emit("LDA", "imm", 0x02);         a.emit("STA", "abs", OAM_BUF + 74)
    a.emit("LDA", "zp", ZP_COIN_X + 1); a.emit("STA", "abs", OAM_BUF + 75)

    # 19..22: 4 Fixed Bubbles (OAM+76..91)
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 76)
    a.label("dblp")
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x23);     a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x22);     a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zpx", ZP_BUB_X); a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 0x04); a.emit("BNE", "rel", "dblp")

    # 23..26: Pinned Floating Score HUD Digits (4 sprites at Y=14, X=20,28,36,44 -> OAM+92..107)
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 92)
    a.emit("LDA", "imm", 20); a.emit("STA", "zp", ZP_TMP0)
    a.label("hud_sc_lp")
    a.emit("LDA", "imm", 14);         a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "zpx", ZP_SC0); a.emit("CLC"); a.emit("ADC", "imm", 0x30)
    a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x02);       a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_TMP0);     a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP0)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 0x04); a.emit("BNE", "rel", "hud_sc_lp")

    # 27..29: Pinned Floating HP Hearts (3 sprites at Y=14, X=204,214,224 -> OAM+108..119)
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 108)
    a.emit("LDA", "imm", 204); a.emit("STA", "zp", ZP_TMP0)
    a.label("hud_hp_lp")
    a.emit("CPX", "zp", ZP_HP); a.emit("BCS", "rel", "hp_off")
    a.emit("LDA", "imm", 14); a.emit("JMP", "abs", "hp_y")
    a.label("hp_off"); a.emit("LDA", "imm", 0xFE)
    a.label("hp_y"); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("CLC"); a.emit("ADC", "imm", 10); a.emit("STA", "zp", ZP_TMP0)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 0x03); a.emit("BNE", "rel", "hud_hp_lp")

    # 30..35: Pinned Center Banner ("START!" or "OVER! ", 6 sprites at Y=96, X=104..144 -> OAM+120..143)
    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 0x01); a.emit("BEQ", "rel", "ban_hide")
    a.emit("CMP", "imm", 0x02); a.emit("BEQ", "rel", "ban_go")
    # Title blink
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "ban_hide")
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 120)
    a.emit("LDA", "imm", 104); a.emit("STA", "zp", ZP_TMP0)
    a.label("bst_lp")
    a.emit("LDA", "imm", 96);          a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "abx", "sp_start");  a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x02);        a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_TMP0);      a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP0)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "bst_lp")
    a.emit("RTS")

    a.label("ban_go")
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 120)
    a.emit("LDA", "imm", 104); a.emit("STA", "zp", ZP_TMP0)
    a.label("bgo_lp")
    a.emit("LDA", "imm", 96);          a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "abx", "sp_over");   a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x01);        a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_TMP0);      a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP0)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "bgo_lp")
    a.emit("RTS")

    a.label("ban_hide")
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 120)
    a.emit("LDA", "imm", 0xFE)
    a.label("bhd_lp")
    a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "bhd_lp")
    a.emit("RTS")

    # ---- NMI HANDLER (OAM DMA + True Hardware Horizontal Scroll!) ----
    a.label("nmi")
    a.emit("PHA"); a.emit("TXA"); a.emit("PHA"); a.emit("TYA"); a.emit("PHA")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)
    # Apply 9-bit horizontal scroll cleanly during vblank!
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "zp", ZP_SCROLL_X); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x00);       a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "zp", ZP_SCROLL_NT); a.emit("ORA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_NMI_FLAG)
    a.emit("PLA"); a.emit("TAY"); a.emit("PLA"); a.emit("TAX"); a.emit("PLA")
    a.emit("RTI")

    a.label("irq")
    a.emit("RTI")

    # ---- STATIC DATA ----
    a.label("palette_data")
    a.bytes([
        0x11, 0x21, 0x30, 0x0F,  # BG 0: Ocean shimmer / foam / ink
        0x11, 0x16, 0x27, 0x0F,  # BG 1: Terracotta brick & Pineapple gold body
        0x11, 0x1A, 0x2A, 0x0F,  # BG 2: Botanical cactus green (leaves, pipe, kelp, vine)
        0x11, 0x28, 0x30, 0x0F,  # BG 3: Golden ?-block
        0x11, 0x28, 0x16, 0x0F,  # SP 0: Hero Yellow Submarine
        0x11, 0x16, 0x30, 0x0F,  # SP 1: Winged Red-Orange Fish & Hearts
        0x11, 0x28, 0x30, 0x0F,  # SP 2: Gold Coins, Bubble Torpedo & Crisp Score HUD
        0x11, 0x25, 0x30, 0x0F,  # SP 3: Coral accents
    ])

    a.label("sp_start"); a.bytes(b"START!")
    a.label("sp_over");  a.bytes(b"OVER!!")

    mel_p = [pulse_period(m) for m in MELODY_MIDI]
    harm_p = [pulse_period(m) for m in HARM_MIDI]
    bass_p = [tri_period(m) for m in BASS_MIDI]
    a.label("mel_lo");    a.bytes([p & 0xFF for p in mel_p])
    a.label("mel_hi");    a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in mel_p])
    a.label("harm_lo");   a.bytes([p & 0xFF for p in harm_p])
    a.label("harm_hi");   a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in harm_p])
    a.label("bass_lo");   a.bytes([p & 0xFF for p in bass_p])
    a.label("bass_hi");   a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in bass_p])
    a.label("noise_tbl"); a.bytes(NOISE_PAT)

    nt0_bytes, nt1_bytes = build_nametable_pair()
    a.label("nametable0_data")
    a.bytes(nt0_bytes)
    a.label("nametable1_data")
    a.bytes(nt1_bytes)

    return a.assemble(0x4000)


def main():
    prg = build_prg_rom()
    chr_rom = build_chr_rom()
    assert len(prg) == 16384
    assert len(chr_rom) == 8192

    # iNES 1.0 Header: 1x16KB PRG, 1x8KB CHR, Mapper 0, VERTICAL Mirroring (bit 0 = 1) for horizontal scrolling!
    header = bytes([
        0x4E, 0x45, 0x53, 0x1A,
        0x01, 0x01, 0x01, 0x00,
        0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
    ])
    os.makedirs("web/roms", exist_ok=True)
    out_path = "web/roms/jamtendo-sub.nes"
    with open(out_path, "wb") as f:
        f.write(header + prg + chr_rom)
    print(f"Built {out_path} ({len(header) + len(prg) + len(chr_rom)} bytes, Mapper 0 NROM-128, Vertical Mirroring 512px Side-Scroller)")


if __name__ == "__main__":
    main()
