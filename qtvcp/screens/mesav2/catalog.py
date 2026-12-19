"""Parametric gallery. Field order follows the supplied drawings, in metric job axes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    code: str
    name: str
    family: str
    defaults: dict
    letters: str
    keywords: str
    hint: str


LIBRARY = {}
CODES = {}
CHOICES = {
    "plate": ("Left", "Right"),
    "hand": ("Right", "Left"),
    "edge": ("Bottom", "Top", "Left", "Right"),
    "kind": ("Angle", "Flat bar", "T"),
    "form": ("Round", "Rounded plate"),
    "oval": ("Obround", "Ellipse"),
    "finish": ("Round", "Chamfer", "Sharp"),
    "align": ("Vertical", "Horizontal"),
    "direction": ("CW", "CCW"),
    "leadtype": ("Different", "Same"),
    "entry": ("P0", "P1", "P2"),
    "route": ("Independent", "Chain diagram"),
}
COUNTS = set("n n2 nx ny repeats first".split())
SIGNED = set("offset exx eyy clock clock2 deg enddeg".split())
ANGLES = set("clock clock2 deg enddeg sweep leadangle".split())
LABELS = dict(
    w="Width",
    h="Height",
    d="Diameter",
    od="Outside Ø",
    bore="Bore Ø",
    bolt="Bolt Ø",
    pcd="PCD",
    n="Count",
    r="Radius",
    t="Thickness",
    a="Base width",
    b="Top width",
    sh="Shoulder",
    dep="Depth",
    neck="Collar W",
    innerw="Opening W",
    innerh="Opening H",
    ir="Inside R",
    foot="Foot each",
    wall="Rim",
    cut="Split gap",
    s="Scrap",
    repeats="Repeats",
    plate="Plate side",
    first="Start key",
    px="Pitch X",
    py="Pitch Y",
    exx="Centre ΔX",
    eyy="Centre ΔY",
    length="Length",
    deg="Start",
    enddeg="End",
    clock="Clock",
    clock2="Clock 2",
    pitch="Pitch",
    rad="Outside R",
    angle="Angle",
    dia="Pipe Ø",
    clr="Clear/side",
    nx="Columns",
    ny="Rows",
    off="Hole from R",
    slot="Slot length",
    sw="Slot width",
    sy="Slot height",
    gap="Gap",
    left="Left T",
    right="Right T",
    bottom="Bottom T",
    top="Top T",
    bevel="Bevel",
    offset="Offset",
    dist="Centre dist",
    seat="Seat depth",
    bevelled="Bevels",
    sym="Symmetric",
    convex="Convex",
    lrad="Left R",
    rrad="Right R",
    ld="Left hole Ø",
    rd="Right hole Ø",
    lx="Left centre",
    rightsh="Left rise",
    stream="Lead in",
    n2="Count 2",
    pcd2="PCD 2",
    bolt2="Bolt Ø 2",
    heel="Heel R",
    toe="Toe trim",
    bow="Arc sag",
    light="Light Ø",
    reach="Arm length",
    web="Web width",
    flange="Flange W",
    ft="Flange T",
    root="Root R",
    edge="Host edge",
    land="Edge land",
    minweb="Min web",
    stagger="Stagger",
    fix="Fixing Ø",
    inset="Inset",
    ext1="Start leg",
    ext2="End leg",
    tabs="Tab holes Ø",
    tab="Pull tab",
    cutangle="Split",
    split="Split width",
    leadtype="Exit angle",
    leadangle="Lead angle",
    sweep="Sweep",
    direction="OD sense",
    roundin="Arc in",
    roundout="Arc out",
    entry="Pierce",
    route="Path",
    leg="Leg T",
    arm="Arm T",
    lheight="Left H",
    rheight="Right H",
    hand="Hand",
    rise="Bottom ΔY",
    low="Lower span",
    rh="Right inset",
    lh="Left inset",
    z1="Inner LL",
    z2="Inner UL",
    z3="Inner UR",
    z4="Inner LR",
    q1="Outer LL",
    q2="Outer UL",
    q3="Outer UR",
    q4="Outer LR",
    ll="Lower left",
    lr="Lower right",
    ul="Upper left",
    ur="Upper right",
)
ANGLES.add("cutangle")


def add(name, family, spec, hint, keywords="", letters=None):
    i = len(LIBRARY) + 1
    code = f"{i:02}" if i <= 50 else f"S{i - 50:02}"
    values = {}
    for field in spec.split():
        k, _, v = field.partition("=")
        if k in CHOICES:
            values[k] = CHOICES[k][int(v or 0)]
        elif v:
            values[k] = int(v) if k in COUNTS else float(v)
        else:
            values[k] = False
    if i in (1, 2, 3):
        values.update(direction="CW", first=7)
        if i == 1:
            values["leadangle"] = 45.0
        else:
            values["leadtype"] = "Different"
    if i in (
        8,
        9,
        11,
        12,
        13,
        14,
        16,
        17,
        18,
        19,
        20,
        21,
        22,
        23,
        24,
        25,
        26,
        27,
        28,
        29,
        30,
        31,
        32,
        33,
        34,
        35,
        36,
        37,
        38,
        39,
        43,
        44,
        45,
        46,
        49,
        50,
    ):
        values["roundin"] = False
    if i in (
        8,
        11,
        13,
        14,
        22,
        23,
        24,
        25,
        26,
        27,
        28,
        29,
        30,
        31,
        32,
        33,
        34,
        35,
        43,
        44,
        45,
        46,
        49,
        50,
    ):
        values["roundout"] = False
    if i == 31:
        values.update(sym=True, convex=True)
    if i == 56:
        values.update(ll=True, lr=True)
    title = f"{code}  {name}"
    LIBRARY[title] = Template(
        code,
        name,
        family,
        values,
        letters
        if letters is not None
        else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[: len(spec.split())]
        if i <= 50
        else "",
        keywords,
        hint,
    )
    CODES[code] = title


def active_fields(v):
    """Keep the form stable while distinguishing parameters for alternate variants."""
    off = set()
    if "form" in v:
        off.update(("w", "h", "r") if v["form"] == "Round" else ("od",))
    if v.get("finish") == "Sharp":
        off.add("r")
    if v.get("sym"):
        off.update("left right top z2 z3 z4 q2 q3 q4".split())
    if v.get("bevelled"):
        off.add("convex")
    if "kind" in v:
        if v["kind"] != "Angle":
            off.add("hand")
        if v["kind"] == "Flat bar":
            off.update(("flange", "ft"))
    if v.get("route") == "Independent":
        off.add("stream")
    return v.keys() - off


def field_label(template, key):
    i = list(template.defaults).index(key)
    letter = template.letters[i : i + 1]
    label = LABELS.get(key, key.capitalize())
    if template.code == "01" and key == "direction":
        label = "Cut sense"
    if template.code == "40":
        label = {"lheight": "Right drop", "rheight": "Left height"}.get(key, label)
    if template.code == "S06" and key == "seat":
        label = "Scallop R"
    return ((letter + " ") if letter and letter != "-" else "") + label + (" °" if key in ANGLES else "")


add(
    "Rectangle",
    "Blanks",
    "h=90 w=140",
    "Start keys 1/3/7/9 are upper left/right and lower left/right. Lead angle from Y toward X.",
    "plate",
    "DEBCG",
)
add(
    "Circle",
    "Blanks",
    "d=100",
    "Start key follows the numeric positions on the drawing, 2 at top and 6 at right.",
    "disc blank",
    "DBCG",
)
add(
    "Ring",
    "Blanks",
    "bore=65 od=120",
    "Concentric bore first, opposite to OD. Use keys 1–9 except 5.",
    "washer annulus",
    "DEBCH",
)
for name, spec in [
    ("Chain Rectangle 1", "h=60 w=80"),
    ("Chain Rectangle 2", "h=60 w=45"),
    ("Chain Circle", "d=60"),
    ("Rip Cut", "h=65 w=55"),
]:
    add(
        name,
        "Chain",
        spec + " stream=10 s=8 repeats=2 plate",
        "Plate side sets approach. Repeats count rows. Scrap separates compensated paths. Review the continuous links.",
        "common line strip",
        "ABCD--" if "Circle" not in name else "ABC--",
    )
add(
    "Flange",
    "Blanks",
    "bore=90 od=180 pcd=140 bolt=14 n=6 clock=90",
    "Zero bore or count omits that operation. PCD passes through hole centres.",
    "PCD bolt circle",
    "ABCDE-",
)
add(
    "Split Ring",
    "Blanks",
    "bore=80 od=145 cutangle=38",
    "Missing angle clockwise from the 45° ray.",
    "collar",
)
add(
    "Ring Degrees",
    "Blanks",
    "ir=65 rad=120 deg=15 enddeg=110",
    "Radii from the datum. Angles measured from drawing Y (right) toward X (up).",
    "annular sector",
)
add("Straight Lug", "Lugs", "w=100 h=140 d=40", "Lower semicircle and optional concentric hole.", "eye")
add("Lug Frame", "Lugs", "w=110 h=140 t=20", "Open U, constant wall on legs and round base.", "fork")
add(
    "Slant Lug",
    "Lugs",
    "w=145 h=160 off=62 d=36 sh=28 r=44",
    "Hole centre from the right edge. Radius also sets its height from bottom.",
    "eye",
)
add(
    "Lift Lug",
    "Lugs",
    "w=145 h=165 d=38 sh=26 r=45",
    "Centred eye. Both cheeks tangent to the lower radius.",
    "padeye",
)
add(
    "Wedge Pair",
    "Chain",
    "w=96 h=72 bevel=10 s=8 plate route",
    "Independent wedges have a physical scrap gap. Chain diagram uses a shared diagonal.",
    "gusset",
    "ABCE",
)
for n in range(16, 22):
    slant = n % 2
    family = ["Pipe Support", "Projection", "Slot"][(n - 16) // 2]
    spec = "a=160 h=120 " if slant else "w=160 h=120 "
    if n <= 17:
        spec += ("b=124 " if slant else "") + "r=45 dep=32"
    else:
        spec += "dep=38 neck=60" + (" b=126" if slant else "")
    add(
        ("Slant " if slant else "Straight " if n == 16 else "Vertical ") + family,
        "Supports",
        spec,
        "Base at upper edge. "
        + ("Seat depth from lower edge to crown." if n <= 17 else "Collar measured from lower edge."),
        "saddle" if n <= 17 else "tenon notch",
    )
for i, name in enumerate(
    [
        "Octagon",
        "Square Corner Radius In",
        "Square Corner Radius Out",
        "Square With Hole",
        "Octagonal Frame",
        "Frame Corner Radius In",
        "Frame Corner Radius Out",
        "Square Frame",
        "Rectangular Frame",
    ]
):
    spec = "w=160 h=120 " + ("d=42" if i < 4 else "innerw=94 innerh=60" + (" ir=10" if i != 8 else ""))
    if i % 4 != 3 and i != 8:
        spec += " bevel=18" if i % 4 == 0 else " r=18"
    add(
        name,
        "Frames",
        spec,
        "Centred opening. "
        + ("Concave corner scoops." if i in (2, 6) else "Zero corner size gives a sharp corner."),
        "plate",
    )
add(
    "Universal Frame",
    "Frames",
    "w=180 h=140 sym bottom=25 left=25 top=25 right=25 z1=8 z2=8 z3=8 z4=8 bevelled convex q1=18 q2=18 q3=18 q4=18",
    "Symmetry uses bottom wall and lower-left radii throughout. LL/UL/UR/LR follow the drawing.",
)
for i, name in enumerate(["Rectangular Hole", "Vertical Hole", "Horizontal Hole", "Circular Hole"]):
    add(
        name,
        "Openings",
        ["w=85 h=50 r=9", "w=28 h=85", "w=85 h=28", "d=50"][i],
        "Internal contour. X/Y set the first centre. Pattern pitch is centre to centre.",
        "cutout slot",
        "CDE"[: [3, 2, 2, 1][i]],
    )
add(
    "Beam Support",
    "Supports",
    "a=55 b=85 h=160 sh=45 rightsh=66 offset=80",
    "A at upper right. F is the horizontal gap between right ends of B and A.",
)
add(
    "Truss Support",
    "Supports",
    "a=160 b=86 h=145 sh=30",
    "Upper base, equal shoulders, centred lower edge.",
)
add("Angular Truss", "Supports", "a=150 h=155 sh=30", "Short vertical shoulders above tapered point.")
add(
    "Triangle",
    "Blanks",
    "a=130 h=120 offset=-40",
    "Positive offset places apex left of upper left corner.",
)
add(
    "Beveled Rectangle",
    "Blanks",
    "a=155 b=84 lheight=40 rheight=135",
    "C is drawn at right, D at left. Base at top.",
)
add("Trapezoid", "Blanks", "a=160 b=85 h=120 offset=-32", "Positive offset moves the lower edge left.")
add(
    "Quad Side",
    "Blanks",
    "a=165 low=80 rise=30 lheight=140 rh=30 rheight=110 lh=55",
    "Require A=B+E+G and D=C+F. Lower edge slopes down to right.",
)
add(
    "Lap Joint",
    "Drilling",
    "w=200 h=105 nx=4 px=44 py=46 bolt=18",
    "Two centred rows. Pitch Y is row centre separation.",
    "bolt pattern",
)
add(
    "Slotted Plate",
    "Drilling",
    "w=200 h=110 n=4 sw=20 sy=66 pitch=44",
    "Vertical slots centred across width. Equal W/H gives holes.",
)
add(
    "Lamp Base",
    "Drilling",
    "w=180 h=140 bolt=16 py=76 px=120 bore=44 r=14",
    "D is vertical spacing and E horizontal. Optional central bore.",
)
add(
    "CAM",
    "Lugs",
    "w=190 lrad=54 rrad=30 ld=45 rd=22 dist=96 lx=56",
    "Outer lobes share two tangents. G and F locate hole centres from left. D zero omits both holes.",
    "link",
)
for i in (1, 2):
    add(
        f"L Bracket {i}",
        "Chain",
        f"w=130 h=82 leg={32 if i == 1 else 76} arm=30 s=10 stream=12 plate route",
        "Interlocked pair." if i == 1 else "Single L with a side approach.",
        "angle",
        "ABCDFG",
    )
for name in ("BI Damper", "Damper"):
    add(
        name,
        "Lugs",
        "dist=150 od=104 bore=60 t=26 r=12 entry",
        "Distance between centres. Tangent neck relief. P0 left, P1 upper right, P2 right neck.",
        "handle",
        "ABCDEJ",
    )

add(
    "Pipe penetration doubler",
    "Shipyard",
    "form od=180 w=210 h=165 r=15 dia=88 clr=3 exx=8 eyy=0 split=0",
    "Eccentric opening. Positive split opens a radial channel to the right.",
    "penetration reinforcement",
)
add(
    "Split pipe collar pair",
    "Shipyard",
    "bore=95 od=175 clock=0 gap=8 tabs=10",
    "Physical parallel split centred on diameter. Four mirrored holes on mid-wall lands.",
    "flange halves",
)
add(
    "Pipe saddle with mounting feet",
    "Shipyard",
    "dia=112 clr=2 seat=42 w=156 h=100 foot=40 fix=12 slot=22",
    "Saddle in upper edge. Feet extend each side. Slot length equal to fixing diameter gives round holes.",
    "support",
)
add(
    "Stiffener clearance cutout",
    "Shipyard",
    "w=200 h=145 kind web=22 dep=70 flange=78 ft=18 clr=3 root=4 hand edge",
    "Edge-open profile. Hand sets angle flange side. Depth from selected edge.",
    "cope bar tee",
)
add(
    "Bracket knee",
    "Shipyard",
    "w=195 h=158 heel=18 toe=22 bow=10 light=35",
    "Heel scoop, equal toe trims. Positive sag bows the free edge outward.",
    "gusset",
)
add(
    "Scalloped web plate",
    "Shipyard",
    "length=260 dep=110 r=14 ll lr ul ur n=4 pitch=54 seat=13",
    "Selected corner reliefs and centred semicircular top scallops. Seat is scallop radius.",
    "scupper",
)
add(
    "Oval manhole reinforcement ring",
    "Shipyard",
    "oval w=210 h=124 wall=28 n=10 inset=14 bolt=10",
    "Clear opening. Ellipse mode adds to both semiaxes. Normal offset varies. Inset from outer axes.",
    "obround doubler",
)
add(
    "Coaming corner insert",
    "Shipyard",
    "ir=70 wall=35 sweep=90 ext1=38 ext2=42 hand",
    "Annular bend with tangent ends, mirrored for left hand.",
    "corner strip",
)
add(
    "Machinery foundation plate",
    "Shipyard",
    "length=260 w=175 finish r=14 nx=3 ny=2 px=94 py=110 sw=14 slot=36 align bore=54",
    "Centred grid of mounting slots. Pitch measured between centres.",
    "bedplate",
)
add(
    "Pump or motor alignment shim",
    "Shipyard",
    "w=135 length=155 sw=42 dep=86 r=16 edge tab",
    "Open slot with two end radii. Optional centred pull tab on opposite edge.",
    "horseshoe",
)
add(
    "Drain or ventilation grille",
    "Shipyard",
    "w=250 h=175 land=15 sw=12 slot=28 px=46 py=27 stagger=10 minweb=7",
    "Horizontal rounded slots. Equal width and length give circles. Stagger shifts alternate rows.",
    "perforated vent",
)
add(
    "Flange adapter plate",
    "Shipyard",
    "form od=245 w=275 h=250 r=18 bore=72 pcd=140 n=6 bolt=15 clock=15 pcd2=200 n2=8 bolt2=13 clock2=0",
    "Independent bolt circles. Angles counterclockwise from +X.",
    "PCD adapter",
)
