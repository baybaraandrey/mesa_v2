"""Standalone FreeCAD CAM script post for Mesa V2 XY contract 1."""

import math

UNITS = "G21"
TOOLTIP = "Mesa V2 1.0.0 | XY plasma | G54 | single-pass Profile and CAM Array"
TOOLTIP_ARGS = "No arguments. Set Horizontal Feed on the single tool controller."


def require(condition, reason):
    if not condition:
        raise ValueError("Mesa V2: " + reason)


def number(value):
    require(math.isfinite(value) and abs(value) < 1e7, "Invalid coordinate or feed")
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def feed(speed, nominal=None):
    # FreeCAD stores velocities in mm/s. Array serializes them to six places.
    value = speed * 60
    if nominal is not None and abs(value - nominal) <= 0.000031:
        value = nominal
    require(0 < value <= 6000 and number(value) != "0", "Set feed above 0 through 6000 mm/min")
    return number(value)


def xy(point):
    return "X" + number(point[0]) + " Y" + number(point[1])


def kind(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def lead_in_out(obj):
    return type(getattr(obj, "Proxy", None)).__module__.endswith(".LeadInOut")


def validate_source(obj, controller):
    require("Invalid" not in getattr(obj, "State", ()), "Recompute the failed CAM operation")
    if hasattr(obj, "Placement"):
        require(obj.Placement.isIdentity(), "Reset the operation placement and set the job origin")
    if kind(obj) == "ObjectArray":
        require(obj.Base and obj.Offset.z == 0 and obj.Type in ("Linear1D", "Linear2D"),
                "Use a planar linear array of profiles")
        if obj.Type == "Linear2D":
            require((not obj.CopiesX or obj.Offset.x) and (not obj.CopiesY or obj.Offset.y),
                    "Each repeated axis needs nonzero spacing")
        else:
            require(obj.Offset.x or obj.Offset.y, "Set nonzero array spacing")
        for base in obj.Base:
            validate_source(base, controller)
        return
    if lead_in_out(obj):
        require(not obj.KeepToolDown and not obj.RapidPlunge,
                "Disable Keep Tool Down and Rapid Plunge for LeadInOut")
        validate_source(obj.Base, controller)
        return
    require(kind(obj) == "ObjectProfile", "Use Profile, LeadInOut or a linear CAM Array")
    require(obj.ToolController == controller, "Use one tool controller for every profile")
    require(str(obj.CoolantMode) == "None", "Set Profile coolant to None")


class Program:
    def __init__(self, controller):
        self.nominal = controller.HorizFeed.Value * 60
        base = feed(controller.HorizFeed.Value)
        require(abs(self.nominal - round(self.nominal, 1)) < 1e-6,
                "Set Horizontal Feed in 0.1 mm/min increments")
        self.lines = ["(MESA V2 XY 1)", "(MACHINE: MESA V2)", "(POST: FREECAD)",
                      "(POST VERSION: 1.0.0)", "(GCODE CONTRACT: 1)",
                      f"(NOMINAL FEED: {base} MM/MIN)",
                      "G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54",
                      "M65 P0", "M65 P1", "M48", "F" + base]
        self.count = 0
        self.depth = None

    def begin(self, point, z):
        if self.depth is None:
            self.depth = z
        require(abs(z - self.depth) < 0.00001, "Use one cutting depth and a single pass")
        self.count += 1
        require(self.count <= 49949, "Too many contours")
        label = f"o{100 + 2*self.count}"
        approach = "G0 " + xy(point)
        if self.lines[-1] == approach:
            self.lines.pop()
        self.lines.extend([f"(MESA CONTOUR {self.count})", approach, "M64 P0",
                           "M66 P0 L3 Q30", label + " if [#5399 EQ -1]", " M65 P0",
                           " (abort, Ready timeout)", label + " endif"])

    def end(self):
        label = f"o{101 + 2*self.count}"
        self.lines.extend(["M66 P0 L0", "M65 P0", "M66 P2 L3 Q10",
                           label + " if [#5399 EQ -1]", " (abort, Retract timeout)",
                           label + " endif"])

    def arc(self, code, start, end, p, suffix):
        i, j = p.get("I", 0), p.get("J", 0)
        r = math.hypot(i, j)
        cx, cy = start[0] + i, start[1] + j
        require(p.get("K", 0) == 0 and r >= .001 and
                abs(math.dist(end, (cx, cy)) - r) < .0001, "Invalid XY arc")
        target = end
        full = xy(start) == xy(end)
        if full:
            require(math.dist(start, end) < 1e-9, "Arc below coordinate resolution")
            target = (cx + i, cy + j)
        self.lines.append(f"{code} {xy(target)} I{number(i)} J{number(j)}{suffix}")
        if full:
            self.lines.append(f"{code} {xy(end)} I{number(-i)} J{number(-j)}")

    def operation(self, commands):
        # A CAM plunge and a clearance retract delimit each contour. Never
        # infer a missing boundary from a lateral move or end of input.
        point = z = last_feed = None
        active = False
        before = self.count
        for cmd in commands:
            code, p = cmd.Name, cmd.Parameters
            if code.startswith("(") and code.endswith(")"):
                continue
            arc = code in ("G2", "G3")
            require((arc or code in ("G0", "G1")) and
                    set(p) <= set("XYZFIJK" if arc else "XYZF"),
                    f"Unsupported CAM command or parameters in {code}")
            for v in p.values():
                number(v)
            dest = point
            if "X" in p or "Y" in p:
                require(point is not None or ("X" in p and "Y" in p),
                        "First approach needs both X and Y")
                dest = (p.get("X", point[0] if point else None),
                        p.get("Y", point[1] if point else None))
            level = p.get("Z", z)
            moved = dest is not None and (point is None or xy(dest) != xy(point))
            if code == "G0":
                if active:
                    require(not moved and level > z and last_feed is not None,
                            "Expected a clearance retract after cutting")
                    self.end()
                    active = False
                if moved:
                    self.lines.append("G0 " + xy(dest))
            elif not active:
                require(code == "G1" and point is not None and not moved and
                        z is not None and level < z, "Expected a vertical Profile plunge")
                self.begin(point, level)
                active, last_feed = True, None
            else:
                require(abs(level - z) < 1e-7 and (arc or moved),
                        "Ramps, extra depths and zero-length cuts are unsupported")
                f = feed(p["F"], self.nominal) if "F" in p else last_feed
                require(f is not None, "First XY cut needs a positive feed")
                suffix = "" if f == last_feed else " F" + f
                if arc:
                    self.arc(code, point, dest, p, suffix)
                else:
                    self.lines.append("G1 " + xy(dest) + suffix)
                last_feed = f
            point, z = dest, level
        require(not active and self.count > before, "Empty profile or missing final retract")


def export(objects, filename, argstring):
    """FreeCAD's WrapperPost passes '-' and saves the returned text itself."""
    require(not (argstring or "").strip(), "Clear the postprocessor arguments")
    controller = program = None
    fixture = False
    # During recompute the GUI can briefly list a dressed profile alongside
    # its source. The dressed path already contains the complete profile.
    active = [obj for obj in objects if getattr(obj, "Active", True)]
    dressed = [obj.Base.Name for obj in active if lead_in_out(obj)]
    require(len(set(dressed)) == len(dressed), "Multiple dressups for the same profile")
    for obj in active:
        if obj.Name in dressed:
            continue
        commands = obj.Path.Commands
        if obj.Name == "Fixture" and not getattr(obj, "Proxy", None):
            require(len(commands) == 1 and commands[0].Name == "G54" and
                    not commands[0].Parameters, "Select G54 only")
            fixture = True
        elif kind(obj) == "ToolController":
            require(controller is None, "Post a single tool and material per file")
            require(obj.ToolNumber > 0 and obj.Tool.Diameter.Value > 0, "Invalid tool or kerf")
            for cmd in commands:
                require(cmd.Name.startswith("(") or
                        (cmd.Name in ("M6", "M06") and cmd.Parameters == {"T": obj.ToolNumber}),
                        "Set Spindle Direction to None and disable tool commands")
            controller = obj
            program = Program(obj)
        else:
            require(fixture and controller is not None, "Expected G54 and a tool controller")
            validate_source(obj, controller)
            try:
                program.operation(commands)
            except ValueError as exc:
                raise ValueError(f"{obj.Label} - {exc}") from exc
    require(program is not None and program.count, "No active CAM profiles")
    text = "\n".join(program.lines + ["M65 P0", "M65 P1", "M2", ""])
    if filename and filename != "-":
        with open(filename, "w", encoding="ascii", newline="\n") as out:
            out.write(text)
    return text
