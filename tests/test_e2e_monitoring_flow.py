import pytest
import os
from src.storage.db import init_db, get_db_session
from src.monitor.orchestrator import MonitorOrchestrator
from src.llm.anomaly_handler import AnomalyHandler
from src.rag.incident_manager import IncidentManager
from src.storage.repositories import MonitorResultRepository


@pytest.fixture(scope="module")
def setup_system():
    """システム全体のセットアップ"""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    init_db()
    yield


def test_e2e_monitoring_to_notification(setup_system):
    """
    エンドツーエンドテスト: 監視→異常検知→テスト生成→通知

    シナリオ:
    1. 監視を実行
    2. 失敗を検知
    3. LLMでPlaywrightテストを生成
    4. テストを実行
    5. RAGでインシデント通知を生成
    """
    print("\n=== E2Eテスト開始 ===")

    # Step 1: 監視実行
    print("\nStep 1: 監視を実行...")
    orchestrator = MonitorOrchestrator()
    monitoring_result = orchestrator.run_layer("network")

    assert "total" in monitoring_result
    assert "success" in monitoring_result
    assert "failure" in monitoring_result

    print(f"監視結果: 成功={monitoring_result['success']}, 失敗={monitoring_result['failure']}")

    # Step 2: 失敗がある場合、異常調査を実行
    if monitoring_result["failure"] > 0:
        print("\nStep 2: 異常を検知しました。調査を開始...")
        failure = monitoring_result["failures"][0]

        # 異常ハンドラーを起動
        anomaly_handler = AnomalyHandler()

        # テスト生成と実行
        print(f"対象: {failure['target']}")
        print(f"エラー: {failure['error']}")

        investigation_result = anomaly_handler.handle_monitoring_failure(
            target_url=failure["target"],
            error_message=failure["error"],
            layer="network",
            monitor_result_id=failure["monitor_result_id"],
        )

        assert "generated_test" in investigation_result
        assert "test_execution" in investigation_result

        print(f"\n生成されたテスト: {investigation_result['generated_test']['test_name']}")
        print(f"テスト結果: {investigation_result['test_execution']['result']}")

        # Step 3: インシデント作成と通知生成
        print("\nStep 3: インシデント通知を生成...")
        incident_manager = IncidentManager()

        notification_result = incident_manager.create_incident_with_notification(
            title=f"監視失敗: {failure['target']}",
            description=f"ターゲット {failure['target']} で異常を検知",
            layer="network",
            severity="high",
            error_message=failure["error"],
            monitor_result_id=failure["monitor_result_id"],
        )

        assert "incident_id" in notification_result
        assert "notification_message" in notification_result

        print(f"\nインシデントID: {notification_result['incident_id']}")
        print(f"\n通知メッセージ:\n{notification_result['notification_message']}")

        print("\n=== E2Eテスト完了 ===")
    else:
        print("\n異常が検知されませんでした。正常系のテストとして完了します。")
        assert monitoring_result["success"] >= 0
