"""Independent SQL checks for the frozen v0.0.9 public replay, not live polling."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from examples import phase3_report


class CitationProjection(TestCase):
    def test_published_pooled_panels_have_one_source_and_no_extra_voter(self):
        with TemporaryDirectory() as tmp, patch(
            "socket.socket.connect", side_effect=AssertionError("offline replay")
        ):
            root = Path(tmp) / "report"
            summary = phase3_report.replay(root)["citations"]
            uri = (root / "citations.sqlite3").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                edges = db.execute("SELECT topic, source FROM citations").fetchall()
                panels = {panel for panel, _ in edges}
                sources = {source for _, source in edges}
                self.assertEqual((len(edges), len(panels), len(sources)), (12, 12, 3))
                self.assertTrue(panels.isdisjoint(sources))
                self.assertEqual(panels | sources, {r[0] for r in db.execute("SELECT id FROM topics")})
                for source in sources:
                    self.assertEqual(sum(s == source for _, s in edges), 4)
                    self.assertEqual(db.execute(
                        "SELECT member, cost FROM messages WHERE topic=?", (source,)
                    ).fetchall(), [("public-arithmetic", 1)])
                for panel in panels:
                    posts = db.execute(
                        "SELECT member, cost FROM messages WHERE topic=?", (panel,)
                    ).fetchall()
                    seats = {member for member, _ in posts}
                    self.assertEqual((len(posts), len(seats)), (6, 6))
                    self.assertNotIn("public-arithmetic", seats)
                    self.assertTrue(all(cost == 1 for _, cost in posts))
                    # Ratification may end early. Messages are not recorded votes.
                    votes = db.execute(
                        "SELECT member, agree FROM votes WHERE topic=?", (panel,)
                    ).fetchall()
                    voters = {member for member, _ in votes}
                    self.assertTrue(voters <= seats)
                    self.assertEqual(len(voters), len(votes))
                    self.assertGreaterEqual(sum(agree for _, agree in votes), 4)
                    self.assertEqual(db.execute(
                        "SELECT state FROM topics WHERE id=?", (panel,)
                    ).fetchone(), ("RESOLVED",))
                total, = db.execute("SELECT SUM(cost) FROM messages").fetchone()
                self.assertEqual(total, 12 * 6 + 3)
                self.assertEqual(summary["replay_ledger_credits"], total)
                self.assertEqual(summary["new_model_calls"], 0)
