#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""
Build script for Jamtendo's 100% original 6502 NES side-scrolling homebrew cartridge (v3):
  "Jamtendo: Yellow Submarine v3" (web/roms/jamtendo-sub.nes)

v3 Upgrades:
  - Dynamic Infinite Varied Underwater World (streaming 16-tile biome chunks during NMI VBlank!):
      0: Pineapple Reef & Vibrant Corals (branching staghorn coral, fan coral, pineapple house)
      1: GIANT SUNKEN AIRPLANE WRECK (tilted vintage prop plane fuselage, broken wing, cockpit, tail!)
      2: GIANT SUNKEN PIRATE SHIPWRECK (galleon hull, broken mast, tattered flag, treasure chest!)
      3: Coral Garden & Anemone Reef (lush multi-color branching corals, brain corals, sky vine)
      4: Sunken Atlantis Temple Ruins (cracked marble pillars, ?-blocks, emerald warp pipe)
      5: Deep Kelp Canyon & Twin Pipes (tall kelp forest, coral rocks, double warp pipes)
  - 15 distinct 8-bit Sea Creatures with unique sizes, speeds & patterns:
      * Slow Homing / Tracking creatures: Jellyfish, Octopus, Pufferfish gently track your submarine!
      * Fast Hunters & Acrobatics: Shark (fast homing), Dolphin (jumping arc), Squid (jet burst),
        Giant Whale (4x2), Giant Manta Ray (3x2), Tiny Fish School, Butterflyfish, Sea Turtle,
        Seabed Crab, Seahorse, Glowing Sea Eel, Starfish!
  - 3,000-Point GIANT KRAKEN KING BOSS BATTLE (every 3,000 pts!):
      * 32x32 (4x4 tile) animated Boss glides in with an 8-pip HUD HP bar (16 torpedo hits)
      * Tracks player lane, lunges gently, and fires aimed ink-orbs to dodge!
      * Defeating the Boss awards +500 pts, +1 Heart (up to 5 Hearts!), and victory fanfare!
  - Periodic 1-Up Healing Apple (+1 Heart up to 5 Hearts + 50 pts)
  - 3 Contrasting 4x-length (128-step) Chill OSTs: D Dorian Mystery, A Mixolydian Reggae, E Minor Jazz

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
# 2. CHR-ROM ART: CORALS + GIANT PLANE WRECK + GIANT SHIPWRECK + 15 FISH + BOSS!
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


# ==============================================================================
# 2A. MONUMENTAL HALF-BURIED WEATHERED WRECK GENERATORS (1/3 ~ 1/2 SCREEN TALL!)
# ==============================================================================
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
    h = len(c)
    w = len(c[0])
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
    """Draw rough branching underwater coral / barnacles directly onto a wreck!"""
    branches = [
        (0, 0, -4 * scale, -7 * scale),
        (0, 0, 0, -9 * scale),
        (0, 0, 5 * scale, -6 * scale),
        (-2 * scale, -4 * scale, -6 * scale, -5 * scale),
        (2 * scale, -3 * scale, 6 * scale, -9 * scale),
    ]
    for x0, y0, x1, y1 in branches:
        draw_thick_line(c, cx + x0, cy + y0, cx + x1, cy + y1, 2, 3)
    for x0, y0, x1, y1 in branches:
        draw_thick_line(c, cx + x0, cy + y0, cx + x1, cy + y1, 1, 2)
    draw_px(c, cx, cy - 8 * scale, 2)


def add_outline_and_grime(c, seed=17):
    """Add crisp NES ink outline + gritty rust/barnacle/weathering speckles!"""
    h, w = len(c), len(c[0])
    # 1. Dark ink border around any filled pixel touching sky (0)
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

    # 2. Deterministic gritty weathering speckles (barnacles, rust pits, moss spots)
    s = seed
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            if c[y][x] == 1:
                r = (s >> 16) & 31
                if r == 0:
                    c[y][x] = 3  # rust pit / grime fleck
                elif r == 1:
                    c[y][x] = 2  # barnacle / mineral speck


def generate_monumental_plane_canvas():
    """
    96x88 px (12x11 tiles = ~37% of screen height!) crashed vintage airliner/bomber!
    Tilted sharply nose-down into seabed mud, broken jagged wing jutting skyward,
    soaring damaged tail fin, gaping hull breach, bent prop, encrusted corals & kelp!
    """
    W, H = 96, 88
    c = make_canvas(W, H)

    # 1. Towering damaged vertical tail fin soaring up-right (y=4..42!)
    tail = [(72, 34), (82, 4), (92, 6), (91, 14), (88, 17), (92, 23), (89, 44), (74, 46)]
    draw_poly_fill(c, tail, 1)
    # Tail highlight stripe & dark rudder seam
    draw_thick_line(c, 83, 8, 86, 38, 1, 2)
    draw_thick_line(c, 88, 10, 87, 36, 0, 3)

    # 2. Massive broken upper wing jutting diagonally up-left from mid-fuselage!
    wing_up = [(38, 48), (18, 16), (29, 13), (34, 21), (39, 19), (56, 44)]
    draw_poly_fill(c, wing_up, 1)
    draw_thick_line(c, 22, 18, 46, 44, 1, 2)  # sunlit wing edge
    # Broken engine nacelle dangling under wing
    draw_poly_fill(c, [(25, 29), (34, 26), (37, 35), (27, 38)], 1)
    draw_thick_line(c, 24, 28, 22, 40, 1, 3)  # bent prop blade

    # 3. Massive tilted fuselage nose-dived into seabed mud! (x=6..90, y=38..84)
    fuse = [(6, 76), (12, 62), (34, 50), (68, 38), (89, 36), (91, 47), (76, 59), (44, 74), (16, 84)]
    draw_poly_fill(c, fuse, 1)
    # Upper metallic glint along fuselage spine
    draw_thick_line(c, 16, 62, 82, 39, 1, 2)
    # Horizontal rivet seam along side
    draw_thick_line(c, 22, 70, 82, 46, 0, 3)

    # 4. Shattered cockpit glass windows (near nose) & dark porthole windows!
    draw_poly_fill(c, [(13, 64), (24, 58), (27, 63), (16, 69)], 2)
    draw_thick_line(c, 18, 61, 21, 66, 0, 3)  # cracked glass strut
    for i in range(6):
        wx = 35 + i * 7
        wy = 58 - int(i * 2.5)
        draw_poly_fill(c, [(wx, wy), (wx + 4, wy - 1), (wx + 4, wy + 4), (wx, wy + 5)], 3)
        draw_px(c, wx + 1, wy + 1, 2)

    # 5. Huge gaping rusted hull breach / crack in lower fuselage!
    draw_poly_fill(c, [(46, 63), (56, 58), (60, 65), (50, 71)], 3)
    draw_thick_line(c, 49, 62, 57, 66, 0, 0)  # dark hole right through to deep sea!
    draw_thick_line(c, 53, 59, 55, 68, 0, 3)  # exposed metal rib

    # 6. Bent nose propeller blades sticking out of the seabed mud!
    draw_thick_line(c, 8, 74, 2, 60, 1, 2)
    draw_thick_line(c, 8, 76, 4, 86, 1, 2)

    # 7. Seabed dirt/sand mound & rubble burying the crashed nose & lower belly (y=72..87)!
    mound = [(0, 87), (0, 79), (14, 73), (32, 75), (52, 70), (74, 76), (95, 81), (95, 87)]
    draw_poly_fill(c, mound, 1)
    for rx, ry in [(10, 81), (26, 82), (48, 78), (64, 82), (82, 83)]:
        draw_thick_line(c, rx, ry, rx + 5, ry + 1, 1, 2)  # rubble highlights

    # 8. Corals, anemones & tangled kelp encrusted right ON the crashed plane!
    draw_coral_cluster(c, 42, 48, 1)   # coral growing on broken wing root!
    draw_coral_cluster(c, 68, 39, 1)   # coral crowning tail root!
    draw_coral_cluster(c, 22, 78, 1)   # coral blooming on buried nose!
    draw_coral_cluster(c, 78, 76, 1)   # seabed reef coral right!
    # Hanging kelp strands dripping off wing & tail
    for kx, ky0, kh in [(20, 22, 16), (30, 35, 14), (86, 45, 22)]:
        for dy in range(kh):
            draw_px(c, kx + int(math.sin(dy * 0.45) * 1.5), ky0 + dy, 2)

    add_outline_and_grime(c, seed=42)
    return c


def generate_monumental_ship_canvas():
    """
    104x96 px (13x12 tiles = 40%+ of screen height!) sunken weathered pirate galleon!
    Towering snapped mainmast with crow's nest & ragged torn sails, massive tilted
    cracked hull with gaping rib breach, half-buried bow sunk deep in seabed mud & corals!
    """
    W, H = 104, 96
    c = make_canvas(W, H)

    # 1. Towering snapped Mainmast & Foremast (y=4..68 — nearly HALF the screen tall!)
    draw_thick_line(c, 52, 6, 54, 66, 2, 1)    # mainmast trunk
    draw_thick_line(c, 51, 8, 53, 64, 0, 2)    # timber edge glint
    draw_thick_line(c, 28, 28, 33, 72, 1, 1)   # tilted broken foremast

    # Crooked Crow's Nest near top of mainmast!
    draw_poly_fill(c, [(44, 16), (62, 16), (60, 23), (46, 23)], 1)
    draw_thick_line(c, 45, 17, 61, 17, 0, 2)

    # Tilted yardarms (crossbeams)
    draw_thick_line(c, 32, 29, 74, 23, 1, 1)   # upper main yardarm
    draw_thick_line(c, 36, 46, 72, 41, 1, 1)   # lower main yardarm
    draw_thick_line(c, 14, 42, 40, 38, 1, 1)   # broken fore yardarm

    # Tattered ghostly sails full of jagged rips & holes!
    sail1 = [(35, 30), (71, 25), (68, 40), (60, 37), (56, 43), (45, 39), (38, 44)]
    draw_poly_fill(c, sail1, 2)
    draw_poly_fill(c, [(46, 31), (51, 31), (50, 35), (46, 35)], 0)  # torn hole in sail!
    draw_poly_fill(c, [(61, 29), (65, 29), (64, 33), (60, 32)], 0)  # second tear!
    sail2 = [(16, 43), (38, 40), (35, 53), (26, 49), (20, 56)]
    draw_poly_fill(c, sail2, 2)
    # Tattered pirate pennant at very top!
    draw_poly_fill(c, [(53, 5), (68, 7), (64, 10), (69, 13), (53, 13)], 2)

    # 2. Broken Bowsprit jutting forward-down left into the deep!
    draw_thick_line(c, 4, 60, 24, 68, 2, 1)

    # 3. Massive Weathered Tilted Galleon Hull + Towering Stern Castle! (x=12..98, y=48..92)
    hull = [
        (12, 66), (22, 62), (46, 61), (68, 57), (76, 47), (98, 44),
        (96, 66), (86, 84), (62, 92), (24, 92), (14, 82),
    ]
    draw_poly_fill(c, hull, 1)

    # Ornate stern castle railing & glowing broken captain cabin windows!
    draw_thick_line(c, 77, 47, 97, 45, 1, 2)
    for wx in (80, 86, 92):
        draw_poly_fill(c, [(wx, 52), (wx + 4, 52), (wx + 4, 58), (wx, 58)], 2)
        draw_px(c, wx + 2, 55, 3)

    # Horizontal deck rail & wood plank lines across the giant hull
    draw_thick_line(c, 16, 66, 74, 61, 1, 2)
    for py in (71, 77, 83):
        draw_thick_line(c, 18, py, 86, py - 4, 0, 3)

    # Row of dark cannon portholes
    for cx in (26, 38, 66, 78):
        cy = 72 - int((cx - 26) * 0.08)
        draw_poly_fill(c, [(cx, cy), (cx + 5, cy), (cx + 5, cy + 5), (cx, cy + 5)], 3)
        draw_px(c, cx + 2, cy + 2, 0)

    # 4. HUGE GAPING CRACKED BREACH IN HULL WITH EXPOSED WOODEN RIBS!
    draw_poly_fill(c, [(46, 68), (62, 65), (60, 82), (44, 83)], 3)
    draw_poly_fill(c, [(48, 70), (59, 68), (58, 80), (47, 80)], 0)
    # Jagged snapped wooden ribs sticking across the dark hole!
    for rx in (50, 54, 58):
        draw_thick_line(c, rx, 69, rx, 80, 0, 1)

    # 5. Deep seabed sand/dirt mound burying the tilted bow & keel (y=80..95)!
    mound = [(0, 95), (0, 85), (18, 78), (36, 84), (66, 86), (88, 80), (103, 86), (103, 95)]
    draw_poly_fill(c, mound, 1)
    for rx, ry in [(10, 88), (28, 89), (54, 90), (78, 87), (94, 90)]:
        draw_thick_line(c, rx, ry, rx + 6, ry + 1, 1, 2)

    # 6. Lush corals, barnacles & dripping kelp overtaking the shipwreck!
    draw_coral_cluster(c, 16, 79, 1)   # coral on buried bow!
    draw_coral_cluster(c, 72, 58, 1)   # coral crowning mid-deck!
    draw_coral_cluster(c, 91, 81, 1)   # giant reef coral at stern base!
    # Dripping kelp hanging off broken yardarm & bowsprit
    for kx, ky0, kh in [(10, 62, 16), (70, 26, 18), (34, 48, 14)]:
        for dy in range(kh):
            draw_px(c, kx + int(math.sin(dy * 0.45) * 1.5), ky0 + dy, 2)

    add_outline_and_grime(c, seed=99)
    return c


def pack_canvas_dedup(canvas, bg_tiles, next_idx, max_tiles=256):
    """
    Slice an (8*H) x (8*W) pixel canvas into 8x8 tiles with AUTOMATIC DEDUPLICATION!
    Empty tiles map to 0x00; identical tiles share one CHR index so massive 1/2-screen
    art fits comfortably inside standard 8KB CHR-ROM!
    """
    h_px, w_px = len(canvas), len(canvas[0])
    assert h_px % 8 == 0 and w_px % 8 == 0
    tw, th = w_px // 8, h_px // 8

    # Index existing non-empty tiles + empty 0x00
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
                # Fallback: pick closest visual tile by bit popcount distance (rarely needed!)
                best_i, best_d = 0, 999
                for idx_c in range(0x1B, max_tiles):
                    d = sum(bin(enc[k] ^ bg_tiles[idx_c][k]).count("1") for k in range(16))
                    if d < best_d:
                        best_d, best_i = d, idx_c
                tile_map[ty][tx] = best_i
    return tile_map, next_idx

# --- 32x32 GIANT KRAKEN KING BOSS (4x4 = 16 Sprite tiles, $A0..$AF, Pal 2 Coral-Crimson Crown!) ---
ART_BOSS_KRAKEN = [
    "...........33...33...33.........",
    "..........3223.3223.3223........",
    "..........32223222232223........",
    "..........32222222222223........",
    ".........3333333333333333.......",
    ".......33111111111111111133.....",
    ".....331112211111111111111133...",
    "....31112221111111111111111113..",
    "...3111221111111111111111111113.",
    "..311111111111111111111111111113",
    "..311133331111111113333111111113",
    "..311322223111111132222311111113",
    "..311323323111111132332311111113",
    "..311323323111111132332311111113",
    "..311133331111111113333111111113",
    "...3111111111333311111111111113.",
    "....31111111322223111111111113..",
    ".....331111113333111111111133...",
    ".....31133111111111111331113....",
    "...33113.31133111133113.31133...",
    "..31113..3113.3113.3113..31113..",
    ".31123..3113..3113..3113..32113.",
    "31123...3123..3123..3213...32113",
    "3113....3113..3113..3113....3113",
    ".33....3113...3113...3113....33.",
    "......3123....3123....3213......",
    "......3113....3113....3113......",
    ".......33....3113......33.......",
    ".............3123...............",
    "..............33................",
    "................................",
    "................................",
]

# --- 16x16 1-UP HEALING APPLE ---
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

# --- ALL 15 DISTINCT SEA CREATURES ---
ART_C0_JELLY = [
    "....33333333....","..331111111133..",".31122111111113.",".31221111111113.",
    "3111133113311113","3111133113311113","3111111111111113",".33333333333333.",
    "..313.313.313...",".313..313..313..","..313.313.313...","...313.313.313..",
    "..313..313..313.",".313..313..313..","..3....3....3...","................",
]
ART_C1_OCTOPUS = [
    "....33333333....","..331112211133..",".31111111111113.",".31111111111113.",
    ".31122111221113.",".31233112331113.","..311111111113..","..331113311133..",
    ".31133111133113.","3113.311113.3113","313..313313..313",".3..313..313..3.",
    "...313....313...","..313..33..313..","...3..3113..3...","......3333......",
]
ART_C2_SHARK = [
    "...........333..........","..........31113.........",".........311113.........","........3111113......33.",
    ".....333111111133...313.","...33111111111111333113.",".3311123111111111111113.","3111113311111111111113..",
    "322222222222221111113...",".332323232222222111113..","...33333222222222111113.","........333222233...313.",
    "..........31113......33.","...........333..........","........................","........................",
]
ART_C3_WHALE = [
    "......2..2......................",".....2.22.2.....................",".......22.......................","....33333333333333333...........",
    "..331111111111111111133.....333.",".311111111111111111111133..31113","3111221111111111111111111331113.","311233111111111111111111111113..",
    "31111111111111111111111111113...","322222222222222221111111111113..",".322322322322322221111111111113.","..332222222222222233331111131113",
    "....33333333333333....3333..333.","...........31113................","............333.................","................................",
]
ART_C4_SQUID = [
    "................","...........33...",".........33113..",".......33112113.",
    ".....33111111113","....311231111113",".33311133111113.","31131111111113..",
    ".33311133111113.","....311231111113",".....33111111113",".......33111113.",
    ".........33113..","...........33...","................","................",
]
ART_C5_MANTA = [
    ".........333............","........31113...........",".......3112113..........","......311111113.........",
    "....331111111113........","..331111111111113.......",".3112311111111111333333.","311111111111111111111113",
    ".3112311111111111333333.","..331111111111113.......","....331111111113........","......311111113.........",
    ".......3112113..........","........31113...........",".........333............","........................",
]
ART_C6_SCHOOL = [
    "................","..333....3......",".31213..313.....","31311133113.....",
    ".31113..33......","..333...........","................","........333...3.",
    ".......31213.313","......3131113113",".......31113.33.","..333...333.....",
    ".31213..3.......","3131113313......",".31113..3.......","..333...........",
]
ART_C7_PUFFER = [
    "....3..3..3.....","...313313313....",".3311111111133..","311122111111113.",
    ".312331111111133","3111111111111113",".31111122211113.","3111112222211113",
    ".311112222211133","3111111222111113",".31111111111113.","..331111111133..",
    "...313313313....","....3..3..3.....","................","................",
]
ART_C8_BUTTERFLY = [
    "....33333.......","..331212133..33.",".313121211133113","3111121211111113",
    "3111121211111113",".311121211133113","..331212133..33.","....33333.......",
]
ART_C9_TURTLE = [
    "................","......333333....","....3312112133..","...311112111113.",
    ".33312111121113.","3131311211112113","3111333333333333",".33322222222223.",
    "....3322222233..","...3113....3113.","..3113......3113","...33........33.",
    "................","................","................","................",
]
ART_C10_CRAB = [
    ".33..3....3..33.","3113313333133113",".31311111111313.","..311321123113..",
    ".31111111111113.","3133111111113313","3.3.33333333.3.3","..3..3....3..3..",
]
ART_C11_SEAHORSE = [
    "..3333..",".311213.","33131113","3111113.",".331113.","..312133","..312113","..312113",
    "..312133","...3113.","...3113.","..3113..",".3113...",".313.3..","..333...","........",
]
ART_C12_EEL = [
    "..3333..........3333....",".3121133......33121133..","3131121133..331121112133","311111121133112111111113",
    ".3331111121121111331113.","....3311112211133..333..","......333333333.........","........................",
]
ART_C13_STARFISH = [
    ".......33.......","......3113......",".....312213.....",".....311113.....",
    ".33331111113333.","3111113113111113",".31111311311113.","..311111111113..",
    "...3111331113...","...3111111113...","..311113311113..","..31113..31113..",
    ".31113....31113.",".3333......3333.","................","................",
]
ART_C14_DOLPHIN = [
    "...........333..........","..........31113.........",".......33311113.........",".....331111111133.......",
    "...3311111111111133..33.",".33111321111111111133113","31111111111111111111113.",".333222222221111111113..",
    "....332222222211111113..","......33322223311111113.",".........3113...33...33.","..........33............",
    "........................","........................","........................","........................",
]

# Creature Metadata: (art, tw, th, sp_pal, speed_8_8, pattern_id, hp, score_tens)
# pattern_id:
#   0 = gentle slow swell,  1 = pulsing vertical bob,   2 = jet burst,
#   3 = HOMING TRACKER! (slow homing for Jelly/Octopus/Puffer, fast homing for Shark!)
#   4 = wide manta swoop,   5 = playful dolphin arc,    6 = rapid slither, 7 = seabed/steady glide
CREATURE_SPECS = [
    (ART_C0_JELLY,     2, 2, 2, 0x0088, 3, 1, 2),  # 0: Jellyfish (0.53 px/f, SLOW TRACKER!)
    (ART_C1_OCTOPUS,   2, 2, 2, 0x00A8, 3, 1, 3),  # 1: Octopus   (0.66 px/f, SLOW TRACKER!)
    (ART_C2_SHARK,     3, 2, 1, 0x01C8, 3, 2, 5),  # 2: Shark     (1.78 px/f, FAST TRACKER!)
    (ART_C3_WHALE,     4, 2, 1, 0x0078, 0, 2, 6),  # 3: Whale     (0.47 px/f, GIANT majestic swell)
    (ART_C4_SQUID,     2, 2, 2, 0x0120, 2, 1, 3),  # 4: Squid     (jet burst dart-pause!)
    (ART_C5_MANTA,     3, 2, 1, 0x00E8, 4, 2, 4),  # 5: Manta Ray (wide graceful swoop)
    (ART_C6_SCHOOL,    2, 2, 0, 0x0180, 6, 1, 3),  # 6: Fish School (fast tight wave)
    (ART_C7_PUFFER,    2, 2, 0, 0x0098, 3, 1, 3),  # 7: Pufferfish (0.59 px/f, SLOW TRACKER!)
    (ART_C8_BUTTERFLY, 2, 1, 0, 0x0140, 6, 1, 2),  # 8: Butterflyfish (zippy ripple)
    (ART_C9_TURTLE,    2, 2, 3, 0x00C8, 7, 1, 3),  # 9: Sea Turtle (steady glide)
    (ART_C10_CRAB,     2, 1, 2, 0x0118, 7, 1, 2),  # 10: Reef Crab (seabed scuttler)
    (ART_C11_SEAHORSE, 1, 2, 0, 0x0090, 1, 1, 3),  # 11: Seahorse (tall upright bob)
    (ART_C12_EEL,      3, 1, 3, 0x0198, 6, 1, 4),  # 12: Sea Eel (rapid tight slither)
    (ART_C13_STARFISH, 2, 2, 2, 0x00D8, 1, 1, 2),  # 13: Starfish (gentle float)
    (ART_C14_DOLPHIN,  3, 2, 1, 0x01A8, 5, 1, 4),  # 14: Dolphin (playful jumping arc)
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
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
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


TILE_SP_BOSS  = 0xA0  # 4x4 = 16 tiles ($A0..$AF)


def build_chr_rom():
    bg = [bytes(16)] * 256
    sp = [bytes(16)] * 256

    # --- BG TILES ($01..$1A) ---
    bg[0x01] = encode_tile(["........",".111....","........","....11..","........","........","........","........"])
    bg[0x02] = encode_tile(["33333333","32222223","31113113","31113113","33333333","32322223","31311113","31311113"])
    bg[0x03] = encode_tile(["33333333","31111113","31222113","31112113","31121113","31111113","31121113","33333333"])
    bg[0x04] = encode_tile(["...323..","..3213..",".31213..","..3123..","...3213.","...3123.","..3213..","...323.."])
    bg[0x05] = encode_tile(["..323...","32123...",".332323.","...3213.","...323..",".32123..","..3323..","...323.."])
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
    bg[0x10] = encode_tile([".333333.","32111113","31121113","31111213","31211113","31111113","31112113","33333333"])
    bg[0x11] = encode_tile(["33333333","22122122","11111111","33333333","31131113","31131113","33333333","31111313"])
    bg[0x12] = encode_tile(["2222....",".1111222","........","........","........","........","........","........"])

    # --- NEW VIBRANT CORALS & SUNKEN RUINS ($13..$1A)! ---
    # 0x13: Branching Staghorn Coral Left
    bg[0x13] = encode_tile([
        "..33....",".3213.33",".3213321","..311311","...31111","....3111","...31111","..311111",
    ])
    # 0x14: Branching Staghorn Coral Right
    bg[0x14] = encode_tile([
        "....33..","33.3123.","1233123.","113113..","11113...","1113....","11113...","111113..",
    ])
    # 0x15: Giant Fan Coral Crown
    bg[0x15] = encode_tile([
        ".33..33.","32133213","31211213",".311113.","..3113..","..3113..","...33...","...33...",
    ])
    # 0x16: Round Brain Coral Mound
    bg[0x16] = encode_tile([
        "..3333..",".322113.","32133113","31321313","31113113","31311313","31111113","33333333",
    ])
    # 0x17: Cute Sea Anemone
    bg[0x17] = encode_tile([
        "323..323","31332313",".3131313","..31113.",".3111113","31211123","31111113","33333333",
    ])
    # 0x18: Atlantis Marble Pillar Cap
    bg[0x18] = encode_tile([
        "33333333","32222223","31122113",".333333.","..3213..","..3213..","..3213..","..3213..",
    ])
    # 0x19: Atlantis Cracked Pillar Shaft
    bg[0x19] = encode_tile([
        "..3213..","..3213..","..3313..","..3233..","..3213..","..3213..","..3213..","..3213..",
    ])
    # 0x1A: Glowing Sunken Treasure Chest
    bg[0x1A] = encode_tile([
        ".333333.","32222223","31122113","33322333","31133113","31111113","31111113","33333333",
    ])

    # Pack Monumental 1/3~1/2-Screen Half-Buried Airplane Wreck (12x11) & Shipwreck (13x12) with auto-dedup!
    next_bg = 0x1B
    plane_map, next_bg = pack_canvas_dedup(generate_monumental_plane_canvas(), bg, next_bg, 0xEB)
    ship_map, next_bg = pack_canvas_dedup(generate_monumental_ship_canvas(), bg, next_bg, 0xEB)
    assert next_bg <= 0xEB, f"Wrecks overflowed 0xEB: {next_bg}"

    # --- FILL REMAINING 21 SLOTS (0xEB..0xFF) -> EXACTLY 256/256 BG TILES MAXED OUT! ---
    # 1. TOWERING SUNKEN LIGHTHOUSE (7 tiles: 0xEB..0xF1)
    bg[0xEB] = encode_tile(["32222222","32222222","32222222","33333333","31111111","31111311","31111111","33333333"])  # Striped wall L
    bg[0xEC] = encode_tile(["22222223","22222223","22232223","33333333","11111113","11111113","11311113","33333333"])  # Striped wall R
    bg[0xED] = encode_tile(["32233322","32330332","32300032","33300033","31300031","31330331","31133311","33333333"])  # Cracked window
    bg[0xEE] = encode_tile(["33333333","32.32.32","32.32.32","33333333","31111111","32222222","33333333",".3111111"])  # Balcony rail L
    bg[0xEF] = encode_tile(["33333333","23.23.23","23.23.23","33333333","11111113","22222223","33333333","1111113."])  # Balcony rail R
    bg[0xF0] = encode_tile(["33333333","32230032","32030032","32032032","32000032","32300332","32233222","33333333"])  # Shattered lantern
    bg[0xF1] = encode_tile(["...33...","..3213..",".321113.","32111113","31111113","33333333","32222223","33333333"])  # Roof dome cap

    # 2. TOWERING SUNKEN ATLANTIS TEMPLE (6 tiles: 0xF2..0xF7)
    bg[0xF2] = encode_tile(["......33","....3322","..332211","33221111","32111131","31111111","33333333","32222222"])  # Pediment slope L
    bg[0xF3] = encode_tile(["..3333..",".322223.","32133123","31322313","31322313","31133113","33333333","22222222"])  # Pediment keystone
    bg[0xF4] = encode_tile(["33......","2233....","112233..","11112233","13111123","11111113","33333333","22222223"])  # Pediment slope R
    bg[0xF5] = encode_tile(["32132132","32132132","32132132","32133132","32132132","32132132","32132132","32132132"])  # Thick fluted col L
    bg[0xF6] = encode_tile(["13213213","13213213","13233213","13213213","13213213","13213213","13213213","13213213"])  # Thick fluted col R
    bg[0xF7] = encode_tile(["..33....",".3213.33","32113321","32132132","32132132","32132132","32132132","32132132"])  # Jagged broken col

    # 3. TOWERING DEEP-SEA VOLCANO & GIANT CORAL ROCK ARCH (8 tiles: 0xF8..0xFF)
    bg[0xF8] = encode_tile(["......33",".....321","....3211","...32131","..321111",".3211311","32111111","31131111"])  # Volcano cliff L
    bg[0xF9] = encode_tile(["33......","123.....","1123....","13123...","111123..","1131123.","11111123","11113113"])  # Volcano cliff R
    bg[0xFA] = encode_tile(["11131111","12111131","11113111","31111121","11311111","11112131","13111111","11131121"])  # Basalt rocky fill
    bg[0xFB] = encode_tile(["..22.22.",".322222.","32122111","31112111","31311111","31111311","31111111","31131111"])  # Magma crater L
    bg[0xFC] = encode_tile([".22.22..",".222223.","11122123","11121113","11111313","11311113","11111113","11113113"])  # Magma crater R
    bg[0xFD] = encode_tile(["..222...",".22122..","..12222.","...2212.","..222...",".21222..","..221...","...2...."])  # Rising steam plume
    bg[0xFE] = encode_tile(["32111111","31111111","31111211","31113333","3113....","313.....","33......","3......."])  # Coral arch under L
    bg[0xFF] = encode_tile(["11111123","11111113","11211113","33331113","....3113",".....313","......33",".......3"])  # Coral arch under R

    print(f"  BG CHR-ROM MAXED: 256/256 unique tiles! (Wrecks={next_bg - 0x1B} + 21 Monumental Lighthouse/Temple/Volcano/Arch tiles!)")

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

    # Giant 32x32 Kraken King Boss ($A0..$AF) + Boss Ink Orb ($B0) + Boss HP Bar pip ($B1)!
    assert slice_meta(ART_BOSS_KRAKEN, sp, TILE_SP_BOSS) == 0xB0
    # 0xB0: Boss Glowing Coral Ink Orb
    sp[0xB0] = encode_tile([
        "..3333..",".312213.","31221113","31111113","31111113",".311113.","..3333..","........",
    ])
    # 0xB1: Boss HP Bar Pip
    sp[0xB1] = encode_tile([
        "........","33333333","32222223","31111113","31111113","33333333","........","........",
    ])

    return b"".join(bg) + b"".join(sp), base_tiles, plane_map, ship_map


# ==============================================================================
# 3. 6 RICH VARIED 16-TILE-WIDE UNDERWATER SCENERY CHUNKS (DYNAMIC STREAMING!)
# ==============================================================================
def build_biome_chunks(plane_map, ship_map):
    """
    Build 6 distinct 16-tile-wide (128px) biome chunks!
    Stored column-major for ultra-fast VBlank vertical streaming:
      tiles: 16 columns x 28 rows (rows 2..29, skipping rows 0..1 wave band!) -> 448 bytes/chunk
      attrs: 4 attribute columns x 8 rows -> 32 bytes/chunk
    """
    chunks_tiles = []
    chunks_attrs = []

    for cid in range(6):
        grid = [[0x00] * 16 for _ in range(30)]
        quad = [[0] * 8 for _ in range(15)]  # 8 x 15 quadrants (each 2x2 tiles)

        def put(x, y, t):
            if 0 <= x < 16 and 0 <= y < 30:
                grid[y][x] = t

        def pal_rect(x0, y0, w, h, p):
            for y in range(y0, y0 + h):
                for x in range(x0, x0 + w):
                    if 0 <= x < 16 and 0 <= y < 30:
                        quad[y >> 1][x >> 1] = p

        def put_tilemap(x0, y0, tmap):
            for dy, row in enumerate(tmap):
                for dx, tid in enumerate(row):
                    if tid != 0:
                        put(x0 + dx, y0 + dy, tid)

        # Shared ocean shimmer & seabed bricks (rows 26..29)
        for x in range(0, 16, 2):
            put(x, 1, 0x12)
        for x in range(16):
            put(x, 26, 0x11 if ((x + cid * 3) % 5 == 0) else 0x02)
            put(x, 27, 0x02)
            put(x, 28, 0x02)
            put(x, 29, 0x02)
        pal_rect(0, 26, 16, 4, 1)

        # Subtle background water sparkles
        put(2 + (cid % 3), 6 + (cid % 4), 0x01)
        put(11, 8 + (cid % 3), 0x01)

        if cid == 0:
            # BIOME 0: Giant Pineapple House + TOWERING 13-TILE-TALL CRACKED SUNKEN LIGHTHOUSE (rows 13..25)!
            put(2, 20, 0x0A); put(3, 20, 0x0B)
            put(2, 21, 0x0A); put(3, 21, 0x0B)
            pal_rect(2, 20, 2, 2, 2)
            put(2, 22, 0x0C); put(3, 22, 0x0D)
            put(2, 23, 0x0C); put(3, 23, 0x0D)
            put(2, 24, 0x0E); put(3, 24, 0x0F)
            put(2, 25, 0x0E); put(3, 25, 0x0F)
            pal_rect(2, 22, 2, 4, 1)
            # Corals left & mid
            put(0, 25, 0x16); put(1, 24, 0x13); put(1, 25, 0x17)
            put(5, 25, 0x15); put(6, 24, 0x13); put(7, 24, 0x14); put(6, 25, 0x16); put(7, 25, 0x17)
            pal_rect(4, 24, 4, 2, 3)
            # TOWERING SUNKEN RED-WHITE STRIPED LIGHTHOUSE (cols 10..11, rows 13..25 = 104px tall!)
            put(10, 13, 0xF1); put(11, 13, 0xF1)   # Roof dome cap
            put(10, 14, 0xF0); put(11, 14, 0xF0)   # Shattered glass lantern room!
            put(10, 15, 0xEE); put(11, 15, 0xEF)   # Rusted iron balcony rail
            for ly in range(16, 26):
                put(10, ly, 0xED if ly in (18, 22) else 0xEB)
                put(11, ly, 0xEC)
            pal_rect(10, 12, 2, 4, 3)              # Golden dome & lantern top
            pal_rect(10, 16, 2, 10, 1)             # Classic red-terracotta striped lighthouse body!
            # Corals & tall kelp clinging to lighthouse base
            put(9, 25, 0x16); put(12, 24, 0x13); put(13, 24, 0x14); put(12, 25, 0x17)
            for s in range(7): put(14, 25 - s, 0x04)
            pal_rect(12, 20, 4, 6, 2)

        elif cid == 1:
            # BIOME 1: MONUMENTAL HALF-BURIED CRASHED AIRPLANE WRECK (12x11 = 96x88 px, rows 16..26!)
            # Breaks right INTO row 26 seabed dirt with coral & kelp overtaking the rusty hull!
            put_tilemap(2, 16, plane_map)
            # Multi-palette weathered patina: silver-steel tail/body, rusty coral-red buried nose & reef, mossy kelp wing!
            pal_rect(2, 16, 12, 10, 0)   # Weathered silver-blue fuselage & soaring tail
            pal_rect(4, 16, 4, 4, 2)     # Mossy seaweed-draped broken upper wing!
            pal_rect(2, 24, 12, 3, 1)    # Half-buried rusty nose & seabed mud mound + coral base!
            pal_rect(10, 20, 4, 4, 3)    # Pink-gold reef coral colony growing on hull!
            # Extra swaying kelp framing left & right edges
            for s in range(6): put(0, 25 - s, 0x04)
            for s in range(5): put(15, 25 - s, 0x04)
            pal_rect(0, 20, 2, 6, 2)
            pal_rect(14, 20, 2, 6, 2)

        elif cid == 2:
            # BIOME 2: TOWERING 11-TILE-TALL GIANT NATURAL CORAL ROCK ARCH + SKY VINE (rows 15..25)!
            # Left rock pillar of giant arch
            put(1, 18, 0xF8); put(2, 17, 0xF8); put(3, 16, 0xF8)
            for y in range(19, 26): put(1, y, 0xFA); put(2, y, 0xFA)
            put(3, 17, 0xFA); put(3, 18, 0xFE)
            # Arch bridge span soaring high at rows 15..17!
            for x in range(4, 9):
                put(x, 15, 0x10 if (x % 2 == 0) else 0xFA)
                put(x, 16, 0xFA)
            put(4, 17, 0xFE); put(8, 17, 0xFF)
            # Right rock pillar of giant arch
            put(9, 16, 0xF9); put(10, 17, 0xF9); put(11, 18, 0xF9)
            put(9, 17, 0xFA); put(9, 18, 0xFF)
            for y in range(19, 26): put(10, y, 0xFA); put(11, y, 0xFA)
            # Crown the soaring arch with blooming branching corals & anemones!
            put(4, 14, 0x13); put(5, 14, 0x14); put(6, 14, 0x15); put(7, 14, 0x17)
            put(4, 25, 0x16); put(5, 24, 0x13); put(6, 24, 0x14); put(7, 25, 0x1A)  # treasure under arch!
            pal_rect(0, 14, 12, 12, 1)
            pal_rect(4, 14, 4, 2, 3)     # Pink-gold corals crowning top of arch!
            pal_rect(4, 24, 4, 2, 3)     # Glowing coral & chest beneath arch!
            # Sky Vine rising from ?-block right
            put(13, 17, 0x02); put(14, 17, 0x03); put(15, 17, 0x02)
            pal_rect(12, 16, 4, 2, 3)
            for vy in range(5, 17): put(14, vy, 0x05)
            pal_rect(14, 4, 2, 12, 2)
            put(13, 25, 0x16); put(14, 24, 0x13); put(15, 24, 0x14); put(15, 25, 0x17)
            pal_rect(12, 24, 4, 2, 1)

        elif cid == 3:
            # BIOME 3: MONUMENTAL HALF-BURIED PIRATE GALLEON SHIPWRECK (13x12 = 104x96 px, rows 15..26!)
            # Towering snapped mast & ragged ghostly sails reaching ~45% of screen height + gaping hull breach!
            put_tilemap(1, 15, ship_map)
            # Multi-palette weathered look: ghostly tattered sails on top, dark timber hull & red corals below!
            pal_rect(2, 15, 10, 6, 0)    # Ghostly pale ragged sails & towering crow's nest!
            pal_rect(2, 19, 4, 4, 2)     # Mossy kelp draped on broken foremast & bowsprit!
            pal_rect(0, 21, 14, 6, 1)    # Massive cracked dark timber hull sunk deep into seabed mud!
            pal_rect(10, 19, 4, 4, 3)    # Glowing golden cabin windows & coral crown on stern castle!
            put(14, 25, 0x1A)            # Spilled golden treasure chest on seabed right!
            put(15, 25, 0x15)
            pal_rect(14, 24, 2, 2, 3)

        elif cid == 4:
            # BIOME 4: TOWERING 12-TILE-TALL SUNKEN ATLANTIS TEMPLE FACADE (rows 14..25 = 96px tall!)
            # Grand cracked triangular Greek pediment roof (rows 14..16)!
            put(4, 14, 0xF2); put(5, 14, 0xF3); put(6, 14, 0xF4)
            put(3, 15, 0xF2); put(4, 15, 0xFA); put(5, 15, 0xF3); put(6, 15, 0xFA); put(7, 15, 0xF4)
            for x in range(2, 9): put(x, 16, 0x03 if x == 5 else 0x02)
            # Thick 2-tile-wide fluted marble columns soaring 9 tiles high (rows 17..25)!
            for y in range(17, 26):
                put(2, y, 0xF5); put(3, y, 0xF6)
                put(7, y, 0xF5); put(8, y, 0xF6)
            # Jagged broken third column right (cols 10..11, rows 20..25)
            put(10, 20, 0xF7); put(11, 21, 0xF7)
            for y in range(21, 26): put(10, y, 0xF5)
            for y in range(22, 26): put(11, y, 0xF6)
            pal_rect(2, 14, 10, 12, 0)   # Towering weathered sunken marble temple!
            # Glowing golden altar treasure & pink corals inside the temple!
            put(4, 25, 0x16); put(5, 25, 0x1A); put(6, 25, 0x17); put(5, 24, 0x15)
            pal_rect(4, 24, 4, 2, 3)
            # Tall kelp creeping up the ruined columns
            for s in range(8): put(1, 25 - s, 0x04)
            for s in range(6): put(13, 25 - s, 0x04)
            pal_rect(0, 18, 2, 8, 2)
            pal_rect(12, 20, 4, 6, 2)
            put(14, 24, 0x13); put(15, 24, 0x14); put(14, 25, 0x16); put(15, 25, 0x17)
            pal_rect(14, 24, 2, 2, 1)

        else:
            # BIOME 5: TOWERING 13-TILE-TALL SMOKING DEEP-SEA VOLCANO + EMERALD WARP PIPE!
            # Billowing underwater steam plumes rising all the way up to row 9!!
            put(4, 9, 0xFD); put(5, 10, 0xFD); put(6, 11, 0xFD)
            put(4, 12, 0xFD); put(5, 13, 0xFD); put(4, 14, 0xFD); put(5, 14, 0xFD)
            pal_rect(4, 8, 4, 8, 0)      # Pale ghostly steam clouds rising!
            # Steep craggy volcanic cone (rows 15..25 = 88px tall, plus steam = 136px total!)
            put(4, 15, 0xFB); put(5, 15, 0xFC)  # Glowing magma crater rim!
            pal_rect(4, 14, 2, 2, 3)
            for i in range(1, 11):
                y = 15 + i
                lx = max(0, 4 - (i // 2))
                rx = min(9, 5 + (i // 2))
                put(lx, y, 0xF8)
                put(rx, y, 0xF9)
                for fx in range(lx + 1, rx):
                    put(fx, y, 0xFA)
            pal_rect(0, 16, 10, 10, 1)   # Deep volcanic rock & coral slopes!
            # Corals clinging to volcano base
            put(1, 25, 0x16); put(8, 24, 0x13); put(9, 24, 0x14); put(9, 25, 0x17)
            # Tall Emerald Warp Pipe + Kelp Forest right
            put(11, 19, 0x06); put(12, 19, 0x07)
            for y in range(20, 26): put(11, y, 0x08); put(12, y, 0x09)
            for s in range(8): put(14, 25 - s, 0x04)
            for s in range(5): put(15, 25 - s, 0x04)
            pal_rect(10, 18, 6, 8, 2)

        # Pack column-major tiles (16 cols x 28 rows [rows 2..29] = 448 bytes)
        col_bytes = bytearray()
        for cx in range(16):
            for cy in range(2, 30):
                col_bytes.append(grid[cy][cx])
        chunks_tiles.append(bytes(col_bytes))

        # Pack attribute table (4 attr cols x 8 rows = 32 bytes, stored column-major!)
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
    """Assemble a full 1024-byte initial Nametable from two 16-tile chunks (left + right)."""
    nt = bytearray(960)
    for x in range(0, 32, 2):
        nt[32 + x] = 0x12  # top waves
    for side, ct in ((0, c0_t), (16, c1_t)):
        for cx in range(16):
            for i in range(28):
                nt[(i + 2) * 32 + side + cx] = ct[cx * 28 + i]
    attr = bytearray(64)
    for side, ca in ((0, c0_a), (4, c1_a)):
        for ax in range(4):
            for ay in range(8):
                attr[ay * 8 + side + ax] = ca[ax * 8 + ay]
    return bytes(nt + attr)


# ==============================================================================
# 4. 3 CONTRASTING 128-STEP OSTs (D DORIAN / A MIXOLYDIAN REGGAE / E MINOR JAZZ)
# ==============================================================================
def midi_to_nes_timer(midi_note):
    if midi_note <= 0: return 0
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (16.0 * freq) - 1.0))))


def midi_to_tri_timer(midi_note):
    if midi_note <= 0: return 0
    freq = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
    return max(1, min(2047, int(round(1789773.0 / (32.0 * freq) - 1.0))))


SUB_TRACKS = [
    {
        # Track 0: Deep-Sea Mystery (D Dorian · 94 BPM, 25% hollow pulse)
        "inc": 3422, "duty": 0x70,
        "mel": [
            74,0,0,77, 81,0,79,0, 76,0,0,72, 74,0,0,0,
            74,0,77,0, 81,0,83,0, 81,0,79,0, 76,0,0,0,
            77,0,0,81, 86,0,84,0, 81,0,79,0, 77,0,76,0,
            74,0,72,0, 69,0,72,0, 74,0,0,0,  0,0,69,0,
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
        # Track 1: Tropical Island Reggae (A Mixolydian · 90 BPM, 12.5% plucky steel-pan)
        "inc": 3277, "duty": 0x30,
        "mel": [
            0,81,0,85, 88,0,85,0, 0,83,0,81, 79,0,0,0,
            0,78,0,81, 85,0,81,0, 0,79,0,76, 81,0,0,0,
            0,81,0,85, 88,0,90,0, 88,0,85,0, 83,0,81,0,
            0,79,0,83, 81,0,76,0, 81,0,0,0,  0,0,76,0,
            0,86,0,88, 86,0,81,0, 0,85,0,83, 81,0,0,0,
            0,79,0,83, 86,0,83,0, 0,81,0,79, 76,0,0,0,
            0,81,0,85, 88,0,85,0, 0,86,0,83, 81,0,79,0,
            0,81,0,85, 83,0,79,0, 81,0,0,0,  81,0,0,0,
        ],
        "harm": [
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
        # Track 2: Midnight Deep-Sea Lo-Fi Jazz (E Minor · 86 BPM, 50% warm flute)
        "inc": 3131, "duty": 0xB0,
        "mel": [
            76,0,0,79, 83,0,0,81, 79,0,78,0, 74,0,0,0,
            72,0,0,76, 79,0,78,0, 76,0,74,0, 71,0,0,0,
            76,0,79,0, 83,0,86,0, 84,0,83,0, 81,0,79,0,
            78,0,0,81, 79,0,74,0, 76,0,0,0,  0,0,71,0,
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
# 5. 6502 ENGINE: DYNAMIC SCENERY STREAMING + 15 FISH + HOMING + 3000-PT BOSS!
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
    ZP_STATE    = 0x06   # 0=TITLE, 1=PLAYING, 2=GAME OVER
    ZP_RNG      = 0x07

    ZP_SUB_X    = 0x08
    ZP_SUB_Y    = 0x09
    ZP_HEARTS   = 0x0A   # starts 3, max 5
    ZP_INV      = 0x0B

    ZP_TORP_ACT = 0x0C
    ZP_TORP_X   = 0x0D
    ZP_TORP_Y   = 0x0E

    ZP_SC0      = 0x10   # thousands
    ZP_SC1      = 0x11   # hundreds
    ZP_SC2      = 0x12   # tens
    ZP_SC3      = 0x13   # ones
    ZP_HUND_ACC = 0x14   # hundreds since last boss -> triggers GIANT BOSS at 30 (= 3,000 pts!)

    # 3 Active Sea Creatures
    ZP_CRE_TYPE = 0x18   # 3 bytes
    ZP_CRE_XHI  = 0x1B   # 3 bytes
    ZP_CRE_XLO  = 0x1E   # 3 bytes
    ZP_CRE_BY   = 0x21   # 3 bytes
    ZP_CRE_Y    = 0x24   # 3 bytes
    ZP_CRE_PH   = 0x27   # 3 bytes
    ZP_CRE_HP   = 0x2A   # 3 bytes

    # 2 Spinning Coins & 1-Up Apple
    ZP_COIN_X   = 0x30   # 2 bytes
    ZP_COIN_Y   = 0x32   # 2 bytes
    ZP_APP_ACT  = 0x34
    ZP_APP_X    = 0x35
    ZP_APP_BY   = 0x36
    ZP_APP_Y    = 0x37
    ZP_APP_CD   = 0x38

    # 3 Ambient Bubbles
    ZP_BUB_X    = 0x3C   # 3 bytes
    ZP_BUB_Y    = 0x3F   # 3 bytes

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
    ZP_CRE_IDX  = 0x58

    # Dynamic Off-Screen Scenery Streaming (Corals / Plane Wreck / Shipwreck / Ruins!)
    ZP_WORLD_COL = 0x60  # monotonic tile-column counter (low byte)
    ZP_LAST_SCOL = 0x61  # last streamed (SCROLL_X >> 3)
    ZP_STREAM_GO = 0x62  # 1 = NMI should flush col_buf + optional attr_buf to VRAM!
    ZP_STR_NT_HI = 0x63  # $20 or $24
    ZP_STR_COL   = 0x64  # 0..31 within target nametable
    ZP_STR_A_GO  = 0x65  # 1 = also flush 8 attr bytes!
    ZP_STR_ACOL  = 0x66  # 0..7 attr col within target nametable
    ZP_CUR_BIOME = 0x67  # 0..5 biome chunk index
    ZP_BIOME_COL = 0x68  # 0..15 column within current biome chunk

    # 3,000-Point GIANT KRAKEN KING BOSS!
    ZP_BOSS_ACT  = 0x70  # 0=normal ocean, 1=BOSS FIGHT!
    ZP_BOSS_X    = 0x71
    ZP_BOSS_Y    = 0x72
    ZP_BOSS_HP   = 0x73  # 16 hits -> 8 HUD bars!
    ZP_BOSS_FLSH = 0x74  # hit flash frames
    ZP_BOSS_PH   = 0x75  # animation/lunge phase
    ZP_BOSS_FIRE = 0x76  # ink-orb fire cooldown

    # 3 Boss Ink-Orb Projectiles
    ZP_ORB_ACT   = 0x78  # 3 bytes
    ZP_ORB_X     = 0x7B  # 3 bytes
    ZP_ORB_Y     = 0x7E  # 3 bytes
    ZP_ORB_DY    = 0x81  # 3 bytes (signed -1, 0, +1)

    # RAM staging buffers in $0300 page for NMI VBlank streaming!
    RAM_COL_BUF  = 0x0300  # 28 bytes (rows 2..29)
    RAM_ATTR_BUF = 0x0320  # 8 bytes (attr rows 0..7)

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
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vb1")

    a.emit("LDA", "imm", 0x00); a.emit("TAX")
    a.label("clr_ram")
    a.emit("STA", "zpx", 0x00)
    a.emit("STA", "abx", 0x0200)
    a.emit("STA", "abx", 0x0300)
    a.emit("INX"); a.emit("BNE", "rel", "clr_ram")

    a.label("vb2")
    a.emit("BIT", "abs", 0x2002); a.emit("BPL", "rel", "vb2")

    # Upload Palette
    a.emit("LDA", "imm", 0x3F); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("pal_lp")
    a.emit("LDA", "abx", "pal_data"); a.emit("STA", "abs", 0x2007)
    a.emit("INX"); a.emit("CPX", "imm", 32); a.emit("BNE", "rel", "pal_lp")

    # Initial 2 Nametables: NT0 = Biome 0 (Pineapple+Corals) + Biome 1 (Giant Airplane Wreck!)
    #                       NT1 = Biome 2 (Coral Garden+Vine) + Biome 3 (Giant Shipwreck!)
    a.emit("LDA", "imm", "<nt0_init"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt0_init"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")

    a.emit("LDA", "imm", "<nt1_init"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", ">nt1_init"); a.emit("STA", "zp", ZP_PTR_HI)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2006)
    a.emit("JSR", "abs", "copy_1k")

    # Next biome to stream off-screen starts at 3 so the first 16-tile boundary increments cleanly to Biome 4!
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_BIOME_COL)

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
    a.label("rng_ok")
    a.emit("STA", "zp", ZP_RNG)
    a.emit("RTS")

    # -------------------- DYNAMIC OFF-SCREEN SCENERY STREAMING! --------------------
    # Whenever (SCROLL_X >> 3) changes, prepare 1 vertical column (28 tiles) from the current
    # 16-tile biome chunk (Corals, Giant Airplane Wreck, Giant Shipwreck, Ruins, Kelp!)
    # into $0300 so NMI flushes it invisibly off the right edge of the screen!
    a.label("check_scenery_stream")
    a.emit("LDA", "zp", ZP_SCROLL_X)
    a.emit("LSR"); a.emit("LSR"); a.emit("LSR")
    a.emit("CMP", "zp", ZP_LAST_SCOL)
    a.emit("BNE", "rel", "css_do")
    a.emit("RTS")

    a.label("css_do")
    a.emit("STA", "zp", ZP_LAST_SCOL)
    # Target column in 64-col ring = (NT_BIT*32 + SCOL + 33) & 63
    # Actually simplest exact formula: target is in the OPPOSITE nametable at col = SCOL!
    # Wait: SCOL is at left edge of current NT (just scrolled off screen!), so opposite NT at col (SCOL + 1)
    # Wait: if NT_BIT=0 and SCROLL_X=8 (SCOL=1): visible cols are NT0[1..31] + NT1[0].
    # The column that JUST scrolled off-screen left is NT0[0] (col = SCOL - 1)!
    # Even simpler: column `(SCOL + 33) mod 64` = opposite NT col `(SCOL + 1) & 31` if SCOL < 31!
    # Wait: at SCOL=0 (NT0), visible is NT0[0..31]. Off-screen right is NT1[0..31].
    # Wait: we preloaded NT0 = Biome 0+1, NT1 = Biome 2+3!
    # So we want to overwrite columns that ALREADY scrolled off-screen left — i.e., `target_col64 = (NT_BIT*32 + SCOL + 62) & 63` (2 tiles behind the left edge, which will next appear 30 tiles later on the right!!)!
    # Check! At NT0, SCOL=2: target = (0 + 2 + 62) & 63 = 0 (NT0 col 0, 100% off-screen!).
    # Wait: NT0 col 0..31 will scroll into view after NT1 finishes, so overwriting NT0[0..15] with Biome 4
    # and NT0[16..31] with Biome 5 gives a 100% seamless infinite sequence:
    # Biome 0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 0 -> 1 -> 2 -> 3 -> ... FOREVER!
    a.emit("LDA", "zp", ZP_NT_BIT)
    a.emit("AND", "imm", 0x01)
    a.emit("BEQ", "rel", "css_nt0")
    a.emit("LDA", "imm", 32)
    a.emit("JMP", "abs", "css_addc")
    a.label("css_nt0")
    a.emit("LDA", "imm", 0)
    a.label("css_addc")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_LAST_SCOL)
    a.emit("CLC"); a.emit("ADC", "imm", 63)  # Exact column that JUST scrolled off the left edge (100% invisible!)
    a.emit("AND", "imm", 0x3F)               # 0..63
    a.emit("STA", "zp", ZP_TMP0)

    # Split 0..63 into ZP_STR_NT_HI ($20 or $24) and ZP_STR_COL (0..31)
    a.emit("CMP", "imm", 32)
    a.emit("BCC", "rel", "css_t0")
    a.emit("SEC"); a.emit("SBC", "imm", 32)
    a.emit("STA", "zp", ZP_STR_COL)
    a.emit("LDA", "imm", 0x24); a.emit("STA", "zp", ZP_STR_NT_HI)
    a.emit("JMP", "abs", "css_aligned")
    a.label("css_t0")
    a.emit("STA", "zp", ZP_STR_COL)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_STR_NT_HI)

    # Align ZP_BIOME_COL cleanly to ZP_STR_COL & 0x0F so every biome chunk starts on an exact 16-tile boundary!
    a.label("css_aligned")
    a.emit("LDA", "zp", ZP_STR_COL)
    a.emit("AND", "imm", 0x0F)
    a.emit("STA", "zp", ZP_BIOME_COL)
    a.emit("BNE", "rel", "css_keep_b")
    # New 16-tile boundary! Advance biome chunk 0->1->2->3->4->5->0!
    a.emit("INC", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "zp", ZP_CUR_BIOME)
    a.emit("CMP", "imm", 6)
    a.emit("BCC", "rel", "css_keep_b")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_CUR_BIOME)
    a.label("css_keep_b")

    # Compute pointer = biome_tiles[ZP_CUR_BIOME] + ZP_BIOME_COL * 28
    a.emit("LDX", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "abx", "bchunk_t_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "abx", "bchunk_t_hi"); a.emit("STA", "zp", ZP_PTR_HI)
    # Add col * 28 using precomputed 16-entry lo/hi table!
    a.emit("LDX", "zp", ZP_BIOME_COL)
    a.emit("CLC")
    a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "abx", "mul28_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_PTR_HI); a.emit("ADC", "abx", "mul28_hi"); a.emit("STA", "zp", ZP_PTR_HI)

    # Copy 28 tile bytes into RAM_COL_BUF ($0300..$031B)
    a.emit("LDY", "imm", 27)
    a.label("css_cp_t")
    a.emit("LDA", "iny", ZP_PTR_LO)
    a.emit("STA", "aby", RAM_COL_BUF)
    a.emit("DEY")
    a.emit("BPL", "rel", "css_cp_t")

    # If (ZP_BIOME_COL & 3) == 3, ALL 4 cols of this 32px attr strip are off-screen -> flush 8 attr bytes with ZERO pop!
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STR_A_GO)
    a.emit("LDA", "zp", ZP_BIOME_COL)
    a.emit("AND", "imm", 0x03)
    a.emit("CMP", "imm", 0x03)
    a.emit("BNE", "rel", "css_arm")

    a.emit("LDA", "zp", ZP_STR_COL)
    a.emit("LSR"); a.emit("LSR")  # 0..7 attr col
    a.emit("STA", "zp", ZP_STR_ACOL)

    a.emit("LDX", "zp", ZP_CUR_BIOME)
    a.emit("LDA", "abx", "bchunk_a_lo"); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "abx", "bchunk_a_hi"); a.emit("STA", "zp", ZP_PTR_HI)
    # offset = (ZP_BIOME_COL >> 2) * 8 = (ZP_BIOME_COL & 0x0C) << 1
    a.emit("LDA", "zp", ZP_BIOME_COL)
    a.emit("AND", "imm", 0x0C)
    a.emit("ASL")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_PTR_LO); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_PTR_HI); a.emit("ADC", "imm", 0); a.emit("STA", "zp", ZP_PTR_HI)

    a.emit("LDY", "imm", 7)
    a.label("css_cp_a")
    a.emit("LDA", "iny", ZP_PTR_LO)
    a.emit("STA", "aby", RAM_ATTR_BUF)
    a.emit("DEY")
    a.emit("BPL", "rel", "css_cp_a")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STR_A_GO)

    a.label("css_arm")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STREAM_GO)
    a.emit("RTS")

    # -------------------- NMI (OAM DMA + FAST COLUMN STREAM + SCROLL) --------------------
    a.label("nmi")
    a.emit("PHA")
    a.emit("TXA"); a.emit("PHA")
    a.emit("TYA"); a.emit("PHA")

    # 1. OAM DMA
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2003)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "abs", 0x4014)

    # 2. If new off-screen scenery column staged, flush 28 vertical tiles using +32 mode!
    a.emit("LDA", "zp", ZP_STREAM_GO)
    a.emit("BEQ", "rel", "nmi_scroll")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STREAM_GO)

    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "imm", 0x8C)  # NMI ON + VRAM +32 vertical increment!
    a.emit("STA", "abs", 0x2000)
    # Address = (ZP_STR_NT_HI << 8) + 64 (row 2!) + ZP_STR_COL
    a.emit("LDA", "zp", ZP_STR_NT_HI); a.emit("STA", "abs", 0x2006)
    a.emit("CLC"); a.emit("LDA", "imm", 64); a.emit("ADC", "zp", ZP_STR_COL)
    a.emit("STA", "abs", 0x2006)
    a.emit("LDX", "imm", 0)
    a.label("nmi_col_lp")
    a.emit("LDA", "abx", RAM_COL_BUF)
    a.emit("STA", "abs", 0x2007)
    a.emit("INX")
    a.emit("CPX", "imm", 28)
    a.emit("BNE", "rel", "nmi_col_lp")

    # Flush 8 attribute bytes if armed (addresses $23C0+acol+row*8 or $27C0+acol+row*8)
    a.emit("LDA", "zp", ZP_STR_A_GO)
    a.emit("BEQ", "rel", "nmi_scroll")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_STR_A_GO)
    a.emit("LDA", "imm", 0x88); a.emit("STA", "abs", 0x2000)  # back to +1 increment
    a.emit("CLC"); a.emit("LDA", "zp", ZP_STR_NT_HI); a.emit("ADC", "imm", 0x03)
    a.emit("STA", "zp", ZP_TMP0)  # $23 or $27
    a.emit("CLC"); a.emit("LDA", "imm", 0xC0); a.emit("ADC", "zp", ZP_STR_ACOL)
    a.emit("STA", "zp", ZP_TMP1)  # low byte starting at $C0+acol
    a.emit("LDX", "imm", 0)
    a.label("nmi_attr_lp")
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "zp", ZP_TMP1); a.emit("STA", "abs", 0x2006)
    a.emit("LDA", "abx", RAM_ATTR_BUF); a.emit("STA", "abs", 0x2007)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP1); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP1)
    a.emit("INX"); a.emit("CPX", "imm", 8)
    a.emit("BNE", "rel", "nmi_attr_lp")

    # 3. Restore fine scroll & nametable select
    a.label("nmi_scroll")
    a.emit("BIT", "abs", 0x2002)
    a.emit("LDA", "zp", ZP_SCROLL_X); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "abs", 0x2005)
    a.emit("LDA", "zp", ZP_NT_BIT); a.emit("AND", "imm", 0x01); a.emit("ORA", "imm", 0x88)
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
    a.emit("LDA", "abs", 0x4016); a.emit("LSR"); a.emit("ROL", "zp", ZP_PAD)
    a.emit("DEX"); a.emit("BNE", "rel", "rp_lp")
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
    a.emit("STA", "zp", ZP_HUND_ACC)
    a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("STA", "zp", ZP_BOSS_ACT)
    a.emit("STA", "zp", ZP_ORB_ACT + 0)
    a.emit("STA", "zp", ZP_ORB_ACT + 1)
    a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("LDA", "imm", 120); a.emit("STA", "zp", ZP_APP_CD)

    a.emit("LDX", "imm", 0); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 170); a.emit("STA", "zp", ZP_CRE_XHI + 0)
    a.emit("LDX", "imm", 1); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 220); a.emit("STA", "zp", ZP_CRE_XHI + 1)
    a.emit("LDX", "imm", 2); a.emit("JSR", "abs", "spawn_creature")
    a.emit("LDA", "imm", 252); a.emit("STA", "zp", ZP_CRE_XHI + 2)

    a.emit("LDA", "imm", 140); a.emit("STA", "zp", ZP_COIN_X + 0)
    a.emit("LDA", "imm", 68);  a.emit("STA", "zp", ZP_COIN_Y + 0)
    a.emit("LDA", "imm", 230); a.emit("STA", "zp", ZP_COIN_X + 1)
    a.emit("LDA", "imm", 136); a.emit("STA", "zp", ZP_COIN_Y + 1)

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
    a.emit("AND", "imm", 0x0F)
    a.emit("CMP", "imm", 15)
    a.emit("BCC", "rel", "sc_t_ok")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x07)
    a.label("sc_t_ok")
    a.emit("STA", "zpx", ZP_CRE_TYPE)
    a.emit("TAY")

    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_CRE_XHI)
    a.emit("LDA", "imm", 0);   a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "aby", "cre_hp"); a.emit("STA", "zpx", ZP_CRE_HP)
    a.emit("JSR", "abs", "next_rng"); a.emit("STA", "zpx", ZP_CRE_PH)

    a.emit("CPY", "imm", 10); a.emit("BNE", "rel", "sc_not_crab")
    a.emit("LDA", "imm", 174); a.emit("JMP", "abs", "sc_set_y")
    a.label("sc_not_crab")
    a.emit("JSR", "abs", "next_rng")
    a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 48)
    a.label("sc_set_y")
    a.emit("STA", "zpx", ZP_CRE_BY); a.emit("STA", "zpx", ZP_CRE_Y)
    a.emit("RTS")

    # -------------------- SPAWN GIANT KRAKEN KING BOSS (AT 3,000 PTS!) --------------------
    a.label("spawn_boss")
    a.emit("LDA", "imm", 1);   a.emit("STA", "zp", ZP_BOSS_ACT)
    a.emit("LDA", "imm", 244); a.emit("STA", "zp", ZP_BOSS_X)
    a.emit("LDA", "imm", 88);  a.emit("STA", "zp", ZP_BOSS_Y)
    a.emit("LDA", "imm", 16);  a.emit("STA", "zp", ZP_BOSS_HP)  # 16 hits = 8 crisp HP pips!
    a.emit("LDA", "imm", 0);   a.emit("STA", "zp", ZP_BOSS_FLSH)
    a.emit("STA", "zp", ZP_BOSS_PH)
    a.emit("LDA", "imm", 70);  a.emit("STA", "zp", ZP_BOSS_FIRE)
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_ORB_ACT + 0)
    a.emit("STA", "zp", ZP_ORB_ACT + 1)
    a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("JSR", "abs", "sfx_boss_roar")
    a.emit("RTS")

    # -------------------- ADD SCORE (A = TENS TO ADD) + 3,000-PT BOSS TRIGGER! --------------------
    a.label("add_score_tens")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_SC2)
    a.label("as2_lp")
    a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as2_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC1)
    a.emit("INC", "zp", ZP_HUND_ACC)
    a.emit("JMP", "abs", "as2_lp")
    a.label("as2_ok")
    a.emit("STA", "zp", ZP_SC2)
    a.emit("LDA", "zp", ZP_SC1)
    a.label("as1_lp")
    a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as1_ok")
    a.emit("SEC"); a.emit("SBC", "imm", 10)
    a.emit("INC", "zp", ZP_SC0)
    a.emit("JMP", "abs", "as1_lp")
    a.label("as1_ok")
    a.emit("STA", "zp", ZP_SC1)
    a.emit("LDA", "zp", ZP_SC0)
    a.emit("CMP", "imm", 10); a.emit("BCC", "rel", "as_chk_boss")
    a.emit("LDA", "imm", 9); a.emit("STA", "zp", ZP_SC0)

    # Check if we earned 3,000 pts (30 hundreds) -> SPAWN GIANT KRAKEN KING BOSS!
    a.label("as_chk_boss")
    a.emit("LDA", "zp", ZP_BOSS_ACT)
    a.emit("BNE", "rel", "as_ret")
    a.emit("LDA", "zp", ZP_HUND_ACC)
    a.emit("CMP", "imm", 30)  # 30 x 100 = 3,000 points!
    a.emit("BCC", "rel", "as_ret")
    a.emit("SEC"); a.emit("SBC", "imm", 30); a.emit("STA", "zp", ZP_HUND_ACC)
    a.emit("JSR", "abs", "spawn_boss")
    a.label("as_ret")
    a.emit("RTS")

    # -------------------- UPDATE GAME --------------------
    a.label("update_game")
    # SELECT cycles between the 3 contrasting songs anytime!
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x20); a.emit("BEQ", "rel", "no_song_sw")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "no_song_sw")
    a.emit("INC", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_TRK); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "sw_ok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("sw_ok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_STEP)
    a.label("no_song_sw")

    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "ug_play")

    # Title / Game Over
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ug_chk_start")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "ug_chk_start")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("ug_chk_start")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0xD0); a.emit("BEQ", "rel", "ug_tret")
    a.emit("LDA", "zp", ZP_PAD_PREV); a.emit("AND", "imm", 0xD0); a.emit("BNE", "rel", "ug_tret")
    a.emit("JSR", "abs", "init_world")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_STATE)
    a.label("ug_tret")
    a.emit("RTS")

    # ---- ACTIVE GAMEPLAY ----
    a.label("ug_play")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "sc1_ok")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc1_ok")
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40); a.emit("BEQ", "rel", "sc2_ok")
    a.emit("INC", "zp", ZP_SCROLL_X); a.emit("BNE", "rel", "sc2_ok")
    a.emit("INC", "zp", ZP_NT_BIT)
    a.label("sc2_ok")

    a.emit("LDA", "zp", ZP_INV); a.emit("BEQ", "rel", "inv_0"); a.emit("DEC", "zp", ZP_INV)
    a.label("inv_0")

    # Submarine 4-way movement
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_PAD); a.emit("AND", "imm", 0x40); a.emit("BEQ", "rel", "mv_u")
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

    # Bubble Torpedo (A = Fire!)
    a.label("chk_fire")
    a.emit("LDA", "zp", ZP_TORP_ACT); a.emit("BNE", "rel", "upd_torp")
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
    a.label("tp_keep"); a.emit("STA", "zp", ZP_TORP_X)
    a.label("torp_done")

    # ---- BRANCH: BOSS FIGHT vs NORMAL 15-CREATURE OCEAN! ----
    a.emit("LDA", "zp", ZP_BOSS_ACT)
    a.emit("BEQ", "rel", "do_creatures")
    a.emit("JSR", "abs", "update_boss")
    a.emit("JMP", "abs", "upd_coins")

    # ---- UPDATE 3 ACTIVE SEA CREATURES (15 SPECIES, INCL. SLOW & FAST HOMING!) ----
    a.label("do_creatures")
    a.emit("LDX", "imm", 0)
    a.label("cre_loop")
    a.emit("STX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("INC", "zpx", ZP_CRE_PH)

    a.emit("LDA", "aby", "cre_spd_lo"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "aby", "cre_spd_hi"); a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "aby", "cre_pat")
    a.emit("CMP", "imm", 2); a.emit("BNE", "rel", "cre_mvx")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("AND", "imm", 0x20); a.emit("BEQ", "rel", "cre_jet_f")
    a.emit("LDA", "imm", 0x48); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "zp", ZP_TMP1)
    a.emit("JMP", "abs", "cre_mvx")
    a.label("cre_jet_f")
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_TMP1)

    a.label("cre_mvx")
    a.emit("SEC")
    a.emit("LDA", "zpx", ZP_CRE_XLO); a.emit("SBC", "zp", ZP_TMP0); a.emit("STA", "zpx", ZP_CRE_XLO)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("SBC", "zp", ZP_TMP1)
    a.emit("BCS", "rel", "cre_x_ok")
    a.emit("JSR", "abs", "spawn_creature")
    a.emit("JMP", "abs", "cre_next")
    a.label("cre_x_ok")
    a.emit("STA", "zpx", ZP_CRE_XHI)

    a.emit("LDA", "aby", "cre_pat")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "pat_homing")
    a.emit("CMP", "imm", 7); a.emit("BEQ", "rel", "pat_glide")

    a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "zpx", ZP_CRE_PH)
    a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 6); a.emit("BNE", "rel", "sin_nf")
    a.emit("ASL"); a.emit("JMP", "abs", "sin_idx")
    a.label("sin_nf")
    a.emit("CPY", "imm", 0); a.emit("BNE", "rel", "sin_m")
    a.emit("LSR")
    a.label("sin_m"); a.emit("LSR")
    a.label("sin_idx")
    a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("LDY", "zp", ZP_TMP2)
    a.emit("CPY", "imm", 4); a.emit("BEQ", "rel", "sin_ap")
    a.emit("CPY", "imm", 5); a.emit("BEQ", "rel", "sin_ap")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CPY", "imm", 1); a.emit("BEQ", "rel", "sin_ap")
    a.emit("CPY", "imm", 2); a.emit("BEQ", "rel", "sin_ap")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.label("sin_ap")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY)
    a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "sy_lo"); a.emit("LDA", "imm", 32)
    a.label("sy_lo")
    a.emit("CMP", "imm", 178); a.emit("BCC", "rel", "sy_st"); a.emit("LDA", "imm", 178)
    a.label("sy_st")
    a.emit("STA", "zpx", ZP_CRE_Y)
    a.emit("JMP", "abs", "cre_cols")

    # Pattern 3: HOMING TRACKER! (Slow curious homing for Jellyfish/Octopus/Pufferfish + fast for Shark!)
    # Tracks toward Submarine Y every 2 frames so slow creatures visibly follow you around!
    a.label("pat_homing")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_Y)
    a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BEQ", "rel", "cre_cols")
    a.emit("BCC", "rel", "hom_dn")
    a.emit("DEC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")
    a.label("hom_dn")
    a.emit("INC", "zpx", ZP_CRE_Y); a.emit("JMP", "abs", "cre_cols")

    a.label("pat_glide")
    a.emit("LDA", "zpx", ZP_CRE_PH); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "zpx", ZP_CRE_BY); a.emit("STA", "zpx", ZP_CRE_Y)

    # Collisions
    a.label("cre_cols")
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_hitw"); a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "aby", "cre_hith"); a.emit("STA", "zp", ZP_TMP4)

    a.emit("LDA", "zp", ZP_TORP_ACT); a.emit("BEQ", "rel", "chk_sub_hit")
    a.emit("LDA", "zp", ZP_TORP_X); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI)
    a.emit("CMP", "zp", ZP_TMP3); a.emit("BCS", "rel", "chk_sub_hit")
    a.emit("LDA", "zp", ZP_TORP_Y); a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y)
    a.emit("CMP", "zp", ZP_TMP4); a.emit("BCS", "rel", "chk_sub_hit")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("DEC", "zpx", ZP_CRE_HP); a.emit("BNE", "rel", "cre_honly")
    a.emit("LDA", "aby", "cre_pts"); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("LDX", "zp", ZP_CRE_IDX); a.emit("JSR", "abs", "spawn_creature")
    a.emit("JMP", "abs", "cre_next")
    a.label("cre_honly")
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("LDX", "zp", ZP_CRE_IDX); a.emit("JMP", "abs", "cre_next")

    a.label("chk_sub_hit")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "cre_next")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_XHI); a.emit("CMP", "zp", ZP_TMP3); a.emit("BCS", "rel", "cre_next")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_CRE_Y); a.emit("CMP", "zp", ZP_TMP4); a.emit("BCS", "rel", "cre_next")
    a.emit("JSR", "abs", "hurt_player")
    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 2); a.emit("BNE", "rel", "cre_next")
    a.emit("RTS")

    a.label("cre_next")
    a.emit("LDX", "zp", ZP_CRE_IDX); a.emit("INX"); a.emit("CPX", "imm", 3)
    a.emit("BCS", "rel", "upd_coins")
    a.emit("JMP", "abs", "cre_loop")

    # ---- UPDATE 2 COINS ----
    a.label("upd_coins")
    a.emit("LDX", "imm", 0)
    a.label("cn_lp")
    a.emit("DEC", "zpx", ZP_COIN_X); a.emit("BNE", "rel", "cn_chk")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.label("cn_chk")
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "cn_nxt")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_COIN_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "cn_nxt")
    a.emit("LDA", "imm", 1); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_coin")
    a.emit("LDA", "imm", 248); a.emit("STA", "zpx", ZP_COIN_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 44)
    a.emit("STA", "zpx", ZP_COIN_Y)
    a.label("cn_nxt")
    a.emit("INX"); a.emit("CPX", "imm", 2); a.emit("BNE", "rel", "cn_lp")

    # ---- UPDATE 1-UP HEALING APPLE ----
    a.label("upd_apple")
    a.emit("LDA", "zp", ZP_APP_ACT); a.emit("BNE", "rel", "app_move")
    a.emit("DEC", "zp", ZP_APP_CD); a.emit("BEQ", "rel", "app_roll")
    a.emit("JMP", "abs", "upd_bubs")
    a.label("app_roll")
    a.emit("LDA", "imm", 210); a.emit("STA", "zp", ZP_APP_CD)
    a.emit("JSR", "abs", "next_rng")
    a.emit("LDY", "zp", ZP_HEARTS); a.emit("CPY", "imm", 3); a.emit("BCS", "rel", "app_np")
    a.emit("CMP", "imm", 145); a.emit("BCC", "rel", "app_spawn"); a.emit("JMP", "abs", "upd_bubs")
    a.label("app_np")
    a.emit("CMP", "imm", 90); a.emit("BCC", "rel", "app_spawn"); a.emit("JMP", "abs", "upd_bubs")
    a.label("app_spawn")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "imm", 248); a.emit("STA", "zp", ZP_APP_X)
    a.emit("JSR", "abs", "next_rng"); a.emit("AND", "imm", 0x5F); a.emit("CLC"); a.emit("ADC", "imm", 48)
    a.emit("STA", "zp", ZP_APP_BY); a.emit("STA", "zp", ZP_APP_Y)
    a.emit("JMP", "abs", "upd_bubs")

    a.label("app_move")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BEQ", "rel", "app_bob")
    a.emit("DEC", "zp", ZP_APP_X); a.emit("BNE", "rel", "app_bob")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT); a.emit("JMP", "abs", "upd_bubs")
    a.label("app_bob")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("CMP", "imm", 0x80); a.emit("ROR"); a.emit("CMP", "imm", 0x80); a.emit("ROR")
    a.emit("CLC"); a.emit("ADC", "zp", ZP_APP_BY); a.emit("STA", "zp", ZP_APP_Y)

    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_X); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "upd_bubs")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_APP_Y); a.emit("CMP", "imm", 24); a.emit("BCS", "rel", "upd_bubs")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_APP_ACT)
    a.emit("LDA", "zp", ZP_HEARTS); a.emit("CMP", "imm", 5); a.emit("BCS", "rel", "app_mhp")
    a.emit("INC", "zp", ZP_HEARTS)
    a.label("app_mhp")
    a.emit("LDA", "imm", 5); a.emit("JSR", "abs", "add_score_tens")
    a.emit("JSR", "abs", "sfx_apple")

    # ---- UPDATE 3 BUBBLES ----
    a.label("upd_bubs")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "ub_ret")
    a.emit("LDX", "imm", 2)
    a.label("ub_lp")
    a.emit("DEC", "zpx", ZP_BUB_Y)
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("CMP", "imm", 26); a.emit("BCS", "rel", "ub_nxt")
    a.emit("LDA", "imm", 196); a.emit("STA", "zpx", ZP_BUB_Y)
    a.label("ub_nxt")
    a.emit("DEX"); a.emit("BPL", "rel", "ub_lp")
    a.label("ub_ret")
    a.emit("RTS")

    # -------------------- HURT PLAYER HELPER --------------------
    a.label("hurt_player")
    a.emit("LDA", "imm", 75); a.emit("STA", "zp", ZP_INV)
    a.emit("JSR", "abs", "sfx_hurt")
    a.emit("DEC", "zp", ZP_HEARTS)
    a.emit("BNE", "rel", "hp_alive")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_STATE)
    a.label("hp_alive")
    a.emit("RTS")

    # ==================== 3,000-POINT GIANT KRAKEN KING BOSS AI! ====================
    a.label("update_boss")
    a.emit("INC", "zp", ZP_BOSS_PH)
    a.emit("LDA", "zp", ZP_BOSS_FLSH); a.emit("BEQ", "rel", "bf0"); a.emit("DEC", "zp", ZP_BOSS_FLSH)
    a.label("bf0")

    # 1. Entrance glide from X=244 -> X=184, then subtle rhythmic lunging in X=168..196!
    a.emit("LDA", "zp", ZP_BOSS_X)
    a.emit("CMP", "imm", 192)
    a.emit("BCC", "rel", "boss_in_arena")
    a.emit("DEC", "zp", ZP_BOSS_X)
    a.emit("JMP", "abs", "boss_y_track")

    a.label("boss_in_arena")
    a.emit("LDA", "zp", ZP_BOSS_PH); a.emit("LSR"); a.emit("LSR"); a.emit("AND", "imm", 0x1F); a.emit("TAY")
    a.emit("LDA", "aby", "sin32_tbl")
    a.emit("CMP", "imm", 0x80); a.emit("ROR")  # -12..+12
    a.emit("CLC"); a.emit("ADC", "imm", 180)
    a.emit("STA", "zp", ZP_BOSS_X)

    # 2. Slow ominous vertical tracking toward Submarine!
    a.label("boss_y_track")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x01); a.emit("BNE", "rel", "boss_fire")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CLC"); a.emit("ADC", "imm", 8)
    a.emit("CMP", "zp", ZP_SUB_Y); a.emit("BEQ", "rel", "boss_fire")
    a.emit("BCC", "rel", "by_dn")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 32); a.emit("BCC", "rel", "boss_fire")
    a.emit("DEC", "zp", ZP_BOSS_Y); a.emit("JMP", "abs", "boss_fire")
    a.label("by_dn")
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 162); a.emit("BCS", "rel", "boss_fire")
    a.emit("INC", "zp", ZP_BOSS_Y)

    # 3. Fire aimed Ink-Orbs every 55 frames (faster when HP <= 8!)
    a.label("boss_fire")
    a.emit("DEC", "zp", ZP_BOSS_FIRE)
    a.emit("BNE", "rel", "boss_orbs")
    a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("CMP", "imm", 9); a.emit("BCC", "rel", "bf_enraged")
    a.emit("LDA", "imm", 58); a.emit("JMP", "abs", "bf_set")
    a.label("bf_enraged")
    a.emit("LDA", "imm", 40)
    a.label("bf_set")
    a.emit("STA", "zp", ZP_BOSS_FIRE)
    # Find free ink-orb slot (0..2)
    a.emit("LDX", "imm", 0)
    a.label("bf_slot")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "bf_spawn")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bf_slot")
    a.emit("JMP", "abs", "boss_orbs")
    a.label("bf_spawn")
    a.emit("LDA", "imm", 1); a.emit("STA", "zpx", ZP_ORB_ACT)
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("STA", "zpx", ZP_ORB_X)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("ADC", "imm", 12); a.emit("STA", "zpx", ZP_ORB_Y)
    # Slight vertical spread (-1, 0, +1 based on slot X!)
    a.emit("LDA", "abx", "orb_dy_tbl"); a.emit("STA", "zpx", ZP_ORB_DY)
    a.emit("JSR", "abs", "sfx_torp")

    # 4. Move Boss Ink-Orbs & check Submarine hit!
    a.label("boss_orbs")
    a.emit("LDX", "imm", 0)
    a.label("bo_lp")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "bo_nxt")
    a.emit("SEC"); a.emit("LDA", "zpx", ZP_ORB_X); a.emit("SBC", "imm", 2)
    a.emit("BCS", "rel", "bo_xok")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT); a.emit("JMP", "abs", "bo_nxt")
    a.label("bo_xok")
    a.emit("STA", "zpx", ZP_ORB_X)
    # Gentle vertical spread every 4 frames
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x03); a.emit("BNE", "rel", "bo_col")
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("ADC", "zpx", ZP_ORB_DY); a.emit("STA", "zpx", ZP_ORB_Y)
    a.label("bo_col")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "bo_nxt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_X); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "bo_nxt")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 10)
    a.emit("SEC"); a.emit("SBC", "zpx", ZP_ORB_Y); a.emit("CMP", "imm", 16); a.emit("BCS", "rel", "bo_nxt")
    a.emit("LDA", "imm", 0); a.emit("STA", "zpx", ZP_ORB_ACT)
    a.emit("JSR", "abs", "hurt_player")
    a.label("bo_nxt")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "bo_lp")

    # 5. Check Torpedo vs Giant Kraken Boss (32x32 hitbox!)
    a.emit("LDA", "zp", ZP_TORP_ACT); a.emit("BEQ", "rel", "boss_body_col")
    a.emit("LDA", "zp", ZP_TORP_X); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_X)
    a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "boss_body_col")
    a.emit("LDA", "zp", ZP_TORP_Y); a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y)
    a.emit("CMP", "imm", 34); a.emit("BCS", "rel", "boss_body_col")
    # BOSS HIT!
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_TORP_ACT)
    a.emit("LDA", "imm", 10); a.emit("STA", "zp", ZP_BOSS_FLSH)
    a.emit("JSR", "abs", "sfx_hit")
    a.emit("DEC", "zp", ZP_BOSS_HP)
    a.emit("BNE", "rel", "boss_body_col")
    # BOSS DEFEATED!! (+500 pts + 1 Heart up to 5 + Victory Chime + Resume Ocean!)
    a.emit("LDA", "imm", 0)
    a.emit("STA", "zp", ZP_BOSS_ACT)
    a.emit("STA", "zp", ZP_ORB_ACT + 0)
    a.emit("STA", "zp", ZP_ORB_ACT + 1)
    a.emit("STA", "zp", ZP_ORB_ACT + 2)
    a.emit("LDA", "zp", ZP_HEARTS); a.emit("CMP", "imm", 5); a.emit("BCS", "rel", "bd_hp_ok")
    a.emit("INC", "zp", ZP_HEARTS)
    a.label("bd_hp_ok")
    a.emit("LDA", "imm", 50); a.emit("JSR", "abs", "add_score_tens")  # +500 pts!
    a.emit("JSR", "abs", "sfx_apple")
    a.emit("RTS")

    # 6. Submarine body collision with Kraken Boss
    a.label("boss_body_col")
    a.emit("LDA", "zp", ZP_INV); a.emit("BNE", "rel", "boss_ret")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_X); a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "boss_ret")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 12)
    a.emit("SEC"); a.emit("SBC", "zp", ZP_BOSS_Y); a.emit("CMP", "imm", 32); a.emit("BCS", "rel", "boss_ret")
    a.emit("JSR", "abs", "hurt_player")
    a.label("boss_ret")
    a.emit("RTS")

    # ==================== BUILD OAM SPRITES ($0200) ====================
    a.label("build_oam")
    a.emit("LDX", "imm", 0); a.emit("LDA", "imm", 0xF8)
    a.label("oam_clr")
    a.emit("STA", "abx", 0x0200)
    a.emit("INX"); a.emit("INX"); a.emit("INX"); a.emit("INX")
    a.emit("BNE", "rel", "oam_clr")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_OAM_IDX)

    # 1. Score HUD (top-left)
    a.emit("LDX", "imm", 0)
    a.label("hud_sc")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("CLC"); a.emit("LDA", "zpx", ZP_SC0); a.emit("ADC", "imm", 0x30); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 16)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 4); a.emit("BNE", "rel", "hud_sc")

    # 2. Hearts HUD (up to 5 Hearts top-right)
    a.emit("LDX", "imm", 0)
    a.label("hud_hp")
    a.emit("CPX", "zp", ZP_HEARTS); a.emit("BCS", "rel", "hud_hp_done")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0E); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 196)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 5); a.emit("BNE", "rel", "hud_hp")
    a.label("hud_hp_done")

    # 3. Hero Yellow Submarine
    a.emit("LDA", "zp", ZP_INV); a.emit("AND", "imm", 0x04); a.emit("BNE", "rel", "sub_skip")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x04); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("LDA", "zp", ZP_SUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("BNE", "rel", "sbl_b")
    a.emit("LDA", "imm", 0x02); a.emit("JMP", "abs", "sbl_w")
    a.label("sbl_b"); a.emit("LDA", "imm", 0x05)
    a.label("sbl_w"); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_SUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_Y); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x03); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SUB_X); a.emit("ADC", "imm", 8); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("sub_skip")

    # 4. Torpedo
    a.emit("LDA", "zp", ZP_TORP_ACT); a.emit("BEQ", "rel", "oam_coins")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TORP_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0C); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_TORP_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)

    # 5. Coins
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
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 2); a.emit("BNE", "rel", "oc_lp")

    # 6. 1-Up Apple
    a.emit("LDA", "zp", ZP_APP_ACT); a.emit("BEQ", "rel", "oam_boss_or_cre")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    for dy, dx, tile in ((0, 0, 0x06), (0, 8, 0x07), (8, 0, 0x08), (8, 8, 0x09)):
        a.emit("LDA", "zp", ZP_APP_Y)
        if dy: a.emit("CLC"); a.emit("ADC", "imm", dy)
        a.emit("STA", "aby", 0x0200)
        a.emit("LDA", "imm", tile); a.emit("STA", "aby", 0x0201)
        a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
        a.emit("LDA", "zp", ZP_APP_X)
        if dx: a.emit("CLC"); a.emit("ADC", "imm", dx)
        a.emit("STA", "aby", 0x0203)
        a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY")
    a.emit("STY", "zp", ZP_OAM_IDX)

    # 7. BOSS (4x4 Giant Kraken + HP Bar + Ink Orbs) OR 3 Sea Creatures!
    a.label("oam_boss_or_cre")
    a.emit("LDA", "zp", ZP_BOSS_ACT)
    a.emit("BNE", "rel", "oam_boss")
    a.emit("JMP", "abs", "oam_creatures")

    a.label("oam_boss")
    # Boss HP Bar (up to 8 pips at Y=12, X=92..148)
    a.emit("LDA", "zp", ZP_BOSS_HP); a.emit("CLC"); a.emit("ADC", "imm", 1); a.emit("LSR")
    a.emit("STA", "zp", ZP_TMP0)  # pips = ceil(HP / 2)
    a.emit("LDX", "imm", 0)
    a.label("bhp_lp")
    a.emit("CPX", "zp", ZP_TMP0); a.emit("BCS", "rel", "bhp_done")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 12); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0xB1); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 92)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 8); a.emit("BNE", "rel", "bhp_lp")
    a.label("bhp_done")

    # Giant 4x4 Kraken Boss sprites (flashes Pal 0 gold when hit, else Pal 2 crimson!)
    a.emit("LDA", "zp", ZP_BOSS_FLSH); a.emit("AND", "imm", 0x02); a.emit("BEQ", "rel", "bp_norm")
    a.emit("LDA", "imm", 0x00); a.emit("JMP", "abs", "bp_set")
    a.label("bp_norm")
    a.emit("LDA", "imm", 0x02)
    a.label("bp_set")
    a.emit("STA", "zp", ZP_TMP3)  # palette
    a.emit("LDA", "imm", TILE_SP_BOSS); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "zp", ZP_BOSS_Y); a.emit("STA", "zp", ZP_TMP4)
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_TMP2)  # 4 rows
    a.label("br_lp")
    a.emit("LDA", "zp", ZP_BOSS_X); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_PTR_HI)  # 4 cols
    a.label("bc_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TMP4); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP3); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_PTR_LO); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INC", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "imm", 8)
    a.emit("BCC", "rel", "bc_xok")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("DEY"); a.emit("DEY"); a.emit("DEY"); a.emit("DEY")
    a.emit("LDA", "imm", 0xF8); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 248)
    a.label("bc_xok")
    a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("DEC", "zp", ZP_PTR_HI); a.emit("BNE", "rel", "bc_lp")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP4); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP4)
    a.emit("DEC", "zp", ZP_TMP2); a.emit("BNE", "rel", "br_lp")

    # Boss Ink-Orbs
    a.emit("LDX", "imm", 0)
    a.label("borb_lp")
    a.emit("LDA", "zpx", ZP_ORB_ACT); a.emit("BEQ", "rel", "borb_nxt")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_ORB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0xB0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_ORB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.label("borb_nxt")
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "borb_lp")
    a.emit("JMP", "abs", "oam_bubs")

    # Normal 3 Sea Creatures metasprite loop
    a.label("oam_creatures")
    a.emit("LDX", "imm", 0)
    a.label("ocre_lp")
    a.emit("STX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_TYPE); a.emit("TAY")
    a.emit("LDA", "aby", "cre_base"); a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "aby", "cre_tw");   a.emit("STA", "zp", ZP_TMP1)
    a.emit("LDA", "aby", "cre_th");   a.emit("STA", "zp", ZP_TMP2)
    a.emit("LDA", "aby", "cre_pal");  a.emit("STA", "zp", ZP_TMP3)
    a.emit("LDA", "zpx", ZP_CRE_Y);   a.emit("STA", "zp", ZP_TMP4)

    a.label("oc_row_lp")
    a.emit("LDX", "zp", ZP_CRE_IDX)
    a.emit("LDA", "zpx", ZP_CRE_XHI); a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("LDA", "zp", ZP_TMP1);     a.emit("STA", "zp", ZP_PTR_HI)
    a.label("oc_col_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zp", ZP_TMP4); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_TMP0); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "zp", ZP_TMP3); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zp", ZP_PTR_LO); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INC", "zp", ZP_TMP0)
    a.emit("CLC"); a.emit("LDA", "zp", ZP_PTR_LO); a.emit("ADC", "imm", 8)
    a.emit("BCC", "rel", "oc_xok")
    a.emit("LDY", "zp", ZP_OAM_IDX); a.emit("DEY"); a.emit("DEY"); a.emit("DEY"); a.emit("DEY")
    a.emit("LDA", "imm", 0xF8); a.emit("STA", "aby", 0x0200); a.emit("LDA", "imm", 248)
    a.label("oc_xok")
    a.emit("STA", "zp", ZP_PTR_LO)
    a.emit("DEC", "zp", ZP_PTR_HI); a.emit("BNE", "rel", "oc_col_lp")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_TMP4); a.emit("ADC", "imm", 8); a.emit("STA", "zp", ZP_TMP4)
    a.emit("DEC", "zp", ZP_TMP2); a.emit("BNE", "rel", "oc_row_lp")

    a.emit("LDX", "zp", ZP_CRE_IDX); a.emit("INX"); a.emit("CPX", "imm", 3)
    a.emit("BCS", "rel", "oam_bubs")
    a.emit("JMP", "abs", "ocre_lp")

    # 8. Bubbles
    a.label("oam_bubs")
    a.emit("LDX", "imm", 0)
    a.label("ob_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "zpx", ZP_BUB_Y); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "imm", 0x0D); a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x21); a.emit("STA", "aby", 0x0202)
    a.emit("LDA", "zpx", ZP_BUB_X); a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 3); a.emit("BNE", "rel", "ob_lp")

    # 9. START! / OVER!
    a.emit("LDA", "zp", ZP_STATE); a.emit("CMP", "imm", 1); a.emit("BEQ", "rel", "oam_ret")
    a.emit("LDA", "zp", ZP_FRAME); a.emit("AND", "imm", 0x20); a.emit("BNE", "rel", "oam_ret")
    a.emit("LDX", "imm", 0)
    a.label("prm_lp")
    a.emit("LDY", "zp", ZP_OAM_IDX)
    a.emit("LDA", "imm", 108); a.emit("STA", "aby", 0x0200)
    a.emit("LDA", "zp", ZP_STATE); a.emit("BEQ", "rel", "prm_st")
    a.emit("LDA", "abx", "txt_over"); a.emit("JMP", "abs", "prm_w")
    a.label("prm_st")
    a.emit("LDA", "abx", "txt_start")
    a.label("prm_w")
    a.emit("STA", "aby", 0x0201)
    a.emit("LDA", "imm", 0x00); a.emit("STA", "aby", 0x0202)
    a.emit("TXA"); a.emit("ASL"); a.emit("ASL"); a.emit("ASL"); a.emit("CLC"); a.emit("ADC", "imm", 104)
    a.emit("STA", "aby", 0x0203)
    a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("INY"); a.emit("STY", "zp", ZP_OAM_IDX)
    a.emit("INX"); a.emit("CPX", "imm", 6); a.emit("BNE", "rel", "prm_lp")
    a.label("oam_ret")
    a.emit("RTS")

    # ==================== SOFT BUBBLY SFX ENGINE ====================
    a.label("sfx_coin")
    a.emit("LDA", "imm", 1); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 7); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x30); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("sfx_torp")
    a.emit("LDA", "imm", 2); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 6); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x90); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("sfx_hit")
    a.emit("LDA", "imm", 3); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 8); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0xC0); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("sfx_hurt")
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 12); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x20); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("sfx_apple")
    a.emit("LDA", "imm", 5); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 18); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0xD0); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x01); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("sfx_boss_roar")
    a.emit("LDA", "imm", 4); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 22); a.emit("STA", "zp", ZP_SFX_TMR)
    a.emit("LDA", "imm", 0x80); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "imm", 0x02); a.emit("STA", "zp", ZP_SFX_PHI); a.emit("RTS")

    a.label("update_sfx")
    a.emit("LDA", "zp", ZP_SFX_TMR); a.emit("BNE", "rel", "us_go")
    a.emit("LDA", "zp", ZP_SFX_KIND); a.emit("BEQ", "rel", "us_ret")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_SFX_KIND)
    a.emit("LDA", "imm", 0xB0); a.emit("STA", "abs", 0x4004)
    a.label("us_ret"); a.emit("RTS")

    a.label("us_go")
    a.emit("DEC", "zp", ZP_SFX_TMR)
    a.emit("LDA", "zp", ZP_SFX_KIND)
    a.emit("CMP", "imm", 4); a.emit("BEQ", "rel", "us_down")
    a.emit("CMP", "imm", 3); a.emit("BEQ", "rel", "us_down")
    a.emit("SEC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("SBC", "imm", 0x10); a.emit("STA", "zp", ZP_SFX_PLO)
    a.emit("LDA", "zp", ZP_SFX_PHI); a.emit("SBC", "imm", 0x00); a.emit("STA", "zp", ZP_SFX_PHI)
    a.emit("JMP", "abs", "us_out")
    a.label("us_down")
    a.emit("CLC"); a.emit("LDA", "zp", ZP_SFX_PLO); a.emit("ADC", "imm", 0x16); a.emit("STA", "zp", ZP_SFX_PLO)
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

    # ==================== 3-SONG 128-STEP CONTRASTING OST ENGINE ====================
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
    a.emit("LDX", "zp", ZP_MUS_TRK)
    a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_mel_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_mel_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO); a.emit("BEQ", "rel", "um_harm")
    a.emit("STA", "zp", ZP_TMP0)
    a.emit("LDA", "imm", 0x06); a.emit("STA", "zp", ZP_MUS_ENV)
    a.emit("LDA", "abx", "trk_duty"); a.emit("ORA", "imm", 0x06); a.emit("STA", "abs", 0x4000)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4001)
    a.emit("LDX", "zp", ZP_TMP0)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4002)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4003)

    a.label("um_harm")
    a.emit("LDA", "zp", ZP_SFX_KIND); a.emit("BNE", "rel", "um_bass")
    a.emit("LDX", "zp", ZP_MUS_TRK); a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_hrm_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_hrm_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO); a.emit("BEQ", "rel", "um_bass")
    a.emit("TAX")
    a.emit("LDA", "imm", 0x04); a.emit("STA", "zp", ZP_MUS_HENV)
    a.emit("LDA", "imm", 0x74); a.emit("STA", "abs", 0x4004)
    a.emit("LDA", "imm", 0x08); a.emit("STA", "abs", 0x4005)
    a.emit("LDA", "abx", "pulse_lo"); a.emit("STA", "abs", 0x4006)
    a.emit("LDA", "abx", "pulse_hi"); a.emit("STA", "abs", 0x4007)

    a.label("um_bass")
    a.emit("LDX", "zp", ZP_MUS_TRK); a.emit("LDY", "zp", ZP_MUS_STEP)
    a.emit("LDA", "abx", "trk_bas_lo"); a.emit("STA", "zp", ZP_MPTR_LO)
    a.emit("LDA", "abx", "trk_bas_hi"); a.emit("STA", "zp", ZP_MPTR_HI)
    a.emit("LDA", "iny", ZP_MPTR_LO); a.emit("BEQ", "rel", "um_adv")
    a.emit("TAX")
    a.emit("LDA", "imm", 0xA8); a.emit("STA", "abs", 0x4008)
    a.emit("LDA", "abx", "tri_lo"); a.emit("STA", "abs", 0x400A)
    a.emit("LDA", "abx", "tri_hi"); a.emit("STA", "abs", 0x400B)

    a.label("um_adv")
    a.emit("INC", "zp", ZP_MUS_STEP)
    a.emit("LDA", "zp", ZP_MUS_STEP); a.emit("CMP", "imm", 128); a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_STEP)
    a.emit("INC", "zp", ZP_MUS_TRK)
    a.emit("LDA", "zp", ZP_MUS_TRK); a.emit("CMP", "imm", 3); a.emit("BCC", "rel", "um_done")
    a.emit("LDA", "imm", 0); a.emit("STA", "zp", ZP_MUS_TRK)
    a.label("um_done")
    a.emit("RTS")

    # ==================== READ-ONLY DATA TABLES ====================
    a.label("pal_data")
    a.bytes([
        # BG Palettes
        0x11, 0x21, 0x30, 0x0F,   # Pal 0: Ocean waves, Airplane Wreck silver-blue, Atlantis marble
        0x11, 0x16, 0x27, 0x0F,   # Pal 1: Terracotta bricks, Shipwreck timber, Red-Coral reef!
        0x11, 0x1A, 0x2A, 0x0F,   # Pal 2: Emerald pipes, kelp, vine, pineapple crown
        0x11, 0x28, 0x35, 0x0F,   # Pal 3: Golden ?-blocks, Treasure Chest, Pink-Gold Coral!
        # Sprite Palettes
        0x11, 0x28, 0x30, 0x0F,   # SP 0: Yellow Sub, Coins, Puffer, Fish School, Seahorse
        0x11, 0x2C, 0x30, 0x0F,   # SP 1: Shark, Giant Whale, Manta Ray, Dolphin, Torpedo
        0x11, 0x16, 0x30, 0x0F,   # SP 2: BOSS KRAKEN, 1-Up Apple, Hearts, Jellyfish, Octopus, Squid, Crab, Starfish
        0x11, 0x1A, 0x2A, 0x0F,   # SP 3: Sea Turtle, Glowing Sea Eel
    ])

    a.label("txt_start"); a.bytes([ord(c) for c in "START!"])
    a.label("txt_over");  a.bytes([ord(c) for c in "OVER! "])
    a.label("orb_dy_tbl"); a.bytes([0xFF, 0x00, 0x01])

    sin32 = [int(round(math.sin(i * 2 * math.pi / 32.0) * 24)) & 0xFF for i in range(32)]
    a.label("sin32_tbl"); a.bytes(sin32)
    a.label("mul28_lo"); a.bytes([(i * 28) & 0xFF for i in range(16)])
    a.label("mul28_hi"); a.bytes([((i * 28) >> 8) & 0xFF for i in range(16)])

    # 15 Sea Creature Metadata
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

    # Music Tables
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
        a.label(f"sub_mel_{i}"); a.bytes([enc_note(m) for m in tr["mel"]])
        a.label(f"sub_hrm_{i}"); a.bytes([enc_note(m) for m in tr["harm"]])
        a.label(f"sub_bas_{i}"); a.bytes([enc_note(m) for m in tr["bass"]])

    # 6 Dynamic Biome Chunks Pointer Tables + Data!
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

    # Initial 2 Nametables: NT0 = Biome 0 (Pineapple+Corals) + Biome 1 (Giant Plane Wreck!)
    #                       NT1 = Biome 2 (Coral Garden) + Biome 3 (Giant Shipwreck!)
    a.label("nt0_init"); a.bytes(build_initial_nametable(chunks_t[0], chunks_a[0], chunks_t[1], chunks_a[1]))
    a.label("nt1_init"); a.bytes(build_initial_nametable(chunks_t[2], chunks_a[2], chunks_t[3], chunks_a[3]))

    return a.assemble(size=0x8000)


def main():
    chr_rom, base_tiles, plane_map, ship_map = build_chr_rom()
    chunks_t, chunks_a = build_biome_chunks(plane_map, ship_map)
    prg, used = build_prg_rom(base_tiles, chunks_t, chunks_a)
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
    print("  Scenery:   6 streaming biomes (Corals, Giant Plane Wreck, Giant Shipwreck, Coral Garden, Atlantis Ruins, Twin Pipes)")
    print("  Creatures: 15 species incl. slow homing trackers (Jellyfish, Octopus, Pufferfish) & fast Shark")
    print("  Boss:      3,000-pt Giant 32x32 Kraken King Boss (16 hits, 8-pip HP bar, aimed ink orbs, +500 pts & +1 Heart!)")
    print("  OST:       3 contrasting 128-step tracks (D Dorian Mystery / A Mixolydian Reggae / E Minor Jazz)")


if __name__ == "__main__":
    main()
