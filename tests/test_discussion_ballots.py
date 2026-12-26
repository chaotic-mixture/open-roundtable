"""Binary proposals remain subject to the kernel's binding approval rules."""
from contextlib import closing
from itertools import product
import unittest

from examples.discussion_ballots import Panel, recommendation
from examples.discussion_cases import SEATS, ACTIONS
from open_roundtable.core import Kernel


class PanelTests(unittest.TestCase):
    def panel(self, positions, mode):
        with closing(Kernel(':memory:')) as kernel:
            panel = Panel(kernel, mode, 'fixture', 'test:1')
            for n in (1,2):
                for seat in SEATS:
                    panel.record(seat,n,dict(opinion=positions[seat]))
            return panel.decide(positions)

    def test_all_binary_majorities_include_explicit_returns_for_revision(self):
        for bits in product(ACTIONS,repeat=5):
            positions = dict(zip(SEATS,bits))
            most = 'release' if bits.count('release')>=3 else 'revise'
            for mode in ('delegated','direct','advisory'):
                outcome = self.panel(positions,mode)
                blocked = mode=='delegated' and len(set(bits[:4]))!=1
                self.assertEqual(outcome['decision'], None if blocked else most)
                self.assertEqual(outcome['credits'],10)
                self.assertEqual(outcome['advice'],2 if mode=='advisory' else 0)
                self.assertEqual(outcome['unsettled']>0,blocked)
                self.assertEqual(outcome['decision'],recommendation(positions,mode))

    def test_invalid_answer_never_counts_as_no_or_as_free_work(self):
        positions = {s:'revise' for s in SEATS}
        positions['B'] = None
        for mode in ('direct','delegated','advisory'):
            result = self.panel(positions,mode)
            self.assertIsNone(result['decision'])
            self.assertEqual((result['credits'],result['ballots']),(10,0))
