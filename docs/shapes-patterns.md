# Shapes and editable patterns

The drawing colors described here use **Original Yellow**. Other [themes](touch-mode.md) change the colors of cuts and guide marks. The symbols stay the same.

Open **Conversational → Gallery**. Type a number, a name or a trade term such as saddle, doubler, lug or PCD. The Burny filter shows 01 through 50 in book order. Favorite toggles the selected card. Recent keeps the last 20 choices. Choose **Replace feature** to change the current drawing, **+ Feature** to add geometry to its part, or **+ Part** for a separate row. Double-click replaces the selected feature.

All dimensions are nominal millimetres. Width is horizontal, height vertical, Ø is diameter, R is radius and T is thickness. Local X points right. Positive angles turn counterclockwise from +X unless a field says otherwise. Finished profiles are yellow in the sketch and openings are cyan. Focus a dimension for its value, with a highlight on matching edges, radii, centres or pitch circles. The two outside dimensions show the complete local envelope. A hidden or inactive variant value has no effect on the current shape.

Use **Datum** for a shape's construction origin or **Lower left** for the minimum of its unrotated outlines. Local X/Y locate that origin within the part. Sheet X/Y move the entire part. Mirror, Flip, scale and the placement angle act on the group. The Job XY view includes the actual cut, leads, order, rapids and stock. Check both views before saving.

**PROCESS** sets material, programmed feed, kerf and lead lengths. Allow for one geometric kerf offset. Straight lengths are measured along the lead. Arc in/out uses a tangent quarter-circle with that chord length. Use zero for no added lead. Lead dimensions do not enlarge the finished part. Check the scrap side, available web and thermal spacing for your process. Zero kerf and reduced small-circle feed can produce nonblocking advisories. A valid drawing makes no claim about load capacity, pressure rating or approval.

## Linear Pattern

Select a row or a feature, then **Linear**. Choose **Repeat parts** for the complete group or **Repeat features** for the current geometry only. To combine several rows, Ctrl-click or Shift-click placed, unlocked single rows before opening the tool. Combine them before applying scale, reflection or patterns. Use **+ Feature** for an internal tool on one plate. Set ordinary circles or slots to Internal. Burny 32–35 already cut openings.

1. Set columns along direction 1 and rows along direction 2. Both include the seed. Use one for an unused direction. Enter degrees or select an axis and a straight edge. Reverse changes its sign.
2. Pitch is centre spacing. Span is first to last and is divided by count minus one for two or more placements. Gap adds to the nominal width projected along the direction. The status shows resulting pitches. Allow extra room for kerf, leads and the sheet clear gap.
3. Centre 1 or 2 distributes that direction around the reference point. Stagger shifts every second row along direction 1. The first displayed instance replaces the original. Yellow marks the first anchor. Cyan marks copies and guides.

Example with the plate origin at lower left and a Ø16 Internal circle at Local X 50, Y 40. Use Repeat features with 5 columns at 100 mm and 3 rows at 60 mm.

```
      50    150   250   350   450
200 +-----------------------------+
160 |  o     o     o     o     o  |
100 |  o     o     o     o     o  |
 40 |  *     o     o     o     o  |
  0 +-----------------------------+ 500
```

The job contains 15 holes followed by one 500 × 200 profile. Click the middle hole to leave 14 holes. Click its cross to restore it. Edit the seed diameter to change all active holes.

For a complete flange use **08** with OD 400, bore 200, 12 holes Ø18, PCD 320 and clock 15°. The centres are 160 mm from the datum at 30° intervals. Choose Repeat parts with 3 columns and 2 rows at 450 mm pitch on 1450 × 950 stock. Use NEST. Each O below includes a bore and twelve holes. Expect 84 contours.

```
O ---450--- O ---450--- O
|           |           |
450         450         450
|           |           |
O --------- O --------- O
```

## Polar Pattern

The centre and anchor are in part-local millimetres. The part datum or feature origin is the seed. Anchor ΔX/Y moves its pivot. **Pick centre** takes the next click in Job XY and calculates radius and start from the anchor. For a typed centre use **Use seed** to do the same. Alternatively enter radius or pitch circle diameter (PCD) and start. Check Seed shift to see how far the first copy moves.

- Full circle spaces N copies by 360° / N without repeating the endpoint.
- Partial arc includes both ends. A single copy stays at Start. Use Full circle for a full turn.
- Angle step uses a signed increment. Clockwise reverses the increment. Duplicate angles and coincident anchors block the pattern.
- Fixed preserves orientation. Rotate turns with the angular travel. Radial aligns the local +X axis with the outward radius. Tangential aligns it with the counterclockwise tangent. Offset adds a rotation about each anchor. Use a horizontal slot for its length to follow +X.

For a 64 × 25 internal slot at (150, 0), choose (0, 0) as centre, radius 150, Start 0°, Partial arc 180°, Count 5. With Tangential the endpoints are vertical. Clockwise takes the lower half. Leave sufficient plate around both ends.

```
                90° —
        135° /          \\ 45°
180° |          +             | 0°
                +X  --------->
```

## Apply and revise

Click an anchor to suppress or restore it. Exclusions retain row and column or polar index even when the count shrinks. Reset exclusions clears them. Active and requested counts are separate. Large views simplify tiny holes. Zoom in for pierce marks. The editor allows up to 10,000 requested positions per pattern and 49,949 contours per job.

**Cancel** drops the preview. **Apply** makes one undoable edit. Select the seed and reopen the same tool to edit the pattern. Choosing the other tool shows a replacement notice. A pattern stores its own seed, with no reference to a different part. Duplicate and Explode operate on the applied pattern. Duplicate creates a separate editable pattern. Explode converts active copies to independent items within the 500-row editor limit. Unlock and place the seed before exploding a part pattern.

NEST places the whole arrangement as one unit. Explode first to repack individual parts. A feature pattern stays attached to its host. Existing ARRAY jobs retain their explicit positions, angles, locks and missing placements. Quantity repeats the entire arrangement. Off-sheet placement can be corrected after Apply. Conflicts, unplaced items, invalid geometry and preview-only modes block SAVE and LOAD MAIN. Save the paired JSON for RESTORE. See [Making parts](making-parts.md) for the separate review and load procedure.

## Reading the numbered drawings

Pages refer to the supplied 53-page extract. Add 94 for the corresponding PDF page in the full manual. Pages 1–3 cover conventions. The original rail X points up and cross Y points right. The gallery follows the picture with Mesa X right and Y up. Use the letter before each field to read the drawing. Pitch is measured between centres, inset from the stated edge and clocking from +X. Unless noted, repeat diagrams for separate blanks use Linear in the desired direction. Position the first part in job coordinates. LinuxCNC makes the actual first rapid from the current position.

- **01–03** use start keys as printed, with 1 upper left, 3 upper right, 7 lower left and 9 lower right. On circles 2 is up, 4 left, 6 right and 8 down. B sets the outer sense. In Linear choose a manual direction or Auto left/right. Round blanks stagger by half pitch with row rise pitch × sin 60°. Adjust the count and pitch. For 02–03 Same uses a radial return and Different uses an angled departure into scrap.
- **04–07** use Repeats for successive rows. Scrap is the spacing between compensated paths and the clearance to the side rail. Enter the program kerf under PROCESS and set both added PROCESS leads to zero. The template supplies its own approach. Cyan circle marks ignition, yellow includes every torch-on link and the square marks exit. Grey dashes illustrate the starting side. The guide adds no move. Purple dashes represent travel between paths. Open cuts have no closed area for the net-area estimate.
- **04 and 06** rise along the right side and cut a continuous sequence with one pierce. Plate side changes the approach guide. **05** starts the nearest rectangle first and shares a centreline. **07** shows open rip returns for multiple torches. Both are preview only. **15, 47 and 48** offer independent finished profiles with regular PROCESS leads. Chain diagram shows the linked layout only. Shared cuts, multi-torch operation and linked returns in those diagrams have no supported process here.
- **08–14** include optional holes where indicated. A zero bolt count removes the bolt group. Keep the ring bore smaller than its outside diameter. The 10 datum is the arc centre. For 09 the gap starts at 45°. The round ends on the lugs face down.
- **16–21, 36–42** use the base-up views on the detail pages. For 40 the drawing puts C on the right and D on the left, opposite the written names. For 42 satisfy both closure equations before previewing.
- **22–31** distinguish chamfers, rounded corners and concave scoops. LL, UL, UR and LR mean lower left, upper left, upper right and lower right. On 31 turn off Symmetric for separate walls and corners. Bevels overrides Convex.
- **32–35** are openings. A and B give the first centre in the original rail and cross directions. Use Local Y and X respectively. The next centre uses Linear spacing. A standalone opening cuts a hole in the stock.
- **43–46** measure mounting layouts between hole centres. On 46 the two tangent lobes and the two hole locations are separate controls. **49–50** show P labels while the text refers to 1, 2 or 3. Mesa uses P0 for the left upper neck, P1 on the upper right lobe at 45° and P2 at the right neck. The third position on 50 is indistinct. Verify this choice before use. Alternating hand layouts can be composed with rotated rows.

## Drawing coverage and test cases

Each row is an offline fixture in test_fabrication.py. Pages, letters and notes cross-reference the drawings. Counts are for the shown defaults. I means internal, O outside and P open path. Parsed means the generated program is checked with the LinuxCNC interpreter. Preview means export refusal is checked instead. Dimensions, roles, sketch fields and round-trip data are also checked. Additional process letters below map to sheet-wide controls. Where the drawing uses scrap for separate blanks, select Gap in Linear and review the resulting clearance.

Common letters in ascending order mean kerf, gap, lead in, lead out, arc in and arc out. Stop when the indicated range ends. The approach is set by actual placement. See the special cases above.

| Drawing and page | Fields | Test and geometry |
|---|---|---|
| 01  Rectangle · p4 | D Height, E Width, B Cut sense, C Start key, G Lead angle °, A approach, F in, H out, I gap, J kerf, K/L repeat | Parsed 1O. Start keys 1/3/7/9 are upper left/right and lower left/right. Lead angle from Y toward X. |
| 02  Circle · p5 | D Diameter, B OD sense, C Start key, G Exit angle, A approach, E/F leads, H gap, I kerf, J/K repeat | Parsed 1O. Start key follows the numeric positions on the drawing, 2 at top and 6 at right. |
| 03  Ring · p6 | D Bore Ø, E Outside Ø, B OD sense, C Start key, H Exit angle, A approach, F/G leads, I gap, J kerf, K/L repeat | Parsed 1I + 1O. Concentric bore first, opposite to OD. Use keys 1–9 except 5. |
| 04  Chain Rectangle 1 · p7 | A Height, B Width, C Lead in, D Scrap, Repeats, Plate side, E kerf | Parsed 1P. Continuous row, right rail, diagonal entry. |
| 05  Chain Rectangle 2 · p8 | A Height, B Width, C Lead in, D Scrap, Repeats, Plate side, E kerf | Preview 1P. Preview only. Shared centreline, side chooses first. |
| 06  Chain Circle · p9 | A Diameter, B Lead in, C Scrap, Repeats, Plate side, D kerf | Parsed 1P. Continuous row with diagonal returns. |
| 07  Rip Cut · p10 | A Height, B Width, C Lead in, D Scrap, Repeats, Plate side, E kerf | Preview 2P. Preview only. Multi-torch open paths. |
| 08  Flange · p11 | A Bore Ø, B Outside Ø, C PCD, D Bolt Ø, E Count, Clock °, F–K common | Parsed 7I + 1O. Zero bore or count omits that operation. PCD passes through hole centres. |
| 09  Split Ring · p12 | A Bore Ø, B Outside Ø, C Split °, D/E leads, F kerf, G gap, H arc in | Parsed 1O. Missing angle clockwise from the 45° ray. |
| 10  Ring Degrees · p13 | A Inside R, B Outside R, C Start °, D End °, E/F horizontal/vertical repeat, G/H leads, I kerf | Parsed 1O. Radii from the datum. Angles measured from drawing Y (right) toward X (up). |
| 11  Straight Lug · p14 | A Width, B Height, C Diameter, D–I common | Parsed 1I + 1O. Lower semicircle and optional concentric hole. |
| 12  Lug Frame · p15 | A Width, B Height, C Thickness, D–H common | Parsed 1O. Open U, constant wall on legs and round base. |
| 13  Slant Lug · p16 | A Width, B Height, C Hole from R, D Diameter, E Shoulder, F Radius, G–L common | Parsed 1I + 1O. Hole centre from the right edge. Radius also sets its height from bottom. |
| 14  Lift Lug · p17 | A Width, B Height, C Diameter, D Shoulder, E Radius, F–K common | Parsed 1I + 1O. Centred eye. Both cheeks tangent to the lower radius. |
| 15  Wedge Pair · p18 | A Width, B Height, C Bevel, E Scrap, Plate side, Path, D kerf | Parsed 2O. Separate wedges. Linked diagonal preview only. |
| 16  Straight Pipe Support · p19 | A Width, B Height, C Radius, D Depth, E–I common | Parsed 1O. Base at upper edge. Seat depth from lower edge to crown. |
| 17  Slant Pipe Support · p20 | A Base width, B Height, C Top width, D Radius, E Depth, F–J common | Parsed 1O. Base at upper edge. Seat depth from lower edge to crown. |
| 18  Vertical Projection · p21 | A Width, B Height, C Depth, D Collar W, E–I common | Parsed 1O. Base at upper edge. Collar measured from lower edge. |
| 19  Slant Projection · p22 | A Base width, B Height, C Depth, D Collar W, E Top width, F–J common | Parsed 1O. Base at upper edge. Collar measured from lower edge. |
| 20  Vertical Slot · p23 | A Width, B Height, C Depth, D Collar W, E–I common | Parsed 1O. Base at upper edge. Collar measured from lower edge. |
| 21  Slant Slot · p24 | A Base width, B Height, C Depth, D Collar W, E Top width, F–J common | Parsed 1O. Base at upper edge. Collar measured from lower edge. |
| 22  Octagon · p25 | A Width, B Height, C Diameter, D Bevel, E–J common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 23  Square Corner Radius In · p26 | A Width, B Height, C Diameter, D Radius, E–J common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 24  Square Corner Radius Out · p27 | A Width, B Height, C Diameter, D Radius, E–J common | Parsed 1I + 1O. Centred opening. Concave corner scoops. |
| 25  Square With Hole · p28 | A Width, B Height, C Diameter, D–I common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 26  Octagonal Frame · p29 | A Width, B Height, C Opening W, D Opening H, E Inside R, F Bevel, G–L common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 27  Frame Corner Radius In · p30 | A Width, B Height, C Opening W, D Opening H, E Inside R, F Radius, G–L common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 28  Frame Corner Radius Out · p31 | A Width, B Height, C Opening W, D Opening H, E Inside R, F Radius, G–L common | Parsed 1I + 1O. Centred opening. Concave corner scoops. |
| 29  Square Frame · p32 | A Width, B Height, C Opening W, D Opening H, E Inside R, F–K common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 30  Rectangular Frame · p33 | A Width, B Height, C Opening W, D Opening H, E–J common | Parsed 1I + 1O. Centred opening. Zero corner size gives a sharp corner. |
| 31  Universal Frame · p34 | A Width, B Height, C Symmetric, D Bottom T, E Left T, F Top T, G Right T, H Inner LL, I Inner UL, J Inner UR, K Inner LR, L Bevels, M Convex, N Outer LL, O Outer UL, P Outer UR, Q Outer LR, R–W common | Parsed 1I + 1O. Symmetry uses bottom wall and lower-left radii throughout. LL/UL/UR/LR follow the drawing. |
| 32  Rectangular Hole · p35 | C Width, D Height, E Radius, A/B start, F/G pitch, H kerf, I/J leads, K/L arcs | Parsed 1I. Internal contour. X/Y set the first centre. Pattern pitch is centre to centre. |
| 33  Vertical Hole · p36 | C Width, D Height, A/B start, E/F pitch, G kerf, H/I leads, J/K arcs | Parsed 1I. Internal contour. X/Y set the first centre. Pattern pitch is centre to centre. |
| 34  Horizontal Hole · p37 | C Width, D Height, A/B start, E/F pitch, G kerf, H/I leads, J/K arcs | Parsed 1I. Internal contour. X/Y set the first centre. Pattern pitch is centre to centre. |
| 35  Circular Hole · p38 | C Diameter, A/B start, D/E pitch, F kerf, G/H leads, I/J arcs | Parsed 1I. Internal contour. X/Y set the first centre. Pattern pitch is centre to centre. |
| 36  Beam Support · p39 | A Base width, B Top width, C Height, D Shoulder, E Left rise, F Offset, G–K common | Parsed 1O. A at upper right. F is the horizontal gap between right ends of B and A. |
| 37  Truss Support · p40 | A Base width, B Top width, C Height, D Shoulder, E–I common | Parsed 1O. Upper base, equal shoulders, centred lower edge. |
| 38  Angular Truss · p41 | A Base width, B Height, C Shoulder, D–H common | Parsed 1O. Short vertical shoulders above tapered point. |
| 39  Triangle · p42 | A Base width, B Height, C Offset, D–H common | Parsed 1O. Positive offset places apex left of upper left corner. |
| 40  Beveled Rectangle · p43 | A Base width, B Top width, C Right drop, D Left height, E–H common | Parsed 1O. C is drawn at right, D at left. Base at top. |
| 41  Trapezoid · p44 | A Base width, B Top width, C Height, D Offset, E–H common | Parsed 1O. Positive offset moves the lower edge left. |
| 42  Quad Side · p45 | A Base width, B Lower span, C Bottom ΔY, D Left H, E Right inset, F Right H, G Left inset, H–K common | Parsed 1O. Require A=B+E+G and D=C+F. Lower edge slopes down to right. |
| 43  Lap Joint · p46 | A Width, B Height, C Columns, D Pitch X, E Pitch Y, F Bolt Ø, G–L common | Parsed 8I + 1O. Two centred rows. Pitch Y is row centre separation. |
| 44  Slotted Plate · p47 | A Width, B Height, C Count, D Slot width, E Slot height, F Pitch, G–L common | Parsed 4I + 1O. Vertical slots centred across width. Equal W/H gives holes. |
| 45  Lamp Base · p48 | A Width, B Height, C Bolt Ø, D Pitch Y, E Pitch X, F Bore Ø, G Radius, H–M common | Parsed 5I + 1O. D is vertical spacing and E horizontal. Optional central bore. |
| 46  CAM · p49 | A Width, B Left R, C Right R, D Left hole Ø, E Right hole Ø, F Centre dist, G Left centre, H–M common | Parsed 2I + 1O. Outer lobes share two tangents. G and F locate hole centres from left. D zero omits both holes. |
| 47  L Bracket 1 · p50 | A Width, B Height, C Leg T, D Arm T, F Scrap, G Lead in, Plate side, Path, E kerf | Parsed 2O. Interlocking pair. Linked preview only. |
| 48  L Bracket 2 · p51 | A Width, B Height, C Leg T, D Arm T, F Scrap, G Lead in, Plate side, Path, E kerf | Parsed 1O. Individual L. Linked return preview only. |
| 49  BI Damper · p52 | A Centre dist, B Outside Ø, C Bore Ø, D Thickness, E Radius, J Pierce, F kerf, G gap, H/I leads, K/L arcs | Parsed 1I + 1O. Distance between centres. Tangent neck relief. P0 left, P1 upper right, P2 right neck. |
| 50  Damper · p53 | A Centre dist, B Outside Ø, C Bore Ø, D Thickness, E Radius, J Pierce, F kerf, G gap, H/I leads, K/L arcs | Parsed 1I + 1O. Distance between centres. Tangent neck relief. P0 left, P1 upper right, P2 right neck. |

## Shipyard and fabrication examples

The following dimensions are editable examples of flat geometry. Length runs along X on the foundation and web plate. Shim length runs along the slot depth axis before choosing the entry side. The collar holes sit within the two lands. For S07 an obround has a constant rim and equal perimeter spacing. Ellipse mode uses short chords, grows both semiaxes by the rim and samples fasteners at equal parameter angles. Its normal rim width can vary.

| Template | Example settings | Test and geometry |
|---|---|---|
| S01  Pipe penetration doubler | Form Round, Outside Ø 180, Width 210, Height 165, Radius 15, Pipe Ø 88, Clear/side 3, Centre ΔX 8, Centre ΔY 0, Split width 0 | Parsed 1I + 1O. Eccentric opening. Positive split opens a radial channel to the right. |
| S02  Split pipe collar pair | Bore Ø 95, Outside Ø 175, Clock ° 0, Gap 8, Tab holes Ø 10 | Parsed 4I + 2O. Physical parallel split centred on diameter. Four mirrored holes on mid-wall lands. |
| S03  Pipe saddle with mounting feet | Pipe Ø 112, Clear/side 2, Seat depth 42, Width 156, Height 100, Foot each 40, Fixing Ø 12, Slot length 22 | Parsed 2I + 1O. Saddle in upper edge. Feet extend each side. Slot length equal to fixing diameter gives round holes. |
| S04  Stiffener clearance cutout | Width 200, Height 145, Kind Angle, Web width 22, Depth 70, Flange W 78, Flange T 18, Clear/side 3, Root R 4, Hand Right, Host edge Bottom | Parsed 1O. Edge-open profile. Hand sets angle flange side. Depth from selected edge. |
| S05  Bracket knee | Width 195, Height 158, Heel R 18, Toe trim 22, Arc sag 10, Light Ø 35 | Parsed 1I + 1O. Heel scoop, equal toe trims. Positive sag bows the free edge outward. |
| S06  Scalloped web plate | Length 260, Depth 110, Radius 14, Lower left True, Lower right True, Upper left False, Upper right False, Count 4, Pitch 54, Scallop R 13 | Parsed 1O. Selected corner reliefs and centred semicircular top scallops. Seat is scallop radius. |
| S07  Oval manhole reinforcement ring | Oval Obround, Width 210, Height 124, Rim 28, Count 10, Inset 14, Bolt Ø 10 | Parsed 11I + 1O. Clear opening. Ellipse mode adds to both semiaxes. Normal offset varies. Inset from outer axes. |
| S08  Coaming corner insert | Inside R 70, Rim 35, Sweep ° 90, Start leg 38, End leg 42, Hand Right | Parsed 1O. Annular bend with tangent ends, mirrored for left hand. |
| S09  Machinery foundation plate | Length 260, Width 175, Finish Round, Radius 14, Columns 3, Rows 2, Pitch X 94, Pitch Y 110, Slot width 14, Slot length 36, Align Vertical, Bore Ø 54 | Parsed 7I + 1O. Centred grid of mounting slots. Pitch measured between centres. |
| S10  Pump or motor alignment shim | Width 135, Length 155, Slot width 42, Depth 86, Radius 16, Host edge Bottom, Pull tab False | Parsed 1O. Open slot with two end radii. Optional centred pull tab on opposite edge. |
| S11  Drain or ventilation grille | Width 250, Height 175, Edge land 15, Slot width 12, Slot length 28, Pitch X 46, Pitch Y 27, Stagger 10, Min web 7 | Parsed 20I + 1O. Horizontal rounded slots. Equal width and length give circles. Stagger shifts alternate rows. |
| S12  Flange adapter plate | Form Round, Outside Ø 245, Width 275, Height 250, Radius 18, Bore Ø 72, PCD 140, Count 6, Bolt Ø 15, Clock ° 15, PCD 2 200, Count 2 8, Bolt Ø 2 13, Clock 2 ° 0 | Parsed 15I + 1O. Independent bolt circles. Angles counterclockwise from +X. |
