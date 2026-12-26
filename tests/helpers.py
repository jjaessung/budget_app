"""실제 사용자 데이터와 분리된 작업 폴더를 생성하고 범위를 확인해 정리한다."""

from pathlib import Path
import shutil
import time
import unittest
from uuid import uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.work_dir = PROJECT_ROOT / f".test-{uuid4().hex}"
        self.work_dir.mkdir()
        self.addCleanup(self.cleanup_workspace)

    def cleanup_workspace(self) -> None:
        target = self.work_dir.resolve()
        if target.parent != PROJECT_ROOT.resolve() or not target.name.startswith(".test-"):
            raise ValueError("검증 폴더가 프로젝트 밖을 가리킵니다.")
        for attempt in range(30):
            try:
                if target.exists():
                    shutil.rmtree(target)
                return
            except PermissionError:
                if attempt == 29:
                    raise
                time.sleep(0.1)
