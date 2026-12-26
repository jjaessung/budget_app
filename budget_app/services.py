"""거래·카테고리·예산·반복 규칙의 업무 로직. 콘솔 입출력은 하지 않는다."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import closing
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from budget_app.errors import NotFoundError, StorageError, ValidationError
from budget_app.models import RecurringRule, SearchCriteria, Transaction
from budget_app.repositories import BudgetStore, CategoryStore, RecurringStore, TransactionRepository
from budget_app.storage import atomic_path
from budget_app.validators import (
    positive_integer, required_text, validate_category, validate_month, validate_new_category,
)


@dataclass
class MonthlySummary:
    month: str
    income: int = 0
    expense: int = 0
    count: int = 0
    by_category: dict[str, int] = field(default_factory=dict)
    budget: int | None = None

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def usage(self) -> Decimal | None:
        if self.budget is None:
            return None
        return Decimal(self.expense) * 100 / Decimal(self.budget)


class BudgetService:
    def __init__(self, repository: TransactionRepository) -> None:
        self.repository: TransactionRepository = repository
        self.categories = CategoryStore(repository.data_dir)
        self.budgets = BudgetStore(repository.data_dir)
        self.recurring = RecurringStore(repository.data_dir)

    @property
    def storage_paths(self) -> tuple[Path, ...]:
        return tuple(store.path for store in (self.repository, self.categories, self.budgets, self.recurring))

    def initialize(self) -> None:
        for store in (self.repository, self.categories, self.budgets, self.recurring):
            store.initialize()

    def add(self, values: Mapping[str, object]) -> Transaction:
        transaction = Transaction.from_input(values, self.categories.all())
        while self.repository.find(transaction.id) is not None:
            transaction.id = str(uuid4())
        self.repository.insert(transaction)
        return transaction

    def update(self, transaction_id: str, changes: Mapping[str, object]) -> Transaction:
        if not changes:
            raise ValidationError("수정할 필드가 없습니다.", "--date, --amount, --memo 등 변경할 옵션을 지정하세요.")
        if not set(changes) <= {"date", "type", "category", "amount", "memo", "tags"}:
            raise ValidationError("허용되지 않은 수정 필드입니다.", "update --help에서 변경 가능한 필드를 확인하세요.")
        original = self.repository.find(required_text(transaction_id, "ID"))
        if original is None:
            raise NotFoundError(f"없는 거래 ID입니다: {transaction_id}", "list 또는 search로 거래 ID를 확인하세요.")
        values = {**asdict(original), **changes}
        updated = Transaction.from_input(values, self.categories.all())
        updated.id = original.id
        self.repository.update(updated)
        return updated

    def delete(self, transaction_id: str) -> None:
        self.repository.delete(required_text(transaction_id, "ID"))

    def transactions(self, criteria: SearchCriteria | None = None, limit: int | None = None) -> Iterator[Transaction]:
        if limit is not None:
            limit = positive_integer(limit, "조회 개수")
        criteria = criteria or SearchCriteria()
        categories = self.categories.all()
        if criteria.category is not None:
            validate_category(criteria.category, categories)
        count = 0
        with closing(self.repository.iter_all()) as transactions:
            for transaction in transactions:
                if transaction.category not in categories:
                    raise StorageError(f"거래 {transaction.id}의 카테고리가 등록되어 있지 않습니다.", "categories.jsonl과 거래의 category를 확인하세요.")
                if criteria.matches(transaction):
                    yield transaction
                    count += 1
                    if limit is not None and count >= limit:
                        return

    def add_category(self, name: str) -> str:
        categories = self.categories.all()
        name = validate_new_category(name, categories)
        self.categories.save([*categories, name])
        return name

    def remove_category(self, name: str) -> None:
        categories = self.categories.all()
        name = validate_category(name, categories)
        with closing(self.repository.iter_all()) as transactions:
            if any(transaction.category == name for transaction in transactions):
                raise ValidationError("사용 중인 카테고리는 삭제할 수 없습니다.", "참조하는 거래를 수정·삭제한 뒤 다시 시도하세요.")
        if any(rule.category == name for rule in self.recurring.all()):
            raise ValidationError("반복 규칙에서 사용하는 카테고리입니다.", "recurring remove로 참조하는 규칙을 먼저 삭제하세요.")
        self.categories.save([category for category in categories if category != name])

    def summary(self, month: str) -> MonthlySummary:
        month = validate_month(month)
        summary = MonthlySummary(month, budget=self.budgets.get(month))
        with closing(self.transactions()) as transactions:
            for transaction in transactions:
                if transaction.date[:7] != month:
                    continue
                summary.count += 1
                if transaction.type == "income":
                    summary.income += transaction.amount
                else:
                    summary.expense += transaction.amount
                    summary.by_category[transaction.category] = summary.by_category.get(transaction.category, 0) + transaction.amount
        return summary

    def add_recurring(self, values: Mapping[str, object], day: int) -> RecurringRule:
        day = positive_integer(day, "반복 일자")
        transaction = Transaction.from_input({**values, "date": "2000-01-01"}, self.categories.all())
        rules = self.recurring.all()
        while any(rule.id == transaction.id for rule in rules):
            transaction.id = str(uuid4())
        fields = asdict(transaction)
        del fields["date"]
        rule = RecurringRule(day=day, **fields)
        self.recurring.save([*rules, rule])
        return rule

    def remove_recurring(self, rule_id: str) -> None:
        rule_id = required_text(rule_id, "규칙 ID")
        rules = self.recurring.all()
        if not any(rule.id == rule_id for rule in rules):
            raise NotFoundError(f"없는 반복 규칙 ID입니다: {rule_id}", "recurring list로 확인하세요.")
        self.recurring.save([rule for rule in rules if rule.id != rule_id])

    def generate_recurring(self, month: str) -> tuple[int, int]:
        month = validate_month(month)
        rules = self.recurring.all()
        categories = self.categories.all()
        # 전체 규칙의 참조를 먼저 확인해 잘못된 규칙 때문에 중간에 멈추지 않게 한다.
        for rule in rules:
            validate_category(rule.category, categories)
        created = skipped = 0
        for rule in rules:
            transaction = rule.for_month(month)
            if self.repository.find(transaction.id) is not None:
                skipped += 1
            else:
                self.repository.insert(transaction)
                created += 1
        return created, skipped

    def backup(self) -> Path:
        timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f%z")
        destination = self.repository.data_dir / "backups" / f"backup-{timestamp}-{uuid4().hex[:8]}.zip"
        with atomic_path(destination) as temporary:
            with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
                for path in self.storage_paths:
                    archive.write(path, arcname=path.name)
        return destination
