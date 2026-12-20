#!/usr/bin/env python3
"""Santa's reindeer caught napping -- v2, stdlib raster, wordless gag.

Staging is deliberately separated so the joke reads at thumbnail size:
the reindeer sprawls asleep in the left foreground (head on a gift-box
pillow, Santa hat slipped over one eye, tongue out), ONE bell strap is
buckled round its chest while the SECOND strap lies unbuckled in the
snow in front of it, reins sag slack to the snow, and Santa sits in the
loaded sleigh at right, arms crossed, boot tapping, staring at it.
Rendered supersampled, box-downsampled to 1024x1024 PNG via zlib.
"""
import math
import os
import random
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS
px = bytearray(W * H * 3)

INK = (43, 26, 46)
SKY_TOP = (14, 22, 58)
SKY_LOW = (44, 74, 122)
MOON = (255, 240, 196)
SNOW = (236, 243, 255)
SNOW_SHADE = (178, 200, 234)
PINE = (18, 64, 66)
PINE_DARK = (11, 44, 52)
BROWN = (160, 94, 52)
BROWN_DARK = (124, 68, 38)
TAN = (236, 196, 150)
CREAM = (255, 246, 226)
RED = (205, 36, 48)
RED_DARK = (150, 24, 40)
GOLD = (246, 186, 66)
GOLD_DARK = (198, 134, 32)
GREEN = (32, 124, 80)
TEAL = (24, 138, 150)
PINK = (246, 150, 152)
SKIN = (250, 205, 170)
ANTLER = (218, 180, 130)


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


def polygon(pts, col, outline=None, ow=5):
    spts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in spts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(spts)
        for i in range(n):
            x0, y0 = spts[i]
            x1, y1 = spts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], col)
    if outline is not None:
        for i in range(len(pts)):
            line(pts[i], pts[(i + 1) % len(pts)], ow, outline)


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


def line(p0, p1, width, col):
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


def bezier(p0, p1, p2, p3, width, col, steps=44):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    polyline(pts, width, col)
    return pts


def arc(cx, cy, rx, ry, a0, a1, width, col):
    pts = []
    for i in range(37):
        t = math.radians(a0 + (a1 - a0) * i / 36)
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


def bell(cx, cy, r=18):
    ellipse(cx, cy, r, r, GOLD, INK, 4)
    arc(cx, cy + 2, r * 0.62, r * 0.62, 25, 155, 4, GOLD_DARK)
    ellipse(cx - r * 0.35, cy - r * 0.4, r * 0.28, r * 0.2, CREAM)


def gift(x0, y0, x1, y1, col, ribbon):
    rrect(x0, y0, x1, y1, 10, col, INK, 5)
    rect((x0 + x1) / 2 - 11, y0, (x0 + x1) / 2 + 11, y1, ribbon)
    rect(x0, (y0 + y1) / 2 - 11, x1, (y0 + y1) / 2 + 11, ribbon)
    rot_ellipse((x0 + x1) / 2 - 24, y0 - 12, 26, 14, -30, ribbon, INK, 4)
    rot_ellipse((x0 + x1) / 2 + 24, y0 - 12, 26, 14, 30, ribbon, INK, 4)
    ellipse((x0 + x1) / 2, y0 - 8, 11, 11, ribbon, INK, 4)


def pine(cx, base, h, col):
    rect(cx - 8, base - h * 0.12, cx + 8, base, (74, 48, 34))
    for wfrac, yfrac in ((0.52, 0.10), (0.42, 0.36), (0.30, 0.60)):
        w = h * wfrac
        polygon([(cx - w / 2, base - h * yfrac), (cx + w / 2, base - h * yfrac),
                 (cx, base - h * (yfrac + 0.42))], col)
    ellipse(cx, base - h * 1.02, 7, 7, GOLD)


def draw_santa_seated():
    # torso behind sleigh hull, arms crossed, staring left at reindeer
    rot_ellipse(812, 478, 92, 104, 0, RED, INK, 6)
    rect(800, 392, 824, 560, CREAM)                      # fur trim
    # beard: big white mass over chest
    polygon([(756, 372), (868, 372), (856, 478), (812, 528), (768, 478)], CREAM, INK, 5)
    ellipse(812, 382, 62, 58, CREAM)
    # face
    ellipse(812, 348, 56, 52, SKIN, INK, 5)
    ellipse(788, 366, 15, 11, PINK)
    ellipse(838, 366, 15, 11, PINK)
    ellipse(812, 362, 13, 11, (242, 150, 130), INK, 3)   # nose
    # eyes glancing left, one eyebrow raised: caught you
    ellipse(790, 350, 11, 13, CREAM)
    ellipse(830, 350, 11, 13, CREAM)
    ellipse(784, 352, 6, 7, INK)
    ellipse(824, 352, 6, 7, INK)
    line((776, 324), (800, 318), 8, CREAM)
    line((818, 330), (844, 332), 8, CREAM)
    arc(812, 386, 20, 12, 200, 340, 6, INK)              # flat unimpressed mouth in beard
    # hat flopped to his right
    polygon([(758, 322), (866, 322), (900, 238), (812, 262), (764, 282)], RED, INK, 6)
    bezier((866, 322), (918, 300), (930, 252), (904, 228), 44, RED)
    bezier((866, 322), (918, 300), (930, 252), (904, 228), 44, RED)
    ellipse(902, 224, 26, 26, CREAM, INK, 5)
    rrect(750, 306, 874, 340, 16, CREAM, INK, 5)
    # arms crossed over beard/torso
    line((742, 452), (862, 512), 46, RED_DARK)
    line((742, 452), (862, 512), 34, RED)
    line((876, 448), (756, 516), 46, RED_DARK)
    line((876, 448), (756, 516), 34, RED)
    ellipse(862, 512, 29, 24, CREAM, INK, 4)             # cuffs
    ellipse(756, 516, 29, 24, CREAM, INK, 4)
    ellipse(882, 524, 25, 21, GREEN, INK, 4)             # mittens
    ellipse(736, 528, 25, 21, GREEN, INK, 4)


def draw_sleigh():
    # gifts + sack at the back (right)
    gift(888, 368, 976, 472, TEAL, GOLD)
    rot_ellipse(902, 500, 82, 76, -6, (122, 40, 58), INK, 6)
    gift(668, 388, 756, 482, GREEN, GOLD)
    draw_santa_seated()
    # hull: clear sleigh profile, high curled front at left
    polygon([(626, 500), (700, 540), (968, 540), (986, 578),
              (948, 652), (700, 652), (640, 596)], RED, INK, 7)
    polygon([(640, 566), (972, 566), (948, 652), (700, 652), (652, 600)], RED_DARK)
    line((634, 540), (974, 540), 14, GOLD)
    bezier((626, 500), (600, 470), (606, 432), (644, 424), 20, GOLD)
    ellipse(650, 424, 17, 17, GOLD, INK, 4)
    for i, bx in enumerate(range(700, 951, 50)):
        ellipse(bx, 606, 10, 12, [GOLD, (120, 220, 160), (255, 120, 120), (130, 190, 255)][i % 4], INK, 3)
    # runners + struts, fully visible below hull
    for sx in (692, 800, 908):
        line((sx, 650), (sx - 10, 700), 12, GOLD_DARK)
    bezier((622, 706), (790, 726), (944, 716), (988, 668), 14, GOLD)
    bezier((988, 668), (1002, 642), (990, 618), (966, 620), 14, GOLD)
    # lantern at front, lit and waiting
    ellipse_blend(612, 486, 58, 58, (255, 196, 92), 0.14)
    line((648, 452), (612, 446), 8, INK)
    rrect(588, 446, 636, 516, 12, (70, 48, 40), INK, 5)
    rrect(598, 458, 626, 504, 8, (255, 214, 110))
    ellipse(612, 482, 10, 16, (255, 160, 60))
    # Santa's crossed arms and glare carry the waiting; no boot:
    # every boot placement collided with the reindeer's tail/hull.



def draw_reindeer():
    ellipse(348, 884, 330, 50, SNOW_SHADE)
    # antlers behind head, branched and unmistakable
    for pts, wdt in (
        ([(252, 548), (286, 442), (306, 338)], 27),
        ([(282, 452), (352, 402)], 19),
        ([(296, 392), (370, 362)], 17),
        ([(268, 498), (340, 478)], 17),
        ([(168, 540), (138, 438), (124, 336)], 27),
        ([(140, 446), (72, 398)], 19),
        ([(130, 392), (58, 364)], 17),
        ([(154, 494), (84, 476)], 17),
    ):
        polyline(pts, wdt + 10, INK)
        polyline(pts, wdt, ANTLER)
    # gift-box pillow under the head, big enough to read as a pillow
    gift(28, 716, 286, 892, TEAL, GOLD)
    ellipse(157, 716, 129, 22, (64, 170, 180))
    # far legs tucked behind body
    line((500, 806), (624, 856), 56, BROWN_DARK)
    rot_ellipse(648, 862, 42, 25, 12, INK)
    line((300, 820), (196, 872), 54, BROWN_DARK)
    rot_ellipse(172, 878, 42, 25, -10, INK)
    # body: one big plump loaf, left foreground
    rot_ellipse(386, 724, 272, 156, -4, BROWN, INK, 7)
    rot_ellipse(404, 788, 200, 92, -4, TAN)
    arc(540, 720, 104, 116, -70, 96, 8, BROWN_DARK)
    for sx, sy, sr in ((452, 640, 17), (528, 676, 14), (402, 668, 12), (574, 628, 12)):
        ellipse(sx, sy, sr, sr * 0.7, (196, 132, 84))
    rot_ellipse(646, 624, 36, 54, 34, CREAM, INK, 6)     # tail
    rot_ellipse(634, 642, 22, 36, 34, TAN)
    # near legs sprawled: front stretched out, hind kicked loose
    line((292, 826), (132, 900), 62, BROWN)
    rot_ellipse(104, 908, 46, 27, -8, INK)
    line((520, 824), (660, 892), 62, BROWN)
    rot_ellipse(690, 900, 46, 27, 10, INK)
    # head resting sideways on the pillow
    rot_ellipse(196, 636, 138, 102, -12, BROWN, INK, 7)
    rot_ellipse(108, 676, 84, 58, -10, TAN)              # muzzle
    ellipse(40, 652, 30, 27, RED, INK, 6)                # glowing nose
    ellipse(30, 642, 10, 8, (255, 170, 170))
    rot_ellipse(306, 596, 34, 52, 36, BROWN, INK, 6)     # ear
    rot_ellipse(302, 602, 18, 34, 36, PINK)
    arc(196, 626, 34, 24, 15, 165, 9, INK)               # closed sleeping eye
    ellipse(168, 690, 26, 17, PINK)                      # cheek
    arc(104, 706, 30, 20, 20, 150, 7, INK)               # contented mouth
    rot_ellipse(132, 730, 17, 26, 18, PINK, INK, 4)      # tongue lolling out
    # Santa hat slipped down over the top of the head
    polygon([(118, 566), (300, 520), (338, 596), (150, 640)], RED, INK, 6)
    bezier((300, 520), (368, 520), (392, 574), (366, 616), 40, RED)
    ellipse(362, 624, 27, 27, CREAM, INK, 5)
    line((112, 604), (330, 552), 42, CREAM)
    # ---- harness HALF on, unmistakable ----
    # strap 1: buckled round the chest, bells on
    bezier((330, 586), (366, 690), (362, 800), (330, 872), 40, RED_DARK)
    bezier((330, 586), (366, 690), (362, 800), (330, 872), 28, RED)
    for bx, by in ((348, 650), (360, 730), (348, 810)):
        bell(bx, by, 20)
    rrect(306, 852, 356, 892, 9, GOLD, INK, 5)           # closed buckle
    rrect(320, 864, 342, 882, 5, RED_DARK)
    # strap 2: NOT on -- lying unbuckled in the snow in front, ends apart
    bezier((408, 940), (500, 896), (596, 900), (648, 946), 34, RED_DARK)
    bezier((408, 940), (500, 896), (596, 900), (648, 946), 23, RED)
    for bx, by in ((470, 918), (548, 912)):
        bell(bx, by, 19)
    rrect(646, 928, 702, 968, 9, GOLD, INK, 5)           # open buckle, apart
    rrect(662, 940, 688, 958, 5, SNOW)
    ellipse(398, 942, 16, 16, GOLD, INK, 4)              # loose ring at other end
    # (no third strap: one buckled on the chest, one off in the snow --
    # that contrast alone must carry "harness half on" at a glance)
    # sleep bubbles from the nose
    for bx, by, br in ((26, 586, 15), (52, 524, 22), (92, 452, 31)):
        ellipse_blend(bx, by, br, br, (205, 228, 255), 0.45)
        arc(bx, by, br, br, 0, 360, 6, (190, 216, 248))
        ellipse(bx - br * 0.35, by - br * 0.4, br * 0.26, br * 0.18, CREAM)


def draw_alarm():
    # ringing alarm clock ignored in the snow
    ellipse(128, 946, 58, 54, CREAM, INK, 7)
    ellipse(128, 946, 44, 40, (255, 252, 240))
    line((128, 946), (128, 916), 8, INK)
    line((128, 946), (152, 958), 8, INK)
    ellipse(128, 946, 7, 7, RED)
    rot_ellipse(84, 892, 26, 16, -35, GOLD, INK, 5)
    rot_ellipse(172, 892, 26, 16, 35, GOLD, INK, 5)
    line((96, 994), (82, 1016), 10, INK)
    line((160, 994), (174, 1016), 10, INK)
    arc(128, 946, 84, 78, 200, 250, 7, GOLD)
    arc(128, 946, 84, 78, 290, 340, 7, GOLD)
    arc(128, 946, 106, 98, 205, 245, 7, (255, 214, 110))
    arc(128, 946, 106, 98, 295, 335, 7, (255, 214, 110))


def draw():
    rng = random.Random(20261224)
    for y in range(H):
        t = min(1.0, (y / SS) / 700)
        col = tuple(int(SKY_TOP[i] + (SKY_LOW[i] - SKY_TOP[i]) * t) for i in range(3))
        _span(y, 0, W - 1, col)
    for _ in range(80):
        ellipse(rng.uniform(10, 1014), rng.uniform(10, 520),
                rng.choice((2, 2, 3)), rng.choice((2, 2, 3)), (255, 248, 220))
    # crescent moon top-left, sleepy
    ellipse_blend(112, 104, 82, 82, (255, 226, 150), 0.08)
    ellipse(112, 104, 54, 54, MOON, INK, 5)
    ellipse(140, 88, 46, 46, SKY_TOP)
    pine(36, 706, 280, PINE_DARK)
    pine(986, 712, 320, PINE_DARK)
    pine(920, 700, 200, PINE)
    polygon([(-10, 700), (200, 672), (470, 662), (740, 660),
             (920, 672), (1034, 696), (1034, 1034), (-10, 1034)], SNOW)
    ellipse(240, 962, 260, 44, (216, 230, 250))
    ellipse(830, 968, 250, 46, (216, 230, 250))
    # sleigh first (right), then slack reins, then reindeer foreground
    draw_sleigh()
    # slack reins sagging right down to the snow in the gap between
    # reindeer and sleigh: nobody is pulling. Drawn before the reindeer
    # so they never stripe across its belly like another strap.
    bezier((368, 648), (500, 826), (586, 852), (656, 562), 9, (110, 30, 44))
    bezier((372, 700), (512, 872), (596, 892), (662, 606), 9, RED_DARK)
    draw_reindeer()
    bezier((366, 618), (470, 664), (560, 640), (638, 548), 9, (110, 30, 44))
    ellipse(638, 548, 13, 13, GOLD, INK, 4)
    draw_alarm()  # ringing alarm clock, completely ignored
    for _ in range(60):
        r = rng.choice((3, 4, 5))
        ellipse_blend(rng.uniform(6, 1018), rng.uniform(6, 1000), r, r, (255, 255, 255), 0.7)


def encode_png():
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
    assert len(data) <= 1024 * 1024
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    paths = ([os.path.join(out_dir, "entry.png")] if out_dir
             else ["/output/entry.png", "output/entry.png"])
    for path in paths:
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            return
        except OSError:
            continue
    raise OSError("no writable output path")


if __name__ == "__main__":
    main()
