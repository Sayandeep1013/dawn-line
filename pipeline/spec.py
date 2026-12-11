"""
The world layout: where every drawing stands. Coordinates are three.js style:
x = along the track (one lap = L units), y = up, z = toward the camera.
The rails run along z = 0. Negative z is behind the track, positive z is in front of it.
Blender reads this file and builds the scene from it (blender_build.py).

The story beats these places serve are in CLAUDE.md (story bible) and site/main.js (TIMELINE).
The camera is at x = 3 + 120 * f, so a place at x is centred on screen at f = (x - 3) / 120.
"""
import random
from collections import Counter

L = 120.0                     # one lap of the world, in units

# Camera path control points, one every tenth of the lap. Last = first + L, so laps join.
CAM = [(3 + 12 * i, y, z) for i, (y, z) in enumerate([
    (3.1, 11.5),   # 0.0  dawn, the train leaves the tunnel
    (3.0, 11.0),   # 0.1  village, Pip on the platform
    (3.6, 12.0),   # 0.2  fields begin
    (4.2, 13.2),   # 0.3  windmill
    (2.9, 10.6),   # 0.4  into the forest
    (2.7, 10.2),   # 0.5  deer
    (3.8, 13.0),   # 0.6  river valley opens up
    (4.6, 14.2),   # 0.7  bridge, sunset
    (4.3, 13.8),   # 0.8  dusk at the lake
    (3.9, 13.0),   # 0.9  lighthouse, contact
    (3.1, 11.5),   # 1.0  back into the tunnel (same as 0.0, shifted by L)
])]

SIGNS = ['sign_hello', 'sign_p1', 'sign_p2', 'sign_p3', 'sign_skills', 'sign_journey', 'sign_contact']
STATION_X, STATION_Z = 19.0, -1.7
LIGHTHOUSE = (106.5, -12.8)          # on a rocky islet in the lake; its lamp is 6.5 units up
SHADOWLESS = {'bridge', 'bridge_deck', 'bridge_beam', 'tunnel_dark', 'hill_tunnel', 'tunnel_jamb_l', 'tunnel_jamb_r', 'hills_back', 'mountains', 'shore', 'forest_back', 'field_rows', 'lighthouse', 'tuft', 'tuft_fern', 'dock'}


def world(man):
    windows, sizes = man['windows'], man['pieces']
    r = random.Random(7); out = []; n = Counter()

    VARIED = ('sunflower_a', 'sunflower_b', 'flowers', 'tuft', 'tuft_fern', 'bush', 'pine_a', 'pine_b', 'pine_c', 'rock', 'fern', 'reeds', 'mushroom')
    LEAN = {'sunflower_a': .07, 'sunflower_b': .08, 'flowers': .05, 'tuft': .06, 'tuft_fern': .06, 'reeds': .07, 'fern': .04, 'pine_a': .025, 'pine_b': .025, 'pine_c': .02}

    def put(piece, x, y=0.0, z=0.0, s=1.0, flip=False, rz=0.0, name=None, parent=None, sc=None):
        if piece in VARIED and name is None:          # no two plants alike: a random hand-drawn variant, leaning its own way
            rz = rz or r.uniform(-1, 1) * LEAN.get(piece, 0)
            piece = r.choice([k for k in sizes if k == piece or k.startswith(piece + '_v')])
        n[piece] += 1; nm = name or f'{piece}_{n[piece]}'
        out.append(dict(piece=piece, name=nm, pos=[x, y, z], s=s, flip=flip, rz=rz, parent=parent, sc=sc)); return nm

    def group(name, x, y=0.0, z=0.0, parent=None):
        out.append(dict(group=name, pos=[x, y, z], parent=parent)); return name

    def glows(kind, x, z, s=1.0, prefix=None):
        for k, (wx, wy, *g) in enumerate(windows[kind]):
            put('glow_window', x + wx * s, wy * s, z + 0.04, s=s * (g[0] if g else 1), name=f'{prefix}_{k}' if prefix else None)

    # --- backdrops (far away) and the tunnel hill that hides the loop seam
    for i, x in enumerate((12, 33, 54, 75)): put('hills_back', x, 0, -15 - i * .05, flip=i % 2 == 1)   # ends taper and overlap by 5
    put('mountains', 86, 0, -17.5)
    put('shore', 109, 0, -16.0)
    # The train drives in BETWEEN the layers of each mouth: the hill and the inner pillar stand in front of the track,
    # the outer pillar (the jamb, the far side of the portal) stands behind it, just past the far rail (z -.2).
    # In front: past Pip's lantern (z .13). The layers stay close in z so parallax between them stays small.
    put('tunnel_dark', 0, 0, -0.3)                      # the barrel seen through the arches, behind everything else
    put('tunnel_jamb_l', -5.25, 0, -0.24, name='tunnel_jamb_l')     # hill pad x 0..1.5 (the hill pad starts at -6)
    put('tunnel_jamb_r', 5.25, 0, -0.24, name='tunnel_jamb_r')      # hill pad x 10.5..12
    put('hill_tunnel', 0, 0, 0.17, name='hill_tunnel')

    # --- 0.00-0.20  Dawn Village: the bakery is already lit, Pip waits on the platform (Hello)
    put('house_c', 6.4, 0, -7.4); glows('house_c', 6.4, -7.4)
    put('house_b', 10.0, 0, -4.6); glows('house_b', 10.0, -4.6)
    put('tree_round', 12.6, 0, -6.8)
    put('sign_hello', 15.2, 0, -1.3, name='sign_hello')        # clear of the minimap (top-left) at the Hello stop
    put('station', STATION_X, 0, STATION_Z, name='station'); glows('station', STATION_X, STATION_Z)
    group('pip_bench', STATION_X - .78, .84, STATION_Z + .2)
    put('tree_round_b', 23.2, 0, -7.8)
    put('house_a', 25.0, 0, -5.2); glows('house_a', 25.0, -5.2)
    for x in (11.4, 23.6):
        put('lamppost', x, 0, 1.5); put('glow_round', x, 2.47, 1.54, s=.8)
    for x in (8.5, 11.0, 13.5, 21.0, 23.5): put('fence', x, 0, 4.6, s=.8)
    for _ in range(10): put('flowers', r.uniform(7, 26), 0, r.uniform(3.2, 4.6))
    for _ in range(6): put('bush', r.uniform(7, 26), 0, r.uniform(-3.4, -2.4), flip=r.random() < .5)

    # --- 0.20-0.40  Sunflower fields + windmill: the lantern drinks the sun (Projects)
    put('barn', 30.4, 0, -8.0)
    put('windmill_tower', 38.2, 0, -6.0)
    put('windmill_blades', 38.2, 4.33, -5.92, name='windmill_blades')
    put('field_rows', 31, 0, -3.4); put('field_rows', 42, 0, -3.6)
    put('haystack', 33.8, 0, -2.7); put('haystack', 45.2, 0, -3.1, flip=True)
    put('scarecrow', 43.8, 0, -2.2)
    put('sign_p1', 29.4, 0, -1.3, name='sign_p1')
    put('sign_p2', 35.6, 0, -1.3, name='sign_p2')
    put('sign_p3', 41.8, 0, -1.3, name='sign_p3')
    x = 26.0
    while x < 48:
        put('sunflower_a', x, 0, r.uniform(-2.9, -1.9), s=r.uniform(.85, 1.1), flip=r.random() < .5); x += r.uniform(.45, .75)
    for _ in range(12): put('sunflower_b', r.uniform(26, 48), 0, r.uniform(1.8, 4.2), s=r.uniform(.6, .8), flip=r.random() < .5)

    # --- 0.40-0.60  Pine forest: sunbeams, and the deer that races the train (Skills)
    put('forest_back', 61, 0, -11)
    for _ in range(26):
        put(r.choice(['pine_a', 'pine_b', 'pine_c']), r.uniform(49, 73), 0, r.uniform(-9.5, -2.6), s=r.uniform(.85, 1.2), flip=r.random() < .5)
    for x in (50.2, 72.0): put('pine_c', x, 0, 4.2, s=1.05)
    for i, x in enumerate((51.5, 54.8, 58.0, 62.6, 65.4, 69.0, 71.2)):
        put('ray', x, 0, r.uniform(-6.5, -3.0), s=r.uniform(.8, 1.15), rz=.32, name=f'ray_{i}')
    put('sign_skills', 60.6, 0, -1.3, name='sign_skills')
    for _ in range(7): put('mushroom', r.uniform(50, 72), 0, r.uniform(1.4, 3.8))
    for _ in range(8): put('fern', r.uniform(50, 72), 0, r.uniform(1.4, 4.4), flip=r.random() < .5)
    put('rock', 57.0, 0, 3.6); put('rock', 68.5, 0, -2.6, flip=True)
    put('log', 61.2, 0, 2.75, name='deer_log')
    put('shadow', 54.0, .013, 2.5, name='deer_shadow', sc=[.8, .45, 1])
    group('deer', 54.0, 0, 2.6)
    put('deer_leg_far', -0.38 + .06, .68, -0.02, name='deer_leg_fb', parent='deer')
    put('deer_leg_far', 0.25 + .06, .68, -0.02, name='deer_leg_ff', parent='deer')
    put('deer_body', 0, 0, 0, name='deer_body', parent='deer')
    put('deer_leg', -0.38, .68, 0.02, name='deer_leg_nb', parent='deer')
    put('deer_leg', 0.25, .68, 0.02, name='deer_leg_nf', parent='deer')

    # --- 0.60-0.78  River valley + bridge at golden hour (Journey)
    put('river', 83, 0.015, -3.0)
    put('bridge_deck', 83, .025, -0.25)              # planks under the track, above the water (river .015, rails .035)
    put('bridge_beam', 83, 0, 0.47)                  # the front face: beam, piles in the water, stone abutments; its shadow lies in front
    put('bridge', 83, 0, 0.4)                        # railings stand on the deck
    put('bridge', 83, 0, -1.0, flip=True)            # the far railing
    for x in (79.4, 86.6):
        for z in (1.6, 3.2, 4.8): put('reeds', x + r.uniform(-.3, .3), 0, z, flip=r.random() < .5)
    put('rowboat', 83.4, 0, -7.5, name='rowboat')
    put('fish', 83.0, -1, 3.7, name='fish')
    put('splash', 83.0, -1, 3.72, name='splash')
    for x, z in ((74.0, -4.2), (76.6, -6.4), (95.0, -5.0)): put('pine_b', x, 0, z, s=1.1)
    for x, z in ((90.0, -4.6), (93.4, -6.6)): put('tree_round', x, 0, z, flip=x > 92)
    put('sign_journey', 90.6, 0, -1.3, name='sign_journey')
    put('rock', 77.5, 0, 2.6); put('bush', 88.5, 0, 3.0)

    # --- 0.78-0.94  Lantern Lake at night: the dark lighthouse, the lost boat, Pip's spark (Contact)
    lx, lz = LIGHTHOUSE
    put('lake', 107, 0.012, -8.6)
    put('lighthouse', lx, 0, lz, name='lighthouse')
    put('glow_round', lx, 6.5, lz + .06, s=1.7, name='lh_glow')
    put('reflect', lx, 0.02, lz + .5, s=1.0, name='lh_reflect')
    put('beam', lx, 6.5, lz + .1, name='beam')
    put('cottage', 99.4, 0, -2.6); glows('cottage', 99.4, -2.6)
    put('dock', 103.6, 0, -3.0); put('glow_round', 103.6 + 1.66, 1.71, -2.96, s=.55)
    group('sailboat', 115.5, 0, -10.5)
    put('sailboat', 0, 0, 0, name='sailboat_hull', parent='sailboat')
    put('glow_round', -.25, 1.24, .05, s=.5, name='boatlamp', parent='sailboat')
    put('rock', 110.4, 0, -2.6)
    for x in (97.5, 115.8, 117.8): put('reeds', x, 0, -2.3)
    put('sign_contact', 112.5, 0, -1.3, name='sign_contact')
    put('lamppost', 110.2, 0, 1.5); put('glow_round', 110.2, 2.47, 1.54, s=.8)
    for x, z in ((96.6, -3.4), (119.0, -3.6)): put('pine_a', x, 0, z)
    for i in range(18):
        put('firefly', r.uniform(96, 111), r.uniform(.5, 2.4), r.uniform(1.0, 4.6), name=f'firefly_{i}')
    for _ in range(6): put('flowers', r.uniform(97, 119), 0, r.uniform(3.0, 4.6))

    # --- foreground tufts all along the line: the closest layer, for depth
    x = 6.0
    while x < 116:
        put(r.choice(['tuft', 'tuft', 'tuft_fern']), x, 0, r.uniform(5.4, 7.2), s=r.uniform(.9, 1.35), flip=r.random() < .5)
        x += r.uniform(2.5, 5.5)

    # --- pass 2 in the world: a soft contact shadow under everything that stands on the ground
    for e in list(out):
        if 'piece' not in e or e.get('parent') or e['piece'].split('_v')[0] in SHADOWLESS: continue
        pc = sizes[e['piece']]
        if pc['flat'] or pc['atlas'] in ('glow', 'shade') or abs(e['pos'][1]) > .05 or pc['pivot'] != [.5, 0]: continue
        w = pc['size'][0] * e['s']; depth = min(max(w * .32, .35), 1.8)
        out.append(dict(piece='shadow', name=f"sh_{e['name']}", pos=[e['pos'][0] + w * .06, .011, e['pos'][2] - depth * .15],
                        s=1.0, flip=False, rz=0.0, parent=None, sc=[w * .58, depth, 1]))
    return out


def actors():
    out = []

    def put(piece, x, y=0.0, z=0.0, s=1.0, name=None, parent=None):
        out.append(dict(piece=piece, name=name or piece, pos=[x, y, z], s=s, flip=False, rz=0.0, parent=parent, sc=None))

    def group(name, x, y=0.0, z=0.0, parent=None): out.append(dict(group=name, pos=[x, y, z], parent=parent))

    # the train: engine centre at x = 0, wagons behind it (towards -x)
    group('train', 0, 0, 0)
    put('engine', 0, 0, 0, parent='train')
    put('wheel_big', -0.25, .45, .02, name='wheel_b1', parent='train')
    put('wheel_big', 0.75, .45, .02, name='wheel_b2', parent='train')
    put('wheel_small', 1.35, .3, .02, name='wheel_s1', parent='train')
    put('wheel_small', -1.1, .3, .02, name='wheel_s2', parent='train')
    put('rod', 0.25, .45, .04, parent='train')
    put('conductor', -1.1, 1.42, .03, parent='train')
    put('arm', -0.85, 1.6, .035, parent='train')
    put('glow_round', 1.66, 2.03, .07, s=.55, name='headlamp', parent='train')
    for k, wx in ((1, -3.15), (2, -5.75)):
        group(f'wagon{k}', wx, 0, 0, parent='train')
        for c in ('crates', 'sunflowers', 'logs', 'fish', 'lanterns'):
            put('cargo_' + c, 0, .5, -.02, name=f'wagon{k}_{c}', parent=f'wagon{k}')
        put('wagon', 0, 0, 0, name=f'wagon{k}_body', parent=f'wagon{k}')
        put('wheel_small', -0.65, .3, .02, name=f'wagon{k}_w1', parent=f'wagon{k}')
        put('wheel_small', 0.65, .3, .02, name=f'wagon{k}_w2', parent=f'wagon{k}')
    group('pip_seat', .78, .96, .08, parent='wagon1')
    # Pip: the page moves her between the bench, the hop and her seat on the train
    group('pip', 0, -40, 0)
    put('pip_tail', -.2, .1, -.01, name='pip_tail', parent='pip')
    put('pip', 0, 0, 0, name='pip_body', parent='pip')
    group('pip_hand', .32, .41, .03, parent='pip')
    put('pip_lantern', 0, 0, 0, name='pip_lantern', parent='pip_hand')
    put('glow_round', 0, -.2, .02, s=.6, name='pip_glow', parent='pip_hand')
    # props the page clones and moves (parked out of sight)
    for i, nm in enumerate(['puff', 'cloud_a', 'cloud_b', 'bird_up', 'bird_down', 'sun', 'moon', 'stars', 'horizon', 'mote']):
        put(nm, i * 6, -60, 0)
    return out
