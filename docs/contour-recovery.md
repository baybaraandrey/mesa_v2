# Recover an interrupted contour

**Simulation only.** Use this workflow to prepare a new program after stopping a generated job. First inspect the part, remaining scrap, supports, plate position and proposed approach. An interrupted contour may already have been cut in part. Repeating a lead or piercing near a kerf needs process review.

## Establish a safe stop

1. Use **CYCLE STOP**. Verify idle, CycleStart off, Ready low, Error clear, Interlock valid, adequate retraction and no arc. Resolve any [PHC fault or clearance warning](phc-interface.md). Acknowledging clearance cannot move the lifter.
2. Verify position, home, original work offsets, original file, [material](materials.md) and nominal feed. Keep the torch disabled. If a corrected fault is still latched, deliberately RESET / ARM while disabled to acknowledge it, then **DISARM**. The preparation step requires disarmed status.
3. Open **RECOVERY** on MAIN or **JOBS**. Completed sequences are unavailable. Inspect the interrupted and pending contour numbers. Choose the first complete contour to include. Choosing a later contour skips earlier ones. Check any skipped work independently.
4. Press **PREPARE + PREVIEW**. The original remains intact. A new temporary program starts at the chosen lead and includes every subsequent contour in order. This step issues no motion, arm or torch command.
5. Confirm **WITHIN LIMITS**, path, approach, profile, FEED and RAPID. The original material preset is reapplied when loading. Verify manual overrides again. Check the mode. Use **RESET / ARM** followed by **CYCLE START** deliberately. A dry recovery remains a simulation. A successful dry run does not enable the torch.

At Start the program sets metric absolute XY, G17, incremental I/J, G94, G40, G49, G80, G61, fixture, M48 and nominal F. A rapid reaches the start with CycleStart off. Every contour then requires the full Ready and return handshake. There is no resume or arbitrary line entry.

## When recovery is blocked

- Only the most recent interrupted run of a job created by this running screen has trusted geometry. Keep the source loaded. Starting another job replaces that record. Saved files reopened later, external CAM, missing files and edits cannot supply trusted restart data.
- A changed hash, coordinate system, origin, nominal speed or active material blocks recovery. Restore and independently verify the setup. A rehome does not prove the plate stayed in place.
- Rotation, G52/G92, XY tool offsets, active cutter compensation, unverified paths, unsafe feedback, unresolved faults and ambiguous progress are unsupported. A file containing M64/M65 or numbered comments alone never qualifies.
- Preview and execution each require bounds validation. A rejected recovery cannot be made safe by ignoring a warning. Inspect the source or regenerate a complete verified job.

Simulate three bolt holes and interrupt the second during feed. Expect completed, interrupted and pending states. Prepare from 2 and confirm the first approach is to hole 2, then 3. Repeat in dry mode and watch the physical-equivalent output remain low. Physical recovery stays disabled until independent ignition isolation, arc absence, clearance, material retention, registration, restart process and all [commissioning gates](commissioning.md) are proven.
