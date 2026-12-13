# Audit and regression record

This is the pre-extension audit. See [Bounds and Torch](job-safety.md) for the newer mode latch and [HAL Reference](hal-reference.md) for current connections.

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

**Medium • configuration isolation.** Simulation and production shared profile, tool and MDI history paths. Separate files now accompany the already independent parameter files. New production profiles start empty. Existing simulation material entries were preserved. See [Materials](materials.md) for a suspect voltage entry.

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
