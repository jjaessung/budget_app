"""CSV 왕복·부분 가져오기·헤더·인용·내보내기 실패를 검증한다."""

import csv
from dataclasses import asdict
from unittest.mock import patch

from helpers import WorkspaceTestCase
from budget_app.csv_io import export_csv, import_csv
from budget_app.errors import ApplicationError, ValidationError
from budget_app.models import SearchCriteria
from budget_app.repositories import TransactionRepository
from budget_app.services import BudgetService


class CsvTests(WorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.service = BudgetService(TransactionRepository(self.work_dir / "data"))
        self.service.initialize()

    def test_utf8_quoted_memo_multiline_tags_round_trip(self) -> None:
        original = self.service.add(dict(date="2024-01-15", type="expense", category="food", amount="15000", memo='점심, "커피"\n후식', tags="meal,lunch"))
        self.service.add(dict(date="2024-02-01", type="income", category="salary", amount=500))
        output = self.work_dir / "export.csv"
        self.assertEqual(export_csv(output, self.service, SearchCriteria(date_from="2024-01-01", date_to="2024-01-31")), 1)
        with output.open(encoding="utf-8", newline="") as stream:
            row = next(csv.DictReader(stream))
        self.assertEqual(row["tags"], "meal,lunch")
        restored = BudgetService(TransactionRepository(self.work_dir / "restored"))
        restored.initialize()
        errors = []
        result = import_csv(output, restored, lambda line, error: errors.append((line, error)))
        self.assertEqual((result.imported, result.skipped, errors), (1, 0, []))
        saved = next(restored.transactions())
        self.assertNotEqual(original.id, saved.id)
        expected, actual = asdict(original), asdict(saved)
        del expected["id"], actual["id"]
        self.assertEqual(expected, actual)

    def test_bad_rows_are_skipped_and_optional_headers_can_be_omitted(self) -> None:
        source = self.work_dir / "import.csv"
        source.write_text("\ufeffdate,type,category,amount\n2024-01-01,expense,food,100\n2024-02-30,expense,food,200\n2024-01-02,expense,unknown,200\n2024-01-03,expense,food,-1\n2024-01-04,expense,food,300\n2024-01-05,expense,food\n", encoding="utf-8")
        errors = []
        result = import_csv(source, self.service, lambda line, error: errors.append(line))
        self.assertEqual((result.imported, result.skipped), (2, 4))
        self.assertEqual(errors, [3, 4, 5, 7])
        self.assertEqual(sum(row.amount for row in self.service.transactions()), 400)

    def test_headers_reject_missing_or_duplicate_fields_before_any_transaction(self) -> None:
        source = self.work_dir / "bad.csv"
        for content in ("", "date,type,amount\n", "date,type,category,amount,amount\n"):
            with self.subTest(content=content):
                source.write_text(content, encoding="utf-8")
                with self.assertRaises(ValidationError):
                    import_csv(source, self.service, lambda *_: None)
                self.assertEqual(list(self.service.transactions()), [])

    def test_fatal_csv_syntax_reports_previously_imported_count(self) -> None:
        source = self.work_dir / "bad.csv"
        source.write_text('date,type,category,amount,memo\n2024-01-01,expense,food,100,valid\n2024-01-01,expense,food,100,"unterminated\n', encoding="utf-8")
        with self.assertRaises(ApplicationError) as caught:
            import_csv(source, self.service, lambda *_: None)
        self.assertIn("imported=1", str(caught.exception))
        self.assertEqual(sum(1 for _ in self.service.transactions()), 1)

    def test_export_protects_storage_and_keeps_old_file_when_replace_fails(self) -> None:
        with self.assertRaises(ValidationError):
            export_csv(self.service.repository.path, self.service, SearchCriteria())
        output = self.work_dir / "out.csv"
        output.write_text("old content", encoding="utf-8")
        with patch("budget_app.storage.os.replace", side_effect=OSError("failed")):
            with self.assertRaises(OSError):
                export_csv(output, self.service, SearchCriteria())
        self.assertEqual(output.read_text(encoding="utf-8"), "old content")
        self.assertEqual(list(self.work_dir.glob("*.tmp")), [])

    def test_empty_export_has_header_and_reimport_explicitly_duplicates_rows(self) -> None:
        output = self.work_dir / "empty.csv"
        self.assertEqual(export_csv(output, self.service, SearchCriteria()), 0)
        self.assertEqual(output.read_text(encoding="utf-8").strip(), "date,type,category,amount,memo,tags")
        self.service.add(dict(date="2024-01-01", type="expense", category="food", amount=10))
        export_csv(output, self.service, SearchCriteria())
        import_csv(output, self.service, lambda *_: None)
        self.assertEqual(sum(1 for _ in self.service.transactions()), 2)
