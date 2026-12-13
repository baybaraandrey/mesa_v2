# Mesa V2 permanent engineering rules

- Do not add custom C, `.comp`, or compiled HAL components.
- Prefer standard LinuxCNC HAL and native QtVCP functionality.
- Keep the architecture small; do not duplicate LinuxCNC motion, trajectory,
  G-code interpretation, graphics, diagnostics, or safety functions.
- Never modify installed LinuxCNC system files or any file in `mesa_v1`.
- Keep real-time cutting and protection logic out of the GUI.
- Keep operator-control geometry fixed while the window size is unchanged.
- Never permit automatic cutting restart after a fault, pause, abort, Machine
  OFF/ON, E-stop, or communication interruption.
- Do not require PHC arming or PHC process health for ordinary safe jogging.
- Keep PHC Interlock independent of ordinary PHC process faults.
- Simulation and production must use `hal/phc.hal` as their common control
  logic and differ only at their I/O adapters.
- Every feature requires proportionate regression tests.
- Preserve verified behavior before adding features.
- `machine.ini` is prepared for commissioning only. Never launch it without
  physical wiring, polarity, E-stop, limit, scaling, and drive verification.

- Whenever a modification changes machine behavior, HAL connections, G-code
  conventions, GUI controls or operator procedures, update the corresponding
  documentation in `docs/` and verify it against the implementation.
- Derive bounds from the LinuxCNC preview. Block Run and Frame on unknown
  extents. Keep native limits authoritative and use only the private preview
  parameter copy for coordinate synchronization.
- Torch Enable starts off. Freeze live/dry selection at arm in shared HAL.
  Dry feedback cannot authorize a live cycle. Physical dry run and framing
  require verified independent ignition isolation and clearance.
- Prepare metric jobs without motion. Keep one geometric kerf correction,
  full per-contour PHC waits, explicit contour IDs and deliberate Start.
  Recovery requires validated whole contours and unchanged file and setup.
- Keep statistics and history observational. Test actual HAL outputs in
  isolated simulation and retain both fixed-size geometry checks.
- Keep postprocessors/GCODE_CONTRACT.md, both standalone CAM posts, their
  examples, regression tests and Reference instructions in sync whenever
  Mesa V2 G-code conventions change. Test equivalent paths in both posts.
