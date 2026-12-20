#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Draws one funny picture: a dramatically guilty orange tabby sitting beside a freshly
knocked-over coffee mug, working very hard to look innocent.

Pure Python standard library only (math, os, struct, sys, zlib).
Writes <OUTPUT_DIR>/entry.png (OUTPUT_DIR defaults to /output), 1024x1024 RGB PNG.
Deterministic: no randomness, no time; two runs are byte-identical.
"""
import math
import os
import struct
import sys
import zlib

SS = 2                      # supersample factor (render at 2048x2048, box-downsample)
FW = FH = 1024              # final image size
W = FW * SS
H = FH * SS


# --------------------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)


def _row(cv, y, xa, xb, rgb, alpha):
    if xa < 0:
        xa = 0
    if xb > cv.w:
        xb = cv.w
    if xb <= xa:
        return
    base = (y * cv.w + xa) * 3
    n = (xb - xa) * 3
    r, g, b = rgb
    if alpha >= 0.999:
        cv.buf[base:base + n] = bytes((r, g, b)) * (xb - xa)
    else:
        buf = cv.buf
        ia = 1.0 - alpha
        ar, ag, ab = r * alpha, g * alpha, b * alpha
        for i in range(base, base + n, 3):
            buf[i] = int(buf[i] * ia + ar)
            buf[i + 1] = int(buf[i + 1] * ia + ag)
            buf[i + 2] = int(buf[i + 2] * ia + ab)


# ------------------------------------------------------------------ shape primitives

def fill_ellipse_px(cv, cx, cy, rx, ry, rgb, alpha=1.0):
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(cv.h - 1, int(math.ceil(cy + ry)))
    inv = 1.0 / (ry * ry)
    for y in range(y0, y1 + 1):
        dy = (y + 0.5) - cy
        q = 1.0 - dy * dy * inv
        if q <= 0.0:
            continue
        hw = rx * math.sqrt(q)
        xa = int(round(cx - hw))
        xb = int(round(cx + hw))
        if xb > xa:
            _row(cv, y, xa, xb, rgb, alpha)


def ellipse(cv, cx, cy, rx, ry, rgb, alpha=1.0):
    """Filled ellipse; coordinates in final 1024 space."""
    fill_ellipse_px(cv, cx * SS, cy * SS, rx * SS, ry * SS, rgb, alpha)


def circle(cv, cx, cy, r, rgb, alpha=1.0):
    ellipse(cv, cx, cy, r, r, rgb, alpha)


def fill_poly_px(cv, pts, rgb, alpha=1.0):
    n = len(pts)
    if n < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(cv.h - 1, int(math.ceil(max(ys))))
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        x0, y0e = pts[n - 1]
        for i in range(n):
            x1, y1e = pts[i]
            if (y0e <= yc < y1e) or (y1e <= yc < y0e):
                xs.append(x0 + (yc - y0e) * (x1 - x0) / (y1e - y0e))
            x0, y0e = x1, y1e
        if not xs:
            continue
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = int(round(xs[k]))
            xb = int(round(xs[k + 1]))
            if xb > xa:
                _row(cv, y, xa, xb, rgb, alpha)


def poly(cv, pts, rgb, alpha=1.0):
    """Filled polygon; coordinates in final 1024 space."""
    fill_poly_px(cv, [(x * SS, y * SS) for x, y in pts], rgb, alpha)


def thick_line(cv, pts, width, rgb, alpha=1.0, cap_steps=10):
    """Thick polyline with round caps/joins (rasterized as capsule polygons)."""
    P = [(x * SS, y * SS) for x, y in pts]
    R = width * SS * 0.5
    for i in range(len(P) - 1):
        ax, ay = P[i]
        bx, by = P[i + 1]
        ang = math.atan2(by - ay, bx - ax)
        p = []
        for k in range(cap_steps + 1):
            a = ang + math.pi * 0.5 + math.pi * k / cap_steps
            p.append((ax + R * math.cos(a), ay + R * math.sin(a)))
        for k in range(cap_steps + 1):
            a = ang - math.pi * 0.5 + math.pi * k / cap_steps
            p.append((bx + R * math.cos(a), by + R * math.sin(a)))
        fill_poly_px(cv, p, rgb, alpha)


def vertical_gradient(cv, x0, y0, x1, y1, c_top, c_bot, alpha=1.0):
    """Vertical gradient rectangle in final 1024 coords."""
    X0 = max(0, int(x0 * SS))
    X1 = min(cv.w, int(x1 * SS))
    Y0 = max(0, int(y0 * SS))
    Y1 = min(cv.h, int(y1 * SS))
    if Y1 <= Y0 or X1 <= X0:
        return
    span = (Y1 - Y0 - 1) if Y1 - Y0 > 1 else 1
    r0, g0, b0 = c_top
    r1, g1, b1 = c_bot
    for y in range(Y0, Y1):
        t = (y - Y0) / span
        r = r0 + (r1 - r0) * t
        g = g0 + (g1 - g0) * t
        b = b0 + (b1 - b0) * t
        _row(cv, y, X0, X1, (int(r), int(g), int(b)), alpha)


def glow(cv, cx, cy, radius, rgb, strength):
    """Soft radial glow in final 1024 coords."""
    CX = cx * SS
    CY = cy * SS
    R = radius * SS
    r, g, b = rgb
    x0 = max(0, int(CX - R))
    x1 = min(cv.w - 1, int(CX + R))
    y0 = max(0, int(CY - R))
    y1 = min(cv.h - 1, int(CY + R))
    inv = 1.0 / R
    buf = cv.buf
    w3 = cv.w * 3
    for y in range(y0, y1 + 1):
        dy = (y + 0.5) - CY
        dy2 = dy * dy
        base = y * w3
        for x in range(x0, x1 + 1):
            dx = (x + 0.5) - CX
            d = math.sqrt(dx * dx + dy2) * inv
            if d >= 1.0:
                continue
            a = strength * (1.0 - d) * (1.0 - d)
            i = base + x * 3
            ia = 1.0 - a
            buf[i] = int(buf[i] * ia + r * a)
            buf[i + 1] = int(buf[i + 1] * ia + g * a)
            buf[i + 2] = int(buf[i + 2] * ia + b * a)


def rounded_rect(cv, x0, y0, x1, y1, rad, rgb, alpha=1.0):
    """Rounded rectangle in final 1024 coords (rect + four corner circles)."""
    if x1 - x0 < 2 * rad:
        rad = (x1 - x0) * 0.5
    if y1 - y0 < 2 * rad:
        rad = (y1 - y0) * 0.5
    fill_rect(cv, x0 + rad, y0, x1 - rad, y1, rgb, alpha)
    fill_rect(cv, x0, y0 + rad, x1, y1 - rad, rgb, alpha)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        ellipse(cv, cx, cy, rad, rad, rgb, alpha)


def fill_rect(cv, x0, y0, x1, y1, rgb, alpha=1.0):
    X0 = max(0, int(round(x0 * SS)))
    X1 = min(cv.w, int(round(x1 * SS)))
    Y0 = max(0, int(round(y0 * SS)))
    Y1 = min(cv.h, int(round(y1 * SS)))
    for y in range(Y0, Y1):
        _row(cv, y, X0, X1, rgb, alpha)


def arc_pts(cx, cy, rx, ry, t0_deg, t1_deg, steps=20):
    pts = []
    for i in range(steps + 1):
        t = math.radians(t0_deg + (t1_deg - t0_deg) * i / steps)
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    return pts


# --------------------------------------------------------------------------- palette

WALL_TOP = (247, 232, 206)
WALL_BOT = (241, 217, 180)
COUNTER_TOP = (224, 178, 122)
COUNTER_BOT = (200, 146, 92)
EDGE_DARK = (176, 122, 69)
GRAIN = (176, 123, 79)
HORIZON = (214, 173, 122)

FUR = (232, 149, 90)
FUR_SHADE = (201, 111, 53)
FUR_LIGHT = (244, 180, 124)
FUR_PALE = (249, 192, 138)
CREAM = (247, 227, 200)
EAR_PINK = (242, 184, 196)
STRIPE = (196, 105, 50)
BROW = (168, 91, 42)

EYE_RIM = (138, 74, 38)
SCLERA = (255, 253, 245)
IRIS = (217, 138, 61)
PUPIL = (43, 26, 18)
NOSE = (232, 143, 160)
NOSE_DARK = (208, 112, 132)
NOSE_SHINE = (255, 201, 210)
INK = (74, 46, 28)
WHISKER = (255, 244, 220)

COFFEE = (107, 63, 30)
COFFEE_DARK = (74, 42, 20)
CARAMEL = (169, 113, 60)
CARAMEL_LIGHT = (197, 138, 78)
GLINT = (255, 240, 216)

MUG = (244, 239, 230)
MUG_SHADE = (216, 207, 192)
MUG_HILITE = (255, 255, 255)
MUG_HEART = (232, 115, 122)

SHADOW = (74, 46, 28)


# --------------------------------------------------------------------------- scene parts

def draw_room(cv):
    # wall
    vertical_gradient(cv, 0, 0, 1024, 644, WALL_TOP, WALL_BOT)
    # soft warm lamp glow top-right, centred on the bulb
    glow(cv, 860, 128, 330, (255, 236, 178), 0.52)
    # small muted plant on the far-left counter, out of the way
    for a, b, wd, col in [
        ((98, 588), (86, 520), 18, (157, 176, 138)),
        ((86, 520), (70, 484), 13, (134, 156, 118)),
        ((98, 588), (116, 518), 18, (150, 170, 132)),
        ((116, 518), (134, 494), 12, (134, 156, 118)),
        ((98, 586), (100, 506), 15, (166, 184, 148)),
        ((100, 506), (108, 474), 11, (134, 156, 118)),
    ]:
        thick_line(cv, [a, b], wd, col)
    poly(cv, [(64, 596), (130, 596), (120, 654), (74, 654)], (198, 138, 104))
    rounded_rect(cv, 58, 586, 136, 602, 6, (180, 120, 88))
    fill_rect(cv, 82, 612, 104, 620, (176, 118, 86), 0.55)
    # pendant lamp: cord, amber dome, dark rim, glowing bulb
    thick_line(cv, [(860, 0), (860, 56)], 5, (112, 80, 54))
    ellipse(cv, 860, 74, 64, 46, (224, 158, 82))
    ellipse(cv, 840, 60, 26, 13, (255, 212, 138), 0.8)
    polygon_pts = [(794, 92), (926, 92), (916, 122), (804, 122)]
    poly(cv, polygon_pts, (186, 120, 58))
    circle(cv, 860, 130, 26, (255, 240, 186))
    circle(cv, 860, 130, 17, (255, 252, 232))
    # counter surface
    vertical_gradient(cv, 0, 640, 1024, 1024, COUNTER_TOP, COUNTER_BOT)
    # soft horizon line
    fill_rect(cv, 0, 637, 1024, 643, HORIZON, 0.85)
    # counter front edge
    vertical_gradient(cv, 0, 972, 1024, 1024, (188, 134, 82), (166, 114, 64))
    fill_rect(cv, 0, 972, 1024, 976, (214, 170, 116), 0.7)
    # sparse wood grain
    grain_lines = [
        [(20, 684), (240, 676), (520, 688), (800, 680), (1010, 690)],
        [(0, 756), (270, 748), (560, 760), (850, 750)],
        [(120, 838), (390, 832), (660, 842), (1010, 834)],
        [(40, 910), (300, 904), (560, 914), (880, 906)],
        [(540, 712), (700, 708), (860, 714)],
        [(160, 720), (290, 716)],
    ]
    for ln in grain_lines:
        thick_line(cv, ln, 3.5, GRAIN, 0.38)


def draw_cat_shadow(cv):
    ellipse(cv, 392, 828, 272, 46, SHADOW, 0.12)
    ellipse(cv, 392, 826, 232, 38, SHADOW, 0.26)


def draw_cat_body(cv):
    # torso / pear body with subtle darker rim against the wall
    ellipse(cv, 382, 648, 176.5, 186.5, FUR_SHADE)
    ellipse(cv, 382, 648, 172, 182, FUR)
    # bottom shading (inside body)
    ellipse(cv, 382, 760, 118, 52, FUR_SHADE, 0.42)
    # warm rim light on upper-left of body
    ellipse(cv, 300, 590, 52, 78, FUR_LIGHT, 0.45)
    # back stripes (left flank)
    thick_line(cv, [(264, 540), (292, 531), (322, 535)], 12, STRIPE, 0.92)
    thick_line(cv, [(251, 592), (284, 581), (318, 585)], 12, STRIPE, 0.92)
    thick_line(cv, [(245, 650), (278, 639), (314, 643)], 12, STRIPE, 0.92)
    # cream belly / chest
    ellipse(cv, 450, 654, 82, 118, CREAM)
    ellipse(cv, 442, 620, 34, 40, (255, 244, 224), 0.6)
    # prim, tucked paw (front centre)
    ellipse(cv, 452, 746, 40, 28, FUR_SHADE, 0.55)
    ellipse(cv, 452, 740, 38, 26, FUR_PALE)
    thick_line(cv, [(438, 730), (438, 750)], 3.5, FUR_SHADE, 0.7)
    thick_line(cv, [(452, 730), (452, 752)], 3.5, FUR_SHADE, 0.7)
    thick_line(cv, [(466, 730), (466, 750)], 3.5, FUR_SHADE, 0.7)


def draw_cat_tail(cv):
    tail = [(238, 700), (224, 752), (252, 806), (318, 836), (398, 842),
            (470, 832), (526, 806), (548, 768), (542, 730)]
    thick_line(cv, tail, 48, FUR_SHADE)      # subtle darker edge
    thick_line(cv, tail, 42, FUR)
    # highlight along the top/right rim of the tail curve
    thick_line(cv, [(248, 798), (318, 826), (398, 832), (466, 822),
                    (514, 800)], 8, FUR_LIGHT, 0.65)
    # stripes wrapped across the tail
    thick_line(cv, [(212, 734), (244, 726)], 13, STRIPE, 0.95)
    thick_line(cv, [(222, 782), (247, 766)], 13, STRIPE, 0.95)
    thick_line(cv, [(350, 820), (354, 854)], 13, STRIPE, 0.95)
    thick_line(cv, [(472, 810), (487, 840)], 13, STRIPE, 0.95)
    # rounded tail tip
    ellipse(cv, 542, 730, 20, 21, FUR)
    ellipse(cv, 540, 730, 12, 12, FUR_LIGHT, 0.75)


def draw_ears(cv):
    # airplane ears: flattened sideways/back along the head, pointed tips,
    # much shorter and narrower than before, small pink inner patches
    # left ear
    poly(cv, [(350, 200), (244, 218), (186, 250), (248, 276), (338, 286)], FUR_SHADE)
    poly(cv, [(344, 206), (248, 224), (198, 250), (252, 268), (332, 278)], FUR)
    poly(cv, [(308, 240), (262, 248), (236, 256), (264, 264), (304, 264)], EAR_PINK)
    # right ear
    poly(cv, [(480, 200), (586, 218), (644, 250), (582, 276), (492, 286)], FUR_SHADE)
    poly(cv, [(486, 206), (582, 224), (632, 250), (578, 268), (498, 278)], FUR)
    poly(cv, [(522, 240), (568, 248), (594, 256), (566, 264), (526, 264)], EAR_PINK)
    # little inner-ear tufts
    thick_line(cv, [(250, 252), (272, 250)], 4, (255, 220, 226), 0.8)
    thick_line(cv, [(580, 252), (558, 250)], 4, (255, 220, 226), 0.8)


def draw_cat_head(cv):
    # head with subtle darker rim against the wall
    ellipse(cv, 415, 350, 177, 155, FUR_SHADE)
    ellipse(cv, 415, 350, 172, 150, FUR)
    # softer darker underside of head
    ellipse(cv, 415, 438, 118, 52, FUR_SHADE, 0.36)
    # cheek stripes
    thick_line(cv, [(270, 420), (298, 426)], 9, STRIPE, 0.9)
    thick_line(cv, [(268, 444), (292, 450)], 9, STRIPE, 0.9)
    thick_line(cv, [(560, 420), (532, 426)], 9, STRIPE, 0.9)
    thick_line(cv, [(562, 444), (538, 450)], 9, STRIPE, 0.9)
    # cheek fluff tufts (small, silhouette detail)
    poly(cv, [(246, 392), (222, 402), (244, 414)], FUR)
    poly(cv, [(584, 392), (608, 402), (586, 414)], FUR)

    # ---- eyes: huge and round, but heavy-lidded (caught, not shocked); pupils
    #      dart DOWN-RIGHT back toward the mug/crime scene, leaving a big clear
    #      white of eye on the upper-left side (classic side-eye)
    for ex in (322, 462):
        ellipse(cv, ex, 352, 57, 60, EYE_RIM)
        ellipse(cv, ex, 352, 52, 55, SCLERA)
        ellipse(cv, ex + 16, 365, 27, 29, IRIS)
        ellipse(cv, ex + 14, 367, 21, 23, (196, 116, 46), 0.7)
        ellipse(cv, ex + 21, 369, 13.5, 18, PUPIL)
        circle(cv, ex + 10, 353, 6.0, (255, 255, 255))
        circle(cv, ex + 27, 381, 2.8, (255, 255, 255), 0.9)
        # heavy upper lid: fur cap lowered over the top of the eye + lid crease line
        ellipse(cv, ex, 286, 57, 42, FUR)
        thick_line(cv, [(ex - 52, 302), (ex - 46, 311), (ex - 36, 318.5),
                        (ex - 24, 324), (ex, 328), (ex + 24, 324),
                        (ex + 36, 318.5), (ex + 46, 311), (ex + 52, 302)],
                   4.5, EYE_RIM, 0.85)
    # warm rim light from upper-left on the forehead / brows (after the lid caps
    # so it falls smoothly across fur and lids alike)
    ellipse(cv, 352, 262, 66, 34, FUR_LIGHT, 0.5)
    # tiny lower-lid worry lines under eyes
    thick_line(cv, [(298, 414), (322, 418), (346, 414)], 5, FUR_SHADE, 0.65)
    thick_line(cv, [(438, 414), (462, 418), (486, 414)], 5, FUR_SHADE, 0.65)

    # forehead tabby stripes
    thick_line(cv, [(388, 214), (390, 252)], 11, STRIPE, 0.95)
    thick_line(cv, [(415, 208), (415, 248)], 11, STRIPE, 0.95)
    thick_line(cv, [(442, 214), (440, 252)], 11, STRIPE, 0.95)

    # ---- worried brows, slightly asymmetrical: the left one hitched higher
    thick_line(cv, [(276, 282), (306, 265), (342, 254)], 12, BROW)
    thick_line(cv, [(502, 278), (474, 269), (440, 262)], 11, BROW)

    # ---- nose
    ellipse(cv, 388, 420, 17, 12, NOSE)
    ellipse(cv, 388, 425, 10, 6, NOSE_DARK, 0.8)
    circle(cv, 382, 415, 4, NOSE_SHINE, 0.9)

    # ---- tight little mouth: philtrum + flat line
    thick_line(cv, [(388, 431), (388, 443)], 5, INK)
    thick_line(cv, [(374, 445), (402, 445)], 6, INK)

    # ---- whiskers
    thick_line(cv, [(300, 412), (240, 396), (178, 392)], 4.5, WHISKER, 0.95)
    thick_line(cv, [(298, 424), (236, 422), (168, 426)], 4.5, WHISKER, 0.95)
    thick_line(cv, [(302, 436), (244, 448), (190, 466)], 4.5, WHISKER, 0.95)
    thick_line(cv, [(484, 410), (546, 394), (610, 390)], 4.5, WHISKER, 0.95)
    thick_line(cv, [(486, 422), (550, 420), (616, 424)], 4.5, WHISKER, 0.95)
    thick_line(cv, [(482, 434), (542, 446), (598, 464)], 4.5, WHISKER, 0.95)

    # ---- coffee droplets caught on the whiskers
    draw_droplet(cv, 232, 404, 8, 1.0, 255)
    draw_droplet(cv, 560, 400, 8, 1.0, 255)
    draw_droplet(cv, 556, 454, 7, 0.95, 255)
    # small coffee smudge on chin
    ellipse(cv, 416, 468, 12, 6, COFFEE, 0.75)


def draw_droplet(cv, x, y, r, alpha=1.0, tail_deg=245):
    """Little glossy coffee droplet with a tail pointing back along tail_deg."""
    t = math.radians(tail_deg)
    tx = x + math.cos(t) * r * 2.0
    ty = y + math.sin(t) * r * 2.0
    nx = -math.sin(t) * r * 0.72
    ny = math.cos(t) * r * 0.72
    for k in range(4):
        f = k / 4.0
        g = (k + 1) / 4.0
        ax = x + (tx - x) * f
        ay = y + (ty - y) * f
        bx = x + (tx - x) * g
        by = y + (ty - y) * g
        w0 = 1.0 - f * 0.92
        w1 = 1.0 - g * 0.92
        poly(cv, [(ax + nx * w0, ay + ny * w0), (bx + nx * w1, by + ny * w1),
                  (bx - nx * w1, by - ny * w1), (ax - nx * w0, ay - ny * w0)],
             COFFEE, alpha)
    circle(cv, x, y, r * 1.25, COFFEE, alpha)
    circle(cv, x - r * 0.35, y - r * 0.35, r * 0.34, CARAMEL_LIGHT, 0.85 * alpha)


def draw_hover_paw(cv):
    # bent arm pulled well back from the mug; paw raised mid-air between chest and mug
    # in a frozen "who, me?" gesture
    arm = [(500, 622), (548, 672), (588, 646)]
    thick_line(cv, arm, 47, FUR_SHADE, 0.92, cap_steps=12)
    thick_line(cv, arm, 42, FUR, 1.0, cap_steps=12)
    # coffee smear on the forearm
    ellipse(cv, 578, 661, 13, 8, COFFEE, 0.55)
    # paw pad (dark rim then pale paw)
    ellipse(cv, 610, 634, 42, 38, FUR_SHADE, 0.9)
    ellipse(cv, 606, 630, 38, 34, FUR_PALE)
    # splayed toes fanned up-right (each dark-rimmed so they read separately)
    toes = [(632, 606), (646, 626), (638, 650)]
    for tx, ty in toes:
        ellipse(cv, tx + 1, ty + 3, 14, 13, FUR_SHADE, 0.88)
        ellipse(cv, tx, ty, 13, 12, FUR_PALE)
    # tiny toe creases
    thick_line(cv, [(624, 616), (630, 622)], 4, FUR_SHADE, 0.75)
    thick_line(cv, [(632, 640), (627, 644)], 4, FUR_SHADE, 0.75)
    # coffee stain clearly visible on the guilty paw
    ellipse(cv, 606, 640, 17, 11, COFFEE, 0.85)
    ellipse(cv, 601, 643, 6, 3.5, CARAMEL_LIGHT, 0.85)
    circle(cv, 614, 636, 2.5, CARAMEL_LIGHT, 0.7)


def draw_sweat(cv):
    """One small blue sweat bead on the temple: classic 'caught' panic."""
    rim = (118, 182, 214)
    fillc = (180, 228, 246)
    poly(cv, [(515, 231), (502, 254), (528, 254)], rim)
    circle(cv, 515, 256, 15, rim)
    poly(cv, [(515, 235), (505, 254), (525, 254)], fillc)
    circle(cv, 515, 256, 12, fillc)
    circle(cv, 510, 252, 4.2, (246, 252, 255), 0.95)
    circle(cv, 520, 261, 2.4, (246, 252, 255), 0.9)


def draw_mug(cv):
    # shadow
    ellipse(cv, 820, 818, 176, 30, SHADOW, 0.12)
    ellipse(cv, 816, 814, 140, 22, SHADOW, 0.3)

    # mug body (lying on its side, mouth facing left toward the cat)
    poly(cv, [(722, 703), (870, 712), (884, 752), (870, 794), (722, 799)], MUG)
    ellipse(cv, 868, 753, 33, 42, MUG)
    # shading along the bottom and right end of the mug
    ellipse(cv, 812, 790, 84, 11, MUG_SHADE, 0.85)
    ellipse(cv, 880, 760, 20, 28, MUG_SHADE, 0.55)
    # bright rim light along the top edge
    thick_line(cv, [(740, 711), (804, 715), (866, 723)], 7, MUG_HILITE, 0.9)

    # handle: smooth, generously curved oval loop (classic round mug-handle arch)
    # on the upper-right/top side, both feet buried into the mug body
    # contact shading at the two joins (on the body, around where the loop lands)
    ellipse(cv, 810, 714, 15, 9, MUG_SHADE, 0.85)
    ellipse(cv, 882, 719, 15, 9, MUG_SHADE, 0.85)
    hcx, hcy, hrx, hry = 846.0, 714.0, 38.0, 46.0
    arc = []
    for k in range(41):
        t = math.radians(165.0 + 210.0 * k / 40.0)
        arc.append((hcx + hrx * math.cos(t), hcy + hry * math.sin(t)))
    thick_line(cv, arc, 22, MUG_SHADE, cap_steps=10)
    thick_line(cv, arc, 17, MUG, cap_steps=10)
    # sheen following the upper-left of the round loop
    sheen = []
    for k in range(17):
        t = math.radians(198.0 + 112.0 * k / 16.0)
        sheen.append((hcx - 2 + (hrx - 3) * math.cos(t),
                      hcy - 2 + (hry - 4) * math.sin(t)))
    thick_line(cv, sheen, 5, MUG_HILITE, 0.85, cap_steps=8)
    # shading where the loop feet tuck down into the body at both joins
    thick_line(cv, [(816, 696), (815, 712)], 6, MUG_SHADE, 0.7)
    thick_line(cv, [(878, 698), (880, 715)], 6, MUG_SHADE, 0.7)

    # heart print on the mug (nudged left/down so it sits clear of the handle foot)
    circle(cv, 776, 756, 14, MUG_HEART)
    circle(cv, 796, 756, 14, MUG_HEART)
    poly(cv, [(763, 762), (809, 762), (786, 791)], MUG_HEART)
    circle(cv, 772, 751, 4.2, (255, 208, 212), 0.85)

    # mouth: cream rim ring + dark coffee interior
    ellipse(cv, 722, 751, 35, 49, MUG_SHADE)
    ellipse(cv, 720, 751, 34, 47, MUG)
    ellipse(cv, 725, 752, 25, 39, (74, 46, 28))
    ellipse(cv, 730, 764, 12, 9, (126, 78, 40), 0.85)
    ellipse(cv, 732, 766, 5, 3, CARAMEL_LIGHT, 0.7)


def draw_spill(cv):
    # clear short coffee stream pouring out of the mug mouth and running down-left
    stream = [(721, 770), (709, 800), (688, 826), (656, 852)]
    thick_line(cv, stream, 34, COFFEE)
    # puddle union (left open below the mouth so the stream visibly bridges the gap)
    lobes = [
        (800, 888, 190, 70),
        (668, 860, 74, 42),
        (738, 922, 124, 42),
        (948, 878, 56, 38),
        (778, 838, 46, 28),
        (876, 906, 70, 36),
        (612, 820, 34, 24),
    ]
    for cx, cy, rx, ry in lobes:
        ellipse(cv, cx, cy, rx, ry, COFFEE)
    # splash spur shooting up-left from the puddle
    thick_line(cv, [(628, 806), (606, 786), (590, 768)], 30, COFFEE, cap_steps=12)
    circle(cv, 606, 787, 18, COFFEE)
    circle(cv, 590, 768, 12, COFFEE)
    circle(cv, 580, 757, 7, COFFEE)

    # glossy shimmer running down the stream from the mug mouth
    thick_line(cv, [(713, 784), (699, 810), (680, 830), (660, 847)], 9, CARAMEL, 0.9)
    ellipse(cv, 711, 792, 5, 9, GLINT, 0.55)
    ellipse(cv, 693, 818, 4, 7, GLINT, 0.45)

    # caramel highlight streaks on the glossy puddle
    thick_line(cv, [(636, 860), (700, 845), (770, 848), (844, 866)], 15, CARAMEL, 0.92)
    thick_line(cv, [(744, 902), (824, 918), (912, 914)], 13, CARAMEL, 0.88)
    ellipse(cv, 690, 884, 48, 14, CARAMEL_LIGHT, 0.72)
    ellipse(cv, 884, 894, 52, 13, CARAMEL_LIGHT, 0.6)
    ellipse(cv, 772, 844, 40, 10, CARAMEL_LIGHT, 0.62)
    ellipse(cv, 680, 930, 44, 10, CARAMEL, 0.5)
    # shadowed edges inside the puddle / under the falling stream
    ellipse(cv, 694, 842, 22, 11, COFFEE_DARK, 0.5)
    ellipse(cv, 906, 938, 54, 12, COFFEE_DARK, 0.35)
    # specular glints
    ellipse(cv, 662, 872, 15, 6, GLINT, 0.8)
    ellipse(cv, 804, 860, 18, 7, GLINT, 0.72)
    ellipse(cv, 726, 930, 11, 5, GLINT, 0.7)
    ellipse(cv, 892, 886, 12, 5, GLINT, 0.6)

    # mid-air droplets from the splash
    draw_droplet(cv, 598, 750, 10, 1.0, 235)
    draw_droplet(cv, 608, 720, 7, 1.0, 240)
    draw_droplet(cv, 640, 732, 6, 1.0, 230)
    draw_droplet(cv, 938, 778, 8, 1.0, 300)
    # stray drops on the counter
    draw_droplet(cv, 558, 812, 5, 1.0, 250)
    draw_droplet(cv, 1000, 824, 6, 1.0, 290)


def draw_paw_print(cv, x, y, s, rgb=COFFEE, alpha=0.8):
    """Coffee paw print pointing left (toes toward the cat)."""
    ellipse(cv, x, y, 15 * s, 12 * s, rgb, alpha)
    circle(cv, x - 17 * s, y - 10 * s, 5.5 * s, rgb, alpha)
    circle(cv, x - 21 * s, y + 1 * s, 5.5 * s, rgb, alpha)
    circle(cv, x - 17 * s, y + 11 * s, 5.5 * s, rgb, alpha)


def draw_paw_prints(cv):
    draw_paw_print(cv, 560, 852, 1.0)
    draw_paw_print(cv, 508, 894, 0.88)
    # faint highlight inside each pad so prints read as wet coffee
    ellipse(cv, 556, 850, 8, 4, CARAMEL, 0.5)
    ellipse(cv, 505, 892, 7, 4, CARAMEL, 0.45)


def draw_wisp(cv, x0, y0, height, amp, waves, phase, w_base, w_top, alpha, steps=28):
    """Soft translucent curling steam wisp: gentle sine S-curve, tapering upward."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        pts.append((x0 + amp * math.sin(2.0 * math.pi * waves * t + phase),
                    y0 - height * t))
    # soft warm halo
    for i in range(steps):
        t = (i + 0.5) / steps
        w = (w_base + (w_top - w_base) * t) * 1.9
        thick_line(cv, [pts[i], pts[i + 1]], w, (208, 184, 148), alpha * 0.36, cap_steps=6)
    # bright translucent core
    for i in range(steps):
        t = (i + 0.5) / steps
        w = w_base + (w_top - w_base) * t
        thick_line(cv, [pts[i], pts[i + 1]], w, (255, 253, 247), alpha, cap_steps=6)


def draw_steam(cv):
    # two gentle curling wisps still rising from the fresh coffee
    draw_wisp(cv, 718, 704, 188, 15, 1.15, 0.4, 12, 4.5, 0.78)
    draw_wisp(cv, 746, 698, 126, 10, 1.05, 2.3, 9, 3.5, 0.66)


# --------------------------------------------------------------------------- caption

def draw_glyph(cv, ch, x, ytop, sx, sy, th, ink):
    """Stroke glyphs in a design box 0..46 high; returns advance width."""
    def P(px, py):
        return (x + px * sx, ytop + py * sy)

    def L(pts, t=th):
        thick_line(cv, [P(a, b) for a, b in pts], t, ink)

    if ch == 'I':
        w = 12
        L([(6, 5), (6, 41)])
    elif ch == 'w':
        w = 36
        L([(3, 8), (10, 40), (18, 21), (26, 40), (33, 8)])
    elif ch == 'a':
        w = 30
        L(arc_pts(13, 27, 10, 13, 0, 360, 24))
        L([(24, 14), (24, 41)])
    elif ch == 's':
        w = 30
        L([(25, 12), (17, 6), (7, 8), (5, 16), (12, 21), (22, 24),
           (26, 31), (22, 39), (12, 41), (4, 36)])
    elif ch == 'f':
        w = 30
        L([(15, 41), (15, 14), (18, 6), (25, 5), (29, 8)])
        L([(4, 18), (26, 18)])
    elif ch == 'r':
        w = 28
        L([(8, 41), (8, 10)])
        L([(8, 20), (13, 11), (20, 7), (26, 9)])
    elif ch == 'm':
        w = 36
        L([(5, 41), (5, 11)])
        L([(5, 16), (9, 8), (15, 8), (18, 15), (18, 41)])
        L([(18, 16), (22, 8), (28, 8), (31, 15), (31, 41)])
    elif ch == 'e':
        w = 32
        L(arc_pts(16, 27, 11, 14, 35, 325, 26))
        L([(5, 27), (27, 27)])
    elif ch == 'd':
        w = 32
        L(arc_pts(14, 27, 10, 13, 0, 360, 24))
        L([(25, 4), (25, 41)])
    elif ch == '.':
        w = 12
        circle(cv, x + 6 * sx, ytop + 40 * sy, 5.5 * (sx + sy) * 0.5, ink)
    else:
        w = 14
    return w


def draw_caption(cv):
    # soft card shadow
    rounded_rect(cv, 50, 906, 484, 986, 24, (60, 38, 22), 0.22)
    # card border + cream fill
    rounded_rect(cv, 40, 896, 474, 978, 24, (169, 113, 60))
    rounded_rect(cv, 45, 901, 469, 973, 19, (255, 247, 230))
    # text "I was framed."
    text = "I was framed."
    th = 9.0
    sy = 42.0 / 46.0
    sx = 0.92
    widths = {'I': 12, 'w': 36, 'a': 30, 's': 30, 'f': 30, 'r': 28,
              'm': 36, 'e': 32, 'd': 32, '.': 12, ' ': 15}
    gap = 7.0
    total = 0.0
    for i, ch in enumerate(text):
        w = widths[ch] * (sx if ch != ' ' else 1.0)
        total += w
        if i + 1 < len(text):
            if ch == ' ' or text[i + 1] == ' ':
                total += 0.0
            else:
                total += gap
    # treat spaces via word gaps
    # (computed above with space width 15 already added via widths[' '])
    x = 44 + (426 - total) * 0.5
    ytop = 915
    for i, ch in enumerate(text):
        if ch == ' ':
            x += widths[' ']
            continue
        adv = draw_glyph(cv, ch, x, ytop, sx, sy, th, INK)
        x += adv * sx + gap


# --------------------------------------------------------------------------- assemble

def render():
    cv = Canvas(W, H)
    draw_room(cv)
    draw_cat_shadow(cv)
    draw_cat_body(cv)
    draw_cat_tail(cv)
    draw_ears(cv)
    draw_cat_head(cv)
    draw_sweat(cv)
    draw_hover_paw(cv)
    draw_mug(cv)
    draw_spill(cv)
    draw_paw_prints(cv)
    draw_steam(cv)
    draw_caption(cv)
    return cv


def downsample(cv):
    ow = cv.w // SS
    oh = cv.h // SS
    out = bytearray(ow * oh * 3)
    buf = cv.buf
    stride = cv.w * 3
    k = 0
    if SS == 2:
        for oy in range(oh):
            r0 = (oy * 2) * stride
            r1 = r0 + stride
            for ox in range(ow):
                j0 = r0 + ox * 6
                j1 = r1 + ox * 6
                out[k] = (buf[j0] + buf[j0 + 3] + buf[j1] + buf[j1 + 3]) >> 2
                out[k + 1] = (buf[j0 + 1] + buf[j0 + 4] + buf[j1 + 1] + buf[j1 + 4]) >> 2
                out[k + 2] = (buf[j0 + 2] + buf[j0 + 5] + buf[j1 + 2] + buf[j1 + 5]) >> 2
                k += 3
    else:
        src = SS * SS
        for oy in range(oh):
            for ox in range(ow):
                rs = gs = bs = 0
                for sy in range(SS):
                    base = (oy * SS + sy) * stride + ox * SS * 3
                    for sx in range(SS):
                        j = base + sx * 3
                        rs += buf[j]
                        gs += buf[j + 1]
                        bs += buf[j + 2]
                out[k] = rs // src
                out[k + 1] = gs // src
                out[k + 2] = bs // src
                k += 3
    return out


def encode_png(pixels, width, height):
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter: none
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    best = None
    for level, strategy in ((9, zlib.Z_DEFAULT_STRATEGY), (9, zlib.Z_FILTERED)):
        co = zlib.compressobj(level, zlib.DEFLATED, 15, 9, strategy)
        idat = co.compress(bytes(raw)) + co.flush()
        data = sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
        if best is None or len(data) < len(best):
            best = data
    return best


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    cv = render()
    pixels = downsample(cv)
    png = encode_png(pixels, FW, FH)
    with open(out_path, "wb") as f:
        f.write(png)
    sys.stdout.write("wrote %s (%d bytes, %dx%d)\n" % (out_path, len(png), FW, FH))


if __name__ == "__main__":
    main()
