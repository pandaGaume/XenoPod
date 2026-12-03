"""XENOPOD X85 parametric build for Autodesk Fusion.

Run stage by stage through the Fusion MCP script tool (or Fusion's Scripts and Add-Ins):

    import sys, importlib
    sys.path.insert(0, r'<repo>/cad/x85')
    import x85lib, x85_build
    importlib.reload(x85lib); importlib.reload(x85_build)
    x85_build.stage('params')

Stages: doc, params, base, lid, led, internals, refs, conduits, check, text, look, views, exploded, sections, export, tidy (run last).
All sizes come from the Fusion user parameters defined in PARAMS.
"""
import math
import os
import adsk.core
import adsk.fusion
from x85lib import *  # noqa: F401,F403
import x85lib as L

# name, expression, unit, comment
PARAMS = [
    # ---- brief (section 3)
    ('tubeOD', '85 mm', 'mm', 'Specimen tube external diameter'),
    ('tubeID', '80 mm', 'mm', 'Specimen tube internal diameter'),
    ('tubeHeight', '160 mm', 'mm', 'Specimen tube height'),
    ('baseOD', '140 mm', 'mm', 'Base maximum external diameter (12-gon corners)'),
    ('baseHeight', '55 mm', 'mm', 'Base shell height'),
    ('lidOD', '120 mm', 'mm', 'Lid maximum external diameter (12-gon corners)'),
    ('lidHeight', '30 mm', 'mm', 'Lid shell height'),
    ('shellThickness', '3 mm', 'mm', 'Nominal printed wall'),
    ('assemblyClearance', '0.25 mm', 'mm', 'Clearance per side'),
    ('tubeInsertionDepth', '8 mm', 'mm', 'Tube engagement inside each LED module'),
    ('conduitOD', '8 mm', 'mm', 'Corrugated conduit OD'),
    ('conduitSocketID', '8.4 mm', 'mm', 'Conduit socket bore'),
    ('conduitSocketOD', '14 mm', 'mm', 'Conduit socket external diameter'),
    ('conduitInsertionDepth', '12 mm', 'mm', 'Conduit insertion depth'),
    ('ledRingID', '85.5 mm', 'mm', 'LED module internal diameter'),
    ('ledRingOD', '110 mm', 'mm', 'LED module external diameter'),
    ('ledRingHeight', '10 mm', 'mm', 'LED module height'),
    ('ledDiffuserThickness', '2.5 mm', 'mm', 'Diffuser thickness'),
    ('oledWidth', '28.7 mm', 'mm', 'OLED PCB width'),
    ('oledHeight', '27.8 mm', 'mm', 'OLED PCB height'),
    ('oledDepth', '4.1 mm', 'mm', 'OLED module thickness'),
    ('oledAngle', '30 deg', 'deg', 'OLED panel inclination from vertical'),
    ('bottomPlateThickness', '3 mm', 'mm', 'Bottom plate thickness'),
    ('chamferSize', '2 mm', 'mm', 'Default outer chamfer'),
    # ---- additions (documented in docs/x85/README.md)
    ('baseAF', 'baseOD * cos(15 deg)', 'mm', 'Base across flats (12-gon)'),
    ('lidAF', 'lidOD * cos(15 deg)', 'mm', 'Lid across flats (12-gon)'),
    ('baseStep', '3 mm', 'mm', 'Plinth overhang per side'),
    ('baseBodyAF', 'baseAF - 2 * baseStep', 'mm', 'Base body across flats'),
    ('plinthHeight', '12 mm', 'mm', 'Plinth height'),
    ('baseTaperZ', '38 mm', 'mm', 'Start of the upper taper'),
    ('ringPocketD', 'ledRingOD + 2 * assemblyClearance', 'mm', 'Pocket for an LED module'),
    ('baseTopAF', 'ringPocketD + 2 * shellThickness + 2 mm', 'mm', 'Base top across flats'),
    ('ledAccentHeight', '2 mm', 'mm', 'LED module protrusion out of base / lid'),
    ('ledHolderFloor', '1.6 mm', 'mm', 'LED holder floor'),
    ('ledHolderWall', '3 mm', 'mm', 'LED holder outer wall'),
    ('ledPcbID', '89 mm', 'mm', 'LED PCB internal diameter'),
    ('ledPcbOD', '103 mm', 'mm', 'LED PCB external diameter'),
    ('ledPcbThickness', '1.6 mm', 'mm', 'LED PCB thickness'),
    ('ledSkirtThickness', '1.2 mm', 'mm', 'Diffuser inner skirt'),
    ('ledRetainerWidth', '6 mm', 'mm', 'Retaining ring radial width'),
    ('ledWindowCount', '12', '', 'Radial light windows per module'),
    ('ledWindowAngle', '14 deg', 'deg', 'Angular width of a radial window'),
    ('seatPlateThickness', '3 mm', 'mm', 'Tube seat plate / lid inner plate'),
    ('seatChamfer', '2 mm', 'mm', 'Seat plate centering chamfer'),
    ('gasketDepth', '1 mm', 'mm', 'Tube gasket groove depth'),
    ('tubeBottomZ', 'baseHeight + ledAccentHeight - ledRingHeight', 'mm', 'Tube bottom end'),
    ('seatPlateZ', 'tubeBottomZ - seatPlateThickness', 'mm', 'Seat plate underside'),
    ('tubeTopZ', 'tubeBottomZ + tubeHeight', 'mm', 'Tube top end'),
    ('lidBottomZ', 'tubeTopZ - ledRingHeight + ledAccentHeight', 'mm', 'Lid underside'),
    ('lidTopZ', 'lidBottomZ + lidHeight', 'mm', 'Lid top'),
    ('lidTopChamfer', '7 mm', 'mm', 'Lid top 45 deg chamfer'),
    ('fillPortD', '30 mm', 'mm', 'Fill port in lid inner plate'),
    ('fillCapD', '34 mm', 'mm', 'Fill opening in lid shell'),
    ('conduitBendRadius', '25 mm', 'mm', 'Conduit bend radius'),
    ('lidSocketZ', 'lidBottomZ + 15 mm', 'mm', 'Lid socket axis height on the side face'),
    ('conduitX', 'lidAF / 2 + conduitBendRadius * (1 - cos(45 deg))', 'mm', 'Vertical conduit run position'),
    ('panelDepth', '0.8 mm', 'mm', 'Decorative panel recess'),
    ('slotW', '16 mm', 'mm', 'Lit slot length'),
    ('slotH', '2.5 mm', 'mm', 'Lit slot height'),
    ('baseSplitZ', 'seatPlateZ - 3 mm', 'mm', 'Joint plane between BaseShell and BaseCrown (collar underside)'),
    ('oledTopZ', 'baseSplitZ', 'mm', 'Top edge of the inclined OLED panel (kept below the split plane)'),
    ('oledHingeZ', 'oledTopZ - 33 mm', 'mm', 'Bottom edge of the inclined OLED panel'),
    ('oledBayW', '60 mm', 'mm', 'Width of the raised OLED console'),
    ('oledPocketW', '29.3 mm', 'mm', 'OLED pocket width'),
    ('oledPocketH', '28.4 mm', 'mm', 'OLED pocket height'),
    ('oledPocketDepth', '8 mm', 'mm', 'OLED pocket depth'),
    ('oledWinW', '24 mm', 'mm', 'OLED active window width (to confirm)'),
    ('oledWinH', '13 mm', 'mm', 'OLED active window height (to confirm)'),
    ('oledWinOffset', '-0.5 mm', 'mm', 'Window offset along the panel (to confirm)'),
    ('pumpD', '27 mm', 'mm', 'Air pump body diameter (to confirm)'),
    ('pumpL', '60 mm', 'mm', 'Air pump body length (to confirm)'),
    ('mcuL', '55 mm', 'mm', 'Controller board length (to confirm)'),
    ('mcuW', '28 mm', 'mm', 'Controller board width (to confirm)'),
    ('mcuHoleX', '47 mm', 'mm', 'Controller hole pitch X (to confirm)'),
    ('mcuHoleY', '23 mm', 'mm', 'Controller hole pitch Y (to confirm)'),
    ('hoseOD', '4 mm', 'mm', 'Internal air hose OD'),
]


def stage(name):
    try:
        globals()['stage_' + name]()
    finally:
        # a stage may leave a sub-component active; Fusion then ghosts every other component
        d = L.des()
        if d and d.activeComponent != d.rootComponent:
            d.activateRootComponent()


# =====================================================================
def stage_doc():
    a = L.app()
    doc = a.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    d = adsk.fusion.Design.cast(a.activeProduct)
    d.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
    d.designType = adsk.fusion.DesignTypes.ParametricDesignType
    print('doc ok', d.designIntent)


def root():
    return L.des().rootComponent


TRAY_HOLES = [(-12, 25), (12, 25), (-12, 49), (12, 49)]
TRAY_Z = 7.0                      # tray underside (bottom plate 3 + bosses 4)
PUMP_X = (-25, 15)                # pump saddles
PUMP_HOLES = [(x, sy * 17) for x in PUMP_X for sy in (-1, 1)]
PUMP_AXIS = (0.0, 21.5)           # pump axis (y, z), along X
VALVE = (40.0, 0.0, 30.0)         # check valve centre, along X
LIT_FACES = range(2, 11)          # faces with a lower lit slot (k: azimuth -90 + 30k); not the OLED bay and its neighbours
JACK_Z = 33.0                     # jack body z 28..38: above the controller (27.5), below the taper (38)
PILLAR_ANGLES = (45, 135, 225, 315)
PILLAR_R = 60.5
JOINT_ANGLES = (20, 160, 200, 340)  # BaseShell / BaseCrown screws: clear of the pillars, socket blocks, console and jack
JOINT_R = 59.0
LED_R = 47.8                      # LED centre radius on the ring PCB (pcb/led_ring/gen_led_ring.py uses the same)
LED_COUNT = 24
LED_SIZE = 5.0                    # WS2812B 5050
LED_H = 1.6


def pillar_xy():
    return [(PILLAR_R * math.cos(math.radians(a)), PILLAR_R * math.sin(math.radians(a))) for a in PILLAR_ANGLES]


# ---------------------------------------------------------------- inclined OLED frame
class Incline:
    """Inclined OLED plane of a component. Q(u, v, w): u along X, v up the panel from the
    hinge line, w along the outward normal."""

    def __init__(self, c):
        zH = ev('oledHingeZ')
        y = -ev('baseBodyAF') / 2 - (ev('oledTopZ') - zH) * math.tan(math.radians(ev('oledAngle')))
        s = sk(c, pz(c, 'oledHingeZ'), 'OLED hinge')
        ln = s.sketchCurves.sketchLines.addByTwoPoints(spt(s, (-35, y, zH)), spt(s, (35, y, zH)))
        s.geometricConstraints.addHorizontal(ln)
        dim_point(s, ln.startSketchPoint, {'y': 'baseBodyAF / 2 + (oledTopZ - oledHingeZ) * tan(oledAngle)', 'x': '35 mm'})
        dim_point(s, ln.endSketchPoint, {'x': '35 mm'})
        ref = pz(c, 'oledHingeZ')
        pl = None
        for e in ('90 deg - oledAngle', '-(90 deg - oledAngle)'):
            pi = c.constructionPlanes.createInput()
            pi.setByAngle(ln, VI(e), ref)
            pl = c.constructionPlanes.add(pi)
            n = pl.geometry.normal
            if n.y * n.z < 0:
                break
            pl.deleteMe()
        hide(pl)
        self.c, self.plane = c, pl
        a = math.radians(ev('oledAngle'))
        self.H = (0.0, y, zH)
        self.d = (0.0, math.sin(a), math.cos(a))
        self.n = (0.0, -math.cos(a), math.sin(a))
        n = pl.geometry.normal
        self.out_pos = (n.x * self.n[0] + n.y * self.n[1] + n.z * self.n[2]) > 0
        self.vTop = (ev('oledTopZ') - zH) / math.cos(a)
        self.vc = self.vTop / 2 + ev('oledWinOffset')

    def Q(self, u, v, w=0.0):
        return tuple(self.H[i] + (u if i == 0 else 0) + v * self.d[i] + w * self.n[i] for i in range(3))

    def offset_plane(self, w):
        pi = self.c.constructionPlanes.createInput()
        pi.setByOffset(self.plane, VI(w if self.out_pos else -w))
        return hide(self.c.constructionPlanes.add(pi))

    def rect(self, s, u0, u1, v0, v1, w=0.0):
        return poly(s, [self.Q(u0, v0, w), self.Q(u1, v0, w), self.Q(u1, v1, w), self.Q(u0, v1, w)])

    def ext(self, prof, dist, op, outward, name=None):
        p0 = prof.item(0) if isinstance(prof, adsk.core.ObjectCollection) else prof
        s = p0.parentSketch
        sn = s.xDirection.crossProduct(s.yDirection)
        sketch_out = (sn.x * self.n[0] + sn.y * self.n[1] + sn.z * self.n[2]) > 0
        neg = not (outward == sketch_out)
        return ext(self.c, prof, dist, op, name=name, neg=neg)


# =====================================================================
def reset(name):
    for o in list(root().occurrences):
        if o.component.name == name:
            o.deleteMe()


def stage_base():
    R = root()
    reset('Base')
    base = child(R, 'Base')
    c = child(base, 'BaseShell')
    # ---- outer form: plinth, body, tapered shoulder
    s = sk(c, pz(c, 0), 'plinth'); ngon(s, 12, 'baseAF', 0)
    ext(c, pick(s), 'plinthHeight', NB, 'BaseShell')
    chamfer_edges(c, list(face_z(body0(c), True).edges), 'baseStep')
    s = sk(c, pz(c, 'plinthHeight'), 'body'); ngon(s, 12, 'baseBodyAF', ev('plinthHeight'))
    ext(c, pick(s), 'baseTaperZ - plinthHeight', JOIN)
    s1 = sk(c, pz(c, 'baseTaperZ'), 'taper low'); ngon(s1, 12, 'baseBodyAF', ev('baseTaperZ'))
    s2 = sk(c, pz(c, 'baseHeight'), 'taper top'); ngon(s2, 12, 'baseTopAF', ev('baseHeight'))
    loft(c, [pick(s1), pick(s2)], JOIN)
    chamfer_edges(c, list(face_z(body0(c), True).edges), 'chamferSize')
    shell(c, [face_z(body0(c), False)], 'shellThickness')
    print('shell ok', body0(c).volume * 1000)

    # ---- decorative panels + lit slots on the 12 body faces
    ab = ev('baseBodyAF') / 2
    s = sk(c, pz(c, '16 mm'), 'panels')
    radial_rects(s, 12, ab - ev('panelDepth'), ab + 5, 11, 16)
    ext(c, allp(s), '18 mm', CUT)
    s = sk(c, pz(c, '18 mm'), 'lit slots low')
    for k in LIT_FACES:
        radial_rects(s, 1, ab - ev('shellThickness') - 1, ab + 5, ev('slotW') / 2, 18, a0=-90 + 30 * k)
    ext(c, allp(s), 'slotH', CUT)
    # lit slots at LED module level (radial light from the lower module)
    zr = ev('tubeBottomZ') + 3
    s = sk(c, pz(c, 'tubeBottomZ + 3 mm'), 'lit slots ring')
    radial_rects(s, 12, ev('ringPocketD') / 2 - 1, ab + 8, ev('slotW') / 2, zr)
    ext(c, allp(s), 'slotH', CUT)

    # ---- collar + module pocket + 45 deg centering cone for the seat plate
    # (collar OD kept inside the taper: at ringPocketD + 8.5 it grazed the flats and showed as crescents)
    s = sk(c, pz(c, 'seatPlateZ - 3 mm'), 'collar')
    circle(s, (0, 0, ev('seatPlateZ') - 3), 'ringPocketD - 10.5 mm', 'origin')
    circle(s, (0, 0, ev('seatPlateZ') - 3), 'ringPocketD + 6 mm', 'origin')
    ext(c, pick(s, ann('ringPocketD + 6 mm', 'ringPocketD - 10.5 mm')), 'baseHeight - seatPlateZ + 2 mm', JOIN)
    # crown fill: solid from the split plane up to z + 7, between the seat cone and the taper wall, so the
    # crown has a flat joint face (no hanging collar) and room for the joint inserts. The 12-gons follow the
    # inner face of the taper (+0.3 mm into the wall).
    zs = ev('baseSplitZ')
    r_b, r_t = ev('baseBodyAF') / 2, ev('baseTopAF') / 2
    k_t = (r_b - r_t) / (ev('baseHeight') - ev('baseTaperZ'))
    off = ev('shellThickness') / math.cos(math.atan(k_t)) - 0.3

    def af_in(z):
        return 2 * (r_b - k_t * (z - ev('baseTaperZ')) - off)
    s1 = sk(c, pz(c, 'baseSplitZ'), 'crown fill low'); ngon(s1, 12, af_in(zs), zs)
    s2 = sk(c, pz(c, 'baseSplitZ + 7 mm'), 'crown fill top'); ngon(s2, 12, af_in(zs + 7), zs + 7)
    loft(c, [pick(s1), pick(s2)], JOIN)
    rpk = ev('ringPocketD') / 2
    r0 = ev('ledRingOD') / 2 - ev('seatChamfer') + 0.25 * math.sqrt(2)
    z0 = ev('seatPlateZ')
    zc1 = z0 + (rpk - r0)
    rL = rpk - 5.25
    zL = z0 - (r0 - rL)
    top = ev('baseHeight') + 3
    s = sk(c, c.xZConstructionPlane, 'pocket profile')
    poly(s, [(0, 0, top), (rpk, 0, top), (rpk, 0, zc1), (rL, 0, zL), (rL, 0, zL - 3), (0, 0, zL - 3)])
    revolve(c, pick(s), CUT)

    # ---- conduit socket blocks (left = electrical, right = pneumatic)
    xo = ev('conduitX') + ev('conduitSocketOD') / 2 + 1
    s = sk(c, pz(c, 30), 'socket blocks')
    for sx in (-1, 1):
        xi = ev('ringPocketD') / 2 + 2
        poly(s, [(sx * xi, -10, 30), (sx * (xo - 3), -10, 30), (sx * xo, -7, 30), (sx * xo, 7, 30), (sx * (xo - 3), 10, 30), (sx * xi, 10, 30)])
    ext(c, allp(s), 'baseHeight - 30 mm', JOIN)
    s = sk(c, pz(c, 'baseHeight - conduitInsertionDepth'), 'socket bores')
    zb = ev('baseHeight') - ev('conduitInsertionDepth')
    for sx in (-1, 1):
        circle(s, (sx * ev('conduitX'), 0, zb), 'conduitSocketID', {'x': 'conduitX'})
    ext(c, allp(s), 'conduitInsertionDepth + 1 mm', CUT)
    s = sk(c, pz(c, 'baseHeight - 0.6 mm'), 'socket rings')
    for sx in (-1, 1):
        circle(s, (sx * ev('conduitX'), 0, ev('baseHeight') - 0.6), 'conduitSocketOD', {'x': 'conduitX'})
        circle(s, (sx * ev('conduitX'), 0, ev('baseHeight') - 0.6), 'conduitSocketOD - 1.6 mm')
    for p in list(s.profiles):
        if abs(p.areaProperties().area * 100 - ann('conduitSocketOD', 'conduitSocketOD - 1.6 mm')) < 1:
            ext(c, p, '1 mm', CUT)
    # 45 deg channels from the socket bottom into the compartment
    s = sk(c, c.xZConstructionPlane, 'socket channels')
    k = 1 / math.sqrt(2)
    for sx in (-1, 1):
        S = (sx * ev('conduitX'), zb + 1.5)
        T = (S[0] - sx * 14 * k, S[1] - 14 * k)
        q = (sx * 3 * k, -3 * k)
        poly(s, [(S[0] + q[0], 0, S[1] + q[1]), (T[0] + q[0], 0, T[1] + q[1]), (T[0] - q[0], 0, T[1] - q[1]), (S[0] - q[0], 0, S[1] - q[1])])
    ext_sym(c, allp(s), '6 mm', CUT)
    # optional M3 set screw retaining each conduit (radial, from the block side)
    for sx in (-1, 1):
        xm = sx * (xo + ev('conduitX')) / 2
        s = sk(c, px(c, xm), 'set screw %+d' % sx)
        circle(s, (xm, 0, ev('baseHeight') - 5), '2.5 mm')
        ext_sym(c, pick(s), xo - ev('conduitX') + 1, CUT)

    # ---- bottom plate pillars (M3 heat-set)
    s = sk(c, pz(c, 'bottomPlateThickness'), 'pillars')
    for (x, y) in pillar_xy():
        circle(s, (x, y, ev('bottomPlateThickness')), '8 mm', {'x': '%.3f mm' % x, 'y': '%.3f mm' % y})
    # up to the split plane: the shell is printed upside down, the pillars then start on the bed
    ext(c, allp(s), 'baseSplitZ - bottomPlateThickness', JOIN)
    s = sk(c, pz(c, 'bottomPlateThickness'), 'pillar inserts')
    for (x, y) in pillar_xy():
        circle(s, (x, y, ev('bottomPlateThickness')), '4 mm')
    ext(c, allp(s), '8 mm', CUT)

    # ---- BaseShell / BaseCrown joint: 4 x M3 x 10 from below, heat-set inserts in the crown
    jp = [(JOINT_R * math.cos(math.radians(a)), JOINT_R * math.sin(math.radians(a))) for a in JOINT_ANGLES]
    s = sk(c, pz(c, 30), 'joint bosses')
    for (x, y) in jp:
        circle(s, (x, y, 30), '9 mm')
    ext(c, allp(s), 'baseSplitZ - 30 mm', JOIN)
    s = sk(c, pz(c, 30), 'joint holes')
    for (x, y) in jp:
        circle(s, (x, y, 30), '3.4 mm')
    ext(c, allp(s), 'baseSplitZ - 30 mm', CUT)
    s = sk(c, pz(c, 30), 'joint counterbores')
    for (x, y) in jp:
        circle(s, (x, y, 30), '6.5 mm')
    ext(c, allp(s), '6 mm', CUT)
    s = sk(c, pz(c, 'baseSplitZ'), 'joint inserts')
    for (x, y) in jp:
        circle(s, (x, y, zs), '4 mm')
    ext(c, allp(s), '5 mm', CUT)

    # ---- raised OLED console: an inclined hollow block standing proud of the front face.
    # Its screen face is inclined by oledAngle; the bottom edge sits on the plinth (oledHingeZ),
    # the top edge meets the body face at oledTopZ. Incline() is shifted outward accordingly.
    I = Incline(c)
    hb = ev('oledBayW') / 2
    t = ev('shellThickness')
    zH, zT = ev('oledHingeZ'), ev('oledTopZ')
    yF = -ev('baseBodyAF') / 2
    y0 = I.H[1]                                   # hinge line, in front of the body face
    yb = yF + 8                                   # block root, buried in the neighbouring walls
    ca, sa = math.cos(math.radians(ev('oledAngle'))), math.sin(math.radians(ev('oledAngle')))
    # console section in the YZ plane: vertical front down to the table, inclined screen face,
    # top meeting the body face at oledTopZ, root buried behind the body face
    s = sk(c, c.yZConstructionPlane, 'OLED console')
    # behind the plinth wall (y > yF) the console stops at z = t to leave room for the bottom plate
    poly(s, [(0, yb, t), (0, yF, t), (0, yF, 0), (0, y0, 0), (0, y0, zH), (0, yF, zT), (0, yb, zT)])
    ext_sym(c, pick(s), 'oledBayW', JOIN)
    # hollow: t walls on the front, the screen and the roof; open at the bottom (no floor, so the shell
    # prints upside down without a bridge) and into the base behind
    ta = math.tan(math.radians(ev('oledAngle')))
    off = t / ca                                    # inner screen line offset along y
    z1 = zH - (off - t) / ta                        # inner screen line meets the inner front wall
    yR = y0 + (zT - t - zH) * ta + off
    s = sk(c, c.yZConstructionPlane, 'OLED console hollow')
    poly(s, [(0, y0 + t, -1), (0, y0 + t, z1), (0, yR, zT - t), (0, yb + 6, zT - t), (0, yb + 6, -1)])
    ext_sym(c, pick(s), 'oledBayW - 2 * shellThickness', CUT)
    ww, wh = ev('oledWinW') / 2, ev('oledWinH') / 2
    s = sk(c, I.plane, 'bezel recess'); I.rect(s, -ww - 5, ww + 5, I.vc - wh - 5, I.vc + wh + 5)
    I.ext(pick(s), '1.2 mm', CUT, outward=False)
    pr = I.offset_plane(-1.2)
    s = sk(c, pr, 'OLED window'); I.rect(s, -ww, ww, I.vc - wh, I.vc + wh, -1.2)
    I.ext(pick(s), '10 mm', CUT, outward=False)
    pin = I.offset_plane(-t)
    ub = ev('oledPocketW') / 2 + 6.5
    s = sk(c, pin, 'OLED bosses')
    for su in (-1, 1):
        circle(s, I.Q(su * ub, I.vc, -t), '7 mm')
    I.ext(allp(s), '5 mm', JOIN, outward=False)
    s = sk(c, pin, 'OLED boss holes')
    for su in (-1, 1):
        circle(s, I.Q(su * ub, I.vc, -t), '2.5 mm')
    I.ext(allp(s), '5 mm', CUT, outward=False)

    # ---- rear vents + DC jack
    yr = ev('baseBodyAF') / 2
    s = sk(c, py(c, 'baseBodyAF / 2'), 'rear vents')
    for xc in (-6, -2, 2, 6):
        rect(s, (xc - 1, yr, 23), (xc + 1, yr, 32))
    ext_sym(c, allp(s), '2 * shellThickness + 2 mm', CUT)
    pj = radial_plane(c, 120, 'baseBodyAF / 2')
    s = sk(c, pj, 'DC jack')
    r = ev('baseBodyAF') / 2
    circle(s, (r * math.cos(math.radians(120)), r * math.sin(math.radians(120)), JACK_Z), '8 mm')
    ext_sym(c, pick(s), '2 * shellThickness + 4 mm', CUT)

    # ---- split at baseSplitZ: BaseShell (z 0 to split) and BaseCrown (split to top), both printed upside down
    sf = c.features.splitBodyFeatures
    sf.add(sf.createInput(body0(c), pz(c, 'baseSplitZ'), True))
    upper = max(list(c.bRepBodies), key=lambda b: b.boundingBox.maxPoint.z)
    cc = child(base, 'BaseCrown')
    cc.features.copyPasteBodies.add(upper)
    body0(cc).name = 'BaseCrown'
    c.features.removeFeatures.add(upper)
    body0(c).name = 'BaseShell'
    print('BaseShell', c.bRepBodies.count, round(body0(c).volume * 1000), 'BaseCrown', round(body0(cc).volume * 1000))

    # =============== BottomPlate
    c = child(base, 'BottomPlate')
    s = sk(c, pz(c, 0), 'plate'); ngon(s, 12, 'baseAF - 2 * shellThickness - 2 * assemblyClearance', 0)
    ext(c, pick(s), 'bottomPlateThickness', NB, 'BottomPlate')
    s = sk(c, pz(c, 0), 'screw holes')
    for (x, y) in pillar_xy():
        circle(s, (x, y, 0), '3.4 mm', {'x': '%.3f mm' % x, 'y': '%.3f mm' % y})
    ext(c, allp(s), 'bottomPlateThickness', CUT)
    s = sk(c, pz(c, 0), 'counterbores')
    for (x, y) in pillar_xy():
        circle(s, (x, y, 0), '6.5 mm')
    ext(c, allp(s), '1.8 mm', CUT)
    s = sk(c, pz(c, 0), 'vents')
    for xc in range(-16, 6, 6):
        rect(s, (xc - 1.25, -12, 0), (xc + 1.25, 12, 0))
    ext(c, allp(s), 'bottomPlateThickness', CUT)
    # tray bosses (M3 heat-set) and pump holder screw holes
    s = sk(c, pz(c, 'bottomPlateThickness'), 'tray bosses')
    for (x, y) in TRAY_HOLES:
        circle(s, (x, y, ev('bottomPlateThickness')), '8 mm')
    ext(c, allp(s), '4 mm', JOIN)
    s = sk(c, pz(c, 'bottomPlateThickness'), 'tray inserts')
    for (x, y) in TRAY_HOLES:
        circle(s, (x, y, ev('bottomPlateThickness')), '4 mm')
    ext(c, allp(s), '4 mm', CUT)
    s = sk(c, pz(c, 0), 'pump holder holes')
    for (x, y) in PUMP_HOLES:
        circle(s, (x, y, 0), '3.4 mm')
    ext(c, allp(s), 'bottomPlateThickness', CUT)
    s = sk(c, pz(c, 0), 'pump holder counterbores')
    for (x, y) in PUMP_HOLES:
        circle(s, (x, y, 0), '6.5 mm')
    ext(c, allp(s), '1.8 mm', CUT)
    s = sk(c, pz(c, 0), 'feet')
    for a in (0, 90, 180, 270):
        circle(s, (50 * math.cos(math.radians(a)), 50 * math.sin(math.radians(a)), 0), '10 mm')
    ext(c, allp(s), '1 mm', CUT)
    print('BottomPlate', round(body0(c).volume * 1000))

    # =============== TubeSeatPlate
    c = child(base, 'TubeSeatPlate')
    z0 = ev('seatPlateZ')
    s = sk(c, pz(c, 'seatPlateZ'), 'seat'); circle(s, (0, 0, z0), 'ledRingOD', 'origin')
    ext(c, pick(s), 'seatPlateThickness', NB, 'TubeSeatPlate')
    chamfer_edges(c, list(face_z(body0(c), False).edges), 'seatChamfer')
    zt = ev('tubeBottomZ')
    s = sk(c, pz(c, 'tubeBottomZ'), 'gasket groove')
    circle(s, (0, 0, zt), 'tubeOD + 1 mm', 'origin'); circle(s, (0, 0, zt), 'tubeID - 1 mm', 'origin')
    ext(c, pick(s, ann('tubeOD + 1 mm', 'tubeID - 1 mm')), 'gasketDepth', CUT, neg=True)
    s = sk(c, pz(c, 'seatPlateZ'), 'LED cable hole')
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    circle(s, (-rc, 0, z0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    ext(c, pick(s), 'seatPlateThickness', CUT)
    print('TubeSeatPlate', round(body0(c).volume * 1000))


def lid_socket_axis(sx):
    """Mouth reference point M on the lid side face and outward-down axis a (XZ plane)."""
    k = 1 / math.sqrt(2)
    M = (sx * ev('lidAF') / 2, ev('lidSocketZ'))
    a = (sx * k, -k)
    return M, a


def stage_lid():
    R = root()
    reset('Lid')
    lid = child(R, 'Lid')
    c = child(lid, 'LidShell')
    zb, zt = ev('lidBottomZ'), ev('lidTopZ')
    s = sk(c, pz(c, 'lidBottomZ'), 'lid outline'); ngon(s, 12, 'lidAF', zb)
    ext(c, pick(s), 'lidHeight', NB, 'LidShell')
    chamfer_edges(c, list(face_z(body0(c), True).edges), 'lidTopChamfer')
    chamfer_edges(c, list(face_z(body0(c), False).edges), 'chamferSize')
    shell(c, [face_z(body0(c), False)], 'shellThickness')

    # ---- panels + lit slots (radial light from the upper module)
    al = ev('lidAF') / 2
    s = sk(c, pz(c, 'lidBottomZ + 2.5 mm'), 'lid panels')
    radial_rects(s, 12, al - ev('panelDepth'), al + 5, 10, zb + 2.5)
    ext(c, allp(s), '11.5 mm', CUT)
    z1 = ev('tubeTopZ') - 3 - ev('slotH')
    s = sk(c, pz(c, 'tubeTopZ - 3 mm - slotH'), 'lid lit slots')
    radial_rects(s, 12, ev('ringPocketD') / 2 - 1, al + 5, ev('slotW') / 2, z1)
    ext(c, allp(s), 'slotH', CUT)

    # ---- inclined conduit sockets (left electrical, right pneumatic)
    rs, rb = ev('conduitSocketOD') / 2, ev('conduitSocketID') / 2
    for sx in (-1, 1):
        M, a = lid_socket_axis(sx)
        p = (-a[1] * sx, a[0] * sx)  # perpendicular, pointing up/outward
        p = (abs(p[0]) * sx, abs(p[1]))
        A0 = (M[0] + 3 * a[0], M[1] + 3 * a[1])
        A1 = (M[0] - 16 * a[0], M[1] - 16 * a[1])
        s = sk(c, c.xZConstructionPlane, 'socket boss %+d' % sx)
        ln = poly(s, [(A0[0], 0, A0[1]), (A1[0], 0, A1[1]), (A1[0] + rs * p[0], 0, A1[1] + rs * p[1]), (A0[0] + rs * p[0], 0, A0[1] + rs * p[1])])
        revolve(c, pick(s), JOIN, axis=ln[0])
        B1 = (M[0] - 9 * a[0], M[1] - 9 * a[1])
        C1 = (M[0] - 14 * a[0], M[1] - 14 * a[1])
        A0b = (M[0] + 4 * a[0], M[1] + 4 * a[1])
        s = sk(c, c.xZConstructionPlane, 'socket bore %+d' % sx)
        ln = poly(s, [(A0b[0], 0, A0b[1]), (C1[0], 0, C1[1]), (C1[0] + 3 * p[0], 0, C1[1] + 3 * p[1]),
                      (B1[0] + 3 * p[0], 0, B1[1] + 3 * p[1]), (B1[0] + rb * p[0], 0, B1[1] + rb * p[1]),
                      (A0b[0] + rb * p[0], 0, A0b[1] + rb * p[1])])
        revolve(c, pick(s), CUT, axis=ln[0])
    # the socket bosses reach 1.3 mm above the lid top: trim them flush (the lid prints top face down)
    s = sk(c, pz(c, 'lidTopZ'), 'top trim'); circle(s, (0, 0, zt), 'lidOD + 20 mm', 'origin')
    ext(c, pick(s), '10 mm', CUT)

    # ---- LED module + inner plate pocket
    s = sk(c, pz(c, 'lidBottomZ'), 'module pocket'); circle(s, (0, 0, zb), 'ringPocketD', 'origin')
    ext(c, pick(s), 'tubeTopZ - lidBottomZ + seatPlateThickness', CUT)
    # ---- inner plate bosses (M3 heat-set) hanging from the top
    zp = ev('tubeTopZ') + ev('seatPlateThickness')
    pts = [(46 * math.cos(math.radians(a)), 46 * math.sin(math.radians(a))) for a in PILLAR_ANGLES]
    s = sk(c, pz(c, 'tubeTopZ + seatPlateThickness'), 'plate bosses')
    for (x, y) in pts:
        circle(s, (x, y, zp), '8 mm')
    ext(c, allp(s), 'lidTopZ - tubeTopZ - seatPlateThickness - 1 mm', JOIN)
    s = sk(c, pz(c, 'tubeTopZ + seatPlateThickness'), 'plate inserts')
    for (x, y) in pts:
        circle(s, (x, y, zp), '4 mm')
    ext(c, allp(s), '8 mm', CUT)
    # ---- fill opening + decorative groove
    s = sk(c, pz(c, 'lidTopZ - shellThickness - 1 mm'), 'fill opening')
    circle(s, (0, 0, zt - ev('shellThickness') - 1), 'fillCapD', 'origin')
    ext(c, pick(s), 'shellThickness + 2 mm', CUT)
    s = sk(c, pz(c, 'lidTopZ'), 'top groove')
    circle(s, (0, 0, zt), 'fillCapD + 14 mm', 'origin'); circle(s, (0, 0, zt), 'fillCapD + 11 mm', 'origin')
    ext(c, pick(s, ann('fillCapD + 14 mm', 'fillCapD + 11 mm')), 'panelDepth', CUT, neg=True)
    print('LidShell bodies', c.bRepBodies.count, round(body0(c).volume * 1000))

    # =============== LidInnerPlate
    c = child(lid, 'LidInnerPlate')
    z0 = ev('tubeTopZ')
    s = sk(c, pz(c, 'tubeTopZ'), 'plate'); circle(s, (0, 0, z0), 'ringPocketD - 2 * assemblyClearance', 'origin')
    ext(c, pick(s), 'seatPlateThickness', NB, 'LidInnerPlate')
    s = sk(c, pz(c, 'tubeTopZ'), 'plate holes')
    circle(s, (0, 0, z0), 'fillPortD', 'origin')
    circle(s, (25, 0, z0), 'hoseOD + 1 mm', {'x': '25 mm'})
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    circle(s, (-rc, 0, z0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    for (x, y) in pts:
        circle(s, (x, y, z0), '3.4 mm')
    ext(c, allp(s), 'seatPlateThickness', CUT)
    s = sk(c, pz(c, 'tubeTopZ'), 'counterbores')
    for (x, y) in pts:
        circle(s, (x, y, z0), '6.5 mm')
    ext(c, allp(s), '1.8 mm', CUT)
    s = sk(c, pz(c, 'tubeTopZ'), 'gasket groove')
    circle(s, (0, 0, z0), 'tubeOD + 1 mm', 'origin'); circle(s, (0, 0, z0), 'tubeID - 1 mm', 'origin')
    ext(c, pick(s, ann('tubeOD + 1 mm', 'tubeID - 1 mm')), 'gasketDepth', CUT)
    s = sk(c, pz(c, 'tubeTopZ + seatPlateThickness'), 'vent notch')
    rect(s, (-2, ev('fillPortD') / 2 - 1, z0 + 3), (2, ev('fillPortD') / 2 + 4, z0 + 3))
    ext(c, pick(s), '1 mm', CUT, neg=True)
    print('LidInnerPlate', round(body0(c).volume * 1000))

    # =============== FillCap (removable fill access, concealed atmospheric vent)
    c = child(lid, 'FillCap')
    s = sk(c, pz(c, 'lidTopZ'), 'cap'); circle(s, (0, 0, zt), 'fillCapD + 8 mm', 'origin')
    ext(c, pick(s), '2.5 mm', NB, 'FillCap')
    s = sk(c, pz(c, 'lidTopZ'), 'plug'); circle(s, (0, 0, zt), 'fillCapD - 2 * assemblyClearance', 'origin')
    ext(c, pick(s), 'shellThickness + 2 mm', JOIN, neg=True)
    chamfer_edges(c, list(face_z(body0(c), True).edges), '1 mm')
    # vent: 4 grooves along the plug + 4 radial grooves under the rim (labyrinth, hidden)
    s = sk(c, pz(c, 'lidTopZ'), 'vent grooves')
    r = ev('fillCapD') / 2
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        u = (math.cos(ang), math.sin(ang)); t = (-u[1], u[0])
        pts4 = [r - 1.2, r + 5]
        poly(s, [((pts4[0]) * u[0] + 0.6 * t[0], (pts4[0]) * u[1] + 0.6 * t[1], zt), ((pts4[1]) * u[0] + 0.6 * t[0], (pts4[1]) * u[1] + 0.6 * t[1], zt),
                 ((pts4[1]) * u[0] - 0.6 * t[0], (pts4[1]) * u[1] - 0.6 * t[1], zt), ((pts4[0]) * u[0] - 0.6 * t[0], (pts4[0]) * u[1] - 0.6 * t[1], zt)])
    ext(c, allp(s), 'shellThickness + 2 mm', CUT, neg=True)
    ext(c, allp(s), '0.8 mm', CUT)
    s = sk(c, pz(c, 'lidTopZ + 2.5 mm'), 'grip')
    circle(s, (0, 0, zt + 2.5), 'fillCapD - 6 mm', 'origin'); circle(s, (0, 0, zt + 2.5), 'fillCapD - 9 mm', 'origin')
    ext(c, pick(s, ann('fillCapD - 6 mm', 'fillCapD - 9 mm')), '0.8 mm', CUT, neg=True)
    print('FillCap', round(body0(c).volume * 1000))


def radial_rects(s, n, r0, r1, hw, z, a0=-90.0):
    """n rectangles from radius r0 to r1, half-width hw, centred on azimuths a0 + k*360/n."""
    for k in range(n):
        a = math.radians(a0 + k * 360.0 / n)
        u = (math.cos(a), math.sin(a)); t = (-u[1], u[0])
        poly(s, [(r0 * u[0] + hw * t[0], r0 * u[1] + hw * t[1], z), (r1 * u[0] + hw * t[0], r1 * u[1] + hw * t[1], z),
                 (r1 * u[0] - hw * t[0], r1 * u[1] - hw * t[1], z), (r0 * u[0] - hw * t[0], r0 * u[1] - hw * t[1], z)])


def annulus_body(c, z, D, d, h, op, name=None, neg=False):
    s = sk(c, pz(c, z), name or 'ring')
    zv = ev(z)
    circle(s, (0, 0, zv), D, 'origin'); circle(s, (0, 0, zv), d, 'origin')
    return ext(c, pick(s, ann(D, d)), h, op, name=name, neg=neg)


def stage_led():
    R = root()
    for n in ('LowerLighting', 'UpperLighting', 'SpecimenTube'):
        reset(n)
    low = child(R, 'LowerLighting')
    z0 = ev('tubeBottomZ')

    # ---- LEDRingHolder (opaque, printed)
    c = child(low, 'LEDRingHolder')
    annulus_body(c, 'tubeBottomZ', 'ledRingOD', 'ledRingID', 'ledHolderFloor', NB, 'LEDRingHolder')
    annulus_body(c, 'tubeBottomZ + ledHolderFloor', 'ledRingOD', 'ledRingOD - 2 * ledHolderWall',
                 'tubeInsertionDepth - ledHolderFloor', JOIN)
    s = sk(c, pz(c, 'tubeBottomZ + 3 mm'), 'radial windows')
    radial_rects(s, 12, ev('ledRingOD') / 2 - ev('ledHolderWall') - 1, ev('ledRingOD') / 2 + 1, ev('slotW') / 2 + 1, z0 + 3)
    ext(c, allp(s), '3 mm', CUT)
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    rw = ev('ledRingOD') / 2 - ev('ledHolderWall') / 2
    s = sk(c, pz(c, 'tubeBottomZ'), 'cable + screw holes')
    circle(s, (-rc, 0, z0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    ext(c, pick(s), 'ledHolderFloor', CUT)
    zt = z0 + ev('tubeInsertionDepth')
    s = sk(c, pz(c, 'tubeBottomZ + tubeInsertionDepth'), 'retainer pilots')
    for a in (15, 135, 255):
        circle(s, (rw * math.cos(math.radians(a)), rw * math.sin(math.radians(a)), zt), '1.6 mm')
    ext(c, allp(s), '5 mm', CUT, neg=True)

    # ---- LEDRingPCB (reference)
    c = child(low, 'LEDRingPCB')
    annulus_body(c, 'tubeBottomZ + ledHolderFloor', 'ledPcbOD', 'ledPcbID', 'ledPcbThickness', NB, 'LEDRingPCB')
    # 24 x WS2812B 5050 (tangential, as on pcb/led_ring) + 0603 decoupling capacitors in the gaps
    zl = z0 + ev('ledHolderFloor') + ev('ledPcbThickness')

    def box(s, a, r, du, dv, hu, hv):
        u = (-math.sin(a), math.cos(a)); n = (math.cos(a), math.sin(a))
        cx, cy = r * n[0] + du * u[0] + dv * n[0], r * n[1] + du * u[1] + dv * n[1]
        poly(s, [(cx + su * hu * u[0] + sv * hv * n[0], cy + su * hu * u[1] + sv * hv * n[1], zl)
                 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    s = sk(c, pz(c, 'tubeBottomZ + ledHolderFloor + ledPcbThickness'), 'LEDs')
    for k in range(LED_COUNT):
        box(s, math.radians(7.5 + 15 * k), LED_R, 0, 0, LED_SIZE / 2, LED_SIZE / 2)
    ext(c, allp(s), LED_H, JOIN)
    s = sk(c, pz(c, 'tubeBottomZ + ledHolderFloor + ledPcbThickness'), 'capacitors')
    for k in range(LED_COUNT):
        if k == 11:
            continue   # the gap at 180 deg holds the wire pads
        box(s, math.radians(15 + 15 * k), 48.0, -1.5, -1.6, 0.8, 0.4)
    ext(c, allp(s), '0.8 mm', JOIN)

    # ---- LEDDiffuser (translucent PETG / frosted PMMA): top ring + inner skirt + outer skirt
    c = child(low, 'LEDDiffuser')
    di = 'ledRingID + 2 * assemblyClearance'
    do = 'ledRingOD - 2 * ledHolderWall - 2 * assemblyClearance'
    annulus_body(c, 'tubeBottomZ + tubeInsertionDepth - ledDiffuserThickness', do, di, 'ledDiffuserThickness', NB, 'LEDDiffuser')
    annulus_body(c, 'tubeBottomZ + ledHolderFloor', di + ' + 2 * ledSkirtThickness', di,
                 'tubeInsertionDepth - ledHolderFloor - ledDiffuserThickness', JOIN)
    annulus_body(c, 'tubeBottomZ + 3 mm + 0.4 mm', do, do + ' - 2 * ledSkirtThickness',
                 'tubeInsertionDepth - 3.4 mm - ledDiffuserThickness', JOIN)

    # ---- LEDRetainer (opaque, segmented accent windows)
    c = child(low, 'LEDRetainer')
    annulus_body(c, 'tubeBottomZ + tubeInsertionDepth', 'ledRingOD', 'ledRingOD - 2 * ledRetainerWidth', 'ledAccentHeight', NB, 'LEDRetainer')
    zr = zt
    hw = (ev('ledRingOD') / 2) * math.tan(math.radians(ev('ledWindowAngle')) / 2)
    s = sk(c, pz(c, 'tubeBottomZ + tubeInsertionDepth'), 'accent notches')
    radial_rects(s, 12, ev('ledRingOD') / 2 - ev('ledRetainerWidth') + 1.5, ev('ledRingOD') / 2 + 1, hw, zr)
    ext(c, allp(s), 'ledAccentHeight', CUT)
    s = sk(c, pz(c, 'tubeBottomZ + tubeInsertionDepth'), 'retainer screws')
    for a in (15, 135, 255):
        circle(s, (rw * math.cos(math.radians(a)), rw * math.sin(math.radians(a)), zr), '2.2 mm')
    ext(c, allp(s), 'ledAccentHeight', CUT)
    s = sk(c, pz(c, 'tubeBottomZ + tubeInsertionDepth + ledAccentHeight'), 'retainer heads')
    for a in (15, 135, 255):
        circle(s, (rw * math.cos(math.radians(a)), rw * math.sin(math.radians(a)), zr + ev('ledAccentHeight')), '4 mm')
    ext(c, allp(s), '1 mm', CUT, neg=True)

    # ---- UpperLighting: the same four parts, flipped 180 deg about X
    up = child(R, 'UpperLighting')
    m = adsk.core.Matrix3D.create()
    m.setToRotation(math.pi, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Point3D.create(0, 0, 0))
    m.translation = adsk.core.Vector3D.create(0, 0, (ev('tubeBottomZ') + ev('tubeTopZ')) / 10.0)
    for o in list(low.occurrences):
        up.occurrences.addExistingComponent(o.component, m)

    # ---- SpecimenTube (reference) + bottom closure to validate
    c = child(R, 'SpecimenTube')
    annulus_body(c, 'tubeBottomZ', 'tubeOD', 'tubeID', 'tubeHeight', NB, 'SpecimenTube')
    s = sk(c, pz(c, 'tubeBottomZ'), 'bottom disk'); circle(s, (0, 0, z0), 'tubeID', 'origin')
    ext(c, pick(s), '3 mm', NB, 'BottomDisk (to validate)')
    set_opacity(c, 0.25)
    for n in ('LEDRingHolder', 'LEDRingPCB', 'LEDDiffuser', 'LEDRetainer'):
        print(n, [round(b.volume * 1000) for b in find(n).bRepBodies])


def front_face(body, n):
    best, wmax = None, None
    for f, fn in planar_faces(body):
        if abs(fn.x - n[0]) < 0.02 and abs(fn.y - n[1]) < 0.02 and abs(fn.z - n[2]) < 0.02:
            p = f.pointOnFace
            w = p.y * 10 * n[1] + p.z * 10 * n[2]
            if wmax is None or w > wmax:
                best, wmax = f, w
    return best


def stage_internals():
    R = root()
    base = child(R, 'Base')
    for n in ('OLEDHolder', 'OLEDBezel', 'OLEDBracket', 'ElectronicsTray', 'PumpHolder', 'SlotDiffusers'):
        for o in list(base.occurrences):
            if o.component.name == n:
                o.deleteMe()
    t = ev('shellThickness')
    ww, wh = ev('oledWinW') / 2, ev('oledWinH') / 2
    pw, ph, pd = ev('oledPocketW') / 2, ev('oledPocketH') / 2, ev('oledPocketDepth')
    ub = pw + 6.5

    # ---- OLEDBezel: chamfered frame pressed into the recess around the window
    c = child(base, 'OLEDBezel')
    I = Incline(c)
    s = sk(c, I.offset_plane(-1.2), 'bezel')
    I.rect(s, -ww - 5 + 0.25, ww + 5 - 0.25, I.vc - wh - 5 + 0.25, I.vc + wh + 5 - 0.25, -1.2)
    I.ext(pick(s), '2.5 mm', NB, outward=True, name='OLEDBezel')
    s = sk(c, I.offset_plane(-1.2), 'bezel window')
    I.rect(s, -ww, ww, I.vc - wh, I.vc + wh, -1.2)
    I.ext(pick(s), '2.5 mm', CUT, outward=True)
    chamfer_edges(c, list(front_face(body0(c), I.n).edges), '0.8 mm')

    # ---- OLEDHolder: frame behind the panel, PCB inserted from inside
    c = child(base, 'OLEDHolder')
    I = Incline(c)
    fw = 2.5
    s = sk(c, I.offset_plane(-t), 'holder frame')
    I.rect(s, -pw - fw, pw + fw, I.vc - ph - fw, I.vc + ph + fw, -t)
    I.ext(pick(s), 'oledPocketDepth', NB, outward=False, name='OLEDHolder')
    s = sk(c, I.offset_plane(-t - pd + 3), 'holder ears')
    for su in (-1, 1):
        I.rect(s, su * (pw + fw - 0.5), su * (ub + 4), I.vc - 5, I.vc + 5, -t - pd + 3)
    I.ext(allp(s), '3 mm', JOIN, outward=False)
    s = sk(c, I.offset_plane(-t), 'holder pocket')
    I.rect(s, -pw, pw, I.vc - ph, I.vc + ph, -t)
    I.ext(pick(s), 'oledPocketDepth', CUT, outward=False)
    s = sk(c, I.offset_plane(-t - pd + 3), 'ear holes')
    for su in (-1, 1):
        circle(s, I.Q(su * ub, I.vc, -t - pd + 3), '3.2 mm')
    I.ext(allp(s), '3 mm', CUT, outward=False)
    s = sk(c, I.offset_plane(-t - pd), 'bracket pilots')
    for su in (-1, 1):
        circle(s, I.Q(su * (pw + fw / 2), I.vc, -t - pd), '1.6 mm')
    I.ext(allp(s), '5 mm', CUT, outward=True)

    # ---- OLEDBracket: removable retaining plate with connector / cable slot
    c = child(base, 'OLEDBracket')
    I = Incline(c)
    s = sk(c, I.offset_plane(-t - pd), 'bracket')
    I.rect(s, -pw - fw, pw + fw, I.vc - ph - fw, I.vc + ph + fw, -t - pd)
    I.ext(pick(s), '2 mm', NB, outward=False, name='OLEDBracket')
    s = sk(c, I.offset_plane(-t - pd), 'bracket cutouts')
    I.rect(s, -7, 7, I.vc + ph - 6, I.vc + ph + fw + 1, -t - pd)
    I.rect(s, -pw + 4, pw - 4, I.vc - ph + 4, I.vc + 2, -t - pd)
    for su in (-1, 1):
        circle(s, I.Q(su * (pw + fw / 2), I.vc, -t - pd), '2.2 mm')
    I.ext(allp(s), '2 mm', CUT, outward=False)

    # ---- ElectronicsTray (controller), screwed on bottom plate bosses
    c = child(base, 'ElectronicsTray')
    s = sk(c, pz(c, TRAY_Z), 'tray'); rect(s, (-30, 22, TRAY_Z), (30, 52, TRAY_Z))
    ext(c, pick(s), '2.5 mm', NB, 'ElectronicsTray')
    zt = TRAY_Z + 2.5
    my = 37.0
    mh = [(sx * ev('mcuHoleX') / 2, my + sy * ev('mcuHoleY') / 2) for sx in (-1, 1) for sy in (-1, 1)]
    s = sk(c, pz(c, zt), 'MCU standoffs')
    for (x, y) in mh:
        circle(s, (x, y, zt), '6 mm', {'x': 'mcuHoleX / 2'})
    ext(c, allp(s), '5 mm', JOIN)
    s = sk(c, pz(c, TRAY_Z), 'holes')
    for (x, y) in mh:
        circle(s, (x, y, TRAY_Z), '2.5 mm')
    for (x, y) in TRAY_HOLES:
        circle(s, (x, y, TRAY_Z), '3.4 mm')
    ext(c, allp(s), '7.5 mm', CUT)
    s = sk(c, pz(c, TRAY_Z), 'cable tie slots')
    for x in (-20, 20):
        rect(s, (x - 1.5, 24, TRAY_Z), (x + 1.5, 28, TRAY_Z))
    ext(c, allp(s), '2.5 mm', CUT)

    # ---- PumpHolder: two saddles + rails, screwed from below through the bottom plate
    c = child(base, 'PumpHolder')
    z0 = ev('bottomPlateThickness')
    pyc, pzc = PUMP_AXIS
    s = sk(c, pz(c, 'bottomPlateThickness'), 'rails')
    for sy in (-1, 1):
        rect(s, (PUMP_X[0] - 6, sy * 13, z0), (PUMP_X[1] + 6, sy * 21, z0))
    ext(c, allp(s), '4 mm', NB, 'PumpHolder')
    s = sk(c, pz(c, 'bottomPlateThickness'), 'saddles')
    for x in PUMP_X:
        rect(s, (x - 4, -21, z0), (x + 4, 21, z0))
    ext(c, allp(s), pzc - z0, JOIN)
    xm = (PUMP_X[0] + PUMP_X[1]) / 2
    s = sk(c, px(c, xm), 'cradle'); circle(s, (xm, pyc, pzc), 'pumpD + 2 * assemblyClearance')
    ext_sym(c, pick(s), '80 mm', CUT)
    s = sk(c, pz(c, 9), 'tie slots')
    for x in PUMP_X:
        rect(s, (x - 2, -25, 9), (x + 2, 25, 9))
    ext(c, allp(s), '2 mm', CUT)
    s = sk(c, pz(c, 'bottomPlateThickness'), 'inserts')
    for (x, y) in PUMP_HOLES:
        circle(s, (x, y, z0), '4 mm')
    ext(c, allp(s), '4 mm', CUT)

    # ---- SlotDiffusers: translucent inserts for the lower lit slots (all faces except the OLED bay)
    c = child(base, 'SlotDiffusers')
    ab = ev('baseBodyAF') / 2
    sw, sh = ev('slotW') / 2, ev('slotH')
    for k in LIT_FACES:
        a0 = -90 + 30 * k
        s = sk(c, pz(c, 18 + 0.2), 'bar %d' % k)
        radial_rects(s, 1, ab - t, ab, sw - 0.2, 18.2, a0=a0)
        ext(c, pick(s), sh - 0.4, NB, 'SlotDiffuser %02d' % k)
        s = sk(c, pz(c, 16), 'flange %d' % k)
        radial_rects(s, 1, ab - t - 1.2, ab - t, sw + 2, 16, a0=a0)
        ext(c, pick(s), sh + 4, JOIN)
    print('internals ok')


def stage_refs():
    R = root()
    for n in ('ElectronicsRefs', 'Pneumatics'):
        reset(n)
    t = ev('shellThickness')
    e = child(R, 'ElectronicsRefs')
    c = child(e, 'OLEDModule')
    I = Incline(c)
    s = sk(c, I.offset_plane(-t), 'oled')
    I.rect(s, -ev('oledWidth') / 2, ev('oledWidth') / 2, I.vc - ev('oledHeight') / 2, I.vc + ev('oledHeight') / 2, -t)
    I.ext(pick(s), 'oledDepth', NB, outward=False, name='OLED 0.96in')
    c = child(e, 'Controller')
    zt = TRAY_Z + 2.5 + 5
    s = sk(c, pz(c, zt), 'mcu'); rect(s, (-ev('mcuL') / 2, 37 - ev('mcuW') / 2, zt), (ev('mcuL') / 2, 37 + ev('mcuW') / 2, zt))
    ext(c, pick(s), '13 mm', NB, 'Controller (ESP32 devkit, to confirm)')
    c = child(e, 'BuckConverter')
    s = sk(c, pz(c, 'bottomPlateThickness'), 'buck'); rect(s, (28, -32, 3), (50, -15, 3))
    ext(c, pick(s), '6 mm', NB, 'Buck 12V-5V')
    c = child(e, 'DCJack')
    s = sk(c, radial_plane(c, 120, 'baseBodyAF / 2 - shellThickness - 7.2 mm'), 'jack')
    r = ev('baseBodyAF') / 2 - t - 7.2
    circle(s, (r * math.cos(math.radians(120)), r * math.sin(math.radians(120)), JACK_Z), '10 mm')
    ext_sym(c, pick(s), '14 mm', NB, 'DC jack 5.5x2.1')
    c = child(e, 'AccentStrips')
    ab = ev('baseBodyAF') / 2
    for k in LIT_FACES:
        s = sk(c, pz(c, 15), 'strip %d' % k)
        radial_rects(s, 1, ab - t - 3, ab - t - 1.4, 10, 15, a0=-90 + 30 * k)
        ext(c, pick(s), '10 mm', NB, 'LED strip segment %02d' % k)
    for comp_name in ('OLEDModule', 'Controller', 'BuckConverter', 'DCJack', 'AccentStrips'):
        set_opacity(find(comp_name), 0.6)

    p = child(R, 'Pneumatics')
    c = child(p, 'AirPump')
    xm = (PUMP_X[0] + PUMP_X[1]) / 2
    s = sk(c, px(c, xm), 'pump'); circle(s, (xm, PUMP_AXIS[0], PUMP_AXIS[1]), 'pumpD')
    ext_sym(c, pick(s), 'pumpL', NB, 'Air pump 12V (to confirm)')
    c = child(p, 'CheckValve')
    s = sk(c, px(c, VALVE[0]), 'valve'); circle(s, VALVE, '10 mm')
    ext_sym(c, pick(s), '22 mm', NB, 'Check valve')
    c = child(p, 'InternalHose')
    zs = ev('tubeBottomZ') + 3 + 12
    s = sk(c, pz(c, zs), 'hose'); circle(s, (25, 0, zs), 'hoseOD')
    ext(c, pick(s), ev('tubeTopZ') + ev('seatPlateThickness') + 6 - zs, NB, 'Air hose 4 mm')
    c = child(p, 'AirStone')
    s = sk(c, pz(c, ev('tubeBottomZ') + 3), 'stone'); circle(s, (25, 0, ev('tubeBottomZ') + 3), '20 mm')
    ext(c, pick(s), '12 mm', NB, 'Air stone')
    for comp_name in ('AirPump', 'CheckValve', 'InternalHose', 'AirStone'):
        set_opacity(find(comp_name), 0.6)
    print('refs ok')


def stage_conduits():
    R = root()
    reset('Conduits')
    cd = child(R, 'Conduits')
    Rb = ev('conduitBendRadius')
    k = 1 / math.sqrt(2)
    zbb = ev('baseHeight') - ev('conduitInsertionDepth')
    for sx, name in ((-1, 'ElectricalConduit'), (1, 'PneumaticConduit')):
        c = child(cd, name)
        M, a = lid_socket_axis(sx)
        C = (M[0] - sx * Rb * k, M[1] - Rb * k)
        E = (C[0] + sx * Rb, C[1])
        mid = (C[0] + sx * Rb * math.cos(math.radians(22.5)), C[1] + Rb * math.sin(math.radians(22.5)))
        Mend = (M[0] - 7.5 * a[0], M[1] - 7.5 * a[1])   # 0.5 mm short of the socket bottom
        s = sk(c, c.xZConstructionPlane, 'path')
        arc = s.sketchCurves.sketchArcs.addByThreePoints(spt(s, (E[0], 0, E[1])), spt(s, (mid[0], 0, mid[1])), spt(s, (M[0], 0, M[1])))
        Lns = s.sketchCurves.sketchLines
        l1 = Lns.addByTwoPoints(spt(s, (E[0], 0, zbb)), arc.startSketchPoint if abs(arc.startSketchPoint.geometry.distanceTo(spt(s, (E[0], 0, E[1])))) < 1e-6 else arc.endSketchPoint)
        endM = arc.endSketchPoint if abs(arc.endSketchPoint.geometry.distanceTo(spt(s, (M[0], 0, M[1])))) < 1e-6 else arc.startSketchPoint
        Lns.addByTwoPoints(endM, spt(s, (Mend[0], 0, Mend[1])))
        sp = sk(c, pz(c, zbb), 'section'); circle(sp, (E[0], 0, zbb), 'conduitOD')
        sweep(c, pick(sp), l1, NB, name)
        for b in list(c.bRepBodies):          # the sweep can leave an empty body behind
            if b.volume < 1e-6:
                try:
                    b.deleteMe()
                except Exception:
                    b.isLightBulbOn = False
        set_opacity(c, 0.9)
    print('conduits ok')


def all_bodies():
    out = []
    for o in root().allOccurrences:
        if o.childOccurrences.count == 0 or o.bRepBodies.count:
            for b in o.bRepBodies:
                if b.isVisible or True:
                    out.append(b)
    return out


OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')


def stage_check():
    d = L.des()
    bodies = all_bodies()
    res = d.analyzeInterference(d.createInterferenceInput(OC(bodies)))
    lines = ['bodies %d interferences %d' % (len(bodies), res.count)]
    for r in res:
        a, b = r.entityOne, r.entityTwo
        bb = r.interferenceBody.boundingBox
        lines.append('%s / %s  <->  %s / %s : %.2f mm3  bbox %s' % (
            a.assemblyContext.fullPathName if a.assemblyContext else '', a.name,
            b.assemblyContext.fullPathName if b.assemblyContext else '', b.name,
            r.interferenceBody.volume * 1000,
            [round(v * 10, 1) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'interference.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def stage_params():
    up = L.des().userParameters
    for name, expr, unit, cmt in PARAMS:
        p = up.itemByName(name)
        if p:
            p.expression = expr
        else:
            up.add(name, adsk.core.ValueInput.createByString(expr), unit, cmt)
    for n in ('baseAF', 'baseBodyAF', 'baseTopAF', 'lidAF', 'tubeBottomZ', 'seatPlateZ', 'tubeTopZ',
              'lidBottomZ', 'lidTopZ', 'conduitX', 'ringPocketD'):
        print(n, round(ev(n), 2))


# =====================================================================  visual identity
# (lines, azimuth deg, line height mm)
ENGRAVINGS = [
    (['XenoPod V1.0'], 90, 3.2),
    (['BIOLOGICAL', 'CONTAINMENT UNIT'], 210, 2.0),
    (['SPECIMEN 001'], 330, 2.6),
]
TEXT_DEPTH = '0.6 mm'
TEXT_Z = 4.5                      # centre of the plinth flat (plinthHeight - baseStep = 9 mm)


def _sk_vec(s, p0, v):
    a = L.spt(s, p0)
    b = L.spt(s, (p0[0] + v[0], p0[1] + v[1], p0[2] + v[2]))
    return (b.x - a.x, b.y - a.y)


def stage_text():
    c = find('BaseShell')
    # remove a previous engraving (features first, then sketches)
    for f in reversed([f for f in c.features.extrudeFeatures]):
        try:
            pr = f.profile
            if pr.objectType == adsk.fusion.SketchText.classType() and pr.parentSketch.name.startswith('engrave'):
                f.deleteMe()
        except Exception:
            pass
    for s in [s for s in c.sketches if s.name.startswith('engrave')]:
        s.deleteMe()
    r = ev('baseAF') / 2
    for lines, az, h in ENGRAVINGS:
        a = math.radians(az)
        n = (math.cos(a), math.sin(a), 0)
        right = (-math.sin(a), math.cos(a), 0)
        C = (r * n[0], r * n[1], TEXT_Z)
        s = sk(c, radial_plane(c, az, 'baseAF / 2'), 'engrave %d' % az)
        rs = _sk_vec(s, C, right)
        us = _sk_vec(s, C, (0, 0, 1))
        cross = rs[0] * us[1] - rs[1] * us[0]
        ang = round(math.atan2(rs[1], rs[0]) % (2 * math.pi), 6) % (2 * math.pi)
        w, hh = 36.0, h * len(lines) * 1.45
        cs = L.spt(s, C)
        cx, cy = cs.x, cs.y
        ca, sa = 1.0, 0.0                 # Fusion reads the box in the text frame, before the rotation

        def rot(du, dv):
            return adsk.core.Point3D.create(cx + (du * ca - dv * sa) / 10, cy + (du * sa + dv * ca) / 10, 0)

        def make(dx, dy):
            ti = s.sketchTexts.createInput2(chr(10).join(lines), h / 10)
            p0, p1 = rot(-w / 2, -hh / 2), rot(w / 2, hh / 2)
            p0 = adsk.core.Point3D.create(p0.x + dx, p0.y + dy, 0)
            p1 = adsk.core.Point3D.create(p1.x + dx, p1.y + dy, 0)
            ti.setAsMultiLine(p0, p1, adsk.core.HorizontalAlignments.CenterHorizontalAlignment,
                              adsk.core.VerticalAlignments.MiddleVerticalAlignment, 0)
            ti.angle = ang
            ti.fontName = 'Arial'
            ti.isBold = True
            return s.sketchTexts.add(ti)
        # first pass to measure where Fusion puts the rotated box, second pass centred on C
        t = make(0, 0)
        bb = t.boundingBox
        dx = cx - (bb.minPoint.x + bb.maxPoint.x) / 2
        dy = cy - (bb.minPoint.y + bb.maxPoint.y) / 2
        t.deleteMe()
        t = make(dx, dy)
        ei = c.features.extrudeFeatures.createInput(t, CUT)
        ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(TEXT_DEPTH)), NEG)
        try:
            c.features.extrudeFeatures.add(ei)
        except Exception:
            ei = c.features.extrudeFeatures.createInput(t, CUT)
            ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(TEXT_DEPTH)), POS)
            c.features.extrudeFeatures.add(ei)
        bb = t.boundingBox
        print(az, 'rs', [round(v, 2) for v in rs], 'us', [round(v, 2) for v in us], 'cross', round(cross, 2),
              'bbox', [round(v * 10, 1) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)])


# =====================================================================  appearances
LOOK = [
    (('BaseShell', 'BaseCrown', 'BottomPlate', 'TubeSeatPlate', 'OLEDHolder', 'OLEDBezel', 'OLEDBracket', 'ElectronicsTray',
      'PumpHolder', 'LEDRingHolder', 'LEDRetainer', 'LidShell', 'LidInnerPlate', 'FillCap',
      'ElectricalConduit', 'PneumaticConduit'), r'^(Plastic - Matte \(Black\)|Plastique - Mat \(noir\))$'),
    (('LEDDiffuser', 'SlotDiffusers'), r'^(Plastic - Translucent Matte \(Blue\)|Plastique - Translucide mat \(bleu\))$'),
    (('SpecimenTube',), r'^(Glass - Clear|Verre \(transparent\))$'),
]


def stage_look():
    for names, rx in LOOK:
        for n in names:
            comp = find(n)
            if comp:
                print(n, appearance(comp, rx))
    set_opacity(find('SpecimenTube'), 0.3)


# =====================================================================  views, sections, exports
DOCS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'x85'))
EXPORTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exports')
PRINTED = ['BaseShell', 'BaseCrown', 'BottomPlate', 'TubeSeatPlate', 'OLEDHolder', 'OLEDBezel', 'OLEDBracket', 'ElectronicsTray',
           'PumpHolder', 'SlotDiffusers', 'LEDRingHolder', 'LEDDiffuser', 'LEDRetainer', 'LidShell', 'LidInnerPlate', 'FillCap']
VIEWS = {
    'front': ((0, -1, 0), (0, 0, 1)),
    'side': ((1, 0, 0), (0, 0, 1)),
    'top': ((0, 0, 1), (0, 1, 0)),
    'iso': ((0.75, -1, 0.65), (0, 0, 1)),
    'rear-iso': ((-0.8, 1, 0.5), (0, 0, 1)),
}


def _shoot(name, eye_dir, up, w=1600, h=1600, target_z=None, ortho=True):
    vp = L.app().activeViewport
    cam = vp.camera
    tz = (ev('lidTopZ') / 2 if target_z is None else target_z) / 10
    d = 100.0
    cam.target = adsk.core.Point3D.create(0, 0, tz)
    cam.eye = adsk.core.Point3D.create(eye_dir[0] * d, eye_dir[1] * d, tz + eye_dir[2] * d)
    cam.upVector = adsk.core.Vector3D.create(*up)
    cam.cameraType = adsk.core.CameraTypes.OrthographicCameraType if ortho else adsk.core.CameraTypes.PerspectiveCameraType
    cam.isSmoothTransition = False
    vp.camera = cam
    vp.fit()
    os.makedirs(DOCS, exist_ok=True)
    ok = vp.saveAsImageFile(os.path.join(DOCS, name + '.png'), w, h)
    print(name, ok)


def _hide_helpers():
    for comp in L.des().allComponents:
        for s in comp.sketches:
            s.isVisible = False
        for p in comp.constructionPlanes:
            p.isLightBulbOn = False


def stage_views():
    _hide_helpers()
    for n, (e, u) in VIEWS.items():
        _shoot('x85-' + n, e, u)


EXPLODE = {'BaseCrown': 25, 'LowerLighting': 50, 'SpecimenTube': 90, 'UpperLighting': 130, 'Lid': 170, 'Conduits': None}


def stage_exploded():
    R = root()
    saved = []
    try:
        for o in list(R.occurrences) + [o for o in R.allOccurrences if o.component.name == 'BaseCrown']:
            dz = EXPLODE.get(o.component.name, 0)
            saved.append((o, o.transform2.copy(), o.isLightBulbOn))
            if dz is None:
                o.isLightBulbOn = False
            elif dz:
                m = o.transform2
                t = m.translation
                t.z += dz / 10
                m.translation = t
                o.transform2 = m
        _shoot('x85-exploded', (0.75, -1, 0.45), (0, 0, 1), 1400, 2000, target_z=(ev('lidTopZ') + 160) / 2)
    finally:
        for o, m, vis in saved:
            o.transform2 = m
            o.isLightBulbOn = vis


def stage_sections():
    d = L.des()
    R = root()
    an = d.analyses.sectionAnalyses
    for name, plane, eye in (('x85-section-xz', R.xZConstructionPlane, (0, -1, 0)),
                             ('x85-section-yz', R.yZConstructionPlane, (1, 0, 0))):
        sec = an.add(an.createInput(plane, 0.0))
        try:
            _shoot(name, eye, (0, 0, 1))
        finally:
            sec.deleteMe()


def _rot(axis, deg):
    a = math.radians(deg)
    c_, s_ = math.cos(a), math.sin(a)
    if axis == 'x':
        return ((1, 0, 0), (0, c_, -s_), (0, s_, c_))
    return ((c_, 0, s_), (0, 1, 0), (-s_, 0, c_))


# candidate print orientations: the 6 axis-aligned ones, plus tilts about X for the inclined OLED parts
ORIENTS = [('as modelled', _rot('x', 0)), ('upside down', _rot('x', 180)), ('on +Y face', _rot('x', 90)),
           ('on -Y face', _rot('x', -90)), ('on +X face', _rot('y', -90)), ('on -X face', _rot('y', 90))]
ORIENTS += [('tilted %+d about X' % d, _rot('x', d)) for d in (30, -30, 60, -60, 120, -120, 150, -150)]
OVERHANG_NZ = -0.71          # faces steeper than 45 deg from vertical need support


def _mesh(comp):
    tris = []
    for b in comp.bRepBodies:
        if not b.isSolid or b.volume < 1e-6:
            continue
        mc = b.meshManager.createMeshCalculator()
        mc.setQuality(adsk.fusion.TriangleMeshQualityOptions.LowQualityTriangleMesh)
        m = mc.calculate()
        p, ix = m.nodeCoordinatesAsDouble, m.nodeIndices
        for i in range(0, len(ix), 3):
            tris.append([(p[3 * j] * 10, p[3 * j + 1] * 10, p[3 * j + 2] * 10) for j in ix[i:i + 3]])
    return tris


def _score(tris, R):
    pts = [[tuple(sum(R[r][k] * v[k] for k in range(3)) for r in range(3)) for v in t] for t in tris]
    zmin = min(v[2] for t in pts for v in t)
    zmax = max(v[2] for t in pts for v in t)
    over = contact = 0.0
    for t in pts:
        u = [t[1][k] - t[0][k] for k in range(3)]
        w = [t[2][k] - t[0][k] for k in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        a2 = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if a2 == 0:
            continue
        nz = n[2] / a2
        zc = (t[0][2] + t[1][2] + t[2][2]) / 3
        if nz < -0.99 and zc < zmin + 0.05:
            contact += a2 / 2
        elif nz < OVERHANG_NZ and zc > zmin + 0.05:
            over += a2 / 2
    return over, contact, zmax - zmin


def _orient(comp):
    tris = _mesh(comp)
    best = None
    for name, R in ORIENTS:
        over, contact, h = _score(tris, R)
        # prefer axis-aligned orientations unless a tilt saves real support
        score = over - 0.05 * contact + (40 if 'tilted' in name else 0)
        if best is None or score < best[0]:
            best = (score, name, R, over, contact, h)
    return best[1:]


def _print_mesh(comp, R):
    """Fine mesh of comp rotated by R, lying on z = 0 and centred on the origin: [(vertices, triangles)] per body."""
    out = []
    for b in comp.bRepBodies:
        if not b.isSolid or b.volume < 1e-6:
            continue
        mc = b.meshManager.createMeshCalculator()
        mc.setQuality(adsk.fusion.TriangleMeshQualityOptions.HighQualityTriangleMesh)
        m = mc.calculate()
        p, ix = m.nodeCoordinatesAsDouble, m.nodeIndices
        vs = []
        for j in range(0, len(p), 3):
            v = (p[j] * 10, p[j + 1] * 10, p[j + 2] * 10)
            vs.append(tuple(sum(R[r][k] * v[k] for k in range(3)) for r in range(3)))
        out.append((vs, [tuple(ix[i:i + 3]) for i in range(0, len(ix), 3)]))
    allv = [v for vs, _ in out for v in vs]
    lo = [min(v[i] for v in allv) for i in range(3)]
    hi = [max(v[i] for v in allv) for i in range(3)]
    sh = (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
    out = [([(v[0] + sh[0], v[1] + sh[1], v[2] + sh[2]) for v in vs], ts) for vs, ts in out]
    return out, [round(hi[i] - lo[i], 1) for i in range(3)]


def _write_stl(path, meshes, name):
    import struct
    tris = [(vs[a], vs[b], vs[c]) for vs, ts in meshes for a, b, c in ts]
    with open(path, 'wb') as fh:
        fh.write(('XenoPod X85 %s, print orientation, mm' % name).encode()[:80].ljust(80, b' '))
        fh.write(struct.pack('<I', len(tris)))
        for t in tris:
            u = [t[1][k] - t[0][k] for k in range(3)]
            w = [t[2][k] - t[0][k] for k in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            ln = math.sqrt(sum(x * x for x in n)) or 1.0
            fh.write(struct.pack('<12fH', n[0] / ln, n[1] / ln, n[2] / ln, *t[0], *t[1], *t[2], 0))


def _write_3mf(path, meshes, name):
    import zipfile
    objs = []
    for i, (vs, ts) in enumerate(meshes, 1):
        v = ''.join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % p for p in vs)
        t = ''.join('<triangle v1="%d" v2="%d" v3="%d"/>' % tr for tr in ts)
        objs.append('<object id="%d" name="%s %d" type="model"><mesh><vertices>%s</vertices><triangles>%s</triangles></mesh></object>'
                    % (i, name, i, v, t))
    items = ''.join('<item objectid="%d"/>' % i for i in range(1, len(meshes) + 1))
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>%s</resources>'
             '<build>%s</build></model>' % (''.join(objs), items))
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model', model)


def stage_export():
    """STEP in assembly position (CAD); STL and 3MF in print orientation, lying on the bed."""
    em = L.des().exportManager
    for sub in ('step', 'stl', '3mf'):
        os.makedirs(os.path.join(EXPORTS, sub), exist_ok=True)
    R = root()
    print('asm', em.execute(em.createSTEPExportOptions(os.path.join(EXPORTS, 'step', 'XENOPOD_X85_assembly.step'), R)))
    rows = ['part | orientation | size on bed (mm) | overhang > 45 deg (mm2) | bed contact (mm2)']
    for n in PRINTED:
        comp = find(n)
        if not comp:
            print('missing', n)
            continue
        em.execute(em.createSTEPExportOptions(os.path.join(EXPORTS, 'step', n + '.step'), comp))
        name, Rm, over, contact, h = _orient(comp)
        meshes, size = _print_mesh(comp, Rm)
        _write_stl(os.path.join(EXPORTS, 'stl', n + '.stl'), meshes, n)
        _write_3mf(os.path.join(EXPORTS, '3mf', n + '.3mf'), meshes, n)
        rows.append('%s | %s | %s | %.0f | %.0f' % (n, name, ' x '.join('%g' % v for v in size), over, contact))
    em.execute(em.createSTEPExportOptions(os.path.join(EXPORTS, 'step', 'LEDRingPCB.step'), find('LEDRingPCB')))
    with open(os.path.join(EXPORTS, 'print_orientation.txt'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(rows) + '\n')
    print('\n'.join(rows))
    print('export ok')


# =====================================================================  timeline tidy
# Sections of the big parts, by sketch name prefix (first match wins). Other parts get one group each.
SECTIONS = {
    'BaseShell': [('outer form', ('plinth', 'body', 'taper')),
                  ('panels and lit slots', ('panels', 'lit slots')),
                  ('tube seat pocket', ('collar', 'crown fill', 'pocket profile')),
                  ('conduit sockets', ('socket', 'set screw')),
                  ('pillars', ('pillar',)),
                  ('crown joint', ('joint',)),
                  ('OLED console', ('OLED', 'bezel recess')),
                  ('rear vents and DC jack', ('rear vents', 'DC jack')),
                  ('engravings', ('engrave',)),
                  ('logo', ('logo',))],
    'LidShell': [('outer form', ('lid outline',)),
                 ('panels and lit slots', ('lid panels', 'lid lit slots')),
                 ('conduit sockets', ('socket', 'top trim')),
                 ('module pocket and plate bosses', ('module pocket', 'plate')),
                 ('fill opening', ('fill opening', 'top groove')),
                 ('logo', ('logo',))],
}


def _owner(entity):
    for attr in ('parentComponent', 'component'):
        try:
            c = getattr(entity, attr)
            if c:
                return c.name
        except Exception:
            pass
    return '?'


def _section(comp, sketch_name):
    for label, prefixes in SECTIONS.get(comp, []):
        if any(sketch_name.startswith(p) for p in prefixes):
            return '%s: %s' % (comp, label)
    return comp


def stage_tidy():
    """Group the timeline into named, collapsed blocks: one per part, and one per functional section for
    BaseShell and LidShell. Idempotent: existing groups are dissolved first. Geometry is not touched."""
    tl = L.des().timeline
    for g in list(tl.timelineGroups):
        g.deleteMe(False)
    items = [tl.item(i) for i in range(tl.count)]
    labels = []
    for it in items:
        e = it.entity
        kind = e.objectType.split('::')[-1] if e else ''
        comp = _owner(e) if e else '?'
        if kind == 'Occurrence':
            comp = e.component.name
        labels.append([comp, kind, e.name if kind == 'Sketch' else None])
    # sections: a sketch opens a section; planes take the next sketch's section, features the previous one
    out = [None] * len(items)
    cur = {}
    for i, (comp, kind, sname) in enumerate(labels):
        if kind == 'Sketch':
            cur[comp] = _section(comp, sname)
        out[i] = cur.get(comp, comp)
    for i in range(len(items) - 1, -1, -1):
        comp, kind, _ = labels[i]
        if kind == 'ConstructionPlane':
            for j in range(i + 1, min(i + 4, len(items))):
                if labels[j][0] == comp and labels[j][1] == 'Sketch':
                    out[i] = out[j]
                    break
    # the base split moves the upper body to BaseCrown: one block for the split, copy and remove
    for i, (comp, kind, _) in enumerate(labels):
        if kind in ('SplitBodyFeature', 'CopyPasteBody', 'RemoveFeature'):
            out[i] = 'Base split: BaseShell / BaseCrown'
    # occurrences open the block that follows them, except reused parts (UpperLighting reuses the LED
    # module), which stay with the assembly that holds them; isolated one-item runs join their neighbours
    seen_comp, holder = set(), None
    for i in range(len(items) - 1):
        comp, kind, _ = labels[i]
        if kind != 'Occurrence':
            continue
        if comp in seen_comp:
            out[i] = holder
        else:
            seen_comp.add(comp)
            holder = comp
            out[i] = None
    for i in range(len(items) - 1, -1, -1):
        if out[i] is None:
            out[i] = out[i + 1] if i + 1 < len(items) and out[i + 1] else out[i - 1]
    for i in range(1, len(items) - 1):
        if out[i] != out[i - 1] and out[i - 1] == out[i + 1]:
            out[i] = out[i - 1]
    # contiguous runs -> groups, created from the end so earlier indices stay valid
    runs = []
    for i, lab in enumerate(out):
        if runs and runs[-1][0] == lab:
            runs[-1][2] = i
        else:
            runs.append([lab, i, i])
    seen = {}
    for lab, a, b in runs:
        seen[lab] = seen.get(lab, 0) + 1
    made = 0
    count = {}
    for lab, a, b in reversed(runs):
        if b <= a:
            continue
        g = tl.timelineGroups.add(a, b)
        n = seen[lab]
        count[lab] = count.get(lab, n + 1) - 1
        g.name = lab if n == 1 else '%s (%d)' % (lab, count[lab])
        g.isCollapsed = True
        made += 1
    print('timeline items %d -> %d groups' % (len(items), made))
    for lab, a, b in runs:
        print('  %-40s %3d items' % (lab, b - a + 1))


# =====================================================================  user logo (optional)
# Engraves cad/x85/logo.svg (a file supplied by the user, not part of this repo's model) on the
# front face of the lid. The SVG is scaled to LOGO_W and centred on (az LOGO_AZ, z LOGO_Z).
LOGO_SVG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logo.svg')
LOGO_AZ = 270                     # front (OLED side)
LOGO_W = 24.0                     # mm, fits a lid face (31 mm)
LOGO_H_MAX = 12.0                 # mm, between the lit slots and the top chamfer
LOGO_Z = None                     # default: middle of the lid face above the lit slots
LOGO_DEPTH = '0.6 mm'


def stage_logo():
    if not os.path.exists(LOGO_SVG):
        print('no logo.svg, skipped')
        return
    c = find('LidShell')
    for f in reversed(list(c.features.extrudeFeatures)):
        try:
            if f.profile.parentSketch.name == 'logo':
                f.deleteMe()
        except Exception:
            pass
    for s in [s for s in c.sketches if s.name == 'logo']:
        s.deleteMe()
    z_lo = ev('tubeTopZ') - 3 + 1.5            # just above the lit slots
    z_hi = ev('lidTopZ') - ev('lidTopChamfer') - 1.5
    zc = LOGO_Z if LOGO_Z is not None else (z_lo + z_hi) / 2
    hmax = min(LOGO_H_MAX, z_hi - z_lo)
    a = math.radians(LOGO_AZ)
    r = ev('lidAF') / 2
    C = (r * math.cos(a), r * math.sin(a), zc)
    s = sk(c, radial_plane(c, LOGO_AZ, 'lidAF / 2'), 'logo')
    s.importSVG(LOGO_SVG, 0, 0, 1)
    ents = adsk.core.ObjectCollection.create()
    for cv in s.sketchCurves:
        ents.add(cv)
    bb = None
    for cv in s.sketchCurves:
        b = cv.boundingBox
        bb = b if bb is None else bb
        if cv.boundingBox is not bb:
            bb.combine(b)
    w0 = (bb.maxPoint.x - bb.minPoint.x) * 10
    h0 = (bb.maxPoint.y - bb.minPoint.y) * 10
    k = min(LOGO_W / w0, hmax / h0)
    # orient: sketch x / y versus model "right" / up on this face (same convention as the engraving)
    right = (-math.sin(a), math.cos(a), 0)
    rs = _sk_vec(s, C, right)
    us = _sk_vec(s, C, (0, 0, 1))
    m = adsk.core.Matrix3D.create()
    cx0, cy0 = (bb.minPoint.x + bb.maxPoint.x) / 2, (bb.minPoint.y + bb.maxPoint.y) / 2
    cs = L.spt(s, C)
    nr, nu = math.hypot(*rs), math.hypot(*us)
    ex = (rs[0] / nr * k, rs[1] / nr * k)          # where the SVG x axis goes
    ey = (us[0] / nu * k, us[1] / nu * k)          # where the SVG y axis goes (SVG import keeps y up)
    m.setWithArray([ex[0], ey[0], 0, cs.x - (ex[0] * cx0 + ey[0] * cy0),
                    ex[1], ey[1], 0, cs.y - (ex[1] * cx0 + ey[1] * cy0),
                    0, 0, 1, 0,
                    0, 0, 0, 1])
    s.move(ents, m)
    # even-odd fill: keep profiles nested an even number of times
    profs = list(s.profiles)

    def inside(p, q):
        a_, b_ = p.boundingBox, q.boundingBox
        return (b_.minPoint.x <= a_.minPoint.x and b_.minPoint.y <= a_.minPoint.y and
                b_.maxPoint.x >= a_.maxPoint.x and b_.maxPoint.y >= a_.maxPoint.y and p is not q and
                q.areaProperties().area > p.areaProperties().area)
    keep = OC([p for p in profs if sum(1 for q in profs if inside(p, q)) % 2 == 0])
    ei = c.features.extrudeFeatures.createInput(keep, CUT)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(LOGO_DEPTH)), NEG)
    try:
        c.features.extrudeFeatures.add(ei)
    except Exception:
        ei = c.features.extrudeFeatures.createInput(keep, CUT)
        ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(LOGO_DEPTH)), POS)
        c.features.extrudeFeatures.add(ei)
    print('logo ok', len(profs), 'profiles, kept', keep.count, 'scale', round(k, 3), 'z', round(zc, 1))
