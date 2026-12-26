"""Vector artwork, Chinese typography and timing, in a 1920 × 1080 design space."""
from functools import lru_cache
from math import cos, exp, pi, sin
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import skia as sk

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / 'assets/brand'
PAPER = 0xFFFFFF
INK = 0x16201C
MUTED = 0x4D6259
PINE = 0x145C43
IRIS = 0x494497
RUST = 0x974424
BLUE = 0x2D548D


def clamp(value):
    return max(0., min(1., value))


def mix(a, b, amount):
    return a + (b - a) * amount


def interval(t, start, end):
    return clamp((t - start) / (end - start))


def smooth(t, start, end):
    u = interval(t, start, end)
    return u * u * (3 - 2 * u)


def ease(t, start, end):
    u = interval(t, start, end)
    return u * u * u * (10 + u * (-15 + 6 * u))


def arrive(t, start, duration=.62):
    u = interval(t, start, start + duration)
    return 1 - (1 - u) ** 4


def spring(t, start, duration=.76):
    u = interval(t, start, start + duration)
    return 1 - exp(-7.9 * u) * (cos(9.4 * u) + .84 * sin(9.4 * u)) * (1 - u * u)


def tint(a, b, amount):
    return sum(round(mix((a >> i) & 255, (b >> i) & 255, clamp(amount))) << i for i in (0, 8, 16))


def rgba(rgb, alpha=1.):
    return rgb | (round(255 * clamp(alpha)) << 24)


def ink(rgb, alpha=1., stroke=0.):
    paint = sk.Paint(Color=rgba(rgb, alpha), AntiAlias=True)
    if stroke:
        paint.setStyle(sk.Paint.kStroke_Style)
        paint.setStrokeWidth(stroke)
        paint.setStrokeCap(sk.Paint.kRound_Cap)
        paint.setStrokeJoin(sk.Paint.kRound_Join)
    return paint


def gradient(a, b, colors, stops=None):
    shader = sk.GradientShader.MakeLinear([a, b], colors, stops)
    return sk.Paint(Shader=shader, AntiAlias=True)


def roundbox(canvas, x, y, w, h, radius, paint):
    canvas.drawRoundRect(sk.Rect.MakeXYWH(x, y, w, h), radius, radius, paint)


@lru_cache(maxsize=32)
def cookie_path(lobes, depth):
    # A continuous, gently inflated scallop. The outline stays smooth in very large close-ups.
    path = sk.Path()
    steps = lobes * 6
    da = 2 * pi / steps

    def point(a):
        r = 1 - depth * (1 - cos(a * lobes))
        dr = -depth * lobes * sin(a * lobes)
        return r * cos(a), r * sin(a), dr * cos(a) - r * sin(a), dr * sin(a) + r * cos(a)

    x, y, dx, dy = point(0)
    path.moveTo(x, y)
    for i in range(1, steps + 1):
        nx, ny, ndx, ndy = point(i * da)
        path.cubicTo(x + dx * da / 3, y + dy * da / 3,
                     nx - ndx * da / 3, ny - ndy * da / 3, nx, ny)
        x, y, dx, dy = nx, ny, ndx, ndy
    path.close()
    return path


def cookie(canvas, x, y, radius, color, angle=0, lobes=10, depth=.043, alpha=1):
    if radius <= .1 or alpha <= 0:
        return
    canvas.save()
    canvas.translate(x, y)
    canvas.rotate(angle)
    canvas.scale(radius, radius)
    canvas.drawPath(cookie_path(lobes, depth), ink(color, alpha))
    canvas.restore()


@lru_cache(maxsize=16)
def font_face(latin, weight):
    if latin:
        base = sk.Typeface.MakeFromFile(str(BRAND / 'DM-Sans.ttf'))
        pos = sk.FontArguments.VariationPosition
        axes = pos.Coordinates([pos.Coordinate(int.from_bytes(b'wght', 'big'), weight),
                                pos.Coordinate(int.from_bytes(b'opsz', 'big'), 40)])
        return base.makeClone(sk.FontArguments().setVariationDesignPosition(pos(axes)))
    style = sk.FontStyle(min(600, weight), 5, sk.FontStyle.kUpright_Slant)
    manager = sk.FontMgr.RefDefault()
    face = manager.matchFamilyStyle('PingFang SC', style) or manager.matchFamilyStyle('Noto Sans CJK SC', style)
    if face is None:
        raise RuntimeError('Install PingFang SC or Noto Sans CJK SC for Chinese captions.')
    return face


@lru_cache(maxsize=256)
def font(latin, weight, size):
    f = sk.Font(font_face(latin, weight), size)
    f.setSubpixel(True)
    f.setLinearMetrics(True)
    f.setHinting(sk.FontHinting.kNone)
    f.setEdging(sk.Font.Edging.kAntiAlias)
    return f


@lru_cache(maxsize=600)
def typeset(text, size, weight, spacing):
    run, x = [], 0.
    for ch in text:
        latin = ord(ch) < 256
        f = font(latin, weight, size)
        run.append((ch, f, x, latin))
        x += f.measureText(ch) + spacing * size
    return run, x - spacing * size


def width(text, size, weight=650, spacing=-.035):
    return typeset(text, size, weight, spacing)[1]


def label(canvas, text, x, y, size, color=INK, *, weight=650, spacing=-.035,
          align='left', alpha=1., age=None, stagger=.043, rise=.48):
    """Set y on the optical middle of the line. Reveal each glyph through the baseline."""
    if alpha <= 0 or (age is not None and age < 0):
        return
    run, length = typeset(text, size, weight, spacing)
    x -= length * {'left': 0, 'center': .5, 'right': 1}[align]
    if age is not None:
        canvas.save()
        canvas.clipRect(sk.Rect.MakeLTRB(x-size*.20, y-size*.93, x+length+size*.24, y+size*.70), True)
    for i, (ch, f, offset, latin) in enumerate(run):
        progress = arrive(age, i*stagger, .60) if age is not None else 1.
        if ch == ' ' or progress <= 0:
            continue
        p = ink(color, alpha * min(1, progress * 1.32))
        if not latin and weight > 600:
            p.setStyle(sk.Paint.kStrokeAndFill_Style)
            p.setStrokeJoin(sk.Paint.kRound_Join)
            p.setStrokeWidth((weight - 600) * .000105 * size)
        baseline = y + size * (.341 if latin else .354) + rise * (1-progress) * size
        canvas.drawString(ch, x+offset, baseline, f, p)
    if age is not None:
        canvas.restore()


def read_mark():
    # Follow the checked-in logo's absolute path data so the three facets can animate individually.
    faces = []
    for node in ET.parse(BRAND / 'logo.svg').getroot():
        if 'd' not in node.attrib:
            continue
        path = sk.Path()
        for op, args in re.findall(r'([MLCZ])([^MLCZ]*)', node.get('d')):
            coords = [float(v) for v in re.split(r'[ ,]+', args.strip()) if v]
            {'M': path.moveTo, 'L': path.lineTo, 'C': path.cubicTo, 'Z': path.close}[op](*coords)
        faces.append((path, int(node.get('fill').lstrip('#'), 16)))
    return faces


MARK = read_mark()


def mark(canvas, x, y, height, age=1., alpha=1):
    canvas.save()
    canvas.translate(x, y)
    scale = height / 49.71
    canvas.scale(scale, scale)
    offsets = [(0, -24, 15), (21, 12, -24), (-21, 12, 18)]
    for i, ((path, rgb), (dx, dy, rot)) in enumerate(zip(MARK, offsets)):
        delay = (.115, .055, 0)[i]
        u = 1 - spring(age, delay, .82)
        canvas.save()
        canvas.translate(dx * u, dy * u)
        canvas.rotate(rot * u)
        canvas.translate(-54, -54)
        paint = ink(rgb, alpha * smooth(age, delay, delay+.21))
        paint.setStyle(sk.Paint.kStrokeAndFill_Style)
        paint.setStrokeWidth(.11)
        canvas.drawPath(path, paint)
        canvas.restore()
    canvas.restore()
