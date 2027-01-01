"""Paired synthetic split observations and an independent answer key for Yi."""
from dataclasses import dataclass
from itertools import product
from random import Random
from time import perf_counter_ns

from examples.yi_channel import BLOCKS, HEADER, WIDTH, Channel, Inbox, payload_size


SEEDS = (5101, 5107, 5113, 5119)
REGIMES = ('regular', 'shifted')
RELATIONS = ('before', 'near', 'rise')
METHODS = ('position', 'line')
ARMS = ('none', 'text', 'table', 'base', 'residual', 'swapped', 'vector', 'drop')
BUDGETS = (128, 176, 208, 608)
REPEATS = 24
SIZE = BLOCKS*WIDTH


@dataclass(frozen=True)
class Scene:
    trace: int
    pulses: tuple
    marks: tuple
    donor: tuple


@dataclass(frozen=True)
class Query:
    kind: str
    indices: tuple


@dataclass(frozen=True)
class Setting:
    method: str
    budget: int
    streaming: bool
    arm: str


@dataclass(frozen=True)
class Record:
    values: tuple
    sent: int = 0
    received: int = 0
    headers: int = 0
    payload: int = 0
    padding: int = 0
    encode_ns: int = 0
    decode_ns: int = 0


@dataclass(frozen=True)
class Trial:
    trace: int
    marks: tuple
    records: dict
    queries: tuple
    gold: str


def settings():
    return [Setting(*k) for k in product(METHODS, BUDGETS, (False, True), ARMS)]


def _pulse_block(rng, regime):
    center = rng.randint(80, 175)
    direction, jitter = (1, 3) if regime == 'regular' else (-1, 4)
    missing = rng.sample(range(WIDTH), 4)
    pulses, ideal = [], []
    for i in range(WIDTH):
        pattern = 3*(2*(i % 8)-7) + 2*(i//8)-3
        target = center + direction*pattern
        ideal.append(target)
        value = target + rng.randint(-jitter, jitter)
        pulses.append(None if i in missing[:2] else value)
    return tuple(pulses), ideal, missing[2:]


def references(n=64, *, validation=False):
    rng = Random('yi-002/check' if validation else 'yi-002/fit')
    return tuple(_pulse_block(rng, 'regular')[0] for _ in range(n))


def scene(seed, regime, index):
    if (regime not in REGIMES or type(index) is not int or not 0 <= index < 100
            or type(seed) is not int or not 0 <= seed < 1_000_000):
        raise ValueError('invalid scene')
    trace = seed*1000 + 100*REGIMES.index(regime) + index
    rng, lag, donor = (Random(f'yi-002/{k}/{trace}') for k in ('pulse', 'lag', 'donor'))
    pulses, marks, other = [], [], []
    for _ in range(BLOCKS):
        row, target, hidden = _pulse_block(rng, regime)
        pulses.extend(row)
        for i, x in enumerate(row):
            # When the pulse is unlogged, either side of the mark remains possible.
            mark = target[i] if x is None else x+lag.randint(-5, 5)
            marks.append(None if i in hidden else mark)
        other.extend(_pulse_block(donor, regime)[0])
    return Scene(trace, tuple(pulses), tuple(marks), tuple(other))


def questions(world):
    """Draw by visibility alone. Both coordinates of a missing rise query are ambiguous."""
    rng = Random(f'yi-002/questions/{world.trace}')
    seen, absent = [], []
    for i, pair in enumerate(zip(world.pulses, world.marks, strict=True)):
        (absent if None in pair else seen).append(i)
    rng.shuffle(seen)
    rng.shuffle(absent)
    qs = []
    for kind in RELATIONS:
        for pool in (seen, seen, seen, absent):
            indices = (pool.pop(),) if kind != 'rise' else tuple(sorted([pool.pop(), pool.pop()]))
            qs.append(Query(kind, indices))
    rng.shuffle(qs)
    return tuple(qs)


def oracle(world, queries):
    """Use the original observations, direct inequalities and cross sums for the answer key."""
    out = []
    p, m = world.pulses, world.marks
    for q in queries:
        i, j = q.indices[0], q.indices[-1]
        if None in (p[i], p[j], m[i], m[j]):
            out.append('U')
            continue
        if q.kind == 'before':
            truth = p[i] < m[i]
        elif q.kind == 'near':
            truth = m[i]-2 <= p[i] <= m[i]+2
        elif q.kind == 'rise':
            truth = m[j]+p[i] > m[i]+p[j]
        else:
            raise ValueError('unknown check')
        out.append('T' if truth else 'F')
    return ''.join(out)


def solve(pulses, marks, queries):
    """Receiver sees only decoded values, local marks and the revealed queries."""
    out = []
    for q in queries:
        if any(pulses[i] is None or marks[i] is None for i in q.indices):
            out.append('U')
            continue
        lags = [marks[i]-pulses[i] for i in q.indices]
        if q.kind == 'rise':
            truth = lags[1] > lags[0]
        elif q.kind == 'near':
            truth = abs(lags[0]) <= 2
        elif q.kind == 'before':
            truth = lags[0] > 0
        else:
            raise ValueError('unknown check')
        out.append('T' if truth else 'F')
    return ''.join(out)


def _transfer(trace, pulses, donor, cfg, profile):
    """Only observations from one side. A streaming encoder receives one block per call."""
    if cfg.arm == 'none':
        return Record((None,)*SIZE)
    kind = 'residual' if cfg.arm in ('swapped', 'drop') else cfg.arm
    channel = Channel(trace, kind, cfg.budget, cfg.streaming, profile)
    inbox = Inbox(channel)
    sent = payload = encode = decode = 0
    for i in range(channel.parts):
        def current(data):
            start = i*channel.slots*WIDTH
            return tuple(data[k:k+WIDTH] for k in range(start, start+channel.slots*WIDTH, WIDTH))
        start = perf_counter_ns()
        wire = channel.encode(i, current(pulses), donor=current(donor) if cfg.arm == 'swapped' else None)
        encode += perf_counter_ns()-start
        sent += len(wire)
        payload += payload_size(wire)
        if cfg.arm != 'drop' or i < channel.parts//2:
            start = perf_counter_ns()
            inbox.accept(wire)
            decode += perf_counter_ns()-start
    start = perf_counter_ns()
    values = inbox.close()
    decode += perf_counter_ns()-start
    headers = HEADER*channel.parts
    if sent != cfg.budget or headers+payload > sent:
        raise ValueError('wire budget mismatch')
    return Record(values, sent, inbox.received, headers, payload, sent-headers-payload, encode, decode)


def prepare(world, profiles, configs):
    records = {}
    for cfg in configs:
        if (cfg in records or cfg.method not in profiles
                or profiles[cfg.method].method != cfg.method or cfg.arm not in ARMS):
            raise ValueError('unexpected configuration')
        records[cfg] = _transfer(world.trace, world.pulses, world.donor, cfg, profiles[cfg.method])
    queries = questions(world)
    return Trial(world.trace, world.marks, records, queries, oracle(world, queries))


def measure(gold, answers, queries, baseline, table):
    """Count changes on matched, answerable items. Never score a missing model response as U."""
    if not gold or any(len(row) != len(queries) or set(row)-set('TFU')
                       for row in (gold, answers, baseline, table)):
        raise ValueError('unaligned answers')
    counts = dict.fromkeys(('supported', 'correct', 'wrong', 'abstain', 'justified', 'unsupported',
                            'fixed', 'recovered', 'lost', 'introduced', 'table_gain', 'table_loss'), 0)
    for kind in RELATIONS:
        counts.update({kind+'_'+name: 0 for name in ('supported', 'correct', 'wrong', 'abstain')})
    for target, a, q, b, t in zip(gold, answers, queries, baseline, table, strict=True):
        if target == 'U':
            counts['justified' if a == 'U' else 'unsupported'] += 1
            continue
        metric = 'correct' if a == target else 'abstain' if a == 'U' else 'wrong'
        for prefix in ('', q.kind+'_'):
            counts[prefix+'supported'] += 1
            counts[prefix+metric] += 1
        counts['fixed'] += b not in (target, 'U') and a == target
        counts['recovered'] += b == 'U' and a == target
        counts['lost'] += b == target and a != target
        counts['introduced'] += b == target and a not in ('U', target)
        counts['table_gain'] += t != target and a == target
        counts['table_loss'] += t == target and a != target
    return counts
