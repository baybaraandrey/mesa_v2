# JOBS • Statistics and history

Use **JOBS** to check a plan and monitor a running or interrupted program. The machine controls stay in the middle. An em dash means the screen cannot establish a value.

## Read the estimate

The program name and XY envelope describe the preview. Feed distance estimates cutting distance for jobs where all G1/G2/G3 moves are cutting moves. It includes leads and any other feed travel. Rapid distance includes the straight approach from the current position. The native preview supplies the lines and arc segments. Cycle estimates count standalone M64 P0 requests in the supported static format.

Approximate total time uses the preview feed rates, native FEED including a selected material preset, RAPID, configured speed ceiling and predicted delays. Simulation uses the two SIMULATION delays in live mode or 0.15 s per dry handshake stage. Live hardware delay has no verified estimate. An implicit approach, unsupported code or a zero multiplier can make estimates unavailable.

Elapsed, rapid and Ready plus feed motion times use a monotonic clock, sampled about every 100 ms. The latter approximates cutting motion only while the selected feedback is Ready. Progress estimates distance traveled from sampled velocity. The remaining time scales the starting estimate by the remaining path fraction. Acceleration, exact stops, later override changes, dwell, short moves and feedback timing can produce substantial differences. An interruption suppresses progress. After a stop the preview estimates a new run from the current position. Recorded times describe the last run of the displayed file.

Three native HAL counters observe request, qualified Ready and confirmed return edges every servo period. A completed sequence requires all three in a run without a prior observed interruption. A later clearance return cannot complete an aborted contour. The contour number requires a generated job or a verified Mesa XY post. [Recovery](contour-recovery.md) skips every requested contour, including a partially cut one. DRY feedback is synthetic. Even LIVE Ready establishes controller readiness only. Inspect the work to verify piercing and cut quality.

Test with runtime_smoke.ngc. Expect 80 mm of feed, one request and one completed sequence. Stop during the next feed and verify zero completed sequences. Compare elapsed time independently. Before physical use verify real feedback timing and calibrate estimates against representative jobs.

## HISTORY

At right use **All events**, **INFO** or **ERROR**. Each row has local time, severity, environment and event. SIM LIVE uses the simulated PHC adapter. SIM DRY uses the separate virtual handshake. MACHINE is reserved for physical installations. The mode describes permission or the associated cycle. A logged start is a request. Check physical outputs independently.

**EXPORT VIEW** saves the displayed rows to a new text file. Choose a fresh filename. Up to 500 recent entries appear. Restart reads the current file. Older records rotate in logs/simulation.log or logs/machine.log with three backups and a 512 KiB target per file. Rotation removes older entries automatically. No clear button is provided so an accidental press cannot erase evidence.

The logging worker writes queued events outside HAL. A write error or full queue shows WRITE ERROR. Check free space and directory permissions, then export the visible rows. A crash can lose queued records or the shutdown entry. The screen samples transitions, so closely spaced events can share a timestamp or be missed. Event ordering within one sample is approximate. Check the [signal directory](hal-signals.md) and Halscope for servo timing.

Test by injecting Ready Loss after simulated feed begins. Expect a single reason, release and abort with no automatic restart. Correct the cause and check acknowledgement. During commissioning compare timestamps against independent observations and verify separate writable logs. Never rely on history to protect motion or prove clearance.
