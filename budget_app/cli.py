"""명령 인자 해석과 사용자 입출력. 저장소 생성은 도움말 처리 후 수행한다."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import asdict

from budget_app.csv_io import export_csv, import_csv
from budget_app.decorators import handle_errors
from budget_app.errors import ValidationError
from budget_app.formatters import clean, transaction_header, transaction_row
from budget_app.models import SearchCriteria
from budget_app.repositories import TransactionRepository
from budget_app.services import BudgetService
from budget_app.validators import (
    normalize_category, normalize_tags, positive_integer, required_text,
    validate_date, validate_date_range, validate_memo, validate_month,
    validate_category, validate_new_category, validate_transaction_type,
)


class BudgetArgumentParser(argparse.ArgumentParser):
    """긴 옵션만 허용하고 인자 오류에 해결 힌트를 덧붙인다."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        kwargs["allow_abbrev"] = False
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self.add_argument("--help", action="help", help="사용 방법을 출력하고 종료")

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(
            2,
            f"[오류] {message}\n"
            f"[힌트] {self.prog} --help 명령으로 사용 방법을 확인하세요.\n",
        )


def build_parser() -> argparse.ArgumentParser:
    """전체 명령과 옵션을 등록한다. 파일을 읽거나 생성하지 않는다."""
    parser = BudgetArgumentParser(
        prog="python -m budget_app",
        description="JSONL 파일 기반 가계부: 거래·예산·카테고리 관리와 CSV 교환",
        epilog="전역 옵션 --data-dir는 명령 앞에 지정하세요.",
    )
    parser.add_argument(
        "--data-dir", type=Path, default=Path("./data"), metavar="PATH",
        help="저장 폴더 (기본: ./data, 현재 작업 폴더 기준)",
    )
    commands = parser.add_subparsers(dest="command", required=True, title="명령")

    commands.add_parser("add", help="거래 추가", description="날짜·타입·카테고리·금액·메모·태그를 대화형으로 입력합니다.")

    listing = commands.add_parser("list", help="최신순 거래 목록", description="거래 날짜 내림차순으로 목록을 조회합니다.")
    listing.add_argument("--limit", default=20, metavar="N", help="최대 출력 건수 (양수 정수, 기본: 20)")

    search = commands.add_parser("search", help="조건별 거래 검색", description="지정한 모든 조건을 만족하는 거래를 최신순으로 조회합니다.")
    search.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD", help="시작일 (포함)")
    search.add_argument("--to", dest="date_to", metavar="YYYY-MM-DD", help="종료일 (포함)")
    search.add_argument("--category", help="카테고리")
    search.add_argument("--type", metavar="{income,expense}", help="거래 타입")
    search.add_argument("--q", help="메모에 포함된 키워드")
    search.add_argument("--tag", help="일치하는 태그")

    summary = commands.add_parser("summary", help="월별 요약", description="총수입·총지출·잔액·카테고리 TOP N과 예산 사용률을 조회합니다.")
    summary.add_argument("--month", required=True, metavar="YYYY-MM", help="조회 월")
    summary.add_argument("--top", default=5, metavar="N", help="지출 상위 카테고리 수 (양수 정수, 기본: 5)")

    budget = commands.add_parser("budget", help="월 예산 설정·조회", description="월 예산을 설정하거나 조회합니다.")
    budget_commands = budget.add_subparsers(dest="budget_command", required=True, title="예산 명령")
    budget_set = budget_commands.add_parser("set", help="예산 저장·갱신", description="지정 월의 예산을 저장하거나 갱신합니다.")
    budget_set.add_argument("--month", required=True, metavar="YYYY-MM", help="설정 월")
    budget_set.add_argument("--amount", required=True, metavar="AMOUNT", help="예산 (양수 정수)")
    budget_show = budget_commands.add_parser("show", help="예산 조회", description="지정 월의 예산을 조회합니다.")
    budget_show.add_argument("--month", required=True, metavar="YYYY-MM", help="조회 월")

    category = commands.add_parser("category", help="카테고리 관리", description="카테고리를 등록·조회·삭제합니다.")
    category_commands = category.add_subparsers(dest="category_command", required=True, title="카테고리 명령")
    category_commands.add_parser("add", help="카테고리 등록", description="등록할 카테고리 이름을 대화형으로 입력합니다.")
    category_commands.add_parser("list", help="카테고리 목록", description="등록된 카테고리를 조회합니다.")
    category_commands.add_parser("remove", help="카테고리 삭제", description="삭제할 이름을 대화형으로 입력합니다. 사용 중인 카테고리는 삭제할 수 없습니다.")

    update = commands.add_parser("update", help="ID로 거래 수정", description="옵션으로 지정한 필드만 변경합니다.")
    update.add_argument("--id", required=True, help="수정할 거래 ID")
    update.add_argument("--date", metavar="YYYY-MM-DD", help="변경할 거래 날짜")
    update.add_argument("--type", metavar="{income,expense}", help="변경할 거래 타입")
    update.add_argument("--category", help="변경할 카테고리")
    update.add_argument("--amount", metavar="AMOUNT", help="변경할 금액 (양수 정수)")
    update.add_argument("--memo", help="변경할 메모")
    update.add_argument("--tags", help="변경할 태그 (쉼표 구분)")

    delete = commands.add_parser("delete", help="ID로 거래 삭제", description="지정한 ID의 거래를 삭제합니다.")
    delete.add_argument("--id", required=True, help="삭제할 거래 ID")

    importing = commands.add_parser("import", help="CSV 가져오기", description="UTF-8 CSV에서 거래를 가져옵니다.")
    importing.add_argument("--from", dest="source", type=Path, required=True, metavar="CSV", help="가져올 CSV 경로")

    exporting = commands.add_parser("export", help="CSV 내보내기", description="월 또는 시작일·종료일로 거래를 선택해 UTF-8 CSV로 내보냅니다.")
    exporting.add_argument("--out", type=Path, required=True, metavar="CSV", help="내보낼 CSV 경로")
    period = exporting.add_mutually_exclusive_group(required=True)
    period.add_argument("--month", metavar="YYYY-MM", help="내보낼 월 (기간 방식과 혼용 불가)")
    period.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD", help="시작일 (--to와 함께 사용)")
    exporting.add_argument("--to", dest="date_to", metavar="YYYY-MM-DD", help="종료일 (--from과 함께 사용)")

    commands.add_parser("backup", help="저장 파일 ZIP 백업", description="data-dir/backups 안에 타임스탬프를 포함한 ZIP 백업을 만듭니다.")
    recurring = commands.add_parser("recurring", help="매월 반복 내역 관리", description="규칙의 추가·조회·삭제와 지정 월의 거래 생성을 수행합니다.")
    rules = recurring.add_subparsers(dest="recurring_command", required=True, title="반복 내역 명령")
    rules.add_parser("add", help="규칙 대화형 등록", description="매월 일자(1~31)·타입·카테고리·금액·메모·태그를 입력합니다.")
    rules.add_parser("list", help="규칙 조회", description="등록된 반복 규칙을 조회합니다.")
    remove_rule = rules.add_parser("remove", help="규칙 삭제", description="규칙을 삭제합니다. 이미 생성된 거래는 유지합니다.")
    remove_rule.add_argument("--id", required=True, help="반복 규칙 ID")
    generate = rules.add_parser("generate", help="지정 월 거래 생성", description="같은 규칙·월의 거래는 중복 생성하지 않습니다. 짧은 달에는 말일을 사용합니다.")
    generate.add_argument("--month", required=True, metavar="YYYY-MM", help="거래를 생성할 월")

    return parser


def validate_arguments(args: argparse.Namespace) -> None:
    """옵션도 CSV·모델과 같은 검증 규칙으로 정규화한다. 저장소 조회는 하지 않는다."""
    rules: tuple[tuple[str, Callable[[object], object]], ...] = (
        ("date", validate_date), ("month", validate_month),
        ("type", validate_transaction_type), ("category", normalize_category),
        ("amount", positive_integer),
        ("limit", lambda value: positive_integer(value, "--limit")),
        ("top", lambda value: positive_integer(value, "--top")),
        ("memo", validate_memo), ("tags", normalize_tags),
        ("id", lambda value: required_text(value, "ID")),
    )
    for name, validate in rules:
        value = getattr(args, name, None)
        if value is not None:
            setattr(args, name, validate(value))
    if args.command in ("search", "export"):
        args.date_from, args.date_to = validate_date_range(args.date_from, args.date_to)
    if args.command == "search":
        args.criteria = SearchCriteria(
            date_from=args.date_from, date_to=args.date_to,
            category=args.category, type=args.type, q=args.q, tag=args.tag,
        )
    if args.command == "update" and not any(
        getattr(args, name) is not None for name in ("date", "type", "category", "amount", "memo", "tags")
    ):
        raise ValidationError("수정할 필드가 없습니다.", "update --id ID --amount 15000처럼 변경할 필드를 지정하세요.")


def prompt(label: str, validate: Callable[[object], object]) -> object:
    """한 필드의 검증 실패만 재입력한다. EOF·취소는 바깥 경계에 전달한다."""
    while True:
        value = input(label)
        try:
            return validate(value)
        except ValidationError as error:
            print(f"[오류] {error}", file=sys.stderr)
            print(f"[힌트] {error.hint}", file=sys.stderr)


def prompt_values(service: BudgetService, include_date: bool = True) -> dict[str, object]:
    values: dict[str, object] = {}
    if include_date:
        values["date"] = prompt("날짜(YYYY-MM-DD): ", validate_date)
    values["type"] = prompt("타입(income/expense): ", validate_transaction_type)
    categories = service.categories.all()
    values["category"] = prompt("카테고리: ", lambda value: validate_category(value, categories))
    values["amount"] = prompt("금액(양수 정수): ", positive_integer)
    values["memo"] = input("메모(선택): ")
    values["tags"] = prompt("태그(쉼표 구분, 없으면 엔터): ", normalize_tags)
    return values


def print_transactions(service: BudgetService, criteria: SearchCriteria | None = None, limit: int | None = None) -> None:
    count = 0
    with closing(service.transactions(criteria, limit)) as transactions:
        for transaction in transactions:
            if count == 0:
                print(transaction_header())
            print(transaction_row(transaction))
            count += 1
    if count == 0:
        print("데이터 없음")


def run_command(args: argparse.Namespace, service: BudgetService) -> int:
    if args.command == "add":
        transaction = service.add(prompt_values(service))
        print(f"[저장 완료] id={transaction.id}")
    elif args.command == "list":
        print_transactions(service, limit=args.limit)
    elif args.command == "search":
        print_transactions(service, args.criteria)
    elif args.command == "update":
        changes = {
            name: getattr(args, name) for name in ("date", "type", "category", "amount", "memo", "tags")
            if getattr(args, name) is not None
        }
        transaction = service.update(args.id, changes)
        print(f"[수정 완료] id={transaction.id}")
    elif args.command == "delete":
        service.delete(args.id)
        print(f"[삭제 완료] id={args.id}")
    elif args.command == "category":
        if args.category_command == "list":
            for name in service.categories.all():
                print(f"- {clean(name)}")
        elif args.category_command == "add":
            name = prompt("카테고리명: ", lambda value: validate_new_category(value, service.categories.all()))
            print(f"[저장 완료] category={clean(service.add_category(name))}")
        else:
            name = prompt("삭제할 카테고리명: ", lambda value: validate_category(value, service.categories.all()))
            service.remove_category(name)
            print(f"[삭제 완료] category={clean(name)}")
    elif args.command == "budget":
        if args.budget_command == "set":
            service.budgets.set(args.month, args.amount)
            print(f"[저장 완료] {args.month} 예산 {args.amount:,}원")
        else:
            amount = service.budgets.get(args.month)
            print(f"{args.month} 예산: {amount:,}원" if amount is not None else f"{args.month} 예산 미설정")
    elif args.command == "summary":
        summary = service.summary(args.month)
        if summary.count == 0:
            print("데이터 없음")
        print(f"총 수입: {summary.income:,}원\n총 지출: {summary.expense:,}원\n잔액: {summary.balance:,}원")
        if summary.budget is not None:
            print(f"예산: {summary.budget:,}원 (사용률 {summary.usage:.1f}%)")
            if summary.expense > summary.budget:
                print("[경고] 예산을 초과했습니다.")
        else:
            print("예산 미설정")
        print(f"지출 TOP {args.top}")
        for index, (category, amount) in enumerate(sorted(summary.by_category.items(), key=lambda item: (-item[1], item[0]))[:args.top], 1):
            print(f"{index}) {clean(category)} {amount:,}원")
    elif args.command == "import":
        def report(number: int, error: ValidationError) -> None:
            print(f"[오류] CSV {number}행: {error}\n[힌트] {error.hint}", file=sys.stderr)
        result = import_csv(args.source, service, report)
        print(f"[완료] imported={result.imported}, skipped={result.skipped}")
        return 1 if result.skipped else 0
    elif args.command == "export":
        if args.month is not None:
            from calendar import monthrange
            year, month = map(int, args.month.split("-"))
            start, end = f"{args.month}-01", f"{args.month}-{monthrange(year, month)[1]:02d}"
        else:
            start, end = args.date_from, args.date_to
        count = export_csv(args.out, service, SearchCriteria(date_from=start, date_to=end))
        print(f"[완료] {args.out} ({count} records)")
    elif args.command == "backup":
        print(f"[백업 완료] {service.backup()}")
    elif args.command == "recurring":
        if args.recurring_command == "add":
            def day_value(value: object) -> int:
                day = positive_integer(value, "반복 일자")
                if day > 31:
                    raise ValidationError("반복 일자는 1~31이어야 합니다.", "짧은 달에는 말일로 맞춥니다.")
                return day
            day = prompt("매월 일자(1~31): ", day_value)
            rule = service.add_recurring(prompt_values(service, include_date=False), day)
            print(f"[저장 완료] rule_id={rule.id}")
        elif args.recurring_command == "list":
            rules = service.recurring.all()
            if not rules:
                print("데이터 없음")
            for rule in rules:
                print(f"{rule.id} | 매월 {rule.day}일 | {rule.type} | {clean(rule.category)} | {rule.amount:,}원 | {clean(rule.memo)}")
        elif args.recurring_command == "remove":
            service.remove_recurring(args.id)
            print(f"[삭제 완료] rule_id={args.id}")
        else:
            created, skipped = service.generate_recurring(args.month)
            print(f"[완료] created={created}, skipped={skipped}")
    return 0


@handle_errors
def main(argv: Sequence[str] | None = None) -> int:
    """도움말·옵션 검증 후에만 저장소를 초기화하고 명령을 실행한다."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "export":
        if args.month is not None and args.date_to is not None:
            parser.error("export의 --month와 --to는 함께 사용할 수 없습니다.")
        if args.date_from is not None and args.date_to is None:
            parser.error("export의 --from에는 --to가 필요합니다.")

    validate_arguments(args)
    service = BudgetService(TransactionRepository(args.data_dir))
    service.initialize()
    return run_command(args, service)
