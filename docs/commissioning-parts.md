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
| 51–60 | Multi-contour plates with 12 to 82 pierces apiece |
| 61–70 | Toothed rims, a spline, skewed slots and rotary patterns |
| 71–80 | Tangent arc reversals, curved guides and long circular slots |
| 81–90 | Comb teeth, trusses, dovetails, rack teeth and angled profiles |
| 91–100 | Combined challenges with dense patterns and long continuous cuts |

## Choosing a commissioning test

Start with a simple drawing to establish a baseline. The numbers group
different types of geometry. The last file does not test every condition.

| File | What to inspect |
|---|---|
| 51 drill jig | Compare the six-column hole spacing across rows and diagonals. |
| 60 perforated table | Check the count of 81 holes and one perimeter. Watch for sheet movement and distortion across the grid. |
| 62 timing disc | Compare tooth widths and corner shape around the 24-tooth rim. |
| 71 wave shuttle | Compare the two wave slots at each reversal between clockwise and counterclockwise arcs. |
| 80 labyrinth cover | Inspect the long arcs for roundness, smoothness at quadrant crossings and consistent gap width. |
| 89 rack segment | Inspect repeated short flats, root corners and pitch along the row. |
| 92 spiral diffuser | Check hole locations after repeated moves in changing directions. |
| 94 meander coupon | Inspect straightness and parallelism over a single 3.19 m contour. The narrow strips may distort. |
| 99 encoder grid | Compare diameters and spacing across four concentric hole patterns. |
| 100 compound index wheel | Inspect the relationship between the hexagonal bore, eight holes, twelve angled slots, outer bolt circle and 24 teeth. |

Record the setup, measured deviation, pierce count and any interruptions
for each test. Dense patterns and small features depend on the material
and process. The tooth profiles are test geometry with no specified gear
standard. These tests change geometry and contour count only. They do
not increase machine speed or acceleration limits.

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

All 100 cutting programs use the existing Mesa V2 XY contract 1. They cut
internal contours counterclockwise, then the outside clockwise. Each contour
starts with a tangent quarter-circle in scrap, radius 2.5 mm inside and
3 mm outside. It ends at the entry point on the compensated profile.
Each has its own Ready wait, queue drain, release, return wait and timeout
branches. The file does not select a material or command height or ignition.

The optional DXF drawings in the download are nominal millimetre geometry.
Use the INNER and OUTER layers to prepare a new CAM job with the appropriate
kerf, leads and feed. They contain no process settings.

## Verification

The native LinuxCNC offline interpreter at zero offset accepted all 101 files.
The checks cover 1,220 closed cutting contours, direction, approach, handshake
structure and XY travel. No controller, PHC hardware or physical cut was
used for this set. The generator in `tools/commissioning_parts.py` uses the
FreeCAD geometry kernel and the Mesa V2 FreeCAD post writer. Run the
regression from the project root with
`/usr/bin/python3 -m unittest discover -s tests -p test_commissioning.py`.
