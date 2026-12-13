# Operator Manual

## Machine and movement

**E-STOP** requests a software emergency stop. **RESET E-STOP** clears that request. Neither replaces the physical safety chain. **POWER** toggles LinuxCNC Machine ON/OFF. Status lights indicate logical state, never proof of de-energization.

**HOME ALL** references X then Y. Homing establishes machine coordinates. Work zero locates the part on the referenced table. Rehoming can invalidate an earlier setup. Inspect persistent offsets before each job.

**JOG** shows mm/min from 100 to 6000. Hold a direction for continuous travel, release to stop. With 10, 1, 0.1 or 0.01 mm selected, each tap requests one step. Do not alternate directions before stopping. Leaving the panel stops held motion. Jog requires an enabled, idle machine and resolved clearance. Arming and process health are independent of ordinary jogging.

## Work position

The large DRO shows **work** X/Y in active display units. The preview overlay and dimension positions use **machine** coordinates. WCS identifies G54 through G59.3. Select the intended fixture using authorized MDI while stationary. MDI executes actual commands on Enter. Never use it to bypass the cut sequence.

- **ZERO X** sets only current work X to zero. **ZERO Y** does the same for Y.
- **ZERO XY** sends a single G10 L20 P0 block. The table stays still. No PHC permission is granted.
- Enable, home and stop first. An active or paused program, PHC fault, recovery, limit or XY tool offset prevents Touch Off. Abnormal results go to DIAGNOSTICS.
- G52/G92 and rotation remain in force. Resolve any unexpected transformation before running. Check a program's own WCS selection, macros and subroutines. The warning detects literal fixture words in the main listing only. M2 may return the control to G54.
- Check extents again after changing fixtures. FIT centers the drawing. RELOAD reads the file again after an external edit or an independent MDI offset change.

## Program and speed

**LOAD** opens an XY job. The listing follows execution. **XY** restores top view, **+ / −** zoom, **FIT** frames the program and **C** clears the live trace. The preview cannot prove clearance or model clamps. Observe the original file and controller messages.

**CYCLE START** runs from the beginning after arming. **CYCLE PAUSE** interrupts a cut and HAL requests abort. There is no resume control. **CYCLE STOP** requests Abort. Neither guarantees instant standstill. Wait for clearance and review damage and restart location before any new job.

**PROGRAM FEED** is modal F. **VEL** is trajectory speed in mm/min. **FEED** scales programmed motion. Tap **FEED ↺** for 100%. OFF means the interpreter disabled the multiplier. **RAPID** scales G0 separately. Neither sets jog speed. A zero override can stop travel while the process remains active. Use the proper stop control.

## PHC and diagnostics

- **RESET / ARM** is a deliberate idle request after the cause is cleared. Check Cut permitted, CycleStart, CornerHold and Interlock separately.
- **MANUAL CORNER HOLD** adds a freeze request during valid cutting. Check the toggle before the next job. Auto hold can remain active after the toggle is cleared.
- **TORCH CLEAR ACKNOWLEDGE** is for verified physical clearance only. It cannot retract the torch. Recovery blocks movement until resolved. A latched fault still requires reset.
- Feedback shows raw Motion Ready, Error and Retract Complete. Retracting shows pending confirmation. Nominal and Actual show the anti-dive reference and trajectory speed. Ratio compares them.
- DIAGNOSTICS shows controller messages and launches HAL Show, HAL Meter and Halscope. [Materials](materials.md) and [Simulation](simulation.md) describe all setup controls. REFERENCE reads local files and never starts a job.

## Preparing and checking a job

The strip under the graphics holds FRAME, SINGLE CUT, RECOVERY and the torch selector. The line below shows the overall machine envelope or the reason verification failed. Follow [Bounds and Torch](job-safety.md) before every job. DISARM cancels an idle arm. Disabling a live torch interrupts the job.

Use [Make Parts](making-parts.md) to prepare a straight cut or a conversational shape. The left preview remains native QtVCP graphics. Use [JOBS](job-monitor.md) for estimates, counters and history. The PHC Recovery lamp concerns clearance. The separate [RECOVERY button](contour-recovery.md) opens the whole-contour workflow.
