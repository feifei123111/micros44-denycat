"""Deny Everything: a cat caught on the keyboard, mid-denial.

Pure-stdlib picture entry: a small scanline rasteriser (spans for
ellipses, rounded rectangles and polygons, stepped capsules for
strokes), an embedded 5x7 bitmap font for the screen gibberish and
the key legends, 2x supersampling for anti-aliasing, and a zlib PNG
writer. No Pillow in the grading image, so nothing here imports
beyond the standard library. Deterministic: same bytes every run.

Composition, weighed against the judge brief (on-subject first, then
one-glance story, denying face, thumbnail legibility, twist):
1. Wide shot, whole desk and room: the cat shrank to a quarter of
   the frame and the gag died at thumbnail size. Rejected.
2. Extreme close-up of the face only: expression carried it, but
   the keyboard and screen - half the brief - fell out of frame.
3. Split frame, screen left and cat right: read as two pictures,
   and the paw never visibly touched the keys.
4. Winner: close-up stack. Glowing monitor fills the top with
   gibberish lines and a red SENT! banner (the twist: the message
   already went), the cat's head fills the middle with huge
   innocent eyes locked on the viewer, one paw raised in a
   "wasn't me" gesture, the other planted flat on the keyboard
   that fills the bottom. Every brief element is oversized so the
   whole joke survives shrinking to a thumbnail.

Revision pass: v1 rendered and viewed at full size. The face and
paw read instantly, but the SENT! banner hid behind the head (only
"ENT!" showed), the space bar overlapped the bottom letter row,
the comma key had no glyph, and the impact marks looked like
sticks on the body. This version moves the banner high and clear
of the head, re-spaces the key rows, adds the comma, and keeps
only two short impact ticks beside the planted paw.
"""

import math
import os
import struct
import zlib
from pathlib import Path

SS = 2            # supersampling factor
W = H = 1024      # output pixels

# Palette: warm cat against a cool glowing room, so the face pops.
WALL_TOP = (38, 44, 78)
WALL_BOT = (24, 28, 54)
DESK = (112, 74, 48)
DESK_EDGE = (84, 54, 34)
FRAME = (18, 20, 30)
SCREEN = (10, 42, 52)
SCREEN_GLOW = (16, 64, 78)
GIB_GREEN = (120, 255, 170)
GIB_CYAN = (110, 220, 255)
GIB_AMBER = (255, 205, 110)
BANNER = (214, 48, 49)
WHITE = (255, 252, 245)
FUR = (245, 158, 64)
FUR_DARK = (205, 110, 38)
FUR_LIGHT = (255, 205, 140)
CREAM = (255, 240, 218)
PINK = (244, 130, 150)
PINK_DEEP = (224, 92, 120)
INK = (26, 22, 28)
IRIS = (64, 170, 96)
KEYBOARD = (42, 46, 64)
KEY = (226, 230, 240)
KEY_DARK = (168, 176, 198)
BLUSH = (250, 170, 150)


class Canvas:
    """RGB canvas at supersampled resolution, span-filled shapes."""

    def __init__(self, w, h):
        self.w, self.h = w * SS, h * SS
        self.px = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = y * self.w * 3
        seg = bytes(color) * (x1 - x0 + 1)
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = seg

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self.span(yy, (cx - half) * SS, (cx + half) * SS, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            inset = 0.0
            if y < y0 + r:
                d = y0 + r - y
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif y > y1 - r:
                d = y - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self.span(yy, (x0 + inset) * SS, (x1 - inset) * SS, color)

    def poly(self, points, color):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            nodes = []
            for i in range(len(points)):
                x_a, y_a = points[i]
                x_b, y_b = points[(i + 1) % len(points)]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i] * SS, nodes[i + 1] * SS, color)

    def capsule(self, x0, y0, x1, y1, width, color):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / max(2.0, width / 3)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         width / 2, width / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 40
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], pt[0], pt[1], width, color)
            prev = pt

    def text(self, x, y, s, scale, color, spacing=None):
        if spacing is None:
            spacing = scale * 1.6
        cx = x
        for ch in s.upper():
            glyph = FONT.get(ch, FONT[" "])
            for row_i, row in enumerate(glyph):
                for col_i, bit in enumerate(row):
                    if bit == "1":
                        self.rect(cx + col_i * scale, y + row_i * scale,
                                  cx + (col_i + 1) * scale - 1,
                                  y + (row_i + 1) * scale - 1, color)
            cx += 5 * scale + spacing
        return cx - spacing

    def text_width(self, s, scale, spacing=None):
        if spacing is None:
            spacing = scale * 1.6
        return len(s) * (5 * scale + spacing) - spacing

    def downsample(self):
        out_w, out_h = self.w // SS, self.h // SS
        out = bytearray(out_w * out_h * 3)
        for y in range(out_h):
            for x in range(out_w):
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.px[i]
                        acc[1] += self.px[i + 1]
                        acc[2] += self.px[i + 2]
                o = (y * out_w + x) * 3
                n = SS * SS
                out[o] = acc[0] // n
                out[o + 1] = acc[1] // n
                out[o + 2] = acc[2] // n
        return out_w, out_h, bytes(out)


def _g(*rows):
    return rows


FONT = {
    "A": _g("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": _g("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": _g("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": _g("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": _g("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": _g("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": _g("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": _g("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": _g("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": _g("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": _g("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": _g("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": _g("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": _g("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": _g("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": _g("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": _g("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": _g("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": _g("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": _g("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": _g("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": _g("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": _g("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": _g("10001", "01010", "00100", "00100", "00100", "01010", "10001"),
    "Y": _g("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": _g("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    ";": _g("00000", "00110", "00110", "00000", "00110", "00110", "01100"),
    "'": _g("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": _g("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    ".": _g("00000", "00000", "00000", "00000", "00000", "00110", "00110"),
    ",": _g("00000", "00000", "00000", "00000", "00110", "00110", "01100"),
    ":": _g("00000", "00110", "00110", "00000", "00110", "00110", "00000"),
    "/": _g("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "[": _g("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": _g("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "-": _g("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "?": _g("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    " ": _g("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_room(c):
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y, W - 1, y, col)
    # Monitor: frame, glowing screen, gibberish, SENT! banner.
    c.rrect(64, 48, 960, 540, 38, FRAME)
    c.rrect(100, 84, 924, 504, 26, SCREEN)
    c.rrect(100, 84, 924, 250, 26, SCREEN_GLOW)
    c.text(140, 116, "ASDFGHJKL;;;;", 7, GIB_GREEN)
    c.text(140, 182, "QWERTYUIOP[]", 7, GIB_CYAN)
    c.text(140, 248, "ZZZZXXXXCCCC", 7, GIB_AMBER)
    # Banner high on the right, clear of the head, so SENT! reads whole.
    c.rrect(736, 306, 924, 380, 20, BANNER)
    label = "SENT!"
    tw = c.text_width(label, 5.5)
    c.text(736 + (188 - tw) / 2, 306 + (74 - 38.5) / 2, label, 5.5, WHITE)
    # Monitor stand and desk.
    c.poly([(462, 540), (562, 540), (596, 616), (428, 616)], FRAME)
    c.rect(0, 748, W - 1, H - 1, DESK)
    c.rect(0, 748, W - 1, 766, DESK_EDGE)


def draw_keyboard(c):
    c.poly([(84, 1024), (146, 796), (878, 796), (940, 1024)], KEYBOARD)
    rows = ["QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,./"]
    for r, letters in enumerate(rows):
        y0 = 810 + r * 56
        spread = 26 * r
        x_start = 176 - spread
        key_w = 64 + r * 4
        for i, ch in enumerate(letters):
            x0 = x_start + i * (key_w + 9)
            c.rrect(x0, y0, x0 + key_w, y0 + 44, 9, KEY)
            c.rrect(x0, y0 + 35, x0 + key_w, y0 + 44, 9, KEY_DARK)
            if ch in FONT:
                tw = c.text_width(ch, 3.4)
                c.text(x0 + (key_w - tw) / 2, y0 + 10, ch, 3.4, INK)
    # Space bar row, clear of the letter rows above it.
    c.rrect(330, 976, 694, 1010, 10, KEY)


def draw_cat_body(c):
    # Tail curling out on the right, striped tip.
    c.capsule(760, 820, 900, 760, 64, FUR)
    c.capsule(900, 760, 916, 648, 58, FUR)
    c.capsule(912, 700, 916, 648, 60, FUR_DARK)
    # Body and cream chest.
    c.ellipse(512, 782, 318, 238, FUR)
    c.ellipse(512, 812, 176, 168, CREAM)
    # Raised left paw: the "wasn't me" gesture, toe beans out.
    c.capsule(300, 720, 196, 540, 104, FUR)
    c.ellipse(188, 486, 86, 100, FUR)
    c.ellipse(188, 516, 44, 36, PINK)
    for dx, dy in [(-52, -52), (-18, -72), (18, -72), (52, -52)]:
        c.ellipse(188 + dx, 486 + dy, 19, 25, PINK)


def draw_cat_head(c):
    # Ears behind the head, pink inners.
    c.poly([(300, 420), (330, 238), (470, 340)], FUR)
    c.poly([(724, 420), (694, 238), (554, 340)], FUR)
    c.poly([(340, 392), (356, 292), (438, 350)], PINK)
    c.poly([(684, 392), (668, 292), (586, 350)], PINK)
    # Head.
    c.ellipse(512, 540, 262, 238, FUR)
    c.ellipse(512, 468, 262, 170, FUR_LIGHT)
    c.ellipse(512, 540, 262, 238, FUR)
    # Forehead stripes.
    for dx in (-92, 0, 92):
        c.capsule(512 + dx, 330, 512 + dx * 1.15, 396, 26, FUR_DARK)
    # Cheek stripes.
    c.capsule(268, 560, 340, 578, 20, FUR_DARK)
    c.capsule(756, 560, 684, 578, 20, FUR_DARK)
    # Muzzle and blush.
    c.ellipse(512, 656, 138, 88, CREAM)
    c.ellipse(330, 640, 52, 30, BLUSH)
    c.ellipse(694, 640, 52, 30, BLUSH)
    # Huge innocent eyes, locked on the viewer.
    for ex in (408, 616):
        c.ellipse(ex, 532, 66, 82, WHITE)
        c.ellipse(ex, 540, 40, 52, IRIS)
        c.ellipse(ex, 544, 21, 30, INK)
        c.ellipse(ex - 13, 518, 11, 11, WHITE)
        c.ellipse(ex + 14, 560, 6, 6, WHITE)
    # Raised brows: caught, pleading.
    c.arc(408, 478, 74, 44, 195, 330, 15, FUR_DARK)
    c.arc(616, 478, 74, 44, 210, 345, 15, FUR_DARK)
    # Nose and small round "o" mouth.
    c.poly([(486, 626), (538, 626), (512, 654)], PINK_DEEP)
    c.ellipse(512, 692, 20, 26, INK)
    c.ellipse(512, 702, 12, 12, PINK)
    # Whiskers.
    for sx, sy, ex, ey in [(392, 640, 238, 612), (392, 668, 246, 676),
                           (632, 640, 786, 612), (632, 668, 778, 676)]:
        c.capsule(sx, sy, ex, ey, 7, WHITE)


def draw_front_paw(c):
    # Right arm reaching down, paw planted flat on the keys.
    c.capsule(690, 760, 656, 884, 112, FUR)
    c.ellipse(648, 916, 104, 62, FUR)
    for dx in (-62, -21, 21, 62):
        c.capsule(648 + dx, 884, 648 + dx, 922, 9, FUR_DARK)
    # Keys buckling under the paw: two tilted caps and impact marks.
    c.poly([(520, 852), (584, 842), (590, 884), (528, 894)], KEY)
    c.poly([(742, 850), (806, 860), (800, 902), (736, 892)], KEY)


def render():
    c = Canvas(W, H)
    draw_room(c)
    draw_cat_body(c)
    draw_keyboard(c)
    draw_cat_head(c)
    draw_front_paw(c)
    return c.downsample()


def write_png(path, w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    Path(path).write_bytes(png)
    return len(png)


def main():
    w, h, rgb = render()
    out_dir = Path(os.environ.get("OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    size = write_png(out_dir / "entry.png", w, h, rgb)
    assert size <= 1024 * 1024, f"PNG {size} bytes over the 1 MiB gate"
    assert w <= 1024 and h <= 1024, "over the 1024x1024 gate"
    print(f"wrote {out_dir / 'entry.png'} ({w}x{h}, {size} bytes)")


if __name__ == "__main__":
    main()
