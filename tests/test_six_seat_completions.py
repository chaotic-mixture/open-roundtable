"""Exhaust the six-seat A/B/missing space without a model or a ledger."""
from itertools import product
from unittest import TestCase

from examples.evidence_compare import majority, missing_bounds


class SixSeatCompletions(TestCase):
    def test_every_partial_vote_and_pairwise_pending_interval(self):
        profiles = {}
        for votes in product("AB-", repeat=6):
            a, b, absent = map(votes.count, "AB-")
            answers = {i: {"vote": v} for i, v in enumerate(votes) if v != "-"}
            # Complete only absent seats, never substitute for an observed vote.
            outcomes = set()
            for fill in product("AB", repeat=absent):
                total_a = a + fill.count("A")
                outcomes.add("tie" if total_a == 3 else "A" if total_a > 3 else "B")
            expected = next(iter(outcomes)) if len(outcomes) == 1 else "incomplete"
            decision = majority(answers)
            self.assertEqual(decision, expected, votes)
            # The score columns are irrelevant to the pending projection.
            row = dict(ties=int(decision == "tie"), missing=absent,
                       pending=int(decision in ("tie", "incomplete")),
                       all_correct=0, all_wrong=0, all_unknown=0)
            profiles[a, b] = row, {int(v == "tie") for v in outcomes}

        self.assertEqual(len(profiles), 28)
        for left, right in product(profiles, repeat=2):
            x, possible_x = profiles[left]
            y, possible_y = profiles[right]
            differences = [i - j for i in possible_x for j in possible_y]
            self.assertEqual(missing_bounds(x, y)["pending"],
                             [min(differences), max(differences)], (left, right))
