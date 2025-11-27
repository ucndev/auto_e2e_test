import pytest
from src.storage.db import init_db, get_db_session
from src.storage.repositories import (
    MonitorResultRepository,
    TestRunRepository,
    GeneratedTestRepository,
    IncidentRepository,
)


@pytest.fixture(scope="module")
def setup_db():
    init_db()
    yield


def test_data_flow_monitor_to_test(setup_db):
    """
    データフロー統合テスト: 監視結果→テスト実行

    検証項目:
    - 監視結果が保存される
    - 監視結果に紐づくテスト実行結果が保存される
    - 外部キー制約が機能している
    """
    with get_db_session() as session:
        # 監視結果を作成
        monitor_result = MonitorResultRepository.create(
            session=session,
            layer="network",
            target="https://test.example.com",
            status="failure",
            error_message="Connection timeout",
        )

        assert monitor_result.id is not None

        # テスト実行結果を作成（監視結果に紐づける）
        test_run = TestRunRepository.create(
            session=session,
            test_name="test_network_connectivity",
            test_type="playwright",
            result="fail",
            monitor_result_id=monitor_result.id,
        )

        assert test_run.id is not None
        assert test_run.monitor_result_id == monitor_result.id

        # 監視結果から関連するテスト実行結果を取得
        related_tests = TestRunRepository.get_by_monitor_result(
            session, monitor_result.id
        )

        assert len(related_tests) > 0
        assert related_tests[0].test_name == "test_network_connectivity"

        print(f"\n監視結果ID: {monitor_result.id}")
        print(f"関連テスト実行: {len(related_tests)}件")


def test_data_flow_incident_creation(setup_db):
    """
    データフロー統合テスト: インシデント作成

    検証項目:
    - インシデントが正しく保存される
    - 監視結果との関連が保持される
    """
    with get_db_session() as session:
        # 監視結果を作成
        monitor_result = MonitorResultRepository.create(
            session=session,
            layer="business",
            target="https://app.example.com/login",
            status="failure",
            error_message="Login page not accessible",
        )

        # インシデントを作成
        incident = IncidentRepository.create(
            session=session,
            title="ログインページアクセス不可",
            description="ログインページにアクセスできない問題が発生",
            layer="business",
            severity="critical",
            monitor_result_id=monitor_result.id,
        )

        assert incident.id is not None
        assert incident.monitor_result_id == monitor_result.id
        assert incident.severity == "critical"

        print(f"\nインシデントID: {incident.id}")
        print(f"重要度: {incident.severity}")


def test_data_flow_generated_test_to_execution(setup_db):
    """
    データフロー統合テスト: 生成テスト→実行

    検証項目:
    - 生成されたテストが保存される
    - テスト実行結果と関連付けられる
    """
    with get_db_session() as session:
        # 監視結果を作成
        monitor_result = MonitorResultRepository.create(
            session=session,
            layer="business",
            target="https://app.example.com",
            status="failure",
            error_message="Page not loading",
        )

        # 生成されたテストを保存
        generated_test = GeneratedTestRepository.create(
            session=session,
            test_name="test_generated_page_load",
            test_code="# Generated test code",
            prompt="Generate a test for page loading",
            llm_model="gpt-5.1",
            monitor_result_id=monitor_result.id,
        )

        assert generated_test.id is not None

        # テスト実行結果を保存
        test_run = TestRunRepository.create(
            session=session,
            test_name=generated_test.test_name,
            test_type="playwright",
            result="pass",
            monitor_result_id=monitor_result.id,
        )

        assert test_run.id is not None
        assert test_run.test_name == generated_test.test_name

        print(f"\n生成テストID: {generated_test.id}")
        print(f"テスト実行ID: {test_run.id}")
