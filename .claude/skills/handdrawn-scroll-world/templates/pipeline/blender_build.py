"""
Step 2 of the pipeline: the Blender step (run headless).
- builds every drawing as a flat "cardboard cut-out" quad, UV-mapped into its atlas
- moves each quad's origin to its pivot (hip for legs, hub for windmill blades, ...)
- places everything from spec.py, with parent/child groups for the puppets
- draws the camera path as a Bezier curve and exports its points (same idea as
  Andrew Woan's curve_to_points.py add-on: Blender Z-up -> three.js Y-up = [x, z, -y])
- exports world.glb + actors.glb (geometry only, materials keep their names; the page
  puts the KTX2 textures on them) and saves world.blend so you can open it and edit by hand
- renders a few preview frames so you can check the layout without the website

usage: blender -b --factory-startup -t 2 --python blender_build.py -- <pipeline_dir> <site_assets_dir> [--no-render]
"""
import bpy, json, math, os, sys

argv = sys.argv[sys.argv.index('--') + 1:]
PIPE, SITE = argv[0], argv[1]
RENDER = '--no-render' not in argv
OUT = os.path.join(PIPE, 'out')
sys.path.insert(0, PIPE)
import spec

man = json.load(open(os.path.join(OUT, 'manifest.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def to_bl(x, y, z): return (x, -z, y)          # three.js -> Blender
def to_three(v): return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


# ---------- materials: one per atlas (named like the atlas), plus tiled ground and rails
def make_mat(name, png, repeat=False, glow=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(png)
    tex.extension = 'REPEAT' if repeat else 'CLIP'
    emit = nt.nodes.new('ShaderNodeEmission'); emit.inputs['Strength'].default_value = 1.0
    nt.links.new(tex.outputs['Color'], emit.inputs['Color'])
    transp = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    if glow:
        nt.links.new(tex.outputs['Alpha'], mix.inputs['Fac'])
    else:                                   # alpha test at 0.5, like the page
        gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = .5
        nt.links.new(tex.outputs['Alpha'], gt.inputs[0]); nt.links.new(gt.outputs[0], mix.inputs['Fac'])
    nt.links.new(transp.outputs[0], mix.inputs[1]); nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m


MATS = {a: make_mat(a, os.path.join(OUT, f'atlas_{a}_a.png'), glow=(a in ('glow', 'shade'))) for a in man['atlases']}
MATS['ground'] = make_mat('ground', os.path.join(OUT, 'ground.png'), repeat=True)
MATS['rails'] = make_mat('rails', os.path.join(OUT, 'rails.png'), repeat=True)


# ---------- one quad mesh per piece, shared by every copy of that piece
MESH = {}
def piece_mesh(name):
    if name in MESH: return MESH[name]
    p = man['pieces'][name]; AW, AH = man['atlases'][p['atlas']]['size']
    w, h = p['size']; fx, fy = p['pivot']
    x0, x1, y0, y1 = -fx * w, (1 - fx) * w, -fy * h, (1 - fy) * h
    if p['flat']: verts = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)]     # lies on the ground, image-top = far
    else:         verts = [(x0, 0, y0), (x1, 0, y0), (x1, 0, y1), (x0, 0, y1)]     # stands up, faces the camera
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [(0, 1, 2, 3)]); me.update()
    rx, ry, rw, rh = p['rect']; e = .5
    u0, u1 = (rx + e) / AW, (rx + rw - e) / AW
    vb, vt = 1 - (ry + rh - e) / AH, 1 - (ry + e) / AH
    uv = me.uv_layers.new(name='UVMap')
    for li, (u, v) in enumerate([(u0, vb), (u1, vb), (u1, vt), (u0, vt)]): uv.data[li].uv = (u, v)
    me.materials.append(MATS[p['atlas']])
    MESH[name] = me; return me


def strip(name, xa, xb, za, zb, y, mat, tile_u, tile_v):
    """a long flat plane with repeating UVs (ground, rails)"""
    verts = [to_bl(xa, y, zb), to_bl(xb, y, zb), to_bl(xb, y, za), to_bl(xa, y, za)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [(0, 1, 2, 3)]); me.update()
    uv = me.uv_layers.new(name='UVMap')
    for li, (u, v) in enumerate([(xa / tile_u, -zb / tile_v), (xb / tile_u, -zb / tile_v), (xb / tile_u, -za / tile_v), (xa / tile_u, -za / tile_v)]):
        uv.data[li].uv = (u, v)
    me.materials.append(MATS[mat]); return me


def build(entries, coll):
    objs = {}
    for e in entries:
        if 'group' in e:
            o = bpy.data.objects.new(e['group'], None); o.empty_display_size = .5
        else:
            o = bpy.data.objects.new(e['name'], piece_mesh(e['piece']))
            o.scale = tuple(e['sc']) if e.get('sc') else (-e['s'] if e['flip'] else e['s'], e['s'], e['s'])
            o.rotation_euler = (0, -e['rz'], 0)
        o.location = to_bl(*e['pos'])
        coll.objects.link(o)
        if e.get('parent'): o.parent = objs[e['parent']]
        objs[o.name] = o
    return objs


cw = bpy.data.collections.new('World'); scene.collection.children.link(cw)
ca = bpy.data.collections.new('Actors'); scene.collection.children.link(ca)
wobjs = build(spec.world(man), cw)
for me, nm in ((strip('ground', 0, spec.L, -30, 30, 0, 'ground', 5, 5), 'ground'),
               (strip('rails', 0, spec.L, -.5, .5, .035, 'rails', 4, 1), 'rails')):
    o = bpy.data.objects.new(nm, me); cw.objects.link(o)
build(spec.actors(), ca)

# ---------- camera path: a Bezier curve through the control points, then sampled
cd = bpy.data.curves.new('camera_path', 'CURVE'); cd.dimensions = '3D'; cd.resolution_u = 14
sp = cd.splines.new('BEZIER'); sp.bezier_points.add(len(spec.CAM) - 1)
for bp, (x, y, z) in zip(sp.bezier_points, spec.CAM):
    bp.co = to_bl(x, y, z); bp.handle_left_type = bp.handle_right_type = 'AUTO'
cam_curve = bpy.data.objects.new('camera_path', cd); scene.collection.objects.link(cam_curve)
dg = bpy.context.evaluated_depsgraph_get()
ev = cam_curve.evaluated_get(dg); m = ev.to_mesh()
pts = [to_three(v.co) for v in m.vertices]; ev.to_mesh_clear()
json.dump({'L': spec.L, 'points': pts, 'signs': spec.SIGNS}, open(os.path.join(SITE, 'camera_path.json'), 'w'))
print('camera path points:', len(pts))


# ---------- export
def export(coll, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in coll.all_objects: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_image_format='NONE',
                              export_materials='EXPORT', export_yup=True, export_normals=False, export_animations=False,
                              export_cameras=False, export_lights=False, export_extras=False)
    print('exported', path, os.path.getsize(path), 'bytes')


export(cw, os.path.join(SITE, 'world.glb'))
export(ca, os.path.join(SITE, 'actors.glb'))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'world.blend'), relative_remap=True)

# ---------- preview renders from a few points on the camera path
if RENDER:
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'BLENDER_WORKBENCH'):
        try: scene.render.engine = eng; break
        except TypeError: pass
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('sky'); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (.62, .78, .92, 1); scene.world = w
    try: scene.eevee.taa_render_samples = 4
    except Exception: pass
    camd = bpy.data.cameras.new('cam'); camd.sensor_fit = 'VERTICAL'; camd.angle_y = math.radians(35)
    cam = bpy.data.objects.new('preview_cam', camd); scene.collection.objects.link(cam); scene.camera = cam
    for f in (0.03, 0.31, 0.62):
        p = pts[int(f * (len(pts) - 1))]
        cam.location = to_bl(*p); cam.rotation_euler = (math.pi / 2 - 0.13, 0, 0)
        scene.render.filepath = os.path.join(OUT, f'preview_{int(f * 100):02d}.png')
        bpy.ops.render.render(write_still=True)
        print('rendered', scene.render.filepath, 'with', scene.render.engine)
