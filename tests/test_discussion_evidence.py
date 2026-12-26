"""Verify an actual roster finding independently of the model's conclusion."""
import unittest

from open_roundtable.schedule_expert import supports_claim


class EvidenceTests(unittest.TestCase):
    def test_pair_must_identify_the_worker_or_room_that_actually_overlaps(self):
        rows = ['Axu:2-6','Bxv:5-8','Cyu:5-9','Dzw:1-3']
        self.assertTrue(supports_claim(rows,'revise','P',['B','A']))
        self.assertTrue(supports_claim(rows,'revise','V',['A','C']))
        for ids in [['B','C'], ['A'], ['A','B','C'], ['A','A'], ['A','Z']]:
            self.assertFalse(supports_claim(rows,'revise','V',ids))
        self.assertFalse(supports_claim(rows,'release','none',[]))

    def test_gap_must_survive_merging_the_whole_roster(self):
        pair = ['Axu:20-23','Bxv:30-32']
        self.assertTrue(supports_claim(pair,'revise','R',['B','A']))
        bridged = pair + ['Cxw:23-30']
        self.assertFalse(supports_claim(bridged,'revise','R',['A','B']))
        self.assertTrue(supports_claim(bridged,'revise','L',['A','C','B']))
        self.assertFalse(supports_claim(bridged,'revise','L',['A','B']))
        self.assertFalse(supports_claim(bridged,'revise','L',['A','C','C']))

    def test_release_requires_an_empty_claim_and_a_clean_audit(self):
        with self.assertRaises(ValueError):
            supports_claim(['Axu:22-26','Axv:30-34'],'release','none',[])
        rows = ['Axu:22-26','Bxv:26-30','Cxu:38-40']
        self.assertTrue(supports_claim(rows,'release','none',[]))
        self.assertFalse(supports_claim(rows,'release','none',['A']))
        self.assertFalse(supports_claim(rows,'revise','none',[]))
        self.assertFalse(supports_claim(rows,'revise','R',['A','C']))
        self.assertFalse(supports_claim(rows,'revise','L',['A','B']))
