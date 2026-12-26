"""Read variable-rate Android captures on their media clock and project a beveled phone."""
from dataclasses import dataclass
from functools import lru_cache
from math import cos, radians, sin

import av
import numpy as np
import skia as sk

from graphics import ROOT, clamp, gradient, ink, label, mix, rgba, roundbox, smooth

W, H = 1200, 2670
RADIUS = 121
SCREEN = sk.RRect.MakeRectXY(sk.Rect.MakeWH(W, H), RADIUS, RADIUS)
TRILINEAR = sk.SamplingOptions(sk.FilterMode.kLinear, sk.MipmapMode.kLinear)
CUBIC = sk.SamplingOptions(sk.CubicResampler.Mitchell())


class Recorder:
    """Decode forward once per shot. A still interval has no packets on a phone recording."""

    def __init__(self):
        self.name = None
        self.container = None
        self.current = None
        self.image = None
        self.time = -1.

    def close(self):
        if self.container is not None:
            self.container.close()
            self.container = None

    def open(self, name, t):
        self.close()
        self.container = av.open(str(ROOT / 'assets/takes' / f'{name}.mp4'))
        stream = self.container.streams.video[0]
        size = stream.codec_context.width, stream.codec_context.height
        if size not in ((W, H), (920, 2048)):
            raise ValueError(f'Check framing for {name}, capture size {size}')
        stream.codec_context.thread_count = 3
        if t > 0:
            self.container.seek(int(t / stream.time_base), stream=stream, backward=True)
        self.frames = self.container.decode(stream)
        self.pending = next(self.frames)
        self.name = name
        self.current = self.image = None

    def at(self, name, t):
        if name != self.name or t < self.time - .00001 or t > self.time + 2.5:
            self.open(name, t)
        self.time = t
        previous = self.current
        while self.pending is not None and (self.current is None or self.pending.time <= t + .00001):
            self.current = self.pending
            self.pending = next(self.frames, None)
        if previous is not self.current:
            pixels = np.ascontiguousarray(self.current.to_ndarray(format='rgba'))
            # Normalise the two System UI demo bars. Only touch the OS strip above the app.
            # Xiaomi still shows notification icons there even with notifications hidden.
            if pixels.shape[1] == W:
                pixels[34:110, 48:368] = pixels[34:110, 368:688]
                pixels[34:110, 959:1152] = pixels[34:110, 766:959]
            else:
                pixels[0:54, :122] = pixels[0:54, 122:244]
                pixels[0:54, 664:] = pixels[0:54, 408:664]
            bar = 0x202423 if pixels[31, 415, 1] > 145 else 0xFFFFFF
            image = sk.Image.fromarray(pixels, colorType=sk.kRGBA_8888_ColorType,
                                       alphaType=sk.kOpaque_AlphaType, copy=False)
            self.image = (image.withDefaultMipmaps(), bar)
        return self.image


@dataclass(frozen=True)
class View:
    # The chosen (u,v) on the capture is pinned to (x,y) on the stage during a move.
    x: float
    size: float
    v: float = H/2
    roll: float = 0
    yaw: float = 0
    pitch: float = 0
    y: float = 540
    u: float = W/2

    def to(self, other, amount):
        # Interpolate the projected translation, keeping the visible bezel steady as
        # the scale changes. Linear focus coordinates would introduce an extra tilt.
        size = mix(self.size, other.size, amount)
        v = mix(self.v*self.size, other.v*other.size, amount)/size
        return View(mix(self.x, other.x, amount), size, v,
                    mix(self.roll, other.roll, amount), mix(self.yaw, other.yaw, amount),
                    mix(self.pitch, other.pitch, amount), mix(self.y, other.y, amount),
                    mix(self.u*self.size, other.u*other.size, amount)/size)

    def project(self, depth=0.):
        cr, sr = cos(radians(self.roll)), sin(radians(self.roll))
        cy, sy = cos(radians(self.yaw)), sin(radians(self.yaw))
        cp, sp = cos(radians(self.pitch)), sin(radians(self.pitch))
        rotation = np.array([[cr*cy, cr*sy*sp - sr*cp, cr*sy*cp + sr*sp],
                             [sr*cy, sr*sy*sp + cr*cp, sr*sy*cp - cr*sp],
                             [-sy, cy*sp, cy*cp]])
        plane = np.array([[1., 0., -self.u], [0., 1., -self.v], [0., 0., depth]])
        matrix = rotation @ plane * (self.size / W)
        matrix[2] /= -3650.
        matrix[2, 2] += 1.
        matrix[0] += self.x * matrix[2]
        matrix[1] += self.y * matrix[2]
        matrix /= matrix[2, 2]
        return sk.Matrix.MakeAll(*matrix.flatten())


@lru_cache(maxsize=10)
def shadow_mask(sigma):
    return sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, sigma, False)


def cast_shadow(canvas, view):
    # Blur in stage space, in two passes for an ambient and a more directional shadow.
    scale = canvas.getTotalMatrix().getScaleX()
    outline = sk.Path().addRoundRect(sk.Rect.MakeXYWH(-15, -15, W+30, H+30), RADIUS+15, RADIUS+15)
    outline.transform(view.project(-80))
    for sigma, opacity, x, y in ((53, .13, 13, 40), (16, .09, 5, 14)):
        canvas.save()
        canvas.translate(x, y)
        p = ink(0x20372E, opacity)
        p.setMaskFilter(shadow_mask(max(1, round(sigma * scale))))
        canvas.drawPath(outline, p)
        canvas.restore()


def shell_rect(canvas, margin, paint):
    roundbox(canvas, -margin, -margin, W+2*margin, H+2*margin, RADIUS+margin, paint)


def metal(start, end, colors, stops=None):
    return gradient(start, end, [rgba(rgb) for rgb in colors], stops)


def chassis(canvas, view):
    # Use parallel planes for the case so changing perspective reveals the sidewall.
    for depth, margin, base in ((-109, 21, 0x414746), (-105, 26, 0xB2B6B1), (-99, 29, 0x626664)):
        canvas.save()
        canvas.concat(view.project(depth))
        shell_rect(canvas, margin, ink(base))
        canvas.restore()
    rail = metal((0, -10), (78, H), [0x434746, 0xB4B7B6, 0xF6F7F6, 0x8D9391, 0xBABEBB,
                                     0xE9EAE7, 0x898F8E, 0x5A605F, 0xE3E8E3, 0x626764],
                 [0, .018, .058, .105, .32, .62, .79, .94, .978, 1])
    rail.setStyle(sk.Paint.kStroke_Style)
    rail.setStrokeWidth(28)
    for depth in range(-93, -9, 16):
        canvas.save()
        canvas.concat(view.project(depth))
        shell_rect(canvas, 15, rail)
        canvas.restore()
    canvas.save()
    canvas.concat(view.project(-53))
    for x, y, h in ((W+18, 556, 293), (W+18, 924, 185)):
        roundbox(canvas, x, y, 22, h, 10, ink(0x434747))
        roundbox(canvas, x+2, y+2, 17, h-5, 8, metal((x, y), (x+11, y+h),
                                                     [0xFAFCFB, 0xA7ACA9, 0x797F7D, 0xCACCC9]))
    canvas.restore()
    canvas.save()
    canvas.concat(view.project())
    rim = metal((0, 60), (W, 2470), [0x595F5B, 0xE5E8E6, 0xA7AEAB, 0x737976, 0xE6E9E6,
                                     0xFDFEFC, 0x646969, 0xBBBFBB, 0x515855],
                [0, .033, .055, .23, .45, .53, .68, .956, 1.])
    shell_rect(canvas, 29, ink(0x353C39))
    shell_rect(canvas, 27.8, rim)
    shell_rect(canvas, 22, ink(0x545855))
    shell_rect(canvas, 20.5, ink(0x0C0F0E))
    shell_rect(canvas, 16, ink(0x050606))
    shell_rect(canvas, 1, ink(0x232724))
    canvas.restore()


def tap(canvas, age, x, y):
    if age < -.13 or age > .46:
        return
    press = smooth(age, -.13, -.014)
    fall = smooth(age, .0, .42)
    alpha = press * (1-fall)
    r = 44 - 14 * press + 64 * (1 - (1-fall)**2)
    canvas.drawCircle(x, y, r, ink(0x244237, alpha*.23))
    canvas.drawCircle(x, y, r, ink(0x13281E, alpha*.33, 8))
    canvas.drawCircle(x, y, r, ink(0xFFFFFF, alpha*.97, 5))
    canvas.drawCircle(x, y, 19*(1-fall), ink(0xFFFFFF, alpha*.74))


def status(canvas, color, y):
    label(canvas, '9:41', 103, y, 45, color, weight=715, spacing=-.015)
    p = ink(color)
    for i in range(4):
        h = 11 + i * 7
        roundbox(canvas, 925+i*11, y+16-h, 8, h, 3, p)
    canvas.drawArc(sk.Rect.MakeXYWH(978, y-18, 84, 84), 229, 82, True, p)
    roundbox(canvas, 1066, y-15, 57, 30, 8, ink(color, .65, 3))
    roundbox(canvas, 1070, y-11, 49, 22, 5, p)
    roundbox(canvas, 1127, y-6, 4, 12, 2, p)


def device(canvas, view, frame, t, touches=()):
    screen, bar_color = frame
    cast_shadow(canvas, view)
    chassis(canvas, view)
    canvas.save()
    canvas.concat(view.project())
    canvas.clipRRect(SCREEN, sk.ClipOp.kIntersect, True)
    pixels = view.size * canvas.getSurface().width() / 1920
    sampling = CUBIC if pixels > screen.width() else TRILINEAR
    canvas.drawImageRect(screen, sk.Rect.MakeWH(W, H), sampling)
    status_y = 67 if screen.width() == W else 46
    status(canvas, bar_color, status_y)
    for at, x, y, _ in touches:
        tap(canvas, t-at, x, y)
    # Quiet moving edge reflection on the cover glass, kept away from the text.
    edge = clamp((12-view.yaw)/27)
    reflection = gradient((0, 0), (W, 126), [rgba(0xFFFFFF, .075 * edge), rgba(0xFFFFFF, 0),
                                               rgba(0xFFFFFF, 0), rgba(0xFFFFFF, .047*(1-edge))],
                          [0, .16, .83, 1.])
    canvas.drawRect(sk.Rect.MakeWH(W, H), reflection)
    canvas.drawCircle(600, status_y, 23, ink(0x101211))
    canvas.drawCircle(600, status_y, 14, ink(0x242830))
    canvas.drawCircle(600, status_y+1, 10, ink(0x10131B))
    canvas.drawCircle(596, status_y-5, 3.5, ink(0x3A4C75))
    canvas.restore()
