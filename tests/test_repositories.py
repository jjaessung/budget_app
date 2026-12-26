"""정렬 유지, 손상 탐지, 지연 읽기, 쓰기 실패 시 원본 보존을 검증한다."""

from dataclasses import asdict, replace
import json
from unittest.mock import patch

from helpers import WorkspaceTestCase
from budget_app.errors import NotFoundError, StorageError, ValidationError
from budget_app.models import Transaction
from budget_app.repositories import BudgetStore, CategoryStore, TransactionRepository
from budget_app.storage import write_jsonl
import os


class RepositoryTests(WorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.repository = TransactionRepository(self.work_dir / "data")
        self.repository.initialize()

    def transaction(self, identifier: str, date: str = "2024-01-01") -> Transaction:
        return Transaction(identifier, "expense", date, 100, "food")

    def test_insert_update_delete_persist_in_sorted_order(self) -> None:
        for identifier, date in (("a", "2024-01-01"), ("z", "2023-12-31"), ("c", "2024-01-01")):
            self.repository.insert(self.transaction(identifier, date))
        self.assertEqual([row.id for row in self.repository.iter_all()], ["c", "a", "z"])
        self.repository.update(replace(self.repository.find("z"), date="2024-02-01"))
        self.repository.update(replace(self.repository.find("c"), date="2023-01-01"))
        self.repository.delete("a")
        reopened = TransactionRepository(self.repository.data_dir)
        self.assertEqual([row.id for row in reopened.iter_all()], ["z", "c"])

    def test_missing_id_and_duplicate_leave_original_bytes_unchanged(self) -> None:
        self.repository.insert(self.transaction("a"))
        original = self.repository.path.read_bytes()
        for operation in (
            lambda: self.repository.insert(self.transaction("a")),
            lambda: self.repository.delete("missing"),
            lambda: self.repository.update(self.transaction("missing")),
        ):
            with self.subTest(operation=operation), self.assertRaises((ValidationError, NotFoundError)):
                operation()
            self.assertEqual(self.repository.path.read_bytes(), original)
            self.assertEqual(list(self.repository.data_dir.glob("*.tmp")), [])

    def test_replace_failure_preserves_original_and_removes_temporary_file(self) -> None:
        self.repository.insert(self.transaction("a"))
        original = self.repository.path.read_bytes()
        with patch("budget_app.storage.os.replace", side_effect=OSError("simulated disk failure")):
            with self.assertRaises(OSError):
                self.repository.delete("a")
        self.assertEqual(self.repository.path.read_bytes(), original)
        self.assertEqual(list(self.repository.data_dir.glob("*.tmp")), [])

    def test_transient_windows_lock_is_retried_before_atomic_replace(self) -> None:
        self.repository.insert(self.transaction("a"))
        original_replace = os.replace
        calls = 0
        def temporarily_locked(source, destination):
            nonlocal calls
            calls += 1
            if calls == 1:
                error = PermissionError("sharing violation")
                error.winerror = 32
                raise error
            original_replace(source, destination)
        with patch("budget_app.storage.os.replace", side_effect=temporarily_locked), patch("budget_app.storage.time.sleep"):
            self.repository.delete("a")
        self.assertEqual(calls, 2)
        self.assertEqual(list(self.repository.iter_all()), [])

    def test_write_failure_closes_reader_and_preserves_original(self) -> None:
        self.repository.insert(self.transaction("a"))
        original = self.repository.path.read_bytes()
        with patch("budget_app.storage.json.dumps", side_effect=OSError("write failure")):
            with self.assertRaises(OSError):
                self.repository.insert(self.transaction("b"))
        self.assertEqual(self.repository.path.read_bytes(), original)
        self.assertEqual(list(self.repository.data_dir.glob("*.tmp")), [])
        self.repository.insert(self.transaction("c"))

    def test_generator_reads_lazily_and_reports_corrupt_line(self) -> None:
        self.repository.path.write_text(json.dumps(asdict(self.transaction("a"))) + "\n{broken\n", encoding="utf-8")
        records = self.repository.iter_all()
        self.assertEqual(next(records).id, "a")
        with self.assertRaises(StorageError) as caught:
            next(records)
        self.assertIn("transactions.jsonl:2:", str(caught.exception))
        original = self.repository.path.read_bytes()
        with self.assertRaises(StorageError):
            self.repository.delete("a")
        self.assertEqual(self.repository.path.read_bytes(), original)

    def test_invalid_utf8_schema_and_unsorted_records_are_rejected(self) -> None:
        cases = (
            b"\xff\n", b"[]\n", b'{"id":"missing-fields"}\n',
            (json.dumps(asdict(self.transaction("a"))) + "\n" + json.dumps(asdict(self.transaction("b"))) + "\n").encode(),
        )
        for content in cases:
            with self.subTest(content=content):
                self.repository.path.write_bytes(content)
                with self.assertRaises(StorageError):
                    list(self.repository.iter_all())

    def test_many_rows_remain_streamed_and_ordered(self) -> None:
        write_jsonl(self.repository.path, (asdict(self.transaction(f"{number:06d}")) for number in range(1999, -1, -1)))
        iterator = self.repository.iter_all()
        self.assertIs(iter(iterator), iterator)
        self.assertEqual(next(iterator).id, "001999")
        iterator.close()
        self.repository.update(replace(self.repository.find("001000"), date="2024-02-01"))
        iterator = self.repository.iter_all()
        self.assertEqual(next(iterator).id, "001000")
        iterator.close()
        self.assertEqual(sum(1 for _ in self.repository.iter_all()), 2000)

    def test_categories_and_budgets_survive_reinitialization(self) -> None:
        categories = CategoryStore(self.repository.data_dir)
        categories.initialize()
        self.assertIn("food", categories.all())
        categories.save(["custom"])
        categories.initialize()
        self.assertEqual(categories.all(), ["custom"])
        budgets = BudgetStore(self.repository.data_dir)
        budgets.initialize()
        budgets.set("2024-01", 500)
        budgets.set("2024-01", 700)
        self.assertEqual(BudgetStore(self.repository.data_dir).get("2024-01"), 700)
        budgets.path.write_text('{"month":"2024-01","amount":0}\n', encoding="utf-8")
        with self.assertRaises(StorageError):
            budgets.get("2024-01")
