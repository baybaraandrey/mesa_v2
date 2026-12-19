# FreeCAD CAM for Mesa V2 · post 1.0.0

Tested with FreeCAD 1.0.0 on Linux. The standalone post uses the CAM
workbench's Python script interface. The same file can be copied to a
Windows CAM computer. No SheetCam, Fusion or external Python packages
are needed.

## Install

1. In FreeCAD open **Macro → Macros**. Note the user macros location.
   Copy [mesa_v2_post.py](mesa_v2_post.py) into that folder. Keep the
   exact filename. On Windows, show file extensions to check for an
   accidental extra .txt extension. Do not run the file as a macro.
2. Restart FreeCAD and switch to **CAM**. If the post is missing, check
   the active macro path and the enabled posts under CAM preferences.
3. In the Job's **Output** settings select **mesa_v2**, leave processor
   arguments blank and set a new output path ending in .ngc. Choose
   **G54** only, order by **Fixture**, and leave **Split Output** off.
4. Recompute the document. Select the Job and click **Post Process**.
   Verify the program header shows `(POST: FREECAD)` and
   `(POST VERSION: 1.0.0)`. If export fails, check **View → Panels →
   Report view** and discard stale or partial files.

## Try the editable 50-part example

Open [mesa_v2_10x5.FCStd](../examples/freecad/mesa_v2_10x5.FCStd) after
installing the post. Choose a fresh output filename and post the Job.
Compare with [freecad_10x5.ngc](../examples/freecad/freecad_10x5.ngc).

The example uses a 40 × 20 mm plate with a Ø10 mm bore on 475 × 145 mm
stock. The model has an editable Box and Cylinder under Plate. A Profile
cuts the hole before the outside. A CAM **Linear2D** array adds 49 copies.
In FreeCAD 1.0 the original Profile supplies the first part. Keep it active.

| Setting | Example |
|---|---|
| Copies X and Y | 9 and 4 |
| Offset X, Y, Z | 46, 26, 0 mm between corresponding points |
| Swap Direction | On |
| Test kerf and feed | 1.5 mm and 2000 mm/min |
| Start Depth, Final Depth, Step Down | 0, −3, 5 mm |
| Expected counts | 50 parts, 100 contour markers and 100 requests |
| Preview at zero offset | X 9.25 to 464.75 mm, Y 9.25 to 134.75 mm |

These dimensions and feeds are simulation examples. The drawing is a
representative layout. Verify your own dimensions, spacing, lead clearances,
scrap side and sheet origin before using a different drawing. To test one
part, disable only Array and compare with [freecad_profile.ngc](../examples/freecad/freecad_profile.ngc).

## Create a job from your own part

1. Create a planar part in XY. For a closed sketch or imported wire, make
   a face and extrude it to represent the plate. Create a CAM Job for
   the part. Set the origin for the intended G54 reference and check stock
   coverage for the entire array.
2. Use one tool controller. In FreeCAD 1.0 an end mill tool bit can
   represent the kerf geometrically. Set **Diameter** to your measured
   kerf and **Spindle Direction** to **None**, speed 0. Enter **Horizontal
   Feed** with explicit units, for example `2000 mm/min`. Use a positive
   vertical feed for the virtual plunge. The post reads internal mm/s
   and emits mm/min. Choose a nominal feed in 0.1 mm/min steps up to 6000.
3. Select the top face and add **Profile**. Enable processing circles,
   holes and perimeter as needed. Check direction and order. For finished
   geometry use **Use Comp** and the correct side with zero extra offset.
   For an already compensated centerline turn Use Comp off. Apply kerf once.
4. Set coolant to **None**. Set one common final depth and a Step Down
   covering the entire Start Depth to Final Depth span. Check the path
   contains one pass. Each contour needs a vertical feed plunge, a flat
   XY path and an upward clearance rapid. The post converts these boundaries
   to the Mesa V2 PHC cycle and omits all Z moves and spindle codes.
5. Optional **LeadInOut** dressup requires **Keep Tool Down** and **Rapid
   Plunge** off. Inspect both sides of every lead. See the
   [example with leads](../examples/freecad/freecad_leads.ngc). For
   repeated parts select the finished operation and create a CAM Array
   with Linear1D or Linear2D, zero Z offset and adequate spacing.
6. Check the preview, path order and contour count. Match Mesa V2's
   **NOMINAL PROGRAM FEED** to the header before applying a material.
   Use simulation.ini for verification. Try Torch Disabled first and
   verify zero live starts. Check the PHC waits and returns in simulation.
   The post never selects a material, changes override or authorizes a restart.

## Scope

The post uses CAM's computed paths, including linear and circular moves,
intermediate rapids and local feed changes. It splits full circles into
two arcs. It rejects unsupported operations, ramps, multiple cutting
levels, rotary motion, nonidentity operation placements, unbalanced
plunges and retracts, manual G-code, spindle commands and fixture changes.
Use a single material, setup and tool. Check nesting for overlap in CAM.
After interruption, check the work and resolve the cause. In Mesa V2
simulation, restore the original mode, rearm and press [RECOVERY](../../docs/contour-recovery.md).
This skips the interrupted contour. Check the preview before CYCLE START.
For unsupported files, post the remaining whole contours as a new job.

Only the Mesa V2 configuration implements these waits. The example
and tests do not verify physical hardware or cut quality.
