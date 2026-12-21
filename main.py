import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
rng = random.Random(20261221)
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, color, alpha=255):
    if x < 0 or y < 0 or x >= W or y >= H or alpha <= 0:
        return
    i = (y * W + x) * 3
    if alpha >= 255:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
    else:
        a = alpha / 255.0
        buf[i] = clamp(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * (1 - a) + color[2] * a)


def shade(color, f):
    return (clamp(color[0] * f), clamp(color[1] * f), clamp(color[2] * f))


def mix(a, b, t):
    return tuple(clamp(a[i] * (1 - t) + b[i] * t) for i in range(3))


def vgrad(y0, y1, top, bottom):
    for y in range(max(0, y0), min(H, y1)):
        t = (y - y0) / max(1, y1 - y0)
        c = mix(top, bottom, t)
        row = bytes(c) * W
        start = y * W * 3
        buf[start:start + W * 3] = row


def ellipse(cx, cy, rx, ry, color, alpha=255, dark=0.0):
    x0 = max(0, int(cx - rx))
    x1 = min(W - 1, int(cx + rx))
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        ny = (y - cy) / ry
        if ny * ny >= 1:
            continue
        span = rx * math.sqrt(1 - ny * ny)
        xa = max(x0, int(cx - span))
        xb = min(x1, int(cx + span))
        for x in range(xa, xb + 1):
            nx = (x - cx) / rx
            f = 1.0 - dark * (0.55 * (nx * 0.5 + 0.5) + 0.45 * (ny * 0.5 + 0.5))
            blend(x, y, shade(color, f), alpha)


def polygon(points, color, alpha=255, dark=0.0):
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            xa = max(0, int(nodes[k]))
            xb = min(W - 1, int(nodes[k + 1]))
            for x in range(xa, xb + 1):
                f = 1.0 - dark * (0.5 * x / W + 0.5 * y / H)
                blend(x, y, shade(color, f), alpha)


def stamp(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist))
    r = max(0.6, width / 2)
    for s in range(steps + 1):
        t = s / steps
        x = x1 + (x2 - x1) * t
        y = y1 + (y2 - y1) * t
        if width <= 3:
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    if dx * dx + dy * dy <= (width / 2 + 0.4) ** 2:
                        blend(int(x) + dx, int(y) + dy, color, alpha)
        else:
            stamp(x, y, r, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1],
             width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255):
    steps = 48
    prev = None
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, color, alpha)
        prev = p


def speckle(cx, cy, rx, ry, count, colors, alpha=90, size=2):
    for _ in range(count):
        a = rng.uniform(0, math.tau)
        r = math.sqrt(rng.random())
        x = int(cx + rx * r * math.cos(a))
        y = int(cy + ry * r * math.sin(a))
        c = rng.choice(colors)
        for dy in range(size):
            for dx in range(size):
                blend(x + dx, y + dy, c, alpha)


def cloud(cx, cy, scale, base, light, dark_c):
    puffs = [(-150, 18, 105, 52), (-82, -28, 105, 72), (0, -48, 125, 82),
             (88, -30, 112, 74), (158, 16, 100, 50), (-35, 28, 130, 55),
             (72, 30, 125, 54)]
    for dx, dy, rx, ry in puffs:
        ellipse(cx + dx * scale, cy + dy * scale + 10 * scale,
                rx * scale, ry * scale, dark_c, 235, 0.22)
    for dx, dy, rx, ry in puffs:
        ellipse(cx + dx * scale, cy + dy * scale, rx * scale, ry * scale,
                base, 242, 0.28)
    for dx, dy, rx, ry in puffs[:5]:
        ellipse(cx + (dx - 24) * scale, cy + (dy - 26) * scale,
                rx * 0.55 * scale, ry * 0.48 * scale, light, 150, 0.1)
    speckle(cx, cy, 230 * scale, 78 * scale, int(420 * scale),
            [light, dark_c, base], 55, 2)


def pin(x, y, color=(245, 190, 70)):
    polygon([(x - 6, y - 18), (x + 6, y - 18), (x + 4, y + 22),
             (x - 4, y + 22)], color, 255, 0.25)
    line(x, y - 14, x, y + 18, 3, shade(color, 0.62))


def folds(x0, x1, y0, y1, count, color, alpha=62):
    for i in range(count):
        x = x0 + (x1 - x0) * (i + 0.5) / count
        sway = rng.uniform(-9, 9)
        polyline([(x, y0), (x + sway, (y0 + y1) / 2), (x - sway * 0.5, y1)],
                 5, color, alpha)
        polyline([(x + 7, y0 + 8), (x + 7 + sway, (y0 + y1) / 2),
                  (x + 7 - sway * 0.5, y1 - 6)], 3, (255, 255, 255), 55)


def wet_spots(x0, x1, y0, y1, count):
    for _ in range(count):
        cx = rng.uniform(x0, x1)
        cy = rng.uniform(y0, y1)
        rx = rng.uniform(14, 46)
        ry = rng.uniform(9, 30)
        ellipse(cx, cy, rx, ry, (112, 150, 180), rng.randint(34, 78), 0.12)
        ellipse(cx - rx * 0.25, cy - ry * 0.3, rx * 0.45, ry * 0.4,
                (170, 205, 228), 42)


def shirt(x, y, w, h, color, stripe=None):
    polygon([(x + 28, y), (x + w - 28, y), (x + w + 28, y + 48),
             (x + w - 8, y + 92), (x + w - 18, y + h),
             (x + 18, y + h + 8), (x + 8, y + 92), (x - 28, y + 48)],
            color, 255, 0.3)
    ellipse(x + w / 2, y + 4, 34, 17, (135, 190, 215), 255, 0.1)
    arc(x + w / 2, y + 2, 36, 19, 0.15, math.pi - 0.15, 6,
        shade(color, 0.65))
    if stripe:
        for yy in range(int(y + 58), int(y + h - 18), 42):
            polygon([(x + 14, yy), (x + w - 14, yy - 5),
                     (x + w - 16, yy + 13), (x + 16, yy + 18)], stripe, 205)
    folds(x + 24, x + w - 24, y + 34, y + h - 8, 5, shade(color, 0.58))
    line(x + 18, y + h + 4, x + w - 18, y + h - 4, 5, shade(color, 0.62), 170)
    speckle(x + w / 2, y + h / 2, w / 2, h / 2, 260,
            [shade(color, 0.8), shade(color, 1.14)], 42, 2)
    pin(x + 38, y - 2)
    pin(x + w - 38, y - 2)


def drop(cx, cy, s, alpha=205):
    polygon([(cx, cy - 34 * s), (cx + 17 * s, cy + 8 * s),
             (cx + 12 * s, cy + 28 * s), (cx - 12 * s, cy + 28 * s),
             (cx - 17 * s, cy + 8 * s)], (92, 168, 220), alpha, 0.18)
    ellipse(cx, cy + 16 * s, 15 * s, 15 * s, (92, 168, 220), alpha, 0.2)
    ellipse(cx - 6 * s, cy + 12 * s, 5 * s, 9 * s, (225, 246, 255), 190)
    arc(cx, cy + 17 * s, 13 * s, 13 * s, 0.3, 2.2, max(2, int(3 * s)),
        (205, 240, 255), 150)


def splash(cx, cy, s=1.0):
    for ang in (-2.7, -2.1, -1.55, -1.0, -0.45):
        x2 = cx + math.cos(ang) * 30 * s
        y2 = cy + math.sin(ang) * 24 * s
        line(cx, cy, x2, y2, 4, (190, 230, 250), 205)
        stamp(x2, y2, 4.5 * s, (215, 244, 255), 220)
    ellipse(cx, cy + 3, 24 * s, 6 * s, (170, 220, 245), 130)


def draw():
    vgrad(0, 760, (92, 174, 222), (214, 240, 226))
    # low sun, still shining on the left half of the yard
    for i in range(12):
        a = i * math.tau / 12 + 0.2
        line(132 + math.cos(a) * 76, 138 + math.sin(a) * 76,
             132 + math.cos(a) * 112, 138 + math.sin(a) * 112,
             9, (255, 205, 74), 175)
    ellipse(132, 138, 68, 68, (255, 205, 74), 255, 0.18)
    ellipse(112, 116, 42, 36, (255, 231, 145), 190)
    cloud(255, 205, 0.52, (244, 250, 252), (255, 255, 255), (176, 205, 220))
    cloud(105, 350, 0.38, (240, 248, 250), (255, 255, 255), (170, 200, 216))

    # distant fence and rooftops
    for x in range(-20, 1040, 72):
        polygon([(x, 646), (x + 34, 622), (x + 68, 646), (x + 68, 770),
                  (x, 770)], (154, 116, 82), 255, 0.28)
        line(x + 34, 632, x + 34, 762, 4, (112, 80, 55), 150)
    line(0, 690, W, 682, 10, (122, 88, 60), 210)
    line(0, 742, W, 736, 10, (122, 88, 60), 210)
    polygon([(28, 626), (150, 548), (278, 626)], (176, 92, 72), 255, 0.25)
    polygon([(62, 626), (248, 626), (248, 700), (62, 700)],
            (246, 220, 178), 255, 0.2)
    line(322, 660, 318, 760, 22, (104, 72, 48))
    for cx, cy, rx, ry in [(322, 612, 76, 96), (272, 586, 54, 62),
                           (372, 590, 56, 66), (322, 540, 62, 58),
                           (292, 650, 58, 54), (356, 652, 56, 52)]:
        ellipse(cx, cy, rx, ry, (74, 138, 82), 255, 0.3)
        ellipse(cx - 16, cy - 20, rx * 0.55, ry * 0.5, (112, 182, 100), 175)
    speckle(322, 612, 84, 100, 900, [(48, 104, 58), (132, 198, 112),
                                      (170, 220, 130)], 85, 3)

    vgrad(742, H, (104, 178, 84), (48, 118, 58))
    ellipse(500, 790, 560, 54, (132, 198, 96), 110)
    for _ in range(1500):
        x = rng.randint(0, W - 1)
        y = rng.randint(752, H - 4)
        lean = rng.randint(-7, 7)
        hgt = rng.randint(12, 34)
        c = rng.choice([(58, 140, 62), (92, 184, 82), (132, 208, 104),
                        (42, 112, 54)])
        line(x, y, x + lean, y - hgt, 3, c, 190)
    for _ in range(90):
        x = rng.randint(8, W - 8)
        y = rng.randint(790, H - 10)
        c = rng.choice([(255, 225, 92), (255, 255, 255), (244, 150, 178)])
        stamp(x, y, rng.uniform(3, 6), c, 225)
        stamp(x, y, 2, (240, 160, 50), 255)

    # stepping stones and the first puddle, only on the rainy side
    for cx, cy, rx in [(210, 930, 82), (360, 966, 96), (520, 934, 78)]:
        ellipse(cx, cy, rx, 24, (178, 178, 164), 255, 0.3)
        speckle(cx, cy, rx, 22, 150, [(140, 142, 132), (205, 205, 190)], 70, 2)
    ellipse(690, 962, 150, 34, (105, 170, 205), 205, 0.12)
    ellipse(650, 952, 92, 18, (180, 222, 240), 130)
    for cx, cy, rx in [(620, 960, 34), (712, 970, 46), (782, 954, 28)]:
        arc(cx, cy, rx, rx * 0.28, 0, math.tau, 3, (220, 244, 255), 165)

    # poles and sagging line
    line(92, 292, 78, 790, 17, (104, 72, 48))
    line(938, 262, 954, 790, 17, (104, 72, 48))
    line(92, 292, 78, 790, 5, (150, 108, 72), 170)
    line(938, 262, 954, 790, 5, (150, 108, 72), 170)
    ellipse(505, 806, 455, 34, (38, 92, 48), 92)
    sag = [(92 + i * 42.3, 292 - i * 1.5 + math.sin(i / 20 * math.pi) * 30)
           for i in range(21)]
    polyline([(x, y + 5) for x, y in sag], 6, (70, 82, 92), 130)
    polyline(sag, 5, (245, 248, 248), 255)

    # the wash, left to right: dry, then suddenly not
    shirt(150, 318, 138, 196, (224, 74, 66), (255, 238, 214))
    polygon([(330, 322), (408, 322), (452, 548), (292, 548)],
            (246, 184, 52), 255, 0.3)
    polygon([(330, 322), (408, 322), (420, 398), (318, 398)],
            (238, 128, 66), 255, 0.22)
    for cx, cy in [(350, 452), (398, 486), (338, 516), (420, 430)]:
        stamp(cx, cy, 13, (255, 246, 214), 215)
        stamp(cx, cy, 6, (224, 96, 70), 230)
    folds(318, 428, 340, 540, 5, (176, 116, 34))
    pin(340, 320)
    pin(400, 320)

    polygon([(478, 314), (586, 308), (578, 462), (548, 462),
             (534, 392), (518, 462), (486, 462)], (62, 104, 168), 255, 0.3)
    polygon([(478, 314), (586, 308), (584, 356), (480, 360)],
            (48, 82, 138), 255, 0.2)
    for x in (500, 532, 562):
        line(x, 366, x - 4, 452, 5, (36, 66, 112), 150)
    line(486, 456, 518, 456, 7, (150, 190, 230), 190)
    line(546, 456, 578, 456, 7, (150, 190, 230), 190)
    arc(502, 362, 20, 24, 0.2, 2.6, 5, (150, 190, 230), 200)
    arc(564, 360, 20, 24, 0.5, 2.9, 5, (150, 190, 230), 200)
    stamp(532, 338, 7, (220, 190, 110))
    wet_spots(492, 572, 330, 450, 7)
    pin(496, 312)
    pin(570, 306)

    sheet = [(612, 306), (764, 296), (758, 430), (742, 552),
             (686, 536), (634, 556), (618, 438)]
    polygon(sheet, (250, 250, 244), 255, 0.24)
    folds(634, 742, 322, 536, 6, (176, 190, 202))
    wet_spots(632, 748, 318, 530, 13)
    for x in (646, 692, 734):
        line(x, 548, x, 584, 4, (130, 190, 225), 210)
        drop(x, 596, 0.42, 215)
    pin(632, 304)
    pin(744, 294)

    # last small shirt, the one still being pinned
    shirt(782, 288, 104, 132, (238, 128, 170), (255, 255, 255))
    wet_spots(796, 872, 306, 404, 9)

    # storm cloud parked exactly over the line, looking pleased
    cloud(690, 128, 1.48, (96, 112, 132), (154, 172, 192), (52, 64, 84))
    cloud(455, 92, 0.95, (112, 128, 148), (168, 184, 200), (66, 80, 100))
    cloud(905, 84, 0.9, (88, 104, 126), (146, 164, 184), (48, 60, 80))
    ellipse(640, 142, 27, 31, (245, 248, 250), 255)
    ellipse(724, 142, 27, 31, (245, 248, 250), 255)
    ellipse(632, 156, 11, 13, (28, 36, 48), 255)
    ellipse(716, 156, 11, 13, (28, 36, 48), 255)
    stamp(628, 150, 4, (255, 255, 255))
    stamp(712, 150, 4, (255, 255, 255))
    arc(682, 178, 48, 28, 0.25, 2.45, 8, (34, 44, 60), 235)
    line(606, 104, 656, 118, 9, (44, 56, 74), 230)
    line(758, 104, 708, 118, 9, (44, 56, 74), 230)

    # owner, caught mid-pin
    ellipse(806, 1002, 150, 30, (34, 84, 44), 105)
    polygon([(724, 1024), (742, 742), (800, 690), (884, 700),
             (926, 1024)], (34, 132, 140), 255, 0.3)
    polygon([(762, 1024), (776, 782), (814, 748), (862, 758),
             (884, 1024)], (250, 238, 210), 255, 0.24)
    folds(788, 866, 790, 1008, 4, (202, 184, 150), 80)
    polygon([(776, 884), (868, 884), (862, 966), (784, 966)],
            (238, 214, 172), 255, 0.2)
    line(776, 884, 868, 884, 6, (190, 160, 116), 200)
    speckle(822, 880, 78, 150, 420, [(24, 104, 114), (64, 162, 166)], 55, 2)

    line(756, 752, 664, 716, 42, (34, 132, 140))
    line(664, 716, 648, 618, 34, (242, 178, 138))
    ellipse(648, 606, 24, 28, (242, 178, 138), 255, 0.22)
    for dx in (-12, -3, 7):
        line(648 + dx, 590, 646 + dx, 562, 8, (242, 178, 138))
    pin(650, 548)
    line(880, 744, 912, 560, 44, (34, 132, 140))
    line(912, 560, 884, 386, 34, (242, 178, 138))
    ellipse(882, 374, 25, 30, (242, 178, 138), 255, 0.22)
    for dx in (-14, -4, 7, 16):
        line(882 + dx, 356, 880 + dx, 326, 9, (242, 178, 138))
    pin(876, 306)

    ellipse(812, 690, 34, 42, (232, 160, 120), 255, 0.25)
    ellipse(812, 596, 92, 104, (246, 188, 146), 255, 0.24)
    ellipse(722, 604, 24, 34, (240, 176, 132), 255, 0.2)
    ellipse(902, 604, 24, 34, (240, 176, 132), 255, 0.2)
    ellipse(812, 512, 98, 62, (74, 46, 34), 255, 0.28)
    ellipse(742, 548, 42, 82, (74, 46, 34), 255, 0.25)
    ellipse(884, 548, 40, 78, (74, 46, 34), 255, 0.25)
    ellipse(812, 452, 46, 42, (84, 54, 38), 255, 0.25)
    speckle(812, 500, 92, 58, 620, [(48, 30, 22), (122, 82, 54)], 70, 2)
    arc(812, 516, 76, 42, 3.35, 6.05, 10, (52, 34, 26), 220)

    ellipse(772, 590, 27, 32, (255, 255, 255), 255)
    ellipse(852, 590, 27, 32, (255, 255, 255), 255)
    ellipse(766, 572, 12, 14, (36, 30, 34), 255)
    ellipse(846, 572, 12, 14, (36, 30, 34), 255)
    stamp(762, 566, 4, (255, 255, 255))
    stamp(842, 566, 4, (255, 255, 255))
    arc(772, 548, 34, 18, 3.5, 5.9, 9, (74, 46, 34))
    arc(852, 548, 34, 18, 3.5, 5.9, 9, (74, 46, 34))
    polyline([(812, 596), (800, 632), (816, 640)], 7, (204, 132, 96), 220)
    ellipse(812, 672, 25, 31, (116, 48, 48), 255, 0.15)
    ellipse(812, 688, 16, 13, (226, 112, 112), 255)
    ellipse(742, 646, 28, 16, (244, 132, 124), 105)
    ellipse(882, 646, 28, 16, (244, 132, 124), 105)
    splash(806, 624, 0.72)
    drop(742, 492, 0.62, 220)

    # laundry basket with one dry towel left in it
    polygon([(548, 884), (716, 884), (692, 1006), (574, 1006)],
            (196, 142, 82), 255, 0.3)
    for yy in range(908, 1000, 24):
        line(558, yy, 706, yy - 4, 7, (150, 102, 56), 190)
    for xx in range(578, 700, 30):
        line(xx, 890, xx - 8, 1002, 6, (160, 110, 62), 170)
    ellipse(632, 884, 88, 24, (222, 170, 104), 255, 0.22)
    ellipse(612, 866, 58, 30, (126, 196, 220), 255, 0.24)
    ellipse(662, 858, 50, 27, (255, 238, 190), 255, 0.2)
    arc(612, 866, 44, 20, 3.2, 6.1, 5, (92, 150, 178), 160)
    arc(662, 858, 38, 18, 3.2, 6.1, 5, (214, 190, 132), 160)

    # rain: a curtain with a hard edge, only over the wash
    for _ in range(175):
        x = rng.randint(438, 1018)
        y = rng.randint(222, 900)
        ln = rng.randint(28, 62)
        line(x, y, x - ln * 0.28, y + ln, rng.choice([2, 3, 3]),
             (196, 232, 250), rng.randint(70, 150))
    for cx, cy, s in [(500, 268, 0.9), (650, 240, 1.15), (760, 330, 0.8),
                      (928, 300, 1.0), (586, 620, 0.75), (972, 560, 0.9),
                      (452, 520, 0.7)]:
        drop(cx, cy, s, 218)
    splash(688, 548, 1.0)
    splash(856, 424, 0.85)
    splash(532, 466, 0.8)
    splash(646, 958, 1.1)
    splash(772, 946, 0.9)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
