"""거래 생성 경계와 검색 조건의 실제 결과를 검증한다."""

from dataclasses import asdict, is_dataclass
import unittest
from uuid import UUID

from budget_app.csv_io import transaction_from_csv_row
from budget_app.errors import ValidationError
from budget_app.models import SearchCriteria, Transaction


class TransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.values = {"date": "2024-02-29", "type": "expense", "category": " food ", "amount": "15000"}

    def test_model_generates_id_and_independent_optional_defaults(self) -> None:
        first = Transaction.from_input(self.values, {"food"})
        second = Transaction.from_input(self.values, {"food"})
        self.assertTrue(is_dataclass(first))
        self.assertEqual(UUID(first.id).version, 4)
        self.assertNotEqual(first.id, second.id)
        self.assertEqual(first.amount, 15000)
        self.assertEqual(first.category, "food")
        self.assertEqual(first.memo, "")
        first.tags.append("meal")
        self.assertEqual(second.tags, [])

    def test_factory_rejects_invalid_required_fields(self) -> None:
        for field, value in (("date", "2023-02-29"), ("type", "refund"), ("amount", "0"), ("amount", "1.5"), ("category", "unknown"), ("memo", None), ("tags", [1])):
            with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                Transaction.from_input({**self.values, field: value}, {"food"})
        for missing in ("date", "type", "amount", "category"):
            values = dict(self.values)
            del values[missing]
            with self.subTest(missing=missing), self.assertRaises(ValidationError):
                Transaction.from_input(values, {"food"})

    def test_direct_model_rejects_invalid_structure(self) -> None:
        valid = dict(id="existing", type="expense", date="2024-01-01", amount=100, category="food")
        for field, value in (("id", ""), ("date", "2024-04-31"), ("amount", "100"), ("amount", True), ("amount", 0), ("type", "bad"), ("category", " ")):
            with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                Transaction(**{**valid, field: value})

    def test_csv_and_interactive_values_use_same_validation(self) -> None:
        interactive = Transaction.from_input({**self.values, "amount": 15000, "memo": " 점심, 커피 ", "tags": ["meal", " lunch "]}, {"food"})
        csv = transaction_from_csv_row({**self.values, "memo": " 점심, 커피 ", "tags": "meal, lunch"}, {"food"})
        left, right = asdict(interactive), asdict(csv)
        del left["id"], right["id"]
        self.assertEqual(left, right)
        for field, value in (("category", "unknown"), ("amount", "-1"), ("date", "2024-02-30"), ("type", "other")):
            for convert in (Transaction.from_input, transaction_from_csv_row):
                with self.subTest(field=field, convert=convert), self.assertRaises(ValidationError):
                    convert({**self.values, field: value}, {"food"})

    def test_csv_optional_columns_and_original_id_policy(self) -> None:
        transaction = transaction_from_csv_row({**self.values, "id": "old-id"}, {"food"})
        self.assertNotEqual(transaction.id, "old-id")
        self.assertEqual(transaction.tags, [])
        with self.assertRaises(ValidationError):
            transaction_from_csv_row({**self.values, "memo": None}, {"food"})


class SearchCriteriaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.transaction = Transaction("existing", "expense", "2024-02-29", 15000, "food", "점심 Lunch", ["meal", "lunch"])

    def test_date_boundaries_are_inclusive(self) -> None:
        self.assertTrue(SearchCriteria(date_from="2024-02-29", date_to="2024-02-29").matches(self.transaction))
        self.assertFalse(SearchCriteria(date_to="2024-02-28").matches(self.transaction))
        self.assertFalse(SearchCriteria(date_from="2024-03-01").matches(self.transaction))

    def test_memo_substring_and_whole_tag_match(self) -> None:
        self.assertTrue(SearchCriteria(q="점심", tag="meal").matches(self.transaction))
        self.assertFalse(SearchCriteria(tag="mea").matches(self.transaction))
        self.assertFalse(SearchCriteria(q="lunch").matches(self.transaction))

    def test_conditions_are_combined_with_and(self) -> None:
        self.assertTrue(SearchCriteria(category=" food ", type="expense", q="Lunch", tag=" lunch ").matches(self.transaction))
        self.assertFalse(SearchCriteria(category="food", type="income").matches(self.transaction))
        self.assertTrue(SearchCriteria().matches(self.transaction))

    def test_invalid_search_conditions_fail_before_matching(self) -> None:
        for values in ({"date_from": "2024-03-01", "date_to": "2024-02-29"}, {"date_from": "2023-02-29"}, {"category": " "}, {"type": "other"}, {"tag": " "}):
            with self.subTest(values=values), self.assertRaises(ValidationError):
                SearchCriteria(**values)
