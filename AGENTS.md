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
