"""Post hoc feasibility check on the two narrow YI-003 budget settings.

The payload is the unchanged six-bit event table. Pack two pairs of bounded
header fields into nibbles and keep the complete trace identifier and checksum.
This is a construction for this synthetic domain, outside the registered arms.
"""
from collections import Counter
from itertools import product
import struct
from time import perf_counter_ns
from zlib import crc32

from examples import yi_cases as c, yi_channel as y, yi_framing as f


_FIELDS = struct.Struct('!BBBI')
_CRC = struct.Struct('!I')
HEADER = _FIELDS.size + _CRC.size
BUDGETS = (148, 152)


def _prefix(trace, part, total):
    if (not y._uint(trace, 2**32) or not y._uint(part, 4)
            or type(total) is not int or total not in BUDGETS):
        raise ValueError('invalid frame identity or size')
    # Version 3 / encoding 2, revision 1, part / four parts, 32-bit trace.
    return _FIELDS.pack(0x32, 1, (part << 4) | 4, trace)


def encode(row, trace, part, total):
    prefix = _prefix(trace, part, total)
    y._check((row,))
    present = [v for v in row if v is not None]
    if present and max(present)-min(present) > 62:
        raise ValueError('six-bit lossless table requires a spread of at most 62 ticks')
    capacity = total//4-HEADER
    body = y._table(row, capacity).ljust(capacity, b'\0')
    return prefix+_CRC.pack(crc32(prefix+body))+body


def decode(packet, trace, part, total):
    prefix = _prefix(trace, part, total)
    body = packet[HEADER:]
    if (len(packet) != total//4 or packet[:_FIELDS.size] != prefix
            or _CRC.unpack(packet[_FIELDS.size:HEADER])[0] != crc32(prefix+body)):
        raise ValueError('wrong or damaged frame')
    values, used = y._read_table(body)
    if used != 26 or any(body[used:]) or body[1]-body[0] > 62 or y._table(values, len(body)) != body[:used]:
        raise ValueError('outside the bounded lossless encoding')
    return values


def check(*, seeds=f.SEEDS, repeats=c.REPEATS):
    rows = []
    for regime, budget in product(f.REGIMES, BUDGETS):
        counts = Counter()
        for seed, i in product(seeds, range(repeats)):
            world = f.scene(seed, regime, i)
            received = ()
            for part in range(4):
                source = world.pulses[32*part:32*part+32]
                start = perf_counter_ns()
                frame = encode(source, world.trace, part, budget)
                middle = perf_counter_ns()
                received += decode(frame, world.trace, part, budget)
                end = perf_counter_ns()
                counts.update(sent=len(frame), headers=HEADER, payload=26,
                              padding=len(frame)-HEADER-26, frames=1,
                              encode_ns=middle-start, decode_ns=end-middle)
            if received != world.pulses:
                raise ValueError('lossless construction failed')
            qs = c.questions(world)
            gold = c.oracle(world, qs)
            answers = c.solve(received, world.marks, qs)
            if gold != answers:
                raise ValueError('receiver and reference disagree')
            metrics = c.measure(gold, answers, qs, answers, answers)
            counts.update(traces=1, **{k: metrics[k] for k in (
                'correct', 'wrong', 'abstain', 'justified', 'unsupported', 'rise_correct')})
        rows.append(dict(regime=regime, budget=budget, **counts))
    return rows


if __name__ == '__main__':
    for row in check():
        print(row['budget'], row['regime'], row['frames'], 'frames,', row['sent'], 'bytes,',
              row['correct'], 'correct,', row['justified'], 'justified unknowns')
