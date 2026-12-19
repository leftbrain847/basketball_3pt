# Renders the 3-Point Contest backgrounds, rim+net sway layers and ball sprites with Blender (bpy, Cycles).
# Game coords (feet): x lateral, y up, z distance from baseline. Blender: X = x, Y = -z, Z = y (a proper rotation).
#   python3 arena.py OUT_DIR            env: SCALE (1.0 = 900x1948), SAMPLES, ONLY (comma list: bg,layers,ball), RACKS
import bpy, math, random, json, os, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/r'
os.makedirs(OUT, exist_ok=True)
SCALE = float(os.environ.get('SCALE', 1)); SAMPLES = int(os.environ.get('SAMPLES', 64))
ONLY = set(os.environ.get('ONLY', 'bg,layers,ball').split(','))
RACK_IDS = [int(i) for i in os.environ.get('RACKS', '0,1,2,3,4').split(',')]

# Must match index.html VIEW (camera) and CONFIG.racks
CFG = dict(camBack=4.5, camH=6.3, lookH=9.6, focal=1.7, horizonFrac=0.47, refW=428, refH=926)
IW, IH = 900, 1948
HOOP = (0.0, 10.0, 5.25); RIM_R = 0.75
RACKS = [(-90, 22.0), (-45, 24.5), (0, 24.5), (45, 24.5), (90, 22.0)]
NET = dict(strands=16, drop=1.5, bottomR=0.42)
SWAYS = [0.0, 0.35, 0.7, 1.0]

def B(x, y, z): return Vector((x, -z, y))
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.transmission_bounces = 6
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
sc.render.resolution_x = int(IW * SCALE); sc.render.resolution_y = int(IH * SCALE); sc.render.resolution_percentage = 100
try: sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -0.2
except Exception: pass
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (*lin('#0b0f1a'), 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.15

# ---------- materials ----------
def principled(name, color, rough=0.5, metal=0.0, coat=0.0, trans=0.0, emis=None, es=0.0, ior=1.45):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal; p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = 0.04
    p.inputs['Transmission Weight'].default_value = trans; p.inputs['IOR'].default_value = ior
    if emis: p.inputs['Emission Color'].default_value = (*emis, 1); p.inputs['Emission Strength'].default_value = es
    return m

def mix(nt, a, b, fac, blend='MULTIPLY'):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = blend
    m.inputs[0].default_value = fac
    nt.links.new(a, m.inputs[6]) if not isinstance(a, tuple) else None
    if isinstance(a, tuple): m.inputs[6].default_value = (*a, 1)
    nt.links.new(b, m.inputs[7])
    return m.outputs[2]

def wood(name, c1, c2, plank_w=0.19, plank_l=7.0, coat=0.8, rough=0.28):
    m = principled(name, (1, 1, 1), rough, coat=coat); nt = m.node_tree; N = nt.nodes; L = nt.links
    p = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.pi / 2)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    br = N.new('ShaderNodeTexBrick'); br.offset = 0.41; br.offset_frequency = 1
    br.inputs['Scale'].default_value = 1; br.inputs['Mortar Size'].default_value = 0.003
    br.inputs['Brick Width'].default_value = plank_l; br.inputs['Row Height'].default_value = plank_w
    br.inputs['Bias'].default_value = 0.0
    br.inputs['Color1'].default_value = (*c1, 1); br.inputs['Color2'].default_value = (*c2, 1)
    br.inputs['Mortar'].default_value = (*[v * 0.55 for v in c2], 1)
    L.new(mp.outputs['Vector'], br.inputs['Vector'])
    m2 = N.new('ShaderNodeMapping'); m2.inputs['Scale'].default_value = (30, 1.2, 1)
    L.new(tc.outputs['Object'], m2.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.0; nz.inputs['Detail'].default_value = 6
    L.new(m2.outputs['Vector'], nz.inputs['Vector'])
    ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = (0.78, 0.78, 0.78, 1); ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    L.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    out = mix(nt, br.outputs['Color'], ramp.outputs['Color'], 1.0)
    L.new(out, p.inputs['Base Color'])
    return m

M = dict(
    wood=wood('wood', lin('#cf9658'), lin('#bd8146')),
    paint=wood('paint', lin('#7a2812'), lin('#6c2210')),
    apron=wood('apron', lin('#14284f'), lin('#112244'), coat=0.6),
    line=principled('line', lin('#f4f1ea'), 0.35, coat=0.6),
    logo=principled('logo', lin('#ff7a1a'), 0.35, coat=0.6),
    glass=principled('glass', (0.92, 0.96, 1.0), 0.02, trans=1.0, ior=1.5),
    white=principled('white', lin('#f6f6f6'), 0.3),
    rim=principled('rim', lin('#ff4a12'), 0.32, metal=0.6),
    metal=principled('metal', lin('#5d6470'), 0.35, metal=1.0),
    pad=principled('pad', lin('#1d3fa8'), 0.65),
    seat=principled('seat', lin('#1a2240'), 0.6),
    concrete=principled('concrete', lin('#1c1f26'), 0.85),
    black=principled('black', lin('#0c0c0e'), 0.5),
    net=principled('net', lin('#fbfbfb'), 0.75),
    ceiling=principled('ceiling', lin('#06070a'), 0.9),
    lamp=principled('lamp', (1, 1, 1), 0.5, emis=lin('#fff3dc'), es=40),
    bulb=principled('bulb', (1, 1, 1), 0.5, emis=lin('#ffe2b0'), es=14),
    ribbon=principled('ribbon', (0, 0, 0), 0.5, emis=lin('#ff8a2a'), es=3.5),
    clock=principled('clock', (0, 0, 0), 0.5, emis=lin('#ff2a1a'), es=6),
)
def led_mat():
    m = principled('led', (0, 0, 0), 0.4); nt = m.node_tree; N = nt.nodes; L = nt.links; p = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); br = N.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = 1; br.inputs['Brick Width'].default_value = 9; br.inputs['Row Height'].default_value = 40
    br.inputs['Mortar Size'].default_value = 0.15
    br.inputs['Color1'].default_value = (*lin('#0033ff'), 1); br.inputs['Color2'].default_value = (*lin('#ff4800'), 1)
    br.inputs['Mortar'].default_value = (0.02, 0.02, 0.03, 1)
    L.new(tc.outputs['Object'], br.inputs['Vector'])
    wv = N.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 1.4; wv.inputs['Distortion'].default_value = 0
    L.new(tc.outputs['Object'], wv.inputs['Vector'])
    ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (0.25, 0.25, 0.3, 1); ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    L.new(wv.outputs['Fac'], ramp.inputs['Fac'])
    out = mix(nt, br.outputs['Color'], ramp.outputs['Color'], 1.0)
    L.new(out, p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 1.1
    return m
M['led'] = led_mat()
def attr_mat():
    m = principled('fans', (1, 1, 1), 0.8); nt = m.node_tree
    a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'col'
    nt.links.new(a.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    return m
M['fans'] = attr_mat()

# ---------- geometry helpers ----------
def mesh_obj(name, verts, faces, mat, colors=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if colors is not None:
        ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
        for i, c in enumerate(colors): ca.data[i].color = (*c, 1)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.data.materials.append(mat)
    for poly in me.polygons: poly.use_smooth = False
    return ob

def box(name, gmin, gmax, mat):  # game-coord box
    x0, y0, z0 = gmin; x1, y1, z1 = gmax
    pts = [B(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_obj(name, [tuple(p) for p in pts], f, mat)

def floor_poly(name, pts2, h, mat):  # pts2: [(x, z)]
    return mesh_obj(name, [tuple(B(x, h, z)) for x, z in pts2], [tuple(range(len(pts2)))], mat)

def strip(name, pts2, width, h, mat):
    vs, fs = [], []
    for i, (x, z) in enumerate(pts2):
        a = pts2[max(0, i - 1)]; b = pts2[min(len(pts2) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dz) or 1
        nx, nz = -dz / l * width / 2, dx / l * width / 2
        vs += [tuple(B(x + nx, h, z + nz)), tuple(B(x - nx, h, z - nz))]
        if i: fs.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    return mesh_obj(name, vs, fs, mat)

def arc(cx, cz, r, a0, a1, n=48): return [(cx + math.cos(a0 + (a1 - a0) * i / n) * r, cz + math.sin(a0 + (a1 - a0) * i / n) * r) for i in range(n + 1)]

def cyl(name, p0, p1, r, mat, verts=16):
    p0, p1 = B(*p0), B(*p1); d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(p0 + p1) / 2)
    ob = bpy.context.active_object; ob.name = name
    ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = d.to_track_quat('Z', 'Y')
    ob.data.materials.append(mat); return ob

# ---------- court ----------
floor_poly('apron', [(-80, -50), (80, -50), (80, 110), (-80, 110)], 0, M['apron'])
floor_poly('court', [(-25, 0), (25, 0), (25, 47), (-25, 47)], 0.004, M['wood'])
floor_poly('paint', [(-8, 0), (8, 0), (8, 19), (-8, 19)], 0.008, M['paint'])
floor_poly('logo', arc(0, 47, 6, math.pi, 2 * math.pi, 32), 0.008, M['paint'])
floor_poly('logo2', arc(0, 47, 2.2, 0, 2 * math.pi, 32)[:-1], 0.01, M['logo'])
LW, LH = 0.17, 0.012
strip('base', [(-25, 0), (25, 0)], LW, LH, M['line']); strip('half', [(-25, 47), (25, 47)], LW, LH, M['line'])
strip('sideL', [(-25, 0), (-25, 47)], LW, LH, M['line']); strip('sideR', [(25, 0), (25, 47)], LW, LH, M['line'])
strip('laneL', [(-8, 0), (-8, 19)], LW, LH, M['line']); strip('laneR', [(8, 0), (8, 19)], LW, LH, M['line'])
strip('ft', [(-8, 19), (8, 19)], LW, LH, M['line'])
strip('ftc', arc(0, 19, 6, 0, math.pi), LW, LH, M['line']); strip('cc', arc(0, 47, 6, math.pi, 2 * math.pi), LW, LH, M['line'])
strip('ra', arc(0, HOOP[2], 4, 0, math.pi, 24), LW, LH, M['line'])
for z in (7, 8, 11, 14):
    strip(f'hL{z}', [(-8.7, z), (-8, z)], LW, LH, M['line']); strip(f'hR{z}', [(8, z), (8.7, z)], LW, LH, M['line'])
yj = HOOP[2] + math.sqrt(23.75 ** 2 - 22 ** 2); aj = math.atan2(yj - HOOP[2], 22)
strip('three', [(-22, 0), (-22, yj)] + arc(0, HOOP[2], 23.75, math.pi - aj, aj, 80) + [(22, yj), (22, 0)], LW, LH, M['line'])

# ---------- hoop ----------
BZ = 4.0
box('glass', (-3, 9, BZ - 0.04), (3, 12.5, BZ + 0.04), M['glass'])
fr = 0.17
for a, b in [((-3, 12.5 - fr), (3, 12.5)), ((-3, 9), (3, 9 + fr)), ((-3, 9), (-3 + fr, 12.5)), ((3 - fr, 9), (3, 12.5)),
             ((-1, 11.5 - 0.15), (1, 11.5)), ((-1, 10), (1, 10.15)), ((-1, 10), (-0.85, 11.5)), ((0.85, 10), (1, 11.5))]:
    box('frame', (a[0], a[1], BZ + 0.045), (b[0], b[1], BZ + 0.06), M['white'])
box('padB', (-3.05, 8.7, BZ - 0.12), (3.05, 9.0, BZ + 0.12), M['pad'])
box('clock', (-0.9, 12.55, BZ - 0.2), (0.9, 13.4, BZ + 0.2), M['black'])
box('clockd', (-0.6, 12.7, BZ + 0.21), (0.6, 13.25, BZ + 0.22), M['clock'])
box('base', (-2.2, 0, -8.5), (2.2, 3.4, -4.5), M['pad'])
cyl('post', (0, 3.4, -6.5), (0, 12.2, -6.5), 0.35, M['metal'])
cyl('arm', (0, 12.2, -6.5), (0, 11.2, BZ - 0.1), 0.25, M['metal'])
cyl('arm2', (0, 7.5, -6.5), (0, 9.4, BZ - 0.1), 0.18, M['metal'])
box('bracket', (-0.3, 9.85, BZ + 0.05), (0.3, 10.05, HOOP[2] - RIM_R + 0.05), M['rim'])
bpy.ops.mesh.primitive_torus_add(major_radius=RIM_R, minor_radius=0.04, major_segments=64, minor_segments=12, location=B(*HOOP))
rim = bpy.context.active_object; rim.name = 'rim'; rim.data.materials.append(M['rim'])

def build_net(sway):
    n = NET['strands']; obs = []
    def ring(r, y, off, i): a = (i + off) / n * 2 * math.pi; return (HOOP[0] + math.cos(a) * r, y, HOOP[2] + math.sin(a) * r)
    rm = RIM_R * 0.8 * (1 + sway * 0.2); ym = HOOP[1] - NET['drop'] * 0.5 - sway * 0.2
    rb = NET['bottomR'] * (1 + sway * 0.45); yb = HOOP[1] - NET['drop'] - sway * 0.5
    cd = bpy.data.curves.new('net', 'CURVE'); cd.dimensions = '3D'; cd.bevel_depth = 0.013; cd.bevel_resolution = 1
    def poly(pts):
        s = cd.splines.new('POLY'); s.points.add(len(pts) - 1)
        for i, p in enumerate(pts): s.points[i].co = (*B(*p), 1)
    for i in range(n):
        poly([ring(RIM_R, HOOP[1] - 0.03, 0, i), ring(rm, ym, 0.5, i), ring(rb, yb, 0, i + 1)])
        poly([ring(RIM_R, HOOP[1] - 0.03, 0, i + 1), ring(rm, ym, 0.5, i), ring(rb, yb, 0, i)])
    poly([ring(rm, ym, 0.5, i) for i in range(n + 1)]); poly([ring(rb, yb, 0, i) for i in range(n + 1)])
    ob = bpy.data.objects.new('net', cd); sc.collection.objects.link(ob); ob.data.materials.append(M['net'])
    return ob

# ---------- arena ----------
rng = random.Random(7)
SHIRTS = ['#1d4ed8', '#c2410c', '#e5e7eb', '#111827', '#6b2f2f', '#2f5a4a', '#f59e0b', '#7c3aed', '#374151', '#0ea5e9', '#be123c']
SKIN = ['#f1c7a5', '#d9a27c', '#a86f4c', '#7a4a2e', '#4e2f1e']
fan_v, fan_f, fan_c = [], [], []
def add_fan(x, y, z, facing):  # facing: unit (dx, dz) toward court
    k = 0.45 + rng.random() * 0.25; shirt = tuple(v * k for v in lin(rng.choice(SHIRTS))); skin = tuple(v * k for v in lin(rng.choice(SKIN)))
    fx, fz = facing; sx, sz = -fz, fx
    def P(a, b, c): return tuple(B(x + sx * a + fx * c, y + b, z + sz * a + fz * c))
    base = len(fan_v); w, d, h = 0.75, 0.45, 2.2
    for a in (-w, w):
        for b in (0, h):
            for c in (-d, d): fan_v.append(P(a, b, c)); fan_c.append(shirt)
    fan_f.extend([(base + i, base + j, base + k, base + l) for i, j, k, l in [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]])
    hb = len(fan_v); hr = 0.42; hy = h + 0.5
    ring_n = 6
    fan_v.append(P(0, hy + hr, 0)); fan_c.append(skin)
    for k in (-0.5, 0.5):
        for j in range(ring_n):
            a = j / ring_n * 2 * math.pi
            fan_v.append(P(math.cos(a) * hr * 0.9, hy + k * hr, math.sin(a) * hr * 0.9)); fan_c.append(skin)
    fan_v.append(P(0, hy - hr, 0)); fan_c.append(skin)
    for j in range(ring_n):
        j2 = (j + 1) % ring_n
        fan_f.append((hb, hb + 1 + ring_n + j, hb + 1 + ring_n + j2))
        fan_f.append((hb + 1 + j, hb + 1 + j2, hb + 1 + ring_n + j2, hb + 1 + ring_n + j))
        fan_f.append((hb + 2 * ring_n + 1, hb + 1 + j2, hb + 1 + j))

def stands(origin, along, facing, length, rows=52, start_out=0):
    ox, oz = origin; ax, az = along; fx, fz = facing
    for r in range(rows):
        out = start_out + r * 3.0; rise = 2.5 + r * 1.65
        cx, cz = ox - fx * out, oz - fz * out
        p0 = (cx - ax * length / 2, cz - az * length / 2); p1 = (cx + ax * length / 2, cz + az * length / 2)
        q = [(p0[0], p0[1]), (p1[0], p1[1]), (p1[0] - fx * 3, p1[1] - fz * 3), (p0[0] - fx * 3, p0[1] - fz * 3)]
        floor_poly('tier', q, rise, M['seat'])
        mesh_obj('riser', [tuple(B(q[0][0], rise - 1.65, q[0][1])), tuple(B(q[1][0], rise - 1.65, q[1][1])), tuple(B(q[1][0], rise, q[1][1])), tuple(B(q[0][0], rise, q[0][1]))], [(0, 1, 2, 3)], M['concrete'])
        t = -length / 2 + rng.random()
        while t < length / 2:
            if rng.random() > 0.07:
                add_fan(cx + ax * t - fx * 1.4, rise, cz + az * t - fz * 1.4, (fx, fz))
            t += 1.9 + rng.random() * 0.25
    top = start_out + rows * 3.0; rise = 2.5 + rows * 1.65
    cx, cz = ox - fx * top, oz - fz * top
    # ribbon board along the top of the section, then dark wall above
    rb = [(cx - ax * length / 2, cz - az * length / 2), (cx + ax * length / 2, cz + az * length / 2)]
    mesh_obj('ribbon', [tuple(B(rb[0][0], rise, rb[0][1])), tuple(B(rb[1][0], rise, rb[1][1])), tuple(B(rb[1][0], rise + 3, rb[1][1])), tuple(B(rb[0][0], rise + 3, rb[0][1]))], [(0, 1, 2, 3)], M['led'])
    mesh_obj('wall', [tuple(B(rb[0][0], rise + 3, rb[0][1])), tuple(B(rb[1][0], rise + 3, rb[1][1])), tuple(B(rb[1][0], 110, rb[1][1])), tuple(B(rb[0][0], 110, rb[0][1]))], [(0, 1, 2, 3)], M['concrete'])

stands((0, -16), (1, 0), (0, 1), 110)                  # behind the basket
stands((-37, 20), (0, 1), (1, 0), 90)                   # left sideline
stands((37, 20), (0, 1), (-1, 0), 90)                   # right sideline
mesh_obj('fans', fan_v, fan_f, M['fans'], fan_c)
# LED boards at floor level
for a, b in [((-34, -10), (34, -10)), ((-31, -10), (-31, 60)), ((31, 60), (31, -10))]:
    mesh_obj('ledb', [tuple(B(a[0], 0, a[1])), tuple(B(b[0], 0, b[1])), tuple(B(b[0], 3, b[1])), tuple(B(a[0], 3, a[1]))], [(0, 1, 2, 3)], M['led'])
# ceiling with light fixtures
floor_poly('ceiling', [(-160, -120), (160, -120), (160, 180), (-160, 180)], 110, M['ceiling'])
for gx in range(-3, 4):
    for gz in range(-1, 5):
        box('fixture', (gx * 12 - 1.5, 108.5, gz * 12 - 1.5), (gx * 12 + 1.5, 109, gz * 12 + 1.5), M['lamp'])
# court lighting
for gx in (-15, 0, 15):
    for gz in (0, 16, 32):
        ld = bpy.data.lights.new('L', 'AREA'); ld.energy = float(os.environ.get('LIGHT', 4500)); ld.size = 10; ld.color = (1, 0.95, 0.88); ld.spread = math.radians(38)
        lo = bpy.data.objects.new('L', ld); lo.location = B(gx, 60, gz); sc.collection.objects.link(lo)

# catwalk lights ringing the upper bowl (they become bokeh)
for side, (a0, a1) in {'base': ((-110, -105), (110, -105)), 'left': ((-115, -100), (-115, 140)), 'right': ((115, -100), (115, 140))}.items():
    n = 26
    for k in range(n + 1):
        t = k / n; x = a0[0] + (a1[0] - a0[0]) * t; z = a0[1] + (a1[1] - a0[1]) * t
        if rng.random() < 0.3: continue
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.35 + rng.random() * 0.25, location=B(x + rng.uniform(-3, 3), 92 + rng.random() * 10, z))
        bpy.context.active_object.data.materials.append(M['bulb'])
# dim fill on the stands so the bowl reads, plus a warm rim light on the far wall
for (x, z), rot in [((0, -70), (0, 1)), ((-80, 20), (1, 0)), ((80, 20), (-1, 0))]:
    ld = bpy.data.lights.new('S', 'AREA'); ld.energy = float(os.environ.get('FILL', 60000)); ld.size = 60; ld.color = (1, 0.9, 0.8)
    lo = bpy.data.objects.new('S', ld); lo.location = B(x + rot[0] * 70, 70, z + rot[1] * 70); sc.collection.objects.link(lo)
    lo.rotation_mode = 'QUATERNION'; lo.rotation_quaternion = (B(x, 30, z) - lo.location).to_track_quat('-Z', 'Y')

# ---------- cameras (identical to the game's setupCam) ----------
def station(angle, dist):
    if abs(angle) == 90: return (math.copysign(dist, angle), 3.0)
    a = math.radians(angle); return (HOOP[0] + math.sin(a) * dist, HOOP[2] + math.cos(a) * dist)

FREF = min(CFG['refW'], CFG['refH'] * 0.75) * CFG['focal'] * (IH / CFG['refH'])   # px in the image
CX, CY = IW / 2, IH * CFG['horizonFrac']
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.lens = FREF * 24 / IH; cam_d.clip_end = 1000; cam_d.clip_start = 0.3
cam_d.shift_y = -(IH / 2 - CY) / IH
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = float(os.environ.get('FSTOP', 0.014)); cam_d.dof.aperture_blades = 7

def setup_cam(i):
    st = station(*RACKS[i]); dx, dz = HOOP[0] - st[0], HOOP[2] - st[1]; dl = math.hypot(dx, dz)
    C = (st[0] - dx / dl * CFG['camBack'], CFG['camH'], st[1] - dz / dl * CFG['camBack'])
    T = (HOOP[0], CFG['lookH'], HOOP[2])
    cam.location = B(*C); d = B(*T) - B(*C)
    cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    cam_d.dof.focus_distance = (B(*HOOP) - B(*C)).length
    bpy.context.view_layer.update()
    return C

def js_proj(C, i, p):  # the game's projection, in image px
    T = (HOOP[0], CFG['lookH'], HOOP[2])
    def n(v): l = math.sqrt(sum(a * a for a in v)); return [a / l for a in v]
    f = n([T[k] - C[k] for k in range(3)]); up = (0, 1, 0)
    r = n([f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]])
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    d = [p[k] - C[k] for k in range(3)]; z = sum(d[k] * f[k] for k in range(3))
    return CX + sum(d[k] * r[k] for k in range(3)) / z * FREF, CY - sum(d[k] * u[k] for k in range(3)) / z * FREF

def bl_proj(p):
    v = world_to_camera_view(sc, cam, B(*p)); return v.x * IW, (1 - v.y) * IH

def render(path, fmt='WEBP', q=82, alpha=False):
    s = sc.render.image_settings; s.file_format = fmt; s.quality = q; s.color_mode = 'RGBA' if alpha else 'RGB'
    sc.render.film_transparent = alpha; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

meta = json.load(open(f'{OUT}/meta.json')) if os.path.exists(f'{OUT}/meta.json') else {}
meta.update({'iw': IW, 'ih': IH, 'F': FREF, 'cx': CX, 'cy': CY, 'sways': SWAYS}); meta.setdefault('racks', {})
statics = [o for o in sc.objects if o.type == 'MESH' and o.name not in ('rim',)]
lights = [o for o in sc.objects if o.type == 'LIGHT']
for i in RACK_IDS:
    C = setup_cam(i)
    for p in [HOOP, (0, 0, 0), (-22, 0, 3), (8, 0, 19)]:
        a, b = js_proj(C, i, p), bl_proj(p)
        assert abs(a[0] - b[0]) < 2 and abs(a[1] - b[1]) < 2, ('projection mismatch', i, p, a, b)
    entry = meta['racks'].setdefault(str(i), {})
    if 'bg' in ONLY:
        net = build_net(0)
        sc.render.use_border = False
        render(f'{OUT}/bg{i}.webp', q=80)
        bpy.data.objects.remove(net, do_unlink=True)
    if 'layers' in ONLY:
        # rim + net only, transparent, cropped to their box; lights stay, everything else hidden
        for o in statics: o.hide_render = True
        pts = []
        for k in range(24):
            a = k / 24 * 2 * math.pi
            for y, r in ((HOOP[1] + 0.1, RIM_R + 0.1), (HOOP[1] - NET['drop'] - 0.6, NET['bottomR'] * 1.5 + 0.1)):
                pts.append(bl_proj((HOOP[0] + math.cos(a) * r, y, HOOP[2] + math.sin(a) * r)))
        x0 = max(0, min(p[0] for p in pts) - 6) / IW; x1 = min(IW, max(p[0] for p in pts) + 6) / IW
        y0 = max(0, min(p[1] for p in pts) - 6) / IH; y1 = min(IH, max(p[1] for p in pts) + 6) / IH
        sc.render.use_border = True; sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0, x1
        sc.render.border_min_y, sc.render.border_max_y = 1 - y1, 1 - y0
        entry['crop'] = [round(x0 * IW), round(y0 * IH), round((x1 - x0) * IW), round((y1 - y0) * IH)]
        cam_d.dof.use_dof = False
        for k, s in enumerate(SWAYS):
            net = build_net(s); render(f'{OUT}/net{i}_{k}.webp', q=88, alpha=True); bpy.data.objects.remove(net, do_unlink=True)
        cam_d.dof.use_dof = True
        for o in statics: o.hide_render = False
        sc.render.use_border = False
json.dump(meta, open(f'{OUT}/meta.json', 'w'), indent=1)

# ---------- ball sprites ----------
if 'ball' in ONLY:
    for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    sc.render.resolution_x = sc.render.resolution_y = 256; sc.render.use_border = False
    cd = bpy.data.cameras.new('bc'); cd.type = 'ORTHO'; cd.ortho_scale = 2.08
    bc = bpy.data.objects.new('bc', cd); sc.collection.objects.link(bc); sc.camera = bc
    bc.location = (0, -10, 0); bc.rotation_euler = (math.pi / 2, 0, 0)
    ld = bpy.data.lights.new('k', 'AREA'); ld.energy = 900; ld.size = 4
    lo = bpy.data.objects.new('k', ld); lo.location = (-2, -5, 5); sc.collection.objects.link(lo)
    lo.rotation_mode = 'QUATERNION'; lo.rotation_quaternion = (Vector((0, 0, 0)) - lo.location).to_track_quat('-Z', 'Y')
    ld2 = bpy.data.lights.new('f', 'AREA'); ld2.energy = 120; ld2.size = 6
    lo2 = bpy.data.objects.new('f', ld2); lo2.location = (3, -4, -3); sc.collection.objects.link(lo2)
    lo2.rotation_mode = 'QUATERNION'; lo2.rotation_quaternion = (Vector((0, 0, 0)) - lo2.location).to_track_quat('-Z', 'Y')
    def ball_mat(money):
        m = principled('ball', lin('#d9622b'), 0.62); nt = m.node_tree; N = nt.nodes; L = nt.links; p = N['Principled BSDF']
        tc = N.new('ShaderNodeTexCoord')
        nz = N.new('ShaderNodeTexVoronoi'); nz.inputs['Scale'].default_value = 90
        bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25
        L.new(tc.outputs['Object'], nz.inputs['Vector']); L.new(nz.outputs['Distance'], bump.inputs['Height']); L.new(bump.outputs['Normal'], p.inputs['Normal'])
        if money:
            sx = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sx.inputs['Vector'])
            ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
            e = ramp.color_ramp.elements; e[0].position = 0; e[0].color = (*lin('#c8102e'), 1)
            e[1].position = 0.36; e[1].color = (*lin('#f4f4f4'), 1); e3 = e.new(0.64); e3.color = (*lin('#1d4ed8'), 1)
            mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -1; mr.inputs['From Max'].default_value = 1
            L.new(sx.outputs['X'], mr.inputs['Value']); L.new(mr.outputs['Result'], ramp.inputs['Fac']); L.new(ramp.outputs['Color'], p.inputs['Base Color'])
        return m
    seam = principled('seam', lin('#1a1110'), 0.5)
    for money in (False, True):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=(0, 0, 0))
        ball = bpy.context.active_object; bpy.ops.object.shade_smooth(); ball.data.materials.append(ball_mat(money))
        ball.rotation_euler = (0.35, 0.0, 0.5)
        seams = []
        for rot in [(0, 0, 0), (math.pi / 2, 0, 0)]:
            bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.025, major_segments=96, minor_segments=8, rotation=rot)
            seams.append(bpy.context.active_object)
        for side in (-1, 1):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.72, minor_radius=0.025, major_segments=96, minor_segments=8,
                                             location=(side * 0.69, 0, 0), rotation=(0, math.pi / 2, 0))
            seams.append(bpy.context.active_object)
        for s in seams:
            s.data.materials.append(seam); s.parent = ball
        render(f'{OUT}/ball{int(money)}.webp', q=90, alpha=True)
        for s in seams: bpy.data.objects.remove(s, do_unlink=True)
        bpy.data.objects.remove(ball, do_unlink=True)
print('done')
