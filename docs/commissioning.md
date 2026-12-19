# Mesa V2 production commissioning

**Production is locked out.** The hardware adapter holds iocontrol.0.emc-enable-in false. No verified external permissive, hardwired E-stop feedback or ignition inhibit design has been provided. No production launch is authorized here.

This guide describes revision `63798af`. In an isolated test using the production screen settings and `iov2`, pressing RESET E-STOP and POWER left LinuxCNC in E-stop. File loading and preview still worked. Connecting the Mesa board alone cannot change the fixed enable input.

| Function | Current restriction | Evidence needed for release |
|---|---|---|
| Machine ON | `hal/hardware.hal:2` holds external enable false | Verified feedback from the independent safety circuit |
| Dry Run | `hal/phc_io_mesa.hal:42` holds isolation false | Monitored ignition isolation and physical clearance |
| FRAME | `mesav2_handler.py:484` requires simulation | Isolation and clearance maintained throughout the move |
| RECOVERY | `job_info.py:77` requires simulation and dry permission | Validated clearance for the original mode and an unchanged job and setup |

## Save a baseline

Close LinuxCNC before copying the configuration. Run these commands in a terminal. Keep the backup path and commit ID with the commissioning record.

```bash
cd ~/linuxcnc/configs/mesa_v2 || exit 1
git status --short
git rev-parse --short HEAD
backup=$(mktemp -d "$HOME/mesa_v2_before_commissioning.XXXXXXXX") || exit 1
cp -a . "$backup/" && printf 'Backup saved in %s\n' "$backup"
```

The copy includes untracked local settings. Keep `machine.var`, `machine_tool.tbl`, `machine.prefs` and `materials/machine_profiles.json` separate from their simulation equivalents. The machine profile starts with no program selected. On first use the nominal feed defaults to 3000 mm/min. Check the feed, material and work origin for each job.

## Check Ethernet and timing

With LinuxCNC closed, check the intended machine PC after connecting the dedicated interface.

```bash
nmcli connection show mesa_net
ip -4 address
ip route get 10.10.10.10
```

The saved `mesa_net` profile on the audited PC specifies `10.10.10.1/24` on `enx00e04c680364`. The Mesa 7i97T address in `machine.ini` is `10.10.10.10`. Confirm a direct route through the dedicated interface with source `10.10.10.1`. During the audit the interface was absent and the route used Wi-Fi. Stop if the route is wrong. Verify the adapter type independently. The [LinuxCNC hm2_eth manual](https://linuxcnc.org/docs/2.9/html/man/man9/hm2_eth.9.html) excludes Wi-Fi and USB Ethernet adapters.

Run the [LinuxCNC latency test](https://linuxcnc.org/docs/2.9/html/install/latency-test.html) with LinuxCNC still closed.

```bash
latency-histogram --nobase
```

Exercise the PC under representative load. Record worst-case servo jitter and overruns, then close the test. The configured servo period is 1 ms and the Mesa watchdog is 5 ms. These are configuration values, not measured timing margins. The virtual display test reported an unexpected realtime delay. Resolve timing warnings on the intended host before powered testing.

## Before any production launch

1. Assign qualified electrical, safety, motion and plasma personnel. Identify exact equipment revisions, approved drawings, risk assessment, test limits and emergency procedures. Isolate energy, verify isolation and inhibit ignition independently.
2. Check protective bonding, supply ratings, protection, polarity, field commons, isolation and all terminal pairs against manufacturer documents. Record as-built continuity. Resolve drive enable grouping, drive fault returns and the PHC contact circuit.
3. Prove hardwired emergency stopping, drive energy removal, independent ignition prevention and prevention of restart with controller absent or failed. Verify watchdog and loss-of-permission behavior. A software E-stop test cannot release this gate.
4. Verify Mesa model, firmware, host interface, IP and diagnostics under an approved isolated bench procedure. Verify all NC switch states, travel directions, clearance and physical stops with drives inhibited.
5. Independently check encoder supply, quadrature, direction and counts per measured travel, particularly Y. Verify drive type, command polarity, scaling, neutral voltage and enable behavior without uncontrolled motion.
6. Document a reviewed external safety interface and test plan before engineering changes replace the production lockout. Obtain authorization for controlled commissioning. Never substitute a software loopback.

## Review the four permissions

### 1. Machine ON

Keep the hardwired emergency stop independent of LinuxCNC. Have the electrical lead identify a monitored feedback contact and an electrically compatible, unused Mesa input. Record terminal, voltage, polarity and behavior on disconnection or power loss. No input has been assigned for this purpose in V2.

The production adapter must report the verified safety circuit state to `iocontrol.0.emc-enable-in`. The [LinuxCNC I/O Control V2 manual](https://linuxcnc.org/docs/2.9/html/config/iov2.html) defines false as an external E-stop condition. Keep the existing lockout until this feedback path has been reviewed. Never force the pin true. Verify that restoring permission requires deliberate reset and cannot restart motion or ignition.

Machine ON is a prerequisite for homing, jogging, XY Touch Off, MDI execution, Single Cut, Conversational LOAD MAIN, arming and Cycle Start. Each retains its own operating checks. Ordinary jogging must remain independent of PHC arming and ordinary process faults.

### 2. Dry Run

The physical adapter must report verified independent ignition isolation through `dry-isolated`. Confirm that the inhibit covers local PHC operation, feedback failure, loss of power, stale requests and controller shutdown. A low CycleStart output alone cannot prove isolation.

The shared `hal/phc.hal` lines 267–270 require all three conditions for `dry-permission`.

- `dry-isolated` is true.
- `phc-retract-complete-raw` is true.
- `phc-motion-ready-raw` is false.

Verify actual clearance throughout travel. Check that Torch Enable starts off, the job mode stays fixed after arming, and loss of permission interrupts a dry cycle without a live CycleStart pulse. Keep simulated feedback confined to the dry path. Never select live torch mode to work around DRY LOCKED.

### 3. FRAME

In `qtvcp/screens/mesav2/mesav2_handler.py` review `_can_frame()`, `_frame_dialog()`, `_frame()` and `_finish_frame()` at lines 484–555. The internal `nc_files/mesa_frame.ngc` subroutine moves XY in machine coordinates. Include the approach to the first corner when checking travel.

Physical framing requires verified isolation and clearance through the entire move. Loss of permission must stop framing independently of the GUI. Checking permission only when the dialog opens is insufficient. Preserve homing, idle state, torch off, disarm, GUI heartbeat, valid native bounds, unchanged file, speed checks and Abort. Test refusal on unknown or out-of-range bounds and verify restoration of the original controller mode.

### 4. Next whole contour recovery

In `qtvcp/screens/mesav2/job_info.py` review `clearance()`, `allowed()`, `blocked()` and `recover()` at lines 77–146. Physical recovery needs separate validated conditions for live and dry operation. Retain fresh feedback, clearance, verified contour counts, original file hashes, work coordinates, offsets, material, nominal feed, original torch mode and preview bounds.

For an eligible interruption, resolve the cause and inspect the unfinished cut, loose pieces and approach. Restore the original mode, press RESET / ARM and then RECOVERY. The next whole contour loads without motion. If contour 2 was requested, recovery skips it and begins at 3, even if the torch never lit. Check the preview before a separate CYCLE START. See [Contour Recovery](contour-recovery.md).

Reject recovery after lost reference, controller restart, changed setup or ambiguous counts. Do not automatically resume after a fault, pause, abort, Machine OFF/ON, E-stop or communication loss.

## Check the configured I/O and axis values

Compare the [Mesa wiring reference](mesa-wiring.md) with the as-built drawings. The following assignments come from `hal/hardware.hal` and `hal/phc_io_mesa.hal`.

| Function | X | Y |
|---|---|---|
| Home and negative limit | IN0 inverted | IN2 inverted |
| Positive limit | IN1 inverted | IN3 inverted |
| Encoder | 0 | 1 |
| Analog command | PWM 0 | PWM 1 |
| Travel in mm | 0–6000 | 0–1900 |
| Encoder scale | −1688 | −1688 |
| PID P | 15 | 15 |
| FF1 | 0.0978 | 0.092 |
| Maximum velocity in mm/s | 100 | 100 |
| Maximum acceleration in mm/s² | 380 | 380 |
| Home offset in mm | −10 | −10 |
| Home search in mm/s | −50 | −50 |

These settings match the local Mesa V1 AXIS profile. The Y scale remains marked provisional in `machine.ini`. Verify measured travel and feedback sign before accepting either axis.

| PHC input to Mesa | Channel | Mesa output to PHC | Channel |
|---|---|---|---|
| Motion Ready | IN8 | CycleStart | OUT0 |
| Error | IN9 | CornerHold | OUT1 |
| Retract Complete | IN10 | Interlock | OUT2 |

## Software regression checks

From the configuration directory, run the offline tests before and after any reviewed changes.

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

`tests/test_reference.py` and `tests/test_configuration.py` check the current fixed permissions. When integrating verified feedback, update those assertions to test the new connections and failure behavior. Retain tests for loss of permission and prevention of automatic restart. Follow [Simulation](simulation.md) for the isolated torch, dry fault, framing, recovery, fault and limit suites and both fixed-size geometry checks. Keep the physical controller offline during those tests.

## Read-only diagnostics

Use these commands only in an already authorized running session. Confirm which profile is active. The first group reads pins and the second reads signals. Observe the same values in HAL Show under DIAGNOSTICS. A snapshot cannot prove the absence of short output pulses. Use the [HAL Reference](hal-reference.md) for signal tracing.

```bash
halcmd getp iocontrol.0.emc-enable-in
halcmd getp iocontrol.0.user-enable-out
halcmd getp motion.motion-enabled

# Physical profile only
halcmd getp pid.x.enable
halcmd getp pid.y.enable
halcmd getp pid.x.error
halcmd getp pid.y.error
```

```bash
# PHC feedback
halcmd gets phc-motion-ready-raw
halcmd gets phc-error-raw
halcmd gets phc-retract-complete-raw
halcmd gets phc-communication-fault

# Permissions
halcmd gets phc-interlock
halcmd gets phc-armed
halcmd gets phc-cut-permitted-state
halcmd gets dry-isolated
halcmd gets dry-permission
halcmd gets torch-enabled

# Program request, qualified outputs and clearance
halcmd gets phc-cycle-start-request
halcmd gets phc-cycle-start
halcmd gets phc-corner-hold
halcmd gets phc-recovery-required
```

In dry mode the program can request a contour while the physical `phc-cycle-start` stays false. Check the [PHC sequence](phc-interface.md) before diagnosing an inactive output. Never force production pins or signals to make a test pass.

## Controlled plasma-off acceptance

- Keep the source physically inhibited. With limited authority and independent emergency stop supervision, confirm one axis at a time, feedback sign, following error, velocity, tuning, limits and stop distance.
- Verify negative home direction, shared NC home/limit, positive protection while homing, offsets and X then Y sequence. Confirm actual table travel before coordinated motion.
- Check Sensor PHC signal directions and polarity, SW6, IHS and retraction permissions using approved test facilities. Prove Error, Pause and Abort end CycleStart independently of Interlock. Prove hard stops and link loss produce safe electrical states and require deliberate recovery.
- Reproduce stale Ready, lost Ready, missing retract and interrupted-cycle tests without ignition. Verify clearance holds and separate jogging permission.
- Dry-run translated geometry and limit rejection. Measure independent actual speed at permitted overrides and compare CornerHold thresholds and release time. Test manual hold, rapid and controlled stops.
- Verify realtime latency under load, watchdog margins and independent E-stop in every operating state. Record results, residual risks and signed acceptance. Resolve all failures before any further stage.

Live-process approval requires separate site authorization and verified PHC and Kjellberg process documentation. Simulation establishes none of these physical conditions.

## Commissioning programs

Use the files in `nc_files/commissioning/` in simulation first. For physical acceptance, confirm authorization for the specific stage, travel including rapid approaches and leads, work registration, material settings, scrap clearance and deliberate restart controls.

| Program | Purpose |
|---|---|
| `00_position_check.ngc` | Moves XY without a cut request. Still requires authorized motion and isolation. |
| `01_square_30.ngc` | One contour for checking the Ready and Retract sequence. |
| `51_drill_jig.ngc` | 25 contours for repeated handshakes and interruption checks. |

Record the configuration revision, test conditions, measured results, unresolved faults and approval for each stage. A passing simulator result does not release physical motion or cutting.
