# HAL Reference

[Signal directory](hal-signals.md) gives each type, producer and consumers from the adapters and shared coordinator. Simulation and hardware columns are mutually exclusive. Use FIND NEXT for exact names.

## Observe the running simulator

```
halcmd show pin
halcmd show sig
halcmd show param
halcmd show funct
halcmd show thread
halcmd show sig 'phc-*'
halcmd show pin 'halui.feed-override.*'
halcmd show pin motion.current-vel
```

Pins identify component directions and values. Signals join pins. Parameters include tuning and edge configuration. Functions list loaded work. Thread order defines which sample a gate sees. Compare `motion-command-handler`, virtual inputs, permission and fault gates, latch updates, holds, inhibits and `motion-controller`. Native hardware inserts read and limit guards at the head, PID and write at the tail.

- **HAL Show** from DIAGNOSTICS displays the tree. Watch phc-interlock, phc-armed, phc-cycle-start-request, phc-cycle-start, phc-motion-ready-raw and phc-motion-ready-valid. Expand phc-retraction-pending-state, phc-retract-low-seen and phc-retract-confirmed for the return stroke.
- **HAL Meter** shows one selected signal. Compare halui.feed-override.value (scale) with FEED. Compare phc-current-velocity and phc-reference-velocity in mm/s against the mm/min display. M49 can leave the stored scale unchanged.
- **Halscope** samples the servo thread. With adequate sample depth, trigger on CycleStart rising for startup or falling for retract. Plot raw and qualified feedback, phc-feed-inhibit, phc-fault-latched and phc-recovery-required. For corners use phc-current-velocity, the two velocity thresholds, phc-auto-corner-hold and phc-corner-hold. Use finer time resolution for the 100 ms release.
- Use observation mode only. Altering nets or forcing a pin can bypass a protection.

## Native components

and2 requires both inputs. or2 accepts either. not inverts a bit. edge converts a rising request into a one-sample event. flipflop remembers set until reset and gives reset priority. timedelay qualifies a continuous condition. scale multiplies velocity. comp compares its second input against its first with hysteresis. Hardware logic implements the positive-limit AND gates and pid closes the two analog position loops. See `man 9 flipflop`, `man 9 edge`, `man 9 motion` and `man 9 hm2_eth` on the controller.

## Expected states

While enabled and idle, permission can be true without arming. During startup and retract, program feed is inhibited. Only active-cycle and unresolved-clearance states block manual jogging through the PHC gates. A process trip sets fault, removes arm, inhibits programmed motion and asserts HALUI abort while the program remains active. Hard loss drops permission as well. Raw values describe inputs only. See [timing and recovery](phc-interface.md).

## Torch, handshake selection and observation

- Watch torch-enabled and job-mode.out (live-job). A fresh accepted arm freezes the path. The complementary output is dry-job. Use [Bounds and Torch](job-safety.md) for the gate conditions.
- gui-watch is a retriggerable oneshot. Losing gui-alive removes both permissions. A mode trip during an armed run aborts it. The screen cannot replace an independent safety circuit.
- Compare dry-ready with phc-motion-ready-valid, and dry-retracted with live-retracted. The latter still requires fresh low then high qualification. job-ready supplies motion.digital-in-00. phc-retract-confirmed supplies motion.digital-in-02. Error always uses the raw input.
- Three updown instances count rising request, selected Ready and confirmed return edges. Diagnostic flipflops retain short causes on seen-* nets until the next valid arm. These readers never feed a permission, hold, abort or movement output. See [Jobs and History](job-monitor.md).
