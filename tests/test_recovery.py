"""Offline checks for Mesa whole-contour recovery from native and CAM files."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from test_commissioning import ROOT, preview
from cut_jobs import posted_job
from job_info import Jobs

FREECAD = ROOT / 'postprocessors/examples/freecad/freecad_leads.ngc'


class Recovery(TestCase):
    def test_posted_jobs(self):
        files = [*ROOT.glob('postprocessors/examples/*/*.ngc'),
                 *ROOT.glob('nc_files/post/free_cad/*.nc'),
                 *ROOT.glob('nc_files/commissioning/*.ngc')]
        for path in files:
            with self.subTest(file=path.name):
                text = path.read_text()
                job = posted_job(text)
                if 'M64 P0' not in text:
                    self.assertIsNone(job)
                    continue
                self.assertEqual(job.program(), text)
                self.assertEqual(len(job.contours), text.count('M64 P0'))
                if len(job.contours) > 1:
                    child = replace(job, name='Recovery', first=2, contours=job.contours[1:])
                    self.assertNotIn('(MESA CONTOUR 1)', child.program())
                    self.assertEqual(child.program(), text.replace(job.contours[0]+'\n', '', 1))

    def test_refuse_ambiguous_source(self):
        text = FREECAD.read_text()
        for before, after in [('Q30', 'Q3'), ('G40', 'G41'), ('o104', 'o102'),
                              ('(abort, Ready timeout)', '(timeout)'),
                              ('MESA CONTOUR 2', 'MESA CONTOUR 1'),
                              ('M66 P0 L0', 'M62 P1'), ('F2000\nG1', '\nG1'),
                              ('M65 P1', 'M64 P1'), ('Q10', 'Q5'), ('M2\n', 'M2\nG0 X0 Y0\n')]:
            with self.subTest(change=before):
                self.assertIn(before, text)
                self.assertIsNone(posted_job(text.replace(before, after)))

    def test_approach_and_second_interruption(self):
        from tempfile import TemporaryDirectory
        text = (FREECAD.parent / 'freecad_10x5.ngc').read_text()
        text = text.replace('(MESA CONTOUR 3)', 'G0 X12 Y14\n(MESA CONTOUR 3)')
        root = posted_job(text)
        child = replace(root, name='Recovery', first=2, contours=root.contours[1:])
        second = replace(child, first=3, contours=child.contours[1:])
        with TemporaryDirectory() as d:
            path = Path(d) / 'remaining.ngc'
            path.write_text(second.program())
            preview(path)
        self.assertTrue(second.contours[0].startswith('G0 X12 Y14\n(MESA CONTOUR 3)'))
        self.assertEqual(second.program().count('M64 P0'), 98)
        self.assertEqual(second.program().count('M66 P2 L3 Q10'), 98)

    def test_between_contours_and_invalid_counts(self):
        j = Jobs.__new__(Jobs)
        j.job = posted_job(FREECAD.read_text())
        j.active, j.interrupted, j.pending = False, True, ''
        j.s = SimpleNamespace(poll=Mock(), file=str(FREECAD))
        j.path, j.signature = j.s.file, 'original'
        j.h = Mock(loaded_program=j.path)
        j.h.check.hash, j.h.check.box, j.h.check.limits = j.signature, (1, 1, 5, 5), (0, 0, 6, 6)
        j.compatible = j.clearance = j.originals = lambda: True
        j.live = False
        j.pin = lambda key: key in ('status-armed', 'status-cut-permitted')
        j.completed = 1
        for j.requested in (0, 2, 3):
            j.recover()
            j.h._load_job.assert_not_called()
        j.requested = 1
        j.recover()
        self.assertEqual(j.h._load_job.call_args.args[0].first, 2)
