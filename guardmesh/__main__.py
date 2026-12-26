import argparse
import json
import sys
from pathlib import Path
from . import init, preview, edit, change, current, session, verify, export, resume


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        if sys.argv[1:2] == ['compare']:
            print(json.dumps(dict(status='error', error=message)))
            self.exit(1)
        super().error(message)


def main():
    app=_Parser(description='GuardMesh • versioned local GrowPatch edits')
    sub=app.add_subparsers(dest='command',required=True)
    p=sub.add_parser('compare',help='read-only VC3D round-trip comparison (0 equal, 2 different, 1 error)')
    p.add_argument('original',type=Path,metavar='ORIGINAL')
    p.add_argument('exported',type=Path,metavar='EXPORTED')
    def endpoint(name,help):
        p=sub.add_parser(name,help=help)
        p.add_argument('work',type=Path)
        return p
    p=endpoint('init','start a new workspace from an accepted parent, grown mesh and local CT')
    for key in ('parent','grown','ct'):
        p.add_argument(key,type=Path)
    endpoint('check','reopen and verify the current revision')
    endpoint('export','write a new tifxyz copy').add_argument('dest',type=Path)
    for k in ('preview','remove','block'):
        p=endpoint(k,dict(preview='inspect removal without committing',remove='remove once',block='remove and exclude')[k])
        for axis in ('row','col'):
            p.add_argument(axis,type=int)
        p.add_argument('--radius',type=int,default=5)
        p.add_argument('--core-radius',type=float,metavar='R',
                       help='require all new vertices within R and remove only unsupported extras within --radius')
        p.add_argument('--keep-faces',action='store_true',
                       help='also keep all complete faces centered outside the radius')
        p.add_argument('--keep',type=int,nargs=2,action='append',default=[],metavar=('ROW','COL'),
                       help='protect a vertex for this cut, repeatable')
    for k in ('release','restore','reblock'):
        endpoint(k,dict(release='release one exclusion',restore='recover deleted XYZ after release',
                        reblock='add another exclusion for these empty slots')[k]).add_argument('action',type=int)
    for name in ('serve','resume'):
        p=endpoint(name,'local editor' if name=='serve' else 'run the native solver with protection')
        p.add_argument('--exe',type=Path,required=name=='resume')
        p.add_argument('--normal',type=Path,required=name=='resume')
        p.add_argument('--r9-m7',type=Path,help='M7 for optional R9 filtering')
        if name=='serve':
            p.add_argument('--port',type=int,default=8765)
        else:
            p.add_argument('--steps',type=int,default=1)
            p.add_argument('--soft',type=int,default=25)
            p.add_argument('--hard',type=int,default=28)
            p.add_argument('--rng',type=int,default=20261220)
    a=app.parse_args()
    k=a.command
    if k=='compare':
        try:
            from .compare import compare
            result=compare(a.original,a.exported)
            print(json.dumps(result,indent=2,allow_nan=False))
            return 0 if result['status']=='equal' else 2
        except Exception as e:
            print(json.dumps(dict(status='error',error=str(e))))
            return 1
    w=a.work
    try:
        if k=='init':
            result=init(w,a.parent,a.grown,a.ct)
        elif k=='serve':
            from .web import serve
            return serve(w,a.port,a.exe,a.normal,a.r9_m7)
        elif k=='check':
            m,parent,cfg=session(w)
            fixed=verify(m,parent,cfg)
            result=dict(revision=cfg['id'],path=str(current(w)),visible=int(m.visible.sum()),accepted_visible=int(fixed.sum()),
                        excluded=int(((m.marker>0)|m.hidden).sum()),hidden=int(m.hidden.sum()),
                        actions=[{key:t[key] for key in ('id','active','restored','selection')} for t in cfg['actions']],
                        **m.metadata(cfg['pitch']))
        elif k=='preview':
            result=preview(w,a.row,a.col,a.radius,pins=a.keep,keep_faces=a.keep_faces,core_radius=a.core_radius)[1]
        elif k in ('remove','block'):
            result=edit(w,a.row,a.col,a.radius,k=='block',pins=a.keep,keep_faces=a.keep_faces,core_radius=a.core_radius)
        elif k in ('release','restore','reblock'):
            result=change(w,a.action,k)
        elif k=='export':
            result=dict(path=export(w,a.dest))
        elif k=='resume':
            result=resume(w,a.exe,a.normal,a.steps,a.soft,a.hard,a.rng,a.r9_m7)
        print(json.dumps(result,indent=2))
    except Exception as e:
        print(f'GuardMesh: {e}',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
