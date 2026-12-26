"""거래·카테고리·예산과 보너스 기능의 업무 규칙 검증."""

from zipfile import ZipFile
from unittest.mock import patch

from helpers import WorkspaceTestCase
from budget_app.errors import NotFoundError, ValidationError
from budget_app.models import SearchCriteria
from budget_app.repositories import TransactionRepository
from budget_app.services import BudgetService


class ServiceTests(WorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.service = BudgetService(TransactionRepository(self.work_dir / "data"))
        self.service.initialize()

    def add(self, **changes):
        values = dict(date="2024-01-15", type="expense", category="food", amount=100, memo="점심", tags="meal,lunch")
        return self.service.add({**values, **changes})

    def test_crud_validation_and_category_references(self) -> None:
        transaction = self.add()
        self.service.add_category(" custom ")
        with self.assertRaises(ValidationError):
            self.service.add_category("custom")
        with self.assertRaises(ValidationError):
            self.service.remove_category("food")
        updated = self.service.update(transaction.id, {"amount": "200", "memo": "", "tags": "", "category": "custom"})
        self.assertEqual((updated.amount, updated.memo, updated.tags), (200, "", []))
        self.service.remove_category("food")
        with self.assertRaises(ValidationError):
            self.service.update(transaction.id, {"category": "food"})
        self.assertEqual(self.service.repository.find(transaction.id).category, "custom")
        self.service.delete(transaction.id)
        self.assertEqual(list(self.service.transactions()), [])
        with self.assertRaises(NotFoundError):
            self.service.delete(transaction.id)

    def test_summary_totals_top_categories_and_budget_states(self) -> None:
        self.add(type="income", category="salary", amount=1000)
        self.add(amount=200)
        self.add(category="transport", amount=100)
        self.add(date="2024-02-01", amount=500)
        self.service.budgets.set("2024-01", 250)
        summary = self.service.summary("2024-01")
        self.assertEqual((summary.income, summary.expense, summary.balance, summary.count), (1000, 300, 700, 3))
        self.assertEqual(summary.by_category, {"food": 200, "transport": 100})
        self.assertEqual(summary.usage, 120)
        for budget, expected in ((300, 100), (600, 50)):
            self.service.budgets.set("2024-01", budget)
            self.assertEqual(self.service.summary("2024-01").usage, expected)
        self.service.budgets.set("2024-03", 100)
        empty = self.service.summary("2024-03")
        self.assertEqual((empty.count, empty.usage), (0, 0))
        self.assertIsNone(self.service.summary("2024-04").budget)

    def test_search_combines_filters_and_latest_order_and_limit(self) -> None:
        older = self.add(date="2024-01-01")
        latest = self.add(date="2024-01-31")
        self.add(type="income", category="salary", memo="급여", tags="salary")
        criteria = SearchCriteria(date_from="2024-01-01", date_to="2024-01-31", category="food", type="expense", q="점", tag="meal")
        self.assertEqual([row.id for row in self.service.transactions(criteria)], [latest.id, older.id])
        self.assertEqual(len(list(self.service.transactions(limit=1))), 1)
        self.assertEqual(list(self.service.transactions(SearchCriteria(tag="mea"))), [])

    def test_uuid_collision_is_regenerated_without_losing_existing_transaction(self) -> None:
        first = self.add()
        with patch("budget_app.models.uuid4", return_value=first.id), patch("budget_app.services.uuid4", return_value="new-unique-id"):
            second = self.add()
        self.assertEqual(second.id, "new-unique-id")
        self.assertEqual(sum(1 for _ in self.service.transactions()), 2)

    def test_recurring_clamps_month_end_and_does_not_duplicate_after_restart(self) -> None:
        rule = self.service.add_recurring(dict(type="expense", category="rent", amount="500", memo="월세", tags="monthly"), 31)
        self.assertEqual(self.service.generate_recurring("2024-02"), (1, 0))
        self.assertEqual(next(self.service.transactions()).date, "2024-02-29")
        reopened = BudgetService(TransactionRepository(self.service.repository.data_dir))
        reopened.initialize()
        self.assertEqual(reopened.generate_recurring("2024-02"), (0, 1))
        self.assertEqual(reopened.generate_recurring("2023-02"), (1, 0))
        self.assertIn("2023-02-28", [row.date for row in reopened.transactions()])
        with self.assertRaises(ValidationError):
            reopened.remove_category("rent")
        reopened.remove_recurring(rule.id)
        self.assertEqual(reopened.recurring.all(), [])
        self.assertEqual(sum(1 for _ in reopened.transactions()), 2)

    def test_backup_can_be_opened_as_an_independent_restored_store(self) -> None:
        transaction = self.add()
        self.service.budgets.set("2024-01", 500)
        archive_path = self.service.backup()
        self.assertNotEqual(archive_path, self.service.backup())
        restored = self.work_dir / "restored"
        with ZipFile(archive_path) as archive:
            self.assertEqual(set(archive.namelist()), {"transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl"})
            archive.extractall(restored)
        service = BudgetService(TransactionRepository(restored))
        service.initialize()
        self.assertEqual(service.repository.find(transaction.id).amount, 100)
        self.assertEqual(service.budgets.get("2024-01"), 500)
