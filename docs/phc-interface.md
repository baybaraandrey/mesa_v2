# PHC Interface

**Interlock permits PHC operation. CycleStart requests a cut.** Keep these signals distinct. Removing Interlock can prevent powered retraction.

## What the controller sees

For the separate virtual handshake see [Bounds and Torch](job-safety.md). The physical sequence below applies with the torch enabled. Logical 1 means asserted throughout V2. Verify electrical polarity independently using [Mesa Wiring](mesa-wiring.md).

| Signal | Direction at CNC | Asserted meaning |
|---|---|---|
| Interlock | Out | PHC permission |
| CycleStart | Out | Begin or maintain process |
| CornerHold | Out | Freeze automatic voltage control |
| Motion Ready | In | PHC releases cut motion |
| Error | In | PHC reports a process fault |
| Retract Complete | In | Selected retract height reached |

Sensor PHC 806150 pp. 30–32 describes these functions. The PHC handles sensing, ignition sequence, pierce delay and retraction. Verify internal pierce timing and SW6 Error selection. The gates, timeouts and reset policy below belong to Mesa V2. Timing sketches show logical order, without guaranteed response times.

## Normal completion

```
phase      idle  sense  cut  retract  clear
Interlock   1      1     1      1       1
CycleStart  0      1     1      0       0
Ready       0      0     1      0       0
Retract     1      0     0      0       1
P2 valid    *      0     0      0       1
XY          G0    wait   G1    wait    G0
```

The initial raw retract level shown is the simulator's. P2 may hold the last successful confirmation until a fresh accepted request. Arm needs idle, Interlock, request low, Error clear, valid speed and resolved clearance. A new request needs Ready low. Ready is accepted only with CycleStart. A low sample of Retract at or after request removal must precede a high. The next contour can start without another reset. The transition to program idle disarms.

## Interruption and recovery

```
Pause during cut
  Pause → HALUI paused → CycleStart off
  fault → abort → wait for clearance
  Interlock stays on

Process fault
  Error or Ready loss → fault + disarm
  CycleStart off → abort → PHC retract
  Interlock stays on while permitted

Emergency stop
  enabled 1 → 0   Interlock 1 → 0
  CycleStart off → clearance unresolved
  restore permission → no restart

Missing Motion Ready
  start → Ready 0 → hold XY up to 30 s
  timeout → trip → abort → check clear

Missing Retract Complete
  stop → no fresh high → hold up to 10 s
  timeout → trip → recovery blocks jog
```

CYCLE STOP requests native Abort. The abort subroutine removes P0 and P1. An active cycle still present after 250 ms of HALUI idle trips the stop watchdog. A fast completed retract can clear the cycle sooner. HALUI status and abort requests are asynchronous. A hard shutdown, Machine OFF or communication trip also disarms. No automatic retry is provided.

Correct the cause. Verify actual clearance before any movement. A qualified return can resolve pending clearance. After loss of permission the previous cycle is discarded and recovery may require manual verification. Only then use TORCH CLEAR ACKNOWLEDGE while enabled, idle and request low. It clears recovery only. Check the part, fixture and program, then deliberately RESET / ARM and start a new job. Idle safe jogging remains possible with a process fault if clearance is resolved.

## Anti-dive

After Ready, a valid cut below 90% of nominal sets automatic CornerHold. Release requires more than 95% for 100 ms continuously. The GUI toggle and program P1 are ORed with automatic hold. Manual release cannot cancel automatic protection. Invalid reference disarms and trips an active cycle. Idle and inactive cuts do not drive hold. [Materials](materials.md) defines the reference.
