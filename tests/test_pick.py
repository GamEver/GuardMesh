import tempfile
import unittest
from pathlib import Path

import numpy as np
import guardmesh as gg
from guardmesh.example import example
from guardmesh.mesh import quad,load,safe
from guardmesh.web import Viewer


class Brush(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root=Path(t.name)/'base'
        example(root)
        self.w=Path(t.name)/'work'
        gg.init(self.w,root/'parent',root/'grown',root/'ct.zarr')
        self.m,self.parent,self.cfg=gg.session(self.w)
        self.fixed=self.parent.visible

    def test_all_faces_and_many_sizes(self):
        faces=quad(self.m.visible).all(2)&~quad(self.fixed).all(2)
        i,j=np.indices(self.fixed.shape)
        n=0
        for r,c in np.argwhere(faces).tolist():
            for radius in [1,2,3,4,5,9,100]:
                m=load(gg.current(self.w))
                try:
                    cut,info=gg.remove(m,self.fixed,self.cfg['shape'],r,c,radius)
                except ValueError:
                    continue
                d=np.hypot(i-r-.5,j-c-.5)
                self.assertFalse((cut&((d>radius)|self.fixed|~self.m.visible)).any())
                self.assertEqual(info['outside'],[])
                self.assertTrue(quad(cut)[r,c].any())
                m.x[cut]=-1
                m.g[cut]=0
                self.assertEqual(safe(m,self.fixed,self.cfg['shape']),0)
                n+=1
        self.assertGreater(n,180)

    def test_requested_vertex_and_pin_have_distinct_coordinates(self):
        before=gg.head(self.w)
        full,base=gg.preview(self.w,6,10,3)
        self.assertTrue(full[5,10])
        pins=[[5,10]]
        drop,info=gg.preview(self.w,6,10,3,pins=pins)
        self.assertFalse(drop[5,10])
        self.assertIn(pins[0],info['kept'])
        self.assertEqual(before,gg.head(self.w))
        gg.edit(self.w,6,10,3,pins=pins)
        m=load(gg.current(self.w))
        np.testing.assert_array_equal(m.marker>0,drop)
        np.testing.assert_array_equal(m.x[~drop],self.m.x[~drop])
        self.assertEqual(gg.session(self.w)[2]['actions'][0]['selection']['pins'],pins)
        gg.change(self.w,1,'release')
        gg.change(self.w,1,'restore')
        np.testing.assert_array_equal(load(gg.current(self.w)).x,self.m.x)

    def test_fail_closed(self):
        before=gg.head(self.w)
        for pins in ([[6,10],[7,10],[6,11],[7,11]],[[-1,0]],[[0,0]],[[6,200]]):
            with self.assertRaises(ValueError):gg.edit(self.w,6,10,pins=pins)
        self.assertEqual(before,gg.head(self.w))

    def test_independent_branches(self):
        m=self.m
        m.x[6,8:]=-1
        m.g[6,8:]=0
        safe(m,self.fixed,self.cfg['shape'])
        a,_=gg.remove(m,self.fixed,self.cfg['shape'],4,9,100)
        self.assertFalse(a[6:].any())
        self.assertTrue(a[:6].any())

    def test_ui_block(self):
        v=Viewer(self.w)
        params=dict(row=6,col=10,radius=3,pins=[[5,10]])
        f=v.frame(**params,peek=True)
        self.assertNotIn([5,10],f['deleted'])
        self.assertIn([5,10],f['delta']['kept'])
        after=v.call(dict(id=f['id'],cmd='block',view=params))['frame']
        self.assertEqual(after['blocks'],f['deleted'])
        self.assertEqual(after['pins'],[])
        with self.assertRaises(ValueError):v.call(dict(id=f['id'],cmd='block',view=params))

    def test_impossible_preview(self):
        f=Viewer(self.w).frame(6,10,peek=True,pins=[[6,10],[7,10],[6,11],[7,11]])
        self.assertTrue(f['warning'])
        self.assertFalse(f['deleted'])
        self.assertIsNone(f['delta'])
