"""Build nominal profiles in FreeCAD, offset once and post with the Mesa V2 CAM writer."""
from math import cos, sin, radians, pi, tan, acos
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.extend(['/usr/lib/freecad/lib', str(ROOT / 'postprocessors/freecad')])
import FreeCAD
import Part
import PathApp
from mesa_v2_post import Program

V = FreeCAD.Vector
Z = V(0, 0, 1)
KERF = 1.5
FEED = 3000
MARGIN = 12
OUT = ROOT / 'nc_files/commissioning'


def radial(r, deg):
    a = radians(deg)
    return V(r*cos(a), r*sin(a), 0)


def chain(start, *items):
    """Line endpoints and (midpoint, endpoint) arcs."""
    first = p = V(*start)
    edges = []
    for item in items:
        if len(item) == 4:
            q = V(*item[2:])
            edges.append(Part.Arc(p, V(*item[:2]), q).toShape())
        else:
            q = V(*item)
            if (q-p).Length > 1e-7:
                edges.append(Part.makeLine(p, q))
        p = q
    if (first-p).Length > 1e-7:
        edges.append(Part.makeLine(p, first))
    return Part.Wire(edges)


def polygon(points, radius=0):
    vertices = [V(*point) for point in points]
    if not radius:
        return chain(*points)
    corners = []
    for i, v in enumerate(vertices):
        a = (vertices[i-1]-v).normalize()
        b = (vertices[(i+1) % len(vertices)]-v).normalize()
        angle = acos(a.dot(b))/2
        t = radius/tan(angle)
        mid = v + (a+b).normalize() * (radius/sin(angle)-radius)
        corners.append((v+a*t, mid, v+b*t))
    edges = []
    for i, (a, mid, b) in enumerate(corners):
        prev = corners[i-1][2]
        if (a-prev).Length > 1e-6:
            assert (a-prev).dot(vertices[i]-vertices[i-1]) > 0
            edges.append(Part.makeLine(prev, a))
        edges.append(Part.Arc(a, mid, b).toShape())
    return Part.Wire(edges)


def box(x, y, w, h, r=0):
    return polygon([(x-w/2,y-h/2), (x+w/2,y-h/2), (x+w/2,y+h/2), (x-w/2,y+h/2)], r)


def disc(x, y, d):
    return Part.Wire(Part.makeCircle(d/2, V(x,y,0)))


def slot(x, y, length, width, deg=0):
    a, r = (length-width)/2, width/2
    s = chain((-a,-r), (a,-r), (a+r,0,a,r), (-a,r), (-a-r,0,-a,-r))
    s.rotate(V(), Z, deg)
    s.translate(V(x,y,0))
    return s


def sector(x, y, radius, width, start, end):
    # Offset concentric slots exactly, retaining the original end centers.
    return lambda offset: sector_wire(x, y, radius, width + 2*offset, start, end)


def sector_wire(x, y, radius, width, start, end):
    """Round-ended annular sector, including its two tangent semicircles."""
    r = width/2
    origin = V(x,y,0)
    def point(deg, offset):
        return origin + radial(radius+offset,deg)
    mid = (start+end)/2
    a, b = point(start,r), point(end,r)
    c, d = point(end,-r), point(start,-r)
    return Part.Wire([Part.Arc(p,q,t).toShape() for p,q,t in (
        (a,point(mid,r),b), (b,point(end,0)+radial(r,end+90),c),
        (c,point(mid,-r),d), (d,point(start,0)+radial(r,start-90),a))])


def bolt(x, y, pcd, count, d, angle=0):
    return [disc(x+p.x,y+p.y,d) for p in
            (radial(pcd/2, angle+i*360/count) for i in range(count))]


def drill(d, *coords):
    return [disc(x,y,d) for x,y in coords]


def four(x,y,d):
    return drill(d,(-x,-y),(x,-y),(x,y),(-x,y))


def union(*wires):
    face = Part.Face(wires[0])
    for wire in wires[1:]:
        face = face.fuse(Part.Face(wire)).removeSplitter()
    shape = face.removeSplitter()
    assert len(shape.Faces) == len(shape.Wires) == 1
    return shape.Faces[0].OuterWire


def regular(d, n, phase=0):
    return [(p.x,p.y) for p in (radial(d/2,phase+i*360/n) for i in range(n))]


def parts():
    # 01–10  basic coupons
    yield 'square_30', box(0,0,30,30), []
    yield 'disc_40', disc(0,0,40), []
    yield 'rectangle_60x30', box(0,0,60,30), []
    yield 'right_triangle', polygon([(0,0),(55,0),(0,40)]), []
    yield 'hexagon', polygon(regular(54,6)), []
    yield 'radius_coupon', box(0,0,65,42,8), []
    yield 'obround', slot(0,0,75,28), []
    yield 'washer', disc(0,0,54), [disc(0,0,24)]
    yield 'square_bore', box(0,0,56,56,5), [box(0,0,25,25,3)]
    yield 'hole_ladder', box(0,0,120,36,4), [disc(x,0,d) for x,d in
                                            [(-47,10),(-27,12),(-5,14),(19,16),(45,18)]]

    # 11–20  tabs and small mounting plates
    yield 'mounting_tab', chain((0,0),(36,0),(36,44),(18,62,0,44)), [disc(18,44,14)]
    yield 'strap_link', slot(0,0,92,32), drill(14,(-30,0),(30,0))
    yield 'slot_gauge', box(0,0,90,46,5), [slot(0,0,62,16)]
    yield 'fork_tab', polygon([(0,0),(58,0),(58,72),(39,72),(39,29),(19,29),(19,72),(0,72)],5), [disc(29,14,12)]
    yield 'chamfered_cleat', polygon([(0,0),(95,0),(95,22),(73,44),(22,44),(0,22)]), drill(12,(18,16),(77,16))
    yield 'hinge_leaf', box(0,0,78,60,6), [*drill(10,(-23,-15),(-23,15)),slot(15,0,38,12,90)]
    yield 'inspection_frame', box(0,0,105,76,10), [*four(40,26,10),box(0,0,60,36,8)]
    yield 'index_plate', disc(0,0,90), [*bolt(0,0,62,5,10,90),polygon(regular(30,6))]
    yield 'adjuster_slide', box(0,0,125,52,7), [slot(-30,0,42,14,12),slot(30,0,42,14,-12)]
    yield 'motor_foot', box(0,0,136,80,8), [slot(-43,0,52,14,90),slot(43,0,52,14,90),disc(0,0,40)]

    # 21–30  brackets and gussets
    yield 'angle_bracket', polygon([(0,0),(80,0),(80,28),(28,28),(28,66),(0,66)],5), drill(12,(14,14),(65,14),(14,51))
    yield 'corner_gusset', polygon([(0,0),(105,0),(105,26),(27,90),(0,90)],5), [*drill(12,(15,15),(90,13),(14,75)),slot(48,40,42,12,-39)]
    yield 'tee_bracket', polygon([(-55,0),(55,0),(55,28),(17,28),(17,85),(-17,85),(-17,28),(-55,28)],5), [*drill(12,(-40,14),(40,14)),slot(0,55,36,12,90)]
    yield 'stepped_support', polygon([(0,0),(110,0),(110,30),(76,30),(76,55),(38,55),(38,80),(0,80)],4), [*drill(12,(18,63),(58,40),(94,15)),slot(28,15,35,12)]
    yield 'saddle_bracket', chain((-64,0),(64,0),(64,27),(46,27),(46,72),(30,72),(0,42,-30,72),(-46,72),(-46,27),(-64,27)), [*drill(12,(-49,13),(49,13)),slot(0,20,48,14)]
    yield 'twin_ear_yoke', chain((0,0),(96,0),(96,76),(81,91,66,76),(66,46),(48,28,30,46),(30,76),(15,91,0,76)), [*drill(12,(15,76),(81,76)),slot(48,13,58,12)]
    yield 'sensor_mount', polygon([(0,0),(120,0),(120,32),(80,32),(80,84),(0,84)],7), [*drill(10,(15,15),(105,15)),disc(40,52,32),slot(66,53,38,10,90)]
    yield 'offset_mount', polygon([(0,0),(88,0),(88,32),(138,32),(138,76),(53,76),(53,44),(0,44)],7), [slot(27,22,34,12),disc(70,38,22),slot(111,54,34,12)]
    yield 'pivot_gusset', chain((-70,0),(70,0),(70,30),(46,30),(22,86),(0,108,-22,86),(-46,30),(-70,30)), [*drill(12,(-54,15),(54,15)),disc(0,86,20),polygon([(-26,20),(26,20),(0,59)],6)]
    yield 'rail_carriage', box(0,0,150,98,12), [*four(60,34,12),slot(-37,0,62,12,90),slot(37,0,62,12,90),box(0,0,38,48,7)]

    # 31–40  circular blends and closed curves
    yield 'd_end_plate', chain((0,0),(60,0),(95,35,60,70),(0,70)), [*drill(10,(14,15),(14,55)),disc(60,35,34)]
    yield 'waisted_link', chain((-36,-20),(0,-12,36,-20),(56,0,36,20),(0,12,-36,20),(-56,0,-36,-20)), drill(16,(-36,0),(36,0))
    yield 'crescent_link', sector(0,0,58,32,20,160), bolt_ends(58,20,160,14)
    yield 'trunnion_plate', union(disc(0,0,80),slot(0,0,134,36)), [*drill(14,(-49,0),(49,0)),disc(0,0,42)]
    yield 'eccentric_cam', chain((-55,0),(-32,-34,0,-30),(52,-18,62,0),(52,18,0,30),(-32,34,-55,0)), [disc(-24,0,20),disc(34,0,12)]
    yield 'curved_guide', sector(0,0,60,42,-72,72), [*bolt_ends(60,-72,72,14),sector(0,0,60,14,-40,40)]
    yield 'bell_crank', chain((0,-18),(72,-18),(90,0,72,18),(28,18),(20.928932188134524,20.928932188134524,18,28),(18,60),(0,78,-18,60),(-18,0),(-12.727922061357855,-12.727922061357855,0,-18)), [*drill(14,(72,0),(0,60)),disc(0,0,22)]
    yield 'quadrant_adjuster', chain((0,0),(116,0),(82.02438662,82.02438662,0,116)), [disc(20,20,16),sector(0,0,90,14,13,77),sector(0,0,55,12,20,70)]
    yield 'scalloped_coupler', scallops(), [*bolt(0,0,90,6,14,30),disc(0,0,44)]
    yield 'spoked_handwheel', disc(0,0,150), [disc(0,0,26),*[sector(0,0,47,29,a-17,a+17) for a in range(0,360,90)]]

    # 41–50  flange patterns
    yield 'three_bolt_flange', polygon(regular(148,3,90),13), [*bolt(0,0,85,3,12,90),disc(0,0,42)]
    yield 'square_bearing_flange', box(0,0,102,102,14), [*four(35,35,13),disc(0,0,56)]
    yield 'pipe_flange_4', disc(0,0,116), [*bolt(0,0,86,4,14,45),disc(0,0,58)]
    yield 'oval_flange', slot(0,0,150,90), [*four(48,23,12),disc(0,0,62)]
    yield 'six_bolt_flange', disc(0,0,138), [*bolt(0,0,106,6,14),disc(0,0,72)]
    yield 'slotted_flange', disc(0,0,144), [*[sector(0,0,53,14,a-17,a+17) for a in range(0,360,90)],disc(0,0,68)]
    yield 'keyed_hub_flange', disc(0,0,152), [*bolt(0,0,116,8,14,22.5),union(disc(0,0,60),box(0,32,16,16))]
    yield 'pump_adapter', box(0,0,166,130,22), [*four(65,47,14),*bolt(0,0,92,6,11,30),disc(0,0,60)]
    yield 'dual_pattern_flange', disc(0,0,172), [*bolt(0,0,140,8,14),*bolt(0,0,94,6,12,30),disc(0,0,60)]
    yield 'rotary_index_flange', disc(0,0,180), [*bolt(0,0,152,12,12,15),*[sector(0,0,51,16,a-17,a+17) for a in range(0,360,60)],disc(0,0,56)]


def scallops():
    angle = acos((48**2 + 45**2 - 19**2)/(2*48*45))*180/pi
    edges = []
    for i in range(30,360,60):
        a,b,c = (radial(48,t) for t in (i-angle,i+angle,i+60-angle))
        edges.extend([Part.Arc(a,radial(64,i),b).toShape(), Part.Arc(b,radial(48,i+30),c).toShape()])
    return Part.Wire(edges)


def bolt_ends(r, a, b, d):
    return [disc(p.x,p.y,d) for p in (radial(r,a), radial(r,b))]


def segment(edge):
    """An oriented line or arc, using the actual topology of the offset wire."""
    start, end = edge.firstVertex(True).Point, edge.lastVertex(True).Point
    if isinstance(edge.Curve, Part.Line):
        return start, end, None, 'G1'
    assert isinstance(edge.Curve, Part.Circle)
    ccw = (edge.Curve.Axis.z > 0) == (edge.Orientation == 'Forward')
    return start, end, edge.Curve.Center, 'G3' if ccw else 'G2'


def make_path(source, inside):
    allowance = KERF/2 * (-1 if inside else 1)
    nominal = source(0) if callable(source) else source.copy()
    wire = source(allowance) if callable(source) else nominal.makeOffset2D(allowance)
    for shape in (nominal,wire):
        assert shape.ShapeType == 'Wire' and shape.isClosed() and Part.Face(shape).isValid()
    assert (Part.Face(wire).Area < Part.Face(nominal).Area) == inside
    assert abs(nominal.distToShape(wire)[0]-KERF/2) < 1e-5
    if (Part.Face(wire).normalAt(0,0).z > 0) != inside:
        wire.reverse()
    # Enter tangentially mid-edge. Scrap is on the left for both directions.
    edges = wire.OrderedEdges
    i = max(range(len(edges)), key=lambda i: edges[i].Length)
    first = edges[i]
    a, b, center, code = segment(first)
    param = (first.FirstParameter + first.LastParameter)/2
    entry = first.valueAt(param)
    tangent = first.tangentAt(param) * (-1 if first.Orientation == 'Reversed' else 1)
    r = 2.5 if inside else 3.0
    c = entry + Z.cross(tangent)*r
    start = c - tangent*r
    mid = c + ((entry-c)+(start-c)).normalize()*r
    lead = Part.Arc(start,mid,entry).toShape()
    assert lead.distToShape(nominal)[0] >= KERF/2-1e-5
    assert Part.Face(wire).isInside(start, 1e-6, False) == inside
    steps = [(start,entry,c,'G3'),(entry,b,center,code)]
    steps.extend(segment(e) for e in edges[i+1:]+edges[:i])
    steps.append((a,entry,center,code))
    return nominal, wire, steps


def build(name, outer, holes):
    cuts = [make_path(h,True) for h in holes] + [make_path(outer,False)]
    profile = Part.Face(cuts[-1][0])
    for i, (w, _, _) in enumerate(cuts[:-1]):
        assert profile.isInside(w.Vertexes[0].Point, 1e-6, False)
        for other, _, _ in cuts[i+1:]:
            assert w.distToShape(other)[0] > 4.9, (name, i, w.distToShape(other)[0])
            assert not Part.Face(w).isInside(other.Vertexes[0].Point,1e-6,False)
    bb = profile.BoundBox
    shift = V(MARGIN-bb.XMin, MARGIN-bb.YMin, 0)
    job = Program(SimpleNamespace(HorizFeed=SimpleNamespace(Value=FEED/60)))
    cmd = PathApp.Command
    length = 0
    for nominal, wire, steps in cuts:
        nominal.translate(shift)
        pierce = steps[0][0] + shift
        commands = [cmd('G0',dict(Z=5)), cmd('G0',dict(X=pierce.x,Y=pierce.y)),
                    cmd('G1',dict(Z=-1,F=1))]
        prev = pierce
        for start, end, center, code in steps:
            assert (prev-start-shift).Length < 1e-6
            prev = end + shift
            assert (end-start).Length > .001, (name, start, end)
            words = dict(X=prev.x,Y=prev.y,F=FEED/60)
            if center is not None:
                words.update(I=center.x-start.x,J=center.y-start.y)
            commands.append(cmd(code,words))
        assert (prev-steps[0][1]-shift).Length < 1e-6
        commands.append(cmd('G0',dict(Z=5)))
        job.operation(commands)
        length += wire.Length + pi/2 * (steps[0][0]-steps[0][2]).Length
    assert job.count == len(cuts)
    info = [f'(PART {name.upper()})', f'(NOMINAL SIZE {bb.XLength:.2f} X {bb.YLength:.2f} MM)',
            f'(KERF {KERF} MM INCLUDED - PIERCES {job.count} - OUTER LAST)']
    job.lines[6:6] = info
    text = '\n'.join(job.lines + ['M65 P0','M65 P1','M2',''])
    return text, [c[0] for c in cuts], length


def programs():
    yield '00_position_check', f"""(MESA V2 XY 1)
(POSITION CHECK - NO CUT REQUEST - 60 X 40 MM)
(NOMINAL FEED: {FEED} MM/MIN)
G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54
M65 P0
M65 P1
M48
F{FEED}
G0 X12 Y12
G1 X72 Y12
G1 X72 Y52
G1 X12 Y52
G1 X12 Y12
M2
""", [], 200
    for n,(title,outer,holes) in enumerate(parts(),1):
        name = f'{n:02}_{title}'
        try:
            yield name, *build(name,outer,holes)
        except Exception as exc:
            raise RuntimeError(name) from exc


if __name__ == '__main__':
    batch = list(programs())
    assert len(batch) == 51
    OUT.mkdir(exist_ok=True)
    for name, text, _, _ in batch:
        (OUT / (name+'.ngc')).write_text(text,encoding='ascii')
    print(len(batch), 'files,', sum(len(row[2]) for row in batch), 'contours')
