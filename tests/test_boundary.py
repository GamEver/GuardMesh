import tempfile
import unittest
from pathlib import Path
import numpy as np
import guardmesh as gg
from guardmesh.example import example
from guardmesh.mesh import quad,load
from guardmesh.web import Viewer


class FaceBoundary(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name)/'example'
        example(base)
        self.w=Path(temp.name)/'work'
        gg.init(self.w,base/'parent',base/'grown',base/'ct.zarr')

    def test_vertex_and_face_counts(self):
        m=load(gg.current(self.w))
        i,j=np.indices(np.subtract(m.visible.shape,1))
        found=0
        for y in range(2,10):
            for x in range(7,11):
                for r in range(1,7):
                    try:
                        v,a=gg.remove(m,load(self.w/'accepted').visible,(64,64,64),y,x,r)
                        w,b=gg.remove(m,load(self.w/'accepted').visible,(64,64,64),y,x,r,keep_faces=True)
                    except ValueError:
                        continue
                    outside=quad(m.visible).all(2)&(np.hypot(i-y,j-x)>r)
                    self.assertEqual(a['outer_faces'],int((outside&quad(v).any(2)).sum()))
                    self.assertFalse((outside&quad(w).any(2)).any())
                    self.assertEqual(b['outer_faces'],0)
                    found+=int(a['outer_faces']>0)
        self.assertGreater(found,5)

    def test_ownership_and_reload(self):
        v=Viewer(self.w)
        opts=dict(row=6,col=10,radius=4,keep_faces=True,pins=[[5,10]])
        f=v.frame(**opts,peek=True)
        self.assertEqual(f['delta']['outer_faces'],0)
        self.assertNotIn([5,10],f['deleted'])
        result=v.call(dict(cmd='block',view=opts,id=f['id']))
        self.assertEqual(result['frame']['blocks'],f['deleted'])
        self.assertFalse(result['frame']['keep_faces'])
        self.assertTrue(gg.session(self.w)[2]['actions'][0]['selection']['keep_faces'])
        gg.change(self.w,1,'release')
        gg.change(self.w,1,'restore')
        self.assertEqual(gg.preview(self.w,6,10,4,keep_faces=True,pins=[[5,10]])[1],f['delta'])

    def test_bad_mode(self):
        with self.assertRaises(ValueError):gg.edit(self.w,6,10,4,keep_faces='no')
