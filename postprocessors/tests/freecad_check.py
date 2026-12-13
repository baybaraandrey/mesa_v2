"""FreeCAD 1.0 GUI integration check. Run from the FreeCAD Python console."""
from pathlib import Path as FilePath

import FreeCAD as App
import FreeCADGui as Gui


def check():
    Gui.activateWorkbench("CAMWorkbench")
    import Path
    from Path.Post.Processor import PostProcessorFactory
    import Path.Dressup.Gui.LeadInOut as Lead

    folder = FilePath(__file__).resolve().parents[1] / "examples/freecad"
    sample = folder / "mesa_v2_10x5.FCStd"
    assert "mesa_v2" in Path.Preferences.allAvailablePostProcessors()
    assert not any(doc.FileName and FilePath(doc.FileName).resolve() == sample
                   for doc in App.listDocuments().values()), "Close the example before testing"
    doc = App.openDocument(str(sample))
    try:
        def compare(name):
            doc.recompute()
            job = doc.Job
            assert job.PostProcessor == "mesa_v2"
            processor = PostProcessorFactory.get_post_processor(job, job.PostProcessor)
            sections = processor.export()
            assert len(sections) == 1
            text = sections[0][1]
            assert text == (folder / f"freecad_{name}.ngc").read_text(), name
            print("PASS", name, text.count("(MESA CONTOUR"))

        doc.Profile.touch()
        doc.Array.touch()
        compare("10x5")
        doc.Array.Active = False
        compare("profile")
        lead = doc.addObject("Path::FeaturePython", "LeadInOutDressup")
        proxy = Lead.ObjectDressup(lead)
        lead.Base = doc.Profile
        doc.Job.Proxy.addOperation(lead, doc.Profile, removeBefore=True)
        proxy.setup(lead)
        compare("leads")
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    check()
