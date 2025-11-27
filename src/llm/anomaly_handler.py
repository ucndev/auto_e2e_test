from typing import Dict, Any
from src.llm.test_generator import PlaywrightTestGenerator
from src.llm.test_executor import PlaywrightTestExecutor


class AnomalyHandler:
    """異常検知時の自動調査フロー"""

    def __init__(self):
        self.test_generator = PlaywrightTestGenerator()
        self.test_executor = PlaywrightTestExecutor()

    def handle_monitoring_failure(
        self,
        target_url: str,
        error_message: str,
        layer: str,
        monitor_result_id: int,
    ) -> Dict[str, Any]:
        """
        監視失敗時の処理フロー

        1. LLMでPlaywrightテストを生成
        2. テストを実行
        3. 結果を返す

        Returns:
            Dict containing:
                - generated_test: Dict (test generation info)
                - test_execution: Dict (test execution info)
        """
        print(f"\n異常検知: {target_url}")
        print(f"エラー: {error_message}")
        print(f"調査用テストを生成します...")

        # Step 1: テスト生成
        generated_test = self.test_generator.generate_test(
            target_url=target_url,
            error_message=error_message,
            layer=layer,
            monitor_result_id=monitor_result_id,
        )

        # Step 2: テスト実行
        print(f"\n生成されたテストを実行します...")
        test_execution = self.test_executor.execute_test(
            test_file_path=generated_test["test_file_path"],
            monitor_result_id=monitor_result_id,
        )

        # 結果をまとめて返す
        return {
            "generated_test": generated_test,
            "test_execution": test_execution,
        }
