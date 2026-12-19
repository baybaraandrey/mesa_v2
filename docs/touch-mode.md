# Desktop and Touch mode

## Language

Choose **English** or **Norsk (bokmål)** next to the input mode button on the bottom bar. Click or tap the list, or use Tab and the arrow keys. Text changes immediately. The current page, unfinished drawing, material selection, MDI draft and loaded program stay in place. Switching language sends no machine command.

The first launch uses English regardless of the system language. The screen saves `language` as `en` or `nb_NO` alongside `input_mode` in the active profile's `simulation.prefs` or `machine.prefs`. If saving fails, the selector tooltip indicates a session-only change. An unknown setting or unavailable catalog uses English. Missing individual entries and help pages use their English sources.

The screen loads `nb_NO.json` and `nb_help.json` beside the handler. Keep these files with the screen when copying the configuration. The Norwegian help summarizes each chapter. Switch to English for the complete technical documents. Source listings, file names, material records, controller messages and exported log records keep their original text. The selection does not change the numeric locale, units, G-code or machine configuration.

## Input mode

The button at the bottom right shows the **current mode first**. Tap **DESKTOP › Touch** for finger entry. Tap the cyan **TOUCH › Desktop** to go back. The screen keeps the open page and job. The last choice is saved separately for simulation and machine. A missing or unrecognized preference starts in Desktop.

Switching input modes does not change the controller mode or replace a stop. Release any jog first. The minimum window is **1280 × 720 logical pixels**. Check the entire bottom bar and both edges of the screen before use.

## Enter or correct a value

- Tap an editable field, even if it already has focus. A cyan border identifies the target. The keyboard opens on **123**. Automatic focus, read-only displays and disabled controls do not open it.
- Check the field name and the value above the keys. Tap that value to place the caret. Use **All** to replace the entire value, **Clear** to empty it and **⌫** to erase to the left. Hold Backspace or a cursor arrow to repeat.
- The initial number is normally selected. Type over it or use **±** to change sign where allowed. **Step −** and **Step +** use the field's normal increment. Check the displayed range and decimal places. Enter the decimal separator shown on the key. In MDI use a period and the literal minus key.
- Tap **ABC** for letters. **⇧** changes case once and **Caps** keeps the selected case. MDI starts with uppercase letters. **#+=** opens punctuation and brackets. **More** includes æ, ø and å. Use **Space** between words and **↵** for a new line in notes. **123** returns to numbers and the full editing controls.
- **Prev** and **Next** move between editable fields in the same form. **Hide** folds the panel. Tap the field to continue. **Cancel** restores the value at the start of the current edit. Use the dialog's own Cancel to abandon the whole form.
- **Done** checks the entry and folds the keyboard. It does not press a dialog button, send MDI or load a job. Fix an incomplete or out-of-range number before finishing. Hide lets you leave an unfinished entry and revisit it while the field exists. Finish edits before replacing a form, saving or leaving the application.
- Valid local dimensions update the draft and preview as you edit. **Quantity** changes on Done to avoid removing copies while entering digits. Review the preview and any geometry errors before saving.

## Speed and simulation settings

Tap a FEED, RAPID or JOG value for precise entry. The nominal program feed on MATERIALS and the two delays on SIMULATION use the same staged entry. **Only Apply sends a keypad change to these controls.** Done and Hide leave the applied setting unchanged. A dashed amber border marks a pending value. Tap again to review it and choose Apply or Cancel. If the underlying setting changes, reopen and check it again.

Dragging a slider still changes the setting directly. **FEED ↺** still requests 100 percent. Selecting a material and changing simulation switches retain their existing effects.

## MDI

**Only tap EXECUTE when you intend to send the line.** In Touch, Done and physical Enter in the MDI editor leave the line for review. HISTORY opens the list. Tap a row to recall it, then tap the field to edit. Recall alone sends nothing.

In **Desktop**, Enter in the MDI editor requests execution immediately, including after a mode change. An accepted line clears and enters history. A rejected line remains available. Check DIAGNOSTICS for controller errors before repeating anything. See the [Operator Manual](operator-manual.md).

## Browse, draw and save

- Tap a shortened filename, job value or dimension label with a hint to read its details. Swipe a list or form to scroll. Tap an item to select it. Tap a selector and then a choice. On MATERIALS select the row and use EDIT. Scroll inside the form for the remaining fields. Save and Cancel stay outside the scrolling area.
- In a Touch file chooser tap a folder to enter it. Use the up button to go back a level. Select a file or tap the filename to type. Check the directory and extension, then use the separate Open or Save button. Existing filters, confirmations and file creation restrictions still apply.
- In CONVERSATIONAL use Gallery to search by name or number. Tap a card, then choose Replace feature, + Feature or + Part. Use **Multi** to select several part rows without Ctrl. Tap Multi again for ordinary selection.
- Drag on the drawing to pan. Pinch with two contacts to zoom on a supporting panel. The **−**, **+**, **Fit Sheet** and **Fit Job** buttons also work. These gestures leave part placement unchanged. Select the part and copy, then use **SHEET** X and Y for placement. Local X and Local Y belong to the feature.
- In Linear and Polar, tap a copy to suppress or restore it. In Polar, Pick centre changes the meaning of the next drawing tap. Review the pattern before applying it. Check **NEST** results and use **SAVE** for a new program and editable draft. **RESTORE** reads the JSON draft. **LOAD MAIN** is a separate guarded action. See [Shape gallery](shapes-patterns.md).
- On HELP / MACHINE I/O, tap the search field. Use FIND NEXT for document text. Machine I/O filters its route list as you type. External readers and diagnostic programs have their own controls.

## Interruptions and jogging

The keyboard folds on a page change or alarm. Check the status strip and the original field before resuming entry. In a Touch dialog the strip above the keyboard provides the same E-STOP, CYCLE STOP and mode controls. Close the dialog to return to the full screen.

**Touch jogging has only been tested with a mock controller.** Before relying on it, verify that the installed panel and driver deliver touch cancellation, release, contact identity and loss of capture. Mouse-only emulation cannot identify all of these events. Continuous jog requires one held direction. Lifting, leaving the button, a second contact or losing the active window ends that hold. A fresh press is required. An increment requests one step.

The screen's E-STOP requests a software stop. Keep the independent physical emergency stop available. Follow the [commissioning checks](commissioning.md).
