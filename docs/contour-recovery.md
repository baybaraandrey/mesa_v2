# Recover at the next whole contour

**Simulation only.** If the program stops during contour 2, **RECOVERY** loads contour 3 and everything after it. Contour 2 stays unfinished. If the stop happens between contours 2 and 3, recovery also starts at 3.

1. Check the cause of the error or pause. Wait for the program to stop and the torch to clear. Resolve any [PHC fault or clearance warning](phc-interface.md). Inspect the unfinished cut, loose pieces, plate position and approach. A missing inner cut may make the next outer cut unsuitable.
2. Restore the original torch mode, then press **RESET / ARM**. Torch Enable can drop after an interruption. Re-enable it deliberately before arming if the interrupted simulation used it.
3. Press **RECOVERY** on MAIN. The remaining program loads directly. JOBS shows the next contour or the reason recovery is unavailable. There is no contour selection step.
4. Check the preview, **WITHIN LIMITS**, feed and clearance. Press **CYCLE START** to run the remaining contours. Recovery alone never moves the machine or starts the torch.

## How the next contour is chosen

The screen counts actual P0 request edges from the start of this run. A contour is skipped once requested, even if the stop happened while waiting for Ready. A request cannot prove a successful cut. Check all skipped work. If no contour was requested, recovery begins at the first one. Once the last contour was requested there is nothing left to load.

The original file stays unchanged. The temporary program includes the remaining approaches, full contours, Ready and return waits, and timeout guards. A second interruption uses the same rule on the remaining program. There is no automatic restart, arbitrary line entry or mid-cut resume.

## When the button is disabled

Use the current session's interrupted generated job or a supported metric G54 Mesa V2 post file, including FreeCAD. Keep the original file, work origin, nominal feed, material and mode unchanged. Recovery requires homing, idle status, clearance, rearming and verified native preview bounds. Lost reference or controller connection, ambiguous counts, unsupported files, rotation, G52/G92, XY tool offsets or compensation prevent recovery. For unsupported jobs, post a separately reviewed remaining program.

Physical recovery remains unavailable under the existing [commissioning gates](commissioning.md).
