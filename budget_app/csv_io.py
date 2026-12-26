"""UTF-8 CSV 교환. 가져오기는 유효 행을 순차 저장하고 내보내기는 원자적으로 교체한다."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from contextlib import closing
import csv
from dataclasses import asdict, dataclass
from pathlib import Path

from budget_app.errors import ApplicationError, ValidationError
from budget_app.models import Transaction
from budget_app.services import BudgetService
from budget_app.models import SearchCriteria
from budget_app.storage import atomic_text_writer


CSV_FIELDS = ("date", "type", "category", "amount", "memo", "tags")
REQUIRED_FIELDS = {"date", "type", "category", "amount"}


@dataclass
class ImportResult:
    imported: int = 0
    skipped: int = 0


def transaction_from_csv_row(
    row: Mapping[str, str | None], registered_categories: Collection[str],
) -> Transaction:
    """선택 열 생략을 허용하고 필수 값은 공통 검증한다. 원본 ID는 가져오지 않는다."""
    return Transaction.from_input(row, registered_categories)


def import_csv(
    source: Path, service: BudgetService,
    on_error: Callable[[int, ValidationError], None],
) -> ImportResult:
    result = ImportResult()
    try:
        with source.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            headers = reader.fieldnames
            if not headers or not REQUIRED_FIELDS <= set(headers) or len(set(headers)) != len(headers):
                raise ValidationError("CSV의 필수 헤더가 없거나 헤더가 중복됩니다.", "date,type,category,amount 헤더와 선택 열 memo,tags를 확인하세요.")
            for row in reader:
                try:
                    if None in row or any(value is None for value in row.values()):
                        raise ValidationError("CSV 행의 열 개수가 헤더와 다릅니다.", "쉼표가 포함된 값은 큰따옴표로 감싸고 열 개수를 맞추세요.")
                    # 같은 생성기를 거친 뒤 서비스가 현재 등록 카테고리와 ID를 확인한다.
                    transaction = transaction_from_csv_row(row, service.categories.all())
                    service.add(asdict(transaction))
                    result.imported += 1
                except ValidationError as error:
                    result.skipped += 1
                    on_error(reader.line_num, error)
    except (OSError, UnicodeError, csv.Error) as error:
        raise ApplicationError(
            f"CSV 가져오기 중단: imported={result.imported}, skipped={result.skipped}: {error}",
            "이미 처리된 유효 행은 유지됩니다. 파일 경로·인코딩·CSV 구문을 확인하세요.",
        ) from None
    except ValidationError:
        raise
    except ApplicationError as error:
        raise ApplicationError(
            f"CSV 가져오기 중단: imported={result.imported}, skipped={result.skipped}: {error}",
            error.hint,
        ) from None
    return result


def export_csv(destination: Path, service: BudgetService, criteria: SearchCriteria) -> int:
    for protected in service.storage_paths:
        if destination.resolve() == protected.resolve() or (destination.exists() and protected.exists() and destination.samefile(protected)):
            raise ValidationError("저장 파일에는 CSV를 내보낼 수 없습니다.", "JSONL 저장 파일과 다른 --out 경로를 지정하세요.")
    count = 0
    with atomic_text_writer(destination) as output:
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
        writer.writeheader()
        with closing(service.transactions(criteria)) as transactions:
            for transaction in transactions:
                row = asdict(transaction)
                del row["id"]
                row["tags"] = ",".join(transaction.tags)
                writer.writerow(row)
                count += 1
    return count
