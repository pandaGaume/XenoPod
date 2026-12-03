"""XenoPod X85 LED ring PCB generator.

One geometry model, written out as:
  - XenoPod_LED_ring.kicad_pcb / .kicad_pro   KiCad board and project (design rules)
  - gerber/*                     fabrication files (2 layers, 1.6 mm), zipped in XenoPod_LED_ring_gerber.zip;
                                 with kicad-cli installed: zone filled, KiCad DRC (must pass), plotted by KiCad
  - bom.csv, cpl.csv             JLCPCB assembly files (BOM, placement)
  - preview.png                  top and bottom copper, mask and silkscreen
and checked by a small clearance check (copper to copper, copper to edge) before anything is written.

Board: ring ID 89 / OD 103 mm (same as ledPcbID / ledPcbOD in cad/x85/x85_build.py).
24 x WS2812B 5050 at r = 47.8 mm, angles 7.5 + 15 k deg, tangential (data runs counterclockwise seen from the LED side).
Each LED has a 100 nF 0603 next to its VDD pad, except D24 whose gap holds the wire pads.
Wire pads (through holes, 1.0 mm): 5V, GND, DI (data in, to D1), DO (data out of D24) at 180 deg,
above the cable hole of LEDRingHolder. 5V runs on a top copper ring along the inner edge; GND is a bottom pour.

Run: python gen_led_ring.py
"""
import csv
import math
import os
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'XenoPod_LED_ring'

# ---------------------------------------------------------------- design rules / geometry (mm)
R_IN, R_OUT = 44.5, 51.5          # board edges (ledPcbID / 2, ledPcbOD / 2)
EDGE_CLR = 0.5                    # copper to board edge (KiCad default rule; fabs accept 0.3)
CLR = 0.2                         # copper to copper (JLCPCB standard: 0.127)
R_LED = 47.8
N_LED = 24
WIRE_GAP = 11                     # gap after LED index 11 (172.5 deg) -> gap centre 180 deg
R_VDD, W_VDD = 45.22, 0.4         # 5V ring on top copper
W_SIG, W_PWR = 0.25, 0.4
VIA_D, VIA_DRILL = 0.6, 0.3
THT_D, THT_DRILL = 1.7, 1.0
POUR_CLR = 0.35                   # GND pour clearance around other-net holes
MASK_EXP = 0.05

# WS2812B 5050, KiCad LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm pad layout (u tangential, v radial out)
LED_PADS = {'1': ((2.45, -1.6), 'VDD'), '2': ((2.45, 1.6), 'DOUT'), '3': ((-2.45, 1.6), 'VSS'), '4': ((-2.45, -1.6), 'DIN')}
LED_PAD = (1.5, 1.0)
CAP_PADS = {'1': (-0.775, 0.0), '2': (0.775, 0.0)}
CAP_PAD = (0.9, 0.95)
CAP_AT = (-2.0, -1.6)             # cap centre in the gap frame
VIA_CAP = (-0.2, -1.75)           # cap GND via, gap frame
VIA_VSS = (2.4, 1.6)              # GND via of the next LED's VSS pad, gap frame
WIRE_PADS = {'1': ((-1.3, -1.0), '+5V', '5V'), '2': ((1.3, 1.6), 'GND', 'G'),
             '3': ((1.3, -1.0), 'DIN', 'DI'), '4': ((-1.3, 1.6), 'DOUT', 'DO')}


def rad(a):
    return math.radians(a)


class Frame:
    """Local frame at angle a (deg) and radius r: u along the tangent (counterclockwise), v radial outward."""

    def __init__(self, a, r):
        self.a, self.r = a, r
        self.n = (math.cos(rad(a)), math.sin(rad(a)))
        self.t = (-self.n[1], self.n[0])

    def P(self, u, v):
        return (self.r * self.n[0] + u * self.t[0] + v * self.n[0], self.r * self.n[1] + u * self.t[1] + v * self.n[1])

    def rect(self, u, v, w, h):
        return [self.P(u + su * w / 2, v + sv * h / 2) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    @property
    def kicad_angle(self):
        return (self.a + 90) % 360


def led_angle(k):
    return 7.5 + 15 * k


# chain order: D1 is the LED just after the wire gap, D24 the one just before it
CHAIN = [(WIRE_GAP + 1 + i) % N_LED for i in range(N_LED)]
DES = {k: 'D%d' % (i + 1) for i, k in enumerate(CHAIN)}


def data_net(k):
    """Net on the DIN pad of LED index k."""
    i = CHAIN.index(k)
    return 'DIN' if i == 0 else '/%s_DOUT' % DES[CHAIN[i - 1]]


def dout_net(k):
    i = CHAIN.index(k)
    return 'DOUT' if i == N_LED - 1 else '/%s_DOUT' % DES[k]


# ---------------------------------------------------------------- build the board model
pads = []      # dict(kind smd/tht, layer F/both, shape rect/circle, pts or c+d, net, ref, num, frame)
tracks = []    # dict(a, b, w, net, layer)
vias = []      # dict(c, net)
parts = []     # dict(ref, value, fp, frame, kind, lcsc)
silk = []      # dict(layer F/B, a, b, w)
texts = []     # dict(layer, text, at, angle_deg, h, mirror)


def add_track(a, b, w, net, layer='F'):
    tracks.append(dict(a=a, b=b, w=w, net=net, layer=layer))


for k in range(N_LED):
    f = Frame(led_angle(k), R_LED)
    ref = DES[k]
    parts.append(dict(ref=ref, value='WS2812B', fp='LED_WS2812B_5050', frame=f, kind='led', lcsc='C2761795'))
    for num, ((u, v), fn) in LED_PADS.items():
        net = {'VDD': '+5V', 'VSS': 'GND', 'DIN': data_net(k), 'DOUT': dout_net(k)}[fn]
        pads.append(dict(kind='smd', shape='rect', pts=f.rect(u, v, *LED_PAD), c=f.P(u, v), net=net, ref=ref, num=num,
                         uv=(u, v), size=LED_PAD, frame=f))
    # silkscreen: body edges between the pads, plus a pin-1 tick on the VDD side
    for v in (-2.75, 2.75):
        silk.append(dict(layer='F', a=f.P(-1.5, v), b=f.P(1.5, v), w=0.12))
    silk.append(dict(layer='F', a=f.P(1.5, -2.75), b=f.P(3.2, -2.75), w=0.12))


def pad_center(ref, num):
    for p in pads:
        if p['ref'] == ref and p['num'] == num:
            return p['c']
    raise KeyError((ref, num))


cap_i = 0
for k in range(N_LED):
    g = Frame(led_angle(k) + 7.5, R_LED)                    # gap frame between LED k and LED k+1
    left, right = DES[k], DES[(k + 1) % N_LED]
    # 5V stub from the VDD pad of the left LED down to the ring
    vdd = pad_center(left, '1')
    rr = math.hypot(*vdd)
    add_track(vdd, (vdd[0] * R_VDD / rr, vdd[1] * R_VDD / rr), W_VDD, '+5V')
    if k == WIRE_GAP:
        ref = 'J1'
        parts.append(dict(ref=ref, value='wire pads 5V GND DI DO', fp='WirePads_2x2', frame=g, kind='wire', lcsc=''))
        for num, ((u, v), net, label) in WIRE_PADS.items():
            pads.append(dict(kind='tht', shape='circle', c=g.P(u, v), d=THT_D, drill=THT_DRILL, net=net, ref=ref, num=num,
                             uv=(u, v), frame=g))
            texts.append(dict(layer='B', text=label, at=g.P(-3.6 if u < 0 else 3.6, v), angle=g.a + 90, h=1.0, mirror=True))
        add_track(pad_center(left, '2'), g.P(-1.3, 1.6), W_SIG, 'DOUT')            # D24 DOUT -> DO pad
        add_track(g.P(1.3, -1.0), pad_center(right, '4'), W_SIG, 'DIN')            # DI pad -> D1 DIN
        add_track(pad_center(right, '3'), g.P(1.3, 1.6), W_PWR, 'GND')            # D1 VSS -> GND pad
        p5 = g.P(-1.3, -1.0)
        r5 = math.hypot(*p5)
        add_track(p5, (p5[0] * R_VDD / r5, p5[1] * R_VDD / r5), W_VDD, '+5V')
        continue
    # data: DOUT(left) -> DIN(right)
    net = dout_net(k)
    pts = [pad_center(left, '2'), g.P(-1.2, 0.86), g.P(2.0, -1.7), pad_center(right, '4')]
    for a, b in zip(pts, pts[1:]):
        add_track(a, b, W_SIG, net)
    # decoupling capacitor next to the left LED's VDD pad, its own GND via
    cap_i += 1
    ref = 'C%d' % cap_i
    cf = Frame(g.a, R_LED)
    parts.append(dict(ref=ref, value='100nF', fp='C_0603_1608Metric', frame=cf, kind='cap', lcsc='C14663', at=g.P(*CAP_AT)))
    for num, (du, dv) in CAP_PADS.items():
        u, v = CAP_AT[0] + du, CAP_AT[1] + dv
        pads.append(dict(kind='smd', shape='rect', pts=g.rect(u, v, *CAP_PAD), c=g.P(u, v), net='+5V' if num == '1' else 'GND',
                         ref=ref, num=num, uv=(du, dv), size=CAP_PAD, frame=g))
    add_track(g.P(CAP_AT[0] - 0.775, CAP_AT[1]), vdd, W_PWR, '+5V')
    vc = g.P(*VIA_CAP)
    add_track(g.P(CAP_AT[0] + 0.775, CAP_AT[1]), vc, W_PWR, 'GND')
    vias.append(dict(c=vc, net='GND'))
    # GND via for the right LED's VSS pad
    vv = g.P(*VIA_VSS)
    add_track(pad_center(right, '3'), vv, W_PWR, 'GND')
    vias.append(dict(c=vv, net='GND'))

# 5V ring (polyline)
NSEG = 144
ring = [(R_VDD * math.cos(2 * math.pi * i / NSEG), R_VDD * math.sin(2 * math.pi * i / NSEG)) for i in range(NSEG + 1)]
for a, b in zip(ring, ring[1:]):
    add_track(a, b, W_VDD, '+5V')

# bottom silkscreen title, tangential at 0 deg
texts.append(dict(layer='B', text='XENOPOD X85  LED RING V1.0', at=Frame(0, R_LED).P(0, 0), angle=90, h=1.2, mirror=True))

NETS = ['', '+5V', 'GND', 'DIN', 'DOUT'] + sorted({t['net'] for t in tracks if t['net'].startswith('/')},
                                                 key=lambda s: int(s[2:].split('_')[0]))
NET_ID = {n: i for i, n in enumerate(NETS)}


# ---------------------------------------------------------------- clearance check
def seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def seg_seg(a, b, c, d):
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    if (ccw(a, c, d) * ccw(b, c, d) < 0) and (ccw(a, b, c) * ccw(a, b, d) < 0):
        return 0.0
    return min(seg_dist(a, c, d), seg_dist(b, c, d), seg_dist(c, a, b), seg_dist(d, a, b))


def inside(p, poly):
    c = False
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def shapes(layer):
    """Copper shapes on a layer as (segments, radius, polygon or None, net, label)."""
    out = []
    for p in pads:
        if p['kind'] == 'smd' and layer != 'F':
            continue
        if p['shape'] == 'rect':
            q = p['pts']
            out.append(([(q[i - 1], q[i]) for i in range(4)], 0.0, q, p['net'], '%s.%s' % (p['ref'], p['num'])))
        else:
            out.append(([(p['c'], p['c'])], p['d'] / 2, None, p['net'], '%s.%s' % (p['ref'], p['num'])))
    for t in tracks:
        if t['layer'] == layer:
            out.append(([(t['a'], t['b'])], t['w'] / 2, None, t['net'], 'track %s' % t['net']))
    for v in vias:
        out.append(([(v['c'], v['c'])], VIA_D / 2, None, v['net'], 'via'))
    return out


def gap(s1, s2):
    best = 1e9
    for a, b in s1[0]:
        for c, d in s2[0]:
            best = min(best, seg_seg(a, b, c, d))
    best -= s1[1] + s2[1]
    for s, o in ((s1, s2), (s2, s1)):
        if s[2] and any(inside(pt, s[2]) for seg in o[0] for pt in seg):
            best = min(best, -1)
    return best


def drc():
    errors = []
    for layer in ('F',):
        sh = shapes(layer)
        for i in range(len(sh)):
            for j in range(i + 1, len(sh)):
                if sh[i][3] == sh[j][3]:
                    continue
                g = gap(sh[i], sh[j])
                if g < CLR - 1e-6:
                    errors.append('%s: %s <-> %s (%s / %s) gap %.3f' % (layer, sh[i][4], sh[j][4], sh[i][3], sh[j][3], g))
    # edge clearance, all copper
    for layer in ('F',):
        for s in shapes(layer):
            for a, b in s[0]:
                for p in (a, b):
                    r = math.hypot(*p)
                    if r + s[1] > R_OUT - EDGE_CLR + 1e-6 or r - s[1] < R_IN + EDGE_CLR - 1e-6:
                        errors.append('edge: %s at r %.2f (radius %.2f)' % (s[4], r, s[1]))
            if s[2]:
                for p in s[2]:
                    r = math.hypot(*p)
                    if r > R_OUT - EDGE_CLR or r < R_IN + EDGE_CLR:
                        errors.append('edge: %s corner at r %.2f' % (s[4], r))
    # bottom: GND pour vs other-net through holes is handled by the pour clearance; check hole to hole
    holes = [(p['c'], p['d'] / 2) for p in pads if p['kind'] == 'tht'] + [(v['c'], VIA_D / 2) for v in vias]
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            g = math.hypot(holes[i][0][0] - holes[j][0][0], holes[i][0][1] - holes[j][0][1]) - holes[i][1] - holes[j][1]
            if g < CLR:
                errors.append('holes too close: %s %s gap %.3f' % (holes[i][0], holes[j][0], g))
    return errors


# ---------------------------------------------------------------- text outlines (matplotlib font)
def text_polys(text, h, at, angle, mirror):
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    tp = TextPath((0, 0), text, size=h / 0.72, prop=FontProperties(family='DejaVu Sans', weight='bold'))
    polys = [list(map(tuple, p)) for p in tp.to_polygons() if len(p) > 2]
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    ca, sa = math.cos(rad(angle)), math.sin(rad(angle))
    out = []
    for p in polys:
        q = []
        for x, y in p:
            x, y = x - cx, y - cy
            if mirror:
                x = -x
            q.append((at[0] + x * ca - y * sa, at[1] + x * sa + y * ca))
        out.append(q)
    return out


# ---------------------------------------------------------------- Gerber / Excellon
OFF = 60.0                        # gerber / CPL origin: board centre at (60, 60)


def gxy(p):
    return 'X%dY%d' % (round((p[0] + OFF) * 1e6), round((p[1] + OFF) * 1e6))


class Gerber:
    def __init__(self, func):
        self.lines = ['%TF.GenerationSoftware,XenoPod,gen_led_ring.py,1.0*%', '%%TF.FileFunction,%s*%%' % func,
                      '%FSLAX46Y46*%', '%MOMM*%', '%LPD*%', 'G01*']
        self.ap = {}
        self.body = []
        self.cur = None

    def aperture(self, d):
        key = round(d, 4)
        if key not in self.ap:
            code = 10 + len(self.ap)
            self.ap[key] = code
            self.lines.append('%%ADD%dC,%.4f*%%' % (code, d))
        return self.ap[key]

    def use(self, d):
        code = self.aperture(d)
        if self.cur != code:
            self.body.append('D%d*' % code)
            self.cur = code

    def polarity(self, dark):
        self.body.append('%LPD*%' if dark else '%LPC*%')

    def flash(self, c, d):
        self.use(d)
        self.body.append(gxy(c) + 'D03*')

    def line(self, a, b, w):
        self.use(w)
        self.body.append(gxy(a) + 'D02*')
        self.body.append(gxy(b) + 'D01*')

    def polyline(self, pts, w):
        self.use(w)
        self.body.append(gxy(pts[0]) + 'D02*')
        for p in pts[1:]:
            self.body.append(gxy(p) + 'D01*')

    def region(self, pts):
        self.body.append('G36*')
        self.body.append(gxy(pts[0]) + 'D02*')
        for p in pts[1:] + [pts[0]]:
            self.body.append(gxy(p) + 'D01*')
        self.body.append('G37*')

    def save(self, path):
        with open(path, 'w', newline='\n') as fh:
            fh.write('\n'.join(self.lines + self.body + ['M02*']) + '\n')


def circle_pts(r, n=360):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def grow(poly, e):
    """Offset a convex polygon (pad rectangle) outward by e."""
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for i, p in enumerate(poly):
        a, b = poly[i - 1], poly[(i + 1) % len(poly)]
        # bisector-free approximation for rectangles: push each corner along both edge normals
        e1 = (p[0] - a[0], p[1] - a[1]); e2 = (b[0] - p[0], b[1] - p[1])
        n1 = (e1[1], -e1[0]); n2 = (e2[1], -e2[0])
        l1, l2 = math.hypot(*n1), math.hypot(*n2)
        n1 = (n1[0] / l1, n1[1] / l1); n2 = (n2[0] / l2, n2[1] / l2)
        sgn = 1 if (p[0] - cx) * (n1[0] + n2[0]) + (p[1] - cy) * (n1[1] + n2[1]) > 0 else -1
        out.append((p[0] + sgn * e * (n1[0] + n2[0]), p[1] + sgn * e * (n1[1] + n2[1])))
    return out


def text_layer(g, layer):
    for t in texts:
        if t['layer'] != layer:
            continue
        polys = text_polys(t['text'], t['h'], t['at'], t['angle'], t['mirror'])
        # holes (inner contours) are cleared after the outer contours
        outer = [p for p in polys if not any(inside(p[0], q) for q in polys if q is not p)]
        inner = [p for p in polys if p not in outer]
        for p in outer:
            g.region(p)
        if inner:
            g.polarity(False)
            for p in inner:
                g.region(p)
            g.polarity(True)


def write_gerbers(out):
    os.makedirs(out, exist_ok=True)
    files = {}
    # top copper
    g = Gerber('Copper,L1,Top')
    for p in pads:
        if p['shape'] == 'rect':
            g.region(p['pts'])
        else:
            g.flash(p['c'], p['d'])
    for t in tracks:
        if t['layer'] == 'F':
            g.line(t['a'], t['b'], t['w'])
    for v in vias:
        g.flash(v['c'], VIA_D)
    files['F_Cu.gtl'] = g
    # bottom copper: GND pour annulus, cleared around other-net holes, then pads and vias
    g = Gerber('Copper,L2,Bot')
    g.region(circle_pts(R_OUT - EDGE_CLR))
    g.polarity(False)
    g.region(circle_pts(R_IN + EDGE_CLR))
    for p in pads:
        if p['kind'] == 'tht' and p['net'] != 'GND':
            g.flash(p['c'], p['d'] + 2 * POUR_CLR)
    g.polarity(True)
    for p in pads:
        if p['kind'] == 'tht':
            g.flash(p['c'], p['d'])
    for v in vias:
        g.flash(v['c'], VIA_D)
    files['B_Cu.gbl'] = g
    # masks (vias tented)
    g = Gerber('Soldermask,Top')
    for p in pads:
        if p['shape'] == 'rect':
            g.region(grow(p['pts'], MASK_EXP))
        else:
            g.flash(p['c'], p['d'] + 2 * MASK_EXP)
    files['F_Mask.gts'] = g
    g = Gerber('Soldermask,Bot')
    for p in pads:
        if p['kind'] == 'tht':
            g.flash(p['c'], p['d'] + 2 * MASK_EXP)
    files['B_Mask.gbs'] = g
    # paste (SMD only)
    g = Gerber('Paste,Top')
    for p in pads:
        if p['kind'] == 'smd':
            g.region(p['pts'])
    files['F_Paste.gtp'] = g
    # silkscreen
    g = Gerber('Legend,Top')
    for s in silk:
        if s['layer'] == 'F':
            g.line(s['a'], s['b'], s['w'])
    text_layer(g, 'F')
    files['F_Silkscreen.gto'] = g
    g = Gerber('Legend,Bot')
    text_layer(g, 'B')
    files['B_Silkscreen.gbo'] = g
    # outline
    g = Gerber('Profile,NP')
    for r in (R_OUT, R_IN):
        pts = circle_pts(r, 720)
        g.polyline(pts + [pts[0]], 0.05)
    files['Edge_Cuts.gm1'] = g
    paths = []
    for suffix, g in files.items():
        name, ext = suffix.split('.')
        path = os.path.join(out, '%s-%s.%s' % (NAME, name, ext))
        g.save(path)
        paths.append(path)
    # drill (plated)
    tools = {VIA_DRILL: [v['c'] for v in vias], THT_DRILL: [p['c'] for p in pads if p['kind'] == 'tht']}
    lines = ['M48', '; XenoPod LED ring, plated holes', 'FMAT,2', 'METRIC']
    for i, d in enumerate(tools, 1):
        lines.append('T%dC%.3f' % (i, d))
    lines += ['%', 'G90', 'G05']
    for i, (d, pts) in enumerate(tools.items(), 1):
        lines.append('T%d' % i)
        lines += ['X%.3fY%.3f' % (p[0] + OFF, p[1] + OFF) for p in pts]
    lines.append('M30')
    path = os.path.join(out, NAME + '-PTH.drl')
    with open(path, 'w', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    paths.append(path)
    with zipfile.ZipFile(os.path.join(HERE, NAME + '_gerber.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, os.path.basename(p))
    return paths


# ---------------------------------------------------------------- KiCad 8 board
KX, KY = 150.0, 100.0


def kxy(p):
    return '%.4f %.4f' % (KX + p[0], KY - p[1])


def uid():
    return str(uuid.uuid4())


def write_kicad(path):
    L = ['(kicad_pcb', '\t(version 20240108)', '\t(generator "xenopod_gen_led_ring")', '\t(generator_version "8.0")',
         '\t(general (thickness 1.6) (legacy_teardrops no))', '\t(paper "A4")',
         '\t(title_block (title "XenoPod X85 LED ring") (rev "1.0") (comment 1 "Generated by pcb/led_ring/gen_led_ring.py"))',
         '\t(layers']
    for n, name, kind in ((0, 'F.Cu', 'signal'), (31, 'B.Cu', 'signal'), (34, 'B.Paste', 'user'), (35, 'F.Paste', 'user'),
                          (36, 'B.SilkS', 'user "B.Silkscreen"'), (37, 'F.SilkS', 'user "F.Silkscreen"'),
                          (38, 'B.Mask', 'user'), (39, 'F.Mask', 'user'), (40, 'Dwgs.User', 'user "User.Drawings"'),
                          (44, 'Edge.Cuts', 'user'), (45, 'Margin', 'user'), (46, 'B.CrtYd', 'user "B.Courtyard"'),
                          (47, 'F.CrtYd', 'user "F.Courtyard"'), (48, 'B.Fab', 'user'), (49, 'F.Fab', 'user')):
        L.append('\t\t(%d "%s" %s)' % (n, name, kind))
    L.append('\t)')
    # aux (drill / place file) origin 60 mm left and below the board centre: Gerbers and CPL share one frame
    L.append('\t(setup (pad_to_mask_clearance %.2f) (allow_soldermask_bridges_in_footprints no) (aux_axis_origin %s))'
             % (MASK_EXP, kxy((-OFF, -OFF))))
    for n, i in NET_ID.items():
        L.append('\t(net %d "%s")' % (i, n))

    def net(n):
        return '(net %d "%s")' % (NET_ID[n], n)

    for part in parts:
        f = part['frame']
        ang = f.kicad_angle
        if part['kind'] == 'cap':
            at = part['at']
        else:
            at = f.P(0, 0)
        L.append('\t(footprint "XenoPod:%s" (layer "F.Cu") (uuid "%s") (at %s %.3f)' % (part['fp'], uid(), kxy(at), ang))
        L.append('\t\t(property "Reference" "%s" (at 0 -3.6 %.3f) (layer "F.SilkS") (hide yes) (uuid "%s") '
                 '(effects (font (size 0.8 0.8) (thickness 0.12))))' % (part['ref'], ang, uid()))
        L.append('\t\t(property "Value" "%s" (at 0 3.6 %.3f) (layer "F.Fab") (uuid "%s") '
                 '(effects (font (size 0.6 0.6) (thickness 0.1))))' % (part['value'], ang, uid()))
        if part['lcsc']:
            L.append('\t\t(property "LCSC" "%s" (at 0 0 %.3f) (layer "F.Fab") (hide yes) (uuid "%s") '
                     '(effects (font (size 0.6 0.6) (thickness 0.1))))' % (part['lcsc'], ang, uid()))
        L.append('\t\t(attr %s)' % ('through_hole' if part['kind'] == 'wire' else 'smd'))
        my = [p for p in pads if p['ref'] == part['ref']]
        if part['kind'] == 'led':
            for v in (-2.75, 2.75):
                L.append('\t\t(fp_line (start -1.5 %.2f) (end 1.5 %.2f) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "%s"))' % (v, v, uid()))
            L.append('\t\t(fp_line (start 1.5 -2.75) (end 3.2 -2.75) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "%s"))' % uid())
            L.append('\t\t(fp_rect (start -2.5 -2.5) (end 2.5 2.5) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab") (uuid "%s"))' % uid())
            L.append('\t\t(fp_rect (start -3.45 -2.75) (end 3.45 2.75) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd") (uuid "%s"))' % uid())
        for p in my:
            u, v = p['uv']
            if p['kind'] == 'smd':
                L.append('\t\t(pad "%s" smd rect (at %.4f %.4f %.3f) (size %.3f %.3f) (layers "F.Cu" "F.Paste" "F.Mask") %s (uuid "%s"))'
                         % (p['num'], u, v, ang, p['size'][0], p['size'][1], net(p['net']), uid()))
            else:
                L.append('\t\t(pad "%s" thru_hole circle (at %.4f %.4f %.3f) (size %.3f %.3f) (drill %.3f) (layers "*.Cu" "*.Mask") %s (uuid "%s"))'
                         % (p['num'], u, v, ang, p['d'], p['d'], p['drill'], net(p['net']), uid()))
        L.append('\t)')
    for r in (R_OUT, R_IN):
        L.append('\t(gr_circle (center %s) (end %s) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts") (uuid "%s"))'
                 % (kxy((0, 0)), kxy((r, 0)), uid()))
    for t in texts:
        ang = t['angle'] % 360
        L.append('\t(gr_text "%s" (at %s %.3f) (layer "%s.SilkS") (uuid "%s") (effects (font (size %.2f %.2f) (thickness 0.18) (bold yes))%s))'
                 % (t['text'], kxy(t['at']), ang, t['layer'], uid(), t['h'], t['h'], ' (justify mirror)' if t['mirror'] else ''))
    for t in tracks:
        L.append('\t(segment (start %s) (end %s) (width %.3f) (layer "%s.Cu") %s (uuid "%s"))'
                 % (kxy(t['a']), kxy(t['b']), t['w'], t['layer'], '(net %d)' % NET_ID[t['net']], uid()))
    for v in vias:
        L.append('\t(via (at %s) (size %.2f) (drill %.2f) (layers "F.Cu" "B.Cu") (net %d) (uuid "%s"))'
                 % (kxy(v['c']), VIA_D, VIA_DRILL, NET_ID[v['net']], uid()))
    pts = ' '.join('(xy %s)' % kxy(p) for p in circle_pts(R_OUT + 1, 120))
    L.append('\t(zone (net %d) (net_name "GND") (layer "B.Cu") (uuid "%s") (hatch edge 0.5) (connect_pads yes (clearance %.2f)) '
             '(min_thickness 0.25) (filled_areas_thickness no) (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5)) '
             '(polygon (pts %s)))' % (NET_ID['GND'], uid(), POUR_CLR, pts))
    L.append(')')
    with open(path, 'w', newline='\n', encoding='utf-8') as fh:
        fh.write('\n'.join(L) + '\n')


# ---------------------------------------------------------------- BOM / CPL (JLCPCB)
def write_assembly():
    groups = {}
    for p in parts:
        if p['kind'] == 'wire':
            continue
        key = (p['value'], p['fp'], p['lcsc'])
        groups.setdefault(key, []).append(p['ref'])
    with open(os.path.join(HERE, 'bom.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (value, fp, lcsc), refs in groups.items():
            w.writerow([value, ','.join(refs), fp, lcsc])
    with open(os.path.join(HERE, 'cpl.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for p in parts:
            if p['kind'] == 'wire':
                continue
            at = p['at'] if p['kind'] == 'cap' else p['frame'].P(0, 0)
            w.writerow([p['ref'], '%.3fmm' % (at[0] + OFF), '%.3fmm' % (at[1] + OFF), 'Top', '%.1f' % p['frame'].kicad_angle])


# ---------------------------------------------------------------- preview
def write_preview(path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Circle, Wedge
    fig, axes = plt.subplots(1, 2, figsize=(16, 8.4))
    for ax, side in zip(axes, ('top', 'bottom')):
        ax.set_aspect('equal')
        ax.set_facecolor('#1d3b2a')
        ax.add_patch(Wedge((0, 0), R_OUT, 0, 360, width=R_OUT - R_IN, color='#2f6b45'))
        if side == 'bottom':
            ax.add_patch(Wedge((0, 0), R_OUT - EDGE_CLR, 0, 360, width=R_OUT - R_IN - 2 * EDGE_CLR, color='#3d8fd1', alpha=0.8))
            for p in pads:
                if p['kind'] == 'tht' and p['net'] != 'GND':
                    ax.add_patch(Circle(p['c'], p['d'] / 2 + POUR_CLR, color='#2f6b45'))
        for t in tracks:
            if side == 'top':
                ax.plot([t['a'][0], t['b'][0]], [t['a'][1], t['b'][1]], color='#d9534f' if t['net'] != '+5V' else '#f0ad4e',
                        lw=t['w'] * 5.2, solid_capstyle='round')
        for p in pads:
            if p['kind'] == 'smd' and side == 'top':
                ax.add_patch(Polygon(p['pts'], color='#e8c547'))
            elif p['kind'] == 'tht':
                ax.add_patch(Circle(p['c'], p['d'] / 2, color='#e8c547'))
                ax.add_patch(Circle(p['c'], p['drill'] / 2, color='black'))
        for v in vias:
            ax.add_patch(Circle(v['c'], VIA_D / 2, color='#bbbbbb'))
            ax.add_patch(Circle(v['c'], VIA_DRILL / 2, color='black'))
        if side == 'top':
            for s in silk:
                ax.plot([s['a'][0], s['b'][0]], [s['a'][1], s['b'][1]], color='white', lw=0.6)
            for part in parts:
                if part['kind'] == 'led':
                    c = part['frame'].P(0, 0)
                    ax.text(c[0], c[1], part['ref'], color='white', fontsize=6, ha='center', va='center')
        else:
            for t in texts:
                for poly in text_polys(t['text'], t['h'], t['at'], t['angle'], t['mirror']):
                    ax.add_patch(Polygon(poly, closed=True, fill=False, edgecolor='white', lw=0.4))
        ax.set_xlim(-55, 55)
        ax.set_ylim(-55, 55)
        ax.set_title('top (LED side)' if side == 'top' else 'bottom (seen from the top, mirrored text)', color='black')
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    # close-up of the wire gap
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.set_aspect('equal')
    ax.add_patch(Wedge((0, 0), R_OUT, 150, 210, width=R_OUT - R_IN, color='#2f6b45'))
    for t in tracks:
        ax.plot([t['a'][0], t['b'][0]], [t['a'][1], t['b'][1]], color='#d9534f' if t['net'] != '+5V' else '#f0ad4e',
                lw=t['w'] * 14, solid_capstyle='round', alpha=0.9)
    for p in pads:
        if p['kind'] == 'smd':
            ax.add_patch(Polygon(p['pts'], color='#e8c547', alpha=0.9))
        else:
            ax.add_patch(Circle(p['c'], p['d'] / 2, color='#e8c547'))
            ax.add_patch(Circle(p['c'], p['drill'] / 2, color='black'))
        c = p['c']
        ax.text(c[0], c[1], '%s.%s\n%s' % (p['ref'], p['num'], p['net']), fontsize=6, ha='center', va='center')
    for v in vias:
        ax.add_patch(Circle(v['c'], VIA_D / 2, color='#bbbbbb'))
    ax.set_xlim(-53, -38)
    ax.set_ylim(-16, 16)
    ax.set_title('wire pads and the two neighbouring gaps (top copper)')
    fig.savefig(path.replace('.png', '_detail.png'), dpi=130)


def write_project(path):
    """Minimal KiCad project: design rules used by the generator, footprint library warnings off
    (the footprints live in the board only, there is no XenoPod library)."""
    import json
    pro = {
        'board': {'design_settings': {
            'rules': {'min_clearance': CLR, 'min_copper_edge_clearance': EDGE_CLR, 'min_track_width': 0.2,
                      'min_via_diameter': 0.5, 'min_through_hole_diameter': 0.3, 'min_hole_clearance': 0.25},
            'rule_severities': {'lib_footprint_issues': 'ignore', 'lib_footprint_mismatch': 'ignore'}}},
        'meta': {'filename': os.path.basename(path), 'version': 1},
    }
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(pro, fh, indent=2)


def kicad_cli():
    import glob
    hits = sorted(glob.glob(r'C:\Program Files\KiCad\*\bin\kicad-cli.exe')) + sorted(glob.glob('/usr/bin/kicad-cli'))
    return hits[-1] if hits else None


def kicad_fab(cli, board, out):
    """Refill the GND zone, run KiCad's DRC (stop on any violation), then plot Gerbers and drill with KiCad."""
    import shutil
    import subprocess
    report = os.path.join(HERE, 'drc_report.txt')
    r = subprocess.run([cli, 'pcb', 'drc', '--refill-zones', '--save-board', '--severity-all', '--exit-code-violations',
                        '-o', report, board], capture_output=True, text=True)
    print('KiCad DRC exit code %d (report: drc_report.txt)' % r.returncode)
    if r.returncode != 0:
        raise SystemExit('KiCad DRC found violations, see drc_report.txt')
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    subprocess.run([cli, 'pcb', 'export', 'gerbers', '-o', out + os.sep, '--use-drill-file-origin',
                    '-l', 'F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts', board], check=True,
                   capture_output=True)
    subprocess.run([cli, 'pcb', 'export', 'drill', '-o', out + os.sep, '--drill-origin', 'plot', board], check=True,
                   capture_output=True)
    paths = sorted(os.path.join(out, f) for f in os.listdir(out))
    with zipfile.ZipFile(os.path.join(HERE, NAME + '_gerber.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, os.path.basename(p))
    return paths


if __name__ == '__main__':
    errs = drc()
    print('clearance check: %d problem(s)' % len(errs))
    for e in errs[:40]:
        print('  ' + e)
    if errs:
        raise SystemExit(1)
    board = os.path.join(HERE, NAME + '.kicad_pcb')
    write_kicad(board)
    write_project(os.path.join(HERE, NAME + '.kicad_pro'))
    cli = kicad_cli()
    if cli:
        print('KiCad found:', cli)
        files = kicad_fab(cli, board, os.path.join(HERE, 'gerber'))
    else:
        print('KiCad not found: writing Gerbers with the built-in writer')
        files = write_gerbers(os.path.join(HERE, 'gerber'))
    write_assembly()
    write_preview(os.path.join(HERE, 'preview.png'))
    print('parts: %d LEDs, %d capacitors, %d vias, %d tracks' % (
        sum(p['kind'] == 'led' for p in parts), sum(p['kind'] == 'cap' for p in parts), len(vias), len(tracks)))
    print('\n'.join(os.path.relpath(f, HERE) for f in files))
