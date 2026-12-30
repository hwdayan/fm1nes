#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES homebrew cartridge:
  "Jamtendo: Yellow Submarine" (web/roms/jamtendo-sub.nes)
Format: iNES 1.0, Mapper 0 (NROM-128: 16 KiB PRG-ROM + 8 KiB CHR-ROM = 24,592 bytes)
Compatible with jsnes (desktop & mobile browsers) AND M-VAVE FM-1 (PeakRacing/nes).
"""

import os
import struct

# ==============================================================================
# 1. MINIMAL TWO-PASS 6502 ASSEMBLER (ZERO EXTERNAL DEPENDENCIES)
# ==============================================================================
OPCODES = {
    # Immediate
    ("LDA", "imm"): 0xA9, ("LDX", "imm"): 0xA2, ("LDY", "imm"): 0xA0,
    ("ADC", "imm"): 0x69, ("SBC", "imm"): 0xE9, ("AND", "imm"): 0x29,
    ("ORA", "imm"): 0x09, ("EOR", "imm"): 0x49, ("CMP", "imm"): 0xC9,
    ("CPX", "imm"): 0xE0, ("CPY", "imm"): 0xC0,
    # Zero Page
    ("LDA", "zp"):  0xA5, ("LDX", "zp"):  0xA6, ("LDY", "zp"):  0xA4,
    ("STA", "zp"):  0x85, ("STX", "zp"):  0x86, ("STY", "zp"):  0x84,
    ("ADC", "zp"):  0x65, ("SBC", "zp"):  0xE5, ("AND", "zp"):  0x25,
    ("ORA", "zp"):  0x05, ("EOR", "zp"):  0x45, ("CMP", "zp"):  0xC5,
    ("CPX", "zp"):  0xE4, ("CPY", "zp"):  0xC4, ("INC", "zp"):  0xE6,
    ("DEC", "zp"):  0xC6, ("ASL", "zp"):  0x06, ("LSR", "zp"):  0x46,
    ("ROL", "zp"):  0x26, ("ROR", "zp"):  0x66, ("BIT", "zp"):  0x24,
    # Zero Page, X / Y
    ("LDA", "zpx"): 0xB5, ("LDY", "zpx"): 0xB4, ("STA", "zpx"): 0x95,
    ("STY", "zpx"): 0x94, ("ADC", "zpx"): 0x75, ("SBC", "zpx"): 0xF5,
    ("CMP", "zpx"): 0xD5, ("INC", "zpx"): 0xF6, ("DEC", "zpx"): 0xD6,
    ("LDX", "zpy"): 0xB6, ("STX", "zpy"): 0x96,
    # Absolute
    ("LDA", "abs"): 0xAD, ("LDX", "abs"): 0xAE, ("LDY", "abs"): 0xAC,
    ("STA", "abs"): 0x8D, ("STX", "abs"): 0x8E, ("STY", "abs"): 0x8C,
    ("ADC", "abs"): 0x6D, ("SBC", "abs"): 0xED, ("AND", "abs"): 0x2D,
    ("ORA", "abs"): 0x0D, ("EOR", "abs"): 0x4D, ("CMP", "abs"): 0xCD,
    ("INC", "abs"): 0xEE, ("DEC", "abs"): 0xCE, ("BIT", "abs"): 0x2C,
    ("JMP", "abs"): 0x4C, ("JSR", "abs"): 0x20,
    # Absolute, X / Y
    ("LDA", "abx"): 0xBD, ("LDY", "abx"): 0xBC, ("STA", "abx"): 0x9D,
    ("ADC", "abx"): 0x7D, ("SBC", "abx"): 0xFD, ("CMP", "abx"): 0xDD,
    ("LDA", "aby"): 0xB9, ("LDX", "aby"): 0xBE, ("STA", "aby"): 0x99,
    ("ADC", "aby"): 0x79, ("SBC", "aby"): 0xF9, ("CMP", "aby"): 0xD9,
    # Indirect, Y
    ("LDA", "iny"): 0xB1, ("STA", "iny"): 0x91,
    # Implied / Accumulator
    ("CLC", "imp"): 0x18, ("SEC", "imp"): 0x38, ("CLI", "imp"): 0x58,
    ("SEI", "imp"): 0x78, ("CLD", "imp"): 0xD8, ("SED", "imp"): 0xF8,
    ("TAX", "imp"): 0xAA, ("TXA", "imp"): 0x8A, ("TAY", "imp"): 0xA8,
    ("TYA", "imp"): 0x98, ("TXS", "imp"): 0x9A, ("TSX", "imp"): 0xBA,
    ("INX", "imp"): 0xE8, ("DEX", "imp"): 0xCA, ("INY", "imp"): 0xC8,
    ("DEY", "imp"): 0x88, ("PHA", "imp"): 0x48, ("PLA", "imp"): 0x68,
    ("RTS", "imp"): 0x60, ("RTI", "imp"): 0x40, ("NOP", "imp"): 0xEA,
    ("ASL", "imp"): 0x0A, ("LSR", "imp"): 0x4A, ("ROL", "imp"): 0x2A,
    ("ROR", "imp"): 0x6A,
    # Relative branches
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

    def db(self, *vals):
        for v in vals:
            self.ops.append(("DB", v))

    def bytes(self, data):
        self.ops.append(("BYTES", bytes(data)))

    def assemble(self, size=0x4000):
        # Pass 1: compute label addresses
        pc = self.origin
        for item in self.ops:
            kind = item[0]
            if kind == "LABEL":
                if item[1] in self.labels:
                    raise ValueError(f"Duplicate label {item[1]}")
                self.labels[item[1]] = pc
            elif kind == "DB":
                pc += 1
            elif kind == "BYTES":
                pc += len(item[1])
            elif kind == "OP":
                _, mnem, mode, _ = item
                if (mnem, mode) not in OPCODES:
                    raise ValueError(f"Unsupported op {(mnem, mode)}")
                pc += 1 + (0 if mode == "imp" else (1 if mode in ("imm", "zp", "zpx", "zpy", "iny", "rel") else 2))

        # Pass 2: emit machine code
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
            elif kind == "DB":
                out.append(eval_arg(item[1]) & 0xFF)
                pc += 1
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
                    target = eval_arg(arg)
                    diff = target - (pc + 1)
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
        # Vectors at $FFFA-$FFFF: NMI, RESET, IRQ
        out.extend(struct.pack("<HHH", self.labels["nmi"], self.labels["reset"], self.labels["irq"]))
        return bytes(out)


# ==============================================================================
# 2. 8x8 NES CHR-ROM TILE BUILDER (2-BITPLANE PATTERN TABLES)
# ==============================================================================
def encode_tile(rows):
    """Convert 8 strings of length 8 using '0','1','2','3' (or '.'=0) into 16-byte NES tile."""
    assert len(rows) == 8
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y, row in enumerate(rows):
        assert len(row) == 8
        b0 = 0
        b1 = 0
        for x, ch in enumerate(row):
            v = 0 if ch == "." else int(ch)
            b0 = (b0 << 1) | (v & 1)
            b1 = (b1 << 1) | ((v >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0 + p1)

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
    ":": ["00000","00100","00000","00000","00100","00000","00000"],
}

def make_font_tile(ch):
    g = FONT_5X7.get(ch, FONT_5X7[" "])
    # Color 2 = crisp ivory white, Color 3 = dark drop shadow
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
    # 0x00: empty water
    # 0x01: subtle water caustic shimmer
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
    # 0x02: classic terracotta brick block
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
    # 0x03: golden '?' question block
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
    # 0x04: swaying kelp stem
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
    # 0x05: sky vine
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
    # 0x06..0x09: Emerald Warp Pipe (TL, TR, BL, BR)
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
    # 0x0A..0x0F: Giant Underwater Pineapple House tiles!
    # 0x0A: Pineapple Leaf Left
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
    # 0x0B: Pineapple Leaf Right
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
    # 0x0C: Pineapple Body Left (diamond grid + porthole rim)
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
    # 0x0D: Pineapple Body Right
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
    # 0x0E: Pineapple Base Left (with cute door!)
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
    # 0x0F: Pineapple Base Right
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
    # 0x10: Heart icon (HUD)
    bg[0x10] = encode_tile([
        "........",
        ".33..33.",
        "31233113",
        "31111113",
        ".311113.",
        "..3113..",
        "...33...",
        "........",
    ])
    # 0x11: Mossy seabed top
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

    # ASCII Font mapped at exact ASCII codes 0x20..0x5F!
    for ch in FONT_5X7:
        bg[ord(ch)] = make_font_tile(ch)

    # --- SPRITE TILES (Pattern Table 1) ---
    # Hero Yellow Submarine (2x2 = 16x16): tiles 0x00, 0x01, 0x02, 0x03 (frame A) & 0x04 (propeller frame B)
    # Color 1 = honey yellow, Color 2 = burnt terracotta, Color 3 = crisp ink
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
    # Alternate tail top/bottom for spinning propeller animation!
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

    # Chubby Winged Red-Orange Fish (2x2 = 16x16, swims left!): tiles 0x10..0x13
    # Color 1 = burnt terracotta orange, Color 2 = crisp white wing/eye, Color 3 = ink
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

    # Spinning Golden Coin (2 frames): tiles 0x20, 0x21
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

    # Shiny Bubble Torpedo (shot by player): tile 0x22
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

    # Ambient tiny pixel bubble: tile 0x23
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

    return b"".join(bg) + b"".join(sp)


# ==============================================================================
# 3. 4-CHANNEL NES APU MUSIC DATA (NTSC TIMER PERIODS)
# ==============================================================================
# NES NTSC Pulse timer = round(1789773 / (16 * freq)) - 1
# NES NTSC Triangle timer = round(1789773 / (32 * freq)) - 1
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

# 32-step original cheerful Underwater Submarine Adventure theme (C Major!)
# MIDI notes: C5=72, D5=74, E5=76, F5=77, G5=79, A5=81, B5=83, C6=84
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
# Triangle plays 1 octave lower natively on NES, so pass C4..C5 MIDI values for C3..C4 bass!
BASS_MIDI = [
    60, 0,  67, 0,  65, 0,  67, 0,
    60, 0,  64, 0,  67, 62, 67, 0,
    60, 0,  67, 0,  65, 0,  62, 0,
    67, 0,  62, 0,  60, 67, 60, 0,
]
# Noise groove: 0=rest, 1=hi-hat, 2=snare
NOISE_PAT = [
    1, 0, 2, 0, 1, 1, 2, 0,
    1, 0, 2, 0, 1, 0, 2, 1,
    1, 0, 2, 0, 1, 1, 2, 0,
    1, 0, 2, 0, 2, 1, 2, 0,
]


# ==============================================================================
# 4. BUILD THE 6502 GAME PROGRAM
# ==============================================================================
def build_prg_rom():
    a = Asm6502(0xC000)

    # Zero-Page Variables ($00..$3F)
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
    ZP_SC0       = 0x0E  # thousands
    ZP_SC1       = 0x0F  # hundreds
    ZP_SC2       = 0x10  # tens
    ZP_SC3       = 0x11  # ones
    ZP_HUD_DIRTY = 0x12
    ZP_MUS_TICK  = 0x13
    ZP_MUS_STEP  = 0x14
    ZP_SFX_COIN  = 0x15
    ZP_SFX_HURT  = 0x16
    ZP_TMP0      = 0x17
    ZP_TMP1      = 0x18
    ZP_PTR_LO    = 0x19
    ZP_PTR_HI    = 0x1A

    # 3 Fish enemies: X ($20..$22), Y ($23..$25), Speed ($26..$28)
    ZP_FISH_X    = 0x20
    ZP_FISH_Y    = 0x23
    ZP_FISH_SPD  = 0x26
    # 2 Coins: X ($29..$2A), Y ($2B..$2C)
    ZP_COIN_X    = 0x29
    ZP_COIN_Y    = 0x2B
    # 4 Fixed Ambient Bubbles: X ($2D..$30), Y ($31..$34)
    ZP_BUB_X     = 0x2D
    ZP_BUB_Y     = 0x31

    OAM_BUF      = 0x0200

    # ---- RESET ----
    a.label("reset")
    a.emit("SEI")
    a.emit("CLD")
    a.emit("LDX", "imm", 0x40); a.emit("STX", "abs", 0x4017)  # Disable APU frame IRQ
    a.emit("LDX", "imm", 0xFF); a.emit("TXS")
    a.emit("INX")                                             # X = 0
    a.emit("STX", "abs", 0x2000)                              # PPUCTRL = 0
    a.emit("STX", "abs", 0x2001)                              # PPUMASK = 0
    a.emit("STX", "abs", 0x4010)                              # Disable DMC IRQs

    # Wait 2 vblanks
    a.label("vbl1")
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl1")

    # Clear RAM ($0000-$07FF) & hide OAM sprites ($0200 = $FE)
    a.emit("LDX", "imm", 0x00)
    a.label("clr_ram")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abx", 0x0000)
    a.emit("STA", "abx", 0x0100)
    a.emit("STA", "abx", 0x0300)
    a.emit("STA", "abx", 0x0400)
    a.emit("STA", "abx", 0x0500)
    a.emit("STA", "abx", 0x0600)
    a.emit("STA", "abx", 0x0700)
    a.emit("LDA", "imm", 0xFE)
    a.emit("STA", "abx", OAM_BUF)
    a.emit("INX")
    a.emit("BNE", "rel", "clr_ram")

    a.label("vbl2")
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl2")

    # Load Palettes ($3F00-$3F1F)
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0x00)
    a.label("pal_loop")
    a.emit("LDA", "abx", "palette_data")
    a.emit("STA", "abs", 0x2007)
    a.emit("INX")
    a.emit("CPX", "imm", 32)
    a.emit("BNE", "rel", "pal_loop")

    # Copy full 1024-byte Nametable + Attribute Table ($2000-$23FF)
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", "<nametable_data"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nametable_data"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDX", "imm", 0x04)
    a.emit("LDY", "imm", 0x00)
    a.label("nt_loop")
    a.emit("LDA", "iny", ZP_PTR_LO)
    a.emit("STA", "abs", 0x2007)
    a.emit("INY")
    a.emit("BNE", "rel", "nt_loop")
    a.emit("INC", "zp", ZP_PTR_HI)
    a.emit("DEX")
    a.emit("BNE", "rel", "nt_loop")

    # Initialize APU channels (Pulse1 + Pulse2 + Triangle + Noise)
    a.emit("LDA", "imm", 0x0F); a.emit("STA", "abs", 0x4015)

    # Seed RNG & Initial Game Entities
    a.emit("LDA", "imm", 0xA7); a.emit("STA", "zp", ZP_RNG)
    a.emit("JSR", "abs", "init_entities")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_STATE)  # Start on Title ready screen

    # Reset scroll & enable NMI + BG + Sprites (sprites on Pattern Table 1 = $1000)
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2005)
    a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)  # NMI on, Sprite PT1
    a.emit("LDA", "imm", 0x1E); a.emit("STA", "abs", 0x2001)  # Show BG + Sprites

    # ---- MAIN GAME LOOP ----
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_FLAG)
    a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_NMI_FLAG)

    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_bubbles")

    # Dispatch by game state
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("BEQ", "rel", "state_title")
    a.emit("CMP", "imm", 0x01)
    a.emit("BEQ", "rel", "state_play")
    a.emit("JMP", "abs", "state_gameover")

    # -- STATE 0: TITLE / READY --
    a.label("state_title")
    # Gently bob the submarine on title screen
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x07)
    a.emit("BNE", "rel", "title_check_start")
    a.emit("LDA", "zp", ZP_FRAME)
    a.emit("AND", "imm", 0x10)
    a.emit("BEQ", "rel", "title_bob_up")
    a.emit("INC", "zp", ZP_SUB_Y)
    a.emit("JMP", "abs", "title_check_start")
    a.label("title_bob_up")
    a.emit("DEC", "zp", ZP_SUB_Y)
    a.label("title_check_start")
    # Press START ($10) or A ($80) to begin!
    a.emit("LDA", "zp", ZP_PAD_NEW)
    a.emit("AND", "imm", 0x90)
    a.emit("BEQ", "rel", "title_draw")
    a.emit("JSR", "abs", "start_new_game")
    a.label("title_draw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 2: GAME OVER --
    a.label("state_gameover")
    a.emit("LDA", "zp", ZP_PAD_NEW)
    a.emit("AND", "imm", 0x90)
    a.emit("BEQ", "rel", "go_draw")
    a.emit("JSR", "abs", "start_new_game")
    a.label("go_draw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 1: PLAYING! --
    a.label("state_play")
    # Decrement invulnerability timer
    a.emit("LDA", "zp", ZP_INVULN)
    a.emit("BEQ", "rel", "move_sub")
    a.emit("DEC", "zp", ZP_INVULN)

    # Submarine movement (D-Pad, speed 2 px/frame, or 3 with B held!)
    a.label("move_sub")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40)  # B = boost
    a.emit("BEQ", "rel", "chk_up")
    a.emit("INC", "zp", ZP_TMP0)

    a.label("chk_up")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x08)  # UP
    a.emit("BEQ", "rel", "chk_down")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 36); a.emit("BCS", "rel", "store_up")
    a.emit("LDA", "imm", 36)
    a.label("store_up"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("chk_down")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x04)  # DOWN
    a.emit("BEQ", "rel", "chk_left")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 184); a.emit("BCC", "rel", "store_dn")
    a.emit("LDA", "imm", 184)
    a.label("store_dn"); a.emit("STA", "zp", ZP_SUB_Y)

    a.label("chk_left")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x02)  # LEFT
    a.emit("BEQ", "rel", "chk_right")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 12); a.emit("BCS", "rel", "store_lt")
    a.emit("LDA", "imm", 12)
    a.label("store_lt"); a.emit("STA", "zp", ZP_SUB_X)

    a.label("chk_right")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x01)  # RIGHT
    a.emit("BEQ", "rel", "chk_shoot")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 224); a.emit("BCC", "rel", "store_rt")
    a.emit("LDA", "imm", 224)
    a.label("store_rt"); a.emit("STA", "zp", ZP_SUB_X)

    # Press A ($80) to fire Bubble Torpedo!
    a.label("chk_shoot")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x80)
    a.emit("BEQ", "rel", "upd_bullet")
    a.emit("LDA", "zp", ZP_BUL_ACT)
    a.emit("BNE", "rel", "upd_bullet")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 14); a.emit("STA", "zp", ZP_BUL_X)
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 4);  a.emit("STA", "zp", ZP_BUL_Y)
    # Bubble shoot SFX on Noise channel
    a.emit("LDA", "imm", 0x16); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)

    # Update Bullet
    a.label("upd_bullet")
    a.emit("LDA", "zp", ZP_BUL_ACT)
    a.emit("BEQ", "rel", "upd_fish")
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("CLC"); a.emit("ADC", "imm", 5)
    a.emit("BCS", "rel", "kill_bul")
    a.emit("CMP", "imm", 246)
    a.emit("BCS", "rel", "kill_bul")
    a.emit("STA", "zp", ZP_BUL_X)
    a.emit("JMP", "abs", "upd_fish")
    a.label("kill_bul")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_BUL_ACT)

    # Update 3 Winged Fish Enemies + Bullet Hit + Sub Collision
    a.label("upd_fish")
    a.emit("LDX", "imm", 0x00)
    a.label("fish_loop")
    a.emit("LDA", "zpx", ZP_FISH_X)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_SPD)
    a.emit("BCS", "rel", "fish_ok_x")
    # Respawn fish on right edge with fresh random Y
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_FISH_Y)
    a.emit("LDA", "imm", 244)
    a.label("fish_ok_x")
    a.emit("STA", "zpx", ZP_FISH_X)

    # Check Bullet vs Fish[X]
    a.emit("LDA", "zp", ZP_BUL_ACT)
    a.emit("BEQ", "rel", "fish_chk_sub")
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_X)
    a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("CMP", "imm", 22)
    a.emit("BCS", "rel", "fish_chk_sub")
    a.emit("LDA", "zp", ZP_BUL_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("CMP", "imm", 20)
    a.emit("BCS", "rel", "fish_chk_sub")
    # HIT FISH! Destroy bullet, respawn fish, +50 score, coin/pop SFX!
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_FISH_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_FISH_Y)
    a.emit("LDA", "imm", 0x05); a.emit("JSR", "abs", "add_tens")  # +50 points
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "zp", ZP_SFX_COIN)
    a.emit("JMP", "abs", "fish_next")

    # Check Sub vs Fish[X]
    a.label("fish_chk_sub")
    a.emit("LDA", "zp", ZP_INVULN)
    a.emit("BNE", "rel", "fish_next")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_X)
    a.emit("CLC"); a.emit("ADC", "imm", 12)
    a.emit("CMP", "imm", 24)
    a.emit("BCS", "rel", "fish_next")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_FISH_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 10)
    a.emit("CMP", "imm", 20)
    a.emit("BCS", "rel", "fish_next")
    # PLAYER HIT!
    a.emit("LDA", "imm", 70); a.emit("STA", "zp", ZP_INVULN)
    a.emit("LDA", "imm", 14); a.emit("STA", "zp", ZP_SFX_HURT)
    a.emit("DEC", "zp", ZP_HP)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("LDA", "zp", ZP_HP)
    a.emit("BNE", "rel", "fish_next")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_STATE)  # GAME OVER!

    a.label("fish_next")
    a.emit("INX")
    a.emit("CPX", "imm", 0x03)
    a.emit("BEQ", "rel", "fish_done")
    a.emit("JMP", "abs", "fish_loop")
    a.label("fish_done")

    # Update 2 Spinning Golden Coins + Pickup!
    a.emit("LDX", "imm", 0x00)
    a.label("coin_loop")
    a.emit("LDA", "zpx", ZP_COIN_X)
    a.emit("SEC"); a.emit("SBC", "imm", 0x01)
    a.emit("BCS", "rel", "coin_ok_x")
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.emit("LDA", "imm", 246)
    a.label("coin_ok_x")
    a.emit("STA", "zpx", ZP_COIN_X)

    # Check Sub vs Coin[X]
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_X)
    a.emit("CLC"); a.emit("ADC", "imm", 6)
    a.emit("CMP", "imm", 20)
    a.emit("BCS", "rel", "coin_next")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_Y)
    a.emit("CLC"); a.emit("ADC", "imm", 6)
    a.emit("CMP", "imm", 20)
    a.emit("BCS", "rel", "coin_next")
    # COLLECT COIN (+10 points + Coin SFX!)
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x7F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.emit("LDA", "imm", 0x01); a.emit("JSR", "abs", "add_tens")
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "zp", ZP_SFX_COIN)

    a.label("coin_next")
    a.emit("INX")
    a.emit("CPX", "imm", 0x02)
    a.emit("BNE", "rel", "coin_loop")

    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # ---- SUBROUTINE: init_entities ----
    a.label("init_entities")
    a.emit("LDA", "imm", 52);  a.emit("STA", "zp", ZP_SUB_X)
    a.emit("LDA", "imm", 104); a.emit("STA", "zp", ZP_SUB_Y)
    a.emit("LDA", "imm", 3);   a.emit("STA", "zp", ZP_HP)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zp", ZP_INVULN)
    a.emit("STA", "zp", ZP_BUL_ACT)
    a.emit("STA", "zp", ZP_SC0); a.emit("STA", "zp", ZP_SC1)
    a.emit("STA", "zp", ZP_SC2); a.emit("STA", "zp", ZP_SC3)
    # 3 Fish
    a.emit("LDA", "imm", 200); a.emit("STA", "zp", ZP_FISH_X + 0)
    a.emit("LDA", "imm", 240); a.emit("STA", "zp", ZP_FISH_X + 1)
    a.emit("LDA", "imm", 150); a.emit("STA", "zp", ZP_FISH_X + 2)
    a.emit("LDA", "imm", 66);  a.emit("STA", "zp", ZP_FISH_Y + 0)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_FISH_Y + 1)
    a.emit("LDA", "imm", 162); a.emit("STA", "zp", ZP_FISH_Y + 2)
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_FISH_SPD + 0)
    a.emit("LDA", "imm", 2);   a.emit("STA", "zp", ZP_FISH_SPD + 1)
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_FISH_SPD + 2)
    # 2 Coins
    a.emit("LDA", "imm", 160); a.emit("STA", "zp", ZP_COIN_X + 0)
    a.emit("LDA", "imm", 230); a.emit("STA", "zp", ZP_COIN_X + 1)
    a.emit("LDA", "imm", 84);  a.emit("STA", "zp", ZP_COIN_Y + 0)
    a.emit("LDA", "imm", 142); a.emit("STA", "zp", ZP_COIN_Y + 1)
    # 4 Fixed Ambient Bubbles (never grows!)
    a.emit("LDA", "imm", 44);  a.emit("STA", "zp", ZP_BUB_X + 0)
    a.emit("LDA", "imm", 96);  a.emit("STA", "zp", ZP_BUB_X + 1)
    a.emit("LDA", "imm", 172); a.emit("STA", "zp", ZP_BUB_X + 2)
    a.emit("LDA", "imm", 218); a.emit("STA", "zp", ZP_BUB_X + 3)
    a.emit("LDA", "imm", 180); a.emit("STA", "zp", ZP_BUB_Y + 0)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_BUB_Y + 1)
    a.emit("LDA", "imm", 156); a.emit("STA", "zp", ZP_BUB_Y + 2)
    a.emit("LDA", "imm", 88);  a.emit("STA", "zp", ZP_BUB_Y + 3)
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("RTS")

    # ---- SUBROUTINE: start_new_game ----
    a.label("start_new_game")
    a.emit("JSR", "abs", "init_entities")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_STATE)
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "zp", ZP_SFX_COIN)
    a.emit("RTS")

    # ---- SUBROUTINE: add_tens (A = tens to add, 1=+10, 5=+50) ----
    a.label("add_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("add_tens_carry")
    a.emit("CMP", "imm", 10)
    a.emit("BCC", "rel", "add_tens_done")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("LDY", "zp", ZP_SC1); a.emit("CPY", "imm", 10)
    a.emit("BCC", "rel", "add_tens_carry")
    a.emit("LDY", "imm", 0); a.emit("STY", "zp", ZP_SC1)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("LDY", "zp", ZP_SC0); a.emit("CPY", "imm", 10)
    a.emit("BCC", "rel", "add_tens_carry")
    a.emit("LDY", "imm", 9); a.emit("STY", "zp", ZP_SC0)
    a.emit("JMP", "abs", "add_tens_carry")
    a.label("add_tens_done")
    a.emit("STA", "zp", ZP_SC2)
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("RTS")

    # ---- SUBROUTINE: next_rng (8-bit Galois LFSR) ----
    a.label("next_rng")
    a.emit("LDA", "zp", ZP_RNG)
    a.emit("LSR")
    a.emit("BCC", "rel", "rng_no_xor")
    a.emit("EOR", "imm", 0xB8)
    a.label("rng_no_xor")
    a.emit("STA", "zp", ZP_RNG)
    a.emit("RTS")

    # ---- SUBROUTINE: read_pad (Standard NES Controller 1 at $4016) ----
    # Bit order: 7=A, 6=B, 5=Sel, 4=Start, 3=Up, 2=Down, 1=Left, 0=Right
    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 0x08)
    a.label("pad_loop")
    a.emit("LDA", "abs", 0x4016)
    a.emit("LSR")
    a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX")
    a.emit("BNE", "rel", "pad_loop")
    a.emit("LDA", "zp", ZP_PAD_PREV)
    a.emit("EOR", "imm", 0xFF)
    a.emit("AND", "zp", ZP_PAD)
    a.emit("STA", "zp", ZP_PAD_NEW)
    a.emit("RTS")

    # ---- SUBROUTINE: update_bubbles (Fixed 4 rising bubbles) ----
    a.label("update_bubbles")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01)
    a.emit("BNE", "rel", "bub_done")
    a.emit("LDX", "imm", 0x00)
    a.label("bub_loop")
    a.emit("DEC", "zpx", ZP_BUB_Y)
    a.emit("LDA", "zpx", ZP_BUB_Y)
    a.emit("CMP", "imm", 34)
    a.emit("BCS", "rel", "bub_next")
    a.emit("LDA", "imm", 196); a.emit("STA", "zpx", ZP_BUB_Y)
    a.label("bub_next")
    a.emit("INX")
    a.emit("CPX", "imm", 0x04)
    a.emit("BNE", "rel", "bub_loop")
    a.label("bub_done")
    a.emit("RTS")

    # ---- SUBROUTINE: update_music (4-Channel NES APU Sequencer + SFX!) ----
    a.label("update_music")
    # Handle Coin/Hit SFX on Pulse 2
    a.emit("LDA", "zp", ZP_SFX_COIN)
    a.emit("BEQ", "rel", "chk_hurt_sfx")
    a.emit("DEC", "zp", ZP_SFX_COIN)
    a.emit("CMP", "imm", 10)
    a.emit("BCS", "rel", "sfx_c1")
    # Second high ding tone (E6)
    a.emit("LDA", "imm", 0x89); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x54); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mus_clock")
    a.label("sfx_c1")
    # First ding tone (B5)
    a.emit("LDA", "imm", 0x8A); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x70); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mus_clock")

    a.label("chk_hurt_sfx")
    a.emit("LDA", "zp", ZP_SFX_HURT)
    a.emit("BEQ", "rel", "mus_clock")
    a.emit("DEC", "zp", ZP_SFX_HURT)
    a.emit("LDA", "imm", 0x1A); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x10); a.emit("STA", "abs", 0x400F)

    a.label("mus_clock")
    a.emit("INC", "zp", ZP_MUS_TICK)
    a.emit("LDA", "zp", ZP_MUS_TICK)
    a.emit("CMP", "imm", 11)  # ~136 BPM 8th-note bounce!
    a.emit("BCS", "rel", "mus_step_go")
    a.emit("RTS")
    a.label("mus_step_go")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_MUS_TICK)
    a.emit("LDX", "zp", ZP_MUS_STEP)

    # 1) Pulse 1: Lead Melody
    a.emit("LDA", "abx", "mel_hi")
    a.emit("CMP", "imm", 0xFF)
    a.emit("BEQ", "rel", "p1_rest")
    a.emit("LDY", "imm", 0x86); a.emit("STY", "abs", 0x4000)  # 50% duty, crisp decay
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4001)
    a.emit("LDA", "abx", "mel_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "mel_hi"); a.emit("STA", "abs", 0x4003)
    a.emit("JMP", "abs", "do_p2")
    a.label("p1_rest")
    a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4000)

    # 2) Pulse 2: Harmony (skip if coin SFX active)
    a.label("do_p2")
    a.emit("LDA", "zp", ZP_SFX_COIN)
    a.emit("BNE", "rel", "do_tri")
    a.emit("LDA", "abx", "harm_hi")
    a.emit("CMP", "imm", 0xFF)
    a.emit("BEQ", "rel", "p2_rest")
    a.emit("LDY", "imm", 0x44); a.emit("STY", "abs", 0x4004)  # 25% duty soft harmony
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4005)
    a.emit("LDA", "abx", "harm_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "harm_hi"); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "do_tri")
    a.label("p2_rest")
    a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4004)

    # 3) Triangle: Walking Bassline
    a.label("do_tri")
    a.emit("LDA", "abx", "bass_hi")
    a.emit("CMP", "imm", 0xFF)
    a.emit("BEQ", "rel", "tri_rest")
    a.emit("LDA", "imm", 0x98); a.emit("STA", "abs", 0x4008)
    a.emit("LDA", "abx", "bass_lo"); a.emit("STA", "abs", 0x400A)
    a.emit("LDA", "abx", "bass_hi"); a.emit("STA", "abs", 0x400B)
    a.emit("JMP", "abs", "do_noise")
    a.label("tri_rest")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4008)

    # 4) Noise: Percussion Groove
    a.label("do_noise")
    a.emit("LDA", "abx", "noise_tbl")
    a.emit("BEQ", "rel", "mus_adv")
    a.emit("CMP", "imm", 0x02)
    a.emit("BEQ", "rel", "n_snare")
    # Hi-hat tick
    a.emit("LDA", "imm", 0x11); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)
    a.emit("JMP", "abs", "mus_adv")
    a.label("n_snare")
    a.emit("LDA", "imm", 0x14); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x07); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x10); a.emit("STA", "abs", 0x400F)

    a.label("mus_adv")
    a.emit("INX")
    a.emit("TXA"); a.emit("AND", "imm", 0x1F)
    a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("RTS")

    # ---- SUBROUTINE: draw_sprites (Populate $0200 OAM Buffer!) ----
    a.label("draw_sprites")
    # Slots 0..3: Hero Yellow Submarine (2x2 metasprite, blink during invuln)
    a.emit("LDA", "zp", ZP_INVULN); a.emit("AND", "imm", 0x04)
    a.emit("BEQ", "rel", "sub_vis")
    a.emit("LDA", "imm", 0xFE)
    a.emit("STA", "abs", OAM_BUF + 0); a.emit("STA", "abs", OAM_BUF + 4)
    a.emit("STA", "abs", OAM_BUF + 8); a.emit("STA", "abs", OAM_BUF + 12)
    a.emit("JMP", "abs", "draw_bullet")

    a.label("sub_vis")
    # Pick propeller frame (0x00/0x02 vs 0x04/0x05)
    a.emit("LDY", "imm", 0x00)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04)
    a.emit("BEQ", "rel", "sub_fr_ok")
    a.emit("LDY", "imm", 0x04)
    a.label("sub_fr_ok")
    # TL
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "abs", OAM_BUF + 0)
    a.emit("STY", "abs", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "abs", OAM_BUF + 3)
    # TR
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "abs", OAM_BUF + 4)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", OAM_BUF + 5)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 6)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 7)
    # BL
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 8)
    a.emit("TYA"); a.emit("BEQ", "rel", "sub_bl0")
    a.emit("LDA", "imm", 0x05); a.emit("JMP", "abs", "sub_bl_st")
    a.label("sub_bl0"); a.emit("LDA", "imm", 0x02)
    a.label("sub_bl_st"); a.emit("STA", "abs", OAM_BUF + 9)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 10)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "abs", OAM_BUF + 11)
    # BR
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 12)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "abs", OAM_BUF + 13)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 14)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "abs", OAM_BUF + 15)

    # Slot 4: Bubble Torpedo
    a.label("draw_bullet")
    a.emit("LDA", "zp", ZP_BUL_ACT)
    a.emit("BEQ", "rel", "bul_hide")
    a.emit("LDA", "zp", ZP_BUL_Y); a.emit("STA", "abs", OAM_BUF + 16)
    a.emit("LDA", "imm", 0x22);    a.emit("STA", "abs", OAM_BUF + 17)
    a.emit("LDA", "imm", 0x02);    a.emit("STA", "abs", OAM_BUF + 18)
    a.emit("LDA", "zp", ZP_BUL_X); a.emit("STA", "abs", OAM_BUF + 19)
    a.emit("JMP", "abs", "draw_fishes")
    a.label("bul_hide")
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "abs", OAM_BUF + 16)

    # Slots 5..16: 3 Winged Fish Enemies (each 2x2 = 4 sprites -> 16 bytes each, starting at OAM+20)
    a.label("draw_fishes")
    a.emit("LDX", "imm", 0x00)
    a.emit("LDY", "imm", 20)
    a.label("df_loop")
    # TL
    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x10);      a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("STA", "aby", OAM_BUF + 3)
    # TR
    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("STA", "aby", OAM_BUF + 4)
    a.emit("LDA", "imm", 0x11);      a.emit("STA", "aby", OAM_BUF + 5)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 6)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 7)
    # BL
    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 8)
    a.emit("LDA", "imm", 0x12);      a.emit("STA", "aby", OAM_BUF + 9)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 10)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("STA", "aby", OAM_BUF + 11)
    # BR
    a.emit("LDA", "zpx", ZP_FISH_Y); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 12)
    a.emit("LDA", "imm", 0x13);      a.emit("STA", "aby", OAM_BUF + 13)
    a.emit("LDA", "imm", 0x01);      a.emit("STA", "aby", OAM_BUF + 14)
    a.emit("LDA", "zpx", ZP_FISH_X); a.emit("CLC"); a.emit("ADC", "imm", 8); a.emit("STA", "aby", OAM_BUF + 15)

    a.emit("TYA"); a.emit("CLC"); a.emit("ADC", "imm", 16); a.emit("TAY")
    a.emit("INX")
    a.emit("CPX", "imm", 0x03)
    a.emit("BNE", "rel", "df_loop")

    # Slots 17..18: 2 Spinning Golden Coins (OAM + 68, OAM + 72)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08)
    a.emit("BEQ", "rel", "coin_f0")
    a.emit("LDA", "imm", 0x21); a.emit("JMP", "abs", "coin_st")
    a.label("coin_f0"); a.emit("LDA", "imm", 0x20)
    a.label("coin_st"); a.emit("STA", "zp", ZP_TMP1)

    a.emit("LDA", "zp", ZP_COIN_Y + 0); a.emit("STA", "abs", OAM_BUF + 68)
    a.emit("LDA", "zp", ZP_TMP1);       a.emit("STA", "abs", OAM_BUF + 69)
    a.emit("LDA", "imm", 0x02);         a.emit("STA", "abs", OAM_BUF + 70)
    a.emit("LDA", "zp", ZP_COIN_X + 0); a.emit("STA", "abs", OAM_BUF + 71)

    a.emit("LDA", "zp", ZP_COIN_Y + 1); a.emit("STA", "abs", OAM_BUF + 72)
    a.emit("LDA", "zp", ZP_TMP1);       a.emit("STA", "abs", OAM_BUF + 73)
    a.emit("LDA", "imm", 0x02);         a.emit("STA", "abs", OAM_BUF + 74)
    a.emit("LDA", "zp", ZP_COIN_X + 1); a.emit("STA", "abs", OAM_BUF + 75)

    # Slots 19..22: 4 Ambient Rising Bubbles (OAM + 76..91)
    a.emit("LDX", "imm", 0x00)
    a.emit("LDY", "imm", 76)
    a.label("db_loop")
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x23);     a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x22);     a.emit("STA", "aby", OAM_BUF + 2)  # behind BG for depth!
    a.emit("LDA", "zpx", ZP_BUB_X); a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 0x04)
    a.emit("BNE", "rel", "db_loop")
    a.emit("RTS")

    # ---- NMI HANDLER (OAM DMA + HUD Score/HP/Banner Refresh!) ----
    a.label("nmi")
    a.emit("PHA"); a.emit("TXA"); a.emit("PHA"); a.emit("TYA"); a.emit("PHA")
    # OAM DMA
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)

    # Refresh HUD row 2 ($2040 + 17..20 = Score, $2040 + 27..29 = HP hearts)
    a.emit("LDA", "zp", ZP_HUD_DIRTY)
    a.emit("BEQ", "rel", "nmi_banner")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x51); a.emit("STA", "abs", 0x2006)  # Row 2 Col 17
    a.emit("LDA", "zp", ZP_SC0); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC1); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC2); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC3); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    # HP hearts at Row 2 Col 26 ($205A)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x5A); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0x00)
    a.label("hp_loop")
    a.emit("CPX", "zp", ZP_HP)
    a.emit("BCS", "rel", "hp_empty")
    a.emit("LDA", "imm", 0x10); a.emit("JMP", "abs", "hp_wr")
    a.label("hp_empty"); a.emit("LDA", "imm", 0x00)
    a.label("hp_wr"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 0x03)
    a.emit("BNE", "rel", "hp_loop")

    # Center Status Banner (Row 12 Col 10 = $218A, 12 tiles: "PRESS START!" / " GAME OVER! " / blank)
    a.label("nmi_banner")
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x21); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x8A); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("CMP", "imm", 0x01)
    a.emit("BEQ", "rel", "ban_clear")
    a.emit("CMP", "imm", 0x02)
    a.emit("BEQ", "rel", "ban_go")
    # Title blink
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20)
    a.emit("BNE", "rel", "ban_clear")
    a.emit("LDX", "imm", 0x00)
    a.label("ban_t_lp")
    a.emit("LDA", "abx", "txt_start"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 12); a.emit("BNE", "rel", "ban_t_lp")
    a.emit("JMP", "abs", "nmi_end")

    a.label("ban_go")
    a.emit("LDX", "imm", 0x00)
    a.label("ban_g_lp")
    a.emit("LDA", "abx", "txt_gameover"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 12); a.emit("BNE", "rel", "ban_g_lp")
    a.emit("JMP", "abs", "nmi_end")

    a.label("ban_clear")
    a.emit("LDA", "imm", 0x00)
    a.emit("LDX", "imm", 12)
    a.label("ban_c_lp")
    a.emit("STA", "abs", 0x2007)
    a.emit("DEX"); a.emit("BNE", "rel", "ban_c_lp")

    a.label("nmi_end")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abs", 0x2005); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_NMI_FLAG)
    a.emit("PLA"); a.emit("TAY"); a.emit("PLA"); a.emit("TAX"); a.emit("PLA")
    a.emit("RTI")

    a.label("irq")
    a.emit("RTI")

    # ---- STATIC DATA TABLES ----
    a.label("palette_data")
    a.bytes([
        # BG Palettes (Ocean Blue = $11!)
        0x11, 0x21, 0x30, 0x0F,  # Pal 0: Water shimmer / white / ink
        0x11, 0x16, 0x27, 0x0F,  # Pal 1: Terracotta brick & Pineapple gold body
        0x11, 0x1A, 0x2A, 0x0F,  # Pal 2: Botanical cactus green (leaves, pipe, kelp, vine)
        0x11, 0x28, 0x30, 0x0F,  # Pal 3: Golden ?-block & crisp HUD font
        # Sprite Palettes
        0x11, 0x28, 0x16, 0x0F,  # Sp 0: Hero Yellow Submarine (yellow + terracotta + ink)
        0x11, 0x16, 0x30, 0x0F,  # Sp 1: Winged Red-Orange Reef Fish (terracotta + white + ink)
        0x11, 0x28, 0x30, 0x0F,  # Sp 2: Spinning Gold Coin & Bubble Torpedo
        0x11, 0x25, 0x30, 0x0F,  # Sp 3: Coral Jellyfish
    ])

    a.label("txt_start");    a.bytes(b"PRESS START!")
    a.label("txt_gameover"); a.bytes(b" GAME OVER! ")

    # Music period tables
    mel_p = [pulse_period(m) for m in MELODY_MIDI]
    harm_p = [pulse_period(m) for m in HARM_MIDI]
    bass_p = [tri_period(m) for m in BASS_MIDI]
    a.label("mel_lo");  a.bytes([p & 0xFF for p in mel_p])
    a.label("mel_hi");  a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in mel_p])
    a.label("harm_lo"); a.bytes([p & 0xFF for p in harm_p])
    a.label("harm_hi"); a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in harm_p])
    a.label("bass_lo"); a.bytes([p & 0xFF for p in bass_p])
    a.label("bass_hi"); a.bytes([0xFF if p == 0 else ((p >> 8) & 0x07) | 0x08 for p in bass_p])
    a.label("noise_tbl"); a.bytes(NOISE_PAT)

    # Full 32x30 Underwater Stage Nametable + 64-byte Attribute Table!
    nt = bytearray(960)
    attrs = bytearray(64)

    def set_tile(cx, cy, tile):
        nt[cy * 32 + cx] = tile

    def put_text(cx, cy, s):
        for i, ch in enumerate(s):
            set_tile(cx + i, cy, ord(ch))

    def set_attr_block(bx, by, pal):
        """Set 2x2-tile (16x16px) attribute quadrant at block (0..15, 0..14)."""
        idx = (by >> 1) * 8 + (bx >> 1)
        shift = ((by & 1) << 2) | ((bx & 1) << 1)
        attrs[idx] = (attrs[idx] & ~(3 << shift)) | ((pal & 3) << shift)

    # HUD Row 2 (use Palette 3 = bright crisp gold/white!)
    put_text(3, 2, "JAMTENDO")
    put_text(14, 2, "SC")
    put_text(17, 2, "0000")
    put_text(23, 2, "HP")
    for bx in range(16):
        set_attr_block(bx, 0, 3)
        set_attr_block(bx, 1, 3)

    # Subtle caustic water shimmers
    for cx, cy in [(4,6),(12,8),(24,6),(28,10),(18,14),(6,15),(26,18)]:
        set_tile(cx, cy, 0x01)

    # Giant Underwater Pineapple House on seabed (Cols 6..7, Rows 20..25)
    # Crown leaves (Rows 20..21) -> Pal 2 (Green)
    set_tile(6, 20, 0x0A); set_tile(7, 20, 0x0B)
    set_tile(6, 21, 0x0A); set_tile(7, 21, 0x0B)
    set_attr_block(3, 10, 2)
    # Golden Pineapple Body (Rows 22..25) -> Pal 1 (Gold/Terracotta)
    set_tile(6, 22, 0x0C); set_tile(7, 22, 0x0D)
    set_tile(6, 23, 0x0C); set_tile(7, 23, 0x0D)
    set_tile(6, 24, 0x0E); set_tile(7, 24, 0x0F)
    set_tile(6, 25, 0x0E); set_tile(7, 25, 0x0F)
    set_attr_block(3, 11, 1)
    set_attr_block(3, 12, 1)

    # Floating [BRICK][?][BRICK] + Sky Vine! (Cols 18..20, Row 16)
    set_tile(18, 16, 0x02)
    set_tile(19, 16, 0x03)
    set_tile(20, 16, 0x02)
    set_attr_block(9, 8, 3)
    set_attr_block(10, 8, 1)
    for vy in range(8, 16):
        set_tile(19, vy, 0x05)
        set_attr_block(9, vy >> 1, 2)

    # Emerald Green Warp Pipe on right seabed (Cols 26..27, Rows 22..25)
    set_tile(26, 22, 0x06); set_tile(27, 22, 0x07)
    set_tile(26, 23, 0x08); set_tile(27, 23, 0x09)
    set_tile(26, 24, 0x08); set_tile(27, 24, 0x09)
    set_tile(26, 25, 0x08); set_tile(27, 25, 0x09)
    set_attr_block(13, 11, 2)
    set_attr_block(13, 12, 2)

    # Swaying Kelp columns along seabed
    for kx, kh in [(2, 4), (12, 3), (14, 5), (22, 4), (30, 3)]:
        for s in range(kh):
            cy = 25 - s
            set_tile(kx, cy, 0x04)
            set_attr_block(kx >> 1, cy >> 1, 2)

    # Terracotta Brick Seabed (Rows 26..27) + Mossy Trim
    for cx in range(32):
        set_tile(cx, 26, 0x11 if (cx % 7 == 0) else 0x02)
        set_tile(cx, 27, 0x02)
        set_tile(cx, 28, 0x02)
        set_tile(cx, 29, 0x02)
    for bx in range(16):
        set_attr_block(bx, 13, 1)
        set_attr_block(bx, 14, 1)

    # Also ensure center status banner row (Row 12) uses crisp Palette 3
    for bx in range(4, 12):
        set_attr_block(bx, 6, 3)

    a.label("nametable_data")
    a.bytes(nt + attrs)

    return a.assemble(0x4000)


def main():
    prg = build_prg_rom()
    chr_rom = build_chr_rom()
    assert len(prg) == 16384
    assert len(chr_rom) == 8192

    # iNES 1.0 Header: 1x16KB PRG, 1x8KB CHR, Mapper 0, Horizontal Mirroring
    header = bytes([
        0x4E, 0x45, 0x53, 0x1A,
        0x01, 0x01, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
    ])
    os.makedirs("web/roms", exist_ok=True)
    out_path = "web/roms/jamtendo-sub.nes"
    with open(out_path, "wb") as f:
        f.write(header + prg + chr_rom)
    print(f"Built {out_path} ({len(header) + len(prg) + len(chr_rom)} bytes, Mapper 0 NROM-128)")


if __name__ == "__main__":
    main()
