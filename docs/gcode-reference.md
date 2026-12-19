# G-code and postprocessor contract

Target LinuxCNC 2.9 XY. Use the [G-code manual](https://linuxcnc.org/docs/2.9/html/gcode/g-code.html) and [M-code manual](https://linuxcnc.org/docs/2.9/html/gcode/m-code.html) or the local PDF.

## Motion and setup

| Word | Effect in this configuration |
|---|---|
| G0 | Rapid positioning, RAPID multiplier |
| G1 | Linear motion at feed |
| G2 / G3 | CW / CCW arc in XY |
| G17 | Select XY plane |
| G20 / G21 | Inch / mm program units |
| G90 / G91 | Absolute / incremental endpoints |
| G90.1 / G91.1 | Absolute / incremental arc centers |
| G94 and F | Program units per minute |
| G54–G59.3 | Select one of nine work systems |
| G10 L20 P0 | Set current work position in active fixture |
| G61 / G64 | Exact path / blended path, specify tolerance as needed |
| M48 / M49 | Enable / disable feed and spindle overrides |
| M50 P1 / P0 | Enable / disable feed override alone |
| M2 / M30 | End program and reset modal state including G54 |

## Process interface

M64 sets and M65 clears an immediate digital output. P0 requests CycleStart, P1 requests manual CornerHold. P1 off leaves GUI and automatic hold requests effective. [Machine I/O](machine-io.md) traces the logic. Motion may blend differently around immediate I/O. M66 reads a separate digital input namespace.

- M66 P0 reads job-ready, selected from qualified physical Ready or the isolated dry response. See [Bounds and Torch](job-safety.md).
- M66 P1 reads raw Error.
- M66 P2 reads latched, qualified Retract Complete.
- L0 samples immediately after synchronization. L1 waits rising, L2 falling, L3 high, L4 low. For a wait specify a positive Q timeout in seconds. Use L3 here because the qualified signal can already be high.
- The result is in #5399. Timeout sets −1. Test it before another M66. Timeout alone does not abort. The O-word branch must execute the special **(abort, message)** comment. Independent HAL watchdogs can trip first.

## FreeCAD, SheetCam and Fusion 360 output

Use one standalone metric XY file with unique O numbers and a declared main cutting F. Output G21 G17 G40 G49 G80 G90 G91.1 G94 and enable override. Use incremental I/J with G91.1. Leave the active fixture intact unless an explicit verified setup requires another. No Z, spindle torch control, tool changes, automatic retries, origin resets, PHC timing substitutes or plasma power commands. Generate compensated XY geometry in CAM.

Repeat this order per contour. Use distinct labels each time.

```
(MESA CONTOUR 1)
G0 X100 Y100
M64 P0
M66 P0 L3 Q30
o100 if [#5399 EQ -1]
  M65 P0
  (abort, missing Motion Ready)
o100 endif
G1 X120 Y100 F2000
M66 P0 L0
M65 P0
M66 P2 L3 Q10
o101 if [#5399 EQ -1]
  (abort, missing retract)
o101 endif
```

The L0 read drains the motion queue before the immediate off. Never rapid before P2 confirmation. Clear any manual P1 used by the program. End only after the last retract. The configured abort hook removes both requests. The PHC handles pierce delay. Preserve subordinate F values for features. A material scales every eligible feed by the same factor. Supply the nominal cutting F to the operator in mm/min. See [CAM Postprocessors](cam-postprocessors.md) for installation and supported jobs.

## CAM contour markers

Use a file header (MESA V2 XY 1) and consecutive (MESA CONTOUR 1), (MESA CONTOUR 2) comments immediately before each complete approach. Include explicit G21 G17 G40 G49 G80 G90 G91.1 G94 G61, the verified fixture, M48 and the nominal cutting F. Use an absolute G0 with both X and Y. Place every lead inside the Ready and release window. Use the complete sequence above, including failure handling, and terminate with M2. Confirm the active fixture before loading. Avoid modal dependencies, hidden moves, multiple work systems, incremental endpoint moves and subroutines.

The two Mesa V2 posts emit these boundaries. They confer no authorization. Only the current session's immutable generated contour list, matching file digest and verified process setup can support [contour recovery](contour-recovery.md). A future importer would have to validate the entire motion contract and bind it to the fixture, material and nominal feed. Until then use external programs only as complete jobs.
