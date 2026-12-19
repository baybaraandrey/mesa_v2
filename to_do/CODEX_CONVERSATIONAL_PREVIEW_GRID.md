# Add an adaptive metric grid to the Conversational job preview

Implement and test this change in our existing Mesa V2 LinuxCNC plasma GUI. Preserve the completed Conversational tab. The operator should be able to answer three questions at a glance.

- Where is the part relative to the job origin and sheet edges?
- How much sheet does the whole nest occupy?
- What distance does one grid square represent at this zoom?

## Scope and inspection

Read applicable AGENTS.md and inspect the existing preview renderer, camera, stock and part models, units, origin conventions, selection, zoom/pan/fit handlers, theme and tests. Identify the actual world-to-screen transform and its inverse. Use the existing toolkit and rendering pipeline. Implement this in the large Conversational job preview for single parts, groups and nests. Leave the small dimension sketch and unrelated screens alone.

This is a visual aid only. Do not snap, round, move or modify geometry. Preserve picking, dragging, nesting, validation, offsets, generated G-code and all controller behavior. Do not change HAL, INI, machine state or execution. Use offline fixtures or isolated simulation only.

## What the operator sees

1. Draw a subtle CAD-style grid behind the job. Paint the background and stock fill first, then minor and major lines, then the stock border, margins, axes and actual toolpaths. Keep the grid visible on the sheet and dimmer outside. Preserve existing meaning of colors. Use thin solid neutral lines, slightly stronger majors, crisp readable numbers and restrained contrast. Keep selection, kerf paths, leads, rapids, pierces and warnings visually dominant. Reserve alarm colors for their existing purpose.
2. Add slim fixed rulers at the bottom and left with ticks aligned exactly to grid lines. Show signed X/Y values at major ticks, one unit indicator per ruler and a clear zero. Keep text upright, use tabular digits, avoid clipping and skip colliding labels. Reserve the ruler corner once. Keep the viewport stable as values change. Label the actual job origin with a small cross and X/Y direction marks. When zero is off-screen, keep true ruler values and never fake an origin at the viewport corner.
3. Use the coordinate frame of the planned job. State its name in the preview, e.g. “Job XY”. Distinguish the sheet corner from job zero when offset. Use G54 or machine coordinates only if verified by the application. Never imply that the preview confirms real plate placement or live torch position. If stock is undefined, show the grid and job origin without inventing stock bounds.
4. Add a compact scale key showing both major and minor intervals, e.g. “Major 0.5 m · Minor 0.1 m”. Include a short bar exactly one major interval wide where space permits. Keep exact cursor X/Y in mm for metric jobs even when rulers show metres. Label units explicitly. Show cursor coordinates only inside the plot. Reuse an existing status strip if possible.
5. Provide a clearly visible Grid toggle, on by default. Persist it through existing GUI preferences if available. Toggling the grid must preserve camera position, selection, rulers, stock outline and origin. Reuse or add Fit Sheet and Fit Job actions. Fit Sheet frames the actual stock. Fit Job frames the complete job including leads, with padding. Disable unavailable actions. Keep existing wheel, pan, touch and selection interactions intact.

## Adaptive spacing

Implement a small testable spacing function independent of the GUI. Derive scale from the current transform in logical screen pixels per physical mm. Convert internal units explicitly at the display boundary. Preserve any existing inch mode and never change program units. Keep equal physical spacing on both axes.

- Target roughly 100 logical pixels between major lines. Compute desired_mm = 100 / pixels_per_mm. Choose a nearby interval from 1, 2, 5 times powers of ten, including fractional mm. Prefer roughly 65–160 px and allow room for long ruler labels. Skip labels where needed without losing grid alignment.
- Start with five subdivisions per major interval. Prefer four for a 2-series step when that gives cleaner values. Suppress minor lines below about 10 px separation. Update the key to reflect what is actually drawn.
- Use metres for large-scale views and mm for detail. Suggested initial rule: when the major step is at least 200 mm and the longer visible span is at least 2000 mm, use metres. Otherwise use mm. Add hysteresis around interval and unit transitions to prevent flicker. Both axes switch together. Panning alone must never change the scale or units. A part far from zero must still get mm rulers when zoomed in.
- Derive decimal precision from the interval so adjacent labels stay distinct. Trim redundant zeros and suppress negative zero. Always label the actual distance between lines. Never change stored dimensions or input field units.
- For each axis, inverse-map the visible plot bounds into job coordinates. Enumerate integer line indices from ceil(min/step) through floor(max/step), including negatives. Compute each coordinate as index × step. Anchor all lines to job zero, independent of sheet position, viewport and selected part. Use the same camera as the geometry, including Y inversion and ruler insets. Do not maintain a second camera.
- Draw only visible lines, batched where practical. Clip to the plot, keep line widths stable on high-DPI screens and avoid a scene object per grid crossing. Handle empty views, zero size and invalid scales safely. Repaint on existing camera, resize, unit and stock changes without regenerating toolpaths. Cursor motion should only update lightweight overlays.

Illustrative targets for a 1200 logical pixel wide plot after fitting, before hysteresis. These spans describe the visible world width, not the part size.

| Visible width | Major | Minor | Ruler unit |
|---|---|---|---|
| 12,000 mm | 1 m | 0.2 m | m |
| 6,000 mm | 0.5 m | 0.1 m | m |
| 600 mm | 50 mm | 10 mm | mm |
| 60 mm | 5 mm | 1 mm | mm |
| 12 mm | 1 mm | 0.2 mm | mm |

## Placement feedback

Make exact placement easy to check without counting squares. When a part or group is selected, show its transformed nominal bounding box, X min, Y min, width and height in mm. Add subtle projection ticks on the rulers for its X/Y extents. When nothing is selected, show overall nest extents. Use actual transformed geometry including arc extrema. Holes, rotation, mirrored groups and offsets must work correctly.

For rectangular stock, show signed distances from the selected nominal bounds to the four sheet edges in a compact readout. Negative means outside. Example: a sheet spanning X=0…6000 and Y=0…2000 mm with a 300 × 200 mm rectangle starting at (1250, 400) has L=1250, R=4450, B=400 and T=1400 mm. Label these as nominal edge distances. Preserve separate existing validation for kerf, leads, margins and collisions. For irregular or missing stock, hide unsupported distances. Never report cutting clearance based on the nominal box alone.

Keep the view uncluttered. Prefer existing status/selection areas and collapse secondary details on narrow screens. No floating panels over geometry, no new modal workflow and no hidden machine controls. Add a short entry to existing operator help explaining the units, origin, grid toggle, fit actions and edge distances.

## Acceptance and handoff

- Test spacing, subdivisions, precision, hysteresis, negative coordinates and the example scales. Confirm panning across zero and zooming around the cursor keep corresponding grid and geometry points aligned within one logical pixel. Check resizing and display scaling.
- Render an empty view, a single part, a rotated mixed nest on a 6000 × 2000 mm sheet, an offset stock origin and a close-up of a hole. Verify the numerical edge example and a partially outside part. Check that a known 1000 mm coordinate reads 1 m when zoomed out and 1000 mm in detail.
- Verify no overlap or clipped labels at supported minimum and normal screen sizes. Confirm that the grid never intercepts selection or dragging. Check large nested jobs for responsive pan and zoom. Compare generated G-code before and after toggling, zooming and panning on identical fixtures. It must remain unchanged.
- Run the project's relevant regression tests. Provide before/after screenshots at sheet and detail scales, changed files, test commands and results, and any unresolved limitations. Report any checks you could not run. Complete implementation and verification in this task.
