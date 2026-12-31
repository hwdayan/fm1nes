#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES Underwater Shmup homebrew (v5):
  "Jamtendo: Yellow Submarine v5 — Demoscene Procedural Abyss" (web/roms/jamtendo-sub.nes)

v5 4K/16K Demoscene Procedural Art & Gameplay Overhaul:
  - Real-Time 6502 Procedural Reef & Coral Synthesizer (every streamed column evolves!):
      * Multi-octave undulating coral seabed terraces, stacked reef sculptures (staghorn coral,
        brain coral, glowing crystal geodes, blooming anemones, tube sponges, table coral,
        sunken amphorae/clams, swaying kelp forests) & shimmering diagonal sunlight caustics!
      * Kaleidoscopic 4-subpalette per-16x16 seabed mosaic attributes!
      * Monumental 256/256 sunken landmarks (Lighthouse, Crashed Airplane Wreck, Coral Arch,
        Pirate Galleon Shipwreck, Atlantis Temple, Smoking Volcano) embedded organically in reefs!
  - Live Demoscene Palette Morphing & Bioluminescent Color Cycling (safe VBlank palette blit!):
      * Evolves smoothly across 4 vibrant underwater color worlds (Tropical Rainbow Reef ->
        Bioluminescent Neon Abyss -> Golden Sunset Lagoon -> Royal Atlantis Prism) + shimmering
        crystal/caustic/lava accent cycling every 14 frames!
  - Procedural Evolving Sea Creatures (15 species):
      * Each creature spawns with procedural color/harmonic morph variation + bioluminescent pulse!
      * Squid (species #4) actively SPRAYS DARK PULSING INK CLOUDS toward the submarine!
  - Sunken Seabed Treasure Chests:
      * Treasure chests ALWAYS sink to the seabed floor (Y=176) — dive deep to scoop them up!
      * Cycles 5 Weapons [T] Torp / [S] 3-Spread / [M] Giant Missile / [O] Mini Helper Sub / [L] Searchlight
  - 3-Bar Charge Fuel + Super Weapon (B when full): Screen-clearing Shockwave Bomb + 4s Mega Laser!
  - 7-Fish High-Speed Shmup Formation Squadrons + 3,000-pt Giant Kraken Boss + 3 Contrasting OSTs!

Format: iNES 1.0, Mapper 0 (NROM-256: 32 KiB PRG-ROM + 8 KiB CHR-ROM = 40,976 bytes, Vertical Mirroring)
"""

import math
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
# 2. CHR-ROM ART: 256/256 MONUMENTAL BG + 15 FISH + BOSS + 5 WEAPONS + SQUADRON!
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
    h_px, w_px = len(grid), len(grid[0])
    assert h_px % 8 == 0 and w_px % 8 == 0
    tw, th = w_px // 8, h_px // 8
    idx = start_tile
    for ty in range(th):
        for tx in range(tw):
            rows = [grid[ty * 8 + y][tx * 8 : tx * 8 + 8] for y in range(8)]
            arr[idx] = encode_tile(rows)
            idx += 1
    return idx


def make_canvas(w, h):
    return [[0] * w for _ in range(h)]


def draw_px(c, x, y, v):
    x, y = int(round(x)), int(round(y))
    if 0 <= y < len(c) and 0 <= x < len(c[0]):
        c[y][x] = v


def draw_thick_line(c, x0, y0, x1, y1, r, v):
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
    for i in range(steps + 1):
        t = i / steps
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + 1:
                    draw_px(c, cx + dx, cy + dy, v)


def draw_poly_fill(c, pts, v):
    h, w = len(c), len(c[0])
    min_y = max(0, int(min(p[1] for p in pts)))
    max_y = min(h - 1, int(max(p[1] for p in pts)))
    n = len(pts)
    for y in range(min_y, max_y + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            for x in range(max(0, int(xs[k])), min(w, int(xs[k + 1]) + 1)):
                c[y][x] = v


def draw_coral_cluster(c, cx, cy, scale=1):
    branches = [
        (0, 0, -4 * scale, -7 * scale), (0, 0, 0, -9 * scale), (0, 0, 5 * scale, -6 * scale),
        (-2 * scale, -4 * scale, -6 * scale, -5 * scale), (2 * scale, -3 * scale, 6 * scale, -9 * scale),
    ]
    for x0, y0, x1, y1 in branches:
        draw_thick_line(c, cx + x0, cy + y0, cx + x1, cy + y1, 2, 3)
    for x0, y0, x1, y1 in branches:
        draw_thick_line(c, cx + x0, cy + y0, cx + x1, cy + y1, 1, 2)
    draw_px(c, cx, cy - 8 * scale, 2)


def add_outline_and_grime(c, seed=17):
    h, w = len(c), len(c[0])
    border = []
    for y in range(h):
        for x in range(w):
            if c[y][x] != 0:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if nx < 0 or nx >= w or ny < 0 or ny >= h or c[ny][nx] == 0:
                        border.append((x, y))
                        break
    for x, y in border:
        c[y][x] = 3
    s = seed
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            if c[y][x] == 1:
                r = (s >> 16) & 31
                if r == 0: c[y][x] = 3
                elif r == 1: c[y][x] = 2


def generate_monumental_plane_canvas():
    W, H = 96, 88
    c = make_canvas(W, H)
    draw_poly_fill(c, [(72, 34), (82, 4), (92, 6), (91, 14), (88, 17), (92, 23), (89, 44), (74, 46)], 1)
    draw_thick_line(c, 83, 8, 86, 38, 1, 2); draw_thick_line(c, 88, 10, 87, 36, 0, 3)
    draw_poly_fill(c, [(38, 48), (18, 16), (29, 13), (34, 21), (39, 19), (56, 44)], 1)
    draw_thick_line(c, 22, 18, 46, 44, 1, 2)
    draw_poly_fill(c, [(25, 29), (34, 26), (37, 35), (27, 38)], 1)
    draw_thick_line(c, 24, 28, 22, 40, 1, 3)
    draw_poly_fill(c, [(6, 76), (12, 62), (34, 50), (68, 38), (89, 36), (91, 47), (76, 59), (44, 74), (16, 84)], 1)
    draw_thick_line(c, 16, 62, 82, 39, 1, 2); draw_thick_line(c, 22, 70, 82, 46, 0, 3)
    draw_poly_fill(c, [(13, 64), (24, 58), (27, 63), (16, 69)], 2); draw_thick_line(c, 18, 61, 21, 66, 0, 3)
    for i in range(6):
        wx, wy = 35 + i * 7, 58 - int(i * 2.5)
        draw_poly_fill(c, [(wx, wy), (wx + 4, wy - 1), (wx + 4, wy + 4), (wx, wy + 5)], 3)
        draw_px(c, wx + 1, wy + 1, 2)
    draw_poly_fill(c, [(46, 63), (56, 58), (60, 65), (50, 71)], 3)
    draw_thick_line(c, 49, 62, 57, 66, 0, 0); draw_thick_line(c, 53, 59, 55, 68, 0, 3)
    draw_thick_line(c, 8, 74, 2, 60, 1, 2); draw_thick_line(c, 8, 76, 4, 86, 1, 2)
    draw_poly_fill(c, [(0, 87), (0, 79), (14, 73), (32, 75), (52, 70), (74, 76), (95, 81), (95, 87)], 1)
    for rx, ry in [(10, 81), (26, 82), (48, 78), (64, 82), (82, 83)]:
        draw_thick_line(c, rx, ry, rx + 5, ry + 1, 1, 2)
    draw_coral_cluster(c, 42, 48, 1); draw_coral_cluster(c, 68, 39, 1)
    draw_coral_cluster(c, 22, 78, 1); draw_coral_cluster(c, 78, 76, 1)
    for kx, ky0, kh in [(20, 22, 16), (30, 35, 14), (86, 45, 22)]:
        for dy in range(kh):
            draw_px(c, kx + int(math.sin(dy * 0.45) * 1.5), ky0 + dy, 2)
    add_outline_and_grime(c, seed=42)
    return c


def generate_monumental_ship_canvas():
    W, H = 104, 96
    c = make_canvas(W, H)
    draw_thick_line(c, 52, 6, 54, 66, 2, 1); draw_thick_line(c, 51, 8, 53, 64, 0, 2)
    draw_thick_line(c, 28, 28, 33, 72, 1, 1)
    draw_poly_fill(c, [(44, 16), (62, 16), (60, 23), (46, 23)], 1); draw_thick_line(c, 45, 17, 61, 17, 0, 2)
    draw_thick_line(c, 32, 29, 74, 23, 1, 1); draw_thick_line(c, 36, 46, 72, 41, 1, 1)
    draw_thick_line(c, 14, 42, 40, 38, 1, 1)
    draw_poly_fill(c, [(35, 30), (71, 25), (68, 40), (60, 37), (56, 43), (45, 39), (38, 44)], 2)
    draw_poly_fill(c, [(46, 31), (51, 31), (50, 35), (46, 35)], 0)
    draw_poly_fill(c, [(61, 29), (65, 29), (64, 33), (60, 32)], 0)
    draw_poly_fill(c, [(16, 43), (38, 40), (35, 53), (26, 49), (20, 56)], 2)
    draw_poly_fill(c, [(53, 5), (68, 7), (64, 10), (69, 13), (53, 13)], 2)
    draw_thick_line(c, 4, 60, 24, 68, 2, 1)
    draw_poly_fill(c, [(12, 66), (22, 62), (46, 61), (68, 57), (76, 47), (98, 44), (96, 66), (86, 84), (62, 92), (24, 92), (14, 82)], 1)
    draw_thick_line(c, 77, 47, 97, 45, 1, 2)
    for wx in (80, 86, 92):
        draw_poly_fill(c, [(wx, 52), (wx + 4, 52), (wx + 4, 58), (wx, 58)], 2); draw_px(c, wx + 2, 55, 3)
    draw_thick_line(c, 16, 66, 74, 61, 1, 2)
    for py in (71, 77, 83):
        draw_thick_line(c, 18, py, 86, py - 4, 0, 3)
    for cx in (26, 38, 66, 78):
        cy = 72 - int((cx - 26) * 0.08)
        draw_poly_fill(c, [(cx, cy), (cx + 5, cy), (cx + 5, cy + 5), (cx, cy + 5)], 3); draw_px(c, cx + 2, cy + 2, 0)
    draw_poly_fill(c, [(46, 68), (62, 65), (60, 82), (44, 83)], 3)
    draw_poly_fill(c, [(48, 70), (59, 68), (58, 80), (47, 80)], 0)
    for rx in (50, 54, 58):
        draw_thick_line(c, rx, 69, rx, 80, 0, 1)
    draw_poly_fill(c, [(0, 95), (0, 85), (18, 78), (36, 84), (66, 86), (88, 80), (103, 86), (103, 95)], 1)
    for rx, ry in [(10, 88), (28, 89), (54, 90), (78, 87), (94, 90)]:
        draw_thick_line(c, rx, ry, rx + 6, ry + 1, 1, 2)
    draw_coral_cluster(c, 16, 79, 1); draw_coral_cluster(c, 72, 58, 1); draw_coral_cluster(c, 91, 81, 1)
    for kx, ky0, kh in [(10, 62, 16), (70, 26, 18), (34, 48, 14)]:
        for dy in range(kh):
            draw_px(c, kx + int(math.sin(dy * 0.45) * 1.5), ky0 + dy, 2)
    add_outline_and_grime(c, seed=99)
    return c


def pack_canvas_dedup(canvas, bg_tiles, next_idx, max_tiles=0xEB):
    h_px, w_px = len(canvas), len(canvas[0])
    tw, th = w_px // 8, h_px // 8
    seen = {bytes(16): 0x00}
    for i in range(1, next_idx):
        if bg_tiles[i] not in seen:
            seen[bg_tiles[i]] = i
    tile_map = [[0] * tw for _ in range(th)]
    for ty in range(th):
        for tx in range(tw):
            rows = ["".join("." if canvas[ty * 8 + y][tx * 8 + x] == 0 else str(canvas[ty * 8 + y][tx * 8 + x]) for x in range(8)) for y in range(8)]
            enc = encode_tile(rows)
            if enc in seen:
                tile_map[ty][tx] = seen[enc]
            elif next_idx < max_tiles:
                bg_tiles[next_idx] = enc
                seen[enc] = next_idx
                tile_map[ty][tx] = next_idx
                next_idx += 1
            else:
                best_i, best_d = 0, 999
                for idx_c in range(0x1B, max_tiles):
                    d = sum(bin(enc[k] ^ bg_tiles[idx_c][k]).count("1") for k in range(16))
                    if d < best_d:
                        best_d, best_i = d, idx_c
                tile_map[ty][tx] = best_i
    return tile_map, next_idx


# --- 32x32 GIANT KRAKEN KING BOSS ---
ART_BOSS_KRAKEN = [
    "...........33...33...33.........","..........3223.3223.3223........","..........32223222232223........","..........32222222222223........",
    ".........3333333333333333.......",".......33111111111111111133.....",".....331112211111111111111133...","....31112221111111111111111113..",
    "...3111221111111111111111111113.","..311111111111111111111111111113","..311133331111111113333111111113","..311322223111111132222311111113",
    "..311323323111111132332311111113","..311323323111111132332311111113","..311133331111111113333111111113","...3111111111333311111111111113.",
    "....31111111322223111111111113..",".....331111113333111111111133...",".....31133111111111111331113....","...33113.31133111133113.31133...",
    "..31113..3113.3113.3113..31113..",".31123..3113..3113..3113..32113.","31123...3123..3123..3213...32113","3113....3113..3113..3113....3113",
    ".33....3113...3113...3113....33.","......3123....3123....3213......","......3113....3113....3113......",".......33....3113......33.......",
    ".............3123...............","..............33................","................................","................................",
]

# --- 16x16 1-UP APPLE & 16x16 WEAPON TREASURE CHEST ---
ART_APPLE_16 = [
    ".......333......","......32233.....",".....3233223....","...3333333333...",
    "..311111111113..",".31122111111113.",".31221111111113.",".31113311133113.",
    ".31113311133113.",".31111113111113.","..311111111113..","..311111111113..",
    "...3111111113...","....33111133....","......3333......","................",
]

ART_CHEST_16 = [
    "................","..333333333333..",".32222222222223.","3211122222211123",
    "3211112222111123","3333332222333333","3111132332311113","3111132222311113",
    "3111113333111113","3222222222222223","3111111111111113","3112111111112113",
    "3111111111111113",".33333333333333.","................","................",
]

# --- ALL 15 SEA CREATURES ---
ART_C0_JELLY = ["....33333333....","..331111111133..",".31122111111113.",".31221111111113.","3111133113311113","3111133113311113","3111111111111113",".33333333333333.","..313.313.313...",".313..313..313..","..313.313.313...","...313.313.313..","..313..313..313.",".313..313..313..","..3....3....3...","................"]
ART_C1_OCTOPUS = ["....33333333....","..331112211133..",".31111111111113.",".31111111111113.",".31122111221113.",".31233112331113.","..311111111113..","..331113311133..",".31133111133113.","3113.311113.3113","313..313313..313",".3..313..313..3.","...313....313...","..313..33..313..","...3..3113..3...","......3333......"]
ART_C2_SHARK = ["...........333..........","..........31113.........",".........311113.........","........3111113......33.",".....333111111133...313.","...33111111111111333113.",".3311123111111111111113.","3111113311111111111113..","322222222222221111113...",".332323232222222111113..","...33333222222222111113.","........333222233...313.","..........31113......33.","...........333..........","........................","........................"]
ART_C3_WHALE = ["......2..2......................",".....2.22.2.....................",".......22.......................","....33333333333333333...........","..331111111111111111133.....333.",".311111111111111111111133..31113","3111221111111111111111111331113.","311233111111111111111111111113..","31111111111111111111111111113...","322222222222222221111111111113..",".322322322322322221111111111113.","..332222222222222233331111131113","....33333333333333....3333..333.","...........31113................","............333.................","................................"]
ART_C4_SQUID = ["................","...........33...",".........33113..",".......33112113.",".....33111111113","....311231111113",".33311133111113.","31131111111113..",".33311133111113.","....311231111113",".....33111111113",".......33111113.",".........33113..","...........33...","................","................"]
ART_C5_MANTA = [".........333............","........31113...........",".......3112113..........","......311111113.........","....331111111113........","..331111111111113.......",".3112311111111111333333.","311111111111111111111113",".3112311111111111333333.","..331111111111113.......","....331111111113........","......311111113.........",".......3112113..........","........31113...........",".........333............","........................"]
ART_C6_SCHOOL = ["................","..333....3......",".31213..313.....","31311133113.....",".31113..33......","..333...........","................","........333...3.",".......31213.313","......3131113113",".......31113.33.","..333...333.....",".31213..3.......","3131113313......",".31113..3.......","..333..........."]
ART_C7_PUFFER = ["....3..3..3.....","...313313313....",".3311111111133..","311122111111113.",".312331111111133","3111111111111113",".31111122211113.","3111112222211113",".311112222211133","3111111222111113",".31111111111113.","..331111111133..","...313313313....","....3..3..3.....","................","................"]
ART_C8_BUTTERFLY = ["....33333.......","..331212133..33.",".313121211133113","3111121211111113","3111121211111113",".311121211133113","..331212133..33.","....33333......."]
ART_C9_TURTLE = ["................","......333333....","....3312112133..","...311112111113.",".33312111121113.","3131311211112113","3111333333333333",".33322222222223.","....3322222233..","...3113....3113.","..3113......3113","...33........33.","................","................","................","................"]
ART_C10_CRAB = [".33..3....3..33.","3113313333133113",".31311111111313.","..311321123113..",".31111111111113.","3133111111113313","3.3.33333333.3.3","..3..3....3..3.."]
ART_C11_SEAHORSE = ["..3333..",".311213.","33131113","3111113.",".331113.","..312133","..312113","..312113","..312133","...3113.","...3113.","..3113..",".3113...",".313.3..","..333...","........"]
ART_C12_EEL = ["..3333..........3333....",".3121133......33121133..","3131121133..331121112133","311111121133112111111113",".3331111121121111331113.","....3311112211133..333..","......333333333.........","........................"]
ART_C13_STARFISH = [".......33.......","......3113......",".....312213.....",".....311113.....",".33331111113333.","3111113113111113",".31111311311113.","..311111111113..","...3111331113...","...3111111113...","..311113311113..","..31113..31113..",".31113....31113.",".3333......3333.","................","................"]
ART_C14_DOLPHIN = ["...........333..........","..........31113.........",".......33311113.........",".....331111111133.......","...3311111111111133..33.",".33111321111111111133113","31111111111111111111113.",".333222222221111111113..","....332222222211111113..","......33322223311111113.",".........3113...33...33.","..........33............","........................","........................","........................","........................"]

CREATURE_SPECS = [
    (ART_C0_JELLY,     2, 2, 2, 0x0088, 3, 1, 2),
    (ART_C1_OCTOPUS,   2, 2, 2, 0x00A8, 3, 1, 3),
    (ART_C2_SHARK,     3, 2, 1, 0x01C8, 3, 2, 5),
    (ART_C3_WHALE,     4, 2, 1, 0x0078, 0, 2, 6),
    (ART_C4_SQUID,     2, 2, 2, 0x0120, 2, 1, 3),
    (ART_C5_MANTA,     3, 2, 1, 0x00E8, 4, 2, 4),
    (ART_C6_SCHOOL,    2, 2, 0, 0x0180, 6, 1, 3),
    (ART_C7_PUFFER,    2, 2, 0, 0x0098, 3, 1, 3),
    (ART_C8_BUTTERFLY, 2, 1, 0, 0x0140, 6, 1, 2),
    (ART_C9_TURTLE,    2, 2, 3, 0x00C8, 7, 1, 3),
    (ART_C10_CRAB,     2, 1, 2, 0x0118, 7, 1, 2),
    (ART_C11_SEAHORSE, 1, 2, 0, 0x0090, 1, 1, 3),
    (ART_C12_EEL,      3, 1, 3, 0x0198, 6, 1, 4),
    (ART_C13_STARFISH, 2, 2, 2, 0x00D8, 1, 1, 2),
    (ART_C14_DOLPHIN,  3, 2, 1, 0x01A8, 5, 1, 4),
]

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
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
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


TILE_SP_BOSS   = 0xA0  # 4x4 = 16 tiles ($A0..$AF)
TILE_SP_ORB    = 0xB0
TILE_SP_BHP    = 0xB1
TILE_SP_FUEL_E = 0xB2  # Empty fuel cell
TILE_SP_FUEL_F = 0xB3  # Lit full fuel cell (⚡)
TILE_SP_CHEST  = 0xB4  # 2x2 = 4 tiles ($B4..$B7)
TILE_SP_SPREAD = 0xB8  # 3-Way Spread glowing star orb
TILE_SP_MIS_L  = 0xB9  # Giant Heavy Missile tail + rocket flame
TILE_SP_MIS_R  = 0xBA  # Giant Heavy Missile warhead nose
TILE_SP_MINI   = 0xBB  # Autonomous Mini Helper Sub (8x8!)
TILE_SP_BEAM_T = 0xBC  # Searchlight cone top-half glow
TILE_SP_BEAM_B = 0xBD  # Searchlight cone bottom-half glow
TILE_SP_LASER  = 0xBE  # Giant Piercing Mega Laser segment
TILE_SP_BOOM   = 0xBF  # Bomb shockwave / sparkle ring
TILE_SP_SQD0   = 0xC0  # High-speed squadron fish frame 0
TILE_SP_SQD1   = 0xC1  # High-speed squadron fish frame 1
TILE_SP_INK    = 0xC2  # Dark bubbling Squid Ink Cloud!


def build_chr_rom():
    bg = [bytes(16)] * 256
    sp = [bytes(16)] * 256

    # --- BG TILES (256/256 MAXED — RICH DEMOSCENE PROCEDURAL REEF VOCABULARY!) ---
    # 0x01: Silky translucent diagonal underwater sunlight caustic beam (soft color 1 only — keeps HUD razor sharp!)
    bg[0x01] = encode_tile(["..11....",".11.....","11......","1.......",".....11.","....11..","...11...","..11...."])
    # 0x02: Craggy mosaic coral-limestone reef block (organic multi-layered strata)
    bg[0x02] = encode_tile(["33333333","32211323","31113213","31331113","33222333","32113123","31131113","33333333"])
    # 0x03: Glowing crystal geode / pearl-inlaid reef stone (pulses with palette cycle!)
    bg[0x03] = encode_tile(["33333333","31222113","32212213","31222123","31121223","31212213","31112113","33333333"])
    # 0x04: Lush swaying giant kelp stem
    bg[0x04] = encode_tile(["...323..","..3213..",".31213..","..3123..","...3213.","...3123.","..3213..","...323.."])
    # 0x05: Feathered sea-fan / coral fern frond
    bg[0x05] = encode_tile([".23.32..","3123213.",".32323..","..3123..",".321323.","32131213","..3213..","...33..."])
    bg[0x06] = encode_tile(["33333333","32211111","32211111","32211111","33333333",".3221111",".3221111",".3221111"])
    bg[0x07] = encode_tile(["33333333","11111113","11111113","11111113","33333333","1111113.","1111113.","1111113."])
    bg[0x08] = encode_tile([".3221111"] * 8)
    bg[0x09] = encode_tile(["1111113."] * 8)
    bg[0x0A] = encode_tile(["....33..","...3213.",".332213.","3212113.",".311113.","..32113.","...3113.","....3333"])
    bg[0x0B] = encode_tile(["..33....",".3123...",".312233.",".3112123",".311113.",".31123..",".3113...","3333...."])
    bg[0x0C] = encode_tile(["..333333",".3212121",".3121212","32121233","31212300","32121302","31212300","32121233"])
    bg[0x0D] = encode_tile(["333333..","2121213.","1212123.","33212123","00312123","00321213","00312123","33212123"])
    bg[0x0E] = encode_tile(["31212121","32121233","31212300","32121302",".3121300",".3212300","..312300","..333333"])
    bg[0x0F] = encode_tile(["12121213","33212123","00312123","00321213","0031213.","0032123.","003213..","333333.."])
    # 0x10: Intricate labyrinth brain-coral dome
    bg[0x10] = encode_tile(["..3333..",".322223.","32133123","31322313","32131213","31313123","32112113","33333333"])
    # 0x11: Stacked seabed shells, pebbles & fossil rubble crust
    bg[0x11] = encode_tile(["33333333","22123221","12312123","33133313","31223123","31132113","33333333","32113123"])
    # 0x12: Shimmering surface ocean wave foam
    bg[0x12] = encode_tile(["2222....",".1111222","........","........","........","........","........","........"])
    # 0x13: Tall branching staghorn coral (left cluster)
    bg[0x13] = encode_tile(["..33....",".3213.33",".3213321","..311311","...31111","..321111","..311111",".3311111"])
    # 0x14: Tall branching staghorn coral (right cluster)
    bg[0x14] = encode_tile(["....33..","33.3123.","1233123.","113113..","11113...","111123..","111113..","1111133."])
    # 0x15: Blooming glowing sea anemone (radiant tentacles!)
    bg[0x15] = encode_tile(["2.2..2.2",".323323.","32122123",".311113.","..3223..",".311113.",".312213.","..3333.."])
    # 0x16: Stacked tube-sponge cluster
    bg[0x16] = encode_tile([".323.323",".313.313","32133213","31133113","31233123","31133113","31133113","33333333"])
    # 0x17: Radiant abyssal crystal spire cluster!
    bg[0x17] = encode_tile(["...23...","..3213..",".321232.","32121313","31211313","31121113","31111113","33333333"])
    # 0x18: Table coral / mushroom reef canopy
    bg[0x18] = encode_tile([".333333.","32222223","31212123","33333333","..3213..","..3123..","..3213..","..3213.."])
    # 0x19: Sea-whip / ornate coral pillar stalk
    bg[0x19] = encode_tile(["..3213..",".32123..","..3123..","..3213..","..3123..","..3213..",".31213..","..3213.."])
    # 0x1A: Ancient sunken amphora / giant pearl clam!
    bg[0x1A] = encode_tile(["..3333..",".321123.","31222213","31233213","33122133",".311113.",".312213.","..3333.."])

    next_bg = 0x1B
    plane_map, next_bg = pack_canvas_dedup(generate_monumental_plane_canvas(), bg, next_bg, 0xEB)
    ship_map, next_bg = pack_canvas_dedup(generate_monumental_ship_canvas(), bg, next_bg, 0xEB)

    # 21 Monumental Lighthouse / Atlantis Temple / Smoking Volcano / Coral Arch tiles (0xEB..0xFF)
    bg[0xEB] = encode_tile(["32222222","32222222","32222222","33333333","31111111","31111311","31111111","33333333"])
    bg[0xEC] = encode_tile(["22222223","22222223","22232223","33333333","11111113","11111113","11311113","33333333"])
    bg[0xED] = encode_tile(["32233322","32330332","32300032","33300033","31300031","31330331","31133311","33333333"])
    bg[0xEE] = encode_tile(["33333333","32.32.32","32.32.32","33333333","31111111","32222222","33333333",".3111111"])
    bg[0xEF] = encode_tile(["33333333","23.23.23","23.23.23","33333333","11111113","22222223","33333333","1111113."])
    bg[0xF0] = encode_tile(["33333333","32230032","32030032","32032032","32000032","32300332","32233222","33333333"])
    bg[0xF1] = encode_tile(["...33...","..3213..",".321113.","32111113","31111113","33333333","32222223","33333333"])
    bg[0xF2] = encode_tile(["......33","....3322","..332211","33221111","32111131","31111111","33333333","32222222"])
    bg[0xF3] = encode_tile(["..3333..",".322223.","32133123","31322313","31322313","31133113","33333333","22222222"])
    bg[0xF4] = encode_tile(["33......","2233....","112233..","11112233","13111123","11111113","33333333","22222223"])
    bg[0xF5] = encode_tile(["32132132","32132132","32132132","32133132","32132132","32132132","32132132","32132132"])
    bg[0xF6] = encode_tile(["13213213","13213213","13233213","13213213","13213213","13213213","13213213","13213213"])
    bg[0xF7] = encode_tile(["..33....",".3213.33","32113321","32132132","32132132","32132132","32132132","32132132"])
    bg[0xF8] = encode_tile(["......33",".....321","....3211","...32131","..321111",".3211311","32111111","31131111"])
    bg[0xF9] = encode_tile(["33......","123.....","1123....","13123...","111123..","1131123.","11111123","11113113"])
    bg[0xFA] = encode_tile(["11131111","12111131","11113111","31111121","11311111","11112131","13111111","11131121"])
    bg[0xFB] = encode_tile(["..22.22.",".322222.","32122111","31112111","31311111","31111311","31111111","31131111"])
    bg[0xFC] = encode_tile([".22.22..",".222223.","11122123","11121113","11111313","11311113","11111113","11113113"])
    bg[0xFD] = encode_tile(["..222...",".22122..","..12222.","...2212.","..222...",".21222..","..221...","...2...."])
    bg[0xFE] = encode_tile(["32111111","31111111","31111211","31113333","3113....","313.....","33......","3......."])
    bg[0xFF] = encode_tile(["11111123","11111113","11211113","33331113","....3113",".....313","......33",".......3"])

    # --- SPRITE TILES ---
    sp[0x00] = encode_tile(["......33",".....311",".....313","....3313","...31111",".2311111","22311300","22311300"])
    sp[0x01] = encode_tile(["3.......","13......","........","33......","1133....","111133..","1111123.","11111223"])
    sp[0x02] = encode_tile(["22311300",".2311111","...31111","....3222",".....333","........","........","........"])
    sp[0x03] = encode_tile(["11111223","1111123.","111133..","2223....","333.....","........","........","........"])
    sp[0x04] = encode_tile(["......33",".....311",".....313","....3313","...31111","..311111",".2311300","22311300"])
    sp[0x05] = encode_tile([".2311300","..311111","...31111","....3222",".....333","........","........","........"])
    assert slice_meta(ART_APPLE_16, sp, 0x06) == 0x0A
    sp[0x0A] = encode_tile(["..3333..",".312213.","31221113","31211113","31211113","31111113",".311113.","..3333.."])
    sp[0x0B] = encode_tile(["...33...","..3213..","..3213..","..3213..","..3213..","..3113..","..3113..","...33..."])
    sp[0x0C] = encode_tile(["..3333..",".322113.","32211113","32111113","31111113",".311113.","..3333..","........"])
    sp[0x0D] = encode_tile([".333....","32113...","31113...",".333....","........","........","........","........"])
    sp[0x0E] = encode_tile(["........",".33..33.","31233113","31111113",".311113.","..3113..","...33...","........"])

    for ch in FONT_5X7:
        sp[ord(ch)] = make_font_tile(ch)

    base_tiles = []
    cur = 0x60
    for art, tw, th, *_ in CREATURE_SPECS:
        base_tiles.append(cur)
        cur = slice_meta(art, sp, cur)
    assert cur <= TILE_SP_BOSS

    assert slice_meta(ART_BOSS_KRAKEN, sp, TILE_SP_BOSS) == 0xB0
    sp[TILE_SP_ORB]    = encode_tile(["..3333..",".312213.","31221113","31111113","31111113",".311113.","..3333..","........"])
    sp[TILE_SP_BHP]    = encode_tile(["........","33333333","32222223","31111113","31111113","33333333","........","........"])
    # Fuel Gauge Pips (Empty / Full glowing lightning cell!)
    sp[TILE_SP_FUEL_E] = encode_tile(["..3333..",".3....3.",".3....3.",".3....3.",".3....3.",".3....3.","..3333..","........"])
    sp[TILE_SP_FUEL_F] = encode_tile(["..3333..",".322213.",".322113.",".321213.",".311223.",".312223.","..3333..","........"])
    # Floating 16x16 Weapon Treasure Chest ($B4..$B7)
    assert slice_meta(ART_CHEST_16, sp, TILE_SP_CHEST) == 0xB8
    # 3-Way Spread Star Pellet ($B8)
    sp[TILE_SP_SPREAD] = encode_tile(["...22...","..2112..",".212212.","21222212",".212212.","..2112..","...22...","........"])
    # Giant Heavy Missile (16x8 = $B9 tail flame + $BA warhead nose!)
    sp[TILE_SP_MIS_L]  = encode_tile(["...33333","22311111","12322222","22311111","12311111","22311111","...33333","........"])
    sp[TILE_SP_MIS_R]  = encode_tile(["3333....","111133..","2222213.","11111123","11111123","1111113.","333333..","........"])
    # Autonomous Mini Helper Sub (8x8 = $BB!)
    sp[TILE_SP_MINI]   = encode_tile(["...33...","..3113..",".311113.","23121113","23111113",".311113.","..3333..","........"])
    # Searchlight Cone Glow Beams ($BC top cone, $BD bottom cone)
    sp[TILE_SP_BEAM_T] = encode_tile(["......22","....2212","..221121","22112112","11211211","21121121","11211211","21121121"])
    sp[TILE_SP_BEAM_B] = encode_tile(["21121121","11211211","21121121","11211211","22112112","..221121","....2212","......22"])
    # Giant Piercing Mega Laser Beam ($BE)
    sp[TILE_SP_LASER]  = encode_tile(["11111111","22222222","22222222","22222222","22222222","22222222","11111111","........"])
    # Bomb Shockwave / Sparkle Ring ($BF)
    sp[TILE_SP_BOOM]   = encode_tile(["..2222..",".21..12.","21.22.12","2.2..2.2","2.2..2.2","21.22.12",".21..12.","..2222.."])
    # High-Speed Shmup Formation Squadron Fish (2-frame tail wiggle!)
    sp[TILE_SP_SQD0]   = encode_tile(["..333...",".31213.3","31311131","31111113",".31113.3","..333...","........","........"])
    sp[TILE_SP_SQD1]   = encode_tile(["..333...",".31213..","31311133","31111113",".31113..","..333...","........","........"])
    # Dark Bubbling Squid Ink Cloud ($C2 — menacing dark core with swirling ink tendrils!)
    sp[TILE_SP_INK]    = encode_tile(["..333...",".333333.","33313333","33133313","33333333",".333133.","..3333.3","3..33..."])

    return b"".join(bg) + b"".join(sp), base_tiles, plane_map, ship_map


# ==============================================================================
# 3. 6 TOWERING 16-TILE BIOME CHUNKS (IDENTICAL TO v3 256/256!)
# ==============================================================================
def build_biome_chunks(plane_map, ship_map):
    chunks_tiles, chunks_attrs = [], []
    for cid in range(6):
        grid = [[0x00] * 16 for _ in range(30)]
        quad = [[0] * 8 for _ in range(15)]

        def put(x, y, t):
            if 0 <= x < 16 and 0 <= y < 30: grid[y][x] = t
        def pal_rect(x0, y0, w, h, p):
            for y in range(y0, y0 + h):
                for x in range(x0, x0 + w):
                    if 0 <= x < 16 and 0 <= y < 30: quad[y >> 1][x >> 1] = p
        def put_tilemap(x0, y0, tmap):
            for dy, row in enumerate(tmap):
                for dx, tid in enumerate(row):
                    if tid != 0: put(x0 + dx, y0 + dy, tid)

        for x in range(0, 16, 2): put(x, 1, 0x12)
        # Silky airy diagonal sunlight caustics below HUD (rows 4..10)
        for x in range(16):
            if (x & 3) < 2:
                cy = 4 + ((x + cid * 3) & 5)
                if grid[cy][x] == 0: put(x, cy, 0x01)
                if cy + 1 < 11 and grid[cy + 1][x] == 0 and (x & 1) == 0: put(x, cy + 1, 0x01)

        # Dazzling multi-layered mosaic reef seabed (rows 26..29) + undulating coral terraces!
        for x in range(16):
            wx = cid * 16 + x
            put(x, 26, [0x11, 0x10, 0x03, 0x11][(wx + (wx >> 1)) & 3])
            put(x, 27, 0x03 if ((wx * 3 + 1) % 5 == 0) else 0x02)
            put(x, 28, 0x11 if ((wx * 5 + 2) % 4 == 0) else 0x02)
            put(x, 29, 0x03 if ((wx + 2) % 3 == 0) else 0x02)
        # Vibrant 4-palette alternating reef seabed mosaic!
        for x in range(0, 16, 2):
            p_top = ((cid * 3 + (x >> 1)) & 3)
            p_bot = ((cid * 2 + (x >> 1) + 1) & 3)
            pal_rect(x, 26, 2, 2, p_top if p_top != 0 else 3)
            pal_rect(x, 28, 2, 2, p_bot if p_bot != 0 else 1)

        if cid == 0:
            put(2, 20, 0x0A); put(3, 20, 0x0B); put(2, 21, 0x0A); put(3, 21, 0x0B); pal_rect(2, 20, 2, 2, 2)
            put(2, 22, 0x0C); put(3, 22, 0x0D); put(2, 23, 0x0C); put(3, 23, 0x0D)
            put(2, 24, 0x0E); put(3, 24, 0x0F); put(2, 25, 0x0E); put(3, 25, 0x0F); pal_rect(2, 22, 2, 4, 1)
            put(0, 25, 0x16); put(1, 24, 0x13); put(1, 25, 0x17)
            put(5, 25, 0x15); put(6, 24, 0x13); put(7, 24, 0x14); put(6, 25, 0x16); put(7, 25, 0x17); pal_rect(4, 24, 4, 2, 3)
            put(10, 13, 0xF1); put(11, 13, 0xF1); put(10, 14, 0xF0); put(11, 14, 0xF0)
            put(10, 15, 0xEE); put(11, 15, 0xEF)
            for ly in range(16, 26):
                put(10, ly, 0xED if ly in (18, 22) else 0xEB); put(11, ly, 0xEC)
            pal_rect(10, 12, 2, 4, 3); pal_rect(10, 16, 2, 10, 1)
            put(9, 25, 0x16); put(12, 24, 0x13); put(13, 24, 0x14); put(12, 25, 0x17)
            for s in range(7): put(14, 25 - s, 0x04)
            pal_rect(12, 20, 4, 6, 2)
        elif cid == 1:
            put_tilemap(2, 16, plane_map)
            pal_rect(2, 16, 12, 10, 0); pal_rect(4, 16, 4, 4, 2); pal_rect(2, 24, 12, 3, 1); pal_rect(10, 20, 4, 4, 3)
            for s in range(6): put(0, 25 - s, 0x04)
            for s in range(5): put(15, 25 - s, 0x04)
            pal_rect(0, 20, 2, 6, 2); pal_rect(14, 20, 2, 6, 2)
        elif cid == 2:
            put(1, 18, 0xF8); put(2, 17, 0xF8); put(3, 16, 0xF8)
            for y in range(19, 26): put(1, y, 0xFA); put(2, y, 0xFA)
            put(3, 17, 0xFA); put(3, 18, 0xFE)
            for x in range(4, 9):
                put(x, 15, 0x10 if (x % 2 == 0) else 0xFA); put(x, 16, 0xFA)
            put(4, 17, 0xFE); put(8, 17, 0xFF)
            put(9, 16, 0xF9); put(10, 17, 0xF9); put(11, 18, 0xF9)
            put(9, 17, 0xFA); put(9, 18, 0xFF)
            for y in range(19, 26): put(10, y, 0xFA); put(11, y, 0xFA)
            put(4, 14, 0x13); put(5, 14, 0x14); put(6, 14, 0x15); put(7, 14, 0x17)
            put(4, 25, 0x16); put(5, 24, 0x13); put(6, 24, 0x14); put(7, 25, 0x1A)
            pal_rect(0, 14, 12, 12, 1); pal_rect(4, 14, 4, 2, 3); pal_rect(4, 24, 4, 2, 3)
            put(13, 17, 0x02); put(14, 17, 0x03); put(15, 17, 0x02); pal_rect(12, 16, 4, 2, 3)
            for vy in range(5, 17): put(14, vy, 0x05)
            pal_rect(14, 4, 2, 12, 2)
            put(13, 25, 0x16); put(14, 24, 0x13); put(15, 24, 0x14); put(15, 25, 0x17); pal_rect(12, 24, 4, 2, 1)
        elif cid == 3:
            put_tilemap(1, 15, ship_map)
            pal_rect(2, 15, 10, 6, 0); pal_rect(2, 19, 4, 4, 2); pal_rect(0, 21, 14, 6, 1); pal_rect(10, 19, 4, 4, 3)
            put(14, 25, 0x1A); put(15, 25, 0x15); pal_rect(14, 24, 2, 2, 3)
        elif cid == 4:
            put(4, 14, 0xF2); put(5, 14, 0xF3); put(6, 14, 0xF4)
            put(3, 15, 0xF2); put(4, 15, 0xFA); put(5, 15, 0xF3); put(6, 15, 0xFA); put(7, 15, 0xF4)
            for x in range(2, 9): put(x, 16, 0x03 if x == 5 else 0x02)
            for y in range(17, 26):
                put(2, y, 0xF5); put(3, y, 0xF6); put(7, y, 0xF5); put(8, y, 0xF6)
            put(10, 20, 0xF7); put(11, 21, 0xF7)
            for y in range(21, 26): put(10, y, 0xF5)
            for y in range(22, 26): put(11, y, 0xF6)
            pal_rect(2, 14, 10, 12, 0)
            put(4, 25, 0x16); put(5, 25, 0x1A); put(6, 25, 0x17); put(5, 24, 0x15); pal_rect(4, 24, 4, 2, 3)
            for s in range(8): put(1, 25 - s, 0x04)
            for s in range(6): put(13, 25 - s, 0x04)
            pal_rect(0, 18, 2, 8, 2); pal_rect(12, 20, 4, 6, 2)
            put(14, 24, 0x13); put(15, 24, 0x14); put(14, 25, 0x16); put(15, 25, 0x17); pal_rect(14, 24, 2, 2, 1)
        else:
            put(4, 9, 0xFD); put(5, 10, 0xFD); put(6, 11, 0xFD)
            put(4, 12, 0xFD); put(5, 13, 0xFD); put(4, 14, 0xFD); put(5, 14, 0xFD); pal_rect(4, 8, 4, 8, 0)
            put(4, 15, 0xFB); put(5, 15, 0xFC); pal_rect(4, 14, 2, 2, 3)
            for i in range(1, 11):
                y = 15 + i; lx = max(0, 4 - (i // 2)); rx = min(9, 5 + (i // 2))
                put(lx, y, 0xF8); put(rx, y, 0xF9)
                for fx in range(lx + 1, rx): put(fx, y, 0xFA)
            pal_rect(0, 16, 10, 10, 1)
            put(1, 25, 0x16); put(8, 24, 0x13); put(9, 24, 0x14); put(9, 25, 0x17)
            put(11, 19, 0x06); put(12, 19, 0x07)
            for y in range(20, 26): put(11, y, 0x08); put(12, y, 0x09)
            for s in range(8): put(14, 25 - s, 0x04)
            for s in range(5): put(15, 25 - s, 0x04)
            pal_rect(10, 18, 6, 8, 2)

        # Organic procedural coral reef terrace & stacked accretion pass on initial biome chunks!
        # Only paints into empty water (0x00), wrapping all monumental landmarks in lush colorful reefs!
        for x in range(16):
            wx = cid * 16 + x
            # Multi-octave reef terrace height (0..3 tiles above row 26)
            th = int(round(1.4 + math.sin(wx * 0.42) * 1.1 + math.cos(wx * 0.89 + cid) * 0.7))
            th = max(0, min(3, th))
            top_y = 26 - th
            for y in range(top_y, 26):
                if grid[y][x] == 0x00:
                    if y == top_y:
                        grid[y][x] = [0x11, 0x10, 0x18, 0x03][(wx + cid) & 3]
                    else:
                        grid[y][x] = 0x03 if ((wx + y) % 3 == 0) else 0x02
            # Stack colorful corals, sea-fans, glowing crystals, anemones & sunken amphorae above!
            kind = (wx * 3 + cid * 5) & 7
            y0 = top_y - 1
            if 18 <= y0 < 26 and grid[y0][x] == 0x00:
                if kind == 0:
                    for k, tl in enumerate((0x04, 0x05, 0x04)):
                        if grid[y0 - k][x] == 0x00: grid[y0 - k][x] = tl
                elif kind == 1:
                    grid[y0][x] = 0x16
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x13
                elif kind == 2:
                    grid[y0][x] = 0x17
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x15
                elif kind == 3:
                    grid[y0][x] = 0x19
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x18
                elif kind == 4:
                    grid[y0][x] = 0x1A
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x14
                elif kind == 5:
                    grid[y0][x] = 0x10
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x15
                elif kind == 6:
                    grid[y0][x] = 0x05
                    if grid[y0 - 1][x] == 0x00: grid[y0 - 1][x] = 0x17
            # Give lower reef zones on non-wreck biomes extra 4-color reef pop!
            if cid not in (1, 3) and (x & 1) == 0:
                if quad[12][x >> 1] == 0:
                    quad[12][x >> 1] = [1, 2, 3, 1][(wx >> 1) & 3]
                if quad[11][x >> 1] == 0:
                    quad[11][x >> 1] = [2, 3, 1, 2][((wx >> 1) + cid) & 3]

        col_bytes = bytearray()
        for cx in range(16):
            for cy in range(2, 30): col_bytes.append(grid[cy][cx])
        chunks_tiles.append(bytes(col_bytes))

        attr_bytes = bytearray()
        for ax in range(4):
            for ay in range(8):
                tl = quad[ay * 2][ax * 2] if ay * 2 < 15 else 0
                tr = quad[ay * 2][ax * 2 + 1] if ay * 2 < 15 else 0
                bl = quad[ay * 2 + 1][ax * 2] if ay * 2 + 1 < 15 else 0
                br = quad[ay * 2 + 1][ax * 2 + 1] if ay * 2 + 1 < 15 else 0
                attr_bytes.append((tl & 3) | ((tr & 3) << 2) | ((bl & 3) << 4) | ((br & 3) << 6))
        chunks_attrs.append(bytes(attr_bytes))

    return chunks_tiles, chunks_attrs


def build_initial_nametable(c0_t, c0_a, c1_t, c1_a):
    nt = bytearray(960)
    for x in range(0, 32, 2): nt[32 + x] = 0x12
    for side, ct in ((0, c0_t), (16, c1_t)):
        for cx in range(16):
            for i in range(28): nt[(i + 2) * 32 + side + cx] = ct[cx * 28 + i]
    attr = bytearray(64)
    for side, ca in ((0, c0_a), (4, c1_a)):
        for ax in range(4):
            for ay in range(8): attr[ay * 8 + side + ax] = ca[ax * 8 + ay]
    return bytes(nt + attr)


# ==============================================================================
# 4. 3 CONTRASTING 128-STEP OSTs
# ==============================================================================
def midi_to_nes_timer(m):
    if m <= 0: return 0
    return max(1, min(2047, int(round(1789773.0 / (16.0 * 440.0 * (2.0 ** ((m - 69) / 12.0))) - 1.0))))

def midi_to_tri_timer(m):
    if m <= 0: return 0
    return max(1, min(2047, int(round(1789773.0 / (32.0 * 440.0 * (2.0 ** ((m - 69) / 12.0))) - 1.0))))

SUB_TRACKS = [
    {"inc": 3422, "duty": 0x70,
     "mel":  [74,0,0,77,81,0,79,0,76,0,0,72,74,0,0,0, 74,0,77,0,81,0,83,0,81,0,79,0,76,0,0,0, 77,0,0,81,86,0,84,0,81,0,79,0,77,0,76,0, 74,0,72,0,69,0,72,0,74,0,0,0,0,0,69,0, 86,0,0,84,81,0,79,0,77,0,0,76,74,0,0,0, 84,0,0,81,79,0,76,0,77,0,79,0,81,0,0,0, 86,0,84,0,83,0,81,0,79,0,77,0,76,0,72,0, 74,0,76,0,77,0,76,0,74,0,0,0,74,0,0,0],
     "harm": [69,0,0,72,74,0,72,0,69,0,0,67,69,0,0,0, 69,0,72,0,74,0,76,0,74,0,72,0,69,0,0,0, 72,0,0,74,77,0,76,0,74,0,72,0,72,0,69,0, 69,0,67,0,65,0,67,0,69,0,0,0,0,0,65,0, 77,0,0,76,74,0,72,0,69,0,0,69,69,0,0,0, 76,0,0,74,72,0,69,0,72,0,74,0,74,0,0,0, 77,0,76,0,74,0,74,0,72,0,69,0,69,0,67,0, 69,0,69,0,72,0,69,0,69,0,0,0,69,0,0,0],
     "bass": [50,0,0,50,57,0,55,0,48,0,0,55,50,0,57,0, 50,0,0,57,55,0,52,0,48,0,55,0,52,0,55,0, 53,0,0,57,55,0,50,0,53,0,50,0,48,0,52,0, 50,0,48,0,57,0,55,0,50,0,57,0,50,0,55,0, 58,0,0,53,57,0,50,0,55,0,0,50,50,0,57,0, 48,0,0,55,52,0,55,0,53,0,57,0,57,0,52,0, 58,0,53,0,55,0,50,0,53,0,57,0,48,0,55,0, 50,0,55,0,57,0,55,0,50,0,57,0,50,0,0,0]},
    {"inc": 3277, "duty": 0x30,
     "mel":  [0,81,0,85,88,0,85,0,0,83,0,81,79,0,0,0, 0,78,0,81,85,0,81,0,0,79,0,76,81,0,0,0, 0,81,0,85,88,0,90,0,88,0,85,0,83,0,81,0, 0,79,0,83,81,0,76,0,81,0,0,0,0,0,76,0, 0,86,0,88,86,0,81,0,0,85,0,83,81,0,0,0, 0,79,0,83,86,0,83,0,0,81,0,79,76,0,0,0, 0,81,0,85,88,0,85,0,0,86,0,83,81,0,79,0, 0,81,0,85,83,0,79,0,81,0,0,0,81,0,0,0],
     "harm": [0,0,76,0,0,0,76,0,0,0,74,0,0,0,74,0, 0,0,73,0,0,0,73,0,0,0,71,0,0,0,73,0, 0,0,76,0,0,0,78,0,0,0,76,0,0,0,74,0, 0,0,74,0,0,0,71,0,0,0,73,0,0,0,71,0, 0,0,78,0,0,0,74,0,0,0,76,0,0,0,73,0, 0,0,74,0,0,0,74,0,0,0,71,0,0,0,71,0, 0,0,76,0,0,0,76,0,0,0,74,0,0,0,74,0, 0,0,73,0,0,0,74,0,0,0,73,0,0,0,0,0],
     "bass": [57,0,0,52,57,0,61,0,55,0,0,50,55,0,59,0, 54,0,0,49,54,0,57,0,52,0,0,59,57,0,52,0, 57,0,0,52,57,0,61,0,54,0,0,57,55,0,50,0, 55,0,0,50,52,0,59,0,57,0,52,0,57,0,55,0, 50,0,0,57,50,0,54,0,57,0,0,52,57,0,61,0, 55,0,0,50,55,0,59,0,52,0,0,59,52,0,55,0, 57,0,0,52,57,0,61,0,50,0,0,57,55,0,50,0, 57,0,52,0,55,0,50,0,57,0,52,0,57,0,0,0]},
    {"inc": 3131, "duty": 0xB0,
     "mel":  [76,0,0,79,83,0,0,81,79,0,78,0,74,0,0,0, 72,0,0,76,79,0,78,0,76,0,74,0,71,0,0,0, 76,0,79,0,83,0,86,0,84,0,83,0,81,0,79,0, 78,0,0,81,79,0,74,0,76,0,0,0,0,0,71,0, 84,0,0,83,79,0,76,0,81,0,0,79,76,0,0,0, 83,0,0,81,78,0,74,0,79,0,78,0,74,0,0,0, 76,0,79,0,83,0,81,0,79,0,76,0,74,0,78,0, 79,0,78,0,76,0,74,0,76,0,0,0,76,0,0,0],
     "harm": [71,0,0,74,76,0,0,74,71,0,71,0,69,0,0,0, 67,0,0,71,72,0,71,0,71,0,69,0,66,0,0,0, 71,0,74,0,76,0,79,0,76,0,76,0,74,0,72,0, 71,0,0,74,71,0,69,0,71,0,0,0,0,0,66,0, 76,0,0,76,72,0,71,0,74,0,0,72,69,0,0,0, 74,0,0,74,71,0,69,0,71,0,71,0,69,0,0,0, 71,0,74,0,76,0,74,0,72,0,71,0,69,0,71,0, 71,0,71,0,71,0,69,0,71,0,0,0,71,0,0,0],
     "bass": [52,0,55,0,59,0,62,0,60,0,59,0,57,0,55,0, 48,0,52,0,55,0,59,0,57,0,55,0,54,0,50,0, 52,0,55,0,59,0,62,0,60,0,57,0,55,0,52,0, 54,0,57,0,59,0,54,0,52,0,59,0,52,0,50,0, 48,0,52,0,55,0,59,0,57,0,52,0,57,0,55,0, 54,0,57,0,59,0,54,0,55,0,52,0,50,0,54,0, 52,0,55,0,59,0,57,0,55,0,52,0,50,0,54,0, 52,0,55,0,54,0,50,0,52,0,59,0,52,0,0,0]},
]

MIDI_MIN, MIDI_MAX = 48, 90
PULSE_LO_TBL = [0] + [midi_to_nes_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
PULSE_HI_TBL = [0] + [(midi_to_nes_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_LO_TBL   = [0] + [midi_to_tri_timer(m) & 0xFF for m in range(MIDI_MIN, MIDI_MAX + 1)]
TRI_HI_TBL   = [0] + [(midi_to_tri_timer(m) >> 8) & 0x07 for m in range(MIDI_MIN, MIDI_MAX + 1)]
def enc_note(m): return 0 if m <= 0 else (m - MIDI_MIN + 1)


# ==============================================================================
# 5. 6502 SHMUP ENGINE: 5 WEAPONS + FUEL SUPER LASER/BOMB + 7-FISH FORMATIONS!
# ==============================================================================
def build_prg_rom(base_tiles, chunks_t, chunks_a):
    a = Asm6502(origin=0x8000)

    # Zero-page map
    ZP_NMI_DONE = 0x00
    ZP_FRAME    = 0x01
    ZP_PAD      = 0x02
    ZP_PAD_PREV = 0x03
    ZP_SCROLL_X = 0x04
    ZP_NT_BIT   = 0x05
    ZP_STATE    = 0x06
    ZP_RNG      = 0x07

    ZP_SUB_X    = 0x08
    ZP_SUB_Y    = 0x09
    ZP_HEARTS   = 0x0A
    ZP_INV      = 0x0B

    # 5-Weapon System + 3-Bar Charge Fuel + Super Laser/Bomb!
    ZP_WEAP     = 0x0C   # 0=Torpedo, 1=3-Spread, 2=Heavy Missile, 3=Mini Helper Sub, 4=Repel Searchlight
    ZP_FIRE_CD  = 0x0D   # auto-fire cooldown
    ZP_FUEL     = 0x0E   # 0..3 full bars!
    ZP_FUEL_SUB = 0x0F   # sub-kills toward next fuel bar (every 3 kills -> +1 fuel!)
    ZP_LASER_TM = 0x15   # >0 -> 4-second GIANT PIERCING MEGA LASER active!
    ZP_BOMB_FL  = 0x16   # >0 -> Bomb shockwave ring animation!

    ZP_SC0      = 0x10
    ZP_SC1      = 0x11
    ZP_SC2      = 0x12
    ZP_SC3      = 0x13
    ZP_HUND_ACC = 0x14

    # 2 Large/Medium Sea Creatures (from all 15 species!)
    ZP_CRE_TYPE = 0x18   # 2 bytes
    ZP_CRE_XHI  = 0x1A   # 2 bytes
    ZP_CRE_XLO  = 0x1C   # 2 bytes
    ZP_CRE_BY   = 0x1E   # 2 bytes
    ZP_CRE_Y    = 0x20   # 2 bytes
    ZP_CRE_PH   = 0x22   # 2 bytes
    ZP_CRE_HP   = 0x24   # 2 bytes

    # 3 Player Bullets (supports 3 rapid torpedoes, 3-way spread, or 1 giant 16x8 missile!)
    ZP_BLT_ACT  = 0x26   # 3 bytes (0=off, 1=torp, 2=spread, 3=heavy missile!)
    ZP_BLT_X    = 0x29   # 3 bytes
    ZP_BLT_Y    = 0x2C   # 3 bytes
    ZP_BLT_DY   = 0x2F   # 3 bytes (signed: -1, 0, +1)

    # Autonomous Mini Helper Sub (Weapon 3!)
    ZP_MINI_X   = 0x32
    ZP_MINI_Y   = 0x33

    # Items: 1 Coin + 1-Up Apple + Floating Weapon Treasure Chest!
    ZP_COIN_X   = 0x34
    ZP_COIN_Y   = 0x35
    ZP_APP_ACT  = 0x36
    ZP_APP_X    = 0x37
    ZP_APP_BY   = 0x38
    ZP_APP_Y    = 0x39
    ZP_APP_CD   = 0x3A
    ZP_CHST_ACT = 0x3B
    ZP_CHST_X   = 0x3C
    ZP_CHST_Y   = 0x3D
    ZP_CHST_CD  = 0x3E

    # 2 Ambient Bubbles
    ZP_BUB_X    = 0x40   # 2 bytes
    ZP_BUB_Y    = 0x42   # 2 bytes

    # SFX & Music
    ZP_SFX_KIND = 0x44
    ZP_SFX_TMR  = 0x45
    ZP_SFX_PLO  = 0x46
    ZP_SFX_PHI  = 0x47
    ZP_MUS_TRK  = 0x48
    ZP_MUS_STEP = 0x49
    ZP_MUS_ACLO = 0x4A
    ZP_MUS_ACHI = 0x4B
    ZP_MUS_ENV  = 0x4C
    ZP_MUS_HENV = 0x4D
    ZP_MPTR_LO  = 0x4E
    ZP_MPTR_HI  = 0x4F

    # Scratch
    ZP_PTR_LO   = 0x50
    ZP_PTR_HI   = 0x51
    ZP_TMP0     = 0x52
    ZP_TMP1     = 0x53
    ZP_TMP2     = 0x54
    ZP_TMP3     = 0x55
    ZP_TMP4     = 0x56
    ZP_OAM_IDX  = 0x57
    ZP_LOOP_I   = 0x58
    ZP_CRE_VAR  = 0x59   # 2 bytes: procedural color/harmonic morph variant per creature!

    # Dynamic Procedural Demoscene Scenery & Live Palette Morphing!
    ZP_LAST_SCOL = 0x61
    ZP_STREAM_GO = 0x62
    ZP_STR_NT_HI = 0x63
    ZP_STR_COL   = 0x64
    ZP_STR_A_GO  = 0x65
    ZP_STR_ACOL  = 0x66
    ZP_CUR_BIOME = 0x67
    ZP_BIOME_COL = 0x68
    ZP_WORLD_COL = 0x69  # endless scrolling column counter for 6502 procedural reef synthesis!
    ZP_REEF_SEED = 0x6A  # mutating procedural seed (evolves every 16 columns!)
    ZP_PAL_PHASE = 0x6B  # 0..3: 4 vibrant underwater ocean color worlds!
    ZP_PAL_CYC   = 0x6C  # 0..3: live Demoscene bioluminescent shimmer step!
    ZP_PAL_TMR   = 0x6D  # frame countdown for palette cycling
    ZP_PAL_GO    = 0x6E  # flag for safe VBlank 16-byte BG palette upload!
    ZP_PAL_SUB   = 0x6F  # counts shimmer cycles -> morphs to next color world!

    # 3,000-pt Giant Kraken Boss
    ZP_BOSS_ACT  = 0x70
    ZP_BOSS_X    = 0x71
    ZP_BOSS_Y    = 0x72
    ZP_BOSS_HP   = 0x73
    ZP_BOSS_FLSH = 0x74
    ZP_BOSS_PH   = 0x75
    ZP_BOSS_FIRE = 0x76
    ZP_ORB_ACT   = 0x78  # 3 bytes
    ZP_ORB_X     = 0x7B  # 3 bytes
    ZP_ORB_Y     = 0x7E  # 3 bytes
    ZP_ORB_DY    = 0x81  # 3 bytes

    # High-Speed 7-Fish Shmup Formation Squadron! (0x90..0xB0)
    ZP_SQD_CD    = 0x88  # cooldown until next formation wave
    ZP_SQD_PAT   = 0x89  # 0=Sine Snake, 1=V-Wedge, 2=Double Dive
    ZP_SQD_ALIVE = 0x8A  # remaining alive count in current wave
    ZP_SQD_PH    = 0x8B  # wave phase counter
    ZP_SQD_ACT   = 0x90  # 7 bytes (0=dead, 1=flying)
    ZP_SQD_X     = 0x97  # 7 bytes
    ZP_SQD_BY    = 0x9E  # 7 bytes (base lane Y)
    ZP_SQD_Y     = 0xA5  # 7 bytes (live Y)
    ZP_SQD_DLY   = 0xAC  # 7 bytes (stagger delay before entering right edge!)

    RAM_COL_BUF  = 0x0300
    RAM_ATTR_BUF = 0x0320
    RAM_PAL_BUF  = 0x0330  # 16-byte live Demoscene BG palette buffer!

    # -------------------- RESET --------------------
    a.label("reset")
    a.emit("SEI"); a.emit("CLD")
    a.emit("LDX", "imm", 0x40); a.emit("STX", "abs", 0x4017)
    a.emit("LDX", "imm", 0xFF); a.emit("TXS"); a.emit("INX")
    a.emit("STX", "abs", 0x2000); a.emit("STX", "abs", 0x2001); a.emit("STX", "abs", 0x4010)

    a.label("vb1"); a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vb1")
    a.emit("LDA", "imm", 0x00); a.emit("TAX")
    a.label("clr_ram")
    a.emit("STA", "zpx", 0x00); a.emit("STA", "abx", 0x0200); a.emit("STA", "abx", 0x0300)
    a.emit("INX"); a.emit("BNE", "rel", "clr_ram")
    a.label("vb2"); a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vb2")

    # Palette
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("pal_lp")
    a.emit("LDA", "abx", "pal_data"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 32); a.emit("BNE", "rel", "pal_lp")

    # Initial Nametables (Biomes 0+1, 2+3)
    a.emit("LDA", "imm", "<nt0_init"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt0_init"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006); a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")
    a.emit("LDA", "imm", "<nt1_init"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt1_init"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "abs", 0x2006); a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")

    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "imm", 0x0F); a.emit("STA", "abs", 0x4015)
    a.emit("LDA", "imm", 0x5D); a.emit("STA", "zp", ZP_RNG)
    a.emit("JSR", "abs", "init_world")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STATE)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x1E); a.emit("STA", "abs", 0x2001)

    # -------------------- MAIN 60Hz LOOP --------------------
    a.label("main_loop")
    a.emit("LDA", "zp", ZP_NMI_DONE); a.emit("BEQ", "rel", "main_loop")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_NMI_DONE)
    a.emit("INC", "zp", ZP_FRAME)
    a.emit("JSR", "abs", "next_rng")
    a.emit("JSR", "abs", "read_pad")
    a.emit("JSR", "abs", "update_game")
    a.emit("JSR", "abs", "check_scenery_stream")
    a.emit("JSR", "abs", "update_demo_palette")
    a.emit("JSR", "abs", "build_oam")
    a.emit("JSR", "abs", "update_music")
    a.emit("JSR", "abs", "update_sfx")
    a.emit("JMP", "abs", "main_loop")

    # -------------------- HELPERS --------------------
    a.label("copy_1k")
    a.emit("LDX", "imm", 4); a.emit("LDY", "imm", 0)
    a.label("c1k_lp")
    a.emit("LDA", "iny", ZP_PTR_LO); a.emit("STA", "abs", 0x2007)
    a.emit("INY"); a.emit("BNE", "rel", "c1k_lp")
    a.emit("INC", "zp", ZP_PTR_HI); a.emit("DEX"); a.emit("BNE", "rel", "c1k_lp")
    a.emit("RTS")

    a.label("next_rng")
    a.emit("LDA", "zp", ZP_RNG); a.emit("LSR"); a.emit("BCC", "rel", "rng_ok")
    a.emit("EOR", "imm", 0xB8)
    a.label("rng_ok"); a.emit("STA", "zp", ZP_RNG); a.emit("RTS")

    # -------------------- DYNAMIC SCENERY STREAMING (ZERO POP!) --------------------
    a.label("check_scenery_stream")
    a.emit("LDA", "zp", ZP_SCROLL_X); a.emit("LSR"); a.emit("LSR"); a.emit("LSR")
    a.emit("CMP", "zp", ZP_LAST_SCOL); a.emit("BNE", "rel", "css_do"); a.emit("RTS")
    a.label("css_do")
    a.emit("STA", "zp", ZP_LAST_SCOL)
    a.emit("LDA", "zp", ZP_NT_BIT); a.emit("AND", "imm", 0x01); a.emit("BEQ", "rel", "css_nt0")
    a.emit("LDA", "imm", 32); a.emit("JMP", "abs", "css_addc")
    a.label("css_nt0"); a.emit("LDA", "imm", 0)
    a.label("css_addc")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_LAST_SCOL); a.emit("CLC"); a.emit("ADC", "imm", 63); a.emit("AND", "imm", 0x3F)
    a.emit("CMP", "imm", 32); a.emit("BCC", "rel", "css_t0")
    a.emit("SEC"); a.emit("SBC", "imm", 32); a.emit("STA", "zp", ZP_STR_COL)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "zp", ZP_STR_NT_HI); a.emit("JMP", "abs", "css_al")
    a.label("css_t0")
    a.emit("STA", "zp", ZP_STR_COL); a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_STR_NT_HI)
    a.label("css_al")
    a.emit("LDA", "zp", ZP_STR_COL); a.emit("AND", "imm", 0x0F); a.emit("STA", "zp", ZP_BIOME_COL)
    a.emit("BNE", "rel", "css_kb")
    a.emit("INC", "zp", ZP_CUR_BIOME); a.emit("LDA", "zp", ZP_CUR_BIOME); a.emit("CMP", "imm", 6); a.emit("BCC", "rel", "css_kb")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_CUR_BIOME)
    a.label("css_kb")
    a.emit("LDX", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "abx", "bchunk_t_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "abx", "bchunk_t_hi"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDX", "zp", ZP_BIOME_COL)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "abx", "mul28_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_PTR_HI); a.emit("ADC", "abx", "mul28_hi"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDY", "imm", 27)
    a.label("css_cpt"); a.emit("LDA", "iny", ZP_PTR_LO); a.emit("STA", "aby", RAM_COL_BUF); a.emit("DEY"); a.emit("BPL", "rel", "css_cpt")
    # 4K/16K DEMOSCENE PROCEDURAL EVOLUTION PASS ON THIS COLUMN!
    a.emit("JSR", "abs", "proc_evolve_column")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STR_A_GO)
    a.emit("LDA", "zp", ZP_BIOME_COL); a.emit("AND", "imm", 0x03); a.emit("CMP", "imm", 0x03); a.emit("BNE", "rel", "css_arm")
    a.emit("LDA", "zp", ZP_STR_COL); a.emit("LSR"); a.emit("LSR"); a.emit("STA", "zp", ZP_STR_ACOL)
    a.emit("LDX", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "abx", "bchunk_a_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "abx", "bchunk_a_hi"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "zp", ZP_BIOME_COL); a.emit("AND", "imm", 0x0C); a.emit("ASL")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_PTR_LO); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_PTR_HI); a.emit("ADC", "imm", 0); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDY", "imm", 7)
    a.label("css_cpa"); a.emit("LDA", "iny", ZP_PTR_LO); a.emit("STA", "aby", RAM_ATTR_BUF); a.emit("DEY"); a.emit("BPL", "rel", "css_cpa")
    # Kaleidoscopic 4-subpalette procedural reef mosaic on seabed bands (rows 24..29, plus rows 20..23 on non-wreck biomes!)
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("CLC"); a.emit("ADC", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x07); a.emit("TAX")
    a.emit("LDA", "abx", "reef_attr_tbl"); a.emit("STA", "abs", RAM_ATTR_BUF + 6)
    a.emit("TXA"); a.emit("CLC"); a.emit("ADC", "imm", 3); a.emit("AND", "imm", 0x07); a.emit("TAX")
    a.emit("LDA", "abx", "reef_attr_tbl"); a.emit("STA", "abs", RAM_ATTR_BUF + 7)
    a.emit("LDA", "zp", ZP_CUR_BIOME); a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "css_as")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "css_as")
    a.emit("TXA"); a.emit("CLC"); a.emit("ADC", "imm", 2); a.emit("AND", "imm", 0x07); a.emit("TAX")
    a.emit("LDA", "abx", "reef_attr_tbl"); a.emit("STA", "abs", RAM_ATTR_BUF + 5)
    a.label("css_as")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STR_A_GO)
    a.label("css_arm")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STREAM_GO); a.emit("RTS")

    # ==================== 6502 DEMOSCENE PROCEDURAL REEF & CAUSTIC SYNTHESIZER ====================
    a.label("proc_evolve_column")
    a.emit("INC", "zp", ZP_WORLD_COL)
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("AND", "imm", 0x0F); a.emit("BNE", "rel", "pec_caust")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_REEF_SEED); a.emit("ADC", "imm", 7); a.emit("STA", "zp", ZP_REEF_SEED)

    # 1) Silky airy diagonal sunlight caustic rays BELOW HUD (buf rows 2..8 = NT rows 4..10)
    a.label("pec_caust")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("AND", "imm", 0x03); a.emit("CMP", "imm", 2); a.emit("BCS", "rel", "pec_reef")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("CLC"); a.emit("ADC", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x05)
    a.emit("CLC"); a.emit("ADC", "imm", 2); a.emit("TAY")
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_c2")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", RAM_COL_BUF)
    a.label("pec_c2")
    a.emit("INY"); a.emit("CPY", "imm", 9); a.emit("BCS", "rel", "pec_reef")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "pec_reef")
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_reef")
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", RAM_COL_BUF)

    # 2) Multi-octave organic undulating reef seabed terraces (buf indices 19..24 = NT rows 21..26!)
    a.label("pec_reef")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("CLC"); a.emit("ADC", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x1F); a.emit("TAX")
    a.emit("LDA", "abx", "reef_h_tbl")   # 0..5 tiles high above baseline!
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 24); a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "zp", ZP_TMP1)  # top_idx (19..24)

    # Fill organic coral strata from top_idx down to 24 (ONLY where empty water 0x00!)
    a.emit("LDY", "zp", ZP_TMP1)
    a.label("pec_flp")
    a.emit("CPY", "imm", 25); a.emit("BCS", "rel", "pec_bed")
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_fnx")
    a.emit("CPY", "zp", ZP_TMP1); a.emit("BNE", "rel", "pec_fmid")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("CLC"); a.emit("ADC", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x03); a.emit("TAX")
    a.emit("LDA", "abx", "reef_top_tbl"); a.emit("STA", "aby", RAM_COL_BUF); a.emit("JMP", "abs", "pec_fnx")
    a.label("pec_fmid")
    a.emit("TYA"); a.emit("CLC"); a.emit("ADC", "zp", ZP_WORLD_COL); a.emit("AND", "imm", 0x03); a.emit("TAX")
    a.emit("LDA", "abx", "reef_fill_tbl"); a.emit("STA", "aby", RAM_COL_BUF)
    a.label("pec_fnx"); a.emit("INY"); a.emit("JMP", "abs", "pec_flp")

    # Vary deep seabed mosaic bedrock (indices 24..27) so seabed is rich encrusted crystal/shell art!
    a.label("pec_bed")
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("EOR", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x03); a.emit("TAX")
    a.emit("LDA", "abx", "reef_top_tbl"); a.emit("STA", "abs", RAM_COL_BUF + 24)
    a.emit("LDA", "abx", "reef_fill_tbl"); a.emit("STA", "abs", RAM_COL_BUF + 26)

    # 3) Stack procedural colorful coral sculptures, crystals, kelp & amphorae ABOVE top_idx!
    a.emit("LDA", "zp", ZP_WORLD_COL); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "zp", ZP_WORLD_COL)
    a.emit("EOR", "zp", ZP_REEF_SEED); a.emit("AND", "imm", 0x07); a.emit("TAX")
    a.emit("LDY", "zp", ZP_TMP1); a.emit("DEY")  # tier 0 right above top_idx
    a.emit("LDA", "abx", "reef_s0_tbl"); a.emit("BEQ", "rel", "pec_ret")
    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_ret")
    a.emit("LDA", "zp", ZP_TMP2); a.emit("STA", "aby", RAM_COL_BUF)
    a.emit("DEY")  # tier 1
    a.emit("LDA", "abx", "reef_s1_tbl"); a.emit("BEQ", "rel", "pec_ret")
    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_ret")
    a.emit("LDA", "zp", ZP_TMP2); a.emit("STA", "aby", RAM_COL_BUF)
    a.emit("DEY")  # tier 2
    a.emit("LDA", "abx", "reef_s2_tbl"); a.emit("BEQ", "rel", "pec_ret")
    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "aby", RAM_COL_BUF); a.emit("BNE", "rel", "pec_ret")
    a.emit("LDA", "zp", ZP_TMP2); a.emit("STA", "aby", RAM_COL_BUF)
    a.label("pec_ret"); a.emit("RTS")

    # ==================== LIVE DEMOSCENE PALETTE MORPHING & BIOLUMINESCENT CYCLING ====================
    a.label("update_demo_palette")
    a.emit("INC", "zp", ZP_PAL_TMR)
    a.emit("LDA", "zp", ZP_PAL_TMR); a.emit("CMP", "imm", 14); a.emit("BCS", "rel", "udp_go"); a.emit("RTS")
    a.label("udp_go")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_PAL_TMR)
    a.emit("INC", "zp", ZP_PAL_CYC); a.emit("LDA", "zp", ZP_PAL_CYC); a.emit("AND", "imm", 0x03); a.emit("STA", "zp", ZP_PAL_CYC)
    a.emit("BNE", "rel", "udp_build")
    # Every 9 full shimmer cycles (~8.4s), morph smoothly into the next underwater color world!
    a.emit("INC", "zp", ZP_PAL_SUB); a.emit("LDA", "zp", ZP_PAL_SUB); a.emit("CMP", "imm", 9); a.emit("BCC", "rel", "udp_build")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_PAL_SUB)
    a.emit("INC", "zp", ZP_PAL_PHASE); a.emit("LDA", "zp", ZP_PAL_PHASE); a.emit("AND", "imm", 0x03); a.emit("STA", "zp", ZP_PAL_PHASE)
    a.label("udp_build")
    # Copy 16 BG palette bytes for current ocean world (ZP_PAL_PHASE * 16)
    a.emit("LDA", "zp", ZP_PAL_PHASE); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("TAX")
    a.emit("LDY", "imm", 0)
    a.label("udp_cp")
    a.emit("LDA", "abx", "pal_worlds"); a.emit("STA", "aby", RAM_PAL_BUF)
    a.emit("INX"); a.emit("INY"); a.emit("CPY", "imm", 16); a.emit("BNE", "rel", "udp_cp")
    # Live Demoscene shimmering accent color-cycle on caustics, coral/lava glow & crystals!
    a.emit("LDX", "zp", ZP_PAL_CYC)
    a.emit("LDA", "abx", "pal_shimmer_0"); a.emit("STA", "abs", RAM_PAL_BUF + 1)
    a.emit("LDA", "abx", "pal_shimmer_1"); a.emit("STA", "abs", RAM_PAL_BUF + 6)
    a.emit("LDA", "abx", "pal_shimmer_3"); a.emit("STA", "abs", RAM_PAL_BUF + 14)
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_PAL_GO)
    a.emit("RTS")

    # -------------------- NMI --------------------
    a.label("nmi")
    a.emit("PHA"); a.emit("TXA"); a.emit("PHA"); a.emit("TYA"); a.emit("PHA")
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)

    a.emit("LDA", "zp", ZP_STREAM_GO); a.emit("BEQ", "rel", "nmi_chk_pal")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STREAM_GO)
    a.emit("BIT", "abs", 0x2002); a.emit("LDA", "imm", 0x8C); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "zp", ZP_STR_NT_HI); a.emit("STA", "abs", 0x2006)
    a.emit("CLC"); a.emit("LDA", "imm", 64); a.emit("ADC", "zp", ZP_STR_COL); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("nmi_clp"); a.emit("LDA", "abx", RAM_COL_BUF); a.emit("STA", "abs", 0x2007); a.emit("INX"); a.emit("CPX", "imm", 28); a.emit("BNE", "rel", "nmi_clp")
    a.emit("LDA", "zp", ZP_STR_A_GO); a.emit("BEQ", "rel", "nmi_scroll")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STR_A_GO)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_STR_NT_HI); a.emit("ADC", "imm", 0x03); a.emit("STA", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "imm", 0xC0); a.emit("ADC", "zp", ZP_STR_ACOL); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDX", "imm", 0)
    a.label("nmi_alp")
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_TMP1); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "abx", RAM_ATTR_BUF); a.emit("STA", "abs", 0x2007)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP1); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP1)
    a.emit("INX"); a.emit("CPX", "imm", 8); a.emit("BNE", "rel", "nmi_alp")
    a.emit("JMP", "abs", "nmi_scroll")

    # Safe VBlank Demoscene Palette Blit (only runs on non-streaming frames!)
    a.label("nmi_chk_pal")
    a.emit("LDA", "zp", ZP_PAL_GO); a.emit("BEQ", "rel", "nmi_scroll")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_PAL_GO)
    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("nmi_plp")
    a.emit("LDA", "abx", RAM_PAL_BUF); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 16); a.emit("BNE", "rel", "nmi_plp")

    a.label("nmi_scroll")
    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "zp", ZP_SCROLL_X); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "zp", ZP_NT_BIT); a.emit("AND", "imm", 0x01); a.emit("ORA", "imm", 0x88); a.emit("STA", "abs", 0x2000)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_NMI_DONE)
    a.emit("PLA"); a.emit("TAY"); a.emit("PLA"); a.emit("TAX"); a.emit("PLA"); a.emit("RTI")

    a.label("irq"); a.emit("RTI")

    # -------------------- READ JOYPAD --------------------
    a.label("read_pad")
    a.emit("LDA", "zp", ZP_PAD); a.emit("STA", "zp", ZP_PAD_PREV)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "abs", 0x4016)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x4016)
    a.emit("LDX", "imm", 8)
    a.label("rp_lp"); a.emit("LDA", "abs", 0x4016); a.emit("LSR"); a.emit("ROL", "zp", ZP_PAD); a.emit("DEX"); a.emit("BNE", "rel", "rp_lp")
    a.emit("RTS")

    # -------------------- INIT WORLD --------------------
    a.label("init_world")
    a.emit("LDA", "imm", 48);  a.emit("STA", "zp", ZP_SUB_X)
    a.emit("LDA", "imm", 96);  a.emit("STA", "zp", ZP_SUB_Y)
    a.emit("LDA", "imm", 32);  a.emit("STA", "zp", ZP_MINI_X)
    a.emit("LDA", "imm", 80);  a.emit("STA", "zp", ZP_MINI_Y)
    a.emit("LDA", "imm", 3);   a.emit("STA", "zp", ZP_HEARTS)
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_FUEL)  # Start with 1 fuel cell charged!
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_INV); a.emit("STA", "zp", ZP_WEAP); a.emit("STA", "zp", ZP_FIRE_CD)
    a.emit("STA", "zp", ZP_FUEL_SUB); a.emit("STA", "zp", ZP_LASER_TM); a.emit("STA", "zp", ZP_BOMB_FL)
    a.emit("STA", "zp", ZP_SC0); a.emit("STA", "zp", ZP_SC1); a.emit("STA", "zp", ZP_SC2); a.emit("STA", "zp", ZP_SC3)
    a.emit("STA", "zp", ZP_HUND_ACC); a.emit("STA", "zp", ZP_APP_ACT); a.emit("STA", "zp", ZP_CHST_ACT)
    a.emit("STA", "zp", ZP_BOSS_ACT); a.emit("STA", "zp", ZP_SQD_ALIVE)
    for i in range(3):
        a.emit("STA", "zp", ZP_BLT_ACT + i); a.emit("STA", "zp", ZP_ORB_ACT + i)
    for i in range(7):
        a.emit("STA", "zp", ZP_SQD_ACT + i)

    a.emit("LDA", "imm", 150); a.emit("STA", "zp", ZP_APP_CD)
    a.emit("LDA", "imm", 90);  a.emit("STA", "zp", ZP_CHST_CD)  # First weapon treasure chest spawns soon (~1.5s)!
    a.emit("LDA", "imm", 55);  a.emit("STA", "zp", ZP_SQD_CD)   # First 7-fish squadron spawns right away (~1s)!

    # 2 Large/Medium Sea Creatures (slot 1 starts as an Ink-Spraying Squid!)
    a.emit("LDX", "imm", 0); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 185); a.emit("STA", "zp", ZP_CRE_XHI + 0)
    a.emit("LDX", "imm", 1); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 4);   a.emit("STA", "zp", ZP_CRE_TYPE + 1)  # Squid!
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_CRE_HP + 1)
    a.emit("LDA", "imm", 232); a.emit("STA", "zp", ZP_CRE_XHI + 1)
    a.emit("LDA", "imm", 88);  a.emit("STA", "zp", ZP_CRE_BY + 1); a.emit("STA", "zp", ZP_CRE_Y + 1)

    a.emit("LDA", "imm", 150); a.emit("STA", "zp", ZP_COIN_X)
    a.emit("LDA", "imm", 72);  a.emit("STA", "zp", ZP_COIN_Y)
    a.emit("LDA", "imm", 70);  a.emit("STA", "zp", ZP_BUB_X + 0)
    a.emit("LDA", "imm", 190); a.emit("STA", "zp", ZP_BUB_X + 1)
    a.emit("LDA", "imm", 160); a.emit("STA", "zp", ZP_BUB_Y + 0)
    a.emit("LDA", "imm", 80);  a.emit("STA", "zp", ZP_BUB_Y + 1)
    a.emit("RTS")

    # -------------------- CHARGE FUEL HELPER (+1 sub-charge; every 3 kills -> +1 Fuel Bar up to 3!) --------------------
    a.label("add_fuel_tick")
    a.emit("LDA", "zp", ZP_FUEL); a.emit("CMP", "imm", 3); a.emit("BCS", "rel", "af_ret")
    a.emit("INC", "zp", ZP_FUEL_SUB)
    a.emit("LDA", "zp", ZP_FUEL_SUB); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "af_ret")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_FUEL_SUB)
    a.emit("INC", "zp", ZP_FUEL)
    a.label("af_ret"); a.emit("RTS")

    # -------------------- SPAWN 7-FISH HIGH-SPEED SHMUP FORMATION SQUADRON! --------------------
    a.label("spawn_squadron")
    a.emit("JSR", "abs", "next_rng")
    # Pick formation 0 (Sine Snake), 1 (V-Wedge), or 2 (Double-Row Dive)
    a.emit("AND", "imm", 0x03); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "sq_p_ok")
    a.emit("LDA", "imm", 0)
    a.label("sq_p_ok")
    a.emit("STA", "zp", ZP_SQD_PAT)
    a.emit("LDA", "imm", 7); a.emit("STA", "zp", ZP_SQD_ALIVE)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_SQD_PH)
    # Pick wave center Y in [64..128]
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x3F); a.emit("CLC"); a.emit("ADC", "imm", 64)
    a.emit("STA", "zp", ZP_TMP0)

    a.emit("LDX", "imm", 0)
    a.label("sq_init_lp")
    a.emit("LDA", "imm", 1); a.emit("STA", "zpx", ZP_SQD_ACT)
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_SQD_X)
    # Compute formation stagger delay & vertical offset!
    a.emit("LDA", "zp", ZP_SQD_PAT)
    a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "sq_f_v")
    a.emit("CMP", "imm", 2); a.emit("BEQ", "rel", "sq_f_dbl")
    # Pattern 0: Sine Snake Stream (even 8-frame stagger, same base Y!)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL")  # 0,8,16,24,32,40,48
    a.emit("STA", "zpx", ZP_SQD_DLY)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("JMP", "abs", "sq_sety")

    # Pattern 1: V-Wedge Arrowhead Fighter Formation!
    a.label("sq_f_v")
    a.emit("LDA", "abx", "sqd_v_dly"); a.emit("STA", "zpx", ZP_SQD_DLY)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP0); a.emit("ADC", "abx", "sqd_v_dy")
    a.emit("JMP", "abs", "sq_sety")

    # Pattern 2: Double-Row Staggered Dive!
    a.label("sq_f_dbl")
    a.emit("LDA", "abx", "sqd_d_dly"); a.emit("STA", "zpx", ZP_SQD_DLY)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP0); a.emit("ADC", "abx", "sqd_d_dy")

    a.label("sq_sety")
    a.emit("STA", "zpx", ZP_SQD_BY); a.emit("STA", "zpx", ZP_SQD_Y)
    a.emit("INX"); a.emit("CPX", "imm", 7); a.emit("BNE", "rel", "sq_init_lp")
    a.emit("RTS")

    # -------------------- SPAWN SEA CREATURE (0..14) IN SLOT X --------------------
    a.label("spawn_creature")
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x0F); a.emit("CMP", "imm", 15); a.emit("BCC", "rel", "sc_t_ok")
    a.emit("LDA", "imm", 4)  # Extra Squid frequency so ink-spraying Squids appear regularly!
    a.label("sc_t_ok")
    a.emit("STA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_CRE_XHI)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "aby", "cre_hp"); a.emit("STA", "zpx", ZP_CRE_HP)
    a.emit("JSR", "abs", "next_rng"); a.emit("STA", "zpx", ZP_CRE_PH)
    a.emit("JSR", "abs", "next_rng"); a.emit("STA", "zpx", ZP_CRE_VAR)  # procedural morph & bioluminescent seed!
    a.emit("CPY", "imm", 10); a.emit("BNE", "rel", "sc_nc")
    a.emit("LDA", "imm", 174); a.emit("JMP", "abs", "sc_sy")
    a.label("sc_nc")
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 48)
    a.label("sc_sy")
    a.emit("STA", "zpx", ZP_CRE_BY); a.emit("STA", "zpx", ZP_CRE_Y); a.emit("RTS")

    # -------------------- SPAWN SUNKEN TREASURE CHEST (ALWAYS SINKS TO SEABED Y=176!) --------------------
    a.label("spawn_chest")
    a.emit("LDA", "zp", ZP_CHST_ACT); a.emit("BNE", "rel", "sch_ret")
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_CHST_ACT)
    a.emit("LDA", "imm", 244); a.emit("STA", "zp", ZP_CHST_X)
    a.emit("LDA", "imm", 142); a.emit("STA", "zp", ZP_CHST_Y)  # drops & sinks swiftly onto seabed floor Y=176!
    a.label("sch_ret"); a.emit("RTS")

    # -------------------- SPAWN 3,000-PT GIANT KRAKEN BOSS --------------------
    a.label("spawn_boss")
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_BOSS_ACT)
    a.emit("LDA", "imm", 244); a.emit("STA", "zp", ZP_BOSS_X)
    a.emit("LDA", "imm", 88);  a.emit("STA", "zp", ZP_BOSS_Y)
    a.emit("LDA", "imm", 16);  a.emit("STA", "zp", ZP_BOSS_HP)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zp", ZP_BOSS_FLSH); a.emit("STA", "zp", ZP_BOSS_PH); a.emit("STA", "zp", ZP_SQD_ALIVE)
    for i in range(7): a.emit("STA", "zp", ZP_SQD_ACT + i)
    for i in range(3): a.emit("STA", "zp", ZP_ORB_ACT + i)
    a.emit("LDA", "imm", 70);  a.emit("STA", "zp", ZP_BOSS_FIRE)
    a.emit("JSR", "abs", "sfx_boss_roar"); a.emit("RTS")

    # -------------------- ADD SCORE + 3,000-PT BOSS CHECK --------------------
    a.label("add_score_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("as2_lp"); a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as2_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10); a.emit("INC", "zp", ZP_SC1); a.emit("INC", "zp", ZP_HUND_ACC); a.emit("JMP", "abs", "as2_lp")
    a.label("as2_ok"); a.emit("STA", "zp", ZP_SC2)
    a.emit("LDA", "zp", ZP_SC1)
    a.label("as1_lp"); a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as1_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10); a.emit("INC", "zp", ZP_SC0); a.emit("JMP", "abs", "as1_lp")
    a.label("as1_ok"); a.emit("STA", "zp", ZP_SC1)
    a.emit("LDA", "zp", ZP_SC0); a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as_cb")
    a.emit("LDA", "imm", 9); a.emit("STA", "zp", ZP_SC0)
    a.label("as_cb")
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BNE", "rel", "as_ret")
    a.emit("LDA", "zp", ZP_HUND_ACC); a.emit("CMP", "imm", 30); a.emit("BCC", "rel", "as_ret")
    a.emit("SEC"); a.emit("SBC", "imm", 30); a.emit("STA", "zp", ZP_HUND_ACC)
    a.emit("JSR", "abs", "spawn_boss")
    a.label("as_ret"); a.emit("RTS")

    # ==================== UPDATE GAME ====================
    a.label("update_game")
    # SELECT cycles 3 contrasting OSTs
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x20); a.emit("BEQ", "rel", "no_ss")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "no_ss")
    a.emit("INC", "zp", ZP_MUS_TRK); a.emit("LDA", "zp", ZP_MUS_TRK); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "ss_ok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("ss_ok"); a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_STEP)
    a.label("no_ss")

    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "ug_play")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ug_cs")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "ug_cs"); a.emit("INC", "zp", ZP_NT_BIT)
    a.label("ug_cs")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0xD0); a.emit("BEQ", "rel", "ug_tr")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0xD0); a.emit("BNE", "rel", "ug_tr")
    a.emit("JSR", "abs", "init_world"); a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STATE)
    a.label("ug_tr"); a.emit("RTS")

    # ---- ACTIVE SHMUP GAMEPLAY ----
    a.label("ug_play")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "sc1_ok"); a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc1_ok")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40); a.emit("BEQ", "rel", "sc2_ok")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "sc2_ok"); a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc2_ok")

    a.emit("LDA", "zp", ZP_INV); a.emit("BEQ", "rel", "i0"); a.emit("DEC", "zp", ZP_INV)
    a.label("i0")
    a.emit("LDA", "zp", ZP_FIRE_CD); a.emit("BEQ", "rel", "fc0"); a.emit("DEC", "zp", ZP_FIRE_CD)
    a.label("fc0")
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "lt0"); a.emit("DEC", "zp", ZP_LASER_TM)
    a.label("lt0")
    a.emit("LDA", "zp", ZP_BOMB_FL); a.emit("BEQ", "rel", "bf00"); a.emit("DEC", "zp", ZP_BOMB_FL)
    a.label("bf00")

    # ---- CHECK SUPER WEAPON TRIGGER (B pressed when FUEL == 3!) ----
    a.emit("LDA", "zp", ZP_FUEL); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "no_super")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40); a.emit("BEQ", "rel", "no_super")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0x40); a.emit("BNE", "rel", "no_super")
    a.emit("JSR", "abs", "trigger_super_weapon")
    a.label("no_super")

    # ---- SUBMARINE MOVEMENT ----
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40); a.emit("BEQ", "rel", "mv_u")
    a.emit("INC", "zp", ZP_TMP0)
    a.label("mv_u")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "mv_d")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 28); a.emit("BCS", "rel", "mus"); a.emit("LDA", "imm", 28)
    a.label("mus"); a.emit("STA", "zp", ZP_SUB_Y)
    a.label("mv_d")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x04); a.emit("BEQ", "rel", "mv_l")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 184); a.emit("BCC", "rel", "mds"); a.emit("LDA", "imm", 184)
    a.label("mds"); a.emit("STA", "zp", ZP_SUB_Y)
    a.label("mv_l")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x02); a.emit("BEQ", "rel", "mv_r")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 12); a.emit("BCS", "rel", "mls"); a.emit("LDA", "imm", 12)
    a.label("mls"); a.emit("STA", "zp", ZP_SUB_X)
    a.label("mv_r")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x01); a.emit("BEQ", "rel", "do_fire")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "zp", ZP_TMP0)
    a.emit("CMP", "imm", 210); a.emit("BCC", "rel", "mrs"); a.emit("LDA", "imm", 210)
    a.label("mrs"); a.emit("STA", "zp", ZP_SUB_X)

    # ---- WEAPON FIRING & BULLETS + MINI HELPER SUB ----
    a.label("do_fire")
    a.emit("JSR", "abs", "handle_weapons")
    a.emit("JSR", "abs", "update_bullets")
    a.emit("JSR", "abs", "update_mini_sub")

    # ---- ENEMIES: BOSS vs (2 CREATURES + 7-FISH SHMUP SQUADRON!) ----
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BEQ", "rel", "ug_ocean_foes")
    a.emit("JSR", "abs", "update_boss")
    a.emit("JMP", "abs", "ug_items")
    a.label("ug_ocean_foes")
    a.emit("JSR", "abs", "update_creatures")
    a.emit("JSR", "abs", "update_squadron")
    a.emit("JSR", "abs", "update_ink_clouds")

    a.label("ug_items")
    a.emit("JSR", "abs", "update_items")
    a.emit("RTS")

    # ==================== SUPER WEAPON: DEEP-SEA BOMB + 4s GIANT MEGA LASER! ====================
    a.label("trigger_super_weapon")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_FUEL); a.emit("STA", "zp", ZP_FUEL_SUB)
    a.emit("LDA", "imm", 240); a.emit("STA", "zp", ZP_LASER_TM)  # 4 full seconds of Mega Piercing Laser!
    a.emit("LDA", "imm", 22);  a.emit("STA", "zp", ZP_BOMB_FL)   # Expanding Bomb Shockwave!
    a.emit("JSR", "abs", "sfx_super")
    # 1) Bomb instantly clears all active squadron fish (+20 pts each!)
    a.emit("LDX", "imm", 0)
    a.label("tsw_sq")
    a.emit("LDA", "zpx", ZP_SQD_ACT); a.emit("BEQ", "rel", "tsw_sqn")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_SQD_ACT)
    a.emit("LDA", "imm", 2); a.emit("JSR", "abs", "add_score_tens")
    a.label("tsw_sqn"); a.emit("INX"); a.emit("CPX", "imm", 7); a.emit("BNE", "rel", "tsw_sq")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_SQD_ALIVE)
    # 2) Bomb blasts Boss (-4 HP) or clears the 2 big creatures (+40 each!)
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BEQ", "rel", "tsw_cre")
    a.emit("LDA", "imm", 16); a.emit("STA", "zp", ZP_BOSS_FLSH)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_ORB_ACT + 0); a.emit("STA", "zp", ZP_ORB_ACT + 1); a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("SBC", "imm", 4)
    a.emit("BEQ", "rel", "tsw_bdead"); a.emit("BPL", "rel", "tsw_bkeep")
    a.label("tsw_bdead"); a.emit("LDA", "imm", 1)  # Leave 1 HP for laser finish!
    a.label("tsw_bkeep"); a.emit("STA", "zp", ZP_BOSS_HP); a.emit("RTS")
    a.label("tsw_cre")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_ORB_ACT + 0); a.emit("STA", "zp", ZP_ORB_ACT + 1); a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("LDX", "imm", 0); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDX", "imm", 1); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 8); a.emit("JSR", "abs", "add_score_tens")
    a.emit("RTS")

    # ==================== 5-WEAPON FIRING HANDLER (HOLD A = AUTO-FIRE!) ====================
    a.label("handle_weapons")
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BNE", "rel", "hw_ret")  # Mega Laser replaces bullets while active!
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x80); a.emit("BEQ", "rel", "hw_ret")
    a.emit("LDA", "zp", ZP_FIRE_CD); a.emit("BNE", "rel", "hw_ret")

    a.emit("LDA", "zp", ZP_WEAP)
    a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "fw_spread")
    a.emit("CMP", "imm", 2); a.emit("BEQ", "rel", "fw_missile")
    # Weapons 0 (Torpedo), 3 (Mini-Sub + Torp), 4 (Searchlight + Torp): rapid 3-slot torpedoes!
    a.emit("LDX", "imm", 0)
    a.label("fw_tfind")
    a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "fw_tspawn")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "fw_tfind")
    a.label("hw_ret"); a.emit("RTS")
    a.label("fw_tspawn")
    a.emit("LDA", "imm", 1); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 16); a.emit("STA", "zpx", ZP_BLT_X)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 5);  a.emit("STA", "zpx", ZP_BLT_Y)
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_DY)
    a.emit("LDA", "imm", 11); a.emit("STA", "zp", ZP_FIRE_CD)
    a.emit("JMP", "abs", "sfx_torp")

    # Weapon 1: 3-WAY SPREAD SHOT! (Fires all 3 slots at DY = -1, 0, +1!)
    a.label("fw_spread")
    a.emit("LDA", "zp", ZP_BLT_ACT + 0); a.emit("ORA", "zp", ZP_BLT_ACT + 1); a.emit("ORA", "zp", ZP_BLT_ACT + 2)
    a.emit("BNE", "rel", "hw_ret")
    a.emit("LDX", "imm", 0)
    a.label("fws_lp")
    a.emit("LDA", "imm", 2); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 15); a.emit("STA", "zpx", ZP_BLT_X)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 5);  a.emit("STA", "zpx", ZP_BLT_Y)
    a.emit("LDA", "abx", "orb_dy_tbl"); a.emit("STA", "zpx", ZP_BLT_DY)
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "fws_lp")
    a.emit("LDA", "imm", 16); a.emit("STA", "zp", ZP_FIRE_CD)
    a.emit("JMP", "abs", "sfx_torp")

    # Weapon 2: GIANT 16x8 HEAVY MISSILE! (Slot 0, 3x power + mild homing!)
    a.label("fw_missile")
    a.emit("LDA", "zp", ZP_BLT_ACT + 0); a.emit("BNE", "rel", "hw_ret")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_BLT_ACT + 0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 15); a.emit("STA", "zp", ZP_BLT_X + 0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 4);  a.emit("STA", "zp", ZP_BLT_Y + 0)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_BLT_DY + 0)
    a.emit("LDA", "imm", 20); a.emit("STA", "zp", ZP_FIRE_CD)
    a.emit("JMP", "abs", "sfx_missile")

    # -------------------- MOVE PLAYER BULLETS --------------------
    a.label("update_bullets")
    a.emit("LDX", "imm", 0)
    a.label("ubt_lp")
    a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "ubt_nxt")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "ubt_mis")
    # Torpedo (1) or Spread (2): fast +4 px/f + DY every 2 frames!
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_BLT_X); a.emit("ADC", "imm", 4)
    a.emit("BCS", "rel", "ubt_kill")
    a.emit("STA", "zpx", ZP_BLT_X)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ubt_nxt")
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("ADC", "zpx", ZP_BLT_DY)
    a.emit("CMP", "imm", 24); a.emit("BCC", "rel", "ubt_kill")
    a.emit("CMP", "imm", 200); a.emit("BCS", "rel", "ubt_kill")
    a.emit("STA", "zpx", ZP_BLT_Y)
    a.emit("JMP", "abs", "ubt_nxt")

    # Giant Heavy Missile (3): +3 px/f + gentle homing toward Creature 0 or Boss!
    a.label("ubt_mis")
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_BLT_X); a.emit("ADC", "imm", 3)
    a.emit("BCS", "rel", "ubt_kill")
    a.emit("STA", "zpx", ZP_BLT_X)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ubt_nxt")
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BEQ", "rel", "ubm_c0")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("ADC", "imm", 12); a.emit("JMP", "abs", "ubm_tr")
    a.label("ubm_c0"); a.emit("LDA", "zp", ZP_CRE_Y + 0)
    a.label("ubm_tr")
    a.emit("CMP", "zpx", ZP_BLT_Y); a.emit("BEQ", "rel", "ubt_nxt"); a.emit("BCC", "rel", "ubm_up")
    a.emit("INC", "zpx", ZP_BLT_Y); a.emit("JMP", "abs", "ubt_nxt")
    a.label("ubm_up"); a.emit("DEC", "zpx", ZP_BLT_Y); a.emit("JMP", "abs", "ubt_nxt")

    a.label("ubt_kill")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.label("ubt_nxt")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "ubt_lp")
    a.emit("RTS")

    # ==================== WEAPON 3: AUTONOMOUS MINI HELPER SUB (HUNTS FISH ON ITS OWN!) ====================
    a.label("update_mini_sub")
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "ums_go"); a.emit("RTS")
    a.label("ums_go")
    # Pick target (Boss if active, else Creature 0!) and autonomously steer toward & ram/catch it!
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BEQ", "rel", "ums_tc0")
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("STA", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("ADC", "imm", 10); a.emit("STA", "zp", ZP_TMP1)
    a.emit("JMP", "abs", "ums_steer")
    a.label("ums_tc0")
    a.emit("LDA", "zp", ZP_CRE_XHI + 0); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_CRE_Y + 0);   a.emit("STA", "zp", ZP_TMP1)
    a.label("ums_steer")
    # Move Mini Sub X toward target (speed 2 px/f!)
    a.emit("LDA", "zp", ZP_MINI_X); a.emit("CMP", "zp", ZP_TMP0); a.emit("BEQ", "rel", "ums_sy"); a.emit("BCS", "rel", "ums_xl")
    a.emit("INC", "zp", ZP_MINI_X); a.emit("INC", "zp", ZP_MINI_X); a.emit("JMP", "abs", "ums_sy")
    a.label("ums_xl"); a.emit("DEC", "zp", ZP_MINI_X); a.emit("DEC", "zp", ZP_MINI_X)
    a.label("ums_sy")
    a.emit("LDA", "zp", ZP_MINI_Y); a.emit("CMP", "zp", ZP_TMP1); a.emit("BEQ", "rel", "ums_ret"); a.emit("BCS", "rel", "ums_yu")
    a.emit("INC", "zp", ZP_MINI_Y); a.emit("INC", "zp", ZP_MINI_Y); a.emit("RTS")
    a.label("ums_yu"); a.emit("DEC", "zp", ZP_MINI_Y); a.emit("DEC", "zp", ZP_MINI_Y)
    a.label("ums_ret"); a.emit("RTS")

    # ==================== UPDATE 2 LARGE/MEDIUM SEA CREATURES ====================
    a.label("update_creatures")
    a.emit("LDX", "imm", 0)
    a.label("cre_loop")
    a.emit("STX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("INC", "zpx", ZP_CRE_PH)

    # Speed
    a.emit("LDA", "aby", "cre_spd_lo"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "aby", "cre_spd_hi"); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "aby", "cre_pat"); a.emit("CMP", "imm", 2); a.emit("BNE", "rel", "cre_mvx")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("AND", "imm", 0x20); a.emit("BEQ", "rel", "cj_f")
    a.emit("LDA", "imm", 0x48); a.emit("STA", "zp", ZP_TMP0); a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TMP1); a.emit("JMP", "abs", "cre_mvx")
    a.label("cj_f"); a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_TMP0); a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_TMP1)

    a.label("cre_mvx")
    a.emit("SEC"); a.emit("LDA", "zpx", ZP_CRE_XLO); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("SBC", "zp", ZP_TMP1); a.emit("BCS", "rel", "cre_xok")
    a.emit("JSR", "abs", "spawn_creature"); a.emit("JMP", "abs", "cre_next")
    a.label("cre_xok"); a.emit("STA", "zpx", ZP_CRE_XHI)

    # SQUID INK SPRAY! (Creature #4 Squid sprays dark pulsing ink clouds every 32 frames!)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("CMP", "imm", 4); a.emit("BNE", "rel", "cre_no_ink")
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("CMP", "imm", 36); a.emit("BCC", "rel", "cre_no_ink")
    a.emit("CMP", "imm", 236); a.emit("BCS", "rel", "cre_no_ink")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("AND", "imm", 0x1F); a.emit("CMP", "imm", 0x10); a.emit("BNE", "rel", "cre_no_ink")
    a.emit("JSR", "abs", "squid_spray_ink")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.label("cre_no_ink")

    # Y motion (with WEAPON 4 SEARCHLIGHT REPEL OVERRIDE!)
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 4); a.emit("BNE", "rel", "cre_norm_y")
    # Searchlight Beam Zone: X in [SUB_X+12 .. SUB_X+68], Y in [SUB_Y-16 .. SUB_Y+28]!
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("SEC"); a.emit("SBC", "zp", ZP_SUB_X)
    a.emit("CMP", "imm", 68); a.emit("BCS", "rel", "cre_norm_y")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 24)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y); a.emit("CMP", "imm", 44); a.emit("BCS", "rel", "cre_norm_y")
    # FISH IS SCARED BY SEARCHLIGHT! Push it back right (+2px) AND steer away vertically!
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("ADC", "imm", 2)
    a.emit("BCS", "rel", "cr_ry"); a.emit("STA", "zpx", ZP_CRE_XHI)
    a.label("cr_ry")
    a.emit("LDA", "zpx", ZP_CRE_Y); a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BCS", "rel", "cr_rdn")
    a.emit("DEC", "zpx", ZP_CRE_Y); a.emit("DEC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")
    a.label("cr_rdn")
    a.emit("INC", "zpx", ZP_CRE_Y); a.emit("INC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")

    a.label("cre_norm_y")
    a.emit("LDA", "aby", "cre_pat")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "pat_hom")
    a.emit("CMP", "imm", 7); a.emit("BEQ", "rel", "pat_gld")
    a.emit("STA", "zp", ZP_TMP2); a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 6); a.emit("BNE", "rel", "snf"); a.emit("ASL"); a.emit("JMP", "abs", "sidx")
    a.label("snf"); a.emit("CPY", "imm", 0); a.emit("BNE", "rel", "smid"); a.emit("LSR")
    a.label("smid"); a.emit("LSR")
    a.label("sidx"); a.emit("AND", "imm", 0x1F); a.emit("TAY"); a.emit("LDA", "aby", "sin32_tbl")
    a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 4); a.emit("BEQ", "rel", "sap"); a.emit("CPY", "imm", 5); a.emit("BEQ", "rel", "sap")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CPY", "imm", 1); a.emit("BEQ", "rel", "sap"); a.emit("CPY", "imm", 2); a.emit("BEQ", "rel", "sap")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.label("sap")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY)
    a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "syl"); a.emit("LDA", "imm", 32)
    a.label("syl"); a.emit("CMP", "imm", 178); a.emit("BCC", "rel", "sys"); a.emit("LDA", "imm", 178)
    a.label("sys"); a.emit("STA", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")

    a.label("pat_hom")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_Y); a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BEQ", "rel", "cre_cols")
    a.emit("BCC", "rel", "phd"); a.emit("DEC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")
    a.label("phd"); a.emit("INC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")

    a.label("pat_gld")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl"); a.emit("CMP", "imm", 0x80); a.emit("ROR"); a.emit("CMP", "imm", 0x80); a.emit("ROR"); a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY); a.emit("STA", "zpx", ZP_CRE_Y)

    # ---- COLLISIONS FOR CREATURE X: MEGA LASER / 3 BULLETS / MINI SUB / PLAYER ----
    a.label("cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_hitw"); a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "aby", "cre_hith"); a.emit("STA", "zp", ZP_TMP4)

    # 1) GIANT PIERCING MEGA LASER HIT? (X > SUB_X and |CRE_Y - SUB_Y| < 18!)
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "cc_blts")
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("CMP", "zp", ZP_SUB_X); a.emit("BCC", "rel", "cc_blts")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 16)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y); a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "cc_blts")
    a.emit("JMP", "abs", "cre_kill_now")

    # 2) Check all 3 player bullets!
    a.label("cc_blts")
    a.emit("LDY", "imm", 0)
    a.label("ccb_lp")
    a.emit("TYA"); a.emit("TAX")
    a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "ccb_nxt")
    a.emit("STA", "zp", ZP_TMP2)  # save bullet type (3 = heavy missile instant kill!)
    a.emit("LDA", "zpx", ZP_BLT_X); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI); a.emit("CMP", "zp", ZP_TMP3); a.emit("BCS", "rel", "ccb_nxt")
    a.emit("LDA", "zp", ZP_TMP1); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y);   a.emit("CMP", "zp", ZP_TMP4); a.emit("BCS", "rel", "ccb_nxt")
    # BULLET HIT! Clear bullet Y
    a.emit("TYA"); a.emit("TAX"); a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zp", ZP_TMP2); a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "cre_kill_now")  # Heavy Missile 1-shots!
    a.emit("DEC", "zpx", ZP_CRE_HP); a.emit("BEQ", "rel", "cre_kill_now")
    a.emit("JSR", "abs", "sfx_hit"); a.emit("JMP", "abs", "cre_next")
    a.label("ccb_nxt")
    a.emit("INY"); a.emit("CPY", "imm", 3); a.emit("BNE", "rel", "ccb_lp")
    a.emit("LDX", "zp", ZP_LOOP_I)

    # 3) Autonomous Mini Helper Sub catch! (Weapon 3!)
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 3); a.emit("BNE", "rel", "cc_sub")
    a.emit("LDA", "zp", ZP_MINI_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI); a.emit("CMP", "zp", ZP_TMP3); a.emit("BCS", "rel", "cc_sub")
    a.emit("LDA", "zp", ZP_MINI_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y);   a.emit("CMP", "zp", ZP_TMP4); a.emit("BCS", "rel", "cc_sub")
    a.emit("JMP", "abs", "cre_kill_now")

    # 4) Player Submarine collision!
    a.label("cc_sub")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "cre_next")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI); a.emit("CMP", "zp", ZP_TMP3); a.emit("BCS", "rel", "cre_next")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y);   a.emit("CMP", "zp", ZP_TMP4); a.emit("BCS", "rel", "cre_next")
    a.emit("JSR", "abs", "hurt_player")
    a.emit("JMP", "abs", "cre_next")

    a.label("cre_kill_now")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_pts"); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "add_fuel_tick")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("JSR", "abs", "spawn_creature")

    a.label("cre_next")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("INX"); a.emit("CPX", "imm", 2)
    a.emit("BCS", "rel", "cre_ret"); a.emit("JMP", "abs", "cre_loop")
    a.label("cre_ret"); a.emit("RTS")

    # ==================== UPDATE 7-FISH HIGH-SPEED SHMUP FORMATION SQUADRON! ====================
    a.label("update_squadron")
    a.emit("LDA", "zp", ZP_SQD_ALIVE); a.emit("BNE", "rel", "usq_run")
    a.emit("DEC", "zp", ZP_SQD_CD); a.emit("BEQ", "rel", "usq_new")
    a.emit("RTS")
    a.label("usq_new")
    a.emit("LDA", "imm", 210); a.emit("STA", "zp", ZP_SQD_CD)  # Next formation wave ~3.5s after clear!
    a.emit("JMP", "abs", "spawn_squadron")

    a.label("usq_run")
    a.emit("INC", "zp", ZP_SQD_PH)
    a.emit("LDX", "imm", 0)
    a.label("usq_lp")
    a.emit("STX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_SQD_ACT); a.emit("BNE", "rel", "usq_act_go")
    a.emit("JMP", "abs", "usq_nxt")
    a.label("usq_act_go")
    # Wait out stagger delay before entering screen
    a.emit("LDA", "zpx", ZP_SQD_DLY); a.emit("BEQ", "rel", "usq_mv")
    a.emit("DEC", "zpx", ZP_SQD_DLY); a.emit("JMP", "abs", "usq_nxt")

    a.label("usq_mv")
    # Fast shmup speed: -2 px/f!
    a.emit("SEC"); a.emit("LDA", "zpx", ZP_SQD_X); a.emit("SBC", "imm", 2)
    a.emit("BCS", "rel", "usq_xok")
    # Escaped left edge
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_SQD_ACT)
    a.emit("DEC", "zp", ZP_SQD_ALIVE); a.emit("JMP", "abs", "usq_nxt")
    a.label("usq_xok"); a.emit("STA", "zpx", ZP_SQD_X)

    # Formation wave Y (with Searchlight Repel check!)
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 4); a.emit("BNE", "rel", "usq_wy")
    a.emit("LDA", "zpx", ZP_SQD_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_SUB_X); a.emit("CMP", "imm", 68); a.emit("BCS", "rel", "usq_wy")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 24)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_Y); a.emit("CMP", "imm", 44); a.emit("BCS", "rel", "usq_wy")
    # Scared away by searchlight beam!
    a.emit("LDA", "zpx", ZP_SQD_Y); a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BCS", "rel", "usq_rdn")
    a.emit("DEC", "zpx", ZP_SQD_BY); a.emit("DEC", "zpx", ZP_SQD_BY); a.emit("JMP", "abs", "usq_wy")
    a.label("usq_rdn"); a.emit("INC", "zpx", ZP_SQD_BY); a.emit("INC", "zpx", ZP_SQD_BY)

    a.label("usq_wy")
    # Smooth sweeping S-wave (offset by fish index * 3 so they snake gracefully in formation!)
    a.emit("TXA"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "zp", ZP_SQD_PH)
    a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("LDY", "zp", ZP_SQD_PAT); a.emit("BEQ", "rel", "usq_wfull")  # Pat 0 = full sweeping snake!
    a.emit("CMP", "imm", 0x80); a.emit("ROR")                          # Pat 1/2 = tight crisp formation!
    a.label("usq_wfull")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_SQD_BY)
    a.emit("CMP", "imm", 30); a.emit("BCS", "rel", "usq_yl"); a.emit("LDA", "imm", 30)
    a.label("usq_yl"); a.emit("CMP", "imm", 182); a.emit("BCC", "rel", "usq_ys"); a.emit("LDA", "imm", 182)
    a.label("usq_ys"); a.emit("STA", "zpx", ZP_SQD_Y)

    # Check Mega Laser vs Squadron Fish!
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "usq_blts")
    a.emit("LDA", "zpx", ZP_SQD_X); a.emit("CMP", "zp", ZP_SUB_X); a.emit("BCC", "rel", "usq_blts")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 14)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_Y); a.emit("CMP", "imm", 28); a.emit("BCS", "rel", "usq_blts")
    a.emit("JMP", "abs", "usq_kill")

    # Check 3 Player Bullets vs Squadron Fish!
    a.label("usq_blts")
    a.emit("LDY", "imm", 0)
    a.label("usqb_lp")
    a.emit("TYA"); a.emit("TAX"); a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "usqb_nxt")
    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "zpx", ZP_BLT_X); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP0); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "usqb_nxt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP1); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "usqb_nxt")
    # Heavy Missile (type 3) pierces tiny squadron fish! Normal bullets consume!
    a.emit("LDA", "zp", ZP_TMP2); a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "usq_kill")
    a.emit("TYA"); a.emit("TAX"); a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("JMP", "abs", "usq_kill")
    a.label("usqb_nxt")
    a.emit("INY"); a.emit("CPY", "imm", 3); a.emit("BNE", "rel", "usqb_lp")
    a.emit("LDX", "zp", ZP_LOOP_I)

    # Check Mini Helper Sub vs Squadron Fish!
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 3); a.emit("BNE", "rel", "usq_psub")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_MINI_X); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "usq_psub")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_MINI_Y); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_Y); a.emit("CMP", "imm", 16); a.emit("BCC", "rel", "usq_kill")

    # Check Player Sub vs Squadron Fish!
    a.label("usq_psub")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "usq_nxt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_X); a.emit("CMP", "imm", 14); a.emit("BCS", "rel", "usq_nxt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_SQD_Y); a.emit("CMP", "imm", 14); a.emit("BCS", "rel", "usq_nxt")
    a.emit("JSR", "abs", "hurt_player")
    a.emit("JMP", "abs", "usq_nxt")

    # Squadron Fish Destroyed!
    a.label("usq_kill")
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_SQD_ACT)
    a.emit("LDA", "imm", 2); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "add_fuel_tick")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("DEC", "zp", ZP_SQD_ALIVE); a.emit("BNE", "rel", "usq_nxt")
    # FULL SQUADRON CLEARED!! +100 Bonus + Guaranteed Treasure Chest Drop!!
    a.emit("LDA", "imm", 10); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "spawn_chest")

    a.label("usq_nxt")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("INX"); a.emit("CPX", "imm", 7)
    a.emit("BCS", "rel", "usq_ret"); a.emit("JMP", "abs", "usq_lp")
    a.label("usq_ret"); a.emit("RTS")

    # ==================== SQUID INK SPRAY & DARK INK CLOUD PHYSICS ====================
    a.label("squid_spray_ink")
    # Creature index is in ZP_LOOP_I; spawns up to 2 dark billowing ink clouds in ZP_ORB_ACT[0..2]!
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("STA", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_CRE_Y); a.emit("ADC", "imm", 5); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TMP2)  # spawned count (max 2 per spray!)
    a.emit("LDX", "imm", 0)
    a.label("ssi_lp")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BNE", "rel", "ssi_nx")
    a.emit("LDA", "imm", 2); a.emit("STA", "zpx", ZP_ORB_ACT)  # 2 = Squid Ink Cloud!
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "zpx", ZP_ORB_X)
    a.emit("LDA", "zp", ZP_TMP1); a.emit("STA", "zpx", ZP_ORB_Y)
    a.emit("LDA", "zp", ZP_TMP2); a.emit("BNE", "rel", "ssi_dn")
    a.emit("LDA", "imm", 0xFF); a.emit("JMP", "abs", "ssi_dy")  # cloud 1 drifts up-left (-1)
    a.label("ssi_dn"); a.emit("LDA", "imm", 0x01)               # cloud 2 drifts down-left (+1)
    a.label("ssi_dy"); a.emit("STA", "zpx", ZP_ORB_DY)
    a.emit("INC", "zp", ZP_TMP2); a.emit("LDA", "zp", ZP_TMP2); a.emit("CMP", "imm", 2); a.emit("BEQ", "rel", "ssi_sfx")
    a.label("ssi_nx"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "ssi_lp")
    a.emit("LDA", "zp", ZP_TMP2); a.emit("BEQ", "rel", "ssi_ret")
    a.label("ssi_sfx"); a.emit("JSR", "abs", "sfx_torp")
    a.label("ssi_ret"); a.emit("RTS")

    a.label("update_ink_clouds")
    a.emit("LDX", "imm", 0)
    a.label("uic_lp")
    a.emit("STX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BNE", "rel", "uic_go")
    a.emit("JMP", "abs", "uic_nx")
    a.label("uic_go")
    # Drift left at -2 px/f + gentle vertical billow every 4 frames!
    a.emit("SEC"); a.emit("LDA", "zpx", ZP_ORB_X); a.emit("SBC", "imm", 2); a.emit("BCS", "rel", "uic_xok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT); a.emit("JMP", "abs", "uic_nx")
    a.label("uic_xok"); a.emit("STA", "zpx", ZP_ORB_X)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BNE", "rel", "uic_las")
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("ADC", "zpx", ZP_ORB_DY)
    a.emit("CMP", "imm", 28); a.emit("BCC", "rel", "uic_las")
    a.emit("CMP", "imm", 190); a.emit("BCS", "rel", "uic_las")
    a.emit("STA", "zpx", ZP_ORB_Y)
    # Mega Laser vaporizes ink clouds!
    a.label("uic_las")
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "uic_blt")
    a.emit("LDA", "zpx", ZP_ORB_X); a.emit("CMP", "zp", ZP_SUB_X); a.emit("BCC", "rel", "uic_blt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 14)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_Y); a.emit("CMP", "imm", 28); a.emit("BCS", "rel", "uic_blt")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT); a.emit("JMP", "abs", "uic_nx")
    # Player Bullets can shoot through & clear ink clouds (+10 pts)!
    a.label("uic_blt")
    a.emit("LDY", "imm", 0)
    a.label("uicb_lp")
    a.emit("TYA"); a.emit("TAX"); a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "uicb_nx")
    a.emit("LDA", "zpx", ZP_BLT_X); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP0); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "uicb_nx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP1); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "uicb_nx")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT)
    a.emit("TYA"); a.emit("TAX"); a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JMP", "abs", "uic_nx")
    a.label("uicb_nx"); a.emit("INY"); a.emit("CPY", "imm", 3); a.emit("BNE", "rel", "uicb_lp")
    a.emit("LDX", "zp", ZP_LOOP_I)
    # Player Submarine collision with ink cloud!
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "uic_nx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_X); a.emit("CMP", "imm", 15); a.emit("BCS", "rel", "uic_nx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_Y); a.emit("CMP", "imm", 15); a.emit("BCS", "rel", "uic_nx")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT)
    a.emit("JSR", "abs", "hurt_player")
    a.label("uic_nx")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BCS", "rel", "uic_ret")
    a.emit("JMP", "abs", "uic_lp")
    a.label("uic_ret"); a.emit("RTS")

    # ==================== ITEMS: COIN, 1-UP APPLE, WEAPON TREASURE CHEST & BUBBLES ====================
    a.label("update_items")
    # 1. Coin
    a.emit("DEC", "zp", ZP_COIN_X); a.emit("BNE", "rel", "cn_c")
    a.emit("LDA", "imm", 248); a.emit("STA", "zp", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44); a.emit("STA", "zp", ZP_COIN_Y)
    a.label("cn_c")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_COIN_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "ui_chest")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_COIN_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "ui_chest")
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "add_fuel_tick")
    a.emit("JSR", "abs", "sfx_coin")
    a.emit("LDA", "imm", 248); a.emit("STA", "zp", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44); a.emit("STA", "zp", ZP_COIN_Y)

    # 2. Sunken Seabed Weapon Treasure Chest! (Always sinks to seabed Y=176 — dive deep to collect!)
    a.label("ui_chest")
    a.emit("LDA", "zp", ZP_CHST_ACT); a.emit("BNE", "rel", "ch_mv")
    a.emit("DEC", "zp", ZP_CHST_CD); a.emit("BNE", "rel", "ui_apple")
    a.emit("LDA", "imm", 240); a.emit("STA", "zp", ZP_CHST_CD)
    a.emit("JSR", "abs", "spawn_chest")
    # Periodic ocean chests start ALREADY resting deep on the seabed floor (Y=176)!
    a.emit("LDA", "imm", 176); a.emit("STA", "zp", ZP_CHST_Y)
    a.emit("JMP", "abs", "ui_apple")
    a.label("ch_mv")
    # Sink down swiftly until resting solidly on the seabed (Y=176)!
    a.emit("LDA", "zp", ZP_CHST_Y); a.emit("CMP", "imm", 176); a.emit("BCS", "rel", "ch_scr")
    a.emit("INC", "zp", ZP_CHST_Y); a.emit("INC", "zp", ZP_CHST_Y)
    a.label("ch_scr")
    # Scroll along with seabed (-1 px/f; slightly slower while sinking)
    a.emit("DEC", "zp", ZP_CHST_X); a.emit("BNE", "rel", "ch_col")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_CHST_ACT); a.emit("JMP", "abs", "ui_apple")
    a.label("ch_col")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_CHST_X); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "ui_apple")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_CHST_Y); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "ui_apple")
    # CHEST COLLECTED! Advance cleanly to next awesome weapon (0->1->2->3->4->0) + +1 Fuel + +50 pts!
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_CHST_ACT)
    a.emit("INC", "zp", ZP_WEAP)
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 5); a.emit("BCC", "rel", "ch_wok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_WEAP)
    a.label("ch_wok")
    a.emit("LDA", "zp", ZP_FUEL); a.emit("CMP", "imm", 3); a.emit("BCS", "rel", "ch_fok")
    a.emit("INC", "zp", ZP_FUEL)
    a.label("ch_fok")
    a.emit("LDA", "imm", 5); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_apple")

    # 3. 1-Up Healing Apple
    a.label("ui_apple")
    a.emit("LDA", "zp", ZP_APP_ACT); a.emit("BNE", "rel", "ap_mv")
    a.emit("DEC", "zp", ZP_APP_CD); a.emit("BEQ", "rel", "ap_rl"); a.emit("JMP", "abs", "ui_bubs")
    a.label("ap_rl")
    a.emit("LDA", "imm", 210); a.emit("STA", "zp", ZP_APP_CD); a.emit("JSR", "abs", "next_rng")
    a.emit("LDY", "zp", ZP_HEARTS); a.emit("CPY", "imm", 3); a.emit("BCS", "rel", "ap_np")
    a.emit("CMP", "imm", 145); a.emit("BCC", "rel", "ap_sp"); a.emit("JMP", "abs", "ui_bubs")
    a.label("ap_np"); a.emit("CMP", "imm", 90); a.emit("BCC", "rel", "ap_sp"); a.emit("JMP", "abs", "ui_bubs")
    a.label("ap_sp")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_APP_ACT); a.emit("LDA", "imm", 248); a.emit("STA", "zp", ZP_APP_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 48)
    a.emit("STA", "zp", ZP_APP_BY); a.emit("STA", "zp", ZP_APP_Y); a.emit("JMP", "abs", "ui_bubs")
    a.label("ap_mv")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BEQ", "rel", "ap_bb")
    a.emit("DEC", "zp", ZP_APP_X); a.emit("BNE", "rel", "ap_bb")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT); a.emit("JMP", "abs", "ui_bubs")
    a.label("ap_bb")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl"); a.emit("CMP", "imm", 0x80); a.emit("ROR"); a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_APP_BY); a.emit("STA", "zp", ZP_APP_Y)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_X); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "ui_bubs")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_Y); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "ui_bubs")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "zp", ZP_HEARTS); a.emit("CMP", "imm", 5); a.emit("BCS", "rel", "ap_m")
    a.emit("INC", "zp", ZP_HEARTS)
    a.label("ap_m"); a.emit("LDA", "imm", 5); a.emit("JSR", "abs", "add_score_tens"); a.emit("JSR", "abs", "sfx_apple")

    # 4. Bubbles
    a.label("ui_bubs")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "uib_r")
    a.emit("LDX", "imm", 1)
    a.label("uib_lp")
    a.emit("DEC", "zpx", ZP_BUB_Y); a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("CMP", "imm", 26); a.emit("BCS", "rel", "uib_n")
    a.emit("LDA", "imm", 196); a.emit("STA", "zpx", ZP_BUB_Y)
    a.label("uib_n"); a.emit("DEX"); a.emit("BPL", "rel", "uib_lp")
    a.label("uib_r"); a.emit("RTS")

    a.label("hurt_player")
    a.emit("LDA", "imm", 75); a.emit("STA", "zp", ZP_INV)
    a.emit("JSR", "abs", "sfx_hurt")
    a.emit("DEC", "zp", ZP_HEARTS); a.emit("BNE", "rel", "hpa")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_STATE)
    a.label("hpa"); a.emit("RTS")

    # ==================== 3,000-PT GIANT KRAKEN BOSS AI ====================
    a.label("update_boss")
    a.emit("INC", "zp", ZP_BOSS_PH)
    a.emit("LDA", "zp", ZP_BOSS_FLSH); a.emit("BEQ", "rel", "bf0"); a.emit("DEC", "zp", ZP_BOSS_FLSH)
    a.label("bf0")
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("CMP", "imm", 192); a.emit("BCC", "rel", "b_ar")
    a.emit("DEC", "zp", ZP_BOSS_X); a.emit("JMP", "abs", "b_yt")
    a.label("b_ar")
    a.emit("LDA", "zp", ZP_BOSS_PH); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl"); a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "imm", 180); a.emit("STA", "zp", ZP_BOSS_X)

    a.label("b_yt")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "b_fr")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BEQ", "rel", "b_fr"); a.emit("BCC", "rel", "byd")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 32); a.emit("BCC", "rel", "b_fr")
    a.emit("DEC", "zp", ZP_BOSS_Y); a.emit("JMP", "abs", "b_fr")
    a.label("byd")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 162); a.emit("BCS", "rel", "b_fr"); a.emit("INC", "zp", ZP_BOSS_Y)

    a.label("b_fr")
    a.emit("DEC", "zp", ZP_BOSS_FIRE); a.emit("BNE", "rel", "b_orbs")
    a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("CMP", "imm", 9); a.emit("BCC", "rel", "bfe")
    a.emit("LDA", "imm", 58); a.emit("JMP", "abs", "bfs")
    a.label("bfe"); a.emit("LDA", "imm", 40)
    a.label("bfs"); a.emit("STA", "zp", ZP_BOSS_FIRE)
    a.emit("LDX", "imm", 0)
    a.label("bfsl"); a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "bfsp")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bfsl"); a.emit("JMP", "abs", "b_orbs")
    a.label("bfsp")
    a.emit("LDA", "imm", 1); a.emit("STA", "zpx", ZP_ORB_ACT)
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("STA", "zpx", ZP_ORB_X)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("ADC", "imm", 12); a.emit("STA", "zpx", ZP_ORB_Y)
    a.emit("LDA", "abx", "orb_dy_tbl"); a.emit("STA", "zpx", ZP_ORB_DY); a.emit("JSR", "abs", "sfx_torp")

    a.label("b_orbs")
    a.emit("LDX", "imm", 0)
    a.label("bolp")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "bonx")
    a.emit("SEC"); a.emit("LDA", "zpx", ZP_ORB_X); a.emit("SBC", "imm", 2); a.emit("BCS", "rel", "box")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT); a.emit("JMP", "abs", "bonx")
    a.label("box"); a.emit("STA", "zpx", ZP_ORB_X)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BNE", "rel", "boc")
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("ADC", "zpx", ZP_ORB_DY); a.emit("STA", "zpx", ZP_ORB_Y)
    a.label("boc")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "bonx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "bonx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "bonx")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT); a.emit("JSR", "abs", "hurt_player")
    a.label("bonx"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bolp")

    # Mega Laser burns Boss every 14 frames!
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "b_blts")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x0F); a.emit("BNE", "rel", "b_blts")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 16)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 40); a.emit("BCS", "rel", "b_blts")
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "damage_boss")
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BNE", "rel", "b_blts"); a.emit("RTS")

    # 3 Player Bullets vs Boss! (Heavy Missile deals 3 damage!)
    a.label("b_blts")
    a.emit("LDX", "imm", 0)
    a.label("bbl_lp")
    a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "bbl_n")
    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "zpx", ZP_BLT_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_X); a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "bbl_n")
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "bbl_n")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_BLT_ACT)
    a.emit("LDA", "zp", ZP_TMP2); a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "bbl_m3")
    a.emit("LDA", "imm", 1); a.emit("JMP", "abs", "bbl_do")
    a.label("bbl_m3"); a.emit("LDA", "imm", 3)
    a.label("bbl_do")
    a.emit("STX", "zp", ZP_LOOP_I); a.emit("JSR", "abs", "damage_boss"); a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BNE", "rel", "bbl_n"); a.emit("RTS")
    a.label("bbl_n"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bbl_lp")

    # Mini Helper Sub damages Boss every 16 frames on contact!
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 3); a.emit("BNE", "rel", "b_body")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x0F); a.emit("BNE", "rel", "b_body")
    a.emit("LDA", "zp", ZP_MINI_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_X); a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "b_body")
    a.emit("LDA", "zp", ZP_MINI_Y); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "b_body")
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "damage_boss")
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BNE", "rel", "b_body"); a.emit("RTS")

    # Boss body collision
    a.label("b_body")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "b_ret")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_X); a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "b_ret")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "b_ret")
    a.emit("JSR", "abs", "hurt_player")
    a.label("b_ret"); a.emit("RTS")

    # Damage Boss by A
    a.label("damage_boss")
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 10); a.emit("STA", "zp", ZP_BOSS_FLSH)
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("SBC", "zp", ZP_TMP0)
    a.emit("BEQ", "rel", "db_dead"); a.emit("BPL", "rel", "db_alive")
    a.label("db_dead")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_BOSS_ACT)
    a.emit("STA", "zp", ZP_ORB_ACT + 0); a.emit("STA", "zp", ZP_ORB_ACT + 1); a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("LDA", "zp", ZP_HEARTS); a.emit("CMP", "imm", 5); a.emit("BCS", "rel", "db_h")
    a.emit("INC", "zp", ZP_HEARTS)
    a.label("db_h")
    a.emit("LDA", "imm", 50); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_apple"); a.emit("RTS")
    a.label("db_alive"); a.emit("STA", "zp", ZP_BOSS_HP); a.emit("RTS")

    # ==================== BUILD OAM SPRITES ($0200, <= 61 SPRITES!) ====================
    a.label("build_oam")
    a.emit("LDX", "imm", 0); a.emit("LDA", "imm", 0xF8)
    a.label("oam_clr"); a.emit("STA", "abx", 0x0200); a.emit("INX"); a.emit("INX"); a.emit("INX"); a.emit("INX"); a.emit("BNE", "rel", "oam_clr")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_OAM_IDX)

    # 1. Score HUD (4 digits: X=12..36)
    a.emit("LDX", "imm", 0)
    a.label("hud_sc")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_SC0); a.emit("ADC", "imm", 0x30); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 12); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 4); a.emit("BNE", "rel", "hud_sc")

    # 2. Weapon Badge Letter (X=50: T/S/M/O/L) + 3-Bar Charge Fuel Gauge (X=62,70,78 — blinks when FULL 3/3!)
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDX", "zp", ZP_WEAP); a.emit("LDA", "abx", "weap_chr"); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0202)  # Emerald badge!
    a.emit("LDA", "imm", 50); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)

    a.emit("LDX", "imm", 0)
    a.label("hud_fuel")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("CPX", "zp", ZP_FUEL); a.emit("BCC", "rel", "hf_lit")
    a.emit("LDA", "imm", TILE_SP_FUEL_E); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x01); a.emit("JMP", "abs", "hf_p")
    a.label("hf_lit")
    a.emit("LDA", "imm", TILE_SP_FUEL_F); a.emit("STA", "aby", 0x0201)
    # Flash gold/coral when FULL (3/3) so player knows Super Weapon is READY!
    a.emit("LDA", "zp", ZP_FUEL); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "hf_gld")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "hf_gld")
    a.emit("LDA", "imm", 0x02); a.emit("JMP", "abs", "hf_p")
    a.label("hf_gld"); a.emit("LDA", "imm", 0x00)
    a.label("hf_p"); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 62); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "hud_fuel")

    # 3. Hearts HUD (up to 5 Hearts at X=200..232)
    a.emit("LDX", "imm", 0)
    a.label("hud_hp")
    a.emit("CPX", "zp", ZP_HEARTS); a.emit("BCS", "rel", "hud_hp_d")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 200); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 5); a.emit("BNE", "rel", "hud_hp")
    a.label("hud_hp_d")

    # 4. Hero Yellow Submarine
    a.emit("LDA", "zp", ZP_INV); a.emit("AND", "imm", 0x04); a.emit("BNE", "rel", "sub_sk")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202); a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("BNE", "rel", "sbb"); a.emit("LDA", "imm", 0x02); a.emit("JMP", "abs", "sbw")
    a.label("sbb"); a.emit("LDA", "imm", 0x05)
    a.label("sbw"); a.emit("STA", "aby", 0x0201); a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202); a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("sub_sk")

    # 5. GIANT PIERCING MEGA LASER (6 blazing segments across screen!) OR Searchlight Cone OR Mini Sub OR Bullets!
    a.emit("LDA", "zp", ZP_LASER_TM); a.emit("BEQ", "rel", "oam_weap_fx")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 16); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("STA", "zp", ZP_TMP1)  # shimmering rainbow palette!
    a.emit("LDX", "imm", 0)
    a.label("olas_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 4); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", TILE_SP_LASER); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP1); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP0); a.emit("ADC", "imm", 28); a.emit("BCC", "rel", "olas_ok")
    a.emit("JMP", "abs", "oam_bomb")
    a.label("olas_ok")
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "olas_lp")
    a.emit("JMP", "abs", "oam_bomb")

    a.label("oam_weap_fx")
    # Searchlight Cone (Weapon 4: 4 bright cone tiles ahead of sub!)
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 4); a.emit("BEQ", "rel", "oam_sl_go")
    a.emit("JMP", "abs", "oam_mini")
    a.label("oam_sl_go")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    for dx, dy, tl in ((18, 0, TILE_SP_BEAM_T), (18, 8, TILE_SP_BEAM_B), (34, -4, TILE_SP_BEAM_T), (34, 12, TILE_SP_BEAM_B)):
        a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", dy & 0xFF); a.emit("STA", "aby", 0x0200)
        a.emit("LDA", "imm", tl); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
        a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", dx); a.emit("STA", "aby", 0x0203)
        a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # Mini Helper Sub (Weapon 3!)
    a.label("oam_mini")
    a.emit("LDA", "zp", ZP_WEAP); a.emit("CMP", "imm", 3); a.emit("BNE", "rel", "oam_blts")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_MINI_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", TILE_SP_MINI); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_MINI_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)

    # 3 Player Bullets (Torpedo / Spread / Giant 16x8 Missile!)
    a.label("oam_blts")
    a.emit("LDX", "imm", 0)
    a.label("obl_lp")
    a.emit("LDA", "zpx", ZP_BLT_ACT); a.emit("BEQ", "rel", "obl_n")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "obl_mis")
    a.emit("CMP", "imm", 2); a.emit("BEQ", "rel", "obl_sp")
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "zp", ZP_TMP0); a.emit("LDA", "imm", 0x01); a.emit("JMP", "abs", "obl_w")
    a.label("obl_sp"); a.emit("LDA", "imm", TILE_SP_SPREAD); a.emit("STA", "zp", ZP_TMP0); a.emit("LDA", "imm", 0x00)
    a.label("obl_w")
    a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zpx", ZP_BLT_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("JMP", "abs", "obl_n")
    # Giant 16x8 Heavy Missile (2 tiles!)
    a.label("obl_mis")
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", TILE_SP_MIS_L); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zpx", ZP_BLT_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("LDA", "zpx", ZP_BLT_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", TILE_SP_MIS_R); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202); a.emit("CLC"); a.emit("LDA", "zpx", ZP_BLT_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("obl_n"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "obl_lp")

    # 6. Bomb Shockwave Ring (4 expanding rings!)
    a.label("oam_bomb")
    a.emit("LDA", "zp", ZP_BOMB_FL); a.emit("BNE", "rel", "obm_go")
    a.emit("JMP", "abs", "oam_items")
    a.label("obm_go")
    a.emit("LDA", "imm", 24); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOMB_FL); a.emit("ASL"); a.emit("ASL"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDY", "zp", ZP_OAM_IDX)
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        a.emit("LDA", "zp", ZP_SUB_Y)
        if sy > 0: a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
        else: a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
        a.emit("STA", "aby", 0x0200)
        a.emit("LDA", "imm", TILE_SP_BOOM); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
        a.emit("LDA", "zp", ZP_SUB_X)
        if sx > 0: a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP0)
        else: a.emit("SEC"); a.emit("SBC", "zp", ZP_TMP0)
        a.emit("STA", "aby", 0x0203)
        a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # 7. Items: Coin + 1-Up Apple + Floating Weapon Treasure Chest!
    a.label("oam_items")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_COIN_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "oc0")
    a.emit("LDA", "imm", 0x0B); a.emit("JMP", "abs", "ocw")
    a.label("oc0"); a.emit("LDA", "imm", 0x0A)
    a.label("ocw"); a.emit("STA", "aby", 0x0201); a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_COIN_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)

    a.emit("LDA", "zp", ZP_APP_ACT); a.emit("BNE", "rel", "oap_go")
    a.emit("JMP", "abs", "oam_chest")
    a.label("oap_go")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    for dy, dx, tl in ((0, 0, 0x06), (0, 8, 0x07), (8, 0, 0x08), (8, 8, 0x09)):
        a.emit("LDA", "zp", ZP_APP_Y)
        if dy: a.emit("CLC"); a.emit("ADC", "imm", dy)
        a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", tl); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
        a.emit("LDA", "zp", ZP_APP_X)
        if dx: a.emit("CLC"); a.emit("ADC", "imm", dx)
        a.emit("STA", "aby", 0x0203); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    a.label("oam_chest")
    a.emit("LDA", "zp", ZP_CHST_ACT); a.emit("BNE", "rel", "och_go")
    a.emit("JMP", "abs", "oam_foes")
    a.label("och_go")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    for dy, dx, tl in ((0, 0, TILE_SP_CHEST), (0, 8, TILE_SP_CHEST + 1), (8, 0, TILE_SP_CHEST + 2), (8, 8, TILE_SP_CHEST + 3)):
        a.emit("LDA", "zp", ZP_CHST_Y)
        if dy: a.emit("CLC"); a.emit("ADC", "imm", dy)
        a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", tl); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)  # Gleaming golden chest!
        a.emit("LDA", "zp", ZP_CHST_X)
        if dx: a.emit("CLC"); a.emit("ADC", "imm", dx)
        a.emit("STA", "aby", 0x0203); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # 8. BOSS vs (2 CREATURES + 7-FISH SHMUP SQUADRON!)
    a.label("oam_foes")
    a.emit("LDA", "zp", ZP_BOSS_ACT); a.emit("BNE", "rel", "oam_boss"); a.emit("JMP", "abs", "oam_ocean")

    a.label("oam_boss")
    a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("CLC"); a.emit("ADC", "imm", 1); a.emit("LSR"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDX", "imm", 0)
    a.label("bhp_lp")
    a.emit("CPX", "zp", ZP_TMP0); a.emit("BCS", "rel", "bhp_d")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", TILE_SP_BHP); a.emit("STA", "aby", 0x0201); a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 104); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 8); a.emit("BNE", "rel", "bhp_lp")
    a.label("bhp_d")

    a.emit("LDA", "zp", ZP_BOSS_FLSH); a.emit("AND", "imm", 0x02); a.emit("BEQ", "rel", "bpn")
    a.emit("LDA", "imm", 0x00); a.emit("JMP", "abs", "bps")
    a.label("bpn"); a.emit("LDA", "imm", 0x02)
    a.label("bps"); a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "imm", TILE_SP_BOSS); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("STA", "zp", ZP_TMP4)
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_TMP2)
    a.label("br_lp")
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_PTR_HI)
    a.label("bc_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TMP4); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP3); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_PTR_LO); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INC", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "imm", 8); a.emit("BCC", "rel", "bcx")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("DEY"); a.emit("DEY"); a.emit("DEY"); a.emit("DEY")
    a.emit("LDA", "imm", 0xF8); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 248)
    a.label("bcx"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("DEC", "zp", ZP_PTR_HI); a.emit("BNE", "rel", "bc_lp")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP4); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP4)
    a.emit("DEC", "zp", ZP_TMP2); a.emit("BNE", "rel", "br_lp")

    a.emit("LDX", "imm", 0)
    a.label("bolp2")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "bon2")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", TILE_SP_ORB); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zpx", ZP_ORB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("bon2"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bolp2")
    a.emit("JMP", "abs", "oam_bubs")

    # Normal Ocean: 2 Large Creatures + 7-Fish High-Speed Squadron!
    a.label("oam_ocean")
    a.emit("LDX", "imm", 0)
    a.label("ocre_lp")
    a.emit("STX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_base"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "aby", "cre_tw");   a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "aby", "cre_th");   a.emit("STA", "zp", ZP_TMP2)
    # Procedural Evolving Bioluminescent Creature Palette Morph!
    a.emit("LDA", "zpx", ZP_CRE_VAR); a.emit("AND", "imm", 0x03); a.emit("CLC"); a.emit("ADC", "aby", "cre_pal")
    a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "zpx", ZP_CRE_VAR); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "ocr_pfix")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("LSR"); a.emit("LSR"); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x01)
    a.emit("CLC"); a.emit("ADC", "zp", ZP_TMP3)
    a.label("ocr_pfix"); a.emit("AND", "imm", 0x03); a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "zpx", ZP_CRE_Y);   a.emit("STA", "zp", ZP_TMP4)
    a.label("ocr_lp")
    a.emit("LDX", "zp", ZP_LOOP_I)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_TMP1);     a.emit("STA", "zp", ZP_PTR_HI)
    a.label("occ_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TMP4); a.emit("STA", "aby", 0x0200); a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP3); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INC", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "imm", 8); a.emit("BCC", "rel", "ocx")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("DEY"); a.emit("DEY"); a.emit("DEY"); a.emit("DEY")
    a.emit("LDA", "imm", 0xF8); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 248)
    a.label("ocx"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("DEC", "zp", ZP_PTR_HI); a.emit("BNE", "rel", "occ_lp")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP4); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP4)
    a.emit("DEC", "zp", ZP_TMP2); a.emit("BNE", "rel", "ocr_lp")
    a.emit("LDX", "zp", ZP_LOOP_I); a.emit("INX"); a.emit("CPX", "imm", 2); a.emit("BCS", "rel", "oam_sqd")
    a.emit("JMP", "abs", "ocre_lp")

    # 7-Fish High-Speed Shmup Formation Squadron!
    a.label("oam_sqd")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04); a.emit("BEQ", "rel", "osq_f0")
    a.emit("LDA", "imm", TILE_SP_SQD1); a.emit("JMP", "abs", "osq_ft")
    a.label("osq_f0"); a.emit("LDA", "imm", TILE_SP_SQD0)
    a.label("osq_ft"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDX", "imm", 0)
    a.label("osq_lp")
    a.emit("LDA", "zpx", ZP_SQD_ACT); a.emit("BEQ", "rel", "osq_n")
    a.emit("LDA", "zpx", ZP_SQD_DLY); a.emit("BNE", "rel", "osq_n")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_SQD_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0);   a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00);     a.emit("STA", "aby", 0x0202)  # Gleaming gold formation fish!
    a.emit("LDA", "zpx", ZP_SQD_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("osq_n"); a.emit("INX"); a.emit("CPX", "imm", 7); a.emit("BNE", "rel", "osq_lp")

    # Dark Bubbling Squid Ink Clouds (in normal ocean mode! Writhing H/V flip animation!)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x08); a.emit("BEQ", "rel", "oik_a0")
    a.emit("LDA", "imm", 0xC2); a.emit("JMP", "abs", "oik_at")  # H+V flip + Pal 2!
    a.label("oik_a0"); a.emit("LDA", "imm", 0x02)
    a.label("oik_at"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDX", "imm", 0)
    a.label("oik_lp")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "oik_nx")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", TILE_SP_INK); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP0);   a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_ORB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("oik_nx"); a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "oik_lp")

    # 9. Bubbles + START!/OVER!
    a.label("oam_bubs")
    a.emit("LDX", "imm", 0)
    a.label("obl2")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 0x0D); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x21); a.emit("STA", "aby", 0x0202); a.emit("LDA", "zpx", ZP_BUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 2); a.emit("BNE", "rel", "obl2")

    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "oam_r")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "oam_r")
    a.emit("LDX", "imm", 0)
    a.label("prm_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("LDA", "imm", 108); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_STATE); a.emit("BEQ", "rel", "pst"); a.emit("LDA", "abx", "txt_over"); a.emit("JMP", "abs", "pw")
    a.label("pst"); a.emit("LDA", "abx", "txt_start")
    a.label("pw"); a.emit("STA", "aby", 0x0201); a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 104); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "prm_lp")
    a.label("oam_r"); a.emit("RTS")

    # ==================== SFX & 3-SONG CONTRASTING OST ENGINE ====================
    a.label("sfx_coin");    a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",7);  a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0x30); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_torp");    a.emit("LDA","imm",2); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",5);  a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0x90); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_missile"); a.emit("LDA","imm",3); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",10); a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0xE0); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_hit");     a.emit("LDA","imm",3); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",7);  a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0xC0); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_hurt");    a.emit("LDA","imm",4); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",12); a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0x20); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",2); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_apple");   a.emit("LDA","imm",5); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",18); a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0xD0); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",1); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_super");   a.emit("LDA","imm",5); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",28); a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0x40); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",2); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")
    a.label("sfx_boss_roar"); a.emit("LDA","imm",4); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",22); a.emit("STA","zp",ZP_SFX_TMR); a.emit("LDA","imm",0x80); a.emit("STA","zp",ZP_SFX_PLO); a.emit("LDA","imm",2); a.emit("STA","zp",ZP_SFX_PHI); a.emit("RTS")

    a.label("update_sfx")
    a.emit("LDA","zp",ZP_SFX_TMR); a.emit("BNE","rel","usg")
    a.emit("LDA","zp",ZP_SFX_KIND); a.emit("BEQ","rel","usr")
    a.emit("LDA","imm",0); a.emit("STA","zp",ZP_SFX_KIND); a.emit("LDA","imm",0xB0); a.emit("STA","abs",0x4004)
    a.label("usr"); a.emit("RTS")
    a.label("usg")
    a.emit("DEC","zp",ZP_SFX_TMR); a.emit("LDA","zp",ZP_SFX_KIND)
    a.emit("CMP","imm",4); a.emit("BEQ","rel","usd"); a.emit("CMP","imm",3); a.emit("BEQ","rel","usd")
    a.emit("SEC"); a.emit("LDA","zp",ZP_SFX_PLO); a.emit("SBC","imm",0x10); a.emit("STA","zp",ZP_SFX_PLO)
    a.emit("LDA","zp",ZP_SFX_PHI); a.emit("SBC","imm",0); a.emit("STA","zp",ZP_SFX_PHI); a.emit("JMP","abs","uso")
    a.label("usd")
    a.emit("CLC"); a.emit("LDA","zp",ZP_SFX_PLO); a.emit("ADC","imm",0x16); a.emit("STA","zp",ZP_SFX_PLO)
    a.emit("LDA","zp",ZP_SFX_PHI); a.emit("ADC","imm",0); a.emit("STA","zp",ZP_SFX_PHI)
    a.label("uso")
    a.emit("LDA","zp",ZP_SFX_TMR); a.emit("LSR"); a.emit("CLC"); a.emit("ADC","imm",2)
    a.emit("CMP","imm",8); a.emit("BCC","rel","usv"); a.emit("LDA","imm",7)
    a.label("usv")
    a.emit("ORA","imm",0xB0); a.emit("STA","abs",0x4004); a.emit("LDA","imm",0x08); a.emit("STA","abs",0x4005)
    a.emit("LDA","zp",ZP_SFX_PLO); a.emit("STA","abs",0x4006); a.emit("LDA","zp",ZP_SFX_PHI); a.emit("AND","imm",7); a.emit("STA","abs",0x4007); a.emit("RTS")

    a.label("update_music")
    a.emit("LDA","zp",ZP_FRAME); a.emit("AND","imm",3); a.emit("BNE","rel","uma")
    a.emit("LDA","zp",ZP_MUS_ENV); a.emit("BEQ","rel","umh"); a.emit("DEC","zp",ZP_MUS_ENV)
    a.emit("LDX","zp",ZP_MUS_TRK); a.emit("LDA","zp",ZP_MUS_ENV); a.emit("ORA","abx","trk_duty"); a.emit("STA","abs",0x4000)
    a.label("umh")
    a.emit("LDA","zp",ZP_SFX_KIND); a.emit("BNE","rel","uma")
    a.emit("LDA","zp",ZP_MUS_HENV); a.emit("BEQ","rel","uma"); a.emit("DEC","zp",ZP_MUS_HENV)
    a.emit("LDA","zp",ZP_MUS_HENV); a.emit("ORA","imm",0x70); a.emit("STA","abs",0x4004)
    a.label("uma")
    a.emit("LDX","zp",ZP_MUS_TRK); a.emit("CLC")
    a.emit("LDA","zp",ZP_MUS_ACLO); a.emit("ADC","abx","trk_inc_lo"); a.emit("STA","zp",ZP_MUS_ACLO)
    a.emit("LDA","zp",ZP_MUS_ACHI); a.emit("ADC","abx","trk_inc_hi"); a.emit("STA","zp",ZP_MUS_ACHI)
    a.emit("BCS","rel","ums"); a.emit("RTS")
    a.label("ums")
    a.emit("LDX","zp",ZP_MUS_TRK); a.emit("LDY","zp",ZP_MUS_STEP)
    a.emit("LDA","abx","trk_mel_lo"); a.emit("STA","zp",ZP_MPTR_LO); a.emit("LDA","abx","trk_mel_hi"); a.emit("STA","zp",ZP_MPTR_HI)
    a.emit("LDA","iny",ZP_MPTR_LO); a.emit("BEQ","rel","umhm"); a.emit("STA","zp",ZP_TMP0)
    a.emit("LDA","imm",6); a.emit("STA","zp",ZP_MUS_ENV)
    a.emit("LDA","abx","trk_duty"); a.emit("ORA","imm",6); a.emit("STA","abs",0x4000); a.emit("LDA","imm",8); a.emit("STA","abs",0x4001)
    a.emit("LDX","zp",ZP_TMP0); a.emit("LDA","abx","pulse_lo"); a.emit("STA","abs",0x4002); a.emit("LDA","abx","pulse_hi"); a.emit("STA","abs",0x4003)
    a.label("umhm")
    a.emit("LDA","zp",ZP_SFX_KIND); a.emit("BNE","rel","umb")
    a.emit("LDX","zp",ZP_MUS_TRK); a.emit("LDY","zp",ZP_MUS_STEP)
    a.emit("LDA","abx","trk_hrm_lo"); a.emit("STA","zp",ZP_MPTR_LO); a.emit("LDA","abx","trk_hrm_hi"); a.emit("STA","zp",ZP_MPTR_HI)
    a.emit("LDA","iny",ZP_MPTR_LO); a.emit("BEQ","rel","umb"); a.emit("TAX")
    a.emit("LDA","imm",4); a.emit("STA","zp",ZP_MUS_HENV); a.emit("LDA","imm",0x74); a.emit("STA","abs",0x4004); a.emit("LDA","imm",8); a.emit("STA","abs",0x4005)
    a.emit("LDA","abx","pulse_lo"); a.emit("STA","abs",0x4006); a.emit("LDA","abx","pulse_hi"); a.emit("STA","abs",0x4007)
    a.label("umb")
    a.emit("LDX","zp",ZP_MUS_TRK); a.emit("LDY","zp",ZP_MUS_STEP)
    a.emit("LDA","abx","trk_bas_lo"); a.emit("STA","zp",ZP_MPTR_LO); a.emit("LDA","abx","trk_bas_hi"); a.emit("STA","zp",ZP_MPTR_HI)
    a.emit("LDA","iny",ZP_MPTR_LO); a.emit("BEQ","rel","umadv"); a.emit("TAX")
    a.emit("LDA","imm",0xA8); a.emit("STA","abs",0x4008); a.emit("LDA","abx","tri_lo"); a.emit("STA","abs",0x400A); a.emit("LDA","abx","tri_hi"); a.emit("STA","abs",0x400B)
    a.label("umadv")
    a.emit("INC","zp",ZP_MUS_STEP); a.emit("LDA","zp",ZP_MUS_STEP); a.emit("CMP","imm",128); a.emit("BCC","rel","umd")
    a.emit("LDA","imm",0); a.emit("STA","zp",ZP_MUS_STEP); a.emit("INC","zp",ZP_MUS_TRK)
    a.emit("LDA","zp",ZP_MUS_TRK); a.emit("CMP","imm",3); a.emit("BCC","rel","umd"); a.emit("LDA","imm",0); a.emit("STA","zp",ZP_MUS_TRK)
    a.label("umd"); a.emit("RTS")

    # ==================== READ-ONLY DATA TABLES ====================
    # Initial 32-byte Palette (BG World 0 + Vibrant Sprite Palettes)
    a.label("pal_data")
    a.bytes([
        0x11, 0x21, 0x30, 0x0F,   0x11, 0x16, 0x27, 0x0F,   0x11, 0x1A, 0x2A, 0x0F,   0x11, 0x14, 0x25, 0x0F,
        0x11, 0x28, 0x30, 0x0F,   0x11, 0x2C, 0x30, 0x0F,   0x11, 0x16, 0x30, 0x0F,   0x11, 0x1A, 0x2A, 0x0F,
    ])
    # 4 Evolving Demoscene Underwater Color Worlds (16 BG bytes each!):
    # 0: Tropical Rainbow Reef | 1: Bioluminescent Neon Abyss | 2: Golden Sunset Lagoon | 3: Royal Atlantis Prism
    a.label("pal_worlds")
    a.bytes([
        # World 0: Tropical Rainbow Coral Reef (Sapphire, Coral Orange, Emerald Kelp, Rose-Magenta Reef!)
        0x11, 0x21, 0x30, 0x0F,   0x11, 0x16, 0x27, 0x0F,   0x11, 0x1A, 0x2A, 0x0F,   0x11, 0x14, 0x25, 0x0F,
        # World 1: Bioluminescent Midnight Abyss (Deep Indigo, Electric Cyan, Hot Neon Violet, Glowing Acid-Lime!)
        0x02, 0x1C, 0x3C, 0x0F,   0x02, 0x14, 0x24, 0x0F,   0x02, 0x1A, 0x3B, 0x0F,   0x02, 0x27, 0x38, 0x0F,
        # World 2: Golden Sunset Lagoon (Deep Teal, Sunlit Turquoise, Terracotta Coral, Tropical Jade, Amber Gold!)
        0x0C, 0x2B, 0x30, 0x0F,   0x0C, 0x16, 0x26, 0x0F,   0x0C, 0x1B, 0x2A, 0x0F,   0x0C, 0x27, 0x37, 0x0F,
        # World 3: Abyssal Royal Violet Prism (Deep Violet Water, Ice Crystal, Ruby Coral, Sea Emerald, Sunlit Gold!)
        0x03, 0x21, 0x3C, 0x0F,   0x03, 0x15, 0x25, 0x0F,   0x03, 0x1A, 0x2B, 0x0F,   0x03, 0x28, 0x38, 0x0F,
    ])
    # Live Demoscene Shimmer Cycling Tables (caustics, magma/coral pulse, glowing reef crystals!)
    a.label("pal_shimmer_0"); a.bytes([0x21, 0x2C, 0x31, 0x2C])
    a.label("pal_shimmer_1"); a.bytes([0x27, 0x28, 0x37, 0x27])
    a.label("pal_shimmer_3"); a.bytes([0x25, 0x35, 0x38, 0x24])

    # Procedural Demoscene Multi-Octave Reef Synthesis Tables!
    # Organic seabed terrace height (0..4 tiles above baseline, smooth canyons + coral plateaus!)
    a.label("reef_h_tbl")
    a.bytes([1, 2, 3, 4, 4, 3, 2, 1, 0, 1, 2, 3, 3, 2, 1, 0, 2, 3, 4, 3, 2, 2, 1, 0, 1, 3, 4, 4, 3, 1, 0, 1])
    a.label("reef_top_tbl");  a.bytes([0x11, 0x10, 0x18, 0x03])  # shells / brain coral / table coral / crystal geode
    a.label("reef_fill_tbl"); a.bytes([0x02, 0x03, 0x11, 0x02])  # craggy reef stone / embedded geode / fossil strata
    # 8 Procedural Stacked Reef Sculptures (3 vertical tiers: s0 bottom -> s1 mid -> s2 crown)
    a.label("reef_s0_tbl");   a.bytes([0x04, 0x16, 0x17, 0x19, 0x1A, 0x10, 0x05, 0x00])
    a.label("reef_s1_tbl");   a.bytes([0x05, 0x13, 0x15, 0x19, 0x14, 0x16, 0x05, 0x00])
    a.label("reef_s2_tbl");   a.bytes([0x04, 0x00, 0x00, 0x18, 0x00, 0x15, 0x17, 0x00])
    # Kaleidoscopic 4-Subpalette Packed Attribute Mosaic Bytes (every 16x16 block pops with vibrant color!)
    a.label("reef_attr_tbl"); a.bytes([0xE4, 0xB1, 0x6C, 0x93, 0xD8, 0x4E, 0x72, 0xC9])
    a.label("txt_start"); a.bytes([ord(c) for c in "START!"])
    a.label("txt_over");  a.bytes([ord(c) for c in "OVER! "])
    a.label("weap_chr");  a.bytes([ord("T"), ord("S"), ord("M"), ord("O"), ord("L")])  # Torp / Spread / Missile / Option-MiniSub / Light!
    a.label("orb_dy_tbl"); a.bytes([0xFF, 0x00, 0x01])
    # 7-Fish Formation Geometry Tables (V-Wedge & Double-Row Dive!)
    a.label("sqd_v_dly"); a.bytes([0, 7, 7, 14, 14, 21, 21])
    a.label("sqd_v_dy");  a.bytes([0, (-12) & 0xFF, 12, (-24) & 0xFF, 24, (-36) & 0xFF, 36])
    a.label("sqd_d_dly"); a.bytes([0, 6, 12, 18, 24, 30, 36])
    a.label("sqd_d_dy");  a.bytes([(-16) & 0xFF, 16, (-16) & 0xFF, 16, (-16) & 0xFF, 16, 0])

    sin32 = [int(round(math.sin(i * 2 * math.pi / 32.0) * 24)) & 0xFF for i in range(32)]
    a.label("sin32_tbl"); a.bytes(sin32)
    a.label("mul28_lo"); a.bytes([(i * 28) & 0xFF for i in range(16)])
    a.label("mul28_hi"); a.bytes([((i * 28) >> 8) & 0xFF for i in range(16)])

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

    a.label("pulse_lo"); a.bytes(PULSE_LO_TBL); a.label("pulse_hi"); a.bytes(PULSE_HI_TBL)
    a.label("tri_lo");   a.bytes(TRI_LO_TBL);   a.label("tri_hi");   a.bytes(TRI_HI_TBL)
    a.label("trk_inc_lo"); a.bytes([t["inc"] & 0xFF for t in SUB_TRACKS])
    a.label("trk_inc_hi"); a.bytes([(t["inc"] >> 8) & 0xFF for t in SUB_TRACKS])
    a.label("trk_duty");   a.bytes([t["duty"] for t in SUB_TRACKS])

    for prefix, field in (("mel", "mel"), ("hrm", "harm"), ("bas", "bass")):
        a.label(f"trk_{prefix}_lo")
        for i in range(3): a.byte_lo(f"sub_{prefix}_{i}")
        a.label(f"trk_{prefix}_hi")
        for i in range(3): a.byte_hi(f"sub_{prefix}_{i}")
    for i, tr in enumerate(SUB_TRACKS):
        a.label(f"sub_mel_{i}"); a.bytes([enc_note(m) for m in tr["mel"]])
        a.label(f"sub_hrm_{i}"); a.bytes([enc_note(m) for m in tr["harm"]])
        a.label(f"sub_bas_{i}"); a.bytes([enc_note(m) for m in tr["bass"]])

    a.label("bchunk_t_lo")
    for i in range(6): a.byte_lo(f"bc_t_{i}")
    a.label("bchunk_t_hi")
    for i in range(6): a.byte_hi(f"bc_t_{i}")
    a.label("bchunk_a_lo")
    for i in range(6): a.byte_lo(f"bc_a_{i}")
    a.label("bchunk_a_hi")
    for i in range(6): a.byte_hi(f"bc_a_{i}")
    for i in range(6):
        a.label(f"bc_t_{i}"); a.bytes(chunks_t[i])
        a.label(f"bc_a_{i}"); a.bytes(chunks_a[i])

    a.label("nt0_init"); a.bytes(build_initial_nametable(chunks_t[0], chunks_a[0], chunks_t[1], chunks_a[1]))
    a.label("nt1_init"); a.bytes(build_initial_nametable(chunks_t[2], chunks_a[2], chunks_t[3], chunks_a[3]))
    return a.assemble(size=0x8000)


def main():
    chr_rom, base_tiles, plane_map, ship_map = build_chr_rom()
    chunks_t, chunks_a = build_biome_chunks(plane_map, ship_map)
    prg, used = build_prg_rom(base_tiles, chunks_t, chunks_a)
    assert len(prg) == 32768 and len(chr_rom) == 8192
    header = b"NES\x1a" + bytes([2, 1, 0x01, 0x00]) + bytes(8)
    rom = header + prg + chr_rom
    out_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web", "roms", "jamtendo-sub.nes"))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(rom)
    print(f"Built {out_path} ({len(rom)} bytes, Mapper 0 NROM-256, PRG used={used}/32762 bytes, BG CHR 256/256!)")
    print("  Demoscene Reef:  6502 procedural evolving coral terraces + 4 color worlds + live palette shimmer!")
    print("  Creatures/Ink:   Procedural bioluminescent morphs + Ink-Spraying Squid + 7-fish shmup formations!")
    print("  Chests/Weapons:  Sunken Seabed Chests (Y=176, dive to grab!) -> [T/S/M/O/L] + Fuel=3+B Bomb+MegaLaser!")


if __name__ == "__main__":
    main()
