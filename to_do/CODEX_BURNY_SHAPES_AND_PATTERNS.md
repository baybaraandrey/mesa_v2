# Expand Conversational with Burny shapes, shipyard templates and editable patterns

Implement this in the existing Mesa V2 LinuxCNC plasma GUI. Deliver working code, integrated help, tests and screenshots. Work through all sections in the same task. Preserve the current Conversational layout, adaptive grid, dimension sketches, stock preview, nesting, materials, existing jobs and machine behavior.

## First inspect the application and the source drawings

Read applicable AGENTS.md and git status. Locate the active GUI, shape definitions, sketch renderer, unit handling, contour and part models, transforms, job persistence, undo stack, nesting, toolpath generation, validation and postprocessor. Exercise a baseline job offline. Extend existing features rather than creating parallel implementations. Preserve unrelated edits.

Use the supplied Burny_50_Standard_Shapes.pdf. Pages 1–2 cover common parameters, page 3 has the index and legend, and shape N is on PDF page N+3. In the original burny_manual_book.pdf these are PDF pages 95–147, with shape N on N+97. These are scans. Render each relevant page and read the drawing, dimension definitions, notes and repeat diagram visually. Use the detailed pages to resolve orientation and topology. Do not infer dimensions from thumbnail proportions. Record any unreadable or ambiguous detail. Use original vector geometry in the app. Do not bundle manual scans into the product.

## 1. Standard shape library

Keep common tools one click away. Add a compact searchable gallery inside Conversational with All, Burny 01–50, Shipyard, Favorites and Recent filters plus useful categories. Support lookup by number, name and trade synonyms such as saddle, doubler, lug and PCD. Show recognizable vector thumbnails with cutouts, labels and Burny numbers. Include a numbered legacy view in the original order. Share geometry builders across families while keeping all numbered entries directly selectable with their correct variant preset.

Each entry must offer an editable form, a dimensioned sketch tied to field focus, useful validation, immediate job preview, Add/Edit, duplicate, transform, save/reopen, nesting and output where applicable. Reuse existing tools if equivalent. Show exact meanings of width, length, radius, hole center, pitch, edge distance and angles. Distinguish nominal dimensions from kerf and lead settings. Respect optional zero-diameter holes and zero radii only where supported. Convert original lettered dimensions into clear operator labels with the legacy letters available in help.

### Burny coverage checklist

| IDs | Required entry in numerical order |
|---|---|
| 01–03 | Rectangle, Circle, Ring |
| 04–07 | Chain Rectangle 1, Chain Rectangle 2, Chain Circle, Rip Cut |
| 08–10 | Flange, Split Ring, Ring Degrees (annular sector) |
| 11–15 | Straight Lug, Lug Frame, Slant Lug, Lift Lug, Wedge Pair |
| 16–21 | Straight Pipe Support, Slant Pipe Support, Vertical Projection, Slant Projection, Vertical Slot, Slant Slot |
| 22–25 | Octagon, Square Corner Radius In, Square Corner Radius Out, Square With Hole |
| 26–31 | Octagonal Frame, Frame Corner Radius In, Frame Corner Radius Out, Square Frame, Rectangular Frame, Universal Frame |
| 32–35 | Rectangular Hole, Vertical Hole, Horizontal Hole, Circular Hole |
| 36–42 | Beam Support, Truss Support, Angular Truss, Triangle, Beveled Rectangle, Trapezoid, Quad Side |
| 43–46 | Lap Joint, Slotted Plate, Lamp Base, CAM |
| 47–50 | L Bracket 1, L Bracket 2, BI Damper, Damper |

Keep a coverage matrix with one row per ID, reference page, fields, implementation, tests and differences. Check the actual contour count, repeat orientation, pierce options, tangent transitions and internal versus external roles. Preserve semantic differences between a hole, a loose blank and a frame. A lead shown in the drawing is not part of the finished profile.

04–07 are process-specific. Implement their layouts and paths according to the detailed sheets, including plate side, open paths and repeat direction as applicable. Keep continuous chain cuts separate from independent copies. Explicitly preview torch-on links, pierces, scrap and entry/exit. Never silently substitute ordinary arrays or introduce shared cuts. If a path depends on unsupported multi-torch hardware or unavailable process capability, provide a clearly labeled preview with export disabled for that mode and explain why. Do not enable hardware or invent machine commands to obtain parity.

## 2. Add these 12 practical shipyard and fabrication templates

Implement each as a named editable preset with its own relevant parameters. Reuse the underlying primitives, patterns and contour operations. Include a valid example for each in offline fixtures.

| Template | Main controls |
|---|---|
| Pipe penetration doubler | Round or rounded rectangular outer plate, pipe opening diameter, clearance per side, X/Y eccentricity, optional radial split |
| Split pipe collar pair | ID, OD, split angle, physical gap, optional mirrored tab holes, matched halves as a set |
| Pipe saddle with mounting feet | Pipe OD, radial clearance, seat depth, base width and height, foot extensions, fixing holes or slots |
| Stiffener clearance cutout | Angle, flat bar or T profile, web and flange sizes, clearance, root relief, handedness, host edge |
| Bracket knee | Unequal legs, heel relief, toe trims, straight or curved free edge, optional lightening opening |
| Scalloped web plate | Length, depth, corner relief radius, selected corners, repeated edge scallop pitch and count |
| Oval manhole reinforcement ring | Obround or ellipse, clear opening, rim width, optional fastener count and inset on the perimeter |
| Coaming corner insert | Inner radius, strip width, sweep, tangent straight extensions at each end, left/right hand |
| Machinery foundation plate | Length, width, corner treatment, mounting grid, adjustable slots, optional center opening |
| Pump or motor alignment shim | Width, length, open U-slot width, depth, end radius, entry side, optional extraction tab |
| Drain or ventilation grille | Frame size, edge lands, round holes or rounded slots, pitch, stagger, minimum remaining web |
| Flange adapter plate | Outer profile, bore, two independent bolt circles with their own PCD, quantity, hole diameter and clocking |

Describe these as flat fabrication geometry. Do not assign lifting capacity, pressure ratings, class approval or standard compliance. Use user-entered dimensions. Define whether an opening follows an ellipse or a constant-distance offset. Avoid silently treating those as equivalent. Edge-open notches must modify the host contour without duplicate cuts. A split must have explicit manufacturable geometry.

## 3. Two general-purpose pattern tools

Add Linear Pattern and Polar Pattern beside existing transform/array tools. Reuse any existing array engine and migrate older array jobs losslessly. Both tools must work on a selected part, multi-selection/group and internal feature such as a hole or slot within a host plate. Make the target explicit: “Repeat parts” or “Repeat features”. Repeating holes must leave one outer plate. Repeating a flange must copy its entire hole group.

### Common behavior

- Start from selection. Show a live ghost preview, seed marker, direction arrows, instance count and dimensions in the existing grid view. Provide numeric controls and optional draggable handles. Cancel restores the exact prior selection and geometry. Apply creates one undoable operation.
- Store an editable pattern with a stable seed reference or embedded seed, parameters, transforms and suppressed indices. Editing the seed updates every linked instance. Support suppress/restore by clicking a preview instance, reset exclusions, edit pattern, duplicate pattern and explicit Explode to independent items. Keep indices stable when changing counts. Reject circular dependencies. Undo/redo and reload must restore all settings.
- Count always includes the seed. Never render or export a second original. Show requested and active counts. Compose transforms from original geometry, without accumulating rounding. Use the existing unit and angle conventions. Keep local geometry, feature ownership, cut direction, arc centers and lead orientation correct.
- A part pattern is a rigid arrangement by default. Nesting must respect its spacing and orientation constraints. Offer an explicit way to release independent copies for repacking. Feature patterns stay attached to the host under every transform. Manual overrides must never silently break links.

### Linear Pattern

Support one direction or two independent directions. Default to X and Y. Provide count, pitch or total first-to-last span, angle, reverse and optional centered placement per direction. Allow selecting an edge as a direction. Optional stagger offsets alternate rows by a specified distance along direction 1. Distinguish pitch from clear gap. For a gap option, derive pitch from projected bounds and show the result.

For indices i and j starting at zero, translate by i × pitch1 × unit1 + j × pitch2 × unit2 plus any stagger. Centered mode centers the placement array on the reference point and replaces the seed display. Span mode divides by count minus one only for counts above one. Reject coincident placements and degenerate two-direction arrays. Keep a single row or column valid.

### Polar Pattern

Support a numeric or picked center, seed anchor, radius or PCD, start angle, clockwise/counterclockwise, count and Full Circle / Partial Arc / Angle Step. Default to the existing seed position relative to the chosen center. Make any change to seed position obvious in preview. Draw a temporary construction circle, center cross and angle arc.

- Full circle uses 360° / N. Exclude the duplicate endpoint.
- Partial arc includes both ends with sweep / (N−1) for N above one. Handle one instance without division by zero. Treat a full turn explicitly.
- Angle Step uses the supplied signed direction and increment. Detect duplicate positions modulo 360°. Reject zero radius for multiple coincident anchors.
- Offer fixed orientation, rotate with pattern, radial and tangential alignment with an optional angular offset. Define the local reference axis in the sketch. Rotate around each anchor correctly. A fixed-orientation slot must keep its original angle as its center travels around the circle.

## 4. Validation, performance and integration

Use a single resolved geometry source for sketches where appropriate, preview, hit testing, bounds, nesting, validation and output. Check invalid radii, impossible tangencies, self-intersections, nonfinite values, feature containment, duplicates, spacing, stock boundaries, lead collisions and remaining webs. Respect configured process limits and distinguish geometric errors from advisory process warnings. Include offending row/column or polar index in messages. Block invalid export. Do not silently omit parts.

Keep kerf compensation single and correct. Preserve internal-before-external cutting and the existing validated PHC sequence. Ensure unique LinuxCNC O-code block labels throughout repeated contours, especially the M66 timeout checks. Do not concatenate complete programs per instance. Keep one job header and footer. No changes to production HAL, INI, control logic, interlocks, commissioning or live operation. Do all tests offline with mocks or isolated simulation.

For large arrays, reuse seed geometry, cull off-screen instances and use spatial indexing for collision checks. Bound excessive count products before allocating. Keep interaction responsive and cancel obsolete preview work. Retain existing grid, rulers, zoom and sheet placement feedback. Add searchable offline help for each family and both patterns with illustrated examples.

## 5. Acceptance tests and delivery

1. Parameterize tests over all 50 legacy IDs and 12 new templates. Check known dimensions, holes, bounds, contour roles, valid and invalid inputs, sketch labels, edit/save/reopen and supported output. Validate asymmetric shapes against the drawings, not only screenshots generated by the new code.
2. On a 500 × 200 mm plate, repeat a Ø16 hole from (50, 40) with 5 columns at 100 mm and 3 rows at 60 mm. Expect 15 holes, last center (450, 160), one outside profile and 16 contours. Suppress the middle hole, change diameter, undo, redo and reload.
3. Create a flange OD 400, bore 200, 12 × Ø18 holes on PCD 320, start 15°. Verify 30° spacing, radius 160, 12 distinct centers and 14 contours. Repeat the complete flange in a 3 × 2 array at 450 mm pitch on suitable stock. Expect six flanges, 72 bolt holes, six bores, six outlines and 84 contours.
4. Place five slots over a 180° arc at radius 150 mm. Verify 45° intervals, both endpoints, clockwise reversal and fixed versus tangential orientation. Test one instance, a duplicate 360° endpoint, staggered rows, rotated groups, off-sheet cases and collisions after seed edits.
5. Compare offline parsed output with preview and verify PHC sequencing, distinct conditional labels and unchanged baseline jobs. Test a large grid such as 100 × 100 holes for responsiveness and report measurements. Verify no new output on Cancel.
6. Deliver the coverage matrix, implementation summary, changed files, tests run, results, limitations and screenshots of the gallery, shipyard template, linear feature array, polar pattern and nested patterned parts. Clearly distinguish verified output, preview-only cases and unresolved source details.
