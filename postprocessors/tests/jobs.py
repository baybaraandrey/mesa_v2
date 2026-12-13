"""Metric centerlines for reproducible DXFs and mock CAM input. Positive sweep is CW."""
from math import atan2, degrees
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def box(x, y):
    return [(x,y), (x,y+20), (x+40,y+20), (x+40,y), (x,y)]


def circle(x,y,r,sweep=-360):
    return [(x+r,y), (x+r,y,x,y,sweep)]


JOBS = {
    'rectangle': [box(10,10)],
    'circle': [circle(40,40,20)],
    'rounded': [[(20,10), (60,10), (70,20,60,20,-90), (70,40), (60,50,60,40,-90),
                 (20,50), (10,40,20,40,-90), (10,20), (20,10,20,20,-90)]],
    'flange': [circle(60,60,15)] + [circle(x,y,4) for x,y in [(90,60),(60,90),(30,60),(60,30)]]
              + [circle(60,60,45,360)],
    'parts': [box(10,10),box(65,10),box(120,10)],
    'sharp': [[(10,10),(70,10),(50,40),(40,20),(30,50),(10,10)]],
    'mixed': [[(10,20),(30,20),(40,30,30,30,-90),(50,40,50,30,90),(70,40)]],
    'multi': [circle(30,20,5),box(10,10)],
    'full_circle': [circle(50,50,25,360)],
    'straight': [[(10,10),(210,10),(410,10)]],
}


def drawing(paths):
    # ASCII DXF R12. All entities on layer CUT. Import drawing units as mm.
    data = [0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',0,'ENDSEC',0,'SECTION',2,'ENTITIES']
    for path in paths:
        x,y = path[0]
        for u,v,*arc in path[1:]:
            if not arc:
                data.extend([0,'LINE',8,'CUT',10,x,20,y,30,0,11,u,21,v,31,0])
            else:
                a,b,sweep = arc
                full = abs(sweep) == 360
                data.extend([0,'CIRCLE' if full else 'ARC',8,'CUT',10,a,20,b,30,0,40,
                             ((a-x)**2+(b-y)**2)**.5])
                if not full:
                    lo,hi = degrees(atan2(y-b,x-a))%360, degrees(atan2(v-b,u-a))%360
                    if sweep > 0:
                        lo,hi = hi,lo
                    data.extend([50,lo,51,hi])
            x,y = u,v
    return '\n'.join(map(str,data+[0,'ENDSEC',0,'EOF']))+'\n'


def events(name):
    paths = JOBS[name]
    x0,y0 = paths[0][0]
    calls = [f'section(2000,1,{x0},{y0})']
    for path in paths:
        x,y = path[0]
        calls += [f'rapid({x},{y})','power(1)']
        for index,point in enumerate(path[1:]):
            feed = 1000 if name == 'straight' and index else 2000
            kind = 'move' if len(point)==2 else 'arc'
            calls.append(kind+'('+','.join(map(str,(*point,feed)))+')')
        calls.append('power(0)')
    return ';'.join(calls+['finish()'])


def post(kind, calls):
    tests = ROOT/'tests'
    if kind == 'sheetcam':
        engine = which('lua5.4') or which('lua')
        code = (tests/'sheetcam.lua').read_text()+'\n'+calls
    else:
        engine = which('duk') or which('node')
        code = ('if(typeof print=="undefined"){var print=console.log;}\n'
                + (tests/'fusion.js').read_text() + '\n'
                + (ROOT/'fusion360/mesa_v2.cps').read_text() + '\nonOpen();'+calls)
    if not engine:
        raise RuntimeError('Install Lua and Duktape or Node for callback tests')
    with TemporaryDirectory() as tmp:
        script = Path(tmp)/('job.lua' if kind=='sheetcam' else 'job.js')
        script.write_text(code)
        return run([engine,script],cwd=ROOT,text=True,capture_output=True)


if __name__ == '__main__':
    for name,paths in JOBS.items():
        (ROOT/'examples/geometry'/f'{name}.dxf').write_text(drawing(paths))
        for kind in ('sheetcam','fusion360'):
            result = post(kind,events(name))
            if result.returncode:
                raise SystemExit(result.stderr)
            (ROOT/'examples'/kind/f'mock_{name}.ngc').write_text(result.stdout)
