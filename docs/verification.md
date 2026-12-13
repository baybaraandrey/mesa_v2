# Historical pre-audit verification

These earlier observations predate the current Touch Off, override, PHC and
Reference changes. In particular the old armed-at-end behavior, widget counts
and screenshot descriptions are historical. See [current results](audit.md).

Environment inspected on 2026-12-13: Debian 13, LinuxCNC 2.9.4 uspace,
`6.12.94+deb13-rt-amd64` PREEMPT_RT, PyQt5 and QtVCP present. Installed HAL
manuals and pins were checked before choosing components. The physical
configuration was not launched because no machine is connected.

## Runtime tests performed in actual LinuxCNC

Tests used `linuxcnc -r simulation.ini` with the real QtVCP screen under a
temporary Xvfb display. Values below came from live LinuxCNC HAL pins and axis
command positions, not mocked GUI state.

| Test | Observed result |
|---|---|
| Startup | Clean startup; common motion/PHC and simulation adapters loaded; no Mesa or custom modules. |
| E-stop reset / Machine ON / Home All | Both joints reported homed; Interlock followed Machine ON. |
| Jog while PHC unarmed | X+ at 1500 mm/min for 0.4 s moved about 10.1 mm and stopped on release. |
| Normal single contour | Fresh Ready established; XY advanced around the 400 mm square; final X/Y = 100/100; fresh retract reset the cycle; no fault. |
| Short smoke contour | Final X/Y = 100/100; idle, armed, no fault or inhibit. |
| Multiple contours | Three consecutive contours completed without reset: fresh retract held after each contour, cleared at the next request, final X/Y=750/100, idle, no fault. |
| PHC Error during cut | Interpreter became idle, CycleStart off, fault latched, Interlock stayed on; stopped at X=120, Y≈105.67. |
| Fault clear without Arm | Fault remained latched, armed false, CycleStart false; no restart. |
| Reset/Arm | Cleared the corrected fault without producing CycleStart. |
| Pause during active cycle | Converted to actual abort; idle, disarmed, fault latched, Interlock retained. |
| Explicit Abort | Idle, CycleStart off, disarmed, fault latched, Interlock retained. |
| Motion Ready loss | Actual program abort; Ready and CycleStart off, fault latched, Interlock retained. |
| Startup timeout | Watchdog temporarily set to 1.5 s; Missing Ready aborted at X/Y=100/100 before cut motion. |
| Stale Motion Ready | Stuck-high Ready at request was rejected; no CycleStart and no XY motion. |
| Retraction timeout | Watchdog temporarily set to 1.5 s; Missing Retract latched fault and recovery; feed and jog inhibited. |
| Stale Retract Complete | Stuck-high input never produced the required fresh low; `phc-retract-low-seen=FALSE`, valid retract false, timeout true. |
| Clearance acknowledgement | With PHC fault still latched, recovery cleared and X jog moved 8.55 mm; automatic execution remained inhibited. |
| E-stop during cut | Machine/Interlock off, program idle, CycleStart/armed off, fault and recovery latched. Reset/on did not restart or re-arm. |
| E-stop during retraction | Triggered exactly while retraction-pending was true; Interlock/raw Retract went low, interpreter stopped, fault and unresolved-clearance recovery latched. |
| Material override | 2500/2000 requested 125%, applied native limit 120%; reference = 41.6667 mm/s. Manual override changed to 110% without changing reference; None restored 100% and 33.3333 mm/s. |
| Manual CornerHold | During valid steady cutting, manual request produced combined CornerHold; release cleared it when automatic hold was clear. |
| Automatic CornerHold | At steady 85% velocity (28.3333 mm/s), hold asserted; at 92% (30.6667 mm/s), hysteresis retained it; at 100%, it released after the configured delayed qualification (about 110 ms total command-to-release in the measured run). |

Timeout parameters were restored to 30 s startup and 10 s retraction after the
accelerated failure tests.

## Deliberately incorrect program

`nc_files/fault_omitted_wait.ngc` omits both feedback waits. In the live run,
feed was inhibited at X/Y=100/1000 until fresh Motion Ready, the cut then
reached X/Y=1000/1000, and the following rapid stayed inhibited for the one
second retraction. It resumed only after fresh Retract Complete and ended at
X/Y=1200/1000 with no fault. Watchdogs and interpreter abort remain independent
of G-code correctness.

## QtPlasmaC-style GUI verification

The screenshots show `complex_cutting.ngc` during the outer contour at
[1366×768](../screenshots/mesav2_1366x768.png) and
[1920×1080](../screenshots/mesav2_1920x1080.png). Both came from the
LinuxCNC simulation on Xvfb, using the native XY view and seven zoom-in
steps from Fit. They were compared with the
[QtPlasmaC 16:9 reference](https://linuxcnc.org/docs/2.9/html/plasma/images/qtplasmac_16x9.png).
The 1366-wide screen allocated 644, 156, 243 and 311 pixels to the preview,
machine, PHC/jog and listing/DRO columns respectively.

The repository geometry test passed at both sizes with no displacement
among 59 widgets, stable tab rectangles and all six native displays
registered. The configuration suite passed all nine tests. The registration
check covers a QtVCP integration issue where inherited handler methods could
shadow main-window event delivery and widget discovery.

Additional checks used temporary Qt input automation in an isolated copy
of `simulation.ini` and the screen, HAL, materials and programs.

| Check | Observation |
|---|---|
| Complex cut | 1,151 samples of 115 named visible widget rectangles. Zero changes within each fixed-size interval. Each deliberate resize established a new baseline. Final XY and DRO were 250.000 / 250.000, CycleStart off, PHC fault clear. |
| Program display | Load, Reload, XY, Fit, zoom and Clear Trace exercised. The editor highlighted motion lines. A long filename elided with its full tooltip and a long line stayed inside the listing. MDI entry left the program visible. |
| Motion controls | Reset E-stop, Power, Home All and X/Y zero exercised. With PHC disarmed, continuous X+ and Y+ moved about 11.075 mm each and stopped on release. Incremental X− and Y− moved 1 mm each. |
| Rates and materials | Jog tested at 100, 6000 and 1500 mm/min, rapid at 60% and 100%, feed at 80% and 100%. Material selection applied 120%, manual adjustment to 110% worked and None restored 100%. Add, Edit and Delete exercised on a temporary profile. |
| PHC and recovery | Verified simulation toggles and delays, Reset/Arm and manual CornerHold. Pause, Stop and E-stop each ended the job idle and disarmed. Reset and Power did not restart it. Clearance acknowledgement cleared recovery in the virtual machine. |
| Diagnostics | HAL Show, HAL Scope and HAL Meter launched. Only the launch actions were checked. |

LinuxCNC logged a realtime-delay warning during the complex simulation.
The run verifies screen behavior only. Realtime latency remains unverified
for commissioning.

## Remaining limits

- Physical electrical polarity, encoder/analog direction, servo tuning, limits,
  homing, watchdog shutdown, and plasma/PHC behavior cannot be validated
  without the disconnected machine.
- The virtual PHC validates the interface contract only; it intentionally does
  not model Hypertherm internal lifter or plasma physics.
- Example material process values are placeholders and must be replaced with
  verified Kjellberg data before production cutting.
