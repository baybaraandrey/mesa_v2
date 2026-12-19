# Mesa V2 operator screen • verification and handoff

## Entry and scope

Use the existing LinuxCNC installation offline, with an unused simulator session. From the configuration directory run the following.

```sh
cd ~/linuxcnc/configs/mesa_v2
linuxcnc simulation.ini
```

The initial LinuxCNC startup log selected simulation.ini. The desktop shortcut for burny_7i97t_test launches a different configuration. Neither that configuration nor mesa_v1 supplies this screen. The prepared physical profile remains locked out. It was never started for this change.

Both INIs use QtVCP with the component name mesav2 and the screen qtvcp/screens/mesav2/mesav2. Simulation loads motion.hal, sim_motion.hal, phc.hal and sim_phc.hal in order from hal/, then postgui.hal and sim_postgui.hal. Machine uses motion.hal, hardware.hal, phc.hal, phc_io_mesa.hal, then postgui.hal. No control file, mode sequence, firmware setting, HAL connection, CAM post or G-code convention changed.

Inspected Debian 13 linuxcnc-uspace 2.9.4, QtVCP with PyQt5/Qt 5.15.15, /usr/bin/axis and the installed qtvcp/lib/qtplasmac/conv_*.py and plasmac generators. The screen uses DejaVu Sans 10 pt. The UI specifies 1366×768 and minimum 1280×720. Normal startup maximizes. There is no forced application scaling in the profile. Tests used 96 dpi at 1×. OS scaling, touch hardware and displays below the declared minimum were not tested.

## Screen changes

- mesav2.ui, mesav2.qss, mesav2_handler.py and mdi_entry.py implement MAIN entry, button actions and key filtering. There is no custom global keyboard dispatcher. The old QtVCP MDILine handled Return, changed mode on mouse interaction and appended history itself. A plain line editor now owns the draft. Only deliberate execution uses the existing guarded ACTION.CALL_MDI including QtVCP mode selection. G10 retains plan synchronization and display reload. Auxiliary HAL console shortcuts are outside this G-code field. Use DIAGNOSTICS for monitoring.
- AXIS supplies the 1000-line precedent. INFO.MDI_HISTORY_PATH resolves to simulation.mdi_history or machine.mdi_history. QSaveFile atomically replaces the chronological UTF-8 lines. An unreadable file is left alone. Controller messages flow through status and the original error channel. Dispatch and completion remain separate.
- cut_forms.py retains SINGLE CUT. workspace.py owns editable parts, settings, copies, undo and cancellable calculations. profiles_xy.py and nesting.py supply numeric geometry to drawings.py and the existing cut_jobs.Job generator. PREVIEW has no controller call. LOAD MAIN uses _load_job → ACTION.OPEN_PROGRAM. The native file-loaded callback applies the profile, and preflight.py obtains machine bounds using the native preview and private parameters. The drawing never supplies Run or Frame permission.
- mesa_reference.py retains the existing reader and adds the Machine I/O page. machine_guide.py builds the in-memory search index, trace tables and diagrams from route records, docs/hal-signals.md and local operator sections. The ? buttons preserve the MDI draft and edited sheet. No new runtime dependencies.

## Measured layout

The MDI row sits immediately below Program Feed inside a fixed 228 px DRO frame. Font height measured 17 px. Four touch rows would need at least 136 px and there is no unallocated vertical strip. HISTORY therefore opens a nonmodal list over the listing only, anchored above the DRO. The list follows resize and leaves the machine column and alarm strip available.

| Window | Native graphics before and after | DRO width before → after | Editor width before → after |
|---|---|---|---|
| 1280×720 | 550×556 | 300 → 285 | 250 → 101 |
| 1366×768 | 593×604 | 311 → 311 | 261 → 127 |
| 1920×1080 | 856×916 | 438 → 438 | 388 → 254 |

At minimum the old DRO extended 12 px past the window. Its corrected right edge is 1277. The editor scrolls horizontally for long lines. Conversational replaces only the two existing workspace pages. Its form scrolls independently of the preview, sketch, list and action rows.

## Installed Conversational comparison

| QtPlasmaC 2.9.4 tool | Mesa V2 implementation |
|---|---|
| Line / arc | End point, polar, three points, signed radius from end or polar chord, CW/CCW and editable continuation. Explicit centerline only. |
| Circle / bolt circle | Inside/outside, pitch and hole diameters, start and sweep, full and partial patterns, small-hole feed. Extra ring and flange tools. |
| Ellipse / slot | Full axes and chord approximation for ellipses. Overall length and end diameter for slots with true arcs. |
| Triangle | SSS, SAS, ASA, AAS and base/height. Enter sides in the indicated order. |
| Rectangle | Four independent sharp, round, chamfer and inward scoop corners. Common rounded rectangle also retained. |
| Polygon / star | Vertex or flat diameter or side length. Star points, outside and root diameters. |
| Gusset / sector | Included angle, base, leg, corner treatment. Radius and sweep with rotated start. |
| Block | Quantities, rotated arrays, scale, rotation, mirror and flip on editable parts and groups. Additional mixed-shape nesting, individual placement locks and collision reporting. |
| Settings / workflow | Metric stock grid, preset, feed, leads, kerf, small holes, offline preview, selection and reorder, group editing, undo/redo, draft restore, explicit file save and load. |

The fixed Mesa preamble, postamble and whole-contour waits are retained. QtPlasmaC overcut uses a separate torch-disable output (installed plasmac/circle.py and bolt_circle.py use M62 P3). Mesa has no such contract. No overcut, plasma runtime pins, free-form process macro editing or automatic start were added. Block operations work on editable drawings. No arbitrary external NC transformation is attempted. See [Make Parts](making-parts.md) for spacing, tolerances and search limits.

## Machine I/O evidence and maintenance

The two proposed output pin numbers agree with both the configuration and the saved firmware record. P0 still passes through the fresh request, protection and live-mode gates. P1 has separate program, GUI and automatic sources. A low P1 alone does not release a qualified hold. The firmware capture identifies a 7I97 board stem, SSR unit 0, I/O 19, 20 and 21 at TB5 pairs 13/14, 15/16, 17/18. It does not establish which image is on the machine today. The InMux address/data lines and multiplexed encoder pairs cannot verify field-wire assignment. The grouped enable line cannot prove independent drive isolation. No cabinet continuity, polarity, protection feedback, independent ignition isolation or current board serial was verified.

Maintain routes in qtvcp/screens/mesav2/machine_guide.py. Edit the relevant Route, conditions and identifiers together. Keep the matching connector references in docs/mesa-wiring.md and the full net directory in docs/hal-signals.md consistent. docs/evidence/7i97t_hmid.txt contains selected pinout lines from the pre-existing 7i97t_hmid.txt project record. Replace that excerpt only with approved firmware evidence. Check the dated connector and device references separately. The offline checker resolves the INI board substitution and checks the HAL includes, named stages, motion request nets, hardware endpoints, SSR firmware and polarity, timers and hold levels. Dynamic configuration and field wiring still require human review. The test injects a stale SSR record.

## Reproduction and limits

From the repository root, the unit tests and mapping check need no controller or display.

```sh
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py' -v
/usr/bin/python3 tools/check_machine_guide.py
git diff --check
git diff --exit-code -- machine.ini simulation.ini hal postprocessors
```

For screen verification use an unused X server. The capture harness requires the existing LinuxCNC slot to be free. It copies the simulation, sets a temporary HOME, seeds example history and inserts the capture hook in that copy only. The command boundary is replaced with a recorder before any MDI key test. The original geometry checks still run for both reference sizes and the minimum.

```sh
QT_SCALE_FACTOR=1 QT_FONT_DPI=96 LIBGL_ALWAYS_SOFTWARE=1 /usr/bin/python3 tests/render_operator.py /tmp/v2-final
```

The original fixed-size runner also passed with `bash /tmp/v2-test-display /usr/bin/python3 tests/run_geometry_regression.py` on the same temporary Xvfb display.

The test session used a temporary Debian Xvfb display with a 2048×1200 screen at 96 dpi. The wrapper command was `bash /tmp/v2-test-display /usr/bin/python3 tests/render_operator.py /tmp/v2-final`. The baseline used a git archive of 6709c65 with the capture helpers in /tmp/v2-before/tests. The workstation's active simulation, machine files and application installation were not used as a test target.

All 36 offline tests passed, including 13 new tests. The mapping audit and all three geometry runs passed. Results and pictures are in screenshots/operator-upgrade. Before and after use main-WIDTH.png. Additional captures are history, dimension, nest, guide0 and guide1. The geometry reports record 72 stable widget rectangles and unchanged tab positions at each size. The simulator checks low logical outputs and no loaded program after offline editing. Offline LinuxCNC preview compares generated path length and extrema with the sheet model. MDI dispatch and program loading use test doubles. Controller execution suites that issue MDI or move the simulated machine were not run. No real command, drive, PHC, board or live cutting test was performed.

## File inventory

The QtVCP directory is qtvcp/screens/mesav2. Screen changes are mesav2.ui, mesav2.qss, mesav2_handler.py, mdi_entry.py, cut_forms.py, cut_jobs.py, profiles_xy.py, nesting.py, workspace.py, drawings.py, mesa_reference.py and machine_guide.py. Tests are tests/test_operator_upgrade.py, tests/render_operator.py, tests/capture_operator.py and the updated tests/simulation_checks.py. Maintenance uses tools/check_machine_guide.py. Supporting files are README.md, docs/index.md, docs/operator-manual.md, docs/making-parts.md, docs/gcode-reference.md, docs/machine-io.md, docs/manuals/README.md, docs/operator-upgrade.md, docs/evidence/7i97t_hmid.txt and screenshots/operator-upgrade.
