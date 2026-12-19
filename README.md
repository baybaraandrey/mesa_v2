# Mesa V2 plasma configuration

Mesa V2 is a clean two-axis LinuxCNC 2.9.4 configuration for the Burny-based
plasma table, Mesa 7i97T servo interface, and standalone Hypertherm Sensor PHC.
LinuxCNC controls XY motion and coordinates the PHC; it does not implement a Z
axis, torch lifter, ignition, pierce cycle, voltage regulation, or retraction.

The physical configuration is **prepared but not commissioned**. Development
and verification were performed with `simulation.ini`; `machine.ini` was not
started.

**Production enable is held false.** The physical E-stop return and the
Interlock contact circuit have no verified as-built connections. See the
[commissioning gates](docs/commissioning.md).

Use **HELP / MACHINE I/O** for [command and terminal lookup](docs/machine-io.md) and the [offline operator and technical
manual](docs/index.md), including the [signal directory](docs/hal-signals.md)
and [current audit](docs/audit.md).

Use the [standalone CAM posts](postprocessors/README.md) for FreeCAD, SheetCam and Fusion.
Check the [operator setup](docs/cam-postprocessors.md) before simulation.

The [commissioning set](docs/commissioning-parts.md) includes 100 individual
cutting programs and a no-cut position check in `nc_files/commissioning`.
Choose a drawing from the [illustrated catalogue](docs/commissioning-parts.pdf).

## Start the simulation

```bash
cd ~/linuxcnc/configs/mesa_v2
linuxcnc simulation.ini
```

No custom component compilation or installation is required. The runtime uses
the Debian 13 LinuxCNC 2.9.4 packages, their standard realtime components,
QtVCP, PyQt5, and the native QtVCP OpenGL G-code graphics widget.

Do not start `machine.ini` until every item in the commissioning section has
been completed on the physical machine.

After homing, use ZERO X, ZERO Y or ZERO XY to set the active work origin.
The large DRO shows work position. The preview uses machine coordinates.
NOMINAL PROGRAM FEED defaults to 3000 mm/min and remembers the last positive
entry across external files and restarts. Check it against the job in MATERIALS before arming.
Use SELECT NONE for programmed feed. See [Quick Start](docs/quick-start.md).

Torch permission starts OFF. Review [bounds, FRAME and dry run](docs/job-safety.md)
before arming. Physical dry run, framing and recovery remain unavailable.
Use [MDI history](docs/operator-manual.md) to recall a command for inspection.
See [Single Cut, Conversational and nesting](docs/making-parts.md),
[JOBS and event history](docs/job-monitor.md) and
[contour recovery](docs/contour-recovery.md).

## Architecture

- `hal/motion.hal` defines the common XY motion and G-code signal contract.
- `hal/phc.hal` is the only PHC coordinator. Production and simulation both
  load this exact file.
- `hal/hardware.hal` and `hal/phc_io_mesa.hal` are the physical Mesa/servo and
  PHC I/O adapters.
- `hal/sim_motion.hal`, `hal/sim_phc.hal`, and `hal/sim_postgui.hal` replace
  physical feedback with a small virtual PHC made from stock HAL components.
- `qtvcp/screens/mesav2` is a new QtVCP screen. Its Python handles operator
  presentation, native LinuxCNC actions, JSON materials, and non-realtime GUI
  pins only. All cutting protection remains in realtime HAL.

The common PHC logic uses only installed LinuxCNC components: `and2`, `or2`,
`not`, `comp`, `scale`, `timedelay`, `flipflop`, `edge`, `logic`, `oneshot` and `updown`. The physical
home/positive-limit guard retained from V1 uses LinuxCNC's standard `logic`
component. There are no `.comp`, C, or compiled project modules.

## PHC contract

| Function | G-code / HAL | Physical Mesa 7i97T | TB5 |
|---|---|---|---|
| CycleStart request/output | `M64/M65 P0` / `phc-cycle-start` | `ssr.00.out-00` | 13−, 14+ |
| Manual + automatic CornerHold | `M64/M65 P1` / `phc-corner-hold` | `ssr.00.out-01` | 15−, 16+ |
| Operating Interlock | `phc-interlock` | `ssr.00.out-02` | 17−, 18+ |
| Motion Ready | `M66 P0` | `inmux.00.input-08` | 1 |
| Error | `M66 P1` | `inmux.00.input-09` | 2 |
| Retract Complete | `M66 P2` | `inmux.00.input-10` | 4 |

The adapter assumes logical active high. OUT2 identifies the permission
channel only. The PHC requires a contact closure. See the [connection
reference](docs/mesa-wiring.md) before any commissioning work.

Interlock is machine operating permission: Machine ON and healthy Mesa
communication turn it on; Machine OFF, E-stop, or communication loss turn it
off. Arming, PHC feedback, cutting activity, Pause, Abort, and ordinary process
faults do not open Interlock.

Reset/Arm acknowledges a cleared cutting fault and permits a *fresh* CycleStart
edge. It never pulses CycleStart. Freshness latches reject Motion Ready that was
already high at a new request and Retract Complete without a low sample
at or after request removal followed by a fresh high. Return to program
idle disarms. Consecutive contours in the same job remain armed. A qualified Retract Complete is held for task-level `M66`
until the next fresh cycle, rather than exposed as a one-servo-cycle pulse. A
process fault removes CycleStart, aborts the interpreter,
latches the fault, and prevents automatic restart while retaining Interlock if
machine operating permission remains valid.

During startup and retraction, native `motion.feed-inhibit` prevents queued
program motion. `halui.abort` independently stops the job on faults, so releasing
an inhibit cannot resume the old cut. Jog inhibition is separate: idle jogging
does not require PHC arming or PHC health, but an active cycle or unresolved
torch-clearance condition blocks it.

## G-code sequence

Use `M64 P0`, wait for fresh Motion Ready, execute the contour, synchronize the
motion queue, remove CycleStart, and wait for fresh Retract Complete:

```ngc
M64 P0
M66 P0 L3 Q30
o100 if [#5399 EQ -1]
    M65 P0
    (abort, PHC startup timeout)
o100 endif

G1 X500 Y100 F2000
...
M66 P0 L0 (interpreter/motion queue barrier)
M65 P0
M66 P2 L3 Q10
o101 if [#5399 EQ -1]
    (abort, PHC retraction timeout)
o101 endif
```

LinuxCNC 2.9.4 recognizes `(abort, message)` as an interpreter abort. `M66` is
documented as a queue-buster; the `L0` read ensures all contour motion has
completed before the immediate `M65` output. `ON_ABORT_COMMAND` calls
`nc_files/phc_on_abort.ngc`, which removes both G-code requests without opening
Interlock.

## CornerHold and materials

Automatic CornerHold asserts below 90% of the nominal reference and releases
only after velocity exceeds 95% continuously for 100 ms. The reference is the
active material cutting velocity or the explicit Nominal Program Feed value; it
is never derived from decelerating velocity or reduced by manual Feed Override.
Manual CornerHold is ORed with automatic hold and is qualified by the same valid
cut state.

Simulation profiles use `materials/profiles.json`. Production has an independent
copy in `materials/machine_profiles.json`. The 67 imported examples remain
unverified for physical use. Edit profiles only while idle. Only cutting velocity
controls LinuxCNC. Selection applies the native Feed Override once, clamped to
the configured 0–120% range. Operators can then adjust Feed Override normally.
Selecting None while idle restores 100%.

## Hardware baseline retained from V1

The source baseline is committed V1 revision
`ddf6448fa1470ab44d702e744e27857e4b171ffa` (`tuning v1`, 2026-12-10).
Uncommitted V1 GUI/PHC experiments were deliberately excluded. Retained values:

- Mesa 7i97T via `hm2_eth`, address `10.10.10.10`, 1 ms servo thread.
- X/Y PWM channels 0/1 and encoder channels 0/1; 75 kHz PWM, dither enabled,
  output type 1, offset mode 1, analog scale 10.
- Encoder scale −1688 on both axes. The V1 Y scale remains explicitly
  provisional pending physical verification.
- X PID: P 15, FF1 0.0978. Y PID: P 15, FF1 0.092. I, D, FF0, FF2 and bias are
  zero; deadband 0.01 and maximum output 10.
- X travel 0–6000 mm; Y travel 0–1900 mm; maximum 100 mm/s and 380 mm/s²;
  following error 5 mm, minimum following error 1 mm.
- Home offset −10, search −50 mm/s, latch −5 mm/s, final 10 mm/s; sequences
  X=0 and Y=1.
- Normally-closed home/limit assignments IN0–IN3 and the V1 positive-limit
  protection during `HOME_IGNORE_LIMITS` homing.
- Drive enable remains each joint `amp-enable-out` to its PID and PWM enable.

## Tests

Run the configuration and offline Qt tests with the system Python.

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

Actual geometry tests are built into the QtVCP handler and exercised by:

```bash
DISPLAY=:99 /usr/bin/python3 tests/run_geometry_regression.py
```

That command requires an available X display and permission to run LinuxCNC
realtime. It launches the actual screen at both supported sizes, mutates long
text, state colors, enabled states, tab contents, materials, and numerical
values, then compares 72 critical widget rectangles relative to the top-level
window. It also checks the individual tab rectangles and native display
registration. Reports are written under `screenshots/`.

See [simulation suites](docs/simulation.md) for isolated motion tests,
[the current audit](docs/audit.md) for results and [the historical
baseline](docs/verification.md) for pre-audit checks.

## Physical commissioning requirements

Before `linuxcnc machine.ini` is ever launched:

1. Back up the V1 machine and verify the 7i97T firmware/interface names.
2. Lock out plasma and servo power; verify E-stop removes energy independently
   of software, drive enable polarity, and Mesa watchdog behavior.
3. Verify each NC limit/home input and its direction with drives inhibited.
4. Verify encoder direction/scales, especially provisional Y scale, then analog
   output polarity and clamp at very low authority before enabling a drive.
5. Confirm PID tuning, following-error limits, travel limits, home direction,
   offsets, and the positive-limit homing guard one axis at a time.
6. Electrically verify PHC active-high polarity and TB5 mapping. Test Interlock,
   CycleStart, CornerHold, Motion Ready, Error, and Retract Complete without a
   live arc.
7. Validate independent ignition inhibition, plasma emergency shutdown, torch
   clearance, PHC manual operation, and communication-loss behavior.
8. Repeat every runtime fault/recovery test at reduced motion and with the
   plasma source disabled before the first dry and live cuts.

## QtPlasmaC visual resources

The main screen follows the [QtPlasmaC 16:9 layout](https://linuxcnc.org/docs/2.9/html/plasma/images/qtplasmac_16x9.png)
and the installed `/usr/share/qtvcp/screens/qtplasmac/qtplasmac.ui`.
`mesav2.qss` adapts the default colors and selected rules from
`qtplasmac.style`, including the vertical sliders, scroll bars and editor.
The screen uses QtVCP's installed `images/qtplasmac/images/jog_{x,y}_{minus,plus}.svg`
icons at runtime, with text labels as a fallback. The QtPlasmaC process
handler is not loaded.

QtPlasmaC visual resources © The LinuxCNC Developers, Phillip A Carter
and Gregory D Carl. The adapted styles are distributed under the
[GNU GPL version 2 or later](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html).
See also `/usr/share/common-licenses/GPL-2` on Debian.
