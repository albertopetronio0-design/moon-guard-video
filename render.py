#!/usr/bin/env python3
"""Render a vertical story short: animated Roblox-ish scenes, word-timed captions, narration, drone bed."""
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import wave
import struct

from PIL import Image, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1080, 1920
FPS = 30
FONT_PATH = os.path.join(os.path.dirname(__file__), "fonts", "LuckiestGuy-Regular.ttf")
OUT = "output"
NARRATION = os.path.join(OUT, "narration.wav")
MUSIC = os.path.join(OUT, "bed.wav")
VIDEO = "output.mp4"

random.seed(7)

# ---------- fonts ----------
def font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()

F_TITLE = font(84)
F_CAPTION = font(96)
F_SMALL = font(46)

# ---------- helpers ----------
def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v

def lerp(a, b, t):
    return a + (b - a) * t

def ease_in_out(t):
    return 0.5 - 0.5 * math.cos(math.pi * clamp(t, 0.0, 1.0))

def mix(c1, c2, t):
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


# ---------- sky and glow ----------
def vgradient(size, top, bottom):
    w, h = size
    img = Image.new("RGB", (1, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.point((0, y), mix(top, bottom, y / max(1, h - 1)))
    return img.resize((w, h), Image.BILINEAR)

def glow(size, center, radius, color, strength=1.0, steps=9):
    layer = Image.new("RGB", size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(steps, 0, -1):
        r = radius * (1 + i * 0.32)
        s = int(255 * strength * (1 - i / (steps + 1)) ** 2)
        c = tuple(int(ch * s / 255) for ch in color)
        d.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r], fill=c)
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.35))

def stars(size, count=140, seed=1):
    rnd = random.Random(seed)
    layer = Image.new("RGB", size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x = rnd.uniform(0, size[0])
        y = rnd.uniform(0, size[1] * 0.62)
        r = rnd.choice([1, 1, 1, 2, 2, 3])
        v = rnd.randint(120, 255)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, min(255, v + 20)))
    return layer.filter(ImageFilter.GaussianBlur(0.7))


# ---------- characters ----------
SKIN = (232, 190, 158)
SKIN_SHADOW = (198, 152, 122)

def draw_kid(draw, x, y, h, mood="neutral", facing=1, holding_moon=False):
    """Roblox-ish blocky avatar. x,y = centre of feet. h = total height."""
    u = h / 100.0  # unit
    bw, bh = 26 * u, 34 * u   # body
    hw = 24 * u               # head half width
    cx = x
    feet = y

    skin = SKIN
    shirt = (86, 132, 222)
    pants = (54, 58, 78)
    if mood == "wet":
        skin = (200, 208, 214)
        shirt = (58, 78, 120)
    elif mood == "ghost":
        skin = (206, 214, 226)
        shirt = (48, 64, 104)

    # legs
    leg_h = 30 * u
    for dx in (-7 * u, 7 * u):
        draw.rounded_rectangle(
            [cx + dx - 6 * u, feet - leg_h, cx + dx + 6 * u, feet],
            radius=3 * u, fill=pants, outline=(18, 20, 30), width=max(1, int(1.6 * u)))
        draw.rounded_rectangle(
            [cx + dx - 7 * u, feet - 4 * u, cx + dx + 7 * u, feet],
            radius=2 * u, fill=(30, 32, 44), outline=(12, 14, 20), width=max(1, int(1.4 * u)))
    # torso
    torso_bottom = feet - leg_h
    torso_top = torso_bottom - bh
    draw.rounded_rectangle([cx - bw, torso_top, cx + bw, torso_bottom],
                           radius=4 * u, fill=shirt, outline=(16, 18, 28), width=max(1, int(2 * u)))
    # arms
    for side in (-1, 1):
        ax = cx + side * bw
        if holding_moon and side == 1:
            continue  # raised arm drawn later
        draw.rounded_rectangle([ax - 6 * u, torso_top + 3 * u, ax + 6 * u, torso_bottom - 4 * u],
                               radius=3 * u, fill=skin, outline=(16, 18, 28), width=max(1, int(1.6 * u)))
    # neck
    draw.rectangle([cx - 6 * u, torso_top - 4 * u, cx + 6 * u, torso_top + 2 * u], fill=skin)
    # head
    head_bottom = torso_top - 3 * u
    head_top = head_bottom - 2 * hw
    draw.rounded_rectangle([cx - hw, head_top, cx + hw, head_bottom],
                           radius=5 * u, fill=skin, outline=(16, 18, 28), width=max(1, int(2 * u)))
    # hair cap
    draw.rounded_rectangle([cx - hw, head_top, cx + hw, head_top + 8 * u],
                           radius=5 * u, fill=(40, 30, 26), outline=(16, 18, 28), width=max(1, int(1.6 * u)))

    ey = head_top + 15 * u
    ex = 8.5 * u
    eye_h = 7 * u
    pupil = 3.2 * u
    white = (250, 250, 255)
    for side in (-1, 1):
        exx = cx + side * ex
        if mood in ("shock", "fear", "horror"):
            eye_h = 10 * u
            pupil = 2.2 * u
        draw.ellipse([exx - 5 * u, ey - eye_h / 2, exx + 5 * u, ey + eye_h / 2],
                     fill=white, outline=(24, 24, 34), width=max(1, int(1.2 * u)))
        draw.ellipse([exx + facing * 0.8 * u - pupil, ey - pupil, exx + facing * 0.8 * u + pupil, ey + pupil],
                     fill=(22, 22, 30))
    # brows
    for side in (-1, 1):
        exx = cx + side * ex
        if mood in ("sad", "fear"):
            draw.line([exx - 5 * u, ey - 9 * u, exx + 5 * u, ey - 12 * u], fill=(30, 24, 22), width=max(1, int(2 * u)))
        elif mood in ("brave", "anger"):
            draw.line([exx - 5 * u, ey - 12 * u, exx + 5 * u, ey - 8 * u], fill=(30, 24, 22), width=max(1, int(2 * u)))
        elif mood in ("shock", "horror", "fear"):
            draw.line([exx - 5 * u, ey - 13 * u, exx + 5 * u, ey - 13 * u], fill=(30, 24, 22), width=max(1, int(2 * u)))

    my = head_top + 27 * u
    if mood in ("shock", "fear", "horror"):
        draw.ellipse([cx - 4 * u, my - 4 * u, cx + 4 * u, my + 6 * u], fill=(40, 20, 24),
                     outline=(20, 16, 22), width=max(1, int(1.2 * u)))
    elif mood == "sad":
        draw.arc([cx - 8 * u, my, cx + 8 * u, my + 9 * u], 200, 340, fill=(60, 30, 34), width=max(1, int(2 * u)))
    elif mood == "brave":
        draw.line([cx - 6 * u, my + 2 * u, cx + 6 * u, my + 2 * u], fill=(60, 30, 34), width=max(1, int(2.4 * u)))
    elif mood != "none":
        draw.arc([cx - 7 * u, my - 3 * u, cx + 7 * u, my + 8 * u], 20, 160, fill=(60, 30, 34), width=max(1, int(2 * u)))

    if holding_moon:
        # both arms up, moon between the hands
        for side in (-1, 1):
            ax = cx + side * bw
            draw.rounded_rectangle([ax - 6 * u, torso_top - 14 * u, ax + 6 * u, torso_top + 6 * u],
                                   radius=3 * u, fill=skin, outline=(16, 18, 28), width=max(1, int(1.6 * u)))
        mx, my2 = cx, torso_top - 22 * u
        r = 17 * u
        draw.ellipse([mx - r, my2 - r, mx + r, my2 + r], fill=(252, 250, 224), outline=(206, 200, 150), width=max(1, int(2 * u)))
        draw.ellipse([mx - 7 * u, my2 - 6 * u, mx - 1 * u, my2], fill=(224, 220, 190))
        draw.ellipse([mx + 4 * u, my2 + 3 * u, mx + 10 * u, my2 + 9 * u], fill=(224, 220, 190))
    return head_top


def draw_figure(draw, x, y, h, sway=0.0):
    """Tall black silhouette, white grin, long thin arms."""
    u = h / 100.0
    cx = x + sway * 6 * u
    body_w = 15 * u
    head_r = 15 * u
    head_cy = y - h + head_r
    draw.ellipse([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], fill=(6, 6, 12))
    # shoulders to floor, tapering
    draw.polygon([
        (cx - body_w * 0.8, head_cy + head_r * 0.7),
        (cx + body_w * 0.8, head_cy + head_r * 0.7),
        (cx + body_w * 1.15, y),
        (cx - body_w * 1.15, y),
    ], fill=(6, 6, 12))
    # arms, too long
    for side in (-1, 1):
        draw.line([(cx + side * body_w * 0.7, head_cy + head_r * 1.4),
                   (cx + side * body_w * 2.0, y - h * 0.30)], fill=(6, 6, 12), width=max(2, int(4 * u)))
    # grin
    gw = head_r * 0.95
    gy = head_cy + head_r * 0.15
    pts = []
    n = 14
    for i in range(n + 1):
        t = i / n
        px = cx - gw + 2 * gw * t
        py = gy + math.sin(t * math.pi) * (-head_r * 0.30) + (head_r * 0.16) * math.cos(t * math.pi * 2)
        pts.append((px, py))
    for i in range(n, -1, -1):
        t = i / n
        px = cx - gw + 2 * gw * t
        py = gy + math.sin(t * math.pi) * (-head_r * 0.05) + head_r * 0.30
        pts.append((px, py))
    draw.polygon(pts, fill=(244, 244, 236))
    # teeth gaps
    for i in range(1, 8):
        t = i / 8
        px = cx - gw + 2 * gw * t
        draw.line([(px, gy - head_r * 0.14), (px, gy + head_r * 0.26)], fill=(6, 6, 12), width=max(1, int(1.6 * u)))
    # eyes: two pale dots
    for side in (-1, 1):
        exx = cx + side * head_r * 0.38
        eyy = head_cy - head_r * 0.34
        draw.ellipse([exx - head_r * 0.10, eyy - head_r * 0.10, exx + head_r * 0.10, eyy + head_r * 0.10],
                     fill=(226, 232, 255))
    return head_cy


# ---------- sets ----------
def set_town_moon(size, t):
    w, h = size
    img = vgradient(size, (18, 22, 62), (72, 60, 108)).convert("RGB")
    img.paste(stars(size), (0, 0), None)
    # moon high
    mx, my, r = w * 0.74, h * 0.20, w * 0.16
    img = Image.alpha_composite(img.convert("RGBA"), glow(size, (mx, my), r * 1.05, (210, 220, 255), 0.85).convert("RGBA")).convert("RGB")
    d = ImageDraw.Draw(img)
    d.ellipse([mx - r, my - r, mx + r, my + r], fill=(248, 248, 226), outline=(214, 214, 188), width=4)
    d.ellipse([mx - r * 0.45, my - r * 0.30, mx - r * 0.10, my + r * 0.05], fill=(230, 230, 206))
    d.ellipse([mx + r * 0.18, my + r * 0.22, mx + r * 0.48, my + r * 0.52], fill=(230, 230, 206))
    # hills
    d.polygon([(0, h * 0.72), (w * 0.30, h * 0.60), (w * 0.62, h * 0.70), (w, h * 0.62), (w, h), (0, h)],
              fill=(22, 26, 48))
    # houses
    rnd = random.Random(3)
    x = -40
    while x < w + 40:
        hw = rnd.randint(150, 230)
        hh = rnd.randint(190, 320)
        top = h * 0.86 - hh
        base = h * 0.92
        body = rnd.choice([(40, 44, 72), (48, 42, 66), (34, 40, 64)])
        d.rectangle([x, top, x + hw, base], fill=body, outline=(14, 16, 30), width=3)
        d.polygon([(x - 14, top), (x + hw + 14, top), (x + hw * 0.5, top - hh * 0.36)], fill=(26, 30, 52),
                  outline=(12, 14, 26))
        for wy in range(1, 3):
            for wx in range(2):
                lit = rnd.random() < 0.45
                wxx = x + hw * (0.20 + 0.42 * wx)
                wyy = top + hh * (0.16 + 0.32 * wy)
                d.rectangle([wxx, wyy, wxx + hw * 0.20, wyy + hh * 0.18],
                            fill=(255, 214, 140) if lit else (30, 34, 56), outline=(14, 16, 30), width=2)
        x += hw + rnd.randint(18, 46)
    # kid silhouette in the street, small
    draw_kid(d, w * 0.5, h * 0.93, h * 0.20, mood="brave", facing=1)
    return img


def set_window(size, t, sky="moon", curtain=0.0, cold=0.0, open_curtains=False):
    w, h = size
    img = vgradient(size, (16, 18, 44), (40, 40, 74)).convert("RGB")
    d = ImageDraw.Draw(img)
    # room walls
    d.rectangle([0, 0, w, h], fill=(26, 26, 40))
    for i in range(26):
        y = h * (i / 26.0)
        d.line([(0, y), (w, y)], fill=(30, 30, 46), width=2)
    # floor
    d.rectangle([0, h * 0.78, w, h], fill=(34, 28, 36))
    # window frame
    fx0, fy0, fx1, fy1 = w * 0.18, h * 0.14, w * 0.82, h * 0.68
    d.rectangle([fx0 - 22, fy0 - 22, fx1 + 22, fy1 + 22], fill=(40, 34, 44), outline=(18, 16, 24), width=6)
    # sky through the glass
    sky_img = vgradient((int(fx1 - fx0), int(fy1 - fy0)), (10, 14, 40), (30, 34, 66)).convert("RGB")
    sd = ImageDraw.Draw(sky_img)
    rnd = random.Random(11)
    for _ in range(80):
        sx = rnd.uniform(0, sky_img.width)
        sy = rnd.uniform(0, sky_img.height * 0.75)
        rr = rnd.choice([1, 1, 2])
        sd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(210, 214, 240))
    img.paste(sky_img, (int(fx0), int(fy0)))
    if sky == "moon":
        mx, my, r = w * 0.50, h * 0.38, w * 0.15
        img = Image.alpha_composite(img.convert("RGBA"), glow(size, (mx, my), r * 0.9, (208, 216, 255), 0.7).convert("RGBA")).convert("RGB")
        moon_layer = Image.new("RGB", size, (10, 14, 40))
        gd = ImageDraw.Draw(moon_layer)
        gd.ellipse([mx - r, my - r, mx + r, my + r], fill=(248, 248, 224), outline=(212, 212, 186), width=4)
        gd.ellipse([mx - r * 0.40, my - r * 0.25, mx - r * 0.08, my + r * 0.07], fill=(228, 228, 204))
        gd.ellipse([mx + r * 0.12, my + r * 0.18, mx + r * 0.42, my + r * 0.48], fill=(228, 228, 204))
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).ellipse([mx - r - 5, my - r - 5, mx + r + 5, my + r + 5], fill=255)
        img.paste(moon_layer, (0, 0), mask)
    d = ImageDraw.Draw(img, "RGBA")
    # mullions
    d.line([(w * 0.5, fy0), (w * 0.5, fy1)], fill=(44, 38, 48), width=12)
    d.line([(fx0, h * 0.41), (fx1, h * 0.41)], fill=(44, 38, 48), width=12)
    # glass sheen
    d.polygon([(fx0, fy1), (fx0 + w * 0.20, fy0), (fx0 + w * 0.30, fy0), (fx0 + w * 0.08, fy1)],
              fill=(120, 150, 220, 26))
    if cold > 0:
        overlay = Image.new("RGB", size, (90, 130, 200))
        img = Image.blend(img, overlay, 0.20 * cold)
        d = ImageDraw.Draw(img, "RGBA")
    # curtains framing the window
    if curtain >= 0:
        cwid = w * 0.15
        d.rectangle([fx0 - 58, fy0 - 58, fx0 - 58 + cwid, fy1 + 36], fill=(112, 60, 70))
        d.rectangle([fx1 + 58 - cwid, fy0 - 58, fx1 + 58, fy1 + 36], fill=(112, 60, 70))
        for i in range(4):
            xx = fx0 - 58 + cwid * (0.2 + 0.2 * i)
            d.line([(xx, fy0 - 58), (xx + 6, fy1 + 36)], fill=(88, 44, 56), width=5)
            xx = fx1 + 58 - cwid * (0.2 + 0.2 * i)
            d.line([(xx, fy0 - 58), (xx + 6, fy1 + 36)], fill=(88, 44, 56), width=5)
    return img


def set_room_lights(size, t):
    w, h = size
    img = set_window(size, t, sky="moon")
    d = ImageDraw.Draw(img, "RGBA")
    # warm lamp glow top-left
    img = Image.alpha_composite(img.convert("RGBA"), glow(size, (w * 0.10, h * 0.12), w * 0.28, (255, 196, 96), 0.55).convert("RGBA")).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([w * 0.02, h * 0.04, w * 0.16, h * 0.13], fill=(255, 218, 140), outline=(120, 90, 50), width=4)
    # phone with six alarms
    px, py = w * 0.70, h * 0.80
    d.rounded_rectangle([px - 90, py - 60, px + 90, py + 150], radius=14, fill=(24, 26, 36), outline=(120, 130, 160), width=4)
    d.rectangle([px - 74, py - 40, px + 74, py + 130], fill=(40, 60, 92))
    for i in range(6):
        yy = py - 26 + i * 27
        d.text((px - 58, yy), "6:%02d AM" % (i * 9 + 3), font=F_SMALL, fill=(180, 220, 255))
    return img


def set_hallway(size, t):
    w, h = size
    img = Image.new("RGB", size, (14, 14, 24))
    d = ImageDraw.Draw(img)
    # perspective hallway
    d.polygon([(0, 0), (w, 0), (w * 0.62, h * 0.30), (w * 0.38, h * 0.30)], fill=(30, 30, 44))
    d.polygon([(0, h), (w, h), (w * 0.62, h * 0.70), (w * 0.38, h * 0.70)], fill=(22, 20, 28))
    d.polygon([(0, 0), (w * 0.38, h * 0.30), (w * 0.38, h * 0.70), (0, h)], fill=(26, 24, 36))
    d.polygon([(w, 0), (w * 0.62, h * 0.30), (w * 0.62, h * 0.70), (w, h)], fill=(20, 20, 32))
    # door at the end
    d.rectangle([w * 0.44, h * 0.36, w * 0.56, h * 0.68], fill=(38, 34, 30), outline=(60, 54, 46), width=4)
    # door light spill
    img = Image.alpha_composite(img.convert("RGBA"), glow(size, (w * 0.50, h * 0.52), w * 0.10, (255, 190, 120), 0.55).convert("RGBA")).convert("RGB")
    d = ImageDraw.Draw(img)
    # photo frames on the wall
    for i, (fx, fy) in enumerate([(0.14, 0.34), (0.24, 0.30), (0.12, 0.52), (0.76, 0.34), (0.86, 0.44)]):
        x0, y0 = w * fx, h * fy
        d.rectangle([x0, y0, x0 + w * 0.09, y0 + h * 0.09], fill=(44, 40, 38), outline=(88, 78, 66), width=3)
    # floor light streak
    d.polygon([(w * 0.44, h * 0.68), (w * 0.56, h * 0.68), (w * 0.72, h), (w * 0.28, h)],
              fill=(46, 40, 36))
    return img


def set_dawn(size, t):
    w, h = size
    img = vgradient(size, (92, 120, 190), (250, 196, 150)).convert("RGB")
    d = ImageDraw.Draw(img)
    # sun
    sx, sy, r = w * 0.5, h * 0.26, w * 0.13
    img = Image.alpha_composite(img.convert("RGBA"), glow(size, (sx, sy), r * 1.2, (255, 226, 170), 0.9).convert("RGBA")).convert("RGB")
    d = ImageDraw.Draw(img)
    d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 246, 214))
    # back of houses, curtains closed on one
    rnd = random.Random(5)
    x = -30
    while x < w + 30:
        hw = rnd.randint(150, 220)
        hh = rnd.randint(150, 260)
        top = h * 0.88 - hh
        d.rectangle([x, top, x + hw, h * 0.94], fill=(46, 44, 58), outline=(20, 20, 30), width=3)
        d.polygon([(x - 12, top), (x + hw + 12, top), (x + hw * 0.5, top - hh * 0.34)],
                  fill=(36, 34, 46), outline=(18, 18, 28))
        for wx in range(2):
            wxx = x + hw * (0.22 + 0.40 * wx)
            wwy = top + hh * 0.30
            d.rectangle([wxx, wwy, wxx + hw * 0.20, wwy + hh * 0.32], fill=(24, 26, 40),
                        outline=(18, 18, 28), width=2)
        x += hw + rnd.randint(16, 40)
    return img


def set_window_curtains(size, t):
    img = set_window(size, t, sky="moon", curtain=-1)
    w, h = size
    # curtains pulled across the glass, moon peeking at the far edge
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([w * 0.18, h * 0.14, w * 0.60, h * 0.68], fill=(104, 54, 66))
    for i in range(8):
        xx = w * (0.18 + i * 0.052)
        d.line([(xx, h * 0.14), (xx + 10, h * 0.68)], fill=(84, 42, 54), width=7)
    mx, my, r = w * 0.735, h * 0.285, w * 0.070
    mimg = Image.new("RGB", size, (0, 0, 0))
    ImageDraw.Draw(mimg).ellipse([mx - r, my - r, mx + r, my + r], fill=(248, 248, 224))
    img = Image.alpha_composite(img.convert("RGBA"), glow(size, (mx, my), r, (200, 210, 255), 0.55).convert("RGBA")).convert("RGB")
    img.paste(mimg.crop((int(mx - r), int(my - r), int(mx + r), int(my + r))), (int(mx - r), int(my - r)))
    return img


SCENE_SETS = {
    "town_moon": set_town_moon,
    "window_moon": set_window,
    "window_dark": set_window,
    "room_lights": set_room_lights,
    "hallway": set_hallway,
    "dawn": set_dawn,
    "window_curtains": set_window_curtains,
}


# ---------- captions ----------
def caption_lines(text, max_chars=17):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if len(trial) > max_chars and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def draw_caption(img, text, emphasis, p_in):
    w, h = img.size
    d = ImageDraw.Draw(img, "RGBA")
    lines = caption_lines(text)
    size = 96
    while size > 54:
        f = font(size)
        longest = max(d.textlength(line, font=f) for line in lines)
        if longest <= w * 0.84:
            break
        size -= 4
    f = font(size)
    lh = int(size * 1.12)
    total = lh * len(lines)
    top = int(h * 0.60 - total / 2)
    emph = {e.upper() for e in (emphasis or [])}
    idx = 0
    for li, line in enumerate(lines):
        y = top + li * lh
        # measure to centre each line
        widths = [d.textlength(word + " ", font=f) for word in line.split()]
        line_w = sum(widths) - d.textlength(" ", font=f)
        x = (w - line_w) / 2
        for wi, word in enumerate(line.split()):
            clean = re.sub(r"[^A-Za-z0-9']", "", word).upper()
            is_emph = clean in emph
            color = (255, 226, 92) if is_emph else (255, 255, 255)
            # pop only the emphasis words, everything else steady
            scale = 1.0
            if is_emph:
                pop = math.sin(math.pi * clamp(p_in * 1.6, 0, 1))
                scale = 1.0 + 0.06 * pop
                # dark band behind the word
                pad = 10
                d.rounded_rectangle([x - pad, y - 4, x + widths[wi] + pad, y + lh - 8],
                                    radius=12, fill=(0, 0, 0, 110))
                color = mix((255, 255, 255), (255, 210, 70), pop)
            draw_word(d, word, (x, y), f, color, scale)
            x += widths[wi]
            idx += 1


def draw_word(d, word, pos, f, color, scale=1.0):
    if scale != 1.0:
        bb = d.textbbox((0, 0), word, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        layer = Image.new("RGBA", (int(tw + 40), int(th + 40)), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((20 - bb[0], 20 - bb[1]), word, font=f, fill=(0, 0, 0, 255),
                stroke_width=7, stroke_fill=(0, 0, 0, 255))
        ld.text((20 - bb[0], 20 - bb[1]), word, font=f, fill=color + (255,))
        nw, nh = int(layer.width * scale), int(layer.height * scale)
        layer = layer.resize((nw, nh), Image.LANCZOS)
        base = d._image
        base.paste(layer, (int(pos[0] - 20 * scale), int(pos[1] - 20 * scale)), layer)
    else:
        d.text(pos, word, font=f, fill=color, stroke_width=7, stroke_fill=(0, 0, 0))


# ---------- scene builder ----------
_SET_CACHE = {}

def build_background(scene):
    key = scene["visual"]
    if key == "title_card":
        img = vgradient((WIDTH, HEIGHT), (10, 12, 34), (44, 40, 76)).convert("RGB")
        img.paste(stars((WIDTH, HEIGHT)), (0, 0))
        img = Image.alpha_composite(img.convert("RGBA"), glow((WIDTH, HEIGHT), (WIDTH * 0.5, HEIGHT * 0.34),
                                                              WIDTH * 0.20, (200, 214, 255), 0.75).convert("RGBA")).convert("RGB")
        d = ImageDraw.Draw(img)
        r = WIDTH * 0.17
        mx, my = WIDTH * 0.5, HEIGHT * 0.34
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=(248, 248, 226), outline=(210, 212, 186), width=4)
        d.ellipse([mx - r * 0.4, my - r * 0.22, mx - r * 0.06, my + r * 0.10], fill=(228, 228, 204))
        d.ellipse([mx + r * 0.14, my + r * 0.20, mx + r * 0.44, my + r * 0.50], fill=(228, 228, 204))
        return img
    fn = SCENE_SETS[key]
    if key in ("window_moon", "window_dark"):
        return fn((WIDTH, HEIGHT), 0.0, sky="moon" if key == "window_moon" else "dark",
                  cold=0.0 if key == "window_moon" else 0.55)
    return fn((WIDTH, HEIGHT), 0.0)

def scene_background(scene):
    sid = id(scene)
    if sid not in _SET_CACHE:
        _SET_CACHE[sid] = build_background(scene)
    return _SET_CACHE[sid]

_VIG = None
def vignette():
    global _VIG
    if _VIG is None:
        vig = Image.new("L", (WIDTH, HEIGHT), 0)
        vd = ImageDraw.Draw(vig)
        vd.ellipse([-WIDTH * 0.25, -HEIGHT * 0.15, WIDTH * 1.25, HEIGHT * 1.15], fill=255)
        _VIG = vig.filter(ImageFilter.GaussianBlur(WIDTH * 0.12))
    return _VIG


def build_frame(scene, t, dur, chars=None):
    """One frame for a scene at time t (seconds into the scene)."""
    img = scene_background(scene).copy()
    d = ImageDraw.Draw(img, "RGBA")

    # characters
    if scene.get("char"):
        h = HEIGHT * 0.46 * scene.get("char_scale", 1.0)
        x = WIDTH * scene.get("char_x", 0.5)
        feet = HEIGHT * 0.80
        mood = {
            "kid_scared": "fear", "kid_brave": "brave", "sister": "none",
            "kid_shocked": "shock", "kid_horror": "horror",
        }.get(scene["char"], "neutral")
        if scene["char"] == "figure":
            bob = math.sin(t * 2.2) * 0.5
            draw_figure(d, x, feet, h, sway=bob)
        elif scene["char"] == "sister":
            draw_kid(d, x, feet, h, mood="ghost" if scene.get("ghost") else "wet",
                     holding_moon=bool(scene.get("moon_in_hands")))
            # dripping water
            rnd = random.Random(int(t * 8))
            for _ in range(6):
                dx = x + rnd.uniform(-h * 0.14, h * 0.14)
                dy = feet - rnd.uniform(0.05, 0.55) * h
                d.ellipse([dx, dy, dx + 6, dy + 14], fill=(150, 200, 255, 170))
        else:
            draw_kid(d, x, feet, h, mood=mood, facing=1)

    # scene darkening (sits over set and character, under the caption)
    if scene.get("darken"):
        veil = Image.new("RGB", (WIDTH, HEIGHT), (4, 6, 14))
        img = Image.blend(img, veil, scene["darken"])
        d = ImageDraw.Draw(img, "RGBA")

    # extra props: floating numbers for the counting beat
    if scene["visual"] == "window_dark" and scene.get("char") == "figure":
        for i in range(3):
            n = 3 - ((int(t * 1.2) + i) % 4)
            n = max(0, n)
            xx = WIDTH * (0.16 + 0.12 * i)
            yy = HEIGHT * (0.30 + 0.02 * math.sin(t * 3 + i))
            d.text((xx, yy), str(n), font=font(120), fill=(255, 240, 200, 150))

    # caption
    if scene.get("caption"):
        p_in = clamp(t / max(0.001, dur * 0.85), 0, 1)
        draw_caption(img, scene["caption"], scene.get("emphasis"), p_in)

    # color grade + vignette
    img = Image.composite(img, Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0)), vignette())

    # fade in/out per scene
    fade = 0.22
    k = 1.0
    if t < fade:
        k = t / fade
    elif t > dur - fade:
        k = max(0.0, (dur - t) / fade)
    if k < 1.0:
        img = Image.blend(Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0)), img, k)
    return img


def render_frames(scene, dur, start_time, ffmpeg_proc):
    n = int(round(dur * FPS))
    cams = scene.get("zoom", [1.0, 1.0])
    for i in range(n):
        t = i / FPS
        p = i / max(1, n - 1)
        z = lerp(cams[0], cams[1], ease_in_out(p))
        frame = build_frame(scene, t, dur)
        if abs(z - 1.0) > 0.001:
            cw, chh = WIDTH / z, HEIGHT / z
            # subtle handheld drift
            ox = (WIDTH - cw) / 2 + math.sin(p * math.pi * 1.4) * 12
            oy = (HEIGHT - chh) / 2 + math.cos(p * math.pi * 1.1) * 8
            frame = frame.crop((int(ox), int(oy), int(ox + cw), int(oy + chh))).resize((WIDTH, HEIGHT), Image.BILINEAR)
        if scene.get("shake") and p > 0.25:
            amp = 9 * min(1.0, (p - 0.25) / 0.2)
            dx = int(math.sin(t * 41.0) * amp + random.uniform(-2, 2))
            dy = int(math.cos(t * 37.0) * amp + random.uniform(-2, 2))
            frame = frame.transform(frame.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy), fillcolor=(0, 0, 0))
        ffmpeg_proc.stdin.write(frame.tobytes())
        if i % 30 == 0:
            print("  frame %d/%d  (%.1fs of video)" % (i, n, start_time + t), flush=True)
# ---------- audio ----------
SR = 44100

def wav_duration(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())

def speak(text, path):
    """Neural-ish narration via espeak-ng, then softened with ffmpeg."""
    raw = path + ".raw.wav"
    voice = "en-us+m3"
    subprocess.run(["espeak-ng", "-v", voice, "-s", "132", "-p", "22", "-a", "180",
                    "-g", "6", "-w", raw, text], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                    "-af", "highpass=f=85,lowpass=f=6500,aecho=0.75:0.85:70:0.22,"
                           "acompressor=threshold=-18dB:ratio=3:attack=8:release=180,volume=1.15",
                    "-ar", str(SR), "-ac", "1", path], check=True)
    if os.path.exists(raw):
        os.remove(raw)
    return wav_duration(path)

def make_bed(total, path):
    import numpy as np
    n = int(total * SR)
    t = np.arange(n) / SR
    # drone
    drone = 0.22 * np.sin(2 * np.pi * 55 * t) + 0.12 * np.sin(2 * np.pi * 82.5 * t + 0.4)
    drone *= 0.65 + 0.35 * np.sin(2 * np.pi * 0.06 * t)
    # wind: filtered noise
    rng = np.random.default_rng(3)
    noise = rng.standard_normal(n)
    # simple one-pole lowpass cascade
    for _ in range(3):
        noise = np.convolve(noise, np.ones(64) / 64, mode="same")
    noise = 0.10 * noise * (0.5 + 0.5 * np.sin(2 * np.pi * 0.045 * t + 1.1))
    # sparse low "piano" notes in A minor
    notes = [220.0, 174.61, 261.63, 196.0, 164.81, 233.08]
    music = np.zeros(n)
    step = 5.0
    k = 0
    pos = 1.0
    while pos < total - 1:
        f0 = notes[k % len(notes)]
        idx = int(pos * SR)
        length = int(3.4 * SR)
        tt = np.arange(min(length, n - idx)) / SR
        env = np.exp(-tt * 1.6)
        wave_ = (0.16 * np.sin(2 * np.pi * f0 * tt) +
                 0.07 * np.sin(2 * np.pi * f0 * 2 * tt) +
                 0.03 * np.sin(2 * np.pi * f0 * 3 * tt))
        music[idx:idx + len(tt)] += wave_ * env
        pos += step
        k += 1
    mixdown = drone + noise + music
    # gentle fades
    fade = int(2.0 * SR)
    mixdown[:fade] *= np.linspace(0, 1, fade)
    mixdown[-fade:] *= np.linspace(1, 0, fade)
    peak = np.max(np.abs(mixdown)) or 1.0
    mixdown = (mixdown / peak * 0.75)
    pcm = (mixdown * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())

def build_narration_track(scenes, durations, path):
    import numpy as np
    total = sum(durations)
    track = np.zeros(int(total * SR) + SR)
    cursor = 0.0
    for sc, dur in zip(scenes, durations):
        clip = sc.get("_clip")
        if clip and os.path.exists(clip):
            with wave.open(clip, "rb") as w:
                data = w.readframes(w.getnframes())
            arr = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            start = int((cursor + 0.22) * SR)
            end = start + len(arr)
            track[start:end] += arr
        cursor += dur
    peak = np.max(np.abs(track)) or 1.0
    if peak > 0.95:
        track = track / peak * 0.95
    pcm = (track[:int(total * SR)] * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ---------- main ----------
def preview(scenes):
    """One frame per scene at 70% through it, as a contact sheet, in seconds."""
    os.makedirs(OUT, exist_ok=True)
    shots = []
    for i, sc in enumerate(scenes):
        dur = sc["min_duration"]
        p = os.path.join(OUT, "shot_%02d.png" % i)
        build_frame(sc, dur * 0.7, dur).resize((WIDTH // 3, HEIGHT // 3), Image.LANCZOS).save(p)
        shots.append(p)
        print("  preview %d/%d" % (i + 1, len(scenes)), flush=True)
    cols = 5
    rows = (len(shots) + cols - 1) // cols
    tw, th = WIDTH // 3, HEIGHT // 3
    sheet = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
    for i, p in enumerate(shots):
        with Image.open(p) as im:
            sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    sheet.save(os.path.join(OUT, "contact-sheet.png"))
    print("Wrote %s/contact-sheet.png" % OUT, flush=True)


def main():
    with open(os.path.join(os.path.dirname(__file__), "script.json")) as f:
        data = json.load(f)
    scenes = data["scenes"]

    if "--preview" in sys.argv:
        preview(scenes)
        return

    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)

    have_voice = shutil.which("espeak-ng") is not None
    if not have_voice:
        print("espeak-ng not found: rendering without narration", flush=True)

    print("Voicing narration...", flush=True)
    durations = []
    for i, sc in enumerate(scenes):
        d = sc["min_duration"]
        text = (sc.get("narration") or "").strip()
        if text and have_voice:
            clip = os.path.join(OUT, "line_%02d.wav" % i)
            nd = speak(text, clip)
            sc["_clip"] = clip
            d = max(d, nd + 0.55)
            print("  line %02d: %.2fs speech -> %.2fs scene" % (i, nd, d), flush=True)
        durations.append(d)

    print("Building audio...", flush=True)
    total = sum(durations)
    build_narration_track(scenes, durations, NARRATION)
    make_bed(total, MUSIC)
    print("  total runtime %.1fs" % total, flush=True)

    print("Rendering frames...", flush=True)
    shots = []
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (WIDTH, HEIGHT), "-r", str(FPS), "-i", "-",
        "-i", NARRATION, "-i", MUSIC,
        "-filter_complex",
        "[2:a]volume=0.42,afade=t=in:st=0:d=2[a2];"
        "[1:a][a2]amix=inputs=2:duration=longest:weights=1 1,"
        "alimiter=limit=0.94[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-shortest",
        "-movflags", "+faststart", VIDEO,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cursor = 0.0
    for sc, dur in zip(scenes, durations):
        render_frames(sc, dur, cursor, proc)
        shots_path = os.path.join(OUT, "shot_%02d.png" % len(shots))
        build_frame(sc, dur * 0.7, dur).resize((WIDTH // 4, HEIGHT // 4), Image.LANCZOS).save(shots_path)
        shots.append(shots_path)
        cursor += dur
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit("ffmpeg failed with %d" % proc.returncode)

    # contact sheet so the look can be checked without watching the video
    cols = 5
    rows = (len(shots) + cols - 1) // cols
    tw, th = WIDTH // 4, HEIGHT // 4
    sheet = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
    for i, p in enumerate(shots):
        with Image.open(p) as im:
            sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    sheet.save(os.path.join(OUT, "contact-sheet.png"))

    size = os.path.getsize(VIDEO)
    print("Done: %s (%.1f MB, %.1fs)" % (VIDEO, size / 1e6, total), flush=True)


if __name__ == "__main__":
    main()