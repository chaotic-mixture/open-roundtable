"""An offline timing codec for synthetic pulses. The interface accepts no questions or votes."""
from dataclasses import dataclass
import json
import struct
from zlib import crc32


WIDTH = 32
BLOCKS = 4
VERSION = 1
_PREFIX = struct.Struct('!BBBBBBIIH')
_CRC = struct.Struct('!I')
HEADER = _PREFIX.size + _CRC.size
_KINDS = ('text', 'table', 'base', 'residual', 'vector')
_METHODS = ('position', 'line')


def _uint(n, bound):
    return type(n) is int and 0 <= n < bound


def _check(rows):
    if not rows or any(len(row) != WIDTH or any(
            x is not None and not _uint(x, 255) for x in row) for row in rows):
        raise ValueError('expected 32 pulse offsets in 0..254 or None per block')


def _mean(values):
    xs = [x for x in values if x is not None]
    return round(sum(xs) / len(xs)) if xs else None


def _center(row):
    return _mean(row) or 0


def _canonical(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True).encode('ascii')


@dataclass(frozen=True)
class Profile:
    method: str
    offsets: tuple
    reference: int

    def __post_init__(self):
        if (self.method not in _METHODS or not _uint(self.reference, 2**32)
                or type(self.offsets) is not tuple or len(self.offsets) != WIDTH
                or any(x is not None and (type(x) is not int or abs(x) > 1024)
                       for x in self.offsets)):
            raise ValueError('invalid calibration')

    def card(self):
        return _canonical(dict(version=VERSION, method=self.method, offsets=self.offsets,
                               reference=self.reference))

    @property
    def tag(self):
        return crc32(self.card())

    def predict(self, center, i):
        offset = self.offsets[i]
        if offset is None:
            return None
        return min(254, max(0, center + offset))


def calibrate(method, references):
    """Learn offsets from pulse blocks alone. Missing reference support stays unknown."""
    _check(references)
    centers = list(map(_center, references))
    samples = [(i, x-center) for row, center in zip(references, centers)
               for i, x in enumerate(row) if x is not None]
    offsets = [_mean([d for j, d in samples if i == j]) for i in range(WIDTH)]
    if method == 'line' and samples:
        x0 = sum(i for i, _ in samples)/len(samples)
        y0 = sum(d for _, d in samples)/len(samples)
        slope = sum((i-x0)*(d-y0) for i, d in samples)/(sum((i-x0)**2 for i, _ in samples) or 1)
        offsets = [round(y0 + (i-x0)*slope) if v is not None else None
                   for i, v in enumerate(offsets)]
    return Profile(method, tuple(offsets), crc32(_canonical(references)))


def _pack(codes, bits):
    value = 0
    for code in codes:
        value = (value << bits) | code
    return value.to_bytes(4*bits, 'big')


def _unpack(data, bits):
    value = int.from_bytes(data[:4*bits], 'big')
    return tuple((value >> (bits*i)) & ((1 << bits)-1) for i in reversed(range(WIDTH)))


def _table(row, cap):
    if cap >= WIDTH:
        return bytes(255 if x is None else x for x in row)
    xs = [x for x in row if x is not None] or [0]
    lo, hi = min(xs), max(xs)
    bits = (cap-2)//4
    missing = (1 << bits)-1
    span = max(hi-lo, missing-1)
    codes = [missing if x is None else round((x-lo)*(missing-1)/span) for x in row]
    return bytes([lo, hi]) + _pack(codes, bits)


def _read_table(data):
    if len(data) >= WIDTH:
        return tuple(None if v == 255 else v for v in data[:WIDTH]), WIDTH
    lo, hi = data[:2]
    bits = (len(data)-2)//4
    missing = (1 << bits)-1
    span = max(hi-lo, missing-1)
    row = tuple(None if c == missing else lo+round(c*span/(missing-1))
                for c in _unpack(data[2:], bits))
    if not 0 <= lo <= hi <= 254 or any(v is not None and v > hi for v in row):
        raise ValueError('invalid event range')
    return row, 2+4*bits


def _supported(row, profile):
    return tuple(x is not None and profile.offsets[i] is not None for i, x in enumerate(row))


def _mask(row, profile):
    return _pack(_supported(row, profile), 1)


def _groups(cap):
    n = min(WIDTH, cap-4)
    for g in range(n):
        yield range(g*WIDTH//n, (g+1)*WIDTH//n)


def _residuals(row, profile, bits):
    half = (1 << (bits-1))-1
    center = _center(row)
    for i, x in enumerate(row):
        pred = profile.predict(center, i)
        delta = None if x is None or pred is None else x-pred
        yield delta+half if delta is not None and abs(delta) <= half else 2*half+1


def _write(kind, row, cap, profile, other=None):
    if kind == 'text':
        tokens = []
        used = 0
        for x in row:
            token = '?' if x is None else str(x)
            if used + len(token) + bool(tokens) > cap:
                break
            used += len(token) + bool(tokens)
            tokens.append(token)
        return ','.join(tokens).encode('ascii')
    if kind == 'table':
        return _table(row, cap)
    mask = _mask(row, profile)
    if kind == 'vector':
        active = _supported(row, profile)
        estimates = [_mean([row[i]-profile.offsets[i] for i in group if active[i]])
                     for group in _groups(cap)]
        return mask + bytes(x if _uint(x, 255) else 255 for x in estimates)
    base = f'{_center(row):03d}'.encode('ascii') + mask
    if kind == 'base':
        return base
    bits = min(8, (cap-7)//4)
    codes = list(_residuals(row, profile, bits))
    if other is not None:
        for i, code in enumerate(_residuals(other, profile, bits)):
            if other[i] is not None and row[i] is not None:
                codes[i] = code
    return base + _pack(codes, bits)


def _read(kind, data, profile):
    if kind == 'text':
        raw = data.rstrip(b'\0')
        tokens = raw.split(b',')
        if len(tokens) > WIDTH or any(t != b'?' and not t.isdigit() for t in tokens):
            raise ValueError('invalid text')
        row = tuple(None if t == b'?' else int(t) for t in tokens)
        return row + (None,)*(WIDTH-len(row)), len(raw)
    if kind == 'table':
        return _read_table(data)
    if kind == 'vector':
        active = _unpack(data, 1)
        row = []
        for j, group in enumerate(_groups(len(data))):
            coeff = data[j+4]
            row.extend(profile.predict(coeff, i) if active[i] and coeff != 255 else None
                       for i in group)
        return tuple(row), min(WIDTH+4, len(data))
    if not data[:3].isdigit() or int(data[:3]) >= 255:
        raise ValueError('invalid center')
    center, active = int(data[:3]), _unpack(data[3:], 1)
    estimates = [profile.predict(center, i) if present else None for i, present in enumerate(active)]
    if kind == 'base':
        return tuple(estimates), 7
    bits = min(8, (len(data)-7)//4)
    codes = _unpack(data[7:], bits)
    half = (1 << (bits-1))-1
    row = tuple(x+c-half if x is not None and c != 2*half+1 and 0 <= x+c-half < 255 else None
                for x, c in zip(estimates, codes))
    return row, 7+4*bits


def payload_size(wire):
    return _PREFIX.unpack(wire[:_PREFIX.size])[-1]


@dataclass(frozen=True)
class Channel:
    trace: int
    kind: str
    budget: int
    streaming: bool
    profile: Profile | None = None
    revision: int = 1

    def __post_init__(self):
        if (not _uint(self.trace, 2**32) or self.kind not in _KINDS
                or not _uint(self.budget, 65536) or self.budget < 128 or self.budget % BLOCKS
                or type(self.streaming) is not bool or not _uint(self.revision, 256)):
            raise ValueError('invalid channel settings')
        if self.kind not in ('text', 'table') and not isinstance(self.profile, Profile):
            raise ValueError('shared calibration required. Request an event table.')

    @property
    def parts(self):
        return BLOCKS if self.streaming else 1

    @property
    def slots(self):
        return BLOCKS//self.parts

    @property
    def capacity(self):
        return (self.budget//self.parts-HEADER)//self.slots

    def _prefix(self, part, used):
        if not _uint(part, self.parts) or used > self.capacity*self.slots:
            raise ValueError('invalid frame dimensions')
        prof = None if self.kind in ('text', 'table') else self.profile
        return _PREFIX.pack(VERSION, _KINDS.index(self.kind)+1,
                            _METHODS.index(prof.method)+1 if prof else 0, self.revision,
                            part, self.parts, self.trace, prof.tag if prof else 0, used)

    def encode(self, part, rows, *, donor=None):
        _check(rows)
        if len(rows) != self.slots:
            raise ValueError('wrong number of blocks')
        if donor is not None:
            _check(donor)
            if self.kind != 'residual' or len(donor) != self.slots:
                raise ValueError('invalid swap')
        chunks = [_write(self.kind, row, self.capacity, self.profile,
                         None if donor is None else donor[i]) for i, row in enumerate(rows)]
        prefix = self._prefix(part, sum(map(len, chunks)))
        body = b''.join(chunk.ljust(self.capacity, b'\0') for chunk in chunks)
        # A corruption check for this offline experiment, never a credential.
        return prefix + _CRC.pack(crc32(prefix+body)) + body


class Inbox:
    def __init__(self, channel):
        self.channel = channel
        self.received = self.payload = 0
        self._parts = {}
        self._closed = False

    def accept(self, wire):
        cfg = self.channel
        if self._closed or len(wire) != cfg.budget//cfg.parts:
            raise ValueError('closed or incorrectly sized')
        prefix, check, body = wire[:_PREFIX.size], wire[_PREFIX.size:HEADER], wire[HEADER:]
        *_, part, total, trace, tag, used = _PREFIX.unpack(prefix)
        if (part in self._parts or prefix != cfg._prefix(part, used)
                or _CRC.unpack(check)[0] != crc32(prefix+body)):
            raise ValueError('duplicate, incompatible or damaged frame')
        rows = []
        measured = 0
        for i in range(cfg.slots):
            data = body[i*cfg.capacity:(i+1)*cfg.capacity]
            row, consumed = _read(cfg.kind, data, cfg.profile)
            _check((row,))
            if any(data[consumed:]):
                raise ValueError('invalid padding')
            rows.extend(row)
            measured += consumed
        if measured != used:
            raise ValueError('inconsistent payload size')
        self._parts[part] = tuple(rows)
        self.received += len(wire)
        self.payload += used

    def close(self):
        self._closed = True
        missing = (None,)*(self.channel.slots*WIDTH)
        return sum((self._parts.get(i, missing) for i in range(self.channel.parts)), ())
