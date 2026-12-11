"""
Step 1 of the pipeline: the "Krita" step.
Paints every piece of the world in ink and watercolour, in three passes (see paint.py:
wash -> form -> detail), twice, so the lines can "boil" at runtime. Packs the pieces into
texture atlases and writes manifest.json: where each piece sits in its atlas, its size in
world units and its pivot point.

To use your own art instead: draw a piece in Krita at the same size ratio, export a
transparent PNG, and change that piece's d_* function to paste the PNG in. Everything after
this step stays the same.

usage:  python -I draw_assets.py <out_dir> <font.ttf>
        python -I draw_assets.py <out_dir> <font.ttf> --only engine,house_a --sheet preview.png
"""
import json, math, os, sys, zlib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # -I leaves the script's folder off the path
import paint
from paint import Pad, R, rot, arc, mix, INK, SS

OUT, FONT = sys.argv[1], sys.argv[2]
paint.set_font(FONT)
os.makedirs(OUT, exist_ok=True)
tau = math.tau

# ---- palette --------------------------------------------------------------------------------
WOOD, WOOD_D, WOOD_L = '#b07846', '#8a5a34', '#d3a26b'
DARK, IRON, GOLD, BRASS, RED = '#3a3236', '#4a4246', '#d9a848', '#caa24a', '#c4483a'
STONE, STONE_D = '#c2b9a8', '#8f877a'
CREAM, GLASS = '#f3ecde', '#9fc3d8'
LEAF = ('#4c7a47', '#6c9d53', '#9cc46f')          # shadow, mid, light
LEAF_Y = ('#6f8a3c', '#a6b650', '#d4d36c')
PINE = ('#2c5242', '#3c6b50', '#5f9064')
FOX, FOX_D, BEAR, DEER = '#e07a3a', '#a9521f', '#a8744a', '#b97c4a'
FLOWERS = ['#e0574a', '#f28fa8', '#f6d55c', '#ffffff', '#9fb8f0']
PORTALS = ((.6, 2.9), (9.1, 11.4))                # tunnel mouths in the hill, shared with tunnel_dark

# window centres, relative to each building's bottom-centre: (x, y[, glow scale]).
# The layout puts a night glow on every one of them.
WINDOWS = {
    'house_a': [(-.72, 1.45), (.72, 1.45)],
    'house_b': [(-.55, 1.3), (0, 2.38, .7)],
    'house_c': [(-.5, .78, 1.7), (-.95, 2.6), (.9, 2.6)],
    'station': [(.3, 2.0, .7), (-1.6, 1.35, 1.1)],
    'cottage': [(-.72, 1.1), (.72, 1.1)],
}


def puffy(p, bumps, col, w=.04, ia=.5, fk=.7):
    """several round bumps with one outer ink line (clouds, smoke, bushes)"""
    shapes = [p.ell(x, y, rx, ry, n=22, wob=.03) for x, y, rx, ry in bumps]
    for e in shapes: p.shape(e, None, smooth=True, w=w, ia=ia)
    order = sorted(range(len(bumps)), key=lambda i: bumps[i][1] - bumps[i][0] * .3)
    for i in order:
        x, y = bumps[i][:2]
        p.shape([(x + (a - x) * .93, y + (b - y) * .93) for a, b in shapes[i]], col, smooth=True, ink=False, alpha=1, fk=fk)


def window(p, cx, cy, ww=.44, hh=.5, shutters=None, box=True, curtain='#e9a7a0'):
    fw, fh = ww / 2 + .06, hh / 2 + .06
    if shutters:
        for sg in (-1, 1):
            sh = R(cx + sg * fw, cy - fh, cx + sg * (fw + ww * .42), cy + fh)
            p.shape(sh, shutters, w=.02, fk=.7); p.tex(sh, 'hplanks', sp=.07, a=.4, w=.008, dens=0)
    p.shape(R(cx - fw, cy - fh, cx + fw, cy + fh), CREAM, w=.026, fk=.6)
    p.shape(R(cx - ww / 2, cy - hh / 2, cx + ww / 2, cy + hh / 2), GLASS, w=.018, fk=.7)
    for sg in (-1, 1):
        x = cx + sg * ww / 2
        p.shape([(x, cy + hh / 2), (x - sg * .13, cy + hh / 2), (x - sg * .04, cy + hh * .1), (x, cy - hh * .05)], curtain, ink=False, form=None, smooth=True)
    p.hl([(cx - ww * .32, cy - hh * .1), (cx - ww * .08, cy + hh * .3)], w=.016, a=.55)
    p.line([(cx, cy - hh / 2), (cx, cy + hh / 2)], w=.018, smooth=False); p.line([(cx - ww / 2, cy), (cx + ww / 2, cy)], w=.018, smooth=False)
    if box:
        p.shape(R(cx - fw - .03, cy - fh - .12, cx + fw + .03, cy - fh), WOOD, w=.02)
        for k in range(6): p.blob(cx - fw + .03 + k * (2 * fw - .06) / 5, cy - fh + .03, .05, .045, LEAF[k % 3], w=.01, fk=.6)
        for k in range(4): p.blob(cx - fw + .1 + k * (2 * fw - .2) / 3, cy - fh + .08, .032, .032, FLOWERS[p.r.randrange(3)], w=.01, form=None)


# =========================================================================================
# TRAIN, CREW AND PIP
# =========================================================================================
def d_engine(p):
    p.shape(R(.15, .46, 3.46, .84), IRON)                                         # frame
    p.line([(.18, .78), (3.42, .78)], w=.016, col=GOLD, a=.9, smooth=False)
    p.rivets([(x, .6) for x in np.arange(.3, 3.4, .22)], r=.017)
    p.shape(R(2.7, .44, 3.32, .9), '#5c5660', form='cyl')                         # cylinder
    p.rivets([(2.76, .67), (3.26, .67)], r=.024)
    p.shape(R(3.36, .4, 3.54, .88), RED, w=.03)                                   # buffer beam
    for y in (.52, .76): p.shape(R(3.54, y - .04, 3.61, y + .04), '#7a7680', w=.016, form='cyl')
    cc = [(3.38, .46), (3.63, .06), (3.1, .06), (3.16, .4)]                        # cow-catcher
    p.shape(cc, '#7a3a34')
    for t in np.linspace(.15, .85, 4): p.line([(3.16 + .22 * t, .43), (3.1 + .53 * t, .08)], w=.018, smooth=False, a=.8)
    # cab
    p.shape(R(.1, .84, 1.34, 2.26), '#3f6b55')
    p.shape(R(.2, .94, 1.24, 1.3), None, w=.014, ia=.9, inkcol=GOLD)
    p.shape(R(.24, 1.36, 1.16, 2.12), '#2f5546', w=.028)
    p.shape(R(.32, 1.42, 1.08, 2.06), '#251d22', w=.026, form=None, wash=False)
    p.shape(R(.34, 1.43, 1.06, 1.58), '#7a3520', ink=False, form=None, alpha=.85)    # firebox glow
    p.glow(.7, 1.47, .36, .12, '#ffb455', power=1.4, amt=.7)
    p.blob(.72, 1.1, .17, .11, BRASS, w=.026); p.text('7', .72, 1.105, .17, col='#5a3a1a')
    p.line([(1.26, .98), (1.26, 2.1)], w=.028, col=BRASS)
    p.shape([(0, 2.2), (1.46, 2.2), (1.44, 2.32), (1.25, 2.43), (.22, 2.43), (.02, 2.32)], '#2e2a30')
    p.hl([(.15, 2.33), (1.3, 2.33)], w=.014, a=.45)
    p.shape(R(.22, .3, .52, .38), IRON, w=.02)
    for x in (.26, .48): p.line([(x, .38), (x, .84)], w=.018, smooth=False)
    # boiler
    p.shape(R(1.3, .88, 3.1, 1.86), '#b8392e', form='cyl')
    for x in (1.72, 2.3, 2.86): p.shape(R(x - .045, .88, x + .045, 1.86), BRASS, w=.018, form='cyl')
    p.line([(1.36, 1.6), (3.04, 1.6)], w=.02, col='#ece6da', smooth=False)
    for x in (1.5, 2.1, 2.62, 3.0): p.blob(x, 1.6, .02, .02, '#ece6da', ink=False, form=None)
    p.shape(R(1.92, 1.04, 2.7, 1.3), BRASS, w=.02)
    p.text('DAWN LINE', 2.31, 1.17, .13, col='#4a2e14')
    p.hl([(1.4, 1.75), (3.0, 1.75)], w=.018, a=.5)
    # smokebox, chimney, domes, lamp
    p.shape(R(3.08, .86, 3.44, 1.9), '#2e2a30', form='cyl')
    p.rivets([(3.13, y) for y in np.arange(.96, 1.85, .14)], r=.015, col='#6a646c')
    p.shape([(2.84, 1.86), (3.06, 1.86), (3.1, 2.24), (2.8, 2.24)], '#2e2a30', form='vcyl')
    p.shape([(2.72, 2.24), (3.18, 2.24), (3.13, 2.38), (2.77, 2.38)], '#b8653a', form='cyl')
    p.shape([(1.84, 1.84)] + arc(2.06, 1.86, .21, .2, math.pi * .96, math.pi * .04, 9) + [(2.28, 1.84)], BRASS, smooth=False)
    p.hl([(1.98, 1.99)], w=.03, a=.8)
    p.shape(R(1.46, 1.84, 1.56, 2.02), BRASS, w=.018, form='vcyl'); p.blob(1.51, 2.05, .055, .03, BRASS, w=.016)
    p.blob(2.62, 1.9, .13, .08, '#2e2a30')
    p.shape(R(3.2, 1.9, 3.44, 2.16), '#2e2a30', w=.024)
    p.blob(3.46, 2.03, .045, .085, '#fff3c0', w=.018, form=None)
    p.line([(3.32, 2.16), (3.32, 2.22)], w=.018)
    p.ao(.5, .3)


def d_wheel(spokes, crank):
    def f(p):
        c = p.w / 2; r = c - .04
        p.blob(c, c, r, r, '#2e2a30', n=34, wob=.006)
        p.blob(c, c, r * .84, r * .84, RED, n=30, wob=.006, w=.022)
        for i in range(spokes):
            a = i / spokes * tau + .2; ca, sa = math.cos(a), math.sin(a); h, t = r * .2, r * .8
            p.shape([(c + ca * h - sa * r * .07, c + sa * h + ca * r * .07), (c + ca * t - sa * r * .04, c + sa * t + ca * r * .04),
                     (c + ca * t + sa * r * .04, c + sa * t - ca * r * .04), (c + ca * h + sa * r * .07, c + sa * h - ca * r * .07)],
                    '#a33528', w=.013, form=None)
        if crank:
            p.shape(arc(c, c, r * .8, r * .8, math.pi * .72, math.pi * 1.28, 10) + arc(c, c, r * .42, r * .42, math.pi * 1.2, math.pi * .8, 8), '#a33528', w=.018)
        p.blob(c, c, r * .22, r * .22, BRASS, w=.018)
        if crank: p.blob(c + .2, c, r * .11, r * .11, '#8a8890', w=.016)
        p.line(arc(c, c, r * .93, r * .93, math.pi * .55, math.pi * 1.05, 10), w=.02, col='#9a96a0', a=.8)
    return f


def d_rod(p):
    p.shape(R(.06, .04, 1.24, .1), '#8a8890', w=.02, form='cyl')
    for x in (.1, 1.2): p.blob(x, .07, .055, .055, '#a6a2aa', w=.018)
    p.hl([(.16, .084), (1.14, .084)], w=.01, a=.7)


def d_conductor(p):
    p.shape([(.03, 0), (.77, 0), (.72, .2), (.58, .29), (.24, .29), (.1, .2)], '#34507e', smooth=True)
    p.shape([(.33, .29), (.5, .29), (.415, .1)], '#efe8d8', w=.018)
    p.shape([(.3, .28), (.53, .28), (.47, .2), (.415, .12), (.36, .2)], RED, w=.02)
    for x, y in ((.24, .12), (.6, .12), (.25, .03), (.59, .03)): p.blob(x, y, .022, .022, BRASS, w=.01)
    for x in (.19, .63):
        p.blob(x, .64, .085, .085, '#8e5f3c'); p.blob(x, .64, .04, .04, '#c99a74', ink=False, form=None)
    head = p.ell(.41, .45, .25, .215, n=24, wob=.02)
    p.shape(head, BEAR, smooth=True)
    p.tex(head, 'fur', col='#6e4628', a=.2, sp=.045, smooth=True, ang=1.9)
    p.blob(.44, .37, .115, .08, '#ecd2ad', w=.022)
    p.blob(.44, .405, .036, .026, INK, ink=False, wash=False, form=None); p.hl([(.432, .412)], w=.008)
    p.line([(.405, .35), (.44, .332), (.475, .35)], w=.013)
    for x in (.33, .53):
        p.blob(x, .49, .026, .03, INK, ink=False, wash=False, form=None); p.hl([(x - .008, .5)], w=.008, a=.9)
    for x in (.27, .59): p.blob(x, .41, .045, .025, '#e88a7a', ink=False, form=None, alpha=.45)
    p.shape([(.17, .6), (.66, .6), (.63, .76), (.2, .76)], '#2c3e63')
    p.shape(R(.16, .57, .67, .64), '#1f2c48', w=.022)
    p.shape([(.42, .6), (.76, .6), (.72, .55), (.44, .555)], '#17171f', w=.018)
    p.blob(.42, .665, .035, .03, BRASS, w=.01)


def d_arm(p):
    p.shape([(0, .05), (.34, .055), (.36, .15), (0, .155)], '#34507e', w=.026)
    p.shape(R(.3, .045, .37, .16), '#efe8d8', w=.018)
    p.blob(.42, .1, .065, .072, BEAR, w=.024)
    for dy in (-.03, 0, .03): p.blob(.47, .1 + dy, .012, .012, '#7a5236', ink=False, form=None)


def d_pip(p):
    """Pip the fox, sitting, facing the way the train goes"""
    p.blob(.28, .2, .2, .19, FOX)
    body = [(.2, .04), (.5, .02), (.58, .26), (.54, .48), (.38, .56), (.22, .42)]
    p.shape(body, FOX, smooth=True)
    p.tex(p.ell(.34, .28, .22, .24), 'fur', col=FOX_D, a=.2, sp=.045, smooth=True, ang=2.0)
    p.shape([(.43, .1), (.55, .27), (.53, .47), (.44, .5), (.4, .3)], CREAM, smooth=True, w=.018)
    for x in (.44, .52):
        p.shape([(x - .035, 0), (x + .035, 0), (x + .03, .26), (x - .03, .26)], FOX, w=.02)
        p.shape([(x - .038, 0), (x + .038, 0), (x + .034, .08), (x - .034, .08)], '#3a2a26', w=.018, form=None)
    p.shape([(.18, 0), (.34, 0), (.32, .07), (.19, .07)], '#3a2a26', smooth=True, w=.018)
    p.shape([(.5, .4), (.66, .43), (.68, .38), (.52, .34)], FOX, smooth=True, w=.018)           # arm holding the lantern
    p.blob(.68, .405, .035, .035, '#3a2a26', w=.014, form=None)
    p.shape([(.36, .5), (.58, .5), (.58, .44), (.37, .43)], '#3f8f6a', smooth=True, w=.02)      # scarf
    p.shape([(.39, .45), (.45, .44), (.4, .27), (.34, .3)], '#3f8f6a', smooth=True, w=.018)
    p.tex(R(.36, .3, .58, .5), 'dots', col='#f1e6cc', a=.8, sp=.06, dens=.5)
    head = [(.34, .6), (.38, .7), (.47, .75), (.56, .71), (.63, .645), (.735, .605), (.745, .578), (.66, .548), (.55, .52), (.42, .52)]
    p.shape(head, FOX, smooth=True)
    p.tex(head, 'fur', col=FOX_D, a=.2, sp=.04, smooth=True, ang=3.0)
    p.shape([(.46, .565), (.56, .535), (.66, .552), (.735, .578), (.66, .59), (.57, .6), (.49, .605)], CREAM, smooth=True, ink=False, fk=.4)
    p.line([(.63, .562), (.7, .572)], w=.008, a=.55)
    p.blob(.742, .592, .02, .017, INK, ink=False, wash=False, form=None)
    for x0, x1 in ((.37, .47), (.47, .57)):
        p.shape([(x0, .7), ((x0 + x1) / 2 + .015, .9), (x1, .71)], FOX, w=.02)
        p.shape([(x0 + .025, .72), ((x0 + x1) / 2 + .013, .86), (x1 - .02, .725)], '#3a2a26', ink=False, form=None)
    p.blob(.565, .655, .019, .023, INK, ink=False, wash=False, form=None); p.hl([(.56, .662)], w=.007, a=.95)
    p.line([(.535, .69), (.575, .695)], w=.008, a=.6)
    p.blob(.5, .585, .035, .02, '#f08a7a', ink=False, form=None, alpha=.4)
    p.ao(.12, .25)


def d_pip_tail(p):
    t = [(.6, .1), (.45, .04), (.22, .08), (.05, .22), (.04, .33), (.18, .31), (.38, .23), (.58, .19)]
    p.shape(t, FOX, smooth=True)
    p.tex(t, 'fur', col=FOX_D, a=.2, sp=.045, smooth=True, ang=3.0)
    p.shape([(.04, .21), (.04, .33), (.16, .31), (.14, .19)], CREAM, smooth=True, w=.018)


def d_lantern(p):
    c = p.w / 2
    p.line(arc(c, .31, .035, .03, 0, math.pi, 8), w=.013)
    p.shape([(c - .08, .24), (c + .08, .24), (c + .045, .3), (c - .045, .3)], DARK, w=.016)
    p.shape(R(c - .065, .07, c + .065, .24), '#fbf0c8', w=.016, form='vcyl', fk=.5)
    for x in (c - .065, c, c + .065): p.line([(x, .07), (x, .24)], w=.011, smooth=False)
    p.blob(c, .12, .022, .035, '#ffc65a', ink=False, form=None)
    p.shape(R(c - .085, .025, c + .085, .07), DARK, w=.016)
    p.hl([(c - .04, .21), (c - .04, .1)], w=.009, a=.7)


def d_wagon(p):
    p.shape(R(.14, .18, 2.26, .36), IRON)
    for x in (.45, 1.95):
        p.shape([(x - .3, .34), (x + .3, .34), (x + .2, .27), (x - .2, .27)], '#5a5560', w=.016, smooth=True)
        for k in range(3): p.line([(x - .26 + k * .03, .32 - k * .018), (x + .26 - k * .03, .32 - k * .018)], w=.009, a=.6)
    body = R(.1, .34, 2.3, 1.0)
    p.shape(body, WOOD)
    p.tex(body, 'hplanks', sp=.2, a=.55, w=.012)
    p.tex(body, 'wood', col=WOOD_D, a=.3, sp=.07, w=.009)
    for x in (.1, 2.2, 1.15): p.shape(R(x, .34, x + .1, 1.0), IRON, w=.018)
    p.rivets([(x + .05, y) for x in (.1, 1.15, 2.2) for y in (.44, .67, .9)], r=.015)
    p.shape(R(0, .22, .12, .32), DARK, w=.018); p.shape(R(2.28, .22, 2.4, .32), DARK, w=.018)
    p.hl([(.2, .95), (2.2, .95)], w=.012, a=.4)
    p.ao(.45, .3)


def d_cargo(kind):
    def f(p):
        if kind == 'crates':
            for x0, x1, y1 in ((.12, .74, .86), (.78, 1.38, .74), (1.42, 1.98, .92)):
                b = R(x0, .3, x1, y1); p.shape(b, '#d0a265')
                p.tex(b, 'hplanks', sp=.14, a=.5, w=.011); p.tex(b, 'wood', col='#9a6a3a', a=.28, sp=.05, w=.008)
                for xx in (x0, x1 - .06): p.shape(R(xx, .3, xx + .06, y1), '#b88a50', w=.013)
            p.text('No.7', 1.08, .52, .12, col='#6a3a1a')
            p.shape([(.3, .86), (.6, .86), (.62, 1.0), (.28, 1.0)], '#c9b48a', smooth=True)
            p.line([(.45, .98), (.45, .92)], w=.014)
        elif kind == 'sunflowers':
            bk = [(.1, .3), (2.0, .3), (1.95, .62), (.15, .62)]
            for i, (x, y) in enumerate([(.3, .74), (.62, .9), (.95, .72), (1.25, .92), (1.55, .74), (1.82, .88)]):
                p.line([(x, .5), (x + .02, y)], w=.03, col='#4e7a3a')
                p.blob(x, y, .16, .16, '#f2bd3c', n=18, spike=.14, w=.02, fk=.6)
                p.blob(x, y, .075, .075, '#6a3f20', w=.014)
                p.tex(p.ell(x, y, .07, .07), 'dots', col='#2e1a0c', a=.7, sp=.03, smooth=True)
            p.shape(bk, '#c79a55'); p.tex(bk, 'thatch', col='#7a5028', a=.5, sp=.07, w=.01)
        elif kind == 'logs':
            for y, xs in ((.42, np.arange(.3, 1.9, .29)), (.66, np.arange(.45, 1.8, .29)), (.89, np.arange(.6, 1.6, .29))):
                for x in xs:
                    p.blob(x, y, .14, .13, '#c58f5a', w=.022)
                    for rr in (.09, .05): p.blob(x, y, rr, rr * .92, None, w=.009, ia=.55)
        elif kind == 'fish':
            for x in (.42, 1.05, 1.68):
                for dx in (-.12, .1):
                    p.shape([(x + dx, .7), (x + dx - .09, .97), (x + dx + .09, .97)], '#f08a5d', w=.018)
                bk = [(x - .28, .8), (x + .28, .8), (x + .22, .3), (x - .22, .3)]
                p.shape(bk, '#c8a06a'); p.tex(bk, 'thatch', col='#7a5028', a=.5, sp=.06, w=.01)
        elif kind == 'lanterns':
            p.line([(.1, .96), (1.05, .82), (2.0, .96)], w=.018)
            for x, col in ((.38, '#e0574a'), (.78, '#f2a33c'), (1.25, '#f2cf4a'), (1.66, '#e0574a')):
                y = .84 + abs(x - 1.05) * .12
                p.blob(x, y - .2, .13, .16, col, w=.02); p.line([(x, y), (x, y - .04)], w=.016)
                p.line([(x - .1, y - .2), (x + .1, y - .2)], w=.009, a=.5); p.hl([(x - .05, y - .14)], w=.02, a=.7)
            bx = R(.4, .3, 1.7, .52); p.shape(bx, WOOD_D); p.tex(bx, 'hplanks', sp=.1, a=.5, w=.01)
    return f


# =========================================================================================
# SKY
# =========================================================================================
def d_puff(p):
    puffy(p, [(.3, .35, .22, .2), (.55, .45, .28, .25), (.75, .33, .2, .18), (.5, .28, .22, .2)], '#f4f2ee', w=.025, ia=.35, fk=.55)


def d_cloud(p):
    w, h = p.w, p.h
    b = [(.2, .42, .2), (.38, .6, .26), (.58, .64, .3), (.78, .48, .2), (.5, .4, .34), (.68, .38, .22)]
    puffy(p, [(w * x, h * y, w * r * .55, h * r * 1.1) for x, y, r in b], '#fbfaf7', w=.05, ia=.4, fk=.8)
    ph = p.r.random() * 6
    p.shadow([(0, 0), (w, 0)] + [(w * (1 - t), h * (.34 + .07 * math.sin(t * 8 + ph))) for t in np.linspace(0, 1, 10)], .3, smooth=True, soft=.8)


def d_bird(up):
    def f(p):
        if up:
            p.line([(.04, .12), (.16, .28), (.3, .15)], w=.032); p.line([(.3, .15), (.44, .3), (.56, .12)], w=.032)
        else:
            p.line([(.04, .26), (.16, .12), (.3, .16)], w=.032); p.line([(.3, .16), (.44, .1), (.56, .26)], w=.032)
        p.blob(.3, .16, .035, .025, INK, ink=False, form=None)
    return f


def d_sun(p):
    c = p.w / 2
    p.glow(c, c, 1.15, 1.15, '#ffe9a8', power=2.2, amt=.55)
    for k in range(12):
        a = k / 12 * tau + .1; L = .95 if k % 2 else .82
        p.shape([(c + math.cos(a - .09) * .66, c + math.sin(a - .09) * .66), (c + math.cos(a) * L, c + math.sin(a) * L),
                 (c + math.cos(a + .09) * .66, c + math.sin(a + .09) * .66)], '#f6c453', w=.02, ia=.5, form=None)
    p.blob(c, c, .62, .62, '#f6c453', n=24, wob=.025, w=.04, fk=.5)
    p.light(p.ell(c - .15, c + .15, .3, .26), .5, smooth=True, soft=8)


def d_moon(p):
    c = p.w / 2
    p.glow(c, c, .95, .95, '#e9eefc', power=2.4, amt=.35)
    p.blob(c, c, .6, .6, '#f3ecd0', n=24, wob=.02, w=.04, fk=.6)
    for x, y, r in ((-.18, .12, .12), (.2, -.1, .09), (.05, .3, .06), (-.1, -.25, .07), (.28, .18, .05)):
        p.blob(c + x, c + y, r, r, '#ddd3b0', w=.015, ia=.45, fk=.8)


def d_stars(p):
    for _ in range(80):
        x, y = p.r.uniform(.2, p.w - .2), p.r.uniform(.2, p.h - .2); r = p.r.uniform(.02, .06)
        p.glow(x, y, r * 2.4, r * 2.4, '#fff6d0', power=1.5)
        if p.r.random() < .25:
            for dx, dy in ((r * 3.2, 0), (0, r * 3.2)): p.line([(x - dx, y - dy), (x + dx, y + dy)], w=.018, col='#fff6d0')


# =========================================================================================
# VILLAGE
# =========================================================================================
def jamb_cut(x0, x1, grow=0.0):
    """The outer side of a tunnel mouth: the pillar the train passes before it goes in (or after it comes out), the
    first two arch stones above it and the strip of stone face beyond them, up to the top. That side of the portal is
    the far side, so it stands BEHIND the track (pieces tunnel_jamb_l/_r) while the rest of the hill stays in front:
    the train drives in between them.
    The cut runs up the pillar's inner edge, round the arch, out along the joint between stones 2 and 3 (just below its
    ink line, which stays on the front piece) and then straight up through the plain stone face. So the whole outer
    edge moves as one block with parallax and no cut edge ever shows against the sky.
    grow > 0 pushes the back piece that far under the front piece (none at the arch's inner edge, where it would
    poke into the opening), so parallax never opens a gap. The chimney (2.5 high) stays under the cut outside the mouth."""
    cx = (x0 + x1) / 2; rw = (x1 - x0) / 2; o = -1 if cx < 6 else 1; r0 = rw - .04; ro = rw + .42
    phi = 2 * math.pi / 11; d = .035 - grow; ns, nc = math.sin(phi), math.cos(phi)
    a1 = phi - (math.asin(min(.9, d / r0)) if d > 0 else 0)
    uv = [(r0, -1.0), (r0, 2.0)] + [(r0 * math.cos(a), 2 + r0 * math.sin(a)) for a in np.linspace(0, a1, 8)]
    t = rw + .12; uv.append((t * nc + d * ns, 2 + t * ns - d * nc))                       # on the joint, inside the ring
    uw = ro * nc + .035 * ns - grow                                                        # the straight cut up the face
    t = (uw - d * ns) / nc; uv += [(uw, 2 + t * ns - d * nc), (uw, 6.0), (6.0, 6.0), (6.0, -1.0)]
    return [(cx + o * u, y) for u, y in uv]


def d_hill_front(p):
    d_hill_tunnel(p)
    for x0, x1 in PORTALS:
        cut = jamb_cut(x0, x1); p.cut(cut)
        x, y = cut[-4]                       # the straight cut up the face is inked: a joint between two facing blocks
        p.line([(x, y + .02), (x + (.004 if x < 6 else -.004), 3.585)], w=.026, smooth=False)


_HILL = {}
JAMB = ((0.0, 1.5), (10.5, 12.0))           # the slices of the hill pad the two jamb pieces hold (x * ppu stays whole)


def d_jamb(k):
    """the hill painted once more with the hill's own seed, so the jamb is the very same paint as the front piece"""
    def fn(p):
        if p.var not in _HILL:                                       # one canvas at a time (it is ~90 MB)
            _HILL.clear(); q = Pad(12, 5.2, p.ppu, zlib.crc32(b'hill_tunnel'), p.var, warp=0.0); d_hill_tunnel(q); _HILL[p.var] = q
        q = _HILL[p.var]; c0 = int(round(JAMB[k][0] * q.S)); r0 = q.H - p.H
        m = q.cutmask(jamb_cut(*PORTALS[k], grow=.3))
        p.c[:] = q.c[r0:, c0:c0 + p.W] * m[r0:, c0:c0 + p.W, None]
    return fn


def d_hill_tunnel(p):
    pts = [(0, 0), (.15, 1.6), (1.1, 3.2), (2.8, 4.2), (6, 4.7), (9.2, 4.2), (10.9, 3.2), (11.85, 1.6), (12, 0)]
    p.shape(pts, '#86b468', smooth=True, w=.06, fk=.8)
    p.tex(pts, 'grass', col='#4f7d48', a=.42, sp=.17, smooth=True, w=.016, dens=.55)
    p.tex(pts, 'grass', col='#c6e09a', a=.45, sp=.2, smooth=True, w=.014, dens=.25)
    p.tex(pts, 'dots', a=.95, sp=.32, smooth=True, dens=.1, cols=['#ffffff', '#f6d55c', '#f28fa8'])
    for x, y, rx, ry in ((3.3, 4.25, .85, .55), (8.7, 4.3, .95, .58), (5.4, 4.75, .5, .32)): p.foliage(x, y, rx, ry, LEAF, n=6, sp=.12)
    for x0, x1 in PORTALS:
        cx = (x0 + x1) / 2; rw = (x1 - x0) / 2; top = 2.0 + rw + .6
        face = [(x0 - .5, 0), (x1 + .5, 0), (x1 + .5, top - .25), (cx, top + .1), (x0 - .5, top - .25)]
        p.shape(face, STONE, w=.045, fk=.6)
        p.tex(face, 'stone', col='#7d7568', a=.45, sp=.3, dens=.55)
        for side in (x0 - .42, x1):
            for k, y in enumerate(np.arange(0, 2.0, .4)):
                p.shape(R(side, y, side + .42, y + .4), '#cfc6b4' if k % 2 else '#bdb3a0', w=.026, fk=.7)
        nv = 11
        for i in range(nv):
            a0, a1 = math.pi - i / nv * math.pi, math.pi - (i + 1) / nv * math.pi
            ro = rw + (.55 if i == nv // 2 else .42)
            p.shape([(cx + math.cos(a0) * rw, 2 + math.sin(a0) * rw), (cx + math.cos(a0) * ro, 2 + math.sin(a0) * ro),
                     (cx + math.cos(a1) * ro, 2 + math.sin(a1) * ro), (cx + math.cos(a1) * rw, 2 + math.sin(a1) * rw)],
                    '#d2c9b7' if i % 2 else '#bdb3a0', w=.026, fk=.7)
        p.shadow([(x0, 0)] + arc(cx, 2, rw + .25, rw + .25, math.pi, 0, 16) + [(x1, 0)], .25, smooth=False, soft=3)
        p.erase([(x0, 0)] + arc(cx, 2, rw, rw, math.pi, 0, 20) + [(x1, 0)])
        for k in range(4):                                                      # ivy hanging over the arch
            x = cx - rw * .8 + k * rw * .55 + p.r.uniform(-.15, .15); L = p.r.uniform(.5, 1.1); yt = 2 + math.sqrt(max(0, rw * rw - (x - cx) ** 2)) + .45
            p.line([(x, yt), (x + .05, yt - L * .5), (x - .02, yt - L)], w=.015, col='#3f6a38')
            for t in np.linspace(0, 1, 6): p.blob(x + p.r.uniform(-.06, .06), yt - L * t, .055, .04, LEAF[p.r.randrange(3)], w=.009, fk=.6)
    p.ao(.6, .3)


def d_tunnel_dark(p):
    """what you see through each arch: the tunnel barrel receding into the hill. Daylight falls on the stones at the
    mouth; every ring further in is smaller, shifted toward the hill's middle and darker, until it is black.
    Each arch-shaped panel is a little bigger than its opening and a little smaller than the stone face in front of it,
    so as the camera moves the edge never shows, through the opening or around the hill."""
    tones = ('#5a5058', '#433a43', '#2f2830', '#201a22', '#141017', '#0d0a10')
    for x0, x1 in PORTALS:
        cx = (x0 + x1) / 2; rw = (x1 - x0) / 2; inward = 1 if cx < p.w / 2 else -1
        m = .45                                    # reaches .45 past the opening on every side: always behind the stone face, never past it
        p.shape([(cx - rw - m, 0)] + arc(cx, 2, rw + m, rw + m, math.pi, 0, 28) + [(cx + rw + m, 0)], tones[0], ink=False, alpha=1, form=None, exact=True)
        for k, col in enumerate(tones[1:], 1):
            c = cx + inward * k * .26; r = (rw + .15) * (1 - (k - 1) * .13); yc = 2 - k * .1
            ring = [(c - r, 0)] + arc(c, yc, r, r * (1 - k * .03), math.pi, 0, 24) + [(c + r, 0)]
            p.shape(ring, col, smooth=False, ink=False, alpha=1, form=None, wash=k < 3)
            if k < 4:                                                         # the joint between stone rings, catching a little light
                p.line(arc(c, yc, r, r * (1 - k * .03), math.pi * .97, math.pi * .03, 20), w=.03, col='#6b6068', a=.5 - k * .1)


def d_house_a(p):
    wall = R(.3, 0, 2.7, 2.1)
    p.shape(wall, '#efe2c4')
    p.tex(wall, 'brick', col='#b08f6c', a=.4, sp=.3, dens=.45, w=.011)
    base = R(.3, 0, 2.7, .28); p.shape(base, STONE, w=.026); p.tex(base, 'stone', col='#7d7568', a=.5, sp=.2)
    p.shadow(R(2.25, 0, 2.7, 2.1), .35, soft=1)
    ch = R(2.0, 2.4, 2.32, 3.22); p.shape(ch, '#9a5a44', form='vcyl'); p.tex(ch, 'brick', col='#5e3022', a=.5, sp=.16, dens=.8, w=.009)
    p.shape(R(1.95, 3.18, 2.37, 3.3), '#7a4636', w=.024)
    roof = [(.06, 2.0), (2.94, 2.0), (2.55, 3.2), (.45, 3.2)]
    p.shape(roof, '#c8644a'); p.tex(roof, 'tiles', col='#7a3328', a=.5, sp=.2, w=.011)
    p.shape(R(.4, 3.16, 2.6, 3.26), '#a24d38', w=.022)
    p.shadow(R(.3, 1.7, 2.7, 2.0), .5, soft=2)
    p.shape(R(1.12, 0, 1.88, .09), STONE, w=.02)
    door = [(1.22, 0), (1.22, .85)] + arc(1.5, .85, .28, .28, math.pi, 0, 10) + [(1.78, 0)]
    p.shape(door, '#4f6f9a'); p.tex(door, 'planks', sp=.12, a=.45, w=.01, dens=.3)
    p.shape(R(1.38, .66, 1.62, .84), GLASS, w=.014); p.blob(1.7, .5, .024, .024, BRASS, w=.009)
    for wx, wy in WINDOWS['house_a']: window(p, 1.5 + wx, wy, shutters='#5e8a6a')
    p.line([(.4, 0), (.46, .5), (.38, 1.0), (.5, 1.5), (.42, 1.95)], w=.02, col='#4e6a32')
    for k in range(15):
        t = k / 14; x = .43 + .07 * math.sin(t * 7)
        p.blob(x + p.r.uniform(-.08, .08), t * 1.95, .055, .038, LEAF[p.r.randrange(3)], w=.009, fk=.5)
        if k % 3 == 1: p.blob(x + .05, t * 1.95 + .03, .035, .035, '#e07a8f', w=.009, form=None)
    p.ao(.4, .3)


def d_house_b(p):
    wall = R(.25, 0, 2.35, 2.0)
    p.shape(wall, '#bccbd6'); p.tex(wall, 'hplanks', sp=.16, a=.35, w=.01, dens=0)
    p.shadow(R(1.95, 0, 2.35, 2.0), .35, soft=1)
    gable = [(.25, 1.98), (2.35, 1.98), (1.3, 2.92)]
    p.shape(gable, '#c9d6de'); p.tex(gable, 'hplanks', sp=.16, a=.3, w=.01, dens=0)
    for band, col in (([(0, 1.84), (1.3, 3.02), (1.3, 3.22), (-.12, 1.98)], '#7a4a36'), ([(2.6, 1.84), (1.3, 3.02), (1.3, 3.22), (2.72, 1.98)], '#6a3e2c')):
        p.shape(band, col, w=.028); p.tex(band, 'tiles', col='#3e241a', a=.45, sp=.12, w=.009)
    p.shadow([(.25, 1.98), (2.35, 1.98), (2.1, 1.7), (.5, 1.7)], .3, soft=2)
    p.blob(1.3, 2.38, .21, .21, CREAM, w=.026, fk=.5); p.blob(1.3, 2.38, .15, .15, GLASS, w=.018, fk=.6)
    p.line([(1.3, 2.23), (1.3, 2.53)], w=.016, smooth=False); p.line([(1.15, 2.38), (1.45, 2.38)], w=.016, smooth=False)
    p.shape(R(1.42, 0, 2.08, .08), STONE, w=.02)
    door = R(1.5, 0, 2.0, 1.08); p.shape(door, '#b5473a'); p.tex(door, 'planks', sp=.1, a=.45, w=.01, dens=.3)
    p.blob(1.92, .55, .024, .024, BRASS, w=.009)
    p.shape([(1.38, 1.12), (2.12, 1.12), (2.04, 1.3), (1.46, 1.3)], '#6a3e2c', w=.022)
    for x in (1.45, 2.05): p.line([(x, 1.12), (x + (.08 if x < 2 else -.08), 1.0)], w=.014)
    window(p, 1.3 - .55, 1.3, shutters='#c4483a', curtain='#f3d27a')
    p.shape([(2.1, 0), (2.3, 0), (2.33, .22), (2.07, .22)], '#c0704a', w=.018); p.foliage(2.2, .38, .16, .16, LEAF, n=5, w=.022, sp=.05)
    cat = [(1.16, 3.14), (1.42, 3.14), (1.4, 3.32), (1.36, 3.4), (1.38, 3.5), (1.33, 3.44), (1.27, 3.46), (1.24, 3.38), (1.18, 3.3)]
    p.shape(cat, '#3a3236', smooth=True, w=.016)
    p.line([(1.16, 3.16), (1.06, 3.2), (1.02, 3.32)], w=.025, col='#3a3236')
    p.blob(1.31, 3.37, .012, .009, '#f6d55c', ink=False, form=None, wash=False)
    p.ao(.4, .3)


def d_house_c(p):
    wall = R(.25, 0, 3.15, 3.05)
    p.shape(wall, '#e7c27a'); p.tex(wall, 'dots', col='#b98d48', a=.35, sp=.12, dens=.35)
    for x, y in ((.45, 2.15), (2.55, 1.85)): p.tex(R(x, y, x + .4, y + .3), 'brick', col='#9a6a3a', a=.6, sp=.14, dens=1.6, w=.008)
    p.shadow(R(2.7, 0, 3.15, 3.05), .35, soft=1)
    roof = [(.05, 2.95), (3.35, 2.95), (2.9, 3.95), (.5, 3.95)]
    p.shape(roof, '#5a5560'); p.tex(roof, 'tiles', col='#2e2a34', a=.5, sp=.18, w=.011)
    p.shape(R(1.38, 3.25, 2.02, 3.86), '#e7c27a', w=.024); p.shape([(1.28, 3.82), (2.12, 3.82), (1.7, 4.15)], '#4a4650', w=.024)
    p.shape(R(1.52, 3.36, 1.88, 3.7), GLASS, w=.016)
    p.shadow(R(.25, 2.72, 3.15, 2.98), .45, soft=2)
    p.shape(R(.35, 0, 2.05, 1.5), '#6a3a2a', w=.028)
    p.shape(R(.45, .1, 1.95, 1.4), GLASS, fk=.6, w=.018)
    for y in (.5, .95): p.shape(R(.48, y - .03, 1.92, y), WOOD_D, w=.012)
    for x in np.arange(.62, 1.88, .26):
        p.blob(x, .6, .11, .075, '#c98a45', w=.014, fk=.8); p.line([(x - .05, .64), (x - .02, .57)], w=.009, a=.6); p.line([(x + .02, .64), (x + .05, .57)], w=.009, a=.6)
    for x in (.75, 1.2, 1.65): p.shape([(x - .14, .95), (x + .14, .95), (x + .1, 1.15), (x - .1, 1.15)], p.r.choice(['#f3d9e0', '#f6e2b8', '#e8c49a']), w=.014, fk=.7)
    p.hl([(.6, .25), (.9, 1.25)], w=.03, a=.35)
    for k in range(8):
        x0 = .18 + k * 2.04 / 8; x1 = x0 + 2.04 / 8
        p.shape([(x0 + .1 * (1 - k / 8), 1.5), (x1 + .1 * (1 - (k + 1) / 8), 1.5), (x1 - .02, 1.82), (x0 - .02, 1.82)], '#c4483a' if k % 2 == 0 else '#f3ecde', w=.012, ink=k == 0, fk=.6)
        p.blob((x0 + x1) / 2 + .05, 1.5, 2.04 / 16, .07, '#c4483a' if k % 2 == 0 else '#f3ecde', w=.012, fk=.4)
    p.shape([(.28, 1.5), (2.28, 1.5), (2.2, 1.82), (.16, 1.82)], None, w=.022)
    p.shape(R(.55, 1.9, 1.85, 2.18), '#3f6b55', w=.026); p.text('BAKERY', 1.2, 2.04, .2, col='#f3e3b8')
    door = R(2.25, 0, 2.85, 1.3); p.shape(door, '#3f6b55'); p.tex(door, 'planks', sp=.1, a=.45, w=.01, dens=.3)
    p.shape(R(2.35, .78, 2.75, 1.18), GLASS, w=.014); p.blob(2.78, .6, .024, .024, BRASS, w=.009)
    p.shape(R(2.15, 0, 2.95, .08), STONE, w=.02)
    for wx, wy, *_ in WINDOWS['house_c'][1:]: window(p, 1.7 + wx, wy, ww=.4, hh=.46, shutters='#3f6b55', curtain='#f3ecde')
    p.ao(.4, .3)


def d_station(p):
    wall = R(.4, .36, 5.6, 2.32)
    p.shape(wall, '#e2cda6'); p.tex(wall, 'brick', col='#a8865c', a=.4, sp=.28, dens=.5, w=.011)
    p.shape(R(.4, .36, 5.6, .62), '#b59a74', w=.02, fk=.6)
    p.shape(R(.95, .95, 1.85, 1.75), CREAM, w=.028); p.shape(R(1.05, 1.05, 1.75, 1.65), GLASS, fk=.6, w=.018)
    p.line([(1.4, 1.05), (1.4, 1.65)], w=.014, smooth=False)
    p.shape(R(.9, 1.78, 1.9, 1.98), '#3f6b55', w=.02); p.text('TICKETS', 1.4, 1.88, .12, col='#f3e3b8')
    p.shape(R(2.35, 1.0, 2.95, 1.85), '#f6e6c4', w=.02); p.blob(2.65, 1.48, .15, .15, '#f2bd3c', w=.014)
    p.shape([(2.4, 1.05), (2.9, 1.05), (2.9, 1.25), (2.4, 1.32)], '#86b468', ink=False, form=None); p.text('VISIT', 2.65, 1.74, .1)
    p.shape(R(3.1, 1.1, 3.6, 1.7), '#c9d8e8', w=.02); p.text('7:05', 3.35, 1.42, .13)
    door = R(4.0, .36, 4.6, 1.75); p.shape(door, '#3f6b55'); p.tex(door, 'planks', sp=.12, a=.45, w=.01, dens=.3)
    p.shape(R(4.1, 1.25, 4.5, 1.65), GLASS, w=.014); p.blob(4.52, 1.0, .024, .024, BRASS, w=.009)
    plat = R(0, 0, 6.0, .38); p.shape(plat, '#b9b2a6'); p.tex(plat, 'stone', col='#7d7568', a=.5, sp=.26)
    p.shape(R(0, .3, 6.0, .38), '#ebe3cf', w=.018)
    p.shadow(R(.4, 1.9, 5.6, 2.3), .5, soft=3)
    for x in (.55, 5.32):
        p.shape(R(x, .38, x + .13, 2.32), '#3f6b55', form='vcyl', w=.026)
        for sg in (-1, 1):
            b = x + .065 + sg * .065
            p.shape([(b, 2.0), (b + sg * .34, 2.3), (b, 2.3)], '#3f6b55', w=.016, fk=.5)
    canopy = [(.1, 2.3), (5.9, 2.3), (5.6, 2.92), (.4, 2.92)]
    p.shape(canopy, '#a94c3a'); p.tex(canopy, 'tiles', col='#6a2a20', a=.45, sp=.2, w=.011)
    for x in np.arange(.25, 5.8, .3): p.blob(x, 2.27, .13, .08, '#f2ead8', w=.016, fk=.5)
    p.shape(R(2.25, 2.48, 3.75, 2.86), '#f3e6c6', w=.028); p.text('DAWN', 3.0, 2.67, .28)
    p.line([(4.75, 2.3), (4.75, 2.16)], w=.018); p.blob(4.75, 2.0, .17, .17, '#fbf6ea', w=.026, fk=.5)
    for k in range(12):
        a = k / 12 * tau; p.line([(4.75 + math.cos(a) * .13, 2.0 + math.sin(a) * .13), (4.75 + math.cos(a) * .15, 2.0 + math.sin(a) * .15)], w=.01, smooth=False)
    p.line([(4.75, 2.0), (4.75, 2.11)], w=.016, smooth=False); p.line([(4.75, 2.0), (4.83, 1.97)], w=.016, smooth=False)
    p.line([(3.3, 2.3), (3.3, 2.12)], w=.014)
    p.shape([(3.22, 2.12), (3.38, 2.12), (3.4, 1.88), (3.2, 1.88)], '#f6e7b0', w=.018, fk=.4); p.shape([(3.17, 2.12), (3.43, 2.12), (3.3, 2.2)], DARK, w=.014)
    p.shape(R(1.45, .95, 2.85, 1.2), WOOD, w=.022); p.tex(R(1.45, .95, 2.85, 1.2), 'hplanks', sp=.08, a=.4, w=.008, dens=0)
    p.shape(R(1.5, .38, 1.58, .78), IRON, w=.014); p.shape(R(2.72, .38, 2.8, .78), IRON, w=.014)
    p.line([(1.42, .86), (1.38, 1.0), (1.5, 1.05)], w=.022, col=IRON); p.line([(2.88, .86), (2.92, 1.0), (2.8, 1.05)], w=.022, col=IRON)
    p.shape(R(1.4, .74, 2.9, .84), WOOD_L, w=.022)
    case = R(3.3, .38, 3.9, .82); p.shape(case, '#8e5a3e'); p.tex(case, 'wood', col='#5a3420', a=.25, sp=.05, w=.008)
    for x in (3.45, 3.75): p.line([(x, .38), (x, .82)], w=.022, col='#5a3420', smooth=False)
    p.line([(3.52, .82), (3.55, .9), (3.65, .9), (3.68, .82)], w=.018)
    p.blob(3.62, .97, .18, .13, '#c4483a', w=.018); p.line([(3.46, .97), (3.78, .97)], w=.01, a=.5)
    for x in (5.0, 5.3):
        p.shape([(x - .12, .38), (x + .12, .38), (x + .1, .72), (x + .05, .8), (x - .05, .8), (x - .1, .72)], '#a9a8b0', form='vcyl', w=.018)
        p.shape(R(x - .07, .8, x + .07, .85), '#8a8890', w=.012)
    p.shape([(.15, .38), (.4, .38), (.42, .6), (.13, .6)], '#c0704a', w=.018); p.foliage(.27, .82, .22, .24, LEAF, n=5, w=.022, sp=.06)
    p.ao(.5, .3)


def ic_sun(p, x, y, s):
    for k in range(8):
        a = k * math.pi / 4; p.line([(x + math.cos(a) * s * .72, y + math.sin(a) * s * .72), (x + math.cos(a) * s, y + math.sin(a) * s)], w=.02, col='#d98a2a')
    p.blob(x, y, s * .55, s * .55, '#f2bd3c', w=.018, fk=.5)


def ic_sprout(p, x, y, s):
    p.shape([(x - s * .45, y - s), (x + s * .45, y - s), (x + s * .55, y - s * .4), (x - s * .55, y - s * .4)], '#c0704a', w=.016)
    p.line([(x, y - s * .4), (x, y + s * .3)], w=.018, col='#4e7a3a')
    for sg in (-1, 1): p.shape([(x, y + s * .1), (x + sg * s * .55, y + s * .45), (x + sg * s * .7, y + s * .1)], LEAF[1], smooth=True, w=.014, fk=.6)


def ic_tools(p, x, y, s):
    a = .8; ca, sa = math.cos(a), math.sin(a)
    body = [(x - ca * s - sa * .05, y - sa * s + ca * .05), (x + ca * s * .6 - sa * .05, y + sa * s * .6 + ca * .05),
            (x + ca * s * .6 + sa * .05, y + sa * s * .6 - ca * .05), (x - ca * s + sa * .05, y - sa * s - ca * .05)]
    p.shape(body, '#f2bd3c', w=.014, fk=.5)
    p.shape([body[1], (x + ca * s, y + sa * s), body[2]], '#ecd2ad', w=.014, form=None)
    p.shape([body[0], body[3], (x - ca * s * 1.2 + sa * .05, y - sa * s * 1.2 - ca * .05), (x - ca * s * 1.2 - sa * .05, y - sa * s * 1.2 + ca * .05)], '#f28fa8', w=.014, form=None)


def ic_compass(p, x, y, s):
    p.blob(x, y, s, s, CREAM, w=.02, fk=.4); p.blob(x, y, s * .8, s * .8, None, w=.01, ia=.6)
    p.shape([(x - s * .12, y), (x, y + s * .7), (x + s * .12, y)], '#c4483a', w=.01, form=None)
    p.shape([(x - s * .12, y), (x, y - s * .7), (x + s * .12, y)], '#8a8890', w=.01, form=None)


def ic_letter(p, x, y, s):
    env = R(x - s, y - s * .62, x + s, y + s * .62); p.shape(env, CREAM, w=.018, fk=.5)
    p.line([(x - s, y + s * .62), (x, y - s * .05), (x + s, y + s * .62)], w=.014, smooth=False)
    p.blob(x, y - s * .05, s * .2, s * .18, '#c4483a', w=.01, form=None)


ICONS = {'sun': ic_sun, 'sprout': ic_sprout, 'tools': ic_tools, 'compass': ic_compass, 'letter': ic_letter}


def d_sign(title, lines, icon, small=False):
    def f(p):
        bx0, bx1 = .05, p.w - .05; by0, by1 = 2.55, p.h - .08
        for x in ([p.w / 2 - .07] if small else [bx0 + .35, bx1 - .5]):
            post = R(x, 0, x + .14, by0 + .2); p.shape(post, WOOD_D, w=.026, form='vcyl'); p.tex(post, 'bark', col='#5a3a22', a=.5, sp=.08, w=.008)
        board = R(bx0, by0, bx1, by1)
        p.shape(board, '#ead4a4', w=.05, fk=.7)
        p.tex(board, 'hplanks', sp=.44, a=.3, w=.011, dens=0)
        p.tex(board, 'wood', col='#b08a58', a=.2, sp=.08, w=.007)
        p.shape(R(bx0 + .1, by0 + .1, bx1 - .1, by1 - .1), None, w=.016, ia=.4)
        p.rivets([(bx0 + .16, by1 - .16), (bx1 - .16, by1 - .16), (bx0 + .16, by0 + .16), (bx1 - .16, by0 + .16)], r=.03, col='#9a96a0')
        th = .36 if not small else .28
        p.bubble(title, p.w / 2, by1 - .34, th * 1.05, maxw=bx1 - bx0 - .45, per='letter' if len(title) < 12 else 'word')   # the heading: doodled double-line letters
        for i, t in enumerate(lines): p.text(t, p.w / 2, by1 - .36 - th * 1.08 - i * .31 * (1 if not small else .85), .25 if not small else .2)
        ICONS[icon](p, bx1 - .42, by0 + .36, .2 if not small else .16)
        for k in range(8):                                                     # a vine over the top-left corner
            t = k / 7; x = bx0 + .05 + t * .9; y = by1 - .02 - t * t * .25          # stays inside the pad (was clipped at the top)
            p.blob(x, y, .07, .05, LEAF[k % 3], w=.009, fk=.6)
            if k in (2, 5): p.blob(x + .03, y + .04, .04, .04, '#f28fa8', w=.009, form=None)
        p.ao(.3, .3)
    return f


def d_lamppost(p):
    c = p.w / 2
    p.shape([(c - .16, 0), (c + .16, 0), (c + .1, .18), (c - .1, .18)], '#2e2a30', w=.022)
    p.shape(R(c - .05, .18, c + .05, 2.3), '#2e2a30', w=.022, form='vcyl')
    for y in (.6, 1.6): p.shape(R(c - .07, y, c + .07, y + .06), '#2e2a30', w=.014)
    for sg in (-1, 1): p.line([(c + sg * .05, 2.1), (c + sg * .18, 2.2), (c + sg * .12, 2.3)], w=.018)
    p.shape([(c - .14, 2.32), (c + .14, 2.32), (c + .18, 2.62), (c - .18, 2.62)], '#f6e7b0', w=.022, form='vcyl', fk=.4)
    p.line([(c, 2.32), (c, 2.62)], w=.012, smooth=False)
    p.shape([(c - .22, 2.62), (c + .22, 2.62), (c, 2.8)], '#2e2a30', w=.022)
    p.blob(c, 2.84, .035, .035, '#2e2a30', w=.01)


def d_tree_round(cols, fruit=None):
    def f(p):
        c = p.w / 2; H = p.h
        trunk = [(c - .22, 0), (c - .1, .1), (c - .09, 1.5), (c + .09, 1.5), (c + .1, .1), (c + .24, 0)]
        p.shape(trunk, '#8a5a3a', form='vcyl'); p.tex(trunk, 'bark', col='#4e3020', a=.55, sp=.06, w=.009)
        p.line([(c, 1.2), (c - .45, 1.75)], w=.05, col='#6a4228'); p.line([(c, 1.35), (c + .4, 1.85)], w=.05, col='#6a4228')
        p.foliage(c, H * .63, p.w * .46, H * .33, cols, n=8, sp=.1)
        if fruit:
            for _ in range(10):
                a = p.r.uniform(0, tau); rr = p.r.uniform(.2, .8)
                x, y = c + math.cos(a) * p.w * .4 * rr, H * .63 + math.sin(a) * H * .28 * rr
                p.blob(x, y, .05, .05, fruit, ink=False, fk=.8); p.hl([(x - .014, y + .016)], w=.009, a=.6)
        p.ao(.3, .3)
    return f


def d_bush(p):
    p.foliage(.7, .42, .62, .36, LEAF, n=6, w=.032, sp=.07)
    for _ in range(5): p.blob(p.r.uniform(.3, 1.1), p.r.uniform(.4, .7), .03, .03, p.r.choice(FLOWERS), w=.008, form=None)
    p.ao(.25, .3)


def d_fence(p):
    for y in (.2, .48): p.shape(R(0, y - .035, 3.0, y + .035), '#d9d2c4', w=.018, form='cyl')
    for x in np.arange(.15, 3.0, .36):
        pk = [(x - .07, 0), (x + .07, 0), (x + .07, .62), (x, .74), (x - .07, .62)]
        p.shape(pk, '#f4efe6', w=.02, form='vcyl', fk=.7); p.tex(pk, 'wood', col='#b8ae9c', a=.3, sp=.04, w=.006)
    p.ao(.2, .3)


def d_flowers(p):
    for _ in range(12):
        x = p.r.uniform(.1, 1.1); p.shape([(x, 0), (x + p.r.uniform(-.12, .12), p.r.uniform(.15, .3)), (x + .045, 0)], LEAF[p.r.randrange(3)], w=.011, fk=.5)
    for _ in range(9):
        x = p.r.uniform(.12, 1.08); y = p.r.uniform(.22, .45); col = p.r.choice(FLOWERS)
        p.line([(x, 0), (x + p.r.uniform(-.04, .04), y)], w=.016, col='#4e7a3a')
        for k in range(5):
            a = k / 5 * tau; p.blob(x + math.cos(a) * .034, y + math.sin(a) * .034, .028, .028, col, w=.007, form=None)
        p.blob(x, y, .02, .02, '#f6d55c' if col != '#f6d55c' else '#c4483a', ink=False, form=None)


def d_tuft(kind):
    def f(p):
        dark = ('#3f6a3c', '#557f45', '#79a35a')
        for _ in range(22 if kind == 'grass' else 9):
            x = p.r.uniform(.1, p.w - .1); h = p.r.uniform(.3, p.h * .95); lean = p.r.uniform(-.18, .18)
            if kind == 'grass':
                p.shape([(x - .03, 0), (x + .03, 0), (x + lean, h)], dark[p.r.randrange(3)], smooth=False, w=.012, fk=.5)
            else:
                pts = [(x, 0), (x + lean * .5, h * .5), (x + lean * 1.4, h)]
                p.line(pts, w=.016, col=dark[0])
                for t in np.linspace(.2, .95, 6):
                    px, py = x + lean * 1.4 * t * t, h * t; sz = .12 * (1 - t * .5)
                    for sg in (-1, 1): p.shape([(px, py), (px + sg * sz, py + sz * .5), (px + sg * sz * .3, py + sz * .15)], dark[1 + (sg > 0)], w=.008, fk=.4, smooth=True)
        for _ in range(3 if kind == 'grass' else 0):
            x = p.r.uniform(.2, p.w - .2); y = p.r.uniform(.4, p.h * .85)
            p.line([(x, 0), (x + .03, y)], w=.014, col='#4e7a3a'); p.blob(x + .03, y, .05, .05, p.r.choice(['#ffffff', '#f6d55c']), w=.009, spike=.15, n=14, form=None)
        p.ao(.25, .35)
    return f


# =========================================================================================
# FIELDS
# =========================================================================================
def d_windmill_tower(p):
    body = [(.38, 0), (2.02, 0), (1.62, 3.9), (.78, 3.9)]
    p.shape(body, '#efe6d2', form='vcyl', fk=.8)
    p.tex(body, 'stone', col='#a89c84', a=.35, sp=.3, dens=.45)
    door = [(1.0, 0), (1.0, .65)] + arc(1.2, .65, .2, .2, math.pi, 0, 8) + [(1.4, 0)]
    p.shape(door, WOOD_D); p.tex(door, 'planks', sp=.1, a=.5, w=.009, dens=.3)
    for y in (1.3, 2.9):
        p.shape([(1.1, y - .15), (1.1, y + .08)] + arc(1.2, y + .08, .1, .1, math.pi, 0, 6) + [(1.3, y - .15)], '#3a3236', w=.018, form=None)
    p.shape(R(.35, 1.95, 2.05, 2.05), WOOD_D, w=.022)
    for x in np.arange(.4, 2.05, .14): p.line([(x, 2.05), (x, 2.3)], w=.012, smooth=False)
    p.line([(.35, 2.3), (2.05, 2.3)], w=.024, col=WOOD_D, smooth=False)
    for x in (.45, 1.95): p.line([(x, 1.95), (x + (1.2 - x) * .3, 1.6)], w=.018)
    cap = [(.5, 3.85), (1.9, 3.85), (1.78, 4.1), (1.2, 4.72), (.62, 4.1)]
    p.shape(cap, '#9a6a3e', smooth=False); p.tex(cap, 'thatch', col='#5a3a1e', a=.55, sp=.12, w=.009, ang=.15)
    p.tex(cap, 'thatch', col='#e0b878', a=.4, sp=.14, w=.008, ang=-.1, dens=.5)
    p.shape(R(.46, 3.8, 1.94, 3.9), '#6a4228', w=.02)
    p.shadow(R(.78, 3.55, 1.62, 3.86), .45, soft=2)
    for x in (.55, .8): p.blob(x, .2, .14, .2, '#efe6d2', w=.016, fk=.8)
    p.ao(.4, .3)


def d_blades(p):
    c = p.w / 2
    for k in range(4):
        a = k * math.pi / 2 + .25
        sail = rot([(c + .3, c + .03), (c + 2.2, c + .03), (c + 2.2, c + .56), (c + .3, c + .5)], c, c, a)
        p.shape(sail, '#efe6d2', w=.028, fk=.6)
        p.shadow(rot([(c + .3, c + .03), (c + 2.2, c + .03), (c + 2.2, c + .2), (c + .3, c + .18)], c, c, a), .3, soft=1)
        for t in np.linspace(.45, 2.1, 7): p.line(rot([(c + t, c + .04), (c + t, c + .52)], c, c, a), w=.014, smooth=False, a=.7)
        for v in (.2, .38): p.line(rot([(c + .3, c + v), (c + 2.2, c + v)], c, c, a), w=.011, smooth=False, a=.5)
        p.line(rot([(c, c), (c + 2.25, c)], c, c, a), w=.05, smooth=False, col=WOOD_D)
    p.blob(c, c, .22, .22, WOOD_D, w=.026); p.blob(c, c, .07, .07, BRASS, w=.012)


def d_barn(p):
    wall = R(.3, 0, 3.7, 2.3)
    p.shape(wall, '#b5473a'); p.tex(wall, 'planks', col='#6a2018', sp=.18, a=.5, w=.011, dens=.2)
    p.tex(wall, 'wood', col='#7a2a20', a=.2, sp=.06, w=.007)
    p.shadow(R(3.1, 0, 3.7, 2.3), .35, soft=1)
    roof = [(.1, 2.2), (3.9, 2.2), (3.5, 2.95), (2.0, 3.4), (.5, 2.95)]
    p.shape(roof, '#5a4a48'); p.tex(roof, 'tiles', col='#2e2426', a=.45, sp=.16, w=.009)
    p.line([(.1, 2.2), (.5, 2.95), (2.0, 3.4), (3.5, 2.95), (3.9, 2.2)], w=.045, col='#f3ece0', smooth=False)
    p.shadow(R(.3, 2.0, 3.7, 2.3), .45, soft=2)
    p.shape(R(1.65, 2.32, 2.35, 2.92), '#f3ece0', w=.022)
    p.shape(R(1.73, 2.4, 2.27, 2.84), '#3a2a26', w=.016, form=None)
    p.tex(R(1.73, 2.4, 2.27, 2.6), 'straw', col='#e2b65a', a=.95, sp=.1, w=.012, ang=-.3)
    for k, (x0, x1) in enumerate(((1.25, 2.0), (2.0, 2.75))):
        leaf = R(x0, 0, x1, 1.65); p.shape(leaf, '#a83e32', w=.022); p.tex(leaf, 'planks', col='#5a1a14', sp=.12, a=.45, w=.009, dens=0)
        p.shape(R(x0 + .04, .04, x1 - .04, 1.61), None, w=.05, inkcol='#f3ece0')
        p.line([(x0 + .06, .06), (x1 - .06, 1.59)], w=.045, col='#f3ece0', smooth=False); p.line([(x0 + .06, 1.59), (x1 - .06, .06)], w=.045, col='#f3ece0', smooth=False)
    for x in (.75, 3.25):
        p.shape(R(x - .2, 1.2, x + .2, 1.6), '#f3ece0', w=.02); p.shape(R(x - .14, 1.26, x + .14, 1.54), '#3a2a26', w=.014, form=None)
    p.line([(2.0, 3.4), (2.0, 3.72)], w=.018)
    p.shape([(1.9, 3.7), (2.05, 3.7), (2.12, 3.78), (2.08, 3.86), (2.0, 3.82), (1.94, 3.86), (1.88, 3.78)], '#3a3236', w=.012, smooth=True)
    p.line([(1.78, 3.62), (2.22, 3.62)], w=.014); p.shape([(2.22, 3.66), (2.3, 3.62), (2.22, 3.58)], '#3a3236', w=.01, form=None)
    bale = R(2.85, 0, 3.5, .42); p.shape(bale, '#e2b65a'); p.tex(bale, 'straw', col='#9a6a2a', a=.45, sp=.08, w=.008, ang=0)
    p.line([(3.0, 0), (3.0, .42)], w=.012, a=.6, smooth=False); p.line([(3.35, 0), (3.35, .42)], w=.012, a=.6, smooth=False)
    p.ao(.4, .3)


def d_haystack(p):
    hs = [(0, 0), (.15, .7), (.6, 1.2), (1.2, 1.25), (1.65, .75), (1.8, 0)]
    p.shape(hs, '#e2b65a', smooth=True)
    p.tex(hs, 'straw', col='#9a6a2a', a=.45, sp=.12, w=.009, ang=1.2, smooth=True)
    p.tex(hs, 'straw', col='#fbe3a0', a=.5, sp=.14, w=.009, ang=1.9, smooth=True, dens=.5)
    p.line([(1.55, 0), (1.25, 1.15)], w=.024, col=WOOD_D)
    for dx in (-.06, 0, .06): p.line([(1.25 + dx, 1.12), (1.2 + dx * 1.4, 1.36)], w=.012, col='#8a8890')
    p.ao(.25, .3)


def d_scarecrow(p):
    p.line([(.6, 0), (.6, 1.95)], w=.06, col=WOOD_D); p.line([(.05, 1.4), (1.15, 1.4)], w=.06, col=WOOD_D)
    coat = [(.22, 1.52), (.98, 1.52), (.9, .72), (.3, .72)]
    p.shape(coat, '#6b8fc4')
    p.hatch(coat, sp=.1, ang=0, a=.35, col='#b5473a'); p.hatch(coat, sp=.1, ang=1.57, a=.35, col='#b5473a')
    p.shape(R(.42, .85, .6, 1.05), '#e2b65a', w=.014); p.shape(R(.7, 1.1, .86, 1.28), '#c4483a', w=.014)
    for x, sg in ((.05, -1), (1.15, 1)):
        for k in range(4): p.line([(x, 1.4), (x + sg * .14, 1.32 + k * .05)], w=.012, col='#c99a4c')
    p.blob(.6, 1.72, .2, .2, '#e0c690'); p.tex(p.ell(.6, 1.72, .18, .18), 'straw', col='#a07a3a', a=.35, sp=.05, w=.007, smooth=True, ang=1.57)
    p.line([(.5, 1.7), (.55, 1.73)], w=.018); p.line([(.65, 1.73), (.7, 1.7)], w=.018); p.line([(.52, 1.62), (.6, 1.6), (.68, 1.62)], w=.014)
    p.shape([(.28, 1.86), (.92, 1.86), (.76, 1.92), (.68, 2.15), (.52, 2.15), (.44, 1.92)], '#c99a4c', smooth=False)
    p.shape(R(.46, 1.9, .74, 1.96), '#c4483a', w=.01, form=None)
    crow = [(.98, 1.46), (1.1, 1.46), (1.18, 1.56), (1.12, 1.62), (1.06, 1.6), (.96, 1.52)]
    p.shape(crow, '#2e2a30', smooth=True, w=.012); p.shape([(1.12, 1.6), (1.2, 1.58), (1.12, 1.56)], '#d9a848', w=.008, form=None)
    p.ao(.2, .3)


def d_sunflower(tall):
    def f(p):
        r = p.r; c = p.w / 2; top = p.h - .42 + r.uniform(-.06, .02); hx = c + r.uniform(-.09, .09)
        p.line([(c, 0), (c + r.uniform(-.05, .07), top * .5), (hx, top)], w=.06, col='#4e7a3a')
        p.line([(c - .012, 0), (c + .02, top * .5), (hx - .012, top)], w=.014, col='#8ab866', a=.6)
        for y, sg in ((top * r.uniform(.25, .33), 1), (top * r.uniform(.5, .58), -1), (top * r.uniform(.72, .8), 1)):
            if r.random() < .15: continue
            ls = r.uniform(.72, .92); xs = c + (hx - c) * y / top
            leaf = [(xs, y), (xs + sg * .22 * ls, y + .14 * ls + r.uniform(-.03, .03)), (xs + sg * .46 * ls, y + r.uniform(-.06, .08)), (xs + sg * .26 * ls, y - .07 * ls)]
            p.shape(leaf, LEAF[r.randrange(2)], smooth=True, w=.018, fk=.7); p.line([(xs, y), (xs + sg * .4 * ls, y + .03)], w=.008, a=.45)
        rr0 = (.34 if tall else .28) * r.uniform(.88, 1.08); q = r.uniform(.78, 1.0)        # q < 1: the head is turned a little
        n = r.randint(11, 15); tilt = r.uniform(-.25, .25)
        for ring, (k, col) in enumerate(((1.0, '#e9a92c'), (.86, '#f6c84a'))):
            for i in range(n):
                a = (i + ring * .5 + r.uniform(-.15, .15)) / n * tau + tilt; rr = rr0 * k * r.uniform(.85, 1.1)
                pt = lambda ang, rad: (hx + math.cos(ang) * rad * q, top + math.sin(ang) * rad)
                p.shape([pt(a - .22, rr * .42), pt(a + r.uniform(-.05, .05), rr), pt(a + .22, rr * .42)], col, smooth=True, w=.01, fk=.4, ia=.55)
        p.blob(hx, top, rr0 * .44 * q, rr0 * .44, '#6a3f20', w=.018)
        p.tex(p.ell(hx, top, rr0 * .4 * q, rr0 * .4), 'dots', col='#2e1a0c', a=.75, sp=.04, smooth=True)
        p.hl([(hx - rr0 * .15, top + rr0 * .15)], w=.025, a=.3)
    return f


def d_field_rows(p):
    for y, col in ((.18, LEAF[0]), (.45, LEAF[1]), (.72, LEAF[2])):
        x = .1
        while x < p.w - .1:
            r = p.r.uniform(.12, .2); p.blob(x, y, r, r * .8, col, w=.02, ia=.7, lumps=5, la=.2, fk=.8); x += r * 1.4


def env(x, w, T):
    """0 at both ends of a backdrop panel, 1 inside: panels fade into each other instead of ending in a hard cut"""
    u = min(1.0, max(0.0, min(x, w - x) / T)); return u * u * (3 - 2 * u)


def d_hills_back(p):
    pal = ['#b9d08a', '#d8cf86', '#9cc479', '#c7c27a', '#a8cf8e', '#dcd59a']
    for k, (base, amp, col, fr) in enumerate(((2.4, 1.3, '#c4d6b9', .27), (1.55, 1.0, '#a9c891', .41), (.7, .7, '#93bd76', .6))):
        ph = p.r.random() * 6
        top = lambda x: (base + amp * (.5 + .5 * math.sin(x * fr + ph)) + .3 * math.sin(x * fr * 2.3 + ph)) * env(x, p.w, 3.0)
        xs = np.linspace(0, p.w, 70)
        ridge = [(0, 0)] + [(x, top(x)) for x in xs] + [(p.w, 0)]
        p.shape(ridge, col, smooth=False, ink=False, fk=.45); p.line([(x, top(x)) for x in xs], w=.05, a=.45, smooth=False)
        if k == 0:
            for _ in range(6): x = p.r.uniform(1, p.w - 1); p.blob(x, top(x) + .12, .14, .2, '#8fae86', w=.03, ia=.35, fk=.4)
            continue
        x = 0
        while x < p.w - .3:
            xa, xb = x, min(p.w, x + p.r.uniform(1.3, 2.8))
            patch = [(xa, 0)] + [(xx, top(xx) - .1) for xx in np.linspace(xa, xb, 9)] + [(xb, 0)]
            p.shape(patch, p.r.choice(pal), ink=False, alpha=.7, fk=.3)
            if p.r.random() < .5: p.hatch(patch, sp=.14, ang=p.r.uniform(.2, 1.3), a=.14)
            for t in np.linspace(0, .3, 4): p.blob(xb + t * .3, top(xb) - .12 - t * 1.4, .09, .07, '#6f9a5e', ink=False, fk=.5, alpha=.8)
            if p.r.random() < .4: p.blob(xb, top(xb) + .14, .13, .19, '#5e8a52', w=.022, ia=.5, fk=.6)
            if k == 2 and p.r.random() < .15:
                hx = (xa + xb) / 2; hy = top(hx) - .5
                p.shape(R(hx - .2, hy, hx + .2, hy + .25), '#efe2c4', w=.016, ia=.6); p.shape([(hx - .25, hy + .24), (hx + .25, hy + .24), (hx, hy + .42)], '#c8644a', w=.016, ia=.6)
            x = xb


# =========================================================================================
# FOREST
# =========================================================================================
def d_pine(cols=PINE):
    def f(p):
        r = p.r; c = p.w / 2; tiers = r.choice((4, 5, 5, 6))
        trunk = R(c - .1, 0, c + .1, .9); p.shape(trunk, '#7a5236', w=.026, form='vcyl'); p.tex(trunk, 'bark', col='#4a3020', a=.5, sp=.05, w=.008)
        for i in range(tiers):
            y0 = .5 + i * (p.h - .8) / tiers + r.uniform(-.06, .06); y1 = min(p.h - .02, y0 + (p.h - .5) / tiers * r.uniform(1.35, 1.6))
            hw = p.w / 2 * (1 - i / (tiers + .8)) * r.uniform(.86, 1.0); hl_, hr_ = hw * r.uniform(.85, 1.0), hw * r.uniform(.85, 1.0)
            tx = c + r.uniform(-.06, .06)
            edge = [(c - hl_ + k / 8 * (hl_ + hr_), y0 - .08 * math.sin(k / 8 * math.pi) - (r.uniform(.04, .12) if k % 2 else 0) + .04) for k in range(9)]
            tier = edge + [(tx + hw * .15, y1 - .1), (tx, y1), (tx - hw * .15, y1 - .1)]
            if i > 0: p.shadow([(c - hw * 1.1, y0 + .05), (c + hw * 1.1, y0 + .05), (c + hw, y0 - .35), (c - hw, y0 - .35)], .5, soft=1)
            col = cols[1] if i % 2 == 0 else mix(cols[1], cols[0], .5)
            p.shape(tier, col, w=.036, fk=.85)
            p.tex(tier, 'needles', col=mix(col, '#10241a', .55), a=.5, sp=.07, w=.008, ang=math.pi / 2 + .3)
            p.tex([(c - hw, y0), (c + hw * .1, y0), (tx, y1)], 'needles', col=cols[2], a=.55, sp=.08, w=.008, ang=math.pi / 2 - .3, dens=.6, bias='light')
        p.ao(.3, .3)
    return f


def d_forest_back(p):
    for k, (col, base, hmin, hmax, ia) in enumerate((('#a4b9b0', 2.0, 2.2, 3.4, .25), ('#7f9c94', 1.2, 2.0, 3.2, .35), ('#5f8274', .3, 1.6, 2.8, .45))):
        x = p.r.uniform(-.3, 0)
        while x < p.w:
            env = min(1.0, max(.15, min(x, p.w - x) / 4.0))     # taper both ends, so the panel has no hard edge
            h = p.r.uniform(hmin, hmax) * env; w = max(h, 1.0) * .42
            tri = [(x - w / 2, base)] + [(x - w / 2 + t * w / 2, base + t * h + (.08 if j % 2 else -.05)) for j, t in enumerate(np.linspace(.2, .8, 4))] + [(x, base + h)] + \
                  [(x + w / 2 - t * w / 2, base + t * h + (.08 if j % 2 else -.05)) for j, t in enumerate(np.linspace(.8, .2, 4))] + [(x + w / 2, base)]
            p.shape(tri, col, w=.045, ia=ia, fk=.4)
            x += w * .55
        p.shape([(0, 0), (1.2, base * .6), (2.5, base + .05), (p.w - 2.5, base + .05), (p.w - 1.2, base * .6), (p.w, 0)], col, ink=False, fk=.2, smooth=True)


def d_deer_body(p):
    p.blob(.36, .92, .1, .08, '#f4efe6', w=.022)
    body = p.ell(.95, .72, .58, .27, n=22, wob=.02)
    p.shape(body, DEER, smooth=True); p.tex(body, 'fur', col='#7a4a26', a=.2, sp=.05, smooth=True, ang=.1)
    neck = [(1.22, .8), (1.42, .86), (1.6, 1.25), (1.42, 1.3)]
    p.shape(neck, DEER, smooth=True); p.tex(neck, 'fur', col='#7a4a26', a=.2, sp=.05, smooth=True, ang=-1.0)
    p.shape(p.ell(.95, .55, .42, .085, n=14), '#ead2ad', smooth=True, ink=False, fk=.4)
    for _ in range(9): p.blob(p.r.uniform(.6, 1.2), p.r.uniform(.78, .9), .034, .027, '#f4efe6', ink=False, form=None)
    head = [(1.46, 1.2), (1.6, 1.38), (1.78, 1.35), (1.92, 1.22), (1.88, 1.15), (1.62, 1.13)]
    p.shape(head, DEER, smooth=True)
    p.shape(p.ell(1.84, 1.19, .07, .05, n=12), '#ead2ad', smooth=True, w=.012, fk=.4)
    p.blob(1.9, 1.21, .03, .025, '#2e2226', ink=False, form=None)
    p.blob(1.66, 1.29, .027, .03, INK, ink=False, wash=False, form=None); p.hl([(1.657, 1.3)], w=.008, a=.95)
    p.shape([(1.52, 1.34), (1.36, 1.5), (1.53, 1.44)], DEER, smooth=True, w=.018); p.shape([(1.5, 1.36), (1.4, 1.46), (1.5, 1.42)], '#e8b0a0', ink=False, form=None, smooth=True)
    for sg in (-1, 1):
        p.line([(1.6, 1.37), (1.57 + .1 * sg, 1.55), (1.52 + .18 * sg, 1.62)], w=.03, col='#6a4a2a')
        p.line([(1.57 + .1 * sg, 1.55), (1.64 + .06 * sg, 1.62)], w=.025, col='#6a4a2a')


def d_deer_leg(col):
    def f(p):
        leg = [(.04, p.h), (.2, p.h), (.17, .45), (.15, .12), (.1, .12), (.08, .45)]
        p.shape(leg, col, smooth=True, w=.02, fk=.8); p.tex(leg, 'fur', col='#5a3a22', a=.3, sp=.04, ang=1.57, smooth=True)
        p.shape(R(.08, 0, .17, .13), '#2e2a30', w=.016)
    return f


def d_mushroom(p):
    for x, h, r in ((.25, .32, .18), (.55, .45, .22)):
        p.shape([(x - .05, 0), (x + .05, 0), (x + .04, h), (x - .04, h)], '#f4efe6', w=.02, form='vcyl')
        cap = [(x - r, h - .03), (x + r, h - .03), (x + r * .7, h + r * .55), (x, h + r * .85), (x - r * .7, h + r * .55)]
        p.shape(cap, '#d8483a', smooth=True, w=.024)
        for k in range(5): p.line([(x - r * .8 + k * r * .4, h - .02), (x - r * .6 + k * r * .3, h + .03)], w=.007, a=.5)
        for dx, dy in ((-.08, .07), (.06, .1), (-.01, .15), (.1, .04)): p.blob(x + dx * r / .2, h + dy * r / .2, .024, .02, '#ffffff', ink=False, form=None)
    for _ in range(6): x = p.r.uniform(.05, .75); p.shape([(x - .02, 0), (x + .02, 0), (x + p.r.uniform(-.05, .05), p.r.uniform(.08, .16))], LEAF[1], w=.008, fk=.4)


def d_fern(p):
    for k in range(6):
        a = math.pi * (.15 + .7 * k / 5); L = p.r.uniform(.5, .72)
        pts = [(.6 + math.cos(a) * L * t, math.sin(a) * L * t * 1.1 - .22 * t * t * L) for t in np.linspace(0, 1, 6)]
        p.line(pts, w=.018, col='#3e6a32')
        for t in np.linspace(.2, .95, 7):
            x, y = .6 + math.cos(a) * L * t, math.sin(a) * L * t * 1.1 - .22 * t * t * L; s = .07 * (1.1 - t * .6)
            for sg in (-1, 1):
                b = a + sg * 1.1
                p.shape([(x, y), (x + math.cos(b) * s, y + math.sin(b) * s + .01), (x + math.cos(b) * s * .4, y + math.sin(b) * s * .4 - .012)], LEAF[1 + (sg > 0)], w=.007, smooth=True, fk=.4, ia=.7)


def d_rock(p):
    for x, y, rx, ry, col in ((.5, .3, .45, .3, '#a7a29a'), (1.0, .35, .38, .33, '#b8b3aa'), (.75, .2, .3, .2, '#9a958d')):
        e = p.ell(x, y, rx, ry, n=14, wob=.08)
        p.shape(e, col, smooth=True)
        p.line([(x - rx * .3, y + ry * .2), (x - rx * .05, y - ry * .1), (x + rx * .1, y - ry * .5)], w=.012, a=.6)
        p.tex(p.ell(x - rx * .2, y + ry * .45, rx * .5, ry * .3), 'dots', col='#6f9a4a', a=.8, sp=.05, smooth=True, dens=1.4)
    p.ao(.15, .3)


def d_log(p):
    body = R(.25, .05, 1.85, .5)
    p.shape(body, '#9a6a42', form='cyl'); p.tex(body, 'bark', col='#4e3020', a=.5, sp=.06, w=.008)
    p.tex(R(.4, .36, 1.4, .5), 'dots', col='#6f9a4a', a=.85, sp=.04, dens=1.6)
    p.blob(1.85, .28, .14, .23, '#d8ae7a', w=.03, fk=.5)
    for rr in (.15, .09, .04): p.blob(1.85, .28, rr * .6, rr, None, w=.009, ia=.55)
    for x in (.6, .72): p.shape([(x - .06, .5), (x + .06, .5), (x, .58)], '#e9d8b0', w=.01, smooth=True)
    p.ao(.15, .3)


# =========================================================================================
# RIVER
# =========================================================================================
def d_mountains(p):
    """Snow caps and shadow hatching are built FROM the ridge line (same points, no wobble), so they sit exactly on
    each peak, whatever its slopes. The ridge ink is drawn last, over the joint."""
    layers = (('#c4c6dc', [(2, 5.2), (7, 6.6), (12, 5.4), (18, 6.7), (24, 5.6), (28.5, 6.2)], 1.8, .35),
              ('#a9aecf', [(0, 3.6), (4, 5.0), (9.5, 4.2), (14.5, 5.6), (20.5, 4.6), (26, 5.2), (30, 3.8)], .9, .5),
              ('#8e93b8', [(0, 2.2), (5.5, 3.4), (11, 2.6), (16, 3.6), (22, 2.8), (27, 3.3), (30, 2.4)], 0, .6))
    p.offreg = False

    def along(ridge, i, step, ylim):
        """walk from ridge[i] in direction step until the ridge drops below ylim; return the points passed + the crossing"""
        out = []; j = i
        while 0 < j + step < len(ridge):
            a, b = ridge[j], ridge[j + step]
            if b[1] <= ylim:
                t = (a[1] - ylim) / max(1e-6, a[1] - b[1]); out.append((a[0] + (b[0] - a[0]) * t, ylim)); return out
            out.append(b); j += step
        return out
    for col, peaks, base, ia in layers:
        peaks = [(x, y * env(x, p.w, 6.0)) for x, y in peaks]
        ridge = []
        for i, (x, y) in enumerate(peaks):
            ridge.append((x, y))
            if i < len(peaks) - 1:
                nx = peaks[i + 1][0]; ridge.append(((x + nx) / 2, min(y, peaks[i + 1][1]) * .6 + base * .3))
        pts = [(0, 0)] + ridge + [(p.w, 0)]
        p.shape(pts, col, ink=False, fk=.7, exact=True)
        for i in range(0, len(ridge), 2):
            x, y = ridge[i]
            if i + 1 < len(ridge) and y > 1.2:                                  # hatching on the shadow (right) slope, inside the mountain
                vx, vy = ridge[i + 1]
                p.hatch([(x, y - .05), (vx - .1, vy - .05), (x + (vx - x) * .35, max(.1, vy - 1.6))], sp=.13, a=.2)
            if y > 4.4:                                                          # snow: the ridge down to a ragged snow line
                d = p.r.uniform(.7, 1.0); ylim = y - d
                left, right = along(ridge, i, -1, ylim), along(ridge, i, 1, ylim)
                if left and right:
                    top = list(reversed(left)) + [(x, y)] + right
                    xl, xr = top[0][0], top[-1][0]; n = 5
                    ragged = [(xr + (xl - xr) * k / n, ylim + (.16 if k % 2 else -.04) + p.r.uniform(-.05, .05)) for k in range(1, n)]
                    p.shape([(a, b - .015) for a, b in top] + ragged, '#f6f4ef', ink=False, fk=.8, exact=True)
                    p.line([top[0]] + ragged[::-1] + [top[-1]], w=.025, a=ia * .7, smooth=False)    # ink only along the snow line
        p.line(ridge, w=.05, a=ia, smooth=False)
        if base == 0:
            for _ in range(40):
                x = p.r.uniform(0, p.w); y = p.r.uniform(.1, 1.2)
                p.shape([(x - .12, y), (x + .12, y), (x, y + .42)], '#6f7f86', w=.015, ia=.35, fk=.3)


def d_river(p):
    left = [(.7 + .35 * math.sin(y * .45) + .15 * math.sin(y * 1.3), y) for y in np.linspace(0, p.h, 30)]
    right = [(5.3 + .3 * math.sin(y * .5 + 2) + .15 * math.sin(y * 1.1), y) for y in np.linspace(p.h, 0, 30)]
    bank_l = [(x - .35, y) for x, y in left]; bank_r = [(x + .35, y) for x, y in right]
    p.shape(bank_l + list(reversed(left)), '#d8c79a', smooth=False, ink=False, fk=.3)
    p.shape(right + list(reversed(bank_r)), '#d8c79a', smooth=False, ink=False, fk=.3)
    water = left + right
    p.shape(water, '#7fb4d6', smooth=False, w=.06, fk=.3)
    p.shape([(x + .9, y) for x, y in left] + [(x - .9, y) for x, y in right], '#5f97c2', smooth=False, ink=False, alpha=.7, fk=.2)
    p.tex(water, 'ripple', col='#e9f4fb', a=.85, sp=.5, w=.03, dens=.8)
    p.tex(water, 'ripple', col='#3d6f99', a=.4, sp=.5, w=.025, dens=.4)
    for _ in range(18): x, y = p.r.choice(left + right); p.blob(x, y, .12, .08, '#a7a29a', w=.015, fk=.6)


def d_bridge(p):
    for x in np.arange(.1, p.w, 1.25):
        post = R(x - .07, 0, x + .07, 1.3); p.shape(post, WOOD_D, w=.024, form='vcyl'); p.tex(post, 'wood', col='#5a3420', a=.3, sp=.04, w=.007)
        if x + 1.25 < p.w:
            for a0, a1 in (((x, .6), (x + 1.25, 1.12)), ((x, 1.12), (x + 1.25, .6))): p.line([a0, a1], w=.045, col=WOOD_D, smooth=False)
    for band in (R(0, 1.12, p.w, 1.3), R(0, .46, p.w, .6)):
        p.shape(band, WOOD, w=.03, form='cyl'); p.tex(band, 'wood', col='#6a4228', a=.3, sp=.05, w=.007)
    p.rivets([(x, y) for x in np.arange(.1, p.w, 1.25) for y in (.53, 1.21)], r=.02, col='#8a8890')


BRIDGE_WATER = (2.5, 7.5)        # where the river runs under the 10-long bridge (piece x), from d_river placed at the same x


def d_bridge_deck(p):
    """the deck, lying flat across the river under the track: heavy planks across two long stringers.
    Image top = far side. The front strip (y < .35) is the bridge's flat shadow on the water."""
    x0, x1 = BRIDGE_WATER; d0, d1 = .35, p.h - .1                   # the deck runs from depth .35 to 2.0 (z +.7 .. -.95)
    shade = [(x0 + .1, .02)] + [(x0 + .1 + (x1 - x0 - .2) * t, d0 - .12 - .06 * math.sin(t * 9)) for t in np.linspace(0, 1, 14)][1:-1] + [(x1 - .1, .02), (x1 - .1, d0), (x0 + .1, d0)]
    p.shape([(x0 + .1, .05), (x1 - .1, .05), (x1 - .1, d0), (x0 + .1, d0)], '#4f7fa6', ink=False, alpha=1, form=None)
    p.tex(R(x0 + .1, .05, x1 - .1, d0), 'ripple', col='#9cc4e0', a=.5, sp=.35, w=.02, dens=.5)
    x = .05
    while x < p.w - .05:
        wv = p.r.uniform(.2, .26); plank = R(x, d0, min(p.w - .05, x + wv - .03), d1)
        p.shape(plank, p.r.choice(('#8a5a36', '#7d5232', '#93633d')), w=.02, fk=.6)
        p.tex(plank, 'wood', col='#4e301c', a=.3, sp=.05, w=.006)
        for yy in (d0 + .2, d1 - .2): p.rivets([(x + wv / 2 - .015, yy)], r=.016, col='#9a96a0')
        x += wv
    for yy in (d0, d1 - .16):                                         # the stringers, under the plank ends
        p.shape(R(0, yy, p.w, yy + .16), '#5a3a24', w=.022, form='cyl', fk=.6)


def d_bridge_beam(p):
    """the bridge seen from the front: a heavy beam under the deck, piles standing in the water with ripple
    rings at their feet, stone abutments where the banks are."""
    x0, x1 = BRIDGE_WATER
    for xa in (x0 - .35, x1 - .25):                                   # stone abutments on each bank
        st = R(xa, 0, xa + .6, .42); p.shape(st, '#b8b0a2', w=.026, fk=.7); p.tex(st, 'stone', col='#7d7568', a=.5, sp=.14, dens=.7)
    for x in np.arange(x0 + .55, x1 - .3, 1.25):                      # piles, in the water
        p.shape([(x - .32, .015), (x + .32, .015), (x + .22, .07), (x - .22, .07)], '#cfe6f5', smooth=True, w=.012, ia=.5, form=None)
        pile = R(x - .1, .03, x + .1, .4); p.shape(pile, '#5a3a24', w=.022, form='vcyl'); p.tex(pile, 'wood', col='#3a2416', a=.35, sp=.04, w=.006)
        p.line(arc(x, .04, .2, .035, math.pi * 1.05, math.pi * 1.95, 10), w=.012, col='#f2f8fc', a=.8)
    beam = R(0, .3, p.w, .52); p.shape(beam, '#6e4529', w=.03, form='cyl'); p.tex(beam, 'wood', col='#3e2616', a=.35, sp=.05, w=.007)
    for x in np.arange(.12, p.w, .23): p.line([(x, .33), (x, .49)], w=.008, a=.35)              # plank ends
    p.rivets([(x, .41) for x in np.arange(.1, p.w, 1.25)], r=.022, col='#8a8890')


def d_fish(p):
    p.shape([(.14, .22), (0, .42), (.02, .04)], '#e9744c', smooth=False, w=.024)
    body = p.ell(.46, .22, .32, .15, n=20, wob=.02)
    p.shape(body, '#f08a5d', smooth=True); p.tex(body, 'scales', col='#b2502e', a=.4, sp=.06, w=.008, smooth=True)
    p.blob(.5, .15, .2, .05, '#fbd0b4', ink=False, fk=.3)
    p.shape([(.4, .34), (.55, .45), (.6, .33)], '#e9744c', w=.018)
    p.line(arc(.62, .22, .05, .09, -1.2, 1.2, 6), w=.01, a=.7)
    p.blob(.68, .26, .026, .026, INK, ink=False, wash=False, form=None); p.hl([(.674, .266)], w=.007)


def d_splash(p):
    for _ in range(11):
        x = p.r.uniform(.15, .85); y = p.r.uniform(.12, .45); p.blob(x, y, .04, .05, '#cfe6f5', w=.016, fk=.5); p.hl([(x - .01, y + .015)], w=.008)
    p.line([(.1, .05), (.3, .2)], w=.025); p.line([(.9, .05), (.7, .2)], w=.025)
    p.shape([(.05, 0), (.95, 0), (.75, .08), (.25, .08)], '#a8d0ea', smooth=True, w=.024)


def d_rowboat(p):
    hull = [(.1, .55), (2.1, .55), (1.8, .1), (.4, .1)]
    p.shape(hull, '#b5473a'); p.tex(hull, 'hplanks', sp=.11, a=.45, w=.009, dens=0)
    p.shape(R(.12, .5, 2.08, .62), '#e7d3a8', w=.022, form='cyl')
    p.line([(.6, .55), (.15, .08)], w=.035, col=WOOD_D); p.line([(1.6, .55), (2.05, .1)], w=.035, col=WOOD_D)
    p.line([(.9, .62), (1.3, .62)], w=.022)
    p.ao(.2, .25)


def d_reeds(p):
    for _ in range(9):
        x = p.r.uniform(.15, .85); h = p.r.uniform(.6, 1.0)
        p.line([(x, 0), (x + p.r.uniform(-.08, .08), h)], w=.02, col='#4e7a3a')
        if p.r.random() < .6: p.blob(x + .01, h - .05, .035, .09, '#7a4a28', w=.016, fk=.6)
    for x0, x1 in ((.3, .15), (.7, .9), (.5, .6)): p.shape([(x0 - .02, 0), (x0 + .02, 0), (x1, .45)], LEAF[1], w=.01, fk=.4)


# =========================================================================================
# NIGHT LAKE
# =========================================================================================
def d_lighthouse(p):
    c = p.w / 2
    tower = [(c - .55, .6), (c + .55, .6), (c + .3, 6.0), (c - .3, 6.0)]
    p.shape(tower, '#f1ebe0', form='vcyl')
    p.tex(tower, 'stone', col='#a89c84', a=.3, sp=.28, dens=.4)
    xl = lambda y: .55 - .25 * (y - .6) / 5.4
    for y0, y1 in ((1.6, 2.4), (3.4, 4.2), (5.2, 6.0)):
        p.shape([(c - xl(y0), y0), (c + xl(y0), y0), (c + xl(y1), y1), (c - xl(y1), y1)], '#c4483a', w=.024, form='vcyl')
    door = [(c - .14, .6), (c - .14, 1.05)] + arc(c, 1.05, .14, .14, math.pi, 0, 8) + [(c + .14, .6)]
    p.shape(door, WOOD_D, w=.02)
    for y in (2.9, 4.7): p.shape(R(c - .07, y - .14, c + .07, y + .14), '#2e2a30', w=.016, form=None)
    p.shape(R(c - .62, 6.0, c + .62, 6.14), '#2e2a30', w=.022)
    for x in np.arange(c - .58, c + .6, .12): p.line([(x, 6.14), (x, 6.34)], w=.011, smooth=False)
    p.line([(c - .62, 6.34), (c + .62, 6.34)], w=.02, smooth=False)
    p.shape(R(c - .36, 6.14, c + .36, 6.86), '#2e2a30', w=.022)
    p.shape(R(c - .3, 6.2, c + .3, 6.8), '#e9dcae', fk=.4, w=.014)
    p.blob(c, 6.5, .15, .19, '#fff3c0', w=.018, fk=.4)
    for x in (c - .15, c + .15): p.line([(x, 6.2), (x, 6.8)], w=.012, smooth=False)
    p.shape([(c - .46, 6.86), (c + .46, 6.86), (c, 7.35)], '#c4483a', w=.024)
    p.blob(c, 7.42, .06, .06, '#2e2a30', w=.01)
    for x, y, rx, ry, col in ((c - .85, .32, .62, .36, '#8e897f'), (c + .8, .28, .58, .33, '#9d968a'), (c, .45, .75, .4, '#a7a094'), (c + .25, .2, .5, .25, '#8a857b')):
        e = p.ell(x, y, rx, ry, n=16, wob=.08, lumps=5, la=.15); p.shape(e, col, smooth=True)
        p.line([(x - rx * .3, y + ry * .2), (x, y - ry * .2)], w=.012, a=.5)
        p.tex(p.ell(x, y + ry * .45, rx * .6, ry * .3), 'dots', col='#4f6f5a', a=.6, sp=.05, smooth=True)
    p.ao(.9, .25)


def d_lake(p):
    pts = [(1.2, 1.0), (6, .5), (12, .7), (18, .4), (21, 1.5), (21.4, 6), (20.5, 10.2), (14, 10.5), (7, 10.3), (1.5, 10.1), (.6, 6)]
    p.shape(pts, '#5f8db5', smooth=True, w=.08, fk=.25)
    p.shape([(x * .85 + 1.6, y * .8 + 1.2) for x, y in pts], '#4f7ca6', smooth=True, ink=False, alpha=.6, fk=.2)
    p.tex(pts, 'ripple', col='#a9c8e2', a=.8, sp=.8, w=.05, dens=.6, smooth=True)
    p.tex(pts, 'ripple', col='#3a5f86', a=.4, sp=.8, w=.04, dens=.35, smooth=True)
    for _ in range(14):
        x, y = p.r.uniform(2, 20), p.r.uniform(.8, 2.2)
        p.blob(x, y, .3, .14, '#5d8f52', w=.02, fk=.5); p.line([(x, y), (x + .25, y + .06)], w=.012, a=.6)
        if p.r.random() < .4: p.blob(x - .1, y + .05, .06, .05, '#f3d9e0', w=.01, form=None)


def d_shore(p):
    hills = [(0, 0)] + [(x, (1.25 + .45 * math.sin(x * .35) + .22 * math.sin(x * 1.1)) * env(x, p.w, 4.0)) for x in np.linspace(0, p.w, 40)] + [(p.w, 0)]
    p.shape(hills, '#5d7a86', ink=False, fk=.4); p.line(hills[1:-1], w=.04, a=.45, smooth=False)
    x = 0
    while x < p.w:
        h = p.r.uniform(.9, 1.7) * env(x, p.w, 4.0); w = max(h, .9) * .4
        if h > .2 and p.r.random() < .75: p.shape([(x - w / 2, .4), (x + w / 2, .4), (x, .4 + h)], '#3d5f63', w=.035, ia=.45, fk=.4)
        x += w * .7
    p.shape([(0, 0), (1.0, .3), (2.0, .5), (p.w - 2.0, .5), (p.w - 1.0, .3), (p.w, 0)], '#3d5f63', ink=False, fk=.2, smooth=True)


def d_cottage(p):
    wall = R(.3, 0, 2.7, 1.8)
    p.shape(wall, '#cfc6b6'); p.tex(wall, 'stone', col='#7d7568', a=.5, sp=.26, dens=.8)
    p.shadow(R(2.3, 0, 2.7, 1.8), .35, soft=1)
    ch = R(2.08, 2.2, 2.38, 2.85); p.shape(ch, '#8a6a5a', form='vcyl'); p.tex(ch, 'stone', col='#4a3a30', a=.5, sp=.12, dens=1.2)
    roof = [(.08, 1.7), (2.92, 1.7), (2.62, 2.5), (1.5, 2.72), (.38, 2.5)]
    p.shape(roof, '#b89058', smooth=True); p.tex(roof, 'thatch', col='#6a4a22', a=.5, sp=.12, w=.009, ang=.1, smooth=True)
    p.tex(roof, 'thatch', col='#e6c47e', a=.4, sp=.14, w=.008, ang=-.1, smooth=True, dens=.5)
    p.shadow(R(.3, 1.45, 2.7, 1.72), .5, soft=2)
    door = R(1.25, 0, 1.75, 1.1); p.shape(door, '#3f6b55'); p.tex(door, 'planks', sp=.1, a=.45, w=.009, dens=.3)
    p.blob(1.68, .55, .022, .022, BRASS, w=.008)
    for wx, wy in WINDOWS['cottage']: window(p, 1.5 + wx, wy, shutters='#3f6b55', box=wx < 0)
    logs = [(2.78, .1), (2.94, .1), (2.86, .24)]
    for x, y in logs: p.blob(x, y, .08, .075, '#c58f5a', w=.012); p.blob(x, y, .04, .035, None, w=.007, ia=.5)
    p.shape([(.05, 0), (.27, 0), (.28, .4), (.04, .4)], '#8a5a34', form='vcyl', w=.016)
    for y in (.08, .32): p.line([(.04, y), (.28, y)], w=.012, col='#4a4246')
    p.ao(.35, .3)


def d_dock(p):
    for x in (.3, 1.3, 2.3, 3.3):
        post = R(x, 0, x + .13, .95); p.shape(post, WOOD_D, w=.022, form='vcyl'); p.tex(post, 'wood', col='#4a2a18', a=.3, sp=.04, w=.007)
    deck = R(0, .68, 4, .86); p.shape(deck, WOOD, w=.03); p.tex(deck, 'planks', sp=.28, a=.5, w=.01)
    p.tex(deck, 'wood', col='#6a4228', a=.25, sp=.04, w=.007)
    p.line(arc(1.36, .8, .12, .06, 0, tau, 12), w=.016, col='#d9c49a')
    p.shape(R(3.62, .86, 3.7, 1.6), DARK, w=.016); p.shape([(3.56, 1.6), (3.76, 1.6), (3.78, 1.82), (3.54, 1.82)], '#f6e7b0', w=.016, form='vcyl', fk=.4)
    p.shape([(3.5, 1.82), (3.82, 1.82), (3.66, 1.92)], DARK, w=.014)


def d_sailboat(p):
    hull = [(.05, .5), (1.75, .5), (1.5, .08), (.3, .08)]
    p.shape(hull, '#3f6b8a'); p.tex(hull, 'hplanks', sp=.1, a=.4, w=.008, dens=0)
    p.shape(R(.08, .45, 1.72, .55), CREAM, w=.02, form='cyl')
    p.line([(.85, .55), (.85, 2.1)], w=.03, col=WOOD_D)
    sail = [(.9, .72), (.9, 2.0), (1.55, .75)]
    p.shape(sail, '#f1e6cc', w=.024, fk=.7); p.tex(sail, 'hplanks', sp=.22, a=.25, w=.008, dens=0)
    p.shape(R(1.12, 1.0, 1.3, 1.18), '#e9a7a0', w=.01)
    p.shape([(.8, .72), (.8, 1.7), (.3, .78)], '#e9dcc0', w=.022, fk=.7)
    p.shape([(.85, 2.1), (1.08, 2.04), (.85, 1.98)], '#c4483a', w=.012, form=None)
    p.line([(.85, 1.3), (.62, 1.3)], w=.012); p.shape([(.56, 1.18), (.68, 1.18), (.69, 1.3), (.55, 1.3)], '#f6e7b0', w=.012, form=None)


# =========================================================================================
# GLOWS (no ink; drawn with additive blending) and SHADOWS
# =========================================================================================
def g_window(p): p.glow(p.w / 2, p.h / 2, .34, .38, '#ffd27a', power=1.3)
def g_round(p): p.glow(p.w / 2, p.h / 2, p.w / 2, p.h / 2, '#ffd27a', power=1.8)
def g_firefly(p): p.glow(p.w / 2, p.h / 2, p.w / 2, p.h / 2, '#e9ff9a', power=2.2)


def g_mote(p):
    p.glow(p.w / 2, p.h / 2, p.w / 2, p.h / 2, '#ffd88a', power=2.4)
    p.glow(p.w / 2, p.h / 2, p.w * .14, p.h * .14, '#fffbea', power=1.2)


def g_beam(p):
    X, Y = np.mgrid[0:p.H, 0:p.W][::-1].astype(np.float32)
    x = X / p.S; y = (p.H - Y) / p.S
    half = .06 + (p.h / 2 - .08) * x / p.w
    a = np.clip(1 - np.abs(y - p.h / 2) / half, 0, 1) ** 1.3 * np.clip(1 - x / p.w, 0, 1) ** 1.1 * .8
    p.comp(paint.C('#fff0c0'), a.astype(np.float32), (0, 0, p.W, p.H))


def g_horizon(p):
    Y = np.mgrid[0:p.H, 0:p.W][0].astype(np.float32); y = (p.H - Y) / p.H
    p.comp(paint.C('#ffffff'), ((1 - y) ** 1.8).astype(np.float32), (0, 0, p.W, p.H))


def g_ray(p):
    Y, X = np.mgrid[0:p.H, 0:p.W].astype(np.float32)
    u = (X / p.W - .5) * 2; v = 1 - Y / p.H
    a = np.clip(1 - np.abs(u), 0, 1) ** 1.6 * np.clip(v, 0, 1) ** 1.3 * .55
    p.comp(paint.C('#fff2c4'), a.astype(np.float32), (0, 0, p.W, p.H))


def g_reflect(p):
    Y, X = np.mgrid[0:p.H, 0:p.W].astype(np.float32)
    u = (X / p.W - .5) * 2; v = 1 - Y / p.H
    wob = (np.sin(v * 60) * .5 + .5) ** 3
    a = np.clip(1 - np.abs(u) / (.25 + .75 * (1 - v)), 0, 1) ** 1.4 * (.35 + .65 * wob) * np.clip(1.2 - v, 0, 1)
    p.comp(paint.C('#ffe7a0'), a.astype(np.float32), (0, 0, p.W, p.H))


def s_shadow(p):
    Y, X = np.mgrid[0:p.H, 0:p.W].astype(np.float32)
    d = np.sqrt(((X / p.W - .5) * 2) ** 2 + ((Y / p.H - .5) * 2) ** 2)
    a = np.clip(1 - d, 0, 1) ** 1.5 * .6
    p.comp(paint.C('#2e2540'), a.astype(np.float32), (0, 0, p.W, p.H))


# =========================================================================================
# The piece list: name, atlas, width, height (world units), pixels per unit, draw fn, pivot
# pivot = (fraction from left, fraction from bottom). flat = lies on the ground.
# =========================================================================================
PIECES = []
BACKDROP = {'hills_back', 'mountains', 'forest_back', 'shore', 'stars', 'field_rows', 'river', 'lake'}   # far away: less detail
NOWARP = {'wheel_big', 'wheel_small', 'rod', 'river', 'lake', 'stars', 'tunnel_dark', 'bridge', 'moon', 'sun',    # must stay true
          'hill_tunnel', 'tunnel_jamb_l', 'tunnel_jamb_r', 'engine', 'wagon', 'conductor', 'arm', 'pip', 'pip_tail', 'pip_lantern', 'deer_body', 'deer_leg', 'deer_leg_far',
          'windmill_tower', 'windmill_blades', 'lighthouse', 'lamppost', 'dock', 'sailboat'} | {'cargo_' + k for k in ('crates', 'sunflowers', 'logs', 'fish', 'lanterns')}
# houses keep their hand lean: their window-glow positions are warped the same way when the manifest is written (warped_windows)
HIRES = 1.4                                                                    # foreground pieces are stored 1.4x sharper


def piece(name, atlas, w, h, ppu, fn, pivot=(.5, 0), flat=False):
    soft = atlas in ('glow', 'shade') or name in BACKDROP
    PIECES.append(dict(name=name, atlas=atlas, w=w, h=h, ppu=ppu if soft else round(ppu * HIRES), fn=fn, pivot=pivot, flat=flat,
                       warp=0.0 if (name in NOWARP or atlas in ('glow', 'shade')) else 1.0, detail=.35 if name in BACKDROP else 1.0))


def variants(base, k):
    """k-1 more versions of a piece: same recipe, different hand (seed), so repeats never look copy-pasted"""
    pc = next(p for p in PIECES if p['name'] == base)
    for i in range(2, k + 1): PIECES.append(dict(pc, name=f'{base}_v{i}'))

piece('engine', 'train', 3.64, 2.5, 150, d_engine)
piece('wheel_big', 'train', .9, .9, 150, d_wheel(8, True), (.5, .5))
piece('wheel_small', 'train', .6, .6, 150, d_wheel(6, False), (.5, .5))
piece('rod', 'train', 1.3, .14, 150, d_rod, (.5, .5))
piece('conductor', 'train', .8, .8, 160, d_conductor)
piece('arm', 'train', .5, .2, 160, d_arm, (.06, .5))
piece('wagon', 'train', 2.4, 1.05, 140, d_wagon)
for k in ('crates', 'sunflowers', 'logs', 'fish', 'lanterns'): piece('cargo_' + k, 'train', 2.1, 1.3, 130, d_cargo(k))   # headroom: sunflower heads reach 1.1
piece('pip', 'train', .8, .92, 180, d_pip)
piece('pip_tail', 'train', .62, .38, 180, d_pip_tail, (.93, .3))
piece('pip_lantern', 'train', .24, .38, 200, d_lantern, (.5, .868))     # the handle top (y .33) is the pivot

piece('puff', 'sky', 1.0, .8, 80, d_puff, (.5, .5))
piece('cloud_a', 'sky', 5.0, 2.0, 50, d_cloud, (.5, .5))
piece('cloud_b', 'sky', 3.8, 1.5, 50, d_cloud, (.5, .5))
piece('bird_up', 'sky', .6, .35, 100, d_bird(True), (.5, .5))
piece('bird_down', 'sky', .6, .35, 100, d_bird(False), (.5, .5))
piece('sun', 'sky', 2.4, 2.4, 70, d_sun, (.5, .5))
piece('moon', 'sky', 2.0, 2.0, 70, d_moon, (.5, .5))
piece('stars', 'sky', 14, 6, 36, d_stars, (.5, .5))

piece('hill_tunnel', 'village', 12, 5.2, 70, d_hill_front)
piece('tunnel_jamb_l', 'village', 1.5, 4.2, 70, d_jamb(0))         # 1.0 off the top of the hill pad: rows stay whole
piece('tunnel_jamb_r', 'village', 1.5, 4.2, 70, d_jamb(1))
piece('tunnel_dark', 'village', 12, 3.7, 40, d_tunnel_dark)
piece('house_a', 'village', 3.0, 3.35, 100, d_house_a)
piece('house_b', 'village', 2.75, 3.55, 100, d_house_b)
piece('house_c', 'village', 3.4, 4.2, 95, d_house_c)
piece('station', 'village', 6.0, 3.0, 100, d_station)
piece('sign_hello', 'village', 3.4, 4.4, 100, d_sign('Good morning!', ['welcome aboard No. 7', 'scroll to ride along  ->'], 'sun'))
piece('lamppost', 'village', .6, 2.9, 100, d_lamppost)
piece('tree_round', 'village', 2.6, 3.6, 80, d_tree_round(LEAF))
piece('tree_round_b', 'village', 2.2, 3.0, 80, d_tree_round(LEAF_Y, fruit='#d8483a'))
piece('fence', 'village', 3.0, .8, 90, d_fence)

piece('bush', 'common', 1.4, .85, 90, d_bush)
piece('flowers', 'common', 1.2, .55, 100, d_flowers)
piece('tuft', 'common', 1.4, .75, 90, d_tuft('grass'))
piece('tuft_fern', 'common', 1.6, .95, 90, d_tuft('fern'))
piece('rock', 'common', 1.45, .75, 90, d_rock)
piece('reeds', 'common', 1.0, 1.1, 90, d_reeds)

piece('windmill_tower', 'fields', 2.4, 4.75, 85, d_windmill_tower)
piece('windmill_blades', 'fields', 4.6, 4.6, 80, d_blades, (.5, .5))
piece('sunflower_a', 'fields', .9, 2.3, 95, d_sunflower(True))
piece('sunflower_b', 'fields', .8, 1.5, 95, d_sunflower(False))
piece('haystack', 'fields', 1.8, 1.4, 90, d_haystack)
piece('barn', 'fields', 4.0, 3.9, 85, d_barn)
piece('scarecrow', 'fields', 1.25, 2.2, 95, d_scarecrow)
piece('field_rows', 'fields', 10, 1.0, 60, d_field_rows)
piece('hills_back', 'fields', 26, 4.2, 34, d_hills_back)
piece('sign_p1', 'fields', 2.6, 3.95, 100, d_sign('Fun fact', ['young sunflowers', 'follow the sun'], 'sun', small=True))
piece('sign_p2', 'fields', 2.6, 3.95, 100, d_sign('Did you know?', ['one sunflower is', '2,000 tiny flowers'], 'sprout', small=True))
piece('sign_p3', 'fields', 2.6, 3.95, 100, d_sign('A little note', ['water what you love,', 'a little every day'], 'sprout', small=True))

piece('pine_a', 'forest', 2.2, 4.8, 70, d_pine())
piece('pine_b', 'forest', 1.8, 4.0, 70, d_pine(('#335a40', '#4a7a52', '#78a46c')))
piece('pine_c', 'forest', 2.6, 5.6, 64, d_pine(('#284c3e', '#355f4c', '#56855c')))
piece('deer_body', 'forest', 2.0, 1.68, 110, d_deer_body)
piece('deer_leg', 'forest', .24, .74, 120, d_deer_leg(DEER), (.5, 1))
piece('deer_leg_far', 'forest', .24, .74, 120, d_deer_leg('#8f5c36'), (.5, 1))
piece('mushroom', 'forest', .8, .7, 100, d_mushroom)
piece('fern', 'forest', 1.2, .8, 90, d_fern)
piece('log', 'forest', 2.05, .6, 100, d_log)
piece('forest_back', 'forest', 26, 5.0, 30, d_forest_back)
piece('sign_skills', 'forest', 3.4, 4.4, 100, d_sign('Fun fact', ['some pines are older', 'than the pyramids'], 'tools'))

piece('mountains', 'river', 30, 7.0, 32, d_mountains)
piece('river', 'river', 6, 22, 24, d_river, (.5, .5), flat=True)
piece('bridge', 'river', 10, 1.35, 80, d_bridge)
piece('bridge_deck', 'river', 10, 2.1, 56, d_bridge_deck, (.5, .5), flat=True)
piece('bridge_beam', 'river', 10, .55, 80, d_bridge_beam)
piece('fish', 'river', .9, .48, 120, d_fish, (.5, .5))
piece('splash', 'river', 1.0, .52, 100, d_splash)
piece('rowboat', 'river', 2.2, .7, 90, d_rowboat)
piece('sign_journey', 'river', 3.4, 4.4, 100, d_sign('Did you know?', ['the first steam train', 'ran in 1804'], 'compass'))

piece('lighthouse', 'night', 2.6, 7.55, 70, d_lighthouse)
piece('lake', 'night', 22, 11, 20, d_lake, (.5, .5), flat=True)
piece('shore', 'night', 26, 2.8, 32, d_shore)
piece('cottage', 'night', 3.0, 2.9, 95, d_cottage)
piece('dock', 'night', 4.0, 1.95, 85, d_dock)
piece('sailboat', 'night', 1.8, 2.2, 95, d_sailboat)
piece('sign_contact', 'night', 3.4, 4.4, 100, d_sign('Good night!', ['thanks for riding', 'see you at dawn'], 'letter'))

piece('glow_window', 'glow', .8, .8, 40, g_window, (.5, .5))
piece('glow_round', 'glow', 1.4, 1.4, 40, g_round, (.5, .5))
piece('firefly', 'glow', .4, .4, 50, g_firefly, (.5, .5))
piece('mote', 'glow', .5, .5, 60, g_mote, (.5, .5))
piece('beam', 'glow', 10, 2.4, 22, g_beam, (0, .5))
piece('horizon', 'glow', 16, 5, 12, g_horizon, (.5, 0))
piece('ray', 'glow', 1.8, 10, 14, g_ray)
piece('reflect', 'glow', 2.0, 7.0, 18, g_reflect, (.5, 0), flat=True)
piece('shadow', 'shade', 2.0, 1.0, 40, s_shadow, (.5, .5), flat=True)

for base, k in (('sunflower_a', 3), ('sunflower_b', 2), ('flowers', 3), ('tuft', 3), ('tuft_fern', 2), ('bush', 2), ('pine_a', 2), ('pine_b', 2),
                ('pine_c', 2), ('rock', 2), ('fern', 2), ('reeds', 2), ('mushroom', 2)):
    variants(base, k)

NOBOIL = {'glow', 'shade'}


# ---- tiled textures (ground and rails) ----------------------------------------------------
def periodic(rng, n, cells):
    g = rng.random((cells, cells)).astype(np.float32)
    big = Image.fromarray((np.tile(g, (3, 3)) * 255).astype(np.uint8)).resize((n * 3, n * 3), Image.BICUBIC)
    return np.asarray(big, np.float32)[n:2 * n, n:2 * n] / 255 - .5


def ground_tile(path):
    """the ground, painted the way an illustrator does a meadow: a calm wash with a few flat darker and warmer patches,
    grass tufts gathered in drifts (most of the ground is left quiet), flowers and pebbles in little groups. Tiles seamlessly."""
    from PIL import ImageDraw
    import random
    N = 1024; K = 2; M = N * K; rng = np.random.default_rng(5); r = random.Random(5)
    n1, n2, n3 = periodic(rng, N, 5), periodic(rng, N, 11), periodic(rng, N, 29)
    sm = paint.smoothstep
    dark = sm(.06, .1, n1 + .4 * n2)                                    # flat darker drifts
    warm = sm(.1, .14, -n1 + .45 * n3) * (1 - dark)                     # sunlit straw-coloured patches
    rim = np.clip(dark - paint.fblur(dark, 2), 0, 1) + np.clip(warm - paint.fblur(warm, 2), 0, 1) * .6
    base = paint.C('#a3c882')[None, None, :] * (1 + .025 * n3[..., None])
    rgb = base + (paint.C('#88b46c') - base) * dark[..., None] * .8 + (paint.C('#c4c987') - base) * warm[..., None] * .6
    rgb = rgb * (1 - .07 * rim[..., None]) * (1 + rng.normal(0, .012, (N, N, 1)))
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).resize((M, M), Image.BICUBIC).convert('RGBA')
    d = ImageDraw.Draw(im)
    drift = lambda x, y: float(dark[int(y / K) % N, int(x / K) % N]) * .7 + float(sm(.0, .2, n2[int(y / K) % N, int(x / K) % N])) * .5

    def wrap(x, y, R, fn):                                              # draw again across the tile edge so it tiles
        for ox in ((-M, 0, M) if x < R or x > M - R else (0,)):
            for oy in ((-M, 0, M) if y < R or y > M - R else (0,)): fn(x + ox, y + oy)

    def tuft(X, Y, h, cols):
        nb = r.randint(3, 6); lean = r.uniform(-.35, .35)
        for b in range(nb):
            a2 = lean + (b - (nb - 1) / 2) * r.uniform(.2, .34); L = h * r.uniform(.6, 1.0)
            tip = (X + math.sin(a2) * L, Y - math.cos(a2) * L); ctl = (X + math.sin(a2 * .3) * L * .5, Y - math.cos(a2 * .3) * L * .55)
            col = cols[0] if a2 > .05 else cols[1] if a2 > -.15 else cols[2]                    # lit blades lean toward the light
            paint.taper(d, paint.qcurve((X + (b - nb / 2) * 1.6, Y), ctl, tip, 6), 3.4, .8, fill=col)
    placed = 0
    while placed < 1100:                                                # tufts: only where a drift is
        x, y = r.uniform(0, M), r.uniform(0, M)
        if r.random() > drift(x, y) ** 1.6: continue
        placed += 1; h = r.uniform(12, 26)
        wrap(x, y, 40, lambda X, Y: tuft(X, Y, h, ((74, 116, 64, 255), (96, 140, 76, 255), (176, 206, 132, 255))))
    for _ in range(70):                                                 # clover, in small groups
        cx, cy = r.uniform(0, M), r.uniform(0, M)
        for _ in range(r.randint(2, 5)):
            x, y = cx + r.gauss(0, 14), cy + r.gauss(0, 9); col = r.choice([(112, 156, 86, 255), (128, 170, 94, 255)])
            wrap(x, y, 30, lambda X, Y: [d.ellipse([X + dx - 5, Y + dy - 4, X + dx + 5, Y + dy + 4], fill=col) for dx, dy in ((-4, 0), (4, 0), (0, -4))])
    for _ in range(12):                                                 # flowers: a few little groups, not a sprinkle
        cx, cy = r.uniform(0, M), r.uniform(0, M); col = r.choice([(255, 255, 255, 255), (246, 213, 92, 255), (242, 143, 168, 255)])
        for _ in range(r.randint(3, 7)):
            x, y = cx + r.gauss(0, 22), cy + r.gauss(0, 12); rr = r.uniform(3, 4.5)
            wrap(x, y, 40, lambda X, Y: [d.ellipse([X - rr + dx, Y - rr + dy, X + rr + dx, Y + rr + dy], fill=col) for dx, dy in ((-rr, 0), (rr, 0), (0, -rr), (0, rr))])
            wrap(x, y, 40, lambda X, Y: d.ellipse([X - 2.5, Y - 2.5, X + 2.5, Y + 2.5], fill=(232, 170, 50, 255)))
    for _ in range(10):                                                 # pebbles
        cx, cy = r.uniform(0, M), r.uniform(0, M)
        for _ in range(r.randint(1, 4)):
            x, y = cx + r.gauss(0, 10), cy + r.gauss(0, 6); rr = r.uniform(3.5, 7)
            wrap(x, y, 30, lambda X, Y: (d.ellipse([X - rr, Y - rr * .7, X + rr, Y + rr * .7], fill=(150, 142, 128, 255)),
                                         d.ellipse([X - rr * .9, Y - rr * .75, X + rr * .6, Y + rr * .3], fill=(196, 190, 176, 255))))
    im.convert('RGB').resize((N, N), Image.LANCZOS).save(path)


def rails_tile(path):
    from PIL import ImageDraw
    import random
    W, H = 512, 128; rng = np.random.default_rng(9); r = random.Random(9)
    gravel = paint.C('#b9ac98')[None, None, :] * (1 + .1 * rng.normal(0, 1, (H, W, 1)))
    edge = periodic(rng, W, 16)[:H] * 18
    yy = np.arange(H)[:, None]
    a = ((yy > 8 + edge) & (yy < H - 8 - edge)).astype(np.float32)
    im = Image.fromarray((np.clip(np.concatenate([gravel, a[..., None]], -1), 0, 1) * 255).astype(np.uint8), 'RGBA').resize((W * SS, H * SS), Image.NEAREST)
    d = ImageDraw.Draw(im); ink = (44, 37, 33, 255)
    for _ in range(220):
        x, y = r.uniform(0, W) * SS, r.uniform(14, H - 14) * SS; rr = r.uniform(1.2, 2.6) * SS
        d.ellipse([x - rr, y - rr * .7, x + rr, y + rr * .7], fill=r.choice([(150, 140, 126, 255), (200, 192, 178, 255), (128, 120, 110, 255)]))
    for i in range(8):
        x = (i * 64 + 20) * SS
        d.rectangle([x + 3 * SS, 22 * SS, x + 25 * SS, 110 * SS], fill=(80, 60, 46, 140))          # sleeper shadow
        d.rectangle([x, 20 * SS, x + 22 * SS, 108 * SS], fill=(122, 82, 54, 255), outline=ink, width=SS * 2)
        for k in range(3):
            gx = x + (5 + k * 6) * SS; d.line([(gx, 24 * SS), (gx + r.uniform(-2, 2) * SS, 104 * SS)], fill=(92, 60, 38, 255), width=SS)
        for y in (38, 90): d.ellipse([x + 8 * SS, (y - 9) * SS, x + 14 * SS, (y - 3) * SS], fill=(90, 88, 96, 255))
    for y in (38, 90):
        d.rectangle([0, (y - 4) * SS, W * SS, (y + 4) * SS], fill=(111, 108, 116, 255), outline=ink, width=SS * 2)
        d.line([(0, (y - 2) * SS), (W * SS, (y - 2) * SS)], fill=(205, 202, 212, 255), width=SS * 2)
        d.line([(0, (y + 3) * SS), (W * SS, (y + 3) * SS)], fill=(70, 66, 74, 255), width=SS)
    im.resize((W, H), Image.LANCZOS).save(path)


def grain(path):
    rng = np.random.default_rng(3); n = rng.normal(128, 26, (256, 256)).clip(0, 255).astype(np.uint8)
    Image.fromarray(n, 'L').save(path)


# ---- run: draw, pack, save ------------------------------------------------------------------
def pack(items, pad=8):
    for AW, AH in ((1024, 1024), (2048, 1024), (2048, 2048), (4096, 2048), (4096, 4096)):
        x = y = rowh = 0; pos = {}; ok = True
        for it in sorted(items, key=lambda t: -t[1].height):
            w, h = it[1].width + pad * 2, it[1].height + pad * 2
            if x + w > AW: x = 0; y += rowh; rowh = 0
            if y + h > AH or w > AW: ok = False; break
            pos[it[0]] = (x + pad, y + pad); x += w; rowh = max(rowh, h)
        if ok: return AW, AH, pos
    raise SystemExit('atlas too big')


# ---- the minimap: the whole loop as a little round storybook map (shown top-left on the page) -------------
MAP = dict(size=4.0, ring=1.25, flag=1.47, stations=(.13, .27, .48, .73, .9125))     # main.js reads the same numbers (MINIMAP)


def d_minimap(p):
    r = p.r; c = p.w / 2; RT = MAP['ring']
    on = lambda f, R: (c + R * math.sin(tau * f), c + R * math.cos(tau * f))         # f = 0 at the top, clockwise
    p.shape(p.ell(c, c, 1.95, 1.95, n=60, wob=.003), '#f3e6c4', smooth=True, w=.05, form=None)
    p.line(arc(c, c, 1.86, 1.86, 0, tau, 90), w=.016, a=.45)                           # double border, like a printed map
    land = p.ell(c, c, 1.76, 1.76, n=60, wob=.008, lumps=11, la=.025)
    p.shape(land, '#b7d290', smooth=True, w=.03, ia=.55, fk=.35)
    p.tex(land, 'grass', col='#7aa35e', a=.35, sp=.1, smooth=True, w=.008, dens=.3)
    # water: the river comes in from the mountains, under the bridge and into Lantern Lake
    lx, ly = on(.868, .86)
    river = [on(.652, 1.86), on(.66, 1.55), on(.667, RT), on(.69, 1.0), on(.75, .86), on(.81, .84), (lx, ly)]
    p.line(river, w=.13, col='#3f5f80', a=.6); p.line(river, w=.095, col='#79a9d2')
    lake = p.ell(lx, ly, .34, .25, n=26, wob=.05)
    p.shape(lake, '#6f9fc8', smooth=True, w=.025, fk=.5); p.tex(lake, 'ripple', col='#e8f2fb', a=.7, sp=.07, w=.007, smooth=True)
    # the track: sleepers, then two rails
    for f in np.arange(0, 1, 1 / 96):
        p.line([on(f, RT - .075), on(f, RT + .075)], w=.024, col='#7a5236', smooth=False, a=.9)
    for dr in (-.04, .04):
        p.shape([on(f, RT + dr) for f in np.linspace(0, 1, 140)[:-1]], None, smooth=True, w=.017, inkcol='#5b5257')
    bx, by = on(.667, RT); p.shape(R(bx - .13, by - .09, bx + .13, by + .09), '#a8794e', w=.015, fk=.4)      # the bridge

    def house(x, y, col, roof):
        p.shape(R(x - .08, y, x + .08, y + .12), col, w=.012, fk=.4); p.shape([(x - .11, y + .11), (x + .11, y + .11), (x, y + .22)], roof, w=.012, fk=.4)

    def pine(x, y, k=1.0):
        p.line([(x, y), (x, y + .06 * k)], w=.02, col='#6a4a32')
        for i in range(2): p.shape([(x - .09 * k + i * .02, y + .04 * k + i * .09 * k), (x + .09 * k - i * .02, y + .04 * k + i * .09 * k), (x, y + .2 * k + i * .07 * k)], '#3f6f4c', w=.011, fk=.5)

    def tree(x, y):
        p.line([(x, y), (x, y + .08)], w=.02, col='#6a4a32'); p.blob(x, y + .14, .08, .07, '#6fa25a', w=.011, fk=.5)
    # 0.00-0.20 village and station
    for f, rad, col, roof in ((.05, 1.5, '#efe2c4', '#4a4466'), (.075, 1.58, '#cfe0ef', '#8a4a32'), (.19, 1.52, '#f1e4c8', '#c4553f')): house(*on(f, rad), col, roof)
    sx, sy = on(.158, 1.47); p.shape(R(sx - .15, sy, sx + .15, sy + .11), '#efe2c4', w=.012, fk=.4); p.shape(R(sx - .18, sy + .1, sx + .18, sy + .16), '#c4553f', w=.012, fk=.4)
    for f in (.1, .21): tree(*on(f, 1.62))
    tree(*on(.09, .98)); house(*on(.12, 1.0), '#efe2c4', '#c4553f')
    # 0.20-0.40 sunflower fields, barn, windmill
    for _ in range(26):
        f = r.uniform(.22, .4); x, y = on(f, r.choice([r.uniform(.92, 1.08), r.uniform(1.42, 1.6)]))
        p.blob(x, y, .035, .035, '#f2b632', w=.008, form=None); p.blob(x, y, .014, .014, '#6a3f20', ink=False, form=None)
    bx, by = on(.255, 1.62); p.shape(R(bx - .12, by, bx + .12, by + .13), '#c0392b', w=.013, fk=.4); p.shape([(bx - .14, by + .12), (bx + .14, by + .12), (bx, by + .22)], '#4a4448', w=.013, fk=.4)
    wx, wy = on(.318, 1.58); p.shape([(wx - .06, wy), (wx + .06, wy), (wx + .03, wy + .26), (wx - .03, wy + .26)], '#f4efe6', w=.012, fk=.4)
    for a in (0.5, 2.07, 3.64, 5.21): p.line([(wx, wy + .26), (wx + math.cos(a) * .17, wy + .26 + math.sin(a) * .17)], w=.022, col='#e9e0cf')
    p.blob(wx, wy + .26, .025, .025, '#7a5236', w=.008, form=None)
    # 0.40-0.60 pine forest, both sides of the line
    for f in np.linspace(.405, .595, 10):
        pine(*on(f + r.uniform(-.006, .006), 1.47 + r.uniform(0, .17)), r.uniform(.85, 1.1))
        pine(*on(f + .009, .92 + r.uniform(-.04, .08)), r.uniform(.75, .95))
    # 0.60-0.78 river valley: mountains behind
    for f in np.linspace(.6, .77, 5):
        x, y = on(f, 1.56); h = r.uniform(.24, .32)
        p.shape([(x - .17, y - .06), (x + .17, y - .06), (x, y + h)], '#a9aecf', w=.012, fk=.5)
        p.shape([(x - .055, y + h - .09), (x + .055, y + h - .09), (x, y + h)], '#f6f4ef', ink=False, form=None)
    for f in (.715, .745): tree(*on(f, 1.0))
    # 0.78-0.94 Lantern Lake: cottage, dock, lighthouse on its rock
    house(*on(.8, 1.5), '#cfc6b6', '#b89058')
    hx, hy = lx + .06, ly - .02; p.blob(hx, hy, .07, .035, '#8a8790', w=.01, fk=.4)
    for k in range(4): p.shape(R(hx - .035 + k * .002, hy + k * .07, hx + .035 - k * .002, hy + (k + 1) * .07), '#d8483a' if k % 2 == 0 else '#f4efe6', w=.009, form=None)
    p.blob(hx, hy + .31, .03, .03, '#ffd36b', w=.008, form=None)
    for f in (.83, .9): pine(*on(f, 1.55), .9)
    # 0.94-1.00 the tunnel hill over the line at the top
    tx, ty = on(0, RT); p.shape(p.ell(tx, ty + .02, .4, .26, n=26, wob=.02), '#86b468', smooth=True, w=.022, fk=.6)
    for f in (-.045, .045):
        x, y = on(f, RT); p.shape([(x - .06, y - .03)] + arc(x, y - .03, .06, .07, math.pi, 0, 8) + [(x + .06, y - .03)], '#211b20', w=.01, form=None)
    p.blob(tx - .14, ty + .2, .07, .05, '#5f8f4e', w=.01, fk=.5); p.blob(tx + .16, ty + .19, .08, .055, '#5f8f4e', w=.01, fk=.5)
    # the stations: little sign posts just outside the rails
    for f in MAP['stations']:
        x, y = on(f, MAP['flag'])
        p.line([(x, y - .06), (x, y + .1)], w=.018, col='#6a4a32')
        p.shape(R(x - .07, y + .08, x + .07, y + .16), '#e9d5a8', w=.011, fk=.3)
    # the middle: a paper roundel for the clock and the day (written by the page)
    p.shape(p.ell(c, c, .5, .5, n=40, wob=.004), '#f8efd8', smooth=True, w=.03, form=None)
    p.line(arc(c, c, .44, .44, 0, tau, 50), w=.012, a=.35)


def minimap(out_dir, train_atlas, train_rect):
    pad = Pad(MAP['size'], MAP['size'], 110, 4242, 0, warp=0.0); d_minimap(pad); pad.finish().save(os.path.join(out_dir, 'minimap.png'))
    x, y, w, h = train_rect                                              # the little engine that rides around the map
    eng = Image.open(train_atlas).crop((x, y, x + w, y + h)); eng.resize((96, round(96 * h / w)), Image.LANCZOS).save(os.path.join(out_dir, 'mm_train.png'))


def warped_windows():
    """window positions moved through each house's own hand warp, so the glows sit exactly on the painted windows"""
    out = {}
    for name, wins in WINDOWS.items():
        pc = next(p for p in PIECES if p['name'] == name)
        pad = Pad(pc['w'], pc['h'], 4, zlib.crc32(name.encode()), 0, warp=pc['warp'], detail=pc['detail'])
        res = []
        for wx, wy, *g in wins:
            X, Y = pad.P(wx + pc['w'] / 2, wy)
            res.append([X / pad.S - pc['w'] / 2, pc['h'] - Y / pad.S] + list(g))
        out[name] = res
    return out


def draw(pc, v):
    pad = Pad(pc['w'], pc['h'], pc['ppu'], zlib.crc32(pc['name'].encode()), v, warp=pc['warp'], detail=pc['detail']); pc['fn'](pad); return pad.finish()


def preview(names, path):
    """paint a few pieces onto a paper sheet, for checking art without a full build"""
    ims = [draw(pc, 0) for pc in PIECES if pc['name'] in names]
    W = sum(im.width for im in ims) + 30 * (len(ims) + 1); H = max(im.height for im in ims) + 60
    sheet = Image.new('RGBA', (W, H), (246, 236, 214, 255)); x = 30
    for im in ims: sheet.alpha_composite(im, (x, H - 30 - im.height)); x += im.width + 30
    sheet.convert('RGB').save(path); print('preview', path, sheet.size)


def main():
    if '--only' in sys.argv:
        names = sys.argv[sys.argv.index('--only') + 1].split(',')
        preview(names, sys.argv[sys.argv.index('--sheet') + 1]); return
    manifest = {'atlases': {}, 'pieces': {}}
    by_atlas = {}
    for pc in PIECES:
        imgs = [draw(pc, v) for v in ([0] if pc['atlas'] in NOBOIL else [0, 1])]
        by_atlas.setdefault(pc['atlas'], []).append((pc['name'], imgs[0], imgs, pc))
        print('drew', pc['name'], imgs[0].size, flush=True)
    for atlas, items in by_atlas.items():
        AW, AH, pos = pack([(n, im) for n, im, _, _ in items])
        nvar = len(items[0][2])
        sheets = [Image.new('RGBA', (AW, AH), (0, 0, 0, 0)) for _ in range(nvar)]
        for n, im, imgs, pc in items:
            x, y = pos[n]
            for k, sh in enumerate(sheets):
                src = imgs[k]
                ext = Image.new('RGBA', (src.width + 12, src.height + 12)); ext.paste(src.resize((src.width + 12, src.height + 12)), (0, 0))
                ext.putalpha(0); ext.paste(src, (6, 6)); sh.paste(ext, (x - 6, y - 6))
            manifest['pieces'][n] = dict(atlas=atlas, rect=[x, y, im.width, im.height], size=[pc['w'], pc['h']], pivot=list(pc['pivot']), flat=pc['flat'])
        for k, sh in enumerate(sheets): sh.save(os.path.join(OUT, f'atlas_{atlas}_{"ab"[k]}.png'))
        manifest['atlases'][atlas] = dict(size=[AW, AH], boil=nvar == 2)
        print('atlas', atlas, AW, AH, flush=True)
    minimap(OUT, os.path.join(OUT, 'atlas_train_a.png'), manifest['pieces']['engine']['rect'])
    ground_tile(os.path.join(OUT, 'ground.png')); rails_tile(os.path.join(OUT, 'rails.png')); grain(os.path.join(OUT, 'grain.png'))
    manifest['windows'] = warped_windows()
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
