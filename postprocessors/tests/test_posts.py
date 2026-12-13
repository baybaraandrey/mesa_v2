"""Offline callback and output contract tests. No machine or commercial CAM required."""
import re
import sys
import unittest

from jobs import JOBS, ROOT, drawing, events, post

sys.path.insert(0, str(ROOT.parent/'qtvcp/screens/mesav2'))
from preflight import supported


KINDS = ('sheetcam','fusion360')
START = 'section(2000);rapid(10,10);power(1);'
END = 'power(0);finish()'


class Posts(unittest.TestCase):
    def output(self, kind, calls):
        r = post(kind,calls)
        self.assertEqual(r.returncode,0,r.stderr)
        return r.stdout

    def reject(self, kind, calls):
        r = post(kind,calls)
        self.assertNotEqual(r.returncode,0,(kind,calls))
        self.assertIn('Mesa V2:',r.stderr+r.stdout,(kind,calls,r.stderr))
        self.assertNotIn('M64 P0',r.stdout)
        self.assertNotIn('M2\n',r.stdout)

    def contract(self, text, count, kind='sheetcam', version=None):
        host, current = {'sheetcam': ('SHEETCAM','1.0.1'), 'fusion360': ('FUSION 360','1.0.0'),
                         'freecad': ('FREECAD','1.0.0')}[kind]
        version = version or current
        self.assertTrue(supported(text,1))
        self.assertFalse(supported(text,2))
        self.assertTrue(text.startswith(
            f'(MESA V2 XY 1)\n(MACHINE: MESA V2)\n(POST: {host})\n(POST VERSION: {version})\n'
            '(GCODE CONTRACT: 1)\n(NOMINAL FEED: 2000 MM/MIN)\n'
            'G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54\nM65 P0\nM65 P1\nM48\nF2000\n'))
        self.assertTrue(text.endswith('M65 P0\nM65 P1\nM2\n'))
        self.assertEqual(text.count('M64 P0'),count)
        self.assertEqual(text.count('(MESA CONTOUR'),count)
        self.assertEqual(text.count('M66'),count*3)
        self.assertNotRegex(text,r'(?im)^[^()\n]*(?:[ZABCUVW][-+0-9]|M(?:3|5|68|190)\b|G(?:4|10|28|30|41|42|52|53|92)\b|NaN|inf|\dE[-+])')
        for i in range(1,count+1):
            a = 100+2*i
            self.assertRegex(text,rf'\(MESA CONTOUR {i}\)\nG0 X[-.\d]+ Y[-.\d]+\nM64 P0\nM66 P0 L3 Q30\n'
                             rf'o{a} if \[#5399 EQ -1\]\n M65 P0\n \(abort, Ready timeout\)\no{a} endif\n'
                             r'G[123] X[-.\d]+ Y[-.\d]+(?: I[-.\d]+ J[-.\d]+)? F[.\d]+\n'
                             r'(?:G[123] X[-.\d]+ Y[-.\d]+(?: I[-.\d]+ J[-.\d]+)?(?: F[.\d]+)?\n)*'
                             r'M66 P0 L0\nM65 P0\nM66 P2 L3 Q10\n'
                             rf'o{a+1} if \[#5399 EQ -1\]\n \(abort, Retract timeout\)\no{a+1} endif\n')

    def test_reproduce_and_compare(self):
        for name,paths in JOBS.items():
            with self.subTest(job=name):
                self.assertEqual(drawing(paths),(ROOT/'examples/geometry'/f'{name}.dxf').read_text())
                programs = []
                for kind in KINDS:
                    output = self.output(kind,events(name))
                    self.assertEqual(output,(ROOT/'examples'/kind/f'mock_{name}.ngc').read_text())
                    self.contract(output,len(paths),kind)
                    # Host name and post release differ. Compare all machine instructions.
                    programs.append(output.splitlines()[4:])
                self.assertEqual(*programs)

    def test_freecad_exports(self):
        for name,count in [('profile',2), ('leads',2), ('10x5',100)]:
            output = (ROOT/'examples/freecad'/f'freecad_{name}.ngc').read_text()
            self.contract(output,count,'freecad')
            self.assertEqual(output.count(' F2000\n'),count)
            if name == 'leads':
                self.assertIn('G3 X33.004155 Y23.004155 I-0.795495 J0.795495 F2000',output)
            if name == '10x5':
                starts = re.findall(r'^G0 X(.*?) Y(.*)$',output,re.M)
                self.assertEqual(len(set(starts)),100)
                self.assertEqual(starts[-1],('447.004155','134.75'))

    def test_real_sheetcam(self):
        for name in ('multi','kerf'):
            output = (ROOT/'examples/sheetcam'/f'sheetcam_7_{name}.ngc').read_text()
            self.contract(output,2,version='1.0.0')
        self.assertIn('G1 X10 Y30.75',output)
        self.assertIn('G3 X9.25 Y30 I0 J-0.75',output)
        self.assertIn('G2 X26.994796 Y16.994796 I-3.005204 J-3.005204',output)
        array = (ROOT/'examples/sheetcam/sheetcam_7_duplicates.ngc').read_text()
        self.contract(array,8)
        self.assertEqual(re.findall(r'^G0 (.*)$',array,re.M)[1::2],
                         ['X50.75 Y30','X50.75 Y56','X96.75 Y56','X96.75 Y30'])

    def test_sheetcam_duplicate_array(self):
        # TNG 7.1.20 announces the next part and operation before lifting.
        # One tool change for the entire 10-column, 5-row nest.
        calls = ['section(2000)']
        for n in range(50):
            x,y = 10 + n%10*46, 10 + n//10*26
            if n:
                calls += ['OnNewPart()', 'move(currentX,currentY,100,10)',
                          'feedRate=2000', 'OnNewOperation()', 'power(0)']
            calls += [f'rapid({x+25},{y+10})', 'power(1)',
                      f'arc({x+25},{y+10},{x+20},{y+10},360,1000)', 'power(0)',
                      f'rapid({x},{y})', 'power(1)', f'move({x+40},{y},2000)',
                      f'move({x+40},{y+20},2000)', f'move({x},{y+20},2000)',
                      f'move({x},{y},2000)']
        output = self.output('sheetcam',';'.join(calls+[END]))
        self.contract(output,100)
        self.assertEqual(output.count('M66 P0 L0'),100)
        self.assertEqual(output.count('G0 '),100)
        self.assertEqual(output.count('G2 '),100)

    def test_sheetcam_missing_lift(self):
        early = START+'move(15,10,2000);OnNewPart();'
        for bad in ('rapid(22,10)', 'move(22,10,2000)', 'power(1)', 'finish()',
                    'OnNewOperation();rapid(22,10)', 'OnNewOperation();move(22,10,2000)',
                    'OnNewOperation();power(1)', 'OnNewOperation();power(0);finish()',
                    'feedRate=900;OnNewOperation()', 'operationClass="CodeOperation";OnNewOperation()'):
            self.reject('sheetcam',early+bad)

    def test_geometry(self):
        for kind in KINDS:
            self.assertIn('G1 X10 Y30 F2000\nG1 X50 Y30\nG1 X50 Y10\nG1 X10 Y10',
                          self.output(kind,events('rectangle')))
            self.assertIn('G2 X25 Y50 I-25 J0 F2000\nG2 X75 Y50 I25 J0',self.output(kind,events('full_circle')))
            self.assertIn('G3 X40 Y30 I0 J10\nG2 X50 Y40 I10 J0',self.output(kind,events('mixed')))
            self.assertIn('G1 X410 Y10 F1000',self.output(kind,events('straight')))
            text = self.output(kind,START+'move(10,10,100,3);move(-0.00000001,10.123456,900);'
                               'arc(0,10.123456,5,10.123456,360,2000);move(10,12,500);'+END)
            self.assertIn('G1 X0 Y10.123456 F900\nG2 X10 Y10.123456 I5 J0 F2000\nG2 X0 Y10.123456 I-5 J0\nG1 X10 Y12 F500',text)

    def test_rejections(self):
        for kind in KINDS:
            for calls in ('section(0)', 'section(-1)', 'section(0/0)', 'section(1/0)',
                          'section()', START+'power(0)', START+'rapid(12,12)', START+'finish()',
                          START+'move(11,12,0)', START+'move(11,12,100,1)',
                          START+'move(11,12,1/0)', START+'move(0/0,12,10)',
                          START+'arc(20,10,10,10,180,100)', START+'arc(30,10,15,10,180,100)',
                          START+'arc(20,10,15,10,180,100,1)', START+'move(20,10,100);section(2000)',
                          START+'move(20,10,100);power(0);section(1500)',
                          START+'move(20,10,100);power(0);section(2000,2)'):
                self.reject(kind,calls+';finish()')

    def test_sheetcam(self):
        for case in ('operationClass="CodeOperation";section(2000)', 'OnDrill()', 'OnNewLine()',
                     'toolClass="MarkerTool";section(2000)', START+'power(1)', 'power(0)'):
            self.reject('sheetcam',case)
        out = self.output('sheetcam','currentX=3.40282e38;currentY=currentX;section(2000);'
                          'rapid(currentX,currentY,10);rapid(10,10);power(1);'
                          'commentText=") M3 (abort, BAD";OnComment();move(15,10,2000);'+END)
        self.contract(out,1)
        self.assertNotIn('BAD',out)

    def test_fusion(self):
        for case in ('feedMode=2;section(2000)', 'onManualNC()', 'unit=2;onOpen()',
                     START+'move(15,10,2000);power(0);setupId=2;section(2000)',
                     'tool.type=0;section(2000)', 'currentSection.jetMode=7;section(2000)',
                     'multi=true;section(2000)', 'currentSection.workPlane.forward.z=-1;section(2000)',
                     'currentSection.workOffset=2;section(2000)', 'radiusCompensation=1;onRadiusCompensation()',
                     'onCycle()', 'onRapid5D()', 'onLinear5D()', 'onPassThrough("M3")', START+'onDwell(1)',
                     START+'plane=7;arc(20,10,15,10,180,100)', START+'move(20,10,2000);onSectionEnd()'):
            self.reject('fusion360',case)
        fallback = self.output('fusion360','configured=2000;section();power(1);move(15,10,2000);'+END)
        self.contract(fallback,1,'fusion360')
        out = self.output('fusion360',START+'power(1);move(15,10,2000);power(0);power(0);'
                          'section(2000,1,40,30);power(1);move(50,30,1000);'+END)
        self.contract(out,2,'fusion360')


if __name__ == '__main__':
    unittest.main()
