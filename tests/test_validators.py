"""입력 오류와 날짜·금액 경계값을 검증한다."""

import unittest

from budget_app.errors import ValidationError
from budget_app.validators import (
    normalize_tags, positive_integer, validate_category, validate_date,
    validate_date_range, validate_month, validate_new_category,
    validate_transaction_type,
)


class ValidatorTests(unittest.TestCase):
    def test_date_format_and_calendar_rules(self) -> None:
        for value in ("2024-02-29", "2000-02-29", "0001-01-01", "9999-12-31"):
            with self.subTest(value=value):
                self.assertEqual(validate_date(value), value)
        for value in ("2023-02-29", "1900-02-29", "2024-04-31", "2024-13-01", "2024-01-00", "0000-01-01", "2024-1-01", "20240101", "2024-01-01T12:00:00", "２０２４-０１-０１", None):
            with self.subTest(value=value), self.assertRaises(ValidationError) as caught:
                validate_date(value)
            self.assertTrue(caught.exception.hint)

    def test_month_requires_exact_format_and_valid_year(self) -> None:
        self.assertEqual(validate_month(" 2024-02 "), "2024-02")
        for value in ("2024-00", "2024-13", "0000-01", "2024-2", "2024-02-01", "", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_month(value)

    def test_positive_integer_accepts_only_positive_whole_numbers(self) -> None:
        for value, expected in ((1, 1), ("15000", 15000), (" 0015 ", 15), (10**30, 10**30)):
            with self.subTest(value=value):
                self.assertEqual(positive_integer(value), expected)
        for value in (0, -1, True, False, 1.0, 1.5, "0", "-1", "1.5", "1e3", "1_000", "1,000", "+1", "", "１２", None, []):
            with self.subTest(value=str(value)[:30]), self.assertRaises(ValidationError):
                positive_integer(value)

    def test_type_validation(self) -> None:
        self.assertEqual(validate_transaction_type(" income "), "income")
        for value in ("Income", "refund", "", None, 1):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_transaction_type(value)

    def test_registered_and_new_categories(self) -> None:
        categories = {"food", "교통"}
        self.assertEqual(validate_category(" food ", categories), "food")
        self.assertEqual(validate_new_category(" rent ", categories), "rent")
        for value in ("unknown", "Food", "", "   ", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_category(value, categories)
        with self.assertRaises(ValidationError):
            validate_new_category(" food ", categories)

    def test_tags_trim_and_remove_empty_items(self) -> None:
        self.assertEqual(normalize_tags(" meal, , lunch,, "), ["meal", "lunch"])
        self.assertEqual(normalize_tags([" meal ", "", "점심"]), ["meal", "점심"])
        self.assertEqual(normalize_tags(""), [])
        for value in (None, 1, [1], ["a,b"]):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_tags(value)

    def test_ranges_allow_open_or_equal_boundaries(self) -> None:
        self.assertEqual(validate_date_range(), (None, None))
        self.assertEqual(validate_date_range("2024-01-01"), ("2024-01-01", None))
        self.assertEqual(validate_date_range(None, "2024-01-31"), (None, "2024-01-31"))
        self.assertEqual(validate_date_range("2024-01-01", "2024-01-01"), ("2024-01-01", "2024-01-01"))
        with self.assertRaises(ValidationError):
            validate_date_range("2024-02-01", "2024-01-31")
