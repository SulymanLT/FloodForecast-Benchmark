"""Small standard-library test suite; no forecast or gauge data."""
import unittest
from sensitivity import score_pair, summarize

class Scores(unittest.TestCase):
    def test_collapsed(self):
        self.assertEqual(score_pair([1]*6,2),(1,1))
    def test_ties(self):
        self.assertAlmostEqual(score_pair([0,0,0,2,2,2],1)[0],.5)
        self.assertAlmostEqual(score_pair([0,0,0,2,2,2],1)[1],.4)
    def test_invalid(self):
        for x in [[1]*5,[0]*5+[float("nan")],[0]*5+[-1]]:
            with self.assertRaises(ValueError):
                score_pair(x,1)
    def test_two_gauges_dropped_together(self):
        rows=[dict(issue=t, empirical=e, fair=e, persistence=0,covered=True,tie=True,flat=False)
              for t,e in [('a',1),('a',3),('b',6),('b',8)]]
        self.assertEqual(summarize(rows)['fair_delta_range_after_single_issue_deletion'],[2,7])

if __name__ == '__main__':
    unittest.main()
