"""Offline examples for the editor and disposable capture hook."""


def example(name):
    from catalog import CODES
    from nesting import part, new_feature, SETTINGS
    from patterns import new

    settings = dict(SETTINGS, sw=600, sh=300, kerf=1, margin=5)
    if name == "linear":
        p = part(x=40, y=40)
        plate = p["features"][0]
        plate.update(width=500, height=200, origin="Lower left")
        hole = new_feature("Circle")
        hole.update(side="Internal", diameter=16, ux=50, uy=40)
        hole["pattern"] = dict(new("Linear"), nx=5, ny=3, dx=100.0, dy=60.0)
        p["features"].append(hole)
    elif name == "polar":
        settings.update(sw=550, sh=380)
        p = part("Rounded rectangle", 260, 130)
        p["features"][0].update(width=445, height=245, radius=26, uy=65)
        slot = new_feature("Slot")
        slot.update(width=64, height=25, side="Internal", ux=150)
        slot["pattern"] = dict(
            new("Polar"),
            cx=0.0,
            cy=0.0,
            radius=150.0,
            arc="Partial arc",
            sweep=180.0,
            count=5,
            orient="Tangential",
        )
        p["features"].append(slot)
    elif name == "nest":
        settings.update(sw=1450, sh=950)
        p = part(CODES["08"], 250, 250)
        p["features"][0]["spec"].update(od=400, bore=200, pcd=320, bolt=18, n=12, clock=15)
        p["pattern"] = dict(new("Linear"), nx=3, ny=2, dx=450.0, dy=450.0)
    else:
        settings.update(sw=600, sh=600)
        p = part(CODES[name], 300, 300)
    return dict(parts=[p], settings=settings)
