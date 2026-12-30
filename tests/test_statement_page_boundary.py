"""Offline export/transport page boundary; all receipts are synthetic."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from examples.compare_statements import compare
from examples.peer_node import digest, ledger, packed, partner_statement, reconcile_online


class StatementPageBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "node.json").write_text('{"name":"A","transport":"mtls"}')
        self.db = ledger(self.root)
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO peers VALUES (?,?)", ("B", "https://b.example"))
        for source in ("synthetic-first", "synthetic-second"):
            body = dict(sender="A", recipient="B", source=source, spec={})
            key = digest(body)
            result = dict(id=key, sender="B", recipient="A", credits=0,
                          outcome=dict(state="RESOLVED"))
            self.db.execute("INSERT INTO jobs VALUES (?,?,?,?)",
                            (key, packed(dict(body, id=key)).decode(),
                             packed(result).decode(), 0))
        self.db.commit()
        self.local = partner_statement(self.root, self.db, "B")
        self.remote = dict(self.local, node="B", partner="A")
        self.first, self.last = self.local["entries"]

    def page(self, statement, *, last=False):
        entry = self.last if last else self.first
        return dict(statement, entries=[entry], revision="snapshot",
                    next=None if last else entry["job"])

    def check_cli(self, *args):
        return subprocess.run([sys.executable, "-m", *args], capture_output=True, timeout=30)

    def test_partial_pair_cannot_satisfy_required_job(self):
        for last in (False, True):
            lp, rp = self.page(self.local, last=last), self.page(self.remote, last=last)
            entry = self.last if last else self.first
            for local, remote in ((lp, rp), (self.local, rp), (lp, self.remote)):
                with self.subTest(last=last, local_page="next" in local, remote_page="next" in remote):
                    with self.assertRaisesRegex(ValueError, "complete exported statements"):
                        compare(local, remote, require_job=entry["job"], expect_credits=0)
                    a, b = self.root / "a.json", self.root / "b.json"
                    a.write_bytes(packed(local))
                    b.write_bytes(packed(remote))
                    outcome = self.check_cli("examples.compare_statements", str(a), str(b),
                                             "--require-job", entry["job"], "--expect-credits", "0")
                    self.assertEqual((outcome.returncode, outcome.stdout), (2, b""))
                    self.assertIn(b"complete exported statements", outcome.stderr)

    def test_offline_ledger_reconcile_rejects_terminal_page_even_if_entries_match(self):
        path = self.root / "partner.json"
        # Even a page containing every local entry must not claim export status.
        path.write_bytes(packed(dict(self.remote, revision="snapshot", next=None)))
        before = (self.root / "network.sqlite3").read_bytes()
        result = self.check_cli("examples.peer_node", str(self.root), "reconcile",
                                "B", str(path), "--read-only")
        self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertIn(b"complete exported statements", result.stderr)
        self.assertEqual((self.root / "network.sqlite3").read_bytes(), before)

    def test_complete_exports_and_verified_online_pages_match(self):
        self.assertEqual(compare(self.local, self.remote, list_matched=True),
                         dict(matched=2, differences=[], matched_jobs=[self.first["job"], self.last["job"]]))
        with patch("examples.peer_node.transfer",
                   side_effect=[self.page(self.remote), self.page(self.remote, last=True)]) as transfer:
            result = reconcile_online(self.root, self.db, "B", list_matched=True)
        self.assertEqual(result, dict(matched=2, differences=[],
                                      matched_jobs=[self.first["job"], self.last["job"]]))
        self.assertEqual(transfer.call_count, 2)
        self.assertEqual(transfer.call_args_list[1].args[2],
                         dict(sender="A", after=self.first["job"], revision="snapshot"))


if __name__ == "__main__":
    unittest.main()
