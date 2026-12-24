import argparse
import json
import sys
from pathlib import Path
from . import init, preview, edit, change, current, session, verify, export, resume


def main():
    app=argparse.ArgumentParser(description='GuardMesh • versioned local GrowPatch edits')
    sub=app.add_subparsers(dest='command',required=True)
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
    w=a.work
    k=a.command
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
            result=preview(w,a.row,a.col,a.radius,pins=a.keep,keep_faces=a.keep_faces)[1]
        elif k in ('remove','block'):
            result=edit(w,a.row,a.col,a.radius,k=='block',pins=a.keep,keep_faces=a.keep_faces)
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
