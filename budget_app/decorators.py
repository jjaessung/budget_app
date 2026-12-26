"""콘솔 경계의 공통 오류 처리. 사용자에게 스택트레이스를 노출하지 않는다."""

from collections.abc import Callable
from functools import wraps
import sys
from typing import ParamSpec

from budget_app.errors import ApplicationError, ValidationError


P = ParamSpec("P")


def handle_errors(function: Callable[P, int]) -> Callable[P, int]:
    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return function(*args, **kwargs)
        except ValidationError as error:
            message, hint, code = str(error), error.hint, 2
        except ApplicationError as error:
            message, hint, code = str(error), error.hint, 1
        except (EOFError, KeyboardInterrupt):
            message, hint, code = "입력이 취소되었습니다.", "완료되지 않은 입력은 저장하지 않았습니다. 명령을 다시 실행하세요.", 130
        except (OSError, UnicodeError) as error:
            message, hint, code = str(error), "파일 경로·접근 권한·남은 공간·UTF-8 인코딩을 확인하세요.", 1
        except Exception as error:
            message, hint, code = f"{type(error).__name__}: {error}", "입력과 저장 파일을 확인하고 문제가 반복되면 오류 내용을 전달하세요.", 1
        print(f"[오류] {message}", file=sys.stderr)
        print(f"[힌트] {hint}", file=sys.stderr)
        return code
    return wrapped
