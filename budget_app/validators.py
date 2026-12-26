"""CLI·CSV·모델에서 재사용하는 검증 함수. 파일 I/O는 수행하지 않는다."""

from __future__ import annotations

from collections.abc import Collection
from datetime import date
import re
from typing import Literal

from budget_app.errors import ValidationError


TransactionType = Literal["income", "expense"]


def required_text(value: object, label: str) -> str:
    """필수 문자열의 앞뒤 공백을 제거한다. 다른 타입을 문자열로 바꾸지 않는다."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{label} 값이 비어 있거나 문자열이 아닙니다.", f"{label}에 비어 있지 않은 문자열을 입력하세요.")
    return value.strip()


def validate_date(value: object) -> str:
    text = required_text(value, "날짜")
    hint = "YYYY-MM-DD 형식의 실제 날짜를 입력하세요. 예: 2024-02-29"
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is None:
        raise ValidationError("날짜 형식이 올바르지 않습니다.", hint)
    try:
        date.fromisoformat(text)
    except ValueError:
        raise ValidationError("존재하지 않는 날짜입니다.", hint) from None
    return text


def validate_month(value: object) -> str:
    text = required_text(value, "월")
    hint = "YYYY-MM 형식의 실제 월을 입력하세요. 예: 2024-01"
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}", text) is None:
        raise ValidationError("월 형식이 올바르지 않습니다.", hint)
    try:
        date.fromisoformat(f"{text}-01")
    except ValueError:
        raise ValidationError("존재하지 않는 월입니다.", hint) from None
    return text


def positive_integer(value: object, label: str = "금액") -> int:
    """정수 또는 10진 숫자 문자열만 허용한다. bool·소수·지수 표기는 거부한다."""
    hint = f"{label}에 0보다 큰 정수를 입력하세요. 예: 15000"
    if type(value) is int:
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
        try:
            number = int(value.strip())
        except ValueError:
            raise ValidationError(f"{label}을 정수로 변환할 수 없습니다.", hint) from None
    else:
        raise ValidationError(f"{label}은 양수 정수여야 합니다.", hint)
    if number <= 0:
        raise ValidationError(f"{label}은 0보다 커야 합니다.", hint)
    return number


def validate_transaction_type(value: object) -> TransactionType:
    text = required_text(value, "타입")
    if text == "income":
        return "income"
    if text == "expense":
        return "expense"
    raise ValidationError("허용되지 않은 거래 타입입니다.", "income 또는 expense를 입력하세요.")


def normalize_category(value: object) -> str:
    return required_text(value, "카테고리")


def validate_category(value: object, registered_categories: Collection[str]) -> str:
    name = normalize_category(value)
    if name not in registered_categories:
        raise ValidationError(f"등록되지 않은 카테고리입니다: {name}", "category list로 확인하거나 category add로 먼저 등록하세요.")
    return name


def validate_new_category(value: object, registered_categories: Collection[str]) -> str:
    name = normalize_category(value)
    if name in registered_categories:
        raise ValidationError(f"이미 등록된 카테고리입니다: {name}", "다른 이름을 입력하거나 기존 카테고리를 사용하세요.")
    return name


def validate_memo(value: object) -> str:
    if not isinstance(value, str):
        raise ValidationError("메모는 문자열이어야 합니다.", "메모가 없으면 빈 문자열을 입력하거나 필드를 생략하세요.")
    return value


def normalize_tags(value: object) -> list[str]:
    """쉼표 구분 입력 또는 문자열 목록에서 공백과 빈 항목을 제거한다."""
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, list):
        items = value
    else:
        raise ValidationError("태그 형식이 올바르지 않습니다.", "쉼표 구분 문자열 또는 문자열 목록을 사용하세요. 예: meal, lunch")
    result: list[str] = []
    for item in items:
        if not isinstance(item, str):
            raise ValidationError("태그 항목은 문자열이어야 합니다.", "숫자나 null 대신 문자열 태그를 입력하세요.")
        if "," in item:
            raise ValidationError("개별 태그에 쉼표를 포함할 수 없습니다.", "쉼표는 태그 사이의 구분자로만 사용하세요.")
        if item.strip():
            result.append(item.strip())
    return result


def validate_date_range(date_from: object = None, date_to: object = None) -> tuple[str | None, str | None]:
    start = validate_date(date_from) if date_from is not None else None
    end = validate_date(date_to) if date_to is not None else None
    if start is not None and end is not None and start > end:
        raise ValidationError("시작일이 종료일보다 늦습니다.", "--from을 --to보다 이르거나 같은 날짜로 지정하세요.")
    return start, end
