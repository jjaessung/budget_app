"""JSONL 저장소. 생성자는 경로만 보관하며 initialize가 초기 파일을 준비한다."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing
from dataclasses import asdict, replace
from pathlib import Path

from budget_app.errors import NotFoundError, ValidationError
from budget_app.models import RecurringRule, Transaction
from budget_app.storage import corrupt, read_jsonl, write_jsonl
from budget_app.validators import normalize_category, positive_integer, validate_month


DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")


class JsonlStore:
    def __init__(self, data_dir: Path, filename: str) -> None:
        self.data_dir: Path = Path(data_dir)
        self.path: Path = self.data_dir / filename

    def initialize(self) -> None:
        if not self.path.exists():
            write_jsonl(self.path, ())


class TransactionRepository(JsonlStore):
    """거래는 (날짜, ID) 내림차순으로 유지한다. 거래 전체를 수집하지 않는다."""

    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir, "transactions.jsonl")

    def iter_all(self) -> Iterator[Transaction]:
        previous: tuple[str, str] | None = None
        with closing(read_jsonl(self.path)) as records:
            for number, row in records:
                try:
                    if "tags" in row and not isinstance(row["tags"], list):
                        raise ValueError("저장된 tags는 문자열 목록이어야 합니다.")
                    transaction = Transaction(**row)
                    key = (transaction.date, transaction.id)
                    if previous is not None and key > previous:
                        raise ValueError("거래가 날짜·ID 내림차순으로 정렬되어 있지 않습니다.")
                    previous = key
                except (TypeError, ValueError) as error:
                    raise corrupt(self.path, number, str(error)) from None
                yield transaction

    def find(self, transaction_id: str) -> Transaction | None:
        found = None
        with closing(self.iter_all()) as transactions:
            for transaction in transactions:
                if transaction.id == transaction_id:
                    if found is not None:
                        raise corrupt(self.path, 1, f"중복 ID: {transaction_id}")
                    found = transaction
        return found

    def insert(self, transaction: Transaction) -> None:
        self._rewrite(replace(transaction), None)

    def update(self, transaction: Transaction) -> None:
        self._rewrite(replace(transaction), transaction.id)

    def delete(self, transaction_id: str) -> None:
        self._rewrite(None, transaction_id)

    def _rewrite(self, new: Transaction | None, target_id: str | None) -> None:
        def records() -> Iterator[dict[str, object]]:
            found = False
            inserted = False
            with closing(self.iter_all()) as transactions:
                for current in transactions:
                    if current.id == target_id:
                        if found:
                            raise corrupt(self.path, 1, f"중복 ID: {target_id}")
                        found = True
                        continue
                    if new is not None:
                        if current.id == new.id:
                            raise ValidationError("거래 ID가 중복됩니다.", "새 ID를 생성한 후 다시 저장하세요.")
                        if not inserted and (new.date, new.id) > (current.date, current.id):
                            yield asdict(new)
                            inserted = True
                    yield asdict(current)
            if target_id is not None and not found:
                raise NotFoundError(f"없는 거래 ID입니다: {target_id}", "list 또는 search로 거래 ID를 확인하세요.")
            if new is not None and not inserted:
                yield asdict(new)

        write_jsonl(self.path, records())


class CategoryStore(JsonlStore):
    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir, "categories.jsonl")

    def initialize(self) -> None:
        super().initialize()
        if not self.all():
            self.save(list(DEFAULT_CATEGORIES))

    def all(self) -> list[str]:
        names: list[str] = []
        with closing(read_jsonl(self.path)) as records:
            for number, row in records:
                try:
                    if set(row) != {"name"}:
                        raise ValueError("카테고리 필드는 name 하나여야 합니다.")
                    name = normalize_category(row["name"])
                    if name in names:
                        raise ValueError(f"중복 카테고리: {name}")
                    names.append(name)
                except (TypeError, ValueError) as error:
                    raise corrupt(self.path, number, str(error)) from None
        return names

    def save(self, names: list[str]) -> None:
        normalized = [normalize_category(name) for name in names]
        if len(set(normalized)) != len(normalized):
            raise ValidationError("카테고리 이름이 중복됩니다.", "각 이름을 한 번만 등록하세요.")
        write_jsonl(self.path, ({"name": name} for name in normalized))


class BudgetStore(JsonlStore):
    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir, "budgets.jsonl")

    def all(self) -> dict[str, int]:
        budgets: dict[str, int] = {}
        with closing(read_jsonl(self.path)) as records:
            for number, row in records:
                try:
                    if set(row) != {"month", "amount"} or type(row["amount"]) is not int:
                        raise ValueError("예산은 month와 정수 amount를 포함해야 합니다.")
                    month = validate_month(row["month"])
                    amount = positive_integer(row["amount"], "예산")
                    if month in budgets:
                        raise ValueError(f"중복 예산 월: {month}")
                    budgets[month] = amount
                except (TypeError, ValueError) as error:
                    raise corrupt(self.path, number, str(error)) from None
        return budgets

    def get(self, month: str) -> int | None:
        return self.all().get(validate_month(month))

    def set(self, month: str, amount: int) -> None:
        month = validate_month(month)
        amount = positive_integer(amount, "예산")
        budgets = self.all()
        budgets[month] = amount
        write_jsonl(self.path, ({"month": key, "amount": value} for key, value in sorted(budgets.items())))


class RecurringStore(JsonlStore):
    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir, "recurring.jsonl")

    def all(self) -> list[RecurringRule]:
        rules: list[RecurringRule] = []
        ids: set[str] = set()
        with closing(read_jsonl(self.path)) as records:
            for number, row in records:
                try:
                    if "tags" in row and not isinstance(row["tags"], list):
                        raise ValueError("반복 규칙의 tags는 문자열 목록이어야 합니다.")
                    rule = RecurringRule(**row)
                    if rule.id in ids:
                        raise ValueError(f"중복 반복 규칙 ID: {rule.id}")
                    ids.add(rule.id)
                    rules.append(rule)
                except (TypeError, ValueError) as error:
                    raise corrupt(self.path, number, str(error)) from None
        return rules

    def save(self, rules: list[RecurringRule]) -> None:
        write_jsonl(self.path, (asdict(rule) for rule in rules))
