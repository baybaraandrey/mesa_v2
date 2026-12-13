"""Read the finished programs through LinuxCNC's native offline preview."""
import csv
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

import gcode
from rs274.glcanon import GLCanon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'qtvcp/screens/mesav2'))
from preflight import supported

FOLDER = ROOT/'nc_files/commissioning'


class Preview(GLCanon):
    arcdivision = 512

    def get_external_length_units(self):
        return 1.0

    def get_external_angular_units(self):
        return 1.0

    def get_axis_mask(self):
        return 3

    def get_tool(self, index):
        return (-1,) + (0.,)*12 + (0,)


def preview(path):
    canon = Preview({}, 'XY')
    with tempfile.TemporaryDirectory() as tmp:
        canon.parameter_file = str(Path(tmp)/'zero.var')
        Path(canon.parameter_file).touch()
        rc, line = gcode.parse(str(path), canon, 'G21', 'G54 G90')
        if rc > gcode.MIN_ERROR:
            raise ValueError((path.name, line, gcode.strerror(rc)))
    canon.calc_extents()
    return canon


class Commissioning(unittest.TestCase):
    def test_collection(self):
        files = sorted(FOLDER.glob('*.ngc'), key=lambda p: int(p.stem.split('_')[0]))
        self.assertEqual([f'{i:02}' for i in range(101)], [p.name.split('_')[0] for p in files])
        with (ROOT/'docs/commissioning-parts.csv').open() as stream:
            index = list(csv.DictReader(stream))
        self.assertEqual([item['program'] for item in index], [p.name for p in files])
        counts = []
        programs = set()
        for n, path in enumerate(files):
            with self.subTest(name=path.name):
                text = path.read_text()
                self.assertTrue(supported(text, 1))
                self.assertIn('G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54\nM65 P0\nM65 P1\nM48\nF3000\n',text)
                self.assertTrue(text.endswith('M2\n'))
                self.assertNotRegex(text, r'(?m)^(?!\().*\b(?:M0?[345]|[ZABCUVW][-+.0-9])\b')
                coords = tuple(re.findall(r'^G[0123] X.*', text, re.M))
                self.assertNotIn(coords, programs)
                programs.add(coords)
                count = text.count('M64 P0')
                counts.append(count)
                self.assertEqual(text.count('M66'), 3*count)
                self.assertEqual(len(re.findall('^G0 ',text,re.M)),max(count,1))
                canon = preview(path)
                row = index[n]
                self.assertEqual(count,int(row['pierces']))
                travel = sum(math.dist(a,b) for _,a,b,*_ in canon.feed + canon.arcfeed)*25.4
                self.assertAlmostEqual(travel,float(row['feed_travel_mm']),delta=.0051)
                for value,field in zip(canon.min_extents[:2]+canon.max_extents[:2],
                                       ('path_x_min_mm','path_y_min_mm','path_x_max_mm','path_y_max_mm')):
                    self.assertAlmostEqual(value*25.4,float(row[field]),delta=.0051)
                self.assertGreater(min(canon.min_extents[:2])*25.4,8)
                self.assertLess(max(canon.max_extents[:2])*25.4,197)
                if n == 0:
                    self.assertEqual(count,0)
                    self.assertEqual(len(canon.feed),4)
                    self.assertNotIn('M64',text)
                    continue
                self.assertGreater(count,0)
                self.assertIn(f'PIERCES {count} - OUTER LAST',text)
                markers = re.findall(r'^\(MESA CONTOUR (\d+)\)',text,re.M)
                self.assertEqual(markers, [str(i+1) for i in range(count)])
                lines = text.splitlines()
                motion = {}
                for group in (canon.feed, canon.arcfeed):
                    for move in group:
                        motion.setdefault(move[0], []).append(move)
                for i in range(1,count+1):
                    block = lines.index(f'(MESA CONTOUR {i})')
                    label = 100+2*i
                    self.assertEqual(lines[block+2:block+8], ['M64 P0','M66 P0 L3 Q30',
                        f'o{label} if [#5399 EQ -1]',' M65 P0',' (abort, Ready timeout)',f'o{label} endif'])
                    self.assertTrue(lines[block+8].startswith('G3 X'))
                    stop = lines.index('M66 P0 L0',block)
                    self.assertEqual(lines[stop+1:stop+6], ['M65 P0','M66 P2 L3 Q10',
                        f'o{label+1} if [#5399 EQ -1]',' (abort, Retract timeout)',f'o{label+1} endif'])
                    # Omit the entry arc. Native preview sequence numbers are one-based.
                    cuts = [m for line in range(block+10,stop+1) for m in motion[line]]
                    self.assertLess(math.dist(cuts[0][1],cuts[-1][2])*25.4, .0001)
                    area = sum(a[0]*b[1]-a[1]*b[0] for _,a,b,*_ in cuts)
                    self.assertGreater(area if i < count else -area,0)
                    for _,a,b,rate,_ in cuts:
                        self.assertAlmostEqual(rate*25.4*60,3000,places=4)
        self.assertEqual(len(programs),101)
        self.assertEqual(sum(counts[:51]),239)
        self.assertGreaterEqual(min(counts[51:61]),12)
        self.assertEqual(counts[60],82)
        self.assertEqual(counts[94],1)
        self.assertGreater(float(index[94]['feed_travel_mm']),3100)
        self.assertEqual(sum(counts[51:]),981)
