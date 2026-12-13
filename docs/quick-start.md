# Quick Start

**Use the simulator only.** The physical machine has no verified enable chain. For a first run, use the small square in [Examples](examples.md).

## Establish machine position

1. From the Mesa V2 folder run `linuxcnc simulation.ini`. Check **SIMULATION** on the bottom bar.
2. Confirm the simulated workspace is clear. Press **RESET E-STOP**, then **POWER**. Interlock should light.
3. Press **HOME ALL**. Wait for **HOMED YES**. Simulation sets the current position as home without switch travel.
4. On MAIN choose a JOG speed, CONTINUOUS or a step, and X/Y direction. Position the virtual torch over the desired plate origin.
5. Confirm the WCS and offsets. At rest, press **ZERO XY**. Both work readings become zero. Machine position in the graphics stays unchanged.

## Prepare the job

6. Press **LOAD**, choose `runtime_smoke.ngc`, then **FIT**. Check the listing, orientation and machine extents. This square spans work X100–120 and Y100–120 mm. Allow for the origin shift and all rapids.
7. Check WITHIN LIMITS. Use FRAME while disarmed and torch disabled to trace the overall rectangle, if needed. In MATERIALS enter **3000 mm/min** as NOMINAL PROGRAM FEED for this file. Press **SELECT NONE** for 100% or select a verified profile. Check FEED and RAPID on MAIN.
8. Simulation requires no hardware. For a future commissioned system, verify consumables, current and gas at the source and height, delay and voltage settings on the PHC against approved process data. Never transfer example settings directly.

## Run and finish

9. Leave TORCH DISABLED for a dry run. For the simulated PHC handshake tap TORCH DISABLED while disarmed to enable it. Check [Bounds and Torch](job-safety.md). Check clearance, Error off and Motion Ready low. Press **RESET / ARM**. Confirm Cut permitted. Arming by itself must leave CycleStart off.
10. Press **CYCLE START**. Expect positioning, Ready, a square and return confirmation. Physical-equivalent CycleStart stays off in dry mode. Check JOBS for the selected feedback. Wait for idle. The job disarms on completion.
11. For an interruption follow [Recovery](phc-interface.md). Do not continue a partially cut job blindly.
12. Once idle and clear, turn POWER off, assert E-STOP and close the screen. Follow the site's isolation procedure on any physical equipment.
