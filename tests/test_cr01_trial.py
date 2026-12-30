"""Exercise actual SQLite charges where the first attempt and final result differ."""
import unittest

from examples.cr01_catalog import Catalog, tasks
from examples.cr01_search import Menu, choose
from examples.cr01_trial import trial
from examples.cr01_vectors import normalized


CONFIG = dict(chat=dict(model='test',capabilities=[],controls=[],context=16384),
              index=dict(profile=dict(model='embed')),illustrated=True)


def reply(choice):
    return dict(prompt=200,generated=15,cached=0,opinion=choice,stop='stop',seconds=0.1)


class TrialTests(unittest.TestCase):
    def test_all_seven_credits_are_available_without_rebilling_delivery(self):
        task = tasks(True)[3]
        pool = Menu(Catalog(100,2).allowed(task))
        vectors = {c.text:normalized([1,2]) for c in pool.cards}
        child = [c.id for c in choose('delegate',pool,task)]
        events = []
        def dispatch(slot,req):
            events.append(slot)
            if slot=='vector':
                return dict(prompt=10,vector=list(normalized([1,2])),seconds=0.01)
            if slot=='parent':
                return reply(dict(rank=[],use=0))
            return reply(dict(rank=[child.index(i)+1 for i in (3,8)],use=2))
        row,_,times = trial('full budget',task,'relations',pool,vectors,CONFIG,1,dispatch)
        self.assertEqual(events,['vector','parent','child'])
        self.assertEqual((row['lookups'],row['embed_calls'],row['chat_calls'],row['components']),
                         (2,1,2,2))
        self.assertEqual((row['credits'],row['unsettled']),(7,0))
        self.assertEqual((row['first_solved'],row['solved'],row['final_path']),(0,1,'3|8'))
        self.assertEqual((row['child_input'],row['input_tokens']),(200,400))
        self.assertLessEqual(times['child_search_seconds'],times['search_seconds'])

    def test_oversized_menu_never_dispatches_a_parent_or_claims_recall(self):
        task = tasks()[1]
        pool = Menu(Catalog(10000,0).allowed(task))
        calls = []
        def dispatch(slot,req):
            calls.append(slot)
            return reply(dict(rank=[],use=0))
        r,_,_ = trial('limit',task,'full',pool,None,CONFIG,1,dispatch)
        self.assertEqual(calls,['child'])
        self.assertEqual((r['first_status'],r['first_menu'],r['recall3']),('over_limit','',0))
        self.assertEqual((r['credits'],r['score'],r['refusal']),(3,0,0))

    def test_semantically_wrong_executable_plan_never_receives_an_oracle_retry(self):
        task = tasks()[1]
        pool = Menu(Catalog(100,0).allowed(task))
        total = next(i for i,c in enumerate(pool.cards,1) if c.id==5)
        def dispatch(slot,req):
            self.assertEqual(slot,'parent')
            return reply(dict(rank=[total],use=1))
        r,_,_ = trial('wrong output',task,'full',pool,None,CONFIG,1,dispatch)
        self.assertEqual((r['status'],r['final_path'],r['delegated']),('selected','5',0))
        self.assertEqual((r['wrong'],r['score'],r['components'],r['credits']),(1,0,1,3))
