from research.train import fixture
from research.runtime import ExperimentalEngine
import numpy as np
from pathlib import Path
import unittest
from research.preprocessing import clean,sequence,fit_scale
from research.feature_engineering import features
from research.threshold_optimization import choose
from research.evaluate import evaluate
class Research(unittest.TestCase):
 def test_preprocess(self):
    raw,y,d=fixture()
    for method in ['mask','median','interpolate','fill']:
        x=clean(raw,method)
        conf=dict(method=method,stride=1,**fit_scale(x[:90]))
        self.assertTrue(np.isfinite(sequence(x,raw,conf)).all())
        full,keys=features(x,raw,d)
        first,_=features(x[:1],raw[:1],d)
        np.testing.assert_allclose(first[0],full[0],atol=1e-5)
        self.assertIn('leading_gap',keys)
        self.assertTrue(np.isfinite(full).all())
 def test_threshold(self):
    y=np.array([0,1]*300)
    p=np.linspace(0,1,600)
    t,curve=choose(y,p)
    metrics=evaluate(y,p,t,np.zeros(600))
    self.assertEqual(metrics['precision_at_500'],.5)
    self.assertEqual(metrics['recall_at_50'],25/300)
    self.assertAlmostEqual(max(x[1] for x in curve),metrics['f1'])
 def test_roundtrip(self):
    if not list(Path('research/models_v2').glob('fixture-*/weighted-42/encoder.keras')):
        self.skipTest('Run the fixture first')
    raw,y,d=fixture()
    path=sorted(Path('research/models_v2').glob('fixture-*/weighted-42'))[-1]
    run=path.parent.name
    ix=np.load(Path('research/experiments')/run/'split.npz')['test']
    saved=np.load(Path('research/results')/run/'weighted-42-test.npz')['scores']
    engine=ExperimentalEngine(path)
    for i in range(3):
     r=engine.predict({'readings':[v if np.isfinite(v) else None for v in raw[ix[i]]]})
     print(i,abs(saved[i]-r['score']),r['additivity_error'])
     assert abs(saved[i]-r['score'])<1e-5 and r['additivity_error']<1e-5
