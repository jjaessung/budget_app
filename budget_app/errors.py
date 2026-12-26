"""입력 경계에서 원인과 해결 힌트를 전달하는 예외."""


class ApplicationError(Exception):
    """사용자에게 원인과 해결 힌트를 전달하는 예상 가능한 오류."""

    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.hint: str = hint


class ValidationError(ApplicationError, ValueError):
    """입력 검증 오류."""


class StorageError(ApplicationError):
    """파일의 형식·정렬·참조가 올바르지 않은 경우."""


class NotFoundError(ApplicationError):
    """지정한 데이터가 없는 경우."""
