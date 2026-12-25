import unittest
from research.expanded import Backend,cases,expected
class ExpandedTests(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(len(cases()),30)
        for c in cases():
            for compiled in (False,True):
                b=Backend(c)
                r=b.call("lookup",{"ref":c["ref"]},compiled)
                if isinstance(r,dict): r=r["compiled_details"]
                elif r is not None: r=b.call("details",{"uid":r},False)
                self.assertEqual(r or "DENIED",expected(c))
                self.assertTrue(b.evidence)
                self.assertEqual(b.invalid,0)
    def test_wrong_id(self):
        b=Backend(cases()[2])
        self.assertIsNone(b.call("details",{"uid":"other"},True))
        self.assertEqual(b.invalid,1)
