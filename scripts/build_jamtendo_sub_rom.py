#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES side-scrolling homebrew cartridge (v2):
  "Jamtendo: Yellow Submarine v2" (web/roms/jamtendo-sub.nes)

v2 Upgrades:
  - 15 distinct 8-bit Sea Creatures — each with unique sprite art, size, speed & swim pattern:
      0: Jellyfish (2x2, slow pulsing vertical bob)
      1: Octopus (2x2, rhythmic jet burst)
      2: Shark (3x2, fast torpedo + gentle homing lunge)
      3: Whale (4x2 GIANT!, ultra-slow majestic deep swell)
      4: Squid (2x2, fast dart-pause jet zigzag)
      5: Giant Manta Ray (3x2, wide graceful swooping wave)
      6: Tiny Fish School (2x2, fast tight wavy ripple)
      7: Pufferfish (2x2, slow plump bouncy drift)
      8: Reef Butterflyfish (2x1, zippy small sine wave)
      9: Sea Turtle (2x2, steady gentle diagonal glide)
     10: Swimming Crab (2x1, seabed scuttler hugging lower reef)
     11: Seahorse (1x2 tall!, very slow upright hover-bob)
     12: Sea Eel (3x1 long!, fast rapid tight slither)
     13: Starfish (2x2, gentle diagonal tumble)
     14: Dolphin (3x2, fast high playful jumping arc)
  - Periodic 1-Up Healing Apple (2x2 cute red apple): restores +1 Heart (up to 5 Hearts!) + 50 pts!
  - 3 full 4x-length (128-step) slow Chill Underwater 8-bit songs (88-96 BPM) rotating automatically!
  - True 60 FPS hardware horizontal side-scrolling across 2 full Nametables ($2000 + $2400 = 512px)

Format: iNES 1.0, Mapper 0 (NROM-256: 32 KiB PRG-ROM + 8 KiB CHR-ROM = 40,976 bytes, Vertical Mirroring)
"""

import math
import os
import struct

# ==============================================================================
# 1. TWO-PASS 6502 ASSEMBLER (WITH LO/HI LABEL POINTERS)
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
    ("ADC", "abx"): 0x7D, ("SBC", "abx"): 0xFD, ("CMP", "abx"): 0xDD, ("ORA", "abx"): 0x1D,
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
    def __init__(self, origin=0x8000):
        self.origin = origin
        self.ops = []
        self.labels = {}

    def label(self, name):
        self.ops.append(("LABEL", name))

    def emit(self, mnem, mode="imp", arg=None):
        self.ops.append(("OP", mnem, mode, arg))

    def bytes(self, data):
        self.ops.append(("BYTES", bytes(data)))

    def byte_lo(self, lbl):
        self.ops.append(("BYTE_LO", lbl))

    def byte_hi(self, lbl):
        self.ops.append(("BYTE_HI", lbl))

    def assemble(self, size=0x8000):
        pc = self.origin
        for item in self.ops:
            kind = item[0]
            if kind == "LABEL":
                if item[1] in self.labels:
                    raise ValueError(f"Duplicate label {item[1]}")
                self.labels[item[1]] = pc
            elif kind == "BYTES":
                pc += len(item[1])
            elif kind in ("BYTE_LO", "BYTE_HI"):
                pc += 1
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
            elif kind == "BYTE_LO":
                out.append(self.labels[item[1]] & 0xFF)
                pc += 1
            elif kind == "BYTE_HI":
                out.append((self.labels[item[1]] >> 8) & 0xFF)
                pc += 1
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
        used = len(out)
        out.extend(b"\xFF" * (size - 6 - len(out)))
        out.extend(struct.pack("<HHH", self.labels["nmi"], self.labels["reset"], self.labels["irq"]))
        return bytes(out), used


# ==============================================================================
# 2. 8x8 NES CHR-ROM TILE BUILDER + 15 DISTINCT SEA CREATURES + 1-UP APPLE!
# ==============================================================================
def encode_tile(rows):
    assert len(rows) == 8, f"Bad tile height {len(rows)}"
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y, row in enumerate(rows):
        assert len(row) == 8, f"Bad tile width {len(row)} on row {y}: {row}"
        b0 = 0
        b1 = 0
        for ch in row:
            v = 0 if ch == "." else int(ch)
            b0 = (b0 << 1) | (v & 1)
            b1 = (b1 << 1) | ((v >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0 + p1)


def slice_meta(grid, arr, start_tile):
    h_px = len(grid)
    w_px = len(grid[0])
    assert h_px % 8 == 0 and w_px % 8 == 0, f"Bad meta size {w_px}x{h_px}"
    tw, th = w_px // 8, h_px // 8
    idx = start_tile
    for ty in range(th):
        for tx in range(tw):
            rows = [grid[ty * 8 + y][tx * 8 : tx * 8 + 8] for y in range(8)]
            arr[idx] = encode_tile(rows)
            idx += 1
    return idx


# --- 16x16 1-UP HEALING APPLE (SP Pal 2: 1=juicy apple red, 2=cream shine/stem, 3=ink) ---
ART_APPLE_16 = [
    ".......333......",
    "......32233.....",
    ".....3233223....",
    "...3333333333...",
    "..311111111113..",
    ".31122111111113.",
    ".31221111111113.",
    ".31113311133113.",
    ".31113311133113.",
    ".31111113111113.",
    "..311111111113..",
    "..311111111113..",
    "...3111111113...",
    "....33111133....",
    "......3333......",
    "................",
]

# --- ALL 15 DISTINCT SEA CREATURES (facing LEFT toward the player submarine!) ---
# 0: Jellyfish (16x16, 2x2)
ART_C0_JELLY = [
    "....33333333....",
    "..331111111133..",
    ".31122111111113.",
    ".31221111111113.",
    "3111133113311113",
    "3111133113311113",
    "3111111111111113",
    ".33333333333333.",
    "..313.313.313...",
    ".313..313..313..",
    "..313.313.313...",
    "...313.313.313..",
    "..313..313..313.",
    ".313..313..313..",
    "..3....3....3...",
    "................",
]

# 1: Octopus (16x16, 2x2)
ART_C1_OCTOPUS = [
    "....33333333....",
    "..331112211133..",
    ".31111111111113.",
    ".31111111111113.",
    ".31122111221113.",
    ".31233112331113.",
    "..311111111113..",
    "..331113311133..",
    ".31133111133113.",
    "3113.311113.3113",
    "313..313313..313",
    ".3..313..313..3.",
    "...313....313...",
    "..313..33..313..",
    "...3..3113..3...",
    "......3333......",
]

# 2: Shark (24x16, 3x2 — fierce-cute torpedo predator!)
ART_C2_SHARK = [
    "...........333..........",
    "..........31113.........",
    ".........311113.........",
    "........3111113......33.",
    ".....333111111133...313.",
    "...33111111111111333113.",
    ".3311123111111111111113.",
    "3111113311111111111113..",
    "322222222222221111113...",
    ".332323232222222111113..",
    "...33333222222222111113.",
    "........333222233...313.",
    "..........31113......33.",
    "...........333..........",
    "........................",
    "........................",
]

# 3: GIANT Whale (32x16, 4x2 — massive majestic blue whale!)
ART_C3_WHALE = [
    "......2..2......................",
    ".....2.22.2.....................",
    ".......22.......................",
    "....33333333333333333...........",
    "..331111111111111111133.....333.",
    ".311111111111111111111133..31113",
    "3111221111111111111111111331113.",
    "311233111111111111111111111113..",
    "31111111111111111111111111113...",
    "322222222222222221111111111113..",
    ".322322322322322221111111111113.",
    "..332222222222222233331111131113",
    "....33333333333333....3333..333.",
    "...........31113................",
    "............333.................",
    "................................",
]

# 4: Squid (16x16, 2x2 — sleek darting arrow-head squid!)
ART_C4_SQUID = [
    "................",
    "...........33...",
    ".........33113..",
    ".......33112113.",
    ".....33111111113",
    "....311231111113",
    ".33311133111113.",
    "31131111111113..",
    ".33311133111113.",
    "....311231111113",
    ".....33111111113",
    ".......33111113.",
    ".........33113..",
    "...........33...",
    "................",
    "................",
]

# 5: Giant Manta Ray (24x16, 3x2 — sweeping ocean glider!)
ART_C5_MANTA = [
    ".........333............",
    "........31113...........",
    ".......3112113..........",
    "......311111113.........",
    "....331111111113........",
    "..331111111111113.......",
    ".3112311111111111333333.",
    "311111111111111111111113",
    ".3112311111111111333333.",
    "..331111111111113.......",
    "....331111111113........",
    "......311111113.........",
    ".......3112113..........",
    "........31113...........",
    ".........333............",
    "........................",
]

# 6: School of 3 Tiny Fish (16x16, 2x2)
ART_C6_SCHOOL = [
    "................",
    "..333....3......",
    ".31213..313.....",
    "31311133113.....",
    ".31113..33......",
    "..333........... ",
    "................",
    "........333...3.",
    ".......31213.313",
    "......3131113113",
    ".......31113.33.",
    "..333...333.....",
    ".31213..3.......",
    "3131113313......",
    ".31113..3.......",
    "..333...........",
]
ART_C6_SCHOOL[5] = "..333..........."

# 7: Pufferfish (16x16, 2x2 — round spiky cute!)
ART_C7_PUFFER = [
    "....3..3..3.....",
    "...313313313....",
    ".3311111111133..",
    "311122111111113.",
    ".312331111111133",
    "3111111111111113",
    ".31111122211113.",
    "3111112222211113",
    ".311112222211133",
    "3111111222111113",
    ".31111111111113.",
    "..331111111133..",
    "...313313313....",
    "....3..3..3.....",
    "................",
    "................",
]

# 8: Reef Butterflyfish (16x8, 2x1 — sleek striped tropical!)
ART_C8_BUTTERFLY = [
    "....33333.......",
    "..331212133..33.",
    ".313121211133113",
    "3111121211111113",
    "3111121211111113",
    ".311121211133113",
    "..331212133..33.",
    "....33333.......",
]

# 9: Sea Turtle (16x16, 2x2 — emerald dome shell!)
ART_C9_TURTLE = [
    "................",
    "......333333....",
    "....3312112133..",
    "...311112111113.",
    ".33312111121113.",
    "3131311211112113",
    "3111333333333333",
    ".33322222222223.",
    "....3322222233..",
    "...3113....3113.",
    "..3113......3113",
    "...33........33.",
    "................",
    "................",
    "................",
    "................",
]

# 10: Swimming Reef Crab (16x8, 2x1 — snapping claws!)
ART_C10_CRAB = [
    ".33..3....3..33.",
    "3113313333133113",
    ".31311111111313.",
    "..311321123113..",
    ".31111111111113.",
    "3133111111113313",
    "3.3.33333333.3.3",
    "..3..3....3..3..",
]

# 11: Seahorse (8x16, 1x2 — tall upright curly tail!)
ART_C11_SEAHORSE = [
    "..3333..",
    ".311213.",
    "33131113",
    "3111113.",
    ".331113.",
    "..312133",
    "..312113",
    "..312113",
    "..312133",
    "...3113.",
    "...3113.",
    "..3113..",
    ".3113...",
    ".313.3..",
    "..333...",
    "........",
]

# 12: Sea Eel (24x8, 3x1 — long sinuous glowing eel!)
ART_C12_EEL = [
    "..3333..........3333....",
    ".3121133......33121133..",
    "3131121133..331121112133",
    "311111121133112111111113",
    ".3331111121121111331113.",
    "....3311112211133..333..",
    "......333333333.........",
    "........................",
]

# 13: Starfish (16x16, 2x2 — chubby smiling sea star!)
ART_C13_STARFISH = [
    ".......33.......",
    "......3113......",
    ".....312213.....",
    ".....311113.....",
    ".33331111113333.",
    "3111113113111113",
    ".31111311311113.",
    "..311111111113..",
    "...3111331113...",
    "...3111111113...",
    "..311113311113..",
    "..31113..31113..",
    ".31113....31113.",
    ".3333......3333.",
    "................",
    "................",
]

# 14: Dolphin (24x16, 3x2 — playful jumping bottle-nose!)
ART_C14_DOLPHIN = [
    "...........333..........",
    "..........31113.........",
    ".......33311113.........",
    ".....331111111133.......",
    "...3311111111111133..33.",
    ".33111321111111111133113",
    "31111111111111111111113.",
    ".333222222221111111113..",
    "....332222222211111113..",
    "......33322223311111113.",
    ".........3113...33...33.",
    "..........33............",
    "........................",
    "........................",
    "........................",
    "........................",
]

# Creature Metadata: (art_grid, tile_w, tile_h, sp_pal, speed_8_8, pattern_id, hp, score_tens)
# pattern_id:
#   0 = gentle slow swell, 1 = pulsing vertical bob, 2 = jet burst, 3 = fast homing shark,
#   4 = wide manta swoop,  5 = playful dolphin arc,  6 = rapid slither, 7 = seabed/diagonal glide
CREATURE_SPECS = [
    (ART_C0_JELLY,     2, 2, 2, 0x00A0, 1, 1, 2),  # 0: Jellyfish (0.62 px/f, pulsing bob)
    (ART_C1_OCTOPUS,   2, 2, 2, 0x00E0, 2, 1, 3),  # 1: Octopus (jet burst!)
    (ART_C2_SHARK,     3, 2, 1, 0x01D0, 3, 2, 5),  # 2: Shark (1.81 px/f, fast homing!)
    (ART_C3_WHALE,     4, 2, 1, 0x0078, 0, 2, 6),  # 3: Whale (0.47 px/f, GIANT majestic swell!)
    (ART_C4_SQUID,     2, 2, 2, 0x0120, 2, 1, 3),  # 4: Squid (fast dart-pause jet!)
    (ART_C5_MANTA,     3, 2, 1, 0x00E8, 4, 2, 4),  # 5: Giant Manta Ray (wide graceful swoop!)
    (ART_C6_SCHOOL,    2, 2, 0, 0x0180, 6, 1, 3),  # 6: Tiny Fish School (1.5 px/f, tight wave!)
    (ART_C7_PUFFER,    2, 2, 0, 0x00B8, 0, 1, 2),  # 7: Pufferfish (0.72 px/f, plump bob!)
    (ART_C8_BUTTERFLY, 2, 1, 0, 0x0140, 6, 1, 2),  # 8: Butterflyfish (1.25 px/f, zippy ripple!)
    (ART_C9_TURTLE,    2, 2, 3, 0x00C8, 7, 1, 3),  # 9: Sea Turtle (0.78 px/f, steady glide!)
    (ART_C10_CRAB,     2, 1, 2, 0x0118, 7, 1, 2),  # 10: Swimming Crab (seabed scuttler!)
    (ART_C11_SEAHORSE, 1, 2, 0, 0x0090, 1, 1, 3),  # 11: Seahorse (0.56 px/f, tall hover!)
    (ART_C12_EEL,      3, 1, 3, 0x0198, 6, 1, 4),  # 12: Sea Eel (1.59 px/f, rapid slither!)
    (ART_C13_STARFISH, 2, 2, 2, 0x00D8, 1, 1, 2),  # 13: Starfish (gentle float!)
    (ART_C14_DOLPHIN,  3, 2, 1, 0x01A8, 5, 1, 4),  # 14: Dolphin (1.65 px/f, playful jump arc!)
]
assert len(CREATURE_SPECS) == 15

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

    # --- BG TILES (Identical iconic scrolling underwater world!) ---
    bg[0x01] = encode_tile([
        "........",".111....","........","....11..","........","........","........","........",
    ])
    bg[0x02] = encode_tile([
        "33333333","32222223","31113113","31113113","33333333","32322223","31311113","31311113",
    ])
    bg[0x03] = encode_tile([
        "33333333","31111113","31222113","31112113","31121113","31111113","31121113","33333333",
    ])
    bg[0x04] = encode_tile([
        "...323..","..3213..",".31213..","..3123..","...3213.","...3123.","..3213..","...323..",
    ])
    bg[0x05] = encode_tile([
        "..323...","32123...",".332323.","...3213.","...323..",".32123..","..3323..","...323..",
    ])
    bg[0x06] = encode_tile([
        "33333333","32211111","32211111","32211111","33333333",".3221111",".3221111",".3221111",
    ])
    bg[0x07] = encode_tile([
        "33333333","11111113","11111113","11111113","33333333","1111113.","1111113.","1111113.",
    ])
    bg[0x08] = encode_tile([".3221111"] * 8)
    bg[0x09] = encode_tile(["1111113."] * 8)
    bg[0x0A] = encode_tile([
        "....33..","...3213.",".332213.","3212113.",".311113.","..32113.","...3113.","....3333",
    ])
    bg[0x0B] = encode_tile([
        "..33....",".3123...",".312233.",".3112123",".311113.",".31123..",".3113...","3333....",
    ])
    bg[0x0C] = encode_tile([
        "..333333",".3212121",".3121212","32121233","31212300","32121302","31212300","32121233",
    ])
    bg[0x0D] = encode_tile([
        "333333..","2121213.","1212123.","33212123","00312123","00321213","00312123","33212123",
    ])
    bg[0x0E] = encode_tile([
        "31212121","32121233","31212300","32121302",".3121300",".3212300","..312300","..333333",
    ])
    bg[0x0F] = encode_tile([
        "12121213","33212123","00312123","00321213","0031213.","0032123.","003213..","333333..",
    ])
    bg[0x10] = encode_tile([
        ".333333.","32111113","31121113","31111213","31211113","31111113","31112113","33333333",
    ])
    bg[0x11] = encode_tile([
        "33333333","22122122","11111111","33333333","31131113","31131113","33333333","31111313",
    ])
    bg[0x12] = encode_tile([
        "2222....",".1111222","........","........","........","........","........","........",
    ])

    # --- SPRITE TILES ---
    # 0x00..0x05: Hero Yellow Submarine (2x2 with 2-frame spinning propeller!)
    sp[0x00] = encode_tile([
        "......33",".....311",".....313","....3313","...31111",".2311111","22311300","22311300",
    ])
    sp[0x01] = encode_tile([
        "3.......","13......","........","33......","1133....","111133..","1111123.","11111223",
    ])
    sp[0x02] = encode_tile([
        "22311300",".2311111","...31111","....3222",".....333","........","........","........",
    ])
    sp[0x03] = encode_tile([
        "11111223","1111123.","111133..","2223....","333.....","........","........","........",
    ])
    sp[0x04] = encode_tile([
        "......33",".....311",".....313","....3313","...31111","..311111",".2311300","22311300",
    ])
    sp[0x05] = encode_tile([
        ".2311300","..311111","...31111","....3222",".....333","........","........","........",
    ])

    # 0x06..0x09: 16x16 1-UP Healing Apple!
    assert slice_meta(ART_APPLE_16, sp, 0x06) == 0x0A

    # 0x0A..0x0B: Spinning Golden Coin
    sp[0x0A] = encode_tile([
        "..3333..",".312213.","31221113","31211113","31211113","31111113",".311113.","..3333..",
    ])
    sp[0x0B] = encode_tile([
        "...33...","..3213..","..3213..","..3213..","..3213..","..3113..","..3113..","...33...",
    ])
    # 0x0C: Bubble Torpedo
    sp[0x0C] = encode_tile([
        "..3333..",".322113.","32211113","32111113","31111113",".311113.","..3333..","........",
    ])
    # 0x0D: Ambient Bubble
    sp[0x0D] = encode_tile([
        ".333....","32113...","31113...",".333....","........","........","........","........",
    ])
    # 0x0E: Heart HUD Icon
    sp[0x0E] = encode_tile([
        "........",".33..33.","31233113","31111113",".311113.","..3113..","...33...","........",
    ])

    # Sprite Font at ASCII codes
    for ch in FONT_5X7:
        sp[ord(ch)] = make_font_tile(ch)

    # Slice ALL 15 Sea Creatures into sprite tiles starting at 0x60!
    base_tiles = []
    cur = 0x60
    for art, tw, th, *_ in CREATURE_SPECS:
        base_tiles.append(cur)
        cur = slice_meta(art, sp, cur)
    assert cur <= 0xFF, f"Sprite tile overflow: {cur}"

    return b"".join(bg) + b"".join(sp), base_tiles


# ==============================================================================
# 3. 3 SLOW CHILL UNDERWATER 4x-LENGTH (128-STEP) SONGS (88–96 BPM!)
# ==============================================================================
def midi_to_nes_timer(midi_note):
    if midi_note <= 0:
        return 0
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (16.0 * freq) - 1.0))))


def midi_to_tri_timer(midi_note):
    if midi_note <= 0:
        return 0
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (32.0 * freq) - 1.0))))


# 3 Totally Contrasting 128-Step Submarine Adventure Tracks (Distinct Keys, Modes, Timbres & Grooves!)
#   Track 0: D Dorian Deep-Sea Mystery     (94 BPM, 25% hollow pulse, syncopated Aquatic-Ambience vibe)
#   Track 1: A Mixolydian Island Reggae    (90 BPM, 12.5% plucky steel-pan pulse, offbeat tropical skank)
#   Track 2: E Minor Lo-Fi Midnight Jazz   (86 BPM, 50% mellow flute pulse, walking jazz bassline)
# 16-bit tempo accumulator per 60Hz frame (carry at 65536 = 1 eighth-note chill step)
SUB_TRACKS = [
    {
        # Track 0: Deep-Sea Mystery (D Dorian · 94 BPM -> inc = 3422, 25% duty = 0x70)
        "inc": 3422,
        "duty": 0x70,
        "mel": [
            # A1: Floating Dorian motif (D5 - F5 - A5 - G5 - E5 - C5 - D5)
            74,0,0,77, 81,0,79,0, 76,0,0,72, 74,0,0,0,
            74,0,77,0, 81,0,83,0, 81,0,79,0, 76,0,0,0,
            77,0,0,81, 86,0,84,0, 81,0,79,0, 77,0,76,0,
            74,0,72,0, 69,0,72,0, 74,0,0,0,  0,0,69,0,
            # B1: Bioluminescent coral cavern (high soaring Dorian swell!)
            86,0,0,84, 81,0,79,0, 77,0,0,76, 74,0,0,0,
            84,0,0,81, 79,0,76,0, 77,0,79,0, 81,0,0,0,
            86,0,84,0, 83,0,81,0, 79,0,77,0, 76,0,72,0,
            74,0,76,0, 77,0,76,0, 74,0,0,0,  74,0,0,0,
        ],
        "harm": [
            69,0,0,72, 74,0,72,0, 69,0,0,67, 69,0,0,0,
            69,0,72,0, 74,0,76,0, 74,0,72,0, 69,0,0,0,
            72,0,0,74, 77,0,76,0, 74,0,72,0, 72,0,69,0,
            69,0,67,0, 65,0,67,0, 69,0,0,0,  0,0,65,0,
            77,0,0,76, 74,0,72,0, 69,0,0,69, 69,0,0,0,
            76,0,0,74, 72,0,69,0, 72,0,74,0, 74,0,0,0,
            77,0,76,0, 74,0,74,0, 72,0,69,0, 69,0,67,0,
            69,0,69,0, 72,0,69,0, 69,0,0,0,  69,0,0,0,
        ],
        "bass": [
            50,0,0,50, 57,0,55,0, 48,0,0,55, 50,0,57,0,
            50,0,0,57, 55,0,52,0, 48,0,55,0, 52,0,55,0,
            53,0,0,57, 55,0,50,0, 53,0,50,0, 48,0,52,0,
            50,0,48,0, 57,0,55,0, 50,0,57,0, 50,0,55,0,
            58,0,0,53, 57,0,50,0, 55,0,0,50, 50,0,57,0,
            48,0,0,55, 52,0,55,0, 53,0,57,0, 57,0,52,0,
            58,0,53,0, 55,0,50,0, 53,0,57,0, 48,0,55,0,
            50,0,55,0, 57,0,55,0, 50,0,57,0, 50,0,0,0,
        ],
    },
    {
        # Track 1: Tropical Island Reggae (A Mixolydian · 90 BPM -> inc = 3277, 12.5% plucky steel-pan = 0x30)
        "inc": 3277,
        "duty": 0x30,
        "mel": [
            # A2: Syncopated island marimba/steel-pan offbeat bounce!
            0,81,0,85, 88,0,85,0, 0,83,0,81, 79,0,0,0,
            0,78,0,81, 85,0,81,0, 0,79,0,76, 81,0,0,0,
            0,81,0,85, 88,0,90,0, 88,0,85,0, 83,0,81,0,
            0,79,0,83, 81,0,76,0, 81,0,0,0,  0,0,76,0,
            # B2: Sunny lagoon dub bridge!
            0,86,0,88, 86,0,81,0, 0,85,0,83, 81,0,0,0,
            0,79,0,83, 86,0,83,0, 0,81,0,79, 76,0,0,0,
            0,81,0,85, 88,0,85,0, 0,86,0,83, 81,0,79,0,
            0,81,0,85, 83,0,79,0, 81,0,0,0,  81,0,0,0,
        ],
        "harm": [
            # Crisp reggae offbeat skank chords!
            0,0,76,0, 0,0,76,0, 0,0,74,0, 0,0,74,0,
            0,0,73,0, 0,0,73,0, 0,0,71,0, 0,0,73,0,
            0,0,76,0, 0,0,78,0, 0,0,76,0, 0,0,74,0,
            0,0,74,0, 0,0,71,0, 0,0,73,0, 0,0,71,0,
            0,0,78,0, 0,0,74,0, 0,0,76,0, 0,0,73,0,
            0,0,74,0, 0,0,74,0, 0,0,71,0, 0,0,71,0,
            0,0,76,0, 0,0,76,0, 0,0,74,0, 0,0,74,0,
            0,0,73,0, 0,0,74,0, 0,0,73,0, 0,0,0,0,
        ],
        "bass": [
            57,0,0,52, 57,0,61,0, 55,0,0,50, 55,0,59,0,
            54,0,0,49, 54,0,57,0, 52,0,0,59, 57,0,52,0,
            57,0,0,52, 57,0,61,0, 54,0,0,57, 55,0,50,0,
            55,0,0,50, 52,0,59,0, 57,0,52,0, 57,0,55,0,
            50,0,0,57, 50,0,54,0, 57,0,0,52, 57,0,61,0,
            55,0,0,50, 55,0,59,0, 52,0,0,59, 52,0,55,0,
            57,0,0,52, 57,0,61,0, 50,0,0,57, 55,0,50,0,
            57,0,52,0, 55,0,50,0, 57,0,52,0, 57,0,0,0,
        ],
    },
    {
        # Track 2: Midnight Deep-Sea Lo-Fi Jazz (E Minor · 86 BPM -> inc = 3131, 50% warm flute = 0xB0)
        "inc": 3131,
        "duty": 0xB0,
        "mel": [
            # A3: Soulful Em9 walking jazz cruise!
            76,0,0,79, 83,0,0,81, 79,0,78,0, 74,0,0,0,
            72,0,0,76, 79,0,78,0, 76,0,74,0, 71,0,0,0,
            76,0,79,0, 83,0,86,0, 84,0,83,0, 81,0,79,0,
            78,0,0,81, 79,0,74,0, 76,0,0,0,  0,0,71,0,
            # B3: Dreamy midnight bioluminescence!
            84,0,0,83, 79,0,76,0, 81,0,0,79, 76,0,0,0,
            83,0,0,81, 78,0,74,0, 79,0,78,0, 74,0,0,0,
            76,0,79,0, 83,0,81,0, 79,0,76,0, 74,0,78,0,
            79,0,78,0, 76,0,74,0, 76,0,0,0,  76,0,0,0,
        ],
        "harm": [
            71,0,0,74, 76,0,0,74, 71,0,71,0, 69,0,0,0,
            67,0,0,71, 72,0,71,0, 71,0,69,0, 66,0,0,0,
            71,0,74,0, 76,0,79,0, 76,0,76,0, 74,0,72,0,
            71,0,0,74, 71,0,69,0, 71,0,0,0,  0,0,66,0,
            76,0,0,76, 72,0,71,0, 74,0,0,72, 69,0,0,0,
            74,0,0,74, 71,0,69,0, 71,0,71,0, 69,0,0,0,
            71,0,74,0, 76,0,74,0, 72,0,71,0, 69,0,71,0,
            71,0,71,0, 71,0,69,0, 71,0,0,0,  71,0,0,0,
        ],
        "bass": [
            # Smooth walking jazz bass (quarter-note walk!)
            52,0,55,0, 59,0,62,0, 60,0,59,0, 57,0,55,0,
            48,0,52,0, 55,0,59,0, 57,0,55,0, 54,0,50,0,
            52,0,55,0, 59,0,62,0, 60,0,57,0, 55,0,52,0,
            54,0,57,0, 59,0,54,0, 52,0,59,0, 52,0,50,0,
            48,0,52,0, 55,0,59,0, 57,0,52,0, 57,0,55,0,
            54,0,57,0, 59,0,54,0, 55,0,52,0, 50,0,54,0,
            52,0,55,0, 59,0,57,0, 55,0,52,0, 50,0,54,0,
            52,0,55,0, 54,0,50,0, 52,0,59,0, 52,0,0,0,
        ],
    },
]

MIDI_MIN = 48
MIDI_MAX = 90
PULSE_LO_TBL = [0] + [midi_to_nes_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
PULSE_HI_TBL = [0] + [(midi_to_nes_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_LO_TBL   = [0] + [midi_to_tri_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_HI_TBL   = [0] + [(midi_to_tri_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]


def enc_note(m):
    return 0 if m <= 0 else (m - MIDI_MIN + 1)


# ==============================================================================
# 4. SEAMLESS 512px SCROLLING UNDERWATER NAMETABLE PAIR
# ==============================================================================
def build_nametable_pair():
    nt0 = bytearray(960); attr0 = bytearray(64)
    nt1 = bytearray(960); attr1 = bytearray(64)

    def set_t(nt, cx, cy, tile):
        nt[cy * 32 + cx] = tile

    def set_a(attr, bx, by, pal):
        idx = (by >> 1) * 8 + (bx >> 1)
        shift = ((by & 1) << 2) | ((bx & 1) << 1)
        attr[idx] = (attr[idx] & ~(3 << shift)) | ((pal & 3) << shift)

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

    # NT0: Giant Pineapple House + [Brick][?][Brick] + Sky Vine + Pipe + Kelp
    for cx, cy in [(4,6),(12,9),(24,6),(28,11),(16,15)]:
        set_t(nt0, cx, cy, 0x01)
    set_t(nt0, 6, 20, 0x0A); set_t(nt0, 7, 20, 0x0B)
    set_t(nt0, 6, 21, 0x0A); set_t(nt0, 7, 21, 0x0B)
    set_a(attr0, 3, 10, 2)
    set_t(nt0, 6, 22, 0x0C); set_t(nt0, 7, 22, 0x0D)
    set_t(nt0, 6, 23, 0x0C); set_t(nt0, 7, 23, 0x0D)
    set_t(nt0, 6, 24, 0x0E); set_t(nt0, 7, 24, 0x0F)
    set_t(nt0, 6, 25, 0x0E); set_t(nt0, 7, 25, 0x0F)
    set_a(attr0, 3, 11, 1); set_a(attr0, 3, 12, 1)

    set_t(nt0, 18, 16, 0x02); set_t(nt0, 19, 16, 0x03); set_t(nt0, 20, 16, 0x02)
    set_a(attr0, 9, 8, 3); set_a(attr0, 10, 8, 1)
    for vy in range(6, 16):
        set_t(nt0, 19, vy, 0x05)
        set_a(attr0, 9, vy >> 1, 2)

    set_t(nt0, 26, 22, 0x06); set_t(nt0, 27, 22, 0x07)
    for r in (23, 24, 25):
        set_t(nt0, 26, r, 0x08); set_t(nt0, 27, r, 0x09)
    set_a(attr0, 13, 11, 2); set_a(attr0, 13, 12, 2)

    for kx, kh in [(2, 4), (12, 3), (14, 5), (22, 4), (30, 3)]:
        for s in range(kh):
            set_t(nt0, kx, 25 - s, 0x04)
            set_a(attr0, kx >> 1, (25 - s) >> 1, 2)

    # NT1: Coral Rock Mound + ?-Block Trio + Double Pipes + Kelp
    for cx, cy in [(6,7),(15,6),(26,8),(10,14),(22,13)]:
        set_t(nt1, cx, cy, 0x01)
    for r in (22, 23, 24, 25):
        for c in (4, 5, 6, 7):
            if r == 22 and c in (4, 7):
                continue
            set_t(nt1, c, r, 0x10)
    set_a(attr1, 2, 11, 1); set_a(attr1, 3, 11, 1)
    set_a(attr1, 2, 12, 1); set_a(attr1, 3, 12, 1)

    set_t(nt1, 12, 14, 0x03); set_t(nt1, 13, 14, 0x02); set_t(nt1, 14, 14, 0x03)
    set_t(nt1, 15, 14, 0x02); set_t(nt1, 16, 14, 0x03)
    set_a(attr1, 6, 7, 3); set_a(attr1, 7, 7, 3); set_a(attr1, 8, 7, 3)

    set_t(nt1, 20, 20, 0x06); set_t(nt1, 21, 20, 0x07)
    for r in range(21, 26):
        set_t(nt1, 20, r, 0x08); set_t(nt1, 21, r, 0x09)
    set_a(attr1, 10, 10, 2); set_a(attr1, 10, 11, 2); set_a(attr1, 10, 12, 2)

    set_t(nt1, 26, 23, 0x06); set_t(nt1, 27, 23, 0x07)
    for r in (24, 25):
        set_t(nt1, 26, r, 0x08); set_t(nt1, 27, r, 0x09)
    set_a(attr1, 13, 11, 2); set_a(attr1, 13, 12, 2)

    for kx, kh in [(1, 4), (10, 5), (17, 3), (24, 4), (30, 5)]:
        for s in range(kh):
            set_t(nt1, kx, 25 - s, 0x04)
            set_a(attr1, kx >> 1, (25 - s) >> 1, 2)

    return bytes(nt0 + attr0), bytes(nt1 + attr1)


# ==============================================================================
# 5. 6502 SIDE-SCROLLING ENGINE (15 SEA CREATURES + 1-UP APPLES + 3 CHILL SONGS)
# ==============================================================================
def build_prg_rom(base_tiles):
    a = Asm6502(origin=0x8000)

    # Zero-page memory map
    ZP_NMI_DONE = 0x00
    ZP_FRAME    = 0x01
    ZP_PAD      = 0x02
    ZP_PAD_PREV = 0x03
    ZP_SCROLL_X = 0x04
    ZP_NT_BIT   = 0x05
    ZP_STATE    = 0x06   # 0=TITLE, 1=PLAYING, 2=GAME OVER
    ZP_RNG      = 0x07

    ZP_SUB_X    = 0x08
    ZP_SUB_Y    = 0x09
    ZP_HEARTS   = 0x0A   # starts 3, max 5 with 1-Up Apples!
    ZP_INV      = 0x0B

    ZP_TORP_ACT = 0x0C
    ZP_TORP_X   = 0x0D
    ZP_TORP_Y   = 0x0E

    ZP_SC0      = 0x10   # thousands
    ZP_SC1      = 0x11   # hundreds
    ZP_SC2      = 0x12   # tens
    ZP_SC3      = 0x13   # ones

    # 3 Active Sea Creatures (parallel 3-byte arrays in ZP!)
    ZP_CRE_TYPE = 0x18   # 3 bytes: 0..14
    ZP_CRE_XHI  = 0x1B   # 3 bytes: integer X
    ZP_CRE_XLO  = 0x1E   # 3 bytes: fractional X
    ZP_CRE_BY   = 0x21   # 3 bytes: base lane Y
    ZP_CRE_Y    = 0x24   # 3 bytes: live Y
    ZP_CRE_PH   = 0x27   # 3 bytes: swim phase counter
    ZP_CRE_HP   = 0x2A   # 3 bytes: HP (1 or 2)

    # 2 Spinning Coins
    ZP_COIN_X   = 0x30   # 2 bytes
    ZP_COIN_Y   = 0x32   # 2 bytes

    # 1-Up Healing Apple!
    ZP_APP_ACT  = 0x34   # 0=inactive, 1=floating across screen!
    ZP_APP_X    = 0x35
    ZP_APP_BY   = 0x36
    ZP_APP_Y    = 0x37
    ZP_APP_CD   = 0x38   # spawn cooldown counter

    # 3 Ambient rising bubbles
    ZP_BUB_X    = 0x3C   # 3 bytes
    ZP_BUB_Y    = 0x3F   # 3 bytes

    # Soft SFX Engine (Pulse 2)
    ZP_SFX_KIND = 0x44   # 0=none, 1=coin, 2=torp, 3=fish hit, 4=hurt, 5=1-UP APPLE!
    ZP_SFX_TMR  = 0x45
    ZP_SFX_PLO  = 0x46
    ZP_SFX_PHI  = 0x47

    # 3-Song 128-Step Chill Music Engine
    ZP_MUS_TRK  = 0x48   # 0, 1, 2
    ZP_MUS_STEP = 0x49   # 0..127
    ZP_MUS_ACLO = 0x4A
    ZP_MUS_ACHI = 0x4B
    ZP_MUS_ENV  = 0x4C
    ZP_MUS_HENV = 0x4D
    ZP_MPTR_LO  = 0x4E
    ZP_MPTR_HI  = 0x4F

    # Scratch temps
    ZP_PTR_LO   = 0x50
    ZP_PTR_HI   = 0x51
    ZP_TMP0     = 0x52
    ZP_TMP1     = 0x53
    ZP_TMP2     = 0x54
    ZP_TMP3     = 0x55
    ZP_TMP4     = 0x56
    ZP_OAM_IDX  = 0x57
    ZP_CRE_IDX  = 0x58

    # -------------------- RESET --------------------
    a.label("reset")
    a.emit("SEI")
    a.emit("CLD")
    a.emit("LDX", "imm", 0x40); a.emit("STX", "abs", 0x4017)
    a.emit("LDX", "imm", 0xFF); a.emit("TXS")
    a.emit("INX")
    a.emit("STX", "abs", 0x2000)
    a.emit("STX", "abs", 0x2001)
    a.emit("STX", "abs", 0x4010)

    a.label("vb1")
    a.emit("BIT", "abs", 0x2002)
    a.emit("BPL", "rel", "vb1")

    a.emit("LDA", "imm", 0x00)
    a.emit("TAX")
    a.label("clr_ram")
    a.emit("STA", "zpx", 0x00)
    a.emit("STA", "abx", 0x0200)
    a.emit("STA", "abx", 0x0300)
    a.emit("INX")
    a.emit("BNE", "rel", "clr_ram")

    a.label("vb2")
    a.emit("BIT", "abs", 0x2002)
    a.emit("BPL", "rel", "vb2")

    # Upload Vibrant Underwater Palette ($3F00)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("pal_lp")
    a.emit("LDA", "abx", "pal_data")
    a.emit("STA", "abs", 0x2007)
    a.emit("INX")
    a.emit("CPX", "imm", 32)
    a.emit("BNE", "rel", "pal_lp")

    # Upload NT0 -> $2000 and NT1 -> $2400
    a.emit("LDA", "imm", "<nt0_data"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt0_data"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")

    a.emit("LDA", "imm", "<nt1_data"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt1_data"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")

    # Enable APU channels (Pulse1 + Pulse2 + Triangle + Noise)
    a.emit("LDA", "imm", 0x0F); a.emit("STA", "abs", 0x4015)

    a.emit("LDA", "imm", 0x5D); a.emit("STA", "zp", ZP_RNG)
    a.emit("JSR", "abs", "init_world")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STATE)  # Title ready state

    # Enable NMI + Rendering
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x1E); a.emit("STA", "abs", 0x2001)

    # -------------------- MAIN 60Hz LOOP --------------------
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_DONE)
    a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_NMI_DONE)

    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "next_rng")
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_game")
    a.emit("JSR", "abs", "build_oam")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_sfx")
    a.emit("JMP", "abs", "main_loop")

    # -------------------- HELPERS --------------------
    a.label("copy_1k")
    a.emit("LDX", "imm", 4)
    a.emit("LDY", "imm", 0)
    a.label("c1k_lp")
    a.emit("LDA", "iny", ZP_PTR_LO)
    a.emit("STA", "abs", 0x2007)
    a.emit("INY")
    a.emit("BNE", "rel", "c1k_lp")
    a.emit("INC", "zp", ZP_PTR_HI)
    a.emit("DEX")
    a.emit("BNE", "rel", "c1k_lp")
    a.emit("RTS")

    # Fast 8-bit Galois LFSR RNG (period 255)
    a.label("next_rng")
    a.emit("LDA", "zp", ZP_RNG)
    a.emit("LSR")
    a.emit("BCC", "rel", "rng_ok")
    a.emit("EOR", "imm", 0xB8)
    a.label("rng_ok")
    a.emit("STA", "zp", ZP_RNG)
    a.emit("RTS")

    # -------------------- NMI (OAM DMA + SMOOTH SCROLL) --------------------
    a.label("nmi")
    a.emit("PHA")
    a.emit("TXA"); a.emit("PHA")
    a.emit("TYA"); a.emit("PHA")

    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)

    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "zp", ZP_SCROLL_X); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "zp", ZP_NT_BIT)
    a.emit("AND", "imm", 0x01)
    a.emit("ORA", "imm", 0x88)
    a.emit("STA", "abs", 0x2000)

    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_NMI_DONE)
    a.emit("PLA"); a.emit("TAY")
    a.emit("PLA"); a.emit("TAX")
    a.emit("PLA")
    a.emit("RTI")

    a.label("irq")
    a.emit("RTI")

    # -------------------- READ JOYPAD --------------------
    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 8)
    a.label("rp_lp")
    a.emit("LDA", "abs", 0x4016)
    a.emit("LSR")
    a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX")
    a.emit("BNE", "rel", "rp_lp")
    a.emit("RTS")

    # -------------------- INIT WORLD --------------------
    a.label("init_world")
    a.emit("LDA", "imm", 52);  a.emit("STA", "zp", ZP_SUB_X)
    a.emit("LDA", "imm", 96);  a.emit("STA", "zp", ZP_SUB_Y)
    a.emit("LDA", "imm", 3);   a.emit("STA", "zp", ZP_HEARTS)
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_INV)
    a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("STA", "zp", ZP_SC0); a.emit("STA", "zp", ZP_SC1)
    a.emit("STA", "zp", ZP_SC2); a.emit("STA", "zp", ZP_SC3)
    a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_APP_CD)

    # Spawn 3 varied initial sea creatures staggered across right side!
    a.emit("LDX", "imm", 0); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 170); a.emit("STA", "zp", ZP_CRE_XHI + 0)
    a.emit("LDX", "imm", 1); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 220); a.emit("STA", "zp", ZP_CRE_XHI + 1)
    a.emit("LDX", "imm", 2); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 252); a.emit("STA", "zp", ZP_CRE_XHI + 2)

    # 2 Coins
    a.emit("LDA", "imm", 140); a.emit("STA", "zp", ZP_COIN_X + 0)
    a.emit("LDA", "imm", 68);  a.emit("STA", "zp", ZP_COIN_Y + 0)
    a.emit("LDA", "imm", 230); a.emit("STA", "zp", ZP_COIN_X + 1)
    a.emit("LDA", "imm", 136); a.emit("STA", "zp", ZP_COIN_Y + 1)

    # 3 Bubbles
    a.emit("LDA", "imm", 60);  a.emit("STA", "zp", ZP_BUB_X + 0)
    a.emit("LDA", "imm", 150); a.emit("STA", "zp", ZP_BUB_X + 1)
    a.emit("LDA", "imm", 215); a.emit("STA", "zp", ZP_BUB_X + 2)
    a.emit("LDA", "imm", 170); a.emit("STA", "zp", ZP_BUB_Y + 0)
    a.emit("LDA", "imm", 110); a.emit("STA", "zp", ZP_BUB_Y + 1)
    a.emit("LDA", "imm", 60);  a.emit("STA", "zp", ZP_BUB_Y + 2)
    a.emit("RTS")

    # -------------------- SPAWN RANDOM SEA CREATURE (0..14) IN SLOT X --------------------
    a.label("spawn_creature")
    a.emit("JSR", "abs", "next_rng")
    # Pick type 0..14 cleanly: A = RNG & 0x0F; if A == 15 -> A = (FRAME + X) & 0x07
    a.emit("AND", "imm", 0x0F)
    a.emit("CMP", "imm", 15)
    a.emit("BCC", "rel", "sc_t_ok")
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x07)
    a.label("sc_t_ok")
    a.emit("STA", "zpx", ZP_CRE_TYPE)
    a.emit("TAY")  # Y = creature type 0..14

    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_CRE_XHI)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "aby", "cre_hp"); a.emit("STA", "zpx", ZP_CRE_HP)
    a.emit("JSR", "abs", "next_rng")
    a.emit("STA", "zpx", ZP_CRE_PH)

    # Pick appropriate lane Y based on creature type!
    # Crab (type 10) hugs seabed Y=174; Whale (3) / Manta (5) mid-ocean; others spread Y=44..160!
    a.emit("CPY", "imm", 10)
    a.emit("BNE", "rel", "sc_not_crab")
    a.emit("LDA", "imm", 174)
    a.emit("JMP", "abs", "sc_set_y")
    a.label("sc_not_crab")
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x5F)  # 0..95
    a.emit("CLC"); a.emit("ADC", "imm", 48)  # 48..143 (safe middle lanes!)
    a.label("sc_set_y")
    a.emit("STA", "zpx", ZP_CRE_BY)
    a.emit("STA", "zpx", ZP_CRE_Y)
    a.emit("RTS")

    # -------------------- ADD SCORE (A = TENS TO ADD, e.g. 5 = +50) --------------------
    a.label("add_score_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("as2_lp")
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as2_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("JMP", "abs", "as2_lp")
    a.label("as2_ok")
    a.emit("STA", "zp", ZP_SC2)
    a.emit("LDA", "zp", ZP_SC1)
    a.label("as1_lp")
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as1_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("JMP", "abs", "as1_lp")
    a.label("as1_ok")
    a.emit("STA", "zp", ZP_SC1)
    a.emit("LDA", "zp", ZP_SC0)
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as_ret")
    a.emit("LDA", "imm", 9); a.emit("STA", "zp", ZP_SC0)
    a.label("as_ret")
    a.emit("RTS")

    # -------------------- UPDATE GAME --------------------
    a.label("update_game")
    # Optional SELECT press cycles between the 3 chill songs anytime!
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x20)
    a.emit("BEQ", "rel", "no_song_sw")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("AND", "imm", 0x20)
    a.emit("BNE", "rel", "no_song_sw")
    a.emit("INC", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_TRK)
    a.emit("CMP", "imm", 3)
    a.emit("BCC", "rel", "sw_ok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("sw_ok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_STEP)
    a.label("no_song_sw")

    # Ambient world scroll (gentle 0.5 px/f on title, 1 px/f playing!)
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("CMP", "imm", 1)
    a.emit("BEQ", "rel", "ug_play")

    # Title or Game Over: gentle scroll + press A/B/START to play!
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x01)
    a.emit("BNE", "rel", "ug_chk_start")
    a.emit("INC", "zp", ZP_SCROLL_X)
    a.emit("BNE", "rel", "ug_chk_start")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("ug_chk_start")
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0xD0)
    a.emit("BEQ", "rel", "ug_title_ret")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("AND", "imm", 0xD0)
    a.emit("BNE", "rel", "ug_title_ret")
    a.emit("JSR", "abs", "init_world")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STATE)
    a.label("ug_title_ret")
    a.emit("RTS")

    # ---- ACTIVE GAMEPLAY ----
    a.label("ug_play")
    # Scroll underwater stage smoothly (faster when holding B turbo!)
    a.emit("INC", "zp", ZP_SCROLL_X)
    a.emit("BNE", "rel", "sc1_ok")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc1_ok")
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x40)  # B = Turbo!
    a.emit("BEQ", "rel", "sc2_ok")
    a.emit("INC", "zp", ZP_SCROLL_X)
    a.emit("BNE", "rel", "sc2_ok")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc2_ok")

    # Invincibility timer
    a.emit("LDA", "zp", ZP_INV)
    a.emit("BEQ", "rel", "inv_0")
    a.emit("DEC", "zp", ZP_INV)
    a.label("inv_0")

    # ---- SUBMARINE 4-WAY MOVEMENT (2 px/f, B = 3 px/f!) ----
    a.emit("LDA", "imm", 2)
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x40)
    a.emit("BEQ", "rel", "mv_u")
    a.emit("INC", "zp", ZP_TMP0)

    a.label("mv_u")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "mv_d")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 30); a.emit("BCS", "rel", "mvu_s"); a.emit("LDA", "imm", 30)
    a.label("mvu_s"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("mv_d")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x04); a.emit("BEQ", "rel", "mv_l")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 184); a.emit("BCC", "rel", "mvd_s"); a.emit("LDA", "imm", 184)
    a.label("mvd_s"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("mv_l")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x02); a.emit("BEQ", "rel", "mv_r")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 14); a.emit("BCS", "rel", "mvl_s"); a.emit("LDA", "imm", 14)
    a.label("mvl_s"); a.emit("STA", "zp", ZP_SUB_X)

    a.label("mv_r")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x01); a.emit("BEQ", "rel", "chk_fire")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 216); a.emit("BCC", "rel", "mvr_s"); a.emit("LDA", "imm", 216)
    a.label("mvr_s"); a.emit("STA", "zp", ZP_SUB_X)

    # ---- BUBBLE TORPEDO (A = Fire!) ----
    a.label("chk_fire")
    a.emit("LDA", "zp", ZP_TORP_ACT)
    a.emit("BNE", "rel", "upd_torp")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x80); a.emit("BEQ", "rel", "torp_done")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0x80); a.emit("BNE", "rel", "torp_done")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 16); a.emit("STA", "zp", ZP_TORP_X)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 5);  a.emit("STA", "zp", ZP_TORP_Y)
    a.emit("JSR", "abs", "sfx_torp")
    a.emit("JMP", "abs", "torp_done")

    a.label("upd_torp")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TORP_X); a.emit("ADC", "imm", 4)
    a.emit("BCC", "rel", "tp_keep")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("JMP", "abs", "torp_done")
    a.label("tp_keep")
    a.emit("STA", "zp", ZP_TORP_X)
    a.label("torp_done")

    # ---- UPDATE ALL 3 ACTIVE SEA CREATURES (15 TYPES x 8 SWIM PATTERNS!) ----
    a.emit("LDX", "imm", 0)
    a.label("cre_loop")
    a.emit("STX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_TYPE)
    a.emit("TAY")  # Y = type (0..14)
    a.emit("INC", "zpx", ZP_CRE_PH)

    # 1. Compute horizontal speed (from cre_spd_hi / cre_spd_lo, modulated if Jet Burst pattern 2!)
    a.emit("LDA", "aby", "cre_spd_lo"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "aby", "cre_spd_hi"); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "aby", "cre_pat")
    a.emit("CMP", "imm", 2)
    a.emit("BNE", "rel", "cre_mvx")
    # Pattern 2 (Octopus / Squid): Jet Burst! Fast when (phase & 0x20) == 0, hover-slow otherwise!
    a.emit("LDA", "zpx", ZP_CRE_PH)
    a.emit("AND", "imm", 0x20)
    a.emit("BEQ", "rel", "cre_jet_fast")
    a.emit("LDA", "imm", 0x48); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_TMP1)
    a.emit("JMP", "abs", "cre_mvx")
    a.label("cre_jet_fast")
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_TMP1)

    a.label("cre_mvx")
    a.emit("SEC")
    a.emit("LDA", "zpx", ZP_CRE_XLO); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("SBC", "zp", ZP_TMP1)
    a.emit("BCS", "rel", "cre_x_ok")
    # Wrapped off left edge -> respawn a fresh random sea creature (0..14)!
    a.emit("JSR", "abs", "spawn_creature")
    a.emit("JMP", "abs", "cre_next")
    a.label("cre_x_ok")
    a.emit("STA", "zpx", ZP_CRE_XHI)

    # 2. Compute unique Y motion based on pattern (0..7)!
    a.emit("LDA", "aby", "cre_pat")
    a.emit("CMP", "imm", 3)
    a.emit("BEQ", "rel", "pat_shark")
    a.emit("CMP", "imm", 7)
    a.emit("BEQ", "rel", "pat_glide")

    # Sine-based patterns (0=swell, 1=bob, 2=jet, 4=manta swoop, 5=dolphin arc, 6=rapid slither)
    a.emit("STA", "zp", ZP_TMP2)  # save pattern
    a.emit("LDA", "zpx", ZP_CRE_PH)
    a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 6)
    a.emit("BNE", "rel", "sin_not_fast")
    a.emit("ASL")  # Fast slither = 2x frequency!
    a.emit("JMP", "abs", "sin_idx")
    a.label("sin_not_fast")
    a.emit("CPY", "imm", 0)
    a.emit("BNE", "rel", "sin_mid")
    a.emit("LSR")  # Slow swell = half frequency
    a.label("sin_mid")
    a.emit("LSR")
    a.label("sin_idx")
    a.emit("AND", "imm", 0x1F)  # 32-entry sine table!
    a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")  # signed -24..+24
    # Scale amplitude by pattern! (4 & 5 = full ±24; 1 & 2 = half ±12; 0 & 6 = quarter ±6!)
    a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 4); a.emit("BEQ", "rel", "sin_apply")
    a.emit("CPY", "imm", 5); a.emit("BEQ", "rel", "sin_apply")
    # Signed divide by 2
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CPY", "imm", 1); a.emit("BEQ", "rel", "sin_apply")
    a.emit("CPY", "imm", 2); a.emit("BEQ", "rel", "sin_apply")
    # Signed divide by 4
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.label("sin_apply")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY)
    a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "sy_lo"); a.emit("LDA", "imm", 32)
    a.label("sy_lo")
    a.emit("CMP", "imm", 178); a.emit("BCC", "rel", "sy_st"); a.emit("LDA", "imm", 178)
    a.label("sy_st")
    a.emit("STA", "zpx", ZP_CRE_Y)
    a.emit("JMP", "abs", "cre_cols")

    # Pattern 3 (Shark): Gentle homing toward Submarine's Y every 4 frames!
    a.label("pat_shark")
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x03)
    a.emit("BNE", "rel", "cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_Y)
    a.emit("CMP", "zp", ZP_SUB_Y)
    a.emit("BEQ", "rel", "cre_cols")
    a.emit("BCC", "rel", "shk_dn")
    a.emit("DEC", "zpx", ZP_CRE_Y)
    a.emit("JMP", "abs", "cre_cols")
    a.label("shk_dn")
    a.emit("INC", "zpx", ZP_CRE_Y)
    a.emit("JMP", "abs", "cre_cols")

    # Pattern 7 (Sea Turtle / Seabed Crab): Steady gentle wave near lane
    a.label("pat_glide")
    a.emit("LDA", "zpx", ZP_CRE_PH)
    a.emit("LSR"); a.emit("LSR")
    a.emit("AND", "imm", 0x1F)
    a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")  # tiny ±3px scuttle
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY)
    a.emit("STA", "zpx", ZP_CRE_Y)

    # 3. Collisions (Torpedo vs Creature, and Submarine vs Creature!)
    a.label("cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_hitw"); a.emit("STA", "zp", ZP_TMP3)  # creature hitbox W
    a.emit("LDA", "aby", "cre_hith"); a.emit("STA", "zp", ZP_TMP4)  # creature hitbox H

    # Check Torpedo Hit!
    a.emit("LDA", "zp", ZP_TORP_ACT)
    a.emit("BEQ", "rel", "chk_sub_hit")
    a.emit("LDA", "zp", ZP_TORP_X)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI)
    a.emit("CMP", "zp", ZP_TMP3)
    a.emit("BCS", "rel", "chk_sub_hit")
    a.emit("LDA", "zp", ZP_TORP_Y)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y)
    a.emit("CMP", "zp", ZP_TMP4)
    a.emit("BCS", "rel", "chk_sub_hit")
    # TORPEDO HIT CREATURE!
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("DEC", "zpx", ZP_CRE_HP)
    a.emit("BNE", "rel", "cre_hurt_only")
    a.emit("LDA", "aby", "cre_pts")
    a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("JSR", "abs", "spawn_creature")
    a.emit("JMP", "abs", "cre_next")
    a.label("cre_hurt_only")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("JMP", "abs", "cre_next")

    # Check Submarine vs Creature!
    a.label("chk_sub_hit")
    a.emit("LDA", "zp", ZP_INV)
    a.emit("BNE", "rel", "cre_next")
    # Sub center approx (SUB_X+8, SUB_Y+8) inside [CRE_X-6 .. CRE_X+W+2] x [CRE_Y-6 .. CRE_Y+H]
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI)
    a.emit("CMP", "zp", ZP_TMP3)
    a.emit("BCS", "rel", "cre_next")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y)
    a.emit("CMP", "zp", ZP_TMP4)
    a.emit("BCS", "rel", "cre_next")
    # SUBMARINE HURT!
    a.emit("LDA", "imm", 75); a.emit("STA", "zp", ZP_INV)
    a.emit("JSR", "abs", "sfx_hurt")
    a.emit("DEC", "zp", ZP_HEARTS)
    a.emit("BNE", "rel", "cre_next")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_STATE)  # Game Over!
    a.emit("RTS")

    a.label("cre_next")
    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("INX")
    a.emit("CPX", "imm", 3)
    a.emit("BCS", "rel", "upd_coins")
    a.emit("JMP", "abs", "cre_loop")

    # ---- UPDATE 2 SPINNING COINS ----
    a.label("upd_coins")
    a.emit("LDX", "imm", 0)
    a.label("cn_lp")
    a.emit("DEC", "zpx", ZP_COIN_X)
    a.emit("BNE", "rel", "cn_chk")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.label("cn_chk")
    # Sub touch coin? |SUB_X+4 - COIN_X| < 14 and |SUB_Y+4 - COIN_Y| < 14
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_X)
    a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "cn_nxt")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_Y)
    a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "cn_nxt")
    # Coin collected! (+10 pts)
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_coin")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.label("cn_nxt")
    a.emit("INX"); a.emit("CPX", "imm", 2)
    a.emit("BNE", "rel", "cn_lp")

    # ---- UPDATE 1-UP HEALING APPLE (PERIODIC RANDOM SPAWN!) ----
    a.label("upd_apple")
    a.emit("LDA", "zp", ZP_APP_ACT)
    a.emit("BNE", "rel", "app_move")
    # Inactive: countdown cooldown, then roll probability!
    a.emit("DEC", "zp", ZP_APP_CD)
    a.emit("BEQ", "rel", "app_roll")
    a.emit("JMP", "abs", "upd_bubs")
    a.label("app_roll")
    a.emit("LDA", "imm", 210); a.emit("STA", "zp", ZP_APP_CD)  # check every ~3.5s
    a.emit("JSR", "abs", "next_rng")
    # Higher chance (~55%) if Hearts < 3, else ~35% chance!
    a.emit("LDY", "zp", ZP_HEARTS)
    a.emit("CPY", "imm", 3)
    a.emit("BCS", "rel", "app_norm_prob")
    a.emit("CMP", "imm", 145)
    a.emit("BCC", "rel", "app_spawn")
    a.emit("JMP", "abs", "upd_bubs")
    a.label("app_norm_prob")
    a.emit("CMP", "imm", 90)
    a.emit("BCC", "rel", "app_spawn")
    a.emit("JMP", "abs", "upd_bubs")
    a.label("app_spawn")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "imm", 248); a.emit("STA", "zp", ZP_APP_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 48)
    a.emit("STA", "zp", ZP_APP_BY); a.emit("STA", "zp", ZP_APP_Y)
    a.emit("JMP", "abs", "upd_bubs")

    a.label("app_move")
    # Gentle floating speed (0.75 px/f: move 3 out of 4 frames) + soft sine bob!
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x03)
    a.emit("BEQ", "rel", "app_bob")
    a.emit("DEC", "zp", ZP_APP_X)
    a.emit("BNE", "rel", "app_bob")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("JMP", "abs", "upd_bubs")

    a.label("app_bob")
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("LSR"); a.emit("LSR")
    a.emit("AND", "imm", 0x1F)
    a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_APP_BY)
    a.emit("STA", "zp", ZP_APP_Y)

    # Check Submarine eats 1-Up Apple!
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_X)
    a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "upd_bubs")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_Y)
    a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "upd_bubs")
    # YUMMY 1-UP APPLE COLLECTED! (+1 Heart up to 5 + 50 pts + happy chime!)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "zp", ZP_HEARTS)
    a.emit("CMP", "imm", 5)
    a.emit("BCS", "rel", "app_max_hp")
    a.emit("INC", "zp", ZP_HEARTS)
    a.label("app_max_hp")
    a.emit("LDA", "imm", 5); a.emit("JSR", "abs", "add_score_tens")  # +50 pts!
    a.emit("JSR", "abs", "sfx_apple")

    # ---- UPDATE 3 AMBIENT BUBBLES ----
    a.label("upd_bubs")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ub_ret")
    a.emit("LDX", "imm", 2)
    a.label("ub_lp")
    a.emit("DEC", "zpx", ZP_BUB_Y)
    a.emit("LDA", "zpx", ZP_BUB_Y)
    a.emit("CMP", "imm", 26); a.emit("BCS", "rel", "ub_nxt")
    a.emit("LDA", "imm", 196); a.emit("STA", "zpx", ZP_BUB_Y)
    a.label("ub_nxt")
    a.emit("DEX"); a.emit("BPL", "rel", "ub_lp")
    a.label("ub_ret")
    a.emit("RTS")

    # ==================== BUILD OAM SPRITES ($0200) ====================
    a.label("build_oam")
    a.emit("LDX", "imm", 0)
    a.emit("LDA", "imm", 0xF8)
    a.label("oam_clr")
    a.emit("STA", "abx", 0x0200)
    a.emit("INX"); a.emit("INX"); a.emit("INX"); a.emit("INX")
    a.emit("BNE", "rel", "oam_clr")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_OAM_IDX)

    # 1. Pinned 4-digit Score HUD (top-left X=16..40, Y=12)
    a.emit("LDX", "imm", 0)
    a.label("hud_sc")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_SC0); a.emit("ADC", "imm", 0x30); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 16)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 4)
    a.emit("BNE", "rel", "hud_sc")

    # 2. Pinned Hearts HUD (top-right, up to 5 Hearts!)
    a.emit("LDX", "imm", 0)
    a.label("hud_hp")
    a.emit("CPX", "zp", ZP_HEARTS)
    a.emit("BCS", "rel", "hud_hp_done")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)  # Red heart!
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 196)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 5)
    a.emit("BNE", "rel", "hud_hp")
    a.label("hud_hp_done")

    # 3. Hero Yellow Submarine (2x2, blinks when invincible!)
    a.emit("LDA", "zp", ZP_INV)
    a.emit("AND", "imm", 0x04)
    a.emit("BNE", "rel", "sub_skip")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04); a.emit("STA", "zp", ZP_TMP0)
    # TL
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)  # 0x00 or 0x04
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    # TR
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    # BL
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("BNE", "rel", "sbl_b")
    a.emit("LDA", "imm", 0x02); a.emit("JMP", "abs", "sbl_w")
    a.label("sbl_b"); a.emit("LDA", "imm", 0x05)
    a.label("sbl_w"); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    # BR
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("sub_skip")

    # 4. Bubble Torpedo
    a.emit("LDA", "zp", ZP_TORP_ACT)
    a.emit("BEQ", "rel", "oam_coins")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TORP_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_TORP_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # 5. 2 Spinning Coins
    a.label("oam_coins")
    a.emit("LDX", "imm", 0)
    a.label("oc_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_COIN_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "oc_f0")
    a.emit("LDA", "imm", 0x0B); a.emit("JMP", "abs", "oc_fw")
    a.label("oc_f0"); a.emit("LDA", "imm", 0x0A)
    a.label("oc_fw"); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_COIN_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 2)
    a.emit("BNE", "rel", "oc_lp")

    # 6. 1-Up Healing Apple (2x2 juicy red apple!)
    a.emit("LDA", "zp", ZP_APP_ACT)
    a.emit("BEQ", "rel", "oam_creatures")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    # 4 tiles: 0x06, 0x07 (top row), 0x08, 0x09 (bottom row)
    for dy, dx, tile in ((0, 0, 0x06), (0, 8, 0x07), (8, 0, 0x08), (8, 8, 0x09)):
        a.emit("LDA", "zp", ZP_APP_Y)
        if dy:
            a.emit("CLC"); a.emit("ADC", "imm", dy)
        a.emit("STA", "aby", 0x0200)
        a.emit("LDA", "imm", tile); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)  # Pal 2 juicy red!
        a.emit("LDA", "zp", ZP_APP_X)
        if dx:
            a.emit("CLC"); a.emit("ADC", "imm", dx)
        a.emit("STA", "aby", 0x0203)
        a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # 7. ALL 3 ACTIVE SEA CREATURES (GENERIC W x H METASPRITE RENDERER FOR ALL 15 TYPES!)
    a.label("oam_creatures")
    a.emit("LDX", "imm", 0)
    a.label("ocre_lp")
    a.emit("STX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_base"); a.emit("STA", "zp", ZP_TMP0)  # current tile
    a.emit("LDA", "aby", "cre_tw");   a.emit("STA", "zp", ZP_TMP1)  # width in tiles (1..4)
    a.emit("LDA", "aby", "cre_th");   a.emit("STA", "zp", ZP_TMP2)  # height in tiles (1..2)
    a.emit("LDA", "aby", "cre_pal");  a.emit("STA", "zp", ZP_TMP3)  # sprite palette (0..3)
    a.emit("LDA", "zpx", ZP_CRE_Y);   a.emit("STA", "zp", ZP_TMP4)  # current row Y

    a.label("oc_row_lp")
    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_XHI)
    a.emit("STA", "zp", ZP_PTR_LO)  # current col X
    a.emit("LDA", "zp", ZP_TMP1)
    a.emit("STA", "zp", ZP_PTR_HI)  # col counter

    a.label("oc_col_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TMP4); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP3); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_PTR_LO); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INC", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "imm", 8)
    # Clip sprites that wrap past X=248 off-screen!
    a.emit("BCC", "rel", "oc_xok")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("DEY"); a.emit("DEY"); a.emit("DEY"); a.emit("DEY")
    a.emit("LDA", "imm", 0xF8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 248)
    a.label("oc_xok")
    a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("DEC", "zp", ZP_PTR_HI)
    a.emit("BNE", "rel", "oc_col_lp")

    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP4); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP4)
    a.emit("DEC", "zp", ZP_TMP2)
    a.emit("BNE", "rel", "oc_row_lp")

    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("INX")
    a.emit("CPX", "imm", 3)
    a.emit("BCS", "rel", "oam_bubs")
    a.emit("JMP", "abs", "ocre_lp")

    # 8. 3 Ambient Bubbles
    a.label("oam_bubs")
    a.emit("LDX", "imm", 0)
    a.label("ob_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0D); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x21); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_BUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 3)
    a.emit("BNE", "rel", "ob_lp")

    # 9. START! / OVER! prompt when not playing
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("CMP", "imm", 1)
    a.emit("BEQ", "rel", "oam_ret")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "oam_ret")
    a.emit("LDX", "imm", 0)
    a.label("prm_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 108); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("BEQ", "rel", "prm_st")
    a.emit("LDA", "abx", "txt_over"); a.emit("JMP", "abs", "prm_w")
    a.label("prm_st")
    a.emit("LDA", "abx", "txt_start")
    a.label("prm_w")
    a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 104)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 6)
    a.emit("BNE", "rel", "prm_lp")
    a.label("oam_ret")
    a.emit("RTS")

    # ==================== SOFT BUBBLY SFX ENGINE (PULSE 2) ====================
    a.label("sfx_coin")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 7); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    a.label("sfx_torp")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 6); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x90); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    a.label("sfx_hit")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 8); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0xC0); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    a.label("sfx_hurt")
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 12); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    # Happy bubbling 1-Up Apple chime!
    a.label("sfx_apple")
    a.emit("LDA", "imm", 5); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 18); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0xD0); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    a.label("update_sfx")
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("BNE", "rel", "us_go")
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("BEQ", "rel", "us_ret")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 0xB0); a.emit("STA", "abs", 0x4004)
    a.label("us_ret")
    a.emit("RTS")

    a.label("us_go")
    a.emit("DEC", "zp", ZP_SFX_TMR)
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("CMP", "imm", 4); a.emit("BEQ", "rel", "us_down")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "us_down")
    # Rising gentle bubble chime (coin / torp / 1-up apple!)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x10); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("JMP", "abs", "us_out")
    a.label("us_down")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("ADC", "imm", 0x18); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("ADC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.label("us_out")
    a.emit("LDA", "zp", ZP_SFX_TMR); a.emit("LSR"); a.emit("CLC"); a.emit("ADC", "imm", 2)
    a.emit("CMP", "imm", 8); a.emit("BCC", "rel", "us_vok"); a.emit("LDA", "imm", 7)
    a.label("us_vok")
    a.emit("ORA", "imm", 0xB0); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4005)
    a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("AND", "imm", 0x07); a.emit("STA", "abs", 0x4007)
    a.emit("RTS")

    # ==================== 3-SONG 128-STEP CONTRASTING UNDERWATER MUSIC ENGINE ====================
    a.label("update_music")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BNE", "rel", "um_acc")
    a.emit("LDA", "zp", ZP_MUS_ENV); a.emit("BEQ", "rel", "um_hd")
    a.emit("DEC", "zp", ZP_MUS_ENV)
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_ENV); a.emit("ORA", "abx", "trk_duty"); a.emit("STA", "abs", 0x4000)
    a.label("um_hd")
    a.emit("LDA", "zp", ZP_SFX_KIND); a.emit("BNE", "rel", "um_acc")
    a.emit("LDA", "zp", ZP_MUS_HENV); a.emit("BEQ", "rel", "um_acc")
    a.emit("DEC", "zp", ZP_MUS_HENV)
    a.emit("LDA", "zp", ZP_MUS_HENV); a.emit("ORA", "imm", 0x70); a.emit("STA", "abs", 0x4004)

    a.label("um_acc")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_MUS_ACLO); a.emit("ADC", "abx", "trk_inc_lo"); a.emit("STA", "zp", ZP_MUS_ACLO)
    a.emit("LDA", "zp", ZP_MUS_ACHI); a.emit("ADC", "abx", "trk_inc_hi"); a.emit("STA", "zp", ZP_MUS_ACHI)
    a.emit("BCS", "rel", "um_step")
    a.emit("RTS")

    a.label("um_step")
    # 1. MELODY (Pulse 1 with track-specific duty timbre: 25% Dorian / 12.5% Reggae / 50% Jazz!)
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_mel_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_mel_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO)
    a.emit("BEQ", "rel", "um_harm")
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x06); a.emit("STA", "zp", ZP_MUS_ENV)
    a.emit("LDA", "abx", "trk_duty"); a.emit("ORA", "imm", 0x06); a.emit("STA", "abs", 0x4000)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4001)
    a.emit("LDX", "zp", ZP_TMP0)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4003)

    # 2. EXPLICIT CHORD/SKANK HARMONY (Pulse 2, skipped cleanly while SFX plays!)
    a.label("um_harm")
    a.emit("LDA", "zp", ZP_SFX_KIND); a.emit("BNE", "rel", "um_bass")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_hrm_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_hrm_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO)
    a.emit("BEQ", "rel", "um_bass")
    a.emit("TAX")
    a.emit("LDA", "imm", 0x04); a.emit("STA", "zp", ZP_MUS_HENV)
    a.emit("LDA", "imm", 0x74); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4005)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4007)

    # 3. DEEP TRIANGLE BASS (Dub / Reggae / Walking Jazz!)
    a.label("um_bass")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_bas_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_bas_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO)
    a.emit("BEQ", "rel", "um_adv")
    a.emit("TAX")
    a.emit("LDA", "imm", 0xA8); a.emit("STA", "abs", 0x4008)
    a.emit("LDA", "abx", "tri_lo"); a.emit("STA", "abs", 0x400A)
    a.emit("LDA", "abx", "tri_hi"); a.emit("STA", "abs", 0x400B)

    a.label("um_adv")
    a.emit("INC", "zp", ZP_MUS_STEP)
    a.emit("LDA", "zp", ZP_MUS_STEP)
    a.emit("CMP", "imm", 128)
    a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("INC", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_TRK)
    a.emit("CMP", "imm", 3)
    a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("um_done")
    a.emit("RTS")

    # ==================== READ-ONLY DATA TABLES ====================
    # Palette (Ocean Blue BG + 4 vivid Sprite Palettes for Yellow Sub, Sharks/Whales, Coral/Apples, Emerald Turtles/Eels!)
    a.label("pal_data")
    a.bytes([
        # BG Palettes
        0x11, 0x21, 0x30, 0x0F,   # Pal 0: Ocean waves & shimmer
        0x11, 0x16, 0x27, 0x0F,   # Pal 1: Terracotta bricks & pineapple body
        0x11, 0x1A, 0x2A, 0x0F,   # Pal 2: Emerald warp pipes, kelp, vine
        0x11, 0x28, 0x30, 0x0F,   # Pal 3: Golden ?-blocks
        # Sprite Palettes
        0x11, 0x28, 0x30, 0x0F,   # SP 0: Yellow Sub, Coins, Puffer, Fish School, Seahorse
        0x11, 0x2C, 0x30, 0x0F,   # SP 1: Shark, Giant Whale, Manta Ray, Dolphin, Torpedo
        0x11, 0x16, 0x30, 0x0F,   # SP 2: 1-Up Apple, Hearts, Jellyfish, Octopus, Squid, Crab, Starfish
        0x11, 0x1A, 0x2A, 0x0F,   # SP 3: Sea Turtle, Glowing Sea Eel
    ])

    a.label("txt_start"); a.bytes([ord(c) for c in "START!"])
    a.label("txt_over");  a.bytes([ord(c) for c in "OVER! "])

    # 32-entry signed sine wave (-24..+24) for smooth organic swimming!
    sin32 = [int(round(math.sin(i * 2 * math.pi / 32.0) * 24)) & 0xFF for i in range(32)]
    a.label("sin32_tbl"); a.bytes(sin32)

    # 15 Sea Creature Metadata Tables!
    a.label("cre_base");   a.bytes(base_tiles)
    a.label("cre_tw");     a.bytes([c[1] for c in CREATURE_SPECS])
    a.label("cre_th");     a.bytes([c[2] for c in CREATURE_SPECS])
    a.label("cre_pal");    a.bytes([c[3] for c in CREATURE_SPECS])
    a.label("cre_spd_hi"); a.bytes([(c[4] >> 8) & 0xFF for c in CREATURE_SPECS])
    a.label("cre_spd_lo"); a.bytes([c[4] & 0xFF for c in CREATURE_SPECS])
    a.label("cre_pat");    a.bytes([c[5] for c in CREATURE_SPECS])
    a.label("cre_hp");     a.bytes([c[6] for c in CREATURE_SPECS])
    a.label("cre_pts");    a.bytes([c[7] for c in CREATURE_SPECS])
    a.label("cre_hitw");   a.bytes([c[1] * 8 + 4 for c in CREATURE_SPECS])
    a.label("cre_hith");   a.bytes([c[2] * 8 + 4 for c in CREATURE_SPECS])

    # Music Tables (3 x 128-step Chill Submarine Tracks!)
    a.label("pulse_lo"); a.bytes(PULSE_LO_TBL)
    a.label("pulse_hi"); a.bytes(PULSE_HI_TBL)
    a.label("tri_lo");   a.bytes(TRI_LO_TBL)
    a.label("tri_hi");   a.bytes(TRI_HI_TBL)

    a.label("trk_inc_lo"); a.bytes([t["inc"] & 0xFF for t in SUB_TRACKS])
    a.label("trk_inc_hi"); a.bytes([(t["inc"] >> 8) & 0xFF for t in SUB_TRACKS])
    a.label("trk_duty");   a.bytes([t["duty"] for t in SUB_TRACKS])

    a.label("trk_mel_lo")
    for i in range(3): a.byte_lo(f"sub_mel_{i}")
    a.label("trk_mel_hi")
    for i in range(3): a.byte_hi(f"sub_mel_{i}")
    a.label("trk_hrm_lo")
    for i in range(3): a.byte_lo(f"sub_hrm_{i}")
    a.label("trk_hrm_hi")
    for i in range(3): a.byte_hi(f"sub_hrm_{i}")
    a.label("trk_bas_lo")
    for i in range(3): a.byte_lo(f"sub_bas_{i}")
    a.label("trk_bas_hi")
    for i in range(3): a.byte_hi(f"sub_bas_{i}")

    for i, tr in enumerate(SUB_TRACKS):
        assert len(tr["mel"]) == 128 and len(tr["harm"]) == 128 and len(tr["bass"]) == 128
        a.label(f"sub_mel_{i}"); a.bytes([enc_note(m) for m in tr["mel"]])
        a.label(f"sub_hrm_{i}"); a.bytes([enc_note(m) for m in tr["harm"]])
        a.label(f"sub_bas_{i}"); a.bytes([enc_note(m) for m in tr["bass"]])

    nt0, nt1 = build_nametable_pair()
    a.label("nt0_data"); a.bytes(nt0)
    a.label("nt1_data"); a.bytes(nt1)

    return a.assemble(size=0x8000)


def main():
    chr_rom, base_tiles = build_chr_rom()
    prg, used = build_prg_rom(base_tiles)
    assert len(prg) == 32768
    assert len(chr_rom) == 8192

    # iNES 1.0 header: 2x16KB PRG (NROM-256), 1x8KB CHR, Vertical Mirroring (flags6 = 0x01)
    header = b"NES\x1a" + bytes([2, 1, 0x01, 0x00]) + bytes(8)
    rom = header + prg + chr_rom
    assert len(rom) == 40976

    out_path = os.path.join(os.path.dirname(__file__), "..", "web", "roms", "jamtendo-sub.nes")
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(rom)
    print(f"Built {out_path} ({len(rom)} bytes, Mapper 0 NROM-256, PRG used={used}/32762 bytes)")
    print("  Creatures: 15 unique species (Jelly, Octopus, Shark, Whale, Squid, Manta, Fish School, Puffer, Butterflyfish, Turtle, Crab, Seahorse, Eel, Starfish, Dolphin)")
    print("  Items:     Periodic 1-Up Healing Apple (+1 Heart up to 5 Hearts + 50 pts)")
    print("  Music:     3 x 128-step Chill Underwater tracks (88-96 BPM), rotating automatically")


if __name__ == "__main__":
    main()
