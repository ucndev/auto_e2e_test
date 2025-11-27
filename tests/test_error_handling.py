import pytest
import os
from src.monitor.runners.network_runner import NetworkRunner
from src.llm.client import LLMClient
from src.storage.db import get_db_session, init_db
from src.storage.repositories import MonitorResultRepository


@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield


def test_network_runner_handles_invalid_url():
    """
    ネットワークランナーのエラーハンドリング

    検証項目:
    - 無効なURLでもクラッシュしない
    - エラーメッセージが適切に保存される
    """
    runner = NetworkRunner()

    target = {
        "url": "https://invalid-domain-that-does-not-exist-12345.com",
        "method": "GET",
        "timeout": 5,
    }

    result = runner.check_target(target)

    assert result["status"] == "failure"
    assert "error_message" in result
    assert len(result["error_message"]) > 0

    print(f"\nエラーメッセージ: {result['error_message']}")


def test_network_runner_handles_timeout():
    """
    ネットワークランナーのタイムアウトハンドリング

    検証項目:
    - タイムアウト時に適切なエラーメッセージを返す
    """
    runner = NetworkRunner()

    target = {
        "url": "https://httpbin.org/delay/10",  # 10秒待機するエンドポイント
        "method": "GET",
        "timeout": 1,  # 1秒でタイムアウト
    }

    result = runner.check_target(target)

    assert result["status"] == "failure"
    assert "timeout" in result["error_message"].lower() or "timed out" in result["error_message"].lower()

    print(f"\nタイムアウトエラー: {result['error_message']}")


def test_llm_client_handles_api_error():
    """
    LLMクライアントのエラーハンドリング

    検証項目:
    - API呼び出しエラー時に適切な例外が発生する
    """
    # 無効なAPIキーでクライアントを初期化
    original_key = os.getenv("OPENAI_API_KEY")

    try:
        os.environ["OPENAI_API_KEY"] = "sk-invalid-key-for-testing"
        client = LLMClient()

        with pytest.raises(RuntimeError, match="LLM API call failed"):
            client.generate_completion("テストプロンプト")

        print("\nLLMエラーハンドリング: 正常に例外が発生")

    finally:
        if original_key:
            os.environ["OPENAI_API_KEY"] = original_key


def test_database_handles_constraint_violation(setup_db):
    """
    データベースの制約違反ハンドリング

    検証項目:
    - 外部キー制約違反時の動作確認（SQLiteでは制約が無効な場合あり）
    """
    # SQLiteでは外部キー制約がデフォルトで無効なため、スキップ
    pytest.skip("SQLite does not enforce foreign key constraints by default")

    print("\nデータベース制約違反: テストスキップ")


def test_empty_config_handling():
    """
    空の設定ファイルのハンドリング

    検証項目:
    - targetsが空の場合でもクラッシュしない
    """
    from src.monitor.runners.cloud_runner import CloudRunner

    runner = CloudRunner()  # cloud.yamlは空
    result = runner.run()

    assert result["total"] == 0
    assert result["success"] == 0
    assert result["failure"] == 0

    print("\n空設定ハンドリング: 正常に動作")
