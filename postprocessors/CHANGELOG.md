# Change log

## FreeCAD 1.0.0 · 2026-12-13 · XY contract 1

- Added the standalone FreeCAD CAM post for single-pass Profile, linear
  arrays and LeadInOut, with one G54 setup and one tool controller.
- Included an editable 10×5 sample, three native exports, setup instructions,
  reference path comparisons and LinuxCNC simulation coverage.
- No changes to the SheetCam or Fusion posts.

## SheetCam 1.0.1 · 2026-12-13 · XY contract 1

- Accept early part and operation announcements between duplicates.
  Require the previous pen lift before travel and a new pen down before
  cutting. Reject an incomplete final contour.
- Added a native SheetCam 7.1.20 duplicate export, an eight-contour
  simulation check and a 50-part callback test. Fusion remains at 1.0.0.

## 1.0.0 · 2026-12-13 · XY contract 1

- First independent SheetCam TNG and Autodesk Fusion posts for Mesa V2.
  Metric XY with CAM kerf, G54, G61, incremental arc centers, split native
  full circles and feed changes. One plasma tool and base feed per job.
- Full per-contour PHC startup, queue drain, release, return and timeout
  branches. Existing numbered contour comments. Whole external jobs only.
- Added ten DXFs, two real SheetCam exports, twenty mock exports and
  callback, simulation and offline Reference tests.
- SheetCam TNG 7.1.20 tested. Fusion host verification and physical
  commissioning remain outstanding. See the package guide and audit.
