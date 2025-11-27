import yaml
import subprocess
import os
from typing import Dict, List, Any
from src.monitor.base_runner import BaseRunner


class CodeRunner(BaseRunner):
    """Code層の監視ランナー（pytestの実行）"""

    def __init__(self):
        super().__init__("code")
        self.config_path = "src/monitor/configs/code.yaml"

    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定から実行するテストパスを読み込む"""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("targets", [])

    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """pytestを実行してテスト結果を確認"""
        test_path = target["test_path"]

        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = os.getcwd()

            result = subprocess.run(
                ["pytest", test_path, "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=target.get("timeout", 60),
                env=env,
            )

            if result.returncode == 0:
                return {
                    "target": test_path,
                    "status": "success",
                    "metadata": {
                        "stdout": result.stdout[:500],
                        "returncode": result.returncode,
                    },
                }
            else:
                return {
                    "target": test_path,
                    "status": "failure",
                    "error_message": f"pytest failed with code {result.returncode}",
                    "metadata": {
                        "stdout": result.stdout[:500],
                        "stderr": result.stderr[:500],
                        "returncode": result.returncode,
                    },
                }

        except subprocess.TimeoutExpired:
            return {
                "target": test_path,
                "status": "failure",
                "error_message": "Test execution timeout",
            }
        except Exception as e:
            return {
                "target": test_path,
                "status": "failure",
                "error_message": str(e),
            }


if __name__ == "__main__":
    runner = CodeRunner()
    result = runner.run()
    print(f"Code監視結果: {result}")
