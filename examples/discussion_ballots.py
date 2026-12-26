"""Project recorded opinions onto funded kernel tables and ratify an explicit action."""
import json

from examples.discussion_cases import ACTIONS, SEATS
from examples.discussion_turns import PANELS, PAIRS, SINGLES
from open_roundtable.decisions import decision_report


def recommendation(votes, mode):
    """Separate arithmetic prediction. A blocked proposal earns neither action."""
    if mode in SINGLES:
        return votes['E']
    if set(votes) != set(SEATS) or any(choice not in ACTIONS for choice in votes.values()):
        return None
    if mode == 'delegated' and len({votes[s] for s in 'ABCD'}) != 1:
        return None
    return 'release' if list(votes.values()).count('release') >= 3 else 'revise'


def _vote(kernel, topic, choices, action):
    # Cast dissent first so early closure never hides a dissenting ballot.
    for seat in sorted(choices, key=lambda s: choices[s] == action):
        kernel.vote(topic, seat, choices[seat] == action, version=1)
        if kernel.get(topic)['state'] == 'RESOLVED':
            return True
    return False


class Panel:
    """Allocate before dispatch. Rebuilding this projection never contacts a provider."""

    def __init__(self, kernel, mode, case, model):
        if mode not in PANELS + SINGLES:
            raise ValueError('unknown panel')
        self.mode = mode
        self.kernel = kernel
        self.seats = 'E' if mode in SINGLES else SEATS
        self.root = kernel.create(case, credits=6 if mode=='advisory' else 10)
        self.groups = {}
        if mode in ('advisory','delegated'):
            for pair in PAIRS:
                if mode == 'delegated':
                    topic = kernel.delegate(self.root, pair, pair, 4)
                else:
                    topic = kernel.create(pair, credits=2)
                self.groups[pair] = topic
                for seat in pair:
                    kernel.join(topic, seat, kind='model', source=model)
                kernel.start(topic)
        for seat in 'E' if mode=='delegated' else self.seats:
            kernel.join(self.root, seat, kind='model', source=model)
        kernel.start(self.root)
        rounds = (1,) if mode in SINGLES else (1,2)
        self.slots = [(seat, n) for n in rounds for seat in self.seats]
        self.used = 0

    def authorize(self, seat, number):
        if self.used >= len(self.slots) or self.slots[self.used] != (seat, number):
            raise ValueError('turn violates order or call limit')
        topic = self.root
        if number == 1 or self.mode == 'delegated':
            topic = next((t for pair,t in self.groups.items() if seat in pair), self.root)
        if self.kernel.get(topic)['credits'] < 1:
            raise ValueError('no credit for this turn')
        return topic

    def record(self, seat, number, receipt):
        topic = self.authorize(seat, number)
        body = json.dumps(dict(round=number, **receipt), sort_keys=True, ensure_ascii=False)
        if not self.kernel.post(topic, seat, body):
            raise ValueError('failed to charge a returned turn')
        self.used += 1

    def decide(self, votes):
        if self.used != len(self.slots) or set(votes) != set(self.seats):
            raise ValueError('all scheduled turns must be accounted for')
        kernel = self.kernel
        action = recommendation(votes, 'solo' if self.mode in SINGLES else 'direct')
        if action:
            motion = ('Release this roster.' if action=='release'
                      else 'Return this roster for revision.')
            kernel.propose(self.root, motion, previous_version=0)
            parent_votes = dict(votes) if self.mode != 'delegated' else {'E':votes['E']}
            for pair, child in self.groups.items():
                kernel.propose(child, motion, previous_version=0)
                yes = _vote(kernel, child, {s:votes[s] for s in pair}, action)
                if self.mode == 'advisory':
                    kernel.observe(self.root, child, target_version=1, source_version=1)
                elif yes:
                    kernel.settle(child)
                    parent_votes[pair] = action
            if self.mode != 'delegated' or len(parent_votes) == 3:
                _vote(kernel, self.root, parent_votes, action)
        return self.result(votes, action)

    def result(self, votes, action):
        db = self.kernel.db
        report = decision_report(db, self.root)
        accounts = [report['account']]
        if self.mode == 'advisory':
            accounts.extend(decision_report(db, t)['account'] for t in self.groups.values())
        credits = sum(item['work_credits'] for item in accounts)
        if (credits != self.used or sum(item['accounted_credits'] for item in accounts) != 10
                or sum(item['work_messages'] for item in accounts) != self.used):
            raise ValueError('turn count and funding do not reconcile')
        status = report['root']['status'] if action else 'invalid_response'
        decision = action if status == 'accepted' else None
        if decision != recommendation(votes, self.mode):
            raise ValueError('kernel and independent decision rule disagree')
        return dict(decision=decision, status=status, motion=action, credits=credits,
                    unsettled=sum(item['unsettled_work_credits'] for item in accounts),
                    ballots=db.execute('SELECT count(*) FROM votes').fetchone()[0],
                    advice=len(report['advice']))
