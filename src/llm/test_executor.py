import subprocess
import os
from pathlib import Path
from typing import Dict, Any, Optional
from src.storage.db import get_db_session
from src.storage.repositories import TestRunRepository


class PlaywrightTestExecutor:
    """生成されたPlaywrightテストの実行"""

    def __init__(self):
        self.screenshots_dir = Path("screenshots")
        self.screenshots_dir.mkdir(exist_ok=True)

    def execute_test(
        self,
        test_file_path: str,
        monitor_result_id: Optional[int] = None,
        timeout: int = 120,
    ) -> Dict[str, Any]:
        """
        Playwrightテストを実行して結果を保存

        Returns:
            Dict containing:
                - result: str ("pass" or "fail")
                - log: str
                - error_message: Optional[str]
                - execution_time_ms: int
                - test_run_id: int
        """
        import time

        test_name = Path(test_file_path).stem

        print(f"テストを実行中: {test_name}")
        start_time = time.time()

        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = os.getcwd()

            result = subprocess.run(
                ["pytest", test_file_path, "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )

            execution_time_ms = int((time.time() - start_time) * 1000)

            # 結果判定
            if result.returncode == 0:
                test_result = "pass"
                error_message = None
            else:
                test_result = "fail"
                error_message = f"Test failed with return code {result.returncode}"

            # スクリーンショットパスの検索
            screenshot_path = self._find_screenshot(test_name)

            # データベースに保存
            with get_db_session() as session:
                test_run = TestRunRepository.create(
                    session=session,
                    test_name=test_name,
                    test_type="playwright",
                    result=test_result,
                    log=result.stdout,
                    error_message=error_message if test_result == "fail" else None,
                    screenshot_path=screenshot_path,
                    execution_time_ms=execution_time_ms,
                    monitor_result_id=monitor_result_id,
                )

                print(f"テスト実行完了: {test_result} ({execution_time_ms}ms)")

                return {
                    "result": test_result,
                    "log": result.stdout,
                    "error_message": error_message,
                    "execution_time_ms": execution_time_ms,
                    "test_run_id": test_run.id,
                    "screenshot_path": screenshot_path,
                }

        except subprocess.TimeoutExpired:
            execution_time_ms = int((time.time() - start_time) * 1000)

            with get_db_session() as session:
                test_run = TestRunRepository.create(
                    session=session,
                    test_name=test_name,
                    test_type="playwright",
                    result="fail",
                    error_message=f"Test execution timeout after {timeout}s",
                    execution_time_ms=execution_time_ms,
                    monitor_result_id=monitor_result_id,
                )

                return {
                    "result": "fail",
                    "log": "",
                    "error_message": f"Test execution timeout after {timeout}s",
                    "execution_time_ms": execution_time_ms,
                    "test_run_id": test_run.id,
                }

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)

            with get_db_session() as session:
                test_run = TestRunRepository.create(
                    session=session,
                    test_name=test_name,
                    test_type="playwright",
                    result="fail",
                    error_message=str(e),
                    execution_time_ms=execution_time_ms,
                    monitor_result_id=monitor_result_id,
                )

                return {
                    "result": "fail",
                    "log": "",
                    "error_message": str(e),
                    "execution_time_ms": execution_time_ms,
                    "test_run_id": test_run.id,
                }

    def _find_screenshot(self, test_name: str) -> Optional[str]:
        """テストに関連するスクリーンショットを検索"""
        screenshots = list(self.screenshots_dir.glob(f"*{test_name}*.png"))
        if screenshots:
            # 最新のスクリーンショットを返す
            latest = max(screenshots, key=lambda p: p.stat().st_mtime)
            return str(latest)
        return None
