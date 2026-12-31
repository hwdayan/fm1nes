#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES homebrew cartridge (v2):
  "Jamtendo: Underwater Fruit Pinball v2" (web/roms/jamtendo-pinball.nes)

v2 Upgrades:
  - 3 distinct Underwater × Fruit tables cycling automatically every 500 pts (A -> C -> D -> loop!)
    + dramatic full palette swap on every stage change:
      Stage 1 (Table A): Pineapple Reef      — Deep Ocean Blue palette
      Stage 2 (Table C): Submarine Lagoon    — Twilight Sunset Plum palette
      Stage 3 (Table D): Fruit Wheel Party   — Lush Tropical Jade palette
  - Big, super-cute 24x24 (3x3 tile) & 32x24 recognizable kawaii fruit & submarine bumpers
    (Pineapple King, Watermelon Slice, Strawberry, Starfruit, Juicy Orange, Yellow Sub, Bubble Core)
  - 3 full 4x-length (128-step) chill underwater 8-bit songs (+3% tempo!) rotating across stages
  - Soft, cute, squishy fruit collision SFX ("plop-boing" + gentle wet puff, zero harsh casino bells!)
  - Bulletproof 120Hz (2x sub-stepped) physics + hard 1-way launch chute gate + swept flipper surface
    (zero wall/flipper tunneling, impossible to fall out of the plunger lane!)
  - Controls:
      LEFT / UP   = Left Flipper
      A / RIGHT   = Right Flipper
      Hold B/DOWN = Pull plunger spring (release to launch!) or tap A/START for instant launch
      SELECT      = Optional manual jump to next table

Format: iNES 1.0, Mapper 0 (NROM-256: 32 KiB PRG-ROM + 8 KiB CHR-ROM = 40,976 bytes)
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
# 2. BIG 24x24 & 32x24 KAWAII FRUIT + UNDERWATER CHR-ROM ART
# ==============================================================================
def encode_tile(rows):
    assert len(rows) == 8, f"Expected 8 rows, got {len(rows)}"
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y, row in enumerate(rows):
        assert len(row) == 8, f"Expected 8 cols in row {y}, got {len(row)}: {row}"
        b0 = 0
        b1 = 0
        for ch in row:
            v = 0 if ch == "." else int(ch)
            b0 = (b0 << 1) | (v & 1)
            b1 = (b1 << 1) | ((v >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0 + p1)


def slice_meta_art(grid, bg_arr, start_tile):
    """Slice an (8*H) x (8*W) pixel grid into W*H consecutive 8x8 NES tiles."""
    h_px = len(grid)
    w_px = len(grid[0])
    assert h_px % 8 == 0 and w_px % 8 == 0
    tw, th = w_px // 8, h_px // 8
    idx = start_tile
    for ty in range(th):
        for tx in range(tw):
            tile_rows = [grid[ty * 8 + y][tx * 8 : tx * 8 + 8] for y in range(8)]
            bg_arr[idx] = encode_tile(tile_rows)
            idx += 1
    return idx


# --- 24x24 KAWAII PINEAPPLE KING (BG Pal 1: 1=gold, 2=bright leaf/cream, 3=ink) ---
ART_PINEAPPLE_24 = [
    "...........33...........",
    ".........332233.........",
    ".....33..322223..33.....",
    "....3223.322223.3223....",
    "....3222332222332223....",
    ".....32222222222223.....",
    "......333333333333......",
    ".....33111111111133.....",
    "....3112111211121113....",
    "...311111111111111113...",
    "...312111331113311213...",
    "..31111132331323311113..",
    "..31121133331333312113..",
    "..31111133331333311113..",
    "..31212211111111221213..",
    "..31112211311311221113..",
    "..31121111133111112113..",
    "...311112111111211113...",
    "...312111112111111213...",
    "....3111211111121113....",
    ".....31111121111113.....",
    "......331111111133......",
    "........33333333........",
    "........................",
]

# --- 24x24 KAWAII WATERMELON SLICE (BG Pal 2: 1=juicy coral-red, 2=white pith/eyes, 3=ink/rind) ---
ART_WATERMELON_24 = [
    "........................",
    "........................",
    "........................",
    "........................",
    "..33333333333333333333..",
    ".3111111111111111111113.",
    ".3111111111111111111113.",
    ".3111311122112211131113.",
    ".3113311233123311133113.",
    ".3111111233123311111113.",
    "..31111111111111111113..",
    "..31131111311311113113..",
    "..32111111133111111123..",
    "...321113111111311123...",
    "...322111111111111223...",
    "....3322111111112233....",
    ".....33222222222233.....",
    "......333222222333......",
    ".......3333333333.......",
    ".........333333.........",
    "........................",
    "........................",
    "........................",
    "........................",
]

# --- 24x24 KAWAII STRAWBERRY (BG Pal 2: 1=berry red, 2=seeds/cream shine, 3=ink/leaf) ---
ART_STRAWBERRY_24 = [
    "...........33...........",
    "..........3223..........",
    ".....333..3223..333.....",
    "....3222333223332223....",
    "....3322222222222233....",
    "...333333322223333333...",
    "..31111113333331111113..",
    ".3112111111111111121113.",
    ".3111111111111111111113.",
    ".3121112211112211111213.",
    ".3111123331123331111113.",
    ".3111123331123331111113.",
    "..31211331111331111213..",
    "..31111111311311111113..",
    "...311211113311112113...",
    "...311111111111111113...",
    "....3111211111121113....",
    ".....31111121111113.....",
    "......311111111113......",
    ".......3111211113.......",
    "........33111133........",
    "..........3333..........",
    "........................",
    "........................",
]

# --- 24x24 KAWAII STARFRUIT (BG Pal 1: 1=marigold gold, 2=bright shine, 3=ink) ---
ART_STARFRUIT_24 = [
    "...........33...........",
    "..........3113..........",
    ".........312213.........",
    ".........311113.........",
    "........31111113........",
    "..33333311111111333333..",
    ".3111111112222111111113.",
    "..31211111111111111113..",
    "...311112211122111113...",
    "....3111331113311113....",
    ".....31133111331113.....",
    ".....31133111331113.....",
    ".....31111311311113.....",
    "....3111111331111113....",
    "....3111122222211113....",
    "...311111111111111113...",
    "...311111133331111113...",
    "..31111133....33111113..",
    "..311133........331113..",
    "..3333............3333..",
    "........................",
    "........................",
    "........................",
    "........................",
]

# --- 24x24 KAWAII JUICY ORANGE (BG Pal 2: 1=citrus orange/coral, 2=bright segments, 3=ink) ---
ART_ORANGE_24 = [
    ".............3333.......",
    "...........3322223......",
    "..........3222223.......",
    ".......33333333.........",
    ".....331111111133.......",
    "....31122221222113......",
    "...3122222111222213.....",
    "..312222221112222213....",
    "..312221122122112213....",
    ".31222332211122332213...",
    ".31222332211122332213...",
    ".31111111111111111113...",
    ".31222222131131222213...",
    ".31222222113311222213...",
    "..312222221112222213....",
    "..312222221112222213....",
    "...3122222111222213.....",
    "....31122221222113......",
    ".....331111111133.......",
    ".......33333333.........",
    "........................",
    "........................",
    "........................",
    "........................",
]

# --- 32x24 GIANT YELLOW SUBMARINE TARGET (BG Pal 1: 1=yellow hull, 2=glass/shine, 3=ink) ---
ART_SUBMARINE_32 = [
    "...............33333............",
    "..............3112113...........",
    "..............311333............",
    "..............3113..............",
    "...........3333113333...........",
    "..........311222221113..........",
    ".........31111111111113.........",
    "......333311111111111133333.....",
    "....3311222222222222222211133...",
    ".33311111111111111111111111113..",
    "3223111333111333111333111111113.",
    "32231132223132223132223111111113",
    "31131132123132123132123111111113",
    "32231132223132223132223111111113",
    "3223111333111333111333111111113.",
    ".33311111111111111111111111113..",
    "....3311111111111111111111133...",
    "......333311111111111133333.....",
    "..........333333333333..........",
    "................................",
    "................................",
    "................................",
    "................................",
    "................................",
]

# --- 24x24 GIANT KAWAII BUBBLE CORE (BG Pal 0: 1=sky/seafoam, 2=bright white glint, 3=ink) ---
ART_BUBBLECORE_24 = [
    "........33333333........",
    "......331111111133......",
    "....3311122221111133....",
    "...311122222221111113...",
    "..31112221111221111113..",
    "..31122111111111111113..",
    ".3111221111111111111113.",
    ".3111111111111111111113.",
    ".3111112211112211111113.",
    ".3111123331123331111113.",
    ".3111123331123331111113.",
    ".3111113311113311111113.",
    ".3112211113113111221113.",
    ".3112211111331111221113.",
    "..31111111111111111113..",
    "..31111111111111111113..",
    "...311111111111112113...",
    "....3311111111122133....",
    "......331111111133......",
    "........33333333........",
    "........................",
    "........................",
    "........................",
    "........................",
]

FONT_5X7 = {
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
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
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "C": ["01110","10001","10000","10000","10000","10001","01110"],
    "D": ["11100","10010","10001","10001","10001","10010","11100"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","10000"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "J": ["00111","00010","00010","00010","10010","10010","01100"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
    "M": ["10001","11011","10101","10101","10001","10001","10001"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "U": ["10001","10001","10001","10001","10001","10001","01110"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "W": ["10001","10001","10001","10101","10101","11011","10001"],
    "Y": ["10001","10001","01010","00100","00100","00100","00100"],
    "!": ["00100","00100","00100","00100","00100","00000","00100"],
    "-": ["00000","00000","00000","11111","00000","00000","00000"],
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


TILE_PINE = 0x60       # 3x3 = 9 tiles ($60..$68)
TILE_MELON = 0x69      # 3x3 = 9 tiles ($69..$71)
TILE_BERRY = 0x72      # 3x3 = 9 tiles ($72..$7A)
TILE_STAR = 0x7B       # 3x3 = 9 tiles ($7B..$83)
TILE_ORANGE = 0x84     # 3x3 = 9 tiles ($84..$8C)
TILE_SUB = 0x8D        # 4x3 = 12 tiles ($8D..$98)
TILE_CORE = 0x99       # 3x3 = 9 tiles ($99..$A1)


def build_chr_rom():
    bg = [bytes(16)] * 256
    sp = [bytes(16)] * 256

    # 0x01: Subtle underwater bubble dot shimmer
    bg[0x01] = encode_tile([
        "........",
        "........",
        "...1....",
        "........",
        "........",
        "........",
        "......1.",
        "........",
    ])
    # 0x02: Vertical ocean coral/steel bumper rail
    bg[0x02] = encode_tile([
        "32111123",
        "32111123",
        "32111123",
        "32111123",
        "32111123",
        "32111123",
        "32111123",
        "32111123",
    ])
    # 0x03: Horizontal rail
    bg[0x03] = encode_tile([
        "33333333",
        "22222222",
        "11111111",
        "11111111",
        "11111111",
        "11111111",
        "22222222",
        "33333333",
    ])
    # 0x04: Upper-left diagonal arch corner
    bg[0x04] = encode_tile([
        "33333333",
        "32222222",
        "3211111.",
        "321111..",
        "32111...",
        "3211....",
        "321.....",
        "32......",
    ])
    # 0x05: Upper-right diagonal arch corner
    bg[0x05] = encode_tile([
        "33333333",
        "22222223",
        ".1111123",
        "..111123",
        "...11123",
        "....1123",
        ".....123",
        "......23",
    ])
    # 0x06: 1-Way Launch Gate visual (dashed leaf gate at top of chute!)
    bg[0x06] = encode_tile([
        "..3223..",
        "..3113..",
        "..3113..",
        "........",
        "..3223..",
        "..3113..",
        "..3113..",
        "........",
    ])
    # 0x07: Swaying Underwater Kelp tile
    bg[0x07] = encode_tile([
        "...312..",
        "..312...",
        "..3112..",
        "...312..",
        "....312.",
        "...312..",
        "..312...",
        "...312..",
    ])
    # 0x08: Solid dark HUD bar backdrop tile
    bg[0x08] = encode_tile([
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
    ])
    # 0x0A: Glowing Pearl Rollover Target
    bg[0x0A] = encode_tile([
        "..3333..",
        ".322113.",
        "32211113",
        "32111113",
        "31111113",
        "31111113",
        ".311113.",
        "..3333..",
    ])
    # 0x0B: Left Coral Slingshot Rail (\)
    bg[0x0B] = encode_tile([
        "32......",
        "312.....",
        "3112....",
        "31112...",
        "311112..",
        "3111112.",
        "31111112",
        "33333333",
    ])
    # 0x0C: Right Coral Slingshot Rail (/)
    bg[0x0C] = encode_tile([
        "......23",
        ".....213",
        "....2113",
        "...21113",
        "..211113",
        ".2111113",
        "21111113",
        "33333333",
    ])
    # 0x0D: Solid Brick/Coral Accent
    bg[0x0D] = encode_tile([
        "33333333",
        "32222223",
        "31113113",
        "31113113",
        "33333333",
        "32322223",
        "31311113",
        "31311113",
    ])
    # 0x0E: Plunger spring coils
    bg[0x0E] = encode_tile([
        ".222222.",
        "..1111..",
        ".222222.",
        "..1111..",
        ".222222.",
        "..1111..",
        ".222222.",
        "33333333",
    ])
    # 0x0F: Rollover Lane Divider Post
    bg[0x0F] = encode_tile([
        "..3333..",
        ".321123.",
        ".321123.",
        ".321123.",
        ".321123.",
        ".321123.",
        ".321123.",
        "..3333..",
    ])

    for ch in FONT_5X7:
        bg[ord(ch)] = make_font_tile(ch)

    # Slice all 7 giant kawaii 24x24 & 32x24 fruit/submarine targets!
    assert slice_meta_art(ART_PINEAPPLE_24, bg, TILE_PINE) == TILE_MELON
    assert slice_meta_art(ART_WATERMELON_24, bg, TILE_MELON) == TILE_BERRY
    assert slice_meta_art(ART_STRAWBERRY_24, bg, TILE_BERRY) == TILE_STAR
    assert slice_meta_art(ART_STARFRUIT_24, bg, TILE_STAR) == TILE_ORANGE
    assert slice_meta_art(ART_ORANGE_24, bg, TILE_ORANGE) == TILE_SUB
    assert slice_meta_art(ART_SUBMARINE_32, bg, TILE_SUB) == TILE_CORE
    slice_meta_art(ART_BUBBLECORE_24, bg, TILE_CORE)

    # --- SPRITE TILES (Pattern Table 1) ---
    # 0x00: Gleaming Pearl Pinball (8x8)
    sp[0x00] = encode_tile([
        "..3333..",
        ".322113.",
        "32211113",
        "32111113",
        "31111113",
        "31111113",
        ".311113.",
        "..3333..",
    ])
    # 0x01: Flipper Segment Joint (plump rounded cap)
    sp[0x01] = encode_tile([
        "..3333..",
        ".322223.",
        "32211223",
        "32111123",
        "32111123",
        "32211223",
        ".322223.",
        "..3333..",
    ])
    # 0x02: Squish Pop Bubble Burst (big soft ring)
    sp[0x02] = encode_tile([
        "..2222..",
        ".21..12.",
        "21....12",
        "2......2",
        "2......2",
        "21....12",
        ".21..12.",
        "..2222..",
    ])
    # 0x03: Plunger Head Cap
    sp[0x03] = encode_tile([
        "33333333",
        "32222223",
        "31111113",
        "31111113",
        "33333333",
        "..3113..",
        "..3113..",
        "..3113..",
    ])
    # 0x04: Ambient Underwater Bubble (cute glossy pixel orb)
    sp[0x04] = encode_tile([
        "........",
        "..1111..",
        ".122..1.",
        ".12...1.",
        ".1....1.",
        "..1111..",
        "........",
        "........",
    ])
    # 0x05: Small Juicy Pop Drop
    sp[0x05] = encode_tile([
        "........",
        "...22...",
        "..2112..",
        "..2112..",
        "...22...",
        "........",
        "........",
        "........",
    ])

    return b"".join(bg) + b"".join(sp)


# ==============================================================================
# 3. 3 DRAMATIC PALETTES + 3 NAMETABLES (A -> C -> D -> LOOP!)
# ==============================================================================
# Stage 0 (Table A · Pineapple Reef): Deep Ocean Blue ($01)
PAL_STAGE_A = bytes([
    # BG Palettes (16 bytes)
    0x01, 0x21, 0x30, 0x0F,   # Pal 0: Sky Cyan rails, Crisp White HUD, Ink
    0x01, 0x28, 0x38, 0x0F,   # Pal 1: Golden Pineapple & Starfruit
    0x01, 0x16, 0x37, 0x0F,   # Pal 2: Juicy Watermelon, Strawberry, Orange
    0x01, 0x1A, 0x2A, 0x0F,   # Pal 3: Cactus Green Kelp & Slingshots
    # Sprite Palettes (16 bytes)
    0x01, 0x30, 0x28, 0x0F,   # SP 0: White/Gold Pinball
    0x01, 0x28, 0x38, 0x0F,   # SP 1: Marigold Flippers
    0x01, 0x16, 0x37, 0x0F,   # SP 2: Coral Plunger & Squish Pops
    0x01, 0x21, 0x30, 0x0F,   # SP 3: Sky Bubbles
])

# Stage 1 (Table C · Submarine Lagoon): Twilight Sunset Berry Plum ($04)
PAL_STAGE_C = bytes([
    # BG Palettes
    0x04, 0x24, 0x30, 0x0F,   # Pal 0: Soft Rose-Pink rails, Crisp White HUD, Ink
    0x04, 0x28, 0x38, 0x0F,   # Pal 1: Bright Yellow Submarine & Starfruit (pops!)
    0x04, 0x27, 0x37, 0x0F,   # Pal 2: Warm Tangerine-Coral Strawberry / Orange / Melon
    0x04, 0x1C, 0x2C, 0x0F,   # Pal 3: Vibrant Aqua-Turquoise Kelp & Slingshots
    # Sprite Palettes
    0x04, 0x30, 0x2C, 0x0F,   # SP 0: Aqua-White Pearl Ball
    0x04, 0x27, 0x38, 0x0F,   # SP 1: Warm Sunset-Gold Flippers
    0x04, 0x24, 0x30, 0x0F,   # SP 2: Pink-Cream Plunger & Pops
    0x04, 0x2C, 0x30, 0x0F,   # SP 3: Aqua Bubbles
])

# Stage 2 (Table D · Fruit Wheel Party): Lush Tropical Jade Green ($0B)
PAL_STAGE_D = bytes([
    # BG Palettes
    0x0B, 0x2B, 0x30, 0x0F,   # Pal 0: Seafoam-Mint rails & Giant Bubble Core
    0x0B, 0x28, 0x38, 0x0F,   # Pal 1: Honey Pineapple & Starfruit
    0x0B, 0x15, 0x36, 0x0F,   # Pal 2: Bright Berry-Pink Watermelon, Strawberry, Orange
    0x0B, 0x27, 0x37, 0x0F,   # Pal 3: Warm Apricot-Gold Slingshots & Kelp
    # Sprite Palettes
    0x0B, 0x30, 0x25, 0x0F,   # SP 0: White/Rose Pearl Ball
    0x0B, 0x28, 0x30, 0x0F,   # SP 1: Honey Flippers
    0x0B, 0x15, 0x37, 0x0F,   # SP 2: Berry-Cream Plunger & Pops
    0x0B, 0x2B, 0x30, 0x0F,   # SP 3: Seafoam Bubbles
])

STAGE_PALETTES = PAL_STAGE_A + PAL_STAGE_C + PAL_STAGE_D


def build_table_nametable(stage_idx):
    """Build 1024-byte Nametable + Attribute Table for Stage 0 (A), 1 (C), or 2 (D)."""
    nt = bytearray([0x00] * 960)
    # Track desired palette per 16x16 quadrant (16x15 grid of 2x2 tiles)
    quad_pal = [[0] * 16 for _ in range(15)]

    def put(tx, ty, tile):
        if 0 <= tx < 32 and 0 <= ty < 30:
            nt[ty * 32 + tx] = tile

    def put_str(tx, ty, s):
        for i, ch in enumerate(s):
            put(tx + i, ty, ord(ch))

    def set_pal_rect(tx0, ty0, tw, th, pal):
        for ty in range(ty0, ty0 + th):
            for tx in range(tx0, tx0 + tw):
                if 0 <= tx < 32 and 0 <= ty < 30:
                    quad_pal[ty // 2][tx // 2] = pal

    def put_meta(tx0, ty0, tw, th, base_tile, pal):
        idx = base_tile
        for dy in range(th):
            for dx in range(tw):
                put(tx0 + dx, ty0 + dy, idx)
                idx += 1
        set_pal_rect(tx0, ty0, tw, th, pal)

    # Subtle underwater water dots inside playfield (cols 3..24, rows 5..23)
    for ty in range(5, 24):
        for tx in range(3, 25):
            if (tx + ty * 3) % 5 == 0:
                put(tx, ty, 0x01)

    # Row 1: Top HUD ("SC 0000  ST1  B3" + stage theme short name)
    put_str(2, 1, "SC 0000")
    put_str(11, 1, f"ST{stage_idx + 1}")
    stage_names = ["PINE REEF", "SUB BAY  ", "FRUIT WHL"]
    put_str(15, 1, stage_names[stage_idx])
    put_str(26, 1, "B3")

    # Outer table frame: Top arch (row 3), Left wall (col 2), Right outer wall (col 29)
    for tx in range(2, 30):
        put(tx, 3, 0x03)
    put(2, 3, 0x04)
    put(29, 3, 0x05)
    put(3, 4, 0x04)
    put(28, 4, 0x05)

    for ty in range(4, 28):
        put(2, ty, 0x02)
        put(29, ty, 0x02)

    # Inner right chute divider wall (col 25, solid from row 6..27 + 1-way gate at rows 4..5!)
    put(25, 4, 0x06)
    put(25, 5, 0x06)
    set_pal_rect(24, 4, 2, 2, 3)
    for ty in range(6, 28):
        put(25, ty, 0x02)

    # Swaying decorative kelp strips near left/right rails
    for ky in (12, 13, 14, 15):
        put(3, ky, 0x07)
        put(24, ky, 0x07)
    set_pal_rect(3, 12, 1, 4, 3)
    set_pal_rect(24, 12, 1, 4, 3)

    # Top 3 Glowing Pearl Rollover Lanes (rows 4..5)
    for px in (6, 10, 16, 20):
        put(px, 4, 0x0F)
        put(px, 5, 0x0F)
    for sx in (8, 13, 18):
        put(sx, 5, 0x0A)
    set_pal_rect(6, 4, 16, 2, 3)
    # Keep pearl stars bright gold (Pal 1) on middle quads if desired; Pal 3 mint pearls also look awesome!

    # Lower angled coral slingshot funnels (rows 19..23, guiding ball smoothly to flippers!)
    for i in range(5):
        put(3 + i, 19 + i, 0x0B)
        for fill_x in range(3, 3 + i):
            put(fill_x, 19 + i, 0x0D)
        put(24 - i, 19 + i, 0x0C)
        for fill_x in range(25 - i, 25):
            put(fill_x, 19 + i, 0x0D)
    set_pal_rect(3, 19, 6, 5, 3)
    set_pal_rect(19, 19, 6, 5, 3)

    # Plunger spring coils inside right lane (cols 27, rows 25..27)
    for ty in range(25, 28):
        put(27, ty, 0x0E)
    set_pal_rect(26, 24, 3, 4, 2)

    # Bottom drain framing & hint
    for tx in range(2, 8):
        put(tx, 27, 0x0D)
    for tx in range(20, 26):
        put(tx, 27, 0x0D)
    put_str(9, 28, "L-A FLIP  B-GO")

    # ---- STAGE-SPECIFIC BIG 24x24 KAWAII FRUIT BUMPERS! ----
    if stage_idx == 0:
        # TABLE A: Pineapple Reef (5 big fruits!)
        # Align cleanly to 2-tile attribute blocks where possible so colors never bleed!
        put_meta(12, 12, 3, 3, TILE_PINE,   1)  # Pineapple King (center)
        put_meta(6,  6,  3, 3, TILE_MELON,  2)  # Watermelon (TL)
        put_meta(18, 6,  3, 3, TILE_BERRY,  2)  # Strawberry (TR)
        put_meta(4,  14, 3, 3, TILE_STAR,   1)  # Starfruit (ML)
        put_meta(20, 14, 3, 3, TILE_ORANGE, 2)  # Orange (MR)
    elif stage_idx == 1:
        # TABLE C: Submarine Lagoon (Giant Yellow Sub + 4 big fruits!)
        put_meta(12, 6,  4, 3, TILE_SUB,    1)  # Giant Yellow Submarine (top center!)
        put_meta(4,  10, 3, 3, TILE_BERRY,  2)  # Strawberry (ML)
        put_meta(20, 10, 3, 3, TILE_ORANGE, 2)  # Orange (MR)
        put_meta(8,  15, 3, 3, TILE_MELON,  2)  # Watermelon (LL)
        put_meta(16, 15, 3, 3, TILE_STAR,   1)  # Starfruit (LR)
    else:
        # TABLE D: Fruit Wheel Party (Giant Kawaii Bubble Core + 5-fruit ring!)
        put_meta(12, 12, 3, 3, TILE_CORE,   0)  # Giant Bubble Core (center!)
        put_meta(12, 6,  3, 3, TILE_PINE,   1)  # Pineapple (top)
        put_meta(4,  10, 3, 3, TILE_MELON,  2)  # Watermelon (UL)
        put_meta(20, 10, 3, 3, TILE_BERRY,  2)  # Strawberry (UR)
        put_meta(6,  16, 3, 3, TILE_ORANGE, 2)  # Orange (LL)
        put_meta(18, 16, 3, 3, TILE_STAR,   1)  # Starfruit (LR)

    # Encode 64-byte NES Attribute Table from quad_pal[15][16]
    attr = bytearray(64)
    for ay in range(8):
        for ax in range(8):
            tl = quad_pal[ay * 2][ax * 2] if ay * 2 < 15 else 0
            tr = quad_pal[ay * 2][ax * 2 + 1] if ay * 2 < 15 else 0
            bl = quad_pal[ay * 2 + 1][ax * 2] if ay * 2 + 1 < 15 else 0
            br = quad_pal[ay * 2 + 1][ax * 2 + 1] if ay * 2 + 1 < 15 else 0
            attr[ay * 8 + ax] = (tl & 3) | ((tr & 3) << 2) | ((bl & 3) << 4) | ((br & 3) << 6)

    return bytes(nt + attr)


# Bumper collision tables (6 entries per stage = 18 entries total!)
# Each entry: (center_x, center_y, hit_radius, score_tens, squish_pitch_hi, squish_pitch_lo)
# Note: tile (tx, ty) of 3x3 fruit has pixel center (tx*8 + 12, ty*8 + 12).
#       tile (tx, ty) of 4x3 sub (12, 6) spans X=96..127, Y=48..71 -> two circles at (104, 60) & (120, 60)!
STAGE_BUMPERS = [
    # Stage 0: Table A (Pineapple Reef)
    [
        (108, 108, 16, 8, 0x01, 0xB8),  # Pineapple King (+80, warm plump boing)
        (60,   60, 15, 5, 0x02, 0x18),  # Watermelon (+50, deep juicy thump)
        (156,  60, 15, 5, 0x01, 0x60),  # Strawberry (+50, cute bouncy plip)
        (44,  124, 15, 5, 0x01, 0x48),  # Starfruit (+50, soft chime-bloop)
        (172, 124, 15, 5, 0x01, 0x8C),  # Orange (+50, round poku)
        (0,     0,  0, 0, 0x01, 0x80),  # Unused slot
    ],
    # Stage 1: Table C (Submarine Lagoon)
    [
        (104,  60, 15, 10, 0x01, 0xE0), # Yellow Sub Left Hull (+100, bubbly sub bloop!)
        (120,  60, 15, 10, 0x01, 0xD0), # Yellow Sub Right Hull (+100)
        (44,   92, 15,  5, 0x01, 0x60), # Strawberry (+50)
        (172,  92, 15,  5, 0x01, 0x8C), # Orange (+50)
        (76,  132, 15,  6, 0x02, 0x18), # Watermelon (+60)
        (140, 132, 15,  6, 0x01, 0x48), # Starfruit (+60)
    ],
    # Stage 2: Table D (Fruit Wheel Party)
    [
        (108, 108, 16,  8, 0x01, 0xF8), # Giant Bubble Core (+80, big soft bloop!)
        (108,  60, 14,  6, 0x01, 0xB8), # Pineapple (+60)
        (44,   92, 14,  5, 0x02, 0x18), # Watermelon (+50)
        (172,  92, 14,  5, 0x01, 0x60), # Strawberry (+50)
        (60,  140, 14,  5, 0x01, 0x8C), # Orange (+50)
        (156, 140, 14,  5, 0x01, 0x48), # Starfruit (+50)
    ],
]

# ==============================================================================
# 4. 3 CHILL UNDERWATER 4x-LENGTH (128-STEP) SONGS (+3% TEMPO!)
# ==============================================================================
def midi_to_nes_timer(midi_note):
    if midi_note <= 0:
        return 0
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (16.0 * freq) - 1.0))))


def midi_to_tri_timer(midi_note):
    if midi_note <= 0:
        return 0
    # Triangle channel sounds 1 octave lower than pulse for the same timer, so shift +12!
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (32.0 * freq) - 1.0))))


# Exact melodies & basslines approved by user in pinball_tables_preview.html!
# Tempo = original BPM * 1.03 (exact 16-bit accumulator increment per 60Hz frame, carry at 65536)
TRACK_SPECS = [
    {
        # Track 0: Bubble Waltz (96 * 1.03 = 98.88 BPM -> inc = 3600 = 0x0E10)
        "inc": 3600,
        "mel": [
            76,0,79,0, 84,0,79,0, 81,0,79,0, 76,0,72,0,
            74,0,77,0, 81,0,77,0, 79,0,76,0, 74,0,0,0,
            76,0,79,0, 84,0,86,0, 88,0,84,0, 81,0,79,0,
            77,0,79,0, 76,0,74,0, 72,0,0,0,  0,0,79,0,
            81,0,84,0, 88,0,84,0, 86,0,83,0, 79,0,76,0,
            77,0,81,0, 84,0,81,0, 79,0,76,0, 74,0,0,0,
            76,0,79,0, 84,0,79,0, 81,0,84,0, 86,0,83,0,
            84,0,79,0, 76,0,74,0, 72,0,0,0,  72,0,0,0,
        ],
        "bass": [
            48,0,55,0, 60,0,55,0, 53,0,57,0, 60,0,55,0,
            50,0,57,0, 53,0,57,0, 55,0,59,0, 55,0,50,0,
            48,0,55,0, 60,0,55,0, 57,0,60,0, 55,0,52,0,
            53,0,55,0, 52,0,55,0, 48,0,55,0, 48,0,55,0,
            53,0,57,0, 60,0,57,0, 55,0,59,0, 62,0,59,0,
            53,0,57,0, 60,0,57,0, 52,0,55,0, 55,0,50,0,
            48,0,55,0, 60,0,55,0, 53,0,57,0, 55,0,59,0,
            48,0,55,0, 52,0,55,0, 48,0,55,0, 48,0,0,0,
        ],
    },
    {
        # Track 1: Pineapple Afternoon Bossa (100 * 1.03 = 103.0 BPM -> inc = 3750 = 0x0EA6)
        "inc": 3750,
        "mel": [
            81,0,0,79, 77,0,74,0, 77,0,81,0, 84,0,0,0,
            82,0,0,81, 79,0,76,0, 79,0,82,0, 81,0,0,0,
            81,0,84,0, 86,0,84,0, 82,0,81,0, 79,0,77,0,
            79,0,0,76, 77,0,72,0, 77,0,0,0,  0,0,72,0,
            86,0,0,84, 82,0,79,0, 84,0,0,82, 81,0,77,0,
            82,0,0,81, 79,0,76,0, 77,0,81,0, 84,0,0,0,
            86,0,84,0, 82,0,81,0, 79,0,81,0, 82,0,79,0,
            77,0,81,0, 79,0,76,0, 77,0,0,0,  77,0,0,0,
        ],
        "bass": [
            53,0,0,57, 60,0,57,0, 53,0,0,57, 60,0,57,0,
            55,0,0,58, 60,0,55,0, 52,0,0,55, 60,0,55,0,
            53,0,0,57, 58,0,55,0, 53,0,0,57, 55,0,52,0,
            55,0,0,52, 53,0,57,0, 53,0,57,0, 53,0,55,0,
            58,0,0,53, 58,0,55,0, 57,0,0,53, 57,0,53,0,
            55,0,0,52, 55,0,52,0, 53,0,57,0, 60,0,57,0,
            58,0,0,55, 57,0,53,0, 55,0,0,52, 55,0,52,0,
            53,0,57,0, 55,0,52,0, 53,0,57,0, 53,0,0,0,
        ],
    },
    {
        # Track 2: Starry Jellyfish Drift (92 * 1.03 = 94.76 BPM -> inc = 3450 = 0x0D7A)
        "inc": 3450,
        "mel": [
            79,0,83,0, 86,0,83,0, 81,0,78,0, 79,0,0,0,
            76,0,79,0, 83,0,79,0, 78,0,74,0, 74,0,0,0,
            79,0,83,0, 86,0,88,0, 86,0,83,0, 81,0,79,0,
            78,0,81,0, 79,0,76,0, 79,0,0,0,  0,0,74,0,
            88,0,86,0, 83,0,79,0, 84,0,83,0, 81,0,0,0,
            86,0,83,0, 79,0,76,0, 81,0,78,0, 74,0,0,0,
            79,0,83,0, 86,0,83,0, 84,0,81,0, 78,0,81,0,
            79,0,76,0, 78,0,74,0, 79,0,0,0,  79,0,0,0,
        ],
        "bass": [
            55,0,59,0, 62,0,59,0, 54,0,57,0, 55,0,59,0,
            52,0,55,0, 59,0,55,0, 50,0,54,0, 57,0,54,0,
            55,0,59,0, 62,0,59,0, 52,0,55,0, 57,0,54,0,
            50,0,54,0, 55,0,52,0, 55,0,59,0, 55,0,50,0,
            48,0,52,0, 55,0,52,0, 50,0,54,0, 57,0,54,0,
            52,0,55,0, 59,0,55,0, 50,0,54,0, 57,0,50,0,
            55,0,59,0, 62,0,59,0, 48,0,52,0, 50,0,54,0,
            55,0,52,0, 50,0,54,0, 55,0,59,0, 55,0,0,0,
        ],
    },
]

# Build compact note lookup table (MIDI 48..90 -> 43 notes, index 1..43; 0 = rest!)
MIDI_MIN = 48
MIDI_MAX = 90
N_NOTES = MIDI_MAX - MIDI_MIN + 1
PULSE_LO_TBL = [0] + [midi_to_nes_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
PULSE_HI_TBL = [0] + [(midi_to_nes_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_LO_TBL   = [0] + [midi_to_tri_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_HI_TBL   = [0] + [(midi_to_tri_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]


def encode_mel_note(m):
    if m <= 0:
        return 0
    return m - MIDI_MIN + 1


# ==============================================================================
# 5. BUILD 6502 ENGINE (NROM-256, 120Hz SUB-STEPPED PHYSICS + SQUISHY SFX)
# ==============================================================================
def build_prg_rom():
    a = Asm6502(origin=0x8000)

    # Zero-page memory map
    ZP_NMI_DONE  = 0x00
    ZP_FRAME     = 0x01
    ZP_PAD       = 0x02
    ZP_PAD_PREV  = 0x03
    ZP_PTR_LO    = 0x04
    ZP_PTR_HI    = 0x05
    ZP_TMP0      = 0x06
    ZP_TMP1      = 0x07
    ZP_TMP2      = 0x08
    ZP_TMP3      = 0x09

    # Ball state (8.8 fixed point, pixel center!)
    ZP_BX_LO     = 0x10
    ZP_BX_HI     = 0x11
    ZP_BY_LO     = 0x12
    ZP_BY_HI     = 0x13
    ZP_VX_LO     = 0x14
    ZP_VX_HI     = 0x15
    ZP_VY_LO     = 0x16
    ZP_VY_HI     = 0x17
    ZP_IN_LANE   = 0x18   # 1 = in right launch chute, 0 = locked inside playfield!
    ZP_PLUNGER   = 0x19   # 0..24 pull depth
    ZP_GAME_OVER = 0x1A
    ZP_BALLS     = 0x1B

    # Flippers
    ZP_L_UP      = 0x1C
    ZP_R_UP      = 0x1D
    ZP_L_FRESH   = 0x1E   # 6-frame active rising sweep boost
    ZP_R_FRESH   = 0x1F

    # Stage & Score
    ZP_STAGE     = 0x20   # 0=A, 1=C, 2=D
    ZP_STAGE_NUM = 0x21   # 1..9 display number
    ZP_NEXT_STG  = 0x22   # Next stage threshold in 100s (starts at 5 = 500 pts!)
    ZP_STAGE_REQ = 0x23   # 1 = switch table cleanly right after NMI!
    ZP_SC0       = 0x24   # thousands (0..9)
    ZP_SC1       = 0x25   # hundreds
    ZP_SC2       = 0x26   # tens
    ZP_SC3       = 0x27   # ones
    ZP_SCORE_HUND_TOTAL = 0x28  # cumulative hundreds (0..255) for stage-up check!
    ZP_ROLL_COOL = 0x29   # rollover debounce timer
    ZP_SUB_CNT   = 0x2A   # physics sub-step counter (2 steps per frame = 120Hz!)
    ZP_BUMP_COOL = 0x2B   # 2-substep debounce to avoid double-triggering on same bumper

    # Visual pop-splash particles (3 simultaneous bubble pops on fruit hit!)
    ZP_POP_TIMER = 0x30
    ZP_POP_X     = 0x31
    ZP_POP_Y     = 0x32

    # Soft Squishy SFX Engine (Pulse 2 + muffled Noise puff!)
    ZP_SFX_KIND  = 0x34   # 0=none, 1=fruit squish, 2=flipper tuk, 3=launch bloop, 4=rollover drop, 5=stage up
    ZP_SFX_TMR   = 0x35   # countdown frames
    ZP_SFX_PLO   = 0x36   # current Pulse 2 timer lo
    ZP_SFX_PHI   = 0x37   # current Pulse 2 timer hi

    # Music Engine (3 tracks x 128 steps, exact +3% 16-bit tempo accumulator!)
    ZP_MUS_TRK   = 0x38   # 0, 1, 2
    ZP_MUS_STEP  = 0x39   # 0..127
    ZP_MUS_ACLO  = 0x3A
    ZP_MUS_ACHI  = 0x3B
    ZP_MUS_ENV   = 0x3C   # soft decay envelope for Pulse 1 lead
    ZP_MUS_HENV  = 0x3D   # soft decay envelope for Pulse 2 harmony
    ZP_MPTR_LO   = 0x3E
    ZP_MPTR_HI   = 0x3F

    # 4 Ambient rising underwater bubbles
    ZP_BUB_X0    = 0x40
    ZP_BUB_Y0    = 0x44

    # -------------------- RESET --------------------
    a.label("reset")
    a.emit("SEI")
    a.emit("CLD")
    a.emit("LDX", "imm", 0x40)
    a.emit("STX", "abs", 0x4017)
    a.emit("LDX", "imm", 0xFF)
    a.emit("TXS")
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

    # Enable APU: Pulse1 + Pulse2 + Triangle + Noise
    a.emit("LDA", "imm", 0x0F)
    a.emit("STA", "abs", 0x4015)

    # Init ambient rising bubbles
    a.emit("LDA", "imm", 42);  a.emit("STA", "zp", ZP_BUB_X0 + 0)
    a.emit("LDA", "imm", 96);  a.emit("STA", "zp", ZP_BUB_X0 + 1)
    a.emit("LDA", "imm", 148); a.emit("STA", "zp", ZP_BUB_X0 + 2)
    a.emit("LDA", "imm", 184); a.emit("STA", "zp", ZP_BUB_X0 + 3)
    a.emit("LDA", "imm", 190); a.emit("STA", "zp", ZP_BUB_Y0 + 0)
    a.emit("LDA", "imm", 140); a.emit("STA", "zp", ZP_BUB_Y0 + 1)
    a.emit("LDA", "imm", 95);  a.emit("STA", "zp", ZP_BUB_Y0 + 2)
    a.emit("LDA", "imm", 55);  a.emit("STA", "zp", ZP_BUB_Y0 + 3)

    a.emit("JSR", "abs", "init_new_game")
    a.emit("JSR", "abs", "load_current_stage")

    # -------------------- MAIN 60Hz GAME LOOP --------------------
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_DONE)
    a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_NMI_DONE)

    # Check if a stage switch was requested (auto on 500pts or SELECT shortcut!)
    a.emit("LDA", "zp", ZP_STAGE_REQ)
    a.emit("BEQ", "rel", "no_stg_sw")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_STAGE_REQ)
    a.emit("JSR", "abs", "load_current_stage")
    a.label("no_stg_sw")

    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_game")
    a.emit("JSR", "abs", "update_bubbles")
    a.emit("JSR", "abs", "build_oam")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_sfx")
    a.emit("JMP", "abs", "main_loop")

    # -------------------- LOAD CURRENT STAGE (FULL PALETTE + NAMETABLE SWAP!) --------------------
    a.label("load_current_stage")
    # Turn off rendering cleanly to upload 1024-byte nametable + 32-byte dramatic palette!
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2000)
    a.emit("STA", "abs", 0x2001)

    a.label("lcs_vb")
    a.emit("BIT", "abs", 0x2002)
    a.emit("BPL", "rel", "lcs_vb")

    # Upload 32-byte stage palette!
    a.emit("LDA", "imm", 0x3F)
    a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2006)

    # X = ZP_STAGE * 32
    a.emit("LDA", "zp", ZP_STAGE)
    a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL")
    a.emit("TAX")
    a.emit("LDY", "imm", 32)
    a.label("pal_cp")
    a.emit("LDA", "abx", "stage_palettes")
    a.emit("STA", "abs", 0x2007)
    a.emit("INX")
    a.emit("DEY")
    a.emit("BNE", "rel", "pal_cp")

    # Select nametable pointer for ZP_STAGE (0=A, 1=C, 2=D)
    a.emit("LDX", "zp", ZP_STAGE)
    a.emit("LDA", "abx", "nt_ptr_lo")
    a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "abx", "nt_ptr_hi")
    a.emit("STA", "zp", ZP_PTR_HI)

    # Copy 1024 bytes to PPU $2000
    a.emit("LDA", "imm", 0x20)
    a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 4)
    a.emit("LDY", "imm", 0)
    a.label("nt_cp")
    a.emit("LDA", "iny", ZP_PTR_LO)
    a.emit("STA", "abs", 0x2007)
    a.emit("INY")
    a.emit("BNE", "rel", "nt_cp")
    a.emit("INC", "zp", ZP_PTR_HI)
    a.emit("DEX")
    a.emit("BNE", "rel", "nt_cp")

    # Match music track to stage (0, 1, 2) and reset step cleanly!
    a.emit("LDA", "zp", ZP_STAGE)
    a.emit("STA", "zp", ZP_MUS_TRK)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("STA", "zp", ZP_MUS_ACLO)
    a.emit("STA", "zp", ZP_MUS_ACHI)

    # Reset scroll & re-enable PPU + NMI
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2005)
    a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x88)  # NMI ON, BG=$0000, SP=$1000
    a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x1E)  # BG + Sprites ON
    a.emit("STA", "abs", 0x2001)
    a.emit("RTS")

    # -------------------- NMI (OAM DMA + LIVE HUD UPDATE) --------------------
    a.label("nmi")
    a.emit("PHA")
    a.emit("TXA"); a.emit("PHA")
    a.emit("TYA"); a.emit("PHA")

    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02)
    a.emit("STA", "abs", 0x4014)

    # Write 4-digit score at $2025 (row 1, col 5)
    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x25); a.emit("STA", "abs", 0x2006)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SC0); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SC1); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SC2); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SC3); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)

    # Write stage digit at $202D (row 1, col 13)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x2D); a.emit("STA", "abs", 0x2006)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_STAGE_NUM); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)

    # Write balls digit at $203B (row 1, col 27)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x3B); a.emit("STA", "abs", 0x2006)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BALLS); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)

    # Reset scroll to (0, 0)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2005)
    a.emit("STA", "abs", 0x2005)

    a.emit("LDA", "imm", 0x01)
    a.emit("STA", "zp", ZP_NMI_DONE)

    a.emit("PLA"); a.emit("TAY")
    a.emit("PLA"); a.emit("TAX")
    a.emit("PLA")
    a.emit("RTI")

    a.label("irq")
    a.emit("RTI")

    # -------------------- READ JOYPAD --------------------
    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01)
    a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 8)
    a.label("rp_lp")
    a.emit("LDA", "abs", 0x4016)
    a.emit("LSR")
    a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX")
    a.emit("BNE", "rel", "rp_lp")
    a.emit("RTS")

    # -------------------- INIT GAME / RESET BALL --------------------
    a.label("init_new_game")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_SC0)
    a.emit("STA", "zp", ZP_SC1)
    a.emit("STA", "zp", ZP_SC2)
    a.emit("STA", "zp", ZP_SC3)
    a.emit("STA", "zp", ZP_SCORE_HUND_TOTAL)
    a.emit("STA", "zp", ZP_GAME_OVER)
    a.emit("STA", "zp", ZP_STAGE)
    a.emit("STA", "zp", ZP_POP_TIMER)
    a.emit("LDA", "imm", 1)
    a.emit("STA", "zp", ZP_STAGE_NUM)
    a.emit("LDA", "imm", 20)  # Switch stage every 2000 pts!
    a.emit("STA", "zp", ZP_NEXT_STG)
    a.emit("LDA", "imm", 3)
    a.emit("STA", "zp", ZP_BALLS)
    a.emit("JMP", "abs", "reset_ball")

    a.label("reset_ball")
    a.emit("LDA", "imm", 216); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 196); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_BX_LO)
    a.emit("STA", "zp", ZP_BY_LO)
    a.emit("STA", "zp", ZP_VX_LO)
    a.emit("STA", "zp", ZP_VX_HI)
    a.emit("STA", "zp", ZP_VY_LO)
    a.emit("STA", "zp", ZP_VY_HI)
    a.emit("STA", "zp", ZP_PLUNGER)
    a.emit("STA", "zp", ZP_BUMP_COOL)
    a.emit("LDA", "imm", 0x01)
    a.emit("STA", "zp", ZP_IN_LANE)
    a.emit("RTS")

    # -------------------- ADD SCORE (A = TENS TO ADD, e.g., 5 = +50 pts) --------------------
    a.label("add_score_tens")
    a.emit("CLC")
    a.emit("ADC", "zp", ZP_SC2)
    a.label("as_c2")
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as_d2")
    a.emit("SEC")
    a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("INC", "zp", ZP_SCORE_HUND_TOTAL)
    a.emit("JMP", "abs", "as_c2")
    a.label("as_d2")
    a.emit("STA", "zp", ZP_SC2)

    a.emit("LDA", "zp", ZP_SC1)
    a.label("as_c1")
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as_d1")
    a.emit("SEC")
    a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("JMP", "abs", "as_c1")
    a.label("as_d1")
    a.emit("STA", "zp", ZP_SC1)

    a.emit("LDA", "zp", ZP_SC0)
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "as_chk_stg")
    a.emit("LDA", "imm", 9)
    a.emit("STA", "zp", ZP_SC0)

    # Check if we earned 2000 pts since last stage switch -> advance stage A -> C -> D -> loop!
    a.label("as_chk_stg")
    a.emit("LDA", "zp", ZP_SCORE_HUND_TOTAL)
    a.emit("CMP", "imm", 20)
    a.emit("BCC", "rel", "as_done")
    a.emit("SEC")
    a.emit("SBC", "imm", 20)
    a.emit("STA", "zp", ZP_SCORE_HUND_TOTAL)
    a.emit("JSR", "abs", "advance_stage")
    a.label("as_done")
    a.emit("RTS")

    # -------------------- ADVANCE STAGE (0->1->2->0, TRIGGER PALETTE + TABLE SWAP!) --------------------
    a.label("advance_stage")
    a.emit("INC", "zp", ZP_STAGE)
    a.emit("LDA", "zp", ZP_STAGE)
    a.emit("CMP", "imm", 3)
    a.emit("BCC", "rel", "adv_ok")
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_STAGE)
    a.label("adv_ok")
    a.emit("INC", "zp", ZP_STAGE_NUM)
    a.emit("LDA", "zp", ZP_STAGE_NUM)
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "adv_num_ok")
    a.emit("LDA", "imm", 1)
    a.emit("STA", "zp", ZP_STAGE_NUM)
    a.label("adv_num_ok")
    a.emit("LDA", "imm", 1)
    a.emit("STA", "zp", ZP_STAGE_REQ)
    # Trigger cute bubble stage-up chord SFX!
    a.emit("LDA", "imm", 5); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 16); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0xE0); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    # -------------------- UPDATE GAME (INPUT + 2x 120Hz SUB-STEP PHYSICS!) --------------------
    a.label("update_game")
    # Game over? Press A/B/START to restart cleanly!
    a.emit("LDA", "zp", ZP_GAME_OVER)
    a.emit("BEQ", "rel", "ug_active")
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0xD0)
    a.emit("BEQ", "rel", "ug_ret_far")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("AND", "imm", 0xD0)
    a.emit("BNE", "rel", "ug_ret_far")
    a.emit("JSR", "abs", "init_new_game")
    a.emit("LDA", "imm", 1)
    a.emit("STA", "zp", ZP_STAGE_REQ)
    a.label("ug_ret_far")
    a.emit("RTS")

    a.label("ug_active")
    # Optional SELECT button edge-press hops to next table immediately!
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x20)
    a.emit("BEQ", "rel", "no_sel_hop")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("AND", "imm", 0x20)
    a.emit("BNE", "rel", "no_sel_hop")
    a.emit("JSR", "abs", "advance_stage")
    a.label("no_sel_hop")

    # Decrement timers
    a.emit("LDA", "zp", ZP_POP_TIMER)
    a.emit("BEQ", "rel", "t_pop_0")
    a.emit("DEC", "zp", ZP_POP_TIMER)
    a.label("t_pop_0")
    a.emit("LDA", "zp", ZP_ROLL_COOL)
    a.emit("BEQ", "rel", "t_rc_0")
    a.emit("DEC", "zp", ZP_ROLL_COOL)
    a.label("t_rc_0")
    a.emit("LDA", "zp", ZP_L_FRESH)
    a.emit("BEQ", "rel", "t_lf_0")
    a.emit("DEC", "zp", ZP_L_FRESH)
    a.label("t_lf_0")
    a.emit("LDA", "zp", ZP_R_FRESH)
    a.emit("BEQ", "rel", "t_rf_0")
    a.emit("DEC", "zp", ZP_R_FRESH)
    a.label("t_rf_0")

    # ---- Update Left Flipper (LEFT=0x02 or UP=0x08) ----
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x0A)
    a.emit("BEQ", "rel", "lf_dn")
    a.emit("LDA", "zp", ZP_L_UP)
    a.emit("BNE", "rel", "lf_done")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_L_UP)
    a.emit("LDA", "imm", 6); a.emit("STA", "zp", ZP_L_FRESH)
    a.emit("JSR", "abs", "sfx_flipper")
    a.emit("JMP", "abs", "lf_done")
    a.label("lf_dn")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_L_UP)
    a.label("lf_done")

    # ---- Update Right Flipper (A=0x80 or RIGHT=0x01) ----
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x81)
    a.emit("BEQ", "rel", "rf_dn")
    a.emit("LDA", "zp", ZP_R_UP)
    a.emit("BNE", "rel", "rf_done")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_R_UP)
    a.emit("LDA", "imm", 6); a.emit("STA", "zp", ZP_R_FRESH)
    a.emit("JSR", "abs", "sfx_flipper")
    a.emit("JMP", "abs", "rf_done")
    a.label("rf_dn")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_R_UP)
    a.label("rf_done")

    # ---- Handle Plunger Input when ball is resting in lane ----
    a.emit("LDA", "zp", ZP_IN_LANE)
    a.emit("BEQ", "rel", "run_physics")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 192)
    a.emit("BCC", "rel", "run_physics")

    # Instant launch on A (0x80) or START (0x10) edge!
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x90)
    a.emit("BEQ", "rel", "chk_hold_plg")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("AND", "imm", 0x90)
    a.emit("BNE", "rel", "chk_hold_plg")
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)  # -2.95 px/substep -> climbs 222px (easily clears 150px arch!)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_PLUNGER)
    a.emit("JSR", "abs", "sfx_launch")
    a.emit("JMP", "abs", "run_physics")

    # Hold B (0x40) or DOWN (0x04) to pull spring, release to launch!
    a.label("chk_hold_plg")
    a.emit("LDA", "zp", ZP_PAD)
    a.emit("AND", "imm", 0x44)
    a.emit("BEQ", "rel", "chk_rel_plg")
    a.emit("LDA", "zp", ZP_PLUNGER)
    a.emit("CMP", "imm", 24)
    a.emit("BCS", "rel", "plg_rest_lock")
    a.emit("INC", "zp", ZP_PLUNGER)
    a.label("plg_rest_lock")
    a.emit("LDA", "imm", 216); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("CLC"); a.emit("LDA", "imm", 196); a.emit("ADC", "zp", ZP_PLUNGER)
    a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("STA", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("RTS")

    a.label("chk_rel_plg")
    a.emit("LDA", "zp", ZP_PLUNGER)
    a.emit("BEQ", "rel", "run_physics")
    # Launch speed based on pull depth! Guaranteed to clear arch (min -2.75 -> 194px, max -2.95 -> 222px)
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x40)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_PLUNGER)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_PLUNGER)
    a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_PLUNGER)
    a.emit("LDA", "imm", 194); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("JSR", "abs", "sfx_launch")

    # ---- RUN 2 PHYSICS SUB-STEPS PER FRAME (120Hz COLLISION!) ----
    a.label("run_physics")
    a.emit("LDA", "imm", 2)
    a.emit("STA", "zp", ZP_SUB_CNT)
    a.label("sub_loop")
    a.emit("JSR", "abs", "physics_substep")
    a.emit("DEC", "zp", ZP_SUB_CNT)
    a.emit("BNE", "rel", "sub_loop")
    a.emit("RTS")

    # ==================== SINGLE 120Hz PHYSICS SUB-STEP ====================
    a.label("physics_substep")
    a.emit("LDA", "zp", ZP_BUMP_COOL)
    a.emit("BEQ", "rel", "ps_bc0")
    a.emit("DEC", "zp", ZP_BUMP_COOL)
    a.label("ps_bc0")

    # If resting motionless on plunger in lane, stay cleanly parked!
    a.emit("LDA", "zp", ZP_IN_LANE)
    a.emit("BEQ", "rel", "ps_grav")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 196)
    a.emit("BCC", "rel", "ps_grav")
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("BMI", "rel", "ps_grav")  # Moving upward -> launch!
    a.emit("LDA", "imm", 196); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 216); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("STA", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("RTS")

    # 1. Gentle Underwater Gravity (VY += $00.05 per 120Hz substep -> chill floaty underwater feel!)
    a.label("ps_grav")
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_VY_LO)
    a.emit("ADC", "imm", 0x05)
    a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("ADC", "imm", 0x00)
    a.emit("STA", "zp", ZP_VY_HI)

    # Clamp VY to [-3.2, +2.25] so ball NEVER tunnels in a substep!
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("BMI", "rel", "vy_neg_chk")
    a.emit("CMP", "imm", 2)
    a.emit("BCC", "rel", "vy_ok")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "vy_ok")
    a.label("vy_neg_chk")
    a.emit("CMP", "imm", 0xFC)  # -4
    a.emit("BCS", "rel", "vy_ok")
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_LO)
    a.label("vy_ok")

    # Clamp VX to [-2.2, +2.2]
    a.emit("LDA", "zp", ZP_VX_HI)
    a.emit("BMI", "rel", "vx_neg_chk")
    a.emit("CMP", "imm", 2)
    a.emit("BCC", "rel", "vx_ok")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "vx_ok")
    a.label("vx_neg_chk")
    a.emit("CMP", "imm", 0xFE)  # -2
    a.emit("BCS", "rel", "vx_ok")
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_LO)
    a.label("vx_ok")

    # 2. Integrate Position: BX += VX, BY += VY
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_BX_LO); a.emit("ADC", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_BX_LO)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("ADC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_BY_LO); a.emit("ADC", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_BY_LO)
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("ADC", "zp", ZP_VY_HI); a.emit("STA", "zp", ZP_BY_HI)

    # 3. BRANCH: IN LAUNCH LANE vs LOCKED INSIDE PLAYFIELD!
    a.emit("LDA", "zp", ZP_IN_LANE)
    a.emit("BEQ", "rel", "ps_in_field")

    # ---- IN LAUNCH LANE (1-WAY CHUTE CURVE, IMPOSSIBLE TO FALL OUT BOTTOM!) ----
    # If already gliding left across the top arch (BX < 210), never snap back to vertical chute!
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 210)
    a.emit("BCC", "rel", "lane_arch")

    # Safety floor at Y=196 inside chute
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 196)
    a.emit("BCC", "rel", "lane_not_bot")
    a.emit("LDA", "imm", 196); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 216); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("STA", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("RTS")

    a.label("lane_not_bot")
    # Below arch (Y >= 46): strictly stay in chute center X=216!
    a.emit("CMP", "imm", 46)
    a.emit("BCC", "rel", "lane_arch")
    a.emit("LDA", "imm", 216); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("RTS")

    # Top arch curve (Y < 46 or already curving left): glide level along Y=38 smoothly into playfield!
    a.label("lane_arch")
    a.emit("LDA", "imm", 38); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_BY_LO)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)  # -1.85 px/substep leftward!
    a.emit("LDA", "imm", 0x26); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_LO)
    # Snap 1-way gate shut the instant BX < 190!
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 190)
    a.emit("BCS", "rel", "lane_still")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_IN_LANE)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_VY_LO)  # Gentle release into rollovers & fruits!
    a.label("lane_still")
    a.emit("RTS")

    # ==================== ACTIVE PLAYFIELD (1-WAY GATE HARD LOCKED!) ====================
    a.label("ps_in_field")
    # Left wall: BX >= 24
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 24)
    a.emit("BCS", "rel", "chk_rwall")
    a.emit("LDA", "imm", 24); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JSR", "abs", "neg_vx_pos")

    # Right inner wall: UNCONDITIONALLY BX <= 192 across ALL Y! (Zero chute escape possible!)
    a.label("chk_rwall")
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 193)
    a.emit("BCC", "rel", "chk_twall")
    a.emit("LDA", "imm", 192); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JSR", "abs", "neg_vx_neg")

    # Top wall: BY >= 34
    a.label("chk_twall")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 34)
    a.emit("BCS", "rel", "chk_roll")
    a.emit("LDA", "imm", 34); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("JSR", "abs", "neg_vy_pos")

    # Top 3 Pearl Rollover Bonus (36 <= BY <= 48)
    a.label("chk_roll")
    a.emit("LDA", "zp", ZP_ROLL_COOL)
    a.emit("BNE", "rel", "chk_slings")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 36)
    a.emit("BCC", "rel", "chk_slings")
    a.emit("CMP", "imm", 49)
    a.emit("BCS", "rel", "chk_slings")
    a.emit("LDA", "imm", 20); a.emit("STA", "zp", ZP_ROLL_COOL)
    a.emit("LDA", "imm", 2);  a.emit("JSR", "abs", "add_score_tens")  # +20 pts!
    a.emit("JSR", "abs", "sfx_rollover")

    # Lower Angled Coral Slingshots (152 <= BY <= 192)
    a.label("chk_slings")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 152)
    a.emit("BCC", "rel", "chk_bumpers")
    a.emit("CMP", "imm", 193)
    a.emit("BCS", "rel", "chk_bumpers")
    # ZP_TMP0 = BY - 152 (0..40)
    a.emit("SEC"); a.emit("SBC", "imm", 152); a.emit("STA", "zp", ZP_TMP0)

    # Left diagonal: lx = 24 + TMP0
    a.emit("CLC"); a.emit("LDA", "imm", 24); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "zp", ZP_BX_HI)
    a.emit("BCC", "rel", "chk_rsling")
    a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x10); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x60); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "chk_bumpers")

    # Right diagonal: rx = 192 - TMP0
    a.label("chk_rsling")
    a.emit("SEC"); a.emit("LDA", "imm", 192); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "zp", ZP_BX_HI)
    a.emit("BCS", "rel", "chk_bumpers")
    a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0xF0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x60); a.emit("STA", "zp", ZP_VY_LO)

    # ---- 6 BIG KAWAII FRUIT BUMPERS COLLISION ----
    a.label("chk_bumpers")
    a.emit("LDA", "zp", ZP_BUMP_COOL)
    a.emit("BEQ", "rel", "bmp_go")
    a.emit("JMP", "abs", "chk_flippers")

    a.label("bmp_go")
    # Compute base index = ZP_STAGE * 6 -> ZP_TMP3
    a.emit("LDA", "zp", ZP_STAGE)
    a.emit("ASL")            # *2
    a.emit("STA", "zp", ZP_TMP3)
    a.emit("ASL")            # *4
    a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP3)  # *6
    a.emit("STA", "zp", ZP_TMP3)

    a.emit("LDY", "imm", 0)
    a.label("bmp_loop")
    a.emit("TYA"); a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP3)
    a.emit("TAX")
    a.emit("LDA", "abx", "bmp_r")
    a.emit("BNE", "rel", "bmp_active")
    a.emit("JMP", "abs", "bmp_next")

    a.label("bmp_active")
    a.emit("STA", "zp", ZP_TMP2)  # ZP_TMP2 = radius

    # dx = BX - bmp_x[X], |dx| in ZP_TMP0
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("SEC"); a.emit("SBC", "abx", "bmp_x")
    a.emit("BPL", "rel", "dx_pos")
    a.emit("EOR", "imm", 0xFF); a.emit("CLC"); a.emit("ADC", "imm", 1)
    a.label("dx_pos")
    a.emit("CMP", "zp", ZP_TMP2)
    a.emit("BCC", "rel", "dx_in")
    a.emit("JMP", "abs", "bmp_next")
    a.label("dx_in")
    a.emit("STA", "zp", ZP_TMP0)

    # dy = BY - bmp_y[X], |dy| in ZP_TMP1
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("SEC"); a.emit("SBC", "abx", "bmp_y")
    a.emit("BPL", "rel", "dy_pos")
    a.emit("EOR", "imm", 0xFF); a.emit("CLC"); a.emit("ADC", "imm", 1)
    a.label("dy_pos")
    a.emit("CMP", "zp", ZP_TMP2)
    a.emit("BCC", "rel", "dy_in")
    a.emit("JMP", "abs", "bmp_next")
    a.label("dy_in")
    a.emit("STA", "zp", ZP_TMP1)

    # Octagonal round check: |dx| + |dy| < r + r/2
    a.emit("LDA", "zp", ZP_TMP2)
    a.emit("LSR")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP2)
    a.emit("STA", "zp", ZP_TMP2)  # octagon threshold
    a.emit("LDA", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP1)
    a.emit("CMP", "zp", ZP_TMP2)
    a.emit("BCC", "rel", "bmp_hit")
    a.emit("JMP", "abs", "bmp_next")

    # ---- FRUIT BUMPER HIT! LIVELY ELASTIC BOUNCE + SOFT SQUISHY SFX + BUBBLE POP! ----
    a.label("bmp_hit")
    # Set VX away from bumper center (with gentle frame jitter so ball never loops infinitely!)
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "abx", "bmp_x")
    a.emit("BCC", "rel", "bh_left")
    # Bounce right (+1.55 + jitter)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x3F); a.emit("ORA", "imm", 0x70)
    a.emit("STA", "zp", ZP_VX_LO)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BX_HI); a.emit("ADC", "imm", 3); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JMP", "abs", "bh_y")
    a.label("bh_left")
    # Bounce left (-1.55 - jitter)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x3F); a.emit("ORA", "imm", 0x40)
    a.emit("STA", "zp", ZP_VX_LO)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BX_HI); a.emit("SBC", "imm", 3); a.emit("STA", "zp", ZP_BX_HI)

    a.label("bh_y")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "abx", "bmp_y")
    a.emit("BCC", "rel", "bh_up")
    # Bounce down-ish (+1.35)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x48); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BY_HI); a.emit("ADC", "imm", 3); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("JMP", "abs", "bh_fx")
    a.label("bh_up")
    # Bounce up (-1.75)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BY_HI); a.emit("SBC", "imm", 3); a.emit("STA", "zp", ZP_BY_HI)

    a.label("bh_fx")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_BUMP_COOL)
    # Bubble Pop visual at hit fruit center!
    a.emit("LDA", "abx", "bmp_x"); a.emit("STA", "zp", ZP_POP_X)
    a.emit("LDA", "abx", "bmp_y"); a.emit("STA", "zp", ZP_POP_Y)
    a.emit("LDA", "imm", 12); a.emit("STA", "zp", ZP_POP_TIMER)
    # Trigger Soft Squishy Fruit SFX with fruit's own pitch!
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 10); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "abx", "bmp_plo"); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "abx", "bmp_phi"); a.emit("STA", "zp", ZP_SFX_PHI)
    # Add fruit score!
    a.emit("LDA", "abx", "bmp_pts")
    a.emit("JSR", "abs", "add_score_tens")
    a.emit("JMP", "abs", "chk_flippers")

    a.label("bmp_next")
    a.emit("INY")
    a.emit("CPY", "imm", 6)
    a.emit("BCS", "rel", "chk_flippers")
    a.emit("JMP", "abs", "bmp_loop")

    # ==================== EXACT SWEPT DUAL FLIPPERS (14px CENTER DRAIN GAP!) ====================
    a.label("chk_flippers")
    # ---- LEFT FLIPPER: X in [56..101] (leaves balanced 14px center drain gap 101..115!) ----
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 56)
    a.emit("BCC", "rel", "lf_skip_tramp")
    a.emit("CMP", "imm", 102)
    a.emit("BCC", "rel", "lf_in_x")
    a.label("lf_skip_tramp")
    a.emit("JMP", "abs", "chk_rflip")

    a.label("lf_in_x")

    # dx = BX - 56 (0..45), slope_dy = dx >> 2 (0..11)
    a.emit("SEC"); a.emit("SBC", "imm", 56)
    a.emit("STA", "zp", ZP_TMP0)  # dx
    a.emit("LSR"); a.emit("LSR")
    a.emit("STA", "zp", ZP_TMP1)  # slope_dy

    # Compute y_surf based on L_UP
    a.emit("LDA", "zp", ZP_L_UP)
    a.emit("BEQ", "rel", "lf_surf_dn")
    a.emit("SEC"); a.emit("LDA", "imm", 196); a.emit("SBC", "zp", ZP_TMP1)
    a.emit("JMP", "abs", "lf_surf_ok")
    a.label("lf_surf_dn")
    a.emit("CLC"); a.emit("LDA", "imm", 196); a.emit("ADC", "zp", ZP_TMP1)
    a.label("lf_surf_ok")
    a.emit("STA", "zp", ZP_TMP2)  # y_surf

    # If L_FRESH > 0 (actively swinging upward!), generous swept catch band [y_surf-8 .. y_surf+16]!
    a.emit("LDA", "zp", ZP_L_FRESH)
    a.emit("BEQ", "rel", "lf_passive")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 8)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCS", "rel", "chk_rflip")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("ADC", "imm", 16)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCC", "rel", "chk_rflip")
    # POWER AIMABLE FLIP!
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 5)
    a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)  # -2.55 px/substep!
    a.emit("LDA", "imm", 0x70); a.emit("STA", "zp", ZP_VY_LO)
    # Aim VX by hit position along flipper (dx: 0..38 -> left / mid / right)
    a.emit("LDA", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 14)
    a.emit("BCS", "rel", "lf_aim_r")
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VX_HI)  # aim left
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("lf_aim_r")
    a.emit("CMP", "imm", 26)
    a.emit("BCS", "rel", "lf_aim_far")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_HI)  # straight-right
    a.emit("LDA", "imm", 0x60); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("lf_aim_far")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI)  # hard right
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")

    # Passive flipper roll toward center drain if player doesn't flip!
    a.label("lf_passive")
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("BMI", "rel", "chk_rflip")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 4)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCS", "rel", "chk_rflip")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("ADC", "imm", 7)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCC", "rel", "chk_rflip")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 4)
    a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0xD8); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x98); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")

    # ---- RIGHT FLIPPER: X in [115..160] ----
    a.label("chk_rflip")
    a.emit("LDA", "zp", ZP_BX_HI)
    a.emit("CMP", "imm", 115)
    a.emit("BCC", "rel", "chk_drain_tramp")
    a.emit("CMP", "imm", 161)
    a.emit("BCS", "rel", "chk_drain_tramp")
    a.emit("JMP", "abs", "rf_in_x")
    a.label("chk_drain_tramp")
    a.emit("JMP", "abs", "chk_drain")

    a.label("rf_in_x")
    # dx = 160 - BX (0..38), slope_dy = dx >> 2
    a.emit("SEC"); a.emit("LDA", "imm", 160); a.emit("SBC", "zp", ZP_BX_HI)
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LSR"); a.emit("LSR")
    a.emit("STA", "zp", ZP_TMP1)

    a.emit("LDA", "zp", ZP_R_UP)
    a.emit("BEQ", "rel", "rf_surf_dn")
    a.emit("SEC"); a.emit("LDA", "imm", 196); a.emit("SBC", "zp", ZP_TMP1)
    a.emit("JMP", "abs", "rf_surf_ok")
    a.label("rf_surf_dn")
    a.emit("CLC"); a.emit("LDA", "imm", 196); a.emit("ADC", "zp", ZP_TMP1)
    a.label("rf_surf_ok")
    a.emit("STA", "zp", ZP_TMP2)

    a.emit("LDA", "zp", ZP_R_FRESH)
    a.emit("BEQ", "rel", "rf_passive")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 8)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCS", "rel", "chk_drain")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("ADC", "imm", 16)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCC", "rel", "chk_drain")
    # POWER AIMABLE RIGHT FLIP!
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 5)
    a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x70); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 14)
    a.emit("BCS", "rel", "rf_aim_l")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_HI)  # aim right
    a.emit("LDA", "imm", 0xD0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("rf_aim_l")
    a.emit("CMP", "imm", 26)
    a.emit("BCS", "rel", "rf_aim_far")
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VX_HI)  # straight-left
    a.emit("LDA", "imm", 0xA0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("rf_aim_far")
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)  # hard left
    a.emit("LDA", "imm", 0xC0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")

    a.label("rf_passive")
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("BMI", "rel", "chk_drain")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 4)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCS", "rel", "chk_drain")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("ADC", "imm", 7)
    a.emit("CMP", "zp", ZP_BY_HI)
    a.emit("BCC", "rel", "chk_drain")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_TMP2); a.emit("SBC", "imm", 4)
    a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0xD8); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x68); a.emit("STA", "zp", ZP_VX_LO)

    # ---- DRAIN CHECK (BY >= 224) ----
    a.label("chk_drain")
    a.emit("LDA", "zp", ZP_BY_HI)
    a.emit("CMP", "imm", 224)
    a.emit("BCC", "rel", "ps_done")
    a.emit("DEC", "zp", ZP_BALLS)
    a.emit("BNE", "rel", "next_ball")
    a.emit("LDA", "imm", 1)
    a.emit("STA", "zp", ZP_GAME_OVER)
    a.emit("RTS")
    a.label("next_ball")
    a.emit("JSR", "abs", "reset_ball")
    a.label("ps_done")
    a.emit("RTS")

    # ---- VELOCITY REFLECTION HELPERS ----
    a.label("neg_vx_pos")
    a.emit("LDA", "zp", ZP_VX_HI)
    a.emit("BPL", "rel", "nvp_ok")
    a.emit("SEC"); a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_VX_HI)
    a.label("nvp_ok")
    a.emit("RTS")

    a.label("neg_vx_neg")
    a.emit("LDA", "zp", ZP_VX_HI)
    a.emit("BMI", "rel", "nvn_ok")
    a.emit("SEC"); a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_VX_HI)
    a.label("nvn_ok")
    a.emit("RTS")

    a.label("neg_vy_pos")
    a.emit("LDA", "zp", ZP_VY_HI)
    a.emit("BPL", "rel", "nvyp_ok")
    a.emit("SEC"); a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0); a.emit("SBC", "zp", ZP_VY_HI); a.emit("STA", "zp", ZP_VY_HI)
    a.label("nvyp_ok")
    a.emit("RTS")

    # -------------------- AMBIENT RISING UNDERWATER BUBBLES --------------------
    a.label("update_bubbles")
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x01)
    a.emit("BNE", "rel", "ub_done")
    a.emit("LDX", "imm", 3)
    a.label("ub_lp")
    a.emit("DEC", "zpx", ZP_BUB_Y0)
    a.emit("LDA", "zpx", ZP_BUB_Y0)
    a.emit("CMP", "imm", 36)
    a.emit("BCS", "rel", "ub_nxt")
    a.emit("LDA", "imm", 210)
    a.emit("STA", "zpx", ZP_BUB_Y0)
    a.label("ub_nxt")
    a.emit("DEX")
    a.emit("BPL", "rel", "ub_lp")
    a.label("ub_done")
    a.emit("RTS")

    # -------------------- BUILD OAM SPRITES ($0200) --------------------
    a.label("build_oam")
    a.emit("LDX", "imm", 0)
    a.emit("LDA", "imm", 0xF8)
    a.label("oam_clr")
    a.emit("STA", "abx", 0x0200)
    a.emit("INX"); a.emit("INX"); a.emit("INX"); a.emit("INX")
    a.emit("BNE", "rel", "oam_clr")

    # Sprite 0: Pinball (center -> top-left = -4)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BY_HI); a.emit("SBC", "imm", 5); a.emit("STA", "abs", 0x0200)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x0202)  # SP Pal 0
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BX_HI); a.emit("SBC", "imm", 4); a.emit("STA", "abs", 0x0203)

    # Sprites 1..6: Left Flipper (6 tight joints from X=56..91 -> balanced 14px center drain hole!)
    a.emit("LDX", "imm", 0)
    a.emit("LDY", "imm", 4)
    a.label("lf_spr")
    a.emit("LDA", "zp", ZP_L_UP)
    a.emit("BNE", "rel", "lfs_u")
    a.emit("LDA", "abx", "lflip_y_dn")
    a.emit("JMP", "abs", "lfs_w")
    a.label("lfs_u")
    a.emit("LDA", "abx", "lflip_y_up")
    a.label("lfs_w")
    a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0202)  # SP Pal 1
    a.emit("LDA", "abx", "lflip_x"); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 6)
    a.emit("BNE", "rel", "lf_spr")

    # Sprites 7..12: Right Flipper (6 tight joints from X=152..117!)
    a.emit("LDX", "imm", 0)
    a.label("rf_spr")
    a.emit("LDA", "zp", ZP_R_UP)
    a.emit("BNE", "rel", "rfs_u")
    a.emit("LDA", "abx", "lflip_y_dn")
    a.emit("JMP", "abs", "rfs_w")
    a.label("rfs_u")
    a.emit("LDA", "abx", "lflip_y_up")
    a.label("rfs_w")
    a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "abx", "rflip_x"); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 6)
    a.emit("BNE", "rel", "rf_spr")

    # Sprite 13: Plunger Cap inside launch lane (moves down as you pull!)
    a.emit("CLC"); a.emit("LDA", "imm", 200); a.emit("ADC", "zp", ZP_PLUNGER)
    a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)  # SP Pal 2
    a.emit("LDA", "imm", 212);  a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")

    # Sprites 14..17: 4 Ambient Rising Underwater Bubbles (background priority bit 0x20!)
    a.emit("LDX", "imm", 0)
    a.label("bub_spr")
    a.emit("LDA", "zpx", ZP_BUB_Y0); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x04); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x23); a.emit("STA", "aby", 0x0202)  # Behind BG + SP Pal 3
    a.emit("LDA", "zpx", ZP_BUB_X0); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 4)
    a.emit("BNE", "rel", "bub_spr")

    # Sprites 18..20: Juicy Squish Bubble Pop Burst around hit fruit!
    a.emit("LDA", "zp", ZP_POP_TIMER)
    a.emit("BEQ", "rel", "oam_done")
    # spread = 14 - POP_TIMER (expands smoothly outward!)
    a.emit("LDA", "imm", 14); a.emit("SEC"); a.emit("SBC", "zp", ZP_POP_TIMER)
    a.emit("STA", "zp", ZP_TMP0)

    # Pop 1: top-left bubble
    a.emit("SEC"); a.emit("LDA", "zp", ZP_POP_Y); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_POP_X); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")

    # Pop 2: top-right bubble
    a.emit("SEC"); a.emit("LDA", "zp", ZP_POP_Y); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x05); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0202)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_POP_X); a.emit("ADC", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")

    # Pop 3: bottom-center bubble
    a.emit("CLC"); a.emit("LDA", "zp", ZP_POP_Y); a.emit("ADC", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_POP_X); a.emit("STA", "aby", 0x0203)

    a.label("oam_done")
    a.emit("RTS")

    # ==================== SOFT SQUISHY FRUIT SFX TRIGGERS & UPDATE ====================
    # Flipper soft rubber "tuk"
    a.label("sfx_flipper")
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("CMP", "imm", 1)
    a.emit("BEQ", "rel", "sf_skip")  # Don't cut off cute fruit squish!
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x60); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_SFX_PHI)
    a.label("sf_skip")
    a.emit("RTS")

    # Plunger gentle rising underwater bubble bloop
    a.label("sfx_launch")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 12); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x70); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    # Pearl rollover tiny water drop "plip"
    a.label("sfx_rollover")
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 6); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x58); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("RTS")

    # Frame-by-frame Soft Squishy SFX Synthesizer (Pulse 2 + gentle muffled Noise!)
    a.label("update_sfx")
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("BNE", "rel", "us_run")
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("BEQ", "rel", "us_ret")
    # SFX just finished -> silence Pulse 2 & Noise cleanly
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 0xB0); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x400C)
    a.label("us_ret")
    a.emit("RTS")

    a.label("us_run")
    a.emit("DEC", "zp", ZP_SFX_TMR)
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "us_squish")
    a.emit("CMP", "imm", 2); a.emit("BEQ", "rel", "us_flip")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "us_launch")
    a.emit("CMP", "imm", 4); a.emit("BEQ", "rel", "us_drop")
    a.emit("JMP", "abs", "us_stageup")

    # KIND 1: CUTE SOFT SQUISHY FRUIT DROP ("PLOP-BOING" + SOFT WET PUFF!)
    a.label("us_squish")
    # First 4 frames (tmr 9..6): pitch drops down rapidly (soft squish!) + gentle muffled noise puff!
    # Last 6 frames (tmr 5..0): pitch bloops gently back UP like jelly rebounding, volume fades soft!
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("CMP", "imm", 6)
    a.emit("BCC", "rel", "usq_rebound")
    # Squish DOWN (timer += $24 -> warm pitch drop!)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("ADC", "imm", 0x26); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("ADC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    # Soft wet muffled noise puff (low period $0C, super gentle volume 3->1!)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("SEC"); a.emit("SBC", "imm", 6)  # 3, 2, 1, 0
    a.emit("ORA", "imm", 0x30)
    a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)
    # Warm 50% square vol 6
    a.emit("LDA", "imm", 0xB6)
    a.emit("JMP", "abs", "us_write_p2")

    a.label("usq_rebound")
    # Silence noise puff
    a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x400C)
    # Elastic jelly rebound UP (timer -= $16)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x16); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    # Soft fading volume = tmr (5..0)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("ORA", "imm", 0xB0)
    a.emit("JMP", "abs", "us_write_p2")

    # KIND 2: SOFT FLIPPER RUBBER TUK
    a.label("us_flip")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("ADC", "imm", 0x1E); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("ADC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("ORA", "imm", 0xB0)
    a.emit("JMP", "abs", "us_write_p2")

    # KIND 3: RISING UNDERWATER LAUNCH BLOOP
    a.label("us_launch")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x18); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("LSR")
    a.emit("ORA", "imm", 0xB0)
    a.emit("JMP", "abs", "us_write_p2")

    # KIND 4: TINY WATER DROPLET PLIP
    a.label("us_drop")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x12); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("LSR")
    a.emit("ORA", "imm", 0xB0)
    a.emit("JMP", "abs", "us_write_p2")

    # KIND 5: GENTLE STAGE-UP BUBBLE CHORD
    a.label("us_stageup")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x0D); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("LDA", "zp", ZP_SFX_TMR)
    a.emit("LSR"); a.emit("LSR")
    a.emit("CLC"); a.emit("ADC", "imm", 2)
    a.emit("ORA", "imm", 0xB0)

    a.label("us_write_p2")
    a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4005)
    a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("AND", "imm", 0x07); a.emit("STA", "abs", 0x4007)
    a.emit("RTS")

    # ==================== 3-SONG 128-STEP CHILL UNDERWATER MUSIC ENGINE (+3%!) ====================
    a.label("update_music")
    # Smooth soft volume decay on Pulse 1 lead (every 4 frames)
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x03)
    a.emit("BNE", "rel", "um_acc")
    a.emit("LDA", "zp", ZP_MUS_ENV)
    a.emit("BEQ", "rel", "um_hdec")
    a.emit("DEC", "zp", ZP_MUS_ENV)
    a.emit("LDA", "zp", ZP_MUS_ENV)
    a.emit("ORA", "imm", 0xB0)  # 50% warm mellow square!
    a.emit("STA", "abs", 0x4000)

    a.label("um_hdec")
    # Gentle Pulse 2 harmony decay only when no SFX active
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("BNE", "rel", "um_acc")
    a.emit("LDA", "zp", ZP_MUS_HENV)
    a.emit("BEQ", "rel", "um_acc")
    a.emit("DEC", "zp", ZP_MUS_HENV)
    a.emit("LDA", "zp", ZP_MUS_HENV)
    a.emit("ORA", "imm", 0x70)  # 25% soft pastel harmony!
    a.emit("STA", "abs", 0x4004)

    # 16-bit tempo accumulator for exact +3% BPM per track!
    a.label("um_acc")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_MUS_ACLO)
    a.emit("ADC", "abx", "trk_inc_lo")
    a.emit("STA", "zp", ZP_MUS_ACLO)
    a.emit("LDA", "zp", ZP_MUS_ACHI)
    a.emit("ADC", "abx", "trk_inc_hi")
    a.emit("STA", "zp", ZP_MUS_ACHI)
    a.emit("BCS", "rel", "um_step")
    a.emit("RTS")

    # Advance 1 step of the 128-step Chill song!
    a.label("um_step")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)

    # --- 1. MELODY (Pulse 1) + SOFT 5TH HARMONY (Pulse 2 if no SFX) ---
    a.emit("LDA", "abx", "trk_mel_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_mel_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO)
    a.emit("BEQ", "rel", "um_bass")  # 0 = sustain/rest gently!
    a.emit("TAX")  # X = note index (1..43)
    a.emit("LDA", "imm", 0x06); a.emit("STA", "zp", ZP_MUS_ENV)  # gentle cozy volume 6
    a.emit("LDA", "imm", 0xB6); a.emit("STA", "abs", 0x4000)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4001)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4003)

    # Soft fifth-below harmony on Pulse 2 (only if SFX is silent!)
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("BNE", "rel", "um_bass")
    a.emit("TXA")
    a.emit("SEC"); a.emit("SBC", "imm", 5)  # 5 semitones below = warm ocean fourth!
    a.emit("BCC", "rel", "um_bass")
    a.emit("BEQ", "rel", "um_bass")
    a.emit("TAX")
    a.emit("LDA", "imm", 0x03); a.emit("STA", "zp", ZP_MUS_HENV)  # ultra-soft background shimmer
    a.emit("LDA", "imm", 0x73); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4005)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4007)

    # --- 2. WARM TRIANGLE BASS ---
    a.label("um_bass")
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_bas_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_bas_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO)
    a.emit("BEQ", "rel", "um_adv")
    a.emit("TAX")
    a.emit("LDA", "imm", 0xA8); a.emit("STA", "abs", 0x4008)  # warm rounded bass decay
    a.emit("LDA", "abx", "tri_lo"); a.emit("STA", "abs", 0x400A)
    a.emit("LDA", "abx", "tri_hi"); a.emit("STA", "abs", 0x400B)

    # Advance step (0..127); when song completes full 128 steps, rotate to next chill track!
    a.label("um_adv")
    a.emit("INC", "zp", ZP_MUS_STEP)
    a.emit("LDA", "zp", ZP_MUS_STEP)
    a.emit("CMP", "imm", 128)
    a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("INC", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_TRK)
    a.emit("CMP", "imm", 3)
    a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("um_done")
    a.emit("RTS")

    # ==================== READ-ONLY DATA TABLES ====================
    # Flipper sprite joint positions (6 tight joints per flipper -> balanced 14px center drain hole!)
    a.label("lflip_x")
    a.bytes([56, 63, 70, 77, 84, 91])
    a.label("rflip_x")
    a.bytes([152, 145, 138, 131, 124, 117])
    a.label("lflip_y_dn")
    a.bytes([192, 194, 196, 198, 200, 202])
    a.label("lflip_y_up")
    a.bytes([192, 190, 188, 186, 184, 182])

    # Bumper collision & squishy-pitch tables (3 stages x 6 entries = 18 bytes each)
    flat_bmps = [b for stg in STAGE_BUMPERS for b in stg]
    a.label("bmp_x");   a.bytes([b[0] for b in flat_bmps])
    a.label("bmp_y");   a.bytes([b[1] for b in flat_bmps])
    a.label("bmp_r");   a.bytes([b[2] for b in flat_bmps])
    a.label("bmp_pts"); a.bytes([b[3] for b in flat_bmps])
    a.label("bmp_phi"); a.bytes([b[4] for b in flat_bmps])
    a.label("bmp_plo"); a.bytes([b[5] for b in flat_bmps])

    # 3 Dramatic Stage Palettes (96 bytes)
    a.label("stage_palettes")
    a.bytes(STAGE_PALETTES)

    # Music note timer tables
    a.label("pulse_lo"); a.bytes(PULSE_LO_TBL)
    a.label("pulse_hi"); a.bytes(PULSE_HI_TBL)
    a.label("tri_lo");   a.bytes(TRI_LO_TBL)
    a.label("tri_hi");   a.bytes(TRI_HI_TBL)

    a.label("trk_inc_lo"); a.bytes([t["inc"] & 0xFF for t in TRACK_SPECS])
    a.label("trk_inc_hi"); a.bytes([(t["inc"] >> 8) & 0xFF for t in TRACK_SPECS])

    # Pointer tables for 3 Nametables + 3 Songs
    a.label("nt_ptr_lo")
    for lbl in ("nt_stage_0", "nt_stage_1", "nt_stage_2"):
        a.byte_lo(lbl)
    a.label("nt_ptr_hi")
    for lbl in ("nt_stage_0", "nt_stage_1", "nt_stage_2"):
        a.byte_hi(lbl)

    a.label("trk_mel_lo")
    for i in range(3):
        a.byte_lo(f"trk_mel_{i}")
    a.label("trk_mel_hi")
    for i in range(3):
        a.byte_hi(f"trk_mel_{i}")

    a.label("trk_bas_lo")
    for i in range(3):
        a.byte_lo(f"trk_bas_{i}")
    a.label("trk_bas_hi")
    for i in range(3):
        a.byte_hi(f"trk_bas_{i}")

    # 3 Full 128-step Songs (melody + bass)
    for i, tr in enumerate(TRACK_SPECS):
        assert len(tr["mel"]) == 128 and len(tr["bass"]) == 128
        a.label(f"trk_mel_{i}")
        a.bytes([encode_mel_note(m) for m in tr["mel"]])
        a.label(f"trk_bas_{i}")
        a.bytes([encode_mel_note(m) for m in tr["bass"]])

    # 3 Full 1024-byte Stage Nametables + Attribute Tables (A -> C -> D)
    a.label("nt_stage_0"); a.bytes(build_table_nametable(0))
    a.label("nt_stage_1"); a.bytes(build_table_nametable(1))
    a.label("nt_stage_2"); a.bytes(build_table_nametable(2))

    return a.assemble(size=0x8000)


def main():
    prg, used = build_prg_rom()
    chr_rom = build_chr_rom()
    assert len(prg) == 32768
    assert len(chr_rom) == 8192

    # iNES 1.0 header: 2x16KB PRG (32KB NROM-256), 1x8KB CHR, horizontal mirroring, Mapper 0
    header = b"NES\x1a" + bytes([2, 1, 0x00, 0x00]) + bytes(8)
    rom = header + prg + chr_rom
    assert len(rom) == 40976

    out_path = os.path.join(os.path.dirname(__file__), "..", "web", "roms", "jamtendo-pinball.nes")
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(rom)
    print(f"Built {out_path} ({len(rom)} bytes, Mapper 0 NROM-256, PRG used={used}/32762 bytes)")
    print("  Stages: A (Ocean Blue) -> C (Twilight Plum) -> D (Tropical Jade) -> loop every 500 pts")
    print("  Music:  3 x 128-step Chill Underwater tracks (+3.0% tempo), rotating automatically")
    print("  SFX:    Soft squishy fruit drop + jelly rebound + muffled wet puff")
    print("  Physics: 120Hz (2x sub-stepped) + 1-way launch gate + swept flippers")


if __name__ == "__main__":
    main()
