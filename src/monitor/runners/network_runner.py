import yaml
import requests
from typing import Dict, List, Any
from src.monitor.base_runner import BaseRunner


class NetworkRunner(BaseRunner):
    """Network層の監視ランナー（HTTP/pingチェック）"""

    def __init__(self):
        super().__init__("network")
        self.config_path = "src/monitor/configs/network.yaml"

    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定から監視対象URLを読み込む"""
        with open(self.config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config.get("targets", [])

    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """HTTPリクエストで疎通確認"""
        url = target["url"]
        method = target.get("method", "GET")
        timeout = target.get("timeout", 10)
        expected_status = target.get("expected_status", 200)

        try:
            response = requests.request(method, url, timeout=timeout)

            if response.status_code == expected_status:
                return {
                    "target": url,
                    "status": "success",
                    "metadata": {
                        "status_code": response.status_code,
                        "method": method,
                    },
                }
            else:
                return {
                    "target": url,
                    "status": "failure",
                    "error_message": f"Expected status {expected_status}, got {response.status_code}",
                    "metadata": {
                        "status_code": response.status_code,
                        "method": method,
                    },
                }
        except requests.exceptions.Timeout:
            return {
                "target": url,
                "status": "failure",
                "error_message": f"Request timeout after {timeout}s",
                "metadata": {"method": method},
            }
        except requests.exceptions.RequestException as e:
            return {
                "target": url,
                "status": "failure",
                "error_message": str(e),
                "metadata": {"method": method},
            }


if __name__ == "__main__":
    runner = NetworkRunner()
    result = runner.run()
    print(f"Network監視結果: {result}")
