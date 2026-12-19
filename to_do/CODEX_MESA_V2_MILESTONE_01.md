# Mesa V2 milestone 01 | Operator diagnostics, job preparation and cutting recovery

Implement all seven features in the existing Industrial laser rebuild repository. Interactive HAL diagnostics is the first priority. Cutting recovery must work for supported externally postprocessed, already-loaded LinuxCNC files, including our FreeCAD output, even when no Conversational project exists. Deliver functioning integrated software, offline fixtures, tests, operator help and screenshots. Continue beyond investigation and planning.

## Start with the actual machine configuration

Read applicable AGENTS.md, preserve local changes and identify the active Mesa V2 launcher, GUI toolkit, LinuxCNC version, INI, ordered HAL includes, post-GUI wiring, job loader and filters, postprocessors, PHC state logic, material editor, coordinate handling, existing diagnostics and test harness. Trace each operator action to the actual handler. Record baseline tests and screenshots. Reuse working components. Do not assume every feature from previous proposals already exists.

Context to verify: Burny retrofit, Mesa 7i97T, analog servo drives, external Hypertherm Sensor PHC, Kjellberg plasma source. Verify the exact configuration from the repository. Do not assume QtPlasmaC controls the torch or that the GUI can adjust current, gas, pierce timing or voltage. Use metric UI defaults. The operator will establish material settings experimentally. Do not invent Kjellberg cutting data or round inch-based profiles into nominal metric recipes.

Use version-matched local LinuxCNC documentation. Relevant 2.9 references:

- https://linuxcnc.org/docs/2.9/html/config/python-interface.html
- https://linuxcnc.org/docs/2.9/html/gui/axis.html (Run From Selected Line limitations)
- https://linuxcnc.org/docs/2.9/html/gcode/m-code.html (M62–M66)
- https://linuxcnc.org/docs/2.9/html/gcode/g-code.html (frames, offsets, arcs and compensation)
- https://linuxcnc.org/docs/2.9/html/gcode/o-code.html

## Boundaries and shared design

- Implement in the repository. Exercise only a mock controller or isolated simulation with no physical interfaces or production startup scripts. No deployment, machine restart, live commands, HAL writes, forced pins, motion or torch operation. Preserve production HAL/INI, PHC sequencing, servo tuning, interlocks, existing Stop/Abort behavior and machine authorization. The GUI cannot certify physical safety.
- Use the existing guarded controller gateway. Inspection, capture from existing status, preview, recovery planning, calibration generation and job loading must never start motion. No automatic restart or retry after a fault. A deliberate Start through the existing guarded workflow remains separate from Prepare, Apply and Load.
- Integrate with the current layout. Keep machine status, active alarms and Stop/Abort visible. Use the existing Desktop/Touch modes, numeric keyboard, adaptive grid, palette and translations where present. Avoid seven competing top-level tabs. Put overview and dashboard together in Run, diagnostics behind a direct shortcut, recovery and preflight beside the job, alignment in setup and calibration under Materials. Adapt to the actual GUI.
- Share one timestamped, read-only controller snapshot across views. Use existing error/event consumers so a second reader cannot swallow alarms. Keep controller polling independent of rendering and heavy file work. Track freshness, missing data and disconnects. Use monotonic timing, bounded histories and cancellable background analysis. No subprocess per pin per refresh.
- Share one job representation linking source file, executed/filtered content, line map, parts, contour IDs, process events, modal context and true geometry including arc extrema, leads and rapids. Identify revisions by content, not filename alone. Bind alignment, progress, preflight and recovery to that revision, setup, active offsets and homing context. Invalidate stale results on relevant changes. Keep source files immutable and derived jobs separately identifiable.
- Deliver the stages below in order, maintaining a runnable GUI at each stage. Do not stop after the first stage.

## 1. Interactive HAL diagnostics

Build a touch-friendly read-only signal diagram with drill-down, search, a small watch list and a timestamped transition history. The operator should be able to answer “I requested Cycle Start. Where did the signal stop?” without opening a terminal.

Trace these candidate paths against the actual active configuration. The labels below are investigation leads, not authoritative wiring.

| Function | Candidate path |
|---|---|
| Cycle Start | M64/M65 P0 → motion.digital-out-00 → phc-cycle-start-request → protection logic → phc-cycle-start → hm2_7i97.0.ssr.00.out-00 |
| Corner Hold | M64/M65 P1 → motion.digital-out-01 → phc-manual-corner-request → manual/automatic logic → phc-corner-hold → corresponding Mesa output |
| Ready | Actual field input → Mesa input → polarity/filter/logic → motion.digital-in-00 → M66 P0 L3 Q30 → result or timeout |

Inspect motion.hal, phc.hal, phc_io_mesa.hal and actual includes or equivalents. Expand gates, inversions, timers, inhibit branches and alternate requests. Verify board/firmware mapping before displaying terminals. The 7I97T manual lists TB5 13/14 for OUT0 −/+ and 15/16 for OUT1 −/+. Distinguish the configured driver pin, commanded output and independently measured field feedback. Never infer physical voltage, torch ignition or actual cutting from a command.

- Include configured home/limit inputs, drive enable/fault, safety feedback, analog commands, encoder feedback, following error and PHC channels where available. Provide a compact operator summary and deeper technical details.
- Each node shows function, value, units, freshness and an icon/text state. Tapping opens HAL pin, signal, writer/readers, source file and line, polarity, terminal evidence, expected condition and linked offline help. Mark unverified wiring. Allow reverse lookup by terminal, HAL name, command or function.
- Explain blocked conditions using actual logic. Show all relevant branches and uncertainty. A cleared manual corner request may coexist with active automatic hold. Digital input P0 and output P0 are independent. L3 accepts an already-high input. Show suspect pre-existing Ready separately from a newly observed transition. A timeout result is not proof of a particular hardware fault.
- Freeze/export a local diagnostic snapshot with current job, time, sampled transitions and controller errors. Mark frozen views unmistakably while keeping live alarms available. Disclose polling limitations. Never provide output forcing, test pulses or editable HAL values.

## 2. Interactive machine overview

Provide a full-table view and a local job view with Fit Machine, Fit Sheet, Fit Job, zoom, pan, follow torch and layer toggles. Render verified travel limits, configured home/limit locations where known, machine zero, work zero, sheet outline, transformed toolpaths, rapids, pierces, current direction and actual versus commanded XY. Distinguish configured travel from physical table size. Do not invent unknown boundaries. Label sheet position as planned or operator-aligned.

Use one tested transform chain for job, stock, work, machine and screen coordinates. Account for units, active WCS, rotation, temporary offsets and applicable tool offsets exactly once. Clearly show active frame and stale/unhomed position. Selecting a contour highlights source lines, planned start, direction, extents, status and dependencies. Selecting the map never jogs or changes offsets. Separate planned, executing, traversed, interrupted, skipped and uncertain geometry. Executed motion alone does not prove a successful cut.

## 3. Production dashboard

Show job name/revision, current stage, active contour and source line, elapsed and paused time, progress, estimated remaining time, programmed feed, actual velocity, override, cutting and rapid distances, pierce attempts and observed process feedback. Show unavailable values explicitly. Separate estimates from measurements and commanded starts from verified arc events. Do not count retries twice as completed parts.

Use execution evidence rather than file read-ahead or line count. Verify LinuxCNC status semantics on the installed version. Handle waits, dwell, motion blending, holds, repeats, aborted jobs and resumed derivatives. Calculate estimates from path lengths, feed and known process delays. Mark unknown delays and avoid false precision. Persist local run summaries, interruption checkpoints and parent/child job identity atomically. Do not let a disk failure block machine controls. Show loss of history reliability.

## 4. Sheet alignment and rotation

Implement a guided two-point workflow. Select a known nominal edge and two corresponding reference points. Accept numeric XY or capture already-reported position after independent operator positioning through existing controls. Show the frame, units and any verified pointer-to-torch offset. No automatic positioning. Explain that two arbitrary touches on an edge determine its direction but cannot locate the sheet along that edge without a known corner or additional datum.

Compute rigid XY rotation from the difference of measured and nominal edge angles using atan2. Use a known corresponding datum for translation. Never scale the job to hide measurement disagreement. Show baseline length, mismatch, angle, datum, before/after overlay, transformed corners, minimum clearance and out-of-bounds paths. Reject coincident/too-close points, unknown frames and incompatible measurements using explicit tolerances. Detect reversal and require clear confirmation of orientation.

Prefer a reversible job-local transform applied once in the validated geometry pipeline. Do not write persistent G10 offsets or silently change G54/G92. Keep sheet, parts, arcs, lead paths and recovery checkpoints consistent. Handle absolute/incremental coordinates and arc-center modes correctly. Preserve machine-coordinate moves in their own frame only if verified. Block unsupported transforms with exact source lines. Offer Preview, Apply to Job, Reset and Undo. Generate a reviewed derivative for supported external files. Verify the actual output against the transformed preview. Re-run preflight after every setup change.

## 5. Material calibration wizard

Let the operator create a manual metric trial for material, grade, actual thickness, source/torch, gas, consumables and process settings. Keep original inch records intact. Separate software-applied settings from manual equipment settings. Unknown values remain blank. Never default an unverified recipe to production.

Offer editable coupon layouts for a speed ladder, kerf measurement, holes, corners and dimensional accuracy. Use operator-entered ranges and existing machine constraints. Vary one factor at a time, show sample IDs and a printable or exportable measurement sheet, and preview every coupon on stock. Separate trials requiring manual setup changes into distinct jobs. Generate with the existing postprocessor and PHC handshake. Never auto-run tests.

Record measured dimensions, top/bottom kerf where applicable, dross, taper, quality rating, notes, date and operator. For an uncompensated matching plug and opening measured along the same axis, estimate kerf as (opening − plug)/2. Explain assumptions, reject inconsistent inputs and avoid double-compensation. Provide side-by-side trial comparison. Save a new version only after explicit confirmation, preserve history and allow rollback. Integrate selected tested profiles into Conversational without silently altering previously loaded jobs.

## 6. Preflight inspection

Present a concise readiness summary with expandable evidence and corrective actions. Use Passed, Blocked, Warning, Operator confirmation, Unknown and Not applicable. Separate measured facts from manual confirmations. A green summary never guarantees physical safety. Unknown mandatory evidence must not silently pass. Optional unavailable sensors must not become fictitious mandatory hardware.

Check actual applicable machine state, homing, limits, controller/drive faults, PHC prerequisites, stale Ready, active frame and offsets, job identity, unsupported instructions, full path extents including arcs and leads, sheet containment, process data, units, feed and outstanding setup confirmations. Distinguish sheet clearance for cutting from machine travel limits for all moves. Explain which checks depend on missing stock or process evidence.

Evaluate once during preparation and recheck volatile conditions immediately before dispatch through the existing start path. Invalidate confirmations when their job, material or setup changes. Keep existing safeguards authoritative. Block demonstrably invalid jobs and unsupported derived operations. Preserve the ordinary loader for existing external files. An inability to derive a recovery or rotation is not by itself an error in the original program. Document advisory versus blocking rules and all start routes the GUI actually covers. Do not claim to guard external controls outside the GUI.

## 7. Cutting recovery including loaded postprocessed G-code

This is a required working workflow. Demonstrate recovery from an ordinary postprocessed .ngc file loaded from disk, without a Conversational model or sidecar. Support the actual repository postprocessor and representative external files produced by it. Include existing supported file extensions. Never modify the original. Distinguish normal Pause/Resume from interrupted-job reconstruction. Do not replace native pause semantics.

### Analyze the executable program

Use the installed interpreter/canonical preview or a tested, explicit parser for the supported subset. Never execute arbitrary file commands, external scripts or machine side effects during analysis. Preserve source mapping through existing filters. Do not split by regex, line number or comments alone. Recognize real process boundaries with and without contour comments.

Include a fixture for our actual pattern: M65 P0 and P1, M48, feed, rapid to the lead start, M64 P0, M66 P0 L3 Q30, an O-code IF checking #5399 EQ -1, M65 P0 and abort on timeout, ENDIF, G2/G3 or G1 cutting and normal cycle-off. The M65 inside the timeout branch is not a normal contour end. Support this known conditional explicitly. Preserve its behavior and unique O-labels. Inspect actual variations in our posts.

Track modal state, units, plane, G90/G91, G90.1/G91.1, feed mode/rate, WCS, rotation, temporary offsets, compensation and its entry/exit, path control, overrides, process outputs, pending synchronized I/O and other state affecting the restart. Resolve relevant values at each candidate boundary. Reject unsupported dynamic control flow, unresolved parameters, subroutines, remaps, unknown side effects or ambiguous compensation with line-specific reasons. Do not silently strip instructions or reconstruct by replaying the entire prefix.

### Track interruption and prepare a reviewed restart

- Record bounded, durable checkpoints with file identity, filtered revision, setup, machine position, execution evidence, process state and last confirmed contour boundary. Handle abort, timeout, controller disconnect, GUI restart and power loss. No automatic resume. Distinguish unknown, motion-completed and operator-confirmed cut status. If an interruption predates tracking, allow manual selection of a validated boundary with explicit review and no invented history.
- Show completed, interrupted and remaining paths, source lines and direction. Offer restart from the beginning of the interrupted contour or a selected validated contour. Make omitted or repeated work explicit. Require review of previously cut areas, loose pieces, stock movement, prior pierces and internal-before-external dependencies. Do not default to skipping an uncertain contour. No blind Run From Line, mid-arc entry or automatic repiercing at the stopped coordinate.
- Build a separate recovery program with a validated state-establishing prologue, reviewed approach from the current position, complete process start and Ready timeout handling, intact lead-in, retained contours, normal shutdown and one program end. Preserve existing PHC protection. Do not invent Z-axis clearance moves for an external height controller. If travel clearance, entry or process state cannot be established, show the reason and keep the plan unavailable for execution. Never claim that a 2D preview verifies physical clearance.
- Reparse the derived file independently. Compare retained geometry, modal effects, process events and final state against the original. Display the approach and omitted paths distinctly. Require current setup verification, valid homing, preflight and explicit operator review before Load. Start is a separate existing action. Any changed source, position affecting approach, offsets, alignment or lost reference invalidates the prepared plan until revalidated. Preserve parent mapping across a second interruption.

## Required offline acceptance suite

1. Replay healthy, inhibited, timeout, stuck-high Ready, automatic corner hold, missing pin, stale data and reconnect scenarios. Verify no HAL writes and no false physical confirmations.
2. Load a three-contour external fixture without a project. Interrupt during the second contour's arc. Recover contours two and three with one handshake each, no replay of contour one, intact timeout branches and no motion after simulated timeout. Repeat with no contour comments, normal pause, stop during Ready wait, changed file at the same path, lost homing and a second interruption.
3. Test real repository post output and an independently authored fixture. Include an unsupported subroutine and unresolved dynamic branch. Demonstrate actionable refusal only for unsupported operations. Validate the positive recovery path using an independent interpreter or isolated simulator. If unavailable, mark runtime verification pending and do not enable an unvalidated recovery path for production.
4. Align nominal (0,0) and (1000,0) mm to measured (100,200) and (900,800) mm. Expect +36.86989765 degrees and (0,100) mapping to (40,280). Verify transformed arcs, nonzero offsets, inch input, reversed points, undo, bounds violations and recovery without double rotation.
5. Verify dashboard and overview during read-ahead, pause, abort, stale data, restart and rapid-only motion. Demonstrate that planned progress cannot falsely indicate a completed cut.
6. Test preflight invalidation between review and Start. Confirm invalid plans dispatch nothing. Verify the original job and production config remain unchanged. Exercise a calibration pair measuring 51 and 49 mm, yielding 1 mm kerf, and confirm no automatic profile overwrite.
7. Run the full integrated offline sequence: load external job, align, review preflight, simulate production, inject a fault, inspect HAL, prepare recovery, recheck preflight and simulate completion. Test Desktop and Touch at the actual minimum size. Check large jobs for responsiveness.

## Handoff

Update searchable offline help with workflows, signal sources, preflight rules, calibration records and recovery limitations. Provide a seven-feature completion table, changed files, exact test commands/results, screenshots for every feature, fixture locations, supported G-code matrix, known gaps and a separate physical commissioning checklist. State which evidence was mocked, interpreter-verified or still needs machine verification. Never present this software milestone as hardware commissioning.
