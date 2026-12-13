# CAM POSTPROCESSORS

Open the [step-by-step installation guide for CAM applications](../postprocessors/INSTALL.md).

**FreeCAD 1.0.0 • SheetCam 1.0.1 • Fusion 1.0.0 • XY contract 1**. Select any local source link to read the file on the left. This never loads a job for execution. Copy the original post file from the project folder to the CAM computer. Look in the project’s postprocessors folder for the [package guide](../postprocessors/README.md), [contract](../postprocessors/GCODE_CONTRACT.md) and [change log](../postprocessors/CHANGELOG.md).

## FreeCAD CAM installation

Copy [mesa_v2_post.py](../postprocessors/freecad/mesa_v2_post.py) into the FreeCAD user macros folder shown in Macro → Macros. Restart FreeCAD, switch to CAM and select mesa_v2 under Job → Output. Keep G54 only, leave arguments blank, turn off Split Output and choose a new .ngc file. Recompute, select Job and click Post Process.

Use a single-pass Profile. Set tool diameter to kerf, Spindle Direction and coolant to None and Horizontal Feed in mm/min. The virtual plunge and retract mark each PHC cycle. For a 10×5 Linear2D array, use 9 copies in X and 4 in Y plus the active original. Review [FreeCAD setup](../postprocessors/freecad/README.md), the [single profile](../postprocessors/examples/freecad/freecad_profile.ngc), [profile with leads](../postprocessors/examples/freecad/freecad_leads.ngc) and [100-contour example](../postprocessors/examples/freecad/freecad_10x5.ngc).

## SheetCam installation

Copy [mesa_v2.scpost](../postprocessors/sheetcam/mesa_v2.scpost). In Options → Machine choose Jet cutting, then Post processor → Import post. Select mesa_v2, check the description for Mesa V2 1.0.1 and choose metric output. Import a millimeter DXF, create a plasma tool, select the layer and use Plasma cut. Run the post with Ctrl+P. See the [SheetCam setup guide](../postprocessors/sheetcam/README.md).

## Fusion 360 installation

Copy [mesa_v2.cps](../postprocessors/fusion360/mesa_v2.cps). In Manufacture → Manage → Post Library import into Local or Cloud. Set the XY setup to WCS offset 1. Use a plasma tool in 2D Profile, through cutting and In computer compensation. Create an NC Program, select Mesa V2 and millimeters, then Post. The Autodesk runtime still needs validation. See the [Fusion setup guide](../postprocessors/fusion360/README.md).

## CAM setup and kerf compensation

Use one tool, process, material and nominal cutting feed per file. Confirm tool kerf, hole order, lead clearance and directions in CAM. Compensate once in CAM. For a drawing of the desired torch centerline choose no additional offset. Disable snippets, machine return, dwells and controller compensation. CAM applications can display process heights. The PHC independently controls the lifter, ignition and pierce timing, so the posts omit Z, M3/M5 and pierce delays.

## Material Feed Override

Match NOMINAL PROGRAM FEED to the header whenever the remembered value differs. Do this before selecting a [material](materials.md). For a 2000 mm/min job and 1500 preset, 75% scales F2000 to 1500 and F1000 to 750. The FEED slider still works. The material or nominal speed remains the automatic CornerHold reference. The posts never set the percentage or command manual hold.

## G-code contract

This handwritten contour illustrates both timed waits. The L0 sample lets motion finish before immediate release. Each new contour needs its own labels. See the [complete header and ending](../postprocessors/GCODE_CONTRACT.md).

```
(MESA CONTOUR 1)
G0 X100 Y100
M64 P0
M66 P0 L3 Q30
o102 if [#5399 EQ -1]
 M65 P0
 (abort, Ready timeout)
o102 endif
G1 X120 Y100 F2000
M66 P0 L0
M65 P0
M66 P2 L3 Q10
o103 if [#5399 EQ -1]
 (abort, Retract timeout)
o103 endif
```

## Example programs

Open [SheetCam centerline](../postprocessors/examples/sheetcam/sheetcam_7_multi.ngc), [SheetCam compensated with leads](../postprocessors/examples/sheetcam/sheetcam_7_kerf.ngc) or the [SheetCam 2×2 duplicate array](../postprocessors/examples/sheetcam/sheetcam_7_duplicates.ngc) for actual SheetCam 7.1.20 output. Compare the [Fusion callback example](../postprocessors/examples/fusion360/mock_multi.ngc) and [variable feeds](../postprocessors/examples/sheetcam/mock_straight.ngc). Files named mock come from a test harness.

Transfer the completed .ngc file into nc_files under a new name. Verify G54, ZERO XY, preview, limits, framing, references and mode in simulation. Use the same file with Torch Disabled and then Torch Enabled in simulation. The hardware configuration remains locked. Physical framing, isolated dry run and live cutting require [commissioning](commissioning.md). Operator mode and HAL determine the signal path.

## Contour recovery and troubleshooting

External CAM jobs cannot use PREPARE + PREVIEW. See [Contour Recovery](contour-recovery.md). After interruption inspect the work and post the remaining complete contours as a new job. Recheck registration, partial cuts, approach and all start conditions. Never start from an arbitrary line.

If posting fails, discard the output. Check plasma tool, operation, fixture, compensation, nominal feed and path rules. If the preview is unverified, check active G54 and units, then regenerate. If Ready or return times out, stop and follow [PHC diagnostics](phc-interface.md). Never remove a wait or retry automatically.
