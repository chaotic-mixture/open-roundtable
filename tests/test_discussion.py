"""Offline tests for the local discussion experiment."""
from collections import Counter
import unittest

from examples.discussion_cases import SEATS, issues, visible, score, boundary, follow_up_issues
from examples.discussion_analysis import changes, change_table
from examples.discussion_turns import PANELS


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

    def test_follow_up_preserves_pairs_and_changes_the_inputs(self):
        sample = follow_up_issues()
        self.assertEqual(len(sample),96)
        self.assertEqual(len(set(boundary(r) for r in sample)),48)
        self.assertTrue(all(r['view']=='shared' for r in sample))
        rosters = {tuple(visible(r,'E',pool=True)) for r in issues()+sample}
        self.assertEqual(len(rosters),120)
        self.assertEqual({r['roster'] for r in sample},set(range(25,121)))
        selected = follow_up_issues([sample[0]['case'],sample[24]['case']])
        self.assertEqual(len(selected),4)
        self.assertEqual(Counter(r['answer'] for r in selected),{'release':2,'revise':2})
        for key in set(map(boundary,sample)):
            a,b = (r for r in sample if boundary(r)==key)
            self.assertEqual(len(set(visible(a,'A'))-set(visible(b,'A'))),1)
            self.assertNotEqual(score(visible(a,'A')),score(visible(b,'A')))
        self.assertEqual(follow_up_issues([]),[])
        with self.assertRaises(ValueError):
            follow_up_issues(['01-shared'])

    def test_paired_sensitivity_missing_turns_and_required_approval(self):
        rows = []
        for case in issues():
            final = 'YNNYY' if case['answer']=='release' else 'YNNNN'
            for mode in PANELS:
                rows.append(dict(case,mode=mode,initial='Y?NNY',final=final,before=None,
                                 decision=None if mode=='delegated' else case['answer'],
                                 final_majority=case['answer'],if_required=None))
        result = changes(rows)
        self.assertIn('direct',change_table(result))
        flat = result['combined']['direct']
        self.assertEqual(flat['first_boundaries']['pending'],24)
        self.assertEqual(flat['final_boundaries']['both_correct'],24)
        self.assertEqual(flat['positions']['recovered'],48)
        self.assertEqual(flat['positions']['release_to_revise'],24)
        self.assertEqual(flat['positions']['revise_to_release'],24)
        self.assertEqual(sum(flat['positions'].values()),240)
        self.assertEqual(flat['required_would_hold']['correct'],48)
        self.assertEqual(flat['decisions']['unresolved_to_correct'],48)
        self.assertEqual(result['shared']['delegated']['final_boundaries']['pending'],12)
        self.assertEqual(result['shared']['delegated']['prevented']['unresolved'],0)
        early = changes([r for r in rows if r['roster']==1])
        self.assertEqual(early['distributed']['advisory']['final_boundaries']['incomplete'],1)
