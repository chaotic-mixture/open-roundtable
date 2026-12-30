"""CR-01 contracts. These tests require no model or network."""
from dataclasses import replace
import unittest

from examples.cr01_catalog import (Catalog, FAMILIES, ORDERS, SIZES, tasks, valid_path,
                                   answer_paths, execute, correct, eligible, eligible_rule)
from examples.overnight_score import expected


class CatalogTests(unittest.TestCase):
    def test_disjoint_pilot_five_strata_and_fixed_nine_inputs(self):
        batch = tasks()
        self.assertEqual(len(batch), 45)
        self.assertEqual(len(set(t.key for t in batch)), 45)
        self.assertEqual({t.family for t in batch}, set(FAMILIES))
        pilot = tasks(pilot=True)
        self.assertEqual(len(pilot), 5)
        self.assertFalse({t.need for t in pilot} & {t.need for t in batch})
        self.assertFalse({t.shifts for t in pilot} & {t.shifts for t in batch})
        for i in range(0, len(batch), 5):
            group = batch[i:i+5]
            self.assertEqual(len({t.shifts for t in group}), 1)
            self.assertEqual(len({t.rules for t in group}), 1)
            self.assertEqual(group[0].need, group[1].need)

    def test_nested_catalogs_reorder_slots_not_authority(self):
        small = Catalog(100, ORDERS[0])
        bigger = Catalog(1000, ORDERS[0])
        reordered = Catalog(100, ORDERS[1])
        self.assertEqual(SIZES, (100, 1000, 10000, 100000))
        self.assertEqual(len(small.cards), 100)
        self.assertNotEqual(small.cards, reordered.cards)
        self.assertEqual(set(small.cards), set(reordered.cards))
        self.assertTrue(set(small.cards) < set(bigger.cards))
        self.assertEqual(len({c.provider for c in bigger.cards}), 4)
        for t in tasks():
            for catalog in (small, bigger, reordered):
                visible = catalog.allowed(t)
                self.assertEqual(set(visible), {c for c in catalog.cards if eligible(t, c)})
                self.assertTrue(all(c.permitted and set(t.rules) <= set(c.rules) for c in visible))
                self.assertNotIn(9, {c.id for c in visible})
                self.assertTrue(all({*p} <= {c.id for c in visible} for p in answer_paths(t)))
                if t.family == 'restricted':
                    self.assertEqual(len(visible), 1 if t.rules == 'PVRL' else 2)
                    self.assertTrue(all(eligible_rule(t,c) for c in visible))

    def test_gold_runs_real_tools_and_rejects_invalid_chains(self):
        catalog = Catalog(100, ORDERS[0])
        for t in tasks():
            pool = {c.id:c for c in catalog.allowed(t)}
            for path in answer_paths(t):
                cards = [pool[k] for k in path]
                self.assertTrue(valid_path(t,cards))
                actual = execute(t,cards)
                self.assertTrue(correct(t,path,actual))
                if t.family in ('restricted','open'):
                    self.assertEqual(actual, {k:sorted(expected(t.shifts)[k]) for k in t.rules})
                if t.family == 'composition':
                    for invalid in [cards[::-1],cards[1:], [cards[0],cards[0]]]:
                        self.assertFalse(valid_path(t,invalid))
                        with self.assertRaises(ValueError):
                            execute(t,invalid)
            if t.family == 'unavailable':
                self.assertEqual(answer_paths(t), ())
        restricted = tasks()[0]
        allowed = catalog.allowed(restricted)[0]
        for wrong in (replace(allowed,permitted=False),replace(allowed,rules='L')):
            with self.assertRaises(ValueError):
                execute(restricted,[wrong])

    def test_a_lucky_empty_report_does_not_substitute_a_partial_service(self):
        t = replace(tasks()[1], shifts=('Axv:0-2',))
        item = {c.id:c for c in Catalog(1000,0).allowed(t)}
        sample = next(c for c in item.values() if c.id>10 and c.family=='findings')
        output = execute(t,[sample])
        self.assertFalse(correct(t,(sample.id,),output))
        for path in answer_paths(t):
            self.assertFalse(correct(t,path,{'P':['bogus']}))

    def test_links_exist_for_incomplete_reports_too_and_cannot_override_a_result(self):
        t = replace(tasks()[3], shifts=('Axv:20-24','Bxv:24-28'))
        pool = {c.id:c for c in Catalog(1000,0).allowed(t)}
        self.assertEqual(execute(t,[pool[3],pool[8]]), 'CLEAR')
        self.assertEqual(execute(tasks()[3],[pool[3],pool[8]]), 'BLOCKED')
        decoy = next(c for c in pool.values() if c.source and c.id>10)
        path = (decoy.source,decoy.id)
        self.assertEqual(execute(t,[pool[k] for k in path]), 'CLEAR')
        self.assertFalse(correct(t,path,'CLEAR'))
        self.assertFalse(valid_path(t,[pool[3],decoy]))
