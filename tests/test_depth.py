"""Synthetic signed depth, calibration and read-only review checks."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.ndimage import map_coordinates

from guardmesh import head,init
from guardmesh.example import example
from guardmesh.mesh import manifest,read,save
from guardmesh.web import Viewer,texture_samples,affected_area


class Sampling(unittest.TestCase):
    def setUp(self):
        y,x=np.indices((11,5),dtype='f4')
        self.flat=np.stack([x+4,y+4,0*y+6],-1)
        self.valid=np.ones((10,4),bool)
        z,y,x=np.indices((20,20,20))
        self.ct=(10*z).astype('u1')

    def test_signed_normal_and_reversed_grid(self):
        for depth in range(-4,5):
            raw,valid=texture_samples(self.flat,self.ct,self.valid,depth)
            self.assertTrue(valid.all())
            self.assertTrue((raw==60+10*depth).all())
            raw,valid=texture_samples(self.flat[:,::-1],self.ct,self.valid,depth)
            self.assertTrue((raw==60-10*depth).all())

    def test_no_fill_for_hole_or_off_volume(self):
        self.valid[3,2]=False
        x=self.flat.copy()
        raw,valid=texture_samples(x,self.ct,self.valid,-1)
        self.assertEqual(int((~valid).sum()),64)
        self.assertFalse(valid[24:32,16:24].any())
        x[...,2]=1
        self.assertFalse(texture_samples(x,self.ct,self.valid,-2)[1].any())
        x[...,0]=4
        self.assertFalse(texture_samples(x,self.ct,self.valid,2)[1].any())

    def test_sloping_patch_uses_unit_normal(self):
        x=self.flat.copy()
        x[...,2]=x[...,0]
        z,y,col=np.indices(self.ct.shape)
        ct=(15+8*z-4*col).astype('f4')
        raw,valid=texture_samples(x,ct,self.valid,3)
        self.assertTrue(valid.all())
        np.testing.assert_allclose(raw[:,0],15+4*4+36/np.sqrt(2),rtol=1e-6)

    def test_zero_depth_matches_original_sampler(self):
        x=self.flat.copy()
        x+=np.random.default_rng(4).uniform(-.2,.2,x.shape)
        raw,valid=texture_samples(x,self.ct,self.valid,0)
        uv=np.indices(raw.shape,dtype='f4')/8
        xyz=np.stack([map_coordinates(a,uv,order=1) for a in x.transpose(2,0,1)])
        np.testing.assert_array_equal(raw,map_coordinates(self.ct,xyz[::-1],order=1))

    def test_calibration(self):
        face=np.array([[[0,0,0],[3,0,0],[3,4,0],[0,4,0]]])
        for pitch in (9.6,9.362):
            self.assertAlmostEqual(affected_area(face,pitch),12*(pitch/1000)**2,places=12)
        self.assertEqual(affected_area(face[:0],9.362),0.)

    def test_preview_does_not_move_the_selection_or_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'example'
            example(root)
            attrs=root/'ct.zarr/.zattrs'
            cfg=read(attrs)
            cfg['multiscales'][0]['datasets'][0]['coordinateTransformations'][0]['scale']=[9.362]*3
            save(attrs,cfg)
            w=Path(tmp)/'work'
            init(w,root/'parent',root/'grown',root/'ct.zarr')
            before=manifest(w)
            viewer=Viewer(w)
            frames=[viewer.frame(6,10,peek=True,depth=d,keep_faces=True,core_radius=3.5) for d in (-2,0,2)]
            self.assertEqual(len(set(f['texture'] for f in frames)),3)
            for frame in frames:
                self.assertEqual(frame['pitch'],9.362)
                self.assertGreater(frame['affected_mm2'],0)
                self.assertEqual(frame['id'],head(w)['id'])
                for field in ('delta','deleted','lines','samples','center','gone','affected_mm2'):
                    self.assertEqual(frame[field],frames[1][field])
            for bad in (-5,5,2.5,True,None):
                with self.assertRaises(ValueError):
                    viewer.frame(6,10,depth=bad)
            self.assertEqual(before,manifest(w))
