"""FreeCAD CAM script interface tests without a running FreeCAD GUI."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS

from jobs import JOBS, ROOT

sys.path.insert(0, str(ROOT / 'freecad'))
from mesa_v2_post import export


def cmd(name, **params):
    return NS(Name=name, Parameters=params)


def feature(name, proxy, commands, **attrs):
    return NS(Name=name, Label=name, Proxy=proxy, Path=NS(Commands=commands), **attrs)


def objects(commands):
    controller = feature('TC', type('ToolController', (), {})(), [cmd('M6', T=1)],
                         ToolNumber=1, Tool=NS(Diameter=NS(Value=1.5)),
                         HorizFeed=NS(Value=2000/60))
    op = feature('Profile', type('ObjectProfile', (), {})(), commands,
                 ToolController=controller, CoolantMode="None")
    return [feature('Fixture', None, [cmd('G54')]), controller, op]


def profile(name):
    commands = [cmd('(Label) M3 (not code)'), cmd('G0', Z=5)]
    for path in JOBS[name]:
        x, y = path[0]
        commands += [cmd('G0', X=x, Y=y), cmd('G1', X=x, Y=y, Z=-3, F=3)]
        for index, (u, v, *arc) in enumerate(path[1:]):
            speed = (1000 if name == 'straight' and index else 2000)/60
            if arc:
                cx, cy, angle = arc
                commands.append(cmd('G2' if angle > 0 else 'G3', X=u, Y=v, Z=-3,
                                    I=cx-x, J=cy-y, K=0, F=speed))
            else:
                commands.append(cmd('G1', X=u, Y=v, Z=-3, F=speed))
            x, y = u, v
        commands.append(cmd('G0', Z=5, F=0))
    return commands


class FreeCADPost(unittest.TestCase):
    def test_match_all_reference_paths(self):
        for name in JOBS:
            with self.subTest(name=name):
                output = export(objects(profile(name)), '-', '')
                baseline = (ROOT/'examples/fusion360'/f'mock_{name}.ngc').read_text()
                self.assertEqual(output, baseline.replace('(POST: FUSION 360)', '(POST: FREECAD)'))

    def test_modal_traverse_and_feed(self):
        commands = [cmd('G0', Z=4), cmd('G0', X=10, Y=10), cmd('G0', Y=20),
                    cmd('G1', Z=-3, F=1), cmd('G1', X=40, F=33.333333),
                    cmd('G1', Y=30), cmd('G1', X=10, F=15), cmd('G0', Z=5)]
        text = export(objects(commands), '-', '')
        self.assertIn('G0 X10 Y10\n(MESA CONTOUR 1)\nG0 X10 Y20', text)
        self.assertIn('G1 X40 Y20 F2000\nG1 X40 Y30\nG1 X10 Y30 F900', text)

    def test_invalid_motion_never_writes(self):
        setup = profile('rectangle')[:4]
        cut = cmd('G1', X=15, F=12)
        up = cmd('G0', Z=5)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'test.ngc'
            path.write_text('previous')
            for bad in ([], [up], [cut], [cut, cmd('G0', X=25, Z=5)],
                        [cut, cmd('G1', Z=-5, F=12), up],
                        [cut, up, cmd('G1', Z=-4), cmd('G1', X=30, F=1), up],
                        *([c, up] for c in (
                            cmd('G1', X=20, Z=-4, F=10), cmd('G1', X=20),
                            cmd('G1', X=20, F=0), cmd('G1', X=20, F=101),
                            cmd('G2', X=20, I=3, F=1), cmd('G3', R=10, F=2),
                            cmd('G1', A=1, X=20, F=10), cmd('G1', Y=float('nan'), F=2),
                            cmd('G91'), cmd('G20'), cmd('M3'), cmd('G41'),
                            cmd('G4', P=2), cmd('G81'), cmd('M64', P=0)))):
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'Mesa V2'):
                    export(objects(setup + bad), path, '')
                self.assertEqual(path.read_text(), 'previous')
            self.assertEqual(export(objects(profile('rectangle')), path, ''), path.read_text())

    def test_wrong_setup(self):
        fixture, controller, op = objects(profile('circle'))
        for invalid in ([controller, op], [fixture, controller, controller, op],
                        [fixture, controller], [fixture, controller, objects(profile('circle'))[-1]]):
            with self.assertRaises(ValueError):
                export(invalid, '-', '')
        for obj, attr, value in ((fixture.Path, 'Commands', [cmd('G55')]),
                                 (controller.Path, 'Commands', [cmd('M3', S=200)]),
                                 (controller.HorizFeed, 'Value', float('inf')),
                                 (controller.HorizFeed, 'Value', 0),
                                 (op, 'CoolantMode', 'Flood'), (op, 'Proxy', object())):
            orig = getattr(obj, attr)
            setattr(obj, attr, value)
            with self.assertRaisesRegex(ValueError, 'Mesa V2'):
                export([fixture, controller, op], '-', '')
            setattr(obj, attr, orig)
        with self.assertRaises(ValueError):
            export([fixture, controller, op], '-', '--inches')

    def test_array_validation(self):
        job = objects(profile('rectangle'))
        array = feature('Array', type('ObjectArray', (), {})(), profile('circle'),
                        Base=[job[-1]], Offset=NS(x=46, y=26, z=0),
                        Type='Linear2D', CopiesX=1, CopiesY=0, Active=False)
        job.append(array)
        self.assertEqual(export(job, '-', '').count('(MESA CONTOUR'), 1)
        array.Active = True
        self.assertEqual(export(job, '-', '').count('(MESA CONTOUR'), 2)
        for prop, value in [('Offset', NS(x=0, y=26, z=0)),
                            ('Offset', NS(x=46, y=26, z=1)), ('Type', 'Polar'),
                            ('Base', [objects(profile('circle'))[-1]])]:
            old = getattr(array, prop)
            setattr(array, prop, value)
            with self.assertRaisesRegex(ValueError, 'Mesa V2'):
                export(job, '-', '')
            setattr(array, prop, old)

    def test_dressup_does_not_repeat_source(self):
        fixture, controller, op = objects(profile('rectangle'))
        proxy = type('ObjectDressup', (), {'__module__': 'Path.Dressup.Gui.LeadInOut'})()
        lead = feature('Lead', proxy, profile('circle'), Base=op, KeepToolDown=False,
                       RapidPlunge=False)
        output = export([fixture, controller, lead, op], '-', '')
        self.assertEqual(output.count('(MESA CONTOUR'), 1)
        self.assertIn('G3 X20 Y40', output)
        lead.RapidPlunge = True
        with self.assertRaises(ValueError):
            export([fixture, controller, lead], '-', '')
