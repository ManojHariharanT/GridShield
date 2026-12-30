import unittest
import numpy as np
import pandas as pd
from model import preprocess, parse_input, FEATURES
class Tests(unittest.TestCase):
    def test_features(self):
        dates=[str(i) for i in range(20)]; raw=np.array([1.,np.nan,3.,4.,5.]*4)
        X,F=preprocess(raw,dates,2.)
        self.assertEqual(X.shape,(1,20));self.assertEqual(F.shape,(1,11));self.assertTrue(np.isfinite(F).all());self.assertAlmostEqual(F[0,FEATURES.index('missing_ratio')],.2);self.assertEqual(X[0,1],1.)
    def test_validation(self):
        with self.assertRaises(ValueError): parse_input({'readings':[1]},['a','b'])
        with self.assertRaises(ValueError): parse_input({'readings':[1,float('inf')]},['a','b'])
        name,a=parse_input({'csv':'CONS_NO,b,a,FLAG\nX,2,,1\n'},['a','b']);self.assertEqual(name,'X');self.assertTrue(np.isnan(a[0]));self.assertEqual(a[1],2)
    def test_constant(self):
        X,F=preprocess(np.zeros(20),list(map(str,range(20))),1.)
        self.assertTrue(np.isfinite(F).all());self.assertEqual(F[0,FEATURES.index('zero_days_ratio')],1.)
if __name__=='__main__':unittest.main()
