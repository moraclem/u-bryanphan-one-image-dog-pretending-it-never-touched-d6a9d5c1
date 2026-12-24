#!/usr/bin/env python3
"""Ask My Shadow.

A golden retriever sits proudly in exploded sofa-cushion fluff, front paws
raised in surrender, wearing a wig of stuffing and glancing sideways with
transparent innocence. On the wall behind it, its own huge shadow gives the
game away: the shadow-dog is caught mid-shred, teeth buried in a cushion,
stuffing flying everywhere.

Everything is drawn procedurally with the standard library only and written
out as a 1024x1024 PNG. A seeded generator keeps every run identical.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
rng = random.Random(20261224)
OX = OY = 0  # drawing offset, used to shift the real dog left of its shadow
S = 1.0      # drawing scale, paired with the offset for composition

# ---------------------------------------------------------------- canvas
px = bytearray(W * H * 3)


def put(x, y, c):
    x = int(OX + x * S)
    y = int(OY + y * S)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(c)


def blend(x, y, c, a):
    x = int(OX + x * S)
    y = int(OY + y * S)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        ia = 1.0 - a
        px[i] = int(px[i] * ia + c[0] * a)
        px[i + 1] = int(px[i + 1] * ia + c[1] * a)
        px[i + 2] = int(px[i + 2] * ia + c[2] * a)


def mix(c1, c2, t):
    return tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def hspan(y, x0, x1, c):
    y = int(OY + y * S)
    x0 = int(OX + x0 * S)
    x1 = int(OX + x1 * S)
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0 or not (0 <= y < H):
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def ellipse(cx, cy, rx, ry, c, a=1.0):
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(max(0, y0), min(H - 1, y1) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if a >= 1.0:
            hspan(y, int(cx - dx), int(cx + dx), c)
        else:
            for x in range(max(0, int(cx - dx)), min(W - 1, int(cx + dx)) + 1):
                blend(x, y, c, a)


def polygon(points, c, a=1.0):
    ys = [p[1] for p in points]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            if a >= 1.0:
                hspan(y, int(nodes[i]), int(nodes[i + 1]), c)
            else:
                for x in range(max(0, int(nodes[i])),
                               min(W - 1, int(nodes[i + 1])) + 1):
                    blend(x, y, c, a)


def stamp(cx, cy, r, c, a=1.0):
    ellipse(cx, cy, r, r, c, a)


def thick_line(p1, p2, r, c, a=1.0):
    steps = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / max(1, r * 0.45)))
    for s in range(steps + 1):
        t = s / steps
        stamp(p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t, r, c, a)


def curve(points, r, c, a=1.0):
    for i in range(len(points) - 1):
        thick_line(points[i], points[i + 1], r, c, a)


def arc(cx, cy, rx, ry, a0, a1, r, c, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1, r * 0.5)))
    prev = None
    for s in range(steps + 1):
        t = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(t), cy + ry * math.sin(t))
        if prev:
            thick_line(prev, p, r, c, alpha)
        prev = p


def stroke(x, y, ang, length, c, wdt=2):
    dx, dy = math.cos(ang), math.sin(ang)
    for s in range(length):
        for o in range(wdt):
            put(int(x + dx * s - dy * o), int(y + dy * s + dx * o), c)


# ---------------------------------------------------------------- palette
WALL_TOP = (238, 226, 199)
WALL_BOT = (222, 199, 163)
FLOOR_A = (150, 102, 66)
FLOOR_B = (128, 84, 52)
SHADOW = (74, 78, 102)
GOLD = (222, 164, 74)
GOLD_D = (188, 128, 48)
GOLD_DD = (150, 96, 34)
CREAM = (248, 226, 182)
FLUFF = (252, 248, 238)
FLUFF_SH = (216, 205, 184)
TEAL = (44, 122, 128)
TEAL_D = (30, 92, 100)
INK = (52, 36, 26)


def room():
    for y in range(H):
        if y < 716:
            c = mix(WALL_TOP, WALL_BOT, y / 716)
        else:
            c = mix(FLOOR_A, FLOOR_B, (y - 716) / 308)
        hspan(y, 0, W - 1, c)
    # wallpaper damask-ish diamonds, subtle
    for gy in range(40, 700, 92):
        for gx in range(46, 1024, 92):
            ox = 46 if (gy // 92) % 2 else 0
            ellipse(gx + ox, gy, 7, 11, (232, 212, 178))
            ellipse(gx + ox, gy, 3, 5, (240, 224, 192))
    # baseboard
    for y in range(692, 720):
        hspan(y, 0, W - 1, (196, 172, 138) if y > 698 else (210, 188, 154))
    # floor planks + grain
    for i, y in enumerate(range(716, 1024, 52)):
        hspan(y, 0, W - 1, (104, 68, 42))
        hspan(y + 2, 0, W - 1, (166, 116, 78))
        for _ in range(46):
            gx = rng.randrange(0, 980)
            gy = y + rng.randrange(6, 48)
            stroke(gx, gy, rng.uniform(-0.03, 0.03), rng.randrange(24, 90),
                   shade(FLOOR_A, rng.uniform(0.78, 1.12)), 2)
    for x in range(90, 1024, 210):
        thick_line((x, 716), (x - 70, 1024), 2, (104, 68, 42))
    # soft pool of light behind the dog
    ellipse(500, 430, 470, 400, (250, 240, 210), 0.35)
    ellipse(500, 430, 340, 300, (252, 244, 218), 0.30)


def betraying_shadow():
    """The wall shadow re-enacts the crime in profile on the right of the
    frame: rearing body, tail up, jaws clamped on a cushion, paws raking,
    stuffing spraying. White teeth and a wild eye make the read instant."""
    global OX, OY, S
    OX, OY, S = 0, 0, 1.0  # explicit wall coordinates, right of the dog
    a = 0.88
    # horizontal quadruped body high on the right wall, haunch behind
    ellipse(855, 235, 175, 115, SHADOW, a)
    ellipse(730, 290, 90, 100, SHADOW, a)                  # chest
    ellipse(950, 330, 85, 125, SHADOW, a)                  # haunch
    thick_line((935, 430), (970, 585), 38, SHADOW, a)      # braced hind leg
    stamp(975, 598, 34, SHADOW, a)
    thick_line((865, 445), (890, 585), 33, SHADOW, a)
    stamp(895, 598, 30, SHADOW, a)
    # tail thrashing up (ghost + solid)
    curve([(990, 165), (1020, 80), (985, 20)], 24, SHADOW, 0.4)
    curve([(970, 180), (995, 85), (950, 25)], 30, SHADOW, a)
    # neck plunging down-left, head in profile, jaws open on the cushion
    thick_line((745, 300), (680, 385), 58, SHADOW, a)
    ellipse(660, 410, 90, 74, SHADOW, a)                   # skull
    polygon([(625, 368), (535, 440), (548, 505), (648, 488), (685, 420)],
            SHADOW, a)                                     # snout wedge
    polygon([(548, 488), (622, 452), (648, 488), (578, 514)],
            (238, 226, 199), 0.92)                         # open mouth wedge
    ellipse(722, 368, 36, 84, SHADOW, a)                   # ear flying back
    stamp(638, 398, 13, (245, 240, 225), a)                # wild shadow eye
    stamp(634, 400, 6, SHADOW, a)
    # front legs raking down at the cushion
    thick_line((765, 385), (705, 530), 38, SHADOW, a)
    stamp(700, 545, 36, SHADOW, a)
    thick_line((835, 405), (800, 545), 38, SHADOW, a)
    stamp(796, 560, 36, SHADOW, a)
    for cx, cy in [(682, 568), (710, 574), (778, 583), (806, 588)]:
        thick_line((cx, cy - 18), (cx - 6, cy + 16), 7, (245, 240, 225), a)
    # the shadow cushion: BIG bright slab clamped in the jaws, tilted as
    # the shadow-dog shakes it. Light lavender-grey against the dark
    # shadow and the cream wall, dark piping, inset seam and a centre
    # button so it reads as a cushion at thumbnail size.
    cush = [(472, 548), (560, 500), (662, 470), (712, 552),
            (726, 642), (628, 700), (532, 712), (458, 638)]
    polygon(cush, (172, 178, 212), a)
    polygon([(500, 552), (575, 512), (648, 492), (688, 556),
             (698, 630), (620, 676), (545, 684), (490, 626)],
            (150, 157, 196), a)
    for i in range(len(cush)):  # piping round the edge
        thick_line(cush[i], cush[(i + 1) % len(cush)], 7, (82, 88, 118), a)
    seam = [(516, 558), (582, 524), (638, 508), (672, 560),
            (680, 622), (614, 660), (552, 666), (508, 620)]
    for i in range(len(seam)):  # stitched inset seam, dashed
        p, q = seam[i], seam[(i + 1) % len(seam)]
        for s in range(7):
            t = s / 7
            stamp(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t,
                  4, (96, 102, 134), a)
    stamp(592, 588, 13, (96, 102, 134), a)      # centre button
    stamp(592, 588, 6, (196, 200, 226), a)
    # torn flap ripped open at the bite, dark lining showing, jagged edge
    polygon([(560, 512), (655, 478), (648, 548), (620, 518), (600, 578),
             (580, 532), (558, 566)], (104, 110, 146), a)
    polygon([(578, 520), (632, 500), (626, 540), (606, 522), (592, 556)],
            (76, 82, 112), a)
    # stuffing exploding out of the tear: bright white clumps with a
    # blue-grey shadow underlay so they pop off the cream wall
    for cx, cy, r in [(596, 512, 40), (552, 486, 34), (640, 492, 30),
                      (512, 452, 30), (470, 424, 24), (540, 540, 30),
                      (492, 516, 26), (660, 532, 24), (448, 478, 20),
                      (580, 446, 24), (624, 436, 18)]:
        ellipse(cx + 5, cy + 9, r, r * 0.72, (158, 164, 196), 0.85)
        ellipse(cx, cy, r, r * 0.74, (252, 249, 240), 0.97)
        ellipse(cx - r * 0.3, cy - r * 0.28, r * 0.55, r * 0.4,
                (255, 253, 247), 0.97)
    # stuffing spray bursting from the bite, arcing left and up
    for ang, dist in [(-2.75, 250), (-2.35, 310), (-1.95, 260), (-3.05, 190),
                      (-1.55, 200), (2.95, 165)]:
        for s in range(8):
            t = s / 7
            fx = 575 + math.cos(ang) * dist * t
            fy = 495 + math.sin(ang) * dist * t + 110 * t * t
            r = 32 - 18 * t
            ellipse(fx + 4, fy + 7, r, r * 0.72, (164, 170, 200), 0.8)
            ellipse(fx, fy, r, r * 0.74, (252, 249, 240), 0.95)
    # big white fangs gripping the cushion's top edge, each with a dark
    # outline triangle behind it so it reads against the white stuffing
    for tx in (562, 595, 628):
        polygon([(tx - 5, 450), (tx + 31, 454), (tx + 12, 532)],
                (58, 62, 84), a)
        polygon([(tx, 452), (tx + 26, 456), (tx + 12, 524)],
                (252, 248, 238), a)
    for tx in (578, 612):
        polygon([(tx - 5, 548), (tx + 31, 542), (tx + 13, 508)],
                (58, 62, 84), a)
        polygon([(tx, 546), (tx + 26, 540), (tx + 13, 514)],
                (252, 248, 238), a)
    # one last stuffing wad squeezed between the fangs
    ellipse(606, 522, 30, 21, (252, 249, 240), 0.97)
    ellipse(580, 534, 20, 14, (252, 249, 240), 0.97)
    # motion arcs around the thrashing head
    arc(660, 410, 145, 120, math.pi * 0.95, math.pi * 1.55, 7, SHADOW, 0.55)
    arc(660, 410, 180, 150, math.pi * 1.0, math.pi * 1.5, 6, SHADOW, 0.4)
    OX, OY, S = 0, 0, 1.0


def cushion_wreckage():
    """Torn teal cushion skins either side of the dog, stuffing spilling."""
    # left skin, peeled open
    polygon([(38, 760), (250, 690), (330, 800), (300, 950), (70, 985), (25, 880)],
             TEAL)
    polygon([(70, 790), (240, 725), (300, 810), (275, 920), (95, 945), (55, 870)],
             TEAL_D)
    # right skin: a flat, wide, deflated cushion pancake slumped on the
    # floor -- sagging top edge, no peaks, so it can never read as a roof
    polygon([(642, 820), (712, 774), (828, 760), (938, 778), (986, 824),
             (978, 922), (892, 950), (700, 946), (640, 878)], TEAL)
    polygon([(678, 826), (732, 796), (828, 784), (922, 800), (952, 832),
             (946, 906), (880, 924), (720, 920), (678, 862)], TEAL_D)
    # seams + piping + a dangling zipper
    curve([(48, 775), (245, 705), (322, 805)], 5, shade(TEAL, 1.35))
    curve([(650, 822), (720, 780), (830, 766), (936, 784), (980, 826)],
          5, shade(TEAL, 1.35))
    # zipper running the width of the slumped skin: dark tape, pale
    # teeth, and the pull tab hanging open at the right end
    curve([(672, 852), (800, 842), (948, 850)], 7, shade(TEAL_D, 0.72))
    for i in range(26):
        zx = 682 + i * 10.2
        zy = 851 - 9 * math.sin(i / 25 * math.pi)
        stamp(zx, zy, 4, (216, 206, 182))
    thick_line((952, 852), (972, 884), 6, (180, 170, 150))
    ellipse(976, 894, 10, 14, (202, 192, 172))
    # torn slit across the top with stuffing spilling out and over
    polygon([(742, 802), (812, 786), (878, 798), (846, 820),
             (800, 810), (766, 824)], shade(TEAL_D, 0.62))
    fluff_clump(758, 792, 34)
    fluff_clump(822, 780, 44)
    fluff_clump(884, 796, 34)
    fluff_clump(800, 818, 30)
    fluff_clump(916, 834, 26)
    for i in range(9):
        stamp(300 - i * 4, 812 + i * 13, 5, (210, 200, 180))
    thick_line((262, 930), (240, 985), 6, (180, 170, 150))
    stamp(238, 992, 11, (200, 190, 170))
    # fabric weave strokes
    for _ in range(700):
        x = rng.randrange(30, 990)
        y = rng.randrange(700, 980)
        if 330 < x < 640:
            continue
        if x >= 640 and not (640 < x < 990 and 755 < y < 955):
            continue  # keep weave on the slumped right skin, off the floor
        stroke(x, y, rng.uniform(-0.4, 0.4), rng.randrange(8, 22),
               shade(TEAL, rng.uniform(0.8, 1.25)), 2)


def fluff_clump(cx, cy, r, base=FLUFF):
    ellipse(cx, cy + r * 0.25, r, r * 0.62, FLUFF_SH)
    for _ in range(7):
        ox = rng.uniform(-0.55, 0.55) * r
        oy = rng.uniform(-0.35, 0.2) * r
        rr = r * rng.uniform(0.42, 0.68)
        ellipse(cx + ox, cy + oy, rr, rr * 0.78, base)
    for _ in range(int(r * 0.55)):
        x = cx + rng.uniform(-0.85, 0.85) * r
        y = cy + rng.uniform(-0.45, 0.4) * r
        stroke(int(x), int(y), rng.uniform(-0.9, 0.9), rng.randrange(7, 20),
               shade(base, rng.uniform(0.86, 1.0)), 2)
    arc(cx, cy, r * 0.92, r * 0.6, 0.15 * math.pi, 0.85 * math.pi, 3, FLUFF_SH)


def fluff_field(back=True):
    if back:
        for _ in range(46):
            x = rng.randrange(-20, 1044)
            y = rng.randrange(660, 800)
            fluff_clump(x, y, rng.randrange(34, 78))
        # airborne fluff frozen mid-explosion
        for _ in range(60):
            x = rng.randrange(20, 1004)
            y = rng.randrange(90, 640)
            if 300 < x < 720 and 180 < y < 620:
                continue
            if x > 540 and y < 640:
                continue  # keep the betraying shadow clean and readable
            fluff_clump(x, y, rng.randrange(13, 34))
    else:
        for _ in range(36):
            x = rng.randrange(-30, 1054)
            y = rng.randrange(880, 1035)
            fluff_clump(x, y, rng.randrange(36, 78))
        for _ in range(18):
            x = rng.randrange(0, 1024)
            y = rng.randrange(800, 920)
            fluff_clump(x, y, rng.randrange(22, 46))


def fur_strokes(cx, cy, rx, ry, count, cols, ang_base=math.pi / 2):
    for _ in range(count):
        t = rng.uniform(0, 2 * math.pi)
        rr = math.sqrt(rng.random())
        x = cx + rx * rr * math.cos(t)
        y = cy + ry * rr * math.sin(t)
        ang = ang_base + rng.uniform(-0.55, 0.55) + 0.35 * math.cos(t)
        stroke(int(x), int(y), ang, rng.randrange(14, 38),
               cols[rng.randrange(len(cols))], 3)


def dog():
    global OX, OY, S
    # sit left of centre, a touch smaller, so the shadow owns the right wall
    OX, OY, S = -118, 142, 0.80
    # ground shadow
    ellipse(512, 945, 330, 62, (90, 60, 40), 0.45)
    # tail sweeping out left, tip cream
    curve([(330, 850), (215, 905), (120, 885)], 44, GOLD_D)
    curve([(215, 905), (120, 885), (78, 845)], 38, GOLD)
    stamp(80, 842, 40, CREAM)
    fur_strokes(190, 890, 120, 42, 260, [GOLD_D, GOLD, GOLD_DD])

    # haunches
    ellipse(335, 800, 150, 165, GOLD)
    ellipse(690, 800, 150, 165, GOLD)
    # torso, chest out proudly
    polygon([(360, 520), (665, 520), (740, 880), (285, 880)], GOLD)
    ellipse(512, 700, 235, 235, GOLD)
    ellipse(512, 735, 150, 190, CREAM)          # cream chest bib
    fur_strokes(512, 700, 225, 225, 2400, [GOLD, GOLD_D, shade(GOLD, 1.1)])
    fur_strokes(335, 800, 140, 155, 800, [GOLD, GOLD_D])
    fur_strokes(690, 800, 140, 155, 800, [GOLD, GOLD_D])
    fur_strokes(512, 750, 135, 175, 900, [CREAM, shade(CREAM, 0.93), (255, 240, 205)])
    # chest ruff zigzag
    for i in range(11):
        x = 400 + i * 22
        polygon([(x, 575), (x + 22, 575), (x + 11, 625)], CREAM)

    # raised front legs: surrender paws either side of the head
    for side, sx, px_ in [(-1, 395, 242), (1, 630, 798)]:
        thick_line((sx, 650), (px_ + side * 40, 450), 56, GOLD)
        thick_line((px_ + side * 40, 450), (px_, 290), 50, GOLD)
        # dark outline down the outer arm so arm, ear and paw stay separate
        curve([(sx + side * 55, 640), (px_ + side * 88, 450),
               (px_ + side * 72, 300)], 5, GOLD_DD)
        fur_strokes((sx + px_) // 2, 480, 78, 150, 520, [GOLD, GOLD_D])
        # big surrender paw raised above ear height, pads facing the
        # viewer, dark outline so it can never be mistaken for an ear
        ellipse(px_, 232, 76, 90, GOLD)
        ellipse(px_, 246, 50, 60, CREAM)
        ellipse(px_, 274, 30, 25, (196, 120, 110))          # main pad
        for dx, dy in [(-40, 212), (-14, 197), (15, 197), (42, 212)]:
            ellipse(px_ + dx, dy, 14, 18, (196, 120, 110))  # toe beans
        arc(px_, 232, 76, 90, 0, 2 * math.pi, 6, GOLD_DD)

    # hind paws planted in the fluff
    for hx in (300, 725):
        ellipse(hx, 930, 92, 48, GOLD)
        ellipse(hx, 938, 66, 34, CREAM)
        for dx in (-38, 0, 38):
            thick_line((hx + dx, 905), (hx + dx, 935), 4, GOLD_DD)

    # ---- head, chin up
    ellipse(512, 368, 205, 190, GOLD)
    fur_strokes(512, 368, 195, 180, 1900, [GOLD, GOLD_D, shade(GOLD, 1.12)])
    # ears, long and wavy, darker
    for side, ex in [(-1, 335), (1, 689)]:
        polygon([(ex - side * 28, 258), (ex + side * 62, 305),
                 (ex + side * 48, 480), (ex - side * 2, 512),
                 (ex - side * 48, 415)], GOLD_D)
        ellipse(ex + side * 14, 392, 54, 112, GOLD_D)
        fur_strokes(ex + side * 14, 392, 48, 105, 560,
                    [GOLD_D, GOLD_DD, shade(GOLD_D, 1.12)])
    # forehead + cheeks cream blaze
    ellipse(512, 300, 95, 105, shade(CREAM, 0.99))
    fur_strokes(512, 300, 88, 98, 500, [CREAM, shade(CREAM, 0.94)])
    ellipse(420, 455, 78, 62, CREAM)
    ellipse(604, 455, 78, 62, CREAM)
    # muzzle
    ellipse(512, 468, 108, 78, CREAM)
    fur_strokes(512, 468, 100, 70, 420, [CREAM, shade(CREAM, 0.93)])
    # nose
    ellipse(512, 428, 46, 34, (44, 32, 30))
    ellipse(496, 416, 16, 10, (120, 105, 100))
    # mouth: tiny innocent whistle, lips pursed to one side
    curve([(512, 460), (512, 492), (478, 508)], 6, INK)
    ellipse(452, 506, 17, 13, (120, 70, 60))
    ellipse(452, 506, 9, 7, (70, 38, 34))
    arc(560, 492, 42, 26, 0.15 * math.pi, 0.75 * math.pi, 5, INK)
    # freckle dots on muzzle
    for _ in range(26):
        stamp(rng.randrange(440, 585), rng.randrange(455, 515), 2, GOLD_DD)
    # eyes: huge, side-glancing away from the shadow, brows raised high
    for ex in (425, 599):
        ellipse(ex, 348, 47, 54, (255, 252, 244))
        ellipse(ex + 20, 356, 27, 32, (74, 46, 28))       # iris pushed sideways
        ellipse(ex + 22, 358, 15, 19, (30, 20, 16))
        stamp(ex + 13, 344, 8, (255, 255, 255))
        stamp(ex + 30, 368, 4, (255, 255, 255))
        arc(ex, 348, 47, 54, math.pi * 1.02, math.pi * 1.98, 7, INK)  # upper lid
        arc(ex, 356, 47, 54, math.pi * 0.15, math.pi * 0.85, 4, GOLD_DD)
        # raised innocent brow
        arc(ex, 268, 52, 30, math.pi * 1.08, math.pi * 1.92, 10, GOLD_DD)
    # blush of pure innocence
    ellipse(385, 440, 34, 20, (240, 160, 130), 0.45)
    ellipse(639, 440, 34, 20, (240, 160, 130), 0.45)

    # fluff wig + beard: the evidence worn as a costume
    for i in range(15):
        t = math.pi * (0.05 + 0.9 * i / 14)
        x = 512 + 185 * math.cos(t + math.pi)
        y = 205 - 42 * math.sin(t)
        fluff_clump(int(x), int(y), rng.randrange(27, 44))
    fluff_clump(512, 172, 48)
    fluff_clump(435, 192, 38)
    fluff_clump(590, 192, 38)
    for bx in range(430, 600, 26):
        fluff_clump(bx, 548 + rng.randrange(-8, 14), rng.randrange(24, 40))
    # stray fluff stuck to chest and paws
    for cx, cy in [(470, 660), (560, 720), (512, 800), (242, 240), (798, 240),
                   (380, 760), (650, 770)]:
        fluff_clump(cx, cy, rng.randrange(20, 34))
    OX, OY, S = 0, 0, 1.0


def grain():
    for _ in range(90000):
        x = rng.randrange(W)
        y = rng.randrange(H)
        i = (y * W + x) * 3
        d = rng.randrange(-9, 10)
        px[i] = max(0, min(255, px[i] + d))
        px[i + 1] = max(0, min(255, px[i + 1] + d))
        px[i + 2] = max(0, min(255, px[i + 2] + d))


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    room()
    betraying_shadow()
    fluff_field(back=True)
    cushion_wreckage()
    dog()
    fluff_field(back=False)
    grain()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out}: {size} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
