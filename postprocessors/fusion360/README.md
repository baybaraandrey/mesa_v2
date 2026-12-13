# Autodesk Fusion • Mesa V2 1.0.0

**Pending Autodesk engine validation.** The CPS is standalone. Only
mesa_v2.cps is needed on the CAM computer. No SheetCam or LinuxCNC install
is needed. The project has tested the callbacks in JavaScript. Complete
the host checks below before relying on Autodesk output.

## Install on Windows

1. Save mesa_v2.cps in a user folder. Check that Windows did not append .txt.
   Open Manufacture → Manage → Post Library.
2. Under My Posts choose Local for this PC. For a synchronized copy enable
   cloud libraries in Fusion's Manufacture preferences and choose Cloud.
   Use Import, browse to the CPS and select it. Verify the Mesa V2 XY plasma
   description and avoid duplicate local and cloud versions. Leave system
   and Autodesk library files unchanged.
3. In Manufacture create a cutting setup. Use the XY drawing plane with +Z
   upward. Set WCS offset **1** for G54. Match the setup origin to the intended
   ZERO XY point. Use one setup and one plasma tool per output file.
4. Create a Cutting → 2D Profile operation. Choose a plasma cutter, Through
   mode and the correct kerf. Use a programmed cutting feed. For profiles
   use **In computer** compensation and check path side, direction, hole
   order and lead clearance. Use an uncompensated centerline only when the
   input already represents the torch path. Avoid controller compensation,
   Manual NC, dwells, ramps, extra power changes and non-cutting processes.
   Virtual clearance and plunge heights do not set PHC parameters.
5. Create an NC Program from the operations. In Post select Mesa V2 XY
   plasma, choose **Millimeters**, name a new output file and Post. Inch
   designs require Fusion's metric output conversion. Check dimensions.
   Nominal feed zero reads operation:tool_feedCutting. If the section does
   not publish that value, explicitly enter its main feed in mm/min in
   the post property. A supplied value must agree with published feeds.
   Separate tools, stock changes or incompatible operation feeds into new
   programs. Never use a file after an error.

## Required host validation

Import examples/geometry/multi.dxf as mm with drawing origin. Program the
10 mm circle first and the 40 × 20 rectangle second at 2000 mm/min with
no additional offset for centerline comparison. Repeat with two operations,
CAM kerf, arc leads, and a slower feature using the same base feed. Check
full circles, both directions, linking moves and first/last power transitions
in CAM. Inspect the emitted .ngc against GCODE_CONTRACT.md. Expect one
request, Ready check, drain, release and return check per independent path.
Compare dimensions, feed changes and order to the CAM preview. Record Fusion
build, post engine revision, tool, settings, source model and actual output.
Transfer the file to nc_files and repeat the Mesa V2 simulation checklist.
If a normal job is rejected, capture the post log and intermediate .cnc if
available. Keep the file out of production until reviewed and retested.

## Callback behavior

onOpen selects metric output validation. onSection checks the jet process,
tool, plane, fixture and nominal feed, applies the CAM frame and positions
the initial XY. onRapid handles unpowered positioning. onPower is the sole
start/stop source and ignores duplicate states. onLinear and onCircular
preserve feed differences and centerline geometry. onSectionEnd rejects
unfinished and empty sections. onClose writes the complete buffered job.
Dwell, pass-through, cycles, controller compensation, multi-axis motion and
unknown commands fail explicitly.

See Autodesk's [library instructions](https://help.autodesk.com/cloudhelp/ENU/Fusion-CAM/files/MFG-ADD-POST-PROCESSOR-TO-LIBRARY.htm)
and [2D Profile reference](https://help.autodesk.com/view/fusion360/ENU/?contextId=MFG-REF-2D-PROFILE).
