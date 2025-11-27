import pytest
from src.ui.gradio_app import MonitoringUI
from src.storage.db import init_db


@pytest.fixture(scope="module")
def setup_ui():
    """UI用のデータベース初期化"""
    init_db()
    yield


def test_ui_instance_creation(setup_ui):
    """
    UIインスタンス作成テスト

    検証項目:
    - MonitoringUIインスタンスが正常に作成できる
    - 必要な属性が初期化されている
    """
    ui = MonitoringUI()

    assert ui is not None
    assert ui.orchestrator is not None
    assert ui.incident_manager is not None
    assert ui.anomaly_handler is not None

    print("\n✓ UIインスタンスが正常に作成されました")


def test_get_monitoring_status(setup_ui):
    """
    監視ステータス取得テスト

    検証項目:
    - 監視ステータスが取得できる
    - Markdown形式で返される
    - 5つの層すべてが含まれる
    """
    ui = MonitoringUI()
    status = ui.get_monitoring_status()

    assert status is not None
    assert isinstance(status, str)
    assert "# 監視ステータス" in status
    assert "cloud" in status
    assert "service" in status
    assert "network" in status
    assert "code" in status
    assert "business" in status

    print(f"\n✓ 監視ステータス取得成功:\n{status[:200]}...")


def test_get_recent_incidents(setup_ui):
    """
    最近のインシデント取得テスト

    検証項目:
    - インシデント一覧が取得できる
    - Markdown形式で返される
    """
    ui = MonitoringUI()
    incidents = ui.get_recent_incidents()

    assert incidents is not None
    assert isinstance(incidents, str)
    assert "インシデント" in incidents

    print(f"\n✓ インシデント一覧取得成功: {len(incidents)} 文字")


def test_run_monitoring(setup_ui):
    """
    監視実行テスト

    検証項目:
    - 監視が実行できる
    - 結果がMarkdown形式で返される
    - 総数、成功、失敗の情報が含まれる
    """
    ui = MonitoringUI()
    result = ui.run_monitoring("network")

    assert result is not None
    assert isinstance(result, str)
    assert "network層の監視結果" in result
    assert "総数" in result
    assert "成功" in result
    assert "失敗" in result

    print(f"\n✓ 監視実行成功:\n{result}")


def test_get_generated_tests(setup_ui):
    """
    生成されたテスト取得テスト

    検証項目:
    - 生成されたテストが取得できる
    - タプル形式で返される (tests_md, tests_code)
    - どちらも文字列である
    """
    ui = MonitoringUI()
    tests_md, tests_code = ui.get_generated_tests()

    assert tests_md is not None
    assert tests_code is not None
    assert isinstance(tests_md, str)
    assert isinstance(tests_code, str)
    assert "テスト" in tests_md

    print(f"\n✓ 生成テスト取得成功: {len(tests_md)} 文字")


def test_create_gradio_interface(setup_ui):
    """
    Gradioインターフェース構築テスト

    検証項目:
    - Gradioインターフェースが構築できる
    - Blocksオブジェクトが返される
    """
    ui = MonitoringUI()
    app = ui.create_gradio_interface()

    assert app is not None
    # Gradio Blocksオブジェクトであることを確認
    assert hasattr(app, "launch")
    assert hasattr(app, "queue")

    print("\n✓ Gradioインターフェース構築成功")


def test_create_incident_from_ui(setup_ui):
    """
    UI経由のインシデント作成テスト

    検証項目:
    - UIからインシデントを作成できる
    - 通知メッセージが生成される
    """
    ui = MonitoringUI()

    result = ui.create_incident_from_ui(
        title="テストインシデント",
        description="UI経由のテストインシデント作成",
        layer="network",
        severity="medium",
    )

    assert result is not None
    assert isinstance(result, str)
    assert "インシデント作成完了" in result
    assert "通知メッセージ" in result

    print(f"\n✓ インシデント作成成功:\n{result[:300]}...")
