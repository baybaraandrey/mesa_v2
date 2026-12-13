# Examples

Tap a file to inspect it in the read-only pane. Select text to copy. Execution always requires a separate MAIN load and deliberate start. Use fresh offsets and check extents first.

## Commissioning drawings

Open `nc_files/commissioning` from the program loader. File 00 moves the axes without a plasma request. Files 01–50 progress from basic shapes through brackets and curved links to complex flanges. Files 51–60 test repeated starts. Files 61–100 combine tight radii, long continuous contours and dense patterns. Each file uses the same G54 work area. Check fresh stock, origin and preview for every part. The cutting programs use 3000 mm/min with 1.5 mm kerf already included. See `docs/commissioning-parts.pdf` for the illustrated catalogue and `docs/commissioning-parts.csv` for the path limits and pierce counts.

## Position and cut

- [Basic motion](../nc_files/basic_motion.ngc) • F2000. A 400 × 300 mm XY rectangle starting at 100,100. No CycleStart output. The GUI still requires arm to run.
- [Short handshake](../nc_files/runtime_smoke.ngc) • F3000. Observe startup, a 20 mm square, queue barrier and retraction.
- [Single rectangle](../nc_files/single_contour.ngc) • F2000. One 400 mm square returning to 100,100.
- [Circle and arcs](../nc_files/circles_arcs.ngc) • F2200. Incremental I/J, full circle and opposite semicircles. Ends at 500,300.
- [Three contours](../nc_files/multiple_contours.ngc) • F1800. Each start has its own Ready and retract checks. Final position 750,100.
- [Sharp corners](../nc_files/corner_hold.ngc) • F2400. Observe Auto hold at short turns and release on long segments.
- [Feed test](../nc_files/feed_override.ngc) • F2000. Wait for the first long G1 toward X3000, change FEED after acceleration and compare Actual against [measured results](audit.md). Stop deliberately when done.

## Translated positioning

Load the [short square](../nc_files/runtime_smoke.ngc). In fresh simulation home and move to machine X500 Y300. Press ZERO XY. Expect work 0,0. Check preview X600–620 and Y400–420. Run and verify machine end point 600,400. Offsets persist. Restore the intended setup before any other job.

## Fault recovery

Run the [same short job](../nc_files/runtime_smoke.ngc) with simulated Missing Retract. At the last segment, watch Retracting and wait through the 10 s watchdog. Expect idle, fault and inhibited jogging. Clear the injection and follow [Recovery](phc-interface.md). Observe no restart. [Abort cleanup](../nc_files/phc_on_abort.ngc) is a subroutine, never a job.

The file `fault_omitted_wait.ngc` is a deliberately malformed simulator fixture. Never use it as a production template.
