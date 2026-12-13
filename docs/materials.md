# Materials and speed

**Simulation profiles are examples.** No approved Kjellberg process table is included. The local Aluminium entry lists 1600 V. Treat that value as unverified and unusable. The [Sensor PHC catalog](https://partners.hypertherm.com/resources/resources-by-product/?ProductCode=SENSOR+PHC) lists a 50–210 V set-point range. Resolve the record against the actual equipment and process data.

## Profiles

On MATERIALS use **ADD** to create a unique ID and name, material, thickness, cutting speed, kerf, current, arc voltage, pierce and cut heights, pierce delay and notes. Use a positive cutting speed in mm/min. Highlight a row to inspect it. **EDIT** then Save replaces it. **DELETE** asks for confirmation. Edits are locked during execution.

Simulation saves to `materials/profiles.json`. The independent `materials/machine_profiles.json` starts empty. Selection is session-only. A malformed file locks editing to avoid overwriting the source. Back it up, repair the data and restart.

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
