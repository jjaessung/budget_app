"""공통 예외 처리와 메타데이터 보존·출력 정렬을 검증한다."""

from contextlib import redirect_stderr
from io import StringIO
import unittest

from budget_app.decorators import handle_errors
from budget_app.errors import ApplicationError, ValidationError
from budget_app.formatters import cell


class BoundaryTests(unittest.TestCase):
    def test_decorator_translates_errors_and_preserves_function_name(self) -> None:
        for error, expected in ((ValidationError("원인", "해결"), 2), (ApplicationError("원인", "해결"), 1), (OSError("denied"), 1), (EOFError(), 130), (KeyboardInterrupt(), 130), (RuntimeError("unexpected"), 1)):
            with self.subTest(error=type(error).__name__):
                @handle_errors
                def operation() -> int:
                    raise error
                output = StringIO()
                with redirect_stderr(output):
                    self.assertEqual(operation(), expected)
                self.assertEqual(operation.__name__, "operation")
                self.assertIn("[힌트]", output.getvalue())
                self.assertNotIn("Traceback", output.getvalue())

    def test_korean_column_width_and_control_character_handling(self) -> None:
        self.assertEqual(cell("식비", 6), "식비  ")
        self.assertEqual(cell("식비교통", 5), "식비 ")
        self.assertNotIn("\n", cell("a\nb", 5))
