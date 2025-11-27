import yaml
import subprocess
import os
from pathlib import Path
from typing import Dict, List, Any
from src.monitor.base_runner import BaseRunner


class BusinessRunner(BaseRunner):
    """Business層の監視ランナー（Playwright E2Eテスト実行）"""

    def __init__(self):
        super().__init__("business")
        self.config_path = "src/monitor/configs/business.yaml"

    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定からPlaywrightテストを読み込む"""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("targets", [])

    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """Playwrightテストを実行"""
        test_file = target["test_file"]

        Path("screenshots").mkdir(exist_ok=True)

        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = os.getcwd()

            result = subprocess.run(
                ["pytest", test_file, "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=target.get("timeout", 120),
                env=env,
            )

            if result.returncode == 0:
                return {
                    "target": test_file,
                    "status": "success",
                    "metadata": {
                        "stdout": result.stdout[:500],
                        "returncode": result.returncode,
                    },
                }
            else:
                return {
                    "target": test_file,
                    "status": "failure",
                    "error_message": f"E2E test failed with code {result.returncode}",
                    "metadata": {
                        "stdout": result.stdout[:500],
                        "stderr": result.stderr[:500],
                        "returncode": result.returncode,
                    },
                }

        except subprocess.TimeoutExpired:
            return {
                "target": test_file,
                "status": "failure",
                "error_message": "E2E test execution timeout",
            }
        except Exception as e:
            return {
                "target": test_file,
                "status": "failure",
                "error_message": str(e),
            }


if __name__ == "__main__":
    runner = BusinessRunner()
    result = runner.run()
    print(f"Business監視結果: {result}")
