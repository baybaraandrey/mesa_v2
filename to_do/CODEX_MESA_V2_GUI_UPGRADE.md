# Upgrade the Mesa V2 LinuxCNC operator GUI

Work in the existing Industrial laser rebuild repository for the Burny plasma table, Mesa 7i97T and external PHC. Implement all three features below in the actual custom GUI. Deliver working changes, tests and bundled documentation. Continue beyond assessment and planning.

## Identify the running design first

Read applicable AGENTS.md files, inspect git status and preserve unrelated changes. Locate the Mesa V2 launcher, selected INI, ordered HAL includes and post-GUI files, GUI entry point, widgets, keyboard bindings, MDI submission and status callbacks, conversational generator, preview, program loader and help packaging. Distinguish production, simulation and obsolete configurations. Record the supported LinuxCNC version, GUI toolkit, target display size, scaling and minimum window size from evidence. Use the matching local AXIS and QtPlasmaC versions as behavioral references. If unavailable consult these manuals and record any version uncertainty.

- https://linuxcnc.org/docs/stable/html/gui/axis.html
- https://linuxcnc.org/docs/stable/html/plasma/qtplasmac.html (Conversational)
- https://linuxcnc.org/docs/stable/html/gcode/m-code.html (digital I/O)

Keep the existing visual language, units, localization, touch controls and keyboard conventions. Reuse components and existing services. Keep changes focused and reviewable.

**Preserve machine behavior.** Do not change production INI, HAL, motion, homing, limits, drive tuning, PHC logic, I/O assignments, interlocks, controller mode policy or existing execution semantics. Do not install QtPlasmaC as the machine controller. Reuse the machine's current G-code conventions. Never introduce unsupported torch commands, remaps or dependencies on QtPlasmaC runtime pins. Use mocks, isolated simulation and offline rendering only. Do not launch the production profile, connect to hardware, send real MDI, force pins, enable drives, fire the torch, deploy or restart the machine.

## 1. AXIS-style MDI adapted to this screen

Measure free space with the actual fonts and controls at target and minimum sizes. Show the before/after layout in screenshots. Prefer a compact scrollable history above the entry if at least four readable rows fit without shrinking the preview, DRO or essential controls. Otherwise put a History button beside the entry with an anchored, upward-opening list sized to available space. Adapt when resized. Keep Stop, abort, alarms and status visible and usable. Avoid layout jumps. If display specs are missing test representative sizes including 1024×768 and 1366×768 and identify assumptions.

- Route Enter and Execute through one existing guarded submission path. Ignore blank input. A single deliberate submission dispatches exactly once. Prevent key repeat, duplicate signal bindings and propagation to global shortcuts. Preserve existing busy and machine-state checks.
- On accepted submission append the exact submitted line once, clear the field and return focus for typing. Preserve rejected input and show the existing error. Distinguish dispatch from successful completion. Keep later controller errors visible and the command recoverable. An asynchronous callback must never clear newer input. Never automatically retry.
- Store chronological history across GUI restarts. Reuse the configured history provider and path when available, respecting existing format and limits. Avoid double writes if the backend already records history. Otherwise use a bounded per-profile user-writable file with atomic saves. Handle missing, unreadable or unwritable history gracefully. Keep session history usable and report persistence failure without resubmission.
- Show recent entries immediately with scrolling to older entries. Up/Down recall previous/next commands and restore the draft past the newest. Clicking or tapping a row copies it into the editor for inspection and editing. Enter in the list only recalls. Require a separate Enter in the editor or Execute to run. Escape dismisses the list and preserves the draft. Opening, browsing, restoring history, double-clicking or switching tabs must never run a command. Recheck current permissions at execution time.

## 2. Conversational workspace and nesting

Compare the installed QtPlasmaC Conversational tools against our implementation feature by feature. Maintain a short coverage table with equivalents, improvements and any genuine controller-specific gaps. Implement missing applicable functionality, including the details of each shape, not just icons.

### Operator workflow

Keep shape selection, parameter editing, a dimensioned sketch and live job preview together in the same panel. Use a compact shape toolbar, parameter column and large adjacent preview. At narrow sizes let the form scroll while the preview remains visible. Keep important actions reachable. No separate preview tab or modal window.

On selection immediately show a small, original vector engineering sketch even before dimensions are valid. Draw extension lines, arrowheads, angle arcs, center marks, datum and direction where relevant. Match dimension labels and units exactly to the fields. Highlight the active dimension when its field receives focus, update values as typed and avoid overlapping text. For a slot, explicitly show whether length is overall or center-to-center. For a bolt circle distinguish pitch diameter from hole diameter. Adapt the sketch to alternate input modes.

The separate live preview in this same workspace must represent the actual job. Show stock, origin, nominal contours, compensated paths, pierces, leads, travel, cut direction and order with distinguishable styles, zoom, pan and fit. Debounce edits and discard obsolete results. Invalid inputs get field-specific messages. Clearly mark stale geometry and block adding or exporting invalid results. Editing and previewing must leave the loaded program and controller untouched.

### Geometry and job editing

- Cover chained lines and arcs (endpoints, polar, three-point and radius variants), circle, bolt circle, ellipse, triangle, rectangle with corner treatments, polygon, slot, star, gusset, sector and any additional shapes in the reference version. Preserve all existing tools. Support applicable origin choices, X/Y, rotation, internal/external cutting, material, kerf, lead-in/out, small holes and overcut where supported by the machine.
- Provide New, Preview, Add/Continue, edit, duplicate, delete, reorder, undo/redo, group, save and explicit Send/Load through the existing loader. Include arrays, rotation, scaling, mirroring and flipping as applicable. Preserve editable parameters and group relationships. Protect unsaved work. Loading never starts execution.
- Share one validated geometry and toolpath model between preview, nesting and output. Keep units, arc centers, sweep, handedness, winding, compensation and lead placement correct after transforms. Apply kerf exactly once. Preserve current material selection, feed, safe transitions, preamble, postamble and PHC sequencing. Check the actual postprocessor before implementing new shapes. Do not import stock QtPlasmaC M-codes blindly.

### Real nesting beyond a rectangular array

- Accept sheet width, height, origin, margins, minimum clear spacing, allowed rotations and quantities per part. Support mixed shapes and grouped parts with holes. Provide automatic placement plus manual move, rotate, lock and re-nest. Keep internal features fixed to their parent.
- Implement deterministic contour-aware packing, e.g. largest-first placement with multiple rotations and polygon collision checks. Rectangular bounds may accelerate checks. Use actual contours for final validation with a documented conservative arc tolerance. Include kerf, pierces and leads in clearance and boundary checks. Define spacing clearly to avoid double-counting offsets. Keep other parts out of holes by default.
- Validate manual and automatic placements through the same checks. Highlight overlaps, insufficient spacing and out-of-sheet paths. Report requested, placed and unplaced counts per part, sheet utilization with its definition and reasons for failures. Never silently drop parts or export an incomplete nest. Allow explicit quantity changes and revalidation. Keep the UI responsive and allow cancellation of long calculations.
- Show the whole nest in the embedded preview. Cut holes and internal features before their enclosing profile. Retain safe process sequencing between parts. Export one validated program with a single job start and end. Verify generated paths against preview using independent parsing or an offline LinuxCNC simulation.

## 3. Searchable offline operator manual inside the GUI

Add a visible Help / Machine I/O entry and contextual links from MDI and Conversational. Bundle the manual, diagrams and search index with the application. Verify access from its real launcher working directory without internet or development paths. Opening help must preserve drafts, machine state and essential controls. No executable command links or output toggles.

Write for an operator who asks “Where does M65 P0 or M65 P1 go physically, and why might the output remain active?” Give the short answer first, then the trace and safe read-only diagnostics. Search by command with flexible spacing and case, function, GUI label, HAL pin, signal, connector and terminal. Support reverse lookup from a physical pin to its software purpose.

Trace every configured machine input and output, including PHC requests and feedback, limit/home switches, safety feedback, enables, analog drive references and encoders where present. Include software-only signals when relevant. For outputs trace the GUI or G-code action through controller pin, HAL nets, logic and conditions, HostMot2 pin, board connector and numbered terminal(s), cabinet wiring and device. Reverse this order for inputs through to GUI indication and effects. Show branches, polarity, inversion, latches, timing, interlocks, other writers of upstream requests, feedback and inhibited states where applicable. Cite actual repository paths and searchable identifiers plus manual revision/page or drawing reference. Distinguish configured mappings, board specifications and physically verified wiring. Mark missing cabinet evidence explicitly.

### Required worked examples

Treat these screenshot paths as hypotheses to check in the active profile. Inspect motion.hal, phc.hal, phc_io_mesa.hal and any actual includes, substitutions, aliases and intermediate components. Correct discrepancies in the manual and report them. Do not alter HAL to match the screenshot.

| Stage | P0 | P1 |
|---|---|---|
| Commands | M64 P0 / M65 P0 | M64 P1 / M65 P1 |
| Motion pin | motion.digital-out-00 | motion.digital-out-01 |
| Request | phc-cycle-start-request | phc-manual-corner-request |
| Logic to expand | PHC protection | Manual and automatic corner hold |
| Result | phc-cycle-start | phc-corner-hold |
| Candidate driver pin | hm2_7i97.0.ssr.00.out-00 | hm2_7i97.0.ssr.00.out-01 |
| 7I97T manual, TB5 I/O table | 13 OUT0−, 14 OUT0+ | 15 OUT1−, 16 OUT1+ |

Verify firmware channel mapping separately from the connector table. Explain that M64 sets and M65 clears the numbered motion output immediately, unlike motion-synchronized M62/M63. P numbers are logical indices. Clearing a request does not prove the final output or physical device is off. Explain the actual conditions for both channels with a small truth table based on source. Include one complete real input example and a reverse lookup example. Show how to observe each stage with HAL Show or read-only halcmd queries. Explain what software cannot confirm electrically. Never instruct operators to bypass protection or energize hardware for troubleshooting.

Maintain one structured mapping source for tables, search and diagrams. Add an offline consistency check against configured nets and documented pin names. Flag unresolved dynamic mappings for review. Document how maintainers update the guide. Include short operator walkthroughs for recalling MDI, creating a dimensioned part, nesting, interpreting validation errors and loading a reviewed job.

## Verification and handoff

Run existing tests and add focused automated tests. Use the actual GUI with a fake backend or isolated simulator. Record exact commands, results and limitations.

1. Test accepted, rejected, empty, repeated and delayed MDI submissions, busy/interlocked state, draft restoration, restart persistence, history I/O failure and exactly-once execution. Assert zero dispatches during browsing.
2. Render every shape and sketch. Test invalid dimensions, unit conversion, lead and kerf behavior, mirrored arcs, grouped edits, undo and generated G-code regression against existing known-good fixtures.
3. Nest two identical flanges with bolt holes plus a different bracket. Check preserved hole coordinates, internal-first order, stock limits, rotations, locked parts, clearance and repeatability. Test an impossible quantity, manual collision, a lead crossing the sheet edge and cancellation. Verify no invalid export or automatic run.
4. From offline Help find M65 P0, M65 P1, a HAL net, TB5 terminal 13 and a configured input. Check reverse links, source references and detection of a deliberately stale mapping in a test fixture.
5. Capture screenshots of MDI history open, a focused dimension with live preview, a mixed nest and the P0/P1 guide. Check minimum and target layouts for clipping and hidden controls. Review the diff for unchanged production control files and unrelated edits.

Finish with changed files, measured layout decision, parity table, test evidence, screenshot paths, offline launch instructions, unresolved wiring and remaining limitations. Clearly separate simulated results from hardware verification. If a dependency is unavailable, complete independent work and identify exactly which checks remain unverified.
