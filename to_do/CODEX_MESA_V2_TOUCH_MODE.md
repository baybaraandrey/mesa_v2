# Implement full touchscreen operation in the Mesa V2 LinuxCNC GUI

Implement this in our existing industrial plasma operator application. Complete the code, integration, tests and operator documentation. The acceptance goal is that an operator can start in the current desktop layout, switch to Touch, complete all supported GUI workflows with a finger alone and switch back without losing work.

## 1. Inspect the actual application

Read AGENTS.md, preserve unrelated edits and locate the active launcher, toolkit/version, main window, styles, preferences, keyboard shortcuts, event filters, touch/mouse handling, dialogs, validators, MDI dispatch, jog handlers and preview controls. Record the actual display resolution, scaling and minimum supported window size from available evidence. If unknown, state assumptions and exercise at least 1024×768, 1366×768 and 1920×1080, including a scaled display.

Inventory every operator-facing screen, secondary window and modal dialog in this checkout. Build a coverage table recording the current pointer or keyboard dependency, implemented touch interaction and test result. Include dynamically created controls and custom widgets. Fix shared infrastructure first and then address exceptions. Do not stop after implementing the keyboard or one tab.

Preserve the existing visual identity, layout conventions and controller interfaces. Do not change production HAL, INI, PLC, motion, limits, interlocks, PHC, G-code generation or machine permissions. Do not add new machine commands. Work offline with a fake controller or isolated simulator. Never launch the production profile, connect to hardware, move axes, fire the torch, deploy or restart the machine.

## 2. Global Desktop / Touch switch

- Add one permanently accessible, clearly labeled toggle to the existing main toolbar or header. Show the active mode with text and a distinct state. One tap switches in either direction without restarting. Keep it reachable while the keyboard is open.
- Desktop is the default on first launch. Remember the choice using existing per-user GUI settings. Handle missing or invalid preferences gracefully. Restore only the UI preference at startup, with no automatic keyboard popup or action.
- Apply touch styling and interactions consistently to current and newly created widgets and dialogs. Switching repeatedly must not accumulate event handlers. Preserve unsaved jobs, field text, selection, zoom, current screen and controller state. When leaving Touch, dismiss the keyboard without submitting, discarding a draft or moving focus to an action button.
- Desktop keeps its existing appearance, shortcuts, mouse behavior and physical keyboard handling. Physical keyboard and mouse remain usable in Touch. Do not change system-wide desktop settings.

## 3. Numeric-first on-screen keyboard

Use a shared in-app keyboard integrated with the existing toolkit. It must work offline in the installed application, including inside modal dialogs. Avoid a second OS keyboard, global key injection, shell commands and per-field copies of the keyboard. Keep the input target unambiguous even when keyboard buttons are pressed.

### Interaction contract

1. In Touch mode, tapping any enabled editable field opens the keyboard, including a field that already has focus. This covers numeric entries, editable spin boxes, MDI, names, filenames, search, editable table cells, multiline text and controls created after startup. Read-only displays, disabled controls, selectors without text editing, labels and automatic focus changes must not trigger it.
2. Start every new editing session with a compact numeric keypad. Letters and extended symbols are folded by default, including on MDI and text fields. Show obvious ABC and #+= buttons. A tap expands the corresponding panel. Allow switching and folding it again. Keep digits available while typing mixed G-code where space permits. On small screens use a compact page switch with a visible 123 return key.
3. Numeric layout should feel like a calculator. Include 0–9, decimal point, sign toggle for signed numbers, Backspace, cursor left/right, Select All, Clear, Cancel and Done. For free text and MDI provide a literal minus key and Space. Restrict keys according to existing field rules. Only editing keys such as Backspace and cursor arrows may repeat while held.
4. ABC offers QWERTY, Shift, Caps Lock and Space. Make uppercase G-code convenient. Symbols must cover the application's supported punctuation, filenames and expressions, including #, brackets, angle brackets, parentheses, underscore, slash, backslash, plus, minus, asterisk, equals, comma, period, percent, colon, quotes and semicolon. Support localized characters where the application uses them. Preserve existing field restrictions.
5. Keep the active field, label, units, value, caret and validation feedback visible. Highlight the field clearly. Allow tap-to-position, selection replacement and correction without clearing the entire entry. Selecting a numeric value on first activation is useful for quick replacement. Never erase it merely because focus moved.
6. Done finishes editing through existing validation. It never synthesizes Return, triggers a dialog default button, executes MDI, applies machine settings, loads a program or starts motion. Multiline editors have a separate newline key. If an existing field commits a machine action on focus loss, isolate its draft until the existing explicit action is invoked. Do not accidentally commit through focus changes.
7. Cancel restores the value and local preview from the beginning of that edit, without undoing unrelated changes. Hide folds away the keyboard while retaining the draft. Tapping the same field reopens it. Tapping a different field uses its own input rules and cannot write to the previous target. Provide Previous/Next for forms, skipping hidden, disabled and read-only fields. Never trap the operator in an invalid field.
8. Reuse current parsers, precision, ranges, unit conversions, max lengths and input masks. Allow temporary partial entries such as a leading minus or decimal during editing. Reject invalid final values inline with a useful explanation. Never silently clamp or round outside existing behavior. Respect locale for forms while preserving the LinuxCNC decimal point in G-code.
9. Bind keyboard lifetime to the active editor and window. Handle closing a dialog, changing tabs, table editor destruction, receiving an alarm, losing focus and switching modes without stale writes or stray clicks. Restore the previous window's editing context safely when appropriate.

### MDI example

Tap MDI, expand ABC, enter G1 X125.5 Y-20 F2000 and press Done. The full line must remain editable in the MDI field with zero dispatches. Only a separate deliberate tap on the existing Execute control may submit via the existing guarded path. Test this example against a mock only. Keep physical keyboard behavior in Desktop unchanged. Preserve accepted-command clearing, history, recall, rejection feedback and protection against duplicate submissions. History selection never executes.

## 4. Industrial layout and touch interactions

- Prefer a docked keyboard within the active window. Reflow or scroll the form to keep the edited field above it. For small dialogs use a keyboard hosted by that dialog or another toolkit-native solution that respects modality. Do not cover Stop, Abort, machine status, alarms or critical controls. Keep the Conversational preview visible where practical. Restore usable space when hidden. No jumps on every keystroke.
- Target approximately 10–12 mm touch areas where physical screen dimensions are reliable. Start around 48–56 logical pixels for primary buttons and keys with clear gaps. Verify actual fit at the target display scale. Prefer larger hit areas, padding and section scrolling over shrinking text. Keep labels legible, use strong pressed feedback and distinguish disabled states without relying on color alone.
- Support finger scrolling, large scroll handles, lists, tabs, tree expansion, dropdowns, checkboxes, radio buttons, spin controls, sliders, tables and file browsing. Give precise sliders an existing or equivalent numeric entry. Offer visible alternatives for hover, right-click, double-click, modifier keys, drag-only actions and keyboard-only shortcuts. Preserve permission checks and confirmations.
- In Conversational cover the library, dimensions, sketch feedback, material selection, linear and polar patterns, suppression, nesting, part selection, placement and saving. Provide accessible pan, zoom in/out, Fit Sheet and Fit Job. Support pinch zoom where available. Make pan and part movement unambiguous. A scrolling or zooming gesture must not shift a part. Provide precise X/Y editing as an alternative to dragging. Preserve grid alignment and existing geometry.
- Check program selection, open/save dialogs, MDI history, offsets, overrides, alarms, diagnostics, settings, documentation search and every other operator page present. If a native dialog cannot be operated with touch, use an application-owned equivalent with the same restrictions and confirmation behavior.

## 5. Prevent unintended machine actions

Route touch through the same authorized actions and state checks as the current GUI. Never make a previously disabled operation available. Prevent duplicate touch plus synthesized mouse events, click-through when the keyboard closes, shortcut leakage and accidental activations at the end of a swipe. Do not use a global delay that slows Stop or Abort. Preserve emergency and stop handling during text entry.

For existing hold-to-jog controls, preserve hold-to-run semantics. Tie the gesture to one contact and route release, cancellation, lost capture, pointer leaving the permitted area, window deactivation, mode change, dialog opening and widget teardown through the existing jog-stop path. A second finger must not take over or restart motion. Never latch jogging or resume it on focus return. If the toolkit cannot reliably distinguish contact cancellation, document the unresolved dependency and do not claim validated touch jogging. A GUI control does not replace a physical emergency stop.

## 6. Verification and handoff

Use the project's test infrastructure plus toolkit-level touch events and an instrumented mock controller. Exercise true touch event paths as well as mouse fallback. Record any gaps where physical touchscreen testing is still needed.

- Verify first launch, saved preference, repeated toggles, existing drafts, no duplicate handlers and Desktop regression behavior.
- Test every editor class, including dynamic forms, modal dialogs, keyboard reopened on the same field, folded default, mixed input, sign, decimal, validation, cancellation, hidden drafts and navigation. Check a filename with spaces, a negative signed offset draft, a decimal dimension and an MDI expression containing #5399 and brackets.
- Complete a finger-only workflow from opening a job through editing a flange, configuring a pattern, checking the nest, saving under a new name, reopening and searching Help. Verify previews and generated output match equivalent Desktop input.
- Assert zero controller calls from typing, Done, Cancel, Hide, history browsing, changing screens or switching modes while idle. Verify one permitted mock dispatch per deliberate Execute and none when blocked. Test duplicate events, canceled taps, scrolling, a second contact and every jog interruption with the mock.
- Capture screenshots of Desktop, Touch, compact keypad, expanded letters, expanded symbols, an edited bottom-of-screen field, a modal file dialog and Conversational at the smallest supported size. Verify no clipped controls, obscured active input, inaccessible actions or hidden stop controls.
- Update bundled operator help with switching modes, keyboard actions, MDI behavior and gestures. Deliver changed files, coverage table, screenshots, test commands and results, remaining hardware checks and any unsupported controls. Separate simulated evidence from physical validation. Finish all independently testable work.
