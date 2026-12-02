import importlib.util
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
def module(name, script):
    p=next((ROOT/"skills").glob("*/scripts/"+script)) if script else ROOT/"tools/record_outcome.py"
    spec=importlib.util.spec_from_file_location(name,p)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class WorkflowTests(unittest.TestCase):
    def test_nonuniform_orbit_and_left_profile(self):
        m=module("views","select_views.py")
        rows=[{"frame":i,"yaw":a,"pitch":0,"roll":0,"quality":1} for i,a in [(0,359),(4,91.5),(8,181),(19,271),(21,294)]]
        result=m.select(rows,90,4)
        self.assertEqual([r["frame"] for r in result],[0,4,8,19])

    def test_unseen_and_unreliable_views(self):
        m=module("views","select_views.py")
        r=m.select([{"frame":2,"yaw":0,"pitch":0,"roll":0,"quality":0}],90,3)
        self.assertTrue(all(x["frame"] is None for x in r))

    def test_orbit_pairing_unique_and_wrap(self):
        m=module("match","pair_orbits.py")
        data=m.pair([(1,359,0,0),(2,90,0,0),(3,270,0,0)],[(12,1,0,0),(14,88,0,0),(16,272,18,0)])
        self.assertEqual([r["hair_frame"] for r in data],[12,14,None])

    def test_depth_validation_and_direction(self):
        m=module("depth","compare_depth.py")
        rows=[{"anchor":2*i+7.,"a":1/i,"b":i,"split":"test" if i%3==0 else "fit"} for i in range(1,16)]
        for col,mode in [("a","meters"),("b","near")]:
            self.assertLess(m.evaluate(rows,col,mode)["p95_absolute"],1e-8)
        with self.assertRaises(ValueError):
            m.evaluate(rows,"b","meters")

    def test_uv_projection_rejects_occluded_facet(self):
        m=module("projection","project_uv.py")
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            rgb=np.full((48,48,3),(200,48,27),dtype=np.uint8)
            Image.fromarray(rgb).save(folder/"source.png")
            # Co-extensive triangles map to different UV islands. The rear is completely hidden.
            xy=np.array([[-.62,-.62],[-.62,.62],[.62,-.62]])
            points=np.vstack([np.c_[xy,np.ones(3)],np.c_[2*xy,np.full(3,2.)]])
            mesh={"vertices":points,"triangles":np.arange(6).reshape(2,3),"uvs":np.array([[0,0],[0,1],[.45,0],[.52,0],[.52,1],[.99,0]]),"uv_triangles":np.arange(6).reshape(2,3)}
            view={"K":[[24,0,24],[0,24,24],[0,0,1]],"R":np.eye(3),"t":[0,0,0],"image":"source.png"}
            img,cov=m.bake(mesh,[view],folder,32)
            self.assertTrue(cov[4,4])
            self.assertTrue(np.allclose(img[4,4],rgb[0,0],atol=1))
            self.assertEqual(cov[4,20],0)
            self.assertEqual(img[4,20].sum(),0)
            Image.fromarray(np.zeros((48,48),dtype=np.uint8)).save(folder/"mask.png")
            self.assertFalse(m.bake(mesh,[dict(view,mask="mask.png")],folder,16)[1].any())

    def test_approval_is_scoped_and_append_only(self):
        m=module("record",None)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            asset=base/"mesh.txt"
            asset.write_text("fixture",encoding="utf-8")
            with self.assertRaises(ValueError):
                m.record(base/"logs","t1","accepted",asset,"jaw","metric")
            item=m.record(base/"logs","t1","accepted",asset,"jaw","metric","I approve this jaw.")
            self.assertEqual(len(item["artifact_sha256"]),64)
            with self.assertRaises(FileExistsError):
                m.record(base/"logs","t1","measured",asset,"jaw","metric")

if __name__=="__main__":
    unittest.main()

