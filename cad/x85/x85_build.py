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
# offset of the OLED face plane from the origin, along its outward normal
OLED_NH = 'cos(oledAngle) * (baseBodyAF / 2 + (oledTopZ - oledHingeZ) * tan(oledAngle)) + sin(oledAngle) * oledHingeZ'


class Incline:
    """Inclined OLED frame of a component. Q(u, v, w): u along X, v up the panel from the hinge line,
    w along the outward normal. One construction plane ('OLED angle', through the X axis, parallel to the
    screen face); sketches sit on it and features start at the face (w = 0) or behind it (w < 0)."""

    def __init__(self, c):
        zH = ev('oledHingeZ')
        a = math.radians(ev('oledAngle'))
        y = -ev('baseBodyAF') / 2 - (ev('oledTopZ') - zH) * math.tan(a)

        def make():
            for e in ('90 deg - oledAngle', '-(90 deg - oledAngle)'):
                pi = c.constructionPlanes.createInput()
                pi.setByAngle(c.xConstructionAxis, VI(e), c.xYConstructionPlane)
                pl = c.constructionPlanes.add(pi)
                n = pl.geometry.normal
                if n.y * n.z < 0:
                    return pl
                pl.deleteMe()
        self.c = c
        self.plane = named_plane(c, 'OLED angle', make)
        self.H = (0.0, y, zH)
        self.d = (0.0, math.sin(a), math.cos(a))
        self.n = (0.0, -math.cos(a), math.sin(a))
        self.vTop = (ev('oledTopZ') - zH) / math.cos(a)
        self.vc = self.vTop / 2 + ev('oledWinOffset')

    def Q(self, u, v, w=0.0):
        return tuple(self.H[i] + (u if i == 0 else 0) + v * self.d[i] + w * self.n[i] for i in range(3))

    def sketch(self, name):
        return sk(self.c, self.plane, name)

    def rect(self, s, u0, u1, v0, v1, w=0.0):
        return poly(s, [self.Q(u0, v0, w), self.Q(u1, v0, w), self.Q(u1, v1, w), self.Q(u0, v1, w)])

    def ext(self, prof, dist, op, outward, w=0.0, name=None):
        """Extrude from the plane at w (mm, along the outward normal), outward or inward by dist."""
        s = L._sketch_of(prof)
        sn = s.xDirection.crossProduct(s.yDirection)
        sg = 1 if (sn.x * self.n[0] + sn.y * self.n[1] + sn.z * self.n[2]) > 0 else -1
        start = '(%s) + (%g mm)' % (OLED_NH, w)
        return ext(self.c, prof, dist, op, name=name, neg=(sg > 0) != outward, start=start if sg > 0 else neg(start))


# =====================================================================
def reset(name):
    for o in list(root().occurrences):
        if o.component.name == name:
            o.deleteMe()


def ngon_area(af, n=12):
    return n * (ev(af) / 2) ** 2 * math.tan(math.pi / n)


def stage_base():
    R = root()
    reset('Base')
    base = child(R, 'Base')
    c = child(base, 'BaseShell')
    t = ev('shellThickness')
    ab = ev('baseBodyAF') / 2
    X, Y = (1, 0, 0), (0, 1, 0)

    # ---- outer form: one outline sketch (plinth and body 12-gons), the shoulder is the body top face
    # extruded with a draft, then chamfers and shell
    s = sk(c, c.xYConstructionPlane, 'outline')
    ngon(s, 12, 'baseAF', 0)
    ngon(s, 12, 'baseBodyAF', 0)
    ext(c, profs(s, area=ngon_area('baseBodyAF')), 'baseTaperZ', NB, 'BaseShell')
    ext(c, profs(s, area=ngon_area('baseAF') - ngon_area('baseBodyAF')), 'plinthHeight', JOIN)
    rb = ev('baseBodyAF') / 2 + 0.5
    chamfer_edges(c, edges_where(face_z_at(body0(c), ev('plinthHeight'), True), lambda m: math.hypot(m[0], m[1]) > rb), 'baseStep')
    ei = c.features.extrudeFeatures.createInput(face_z_at(body0(c), ev('baseTaperZ'), True), JOIN)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI('baseHeight - baseTaperZ')), POS,
                        VI('-atan((baseBodyAF - baseTopAF) / 2 / (baseHeight - baseTaperZ))'))
    c.features.extrudeFeatures.add(ei)
    chamfer_edges(c, list(face_z(body0(c), True).edges), 'chamferSize')
    shell(c, [face_z(body0(c), False)], 'shellThickness')
    print('shell ok', body0(c).volume * 1000)

    # ---- decorative panels + lit slots on the 12 body faces
    s = sk(c, c.xYConstructionPlane, 'panels')
    radial_rects(s, 12, ab - ev('panelDepth'), ab + 5, 11, 0)
    ext(c, allp(s), '18 mm', CUT, start='16 mm')
    s = sk(c, c.xYConstructionPlane, 'lit slots')
    for k in LIT_FACES:
        radial_rects(s, 1, ab - t - 1, ab + 5, ev('slotW') / 2, 0, a0=-90 + 30 * k)
    ext(c, allp(s), 'slotH', CUT, start='18 mm')
    # lit slots at LED module level (radial light from the lower module)
    s = sk(c, c.xYConstructionPlane, 'ring slots')
    radial_rects(s, 12, ev('ringPocketD') / 2 - 1, ab + 8, ev('slotW') / 2, 0)
    ext(c, allp(s), 'slotH', CUT, start='tubeBottomZ + 3 mm')

    # ---- tube seat: collar, crown fill (flat joint face for the crown, its 12-gon drafted like the taper
    # wall and 0.3 mm into it), module pocket with the 45 deg centering cone for the seat plate
    s = sk(c, c.xYConstructionPlane, 'collar')
    circle(s, (0, 0, 0), 'ringPocketD - 10.5 mm', 'origin')
    circle(s, (0, 0, 0), 'ringPocketD + 6 mm', 'origin')
    ext(c, profs(s, area=ann('ringPocketD + 6 mm', 'ringPocketD - 10.5 mm')), 'baseHeight - seatPlateZ + 2 mm', JOIN,
        start='seatPlateZ - 3 mm')
    zs = ev('baseSplitZ')
    r_b, r_t = ev('baseBodyAF') / 2, ev('baseTopAF') / 2
    k_t = (r_b - r_t) / (ev('baseHeight') - ev('baseTaperZ'))
    off = t / math.cos(math.atan(k_t)) - 0.3
    af0 = 2 * (r_b - k_t * (zs - ev('baseTaperZ')) - off)
    s = sk(c, c.xYConstructionPlane, 'crown fill')
    ngon(s, 12, af0, 0)
    ext(c, s.profiles.item(0), '7 mm', JOIN, start='baseSplitZ', taper='-%.6f deg' % math.degrees(math.atan(k_t)))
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

    # ---- conduit sockets (left = electrical, right = pneumatic): blocks, bores + lip groove from the top,
    # 45 deg channels into the compartment, optional M3 set screw
    xo = ev('conduitX') + ev('conduitSocketOD') / 2 + 1
    xi = ev('ringPocketD') / 2 + 2
    s = sk(c, c.xYConstructionPlane, 'socket blocks')
    for sx in (-1, 1):
        poly(s, [(sx * xi, -10, 0), (sx * (xo - 3), -10, 0), (sx * xo, -7, 0), (sx * xo, 7, 0), (sx * (xo - 3), 10, 0), (sx * xi, 10, 0)])
    ext(c, allp(s), 'baseHeight - 30 mm', JOIN, start='30 mm')
    s = sk(c, c.xYConstructionPlane, 'socket bores')
    sp = [(sx * ev('conduitX'), 0, 0) for sx in (-1, 1)]
    for p in sp:
        circle(s, p, 'conduitSocketID', {'x': 'conduitX'})
        circle(s, p, 'conduitSocketOD - 1.6 mm')
        circle(s, p, 'conduitSocketOD')
    ext(c, profs(s, at=sp, area=disc('conduitSocketID')), 'conduitInsertionDepth', CUT, neg=True, start='baseHeight')
    ext(c, profs(s, at=sp, area=ann('conduitSocketOD', 'conduitSocketOD - 1.6 mm')), '0.6 mm', CUT, neg=True, start='baseHeight')
    zb = ev('baseHeight') - ev('conduitInsertionDepth')
    s = sk(c, c.xZConstructionPlane, 'socket channels')
    k = 1 / math.sqrt(2)
    for sx in (-1, 1):
        S = (sx * ev('conduitX'), zb + 1.5)
        T = (S[0] - sx * 14 * k, S[1] - 14 * k)
        q = (sx * 3 * k, -3 * k)
        poly(s, [(S[0] + q[0], 0, S[1] + q[1]), (T[0] + q[0], 0, T[1] + q[1]), (T[0] - q[0], 0, T[1] - q[1]), (S[0] - q[0], 0, S[1] - q[1])])
    ext_sym(c, allp(s), '6 mm', CUT)
    s = sk(c, c.yZConstructionPlane, 'set screws')
    circle(s, (0, 0, ev('baseHeight') - 5), '2.5 mm')
    w = xo - ev('conduitX') + 1
    for sx in (-1, 1):
        xm = sx * (xo + ev('conduitX')) / 2
        ext_span(c, s.profiles.item(0), X, xm - w / 2, w, CUT)

    # ---- bosses: bottom plate pillars (M3 heat-set from below) and the BaseShell / BaseCrown joint
    # (4 x M3 x 10 from below through a counterbored boss, heat-set inserts in the crown). The shell is
    # printed upside down, so both start from the split plane.
    pp = [(x, y, 0) for (x, y) in pillar_xy()]
    jp = [(JOINT_R * math.cos(math.radians(a)), JOINT_R * math.sin(math.radians(a)), 0) for a in JOINT_ANGLES]
    s = sk(c, c.xYConstructionPlane, 'bosses')
    for (x, y, _) in pp:
        circle(s, (x, y, 0), '8 mm', {'x': '%.3f mm' % x, 'y': '%.3f mm' % y})
        circle(s, (x, y, 0), '4 mm')
    for p in jp:
        for d in ('9 mm', '6.5 mm', '4 mm', '3.4 mm'):
            circle(s, p, d)
    ext(c, profs(s, at=pp, area=ann(8, 4)), 'baseSplitZ - bottomPlateThickness', JOIN, start='bottomPlateThickness')
    ext(c, profs(s, at=pp, area=disc(4)), 'baseSplitZ - bottomPlateThickness - 8 mm', JOIN, start='bottomPlateThickness + 8 mm')
    ext(c, profs(s, at=jp, area=ann(9, 6.5)), 'baseSplitZ - 30 mm', JOIN, start='30 mm')
    ext(c, profs(s, at=jp, area=[ann(6.5, 4), ann(4, 3.4)]), 'baseSplitZ - 36 mm', JOIN, start='36 mm')
    ext(c, profs(s, at=jp, area=[ann(4, 3.4), disc(3.4)]), '5 mm', CUT, start='baseSplitZ')

    # ---- raised OLED console: an inclined hollow block standing proud of the front face.
    # Its screen face is inclined by oledAngle; the bottom edge sits on the plinth (oledHingeZ),
    # the top edge meets the body face at oledTopZ. Incline() is shifted outward accordingly.
    I = Incline(c)
    zH, zT = ev('oledHingeZ'), ev('oledTopZ')
    yF = -ev('baseBodyAF') / 2
    y0 = I.H[1]                                   # hinge line, in front of the body face
    yb = yF + 8                                   # block root, buried in the neighbouring walls
    ca = math.cos(math.radians(ev('oledAngle')))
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
    # screen face: bezel recess and window in one sketch, screw bosses behind the panel in another
    ww, wh = ev('oledWinW') / 2, ev('oledWinH') / 2
    s = I.sketch('OLED window')
    I.rect(s, -ww - 5, ww + 5, I.vc - wh - 5, I.vc + wh + 5)
    I.rect(s, -ww, ww, I.vc - wh, I.vc + wh)
    I.ext(allp(s), '1.2 mm', CUT, outward=False)
    I.ext(profs(s, area=4 * ww * wh), '10 mm', CUT, outward=False, w=-1.2)
    ub = ev('oledPocketW') / 2 + 6.5
    bp = [I.Q(su * ub, I.vc, -t) for su in (-1, 1)]
    s = I.sketch('OLED bosses')
    for p in bp:
        circle(s, p, '7 mm')
        circle(s, p, '2.5 mm')
    I.ext(profs(s, area=ann(7, 2.5)), '5 mm', JOIN, outward=False, w=-t)

    # ---- rear vents + DC jack, both through the wall
    s = sk(c, c.xZConstructionPlane, 'rear vents')
    for xc in (-6, -2, 2, 6):
        rect(s, (xc - 1, 0, 23), (xc + 1, 0, 32))
    ext_span(c, allp(s), Y, 'baseBodyAF / 2 - shellThickness - 1 mm', '2 * shellThickness + 2 mm', CUT)
    s = sk(c, az_plane(c, 120), 'DC jack')
    circle(s, (ab * math.cos(math.radians(120)), ab * math.sin(math.radians(120)), JACK_Z), '8 mm')
    ext_span(c, s.profiles.item(0), (math.cos(math.radians(120)), math.sin(math.radians(120)), 0),
             'baseBodyAF / 2 - shellThickness - 2 mm', '2 * shellThickness + 4 mm', CUT)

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

    # =============== BottomPlate: one sketch. The plate is extruded without its holes; counterbores,
    # foot recesses and the tray bosses are steps of the same sketch.
    c = child(base, 'BottomPlate')
    s = sk(c, c.xYConstructionPlane, 'plate')
    ngon(s, 12, 'baseAF - 2 * shellThickness - 2 * assemblyClearance', 0)
    sc = [(x, y, 0) for (x, y) in pillar_xy()] + [(x, y, 0) for (x, y) in PUMP_HOLES]
    for i, (x, y, _) in enumerate(sc):
        circle(s, (x, y, 0), '3.4 mm', {'x': '%.3f mm' % x, 'y': '%.3f mm' % y} if i < 4 else None)
        circle(s, (x, y, 0), '6.5 mm')
    for xc in range(-16, 6, 6):
        rect(s, (xc - 1.25, -12, 0), (xc + 1.25, 12, 0))
    tp = [(x, y, 0) for (x, y) in TRAY_HOLES]
    for p in tp:
        circle(s, p, '8 mm')
        circle(s, p, '4 mm')
    fp = [(50 * math.cos(math.radians(a)), 50 * math.sin(math.radians(a)), 0) for a in (0, 90, 180, 270)]
    for p in fp:
        circle(s, p, '10 mm')
    plate = largest(s)
    ext(c, OC([plate] + list(profs(s, at=tp, area=disc(4)))), 'bottomPlateThickness', NB, 'BottomPlate')
    ext(c, profs(s, at=tp, area=ann(8, 4)), 'bottomPlateThickness + 4 mm', JOIN)
    ext(c, profs(s, at=sc, area=ann(6.5, 3.4)), 'bottomPlateThickness - 1.8 mm', JOIN, start='1.8 mm')
    ext(c, profs(s, at=fp, area=disc(10)), 'bottomPlateThickness - 1 mm', JOIN, start='1 mm')
    print('BottomPlate', round(body0(c).volume * 1000))

    # =============== TubeSeatPlate: one sketch (plate, gasket groove, LED cable hole)
    c = child(base, 'TubeSeatPlate')
    s = sk(c, c.xYConstructionPlane, 'seat')
    circle(s, (0, 0, 0), 'ledRingOD', 'origin')
    circle(s, (0, 0, 0), 'tubeOD + 1 mm', 'origin')
    circle(s, (0, 0, 0), 'tubeID - 1 mm', 'origin')
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    circle(s, (-rc, 0, 0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    ext(c, profs(s, at=[(-rc, 0, 0)], area=disc(5), exclude=True), 'seatPlateThickness', NB, 'TubeSeatPlate', start='seatPlateZ')
    chamfer_edges(c, edges_where(face_z(body0(c), False), lambda m: math.hypot(m[0], m[1]) < 1), 'seatChamfer')
    ext(c, profs(s, area=ann('tubeOD + 1 mm', 'tubeID - 1 mm')), 'gasketDepth', CUT, neg=True, start='tubeBottomZ')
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
    XY = c.xYConstructionPlane
    zt = ev('lidTopZ')
    # ---- outer form; the same sketch carries the LED module pocket, cut after the sockets
    s = sk(c, XY, 'outline')
    ngon(s, 12, 'lidAF', 0)
    circle(s, (0, 0, 0), 'ringPocketD', 'origin')
    ext(c, allp(s), 'lidHeight', NB, 'LidShell', start='lidBottomZ')
    chamfer_edges(c, list(face_z(body0(c), True).edges), 'lidTopChamfer')
    chamfer_edges(c, list(face_z(body0(c), False).edges), 'chamferSize')
    shell(c, [face_z(body0(c), False)], 'shellThickness')
    outline = s

    # ---- panels + lit slots (radial light from the upper module)
    al = ev('lidAF') / 2
    s = sk(c, XY, 'panels')
    radial_rects(s, 12, al - ev('panelDepth'), al + 5, 10, 0)
    ext(c, allp(s), '11.5 mm', CUT, start='lidBottomZ + 2.5 mm')
    s = sk(c, XY, 'lit slots')
    radial_rects(s, 12, ev('ringPocketD') / 2 - 1, al + 5, ev('slotW') / 2, 0)
    ext(c, allp(s), 'slotH', CUT, start='tubeTopZ - 3 mm - slotH')

    # ---- inclined conduit sockets (left electrical, right pneumatic): both bosses in one sketch,
    # both bores in another, each revolved about its own axis line
    rs, rb = ev('conduitSocketOD') / 2, ev('conduitSocketID') / 2
    sb = sk(c, c.xZConstructionPlane, 'socket bosses')
    so = sk(c, c.xZConstructionPlane, 'socket bores')
    axes = {}
    for sx in (-1, 1):
        M, a = lid_socket_axis(sx)
        p = (abs(a[1]) * sx, abs(a[0]))  # perpendicular, pointing up/outward
        A0 = (M[0] + 3 * a[0], M[1] + 3 * a[1])
        A1 = (M[0] - 16 * a[0], M[1] - 16 * a[1])
        ln = poly(sb, [(A0[0], 0, A0[1]), (A1[0], 0, A1[1]), (A1[0] + rs * p[0], 0, A1[1] + rs * p[1]), (A0[0] + rs * p[0], 0, A0[1] + rs * p[1])])
        B1 = (M[0] - 9 * a[0], M[1] - 9 * a[1])
        C1 = (M[0] - 14 * a[0], M[1] - 14 * a[1])
        A0b = (M[0] + 4 * a[0], M[1] + 4 * a[1])
        lb = poly(so, [(A0b[0], 0, A0b[1]), (C1[0], 0, C1[1]), (C1[0] + 3 * p[0], 0, C1[1] + 3 * p[1]),
                       (B1[0] + 3 * p[0], 0, B1[1] + 3 * p[1]), (B1[0] + rb * p[0], 0, B1[1] + rb * p[1]),
                       (A0b[0] + rb * p[0], 0, A0b[1] + rb * p[1])])
        axes[sx] = (ln[0], lb[0])
    for sx in (-1, 1):
        revolve(c, profs(sb, where=lambda m, a, sx=sx: m[0] * sx > 0), JOIN, axis=axes[sx][0])
    for sx in (-1, 1):
        revolve(c, profs(so, where=lambda m, a, sx=sx: m[0] * sx > 0), CUT, axis=axes[sx][1])

    # ---- top: trim of the socket bosses (they reach 1.3 mm above the lid top; the lid prints top face
    # down), fill opening and decorative groove, all in one sketch
    s = sk(c, XY, 'top')
    for d in ('lidOD + 20 mm', 'fillCapD + 14 mm', 'fillCapD + 11 mm', 'fillCapD'):
        circle(s, (0, 0, 0), d, 'origin')
    ext(c, allp(s), '10 mm', CUT, start='lidTopZ')
    ext(c, profs(s, area=ann('fillCapD + 14 mm', 'fillCapD + 11 mm')), 'panelDepth', CUT, neg=True, start='lidTopZ')
    ext(c, profs(s, area=disc('fillCapD')), 'shellThickness + 1 mm', CUT, neg=True, start='lidTopZ')
    # LED module + inner plate pocket (after the sockets: it trims their bosses inside)
    ext(c, profs(outline, area=disc('ringPocketD')), 'tubeTopZ - lidBottomZ + seatPlateThickness', CUT, start='lidBottomZ')

    # ---- inner plate bosses (M3 heat-set) hanging from the top
    pts = [(46 * math.cos(math.radians(a)), 46 * math.sin(math.radians(a)), 0) for a in PILLAR_ANGLES]
    s = sk(c, XY, 'plate bosses')
    for p in pts:
        circle(s, p, '8 mm')
        circle(s, p, '4 mm')
    ext(c, profs(s, at=pts, area=ann(8, 4)), 'lidTopZ - tubeTopZ - seatPlateThickness - 1 mm', JOIN,
        start='tubeTopZ + seatPlateThickness')
    ext(c, profs(s, at=pts, area=disc(4)), 'lidTopZ - tubeTopZ - seatPlateThickness - 9 mm', JOIN,
        start='tubeTopZ + seatPlateThickness + 8 mm')
    print('LidShell bodies', c.bRepBodies.count, round(body0(c).volume * 1000))

    # =============== LidInnerPlate: plate with its holes and counterbores in one sketch, grooves in another
    c = child(lid, 'LidInnerPlate')
    XY = c.xYConstructionPlane
    s = sk(c, XY, 'plate')
    circle(s, (0, 0, 0), 'ringPocketD - 2 * assemblyClearance', 'origin')
    circle(s, (0, 0, 0), 'fillPortD', 'origin')
    circle(s, (25, 0, 0), 'hoseOD + 1 mm', {'x': '25 mm'})
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    circle(s, (-rc, 0, 0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    for p in pts:
        circle(s, p, '3.4 mm')
        circle(s, p, '6.5 mm')
    ext(c, largest(s), 'seatPlateThickness', NB, 'LidInnerPlate', start='tubeTopZ')
    ext(c, profs(s, at=pts, area=ann(6.5, 3.4)), 'seatPlateThickness - 1.8 mm', JOIN, start='tubeTopZ + 1.8 mm')
    s = sk(c, XY, 'grooves')
    circle(s, (0, 0, 0), 'tubeOD + 1 mm', 'origin')
    circle(s, (0, 0, 0), 'tubeID - 1 mm', 'origin')
    rect(s, (-2, ev('fillPortD') / 2 - 1, 0), (2, ev('fillPortD') / 2 + 4, 0))
    ext(c, profs(s, area=ann('tubeOD + 1 mm', 'tubeID - 1 mm')), 'gasketDepth', CUT, start='tubeTopZ')
    ext(c, profs(s, area=20), '1 mm', CUT, neg=True, start='tubeTopZ + seatPlateThickness')
    print('LidInnerPlate', round(body0(c).volume * 1000))

    # =============== FillCap (removable fill access, concealed atmospheric vent)
    c = child(lid, 'FillCap')
    XY = c.xYConstructionPlane
    s = sk(c, XY, 'cap')
    for d in ('fillCapD + 8 mm', 'fillCapD - 2 * assemblyClearance', 'fillCapD - 6 mm', 'fillCapD - 9 mm'):
        circle(s, (0, 0, 0), d, 'origin')
    ext(c, allp(s), '2.5 mm', NB, 'FillCap', start='lidTopZ')
    ext(c, profs(s, area=ann('fillCapD + 8 mm', 'fillCapD - 2 * assemblyClearance'), exclude=True),
        'shellThickness + 2 mm', JOIN, neg=True, start='lidTopZ')
    chamfer_edges(c, list(face_z(body0(c), True).edges), '1 mm')
    ext(c, profs(s, area=ann('fillCapD - 6 mm', 'fillCapD - 9 mm')), '0.8 mm', CUT, neg=True, start='lidTopZ + 2.5 mm')
    # vent: 4 grooves along the plug continued under the rim (labyrinth, hidden)
    s = sk(c, XY, 'vent grooves')
    r = ev('fillCapD') / 2
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        u = (math.cos(ang), math.sin(ang)); t = (-u[1], u[0])
        r0, r1 = r - 1.2, r + 5
        poly(s, [(r0 * u[0] + 0.6 * t[0], r0 * u[1] + 0.6 * t[1], 0), (r1 * u[0] + 0.6 * t[0], r1 * u[1] + 0.6 * t[1], 0),
                 (r1 * u[0] - 0.6 * t[0], r1 * u[1] - 0.6 * t[1], 0), (r0 * u[0] - 0.6 * t[0], r0 * u[1] - 0.6 * t[1], 0)])
    ext_two(c, allp(s), '0.8 mm', 'shellThickness + 2 mm', CUT, start='lidTopZ')
    print('FillCap', round(body0(c).volume * 1000))


def radial_rects(s, n, r0, r1, hw, z, a0=-90.0):
    """n rectangles from radius r0 to r1, half-width hw, centred on azimuths a0 + k*360/n."""
    for k in range(n):
        a = math.radians(a0 + k * 360.0 / n)
        u = (math.cos(a), math.sin(a)); t = (-u[1], u[0])
        poly(s, [(r0 * u[0] + hw * t[0], r0 * u[1] + hw * t[1], z), (r1 * u[0] + hw * t[0], r1 * u[1] + hw * t[1], z),
                 (r1 * u[0] - hw * t[0], r1 * u[1] - hw * t[1], z), (r0 * u[0] - hw * t[0], r0 * u[1] - hw * t[1], z)])


def stage_led():
    R = root()
    for n in ('LowerLighting', 'UpperLighting', 'SpecimenTube'):
        reset(n)
    low = child(R, 'LowerLighting')
    rc = (ev('ledPcbID') + ev('ledPcbOD')) / 4
    rw = ev('ledRingOD') / 2 - ev('ledHolderWall') / 2
    pil = [(rw * math.cos(math.radians(a)), rw * math.sin(math.radians(a)), 0) for a in (15, 135, 255)]

    # ---- LEDRingHolder (opaque, printed): floor and wall from one sketch (cable hole and the retainer
    # pilot holes are left out of the profiles), radial windows in a second one
    c = child(low, 'LEDRingHolder')
    XY = c.xYConstructionPlane
    s = sk(c, XY, 'holder')
    for d in ('ledRingOD', 'ledRingID', 'ledRingOD - 2 * ledHolderWall'):
        circle(s, (0, 0, 0), d, 'origin')
    circle(s, (-rc, 0, 0), '5 mm', {'x': '(ledPcbID + ledPcbOD) / 4'})
    for p in pil:
        circle(s, p, '1.6 mm')
    wall = profs(s, area=ann('ledRingOD', 'ledRingOD - 2 * ledHolderWall') - 3 * disc(1.6))
    floor = profs(s, area=ann('ledRingOD - 2 * ledHolderWall', 'ledRingID') - disc(5))
    pilots = profs(s, at=pil, area=disc(1.6))
    ext(c, OC(list(wall) + list(floor) + list(pilots)), 'ledHolderFloor', NB, 'LEDRingHolder', start='tubeBottomZ')
    ext(c, OC(list(wall) + list(pilots)), 'tubeInsertionDepth - ledHolderFloor - 5 mm', JOIN, start='tubeBottomZ + ledHolderFloor')
    ext(c, wall, '5 mm', JOIN, start='tubeBottomZ + tubeInsertionDepth - 5 mm')
    s = sk(c, XY, 'radial windows')
    radial_rects(s, 12, ev('ledRingOD') / 2 - ev('ledHolderWall') - 1, ev('ledRingOD') / 2 + 1, ev('slotW') / 2 + 1, 0)
    ext(c, allp(s), '3 mm', CUT, start='tubeBottomZ + 3 mm')

    # ---- LEDRingPCB (reference): board, 24 x WS2812B 5050 (tangential, as on pcb/led_ring) and 0603
    # decoupling capacitors in the gaps, one sketch
    c = child(low, 'LEDRingPCB')
    s = sk(c, c.xYConstructionPlane, 'board')
    circle(s, (0, 0, 0), 'ledPcbOD', 'origin')
    circle(s, (0, 0, 0), 'ledPcbID', 'origin')

    def box(a, r, du, dv, hu, hv):
        u = (-math.sin(a), math.cos(a)); n = (math.cos(a), math.sin(a))
        cx, cy = r * n[0] + du * u[0] + dv * n[0], r * n[1] + du * u[1] + dv * n[1]
        poly(s, [(cx + su * hu * u[0] + sv * hv * n[0], cy + su * hu * u[1] + sv * hv * n[1], 0)
                 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for k in range(LED_COUNT):
        box(math.radians(7.5 + 15 * k), LED_R, 0, 0, LED_SIZE / 2, LED_SIZE / 2)
    for k in range(LED_COUNT):
        if k != 11:                     # the gap at 180 deg holds the wire pads
            box(math.radians(15 + 15 * k), 48.0, -1.5, -1.6, 0.8, 0.4)
    ext(c, profs(s, area=disc('ledPcbID'), exclude=True), 'ledPcbThickness', NB, 'LEDRingPCB', start='tubeBottomZ + ledHolderFloor')
    ext(c, profs(s, area=LED_SIZE ** 2), LED_H, JOIN, start='tubeBottomZ + ledHolderFloor + ledPcbThickness')
    ext(c, profs(s, area=1.6 * 0.8), '0.8 mm', JOIN, start='tubeBottomZ + ledHolderFloor + ledPcbThickness')

    # ---- LEDDiffuser (translucent PETG / frosted PMMA): top ring + inner skirt + outer skirt, one sketch
    c = child(low, 'LEDDiffuser')
    di = 'ledRingID + 2 * assemblyClearance'
    do = 'ledRingOD - 2 * ledHolderWall - 2 * assemblyClearance'
    s = sk(c, c.xYConstructionPlane, 'diffuser')
    for d in (do, do + ' - 2 * ledSkirtThickness', di + ' + 2 * ledSkirtThickness', di):
        circle(s, (0, 0, 0), d, 'origin')
    ext(c, profs(s, area=disc(di), exclude=True), 'ledDiffuserThickness', NB, 'LEDDiffuser',
        start='tubeBottomZ + tubeInsertionDepth - ledDiffuserThickness')
    ext(c, profs(s, area=ann(di + ' + 2 * ledSkirtThickness', di)), 'tubeInsertionDepth - ledHolderFloor - ledDiffuserThickness', JOIN,
        start='tubeBottomZ + ledHolderFloor')
    ext(c, profs(s, area=ann(do, do + ' - 2 * ledSkirtThickness')), 'tubeInsertionDepth - 3.4 mm - ledDiffuserThickness', JOIN,
        start='tubeBottomZ + 3 mm + 0.4 mm')

    # ---- LEDRetainer (opaque, segmented accent windows): ring with counterbored screw holes, notches
    c = child(low, 'LEDRetainer')
    XY = c.xYConstructionPlane
    s = sk(c, XY, 'retainer')
    circle(s, (0, 0, 0), 'ledRingOD', 'origin')
    circle(s, (0, 0, 0), 'ledRingOD - 2 * ledRetainerWidth', 'origin')
    for p in pil:
        circle(s, p, '2.2 mm')
        circle(s, p, '4 mm')
    # the ring: centred on the axis, smaller than the inner disc
    ring = profs(s, where=lambda m, a: math.hypot(m[0], m[1]) < 1 and a < 0.9 * disc('ledRingOD - 2 * ledRetainerWidth'))
    ext(c, ring, 'ledAccentHeight', NB, 'LEDRetainer', start='tubeBottomZ + tubeInsertionDepth')
    # the head counterbores (4 mm) overhang the outer edge: keep only their parts inside the ring
    ro = ev('ledRingOD') / 2 - 0.1
    heads = profs(s, where=lambda m, a: min(math.hypot(m[0] - p[0], m[1] - p[1]) for p in pil) < 2.2
                  and math.hypot(m[0], m[1]) < ro and a > 1.1 * disc(2.2))
    ext(c, heads, 'ledAccentHeight - 1 mm', JOIN, start='tubeBottomZ + tubeInsertionDepth')
    hw = (ev('ledRingOD') / 2) * math.tan(math.radians(ev('ledWindowAngle')) / 2)
    s = sk(c, XY, 'accent notches')
    radial_rects(s, 12, ev('ledRingOD') / 2 - ev('ledRetainerWidth') + 1.5, ev('ledRingOD') / 2 + 1, hw, 0)
    ext(c, allp(s), 'ledAccentHeight', CUT, start='tubeBottomZ + tubeInsertionDepth')

    # ---- UpperLighting: the same four parts, flipped 180 deg about X
    up = child(R, 'UpperLighting')
    m = adsk.core.Matrix3D.create()
    m.setToRotation(math.pi, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Point3D.create(0, 0, 0))
    m.translation = adsk.core.Vector3D.create(0, 0, (ev('tubeBottomZ') + ev('tubeTopZ')) / 10.0)
    for o in list(low.occurrences):
        up.occurrences.addExistingComponent(o.component, m)

    # ---- SpecimenTube (reference) + bottom closure to validate
    c = child(R, 'SpecimenTube')
    s = sk(c, c.xYConstructionPlane, 'tube')
    circle(s, (0, 0, 0), 'tubeOD', 'origin')
    circle(s, (0, 0, 0), 'tubeID', 'origin')
    ext(c, profs(s, area=ann('tubeOD', 'tubeID')), 'tubeHeight', NB, 'SpecimenTube', start='tubeBottomZ')
    ext(c, profs(s, area=disc('tubeID')), '3 mm', NB, 'BottomDisk (to validate)', start='tubeBottomZ')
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
    fw = 2.5

    # ---- OLEDBezel: chamfered frame pressed into the recess around the window
    c = child(base, 'OLEDBezel')
    I = Incline(c)
    s = I.sketch('bezel')
    I.rect(s, -ww - 5 + 0.25, ww + 5 - 0.25, I.vc - wh - 5 + 0.25, I.vc + wh + 5 - 0.25)
    I.rect(s, -ww, ww, I.vc - wh, I.vc + wh)
    I.ext(largest(s), '2.5 mm', NB, outward=True, w=-1.2, name='OLEDBezel')
    chamfer_edges(c, list(front_face(body0(c), I.n).edges), '0.8 mm')

    # ---- OLEDHolder: frame behind the panel, PCB inserted from inside. Frame, pocket and bracket pilot
    # holes (5 mm deep from the back) in one sketch, screw ears in another
    c = child(base, 'OLEDHolder')
    I = Incline(c)
    pil = [I.Q(su * (pw + fw / 2), I.vc) for su in (-1, 1)]
    s = I.sketch('holder')
    I.rect(s, -pw - fw, pw + fw, I.vc - ph - fw, I.vc + ph + fw)
    I.rect(s, -pw, pw, I.vc - ph, I.vc + ph)
    for p in pil:
        circle(s, p, '1.6 mm')
    I.ext(profs(s, area=4 * pw * ph, exclude=True), 'oledPocketDepth', NB, outward=False, w=-t, name='OLEDHolder')
    holder = s
    s = I.sketch('ears')
    for su in (-1, 1):
        I.rect(s, su * (pw + fw - 0.5), su * (ub + 4), I.vc - 5, I.vc + 5)
        circle(s, I.Q(su * ub, I.vc), '3.2 mm')
    I.ext(profs(s, area=disc(3.2), exclude=True), '3 mm', JOIN, outward=False, w=-t - pd + 3)
    I.ext(profs(holder, at=pil, area=disc(1.6)), '5 mm', CUT, outward=True, w=-t - pd)

    # ---- OLEDBracket: removable retaining plate with connector / cable slot
    c = child(base, 'OLEDBracket')
    I = Incline(c)
    s = I.sketch('bracket')
    I.rect(s, -pw - fw, pw + fw, I.vc - ph - fw, I.vc + ph + fw)
    I.rect(s, -7, 7, I.vc + ph - 6, I.vc + ph + fw + 1)
    I.rect(s, -pw + 4, pw - 4, I.vc - ph + 4, I.vc + 2)
    for su in (-1, 1):
        circle(s, I.Q(su * (pw + fw / 2), I.vc), '2.2 mm')
    I.ext(largest(s), '2 mm', NB, outward=False, w=-t - pd, name='OLEDBracket')

    # ---- ElectronicsTray (controller), screwed on bottom plate bosses: plate and standoffs in one sketch,
    # the cable tie slots (they reach under a standoff) in another
    c = child(base, 'ElectronicsTray')
    XY = c.xYConstructionPlane
    my = 37.0
    mh = [(sx * ev('mcuHoleX') / 2, my + sy * ev('mcuHoleY') / 2, 0) for sx in (-1, 1) for sy in (-1, 1)]
    s = sk(c, XY, 'tray')
    rect(s, (-30, 22, 0), (30, 52, 0))
    for p in mh:
        circle(s, p, '6 mm', {'x': 'mcuHoleX / 2'})
        circle(s, p, '2.5 mm')
    for (x, y) in TRAY_HOLES:
        circle(s, (x, y, 0), '3.4 mm')
    ext(c, OC([largest(s)] + list(profs(s, at=mh, area=ann(6, 2.5)))), '2.5 mm', NB, 'ElectronicsTray', start=TRAY_Z)
    ext(c, profs(s, at=mh, area=ann(6, 2.5)), '5 mm', JOIN, start=TRAY_Z + 2.5)
    s = sk(c, XY, 'cable tie slots')
    for x in (-20, 20):
        rect(s, (x - 1.5, 24, 0), (x + 1.5, 28, 0))
    ext(c, allp(s), '2.5 mm', CUT, start=TRAY_Z)

    # ---- PumpHolder: rails and saddles in one sketch (the insert holes are left out of the profiles),
    # cradle bore along X, cable tie slots
    c = child(base, 'PumpHolder')
    XY = c.xYConstructionPlane
    z0 = ev('bottomPlateThickness')
    pyc, pzc = PUMP_AXIS
    s = sk(c, XY, 'rails and saddles')
    for sy in (-1, 1):
        rect(s, (PUMP_X[0] - 6, sy * 13, 0), (PUMP_X[1] + 6, sy * 21, 0))
    for x in PUMP_X:
        rect(s, (x - 4, -21, 0), (x + 4, 21, 0))
    ins = [(x, y, 0) for (x, y) in PUMP_HOLES]
    for p in ins:
        circle(s, p, '4 mm')
    in_saddle = lambda m: min(abs(m[0] - x) for x in PUMP_X) < 4
    # everything but the insert holes and the empty area enclosed by the rails and the saddles
    ext(c, profs(s, where=lambda m, a: (in_saddle(m) or abs(m[1]) > 13) and abs(a - disc(4)) > 0.5), '4 mm', NB, 'PumpHolder',
        start='bottomPlateThickness')
    ext(c, profs(s, where=lambda m, a: in_saddle(m)), pzc - z0 - 4, JOIN,
        start='bottomPlateThickness + 4 mm')
    s = sk(c, c.yZConstructionPlane, 'cradle')
    circle(s, (0, pyc, pzc), 'pumpD + 2 * assemblyClearance')
    ext_sym(c, s.profiles.item(0), '80 mm', CUT)
    s = sk(c, XY, 'tie slots')
    for x in PUMP_X:
        rect(s, (x - 2, -25, 0), (x + 2, 25, 0))
    ext(c, allp(s), '2 mm', CUT, start='9 mm')

    # ---- SlotDiffusers: translucent inserts for the lower lit slots (all faces except the OLED bay):
    # one sketch, flanges then bars, one body per slot
    c = child(base, 'SlotDiffusers')
    ab = ev('baseBodyAF') / 2
    sw, sh = ev('slotW') / 2, ev('slotH')
    s = sk(c, c.xYConstructionPlane, 'diffusers')
    for k in LIT_FACES:
        radial_rects(s, 1, ab - t, ab, sw - 0.2, 0, a0=-90 + 30 * k)
        radial_rects(s, 1, ab - t - 1.2, ab - t, sw + 2, 0, a0=-90 + 30 * k)
    flange = lambda m, a: math.hypot(m[0], m[1]) < ab - t
    ext(c, profs(s, where=flange), sh + 4, NB, start='16 mm')
    ext(c, profs(s, where=lambda m, a: not flange(m, a)), sh - 0.4, JOIN, start='18.2 mm')
    for b in c.bRepBodies:
        bb = b.boundingBox
        az = math.degrees(math.atan2(bb.minPoint.y + bb.maxPoint.y, bb.minPoint.x + bb.maxPoint.x))
        b.name = 'SlotDiffuser %02d' % round(((az + 90) % 360) / 30)
    print('internals ok', c.bRepBodies.count, 'diffusers')


def stage_refs():
    R = root()
    for n in ('ElectronicsRefs', 'Pneumatics'):
        reset(n)
    t = ev('shellThickness')
    X = (1, 0, 0)
    e = child(R, 'ElectronicsRefs')
    c = child(e, 'OLEDModule')
    I = Incline(c)
    s = I.sketch('oled')
    I.rect(s, -ev('oledWidth') / 2, ev('oledWidth') / 2, I.vc - ev('oledHeight') / 2, I.vc + ev('oledHeight') / 2)
    I.ext(s.profiles.item(0), 'oledDepth', NB, outward=False, w=-t, name='OLED 0.96in')
    c = child(e, 'Controller')
    s = sk(c, c.xYConstructionPlane, 'mcu')
    rect(s, (-ev('mcuL') / 2, 37 - ev('mcuW') / 2, 0), (ev('mcuL') / 2, 37 + ev('mcuW') / 2, 0))
    ext(c, s.profiles.item(0), '13 mm', NB, 'Controller (ESP32 devkit, to confirm)', start=TRAY_Z + 2.5 + 5)
    c = child(e, 'BuckConverter')
    s = sk(c, c.xYConstructionPlane, 'buck')
    rect(s, (28, -32, 0), (50, -15, 0))
    ext(c, s.profiles.item(0), '6 mm', NB, 'Buck 12V-5V', start='bottomPlateThickness')
    c = child(e, 'DCJack')
    s = sk(c, az_plane(c, 120), 'jack')
    r = ev('baseBodyAF') / 2 - t - 7.2
    circle(s, (r * math.cos(math.radians(120)), r * math.sin(math.radians(120)), JACK_Z), '10 mm')
    ext_span(c, s.profiles.item(0), (math.cos(math.radians(120)), math.sin(math.radians(120)), 0),
             'baseBodyAF / 2 - shellThickness - 14.2 mm', '14 mm', NB, 'DC jack 5.5x2.1')
    c = child(e, 'AccentStrips')
    ab = ev('baseBodyAF') / 2
    s = sk(c, c.xYConstructionPlane, 'strips')
    for k in LIT_FACES:
        radial_rects(s, 1, ab - t - 3, ab - t - 1.4, 10, 0, a0=-90 + 30 * k)
    ext(c, allp(s), '10 mm', NB, start='15 mm')
    for b in c.bRepBodies:
        bb = b.boundingBox
        az = math.degrees(math.atan2(bb.minPoint.y + bb.maxPoint.y, bb.minPoint.x + bb.maxPoint.x))
        b.name = 'LED strip segment %02d' % round(((az + 90) % 360) / 30)
    for comp_name in ('OLEDModule', 'Controller', 'BuckConverter', 'DCJack', 'AccentStrips'):
        set_opacity(find(comp_name), 0.6)

    p = child(R, 'Pneumatics')
    c = child(p, 'AirPump')
    xm = (PUMP_X[0] + PUMP_X[1]) / 2
    s = sk(c, c.yZConstructionPlane, 'pump')
    circle(s, (0, PUMP_AXIS[0], PUMP_AXIS[1]), 'pumpD')
    ext_span(c, s.profiles.item(0), X, '%g mm - pumpL / 2' % xm, 'pumpL', NB, 'Air pump 12V (to confirm)')
    c = child(p, 'CheckValve')
    s = sk(c, c.yZConstructionPlane, 'valve')
    circle(s, (0, VALVE[1], VALVE[2]), '10 mm')
    ext_span(c, s.profiles.item(0), X, VALVE[0] - 11, '22 mm', NB, 'Check valve')
    c = child(p, 'InternalHose')
    zs = ev('tubeBottomZ') + 3 + 12
    s = sk(c, c.xYConstructionPlane, 'hose')
    circle(s, (25, 0, 0), 'hoseOD')
    ext(c, s.profiles.item(0), ev('tubeTopZ') + ev('seatPlateThickness') + 6 - zs, NB, 'Air hose 4 mm', start=zs)
    c = child(p, 'AirStone')
    s = sk(c, c.xYConstructionPlane, 'stone')
    circle(s, (25, 0, 0), '20 mm')
    ext(c, s.profiles.item(0), '12 mm', NB, 'Air stone', start=ev('tubeBottomZ') + 3)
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
        s = sk(c, face_at(body0(c), n, C), 'engrave %d' % az)     # on the plinth face itself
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
        L._own(c, ei, CUT)
        try:
            c.features.extrudeFeatures.add(ei)
        except Exception:
            ei = c.features.extrudeFeatures.createInput(t, CUT)
            ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(TEXT_DEPTH)), POS)
            L._own(c, ei, CUT)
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
    'BaseShell': [('outer form', ('outline',)),
                  ('panels and lit slots', ('panels', 'lit slots', 'ring slots')),
                  ('tube seat pocket', ('collar', 'crown fill', 'pocket profile')),
                  ('conduit sockets', ('socket', 'set screw')),
                  ('pillars and crown joint', ('bosses',)),
                  ('OLED console', ('OLED',)),
                  ('rear vents and DC jack', ('rear vents', 'DC jack')),
                  ('engravings', ('engrave',)),
                  ('logo', ('logo',))],
    'LidShell': [('outer form', ('outline',)),
                 ('panels and lit slots', ('panels', 'lit slots')),
                 ('conduit sockets', ('socket',)),
                 ('top and module pocket', ('top',)),
                 ('plate bosses', ('plate bosses',)),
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
            if i and labels[i - 1][1] == 'ConstructionPlane':
                out[i - 1] = out[i]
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
    L._own(c, ei, CUT)
    try:
        c.features.extrudeFeatures.add(ei)
    except Exception:
        ei = c.features.extrudeFeatures.createInput(keep, CUT)
        ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(LOGO_DEPTH)), POS)
        L._own(c, ei, CUT)
        c.features.extrudeFeatures.add(ei)
    print('logo ok', len(profs), 'profiles, kept', keep.count, 'scale', round(k, 3), 'z', round(zc, 1))
