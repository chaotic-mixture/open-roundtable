"""Closed synthetic messages. No vote, grade, question or future chunk crosses the interface."""
from dataclasses import replace
from unittest import TestCase

from examples import yi_channel as y


def block(base=90):
    return tuple(base + 2*(i % 8) if i != 7 else None for i in range(32))


class ChannelChecks(TestCase):
    def setUp(self):
        self.profile = y.calibrate('position', (block(70), block(), block(110)))
        self.stream = y.Channel(41, 'residual', 176, True, self.profile)

    def test_exact_bytes_include_metadata_and_padding(self):
        self.assertEqual(y.HEADER, 20)
        for budget in (128, 176, 208, 608):
            for streaming in (False, True):
                for name in ('text', 'table', 'base', 'residual', 'vector'):
                    with self.subTest(name=name, budget=budget, streaming=streaming):
                        config = y.Channel(10, name, budget, streaming, self.profile)
                        inbox = y.Inbox(config)
                        packets = []
                        for i in range(config.parts):
                            rows = (block(),) if streaming else (block(),)*4
                            msg = config.encode(i, rows)
                            inbox.accept(msg)
                            packets.append(msg)
                        self.assertEqual(sum(map(len, packets)), budget)
                        self.assertEqual(inbox.received, budget)
                        self.assertEqual(inbox.payload, sum(y.payload_size(p) for p in packets))
                        self.assertLessEqual(inbox.payload, budget-y.HEADER*config.parts)
                        decoded = inbox.close()
                        self.assertEqual(len(decoded), 128)
                        self.assertIsNone(decoded[7])
                        if budget == 608 or (name == 'table' and budget >= 208):
                            self.assertEqual(decoded, block()*4)

    def test_cannot_use_later_blocks_to_form_the_first_packet(self):
        config = self.stream
        with self.assertRaises(ValueError):
            config.encode(0, (block(), block(99)))
        inbox = y.Inbox(config)
        inbox.accept(config.encode(0, (block(),)))
        answer = inbox.close()
        self.assertEqual(answer[:32], block())
        self.assertEqual(answer[32:], (None,)*96)
        with self.assertRaises(ValueError):
            inbox.accept(config.encode(1, (block(110),)))
        self.assertEqual(answer, inbox.close())

    def test_bind_message_reference_receiver_revision_and_check_bytes(self):
        wire = self.stream.encode(0, (block(),))
        wrong = [replace(self.stream, trace=42), replace(self.stream, revision=2),
                 replace(self.stream, kind='base'), replace(self.stream, budget=208),
                 replace(self.stream, streaming=False),
                 replace(self.stream, profile=y.calibrate('line', (block(),))),
                 replace(self.stream, profile=y.calibrate('position', (block(80),)))]
        for config in wrong:
            inbox = y.Inbox(config)
            with self.assertRaises(ValueError):
                inbox.accept(wire)
            self.assertEqual(inbox.received, 0)
        inbox = y.Inbox(self.stream)
        for data in (wire[:-1], wire+b' ', bytes([wire[0]^1])+wire[1:], wire[:-1]+bytes([wire[-1]^1])):
            with self.assertRaises(ValueError):
                inbox.accept(data)
        inbox.accept(wire)
        with self.assertRaises(ValueError):
            inbox.accept(wire)
        self.assertEqual(inbox.received, len(wire))

    def test_unseen_coordinate_does_not_become_zero(self):
        data = list(block())
        data[7] = 0
        for name in ('vector', 'base', 'residual'):
            config = replace(self.stream, kind=name)
            inbox = y.Inbox(config)
            inbox.accept(config.encode(0, (tuple(data),)))
            self.assertIsNone(inbox.close()[7])
        table = replace(self.stream, kind='table', profile=None, budget=208)
        inbox = y.Inbox(table)
        inbox.accept(table.encode(0, (tuple(data),)))
        self.assertEqual(inbox.close()[7], 0)
        with self.assertRaises(ValueError):
            replace(self.stream, profile=None)

    def test_wrong_rebound_annotation_remains_a_real_content_control(self):
        current = tuple(99 if i % 2 else 101 for i in range(32))
        donor = tuple(reversed(current))
        cfg = replace(self.stream, profile=y.calibrate('position', ((100,)*32,)))
        left = cfg.encode(0, (current,))
        right = cfg.encode(0, (current,), donor=(donor,))
        self.assertNotEqual(left, right)
        self.assertEqual(left[y.HEADER:y.HEADER+7], right[y.HEADER:y.HEADER+7])
        for data, expected in ((left, current), (right, donor)):
            inbox = y.Inbox(cfg)
            inbox.accept(data)
            self.assertEqual(inbox.close()[:32], expected)
        with self.assertRaises(ValueError):
            replace(cfg, kind='table').encode(0, (current,), donor=(donor,))

    def test_bad_inputs_fail_without_transmission(self):
        for changes in ({'kind': 'unknown'}, {'budget': 125}, {'budget': 108},
                        {'revision': -1}, {'trace': True}, {'streaming': 1}):
            with self.assertRaises(ValueError):
                replace(self.stream, **changes)
        for row in ((False,)*32, (255,)*32, (-1,)*32, (1,)*31, (1.0,)*32):
            with self.assertRaises(ValueError):
                self.stream.encode(0, (row,))
        for name in ('table', 'residual', 'text', 'vector', 'base'):
            cfg = replace(self.stream, kind=name)
            inbox = y.Inbox(cfg)
            inbox.accept(cfg.encode(0, ((None,)*32,)))
            self.assertEqual(inbox.close(), (None,)*128)

    def test_valid_zeroes_and_finite_residual_range(self):
        neutral = y.calibrate('position', ((100,)*32,))
        cfg = replace(self.stream, profile=neutral)
        inbox = y.Inbox(cfg)
        # Four bits give the exact range -7..7, plus an abstention code.
        inbox.accept(cfg.encode(0, ((107, 93, 108, 92)+(100,)*28,)))
        self.assertEqual(inbox.close()[:5], (107, 93, None, None, 100))
        low = replace(cfg, kind='table', budget=128)
        inbox = y.Inbox(low)
        inbox.accept(low.encode(0, ((0,)*31+(None,),)))
        self.assertEqual(inbox.close()[:32], (0,)*31+(None,))
