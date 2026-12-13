# Troubleshooting

Stop the job and verify clearance first. Keep plasma inhibited. Record the first error and the exact state before resetting anything.

## Startup and controls

- **No startup** — check for another LinuxCNC session, terminal errors, required Debian LinuxCNC packages, X and OpenGL. Never remove a live controller lock.
- **HAL pin or function error** — inspect the first rejected line. Match driver, firmware, component names and servo order using [HAL Reference](hal-reference.md). A missing hm2 pin during simulation means the wrong adapter was loaded.
- **Screen fails** — check the handler traceback, QtVCP search directory, UI custom widgets and installed PyQt5. For profile errors preserve the JSON before repair.
- **Cannot enable** — check software E-stop, motion-enabled and communication signals. Production enable is intentionally held false. Escalate hardware safety issues to commissioning personnel.
- **Cannot home** — wait for idle, check recovery and limit/home indication. On hardware isolate energy before examining NC contacts or direction. Never bypass a limit.
- **Jog unavailable** — check machine state, mode, cycle, pending recovery and direction limits. If the direction is wrong, stop immediately. Verify command and feedback signs with qualified personnel before another test.

## Job and coordinates

- **Wrong speed** — inspect FEED versus RAPID and JOG. OFF indicates M49/M50 P0. Compare modal F, nominal feed, units and actual speed on a long G1. Check acceleration, inhibit and material clamping.
- **Work position unchanged** — compare preview machine overlay against work DRO. Check active WCS, rotation, G52/G92, MDI completion, homing, limits and Error. Check for another fixture selected by the job.
- **Preview stale or blank** — verify loaded file and nonzero extents. Use XY and FIT. Confirm mode returned from Touch Off. After external edits use RELOAD while idle. If preview and status disagree, do not run.
- **CycleStart absent** — check positive nominal speed, Cut permitted, Idle, Error, low initial Ready, request edge and a resolved previous cycle. Never hold a request through reset.

## Process and network

- **No Ready** — check startup delay and injection first. On hardware check PHC diagnostics, process setup and isolated input path. A timeout must stop the job.
- **Hold stays on** — inspect manual toggle, P1 and automatic indicator. Compare actual speed with nominal and allow 100 ms above 95%. A slow override can keep hold active.
- **Interlock opens** — check Machine ON, emergency chain, communication and watchdog. A PHC Error alone should leave permission on.
- **No retract** — confirm request off and Interlock available. Check for low then high, stuck input, lifter obstruction or PHC fault. Do not jog to clear uncertainty.
- **PHC Error or restart blocked** — read the PHC error display. Clear the cause. Check physical clearance and recovery, then deliberately reset. Arming does not execute a program.
- **Mesa loss** — secure the machine independently. Inspect driver logs, link, IP, packet errors and watchdog. Do not depend on a final network output write after a link loss.

```
linuxcnc --version
halcmd show thread
halcmd show sig 'phc-*'
halcmd show pin 'motion.*'
halcmd show pin 'hm2_*'
```

In an already commissioned system compare requested software state, logical driver pins and independently measured electrical state. A simulator failure suggests software or configuration. A physical-only discrepancy still needs electrical, firmware and timing evidence.

## Power cycling in simulation

An interruption test can report an external-offset limit on re-enable. In the dry fault suite the motion.eoffset-limited bit was set, motion.eoffset-active was false and axis.x.eoffset and axis.y.eoffset both measured zero. The simulation homes on the lower travel boundary. The [LinuxCNC 2.9.4 teleop check](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.4/src/emc/motion/axis.c#L576-L623) includes equality at that boundary, even with zero external offset. The [motion controller](https://github.com/LinuxCNC/linuxcnc/blob/v2.9.4/src/emc/motion/control.c#L834-L841) reports the stored limit flag on enable.

Record actual position, homing status, limits and offset pins before proceeding. Check both the external offsets and work offsets. Investigate any unexpected result, especially on physical equipment. Never suppress the message or widen a limit as a workaround.
