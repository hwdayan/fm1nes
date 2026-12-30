#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES homebrew cartridge:
  "Jamtendo: Fruit Pinball" (web/roms/jamtendo-pinball.nes)
Features:
  - 16-bit (8.8 fixed-point) gravity & bounce physics at silky 60 FPS
  - Right-side spring plunger launch lane (hold B/DOWN or tap A/START to launch!)
  - Top curved arch + 3 glowing rollover lanes (+10 pts)
  - 3 large fruit bumpers arranged in classic triangle (radial kick + flash ring + bell ding +50 pts!)
  - Left & Right angled funnel rails + true aimable Dual Flippers (LEFT/UP/B = Left, A/RIGHT = Right)
  - Live 4-digit decimal score + 3 balls HUD + Game Over / instant replay
  - Catchy 4-channel NES APU arcade pinball soundtrack (Pulse1 + Pulse2 + Triangle + Noise)
Format: iNES 1.0, Mapper 0 (NROM-128: 16 KiB PRG-ROM + 8 KiB CHR-ROM = 24,592 bytes)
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
# 2. 8x8 NES CHR-ROM TILE ART (PINBALL TABLE, FRUIT BUMPERS, FLIPPERS, BALL)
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

def build_chr_rom():
    bg = [bytes(16)] * 256
    sp = [bytes(16)] * 256

    # --- BG TILES ---
    # 0x01: Subtle retro table dot pattern
    bg[0x01] = encode_tile([
        "........",
        "........",
        "...1....",
        "........",
        "........",
        "........",
        "........",
        "........",
    ])
    # 0x02: Vertical metallic bumper wall rail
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
    # 0x03: Horizontal metallic bumper wall rail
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
    # 0x06..0x09: Large Round 2x2 Fruit Bumper (TL, TR, BL, BR)!
    bg[0x06] = encode_tile([
        ".....333",
        "...33222",
        "..322111",
        ".3211122",
        ".3211222",
        "32111221",
        "32111111",
        "32111111",
    ])
    bg[0x07] = encode_tile([
        "333.....",
        "22233...",
        "111223..",
        "1111123.",
        "1111123.",
        "11111123",
        "11111123",
        "11111123",
    ])
    bg[0x08] = encode_tile([
        "32111111",
        "32111111",
        "32111111",
        ".3211111",
        ".3211111",
        "..322111",
        "...33222",
        ".....333",
    ])
    bg[0x09] = encode_tile([
        "11111123",
        "11111123",
        "11111123",
        "1111123.",
        "1111123.",
        "111223..",
        "22233...",
        "333.....",
    ])
    # 0x0A: Glowing Star Rollover Target
    bg[0x0A] = encode_tile([
        "...22...",
        "...22...",
        "22211222",
        ".211112.",
        "..2112..",
        ".21..12.",
        ".2....2.",
        "........",
    ])
    # 0x0B: Left Slingshot Diagonal Rail (\)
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
    # 0x0C: Right Slingshot Diagonal Rail (/)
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
    # 0x0D: Solid Brick Accent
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
    # 0x0F: Rollover lane divider post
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

    # --- SPRITE TILES (Pattern Table 1) ---
    # 0x00: Gleaming Pinball (8x8)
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
    # 0x01: Flipper Segment Joint (round glowing cap)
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
    # 0x02: Flipper Tip (sleek rounded)
    sp[0x02] = encode_tile([
        "........",
        "..3333..",
        ".322223.",
        "32111123",
        "32111123",
        ".322223.",
        "..3333..",
        "........",
    ])
    # 0x03: Bumper Flash Sparkle Ring!
    sp[0x03] = encode_tile([
        "2..22..2",
        ".2....2.",
        "..2..2..",
        "2......2",
        "2......2",
        "..2..2..",
        ".2....2.",
        "2..22..2",
    ])
    # 0x04: Plunger Head Bar
    sp[0x04] = encode_tile([
        "33333333",
        "32222223",
        "31111113",
        "33333333",
        "..3223..",
        "..3113..",
        "..3223..",
        "..3113..",
    ])
    # 0x05: Mini Heart / Ball Icon
    sp[0x05] = encode_tile([
        "........",
        ".33..33.",
        "31233113",
        "31111113",
        ".311113.",
        "..3113..",
        "...33...",
        "........",
    ])

    return b"".join(bg) + b"".join(sp)


# ==============================================================================
# 3. 4-CHANNEL NES APU JAZZY ARCADE PINBALL MUSIC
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

# Super upbeat F-Major Retro Arcade Pinball Theme (32 steps!)
MELODY_MIDI = [
    77, 0,  81, 84, 86, 0,  84, 81,
    82, 0,  79, 82, 84, 0,  79, 0,
    77, 81, 84, 89, 88, 86, 84, 81,
    79, 81, 82, 79, 77, 0,  77, 0,
]
HARM_MIDI = [
    72, 0,  77, 81, 82, 0,  81, 77,
    79, 0,  76, 79, 79, 0,  76, 0,
    72, 77, 81, 84, 84, 82, 81, 77,
    76, 77, 79, 76, 72, 0,  72, 0,
]
BASS_MIDI = [
    65, 0,  69, 0,  70, 0,  69, 0,
    67, 0,  72, 0,  67, 69, 72, 0,
    65, 0,  69, 0,  70, 0,  69, 0,
    67, 0,  72, 0,  65, 72, 65, 0,
]
NOISE_PAT = [
    1, 0, 2, 1, 1, 0, 2, 0,
    1, 1, 2, 0, 1, 0, 2, 1,
    1, 0, 2, 1, 1, 0, 2, 0,
    1, 0, 2, 1, 2, 1, 2, 0,
]


# ==============================================================================
# 4. 6502 PINBALL ENGINE (16-BIT 8.8 FIXED-POINT PHYSICS + DUAL FLIPPERS!)
# ==============================================================================
def build_prg_rom():
    a = Asm6502(0xC000)

    # Zero Page ($00..$3F)
    ZP_NMI_FLAG  = 0x00
    ZP_FRAME     = 0x01
    ZP_PAD       = 0x02
    ZP_PAD_PREV  = 0x03
    ZP_PAD_NEW   = 0x04
    ZP_STATE     = 0x05  # 0=ready/plunger, 1=playing, 2=gameover
    ZP_BALLS     = 0x06
    ZP_PLUNGE    = 0x07  # 0..16 plunger spring compression
    ZP_BX_HI     = 0x08  # Ball X integer (0..255)
    ZP_BX_LO     = 0x09  # Ball X fractional
    ZP_BY_HI     = 0x0A  # Ball Y integer (0..239)
    ZP_BY_LO     = 0x0B  # Ball Y fractional
    ZP_VX_HI     = 0x0C  # Signed 8.8 velocity X
    ZP_VX_LO     = 0x0D
    ZP_VY_HI     = 0x0E  # Signed 8.8 velocity Y
    ZP_VY_LO     = 0x0F
    ZP_L_FLIP    = 0x10  # 0=down, 1=up
    ZP_R_FLIP    = 0x11  # 0=down, 1=up
    ZP_L_KICK    = 0x12  # Fresh flip kick timer (0..9)
    ZP_R_KICK    = 0x13
    ZP_IN_LANE   = 0x14  # 1 while ball is inside right launch chute
    ZP_FLASH_T   = 0x15  # Bumper flash timer
    ZP_FLASH_X   = 0x16
    ZP_FLASH_Y   = 0x17
    ZP_ROLL_CD   = 0x18  # Rollover cooldown
    ZP_SC0       = 0x19  # 4 decimal digits
    ZP_SC1       = 0x1A
    ZP_SC2       = 0x1B
    ZP_SC3       = 0x1C
    ZP_HUD_DIRTY = 0x1D
    ZP_MUS_TICK  = 0x1E
    ZP_MUS_STEP  = 0x1F
    ZP_SFX_BELL  = 0x20
    ZP_SFX_DRAIN = 0x21
    ZP_DX        = 0x22
    ZP_DY        = 0x23
    ZP_ABSX      = 0x24
    ZP_ABSY      = 0x25
    ZP_RNG       = 0x26
    ZP_PTR_LO    = 0x27
    ZP_PTR_HI    = 0x28

    OAM_BUF = 0x0200

    # ---- RESET ----
    a.label("reset")
    a.emit("SEI"); a.emit("CLD")
    a.emit("LDX", "imm", 0x40); a.emit("STX", "abs", 0x4017)
    a.emit("LDX", "imm", 0xFF); a.emit("TXS")
    a.emit("INX")
    a.emit("STX", "abs", 0x2000); a.emit("STX", "abs", 0x2001); a.emit("STX", "abs", 0x4010)

    a.label("vbl1"); a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl1")

    a.emit("LDX", "imm", 0x00)
    a.label("clr_ram")
    a.emit("LDA", "imm", 0x00)
    a.emit("STA", "abx", 0x0000); a.emit("STA", "abx", 0x0100)
    a.emit("STA", "abx", 0x0300); a.emit("STA", "abx", 0x0400)
    a.emit("STA", "abx", 0x0500); a.emit("STA", "abx", 0x0600)
    a.emit("STA", "abx", 0x0700)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "abx", OAM_BUF)
    a.emit("INX"); a.emit("BNE", "rel", "clr_ram")

    a.label("vbl2"); a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vbl2")

    # Load Palettes
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0x00)
    a.label("pal_lp")
    a.emit("LDA", "abx", "palette_data"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 32); a.emit("BNE", "rel", "pal_lp")

    # Load Pinball Table Nametable ($2000-$23FF)
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", "<table_nt"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">table_nt"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDX", "imm", 0x04); a.emit("LDY", "imm", 0x00)
    a.label("nt_lp")
    a.emit("LDA", "iny", ZP_PTR_LO); a.emit("STA", "abs", 0x2007)
    a.emit("INY"); a.emit("BNE", "rel", "nt_lp")
    a.emit("INC", "zp", ZP_PTR_HI)
    a.emit("DEX"); a.emit("BNE", "rel", "nt_lp")

    a.emit("LDA", "imm", 0x0F); a.emit("STA", "abs", 0x4015)  # Enable APU
    a.emit("LDA", "imm", 0x5D); a.emit("STA", "zp", ZP_RNG)
    a.emit("JSR", "abs", "start_new_game")

    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2005); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x1E); a.emit("STA", "abs", 0x2001)

    # ---- MAIN LOOP ----
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_FLAG); a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_NMI_FLAG)

    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_flippers")

    a.emit("LDA", "zp", ZP_FLASH_T); a.emit("BEQ", "rel", "no_fl_dec")
    a.emit("DEC", "zp", ZP_FLASH_T)
    a.label("no_fl_dec")

    a.emit("LDA", "zp", ZP_ROLL_CD); a.emit("BEQ", "rel", "no_rc_dec")
    a.emit("DEC", "zp", ZP_ROLL_CD)
    a.label("no_rc_dec")

    # Dispatch state
    a.emit("LDA", "zp", ZP_STATE)
    a.emit("BEQ", "rel", "st_plunger")
    a.emit("CMP", "imm", 0x01)
    a.emit("BEQ", "rel", "st_play")
    a.emit("JMP", "abs", "st_gameover")

    # -- STATE 0: PLUNGER LAUNCH READY --
    # Hold DOWN ($04) or B ($40) to charge spring; release to fire!
    # Or tap A ($80) / START ($10) / UP ($08) for instant full launch!
    a.label("st_plunger")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x98)  # A, START, UP -> instant launch!
    a.emit("BNE", "rel", "do_instant_launch")

    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x44)  # B or DOWN held?
    a.emit("BEQ", "rel", "pl_check_rel")
    a.emit("LDA", "zp", ZP_PLUNGE); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "pl_draw")
    a.emit("INC", "zp", ZP_PLUNGE)
    a.emit("JMP", "abs", "pl_draw")

    a.label("pl_check_rel")
    a.emit("LDA", "zp", ZP_PLUNGE); a.emit("BEQ", "rel", "pl_draw")
    # Released after pulling! Launch!
    a.emit("JMP", "abs", "do_launch")

    a.label("do_instant_launch")
    a.emit("LDA", "imm", 14); a.emit("STA", "zp", ZP_PLUNGE)

    a.label("do_launch")
    # VY = -3.75 - slight RNG variation (-4.25 max) so every shot lands uniquely!
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x7F); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "imm", 0xFC); a.emit("STA", "zp", ZP_VY_HI)  # ~ -3.5 to -4.0 px/frame!
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("STA", "zp", ZP_PLUNGE)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_STATE); a.emit("STA", "zp", ZP_IN_LANE)
    a.emit("STA", "zp", ZP_HUD_DIRTY)
    # Launch swoosh SFX on Noise
    a.emit("LDA", "imm", 0x18); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x05); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x14); a.emit("STA", "abs", 0x400F)

    a.label("pl_draw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 2: GAME OVER --
    a.label("st_gameover")
    a.emit("LDA", "zp", ZP_PAD_NEW); a.emit("AND", "imm", 0x90)  # START or A restarts
    a.emit("BEQ", "rel", "go_drw")
    a.emit("JSR", "abs", "start_new_game")
    a.label("go_drw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # -- STATE 1: LIVE PINBALL PHYSICS! --
    a.label("st_play")
    # 1) Apply Gravity: VY += 0.055 (+14 / 256)
    a.emit("LDA", "zp", ZP_VY_LO); a.emit("CLC"); a.emit("ADC", "imm", 14); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "zp", ZP_VY_HI); a.emit("ADC", "imm", 0); a.emit("STA", "zp", ZP_VY_HI)
    # Clamp max fall speed to +3.5 ($0380) so ball never tunnels!
    a.emit("BMI", "rel", "vy_ok")
    a.emit("CMP", "imm", 0x03); a.emit("BCC", "rel", "vy_ok")
    a.emit("LDA", "imm", 0x03); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x60); a.emit("STA", "zp", ZP_VY_LO)
    a.label("vy_ok")

    # 2) Integrate Position: BX += VX, BY += VY
    a.emit("LDA", "zp", ZP_BX_LO); a.emit("CLC"); a.emit("ADC", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_BX_LO)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("ADC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "zp", ZP_BY_LO); a.emit("CLC"); a.emit("ADC", "zp", ZP_VY_LO); a.emit("STA", "zp", ZP_BY_LO)
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("ADC", "zp", ZP_VY_HI); a.emit("STA", "zp", ZP_BY_HI)

    # 3) Launch Chute Exit & Top Arch Deflector
    a.emit("LDA", "zp", ZP_IN_LANE); a.emit("BEQ", "rel", "playfield_walls")
    # Ball is in right launch chute (X ~ 218): when Y < 52, curve it smoothly left into playfield!
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 52); a.emit("BCS", "rel", "chute_keep")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_IN_LANE)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)  # Kick smoothly left (-2.0) across top arch!
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "chk_bumpers")
    a.label("chute_keep")
    a.emit("LDA", "imm", 218); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JMP", "abs", "chk_drain")

    # 4) Playfield Outer Walls (Left=26, Right=202, Top=34)
    a.label("playfield_walls")
    # Top wall (Y < 34)
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "chk_left_w")
    a.emit("LDA", "imm", 34); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_VY_LO)

    # Left wall (X < 26)
    a.label("chk_left_w")
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 26); a.emit("BCS", "rel", "chk_right_w")
    a.emit("LDA", "imm", 26); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JSR", "abs", "neg_vx_damp")

    # Right inner wall (X > 202)
    a.label("chk_right_w")
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 202); a.emit("BCC", "rel", "chk_slings")
    a.emit("LDA", "imm", 202); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("JSR", "abs", "neg_vx_damp")

    # 5) Lower Side Funnel Rails (guide ball cleanly onto Left & Right Flippers!)
    # Left Funnel: if Y >= 156 and Y <= 204 and X < 68 -> deflect smoothly right & gently down!
    a.label("chk_slings")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 156); a.emit("BCC", "rel", "chk_rollovers")
    a.emit("CMP", "imm", 204); a.emit("BCS", "rel", "chk_rollovers")
    # Compute funnel boundary X_left = 26 + (Y - 156): if BX < X_left, bounce right!
    a.emit("SEC"); a.emit("SBC", "imm", 156); a.emit("CLC"); a.emit("ADC", "imm", 26)
    a.emit("CMP", "imm", 68); a.emit("BCC", "rel", "lf_ok"); a.emit("LDA", "imm", 68)
    a.label("lf_ok")
    a.emit("CMP", "zp", ZP_BX_HI); a.emit("BCC", "rel", "chk_r_funnel")
    a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VY_HI)  # lively little pop!
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "chk_bumpers")

    # Right Funnel: X_right = 202 - (Y - 156) (min 160)
    a.label("chk_r_funnel")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("SEC"); a.emit("SBC", "imm", 156); a.emit("STA", "zp", ZP_DX)
    a.emit("LDA", "imm", 202); a.emit("SEC"); a.emit("SBC", "zp", ZP_DX)
    a.emit("CMP", "imm", 160); a.emit("BCS", "rel", "rf_ok"); a.emit("LDA", "imm", 160)
    a.label("rf_ok")
    a.emit("CMP", "zp", ZP_BX_HI); a.emit("BCS", "rel", "chk_rollovers")
    a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("LDA", "imm", 0xC0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)

    # 6) Top 3 Rollover Star Lanes (Y = 44..56 -> +10 pts + chime!)
    a.label("chk_rollovers")
    a.emit("LDA", "zp", ZP_ROLL_CD); a.emit("BNE", "rel", "chk_bumpers")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 44); a.emit("BCC", "rel", "chk_bumpers")
    a.emit("CMP", "imm", 58); a.emit("BCS", "rel", "chk_bumpers")
    a.emit("LDA", "imm", 24); a.emit("STA", "zp", ZP_ROLL_CD)
    a.emit("LDA", "imm", 0x01); a.emit("JSR", "abs", "add_tens")  # +10 pts
    a.emit("LDA", "imm", 0x08); a.emit("STA", "zp", ZP_SFX_BELL)

    # 7) 3 BIG ROUND FRUIT BUMPERS!
    # Centers: (80, 84), (148, 84), (114, 122)
    a.label("chk_bumpers")
    a.emit("LDX", "imm", 0x00)
    a.label("bmp_loop")
    # dx = BX - bmp_x[X], |dx|
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("SEC"); a.emit("SBC", "abx", "bmp_x")
    a.emit("STA", "zp", ZP_DX)
    a.emit("BPL", "rel", "dx_pos")
    a.emit("EOR", "imm", 0xFF); a.emit("CLC"); a.emit("ADC", "imm", 1)
    a.label("dx_pos"); a.emit("STA", "zp", ZP_ABSX)
    a.emit("CMP", "imm", 18); a.emit("BCS", "rel", "bmp_next")

    # dy = BY - bmp_y[X], |dy|
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("SEC"); a.emit("SBC", "abx", "bmp_y")
    a.emit("STA", "zp", ZP_DY)
    a.emit("BPL", "rel", "dy_pos")
    a.emit("EOR", "imm", 0xFF); a.emit("CLC"); a.emit("ADC", "imm", 1)
    a.label("dy_pos"); a.emit("STA", "zp", ZP_ABSY)
    a.emit("CMP", "imm", 18); a.emit("BCS", "rel", "bmp_next")

    # |dx| + |dy| < 22 => BUMPER HIT!
    a.emit("CLC"); a.emit("ADC", "zp", ZP_ABSX)
    a.emit("CMP", "imm", 22); a.emit("BCS", "rel", "bmp_next")

    # Radial kick away from bumper center!
    a.emit("LDA", "zp", ZP_DX); a.emit("BPL", "rel", "kick_rt")
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VX_HI)  # -2.5
    a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "kick_y")
    a.label("kick_rt")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_VX_HI)  # +2.5
    a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VX_LO)

    a.label("kick_y")
    a.emit("LDA", "zp", ZP_DY); a.emit("BPL", "rel", "kick_dn")
    a.emit("LDA", "imm", 0xFD); a.emit("STA", "zp", ZP_VY_HI)  # -2.75 upward!
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "kick_fx")
    a.label("kick_dn")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_VY_HI)  # +2.25
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)

    a.label("kick_fx")
    # Push ball 3px away so it never double-triggers
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CLC"); a.emit("ADC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CLC"); a.emit("ADC", "zp", ZP_VY_HI); a.emit("STA", "zp", ZP_BY_HI)
    # Flash sparkle ring on this bumper + +50 score + Bell Ding!
    a.emit("LDA", "abx", "bmp_x"); a.emit("STA", "zp", ZP_FLASH_X)
    a.emit("LDA", "abx", "bmp_y"); a.emit("STA", "zp", ZP_FLASH_Y)
    a.emit("LDA", "imm", 8);       a.emit("STA", "zp", ZP_FLASH_T)
    a.emit("LDA", "imm", 0x05);    a.emit("JSR", "abs", "add_tens")  # +50 pts!
    a.emit("LDA", "imm", 14);      a.emit("STA", "zp", ZP_SFX_BELL)
    a.emit("JMP", "abs", "chk_flippers")

    a.label("bmp_next")
    a.emit("INX"); a.emit("CPX", "imm", 0x03)
    a.emit("BEQ", "rel", "chk_flippers")
    a.emit("JMP", "abs", "bmp_loop")

    # 8) DUAL INTERACTIVE FLIPPERS (Left: X=66..110, Right: X=122..166, Y=186..206)
    a.label("chk_flippers")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 184); a.emit("BCS", "rel", "fl_y1_ok")
    a.emit("JMP", "abs", "chk_drain")
    a.label("fl_y1_ok")
    a.emit("CMP", "imm", 208); a.emit("BCC", "rel", "fl_y2_ok")
    a.emit("JMP", "abs", "chk_drain")
    a.label("fl_y2_ok")

    # Check Left Flipper (X = 64..110)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 64); a.emit("BCC", "rel", "chk_r_flip")
    a.emit("CMP", "imm", 111); a.emit("BCS", "rel", "chk_r_flip")
    # Ball is over Left Flipper!
    a.emit("LDA", "zp", ZP_L_KICK); a.emit("BEQ", "rel", "lf_soft")
    # POWER WHACK UPWARD! Aim based on X offset from pivot (64..110 -> -1.5 to +2.5)!
    a.emit("LDA", "imm", 184); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFC); a.emit("STA", "zp", ZP_VY_HI)  # -3.75 px/frame rocket!
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 88); a.emit("BCC", "rel", "lf_aim_l")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "flip_hit_sfx")
    a.label("lf_aim_l")
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "flip_hit_sfx")

    a.label("lf_soft")
    # Resting flipper: gentle roll-down / bounce if held up
    a.emit("LDA", "zp", ZP_L_FLIP); a.emit("BEQ", "rel", "lf_roll")
    a.emit("LDA", "imm", 186); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VY_HI); a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("lf_roll")
    # Downward-sloped inactive flipper gently nudges ball toward center gap unless flipped!
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 198); a.emit("BCC", "rel", "chk_drain")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "chk_drain")

    # Check Right Flipper (X = 122..168)
    a.label("chk_r_flip")
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 122); a.emit("BCC", "rel", "chk_drain")
    a.emit("CMP", "imm", 169); a.emit("BCS", "rel", "chk_drain")
    a.emit("LDA", "zp", ZP_R_KICK); a.emit("BEQ", "rel", "rf_soft")
    # POWER WHACK UPWARD!
    a.emit("LDA", "imm", 184); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFC); a.emit("STA", "zp", ZP_VY_HI)
    a.emit("LDA", "imm", 0x40); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("CMP", "imm", 146); a.emit("BCC", "rel", "rf_aim_l")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0xC0); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("JMP", "abs", "flip_hit_sfx")
    a.label("rf_aim_l")
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VX_LO)

    a.label("flip_hit_sfx")
    a.emit("LDA", "imm", 0x16); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x04); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x400F)
    a.emit("JMP", "abs", "chk_drain")

    a.label("rf_soft")
    a.emit("LDA", "zp", ZP_R_FLIP); a.emit("BEQ", "rel", "rf_roll")
    a.emit("LDA", "imm", 186); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "zp", ZP_VY_HI); a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("JMP", "abs", "chk_drain")
    a.label("rf_roll")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 198); a.emit("BCC", "rel", "chk_drain")
    a.emit("LDA", "imm", 0xFF); a.emit("STA", "zp", ZP_VX_HI); a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_VX_LO)

    # 9) Drain Check (Y > 224)
    a.label("chk_drain")
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("CMP", "imm", 224); a.emit("BCC", "rel", "play_drw")
    # Ball drained!
    a.emit("LDA", "imm", 18); a.emit("STA", "zp", ZP_SFX_DRAIN)
    a.emit("DEC", "zp", ZP_BALLS)
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("LDA", "zp", ZP_BALLS); a.emit("BNE", "rel", "next_ball")
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_STATE)  # GAME OVER!
    a.emit("JMP", "abs", "play_drw")
    a.label("next_ball")
    a.emit("JSR", "abs", "reset_ball")

    a.label("play_drw")
    a.emit("JSR", "abs", "draw_sprites")
    a.emit("JMP", "abs", "main_loop")

    # ---- SUBROUTINE: neg_vx_damp (Invert signed 16-bit VX cleanly) ----
    a.label("neg_vx_damp")
    a.emit("LDA", "imm", 0x00); a.emit("SEC"); a.emit("SBC", "zp", ZP_VX_LO); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("LDA", "imm", 0x00); a.emit("SBC", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_VX_HI)
    a.emit("RTS")

    # ---- SUBROUTINE: update_flippers ----
    # Left Flipper: D-Pad LEFT ($02) or UP ($08) or B ($40)
    # Right Flipper: A ($80) or D-Pad RIGHT ($01)
    a.label("update_flippers")
    a.emit("LDA", "zp", ZP_L_KICK); a.emit("BEQ", "rel", "uf_l_chk")
    a.emit("DEC", "zp", ZP_L_KICK)
    a.label("uf_l_chk")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x4A)  # LEFT | UP | B
    a.emit("BEQ", "rel", "uf_l_off")
    a.emit("LDA", "zp", ZP_L_FLIP); a.emit("BNE", "rel", "uf_r")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_L_FLIP)
    a.emit("LDA", "imm", 9); a.emit("STA", "zp", ZP_L_KICK)
    a.emit("JMP", "abs", "uf_r")
    a.label("uf_l_off")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_L_FLIP)

    a.label("uf_r")
    a.emit("LDA", "zp", ZP_R_KICK); a.emit("BEQ", "rel", "uf_r_chk")
    a.emit("DEC", "zp", ZP_R_KICK)
    a.label("uf_r_chk")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x81)  # A | RIGHT
    a.emit("BEQ", "rel", "uf_r_off")
    a.emit("LDA", "zp", ZP_R_FLIP); a.emit("BNE", "rel", "uf_done")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_R_FLIP)
    a.emit("LDA", "imm", 9); a.emit("STA", "zp", ZP_R_KICK)
    a.emit("RTS")
    a.label("uf_r_off")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_R_FLIP)
    a.label("uf_done")
    a.emit("RTS")

    # ---- SUBROUTINE: start_new_game & reset_ball ----
    a.label("start_new_game")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_BALLS)
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_SC0); a.emit("STA", "zp", ZP_SC1)
    a.emit("STA", "zp", ZP_SC2); a.emit("STA", "zp", ZP_SC3)
    a.emit("JSR", "abs", "reset_ball")
    a.emit("RTS")

    a.label("reset_ball")
    a.emit("LDA", "imm", 218); a.emit("STA", "zp", ZP_BX_HI)
    a.emit("LDA", "imm", 184); a.emit("STA", "zp", ZP_BY_HI)
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_BX_LO); a.emit("STA", "zp", ZP_BY_LO)
    a.emit("STA", "zp", ZP_VX_HI); a.emit("STA", "zp", ZP_VX_LO)
    a.emit("STA", "zp", ZP_VY_HI); a.emit("STA", "zp", ZP_VY_LO)
    a.emit("STA", "zp", ZP_PLUNGE); a.emit("STA", "zp", ZP_STATE)
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_IN_LANE); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("RTS")

    # ---- SUBROUTINE: add_tens ----
    a.label("add_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("at_c")
    a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "at_d")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("LDY", "zp", ZP_SC1); a.emit("CPY", "imm", 10); a.emit("BCC", "rel", "at_c")
    a.emit("LDY", "imm", 0); a.emit("STY", "zp", ZP_SC1)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("LDY", "zp", ZP_SC0); a.emit("CPY", "imm", 10); a.emit("BCC", "rel", "at_c")
    a.emit("LDY", "imm", 9); a.emit("STY", "zp", ZP_SC0)
    a.emit("JMP", "abs", "at_c")
    a.label("at_d")
    a.emit("STA", "zp", ZP_SC2)
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_HUD_DIRTY)
    a.emit("RTS")

    a.label("next_rng")
    a.emit("LDA", "zp", ZP_RNG); a.emit("LSR")
    a.emit("BCC", "rel", "rn_ok"); a.emit("EOR", "imm", 0xB8)
    a.label("rn_ok"); a.emit("STA", "zp", ZP_RNG); a.emit("RTS")

    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 0x08)
    a.label("pd_lp")
    a.emit("LDA", "abs", 0x4016); a.emit("LSR"); a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX"); a.emit("BNE", "rel", "pd_lp")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("EOR", "imm", 0xFF)
    a.emit("AND", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_NEW)
    a.emit("RTS")

    # ---- 4-CHANNEL NES APU PINBALL MUSIC + BELL SFX ----
    a.label("update_music")
    a.emit("LDA", "zp", ZP_SFX_BELL); a.emit("BEQ", "rel", "chk_drn_sfx")
    a.emit("DEC", "zp", ZP_SFX_BELL); a.emit("CMP", "imm", 9); a.emit("BCS", "rel", "bl1")
    # High bell chime (A6)
    a.emit("LDA", "imm", 0x8A); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mclk")
    a.label("bl1")
    # Low bell chime (D6)
    a.emit("LDA", "imm", 0x8B); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x5E); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "mclk")

    a.label("chk_drn_sfx")
    a.emit("LDA", "zp", ZP_SFX_DRAIN); a.emit("BEQ", "rel", "mclk")
    a.emit("DEC", "zp", ZP_SFX_DRAIN)
    a.emit("LDA", "imm", 0x1A); a.emit("STA", "abs", 0x400C)
    a.emit("LDA", "imm", 0x0D); a.emit("STA", "abs", 0x400E)
    a.emit("LDA", "imm", 0x18); a.emit("STA", "abs", 0x400F)

    a.label("mclk")
    a.emit("INC", "zp", ZP_MUS_TICK); a.emit("LDA", "zp", ZP_MUS_TICK)
    a.emit("CMP", "imm", 10); a.emit("BCS", "rel", "mgo"); a.emit("RTS")
    a.label("mgo")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_MUS_TICK)
    a.emit("LDX", "zp", ZP_MUS_STEP)

    # Pulse 1: Lead
    a.emit("LDA", "abx", "mel_hi"); a.emit("CMP", "imm", 0xFF); a.emit("BEQ", "rel", "p1r")
    a.emit("LDY", "imm", 0x86); a.emit("STY", "abs", 0x4000)
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4001)
    a.emit("LDA", "abx", "mel_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "mel_hi"); a.emit("STA", "abs", 0x4003)
    a.emit("JMP", "abs", "dp2")
    a.label("p1r"); a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4000)

    # Pulse 2: Harmony (skip if bell SFX active)
    a.label("dp2")
    a.emit("LDA", "zp", ZP_SFX_BELL); a.emit("BNE", "rel", "dtri")
    a.emit("LDA", "abx", "harm_hi"); a.emit("CMP", "imm", 0xFF); a.emit("BEQ", "rel", "p2r")
    a.emit("LDY", "imm", 0x44); a.emit("STY", "abs", 0x4004)
    a.emit("LDY", "imm", 0x00); a.emit("STY", "abs", 0x4005)
    a.emit("LDA", "abx", "harm_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "harm_hi"); a.emit("STA", "abs", 0x4007)
    a.emit("JMP", "abs", "dtri")
    a.label("p2r"); a.emit("LDA", "imm", 0x30); a.emit("STA", "abs", 0x4004)

    # Triangle: Bass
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

    # ---- DRAW SPRITES (Pinball + Dual 4-Segment Flippers + Plunger + Bumper Flash!) ----
    a.label("draw_sprites")
    # Slot 0: Pinball (Y = BY - 4 + plunger offset if in ready state)
    a.emit("LDA", "zp", ZP_BY_HI); a.emit("SEC"); a.emit("SBC", "imm", 4)
    a.emit("LDY", "zp", ZP_STATE); a.emit("BNE", "rel", "ball_y_ok")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_PLUNGE)
    a.label("ball_y_ok")
    a.emit("STA", "abs", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", OAM_BUF + 2)
    a.emit("LDA", "zp", ZP_BX_HI); a.emit("SEC"); a.emit("SBC", "imm", 4); a.emit("STA", "abs", OAM_BUF + 3)

    # Slot 1: Spring Plunger Head (X = 216, Y = 192 + ZP_PLUNGE)
    a.emit("LDA", "imm", 190); a.emit("CLC"); a.emit("ADC", "zp", ZP_PLUNGE)
    a.emit("STA", "abs", OAM_BUF + 4)
    a.emit("LDA", "imm", 0x04); a.emit("STA", "abs", OAM_BUF + 5)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", OAM_BUF + 6)
    a.emit("LDA", "imm", 214);  a.emit("STA", "abs", OAM_BUF + 7)

    # Slots 2..5: Left Flipper (4 rounded joints pivoting at X=68, Y=194!)
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 8)
    a.label("dlf_lp")
    a.emit("LDA", "zp", ZP_L_FLIP); a.emit("BNE", "rel", "dlf_up")
    a.emit("LDA", "abx", "lflip_dn_y"); a.emit("JMP", "abs", "dlf_sy")
    a.label("dlf_up"); a.emit("LDA", "abx", "lflip_up_y")
    a.label("dlf_sy"); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "abx", "lflip_x"); a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 4); a.emit("BNE", "rel", "dlf_lp")

    # Slots 6..9: Right Flipper (4 rounded joints pivoting at X=160, Y=194!)
    a.emit("LDX", "imm", 0x00); a.emit("LDY", "imm", 24)
    a.label("drf_lp")
    a.emit("LDA", "zp", ZP_R_FLIP); a.emit("BNE", "rel", "drf_up")
    a.emit("LDA", "abx", "rflip_dn_y"); a.emit("JMP", "abs", "drf_sy")
    a.label("drf_up"); a.emit("LDA", "abx", "rflip_up_y")
    a.label("drf_sy"); a.emit("STA", "aby", OAM_BUF + 0)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", OAM_BUF + 1)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", OAM_BUF + 2)
    a.emit("LDA", "abx", "rflip_x"); a.emit("STA", "aby", OAM_BUF + 3)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("INX"); a.emit("CPX", "imm", 4); a.emit("BNE", "rel", "drf_lp")

    # Slot 10: Bumper Hit Flash Sparkle! (OAM+40)
    a.emit("LDA", "zp", ZP_FLASH_T); a.emit("BEQ", "rel", "fl_hide")
    a.emit("LDA", "zp", ZP_FLASH_Y); a.emit("SEC"); a.emit("SBC", "imm", 4); a.emit("STA", "abs", OAM_BUF + 40)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "abs", OAM_BUF + 41)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", OAM_BUF + 42)
    a.emit("LDA", "zp", ZP_FLASH_X); a.emit("SEC"); a.emit("SBC", "imm", 4); a.emit("STA", "abs", OAM_BUF + 43)
    a.emit("RTS")
    a.label("fl_hide")
    a.emit("LDA", "imm", 0xFE); a.emit("STA", "abs", OAM_BUF + 40)
    a.emit("RTS")

    # ---- NMI HANDLER (OAM DMA + HUD Score/Balls/Status Refresh) ----
    a.label("nmi")
    a.emit("PHA"); a.emit("TXA"); a.emit("PHA"); a.emit("TYA"); a.emit("PHA")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)

    a.emit("LDA", "zp", ZP_HUD_DIRTY); a.emit("BEQ", "rel", "nmi_msg")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_HUD_DIRTY)
    # Row 2 Col 18 ($2052): 4-digit score
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x52); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_SC0); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC1); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC2); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    a.emit("LDA", "zp", ZP_SC3); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)
    # Row 2 Col 27 ($205B): Balls remaining digit
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x5B); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_BALLS); a.emit("CLC"); a.emit("ADC", "imm", 0x30); a.emit("STA", "abs", 0x2007)

    # Status prompt at Row 20 Col 10 ($228A, 10 chars: "PRESS A!  " / "GAME OVER!" / blank)
    a.label("nmi_msg")
    a.emit("LDA", "abs", 0x2002)
    a.emit("LDA", "imm", 0x22); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x8A); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 0x01); a.emit("BEQ", "rel", "msg_clr")
    a.emit("CMP", "imm", 0x02); a.emit("BEQ", "rel", "msg_go")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "msg_clr")
    a.emit("LDX", "imm", 0x00)
    a.label("ms_lp"); a.emit("LDA", "abx", "txt_launch"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 10); a.emit("BNE", "rel", "ms_lp")
    a.emit("JMP", "abs", "nmi_end")

    a.label("msg_go")
    a.emit("LDX", "imm", 0x00)
    a.label("mg_lp"); a.emit("LDA", "abx", "txt_over"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 10); a.emit("BNE", "rel", "mg_lp")
    a.emit("JMP", "abs", "nmi_end")

    a.label("msg_clr")
    a.emit("LDA", "imm", 0x00); a.emit("LDX", "imm", 10)
    a.label("mc_lp"); a.emit("STA", "abs", 0x2007); a.emit("DEX"); a.emit("BNE", "rel", "mc_lp")

    a.label("nmi_end")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2005); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_NMI_FLAG)
    a.emit("PLA"); a.emit("TAY"); a.emit("PLA"); a.emit("TAX"); a.emit("PLA")
    a.emit("RTI")

    a.label("irq"); a.emit("RTI")

    # ---- STATIC DATA TABLES ----
    a.label("palette_data")
    a.bytes([
        # BG Palettes (Deep Coastal Midnight Blue = $01!)
        0x01, 0x21, 0x30, 0x0F,  # BG 0: Coastal Blue Rails + White Shine + Ink
        0x01, 0x16, 0x27, 0x0F,  # BG 1: Burnt Terracotta Fruit Bumpers + Honey Gold
        0x01, 0x1A, 0x2A, 0x0F,  # BG 2: Botanical Cactus Green Bumpers & Lanes
        0x01, 0x28, 0x30, 0x0F,  # BG 3: Crisp Golden HUD & Star Rollover Targets
        # Sprite Palettes
        0x01, 0x28, 0x30, 0x0F,  # SP 0: Gleaming Pinball + Honey-Gold Flippers
        0x01, 0x16, 0x30, 0x0F,  # SP 1: Terracotta Bumper Sparkle Ring + Plunger
        0x01, 0x2A, 0x30, 0x0F,  # SP 2: Cactus Green Accents
        0x01, 0x25, 0x30, 0x0F,  # SP 3: Coral Accents
    ])

    a.label("bmp_x"); a.bytes([80, 148, 114])
    a.label("bmp_y"); a.bytes([84, 84, 122])

    a.label("lflip_x");    a.bytes([68, 76, 84, 92])
    a.label("lflip_dn_y"); a.bytes([192, 195, 198, 201])
    a.label("lflip_up_y"); a.bytes([192, 189, 186, 183])

    a.label("rflip_x");    a.bytes([156, 148, 140, 132])
    a.label("rflip_dn_y"); a.bytes([192, 195, 198, 201])
    a.label("rflip_up_y"); a.bytes([192, 189, 186, 183])

    a.label("txt_launch"); a.bytes(b"TAP A/B!  ")
    a.label("txt_over");   a.bytes(b"GAME OVER!")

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

    # ---- BUILD PINBALL TABLE NAMETABLE ($2000) ----
    nt = bytearray(960)
    attr = bytearray(64)

    def st(cx, cy, t):
        nt[cy * 32 + cx] = t

    def txt(cx, cy, s):
        for i, ch in enumerate(s):
            st(cx + i, cy, ord(ch))

    def sa(bx, by, pal):
        idx = (by >> 1) * 8 + (bx >> 1)
        shift = ((by & 1) << 2) | ((bx & 1) << 1)
        attr[idx] = (attr[idx] & ~(3 << shift)) | ((pal & 3) << shift)

    # Background subtle dots
    for y in range(5, 27, 3):
        for x in range(4, 25, 4):
            st(x, y, 0x01)

    # Top HUD (Row 2) -> Palette 3
    txt(3, 2, "JAM PINBALL")
    txt(15, 2, "SC")
    txt(18, 2, "0000")
    txt(25, 2, "B")
    txt(27, 2, "3")
    for bx in range(16):
        sa(bx, 0, 3); sa(bx, 1, 3)

    # Top Arch Rail (Row 3, Cols 2..29)
    for x in range(3, 29):
        st(x, 3, 0x03)
    st(2, 3, 0x04); st(3, 4, 0x04)
    st(29, 3, 0x05); st(28, 4, 0x05)

    # Left Wall (Col 2, Rows 4..27) & Right Outer Wall (Col 29, Rows 4..27)
    for y in range(4, 28):
        st(2, y, 0x02)
        st(29, y, 0x02)
    # Inner Plunger Chute Divider (Col 26, Rows 7..27)
    for y in range(7, 28):
        st(26, y, 0x02)
    # Plunger Spring Base (Cols 27..28, Rows 25..27)
    st(27, 25, 0x0E); st(27, 26, 0x0E); st(27, 27, 0x0D); st(28, 27, 0x0D)
    sa(13, 12, 1); sa(13, 13, 1); sa(14, 13, 1)

    # 3 Top Rollover Star Lanes (Row 6: Stars at Cols 9, 14, 19 + Posts at 7, 12, 17, 22)
    for px in (7, 12, 17, 22):
        st(px, 5, 0x0F); st(px, 6, 0x0F)
        sa(px >> 1, 2, 2); sa(px >> 1, 3, 2)
    for sx in (9, 14, 19):
        st(sx, 6, 0x0A)
        sa(sx >> 1, 3, 3)

    # 3 BIG ROUND 2x2 FRUIT BUMPERS!
    # Bumper 0 (Watermelon-Green): Cols 9..10, Rows 10..11 (center X=80, Y=84)
    st(9, 10, 0x06); st(10, 10, 0x07); st(9, 11, 0x08); st(10, 11, 0x09)
    sa(4, 5, 2); sa(5, 5, 2)
    # Bumper 1 (Terracotta-Cherry): Cols 18..19, Rows 10..11 (center X=148, Y=84)
    st(18, 10, 0x06); st(19, 10, 0x07); st(18, 11, 0x08); st(19, 11, 0x09)
    sa(9, 5, 1)
    # Bumper 2 (Honey-Starfruit): Cols 13..14, Rows 14..15 (center X=114, Y=122)
    st(13, 14, 0x06); st(14, 14, 0x07); st(13, 15, 0x08); st(14, 15, 0x09)
    sa(6, 7, 3); sa(7, 7, 3)

    # Left & Right Slingshot Funnel Rails guiding smoothly to Flippers!
    # Left diagonal: (3,20) -> (4,21) -> (5,22) -> (6,23) -> (7,24)
    for i in range(5):
        st(3 + i, 20 + i, 0x0B)
        for fx in range(3, 3 + i):
            st(fx, 20 + i, 0x0D)
        sa((3 + i) >> 1, (20 + i) >> 1, 1)
    # Right diagonal: (25,20) -> (24,21) -> (23,22) -> (22,23) -> (21,24)
    for i in range(5):
        st(25 - i, 20 + i, 0x0C)
        for fx in range(26 - i, 26):
            st(fx, 20 + i, 0x0D)
        sa((25 - i) >> 1, (20 + i) >> 1, 1)

    # Bottom Side Drain Aprons
    for x in range(3, 10):
        st(x, 27, 0x0D); sa(x >> 1, 13, 1)
    for x in range(19, 26):
        st(x, 27, 0x0D); sa(x >> 1, 13, 1)

    # Ensure Row 20 center message uses bright Palette 3
    for bx in range(4, 11):
        sa(bx, 10, 3)

    a.label("table_nt")
    a.bytes(nt + attr)

    return a.assemble(0x4000)


def main():
    prg = build_prg_rom()
    chr_rom = build_chr_rom()
    assert len(prg) == 16384
    assert len(chr_rom) == 8192

    header = bytes([
        0x4E, 0x45, 0x53, 0x1A,
        0x01, 0x01, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
    ])
    os.makedirs("web/roms", exist_ok=True)
    out_path = "web/roms/jamtendo-pinball.nes"
    with open(out_path, "wb") as f:
        f.write(header + prg + chr_rom)
    print(f"Built {out_path} ({len(header) + len(prg) + len(chr_rom)} bytes, Mapper 0 NROM-128)")


if __name__ == "__main__":
    main()
