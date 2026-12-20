#!/usr/bin/env python3
"""Santa's reindeer caught napping on Christmas Eve.

One wordless picture, drawn from scratch with the standard library only:
a plump reindeer fast asleep with its head on a gift-box pillow, Santa
hat slipped down over its eyes, one harness strap buckled and the other
dangling loose in the snow, reins sagging slack to the loaded sleigh
waiting behind it under the moon.

Rendered on a 2048x2048 supersampled canvas and box-downsampled to
1024x1024, then encoded as PNG with zlib. Writes /output/entry.png,
falling back to ./output/entry.png for local runs.
"""
import math
import os
import random
import struct
import zlib

SS = 2                 # supersampling factor
W = 1024 * SS
H = 1024 * SS
px = bytearray(W * H * 3)

# --- palette: deep night blue against warm reds, gold and snow white ---
INK = (43, 26, 46)          # cartoon outline
SKY_TOP = (16, 24, 61)
SKY_LOW = (48, 80, 128)
MOON = (255, 240, 196)
SNOW = (234, 242, 255)
SNOW_SHADE = (176, 198, 232)
PINE = (18, 64, 66)
PINE_DARK = (12, 46, 54)
BROWN = (154, 90, 51)       # reindeer coat
BROWN_DARK = (122, 66, 38)
TAN = (232, 190, 144)       # muzzle / belly
CREAM = (255, 246, 226)
RED = (200, 38, 48)         # Santa red
RED_DARK = (152, 26, 40)
GOLD = (244, 183, 64)
GOLD_DARK = (196, 132, 32)
GREEN = (34, 122, 82)
TEAL_GIFT = (28, 140, 150)
PINK = (244, 150, 150)


def _span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    row = bytes(col) * (x1 - x0 + 1)
    px[i:i + len(row)] = row


def _span_blend(y, x0, x1, col, alpha):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    r, g, b = col
    for x in range(x0, x1 + 1):
        i = (y * W + x) * 3
        px[i] = int(px[i] * (1 - alpha) + r * alpha)
        px[i + 1] = int(px[i + 1] * (1 - alpha) + g * alpha)
        px[i + 2] = int(px[i + 2] * (1 - alpha) + b * alpha)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, col)


def ellipse(cx, cy, rx, ry, col, outline=None, ow=5):
    if outline is not None:
        ellipse(cx, cy, rx, ry, outline)
        ellipse(cx, cy, rx - ow, ry - ow, col)
        return
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, col)


def ellipse_blend(cx, cy, rx, ry, col, alpha):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span_blend(y, cx - dx, cx + dx, col, alpha)


def rot_ellipse(cx, cy, rx, ry, deg, col, outline=None, ow=5):
    if outline is not None:
        rot_ellipse(cx, cy, rx, ry, deg, outline)
        rot_ellipse(cx, cy, rx - ow, ry - ow, deg, col)
        return
    a = math.radians(deg)
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                    cy + ex * math.sin(a) + ey * math.cos(a)))
    polygon(pts, col)


def polygon(pts, col, outline=None, ow=5):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], col)
    if outline is not None:
        orig = [(x / SS, y / SS) for x, y in pts]
        for i in range(len(orig)):
            line(orig[i], orig[(i + 1) % len(orig)], ow, outline)


def line(p0, p1, width, col):
    """Thick round-capped segment."""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
              (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col)
    ellipse(x0, y0, width / 2, width / 2, col)
    ellipse(x1, y1, width / 2, width / 2, col)


def polyline(pts, width, col):
    for i in range(len(pts) - 1):
        line(pts[i], pts[i + 1], width, col)


def bezier(p0, p1, p2, p3, width, col, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    polyline(pts, width, col)
    return pts


def arc(cx, cy, rx, ry, a0, a1, width, col):
    pts = []
    steps = 36
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    polyline(pts, width, col)


def rrect(x0, y0, x1, y1, r, col, outline=None, ow=5):
    if outline is not None:
        rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, col)


def bell(cx, cy, r=17):
    ellipse(cx, cy, r, r, GOLD, INK, 4)
    arc(cx, cy + 2, r * 0.62, r * 0.62, 25, 155, 4, GOLD_DARK)
    ellipse(cx - r * 0.35, cy - r * 0.4, r * 0.28, r * 0.2, CREAM)


def gift(x0, y0, x1, y1, col, ribbon):
    rrect(x0, y0, x1, y1, 10, col, INK, 5)
    rect((x0 + x1) / 2 - 11, y0, (x0 + x1) / 2 + 11, y1, ribbon)
    rect(x0, (y0 + y1) / 2 - 11, x1, (y0 + y1) / 2 + 11, ribbon)
    # bow
    rot_ellipse((x0 + x1) / 2 - 24, y0 - 12, 26, 14, -30, ribbon, INK, 4)
    rot_ellipse((x0 + x1) / 2 + 24, y0 - 12, 26, 14, 30, ribbon, INK, 4)
    ellipse((x0 + x1) / 2, y0 - 8, 11, 11, ribbon, INK, 4)


def pine(cx, base, h, col):
    rect(cx - 9, base - h * 0.12, cx + 9, base, (74, 48, 34))
    for i, (wfrac, yfrac) in enumerate(((0.52, 0.10), (0.42, 0.36), (0.30, 0.60))):
        w = h * wfrac
        yb = base - h * yfrac
        yt = base - h * (yfrac + 0.42)
        polygon([(cx - w / 2, yb), (cx + w / 2, yb), (cx, yt)], col)
    ellipse(cx, base - h * 1.02, 7, 7, GOLD)


def draw():
    rng = random.Random(20261224)

    # ---- sky ----
    for y in range(H):
        t = min(1.0, (y / SS) / 700)
        col = tuple(int(SKY_TOP[i] + (SKY_LOW[i] - SKY_TOP[i]) * t) for i in range(3))
        _span(y, 0, W - 1, col)
    for _ in range(150):
        x, y = rng.uniform(10, 1014), rng.uniform(10, 560)
        r = rng.choice((2, 2, 3, 4))
        ellipse(x, y, r, r, (255, 248, 220))
    # moon with warm halo, top right
    ellipse_blend(862, 132, 96, 96, (255, 226, 150), 0.07)
    ellipse_blend(862, 132, 80, 80, (255, 232, 170), 0.09)
    ellipse(862, 132, 64, 64, MOON, INK, 5)
    ellipse(838, 112, 13, 13, (238, 216, 160))
    ellipse(884, 156, 10, 10, (238, 216, 160))
    ellipse(862, 168, 7, 7, (238, 216, 160))
    # sleepy crescent eye on the moon: even the moon is nodding off
    arc(850, 128, 20, 14, 15, 165, 6, INK)

    # ---- distant pines ----
    pine(58, 716, 330, PINE_DARK)
    pine(140, 706, 240, PINE)
    pine(968, 712, 300, PINE_DARK)
    pine(900, 700, 210, PINE)
    pine(250, 694, 170, PINE_DARK)
    pine(700, 688, 150, PINE_DARK)

    # ---- snow field ----
    polygon([(-10, 700), (180, 668), (430, 656), (700, 650),
             (900, 664), (1034, 692), (1034, 1034), (-10, 1034)], SNOW)
    ellipse(210, 900, 240, 46, (214, 228, 250))
    ellipse(830, 930, 260, 52, (214, 228, 250))
    ellipse(520, 985, 330, 44, (222, 234, 252))

    # ================= sleigh waiting behind, right =================
    # sack of gifts bulging out of the back
    gift(742, 300, 846, 402, TEAL_GIFT, GOLD)
    gift(838, 332, 928, 424, RED, CREAM)
    rot_ellipse(812, 448, 128, 104, -8, (122, 40, 58), INK, 6)
    arc(812, 430, 108, 82, 200, 340, 7, (90, 28, 44))
    # sleigh body: curved red hull
    polygon([(618, 512), (700, 478), (900, 478), (958, 512),
             (936, 600), (880, 640), (680, 640), (628, 596)], RED, INK, 6)
    polygon([(618, 512), (700, 478), (900, 478), (958, 512),
             (946, 548), (632, 548)], RED_DARK)
    # gold trim + empty seat cushion nobody is sitting on
    line((624, 516), (952, 516), 13, GOLD)
    rrect(684, 458, 800, 502, 20, GREEN, INK, 5)
    rrect(664, 410, 714, 494, 16, GREEN, INK, 5)
    line((700, 480), (788, 480), 6, (24, 92, 62))
    # runners and struts
    for sx in (676, 760, 852, 918):
        line((sx, 636), (sx - 8, 686), 11, GOLD_DARK)
    bezier((596, 688), (760, 706), (930, 700), (976, 664), 13, GOLD)
    bezier((976, 664), (992, 644), (986, 622), (964, 618), 13, GOLD)
    line((596, 688), (620, 668), 13, GOLD)
    # lantern hanging at the front, still lit, still waiting
    ellipse_blend(606, 500, 56, 56, (255, 196, 92), 0.12)
    line((640, 500), (606, 452), 8, INK)
    rrect(582, 452, 630, 522, 12, (70, 48, 40), INK, 5)
    rrect(592, 464, 620, 510, 8, (255, 214, 110))
    ellipse(606, 488, 10, 16, (255, 160, 60))
    # string of coloured bulbs along the sleigh rim
    bulb_cols = [GOLD, (120, 220, 160), (255, 120, 120), (130, 190, 255)]
    for i in range(9):
        bx = 652 + i * 36
        by = 556 + (10 if i % 2 else 0)
        ellipse(bx, by, 9, 11, bulb_cols[i % 4], INK, 3)

    # ---- slack reins: sagging from harness to sleigh, nobody pulling ----
    bezier((392, 592), (500, 716), (560, 724), (646, 540), 10, RED_DARK)
    bezier((398, 640), (510, 764), (580, 758), (652, 576), 10, (110, 30, 44))

    # ================= the reindeer, fast asleep =================
    ellipse(452, 852, 356, 52, SNOW_SHADE)          # ground shadow

    # antlers first (behind the head), big and unmistakable
    for pts, wdt in (
        ([(318, 492), (372, 396), (408, 292)], 26),
        ([(366, 410), (438, 356)], 18),
        ([(390, 344), (472, 318)], 16),
        ([(344, 448), (428, 430)], 16),
        ([(238, 486), (206, 386), (190, 282)], 26),
        ([(210, 400), (140, 348)], 18),
        ([(198, 338), (122, 316)], 16),
        ([(222, 442), (146, 428)], 16),
    ):
        polyline(pts, wdt + 9, INK)
        polyline(pts, wdt, (216, 178, 128))

    # gift-box pillow the head is resting on
    gift(78, 688, 296, 840, RED, GOLD)
    ellipse(187, 688, 109, 20, (226, 84, 84))

    # far legs, tucked
    line((620, 786), (742, 830), 56, BROWN_DARK)
    rot_ellipse(764, 836, 40, 24, 12, INK)
    line((356, 792), (262, 838), 54, BROWN_DARK)
    rot_ellipse(238, 844, 40, 24, -10, INK)

    # body: one big plump loaf
    rot_ellipse(486, 676, 292, 158, -4, BROWN, INK, 7)
    rot_ellipse(506, 736, 214, 96, -4, TAN)          # belly
    arc(656, 672, 118, 126, -70, 96, 8, BROWN_DARK)  # haunch crease
    # fluffy tail poking up at the back
    rot_ellipse(768, 566, 38, 56, 32, CREAM, INK, 6)
    rot_ellipse(756, 584, 24, 38, 32, TAN)
    # back spots
    for sx, sy, sr in ((520, 586, 17), (596, 560, 13), (452, 566, 12), (648, 612, 12)):
        ellipse(sx, sy, sr, sr * 0.7, (196, 138, 92))

    # near legs stretched out in total surrender
    line((352, 776), (196, 846), 62, BROWN)
    line((352, 776), (196, 846), 62, BROWN)
    rot_ellipse(168, 854, 46, 27, -16, INK)
    line((636, 792), (806, 852), 64, BROWN)
    rot_ellipse(838, 858, 48, 28, 14, INK)
    # hoof shine
    ellipse(156, 844, 12, 7, (110, 96, 110))
    ellipse(826, 848, 12, 7, (110, 96, 110))

    # neck + head resting sideways on the gift
    polygon([(330, 560), (238, 540), (216, 668), (330, 730), (392, 650)], BROWN)
    rot_ellipse(268, 606, 132, 112, -14, BROWN, INK, 7)
    # droopy ear flopped over
    rot_ellipse(386, 596, 64, 30, 52, BROWN_DARK, INK, 6)
    rot_ellipse(388, 598, 42, 17, 52, PINK)
    # muzzle + big red nose with a snore bubble
    rot_ellipse(172, 652, 82, 58, -10, TAN, INK, 6)
    ellipse(104, 628, 34, 32, RED, INK, 6)
    ellipse(92, 616, 12, 9, (255, 170, 160))
    arc(168, 682, 34, 20, 20, 130, 7, INK)           # contented mouth
    ellipse(238, 668, 26, 17, PINK)                  # blush cheek
    ellipse_blend(66, 596, 30, 30, (210, 232, 255), 0.55)   # snore bubble
    arc(66, 596, 30, 30, 0, 360, 5, (190, 216, 248))

    # Santa hat slipped right down over the eyes
    polygon([(150, 566), (196, 452), (322, 442), (388, 512),
             (430, 576), (382, 602), (356, 548), (250, 520)], RED, INK, 6)
    line((142, 574), (372, 516), 44, CREAM)          # white brim over the eyes
    line((142, 574), (372, 516), 44, CREAM)
    ellipse(408, 556, 36, 36, CREAM, INK, 6)         # pompom dangling by the cheek
    ellipse(394, 542, 13, 10, (255, 255, 255))
    arc(262, 592, 30, 18, 15, 165, 8, INK)           # closed eye peeking under brim

    # ---- harness: HALF on ----
    # chest strap buckled on, with bells
    bezier((392, 548), (352, 648), (348, 740), (392, 824), 36, RED)
    bezier((392, 548), (352, 648), (348, 740), (392, 824), 36, RED)
    for bx, by in ((368, 610), (356, 682), (366, 752)):
        bell(bx, by, 19)
    # second strap slipped off the shoulder, dangling loose in the snow,
    # buckle unfastened at the end
    bezier((430, 586), (520, 800), (600, 884), (716, 866), 24, RED_DARK)
    bezier((430, 586), (520, 800), (600, 884), (716, 866), 24, RED_DARK)
    bell(520, 806, 17)
    bell(626, 874, 17)
    rrect(706, 842, 762, 886, 9, GOLD, INK, 5)       # loose buckle
    rrect(722, 854, 746, 874, 5, SNOW)
    # strap across the back hanging open, ends apart
    bezier((560, 540), (600, 620), (606, 690), (588, 756), 26, RED)
    bell(590, 762, 18)
    # one rein still clipped on, sagging slack over the back to the sleigh:
    # connected, but nobody is pulling anything anywhere
    bezier((398, 566), (500, 500), (574, 506), (640, 532), 11, RED_DARK)
    ellipse(640, 532, 13, 13, GOLD, INK, 4)

    # half-eaten carrot abandoned by the front hoof
    polygon([(38, 922), (124, 904), (128, 928), (56, 948)], (240, 128, 44), INK, 5)
    line((124, 916), (162, 890), 10, GREEN)
    line((126, 922), (172, 912), 10, GREEN)
    arc(70, 928, 16, 12, 300, 60, 6, (196, 92, 30))

    # sleep bubbles drifting up from the hat
    for bx, by, br in ((168, 408, 16), (122, 342, 24), (92, 262, 35)):
        ellipse_blend(bx, by, br, br, (205, 228, 255), 0.5)
        arc(bx, by, br, br, 0, 360, 6, (190, 216, 248))
        ellipse(bx - br * 0.35, by - br * 0.4, br * 0.26, br * 0.18, CREAM)

    # falling snow + sparkles
    for _ in range(110):
        x, y = rng.uniform(6, 1018), rng.uniform(6, 1000)
        r = rng.choice((3, 4, 5, 6))
        ellipse_blend(x, y, r, r, (255, 255, 255), 0.75)
    for sx, sy in ((120, 962), (430, 940), (700, 958), (920, 884), (316, 902)):
        polygon([(sx, sy - 15), (sx + 4, sy - 4), (sx + 15, sy), (sx + 4, sy + 4),
                 (sx, sy + 15), (sx - 4, sy + 4), (sx - 15, sy), (sx - 4, sy - 4)],
                (255, 255, 255))


def encode_png():
    """Box-downsample SSx and encode a 1024x1024 RGB PNG."""
    out_w, out_h = W // SS, H // SS
    raw = bytearray()
    for y in range(out_h):
        raw.append(0)
        for x in range(out_w):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", out_w, out_h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = encode_png()
    for path in ("/output/entry.png", "output/entry.png"):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            return
        except OSError:
            continue
    raise OSError("no writable output path")


if __name__ == "__main__":
    main()
