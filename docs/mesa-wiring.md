# Mesa 7i97T wiring reference

**Terminal identification only. No as-built circuit has been approved.** Verify board revision, connector view and polarity with equipment isolated. Use the [originals](manuals/README.md). The arrows below identify signal direction. They omit supply, protection and return paths.

## Board and axes

The 7i97T V1.2 manual identifies P3 pin 1 as +5 V and pin 2 as GND. Apply only the specified 5 V supply. Ethernet uses hm2_eth at 10.10.10.10. Confirm actual jumpers, firmware, dedicated interface and watchdog before commissioning. The INI board stem is `7i97`.

```
        Mesa              legacy drive notes
X PWM0 → TB3 4/3    → X J1 4/5 command +/−
Y PWM1 → TB3 8/7    → Y J1 4/5 command +/−
X encoder → TB1 1–8 → encoder.00
Y encoder → TB1 9–16 → encoder.01
```

TB3 pairs above are AOUT/GND. The CMC drive destinations come from project notes and require continuity checks. Both loops retain 75 kHz PWM, offset mode, dither, scale 10 and encoder scale −1688. The Y scale is provisional. Verify feedback direction and count per distance independently.

| TB1 signals | X | Y |
|---|---|---|
| QA and /QA | 1,2 | 9,10 |
| QB and /QB | 4,5 | 12,13 |
| Index pair | 7,8 | 15,16 |
| GND and +5 V | 3,6 | 11,14 |

Check differential input jumpers, encoder supply capacity and existing power before connection. No index homing is configured. Each joint enables its PID and PWM in HAL. TB3 ENA0 −/+ is 1/2 and ENA1 −/+ is 5/6. The manual describes polarized floating switches with ENA0–3 switched together. Do not infer independent drive disconnects or a commissioned enable circuit from HAL.

## Limits and home

TB4 IN0 pin 1 is X home/negative limit. IN1 pin 2 is X positive. Common is 3. IN2 pin 4 is Y home/negative limit. IN3 pin 5 is Y positive. Common is 6. All four use inverted logic for the planned NC contacts. Check switch wiring, field supply and polarity. Positive limit during homing drives the respective joint amp-fault input while ordinary limits are masked.

## CNC connector cross-reference

From V2 `hal/phc_io_mesa.hal`, Mesa V1.2 PDF p. 17 and Sensor PHC 806150 pp. 29–32.

| Function | Mesa TB5 | PHC CNC DB25 |
|---|---|---|
| CycleStart → | OUT0 13− 14+ | 11+ 23− |
| CornerHold → | OUT1 15− 16+ | 10+ 22− |
| Permission → | OUT2 17− 18+ | contact 14 and 1 |
| Motion ← | IN8 1 | 17+ 4− |
| Error ← | IN9 2 | 15+ 2− |
| Retract ← | IN10 4 | 16+ 3− |

TB5 pin 3 is common for IN8/9. Pin 6 is common for IN10/11. Outputs are non-inverted SSR channels. Inputs use the direct inmux pins. Voltage and continuity at these channels remain unverified.

- PHC CycleStart and Auto Disable are isolator inputs. Motion, Error and Retract are isolator outputs. SW6 must indicate all errors for the V2 contract. Breakaway-only reporting is insufficient.
- PHC field supply outputs are +12 V at 12, 24, 13, 25 and field common at 6, 19, 8, 20. Figure 15 and adjacent interface diagrams show circuit alternatives. Verify source/sink design, current budget, isolation and field returns before choosing a circuit. Do not parallel supplies.
- Mesa isolated input range is ±4 to ±36 V. The isolated output table lists switched voltage up to +36 V and current up to 2 A (PDF p. 46). Ratings alone do not establish compatibility.
- **OUT2 is a logical assignment.** PHC Interlock requires contact closure at 14/1. Opening it removes PHC drive power. No verified contact circuit, safety relay, grounding plan, independent plasma inhibit, drive disconnect, E-stop feedback or source interface is documented here. Never infer direct SSR wiring or bridge Interlock.

The production enable input is held false in `hardware.hal` pending [commissioning](commissioning.md). Legacy documentation may include other axes. V2 has only X and Y.
