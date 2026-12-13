# Simulation

From the configuration folder with no other LinuxCNC session running, use

```
linuxcnc simulation.ini
```

Confirm SIMULATION. Home assigns zero without physical travel. Native trivkins motion uses commanded position loopback. No actual encoder, tuning, switch, network, plasma, arc voltage, thermal process or lifter physics is being tested.

## Virtual PHC

For these tests enable the torch deliberately in simulation before arming. The default dry path uses separate timers and leaves simulated physical CycleStart off. CycleStart with Interlock starts a timer. Ready rises at expiry unless suppressed. After CycleStart drops, the simulated torch must have permission and complete another timer before retract returns. Opening Interlock while unretracted prevents completion. Startup and retract defaults are each 1 s. Adjust them on SIMULATION within 0–29 s and 0–9 s respectively.

- **Error** drives raw Error. During a cut expect abort with retained Interlock.
- **Ready Loss** masks Ready. Apply after established motion to test loss.
- **Missing Ready** prevents startup. Enable before start and wait for the 30 s timeout.
- **Missing Retract** prevents completion. Expect recovery after 10 s.
- **Stuck Ready** forces a high before the next request. No valid start should follow.
- **Stuck Retract** forces high. A high without a low in the retract window must fail.

The status panel echoes raw feedback and logical outputs. Change one cause at a time. Clear it and check that the program remains stopped. See [PHC Interface](phc-interface.md) before acknowledgement or another start.

## Repeatable checks

Use an unused test X display and the system Python. The following suites copy the simulation into a temporary folder with fresh work parameters. They issue real LinuxCNC commands to that simulated controller. Do not interact with it during tests.

```
for suite in boundaries torch dryfaults framing single shapes stats history recovery freecad campreview camduplicates cam camabort camfaults
do
    /usr/bin/python3 tests/run_simulation.py "$suite" || exit 1
done
/usr/bin/python3 tests/run_simulation.py controls
/usr/bin/python3 tests/run_simulation.py faults
/usr/bin/python3 tests/run_simulation.py limits
/usr/bin/python3 tests/run_simulation.py examples
/usr/bin/python3 tests/run_geometry_regression.py
```

For [CAM Postprocessors](cam-postprocessors.md), campreview checks all examples and samples arc and line motion against the graphics. The freecad suite runs all 100 contours of the native 10×5 CAM array, checking bounds, simulated output pulses, the PHC handshake and the endpoint. The camduplicates suite checks eight complete cycles and the final position of a SheetCam 2×2 duplicate array. The cam suite compares the SheetCam export and Fusion callback job with a shifted G54, checks dry and enabled starts, then exercises feed changes. The camabort suite forces the active interpreter branches with shorter waits in disposable files. The camfaults suite uses the posted waits with the normal HAL timers. Recovery remains restricted to internal jobs.

For a failure record the exact job, offsets, nominal speed, injection, elapsed time, motion line, first diagnostic and HAL status. Compare the same job in fresh simulation. Never troubleshoot by forcing production outputs.
