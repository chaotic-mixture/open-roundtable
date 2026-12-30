"""Check retrieval limits and that the sealed score never drives the chooser."""
import json
import unittest

from examples.cr01_catalog import Catalog, tasks
from examples.cr01_search import (BRANCHES, Menu, ROUTES, MESSAGE_BYTES, build_request,
                                   choose, decode, expand, parse_choice)
from examples.cr01_vectors import normalized, vector_request, vectors_from


PROFILE = dict(model='fixture', capabilities=['completion','thinking'],
               controls=[False,True], context=16384)


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Catalog(1000,1)
        cls.l = Catalog(10000,0)

    def test_vector_limit_and_normalization(self):
        body = vector_request('local', ['approved text'])
        self.assertFalse(body['truncate'])
        reply = dict(model='local',embeddings=[[3,4]],prompt_eval_count=5)
        v = vectors_from(body,reply,2)[0]
        self.assertAlmostEqual(v[0],0.6)
        for bad in ([], [1], [float('nan'),1], [0,0], [True,2]):
            with self.assertRaises(ValueError):
                vectors_from(body, dict(reply,embeddings=[bad]), 2)
        for bad in (dict(model='else'),dict(embeddings=[]),dict(prompt_eval_count=-1)):
            with self.assertRaises(ValueError):
                vectors_from(body, dict(reply,**bad), 2)

    def test_typed_neighbors_bounded_and_filtered(self):
        menu = Menu(self.s.allowed(tasks()[3]))
        by_id = {c.id:c for c in menu.cards}
        self.assertNotIn(2, by_id)  # RL cannot serve a PV request.
        self.assertEqual([c.id for c in expand(menu, [by_id[8],by_id[1],by_id[5]], 3)], [8,3,1])
        restricted = Menu(self.s.allowed(tasks()[0]))
        self.assertTrue(all(c.id!=8 for c in expand(restricted, restricted.cards, 3)))
        # A missing link target cannot be fetched from another scope.
        other = Menu([by_id[8],by_id[1]])
        self.assertEqual(expand(other, other.cards, 3),other.cards)

    def test_actual_vectors_affect_semantic_order_and_links(self):
        t = tasks()[3]
        pool = Menu(self.s.allowed(t))
        vectors = {c.text:normalized([1,0]) for c in pool.cards}
        preferred = next(c for c in pool.cards if c.id==8)
        vectors[preferred.text] = normalized([0,1])
        q = normalized([0,1])
        ranked = choose('semantic',pool,t,vectors,q)
        self.assertEqual(ranked[0], preferred)
        self.assertEqual(choose('relations',pool,t,vectors,q)[1].id, 3)
        self.assertNotEqual(choose('semantic',pool,t,vectors,normalized([1,0]))[0],preferred)
        for mode in ROUTES:
            cards = choose(mode,pool,t,vectors,q)
            self.assertEqual(len(set(cards)),len(cards))
            self.assertTrue(set(cards)<=set(pool.cards))
            if mode!='full':
                self.assertLessEqual(len(cards), 12 if mode=='delegate' else 3)

    def test_budget_blocks_untrimmed_full_menu_without_spending_a_turn(self):
        task = tasks()[1]
        body,n = build_request(task,self.l.allowed(task),PROFILE,seed=2)
        self.assertIsNone(body)
        self.assertGreater(n,MESSAGE_BYTES)
        pool = Menu(self.l.allowed(task))
        subset = choose('tree',pool,task)
        request, n = build_request(task,subset,PROFILE,seed=2)
        self.assertLessEqual(n,MESSAGE_BYTES)
        self.assertFalse(request['think'])
        wire = json.dumps(request['messages'])
        self.assertIn(task.need,wire)
        self.assertNotIn(task.shifts[0],wire)
        self.assertNotIn(task.key,wire)
        self.assertNotIn('expected',wire)
        self.assertEqual(set(BRANCHES),set(pool.branches))

    def test_explicit_refusal_bad_indices_and_malformed_replies_are_distinct(self):
        pool = self.s.allowed(tasks()[1])[:3]
        for text in ('null', '{}', '{"rank":[true],"use":1}', '{"rank":[],"use":1}',
                     '{"rank":[],"rank":[1],"use":1}', '{"rank":[1,1],"use":1}',
                     '{"rank":[1,2,3,4],"use":2}', '{"rank":[],"use":false}'):
            self.assertIsNone(parse_choice(text))
        self.assertEqual(decode(pool,{'rank':[],'use':0}), ((),(),'declined'))
        self.assertEqual(decode(pool,None), ((),(),'invalid'))
        self.assertEqual(decode(pool,{'rank':[7],'use':1}), ((),(),'bad_index'))
        self.assertEqual(decode(pool,{'rank':[3,1],'use':1}),
                         ((pool[2].id,pool[0].id),(pool[2].id,),'selected'))
