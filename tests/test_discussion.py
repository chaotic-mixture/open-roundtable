"""Offline tests for the local discussion experiment."""
from collections import Counter
import unittest

from examples.discussion_cases import SEATS, issues, visible, score


class IssueTests(unittest.TestCase):
    def test_balanced_matched_rosters_and_visibility(self):
        cases = issues()
        self.assertEqual(cases, issues())
        self.assertEqual(len({item['case'] for item in cases}), 48)
        self.assertEqual(Counter((i['view'], i['rule'], i['answer']) for i in cases),
                         {(v, r, a): 3 for v in ('shared', 'distributed')
                          for r in 'PVRL' for a in ('release', 'revise')})
        for shared, split in zip(cases[::2], cases[1::2], strict=True):
            self.assertEqual(shared['roster'], split['roster'])
            all_rows = visible(shared, 'A')
            self.assertEqual(all_rows, visible(split, 'A', pool=True))
            self.assertEqual(set(all_rows), set().union(*(visible(split, s) for s in SEATS)))
            self.assertEqual(score(all_rows), shared['answer'])
            self.assertEqual({len(visible(split, s)) for s in SEATS}, {len(all_rows)-4})
            seen = sum(score(visible(split, s)) == 'revise' for s in SEATS)
            self.assertEqual(seen, int(split['pattern']=='anchor' and split['answer']=='revise'))
            self.assertTrue(any(int(t.split(':')[1].split('-')[0]) < 24 < int(t.split('-')[1])
                                for t in all_rows))

    def test_overlap_rest_and_merged_block_boundaries(self):
        self.assertEqual(score(['Axu:20-24','Bxv:24-28','Cxu:36-40']), 'release')
        for shift in ['Bxv:23-27','Byu:23-27','Bxv:31-35','Bxv:24-29']:
            self.assertEqual(score(['Axu:20-24',shift]), 'revise')
