# Single Cut and Conversational

Both tools make standalone XY jobs. Power on, home, verify the active work origin and stop all motion. Resolve any process fault or clearance warning and DISARM. Use [Bounds and Torch](job-safety.md) to check the job before starting. Each preview replaces the current program in the viewer. Save any needed conversational file before closing. Normal idle shutdown removes temporary jobs. An interruption can leave temporary files behind. Restart metadata always expires with the session.

## SINGLE CUT

1. Jog to the starting point. Open **SINGLE CUT** on MAIN.
2. Check the displayed start in work coordinates. Select X+, X−, Y+ or Y− along a work axis. Enter positive length in mm and nominal feed in mm/min. A profile applies the [material feed preset](materials.md).
3. Check the endpoint. For example X+ 1000 from X200 Y300 ends at X1200 Y300. **LOAD PREVIEW** prepares the program. A moved starting point or an endpoint outside travel requires correction.
4. Verify the straight line, fixture and FEED. A G0 approaches the recorded start even if the machine has since moved. Confirm the entire approach remains safe. Choose torch mode, RESET / ARM and press **CYCLE START** separately.

The program requests Ready, feeds to the end, releases the request and waits for retraction. Test with four 30 mm moves starting at work X50 Y50 in simulation. Check the return to X50 Y50 with no offset changes.

## CONVERSATIONAL

Select the shape, then enter dimensions in mm. X/Y place its center in the current work system. Triangle placement uses the incenter. Positive angles turn counterclockwise. Bolt patterns start on local +X. Feed is nominal F. The optional profile sets a speed multiplier. Enter the correct kerf explicitly.

| Shape | Dimensions and restrictions |
|---|---|
| Rectangle | Width and height of the finished rectangle |
| Rounded rectangle | Width, height and finished corner radius. Keep a straight section at the start |
| Circle | Finished diameter |
| Ring | Outside and bore diameters. Bore first |
| Flange | Outside and bore diameters, bolt circle diameter, hole diameter, number of holes and pattern angle |
| Bolt pattern | Equally spaced holes, 2 to 120, on one pitch circle |
| Triangle | Isosceles with horizontal base of given width and perpendicular height before rotation |
| Polygon | 3 to 100 sides. Diameter through vertices on the circumscribed circle |
| Slot | Overall length along local X as Width, overall Height as end diameter. Width must exceed height |

**PREVIEW** creates a temporary program. Look for correct size, direction, leads, clearance, fixture and **WITHIN LIMITS**. Change any input and preview again. **SAVE** writes a new file without overwriting an existing one. **LOAD MAIN** accepts the current preview. Check torch mode, material and speed, then deliberately arm and start. Use dry mode first.

For the flange example use X400 Y400, outside 300, bore 150, bolt circle 240, eight holes of diameter 22, angle 0°. Expect one bore, eight holes and the outside last. The first bolt center is X520 Y400. These dimensions demonstrate geometry only.

## Kerf and leads

The generator constructs the torch centerline once with G40 active. Zero kerf follows the nominal edge. External paths run clockwise and expand by half the kerf. Internal paths run counterclockwise and shrink by half the kerf. Rectangles offset the edges, circular ends and corners change radius, polygons change apothem and triangles scale about the incenter. The circle placement and regular vertex equations follow the installed QtPlasmaC conversational generators. See the GPL attribution in cut_jobs.py.

A 22 mm hole with 2 mm kerf has a 20 mm centerline diameter. Do not add G41/G42 or apply a second CAM offset. The generator rejects collapsed contours, incompatible radii, conflicting bolt holes and inadequate web spacing. Zero leads start on the contour. Nonzero straight leads enter and leave at 45° on the scrap side. Shorten them for a small available radius or edge. A mathematically valid hole can still be too small for the process.

If the buttons stay disabled, check home, disarm, clearance, the dimensions message and the limits strip. Check the complete travel including any rapid over a released part. Use the simulation shapes test to inspect all nine paths. Before physical use, prove the machine limits, coordinate orientation, full tool clearance, cut direction, real kerf, leads, minimum hole and web size, heat effects, speed, consumables, PHC settings and part retention on approved test pieces. Follow [Commissioning](commissioning.md).
