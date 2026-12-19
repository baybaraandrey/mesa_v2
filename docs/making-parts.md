# Single Cut and Conversational

The drawing colors described here use **Original Yellow**. Other [themes](touch-mode.md) change the colors of cuts and guide marks. The symbols stay the same.

Open [Shape gallery and editable patterns](shapes-patterns.md) for the Burny drawings, shipyard templates, chain restrictions and repeat examples.

Both tools make metric XY jobs. Conversational editing works offline. Before loading, verify the active work origin, homing and stationary state. Resolve any process fault or clearance warning and DISARM. Use [Bounds and Torch](job-safety.md) to check the job before starting. Only an explicit load replaces the current program. Save any needed conversational file before closing. Normal idle shutdown removes temporary jobs. An interruption can leave temporary files behind. Restart metadata always expires with the session.

## SINGLE CUT

1. Jog to the starting point. Open **SINGLE CUT** on MAIN.
2. Check the displayed start in work coordinates. Select X+, X−, Y+ or Y− along a work axis. Enter positive length in mm and nominal feed in mm/min. A profile applies the [material feed preset](materials.md).
3. Check the endpoint. For example X+ 1000 from X200 Y300 ends at X1200 Y300. **LOAD PREVIEW** prepares the program. A moved starting point or an endpoint outside travel requires correction.
4. Verify the straight line, fixture and FEED. A G0 approaches the recorded start even if the machine has since moved. Confirm the entire approach remains safe. Choose torch mode, RESET / ARM and press **CYCLE START** separately.

The program requests Ready, feeds to the end, releases the request and waits for retraction. Test with four 30 mm moves starting at work X50 Y50 in simulation. Check the return to X50 Y50 with no offset changes.

## CONVERSATIONAL

The left sheet shows planned Job XY coordinates. MAIN still owns the loaded program. **CYCLE START always concerns the loaded file.** Editing, switching tabs, PREVIEW, NEST and SAVE leave it alone.

1. Start a NEW sheet or RESTORE a saved JSON draft. The first row is editable immediately. The shape selector and arrows change the selected feature. ADD PART appends a new editable rectangle to a valid sheet. COPY duplicates the selected part. Select any list row to edit it. Use ↑ and ↓ for cut order. DELETE removes a row when another remains. NEW resets the last row.
2. Try Flange at X200 Y200 on a 600 × 400 mm sheet. Enter Outside Ø 300, Bore Ø 150, Pitch Ø 240, Hole Ø 22 and Holes 8. Select a field to highlight its dimension. The small sketch shows local geometry before placement. Cyan marks the datum. Invalid dimensions can display a reference sketch. The large sheet shows the actual result after checking.
3. PROCESS applies one material, nominal F in mm/min, kerf and lead lengths in mm across the sheet. Verify these values explicitly. Selecting a material applies the existing feed preset on loading. A 60% small-hole setting requests 60% of F on qualifying circular internal cuts before any override. The next contour gets its own F. The default is 100%. Never infer PHC settings from this field.
4. PREVIEW refreshes the sheet immediately. Grey is the nominal profile, yellow the compensated cut with arrows, cyan the pierce, lead and order number, dashed purple the rapid between cuts. The first approach depends on machine position.
5. Use SAVE for a new .ngc and matching editable .json. Existing files are protected. RESTORE reads only drawing data. UNDO and REDO cover up to 60 edits. NEW offers an archive and replacement of edited work also keeps a backup. A normal exit writes a changed draft under the user data directory, normally ~/.local/share/mesa_v2, with a profile or timestamped name. Choose the latest draft in RESTORE. Save explicitly before shutdown.
6. Verify the work system. With the machine idle, homed, disarmed and clear, **LOAD MAIN** sends one reviewed job through the existing loader. In MAIN check bounds, approach, clamps, released parts, material, feed, consumables, kerf, heat and torch clearance. UNVERIFIED or outside travel prevents Run and Frame. Loading never starts execution. Review [Bounds and Torch](job-safety.md) and [Commissioning](commissioning.md).

### Reading the Job XY preview

The cyan cross marks job zero. A cyan square marks an offset lower-left sheet corner. This drawing cannot confirm physical plate placement or live torch position. **Grid** remembers whether to show the lines. Rulers stay visible. The key gives the major and minor spacing in metres or millimetres. The bar spans one major interval. Cursor X/Y and dimensions stay in mm.

Drag to pan, use the wheel over a detail to zoom there, or use + and −. **Fit Sheet** frames the stock. **Fit Job** frames all placed paths including leads. Zoom in to see order numbers on small holes.

Select a row and copy to see its nominal X/Y minima, width and height. For example, #2.3 means part 2, copy 3. **Nest bounds** shows the combined size of all placements. Yellow ruler marks project the displayed bounds. **Nominal edges** gives distances to left, right, bottom and top. Negative means outside the sheet. These distances exclude kerf, leads and margins. Check the validation report separately for those allowances and collisions.

## Shape details

Datum means center unless noted. Lower left uses the minimum of the local unrotated nominal outline. Local X/Y place a feature relative to the part datum. Local angle rotates the feature before placement. Positive angles are counterclockwise. SHEET X/Y and Angle move the selected copy including every feature. ARRAY scale changes dimensions and local spacing before kerf. Mirror reflects local X and Flip reflects local Y.

| Shape | What to enter |
|---|---|
| Rectangle | Finished width and height. Each corner can be sharp, round, chamfered or scooped. R is the edge setback for a chamfer. Leave room for straight edges. |
| Rounded rectangle | Common radius on all four corners |
| Circle / Ring | Diameter and side, or outside and bore diameter. Bore first |
| Flange / Bolt pattern | Pitch Ø measures the circle through hole centers. Hole Ø is the individual diameter. Start is measured from +X. A full sweep excludes the duplicate end. Partial sweeps include both ends. |
| Slot | Overall L includes both semicircles. End Ø is the width. Center distance equals Overall L minus End Ø. |
| Triangle | Datum is the incenter. Base and height give an isosceles triangle. SSS uses a,b,c. SAS uses b,c,A. ASA uses c,A,B. AAS uses a,A,B. Side a is opposite A. |
| Polygon | 3–100 sides. Choose diameter through vertices, across flats (twice the apothem), or side length. |
| Ellipse | Full width and height. Short straight chords approximate the ellipse. |
| Star | Tip and root diameters plus point count |
| Gusset | Base and leg length with included angle. Datum at their intersection. Choose sharp, round or chamfer. |
| Sector | Center datum, radius and positive sweep below 360°. Local angle sets start direction. |
| Line / arc | Datum at start. End and through coordinates are local absolute positions. Polar values give chord length and direction from the previous point. Three points sets the arc via the through point. For radius modes choose CW/CCW and positive R for the minor or negative R for the major arc. CONTINUE extends the same cut. Select a segment to edit or remove it. Program the actual centerline including any leads, with sheet kerf and leads zero. |

## Mixed nesting

1. For two flanges and one bracket, set Sheet W 740, Sheet H 355, margin 5 and gap 3. Use the flange above, ADD PART and select Gusset. Select the flange row. Under SHEET set Quantity 2 and angles 0,90,180,270. The missing copy blocks export until placed. Press NEST. CANCEL discards the in-progress calculation.
2. For a custom part place an Internal feature inside the external shape. COPY or ADD PART gives another row. Select the lower row and GROUP ↑ to join it to the previous row before copying, scaling or nesting. Features retain their positions. Use the feature selector for edits and SPLIT to separate a feature. Internal contours cut first. Avoid nested holes or overlapping profiles. Each group travels as one piece.
3. To move a copy select the part and Copy number, then edit X, Y and Angle on SHEET. Locked preserves that position and angle during re-nesting. Manual edits remain possible. Use ARRAY for regular rows and columns, pitches and array angle. APPLY ARRAY replaces the unlocked instances of that part. Check every placement again.
4. Counts show valid placements / requested and the number left. Red highlights conflicts. A stale overlay means the old sheet cannot be used. Review the part number, dimensions, missing positions, locks, angles, quantity, gap and stock. Correct invalid inputs or deliberately change the quantity, then revalidate. No partial export is available.
5. The margin is measured inward from the sheet edges. Clear gap is additional free space between swept envelopes. Each envelope includes the filled profile, pierce point, leads and half the kerf around the already compensated path. A circular arc is checked with at most 0.02 mm chord error plus a 0.001 mm numeric reserve. Pierce heat and hardware clearance require a separate allowance. No other part can occupy a hole. Net utilization estimates external nominal area less internal cutouts divided by total sheet area. Open lines add no area. Standalone hole patterns subtract their hole area and the reported total is floored at zero.

The search tries larger bounding areas first, permitted angles, edge alignments and sampled positions. It tests actual outlines. No fit means this search did not find a placement. It cannot prove an optimal result. Review a manual placement if necessary. Automatic placement never changes requested quantities or starts cutting.
