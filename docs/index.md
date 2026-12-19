# Mesa V2  /  XY plasma table

**Simulation only.** Production enable is blocked. The physical table, PHC, drives, plasma source and independent safety circuits require verification.

## Operating the screen

- [Desktop and Touch mode](touch-mode.md) covers the keypad, MDI, gestures and dialog controls.

- [Operator screen checks](operator-upgrade.md) cover the layout, tool comparison and simulation evidence.

- [Help / Machine I/O](machine-io.md) traces commands to the planned terminals and returns to the GUI.

- [CAM Postprocessors](cam-postprocessors.md) covers FreeCAD, SheetCam and Fusion setup, source files and test programs.
- [Single Cut and Conversational](making-parts.md) covers shape selection, leads and kerf.
- [Jobs and History](job-monitor.md) explains estimates, recorded transitions and export.
- [Contour Recovery](contour-recovery.md) loads the next whole contour for eligible generated and CAM jobs after rearming.
- [Bounds and Torch](job-safety.md) explains path checks and dry-run isolation.

- [Quick Start](quick-start.md) guides a first simulated job.
- [Operator Manual](operator-manual.md) covers movement, offsets, preview and interruption.
- [Materials](materials.md) explains feed presets and manual process settings.
- [Examples](examples.md) opens the job sources beside this document. Use the file list to inspect or copy text. Reading a file never loads it for execution.

## Engineering

- [Architecture](architecture.md) maps responsibilities and configuration files.
- [PHC Interface](phc-interface.md) gives timing, permission and recovery rules.
- [Mesa Wiring](mesa-wiring.md) lists connector references and evidence gaps.
- [HAL Reference](hal-reference.md) traces signals and diagnostic tools.
- [G-code Reference](gcode-reference.md) specifies the postprocessor contract.

## Verification

- [Simulation](simulation.md) describes fault injection.
- [Troubleshooting](troubleshooting.md) starts from observed symptoms.
- [Production commissioning](commissioning.md) covers the four restrictions, Mesa setup, read-only checks and acceptance tests.
- [Original Manuals](manuals/README.md) points to local sources.
- [Audit & Tests](audit.md) records changes and measured results.

Use FIND NEXT to search this section. All chapters work offline. Optional vendor websites require a network. Machine controls remain live in the center column while reading.
