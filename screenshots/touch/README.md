# Mesa V2 Touch verification

[Operator guide](../../docs/touch-mode.md) · [Desktop](1280x720/desktop.png) · [Touch](1280x720/touch.png) · [Numeric](1280x720/numeric.png) · [Letters](1280x720/letters.png) · [Symbols](1280x720/symbols.png) · [Override](1280x720/override.png) · [Bottom field](1280x720/bottom.png) · [File chooser](1280x720/file.png) · [Material form](1280x720/material-dialog.png) · [Conversational](1280x720/conversation.png)

Both INIs name `qtvcp -c mesav2 qtvcp/screens/mesav2/mesav2`. This checkout uses LinuxCNC 2.9.4, Qt 5.15.15 and PyQt5 5.15.11. The operator panel's physical size, resolution, scale, window manager and input driver are unknown. The existing UI starts at 1366 × 768 before maximization and sets a minimum of 1280 × 720 logical pixels.

## Evidence and limits

- 72 unit and integration tests passed, including 16 Touch tests. A Qt virtual touchscreen generated TouchBegin, TouchUpdate and TouchEnd events. Tests also injected cancellation and capture loss, used physical-key and mouse event paths, and substituted mocks for machine calls. The test-only Qt 5 device factory comes from the installed Linux Qt library.
- Touch restored flange 08, set outside diameter to 190.5 mm, set linear pitch to 215 mm, nested it, saved test 2.ngc and its editable draft, reopened the draft and searched Help. Nominal paths, cut paths and program matched the equivalent Desktop run. The saved program also matched the geometry engine's output. No machine dispatch occurred in this workflow.
- Real QtVCP ran only in disposable simulation directories under private Xvfb at 96 DPI with software rendering. The harness uses a fresh home, offsets and profile, replaces MDI dispatch for the typing check and cancels dialogs. It asserts no loaded program, no arm and low live command, corner hold, operating permission and motion digital outputs 00 and 01 at the end. These are idle samples. No machine profile, motion, torch operation, real MDI submission or deployment was used.
- Each size folder has a touch.json comparison of 73 rectangles across Desktop, Touch, return to MAIN and restored Desktop. The standard geometry report checks the original 72 widgets, long labels, enabled states and tab stability. All four sizes passed with zero displacement. The capture checks key containment and hit testing, and no keyboard overlap with the active editor, E-STOP, CYCLE STOP, PHC status, fault line or switch.

| Logical window | Qt scale | Captured pixels | Result |
|---|---|---|---|
| 1280 × 720 | 100% | 1280 × 720 | Pass, all pages and two dialogs |
| 1366 × 768 | 100% | 1366 × 768 | Pass |
| 1920 × 1080 | 100% | 1920 × 1080 | Pass |
| 1536 × 864 | 125% | 1920 × 1080 | Pass |
| 1024 × 768 requested | 100% | Width clamped to 1280 by Qt | Unsupported |
| 1280 × 960 | 80% | 1024 × 768 | Rejected, incomplete painting despite passing geometry |

At minimum size the letter and symbol columns measure 54 logical pixels wide. Key rows are about 50 pixels high. Hide is 44 pixels high. Existing fixed controls include 34-pixel navigation, 36-pixel editing buttons, 42-pixel cycle buttons and 52-pixel jog buttons. Physical millimetres cannot be inferred from Xvfb. Keep the whole client area visible. Avoid downscaling to fit a smaller display.

## Operator coverage

“Mock” means an offline interaction test. “Screen” means capture and geometry inspection in QtVCP. “Review” means the existing connections and guards were checked without invoking that operation. No result certifies a physical panel.

| Surface | Previous dependency | Finger interaction | Evidence |
|---|---|---|---|
| All pages, tabs and bottom bar | Pointer, keyboard and focus | Persistent input_mode in simulation.prefs or machine.prefs, numeric-first panel, tab tap, visible selection | Mock first launch, invalid and saved preference, repeated switches, preserved draft, focus, selection and zoom. Screen all sizes |
| Machine, power, reset, cycle controls, arm, clearance, manual hold, torch and alarms | Buttons, hover for long status | Tap enabled controls, press stop immediately, tap shortened labels, fold on alarm | Mock stop including modal, disabled actions, swiped Start, duplicate mouse events and interruption. Screen and review for machine actions |
| MAIN graphics, listing, LOAD and RELOAD | Native preview tools, wheel, file chooser | Existing XY, Fit, zoom and clear buttons, scroll listing, Qt Open chooser | Screen and review. Program loading and controller preview commands withheld |
| DRO, home and zero X, Y or XY | Guarded buttons | Same single taps and guards. DRO stays read-only | Screen and review only |
| Jog direction, increment, feed, rapid and jog speed | Held press, popup, slider drag | Single contact ownership, selector tap, drag or tap the number and Apply | Mock release, departure, cancellation, capture loss, window and application deactivation, second contact, mode, dialog, hide, disable and destruction. Mock override staging and one Apply |
| MDI and history popup | Typing, Enter, Up and Down | Tap editor, 123, ABC, symbols, recall a row and deliberate EXECUTE | Mock G1 X125.5 Y-20 F2000, #5399 and brackets. Zero sends on entry, Done, Hide, Enter in Touch or recall. One on permitted Execute. Rejection, blocked Execute and Desktop Enter checked |
| FRAME and Single Cut dialogs | Integer, decimal, direction and material selectors | Qt integer parser, keypad and separate dialog action | Mock integer prompt and actual Single Cut form, Done and Cancel only |
| MATERIALS and Add or Edit form | Table and keyboard, multiline notes | Swipe rows, select and Edit, scroll form, Prev, Next, newline, Save or Cancel | Screen and mock notes, name, decimals and navigation. Real material rows stay read-only. Selection, delete and write reviewed |
| Nominal program feed and SIMULATION | Spin boxes, fault switches | Staged keypad, explicit Apply, checkbox taps | Mock Done, Cancel and switch changes. Screen virtual feedback |
| DIAGNOSTICS | Wheel and launch buttons | Swipe log, tap launcher | Mock read-only field and screen. HAL Show, Scope and Meter are external |
| CONVERSATIONAL gallery, sketch, shape, process, sheet and array | Search, double click, forms and dropdowns | Search and select card, Replace feature, named actions, dimension keypad and selectors | Mock gallery, dynamic dimensions, negative placement, quantity, cancellation and local preview. Existing fabrication tests cover generated geometry |
| Drawing, grid, copies, placement and part list | Mouse drag, wheel, Ctrl and toolbar | Pan, pinch, Fit Sheet, Fit Job, zoom, Multi, numeric X and Y. Existing copy, reorder, group, split, nesting and undo controls | Mock unchanged geometry on pan and pinch, preserved selection and zoom, copy and nest. Screen bottom field. Group and split reviewed |
| Linear and Polar editors | Form, pointer picks | Tap copy to suppress or restore, Pick centre, Apply and Cancel | Mock linear pitch, polar radius, suppression and cancel. Existing pattern tests and review for centre picking |
| NEW, RESTORE, SAVE, PREVIEW and LOAD MAIN | File dialog, confirmations, buttons | Tap folders, edit name, explicit action, original filters and permissions | Mock draft restore, save and reopen with spaces. Screen file dialog. Load and destructive confirmation reviewed |
| JOBS, recovery and history | Readouts, selectors, text export | Tap long values, select contour, Prepare + Preview, swipe history, filter and Export View | Screen, shared selector and file chooser tests. Recovery and export connections reviewed |
| HELP / MACHINE I/O, articles, links, source and route results | Keyboard search, wheel, selection | Tap section, type search, Find Next, swipe and tap result | Mock route search, existing offline navigation tests and screen. External PDF and web viewers use their own UI |
| Warnings, confirmations, information, details and file overwrite | Dialog buttons, hover | Owned stop and mode strip, tap explicit choice, tap label for details | Mock No, Close, modal stop and rejection. Overwrite kept in Qt, no overwrite performed |
| Editors created at runtime | Keyboard, double click, small targets | Tap editable cell, swipe, tree disclosure, radio choice and mask-aware editing | Mock editable table, tree, radio, required mask, localized decimals and both Qt multiline editor classes |

## Reproduction

From the project root run the offline tests. For screen captures provide a private X server with at least 1920 × 1080 pixels, a free LinuxCNC slot and the installed project dependencies. This run used a 2048 × 1200 Xvfb display. The script refuses an occupied controller slot.

```sh
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py' -v
export QT_FONT_DPI=96 LIBGL_ALWAYS_SOFTWARE=1
/usr/bin/python3 tests/render_operator.py screenshots/touch touch 1280x720 1366x768
/usr/bin/python3 tests/render_operator.py screenshots/touch touch 1920x1080 1536x864@1.25
git diff --check
```

## Files and remaining checks

- Under qtvcp/screens/mesav2, touch_mode.py owns routing, dialogs and preferences. touch_keyboard.py owns entry and validation. touch.qss supplies the touch rules. Integration files are mesav2_handler.py, workspace.py, event_history.py and mesa_reference.py.
- Tests are tests/test_touch.py, tests/capture_touch.py and tests/render_operator.py. Help files are docs/touch-mode.md, docs/index.md and docs/operator-manual.md. This folder contains 42 screenshots and eight JSON reports.
- No change to INI, HAL, machine permissions, motion, PHC, production settings, installed software or G-code generation. The review used the source snapshot from the beginning of this task to distinguish prior work.
- Physical input remains unverified. Use a disconnected mock first to check edge reach, gloves, calibration, long presses, driver-generated duplicate events, contact loss, disconnect, second contact and stop access with real window decorations. Verify no jog persists or resumes on reconnection or focus return. Mouse-only drivers cannot report every cancellation or contact identity. Touch jogging has no physical sign-off.
- A concurrent test run reported a simulator real-time delay. It did not recur in the separate capture runs. This is GUI evidence only. Verify real-time behavior and the independent emergency stop separately under the existing commissioning procedure.
