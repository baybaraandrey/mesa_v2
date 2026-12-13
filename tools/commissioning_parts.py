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

    yield from multi_contour_parts()
    yield from rotary_parts()
    yield from curved_parts()
    yield from precision_parts()
    yield from challenge_parts()


def polar_slots(radius, count, length, width, skew=0, phase=0):
    for i in range(count):
        angle = phase + i*360/count
        p = radial(radius, angle)
        yield slot(p.x, p.y, length, width, angle+skew)


def windows(radius, count, width, sweep, phase=0):
    for i in range(count):
        angle = phase + i*360/count
        yield sector(0, 0, radius, width, angle-sweep/2, angle+sweep/2)


def grid(nx, ny, dx, dy):
    for iy in range(ny):
        for ix in range(nx):
            col = nx-1-ix if iy % 2 else ix
            yield (col-(nx-1)/2)*dx, (iy-(ny-1)/2)*dy


def repeat_polar(count, stations, fillet, phase=0):
    """Repeat a set of (fraction of pitch, radius) stations around a rim."""
    pts = [radial(r, phase+(i+f)*360/count) for i in range(count) for f,r in stations]
    return polygon([(p.x,p.y) for p in pts], fillet)


def crown(count, root, tip, fillet=2):
    return repeat_polar(count, [(-.30,root),(-.19,tip),(.19,tip),(.30,root)], fillet)


def multi_contour_parts():
    # 51–60. Independent pierces in grids, staggered banks and circular arrays.
    yield 'drill_jig', box(0,0,150,108,9), drill(12,*grid(6,4,24,24))
    yield 'vent_louvres', box(0,0,170,108,10), [
        *four(71,40,10), *[slot(x,0,78,10,82) for x in range(-51,52,17)]]
    yield 'diameter_matrix', box(0,0,166,116,8), [
        disc(x,y,10+2*i) for i,y in enumerate((-42,-14,14,42))
        for x in range(-66,67,33)]
    yield 'twin_manifold', box(0,0,174,94,16), [
        *bolt(-42,0,62,6,10,30), *bolt(42,0,62,6,10,30),
        *drill(36,(-42,0),(42,0))]
    cells = []
    for row in range(-2,3):
        for col in range(-2,3):
            x,y = 29*(col+row/2), 25*row
            if abs(x) <= 60 and not (abs(y) == 50 and abs(x) > 42):
                cells.append(polygon([(x+u,y+v) for u,v in regular(24,6,30)],2))
    yield 'honeycomb_guard', box(0,0,154,144,18), [*four(62,57,10),*cells]
    yield 'selector_panel', box(0,0,176,122,8), [
        *four(75,48,10), *[box(x,24,33,26,4) for x in (-48,0,48)],
        *[disc(x,-12,14) for x in (-60,-36,-12,12,36,60)],
        *[slot(x,-40,30,10) for x in (-43,0,43)]]
    yield 'radial_strainer', disc(0,0,166), [
        *bolt(0,0,136,20,10,9), *bolt(0,0,94,14,12),
        *bolt(0,0,50,8,12,22.5), disc(0,0,20)]
    yield 'staggered_screen', box(0,0,176,122,14), [
        disc(x,y,12) for j,y in enumerate(range(-45,46,18))
        for x in (range(-70,71,20) if j%2==0 else range(-60,61,20))]
    yield 'slotted_backplane', box(0,0,178,144,14), [
        *four(74,58,12), *[slot(x,y,28,10,(-1 if x*y<0 else 1)*24)
                             for x,y in grid(4,5,37,23) if abs(x)<54 or abs(y)<45],
        *drill(10,(0,-60),(0,60))]
    yield 'perforated_table', box(0,0,174,174,12), drill(10,*grid(9,9,18,18))


def rotary_parts():
    # 61–70. Rim reversals, changing tangent directions and rotary repeats.
    yield 'twelve_tooth_wheel', crown(12,58,72,2.5), [
        *bolt(0,0,82,6,12,15),disc(0,0,38)]
    yield 'timing_disc', crown(24,75,83,1.5), [
        *windows(52,6,20,26,15), *bolt(0,0,54,6,10),disc(0,0,22)]
    yield 'drive_dog', crown(6,49,77,5), [
        *bolt(0,0,124,6,14),polygon(regular(56,6,30),4)]
    yield 'swirl_vent', disc(0,0,166), [
        *polar_slots(53,10,52,12,36),disc(0,0,38)]
    yield 'ratchet_coupon', repeat_polar(16,[(0,65),(.16,80),(.38,80)],2), [
        *windows(43,4,18,49,45),box(0,0,30,30,4)]
    yield 'clover_coupling', repeat_polar(4,[(0,78),(.5,45)],14), [
        *bolt(0,0,106,4,18), *bolt(0,0,64,4,10,45),disc(0,0,28)]
    yield 'brake_rotor', disc(0,0,180), [
        *bolt(0,0,150,20,10), *polar_slots(52,10,29,10,-38,9),
        *bolt(0,0,56,5,10),disc(0,0,24)]
    yield 'spline_socket', polygon(regular(166,8,22.5),10), [
        *bolt(0,0,128,8,12),crown(10,34,47,2)]
    yield 'pinwheel_hub', repeat_polar(8,[(-.42,53),(-.06,85),(.19,85),(.31,53)],4), [
        *bolt(0,0,124,8,10,0), *polar_slots(36,8,22,10,25),disc(0,0,24)]
    yield 'differential_ring', crown(20,77,89,2), [
        *bolt(0,0,122,16,10,9),crown(8,32,44,3)]


def wave(x, y, radius, half_waves, width):
    """Parallel runs of alternating semicircles joined at vertical tangents."""
    top, bottom = [], []
    for i in range(half_waves):
        sign = 1 if i%2 == 0 else -1
        mid = x + (2*i+1)*radius
        for run,delta in ((top,width/2),(bottom,-width/2)):
            r = radius+sign*delta
            run.append(Part.Arc(V(mid-r,y),V(mid,y+sign*r),V(mid+r,y)).toShape())
    a,b = x, x+2*radius*half_waves
    r = width/2
    right = Part.Arc(V(b+r,y),V(b,y+(-1)**half_waves*r),V(b-r,y)).toShape()
    left = Part.Arc(V(a+r,y),V(a,y-r),V(a-r,y)).toShape()
    return Part.Wire(top + [right] + bottom[::-1] + [left])


def wavy_slot(x,y,radius,half_waves,width):
    return lambda offset: wave(x,y,radius,half_waves,width+2*offset)


def lobes(count, r, amp, fillet, phase=0):
    return repeat_polar(count, [(0,r+amp),(.5,r-amp)],fillet,phase)


def curved_parts():
    # 71–80. Tight and broad curves, repeated changes of arc direction.
    yield 'wave_shuttle', box(0,0,176,98,14), [
        *four(74,36,10), wavy_slot(-65,17,13,5,10),wavy_slot(-65,-17,13,5,10)]
    yield 'serpentine_link', wavy_slot(-60,0,20,3,26), [
        disc(-40,20,12),disc(0,-20,12),disc(40,20,12), *drill(10,(-60,0),(60,0))]
    yield 'orbit_cam', lobes(3,70,20,25,90), [
        *bolt(0,0,108,3,16,90), *windows(36,3,13,59,30),disc(0,0,28)]
    yield 'sector_scale', sector(0,0,64,48,-85,85), [
        *bolt_ends(64,-85,85,16),sector(0,0,53,11,-64,64),
        *[disc(p.x,p.y,10) for p in (radial(74,a) for a in range(-60,61,15))]]
    yield 'twin_scroll', disc(0,0,172), [
        disc(0,0,22), *windows(27,2,12,116,0),
        *windows(47,2,12,140,90), *windows(68,2,12,154,0)]
    yield 'scotch_yoke', chain((-83,-17),(-48,-17),(-32,-23,-26,-43),
        (0,-69,26,-43),(32,-23,48,-17),(83,-17),(83,17),(48,17),
        (32,23,26,43),(0,69,-26,43),(-32,23,-48,17),(-83,17)), [
        slot(0,0,103,18,90), *drill(12,(-67,0),(-43,0),(43,0),(67,0))]
    yield 'iris_plate', disc(0,0,172), [*bolt(0,0,148,8,10,22.5),
        *[sector(p.x,p.y,40,11,a-6,a+33) for a in range(0,360,60)
          for p in [radial(18,a-30)]],disc(0,0,48)]
    yield 'harmonic_guide', box(0,0,178,136,24), [
        *four(70,49,12), wavy_slot(-60,0,20,3,12),
        *drill(14,(-40,-20),(0,20),(40,-20)),
        slot(0,47,86,12),slot(0,-47,86,12)]
    yield 'cycloid_test_disc', lobes(10,75,9,6,9), [
        *polar_slots(52,10,25,11,24,9),*bolt(0,0,56,5,11,9),disc(0,0,22)]
    yield 'labyrinth_cover', disc(0,0,178), [disc(0,0,16),
        *[sector(0,0,r,10,angle+gap,angle+360-gap)
          for r,angle,gap in [(24,0,30),(42,180,20),(60,0,15),(78,180,12)]]]


def precision_parts():
    # 81–90. Short flats, diagonal cuts, corner transitions and precision fits.
    teeth = [(0,0),(168,0),(168,60)]
    for x in range(168,0,-21):
        teeth.extend([(x-5,60),(x-7,34),(x-15,34),(x-17,60)])
    yield 'comb_gauge', polygon(teeth+[(0,60)],2), [
        slot(32,15,38,12), *drill(12,(71,15),(97,15)),slot(136,15,38,12)]
    yield 'truss_bridge', box(0,0,180,80,12), [
        *four(76,26,10),
        *[polygon([(x-14,-24),(x+14,-24),(x,24)],4) for x in (-48,-8,32)],
        *[polygon([(x-14,24),(x+14,24),(x,-24)],4) for x in (-28,12,52)]]
    yield 'diamond_grille', polygon([(-85,-42),(-62,-65),(62,-65),(85,-42),
                                      (85,42),(62,65),(-62,65),(-85,42)],6), [
        *[polygon([(x+a,y+b) for a,b in regular(30,4)],2)
          for x,y in grid(4,3,38,40)], *drill(10,(0,-52),(0,52))]
    yield 'dovetail_key', polygon([(-78,-24),(-43,-24),(-56,-52),(-18,-52),(-6,-24),
        (6,-24),(18,-52),(56,-52),(43,-24),(78,-24),(78,24),(43,24),
        (56,52),(18,52),(6,24),(-6,24),(-18,52),(-56,52),(-43,24),(-78,24)],3), [
        *four(35,37,12),*drill(14,(-61,0),(61,0)),box(0,0,70,20,3)]
    yield 'limit_switch_bridge', polygon([(-86,-48),(86,-48),(86,-16),(60,-16),
        (60,48),(28,48),(28,12),(-28,12),(-28,48),(-60,48),(-60,-16),(-86,-16)],6), [
        *[slot(x,15,40,12,90) for x in (-44,44)],*drill(12,(-70,-32),(70,-32)),
        slot(0,-28,90,12),*drill(10,(-15,-5),(15,-5))]
    yield 'cross_slide', polygon([(-32,-82),(32,-82),(32,-32),(82,-32),(82,32),
        (32,32),(32,82),(-32,82),(-32,32),(-82,32),(-82,-32),(-32,-32)],8), [
        *polar_slots(55,4,34,14,90),*bolt(0,0,54,4,10,45),box(0,0,24,24,4)]
    yield 'fishbone_plate', box(0,0,174,112,19), [
        *[slot(x,y,42,10,sign*49) for x in (-57,-19,19,57) for y,sign in ((27,1),(-27,-1))],
        *drill(10,(-66,0),(-33,0),(0,0),(33,0),(66,0))]
    yield 'fan_shroud', box(0,0,166,166,21), [
        *four(66,66,14),*windows(65,8,14,26),*windows(43,6,14,33,30),disc(0,0,48)]
    yield 'rack_segment', polygon([(0,0),(176,0),(176,40)] +
        [(x-u,h) for x in range(176,0,-16) for u,h in ((3,40),(6,54),(11,54),(14,40))]
        + [(0,40)],1.1),[slot(26,18,28,12),slot(150,18,28,12),*drill(12,(62,18),(88,18),(114,18))]
    yield 'multi_axis_fixture', polygon([(-88,-42),(-60,-70),(60,-70),(88,-42),
        (88,42),(60,70),(-60,70),(-88,42)],8), [
        *four(53,54,12), *[slot(x,y,38,12,45 if x*y>0 else -45) for x,y in grid(2,2,115,58)],
        *drill(12,(-74,0),(74,0),(0,-54),(0,54)),polygon(regular(68,8,22.5),4)]


def challenge_parts():
    # 91–100. Combine contour counts and difficult continuous profiles.
    yield 'chevron_rotor', disc(0,0,180), [
        *[polygon([(p.x,p.y) for p in (radial(39,a),radial(60,a+8),radial(79,a),
            radial(79,a+12),radial(60,a+23),radial(39,a+18))],3) for a in range(0,360,36)],
        *bolt(0,0,47,6,10),disc(0,0,22)]
    # A golden-angle sequence avoids a regular pitch and varies rapid heading.
    yield 'spiral_diffuser', disc(0,0,176), [
        disc(p.x,p.y,10) for i in range(1,64)
        for p in [radial(9.7*i**.5,i*137.507764)]]
    yield 'turbine_coupling', crown(9,74,89,4), [
        *polar_slots(53,9,31,11,37,4),*bolt(0,0,58,9,10),polygon(regular(26,6),3)]
    # Two interleaving combs leave one continuous, winding outer contour.
    path = [(-88,-87),(88,-87)]
    for k in range(4):
        y = -75+k*40
        path += [(88,y),(-70,y),(-70,y+10),(88,y+10)]
    path += [(88,87),(-88,87)]
    for k in reversed(range(4)):
        y = -55+k*40
        path += [(-88,y+10),(70,y+10),(70,y),(-88,y)]
    yield 'meander_coupon', polygon(path,3), []
    yield 'arc_timing_ring', disc(0,0,180), [
        *windows(78,15,10,12,6),*windows(60,10,10,20,18),
        *windows(42,6,10,36),*windows(24,3,10,73,60),disc(0,0,16)]
    yield 'six_arm_spider', repeat_polar(6,[(-.5,43),(-.17,55),(-.21,74),(-.1,90),
        (.1,90),(.21,74),(.17,55)],3), [
        *polar_slots(66,6,26,10),*bolt(0,0,58,6,11,30),lobes(6,14,2,2)]
    yield 'rosette_guard', lobes(12,82,8,5), [
        *polar_slots(58,12,26,11,-24,4), *windows(34,6,12,31,15),disc(0,0,32)]
    yield 'split_pitch_ring', crown(30,80,90,1.4), [
        *bolt(0,0,132,20,10),*windows(47,7,12,26,9),crown(7,21,31,2)]
    yield 'encoder_grid', polygon(regular(180,12,15),7), [
        *bolt(0,0,148,27,10),*bolt(0,0,116,21,10,11),
        *bolt(0,0,84,15,10,4),*bolt(0,0,52,9,10,18),disc(0,0,20)]
    yield 'compound_index_wheel', crown(24,79,90,1.8), [
        *bolt(0,0,134,24,10,7.5),*polar_slots(47,12,17,10,31),
        *bolt(0,0,56,8,10,22.5),polygon(regular(27,6),3)]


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
    boxes = [w.BoundBox for w, _, _ in cuts]
    for i, (w, _, _) in enumerate(cuts[:-1]):
        assert profile.isInside(w.Vertexes[0].Point, 1e-6, False)
        for j, (other, _, _) in enumerate(cuts[i+1:], i+1):
            a,b = boxes[i],boxes[j]
            if max(b.XMin-a.XMax, a.XMin-b.XMax, b.YMin-a.YMax, a.YMin-b.YMax) > 4.9:
                continue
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
    assert len(batch) == 101
    OUT.mkdir(exist_ok=True)
    for name, text, _, _ in batch:
        (OUT / (name+'.ngc')).write_text(text,encoding='ascii')
    print(len(batch), 'files,', sum(len(row[2]) for row in batch), 'contours')
