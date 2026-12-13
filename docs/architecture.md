# Architecture

## Physical path • commissioning blocked

```
QtVCP operator controls and native preview
              ↓ commands   ↑ status
LinuxCNC task / RS274 interpreter
              ↓ trajectory and digital I/O
motion controller ↔ shared PHC gates
      ↓ feedback ↑        ↕
Mesa 7i97T Ethernet / HostMot2
      ↕                   ↕
XY drives / encoders   Sensor PHC
                       ↕ lifter and arc interface
                       Kjellberg source
```

LinuxCNC plans XY, applies work offsets and speed overrides, enforces limits and synchronizes program I/O. The PHC performs sensing, torch height, pierce timing, ignition coordination and retraction. The source provides the plasma process. Control wiring between these units still needs verification.

## Simulation

```
Same screen → task → XY motion → motor command
                       ↑          │
                       └ feedback ┘
 shared PHC ↔ delay gates and virtual inputs
```

## Load and execution order

1. The INI selects trivkins XY, two joints, native motion, HALUI and a 1 ms servo period. `hal/motion.hal` defines the controller contract.
2. `sim_motion.hal` loops commanded positions to feedback and supplies the virtual E-stop loop. `hardware.hal` prepares Ethernet, two PID loops, home/limit inputs and a disabled external enable input.
3. `hal/phc.hal` instantiates native gates, edges, comparators, gains, timers and latches. No custom realtime component is needed.
4. `sim_phc.hal` inserts virtual feedback after motion-command-handler. Alternatively `phc_io_mesa.hal` inserts hardware reads and home protection before it, then PID calculations and hardware write after motion-controller. Permission, request qualification, fault logic, latches, anti-dive and inhibits run in that order before motion-controller. Some outputs intentionally use the previous latch sample.
5. QtVCP creates pins. `postgui.hal` connects the screen. Only simulation loads `sim_postgui.hal` for injection. The 100 ms display timer toggles a heartbeat. A native HAL watchdog independently removes job permission on loss. The timer cannot authorize physical ignition by itself. HALUI reports task status from userspace and is asynchronous.

## Change locations

Change the UI, QSS or handlers in `qtvcp/screens/mesav2`. Keep safety and sequencing out of Python. Edit shared policy in `hal/phc.hal`, connectors in the relevant adapter and motion settings in the relevant INI. Update this manual, the HAL signal list and tests together.

The modes use separate parameter files, MDI histories, tool tables, logs and profile stores. G-code and documentation are shared. Simulation has no Mesa driver. Production has no simulation input wiring. See [Mesa Wiring](mesa-wiring.md).
