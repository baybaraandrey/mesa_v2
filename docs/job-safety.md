# Check the job and select the torch mode

## Bounds on MAIN

The strip under the preview reports overall machine X/Y travel extents in mm, including programmed rapid targets, leads and cutting moves. It excludes the approach from the current machine position. A straight approach between two inside points remains in the rectangular travel envelope. Check the real plate, fixtures, clamps, obstructions and overtravel margin independently.

The native preview interpreter supplies transformed coordinates. The screen also includes initial rapid targets omitted by the graphics segment list and cardinal arc tangencies between rendered vertices. It uses the active fixture, G52/G92 and rotation in the preview's own temporary parameters. LinuxCNC soft limits remain authoritative.

- **WITHIN LIMITS** permits further preparation. It does not verify the process, physical clearance or G-code safety.
- **OUT OF BOUNDS** gives the affected axis and excess. Reposition at rest or correct CAM. Never bypass a limit.
- **UNVERIFIED** prevents Run and Frame. Use a standalone static XY job with explicit G20/G21 and G90, first G0 or G1 containing X and Y, G17 arcs and explicit I/J mode. Use the approved wait/abort blocks. Unsupported expressions, subroutines, hidden preview moves, compensation, incremental endpoint moves and missing files are unsuitable. Reload after editing. Confirm the preview after selecting another fixture or changing offsets. Select the matching fixture before preview. Files that switch to another fixture are unverified. Test all four edges using the boundaries suite. Before release, verify the configured travel, home reference, offset signs and arc extrema independently on the table.

## Torch mode

Torch permission starts OFF and is never saved. Check mode on MAIN before RESET / ARM. Disarm first to select another mode. Normal job end, an interrupted process, lost permission and the GUI watchdog remove the enable. Re-enable deliberately for the next cut. No enable command starts a job. DRY LOCKED means a dry permissive is missing. CHECK PHC means the fault or clearance indication needs attention. Verify motion has actually stopped before intervening.

1. For dry run leave **TORCH DISABLED • DRY RUN**. Verify clear travel, physical ignition isolation and the raw Retract indication. In V2 this is available in simulation only.
2. For a simulated PHC cycle, tap the torch button while idle and disarmed. Confirm **TORCH ENABLED • CUT**. Check Error clear, Ready low and clearance before starting.
3. Check the remembered nominal feed against the job and select material if needed. Press **RESET / ARM** to freeze the selected feedback path, then **CYCLE START**. Use DISARM at rest to cancel arming. Neither selects a new mode.
4. Disabling a live torch is an interruption. Expect stop, disarm and fault. Do not expect a switch to dry motion. Clear the cause and follow [recovery checks](phc-interface.md).

## Shared HAL

```
M64 P0 → qualified logical request
  CUT + live permission → CycleStart
    raw Ready × CycleStart → P0
    qualified physical retract → P2
  DRY + isolation + clearance → no CycleStart
    sustained logical request 150 ms → P0
    pending return 150 ms → P2 latch
M66 P1 always reads real adapter Error
```

The job-mode latch samples the enabled state at arm. The physical output requires live-job, torch-enabled, gui-alive and phc-logical-start. Real CornerHold uses physical-equivalent CycleStart only. The dry path requires dry-job, torch-off, gui-alive, dry-isolated, raw retract high and raw Ready low. Invalid mode trips an armed job. A retriggerable 1.5 s HAL oneshot monitors the GUI heartbeat. A timeout removes permission independently of the display. This timeout is not a rated safety function.

Dry timer outputs drop immediately with their conditions. P2 confirmation resets on a new arm, torch enable or accepted start. Watch dry-cycle-start, dry-ready, dry-retracted and job-ready separately from raw feedback. If a dry run will not arm, check dry-permission, raw signals, fault, home and the nominal reference. Test the same two contours in each mode and compare the HAL outputs.

## Physical release

The physical adapter fixes dry-isolated false. Its CycleStart output cannot establish ignition isolation. The PHC can also initiate activity locally. A competent commissioning team must verify independent prevention of ignition including front-panel actions, monitored feedback and actual torch clearance, loss of communications and hard emergency shutdown. Production enable remains locked out. See [Commissioning](commissioning.md).

## FRAME

With the job validated, stop motion, home, disarm and disable the torch. Verify the plate, clamps, safe clearance, initial diagonal approach and independent ignition isolation. FRAME is available only in simulation. It does not lower or raise the torch.

Select FRAME to see the overall rectangle and review feed in mm/min (initially 1500, session only). OK moves immediately. Native MDI calls mesa_frame with G53 machine coordinates, G61.1 exact stops and a return to the minimum X/Y corner. The approach and sides use G1 so FEED applies. The job remains loaded. CYCLE STOP aborts. Check modal state after an abort because automatic subroutine restoration requires a normal return.

Test with the smoke square after ZERO XY. Check the endpoints and verify CycleStart stays off. A disabled control requires checking the bounds message, idle and homed status, clearance, feed and torch/arm state. The physical release gates above also apply to framing.
