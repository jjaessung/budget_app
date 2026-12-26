"""스트리밍 JSONL 읽기와 같은 디렉터리 안의 원자적 파일 교체."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
import json
import os
from pathlib import Path
import time
from typing import TextIO
from uuid import uuid4

from budget_app.errors import StorageError


def replace_file(temporary: Path, destination: Path) -> None:
    """Windows의 일시적 공유 잠금만 짧게 재시도하고 실제 권한 오류는 전파한다."""
    for attempt in range(8):
        try:
            os.replace(temporary, destination)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 7:
                raise
            time.sleep(0.05 * (attempt + 1))


@contextmanager
def atomic_path(path: Path) -> Iterator[Path]:
    """임시 파일을 완성한 후에만 교체한다. 예외 시 원본을 유지한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("xb"):
            pass
        yield temporary
        replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def atomic_text_writer(path: Path) -> Iterator[TextIO]:
    with atomic_path(path) as temporary:
        with temporary.open("w", encoding="utf-8", newline="") as output:
            yield output
            output.flush()
            os.fsync(output.fileno())


def write_jsonl(path: Path, records: Iterable[dict[str, object]]) -> None:
    iterator = iter(records)
    try:
        with atomic_text_writer(path) as output:
            for record in iterator:
                output.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
    finally:
        close = getattr(iterator, "close", None)
        if close is not None:
            close()


def read_jsonl(path: Path) -> Iterator[tuple[int, dict[str, object]]]:
    """바이트 줄별로 디코딩해 UTF-8 손상도 파일명·줄 번호와 함께 안내한다."""
    with path.open("rb") as source:
        for number, raw in enumerate(source, 1):
            try:
                text = raw.decode("utf-8")
                if not text.strip():
                    continue
                record = json.loads(text)
                if not isinstance(record, dict):
                    raise ValueError("각 줄은 JSON 객체여야 합니다.")
            except (UnicodeError, ValueError) as error:
                raise corrupt(path, number, str(error)) from None
            yield number, record


def corrupt(path: Path, number: int, reason: str) -> StorageError:
    return StorageError(
        f"저장 데이터 오류: {path}:{number}: {reason}",
        "해당 줄을 확인하거나 백업을 별도 폴더에 복원하세요. 원본을 임의로 덮어쓰지 마세요.",
    )
