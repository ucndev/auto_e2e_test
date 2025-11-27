import pytest
from src.storage.db import get_db_session, init_db
from src.storage.repositories import (
    MonitorResultRepository,
    TestRunRepository,
    IncidentRepository,
    GeneratedTestRepository,
)


@pytest.fixture(scope="module")
def setup_database():
    """テスト用データベースのセットアップ"""
    init_db()
    yield


def test_create_monitor_result(setup_database):
    """監視結果の作成テスト"""
    with get_db_session() as session:
        result = MonitorResultRepository.create(
            session=session,
            layer="network",
            target="https://example.com",
            status="success",
            response_time_ms=150,
            metadata={"status_code": 200},
        )
        assert result.id is not None
        assert result.layer == "network"
        assert result.status == "success"
        print(f"\n監視結果を作成: ID={result.id}, Layer={result.layer}, Status={result.status}")


def test_create_test_run(setup_database):
    """テスト実行結果の作成テスト"""
    with get_db_session() as session:
        test_run = TestRunRepository.create(
            session=session,
            test_name="test_login",
            test_type="playwright",
            result="pass",
            execution_time_ms=2500,
        )
        assert test_run.id is not None
        assert test_run.test_type == "playwright"
        assert test_run.result == "pass"
        print(f"\nテスト実行結果を作成: ID={test_run.id}, Name={test_run.test_name}, Result={test_run.result}")


def test_create_incident(setup_database):
    """インシデントの作成テスト"""
    with get_db_session() as session:
        incident = IncidentRepository.create(
            session=session,
            title="ログインページが応答しない",
            description="ユーザーがログインできない状況が発生",
            layer="business",
            severity="high",
        )
        assert incident.id is not None
        assert incident.severity == "high"
        print(f"\nインシデントを作成: ID={incident.id}, Title={incident.title}, Severity={incident.severity}")


def test_create_generated_test(setup_database):
    """生成テストの作成テスト"""
    with get_db_session() as session:
        generated_test = GeneratedTestRepository.create(
            session=session,
            test_name="test_generated_login_flow",
            test_code='def test_login():\n    pass',
            prompt="ログインフローのテストを生成してください",
            llm_model="gpt-4",
        )
        assert generated_test.id is not None
        assert generated_test.llm_model == "gpt-4"
        print(f"\n生成テストを作成: ID={generated_test.id}, Name={generated_test.test_name}, Model={generated_test.llm_model}")


def test_get_recent_failures(setup_database):
    """最近の失敗取得テスト"""
    with get_db_session() as session:
        MonitorResultRepository.create(
            session=session,
            layer="network",
            target="https://example.com",
            status="failure",
            error_message="Timeout",
        )

        failures = MonitorResultRepository.get_recent_failures(session, layer="network", limit=5)
        assert len(failures) > 0
        assert failures[0].status == "failure"
        print(f"\n最近の失敗を取得: {len(failures)}件")


def test_monitor_result_with_test_run(setup_database):
    """監視結果とテスト実行結果の関連テスト"""
    with get_db_session() as session:
        monitor_result = MonitorResultRepository.create(
            session=session,
            layer="business",
            target="https://app.example.com",
            status="failure",
            error_message="Page not loading",
        )

        test_run = TestRunRepository.create(
            session=session,
            test_name="test_page_loading",
            test_type="playwright",
            result="fail",
            monitor_result_id=monitor_result.id,
        )

        related_tests = TestRunRepository.get_by_monitor_result(session, monitor_result.id)
        assert len(related_tests) > 0
        assert related_tests[0].id == test_run.id
        print(f"\n監視結果に関連するテストを取得: {len(related_tests)}件")


def test_incident_resolution(setup_database):
    """インシデント解決テスト"""
    with get_db_session() as session:
        incident = IncidentRepository.create(
            session=session,
            title="APIエラー",
            description="APIが500エラーを返している",
            layer="service",
            severity="critical",
        )

        resolved = IncidentRepository.resolve(
            session=session,
            incident_id=incident.id,
            resolution="サーバーを再起動して解決",
        )

        assert resolved.resolution is not None
        assert resolved.resolved_at is not None
        print(f"\nインシデントを解決: ID={resolved.id}, Resolution={resolved.resolution}")
