"""
paint.py: the brush engine behind draw_assets.py (the "Krita" step).

Every drawing is painted in three passes, the way a watercolour illustrator works:

  Pass 1  WASH    flat local colour, wet edges where pigment pools, a few hard-edged blooms
                  (backruns) and paper granulation.                     -> shape(), blob()
  Pass 2  FORM    one light, from the upper left. Shading is laid as 2-3 FLAT glazes with crisp,
                  wandering wet edges (never an airbrush gradient), plus a flat lit shape.
                  form = 'round' | 'cyl' | 'vcyl' | 'flat'.             -> shadow(), light(), ao()
  Pass 3  DETAIL  marks placed with intent: they gather on the shadow side, along edges and in
                  clusters, and leave the lit areas quiet. Every mark is a tapered, curved stroke
                  (heavy start, thin flick). Grass comes in fanned tufts. -> tex(), hatch(), hl()

What makes it read as drawn by a hand and not by a program (see CLAUDE.md, "art direction"):
  * no even noise: marks are clustered and placed by form (tex placement map)
  * no ruler strokes: tapered, curved marks; outlines drift slowly instead of jittering per vertex
  * straight-edged shapes are inked edge by edge, overshooting at the corners (sometimes a gap)
  * every drawing has its own slight lean and warp (Pad.P), so nothing is perfectly square
  * the background gets less detail than the foreground (Pad.detail)

A Pad is drawn twice for the runtime "boil". Everything that decides WHAT is painted (shapes, marks,
watercolour blooms, paper grain) is identical in both versions; only the ink lines drift a little.
So the boil reads as a gentle living line, not a flickering surface.
"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 3                       # supersampling: paint at 3x, shrink at the end (smooth lines)
INK = '#2c2521'
LIGHT = (-.62, -.78)         # direction TO the light in image coords (x right, y down): upper left
FONT = None


def set_font(path):
    global FONT
    FONT = path


def C(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


SHADE = C('#7a6c9c')         # the cool violet a painter glazes shadows with (used as a multiply)
WARM = C('#fff0cf')          # warm light on the lit shapes


def mix(a, b, t):
    a, b = C(a), C(b); c = a + (b - a) * t
    return '#' + ''.join(f'{int(round(v * 255)):02x}' for v in np.clip(c, 0, 1))


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def box1d(x, r, ax):
    pad = [(0, 0)] * x.ndim; pad[ax] = (r + 1, r)
    c = np.cumsum(np.pad(x, pad), axis=ax); n = x.shape[ax]
    return (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, range(0, n), axis=ax)) / (2 * r + 1)


def fblur(x, r):
    r = max(1, int(r))
    for _ in range(2):
        x = box1d(box1d(x, r, 0), r, 1)
    return x


def cr(pts, closed, step):
    """Catmull-Rom through pts, sampled every `step` px."""
    n = len(pts)
    if n < 3: closed = False
    out = []
    for i in (range(n) if closed else range(n - 1)):
        p0 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if closed else pts[min(i + 2, n - 1)]
        k = max(2, int(math.dist(p1, p2) / step))
        for s in range(k):
            t = s / k; t2 = t * t; t3 = t2 * t
            out.append(tuple(0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in (0, 1)))
    if not closed: out.append(pts[-1])
    return out


def lin(pts, closed, step):
    out = []; n = len(pts)
    for i in (range(n) if closed else range(n - 1)):
        a, b = pts[i], pts[(i + 1) % n]; k = max(1, int(math.dist(a, b) / step))
        for s in range(k):
            t = s / k; out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    if not closed: out.append(pts[-1])
    return out


def R(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rot(pts, cx, cy, a):
    c, s = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


def arc(cx, cy, rx, ry, a0, a1, n=16):
    return [(cx + math.cos(a) * rx, cy + math.sin(a) * ry) for a in np.linspace(a0, a1, n)]


def taper(d, pts, w0, w1, fill=255):
    """a pressure stroke on a PIL mask: width w0 at the first point, w1 at the last (px)"""
    if len(pts) < 2: return
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]; tot = sum(seg) or 1; acc = 0
    for i, L in enumerate(seg):
        a, b = pts[i], pts[i + 1]; k = max(1, int(L / 1.2))
        for s in range(k + (i == len(seg) - 1)):
            t = s / k; u = (acc + L * t) / tot; r = max(.45, (w0 + (w1 - w0) * u) / 2)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
        acc += L


def qcurve(p0, c, p1, n=7):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]) for t in np.linspace(0, 1, n)]


class Pad:
    """A drawing surface in world units: (0,0) is bottom-left, (w,h) top-right.
    warp: how much hand lean/warp this drawing gets (0 for wheels and tiles). detail: 1 foreground, ~.35 far backdrops."""

    def __init__(s, w, h, ppu, seed, var, warp=1.0, detail=1.0):
        s.w, s.h, s.ppu, s.S = w, h, ppu, ppu * SS
        s.seed, s.var = seed, var
        s.W = max(8, int(round(w * ppu))) * SS; s.H = max(8, int(round(h * ppu))) * SS
        s.c = np.zeros((s.H, s.W, 4), np.float32)              # premultiplied RGBA
        s.r = random.Random(seed)                                # structure: same in both versions
        s.j = random.Random(seed * 7919 + var * 104729 + 13)     # line jitter: differs per version
        s.np = np.random.default_rng(seed * 31)                  # paint texture: same in both versions (no flicker)
        s.jit = 1.0 / ppu                                        # about one final pixel, in units
        s.detail = detail
        s.offreg = True                                          # fills sit slightly off their ink line (off for exact work)
        rw = random.Random(seed * 3 + 1); k = .013 * warp; m = min(w, h)
        s.wp = (rw.uniform(-1, 1) * k * 1.4, k * m, rw.uniform(.8, 1.8), rw.random() * 6, k * .8 * m, rw.uniform(.8, 1.8), rw.random() * 6)
        s.dph = s.j.gauss(0, .3)                                 # the line drift shifts a little per version

    def P(s, x, y):
        """units -> supersampled px, through this drawing's own slight lean and warp (fades to 0 at the pad border)"""
        lean, a1, f1, p1, a2, f2, p2 = s.wp
        if a1 or lean:
            fx = min(1., max(0., min(x, s.w - x) / (.12 * s.w))); fy = min(1., max(0., min(y, s.h - y) / (.12 * s.h)))
            x = x + (lean * (y - s.h * .3) + a1 * math.sin(y / s.h * f1 * math.pi + p1)) * fx
            y = y + a2 * math.sin(x / s.w * f2 * math.pi + p2) * fy
        return (x * s.S, (s.h - y) * s.S)

    def J(s, pts, amt=1.0): return [(x + s.j.gauss(0, s.jit * amt), y + s.j.gauss(0, s.jit * amt)) for x, y in pts]

    def bbox(s, px, pad):
        xs = [p[0] for p in px]; ys = [p[1] for p in px]
        x0, y0 = min(s.W - 1, max(0, int(min(xs) - pad))), min(s.H - 1, max(0, int(min(ys) - pad)))
        x1, y1 = min(s.W, int(max(xs) + pad) + 1), min(s.H, int(max(ys) + pad) + 1)
        return (x0, y0, max(x1, x0 + 1), max(y1, y0 + 1))      # never empty, even if the shape is off the pad

    def comp(s, rgb, a, bb):
        x0, y0, x1, y1 = bb
        if x1 <= x0 or y1 <= y0: return
        reg = s.c[y0:y1, x0:x1]; a = a[..., None]
        col = rgb if rgb.ndim == 3 else np.broadcast_to(rgb, a.shape[:2] + (3,))
        reg[:] = np.concatenate([col * a, a], -1) + reg * (1 - a)

    def mask(s, px, bb):
        x0, y0, x1, y1 = bb
        m = Image.new('L', (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(m).polygon([(x - x0, y - y0) for x, y in px], fill=255)
        return np.asarray(m, np.float32) / 255

    def _drift(s, out, closed):
        """a hand drifts slowly along a line: low-frequency sideways wander, not per-vertex jitter"""
        n = len(out)
        if n < 4: return out
        cum = [0.0]
        for i in range(1, n): cum.append(cum[-1] + math.dist(out[i - 1], out[i]))
        tot = cum[-1] + (math.dist(out[-1], out[0]) if closed else 0)
        if tot < 8 * SS: return out
        A = s.S * s.jit * 1.1                                   # ~1 final px
        k1 = max(1, round(tot / (110 * SS))); k2 = max(2, round(tot / (32 * SS)))
        if not closed: k1, k2 = tot / (110 * SS), tot / (32 * SS)
        p1, p2 = s.r.random() * 6 + s.dph, s.r.random() * 6 - s.dph
        res = []
        for i in range(n):
            a, b = out[i - 1] if (closed or i) else out[0], out[(i + 1) % n] if (closed or i < n - 1) else out[-1]
            dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
            t = cum[i] / tot; o = A * (math.sin(math.tau * k1 * t + p1) + .45 * math.sin(math.tau * k2 * t + p2))
            res.append((out[i][0] - dy / L * o, out[i][1] + dx / L * o))
        return res

    def path(s, pts, smooth, closed=True, exact=False):
        if exact:               # for parts that must sit exactly on another shape (snow on a ridge): no wobble at all
            px = [s.P(x, y) for x, y in pts]; return (cr if smooth else lin)(px, closed, SS * 2)
        pts = s.J(pts, .35)
        if not smooth:          # hand-drawn straight lines bow a little
            q = []; n = len(pts)
            for i in (range(n) if closed else range(n - 1)):
                a, b = pts[i], pts[(i + 1) % n]; q.append(a)
                dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy)
                if L > 6 * s.jit:
                    o = s.r.gauss(0, s.jit * 1.3) + s.j.gauss(0, s.jit * .3)
                    q.append(((a[0] + b[0]) / 2 - dy / L * o, (a[1] + b[1]) / 2 + dx / L * o))
            if not closed: q.append(pts[-1])
            pts = q
        px = [s.P(x, y) for x, y in pts]
        return s._drift((cr if smooth else lin)(px, closed, SS * 2), closed)

    def _noise(s, hh, ww, cell):
        cell = max(2, int(cell))
        g = s.np.random((hh // cell + 3, ww // cell + 3)).astype(np.float32)
        return np.asarray(Image.fromarray(g, 'F').resize((ww, hh), Image.BICUBIC), np.float32) - .5

    # ---- PASS 1 (wash) + PASS 2 (form glazes), per shape ------------------------------------
    def _fill(s, path, col, wash, alpha, form, fk):
        ox, oy = s.r.gauss(0, s.S * s.jit * .6), s.r.gauss(0, s.S * s.jit * .6)      # paint slightly off the line
        if s.offreg: path = [(x + ox, y + oy) for x, y in path]
        bb = s.bbox(path, 6 * SS)
        m = fblur(s.mask(path, bb), 0.6 * SS)
        hh, ww = m.shape
        if wash:
            det = .4 + .6 * s.detail
            inner = fblur(m, 3 * SS); edge = np.clip(m - inner, 0, 1)                    # pigment pools at the wet edge
            bloom = smoothstep(.13, .17, s._noise(hh, ww, 34 * SS))                     # a few backruns: a lighter patch...
            brim = np.clip(bloom - fblur(bloom, 1.3 * SS), 0, 1)                         # ...with a darker hard rim
            fine = s.np.normal(0, 1, (hh, ww)).astype(np.float32) * .014 * det           # paper granulation
            ys = np.linspace(-.5, .5, hh, dtype=np.float32)[:, None]
            shade = (1 + (.04 * bloom - .13 * brim) * det + fine - ys * .04) * (1 - .42 * edge)
            rgb = np.clip(col[None, None, :] * shade[..., None], 0, 1)
        else:
            rgb = np.broadcast_to(col, (hh, ww, 3)).copy()
        if form and fk > 0:
            rgb = s._form(m, rgb, form, fk)
        s.comp(rgb, m * alpha, bb)

    def _form(s, m, rgb, form, k):
        hh, ww = m.shape
        ys, xs = np.nonzero(m > .5)
        if len(xs) < 12: return rgb
        cx, cy = xs.mean(), ys.mean()
        rx = max(3., (xs.max() - xs.min()) / 2); ry = max(3., (ys.max() - ys.min()) / 2)
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        LX, LY = LIGHT

        def rimlight(rad, gain):
            d = fblur(m, max(2, int(rad)))
            gy, gx = np.gradient(d); mag = np.hypot(gx, gy) + 1e-6
            lam = -(gx * LX + gy * LY) / mag                     # outward normal . light
            return lam * np.clip((1 - d) * gain, 0, 1)

        if form == 'round':          # a lump: lit upper-left, core shadow lower-right
            dist = np.hypot((xx - cx - LX * rx * .38) / rx, (yy - cy - LY * ry * .38) / ry)     # curved: the shadow is a crescent
            sh = .95 * (.9 - dist) + .35 * rimlight(min(rx, ry) * .45, 1.5)
        elif form == 'cyl':          # lying cylinder (boilers, logs, pipes): highlight band near the top
            v = (yy - cy) / ry
            sh = np.cos((v + .45) * 1.55) - .3 + .3 * smoothstep(.72, 1.0, v)
        elif form == 'vcyl':         # standing cylinder (towers, posts, trunks): lit left, dark right
            u = (xx - cx) / rx
            sh = np.cos((u + .4) * 1.5) - .32 + .22 * smoothstep(.75, 1.0, u)
        else:                        # 'flat': a plane facing us, lit from above, darker at the foot
            g = -(yy - cy) / ry
            sh = .2 * g + .45 * rimlight(min(rx, ry) * .14, 2.2) - .02          # glaze only the lower part and the shadow-side rim
        # a painter does not airbrush: the same light is laid as flat glazes whose edges wander
        shn = sh * k + s._noise(hh, ww, 22 * SS) * .08 + s._noise(hh, ww, 6 * SS) * .03
        dark = -shn
        gl = (smoothstep(.04, .085, dark) * .5 + smoothstep(.46, .5, dark) * .2) * (.5 if form == 'flat' else 1)   # half tone, core; planes get a lighter glaze
        pool = np.clip(gl - fblur(gl, 1.4 * SS), 0, 1) * 1.15                             # pigment pools at each glaze edge
        g3 = np.clip(gl + pool, 0, 1)[..., None]
        rgb = rgb * (1 - g3 * (1 - SHADE))
        lit = (smoothstep(.3, .34, shn) * .26)[..., None]                                 # one flat lit shape
        return rgb + (WARM - rgb) * lit

    # ---- ink: tapered, pressure-varying, heavier on the side away from the light -------------
    def _stroke(s, path, closed, w, ia, col, weight=True, fac0=1.0):
        w = (w or 0.045) * s.S * fac0
        if closed and len(path) > 8:
            k = s.r.randrange(len(path)); path = path[k:] + path[:k]
            if s.r.random() < .3: path = path[:-max(2, len(path) // 30)]                   # the pen lifts a little early
            else: path = path + path[:max(2, len(path) // 22)]                            # ...or runs on past the start
        n = len(path)
        fac = [1.0] * n
        if closed and weight and n > 6:
            A = sum(path[i][0] * path[(i + 1) % n][1] - path[(i + 1) % n][0] * path[i][1] for i in range(n))
            sg = 1 if A > 0 else -1
            for i in range(n):
                a, b = path[(i - 2) % n], path[(i + 2) % n]
                dx, dy = b[0] - a[0], b[1] - a[1]; Ln = math.hypot(dx, dy) or 1
                nx, ny = dy / Ln * sg, -dx / Ln * sg
                fac[i] = .7 + .75 * max(0, -(nx * LIGHT[0] + ny * LIGHT[1]))
        bb = s.bbox(path, w * 2 + 4); x0, y0 = bb[0], bb[1]
        m = Image.new('L', (bb[2] - x0, bb[3] - y0), 0); d = ImageDraw.Draw(m)
        ph = s.r.random() * 6; prev = None
        for i, (x, y) in enumerate(path):
            t = i / max(1, n - 1)
            tap = min(1, t / 0.08, (1 - t) / 0.12) ** 0.6 if n > 6 else 1
            r = max(0.35 * SS, w / 2 * tap * fac[i] * (0.78 + 0.28 * math.sin(i * 0.06 + ph)))
            q = (x - x0, y - y0)
            if prev: d.line([prev, q], fill=255, width=max(1, int(2 * r)))
            d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=255); prev = q
        s.comp(C(col), np.asarray(m, np.float32) / 255 * ia, bb)

    def _edges(s, pts, w, ia, col):
        """ink a straight-edged shape the way a hand does: one stroke per edge, overshooting the corners, sometimes short"""
        n = len(pts); wu = (w or .045)
        A = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        sg = 1 if A > 0 else -1
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy)
            if L < 1e-6: continue
            ux, uy = dx / L, dy / L
            o0, o1 = (s.r.uniform(-.3, 1.1) * wu for _ in range(2))
            if s.r.random() < .1: o1 = -min(L * .2, 1.6 * wu)                          # a small gap at this corner
            o0, o1 = min(o0, L * .25), min(o1, L * .25)
            seg = [(a[0] - ux * o0, a[1] - uy * o0), (b[0] + ux * o1, b[1] + uy * o1)]
            nx, ny = uy * sg, -ux * sg                                                    # outward normal (y up)
            fac = .72 + .7 * max(0, -(nx * LIGHT[0] - ny * LIGHT[1]))                     # heavier away from the light
            s._stroke(s.path(seg, False, closed=False), False, w, ia, col, fac0=fac)

    # ---- public drawing API ---------------------------------------------------------------------
    def shape(s, pts, col, smooth=False, ink=True, w=None, wash=True, ia=1.0, alpha=0.97, inkcol=INK, form='auto', fk=1.0, exact=False):
        """Pass 1 + 2 + ink for one shape. form: 'auto' = round if smooth else flat; None = no shading.
        exact: no wobble, so another exact shape can share its edges."""
        if form == 'auto': form = 'round' if smooth else 'flat'
        p = s.path(pts, smooth, exact=exact)
        if col: s._fill(p, C(col), wash, alpha, form, fk)
        if ink:
            if smooth or len(pts) > 10: s._stroke(p, True, w, ia, inkcol)
            else: s._edges(pts, w, ia, inkcol)

    def ell(s, cx, cy, rx, ry, n=18, wob=0.05, spike=0.0, lumps=0, la=.12):
        out = []; ph = s.r.random() * 6; ph2 = s.r.random() * 6
        for i in range(n):
            a = i / n * math.tau
            k = 1 + s.r.uniform(-wob, wob) + (spike if i % 2 else -spike)
            if lumps: k += la * (abs(math.sin(a * lumps / 2 + ph2)) - .5)
            out.append((cx + math.cos(a + ph) * rx * k, cy + math.sin(a + ph) * ry * k))
        return out

    def blob(s, cx, cy, rx, ry, col, n=18, wob=0.05, spike=0.0, lumps=0, la=.12, **kw):
        kw.setdefault('form', 'round')
        s.shape(s.ell(cx, cy, rx, ry, n, wob, spike, lumps, la), col, smooth=True, **kw)

    def line(s, pts, w=None, smooth=True, a=1.0, col=INK):
        s._stroke(s.path(pts, smooth, closed=False), False, w, a, col)

    def hl(s, pts, w=.022, a=.85, col='#fffaf0', smooth=True):
        """an opaque gouache highlight stroke (or a dot if one point is given)"""
        if len(pts) == 1:
            x, y = pts[0]; s.blob(x, y, w, w, col, ink=False, wash=False, form=None, alpha=a); return
        s._stroke(s.path(pts, smooth, closed=False), False, w, a, col)

    def _place(s, reg, spp, bias='shadow'):
        """where a hand would put marks: the shadow side, along the edges, and in clusters (0..1 map)"""
        hh, ww = reg.shape
        ys, xs = np.nonzero(reg > .5)
        if len(xs) < 4: return np.zeros_like(reg)
        cx, cy = xs.mean(), ys.mean(); rx = max(2., (xs.max() - xs.min()) / 2); ry = max(2., (ys.max() - ys.min()) / 2)
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        sd = np.clip(((xx - cx) / rx * -LIGHT[0] + (yy - cy) / ry * -LIGHT[1]) * .6 + .5, 0, 1)
        if bias == 'light': sd = 1 - sd
        if bias == 'even': sd = sd * 0 + .55
        edge = np.clip((1 - fblur(reg, max(2, spp * .7))) * 2.4, 0, 1) * reg
        cl = smoothstep(-.06, .14, s._noise(hh, ww, max(4, spp * 2.2)))
        return np.clip((.08 + .72 * sd ** 1.4 + .5 * edge) * (.25 + .75 * cl), 0, 1)

    def hatch(s, pts, sp=0.09, ang=0.8, w=0.016, a=0.38, smooth=False, col=INK):
        p = s.path(pts, smooth); bb = s.bbox(p, 2); reg = s.mask(p, bb)
        hh, ww = reg.shape; m = Image.new('L', (ww, hh), 0); d = ImageDraw.Draw(m)
        spp = sp * s.S / max(.5, s.detail ** .5); ca, sa = math.cos(ang), math.sin(ang); diag = ww + hh; k = -diag
        lw = max(1., w * s.S)
        while k < diag:
            cx, cy = ww / 2 - sa * k, hh / 2 + ca * k; jj = s.r.gauss(0, spp * 0.1)
            L = diag * s.r.uniform(.5, 1)
            taper(d, [(cx - ca * L + jj, cy - sa * L), (cx + ca * L + jj, cy + sa * L)], lw * 1.3, lw * .4)
            k += spp * (0.85 + 0.3 * s.r.random())
        W = s._place(reg, spp)
        s.comp(C(col), np.asarray(m, np.float32) / 255 * reg * a * np.clip(W * 1.4, 0, 1), bb)

    # ---- PASS 2 helpers: glazes that only touch paint already on the pad ------------------------
    def _region(s, pts, smooth, soft):
        p = s.path(pts, smooth); bb = s.bbox(p, 6 * SS)
        m = s.mask(p, bb); hh, ww = m.shape
        m = smoothstep(.4, .6, fblur(m, max(1, soft * SS)) + s._noise(hh, ww, 7 * SS) * .25)   # a wet, wandering edge
        return fblur(m, .7 * SS), bb

    def shadow(s, pts, amt=.4, smooth=False, soft=1.5):
        """cast shadow: a cool multiply glaze over what is already painted (alpha unchanged)"""
        m, (x0, y0, x1, y1) = s._region(pts, smooth, soft)
        pool = np.clip(m - fblur(m, 1.4 * SS), 0, 1) * .8
        reg = s.c[y0:y1, x0:x1]; reg[..., :3] *= 1 - (amt * np.clip(m + pool, 0, 1.3))[..., None] * (1 - SHADE)

    def light(s, pts, amt=.3, smooth=False, soft=2.5, col=None):
        m, (x0, y0, x1, y1) = s._region(pts, smooth, soft)
        reg = s.c[y0:y1, x0:x1]; c = WARM if col is None else C(col)
        reg[..., :3] += (c * reg[..., 3:4] - reg[..., :3]) * (amt * m)[..., None]

    def ao(s, h=.5, amt=.35, y0=0.0):
        """contact shadow at the foot of the drawing: a painted band with a soft top, not a gradient"""
        Y = np.arange(s.H, dtype=np.float32)[:, None]
        y = (s.H - Y) / s.S - y0
        X = np.arange(s.W, dtype=np.float32)[None, :]
        wav = .1 * np.sin(X / s.S * 5.3 + s.r.random() * 6) + .06 * np.sin(X / s.S * 13.1)
        f = amt * (.7 * smoothstep(.62 + wav, .48 + wav, y / h) + .3 * np.clip(1 - y / h, 0, 1))
        s.c[..., :3] *= 1 - f[..., None] * (1 - SHADE * .8)

    def glow(s, cx, cy, rx, ry, col, power=2.0, amt=1.0):
        """a soft radial light, limited to its own box"""
        X, Y = s.P(cx, cy); bb = (max(0, int(X - rx * s.S)), max(0, int(Y - ry * s.S)), min(s.W, int(X + rx * s.S) + 1), min(s.H, int(Y + ry * s.S) + 1))
        if bb[2] <= bb[0] or bb[3] <= bb[1]: return
        yy, xx = np.mgrid[bb[1]:bb[3], bb[0]:bb[2]].astype(np.float32)
        d = np.sqrt(((xx - X) / (rx * s.S)) ** 2 + ((yy - Y) / (ry * s.S)) ** 2)
        s.comp(C(col), (np.clip(1 - d, 0, 1) ** power * amt).astype(np.float32), bb)

    radial = glow

    # ---- PASS 3: surface texture, clipped to a shape, placed with intent ------------------------
    def tex(s, pts, kind, col=INK, a=.35, smooth=False, sp=.12, w=.018, dens=1.0, ang=0.0, cols=None, bias='shadow'):
        """bias: where marks gather. 'shadow' (default), 'light' (highlight dabs) or 'even' (patterns that must read everywhere)."""
        exact = [s.P(x, y) for x, y in pts]
        bb = s.bbox(exact, 3 * SS)
        x0, y0, x1, y1 = bb; ww, hh = x1 - x0, y1 - y0
        if ww < 4 or hh < 4: return
        reg = s.mask(s.path(pts, smooth), bb)
        S = s.S; spp = max(3., sp * S); lw = max(1., w * S)
        dens = dens * s.detail
        r = s.r
        Wm = s._place(reg, spp, bias)
        ok = lambda x, y: r.random() < Wm[min(hh - 1, max(0, int(y))), min(ww - 1, max(0, int(x)))]
        layers = {}                                   # colour -> mask

        def M(c):
            if c not in layers: layers[c] = Image.new('L', (ww, hh), 0)
            return ImageDraw.Draw(layers[c])
        d = M(col)
        area = ww * hh / (spp * spp)
        fade = True                                    # structured patterns fade out toward the light instead
        if kind in ('wood', 'grain'):                 # long wavy grain lines, broken, the odd knot
            y = r.uniform(0, spp)
            while y < hh:
                ph = r.random() * 6; amp = spp * .16; seg = []
                for x in np.arange(-4, ww + 8, 3 * SS):
                    if r.random() < .035 and len(seg) > 1: taper(d, seg, lw * 1.2, lw * .5); seg = []
                    seg.append((x, y + math.sin(x / (spp * 3.1) + ph) * amp))
                if len(seg) > 1: taper(d, seg, lw * 1.2, lw * .5)
                y += spp * r.uniform(.6, 1.4)
            for _ in range(int(area / 30 * dens) + (r.random() < .6)):
                kx, ky, kr = r.uniform(0, ww), r.uniform(0, hh), spp * r.uniform(.22, .4)
                d.ellipse([kx - kr * 1.7, ky - kr * .6, kx + kr * 1.7, ky + kr * .6], outline=255, width=int(lw))
        elif kind in ('planks', 'hplanks'):           # boards with gaps and nail heads
            vert = kind == 'planks'; L = ww if vert else hh; Lo = hh if vert else ww
            k = r.uniform(.6, 1) * spp
            while k < L:
                a0, a1 = k + r.gauss(0, spp * .04), k + r.gauss(0, spp * .04)
                taper(d, [(a0, -2), (a1, Lo + 2)] if vert else [(-2, a0), (Lo + 2, a1)], lw * 1.3, lw * .7)
                for e in (spp * .45, Lo - spp * .45):
                    if r.random() < .7 * dens:
                        nx, ny = (k + spp * .5, e) if vert else (e, k + spp * .5); nr = lw * 1.1
                        d.ellipse([nx - nr, ny - nr, nx + nr, ny + nr], fill=255)
                k += spp * r.uniform(.85, 1.15)
        elif kind == 'brick':                        # only some bricks are drawn, mostly in shadow: the eye fills in the rest
            bh = spp * .5; row = 0; y = r.uniform(0, bh)
            while y < hh:
                x = -r.uniform(0, spp) - (spp * .5 if row % 2 else 0)
                while x < ww:
                    if r.random() < .9 * dens and ok(x + spp / 2, y + bh / 2):
                        g = lw * 1.2
                        d.rounded_rectangle([x + g, y + g, x + spp - g, y + bh - g], radius=int(bh * .2), outline=255, width=int(lw))
                    x += spp
                y += bh; row += 1
            fade = False
        elif kind == 'stone':                         # irregular stones, in groups
            for _ in range(int(area * .9 * dens)):
                cx, cy = r.uniform(0, ww), r.uniform(0, hh)
                if not ok(cx, cy): continue
                rx, ry = spp * r.uniform(.3, .55), spp * r.uniform(.22, .4)
                pts2 = [(cx + math.cos(t) * rx * r.uniform(.85, 1.1), cy + math.sin(t) * ry * r.uniform(.85, 1.1)) for t in np.linspace(0, math.tau, 13)[:-1]]
                d.line(pts2 + pts2[:1], fill=255, width=int(lw), joint='curve')
            fade = False
        elif kind == 'tiles':                         # rows of scalloped roof tiles, drawn where the roof turns away
            th = spp * .55; row = 0; y = r.uniform(0, th)
            while y < hh + th:
                x = -(spp * .5 if row % 2 else 0) - r.uniform(0, spp * .2)
                while x < ww + spp:
                    if r.random() < .95 * dens and ok(x + spp / 2, y):
                        d.arc([x, y - th * .75, x + spp, y + th * .75], 10 + r.uniform(0, 15), 170 - r.uniform(0, 15), fill=255, width=int(lw))
                    x += spp
                y += th; row += 1
            fade = False
        elif kind == 'thatch':                        # short downward strokes in staggered rows
            y = 0
            while y < hh:
                x = r.uniform(-spp, 0)
                while x < ww:
                    L = spp * r.uniform(.6, 1.2); a2 = ang + r.uniform(-.15, .15)
                    if ok(x, y): taper(d, qcurve((x, y), (x + math.sin(a2) * L * .5 + r.uniform(-1, 1) * spp * .06, y + L * .5), (x + math.sin(a2) * L, y + math.cos(a2) * L), 5), lw * 1.4, lw * .3)
                    x += spp * r.uniform(.16, .3) / max(.3, dens)
                y += spp * .55
            fade = False
        elif kind in ('leaves', 'dabs'):              # leaf dabs that follow the contour, in little groups
            palette = cols or [col]
            gb = fblur(reg, max(2, spp * .8)); gy, gx = np.gradient(gb)
            for _ in range(int(area * 1.5 * dens)):
                cx, cy = r.uniform(0, ww), r.uniform(0, hh)
                if not ok(cx, cy): continue
                iy, ix = min(hh - 1, int(cy)), min(ww - 1, int(cx))
                g2 = math.hypot(gx[iy, ix], gy[iy, ix])
                base = math.atan2(gy[iy, ix], gx[iy, ix]) + math.pi / 2 if g2 > 1e-3 else r.uniform(0, math.tau)
                c2 = palette[r.randrange(len(palette))]; dd = M(c2)
                for _k in range(r.randint(1, 3)):
                    L = spp * r.uniform(.22, .55); a2 = base + r.uniform(-.6, .6)
                    px, py = cx + r.uniform(-1, 1) * L * 1.2, cy + r.uniform(-1, 1) * L * 1.2
                    ca, sa = math.cos(a2), math.sin(a2); bend = r.uniform(-.25, .25)
                    side = [(math.sin(math.pi * t) * L * .36, (t * 2 - 1) * L) for t in np.linspace(0, 1, 6)]
                    lens = [(px + ca * v - sa * (u + bend * L * (1 - ((v / L) ** 2))), py + sa * v + ca * (u + bend * L * (1 - ((v / L) ** 2)))) for u, v in side] + \
                           [(px + ca * v - sa * (-u + bend * L * (1 - ((v / L) ** 2))), py + sa * v + ca * (-u + bend * L * (1 - ((v / L) ** 2)))) for u, v in reversed(side)]
                    dd.polygon(lens, fill=255)
            fade = False
        elif kind in ('grass', 'fur', 'needles', 'straw', 'bark'):
            n = int(area * {'grass': .9, 'fur': 1.8, 'needles': 2.4, 'straw': 1.5, 'bark': .7}[kind] * dens)
            for _ in range(n):
                cx, cy = r.uniform(0, ww), r.uniform(0, hh)
                if not ok(cx, cy): continue
                if kind == 'grass':                   # a tuft: 3-5 curved blades fanning out of one base
                    lean = r.uniform(-.3, .3); nb = r.randint(3, 5)
                    for b in range(nb):
                        a2 = lean + (b - (nb - 1) / 2) * r.uniform(.18, .32); L = spp * r.uniform(.5, 1.1)
                        tip = (cx + math.sin(a2) * L, cy - math.cos(a2) * L)
                        ctl = (cx + math.sin(a2 * .3) * L * .55, cy - math.cos(a2 * .3) * L * .55)
                        taper(d, qcurve((cx + (b - nb / 2) * lw * .8, cy), ctl, tip), lw * 1.9, lw * .25)
                elif kind == 'fur':                   # flicks in little parallel groups
                    a2 = ang + r.uniform(-.3, .3)
                    for g in range(r.randint(1, 3)):
                        L = spp * r.uniform(.25, .45); ox, oy = -math.sin(a2) * g * lw * 2.2, math.cos(a2) * g * lw * 2.2
                        p0 = (cx + ox, cy + oy); p1 = (p0[0] + math.cos(a2) * L, p0[1] + math.sin(a2) * L)
                        taper(d, qcurve(p0, ((p0[0] + p1[0]) / 2 + math.sin(a2) * L * .15, (p0[1] + p1[1]) / 2 - math.cos(a2) * L * .15), p1, 5), lw * 1.5, lw * .25)
                elif kind == 'needles':
                    L = spp * r.uniform(.25, .4)
                    for sg in (-1, 1):
                        a2 = ang + sg * .55 + r.uniform(-.1, .1)
                        taper(d, [(cx, cy), (cx + math.cos(a2) * L, cy + math.sin(a2) * L)], lw * 1.4, lw * .3)
                elif kind == 'straw':
                    L = spp * r.uniform(.8, 1.6); a2 = ang + r.uniform(-.25, .25); bend = r.uniform(-.3, .3)
                    pts2 = [(cx + math.cos(a2 + bend * t) * L * t, cy + math.sin(a2 + bend * t) * L * t) for t in np.linspace(0, 1, 6)]
                    taper(d, pts2, lw * 1.4, lw * .35)
                else:   # bark: broken wavy lines, heavier where they start
                    L = spp * r.uniform(1.2, 2.6); ph = r.random() * 6
                    pts2 = [(cx + math.sin(t * 2.2 + ph) * spp * .12, cy + L * (t - .5)) for t in np.linspace(0, 1, 7)]
                    taper(d, pts2, lw * 1.5, lw * .5)
            fade = False
        elif kind == 'dots':
            palette = cols or [col]
            for _ in range(int(area * 2.2 * dens)):
                cx, cy = r.uniform(0, ww), r.uniform(0, hh)
                if not ok(cx, cy): continue
                rr = spp * r.uniform(.06, .14); dd = M(palette[r.randrange(len(palette))])
                dd.ellipse([cx - rr, cy - rr * r.uniform(.75, 1), cx + rr, cy + rr], fill=255)
            fade = False
        elif kind == 'ripple':
            for _ in range(int(area * .8 * dens)):
                cx, cy = r.uniform(0, ww), r.uniform(0, hh)
                if not ok(cx, cy): continue
                L = spp * r.uniform(.4, 1.1)
                taper(d, [(cx - L + 2 * L * t, cy - math.sin(math.pi * t) * L * .14) for t in np.linspace(0, 1, 7)], lw * .5, lw * 1.3)
            fade = False
        elif kind == 'scales':
            y = 0; row = 0
            while y < hh + spp:
                x = -(spp * .5 if row % 2 else 0)
                while x < ww + spp:
                    if ok(x + spp / 2, y): d.arc([x, y - spp * .5, x + spp, y + spp * .5], 20, 160, fill=255, width=int(lw))
                    x += spp
                y += spp * .55; row += 1
            fade = False
        Wf = np.clip(.15 + Wm * 1.3, 0, 1) if fade else 1.0
        for c, im in layers.items():
            s.comp(C(c), np.asarray(im, np.float32) / 255 * reg * a * Wf, bb)

    def text(s, txt, x, y, size, col=INK, anchor='mm'):
        f = ImageFont.truetype(FONT, int(size * s.S)); m = Image.new('L', (s.W, s.H), 0); X, Y = s.P(x, y)
        ImageDraw.Draw(m).text((X + s.j.gauss(0, s.S * s.jit * .3), Y + s.j.gauss(0, s.S * s.jit * .3)), txt, font=f, fill=255, anchor=anchor)
        s.comp(C(col), np.asarray(m, np.float32) / 255, (0, 0, s.W, s.H))

    def bubble(s, txt, x, y, size, cols=('#f2b632', '#e86f5c', '#6fa8d6', '#7fb55e', '#f28fa8', '#a98bd6'), maxw=None, per='letter'):
        """Doodled heading letters, like a hand-made 'ABOUT ME' label: each letter is fattened into a coloured body,
        then outlined twice (ink, a paper gap, ink). Every letter tilts and bobs a little and gets its own colour
        (per='letter') or each word one colour (per='word'). Outlines of neighbouring letters run together, as when
        drawn by hand. Returns the size used (shrunk to fit maxw)."""
        r = random.Random(sum(ord(c) * (i + 7) for i, c in enumerate(txt)))      # same every build
        def lay(sz):
            f = ImageFont.truetype(FONT, max(4, int(sz * s.S))); sp = sz * s.S * .13
            adv = [f.getlength(ch) + sp for ch in txt]; return f, sp, adv, sum(adv) - sp
        f, sp, adv, tw = lay(size)
        if maxw and tw > maxw * s.S: size *= maxw * s.S / tw; f, sp, adv, tw = lay(size)
        Z = size * s.S; bR = Z * .07; lR = max(1.5, Z * .035); gR = Z * .05
        X, Y = s.P(x, y); X -= tw / 2
        glyphs = []; k = 0; ci = r.randrange(len(cols))
        for ch, a in zip(txt, adv):
            if ch == ' ': ci += 1; X += a; continue
            if per == 'letter': ci = k
            glyphs.append((ch, X + a / 2 - sp / 2 + s.j.gauss(0, s.S * s.jit * .4), Y + r.uniform(-.06, .06) * Z, r.uniform(-7, 7), cols[ci % len(cols)])); X += a; k += 1
        pad = int(Z * .9 + bR + 2 * lR + gR)

        def glyph_mask(ch, gx, gy, rot, stroke):
            im = Image.new('L', (pad * 2, pad * 2), 0)
            ImageDraw.Draw(im).text((pad, pad), ch, font=f, fill=255, anchor='mm', stroke_width=int(round(stroke)), stroke_fill=255)
            im = im.rotate(rot, resample=Image.BICUBIC)
            m = np.zeros((s.H, s.W), np.float32); x0, y0 = int(gx) - pad, int(gy) - pad
            sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(s.W, x0 + pad * 2), min(s.H, y0 + pad * 2)
            if sx1 > sx0 and sy1 > sy0: m[sy0:sy1, sx0:sx1] = np.asarray(im, np.float32)[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] / 255
            return m
        for col, rad in ((INK, bR + lR + gR + lR), ('#fbf3df', bR + lR + gR), (INK, bR + lR)):
            m = np.zeros((s.H, s.W), np.float32)
            for ch, gx, gy, rot, _ in glyphs: m = np.maximum(m, glyph_mask(ch, gx, gy, rot, rad))
            s.comp(C(col), m, (0, 0, s.W, s.H))
        for ch, gx, gy, rot, c in glyphs:
            s.comp(C(c), glyph_mask(ch, gx, gy, rot, bR), (0, 0, s.W, s.H))
            hl = glyph_mask(ch, gx - Z * .02, gy - Z * .025, rot, bR * .35) * glyph_mask(ch, gx, gy, rot, bR * .6)   # a little shine on the lit side
            s.comp(C('#ffffff'), hl * .35, (0, 0, s.W, s.H))
        return size

    def erase(s, pts, smooth=False):
        p = s.path(pts, smooth); bb = s.bbox(p, 2); m = fblur(s.mask(p, bb), 0.5 * SS)
        x0, y0, x1, y1 = bb; s.c[y0:y1, x0:x1] *= (1 - m)[..., None]

    def cut(s, pts, keep=False):
        """an exact (no wobble) scissor cut along a polygon: drop what is inside it, or keep only that (keep=True).
        For splitting one painting into layers whose edges must meet exactly."""
        m = s.cutmask(pts); s.c *= (m if keep else 1 - m)[..., None]

    def cutmask(s, pts):
        """the soft-edged mask of an exact polygon over the whole pad (drawn with a margin, so the pad border stays crisp)"""
        g = 4 * SS; m = s.mask([(x + g, y + g) for x, y in (s.P(*q) for q in pts)], (0, 0, s.W + 2 * g, s.H + 2 * g))
        return fblur(m, 0.5 * SS)[g:-g, g:-g]

    # ---- composite helpers ----------------------------------------------------------------------
    def foliage(s, cx, cy, rx, ry, cols, n=7, w=.05, leaf=True, sp=.11, inner=True):
        """A leafy mass: inked silhouette, clumps glazed one by one (pass 2), leaf dabs where clumps turn away (pass 3).
        cols = (shadow, mid, light)."""
        r = s.r
        bumps = [(cx, cy - ry * .05, rx * .58, ry * .58)]
        for i in range(n):
            a = i / n * math.tau + r.uniform(-.35, .35); rad = r.uniform(.5, .66)
            bumps.append((cx + math.cos(a) * rx * rad, cy + math.sin(a) * ry * rad, rx * r.uniform(.28, .44), ry * r.uniform(.3, .46)))
        shapes = [s.ell(x, y, a, b, n=26, wob=.04, lumps=7, la=.18) for x, y, a, b in bumps]
        for e in shapes: s.shape(e, None, smooth=True, w=w)                       # silhouette ink
        # paint from the shadow side toward the light, so lit clumps overlap the darker ones
        order = sorted(range(len(bumps)), key=lambda i: (bumps[i][0] - cx) / rx * LIGHT[0] + -(bumps[i][1] - cy) / ry * LIGHT[1])
        for rank, i in enumerate(order):
            x, y, a, b = bumps[i]
            t = (x - cx) / rx * LIGHT[0] + -(y - cy) / ry * LIGHT[1]          # +1 toward the light
            col = cols[2] if t > .25 else cols[1] if t > -.25 else cols[0]
            e = [(x + (px - x) * .93, y + (py - y) * .93) for px, py in shapes[i]]
            s.shape(e, col, smooth=True, ink=False, alpha=1, form='round', fk=.9)
            if inner and rank > 0 and t < .3:                                  # a few found edges between clumps
                k = len(e); part = e[int(k * .55):int(k * .85)]
                if len(part) > 2: s.line(part, w=w * .5, a=.45)
        if leaf:
            big = s.ell(cx, cy, rx * .86, ry * .86, n=24, wob=.02)
            s.tex(big, 'leaves', a=.6, sp=sp, dens=.5, smooth=True, cols=[mix(cols[0], '#1e3326', .45), cols[0]])
            s.tex(s.ell(cx - rx * .25, cy + ry * .25, rx * .5, ry * .45, n=18), 'leaves', a=.6, sp=sp, dens=.3, smooth=True,
                  cols=[mix(cols[2], '#fff6c8', .35)], bias='light')

    def rivets(s, pts, r=.022, col='#b9b1a4'):
        for x, y in pts:                     # a dark dot with a lit spot on its upper left
            s.glow(x + r * .15, y - r * .15, r * 1.1, r * 1.1, '#241c20', power=.6, amt=.75)
            s.glow(x - r * .3, y + r * .3, r * .55, r * .55, col, power=.7, amt=.9)

    def finish(s):
        W, H = s.W // SS, s.H // SS
        im = Image.fromarray((np.clip(s.c, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
        arr = np.stack([np.asarray(b.resize((W, H), Image.LANCZOS), np.float32) / 255 for b in im.split()], -1)
        a = arr[..., 3:4]; pr = arr[..., :3]
        # bleed colour into the transparent area so mipmaps and alpha edges never go dark
        fill = np.zeros_like(pr); have = np.zeros(a.shape[:2], bool)
        for r in (2, 6, 18, 48):
            num, den = fblur(pr, r), fblur(a, r)
            ok = (den[..., 0] > 1e-3) & ~have; fill[ok] = num[ok] / den[ok]; have |= ok
        fill[~have] = pr.sum((0, 1)) / max(1e-3, a.sum())
        rgb = np.where(a > 0.02, pr / np.maximum(a, 1e-4), fill)
        return Image.fromarray((np.clip(np.concatenate([rgb, a], -1), 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
