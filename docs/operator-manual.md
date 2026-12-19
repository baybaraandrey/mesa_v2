# Operator Manual

Open **Settings** on the bottom bar to choose **Language** and **Theme**. Changes take effect immediately and are remembered separately for simulation and machine. The Desktop/Touch button stays at the bottom right. See [Settings and input mode](touch-mode.md).

## Recall an MDI command

1. On MAIN type a draft. HISTORY opens above the DRO. The most recent command is at the bottom. Scroll up for older commands. Tap any line or press Enter in the list to copy it. Escape closes without replacing the editor.
2. With focus in the editor, Up recalls older commands and Down returns to newer ones. Down beyond the last entry restores the draft you started with. Inspect the whole line, work system and modal state before doing anything else.
3. **EXECUTE requests execution. In Desktop, Enter in the editor does too.** In [Touch mode](touch-mode.md) Done and Enter in the editor leave the line for review. Use a single authorized G-code line only. The machine must be on, homed and stationary with the interpreter idle. A rejected line remains available. An empty editor after sending means dispatched. Check status and DIAGNOSTICS for completion or errors. History can contain failed commands. Never repeat one until you have checked its effects.
4. The ? button opens this guide. It preserves the draft. For an output trace select [Machine I/O](machine-io.md) and search by command. Looking up a command never sends it.

The last 1000 dispatches are stored oldest first in the active profile’s MDI history file. A persistence warning means the current session can still recall the request. Do not resubmit to save it. The MDI field accepts controller lines. Use DIAGNOSTICS to open monitoring tools.

## Machine and movement

**E-STOP** requests a software emergency stop. **RESET E-STOP** clears that request. Neither replaces the physical safety chain. **POWER** toggles LinuxCNC Machine ON/OFF. Status lights indicate logical state, never proof of de-energization.

**HOME ALL** references X then Y. Homing establishes machine coordinates. Work zero locates the part on the referenced table. Rehoming can invalidate an earlier setup. Inspect persistent offsets before each job.

**JOG** shows mm/min from 100 to 6000. Hold a direction for continuous travel, release to stop. With 10, 1, 0.1 or 0.01 mm selected, each tap requests one step. Do not alternate directions before stopping. Leaving the panel stops held motion. Jog requires an enabled, idle machine and resolved clearance. Arming and process health are independent of ordinary jogging.

## Work position

The large DRO shows **work** X/Y in active display units. The preview overlay and dimension positions use **machine** coordinates. WCS identifies G54 through G59.3. Select the intended fixture using authorized MDI while stationary. Use EXECUTE deliberately. Desktop also submits MDI on Enter. Never use it to bypass the cut sequence.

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
- DIAGNOSTICS shows controller messages and launches HAL Show, HAL Meter and Halscope. [Materials](materials.md) and [Simulation](simulation.md) describe all setup controls. HELP / MACHINE I/O reads local files and never starts a job.

## Preparing and checking a job

The strip under the graphics holds FRAME, SINGLE CUT, RECOVERY and the torch selector. The line below shows the overall machine envelope or the reason verification failed. Follow [Bounds and Torch](job-safety.md) before every job. DISARM cancels an idle arm. Disabling a live torch interrupts the job.

Use [Make Parts](making-parts.md) to prepare a straight cut or a conversational shape. The sheet view is offline. LOAD MAIN opens the native QtVCP preview for machine checks. Use [JOBS](job-monitor.md) for estimates, counters and history. The PHC Recovery lamp concerns clearance. The separate [RECOVERY button](contour-recovery.md) loads the next whole contour after rearming. CYCLE START remains separate.
