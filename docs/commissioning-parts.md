# Mesa V2 commissioning drawings

Choose one file at a time from `nc_files/commissioning`. The
[illustrated catalogue](commissioning-parts.pdf) shows the finished
profiles. The [program index](commissioning-parts.csv) lists nominal
dimensions, pierce counts, preview travel limits and feed distance in
millimetres. Travel limits refer to the programmed path at zero offset.
They exclude the initial move from the current machine position, torch
width, clamps and additional clearance.

| Files | Purpose |
|---|---|
| 00 | Position check only. The axes trace a 60 × 40 mm rectangle starting at X12 Y12 with no plasma request. |
| 01–10 | Size, squareness, circles, radii and a gauge with holes from Ø10 to Ø18 in 2 mm steps |
| 11–20 | Tabs, mounting plates, angled slots, windows and bolt patterns |
| 21–30 | Brackets, gussets, yokes and a carriage plate |
| 31–40 | Curved links, arc slots, a crank, a coupler and a handwheel |
| 41–50 | Flanges and adapters with circular, slotted, keyed and combined patterns |

## Before loading

- These are independent test drawings. They **share the same G54 work area**.
  Each nominal outline has minimum X and Y of 12 mm in G54.
  The lead-ins and kerf extend outside this outline. Use a fresh area of stock for each program and check
  the entire preview, approach, lead-ins and fixture clearance.
- The cut programs use **3000 mm/min** nominal feed and **1.5 mm** full kerf
  as test assumptions. The XY path already includes 0.75 mm compensation
  on the scrap side. Never compensate these NGC files again. Changing
  the material or feed override does not change the path or kerf.
- Match NOMINAL PROGRAM FEED to the file before selecting a material.
  Verify the process for the actual machine, thickness and material. These
  are commissioning coupons with no certified fit, load rating or tolerance.
- Check in simulation first. Physical use remains subject to the existing
  [commissioning procedure](commissioning.md). External programs do not
  support automatic restart. Discard partial output after any failed export.

## Path conventions

All 50 cutting programs use the existing Mesa V2 XY contract 1. They cut
internal contours counterclockwise, then the outside clockwise. Each contour
starts with a tangent quarter-circle in scrap, radius 2.5 mm inside and
3 mm outside. It ends at the entry point on the compensated profile.
Each has its own Ready wait, queue drain, release, return wait and timeout
branches. The file does not select a material or command height or ignition.

The optional DXF drawings in the download are nominal millimetre geometry.
Use the INNER and OUTER layers to prepare a new CAM job with the appropriate
kerf, leads and feed. They contain no process settings.

## Verification

The native LinuxCNC offline interpreter at zero offset accepted all 51 files.
The checks cover 239 closed cutting contours, direction, approach, handshake
structure and XY travel. No controller, PHC hardware or physical cut was
used for this set. The generator in `tools/commissioning_parts.py` uses the
FreeCAD geometry kernel and the Mesa V2 FreeCAD post writer. Run the
regression from the project root with
`/usr/bin/python3 -m unittest discover -s tests -p test_commissioning.py`.
