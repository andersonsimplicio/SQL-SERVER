"""Unit tests for the interview question bank, flashcards, and SQLite progress store."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from simulado.content_quiz import CATEGORIES, FLASHCARDS, QUESTIONS, get_questions
from simulado.db_progress import ProgressStore


class TestQuizAndProgress(unittest.TestCase):
    def test_question_bank_integrity(self) -> None:
        self.assertEqual(len(QUESTIONS), 38)
        seen_ids = set()
        for q in QUESTIONS:
            self.assertNotIn(q["id"], seen_ids)
            seen_ids.add(q["id"])
            self.assertIn(q["category"], CATEGORIES)
            self.assertGreaterEqual(len(q["options"]), 4)
            self.assertGreaterEqual(q["correct"], 0)
            self.assertLess(q["correct"], len(q["options"]))
            self.assertTrue(q["explanation"].strip())
            self.assertTrue(q["interview_tip"].strip())

        self.assertEqual(len(get_questions("sql_basics")), 8)
        self.assertEqual(len(get_questions("sql_queries")), 10)
        self.assertEqual(len(get_questions("sql_perf")), 10)
        self.assertEqual(len(get_questions("api_integration")), 10)
        self.assertEqual(len(get_questions("all")), 30)
        self.assertEqual(len(get_questions("everything")), 38)
        self.assertGreaterEqual(len(FLASHCARDS), 8)

    def test_progress_store_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = ProgressStore(Path(tmp) / "progress.db")
            aid = store.record_quiz_attempt("exam", "all", 10, 8, 120, [])
            self.assertGreater(aid, 0)
            store.record_sql_attempt("sql-01", False, "SELECT 1")
            store.record_sql_attempt("sql-01", True, "SELECT 2")
            store.record_api_mission("api-01", True)

            summary = store.get_summary(total_sql=12, total_api=8)
            self.assertEqual(summary["quiz_attempts_count"], 1)
            self.assertEqual(summary["quiz_avg_score"], 80.0)
            self.assertEqual(summary["sql_solved_count"], 1)
            self.assertEqual(summary["api_solved_count"], 1)

            store.reset_progress()
            empty = store.get_summary(total_sql=12, total_api=8)
            self.assertEqual(empty["quiz_attempts_count"], 0)
            self.assertEqual(empty["sql_solved_count"], 0)
            self.assertEqual(empty["api_solved_count"], 0)


if __name__ == "__main__":
    unittest.main()
