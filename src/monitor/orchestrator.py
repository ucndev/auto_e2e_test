from typing import Dict, Any
from src.monitor.runners.cloud_runner import CloudRunner
from src.monitor.runners.service_runner import ServiceRunner
from src.monitor.runners.network_runner import NetworkRunner
from src.monitor.runners.code_runner import CodeRunner
from src.monitor.runners.business_runner import BusinessRunner


class MonitorOrchestrator:
    """全監視層を統合管理するオーケストレーター"""

    def __init__(self):
        self.runners = {
            "cloud": CloudRunner(),
            "service": ServiceRunner(),
            "network": NetworkRunner(),
            "code": CodeRunner(),
            "business": BusinessRunner(),
        }

    def run_all(self) -> Dict[str, Any]:
        """全層の監視を実行"""
        results = {}

        for layer_name, runner in self.runners.items():
            print(f"\n[{layer_name.upper()}] 監視開始...")
            result = runner.run()
            results[layer_name] = result
            print(
                f"[{layer_name.upper()}] 成功: {result['success']}, 失敗: {result['failure']}"
            )

        return results

    def run_layer(self, layer_name: str) -> Dict[str, Any]:
        """特定層の監視を実行"""
        if layer_name not in self.runners:
            raise ValueError(f"Unknown layer: {layer_name}")

        runner = self.runners[layer_name]
        return runner.run()


if __name__ == "__main__":
    orchestrator = MonitorOrchestrator()
    all_results = orchestrator.run_all()

    print("\n" + "=" * 50)
    print("監視結果サマリー")
    print("=" * 50)

    for layer, result in all_results.items():
        print(
            f"{layer:12s} | 成功: {result['success']:3d} | 失敗: {result['failure']:3d}"
        )

        if result["failures"]:
            print(f"  失敗詳細:")
            for failure in result["failures"]:
                print(f"    - {failure['target']}: {failure['error']}")
