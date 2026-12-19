# Mesa V2 Conversational verification

The [operator guide and coverage matrix](../../docs/shapes-patterns.md) includes the 50 numbered drawings, their reference pages, letter mappings, implementation choices, default contour roles, export status and all 12 shipyard fixtures. Use **Conversational → Gallery** for the shapes, **Linear** or **Polar** for patterns, and **Help → Shape gallery** for searchable instructions. To inspect a packaged example, extract the examples archive and RESTORE a JSON file. The archive includes 62 presets and the three pattern examples. These are offline drawing examples with illustrative process settings.

## What changed

- Under `qtvcp/screens/mesav2/`, `catalog.py`, `fabrication.py` and `gallery.py` define the cards, forms, nominal and compensated geometry, plate diagrams and vector sketches. `profiles_xy.py` carries the same line and arc paths through transforms to the existing job writer.
- `patterns.py` resolves placements, exclusions and independent copies. `pattern_panel.py` edits a temporary draft. `workspace.py`, `drawings.py` and `nesting.py` integrate selection, history, job persistence, construction marks, grouping, stock and collision checks.
- `mesa_reference.py` registers `docs/shapes-patterns.md`. `docs/making-parts.md` links to it.
- Under `tests/`, `fabrication_examples.py` feeds `test_fabrication.py` and `capture_fabrication.py`. `render_operator.py` installs the capture hook only into temporary screen copies. `simulation_checks.py` adds a two-ring case to the existing shapes suite.
- This directory contains the screen captures, three geometry reports and this summary. No PDF scans are packaged. The source bundle contains changed files for the existing checkout. It assumes the other Mesa V2 modules are present.

## Verification

| Check | Result |
|---|---|
| Offline suite | 56 tests passed. All 62 presets have expected metric bounds, ordered contour roles, invalid dimensions, focus labels, rendering and JSON round trips. |
| Native LinuxCNC parsing | 48 Burny defaults and all 12 fabrication defaults passed. Compared feed and arc path lengths with the preview, one header and footer, per-contour PHC waits and unique paired conditional labels. Two additional defaults deliberately reject output. |
| Linear features | 500 × 200, Ø16, (50,40) to (450,160). 15 openings, one shell. Suppressing the centre leaves 15 contours. Diameter edit, undo, redo, file save and restore passed. Cancel preserved selection, program and history with no loader call. |
| Flanges | OD 400, bore 200, PCD 320, 12 × Ø18 at 15° + 30° increments. Six linked positions at 450 pitch gave 72 bolts, six bores and six outlines. |
| Polar | Five slots over 180° at R150. Tested endpoints, orientation, reversed travel, one instance, 360° duplicates, exclusions, offset pivot, PCD and equivalent exploded output. |
| Performance | 100 × 100 holes on a plate, 10,001 contours. Dedicated run took 1.80 s to validate, 0.48 s for job construction plus cached preview, and 39 ms mean per 650 × 420 pan repaint over four grabs. Full suite with concurrent screen capture measured 2.13 s, 0.59 s and 34 ms respectively. These are local timings. |
| Compatibility | Existing explicit array poses survived reload. A pre-change 3,017-byte flange program matched byte for byte. SHA-256 `04e1349672ebb449448c4a408394d28ce22a4cc74aeb19ed53248211626df6cf`. |
| Controller separation | HAL, production and simulation INIs, tool table, materials, CAM posts and existing NC files match the starting snapshot. Only the disposable simulation ran. No hardware commissioning or physical cutting was performed. |

The real QtVCP capture hook checked that no program loaded, arming stayed low, and live command, corner hold, operating permission and digital outputs 00/01 were low after editing. It checked disabled Save and Load for 05. The geometry harness registered both displays with no tab displacement or movement among 72 monitored widgets at any tested size.

## Screenshots

| View | 1280 × 720 | 1366 × 768 | 1920 × 1080 |
|---|---|---|---|
| Numbered library | [1280](gallery-1280.png) | [1366](gallery-1366.png) | [1920](gallery-1920.png) |
| Shipyard cards | [1280](shipyard-gallery-1280.png) | [1366](shipyard-gallery-1366.png) | [1920](shipyard-gallery-1920.png) |
| Adapter plate | [1280](shipyard-1280.png) | [1366](shipyard-1366.png) | [1920](shipyard-1920.png) |
| Linear features | [1280](linear-1280.png) | [1366](linear-1366.png) | [1920](linear-1920.png) |
| Polar slots | [1280](polar-1280.png) | [1366](polar-1366.png) | [1920](polar-1920.png) |
| Six flanges | [1280](nest-1280.png) | [1366](nest-1366.png) | [1920](nest-1920.png) |
| Continuous chain | [1280](chain-1280.png) | [1366](chain-1366.png) | [1920](chain-1920.png) |
| Shared cut blocked | [1280](shared-preview-1280.png) | [1366](shared-preview-1366.png) | [1920](shared-preview-1920.png) |

## Simulation and limitations

The [isolated shapes run](simulation.txt) passed twice, including the nine original editor shapes and a new linked pair of 22 mm OD rings with 10 mm bores. The second run counted four simulated PHC cycles and 116 trajectory samples for the pair. The largest sampled deviation for the pair was 0.0034 mm relative to the native preview. The simulation host reported an unexpected real-time delay before the first shape and two slow task loops, approximately 119 and 143 ms, near startup and shutdown. The first run logged a slow loop after PASS. These results verify function only. Timing on the simulation host remains unresolved. No production latency or cut quality was measured.

- 05 requires shared-cut processing and 07 requires multiple torches. The chain diagrams on 15, 47 and 48 show linked or shared paths only. Their independent modes are separately selectable and parsed. 04 and 06 are single-pierce continuous paths. Plate-corner approach guides add no machine moves.
- On 40 the illustrated heights take precedence over the prompt names. On 49–50 the P labels take precedence over the inconsistent numbering. The third position on 50 is interpreted as the right neck. The alternate placements on the damper drawing can be composed manually. Repeat presets use Mesa local axes, stock settings and explicit positioning.
- The collar uses holes within the split lands. The ellipse uses chords and semiaxis growth. The angle for the Different lead departure on 02–03 is 45° into scrap. These are design choices to review against the intended drawing.
- Numeric entry, straight-edge selection, pick centre and click suppression are provided. There are no draggable dimension handles. Below four screen pixels in dense views, tiny holes use simplified markers. Use zoom for details. Old explicit arrays retain each pose. Use unlocked single placements for multi-selection and explode up to 500 editor entries.
- Examples illustrate geometry. Process setup, physical constraints, part ratings and material suitability require independent review.

## Reproducing the checks

From the Mesa V2 checkout use the system Python with PyQt5 and LinuxCNC installed. The last two commands require a private test display at least 1920 × 1080 and a free LinuxCNC slot. Both use disposable copies of simulation.ini. The shapes suite runs simulated motion.

```sh
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py' -v
/usr/bin/python3 tests/render_operator.py screenshots/fabrication fabrication
/usr/bin/python3 tests/run_simulation.py shapes
```

The [offline test log](offline.txt) includes timing measurements. Geometry reports accompany the PNGs at all three resolutions.
