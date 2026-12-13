# SheetCam TNG • Mesa V2 1.0.0

Use only **mesa_v2.scpost** on the SheetCam computer. No Lua installation,
controller files, Fusion or network connection is required for posting.
This is a project-specific post for XY contract 1.

## Install and post a test on Windows or Linux

1. Copy the file to a user folder. Open Options → Machine. Enable Jet cutting.
   Under Post processor choose Import post, browse to the .scpost and confirm.
   Select mesa_v2 (some versions display Edited), confirm the About text says
   Mesa V2 1.0.0 and set output units to Metric. Choose ngc as the extension.
   The post also requests this extension. Keep the program start and end
   positioning options off. Select no code snippets or auxiliary outputs.
2. File → Import drawing. Select DXF files and open examples/geometry/multi.dxf.
   Select Metric and Drawing origin to retain the supplied coordinates.
   For an inch drawing set the correct drawing scale on import, then verify
   dimensions in mm. Keep post output metric.
3. Tools → New jet cutting tool. Choose Plasma. Give the tool a unique
   material, thickness and process name, enter the actual kerf and set the
   nominal feed in mm/min. The validation tool used 1.5 mm and 2000 mm/min
   as test data. Heights and pierce times are virtual. Leave end pause,
   preheat, pierce delays and added dwells at zero. The PHC owns timing.
4. Operation → Plasma cut. Select CUT, tool and feed. Use No Offset for
   centerline verification. Confirm a 40 × 20 mm rectangle from (10,10)
   with a 10 mm hole centered at (30,20). For finished dimensions choose
   Outside Offset on nested profiles or the appropriate inside/outside
   offset per layer. Check the internal hole first, then the outside cut.
   Set leads on scrap, check their clearance and confirm order in CAM.
   The second test used Outside Offset and arc leads of 1.5 mm in, 1 mm out.
5. File → Run post processor (Ctrl+P). Save under a new .ngc name.
   Discard any file from a failed post. Compare with the two actual
   sheetcam_7 files under examples/sheetcam. Transfer a completed file to
   Mesa V2's nc_files directory and use the simulation checklist in the
   package guide.

## Callback behavior

OnInit starts the header. OnNewPart and OnNewOperation check boundaries.
The first JetOperation supplies feedRate before path rules. OnToolChange
checks PlasmaTool and the tool number. OnRapid preserves XY traverses and
ignores virtual lifts, including the initial undefined XY sentinel. OnPenDown
labels the final approach and requests Ready. OnMove and OnArc use the
current feedRate and absolute endpoint with signed center offsets. Positive
arcAngle is clockwise. OnPenUp drains motion, releases and waits for return.
OnFinish writes the validated buffer via TextDirect. OnComment emits nothing.

Use only trusted jobs without code snippets, post variables, rotary tools,
controller compensation, parking moves, manual hold rules or process changes.
CodeOperation, drilling, tapping, spindle callbacks and inserted numbered
lines are rejected. SheetCam exposes no general controller-compensation
callback here. A post cannot police external plug-ins or scripts that write
directly to a file. Use ordinary SheetCam path offsets only.
If posting fails, remove unsupported operations or split tools and feeds.
Never transfer partial output. Use Options → Machine → Post processor →
Post documentation for the installed callback reference.
