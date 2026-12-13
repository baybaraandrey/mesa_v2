# Audit and regression record

## Advanced operations • 13 December 2026

Tests ran in isolated copies of simulation.ini on LinuxCNC 2.9.4, with the actual QtVCP screen on a virtual display. The production configuration was never launched. See [test commands](simulation.md) and [physical release gates](commissioning.md).

### Results across the staged runs

| Suite | Observed result |
|---|---|
| boundaries | All four travel violations rejected. Inch conversion, arc tangencies including full circles, absolute I/J, lead excursions, G52 and unavailable paths checked |
| limits | G59.3, G52 and 90° rotation exercised. ZERO XY at machine Y1820 shifted the square to Y1920–1940. The GUI blocked Run and LinuxCNC rejected a separate overtravel command |
| torch | Two dry sequences produced 0 physical-equivalent starts, 2 dry Ready edges, 2 dry returns and 0 qualified live Ready edges. A subsequent deliberate live start worked. Live disable, heartbeat loss and a held high request stopped or blocked execution |
| dryfaults | Pause, Error, Machine OFF, E-stop, communication fault, lost isolation and heartbeat loss produced zero physical-equivalent starts and zero live Ready edges. See [offset diagnostic](troubleshooting.md) |
| framing | After G55 ZERO XY at X10 Y10 the smoke frame visited the four 110–130 mm corners. It returned to 110,110 with the same file and fixture and zero ignition requests at the physical-equivalent output. Arc job Abort and out-of-bounds refusal checked |
| single | From 50,50 four 30 mm moves reached 80,50 then 50,50 then 50,80 then 50,50 at 1500 mm/min. Two live and two dry sequences. Invalid lengths and overtravel refused |
| shapes | All nine shapes ran in alternating modes. Across 436 moving Ready samples the largest distance to a native preview feed segment was 0.00488 mm. Test flange had three bolt holes. Offline geometry tests and the controls preview checked the eight-hole flange with ten contours |
| stats | Smoke plan estimated 80 mm feed, 141.42 mm approach and 3.31 s. Monotonic elapsed measured 4.52 s vs 4.47 s from the test observer. Dry completed one sequence. Aborted live run completed zero |
| history | One Ready loss, one release per observed start, correct mode even on late retraction, severity filter, separate storage, rotation and reopening checked |
| recovery | Stopped during hole 2 of 3. Preserved completed hole 1, prepared without movement, then explicitly started holes 2 and 3 in order in both modes. Verified modal state, approach, handshake and unchanged source. Rejected unsafe state, changed file, material, nominal F, WCS and test limits |
| controls | Profile selection, native overrides, jogging, three Touch Off controls, translated path and offline references passed. See measured velocities below |
| faults | All 13 interruption cases below stopped without automatic restart. Interlock remained on for ordinary process trips |
| examples | multiple_contours, circles_arcs, corner_hold, basic_motion and single_contour completed with 3, 1, 1, 0 and 1 observed physical-equivalent starts respectively |

The disposable test adapter adds native encoder counters to observe rising edges in the servo thread. The stuck-request injection disconnects only the disposable simulation's request source at the end of the torch test. The watchdog tests stop the GUI refresh timer. No real connection was interrupted. The virtual host reported task-loop latency excursions and an unexpected real-time delay during the 1920 × 1080 control run. The functional checks passed. Resolve timing on the intended target under load before any physical release. These runs cannot establish real-time margins, mechanical accuracy, electrical protection or process quality.

The final offline run passed 19 tests. Geometry reports at 1366 × 768 and 1920 × 1080 each show zero displacement across 72 widgets, stable tabs and registered native displays. Screenshots and geometry JSON are under screenshots/ in the project.

### Implementation map

- qtvcp/screens/mesav2 contains mesav2_handler.py, mesav2.qss, preflight.py, cut_jobs.py, cut_forms.py, job_info.py, event_history.py and mesa_reference.py. The new controls attach to the existing UI.
- hal/phc.hal contains the common gates, selection, timers, watchdog, causes and counters. postgui.hal links the display. sim_phc.hal and phc_io_mesa.hal provide separate isolation conditions. The physical home protection nets moved from hardware.hal to phc_io_mesa.hal so the shared logic module loads once. Pin assignments and drive tuning remain unchanged.
- nc_files/mesa_frame.ngc provides the G53 frame. circles_arcs.ngc and complex_cutting.ngc declare incremental arc centers.
- tests/run_simulation.py, simulation_checks.py, test_configuration.py, test_shapes.py, test_history.py and test_reference.py cover this extension. README.md and AGENTS.md provide the entry points and permanent conventions. The manual remains in docs/.

## Earlier functional audit

The Debian LinuxCNC 2.9.4 simulation uses native XY motion and QtVCP. All motion results below are simulated. The physical configuration remains disabled.

## Feed Override

| Setting | Speed on F2000 G1 |
|---|---|
| 50% | 1000 mm/min |
| 75% | 1500 mm/min |
| 100% | 2000 mm/min |
| 120% | 2400 mm/min |

Measured current_vel × 60 on the first straight after acceleration. The INI maximum is 1.20. Neither 125% nor 150% was commanded for motion. The existing QtVCP SET_FEED_RATE path correctly divides percent by 100. Blocked slider signals prevent feedback commands.

## Audit scope • 13 December 2026

Reviewed both INIs, all HAL adapters, servo order, native components, controller interfaces, programs and abort hook, UI and stylesheet, profile storage, tests and earlier verification. Compared the physical parameters against V1 revision ddf6448. Encoder scales, tuning, home parameters, axis limits, Mesa and PHC channel assignments are unchanged. No PHC code was moved into the GUI.

## Significant findings and verification

**Critical • production permission.** The common motion file looped software enable directly to the E-stop input for both modes. Only the simulator now loops back. Production explicitly holds enable false. Static tests check separation. No production launch or physical safety test took place. The [wiring reference](mesa-wiring.md) separates the OUT2 logical assignment from the unverified contact circuit.

**High • stale retraction.** Low-seen was cleared only by successful retract. Clearance acknowledgement and hard loss could carry it into another cycle. An early high could qualify at shutdown. Low is now sampled in the retract window and cleared by every cycle reset. Stuck-high, early-high and missing feedback tests required recovery. Normal consecutive contours completed.

**High • cutting permission.** A reference could become invalid after arming. The old advisory permission signal did not gate CycleStart. Permission now gates starts and continuing commands. Loss of reference disarms and trips an active cycle. An accepted edge starts immediately, an invalid edge cannot use an old active latch and the request edge inhibits feed immediately. Verified with an invalid active reference and stale Ready. The individual servo sample timing was reviewed in HAL, without an electrical scope measurement.

**High • reset and interrupted programs.** Reset and clearance requests previously remained eligible throughout the GUI pulse. They now require fresh rising edges, idle and the applicable recovery conditions. Pause previously called a native toggle capable of resume. It now only requests pause. HAL disarms on return to idle, including between-job abort, and trips on pause while armed. Abort, fault, permission loss and consecutive contour checks verified stopped and disarmed versus normal in-job progression.

**High • coordinates and preview.** The old single-axis calls did not check completion and the DRO used absolute coordinates. A reload while still in MDI reused old file offsets. One G10 L20 P0 block now runs through QtVCP CALL_MDI. The handler checks command serial, RCS result and work position, exits MDI to synchronize parameters, reloads native graphics and restores the mode. A fixed camera could hide a translated small job, so the view recenters with its zoom and orientation. Unused hard-coded G54 HALUI shortcuts were removed. Tested as described below.

**Medium • overrides and profiles.** Active edits and nominal changes updated the HAL reference without recalculating the multiplier. Deletion and job changes could retain a stale preset. Recompute only on intentional changes, reset on new filenames and active deletion, and require a positive nominal feed. The new FEED reset and OFF indicator expose controller state. Profile writes now replace the file before changing live data. Invalid files are protected against overwrite. Tested add, active edit, zero nominal, clamping, deletion, selection, manual adjustment, reload of a different job and saved JSON in isolated copies.

**Medium • motion controls.** A tap released an incremental move with a premature JOG_STOP. Release now stops only continuous motion. Hide, cancellation and loss of application focus retain stop handling. Native displays already subscribe to file-loaded. Removed redundant reloads and guarded load, home, run and origin changes against inappropriate states. Tests exercised 10 mm taps, held jogging, program execution and native preview refresh.

**Medium • configuration isolation.** Simulation and production shared profile, tool and MDI history paths. Separate files now accompany the already independent parameter files. The earlier simulation profiles, including the suspect voltage entry, were backed up and replaced. The empty production store later received an independent copy of the 67 unverified profiles. See [Materials](materials.md) for the imported library and its limitations.

## Measured motion

- The material 1500/2000 applied 75%. A temporary two-feed test measured 1500 and 750 mm/min for F2000 and F1000. An 80% edit, 120% cap, 100% reset and one-shot application were checked against status. M49 and M50 P0 disabled override. M48 and M50 P1 enabled it again.
- A 1500 mm/min jog retained its velocity with FEED at 50%. G0 stayed at 6000 across the feed settings. At RAPID 60% an axis-aligned G0 measured 3600. An earlier diagonal sample was 3628.5. Do not assume a per-axis limit equals vector speed.
- With no profile the F2000 reference remained 33.333 mm/s. Automatic hold was on at 50% and 75%, off after settling at 100% and 120%. Manual release could not cancel automatic hold. A 1500 profile provided 25 mm/s.
- From machine 500,300, ZERO X yielded work 0,300 and ZERO Y yielded 0,0. ZERO XY in G55 yielded 0,0. Actual machine coordinates, filename and zoom were preserved. Preview extents were X600–620 and Y400–420. The executed square crossed the translated far side and ended at 600,400.
- Manual, MDI and AUTO mode restoration were checked. G59.3 retained G52 X5 Y7. A separate 90° rotation test produced the expected rotated preview. At Y1820, translated maximum Y1940 exceeded 1900. LinuxCNC rejected the move on line 4 and position remained 100,1820. A G55 word in a G54 setup produced a warning.

## Faults and examples

The real simulation ran pause, abort, process Error, Ready loss, stale Ready, missing Ready, missing retract, stale retract, early retract assertion, reference loss, Machine OFF, E-stop and simulated communication loss. The 30 s and 10 s settings were left intact. Tests checked idle, removed CycleStart, disarm, retained fault, Interlock state and clearance recovery. Communication loss was injected at the common logical input. No physical packets were dropped.

Basic motion ended at 100,100. The single contour ended at 100,100, three contours at 750,100, arcs at 500,300 and sharp corners at 100,100. The long F2000 program was stopped after the measurement segment. The complex bracket was loaded for preview. The malformed wait-omission fixture was outside this run.

## Evidence and remaining limits

See [Simulation](simulation.md) for repeatable checks. The offline tests check all 169 net names and their endpoints against HAL. They check all document and example targets, read the project notes and verify the four local PDF signatures and viewer requests. External PDF applications and Internet destinations are outside the automated test.

The virtual host logged occasional task latency excursions and realtime delay warnings. On two simulated re-enables LinuxCNC also logged a motion-enable note about a soft limit and external offsets. No external offsets are configured in V2. Investigate on commissioning equipment before release. Simulation is functional evidence only. HALUI updates are asynchronous. Validate actual stop times, watchdogs and independent energy removal under [Commissioning](commissioning.md).

## Regression coverage

- Original baseline passed 9 configuration tests. The expanded suite passed 13 tests. Both 1366×768 and 1920×1080 reported 61 fixed operator rectangles, stable tabs and registered native displays.
- The 16 REFERENCE sections were opened through QtVCP. The test searched Quick Start and changed the read-only source without changing the loaded controller program. All seven original or project references resolved on this workstation.
- A running HAL snapshot contained 151 simulation signals. Their types, endpoints and producer assignments matched the directory. The simulated communication fault is deliberately writerless and defaults low for injection. The other 18 signals are hardware-only. The 1 ms thread listed 126 functions, beginning with motion-command-handler and ending with motion-controller.
- Holding the arm pin through Error removal did not clear the latch. An ordinary jog during the cleared but still latched process fault moved from X100 to approximately X113 and stopped on release. Switching tabs during a held jog also stopped motion.

## Changed files

- Configuration and control changes are in simulation.ini, machine.ini, machine_tool.tbl, materials/machine_profiles.json and the motion, sim_motion, hardware and phc files under hal. The original simulation profile data remains operator-owned.
- The screen folder contains mesav2.ui, mesav2.qss, mesav2_handler.py and the separate read-only mesa_reference.py. Screenshots and geometry reports are under screenshots.
- See tests/test_configuration.py, tests/test_reference.py, tests/run_geometry_regression.py, tests/run_simulation.py and tests/simulation_checks.py. The isolated suites never copy machine.ini.
- README, AGENTS.md, the history-file ignore rule and the local docs tree now accompany the implementation. The preceding verification record is historical. No changes were made to the example programs, installed LinuxCNC or Mesa V1.
