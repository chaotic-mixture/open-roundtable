"""Streaming sensitivity check. Charge actual framing and derive conservative evidence bounds."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from random import Random
import struct
from time import perf_counter_ns
from zlib import crc32

from examples import yi_benchmark as b, yi_cases as c, yi_channel as y


SEEDS = (6029, 6037, 6043, 6047)
REGIMES = c.REGIMES + ('mixed',)
BUDGETS = (128, 144, 148, 152, 156, 164, 176, 208)
ARMS = ('table20', 'table15', 'table13', 'residual20', 'residual18', 'guard')
_COMPACT = ('table15', 'table13', 'residual18')
_HEADER = dict(table20=20, table15=15, table13=13, residual20=20, residual18=18)
_PRE = struct.Struct('!BBBBBI')
_CHECK = struct.Struct('!I')
_MODEL = struct.Struct('!BI')


@dataclass(frozen=True)
class Decoded:
    arm: str
    header: int
    used: int
    values: tuple
    bounds: tuple


def scene(seed, regime, index):
    if regime in c.REGIMES:
        return c.scene(seed, regime, index)
    if regime != 'mixed':
        raise ValueError('unknown regime')
    trace = seed*1000+200+index
    sources = [c.scene(seed+1000, r, index) for r in c.REGIMES]
    order = [0, 0, 1, 1]
    Random(f'yi-003/switch/{trace}').shuffle(order)

    def splice(field):
        return sum((getattr(sources[j], field)[32*i:32*i+32] for i, j in enumerate(order)), ())
    return c.Scene(trace, splice('pulses'), splice('marks'), splice('donor'))


def _validate(trace, part, budget):
    if (not y._uint(trace, 2**32) or not y._uint(part, 4)
            or type(budget) is not int or budget not in BUDGETS):
        raise ValueError('invalid streaming configuration')


def _prefix(arm, profile, trace, part, used):
    raw = _PRE.pack(2, _COMPACT.index(arm)+1, 1, part, 4, trace)
    if arm == 'table15':
        raw += struct.pack('!H', used)
    if arm == 'residual18':
        if not isinstance(profile, y.Profile):
            raise ValueError('ordinary table required')
        raw += _MODEL.pack(c.METHODS.index(profile.method)+1, profile.tag)
    return raw


def send(arm, row, profile, trace, part, budget):
    """Only the current pulse block is accessible, including for the local round trip."""
    _validate(trace, part, budget)
    y._check((row,))
    if arm == 'guard':
        args = row, profile, trace, part, budget
        plain = send('table13', *args)
        if profile is None or receive(plain, *args[1:]).values == tuple(row):
            return plain
        candidate = send('residual18', *args)
        return candidate if receive(candidate, *args[1:]).values == tuple(row) else plain
    if arm not in _HEADER:
        raise ValueError('unknown mode')
    kind = 'table' if arm.startswith('table') else 'residual'
    if _HEADER[arm] == 20:
        return y.Channel(trace, kind, budget, True, profile).encode(part, (row,))
    cap = budget//4-_HEADER[arm]
    if kind == 'residual' and profile is None:
        raise ValueError('missing calibration')
    raw = y._write(kind, row, cap, profile)
    body = raw.ljust(cap, b'\0')
    prefix = _prefix(arm, profile, trace, part, len(raw))
    return prefix+_CHECK.pack(crc32(prefix+body))+body


@lru_cache(maxsize=2048)
def _bins(width, bits):
    scale = (1 << bits)-2
    ranges = {}
    for d in range(width+1):
        code = round(d*scale/max(width, scale))
        ranges[code] = (ranges[code][0] if code in ranges else d, d)
    return ranges


def _bounds(kind, body, values):
    if kind == 'residual' or len(body) >= 32:
        return tuple(None if x is None else (x, x) for x in values)
    bits, lo, hi = (len(body)-2)//4, body[0], body[1]
    bins = _bins(hi-lo, bits)
    out = []
    for code in y._unpack(body[2:], bits):
        if code == (1 << bits)-1:
            out.append(None)
        elif code not in bins:
            raise ValueError('unrepresentable code')
        else:
            a, z = bins[code]
            out.append((lo+a, lo+z))
    return tuple(out)


def receive(frame, profile, trace, part, budget):
    _validate(trace, part, budget)
    if len(frame) != budget//4:
        raise ValueError('invalid frame length')
    if frame[0] == 1 and frame[1] in (2, 4):
        kind = 'table' if frame[1] == 2 else 'residual'
        arm = kind+'20'
        box = y.Inbox(y.Channel(trace, kind, budget, True, profile))
        box.accept(frame)
        if frame[4] != part:
            raise ValueError('stale block')
        values = box.close()[32*part:32*part+32]
        body, used = frame[20:], box.payload
    else:
        if frame[0] != 2 or not 1 <= frame[1] <= len(_COMPACT):
            raise ValueError('invalid compact frame')
        arm = _COMPACT[frame[1]-1]
        kind = 'table' if arm.startswith('table') else 'residual'
        n = _HEADER[arm]
        raw, checksum, body = frame[:n-4], frame[n-4:n], frame[n:]
        if _CHECK.unpack(checksum)[0] != crc32(raw+body):
            raise ValueError('damaged frame')
        if profile is None and kind == 'residual':
            raise ValueError('unknown reference')
        values, used = y._read(kind, body, profile)
        y._check((values,))
        if raw != _prefix(arm, profile, trace, part, used) or any(body[used:]):
            raise ValueError('wrong frame or padding')
    return Decoded(arm, _HEADER[arm], used, values, _bounds(kind, body, values))


def certify(bounds, marks, queries):
    """Return a definite answer only if every compatible integer pair agrees."""
    out = []
    for q in queries:
        if any(bounds[i] is None or marks[i] is None for i in q.indices):
            out.append('U')
            continue
        intervals = [(marks[i]-bounds[i][1], marks[i]-bounds[i][0]) for i in q.indices]
        lo, hi = intervals[0]
        if q.kind == 'rise':
            lo, hi = intervals[1][0]-hi, intervals[1][1]-lo
        if q.kind in ('before', 'rise'):
            out.append('T' if lo > 0 else 'F' if hi <= 0 else 'U')
        elif q.kind == 'near':
            out.append('T' if -2 <= lo <= hi <= 2 else 'F' if lo > 2 or hi < -2 else 'U')
        else:
            raise ValueError('unknown check')
    return ''.join(out)


def stream(arm, pulses, profile, trace, budget):
    """Four strictly ordered frames. No access to marks, queries or grades."""
    values, bounds = (), ()
    metrics = Counter(table_frames=0, residual_frames=0)
    for part in range(4):
        row = pulses[32*part:32*part+32]
        args = profile, trace, part, budget
        start = perf_counter_ns()
        wire = send(arm, row, *args)
        middle = perf_counter_ns()
        r = receive(wire, *args)
        end = perf_counter_ns()
        values += r.values
        bounds += r.bounds
        metrics['table_frames' if r.arm.startswith('table') else 'residual_frames'] += 1
        metrics.update(sent=len(wire), headers=r.header, payload=r.used,
                       padding=len(wire)-r.header-r.used, encode_ns=middle-start,
                       decode_ns=end-middle, exact_frames=int(row == r.values))
    return values, bounds, metrics


def _score(gold, qs, marks, measurements, accum):
    answers, certain = {}, {}
    for k, (values, bounds, stats) in measurements.items():
        start = perf_counter_ns()
        answers[k] = c.solve(values, marks, qs)
        middle = perf_counter_ns()
        certain[k] = certify(bounds, marks, qs)
        stats.update(solve_ns=middle-start, certify_ns=perf_counter_ns()-middle)
        accum[k].update(stats)
    for k, a in answers.items():
        table = (*k[:2], 'table13')
        other = answers[table]
        counts = c.measure(gold, a, qs, other, other)
        certified = c.measure(gold, certain[k], qs, certain[table], certain[table])
        accum[k].update({x: counts[x] for x in ('supported', 'correct', 'wrong', 'abstain', 'justified',
                                                 'unsupported', 'rise_correct', 'fixed', 'lost')})
        accum[k].update(changed_wrong=counts['introduced'], cert_correct=certified['correct'],
                        cert_wrong=certified['wrong'], cert_unknown=certified['abstain'],
                        cert_unsupported=certified['unsupported'], cert_lost=certified['lost'],
                        cert_gain=certified['recovered'], cert_rise=certified['rise_correct'])


def collect(*, seeds=SEEDS, repeats=c.REPEATS, budgets=BUDGETS):
    fitted, _ = b.profiles()
    rows = []
    for seed, regime in product(seeds, REGIMES):
        accum = {k: Counter() for k in product(c.METHODS, budgets, ARMS)}
        for i in range(repeats):
            world = scene(seed, regime, i)
            received = {k: stream(k[2], world.pulses, fitted[k[0]], world.trace, k[1]) for k in accum}
            qs = c.questions(world)
            _score(c.oracle(world, qs), qs, world.marks, received, accum)
        rows.extend(dict(seed=seed, regime=regime, method=m, budget=n, arm=a, traces=repeats, **stats)
                    for (m, n, a), stats in accum.items())
    return rows
