"""전체 결과를 수집하지 않고 한 행씩 정렬 출력하는 콘솔 포맷터."""

import unicodedata

from budget_app.models import Transaction


def clean(text: str) -> str:
    return "".join(" " if unicodedata.category(char).startswith("C") else char for char in text)


def cell(text: str, width: int) -> str:
    text = clean(text)
    result = ""
    length = 0
    for char in text:
        size = 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        if length + size > width:
            break
        result += char
        length += size
    return result + " " * (width - length)


def transaction_header() -> str:
    return f"{'ID':36} | {'DATE':10} | {'TYPE':7} | {cell('CATEGORY', 16)} | {'AMOUNT':>14} | {cell('MEMO', 28)} | TAGS"


def transaction_row(transaction: Transaction) -> str:
    return (
        f"{transaction.id:36} | {transaction.date} | {transaction.type:7} | "
        f"{cell(transaction.category, 16)} | {transaction.amount:>14,} | "
        f"{cell(transaction.memo, 28)} | {clean(','.join(transaction.tags))}"
    )
