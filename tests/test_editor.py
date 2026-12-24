import tempfile
import unittest
from pathlib import Path
import numpy as np
import tifffile
import guardmesh as gg
from guardmesh.mesh import load,read,save,manifest
from guardmesh.example import example
from guardmesh.web import Viewer


class Editor(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)/'fixture'
        example(self.root)
        self.a,self.b,self.ct=[self.root/k for k in ('parent','grown','ct.zarr')]
        self.w=Path(t.name)/'work'

    def start(self):
        gg.init(self.w,self.a,self.b,self.ct)
        return load(gg.current(self.w))

    def test_export_copy_preserves_inputs(self):
        prior=manifest(self.root)
        self.start()
        dest=self.w/'exports'/'first'
        gg.export(self.w,dest)
        self.assertEqual(manifest(dest),manifest(gg.current(self.w)))
        for path in (self.a/'child',self.b/'child',self.ct/'child',self.w/'accepted'/'child',dest):
            with self.assertRaises(ValueError):gg.export(self.w,path)
        with self.assertRaises(ValueError):gg.export(self.a,self.w/'bad')
        self.assertEqual(prior,manifest(self.root))

    def test_preview_is_read_only_and_rejects_accepted(self):
        self.start()
        h=gg.head(self.w)
        mask,info=gg.preview(self.w,6,10,2)
        self.assertGreater(info['removed'],0)
        self.assertFalse((mask&load(self.a).visible).any())
        with self.assertRaises(ValueError):gg.preview(self.w,4,4)
        self.assertEqual(gg.head(self.w),h)

    def test_once_and_restore(self):
        x=self.start()
        gg.edit(self.w,6,10,2,False)
        z=load(gg.current(self.w))
        self.assertFalse(z.marker.any())
        self.assertLess(z.visible.sum(),x.visible.sum())
        gg.change(self.w,1,'restore')
        for key in ('x','g','marker'):
            np.testing.assert_array_equal(getattr(x,key),getattr(load(gg.current(self.w)),key))

    def test_overlap_release(self):
        self.start()
        gg.edit(self.w,6,10,2)
        gg.change(self.w,1,'reblock')
        gg.change(self.w,1,'release')
        self.assertTrue(load(gg.current(self.w)).marker.any())
        with self.assertRaises(ValueError):gg.change(self.w,1,'restore')
        gg.change(self.w,2,'release')
        self.assertFalse(load(gg.current(self.w)).marker.any())
        gg.change(self.w,1,'restore')

    def test_inherited_marker(self):
        m=load(self.b)
        m.marker[1,1]=35
        tifffile.imwrite(self.b/'growth_exclusions.tif',m.marker,metadata=None)
        self.start()
        gg.edit(self.w,6,10,2)
        gg.change(self.w,1,'release')
        np.testing.assert_array_equal(m.marker,load(gg.current(self.w)).marker)

    def test_invalid_offset_or_seed(self):
        for key,value in [('grid_offset',[1,2]),('seed_anchor',dict(mode='fixed-vertex',version=2,xyz=[32,32,32]))]:
            m=read(self.b/'meta.json')
            m['grid_offset']=[0,0];m[key]=value
            save(self.b/'meta.json',m)
            with self.assertRaises(ValueError):self.start()

    def test_distance_fold_rejected(self):
        m=load(self.b)
        m.x[6,10]=[5,6,6]
        tifffile.imwrite(self.b/'x.tif',m.x[:,:,0],metadata=None)
        with self.assertRaises(ValueError):self.start()

    def test_unsupported_channel(self):
        (self.a/'extra.tif').write_bytes(b'')
        with self.assertRaises(ValueError):self.start()

    def test_mask_overrides_marker(self):
        m=load(self.b)
        m.marker[6,10]=255
        tifffile.imwrite(self.b/'growth_exclusions.tif',m.marker,metadata=None)
        with self.assertRaises(ValueError):self.start()

    def test_hidden_storage(self):
        for d in (self.a,self.b):
            m=load(d)
            m.hidden[3,3]=True
            m.x[3,3,0]=200
            tifffile.imwrite(d/'mask.tif',m.visible.astype('u1')*255,metadata=None)
            tifffile.imwrite(d/'x.tif',m.x[:,:,0],metadata=None)
        m=self.start()
        self.assertTrue(m.hidden[3,3])
        self.assertEqual(m.x[3,3,0],200)
        self.assertLess(m.meta['bbox'][1][0],200)

    def test_changed_snapshot_refused(self):
        self.start()
        (gg.current(self.w)/'x.tif').write_bytes(b'')
        with self.assertRaises(ValueError):gg.session(self.w)

    def test_browser_stale(self):
        self.start()
        v=Viewer(self.w)
        frame=v.frame(6,10,2,peek=True)
        msg=dict(cmd='block',id=frame['id'],view=dict(row=6,col=10,radius=2))
        v.call(msg)
        with self.assertRaises(ValueError):v.call(msg)

    def test_corrected_max_gen(self):
        self.start()
        gg.edit(self.w,6,10,10)
        m=load(gg.current(self.w))
        self.assertEqual(m.meta['max_gen'],int(m.g[m.visible].max()))
        self.assertEqual(m.meta['max_gen'],1)

    def test_changed_ct_rejected(self):
        self.start()
        (self.ct/'0/0.0.0').write_bytes(b'')
        with self.assertRaises(ValueError):Viewer(self.w)

    def test_lzw_lossless(self):
        from PIL import Image
        m=load(self.b)
        for path in self.b.glob('*.tif'):
            Image.fromarray(tifffile.imread(path)).save(path,compression='tiff_lzw')
        after=self.start()
        for key in ('x','g','marker'):
            np.testing.assert_array_equal(getattr(m,key),getattr(after,key))

    def test_reimport_from_export(self):
        self.start()
        gg.edit(self.w,6,10,2)
        out=self.w/'exports'/'mesh'
        gg.export(self.w,out)
        restart=self.w.parent/'restart'
        gg.init(restart,self.a,out,self.ct)
        self.assertTrue(load(gg.current(restart)).marker.any())
        with self.assertRaises(ValueError):gg.change(restart,1,'release')
