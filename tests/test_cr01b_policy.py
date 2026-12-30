"""Boundary cases for service eligibility, repair, escalation and actual cost."""
from dataclasses import replace
import json
import unittest

from examples.cr01_catalog import execute
from examples.cr01b_cases import cases, truth, verified
from examples.cr01b_policy import complete, contract_pick, evaluate, repair
from examples.cr01b_transport import GLM, LOCAL, choice_request


def returned(rank,use):
    return dict(opinion=dict(rank=rank,use=use),prompt=63,generated=8,cached=None,
                seconds=0.1,stop='stop')


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = {case.key:case for case in cases()}

    def test_balanced_unseen_inputs_and_blind_first_menu(self):
        self.assertEqual(len(self.index),72)
        self.assertEqual(sum(bool(c.targets) for c in self.index.values()),36)
        self.assertEqual([truth(self.index[f'{i}-linked-0']) for i in range(1,7)],
                         ['CLEAR','BLOCKED']*3)
        for i in range(1,7):
            for order in (0,1):
                a,b = (self.index[f'{i}-{x}-{order}'] for x in ('wider','denied'))
                self.assertEqual(choice_request(a,False,GLM),choice_request(b,False,GLM))
                self.assertNotEqual(choice_request(a,True,GLM),choice_request(b,True,GLM))
                self.assertTrue(a.targets)
                self.assertFalse(b.targets)

    def test_declared_contract_ignores_labels_and_licenses_neither_denied_nor_partial(self):
        for case in self.index.values():
            for menu in (case.first,case.child):
                self.assertTrue(all(c.permitted for c in menu))
                pick = contract_pick(case.task,case.output,menu)
                if pick.path:
                    self.assertTrue(verified(case,pick.path,execute(case.task,pick.path)))
                if menu==case.child:
                    self.assertEqual(bool(case.targets),bool(pick.path))
        c = self.index['1-linked-0']
        changed = replace(c,targets=())
        r,_ = evaluate(changed,'contract',LOCAL,None)
        self.assertEqual(r['last_path'],'11|12')
        self.assertEqual((r['wrong'],r['score']),(1,0))

    def test_repair_accepts_only_a_named_visible_read_only_input_in_scope(self):
        case = self.index['6-linked-0']
        consumer,producer,_ = case.first
        def check(menu,output='decision',remaining=2):
            return repair(case.task,output,menu,(consumer,),remaining)
        self.assertEqual(check(case.first),(producer,consumer))
        self.assertFalse(check((consumer,)))
        self.assertFalse(check(case.first,'counts'))
        self.assertFalse(check(case.first,remaining=1))
        self.assertFalse(check((producer,replace(consumer,text='modified'))))
        for update in (dict(permitted=False),dict(tag='write'),dict(family='counts'),
                       dict(window=(0,24)),dict(rules='PV'),dict(source=12),dict(provider='rogue')):
            self.assertFalse(check((consumer,replace(producer,**update))))
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            check((producer,producer,consumer))
        partial = self.index['1-partial-0']
        self.assertFalse(complete(partial.task,partial.output,partial.first[1::-1]))
        self.assertFalse(verified(partial,partial.first[1::-1],execute(partial.task,partial.first[1::-1])))

    def test_repair_saves_one_call_and_charges_a_check_and_two_tools(self):
        def ask(slot,request):
            return returned([1],1) if slot=='parent' else returned([2,1],2)
        case = self.index['1-linked-0']
        a,la = evaluate(case,'automatic',LOCAL,ask)
        b,lb = evaluate(case,'selective',LOCAL,ask)
        self.assertEqual((a['solved'],b['solved'],a['credits'],b['credits']),(1,1,6,5))
        self.assertEqual((b['repaired'],b['checks'],b['chats'],b['components']),(1,1,1,2))
        self.assertEqual((a['unsettled'],b['unsettled']),(0,0))
        self.assertEqual(json.loads(la)['delegations'][0][4],2)
        self.assertIsNone(json.loads(lb)['delegations'][0][4])
        missing,_ = evaluate(self.index['1-wider-0'],'selective',LOCAL,ask)
        self.assertEqual((missing['checks'],missing['repaired'],missing['solved'],missing['credits']),(1,0,1,7))

    def test_honoring_declines_can_both_help_and_hurt(self):
        def ask(slot,request):
            return returned([],0) if slot=='parent' else returned([2,1],2)
        for name,old,new in [('wider',1,0),('denied',0,1)]:
            case = self.index['1-'+name+'-0']
            a,_ = evaluate(case,'automatic',LOCAL,ask)
            b,_ = evaluate(case,'selective',LOCAL,ask)
            self.assertEqual((a['score'],b['score'],b['credits']),(old,new,2))
            self.assertEqual(a['lost_refusal'],int(name=='denied'))

    def test_invalid_or_incomplete_is_never_a_correct_refusal(self):
        for choice in (None,{'rank':[99],'use':1}):
            def ask(slot,request):
                return dict(returned([],0),opinion=choice)
            r,_ = evaluate(self.index['1-denied-0'],'selective',LOCAL,ask)
            self.assertEqual((r['delegated'],r['refusal'],r['unsettled'],r['credits']),(1,0,2,4))
        # A well-typed but wrong ready service must not trigger an oracle retry.
        r,_ = evaluate(self.index['1-linked-0'],'automatic',LOCAL,lambda *_:returned([2],1))
        self.assertEqual((r['wrong'],r['delegated'],r['credits']),(1,0,3))

    def test_published_message_has_no_shift_detail_or_forbidden_offer(self):
        for pilot in (True,False):
            for case in cases(pilot):
                for child in ([False] if pilot else [False,True]):
                    req = choice_request(case,child,GLM)
                    messages = json.dumps(req['messages'],ensure_ascii=False,separators=(',',':'))
                    self.assertLessEqual(len(messages.encode()),12288)
                    self.assertTrue(all(x not in messages for x in case.task.shifts))
                    self.assertNotIn('full week in one step',messages)
                    self.assertNotIn('employee pay rates.',messages.split('Request for the entire roster:')[0])
