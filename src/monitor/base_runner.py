from abc import ABC, abstractmethod
from typing import Dict, List, Any
from src.storage.db import get_db_session
from src.storage.repositories import MonitorResultRepository
import time


class BaseRunner(ABC):
    """監視ランナーの基底クラス"""

    def __init__(self, layer_name: str):
        self.layer_name = layer_name

    @abstractmethod
    def load_config(self) -> List[Dict[str, Any]]:
        """YAML設定ファイルから監視対象を読み込む"""
        pass

    @abstractmethod
    def check_target(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """個別の監視対象をチェック"""
        pass

    def run(self) -> Dict[str, Any]:
        """監視を実行してデータベースに保存"""
        targets = self.load_config()
        results = {
            "layer": self.layer_name,
            "total": len(targets),
            "success": 0,
            "failure": 0,
            "failures": [],
        }

        for target in targets:
            start_time = time.time()
            check_result = self.check_target(target)
            response_time_ms = int((time.time() - start_time) * 1000)

            with get_db_session() as session:
                monitor_result = MonitorResultRepository.create(
                    session=session,
                    layer=self.layer_name,
                    target=check_result.get("target", "unknown"),
                    status=check_result["status"],
                    error_message=check_result.get("error_message"),
                    response_time_ms=response_time_ms,
                    metadata=check_result.get("metadata"),
                )

                if check_result["status"] == "success":
                    results["success"] += 1
                else:
                    results["failure"] += 1
                    results["failures"].append({
                        "target": check_result.get("target"),
                        "error": check_result.get("error_message"),
                        "monitor_result_id": monitor_result.id,
                    })

        return results
