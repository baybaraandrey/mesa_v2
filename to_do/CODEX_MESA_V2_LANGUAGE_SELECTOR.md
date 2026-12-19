# Mesa V2 | English and Norwegian language selector

Implement one feature in the current, reverted version of our LinuxCNC plasma GUI. Let the operator switch between English and Norwegian Bokmål and remember the last selection. Keep the change small. Do not restore the reverted milestone, redesign screens or add unrelated functionality.

## Operator experience

- Add one compact, non-editable language dropdown in the existing header near the Desktop/Touch switch if space permits. Otherwise use an existing settings area. Keep machine controls and alarms visible. Support mouse, keyboard and touch. No new tab, dialog, flags or Apply button.
- Always show the two choices in their own languages, **English** and **Norsk (bokmål)**. Display the current selection. Use stable settings values such as en and nb_NO.
- On first launch use English regardless of the operating system language. On selection, update visible text immediately and save the choice in the existing per-user GUI preferences. Restore it before rendering the first screen on subsequent launches. Missing, invalid or unavailable language data must fall back to English. A failed preference write must not crash the GUI or overwrite other settings.
- Switching languages must preserve the current tab, unsaved edits, MDI draft and history, loaded job, zoom, selections, touch mode and controller state. Do not restart the application or reconstruct the main window.

## Implementation

Read applicable AGENTS.md and inspect the active launcher, toolkit, settings and existing translation support. Reuse the project's localization mechanism or the smallest appropriate toolkit-native solution. Keep translations in maintainable local resources. Include them in the installed application and verify loading from a different working directory. No online translation service or new heavy dependency.

Translate application-owned operator text throughout the existing GUI, including menus, controls, dialogs, tooltips, status messages, validation errors, touch keyboard actions, Conversational shapes and dimension labels, and built-in operator help. Update both currently displayed and newly created widgets. Use concise, consistent Norwegian workshop terminology. Preserve placeholders, units and keyboard shortcuts. Fall back to the English source for missing translations. Never show blank labels or internal translation keys.

Keep program logic independent of translated strings. Use stable IDs for commands, shape types, material records and saved jobs. Preserve user-entered content, filenames, G-code, MDI commands, HAL names, INI keys, raw controller messages and technical references. Translate surrounding explanations. Keep decimal handling, numeric parsing, file formats and generated G-code unchanged in both languages. Do not change the system locale, HAL, INI, motion or PHC behavior.

## Verify offline

1. Start with empty preferences on a Norwegian system. Confirm English. Select Norsk (bokmål), restart and verify Norwegian. Switch back and verify English survives restart.
2. Toggle repeatedly with a mock controller, an unsaved Conversational job and an MDI draft. Confirm no lost data, duplicate callbacks, unintended submissions or machine commands.
3. Check dynamic messages, dropdown selections and dialogs opened after switching. Test missing translations and invalid settings. Check both languages in Desktop and Touch at the smallest supported resolution for clipping or hidden controls.
4. Generate the same job in each language and compare the output. Run relevant regression tests. Use only mocks or isolated simulation. Do not start the production machine or deploy changes.

Deliver the implementation, a brief file summary, test results, one screenshot per language of the same screen and any remaining untranslated application text. Stop at this feature.
