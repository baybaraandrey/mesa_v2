# Mesa V2 XY contract 1

Target LinuxCNC 2.9.4 with the Mesa V2 INIs, hal/motion.hal, hal/phc.hal,
hal/postgui.hal, the appropriate I/O adapter and nc_files/phc_on_abort.ngc.
Both INIs specify XY in mm, a 100 mm/s maximum, 120% override ceiling and
the same abort hook. Only simulation has verified dry isolation in software.
The posts have no access to machine I/O. Never use these files on a generic
LinuxCNC setup merely because the interpreter understands them.

## One complete example

This is a handwritten specification. The first line, contour IDs, modes,
label numbering, queue drain and waits follow cut_jobs.Job.program().
The posts additionally clear both requests, identify the generator, repeat
the first feed in every cut and explicitly terminate with both requests low.

```gcode
(MESA V2 XY 1)
(MACHINE: MESA V2)
(POST: SHEETCAM)
(POST VERSION: 1.0.0)
(GCODE CONTRACT: 1)
(NOMINAL FEED: 2000 MM/MIN)
G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54
M65 P0
M65 P1
M48
F2000
(MESA CONTOUR 1)
G0 X100 Y100
M64 P0
M66 P0 L3 Q30
o102 if [#5399 EQ -1]
 M65 P0
 (abort, Ready timeout)
o102 endif
G1 X120 Y100 F2000
G3 X130 Y110 I0 J10 F1000
M66 P0 L0
M65 P0
M66 P2 L3 Q10
o103 if [#5399 EQ -1]
 (abort, Retract timeout)
o103 endif
M65 P0
M65 P1
M2
```

## Execution

- Post a single through-cut plasma tool, material and nominal feed. Use G54
  and confirm that fixture before preview and ZERO XY. Absolute XY, incremental
  I/J, exact path G61, six decimal places maximum, metric feed per minute.
  Keep CAM's compensated centerline, leads, order, arc direction, full circles
  and feed changes. Emit full turns as two same-direction native semicircles
  to preserve preview length after touch off. No controller compensation or coordinate writes.
- Only position with the request off. Preserve intermediate XY traverses.
  Number contours consecutively from 1 before the absolute start rapid.
  Use labels 100 + twice the ID and its successor. Limit IDs to 49949.
  M64 P0 requests the cycle for the whole contour. M66 **input** P0 reads
  job-ready (qualified live or isolated dry). P1 reads raw PHC Error,
  independently supervised in HAL. P2 reads latched, qualified return.
  The M66 P0 L0 sample drains queued motion before immediate M65 P0.
  Only advance after verified return. Always test timed waits immediately.
  The active abort comment stops execution. The abort hook clears P0 and P1.
  Shared HAL independently supervises startup for 30 s and return for 10 s.
- Output P1 is manual CornerHold. Leave it clear throughout. No per-corner
  I/O, analog output, Interlock, ignition, dwell, spindle, Z or mode changes.
  The PHC owns height, transfer, pierce timing and retraction. HAL freezes
  the operator's torch mode at arm. Use the same file for simulation and,
  after commissioning, isolated dry runs and cutting.
- The initial F and header tell the operator the nominal feed. External
  files do not set the remembered NOMINAL PROGRAM FEED. Match it manually
  before material selection. M48 enables native overrides without setting
  a percentage. A 1500 profile over 2000 applies 75% to F2000 and F1000
  (1500 and 750). QtVCP supplies mesav2.reference-velocity in mm/s from
  material speed or the field divided by 60. Manual override and feature F
  changes do not move that reference. HAL asserts automatic hold below
  90% and releases above 95% after 100 ms during qualified cutting.
- preflight.py requires the active fixture, both axes on first approach
  and recognizable timeout blocks. Native preview supplies bounds.
  job_info.py requires a session-generated Job, file hashes and unchanged
  setup for simulation recovery. External CAM files are whole jobs only.
  Markers identify contours for inspection. They never enable restart.
  After a stop, inspect and re-post remaining complete contours deliberately.
