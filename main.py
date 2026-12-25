#!/usr/bin/env python3
"""A proud orange cat sitting serenely in the middle of its own crime
scene: overturned flowerpot, spilled coffee, paw-print trail. Wordless.

Pure-stdlib raster drawing (row-span shapes, stamped thick strokes),
PNG encoded with zlib/struct. Writes /output/entry.png, falling back
to entry.png beside this script.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def _blend_px(x, y, c, a):
    if a <= 0 or not (0 <= x < W and 0 <= y < H):
        return
    i = (y * W + x) * 3
    if a >= 1:
        buf[i], buf[i + 1], buf[i + 2] = c
    else:
        buf[i] = int(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def _span(y, x0, x1, c, alpha=1.0):
    if not (0 <= y < H) or x1 < 0 or x0 > W - 1:
        return
    ix0, ix1 = int(math.floor(x0)), int(math.floor(x1))
    if alpha >= 1:
        a, b = max(ix0 + 1, 0), min(ix1 - 1, W - 1)
        if b >= a:
            i = (y * W + a) * 3
            buf[i:i + (b - a + 1) * 3] = bytes(c) * (b - a + 1)
        _blend_px(ix0, y, c, 1 - (x0 - ix0))
        _blend_px(ix1, y, c, x1 - ix1)
    else:
        for x in range(max(ix0, 0), min(ix1, W - 1) + 1):
            edge = min(1.0, x - x0 + 0.5, x1 - x + 0.5)
            _blend_px(x, y, c, alpha * max(0.0, edge))


def ellipse(cx, cy, rx, ry, c, alpha=1.0):
    for y in range(max(0, int(cy - ry)), min(H - 1, int(cy + ry)) + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(y, cx - dx, cx + dx, c, alpha)


def circle(cx, cy, r, c, alpha=1.0):
    ellipse(cx, cy, r, r, c, alpha)


def rect(x, y, w, h, c, alpha=1.0):
    for yy in range(max(0, int(y)), min(H, int(y + h))):
        _span(yy, x, x + w - 1, c, alpha)


def rrect(x, y, w, h, r, c, alpha=1.0):
    for yy in range(max(0, int(y)), min(H, int(y + h))):
        cy = yy + 0.5
        if cy < y + r:
            dy = (y + r - cy) / r
            inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
        elif cy > y + h - r:
            dy = (cy - (y + h - r)) / r
            inset = r - r * math.sqrt(max(0.0, 1 - dy * dy))
        else:
            inset = 0
        _span(yy, x + inset, x + w - 1 - inset, c, alpha)


def poly(points, c, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys))) + 1):
        cy = y + 0.5
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= cy < y2) or (y2 <= cy < y1):
                xs.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], c, alpha)


def line(x1, y1, x2, y2, width, c, alpha=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(1.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, c, alpha)


def curve(points, width, c, alpha=1.0):
    for a, b in zip(points, points[1:]):
        line(a[0], a[1], b[0], b[1], width, c, alpha)


def ring(cx, cy, rx, ry, width, c, a0=0.0, a1=2 * math.pi, alpha=1.0):
    steps = max(24, int((a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, c, alpha)
        prev = p


def gradient(top, bottom, y0=0, y1=H):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        i = y * W * 3
        buf[i:i + W * 3] = bytes(c) * W


def pawprint(x, y, s, rot, c, alpha=0.85):
    ca, sa = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry):
        ellipse(x + (dx * ca - dy * sa) * s, y + (dx * sa + dy * ca) * s,
                rx * s, ry * s, c, alpha)

    place(0, 8, 17, 14)                       # main pad
    for dx, dy in [(-22, -12), (-8, -20), (8, -20), (22, -12)]:
        place(dx, dy, 8, 11)                 # toes


def leaf(x, y, length, angle, c):
    ca, sa = math.cos(angle), math.sin(angle)
    tip = (x + ca * length, y + sa * length)
    px, py = -sa * length * 0.28, ca * length * 0.28
    poly([(x, y), (x + ca * length * 0.5 + px, y + sa * length * 0.5 + py),
          tip, (x + ca * length * 0.5 - px, y + sa * length * 0.5 - py)], c)
    line(x, y, tip[0], tip[1], 5, (52, 120, 66))


ORANGE, ORANGE_D, ORANGE_L = (240, 148, 58), (208, 108, 36), (252, 184, 104)
CREAM = (255, 242, 220)
INK = (58, 40, 34)
SOIL, SOIL_D = (104, 72, 50), (78, 52, 36)
TERRA, TERRA_D = (196, 102, 66), (164, 78, 50)


def scene():
    gradient((214, 238, 226), (186, 224, 206), 0, 752)
    gradient((202, 150, 102), (164, 110, 70), 752, H)
    for x in range(-160, 1200, 180):
        line(x, 1024, x + 80, 754, 5, (142, 94, 58), 0.5)
    rect(0, 738, W, 14, (240, 248, 240))

    # tilted fish portrait: the motive, hanging crooked
    poly([(108, 120), (330, 92), (350, 300), (128, 328)], (150, 102, 64))
    poly([(130, 140), (312, 116), (330, 282), (148, 306)], (250, 246, 232))
    ellipse(222, 212, 66, 34, (84, 160, 190))
    poly([(278, 212), (318, 178), (318, 246)], (64, 132, 164))
    circle(188, 202, 8, INK)
    ring(240, 212, 40, 30, 6, (64, 132, 164), 0.6 * math.pi, 1.4 * math.pi)
    for bx, by, br in [(160, 160, 10), (186, 140, 7), (300, 150, 8)]:
        ring(bx, by, br, br, 4, (150, 200, 220))

    # wall shelf: one vase survived, books leaning like dominoes
    rect(648, 252, 300, 18, (150, 102, 64))
    poly([(700, 252), (712, 190), (744, 190), (756, 252)], (120, 170, 200))
    ellipse(728, 186, 24, 12, (96, 144, 176))
    for i, (bx, bc) in enumerate([(800, (232, 100, 100)),
                                  (836, (250, 190, 80)),
                                  (872, (110, 180, 130))]):
        lean = i * 10
        poly([(bx, 252), (bx + 30, 252), (bx + 30 + lean, 162 + lean),
              (bx + lean, 162 + lean)], bc)
    leaf(728, 186, 62, -1.9, (92, 178, 104))
    leaf(728, 186, 70, -1.25, (72, 158, 88))
    leaf(728, 186, 56, -0.65, (92, 178, 104))

    # rug
    ellipse(500, 916, 478, 98, (240, 214, 170))
    ellipse(500, 916, 428, 84, (248, 228, 192))
    ring(500, 916, 380, 70, 7, (226, 160, 110))

    # ---------- evidence no.1: spilled coffee, mug on its side ----------
    ellipse(216, 896, 168, 44, (122, 76, 44))            # puddle
    ellipse(216, 890, 132, 34, (146, 94, 54))
    for dx, dy, dr in [(-176, -6, 16), (168, 8, 13), (-120, 34, 11),
                       (120, -30, 10), (40, 44, 9)]:
        ellipse(216 + dx, 896 + dy, dr, dr * 0.55, (122, 76, 44))
    poly([(128, 806), (236, 782), (252, 852), (144, 878)], (84, 150, 190))
    poly([(128, 806), (236, 782), (242, 812), (134, 836)], (110, 178, 214))
    ellipse(240, 818, 20, 36, (58, 112, 150))            # mug mouth
    ellipse(240, 818, 12, 26, (122, 76, 44))             # last coffee inside
    ring(112, 838, 34, 30, 13, (84, 150, 190),
         0.55 * math.pi, 1.55 * math.pi)                 # handle
    circle(176, 826, 17, (250, 240, 226))                # paw motif on mug
    for dx, dy in [(-24, -18), (-8, -26), (10, -26), (24, -16)]:
        circle(176 + dx, 826 + dy, 8, (250, 240, 226))

    # ---------- evidence no.2: overturned flowerpot ----------
    ellipse(806, 912, 190, 40, (90, 56, 36), 0.35)
    # soil avalanche spilling from the rim toward the cat
    ellipse(668, 898, 150, 46, SOIL)
    ellipse(640, 884, 104, 38, SOIL_D)
    ellipse(716, 876, 92, 40, SOIL)
    for i in range(26):                                  # scattered clods
        a = i * 2.399
        r = 40 + (i * 53) % 190
        cx = 680 + math.cos(a) * r
        cy = 902 + math.sin(a) * r * 0.26
        circle(cx, cy, 5 + (i * 7) % 9, SOIL_D if i % 2 else SOIL)
    # pot lying on its side, rim facing the cat
    poly([(742, 768), (742, 934), (918, 896), (918, 806)], TERRA)
    poly([(742, 768), (742, 934), (800, 924), (800, 778)], TERRA_D)
    ellipse(742, 851, 34, 84, (222, 130, 88))            # rim
    ellipse(742, 851, 22, 66, SOIL_D)                    # soil still inside
    line(742, 806, 918, 842, 8, TERRA_D, 0.7)
    line(742, 896, 918, 866, 8, TERRA_D, 0.7)
    poly([(918, 806), (918, 896), (952, 884), (952, 818)], TERRA_D)
    # broken shard + the plant, sprawled but dramatic
    poly([(586, 946), (648, 922), (662, 958), (606, 972)], TERRA)
    poly([(600, 944), (640, 930), (648, 952), (612, 962)], TERRA_D)
    curve([(700, 862), (636, 816), (574, 820)], 13, (72, 148, 84))
    leaf(574, 820, 84, 3.35, (92, 178, 104))
    leaf(606, 812, 76, 2.75, (72, 158, 88))
    leaf(640, 820, 70, 3.8, (110, 196, 118))
    leaf(700, 858, 66, 2.4, (92, 178, 104))

    # paw-print trail: coffee -> cat -> soil. Case closed.
    for x, y, rot in [(330, 918, 1.35), (392, 884, 1.2), (596, 918, 1.75),
                      (648, 884, 1.6), (352, 956, 1.5), (560, 956, 1.9)]:
        pawprint(x, y, 0.95, rot, SOIL_D, 0.8)

    # unravelled yarn, because why stop at two crimes
    circle(112, 712, 52, (226, 96, 120))
    for a in (0.3, 1.1, 1.9, 2.7):
        ring(112, 712, 50, 50 * abs(math.cos(a)) + 12, 7, (196, 70, 98))
    curve([(154, 740), (240, 762), (214, 806), (300, 828), (356, 792)],
          8, (226, 96, 120))

    # ---------------- the suspect, posing for the portrait ----------------
    ellipse(468, 896, 196, 38, (90, 56, 36), 0.35)
    # tail curled around the front, tip flicking with pride
    curve([(600, 828), (664, 884), (580, 934), (452, 940), (372, 918)],
          54, ORANGE)
    curve([(600, 828), (664, 884), (580, 934), (452, 940), (372, 918)],
          54, ORANGE)
    for tx, ty in [(648, 866), (606, 912), (520, 936), (436, 934)]:
        line(tx - 8, ty - 24, tx + 6, ty + 22, 15, ORANGE_D)
    ellipse(366, 914, 34, 26, CREAM)                     # tail tip
    # haunches + upright chest-out body
    ellipse(356, 792, 102, 96, ORANGE)
    ellipse(584, 792, 102, 96, ORANGE)
    ellipse(470, 688, 162, 200, ORANGE)
    ellipse(470, 726, 104, 152, CREAM)
    for sx, sy in [(338, 640), (330, 706), (602, 640), (610, 706)]:
        line(sx, sy, sx + (26 if sx < 470 else -26), sy + 12, 14, ORANGE_D)
    # front legs: one planted, one resting ON the evidence
    rrect(406, 724, 54, 152, 26, ORANGE)
    ellipse(428, 888, 54, 30, ORANGE_L)
    line(414, 870, 414, 896, 6, ORANGE_D)
    line(442, 870, 442, 896, 6, ORANGE_D)
    curve([(540, 740), (618, 790), (700, 824)], 62, ORANGE_D)
    curve([(540, 736), (618, 786), (700, 820)], 50, ORANGE)
    ellipse(716, 832, 44, 30, ORANGE_L)                  # paw on the soil mound
    for dx, dy in [(-24, 14), (6, 20), (28, 10)]:
        circle(716 + dx, 832 + dy, 7, SOIL_D)            # soil stuck to paw
    for tx in (694, 716, 738):
        line(tx, 816, tx, 842, 6, ORANGE_D)
    pawprint(716, 884, 0.8, 0.2, SOIL_D, 0.55)           # soil on the paw

    # ears, tall and unbothered
    poly([(368, 392), (352, 252), (472, 330)], ORANGE)
    poly([(572, 392), (588, 252), (468, 330)], ORANGE)
    poly([(386, 368), (378, 292), (446, 338)], (248, 168, 168))
    poly([(554, 368), (562, 292), (494, 338)], (248, 168, 168))
    # head held high
    ellipse(470, 448, 152, 136, ORANGE)
    ellipse(470, 402, 122, 92, ORANGE_L)
    for sx in (428, 470, 512):                           # forehead stripes
        line(sx, 318, sx, 362, 15, ORANGE_D)
    for sx, sy, ex in [(332, 452, 376), (336, 500, 380),
                       (608, 452, 564), (604, 500, 560)]:
        line(sx, sy, ex, sy + 8, 13, ORANGE_D)           # cheek stripes
    # muzzle + smug little mouth, chin up
    ellipse(470, 524, 88, 60, CREAM)
    poly([(452, 496), (488, 496), (470, 516)], (232, 110, 128))  # nose
    line(470, 516, 470, 532, 7, INK)
    ring(448, 524, 24, 18, 8, INK, 0.05 * math.pi, 0.8 * math.pi)
    ring(494, 524, 24, 18, 8, INK, 0.2 * math.pi, 0.95 * math.pi)
    # half-closed, supremely satisfied eyes
    for ex in (408, 532):
        ellipse(ex, 442, 34, 30, (255, 255, 255))
        ellipse(ex, 448, 17, 20, (84, 150, 84))          # green iris, low
        ellipse(ex, 448, 7, 17, INK)                     # slit pupil
        circle(ex - 6, 438, 5, (255, 255, 255))
        ellipse(ex, 420, 38, 26, ORANGE_L)               # heavy rounded lid
        curve([(ex - 36, 436), (ex, 452), (ex + 36, 436)], 9, ORANGE_D)
    curve([(372, 396), (408, 384), (444, 394)], 10, ORANGE_D)   # raised brows
    curve([(496, 394), (532, 384), (568, 396)], 10, ORANGE_D)
    ellipse(366, 512, 32, 19, (248, 160, 140), 0.5)
    ellipse(574, 512, 32, 19, (248, 160, 140), 0.5)
    # whiskers, perfectly groomed
    for wy, tilt in [(500, -16), (522, 0), (544, 16)]:
        line(396, wy, 292, wy + tilt, 6, (255, 255, 255))
        line(544, wy, 648, wy + tilt, 6, (255, 255, 255))
    # a single leaf stuck behind one ear. No comment.
    leaf(566, 300, 74, -0.5, (92, 178, 104))
    # the evicted plant sprawled in the foreground, roots and all
    curve([(726, 896), (664, 930), (596, 928)], 12, (72, 148, 84))
    leaf(596, 928, 88, 3.05, (92, 178, 104))
    leaf(640, 934, 78, 2.55, (72, 158, 88))
    leaf(688, 922, 72, 3.6, (110, 196, 118))
    for rx in (700, 716, 732):
        curve([(rx, 902), (rx - 14, 930), (rx - 30, 942)], 6, (196, 168, 128))


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    scene()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png")
    except OSError:
        write_png(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "entry.png"))


if __name__ == "__main__":
    main()
