# HAL signal directory

[HAL Reference](hal-reference.md) • Use FIND NEXT for a complete name.

Each entry gives type, source → readers and the condition or value. Gate expressions describe normal and fault states alike. AND drops if any input drops. OR asserts if any cause asserts. Latches retain their state between events and reset wins. For shared nets, sim and hm2 endpoints are alternatives. A pin on the simulation panel is observational unless shown as a producer. Index pins exchange state bidirectionally.

**disarm-all** · bit\
disarm-any.or → phc-armed-latch.reset\
manual-disarm OR phc-disarm-state

**disarm-request** · bit\
mesav2.disarm-request → disarm-manual.in-00\
Operator disarm while idle. No reset or restart.

**dry-cycle-start** · bit\
dry-command.and → dry-ready-delay.in, mesav2.dry-cycle-start\
dry-qualified AND phc-logical-start

**dry-isolated** · bit\
sim true / hardware false → dry-safe.in-00\
Virtual permission only. Physical independent isolation unavailable.

**dry-job** · bit\
job-mode.out-not → dry-permit.in-00\
Inverse of live-job

**dry-permission** · bit\
dry-safe.and → mode-permit.in-01, dry-permit.in-01, mesav2.dry-permission\
dry-isolated AND phc-retract-complete-raw AND phc-motion-ready-low

**dry-qualified** · bit\
dry-permit.and → mode-invalid.in-01, dry-command.in-00, dry-return.in-00\
dry-job AND dry-permission AND gui-alive AND torch-off

**dry-ready** · bit\
dry-ready-delay.out → ready-select.in-01, mesav2.dry-ready\
150 ms qualified dry request only. Immediate drop on loss.

**dry-retracted** · bit\
dry-return-delay.out → return-select.in-01, mesav2.dry-retracted\
150 ms after a dry request ends. Immediate drop when cycle clears.

**dry-return-request** · bit\
dry-return.and → dry-return-delay.in\
dry-qualified AND phc-retraction-pending-state

**estop-loop** · bit\
iocontrol.0.user-enable-out → iocontrol.0.emc-enable-in\
Simulation software enable loop. No physical equivalent.

**gui-alive** · bit\
gui-watch.out → torch-accept.in-05, mode-arm.in-02, live-permit.in-02, dry-permit.in-02, mesav2.gui-alive\
Retriggered 1.5 s watchdog. Missing blocks arming.

**gui-heartbeat** · bit\
mesav2.gui-heartbeat → gui-watch.in\
Alternating Qt update bit. No edges for 1.5 s trips an armed job.

**gui-stale** · bit\
gui-watch.out-not → torch-reset.in-03\
Heartbeat absent or expired. Clears torch permission.

**job-ready** · bit\
ready-select.or → motion.digital-in-00, phc-ready-established-latch.set, ready-meter.countup, mesav2.job-ready\
phc-motion-ready-valid OR dry-ready

**job-retracted** · bit\
return-select.or → phc-not-retract.in, phc-valid-retract-a.in0\
live-retracted OR dry-retracted

**joint-0-enable** · bit\
joint.0.amp-enable-out → pid.x.enable, hm2_7i97.0.pwmgen.00.enable\
Joint enables PID and PWM. Low disables command.

**joint-0-index-enable** · bit\
joint.0.index-enable → pid.x.index-enable, hm2_7i97.0.encoder.00.index-enable\
Index handshake. Index homing disabled.

**joint-0-output** · float\
pid.x.output → hm2_7i97.0.pwmgen.00.value\
PID command. Enable removed on shutdown.

**joint-0-pos-cmd** · float\
joint.0.motor-pos-cmd → pid.x.command\
Requested position in mm. Compare feedback for following error.

**joint-0-pos-fb** · float\
hm2_7i97.0.encoder.00.position → joint.0.motor-pos-fb, pid.x.feedback\
Measured mm. Tracking error can trip motion.

**joint-0-position** · float\
joint.0.motor-pos-cmd → joint.0.motor-pos-fb\
Simulated command feedback. No drive errors modeled.

**joint-1-enable** · bit\
joint.1.amp-enable-out → pid.y.enable, hm2_7i97.0.pwmgen.01.enable\
Joint enables PID and PWM. Low disables command.

**joint-1-index-enable** · bit\
joint.1.index-enable → pid.y.index-enable, hm2_7i97.0.encoder.01.index-enable\
Index handshake. Index homing disabled.

**joint-1-output** · float\
pid.y.output → hm2_7i97.0.pwmgen.01.value\
PID command. Enable removed on shutdown.

**joint-1-pos-cmd** · float\
joint.1.motor-pos-cmd → pid.y.command\
Requested position in mm. Compare feedback for following error.

**joint-1-pos-fb** · float\
hm2_7i97.0.encoder.01.position → joint.1.motor-pos-fb, pid.y.feedback\
Measured mm. Tracking error can trip motion.

**joint-1-position** · float\
joint.1.motor-pos-cmd → joint.1.motor-pos-fb\
Simulated command feedback. No drive errors modeled.

**live-job** · bit\
job-mode.out → live-permit.in-00, live-return.in-00, mesav2.live-job\
Torch state captured on arm and retained through retraction.

**live-qualified** · bit\
live-permit.and → mode-invalid.in-00, live-command.in-00\
live-job AND torch-enabled AND gui-alive

**live-retracted** · bit\
live-return.and → return-select.in-00\
live-job AND phc-retract-complete-raw

**machine-enabled** · bit\
motion.motion-enabled → phc-operating-permission.in0\
Motion ON. Loss removes permission.

**manual-disarm** · bit\
disarm-manual.and → disarm-any.in-00\
disarm-request AND phc-program-idle AND phc-clear-state AND phc-request-low

**mode-arm-ok** · bit\
mode-arm.and → phc-arm-set.in0\
mode-available AND phc-arm-qualified AND gui-alive

**mode-available** · bit\
mode-permit.or → mode-arm.in-00\
torch-enabled OR dry-permission

**mode-fault** · bit\
mode-stop.and → mode-trip.in-00, log-mode-trip-seen.set\
mode-missing AND phc-armed

**mode-missing** · bit\
mode-invalid.nor → mode-stop.in-00\
live-qualified NOR dry-qualified

**phc-abort-request** · bit\
phc-abort-output.out → halui.abort\
phc-fault-latched AND phc-program-active

**phc-above-release-threshold** · bit\
phc-above-release-level.out → phc-auto-release-qualified.in0\
Actual above release speed. Falling cancels release timer.

**phc-ack-idle-state** · bit\
phc-ack-idle.out → phc-clearance-ack-a.in0\
phc-ack-pending-state AND phc-program-idle

**phc-ack-pending-state** · bit\
phc-ack-pending.out → phc-ack-idle.in0\
phc-ack-rise AND phc-recovery-required

**phc-ack-rise** · bit\
phc-ack-edge.out → phc-ack-pending.in0\
Rising pulse of phc-clearance-ack-request

**phc-arm-error-safe-state** · bit\
phc-arm-error-safe.out → phc-arm-press.in1\
phc-arm-safe-reference-state AND phc-error-clear

**phc-arm-qualified** · bit\
phc-arm-press.out → mode-arm.in-01\
phc-arm-rise AND phc-arm-error-safe-state

**phc-arm-request** · bit\
mesav2.phc-arm → phc-arm-edge.in\
Momentary operator press. Unsafe or held presses cannot clear a new trip.

**phc-arm-rise** · bit\
phc-arm-edge.out → phc-arm-press.in0\
Rising pulse of phc-arm-request

**phc-arm-safe-reference-state** · bit\
phc-arm-safe-reference.out → phc-arm-error-safe.in0\
phc-arm-safe-state AND phc-reference-valid

**phc-arm-safe-state** · bit\
phc-arm-safe.out → phc-arm-safe-reference.in0\
phc-interlock AND phc-request-low

**phc-arm-set-pulse** · bit\
phc-arm-set.out → phc-armed-latch.set, phc-fault-latch.reset, job-mode.clk, return-reset.in-01, log-phc-startup-timeout.reset, log-phc-retract-timeout.reset, log-phc-ready-loss.reset, log-error-seen.reset, log-comm-seen.reset, log-pause-seen.reset, log-start-rejected.reset, log-mode-trip-seen.reset, log-invalid-feed-seen.reset\
mode-arm-ok AND phc-idle-clear

**phc-armed** · bit\
phc-armed-latch.out → phc-pause-event.in0, phc-not-armed.in, phc-cut-permitted-a.in0, mode-stop.in-01, mesav2.status-armed\
Set by valid arm. End, trip or invalid reference disarms.

**phc-armed-reset-state** · bit\
phc-armed-reset.out → phc-disarm.in0, torch-reset.in-00\
phc-not-operating-state OR phc-fault-event

**phc-auto-corner-hold** · bit\
phc-auto-hold-latch.out → phc-auto-hold-output.in0, mesav2.status-auto-corner-hold\
Assert below 90%. Reset after sustained release speed or invalid cut.

**phc-auto-hold-qualified** · bit\
phc-auto-hold-output.out → phc-corner-hold-any.in1\
phc-auto-corner-hold AND phc-valid-cut-condition

**phc-auto-hold-reset-state** · bit\
phc-auto-hold-reset.out → phc-auto-hold-latch.reset\
phc-auto-release-delayed OR phc-not-cut-valid-state

**phc-auto-hold-set-state** · bit\
phc-auto-hold-set.out → phc-auto-hold-latch.set\
phc-below-hold-threshold AND phc-valid-cut-condition

**phc-auto-release-delayed** · bit\
phc-auto-release-timer.out → phc-auto-hold-reset.in0\
Above 95% continuously for 100 ms in valid cut.

**phc-auto-release-qualified-state** · bit\
phc-auto-release-qualified.out → phc-auto-release-timer.in\
phc-above-release-threshold AND phc-valid-cut-condition

**phc-bad-cut-reference** · bit\
phc-invalid-reference.out → phc-fault-or-9.in1, log-invalid-feed-seen.set\
phc-cycle-active AND phc-reference-invalid

**phc-below-hold-threshold** · bit\
phc-below-hold-level.out → phc-auto-hold-set.in0\
Actual below activation speed. Requests automatic hold in cut.

**phc-clear-state** · bit\
phc-clear-idle.out → phc-arm-idle.in0, phc-start-safe.in1, disarm-manual.in-02\
phc-cycle-clear AND phc-recovery-clear

**phc-clearance-ack-a-state** · bit\
phc-clearance-ack-a.out → phc-clearance-ack-safe.in0\
phc-ack-idle-state AND phc-request-low

**phc-clearance-ack-request** · bit\
mesav2.clearance-ack → phc-ack-edge.in\
Deliberate verified-clearance press. Cannot reset the fault.

**phc-clearance-ack-safe-state** · bit\
phc-clearance-ack-safe.out → phc-cycle-reset-a.in1, phc-recovery-reset.in1\
phc-clearance-ack-a-state AND phc-interlock

**phc-command-window** · bit\
phc-start-or-continue.out → phc-cycle-command-a.in0\
phc-continuing OR phc-fresh-start-pulse

**phc-communication-fault** · bit\
hm2_7i97.0.packet-error-exceeded / sim default false → phc-not-comm-fault.in, log-comm-seen.set\
Normally false in simulation. Mesa packet threshold removes permission.

**phc-communication-ok** · bit\
phc-not-comm-fault.out → phc-operating-permission.in1\
Inverse of phc-communication-fault

**phc-continuing** · bit\
phc-continue.out → phc-start-or-continue.in0\
phc-cycle-active AND phc-no-rise

**phc-corner-hold** · bit\
phc-corner-hold-any.out → mesav2.status-corner-hold, hm2_7i97.0.ssr.00.out-01\
phc-manual-hold-qualified OR phc-auto-hold-qualified

**phc-current-velocity** · float\
motion.current-vel → phc-below-hold-level.in0, phc-above-release-level.in1, mesav2.status-current-velocity\
Trajectory mm/s. Low during cutting requests hold.

**phc-cut-permitted-a-state** · bit\
phc-cut-permitted-a.out → phc-cut-permitted-b.in0\
phc-armed AND phc-no-fault

**phc-cut-permitted-b-state** · bit\
phc-cut-permitted-b.out → phc-cut-permitted.in0\
phc-cut-permitted-a-state AND phc-interlock

**phc-cut-permitted-state** · bit\
phc-cut-permitted.out → phc-cycle-command-b.in1, phc-start-safe.in0, mesav2.status-cut-permitted\
phc-cut-permitted-b-state AND phc-reference-valid

**phc-cut-valid-a-state** · bit\
phc-cut-valid-a.out → phc-cut-valid.in0\
phc-ready-established AND phc-cycle-start

**phc-cycle-active** · bit\
phc-cycle-latch.out → phc-continue.in0, phc-retraction-pending.in0, phc-invalid-reference.in0, phc-abort-event.in0, phc-operating-loss-event.in0, phc-recovery-set.in0, phc-startup-inhibit.in0, phc-jog-inhibit.in0, mesav2.status-cycle-active\
From fresh start through qualified clearance. Loss transfers responsibility to recovery.

**phc-cycle-clear** · bit\
phc-cycle-latch.out-not → phc-clear-idle.in0\
Inverse of phc-cycle-active

**phc-cycle-command-a-state** · bit\
phc-cycle-command-a.out → phc-cycle-command-b.in0\
phc-command-window AND phc-cycle-start-request

**phc-cycle-command-b-state** · bit\
phc-cycle-command-b.out → phc-cycle-command-c.in0\
phc-cycle-command-a-state AND phc-cut-permitted-state

**phc-cycle-command-c-state** · bit\
phc-cycle-command-c.out → phc-cycle-start-gate.in0\
phc-cycle-command-b-state AND phc-error-clear

**phc-cycle-fault** · bit\
phc-fault-or-9.out → mode-trip.in-01\
phc-fault-or-8-state OR phc-bad-cut-reference

**phc-cycle-reset-a-state** · bit\
phc-cycle-reset-a.out → phc-cycle-reset.in0\
phc-retract-complete-valid OR phc-clearance-ack-safe-state

**phc-cycle-reset-state** · bit\
phc-cycle-reset.out → phc-retract-low-latch.reset, phc-cycle-latch.reset, phc-ready-established-latch.reset\
phc-cycle-reset-a-state OR phc-not-operating-state

**phc-cycle-start** · bit\
live-command.and → phc-ready-valid.in1, phc-startup-wait.in0, phc-cut-valid-a.in1, phc-ready-loss-a.in1, mesav2.status-cycle-start, sim-startup-a.in0, sim-not-cycle-start.in, sim-unretracted-latch.set, mesav2.sim-status-cycle-start, hm2_7i97.0.ssr.00.out-00\
Qualified start only. Drops on request removal, loss or trip.

**phc-cycle-start-request** · bit\
motion.digital-out-00 → phc-not-request.in, phc-request-rising.in, phc-cycle-command-a.in1, phc-retained-request-event.in0, request-meter.countup, mesav2.phc-cycle-start-request\
M64 P0 sets, M65 P0 clears. A retained request cannot re-arm.

**phc-disarm-state** · bit\
phc-disarm.out → disarm-any.in-01\
phc-armed-reset-state OR phc-job-end-or-invalid

**phc-error-clear** · bit\
phc-not-error.out → phc-arm-error-safe.in1, phc-fresh-start.in1, phc-cycle-command-c.in1, torch-accept.in-06\
Inverse of phc-error-raw

**phc-error-raw** · bit\
mesav2.sim-error / hm2_7i97.0.inmux.00.input-09 → motion.digital-in-01, phc-fault-or-1.in0, phc-not-error.in, log-error-seen.set, mesav2.status-error, mesav2.sim-status-error\
Normal low. High forces a latched fault.

**phc-fault-event** · bit\
mode-trip.or → phc-fault-latch.set, phc-armed-reset.in1, phc-recovery-set.in1\
mode-fault OR phc-cycle-fault

**phc-fault-latched** · bit\
phc-fault-latch.out → phc-not-fault.in, phc-abort-output.in0, phc-feed-inhibit-b.in1, mesav2.status-fault\
Any fault persists until a qualified arm. Inhibits program motion.

**phc-fault-or-1-state** · bit\
phc-fault-or-1.out → phc-fault-or-3.in0\
phc-error-raw OR phc-startup-timeout

**phc-fault-or-2-state** · bit\
phc-fault-or-2.out → phc-fault-or-4.in0\
phc-ready-loss OR phc-retract-timeout

**phc-fault-or-3-state** · bit\
phc-fault-or-3.out → phc-fault-or-5.in0\
phc-fault-or-1-state OR phc-pause-fault

**phc-fault-or-4-state** · bit\
phc-fault-or-4.out → phc-fault-or-6.in0\
phc-fault-or-2-state OR phc-program-abort-fault

**phc-fault-or-5-state** · bit\
phc-fault-or-5.out → phc-fault-or-7.in0\
phc-fault-or-3-state OR phc-invalid-start-fault

**phc-fault-or-6-state** · bit\
phc-fault-or-6.out → phc-fault-or-8.in0\
phc-fault-or-4-state OR phc-retained-request-fault

**phc-fault-or-7-state** · bit\
phc-fault-or-7.out → phc-fault-or-8.in1\
phc-fault-or-5-state OR phc-operating-loss-fault

**phc-fault-or-8-state** · bit\
phc-fault-or-8.out → phc-fault-or-9.in0\
phc-fault-or-6-state OR phc-fault-or-7-state

**phc-feed-inhibit** · bit\
phc-inhibit-immediate.out → motion.feed-inhibit\
phc-inhibit-sustained OR phc-request-rise

**phc-feed-inhibit-a-state** · bit\
phc-feed-inhibit-a.out → phc-feed-inhibit-b.in0\
phc-startup-inhibit-state OR phc-retraction-pending-state

**phc-feed-inhibit-b-state** · bit\
phc-feed-inhibit-b.out → phc-feed-inhibit-c.in0\
phc-feed-inhibit-a-state OR phc-fault-latched

**phc-fresh-start-pulse** · bit\
phc-fresh-start.out → phc-cycle-latch.set, phc-not-fresh-start.in, phc-start-or-continue.in1, return-reset.in-00\
phc-start-ready-low-state AND phc-error-clear

**phc-gui-manual-corner-request** · bit\
mesav2.manual-corner-hold → phc-manual-hold-any.in1\
Panel toggle adds hold only in a valid cut.

**phc-hold-activation-velocity** · float\
phc-hold-activation-level.out → phc-below-hold-level.in1\
0.90 × reference in mm/s. Independent of override.

**phc-hold-release-velocity** · float\
phc-hold-release-level.out → phc-above-release-level.in0\
0.95 × reference in mm/s. Independent of override.

**phc-idle-clear** · bit\
phc-arm-idle.out → phc-arm-set.in1, torch-accept.in-01\
phc-clear-state AND phc-program-idle

**phc-idle-rise** · bit\
phc-idle-edge.out → phc-stop-or-invalid.in0, torch-reset.in-01\
Rising pulse of phc-program-idle

**phc-inhibit-sustained** · bit\
phc-feed-inhibit-c.out → phc-inhibit-immediate.in0\
phc-feed-inhibit-b-state OR phc-recovery-required

**phc-interlock** · bit\
phc-operating-permission.out → phc-not-operating.in, phc-arm-safe.in0, phc-clearance-ack-safe.in1, phc-cut-permitted-b.in1, torch-accept.in-04, mesav2.status-interlock, sim-startup-a.in1, sim-retract-b.in1, mesav2.sim-status-interlock, hm2_7i97.0.ssr.00.out-02\
Machine enabled and communication healthy. Process trips do not open it.

**phc-invalid-start-fault** · bit\
phc-invalid-start-event.out → phc-fault-or-5.in1, log-start-rejected.set\
phc-request-rise AND phc-not-fresh-start-state

**phc-job-end-or-invalid** · bit\
phc-stop-or-invalid.out → phc-disarm.in1\
phc-idle-rise OR phc-reference-invalid

**phc-jog-inhibit-state** · bit\
phc-jog-inhibit.out → motion.jog-inhibit, motion.jog-stop, motion.homing-inhibit\
phc-cycle-active OR phc-recovery-required

**phc-logical-start** · bit\
phc-cycle-start-gate.out → live-command.in-01, dry-command.in-01\
phc-cycle-command-c-state AND phc-unpaused

**phc-manual-corner-hold** · bit\
phc-manual-hold-any.out → phc-manual-hold-output.in0\
phc-manual-corner-request OR phc-gui-manual-corner-request

**phc-manual-corner-request** · bit\
motion.digital-out-01 → phc-manual-hold-any.in0\
M64 P1 adds hold. M65 P1 removes just this request.

**phc-manual-hold-qualified** · bit\
phc-manual-hold-output.out → phc-corner-hold-any.in0\
phc-manual-corner-hold AND phc-valid-cut-condition

**phc-motion-ready-low** · bit\
phc-not-ready.out → phc-start-ready-low.in1, phc-ready-loss-event.in1, phc-startup-wait.in1, dry-safe.in-02\
Inverse of phc-motion-ready-raw

**phc-motion-ready-raw** · bit\
sim-ready-output.out / hm2_7i97.0.inmux.00.input-08 → phc-not-ready.in, phc-ready-valid.in0, mesav2.status-motion-ready, mesav2.sim-status-ready\
Expected low before each start, high during cutting. Stale high or loss trips.

**phc-motion-ready-valid** · bit\
phc-ready-valid.out → ready-select.in-00\
phc-motion-ready-raw AND phc-cycle-start

**phc-no-fault** · bit\
phc-not-fault.out → phc-cut-permitted-a.in1\
Inverse of phc-fault-latched

**phc-no-rise** · bit\
phc-request-rising.out-invert → phc-continue.in1\
Except on rise of phc-cycle-start-request

**phc-not-armed-state** · bit\
phc-not-armed.out → phc-retained-request-event.in1, torch-accept.in-03\
Inverse of phc-armed

**phc-not-cut-valid-state** · bit\
phc-not-cut-valid.out → phc-auto-hold-reset.in1\
Inverse of phc-valid-cut-condition

**phc-not-fresh-start-state** · bit\
phc-not-fresh-start.out → phc-invalid-start-event.in1\
Inverse of phc-fresh-start-pulse

**phc-not-operating-state** · bit\
phc-not-operating.out → phc-operating-loss-event.in1, phc-armed-reset.in0, phc-cycle-reset.in1\
Inverse of phc-interlock

**phc-not-ready-established-state** · bit\
phc-not-ready-established.out → phc-startup-inhibit.in1\
Inverse of phc-ready-established

**phc-not-valid-retract-state** · bit\
phc-not-valid-retract.out → phc-retract-wait.in1\
Inverse of phc-retract-complete-valid

**phc-operating-loss-fault** · bit\
phc-operating-loss-event.out → phc-fault-or-7.in1\
phc-cycle-active AND phc-not-operating-state

**phc-pause-fault** · bit\
phc-pause-event.out → phc-fault-or-3.in1, log-pause-seen.set\
phc-armed AND phc-program-paused

**phc-program-abort-fault** · bit\
phc-program-stop-timer.out → phc-fault-or-4.in1\
250 ms sustained stop with active cycle trips.

**phc-program-active** · bit\
phc-not-program-idle.out → phc-abort-output.in1\
Inverse of phc-program-idle

**phc-program-idle** · bit\
halui.program.is-idle → phc-arm-idle.in1, phc-ack-idle.in1, phc-idle-edge.in, phc-abort-event.in1, phc-not-program-idle.in, disarm-manual.in-01\
HALUI idle. A sustained idle with a live cycle trips.

**phc-program-paused** · bit\
halui.program.is-paused → phc-pause-event.in1, phc-not-paused.in\
HALUI pause while armed trips and aborts.

**phc-program-stop-pending** · bit\
phc-abort-event.out → phc-program-stop-timer.in\
phc-cycle-active AND phc-program-idle

**phc-ready-established** · bit\
phc-ready-established-latch.out → phc-ready-loss-a.in0, phc-cut-valid-a.in0, phc-not-ready-established.in\
Ready accepted this cycle. Subsequent loss while requested trips.

**phc-ready-loss** · bit\
phc-ready-loss-event.out → phc-fault-or-2.in0, log-phc-ready-loss.set\
phc-ready-loss-a-state AND phc-motion-ready-low

**phc-ready-loss-a-state** · bit\
phc-ready-loss-a.out → phc-ready-loss-event.in0\
phc-ready-established AND phc-cycle-start

**phc-recovery-clear** · bit\
phc-recovery-latch.out-not → phc-clear-idle.in1\
Inverse of phc-recovery-required

**phc-recovery-required** · bit\
phc-recovery-latch.out → phc-ack-pending.in1, phc-feed-inhibit-c.in1, phc-jog-inhibit.in1, mesav2.status-recovery-required\
Cycle interrupted. Blocks positioning until verified clearance.

**phc-recovery-reset-state** · bit\
phc-recovery-reset.out → phc-recovery-latch.reset\
phc-retract-complete-valid OR phc-clearance-ack-safe-state

**phc-recovery-set-state** · bit\
phc-recovery-set.out → phc-recovery-latch.set\
phc-cycle-active AND phc-fault-event

**phc-reference-invalid** · bit\
phc-not-reference.out → phc-invalid-reference.in1, phc-stop-or-invalid.in1\
Inverse of phc-reference-valid

**phc-reference-valid** · bit\
phc-reference-valid-comparator.out → phc-arm-safe-reference.in1, phc-cut-permitted.in1, phc-cut-valid.in1, phc-not-reference.in\
Reference above 0.001 mm/s with 0.0001 hysteresis.

**phc-reference-velocity** · float\
mesav2.reference-velocity → phc-reference-valid-comparator.in1, phc-hold-activation-level.in, phc-hold-release-level.in\
Nominal mm/s. Missing or invalid prevents cutting.

**phc-request-low** · bit\
phc-not-request.out → phc-arm-safe.in1, phc-clearance-ack-a.in1, phc-retraction-pending.in1, torch-accept.in-02, disarm-manual.in-03\
Inverse of phc-cycle-start-request

**phc-request-rise** · bit\
phc-request-rising.out → phc-start-armed.in1, phc-invalid-start-event.in0, phc-inhibit-immediate.in1\
Rising pulse of phc-cycle-start-request

**phc-retained-request-fault** · bit\
phc-retained-request-event.out → phc-fault-or-6.in1\
phc-cycle-start-request AND phc-not-armed-state

**phc-retract-complete-raw** · bit\
sim-retract-stuck.out / hm2_7i97.0.inmux.00.input-10 → dry-safe.in-01, live-return.in-01, mesav2.status-retract-complete, mesav2.sim-status-retract\
Expect low then high after stop. Stale high blocks confirmation.

**phc-retract-complete-valid** · bit\
phc-valid-retract.out → phc-not-valid-retract.in, phc-retract-confirmed-latch.set, phc-cycle-reset-a.in0, phc-recovery-reset.in0\
phc-valid-retract-a-state AND phc-retraction-pending-state

**phc-retract-confirmed** · bit\
phc-retract-confirmed-latch.out → motion.digital-in-02, return-meter.countup, mesav2.phc-retract-confirmed\
Holds a valid completion for P2. Resets at fresh start.

**phc-retract-low** · bit\
phc-not-retract.out → phc-retract-low-event.in1\
Inverse of job-retracted

**phc-retract-low-event-state** · bit\
phc-retract-low-event.out → phc-retract-low-latch.set\
phc-retraction-pending-state AND phc-retract-low

**phc-retract-low-seen** · bit\
phc-retract-low-latch.out → phc-valid-retract-a.in1\
Sampled low in pending retract. Discarded at cycle reset.

**phc-retract-timeout** · bit\
phc-retract-timer.out → phc-fault-or-2.in1, log-phc-retract-timeout.set\
10 s continuous retract wait trips.

**phc-retract-wait-state** · bit\
phc-retract-wait.out → phc-retract-timer.in\
phc-retraction-pending-state AND phc-not-valid-retract-state

**phc-retraction-pending-state** · bit\
phc-retraction-pending.out → phc-retract-low-event.in0, phc-valid-retract.in1, phc-retract-wait.in0, phc-feed-inhibit-a.in1, dry-return.in-01, mesav2.status-retraction-pending\
phc-cycle-active AND phc-request-low

**phc-start-armed-state** · bit\
phc-start-armed.out → phc-start-ready-low.in0\
phc-start-safe-state AND phc-request-rise

**phc-start-ready-low-state** · bit\
phc-start-ready-low.out → phc-fresh-start.in0\
phc-start-armed-state AND phc-motion-ready-low

**phc-start-safe-state** · bit\
phc-start-safe.out → phc-start-armed.in0\
phc-cut-permitted-state AND phc-clear-state

**phc-startup-inhibit-state** · bit\
phc-startup-inhibit.out → phc-feed-inhibit-a.in0\
phc-cycle-active AND phc-not-ready-established-state

**phc-startup-timeout** · bit\
phc-startup-timer.out → phc-fault-or-1.in1, log-phc-startup-timeout.set\
30 s continuous startup wait trips.

**phc-startup-wait-state** · bit\
phc-startup-wait.out → phc-startup-timer.in\
phc-cycle-start AND phc-motion-ready-low

**phc-unpaused** · bit\
phc-not-paused.out → phc-cycle-start-gate.in1\
Inverse of phc-program-paused

**phc-valid-cut-condition** · bit\
phc-cut-valid.out → phc-auto-hold-set.in1, phc-auto-release-qualified.in1, phc-manual-hold-output.in1, phc-auto-hold-output.in1, phc-not-cut-valid.in\
phc-cut-valid-a-state AND phc-reference-valid

**phc-valid-retract-a-state** · bit\
phc-valid-retract-a.out → phc-valid-retract.in0\
job-retracted AND phc-retract-low-seen

**ready-count** · s32\
ready-meter.count → mesav2.ready-count\
Session edge count of job-ready. Statistics only.

**request-count** · s32\
request-meter.count → mesav2.request-count\
Session edge count of phc-cycle-start-request. Statistics only.

**return-count** · s32\
return-meter.count → mesav2.return-count\
Session edge count of phc-retract-confirmed. Statistics only.

**return-reset-state** · bit\
return-reset.or → phc-retract-confirmed-latch.reset\
phc-fresh-start-pulse OR phc-arm-set-pulse OR torch-accepted

**seen-mode-fault** · bit\
log-mode-trip-seen.out → mesav2.mode-trip-seen\
mode-fault observed since last accepted arm. History only.

**seen-phc-bad-cut-reference** · bit\
log-invalid-feed-seen.out → mesav2.invalid-feed-seen\
phc-bad-cut-reference observed since last accepted arm. History only.

**seen-phc-communication-fault** · bit\
log-comm-seen.out → mesav2.comm-seen\
phc-communication-fault observed since last accepted arm. History only.

**seen-phc-error-raw** · bit\
log-error-seen.out → mesav2.error-seen\
phc-error-raw observed since last accepted arm. History only.

**seen-phc-invalid-start-fault** · bit\
log-start-rejected.out → mesav2.start-rejected\
phc-invalid-start-fault observed since last accepted arm. History only.

**seen-phc-pause-fault** · bit\
log-pause-seen.out → mesav2.pause-seen\
phc-pause-fault observed since last accepted arm. History only.

**seen-phc-ready-loss** · bit\
log-phc-ready-loss.out → mesav2.phc-ready-loss\
phc-ready-loss observed since last accepted arm. History only.

**seen-phc-retract-timeout** · bit\
log-phc-retract-timeout.out → mesav2.phc-retract-timeout\
phc-retract-timeout observed since last accepted arm. History only.

**seen-phc-startup-timeout** · bit\
log-phc-startup-timeout.out → mesav2.phc-startup-timeout\
phc-startup-timeout observed since last accepted arm. History only.

**sim-cycle-start-off** · bit\
sim-not-cycle-start.out → sim-retract-a.in1\
Inverse of phc-cycle-start

**sim-missing-ready-request** · bit\
mesav2.sim-missing-ready → sim-not-missing-ready.in\
Normally off. Block startup when selected.

**sim-missing-retract-request** · bit\
mesav2.sim-missing-retract → sim-not-missing-retract.in\
Normally off. Block retraction when selected.

**sim-ready-allowed** · bit\
sim-not-missing-ready.out → sim-startup-enabled.in1\
Inverse of sim-missing-ready-request

**sim-ready-before-loss** · bit\
sim-ready-stuck.out → sim-ready-output.in0\
sim-startup-finished OR sim-stuck-ready

**sim-ready-loss** · bit\
mesav2.sim-ready-loss → sim-not-ready-loss.in\
Normally off. Force Ready low for loss test.

**sim-ready-not-lost** · bit\
sim-not-ready-loss.out → sim-ready-output.in1\
Inverse of sim-ready-loss

**sim-retract-a-state** · bit\
sim-retract-a.out → sim-retract-b.in0\
sim-unretracted AND sim-cycle-start-off

**sim-retract-allowed** · bit\
sim-not-missing-retract.out → sim-retract-enabled.in1\
Inverse of sim-missing-retract-request

**sim-retract-b-state** · bit\
sim-retract-b.out → sim-retract-enabled.in0\
sim-retract-a-state AND phc-interlock

**sim-retract-delay** · float\
mesav2.sim-retract-delay → sim-retract-timer.on-delay\
Retract delay in seconds. Missing retract suppresses it.

**sim-retract-enabled-state** · bit\
sim-retract-enabled.out → sim-retract-timer.in\
sim-retract-b-state AND sim-retract-allowed

**sim-retract-finished** · bit\
sim-retract-timer.out → sim-unretracted-latch.reset\
Delay elapsed with interlock and retract enabled. Clears unretracted.

**sim-retracted-state** · bit\
sim-not-unretracted.out → sim-retract-stuck.in0\
Inverse of sim-unretracted

**sim-startup-a-state** · bit\
sim-startup-a.out → sim-startup-enabled.in0\
phc-cycle-start AND phc-interlock

**sim-startup-delay** · float\
mesav2.sim-startup-delay → sim-startup-timer.on-delay\
Ready delay in seconds. Missing Ready suppresses it.

**sim-startup-enabled-state** · bit\
sim-startup-enabled.out → sim-startup-timer.in\
sim-startup-a-state AND sim-ready-allowed

**sim-startup-finished** · bit\
sim-startup-timer.out → sim-ready-stuck.in0\
Delay elapsed with startup enabled. Loss mask can still deny Ready.

**sim-stuck-ready** · bit\
mesav2.sim-stuck-ready → sim-ready-stuck.in1\
Normally off. Force Ready high before loss mask.

**sim-stuck-retract** · bit\
mesav2.sim-stuck-retract → sim-retract-stuck.in1\
Normally off. Force stale high.

**sim-unretracted** · bit\
sim-unretracted-latch.out → sim-retract-a.in0, sim-not-unretracted.in\
Set by CycleStart. Only a completed simulated retract resets it.

**tool-change-loop** · bit\
iocontrol.0.tool-change → iocontrol.0.tool-changed\
Acknowledges virtual change. No motion or hardware.

**tool-prepare-loop** · bit\
iocontrol.0.tool-prepare → iocontrol.0.tool-prepared\
Acknowledges virtual tool preparation. No physical changer.

**torch-accepted** · bit\
torch-accept.and → torch-latch.set, return-reset.in-02\
torch-rise AND phc-idle-clear AND phc-request-low AND phc-not-armed-state AND phc-interlock AND gui-alive AND phc-error-clear

**torch-disable** · bit\
mesav2.torch-disable → torch-reset.in-02\
Disable request. Live interruption trips the frozen mode.

**torch-enabled** · bit\
torch-latch.out → job-mode.data, mode-permit.in-00, live-permit.in-01, mesav2.torch-enabled\
Explicit enable accepted while idle and disarmed. Trips and completed jobs clear.

**torch-off** · bit\
torch-latch.out-not → dry-permit.in-03\
Inverse of torch-enabled

**torch-request** · bit\
mesav2.torch-request → torch-edge.in\
Deliberate enable pulse only. Never a start.

**torch-reset-state** · bit\
torch-reset.or → torch-latch.reset\
phc-armed-reset-state OR phc-idle-rise OR torch-disable OR gui-stale

**torch-rise** · bit\
torch-edge.out → torch-accept.in-00\
Rising pulse of torch-request

**x-home-neg-limit** · bit\
hm2_7i97.0.inmux.00.input-00-not → joint.0.neg-lim-sw-in, joint.0.home-sw-in\
Inverted NC switch. Assertion limits travel, negative also signals home.

**x-home-pos-limit-fault** · bit\
x-home-pos-limit-gate.and → joint.0.amp-fault-in\
x-pos-limit AND x-homing

**x-homing** · bit\
joint.0.homing → x-home-pos-limit-gate.in-01\
Homing active. Positive limit now drives amp fault.

**x-pos-limit** · bit\
hm2_7i97.0.inmux.00.input-01-not → joint.0.pos-lim-sw-in, x-home-pos-limit-gate.in-00\
Inverted NC switch. Assertion limits travel, negative also signals home.

**y-home-neg-limit** · bit\
hm2_7i97.0.inmux.00.input-02-not → joint.1.neg-lim-sw-in, joint.1.home-sw-in\
Inverted NC switch. Assertion limits travel, negative also signals home.

**y-home-pos-limit-fault** · bit\
y-home-pos-limit-gate.and → joint.1.amp-fault-in\
y-pos-limit AND y-homing

**y-homing** · bit\
joint.1.homing → y-home-pos-limit-gate.in-01\
Homing active. Positive limit now drives amp fault.

**y-pos-limit** · bit\
hm2_7i97.0.inmux.00.input-03-not → joint.1.pos-lim-sw-in, y-home-pos-limit-gate.in-00\
Inverted NC switch. Assertion limits travel, negative also signals home.
