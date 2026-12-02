"""Helpers for the XENOPOD X85 Fusion build (run through the Fusion MCP script tool).

Units: every numeric value handed to these helpers is in millimetres (or degrees),
every string is a Fusion expression that may reference user parameters.
"""
import math
import adsk.core
import adsk.fusion

NB = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
JOIN = adsk.fusion.FeatureOperations.JoinFeatureOperation
CUT = adsk.fusion.FeatureOperations.CutFeatureOperation
POS = adsk.fusion.ExtentDirections.PositiveExtentDirection
NEG = adsk.fusion.ExtentDirections.NegativeExtentDirection
DIM_H = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
DIM_V = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation


def app():
    return adsk.core.Application.get()


def des():
    return adsk.fusion.Design.cast(app().activeProduct)


def ev(e):
    """Value of a number (mm) or expression, in mm (angles: in degrees)."""
    if isinstance(e, (int, float)):
        return float(e)
    um = des().unitsManager
    try:
        return um.evaluateExpression(e, 'mm') * 10.0
    except Exception:
        return math.degrees(um.evaluateExpression(e, 'deg'))


def VI(e):
    if isinstance(e, str):
        return adsk.core.ValueInput.createByString(e)
    return adsk.core.ValueInput.createByReal(e / 10.0)


def P(x, y, z):
    return adsk.core.Point3D.create(x / 10.0, y / 10.0, z / 10.0)


def OC(items):
    col = adsk.core.ObjectCollection.create()
    for i in items:
        col.add(i)
    return col


# ---------------------------------------------------------------- components
def child(parent, name):
    for o in parent.occurrences:
        if o.component.name == name:
            return o.component
    o = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    o.component.name = name
    return o.component


def find(name):
    for c in des().allComponents:
        if c.name == name:
            return c
    return None


def occ_of(parent, comp):
    for o in parent.occurrences:
        if o.component == comp:
            return o
    return None


# ---------------------------------------------------------------- planes / sketches
def hide(pl):
    pl.isLightBulbOn = False
    return pl


def pz(c, z):
    if isinstance(z, (int, float)) and abs(z) < 1e-9:
        return c.xYConstructionPlane
    pi = c.constructionPlanes.createInput()
    pi.setByOffset(c.xYConstructionPlane, VI(z))
    return hide(c.constructionPlanes.add(pi))


def py(c, y):
    n = c.xZConstructionPlane.geometry.normal.y
    if n < 0:
        y = ('-(%s)' % y) if isinstance(y, str) else -y
    pi = c.constructionPlanes.createInput()
    pi.setByOffset(c.xZConstructionPlane, VI(y))
    return hide(c.constructionPlanes.add(pi))


def px(c, x):
    n = c.yZConstructionPlane.geometry.normal.x
    if n < 0:
        x = ('-(%s)' % x) if isinstance(x, str) else -x
    pi = c.constructionPlanes.createInput()
    pi.setByOffset(c.yZConstructionPlane, VI(x))
    return hide(c.constructionPlanes.add(pi))


def sweep(c, prof, first_curve, op, name=None):
    sf = c.features.sweepFeatures
    path = c.features.createPath(first_curve, True)
    inp = sf.createInput(prof, path, op)
    feat = sf.add(inp)
    if name and op == NB:
        feat.bodies.item(0).name = name
    return feat


def radial_plane(c, angle_deg, r):
    """Vertical plane tangent to radius r at azimuth angle_deg, normal pointing outward."""
    pi = c.constructionPlanes.createInput()
    pi.setByAngle(c.zConstructionAxis, VI('%.6f deg' % angle_deg), c.yZConstructionPlane)
    rad = hide(c.constructionPlanes.add(pi))
    n = rad.geometry.normal
    want = (math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg)))
    sgn = 1 if n.x * want[0] + n.y * want[1] > 0 else -1
    pi = c.constructionPlanes.createInput()
    pi.setByOffset(rad, VI(sgn * r if not isinstance(r, str) else ('%s' % r if sgn > 0 else '-(%s)' % r)))
    return hide(c.constructionPlanes.add(pi))


def sk(c, plane, name=None):
    s = c.sketches.add(plane)
    s.isVisible = False
    if name:
        s.name = name
    return s


def spt(s, p):
    return s.modelToSketchSpace(P(*p))


def _axes(s):
    o = s.modelToSketchSpace(P(0, 0, 0))
    m = {}
    for k, v in (('x', (10, 0, 0)), ('y', (0, 10, 0)), ('z', (0, 0, 10))):
        q = s.modelToSketchSpace(P(*v))
        dx, dy = q.x - o.x, q.y - o.y
        if abs(dx) > 0.5 and abs(dy) < 0.1:
            m[k] = DIM_H
        elif abs(dy) > 0.5 and abs(dx) < 0.1:
            m[k] = DIM_V
    return m


def dim_point(s, sp, pos):
    """Dimension a sketch point from the sketch origin along model axes: pos = {'x': expr, ...}."""
    m = _axes(s)
    for ax, e in pos.items():
        if ax not in m or ev(e) == 0:
            continue
        g = sp.geometry
        try:
            d = s.sketchDimensions.addDistanceDimension(
                s.originPoint, sp, m[ax], adsk.core.Point3D.create(g.x + 0.3, g.y + 0.3, 0))
        except RuntimeError:
            continue  # already constrained by an inferred relation; geometry is placed correctly
        if isinstance(e, str):
            d.parameter.expression = 'abs(%s)' % e


def circle(s, c3, d, pos=None):
    ci = s.sketchCurves.sketchCircles.addByCenterRadius(spt(s, c3), ev(d) / 20.0)
    g = ci.centerSketchPoint.geometry
    dd = s.sketchDimensions.addDiameterDimension(ci, adsk.core.Point3D.create(g.x + ev(d) / 20.0, g.y, 0))
    if isinstance(d, str):
        dd.parameter.expression = d
    if pos == 'origin':
        s.geometricConstraints.addCoincident(ci.centerSketchPoint, s.originPoint)
    elif pos:
        dim_point(s, ci.centerSketchPoint, pos)
    return ci


def poly(s, pts, closed=True):
    sp = [spt(s, p) for p in pts]
    L = s.sketchCurves.sketchLines
    lines = [L.addByTwoPoints(sp[0], sp[1])]
    for k in range(2, len(sp)):
        lines.append(L.addByTwoPoints(lines[-1].endSketchPoint, sp[k]))
    if closed:
        lines.append(L.addByTwoPoints(lines[-1].endSketchPoint, lines[0].startSketchPoint))
    return lines


def ngon(s, n, af, z):
    """Regular n-gon, flats facing +X/-X/+Y/-Y (n multiple of 4), across-flats af, fully constrained."""
    afv = ev(af)
    R = afv / 2.0 / math.cos(math.pi / n)
    a0 = math.pi / n
    pts = [(R * math.cos(a0 + k * 2 * math.pi / n), R * math.sin(a0 + k * 2 * math.pi / n), z) for k in range(n)]
    lines = poly(s, pts)
    cc = s.sketchCurves.sketchCircles.addByCenterRadius(spt(s, (0, 0, z)), R / 10.0)
    cc.isConstruction = True
    gc = s.geometricConstraints
    gc.addCoincident(cc.centerSketchPoint, s.originPoint)
    for ln in lines:
        gc.addCoincident(ln.startSketchPoint, cc)
    for ln in lines[1:]:
        gc.addEqual(lines[0], ln)
    m = _axes(s)
    if m.get('x') == DIM_H:
        gc.addVertical(lines[-1])
    else:
        gc.addHorizontal(lines[-1])
    dd = s.sketchDimensions.addDiameterDimension(cc, adsk.core.Point3D.create(R / 10.0, 0.5, 0))
    if isinstance(af, str):
        dd.parameter.expression = '(%s) / cos(%s deg)' % (af, 180.0 / n)
    return lines


def rect(s, p0, p1, size=None, pos=None):
    """Axis-aligned rectangle between model corners p0/p1 (in the sketch plane).
    size = {'x': expr, 'z': expr}, pos = {'x': expr, ...} for corner p0."""
    lines = s.sketchCurves.sketchLines.addTwoPointRectangle(spt(s, p0), spt(s, p1))
    if size:
        m = _axes(s)
        for ax, e in size.items():
            if ax not in m:
                continue
            for ln in lines:
                a, b = ln.startSketchPoint.geometry, ln.endSketchPoint.geometry
                horiz = abs(a.y - b.y) < 1e-6
                if (m[ax] == DIM_H) == horiz:
                    d = s.sketchDimensions.addDistanceDimension(
                        ln.startSketchPoint, ln.endSketchPoint, m[ax],
                        adsk.core.Point3D.create((a.x + b.x) / 2 + 0.3, (a.y + b.y) / 2 + 0.3, 0))
                    if isinstance(e, str):
                        d.parameter.expression = e
                    break
    if pos:
        corner = None
        q = spt(s, p0)
        for ln in lines:
            for sp_ in (ln.startSketchPoint, ln.endSketchPoint):
                if sp_.geometry.distanceTo(q) < 1e-6:
                    corner = sp_
        if corner:
            dim_point(s, corner, pos)
    return lines


# ---------------------------------------------------------------- profiles
def pick(s, area=None, at=None):
    profs = list(s.profiles)
    if at is not None:
        q = spt(s, at)
        cands = []
        for p in profs:
            bb = p.boundingBox
            if bb.minPoint.x - 1e-6 <= q.x <= bb.maxPoint.x + 1e-6 and bb.minPoint.y - 1e-6 <= q.y <= bb.maxPoint.y + 1e-6:
                cands.append(p)
        profs = cands or profs
        return min(profs, key=lambda p: p.areaProperties().area)
    if area is None:
        return profs[0]
    return min(profs, key=lambda p: abs(p.areaProperties().area * 100 - area))


def allp(s):
    return OC(list(s.profiles))


def ann(D, d):
    D, d = ev(D), ev(d)
    return math.pi / 4 * (D * D - d * d)


# ---------------------------------------------------------------- features
def ext(c, prof, dist, op, name=None, neg=False, start=None):
    f = c.features.extrudeFeatures
    inp = f.createInput(prof, op)
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VI(dist)), NEG if neg else POS)
    if start is not None:
        inp.startExtent = adsk.fusion.OffsetStartDefinition.create(VI(start))
    feat = f.add(inp)
    if name and op == NB:
        feat.bodies.item(0).name = name
    return feat


def ext_sym(c, prof, total, op, name=None):
    f = c.features.extrudeFeatures
    inp = f.createInput(prof, op)
    inp.setSymmetricExtent(VI(total), True)
    feat = f.add(inp)
    if name and op == NB:
        feat.bodies.item(0).name = name
    return feat


def revolve(c, prof, op, axis=None, name=None):
    f = c.features.revolveFeatures
    inp = f.createInput(prof, axis or c.zConstructionAxis, op)
    inp.setAngleExtent(False, VI('360 deg'))
    feat = f.add(inp)
    if name and op == NB:
        feat.bodies.item(0).name = name
    return feat


def loft(c, profs, op):
    f = c.features.loftFeatures
    inp = f.createInput(op)
    for p in profs:
        inp.loftSections.add(p)
    inp.isSolid = True
    return f.add(inp)


def chamfer_edges(c, edges, d):
    cf = c.features.chamferFeatures
    ci = cf.createInput2()
    ci.chamferEdgeSets.addEqualDistanceChamferEdgeSet(OC(edges), VI(d), False)
    return cf.add(ci)


def shell(c, faces, t):
    sf = c.features.shellFeatures
    inp = sf.createInput(OC(faces), False)
    inp.insideThickness = VI(t)
    return sf.add(inp)


def cpattern(c, feats, n, axis=None):
    pf = c.features.circularPatternFeatures

    def make(ents):
        inp = pf.createInput(OC(ents), axis or c.zConstructionAxis)
        inp.quantity = adsk.core.ValueInput.createByReal(n)
        inp.totalAngle = VI('360 deg')
        return pf.add(inp)
    # Patterns in a nested component only resolve when that component is the active edit target.
    occ = None
    for o in des().rootComponent.allOccurrences:
        if o.component == c:
            occ = o
            break
    if occ:
        occ.activate()
    try:
        return make(feats)
    finally:
        des().activateRootComponent()


def mirror(c, feats, plane):
    mf = c.features.mirrorFeatures
    return mf.add(mf.createInput(OC(feats), plane))


# ---------------------------------------------------------------- B-Rep queries
def planar_faces(body):
    for f in body.faces:
        if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
            ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
            yield f, n


def face_z(body, up):
    best, bz = None, None
    for f, n in planar_faces(body):
        if (up and n.z > 0.99) or ((not up) and n.z < -0.99):
            z = f.pointOnFace.z
            if bz is None or (up and z > bz) or ((not up) and z < bz):
                best, bz = f, z
    return best


def body0(c):
    return c.bRepBodies.item(0)


def set_opacity(c, o):
    for b in c.bRepBodies:
        b.opacity = o


def appearance(c, name_regex):
    """Apply the first library appearance whose name matches (best effort, no failure)."""
    import re
    lib = app().materialLibraries
    for i in range(lib.count):
        L = lib.item(i)
        for j in range(L.appearances.count):
            a = L.appearances.item(j)
            if re.search(name_regex, a.name, re.I):
                local = des().appearances.itemByName(a.name) or des().appearances.addByCopy(a, a.name)
                for b in c.bRepBodies:
                    b.appearance = local
                return a.name
    return None
