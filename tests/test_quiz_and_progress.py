"""Unit tests for the interview question bank, flashcards, distro adaptation, and SQL Server 2022 progress store."""

from __future__ import annotations

import unittest
import uuid

from simulado.content_quiz import CATEGORIES, FLASHCARDS, QUESTIONS, get_questions
from simulado.db_progress import ProgressStore
from simulado.distro import SqlServerConfig, detect_distro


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

    def test_distro_detection_fedora_vs_linux_mint_and_ubuntu(self) -> None:
        fedora_os = (
            'NAME="Fedora Linux"\n'
            'VERSION="44 (KDE Plasma Desktop Edition)"\n'
            'ID=fedora\n'
            'VERSION_ID=44\n'
            'PRETTY_NAME="Fedora Linux 44 (KDE Plasma Desktop Edition)"\n'
        )
        p_fed = detect_distro(os_release_text=fedora_os, probe_host=False)
        self.assertEqual(p_fed.family, "fedora")
        self.assertEqual(p_fed.pkg_manager, "dnf")
        self.assertTrue(p_fed.uses_selinux)
        self.assertEqual(p_fed.bind_mount_suffix, ":Z")

        mint_os = (
            'NAME="Linux Mint"\n'
            'VERSION="22.1 (Xia)"\n'
            'ID=linuxmint\n'
            'ID_LIKE="ubuntu debian"\n'
            'PRETTY_NAME="Linux Mint 22.1"\n'
            'VERSION_ID="22.1"\n'
            'UBUNTU_CODENAME=noble\n'
        )
        p_mint = detect_distro(os_release_text=mint_os, probe_host=False)
        self.assertEqual(p_mint.family, "mint")
        self.assertEqual(p_mint.pkg_manager, "apt-get")
        self.assertEqual(p_mint.ubuntu_codename, "noble")
        self.assertFalse(p_mint.uses_selinux)
        self.assertEqual(p_mint.bind_mount_suffix, "")
        self.assertTrue(any("python-tds" in a for a in p_mint.adaptations))
        self.assertTrue(any("apt-get" in h for h in p_mint.install_hints))

        lmde_os = (
            'NAME="LMDE"\n'
            'ID=linuxmint\n'
            'ID_LIKE=debian\n'
            'PRETTY_NAME="LMDE 6 (faye)"\n'
        )
        p_lmde = detect_distro(os_release_text=lmde_os, probe_host=False)
        self.assertEqual(p_lmde.family, "mint")
        self.assertEqual(p_lmde.pkg_manager, "apt-get")

    def test_progress_store_persistence_on_sql_server_2022(self) -> None:
        db_name = f"SimuladoProgress_Test_{uuid.uuid4().hex[:8]}"
        store = ProgressStore(SqlServerConfig.from_env(), database=db_name)
        try:
            aid = store.record_quiz_attempt("exam", "all", 10, 8, 120, [])
            self.assertGreater(aid, 0)
            store.record_sql_attempt("sql-01", False, "SELECT 1")
            store.record_sql_attempt("sql-01", True, "SELECT 2")
            store.record_arena_attempt("arena-01", True, "SELECT 3")
            store.record_api_mission("api-01", True)

            summary = store.get_summary(total_sql=18, total_api=8, total_arena=15)
            self.assertEqual(summary["quiz_attempts_count"], 1)
            self.assertEqual(summary["quiz_avg_score"], 80.0)
            self.assertEqual(summary["sql_solved_count"], 1)
            self.assertEqual(summary["arena_solved_count"], 1)
            self.assertEqual(summary["api_solved_count"], 1)

            store.reset_progress()
            empty = store.get_summary(total_sql=18, total_api=8, total_arena=15)
            self.assertEqual(empty["quiz_attempts_count"], 0)
            self.assertEqual(empty["sql_solved_count"], 0)
            self.assertEqual(empty["arena_solved_count"], 0)
            self.assertEqual(empty["api_solved_count"], 0)
        finally:
            store.drop_database()


if __name__ == "__main__":
    unittest.main()
