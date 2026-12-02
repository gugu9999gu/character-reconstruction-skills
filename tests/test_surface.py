import importlib.util
from pathlib import Path
import unittest
import numpy as np

path = Path(__file__).resolve().parents[1] / "skills/multiview-head-reconstruction/scripts/fit_surface.py"
spec = importlib.util.spec_from_file_location("fit_surface", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class SurfaceTests(unittest.TestCase):
    def test_fit_is_fixed_and_test_view_is_independent(self):
        v = np.array([[0.,0.,3.], [.25,0.,3.], [0.,0.,3.]])
        views = [{"R":np.eye(3), "K":np.diag([500.,500.,1.]), "t":[offset,0.,0.],
                  "held_out":i==2} for i,offset in enumerate([-.8,.9,1.1])]
        truth = v[0] + [.004,.009,.012]
        obs = []
        for i,view in enumerate(views):
            p = module.projection(view) @ np.r_[truth,1]
            obs.append({"view":i, "xy":p[:2]/p[2]})
        landmarks = [{"vertex":0,"observations":obs}]
        final, records = module.fit(v, views, landmarks, .5, .025, [1])
        self.assertLess(records[2]["after_px"], .025)
        self.assertTrue(records[2]["held_out"])
        np.testing.assert_allclose(final[0],final[2])
        np.testing.assert_allclose(final[1],v[1],atol=1e-10)
        obs[2]["xy"] += 100.
        changed, _ = module.fit(v, views, landmarks, .5, .025, [1])
        np.testing.assert_array_equal(final,changed)
        views[1] = dict(views[0])
        with self.assertRaises(ValueError):
            module.fit(v, views, landmarks, .5, .025, [1])

