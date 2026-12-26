"""CLI 도움말·종료 코드·파일 생성 여부와 실제 모듈 실행을 검증한다."""

from __future__ import annotations

import os
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import shutil
import sys
import time
import unittest
from uuid import uuid4
from unittest.mock import patch
from zipfile import ZipFile
import csv
import re

from budget_app.cli import main


PROJECT_ROOT = Path(__file__).resolve().parents[1]
HELP_COMMANDS = (
    (), ("add",), ("list",), ("search",), ("summary",),
    ("budget",), ("budget", "set"), ("budget", "show"),
    ("category",), ("category", "add"), ("category", "list"),
    ("category", "remove"), ("update",), ("delete",), ("import",), ("export",),
    ("backup",), ("recurring",), ("recurring", "add"), ("recurring", "list"),
    ("recurring", "remove"), ("recurring", "generate"),
)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        # Windows 제한 환경에서도 접근 가능한 일반 권한으로 임시 폴더를 만든다.
        self.work_dir = PROJECT_ROOT / f".cli-test-{uuid4().hex}"
        self.work_dir.mkdir()
        self.addCleanup(self.cleanup_work_dir)

    def cleanup_work_dir(self) -> None:
        target = self.work_dir.resolve()
        if target.parent != PROJECT_ROOT.resolve() or not target.name.startswith(".cli-test-"):
            raise ValueError("검증 폴더가 프로젝트 밖을 가리킵니다.")
        # 검증 대상은 빈 폴더이므로 재귀 삭제 없이 정리한다.
        # 동기화·검사 프로세스가 Windows 폴더를 잠시 잡는 경우에만 재시도한다.
        for attempt in range(30):
            try:
                if target.exists():
                    shutil.rmtree(target)
                return
            except PermissionError:
                if attempt == 29:
                    raise
                time.sleep(0.1)

    def run_cli(self, *args: str, inputs: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
        stdout, stderr = StringIO(), StringIO()
        previous_directory = Path.cwd()
        try:
            os.chdir(self.work_dir)
            with redirect_stdout(stdout), redirect_stderr(stderr), patch("builtins.input", side_effect=[*inputs, EOFError()]):
                try:
                    code = main(args)
                except SystemExit as error:
                    code = error.code
        finally:
            os.chdir(previous_directory)
        return subprocess.CompletedProcess(args, code, stdout.getvalue(), stderr.getvalue())

    def test_module_entrypoint(self) -> None:
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "utf-8"
        before = set(PROJECT_ROOT.iterdir())
        result = subprocess.run(
            [sys.executable, "-B", "-m", "budget_app", "--help"],
            cwd=PROJECT_ROOT, env=environment, capture_output=True,
            text=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--data-dir", result.stdout)
        self.assertEqual(result.stderr, "")
        self.assertEqual(set(PROJECT_ROOT.iterdir()), before)

    def test_every_help_succeeds_without_creating_files(self) -> None:
        for command in HELP_COMMANDS:
            for global_options in ((), ("--data-dir", "custom/nested")):
                with self.subTest(command=command, global_options=global_options):
                    result = self.run_cli(*global_options, *command, "--help")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("--help", result.stdout)
                    self.assertEqual(result.stderr, "")
                    self.assertEqual(list(self.work_dir.iterdir()), [])

    def test_help_describes_required_interfaces(self) -> None:
        root = self.run_cli("--help")
        for command in ("add", "list", "search", "summary", "budget", "category", "update", "delete", "import", "export"):
            self.assertIn(command, root.stdout)
        for option in ("--from", "--to", "--category", "--type", "--q", "--tag"):
            self.assertIn(option, self.run_cli("search", "--help").stdout)

    def test_invalid_commands_fail_with_hint_without_files(self) -> None:
        for arguments in (
            (), ("unknown",), ("budget",), ("category",),
            ("delete",), ("summary",), ("budget", "set", "--month", "2024-01"),
            ("--hel",), ("-h",), ("list", "--lim", "3"),
            ("export", "--out", "out.csv"),
            ("export", "--out", "out.csv", "--from", "2024-01-01"),
            ("export", "--out", "out.csv", "--month", "2024-01", "--to", "2024-01-31"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn("[오류]", result.stderr)
                self.assertIn("[힌트]", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(list(self.work_dir.iterdir()), [])

    def test_interactive_add_retries_then_crud_and_empty_field_updates(self) -> None:
        result = self.run_cli("add", inputs=("bad-date", "2024-01-15", "expense", "unknown", "food", "0", "15000", "점심", "meal,lunch"))
        self.assertEqual(result.returncode, 0, result.stderr)
        identifier = re.search(r"id=([\w-]+)", result.stdout).group(1)
        self.assertIn("[오류]", result.stderr)
        listing = self.run_cli("list", "--limit", "1")
        self.assertIn(identifier, listing.stdout)
        self.assertIn("15,000", listing.stdout)
        self.assertEqual(self.run_cli("update", "--id", identifier, "--amount", "20000", "--memo", "", "--tags", "").returncode, 0)
        self.assertNotIn(identifier, self.run_cli("search", "--tag", "meal").stdout)
        self.assertEqual(self.run_cli("delete", "--id", identifier).returncode, 0)
        self.assertIn("데이터 없음", self.run_cli("list").stdout)
        self.assertEqual(self.run_cli("delete", "--id", identifier).returncode, 1)

    def test_category_budget_and_summary(self) -> None:
        self.assertEqual(self.run_cli("category", "add", inputs=("custom",)).returncode, 0)
        self.assertIn("custom", self.run_cli("category", "list").stdout)
        self.assertEqual(self.run_cli("category", "remove", inputs=("custom",)).returncode, 0)
        self.run_cli("add", inputs=("2024-01-15", "expense", "food", "15000", "점심", ""))
        self.assertEqual(self.run_cli("category", "remove", inputs=("food",)).returncode, 2)
        self.assertEqual(self.run_cli("budget", "set", "--month", "2024-01", "--amount", "10000").returncode, 0)
        self.assertIn("10,000", self.run_cli("budget", "show", "--month", "2024-01").stdout)
        summary = self.run_cli("summary", "--month", "2024-01", "--top", "1")
        self.assertEqual(summary.returncode, 0, summary.stderr)
        self.assertIn("150.0%", summary.stdout)
        self.assertIn("[경고]", summary.stdout)
        self.assertIn("데이터 없음", self.run_cli("summary", "--month", "2024-02").stdout)

    def test_cancel_missing_file_and_corrupt_storage_have_no_traceback(self) -> None:
        self.assertEqual(self.run_cli("add", inputs=("2024-01-01",)).returncode, 130)
        self.assertEqual((self.work_dir / "data/transactions.jsonl").read_text(encoding="utf-8"), "")
        self.assertNotEqual(self.run_cli("import", "--from", "missing.csv").returncode, 0)
        (self.work_dir / "data/transactions.jsonl").write_text("{broken\n", encoding="utf-8")
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 1)
        self.assertIn("transactions.jsonl:1:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_backup_and_recurring_cli(self) -> None:
        added = self.run_cli("recurring", "add", inputs=("31", "expense", "rent", "500", "월세", "monthly"))
        self.assertEqual(added.returncode, 0, added.stderr)
        identifier = re.search(r"rule_id=([\w-]+)", added.stdout).group(1)
        self.assertIn(identifier, self.run_cli("recurring", "list").stdout)
        self.assertIn("created=1", self.run_cli("recurring", "generate", "--month", "2024-02").stdout)
        self.assertIn("skipped=1", self.run_cli("recurring", "generate", "--month", "2024-02").stdout)
        backup = self.run_cli("backup")
        self.assertEqual(backup.returncode, 0, backup.stderr)
        with ZipFile(next((self.work_dir / "data/backups").glob("*.zip"))) as archive:
            self.assertIn("recurring.jsonl", archive.namelist())
        self.assertEqual(self.run_cli("recurring", "remove", "--id", identifier).returncode, 0)

    def test_subprocess_persistence_in_custom_directory(self) -> None:
        environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        prefix = [sys.executable, "-B", "-m", "budget_app", "--data-dir", str(self.work_dir / "custom")]
        added = subprocess.run([*prefix, "add"], input="2024-01-15\nexpense\nfood\n15000\n점심\nmeal\n", cwd=PROJECT_ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(added.returncode, 0, added.stderr)
        listed = subprocess.run([*prefix, "list"], cwd=PROJECT_ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("15,000", listed.stdout)

    def test_csv_cli_reports_partial_import_and_exports_filtered_records(self) -> None:
        source = self.work_dir / "incoming.csv"
        source.write_text("date,type,category,amount\n2024-01-15,expense,food,15000\n2024-01-16,expense,food,0\n", encoding="utf-8")
        imported = self.run_cli("import", "--from", "incoming.csv")
        self.assertEqual(imported.returncode, 1, imported.stderr)
        self.assertIn("imported=1, skipped=1", imported.stdout)
        self.assertIn("CSV 3행", imported.stderr)
        exported = self.run_cli("export", "--out", "out.csv", "--month", "2024-01")
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertIn("1 records", exported.stdout)
        with (self.work_dir / "out.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 1)
        self.assertEqual(self.run_cli("export", "--out", "period.csv", "--from", "2024-01-15", "--to", "2024-01-15").returncode, 0)
        original = (self.work_dir / "data/transactions.jsonl").read_bytes()
        protected = self.run_cli("export", "--out", "data/transactions.jsonl", "--month", "2024-01")
        self.assertEqual(protected.returncode, 2)
        self.assertEqual((self.work_dir / "data/transactions.jsonl").read_bytes(), original)

    def test_invalid_values_fail_before_any_storage_access(self) -> None:
        for arguments in (
            ("list", "--limit", "0"), ("list", "--limit", "-1"),
            ("list", "--limit", "1.5"), ("list", "--limit", "1_000"),
            ("summary", "--month", "2024-13"),
            ("summary", "--month", "2024-01", "--top", "0"),
            ("budget", "set", "--month", "2024-01", "--amount", "0"),
            ("budget", "set", "--month", "2024-01", "--amount", "1.5"),
            ("update", "--id", "example", "--date", "2023-02-29"),
            ("update", "--id", "example", "--type", "refund"),
            ("update", "--id", "example", "--amount", "-1"),
            ("update", "--id", "example", "--category", " "),
            ("delete", "--id", " "), ("search", "--tag", " "),
            ("search", "--from", "2024-02-01", "--to", "2024-01-31"),
            ("export", "--out", "out.csv", "--from", "2024-02-01", "--to", "2024-01-31"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("[오류]", result.stderr)
                self.assertIn("[힌트]", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("아직 구현되지", result.stderr)
                self.assertEqual(list(self.work_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
