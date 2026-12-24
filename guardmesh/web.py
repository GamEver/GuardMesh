"""Loopback-only UI for one explicitly selected workspace."""
from base64 import b64encode
from http.server import BaseHTTPRequestHandler,HTTPServer
from io import BytesIO
import json
from pathlib import Path
import secrets
import uuid
import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
from . import edit, change, session, verify, export, resume, current, head
from .mesh import volume, quad, remove, require, manifest, inside


def png(a):
    buf=BytesIO()
    Image.fromarray(a).save(buf,format='PNG')
    return 'data:image/png;base64,'+b64encode(buf.getvalue()).decode()


def surface(m,ct,valid):
    """Bilinear XY(Z) sampling on a dense UV lattice. No prediction or hole fill."""
    h,w=valid.shape
    step=max(1,min(8,1200//max(h,w)))
    uv=np.indices((h*step,w*step),dtype=np.float32)/step
    xyz=np.stack([map_coordinates(a,uv,order=1) for a in m.x.transpose(2,0,1)])
    raw=map_coordinates(ct,xyz[::-1],order=1)
    visible=valid.repeat(step,axis=0).repeat(step,axis=1)
    return png(np.where(visible,np.clip(raw*1.55,0,255),16).astype('u1'))


class Viewer:
    def __init__(self,w,exe=None,normal=None,m7=None):
        self.w,self.exe,self.normal,self.m7=w,exe,normal,m7
        _,_,cfg=session(w)
        require(manifest(Path(cfg['ct']))==cfg['ct_files'],'CT changed')
        self.ct=volume(cfg['ct'],True)

    def frame(self,row=None,col=None,radius=5,axis=2,shift=0,peek=False,pins=(),keep_faces=False):
        m,parent,cfg=session(self.w)
        fixed=verify(m,parent,cfg)
        valid=inside(m.xyz,cfg['shape'])
        require(len(pins)<=128,'Use up to 128 keep pins per selection')
        for i,j in pins:
            require(type(i) is int and type(j) is int and 0<=i<valid.shape[0] and
                    0<=j<valid.shape[1] and valid[i,j] and not fixed[i,j],
                    'Place a keep pin on a visible new vertex')
        full=quad(valid).all(-1)
        old=quad(fixed&valid).all(-1)
        new=full&~old
        if row is None:
            row,col=map(int,np.argwhere(new if new.any() else full)[0])
        require(0<=row<full.shape[0] and 0<=col<full.shape[1], 'Outside grid')
        center=quad(m.x)[row,col].mean(0)
        if not full[row,col]:
            center=np.array(m.seed)
        focus=np.rint(center).astype(int)
        focus[axis]+=shift
        samples=[]
        for dz in (-1,0,1):
            z=int(focus[axis]+dz)
            if not (0<=z<self.ct.shape[2-axis]):
                samples.append(None)
                continue
            img=np.take(self.ct,z,axis=2-axis)
            x,y=np.delete(focus,axis)
            size=min(124,*img.shape)
            u=int(np.clip(x-size//2,0,img.shape[1]-size))
            v=int(np.clip(y-size//2,0,img.shape[0]-size))
            sl=img[v:v+size,u:u+size]
            samples.append(dict(z=z,x=u,y=v,side=size,img=png(np.clip(sl*1.55,0,255).astype('u1'))))
        removed=np.zeros_like(fixed)
        delta=None
        warning=''
        if peek:
            try:
                removed,delta=remove(m,fixed,cfg['shape'],row,col,radius,pins=pins,keep_faces=keep_faces)
            except ValueError as e:
                warning=str(e)
        cells=quad(m.x)[full]
        states=np.where(quad(removed).any(-1),3,np.where(old,1,2))[full]
        xs=[]
        # Exact triangle-plane intersections at the three selected slices.
        for panel in samples:
            lines=[]
            if panel is not None:
                z=panel['z']
                cross=(cells[:,:,axis].min(1)<=z)&(cells[:,:,axis].max(1)>z)
                for q,s in zip(cells[cross],states[cross]):
                    for indices in ([0,1,2],[0,2,3]):
                        tri=q[indices]
                        pts=[]
                        for a,b in zip(tri,tri[[1,2,0]]):
                            if (a[axis]>z)!=(b[axis]>z):
                                pts.extend(np.delete(a+(b-a)*((z-a[axis])/(b[axis]-a[axis])),axis).round(2).tolist())
                        if len(pts)==4:lines.append([int(s),*pts])
            xs.append(lines)
        return dict(id=cfg['id'],row=row,col=col,axis=axis,shift=shift,radius=radius,
                    seed=m.seed,center=center.round(2).tolist(),samples=samples,lines=xs,
                    warning=warning,keep_faces=keep_faces,pins=list(pins),deleted=np.argwhere(removed).tolist(),texture=surface(m,self.ct,full),shape=list(full.shape),new=np.argwhere(new).tolist(),
                    old=np.argwhere(old).tolist(),gone=np.argwhere(quad(removed).any(2)&full).tolist(),
                    blocks=np.argwhere((m.marker>0)|m.hidden).tolist(),delta=delta,
                    fixed=int(fixed.sum()),g=int(m.g[m.visible].max()),last=cfg['operation'],
                    actions=[dict(id=o['id'],active=o['active'],restored=o['restored'],
                                  n=len(o['gen'])) for o in cfg['actions']],
                    native=bool(self.exe and self.normal),r9=bool(self.m7))

    def call(self,d):
        cmd=d['cmd']
        if cmd=='view':
            return self.frame(**d.get('view',{}))
        require(head(self.w)['id']==d['id'],'Stale preview. Refresh first.')
        if cmd in ('block','remove'):
            v=d['view']
            result=edit(self.w,v['row'],v['col'],v['radius'],cmd=='block',expected=d['id'],pins=v.get('pins',()),keep_faces=v.get('keep_faces',False))
        elif cmd in ('release','restore','reblock'):
            result=change(self.w,d['action'],cmd,expected=d['id'])
        elif cmd=='export':
            result=dict(path=export(self.w,self.w/'exports'/uuid.uuid4().hex))
        elif cmd=='resume':
            require(d['steps'] in [1,5] and self.exe and self.normal,'Supply native paths at startup')
            result=resume(self.w,self.exe,self.normal,d['steps'],m7=self.m7 if d.get('filter') else None,expected=d['id'])
        else:raise ValueError('Unknown action')
        return dict(result=result,frame=self.frame())


def serve(w,port,exe,normal,m7):
    view=Viewer(w,exe,normal,m7)
    token=secrets.token_urlsafe()
    html=Path(__file__).with_name('editor.html').read_text().replace('API_TOKEN',token)
    class Local(BaseHTTPRequestHandler):
        def send(self,body,kind='application/json',status=200):
            self.send_response(status)
            self.send_header('Content-Type',kind+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Frame-Options','DENY')
            self.end_headers()
            self.wfile.write(body.encode())
        def do_GET(self):
            if self.path!='/' or self.headers.get('Host')!=host:
                return self.send_error(404)
            self.send(html,'text/html')
        def do_POST(self):
            if (self.path!='/api' or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host
                    or self.headers.get('X-Guard')!=token):
                return self.send_error(403)
            try:
                size=int(self.headers['Content-Length'])
                require(0<size<=4096,'Invalid request')
                response=view.call(json.loads(self.rfile.read(size)))
                body=json.dumps(response,allow_nan=False)
            except Exception as e:
                return self.send(json.dumps(dict(error=str(e))),status=400)
            self.send(body)
    with HTTPServer(('127.0.0.1',port),Local) as server:
        host='127.0.0.1:'+str(server.server_port)
        print('Open http://'+host+'/',flush=True)
        server.serve_forever()
