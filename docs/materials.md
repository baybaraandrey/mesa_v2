# Materials and speed

**Unverified examples.** Both stores received the same 67 profiles. ID 0 is the original local QtPlasmaC metric simulation default. The other 66 entries come from a [community QtPlasmaC material file](https://github.com/cdedwards/qtplasma/blob/a6da08b4b41e4cad10734e271081f7615d869359/qtplasma_material.cfg). There is no verified Kjellberg process data in this library. Verify each profile against approved equipment and process documentation before physical use.

## Imported profiles

The [QtPlasmaC manual](https://linuxcnc.org/docs/2.9/html/plasma/qtplasmac.html) describes per-machine material files. This one-time import covers every numbered record in the selected file, IDs 1–65 and 249. It includes 27 mild steel, 25 stainless steel, 12 aluminium and two center-spot records. Original settings and unhandled fields are preserved in Notes. Source SHA-256 is `3a26e2e4537c9f8cf0d89a839146893c95acd86dec1edadf1fa744bc2778408b`.

- The [source INI](https://github.com/cdedwards/qtplasma/blob/a6da08b4b41e4cad10734e271081f7615d869359/qtplasma.ini#L149-L152) uses inches. Lengths and feeds were multiplied by 25.4 and rounded to the editor's three decimals. Thickness comes from size labels. GA entries use nominal thicknesses from the [Cascadia Metals steel and stainless tables](https://www.cmetals.com/resources/gauge-chart/). A thickness of 0 means unknown.
- Zero in a current, voltage or height recommendation means unspecified or withheld. In IDs 6 and 7 the current conflicts with the name. ID 249 has an unusual height of 3.125 inches. The corresponding recommendation fields were left at zero and the original values retained in Notes.
- The source includes 26 feeds above the configured 6000 mm/min maximum. The records preserve those values for comparison. Machine limits and the 120% override cap still apply. Edge-start and spotting labels do not alter the G-code or create special cycles.
- Changes to this file take effect when Mesa V2 starts. Restart before editing profiles if the database was replaced while the screen was open. The physical profile store remains separate.

## Profiles

On MATERIALS use **ADD** to create a unique ID and name, material, thickness, cutting speed, kerf, current, arc voltage, pierce and cut heights, pierce delay and notes. Use a positive cutting speed in mm/min. Highlight a row to inspect it. **EDIT** then Save replaces it. **DELETE** asks for confirmation. Edits are locked during execution.

Simulation saves to `materials/profiles.json`. Production saves to `materials/machine_profiles.json`. The copy was made once. Editing a profile in one store leaves the other unchanged. Selection is session-only. A malformed file locks editing to avoid overwriting the source. Back it up, repair the data and restart.

## Select and adjust

**NOMINAL PROGRAM FEED** starts at 3000 mm/min. The last positive value you enter is reused for new external files and after a restart. Simulation and machine settings are stored separately in simulation.prefs and machine.prefs. Check the value against the main cutting F in each file, converting inch feeds first. The remembered value does not rewrite the G-code.

A different filename clears the material preset and returns FEED to 100%. A generated job supplies its own nominal F and applies any chosen preset without replacing the remembered value. A zero entry shows SET FEED and blocks arming and material application until a positive value is set. Zero is never saved.

**SELECT** applies the highlighted profile once. **SELECT NONE** restores 100% while idle. Changing the active profile or nominal value calculates a new preset. Deleting the active profile clears it. A manual change persists until another explicit setting or program change.

```
preset % = 100 × material speed / nominal F
1500 / 2000 → 75%
2500 / 2000 → 125% requested → 120% cap
```

At 75%, F2000 and F1000 yield targets of 1500 and 750 mm/min respectively. The slider shows controller status. Acceleration, limits and corners can lower actual speed. The preset can be fractional. M49 or M50 P0 suspends its effect.

CornerHold compares actual trajectory velocity against the selected **material** speed, otherwise the **program nominal** speed. Both are divided by 60 for HAL. Adjusting FEED leaves that reference intact. A slow override can deliberately sustain hold.

Only cutting speed affects the controller. Kerf belongs in CAM. Apply verified current and process settings at the source and voltage, heights and timing at the PHC where supported. No voltage, current or height is sent from this form.
