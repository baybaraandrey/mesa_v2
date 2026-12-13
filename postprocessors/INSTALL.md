# Install the Mesa V2 postprocessors

Extract the ZIP on the CAM computer and open the `postprocessors` folder.
If you already have the project folder, use `mesa_v2/postprocessors` directly.
Follow the section for each application you use. Each application needs only
its own post file. On Windows, show file name extensions and check that the
file name does not end in `.txt`.

## FreeCAD CAM

1. Open **Macro → Macros** and copy [freecad/mesa_v2_post.py](freecad/mesa_v2_post.py)
   to the user macros folder shown there. Restart FreeCAD and choose CAM.
2. Open the [10×5 example job](examples/freecad/mesa_v2_10x5.FCStd).
   In **Job → Output** choose **mesa_v2**, clear the arguments, choose
   a fresh .ngc file and keep G54 only with Split Output off.
3. Recompute, select Job and click **Post Process**. Expect 100 contours.
   See the [FreeCAD guide](freecad/README.md) for single-pass Profile,
   kerf, feed, LeadInOut and array settings.

## SheetCam TNG

1. Open **Options → Machine → Machine type** and enable **Jet cutting**.
2. Open the **Post processor** tab and click **Import post**.
3. Browse to [sheetcam/mesa_v2.scpost](sheetcam/mesa_v2.scpost) and open it.
   Confirm the import. If you have a customized copy with the same name,
   back it up before replacing it.
4. Select **mesa_v2** in the post list. SheetCam may show **mesa_v2 (Edited)**.
   Check that the description starts with **Mesa V2 1.0.1**. Reimport the
   file if you still see 1.0.0 after updating the project folder.
5. Set **Output file units** to **Metric** and **Output file extension** to
   `ngc`. Click **OK**.
6. For a test, import the [sample drawing](examples/geometry/multi.dxf)
   in millimeters. Choose **Tools → New jet cutting tool → Plasma**, then
   **Operation → Plasma cut** and select the **CUT** layer. Use **File →
   Run post processor** or **Ctrl+P** to save a new `.ngc` file.

See the [SheetCam setup guide](sheetcam/README.md) for kerf, leads and test settings.

## Autodesk Fusion 360

1. Switch to **Manufacture** and open **Manage → Post Library**.
2. Under **My Posts**, select **Local** to install on this computer. For a
   synchronized copy, enable cloud libraries in Fusion's **Manufacture**
   preferences and select **Cloud** instead.
3. Click **Import**, select [fusion360/mesa_v2.cps](fusion360/mesa_v2.cps)
   and open it. Confirm **Mesa V2 XY plasma (G54, mm)** appears in the
   chosen library. Leave the system-installed posts unchanged.
4. Create a cutting setup with **WCS offset 1 (G54)**. Use **Cutting →
   2D Profile**, a plasma tool, **Through** mode and **In computer**
   compensation for a finished profile.
5. Create an **NC Program**. Select **Mesa V2 XY plasma (G54, mm)** from
   the library you used in step 2. Choose **Millimeters**, set a new output
   name and folder, then click **Post**.

The Fusion post has passed JavaScript callback tests. Validation in Autodesk
Fusion is still pending. Follow the [Fusion test procedure](fusion360/README.md)
before relying on its output.

## Check the installation

Open the new `.ngc` file in a text editor. The first line should be
`(MESA V2 XY 1)`. For FreeCAD, check for `(POST: FREECAD)` and
`(POST VERSION: 1.0.0)`. For SheetCam, check for `(POST: SHEETCAM)` and
`(POST VERSION: 1.0.1)`. For Fusion, check for `(POST: FUSION 360)` and
`(POST VERSION: 1.0.0)`. If the header differs, reselect the imported
post and generate a fresh file. Discard any output from a failed post.

Copy the completed `.ngc` file to Mesa V2's `nc_files` folder. Follow the
[simulation checklist](README.md#first-check-in-simulation) before use.
Physical operation remains pending commissioning.
