# Mesa V2 | Settings, language and seven themes

Implement this change in the active LinuxCNC plasma GUI. Read applicable AGENTS.md files and inspect the launcher, navigation, localization, preference storage, styles and custom drawing first. Work from the current checkout. Keep the implementation small and leave the reverted feature set out. Deliver working code and tests.

## Operator workflow

Append **Settings** after Reference in the existing bottom tab bar. Keep previous tab order, shortcuts and IDs intact. Check any index-based page routing. Use the existing page style and keep the persistent machine status and alarm areas visible. Leave Desktop/Touch where it is.

Add one compact group with two aligned, non-editable dropdowns, Language and Theme. Support mouse, keyboard and touch. Move the existing language control here and remove its old placement. This supersedes the earlier placement instruction. No duplicate controls, preview gallery, Apply button, confirmation dialog or extra preferences.

- English UI labels are Settings, Language and Theme. Norwegian Bokmål labels are Innstillinger, Språk and Tema.
- Always display **English** and **Norsk (bokmål)** in their own languages. Preserve the existing preference key, stored values and translation behavior. If the language feature is missing, implement live English and Bokmål localization using project conventions, with English as the fallback. Translate application-owned UI text, including dynamic messages and dialogs. Preserve user data, filenames, program text, commands, units and numeric parsing.
- Display the seven theme names below in the listed order. Keep names stable in both languages. Store the ID independently of display text and list position.
- Apply each choice immediately, stay on Settings and persist it independently in existing per-user GUI preferences. Restore both before first paint. Existing users keep their language and original appearance until they choose otherwise. Default to English and Original Yellow. Handle missing or invalid values independently. On write failure keep the session usable, report through existing nonblocking feedback and preserve unrelated preferences.

## Exactly seven themes

1. **Original Yellow** (`original_yellow`) preserves today's black and yellow styling, including custom drawing. Capture the baseline before editing. Returning to it must clear every override. The new tab and relocated selector are the only intended structural changes.
2. **Industrial Yellow** is a separate, more restrained version. Use dark headers, white labels, subdued borders and yellow highlights for active controls, selected tabs, sliders and coordinates. It must be visibly different from Original Yellow.

Use these six additional palettes. Values are hexadecimal RGB. Adjust foregrounds where needed for legibility.

| Theme | ID | Background | Panel | Header | Accent | Text | Border | DRO |
|---|---|---|---|---|---|---|---|---|
| Industrial Yellow | industrial_yellow | #10100C | #191910 | #302F22 | #FFEB00 | #F0F0E8 | #565644 | #FFEB00 |
| Graphite Blue | graphite_blue | #11151B | #1C232D | #293545 | #399BFF | #E4EAF1 | #394657 | #64C5FF |
| Industrial Light | industrial_light | #DCE1E5 | #F1F3F5 | #BCC8D2 | #006D91 | #17232D | #929FA9 | #003B59 |
| Titanium Orange | titanium_orange | #141414 | #222222 | #343434 | #FF8500 | #ECECEC | #484848 | #FFAA42 |
| Midnight Cyan | midnight_cyan | #080F17 | #101D29 | #193044 | #00D4E8 | #D9E7EF | #284455 | #55F3FF |
| Classic Green | classic_green | #080D09 | #101A12 | #1C3222 | #44DC77 | #D1E8D7 | #34513B | #72FF94 |

## Implementation boundaries

- Use one palette registry and shared styling mechanism appropriate to the actual toolkit. Reuse existing styles. Keep geometry, font sizes, spacing and touch targets stable. Avoid six copied stylesheets, page duplication, new dependencies or a new settings framework.
- Cover every existing tab, panels, labels, navigation, buttons, sliders, DRO, input fields, dropdown popups, tables, scrollbars, tooltips, dialogs and custom-painted controls. Include widgets created after a switch. Check hover, pressed, selected, focused, disabled and checked states. Choose contrasting text on accent fills, especially yellow. Keep focus visible.
- Keep the toolpath canvas and G-code editor dark in all themes, including Industrial Light. Ensure contours, grid, bounds, dimensions, line numbers, comments and current line stay distinguishable. Reuse existing drawing and highlighting features. Do not add a parser or new path tracking.
- Preserve existing safety and state indications, including E-stop, alarms, faults, interlocks, torch disabled, dry run and simulation. Keep their styling independent from theme accents. Preserve labels and state cues. Never let a decorative accent imply readiness or an enabled command.
- Restyle and retranslate in place. Avoid recursive selection events, duplicate connections and controller callbacks during initialization or switching. Keep the loaded job, active line, zoom, pan, DRO, machine mode, overrides, unsaved edits, MDI draft/history and Desktop/Touch mode intact. A language change must keep the theme and vice versa.
- Do not change HAL, INI, PLC, motion, PHC, interlocks, machine command logic or G-code execution. Opening Settings, changing preferences and restoring them must issue no machine commands. Respect existing navigation and input safeguards. Package any new resources for installed use.

## Verification and handoff

Use simulation, mocks or an offline GUI only. Do not operate hardware.

1. Run relevant project tests. Add focused checks for seven unique IDs, defaults, upgrade from saved Norwegian with no theme, invalid settings, persistence, failed writes and independent changes.
2. Exercise all seven themes in both languages. Switch repeatedly, including Light → Classic Green → Original Yellow. Compare the restored appearance with the baseline. Verify one selector per preference and correct tab routing.
3. Check the 1920 × 1080 operator layout and smallest supported window in Desktop and Touch modes. Inspect Norwegian tab labels, dropdown lists, disabled controls, status indications, custom drawing and a newly opened dialog. Check for clipping and leftover colors.
4. Verify a restart from a different working directory restores both choices. Confirm switching preserves job and editor state and produces no controller commands using available mocks or logs.
5. Summarize changed files, preference keys, tests run and any unverified checks. Include representative screenshots if the simulation supports capture. Report limitations accurately.
