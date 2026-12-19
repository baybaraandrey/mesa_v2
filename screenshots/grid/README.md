# Conversational Job XY preview

The operator instructions are in [Making parts](../../docs/making-parts.md). Grid defaults on. The existing per-profile preferences store `conversation_grid`. Old drawing files retain their numeric grid field for compatibility. It no longer sets display spacing.

## Screen comparison

Each pair uses the same rotated flange copies, angled slot and rounded rectangle on 6000 × 2000 mm stock. The detail centres on a 124 mm bolt hole in the first flange at 18× zoom. The rulers and readout take space within the original preview panel.

| Window | Sheet before | Sheet after | Hole before | Hole after |
|---|---|---|---|---|
| 1280 × 720 | [Sheet](before/sheet-1280.png) | [Sheet](after/sheet-1280.png) | [Hole](before/detail-1280.png) | [Hole](after/detail-1280.png) |
| 1366 × 768 | [Sheet](before/sheet-1366.png) | [Sheet](after/sheet-1366.png) | [Hole](before/detail-1366.png) | [Hole](after/detail-1366.png) |
| 1920 × 1080 | [Sheet](before/sheet-1920.png) | [Sheet](after/sheet-1920.png) | [Hole](before/detail-1920.png) | [Hole](after/detail-1920.png) |

- [Nest bounds](after/nest-1366.png) and [Grid off](after/grid-off-1366.png) preserve the same view.
- [Single part](after/single-1366.png) shows the 300 × 200 mm plate at (1250, 400) with L 1250, R 4450, B 400 and T 1400 mm.
- [Offset stock](after/offset-1366.png) distinguishes job zero from the sheet corner at (−350, −120) mm.
- [Outside stock](after/outside-1366.png) reports L −25 mm and retains the export block. [Undefined stock](after/empty-1366.png) shows the grid without sheet edges.

## Implementation

- `qtvcp/screens/mesav2/drawings.py` changes the large Plot only. The original screen calculation used the widget centre, pan and a scaled, Y-inverted difference from the frame centre. The new centre is the drawable rectangle's midpoint after fixed ruler and status insets. For a scale s in logical pixels per mm and projected job zero (u₀, v₀), screen coordinates are (u₀ + sx, v₀ − sy). The inverse gives ((u − u₀)/s, (v₀ − v)/s). Geometry, grid, rulers, projection marks and cursor share this camera.
- `qtvcp/screens/mesav2/metric_grid.py` selects 1, 2 or 5 times a power of ten near 100 logical pixels, with hysteresis for interval and unit changes. Both axes share one interval. Conversational jobs are metric. Only ruler and scale text can convert to metres.
- `qtvcp/screens/mesav2/workspace.py` connects Grid, Fit Sheet, Fit Job, copy selection and Nest bounds. The plot reuses the completed layout's transformed curves, including cardinal arc extrema, and caches display paths. Nominal bounds exclude kerf and leads. Fit Job includes both. The stock model supports rectangular sheets only.
- `docs/making-parts.md` provides operator help. `tests/test_metric_grid.py`, `tests/capture_grid.py` and `tests/render_operator.py` cover rendering and verification. This folder contains the screenshots, JSON geometry reports and G-code digests.

## Reproduction and results

Run the first two commands offline. Run the last two on an unused test display with the controller slot free. The capture and simulation harnesses copy the simulation profile to temporary directories. These runs used a private 96 dpi Xvfb display with software rendering.

```sh
/usr/bin/python3 -m unittest discover -s tests -p 'test_*.py' -v
QT_SCALE_FACTOR=2 /usr/bin/python3 -m unittest discover -s tests -p test_metric_grid.py -v
/usr/bin/python3 tests/render_operator.py screenshots/grid/after grid
/usr/bin/python3 tests/run_simulation.py shapes
```

The before images used the same capture hook with a snapshot taken from the working tree before editing. The old renderer needed its original centre calculation to target the same hole.

- All 45 offline tests passed, including all 9 grid tests. All 9 also passed with Qt scaling at 2×. Tests exercise negative and fractional indices, all five requested spans, 1000 mm as 1 m and 1000 mm, selection, mirrored groups, pan, zoom, resizing, tick alignment within one logical pixel and label rectangles.
- At 1280 × 720, 1366 × 768 and 1920 × 1080 the isolated screen harness passed all 72 monitored controls with zero displacement. It checked simulated outputs, including both motion digital outputs, with no job loaded or armed during the captures.
- The before and after mixed job produced the same SHA-256 at all three sizes, `e5f1272b032ac817752b21a26e0080891cee37345664a263c3137fb6f78ec3de`. Tests also compared program bytes across view changes.
- The 120-copy, 1200-contour case averaged 66.8 ms per pan/zoom redraw at 1× and 170.6 ms at 2× across 12 offscreen grabs, including image capture. Dense jobs can feel slower at 2×. The test rejects any curve retessellation during camera changes.
- All nine shapes passed with simulated I/O on the original and updated screens. The updated run logged two LinuxCNC task-loop cycles over 100 ms (126 ms peak). The original run had zero over 100 ms (97 ms peak). An earlier development run logged one (135 ms peak). The screen capture runs logged none. These samples do not establish the cause or qualify hardware timing.

No physical machine, touchscreen or physical high-DPI monitor was tested. The dimension sketch, motion logic, HAL, INI files, CAM posts and G-code generation remain unchanged.
