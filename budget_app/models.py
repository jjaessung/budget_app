"""거래 모델과 검증된 검색 조건. 파일 접근이나 사용자 출력은 수행하지 않는다."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from calendar import monthrange
from uuid import NAMESPACE_URL, uuid4, uuid5

from budget_app.errors import ValidationError
from budget_app.validators import (
    TransactionType, normalize_category, normalize_tags, positive_integer,
    required_text, validate_category, validate_date, validate_date_range,
    validate_memo, validate_month, validate_transaction_type,
)


@dataclass
class Transaction:
    id: str
    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """モデル自体の形式を検証する。登録カテゴリ照合は from_input で行う。"""
        self.id = required_text(self.id, "ID")
        self.type = validate_transaction_type(self.type)
        self.date = validate_date(self.date)
        if type(self.amount) is not int:
            raise ValidationError("モデルの金額は整数である必要があります。", "入力文字列からの生成には Transaction.from_input を使用してください。")
        self.amount = positive_integer(self.amount)
        self.category = normalize_category(self.category)
        self.memo = validate_memo(self.memo)
        self.tags = normalize_tags(self.tags)

    @classmethod
    def from_input(
        cls,
        values: Mapping[str, object],
        registered_categories: Collection[str],
    ) -> Transaction:
        """対話型入力・CSV行に共通する生成口。未登録カテゴリを拒否し新IDを付ける。"""
        return cls(
            id=str(uuid4()),
            type=validate_transaction_type(values.get("type")),
            date=validate_date(values.get("date")),
            amount=positive_integer(values.get("amount")),
            category=validate_category(values.get("category"), registered_categories),
            memo=validate_memo(values.get("memo", "")),
            tags=normalize_tags(values.get("tags", "")),
        )


@dataclass
class SearchCriteria:
    """指定された条件をすべて満たすか判定する。日付境界は両端を含む。"""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: TransactionType | None = None
    q: str | None = None
    tag: str | None = None

    def __post_init__(self) -> None:
        self.date_from, self.date_to = validate_date_range(self.date_from, self.date_to)
        if self.category is not None:
            self.category = normalize_category(self.category)
        if self.type is not None:
            self.type = validate_transaction_type(self.type)
        if self.q is not None:
            self.q = validate_memo(self.q)
        if self.tag is not None:
            self.tag = required_text(self.tag, "検索タグ")

    def matches(self, transaction: Transaction) -> bool:
        """文字列は大文字小文字を区別し、メモは部分一致・タグは項目全体で照合する。"""
        return all((
            self.date_from is None or transaction.date >= self.date_from,
            self.date_to is None or transaction.date <= self.date_to,
            self.category is None or transaction.category == self.category,
            self.type is None or transaction.type == self.type,
            self.q is None or self.q in transaction.memo,
            self.tag is None or self.tag in transaction.tags,
        ))


@dataclass
class RecurringRule:
    """매월 일정 일자의 거래 규칙. 짧은 달에는 말일로 맞춘다."""

    id: str
    day: int
    type: TransactionType
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if type(self.day) is not int or not 1 <= self.day <= 31:
            raise ValidationError("반복 일자는 1~31의 정수여야 합니다.", "예: 매월 말일이면 31을 입력하세요.")
        transaction = Transaction(self.id, self.type, "2000-01-01", self.amount, self.category, self.memo, self.tags)
        self.id, self.type, self.category = transaction.id, transaction.type, transaction.category
        self.memo, self.tags = transaction.memo, transaction.tags

    def for_month(self, month: str) -> Transaction:
        month = validate_month(month)
        year, number = map(int, month.split("-"))
        day = min(self.day, monthrange(year, number)[1])
        identifier = str(uuid5(NAMESPACE_URL, f"budget-app:{self.id}:{month}"))
        return Transaction(identifier, self.type, f"{month}-{day:02d}", self.amount, self.category, self.memo, self.tags)
