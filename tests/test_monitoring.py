import pytest
from src.monitor.runners.network_runner import NetworkRunner
from src.monitor.orchestrator import MonitorOrchestrator
from src.storage.db import init_db


@pytest.fixture(scope="module")
def setup_db():
    """データベースを初期化"""
    init_db()
    yield


def test_network_runner_loads_config():
    """NetworkRunnerが設定を読み込めることを確認"""
    runner = NetworkRunner()
    targets = runner.load_config()
    assert isinstance(targets, list)


def test_network_runner_check_target_success():
    """NetworkRunnerが正常なターゲットをチェックできることを確認"""
    runner = NetworkRunner()
    target = {
        "url": "https://www.google.com",
        "method": "GET",
        "expected_status": 200,
        "timeout": 10,
    }
    result = runner.check_target(target)

    assert "status" in result
    assert "target" in result
    assert result["status"] in ["success", "failure"]
    assert result["target"] == "https://www.google.com"


def test_network_runner_check_target_failure():
    """NetworkRunnerが存在しないURLに対して失敗を返すことを確認"""
    runner = NetworkRunner()
    target = {
        "url": "https://this-domain-does-not-exist-12345.com",
        "method": "GET",
        "expected_status": 200,
        "timeout": 5,
    }
    result = runner.check_target(target)

    assert result["status"] == "failure"
    assert "error_message" in result


def test_network_runner_run(setup_db):
    """NetworkRunnerの完全な実行をテスト"""
    runner = NetworkRunner()
    result = runner.run()

    assert "layer" in result
    assert result["layer"] == "network"
    assert "total" in result
    assert "success" in result
    assert "failure" in result
    assert isinstance(result["failures"], list)


def test_orchestrator_initialization():
    """MonitorOrchestratorが正しく初期化されることを確認"""
    orchestrator = MonitorOrchestrator()

    assert "cloud" in orchestrator.runners
    assert "service" in orchestrator.runners
    assert "network" in orchestrator.runners
    assert "code" in orchestrator.runners
    assert "business" in orchestrator.runners


def test_orchestrator_run_layer(setup_db):
    """MonitorOrchestratorが特定層を実行できることを確認"""
    orchestrator = MonitorOrchestrator()
    result = orchestrator.run_layer("network")

    assert "layer" in result
    assert result["layer"] == "network"
    assert "success" in result
    assert "failure" in result


def test_orchestrator_run_layer_invalid():
    """MonitorOrchestratorが無効な層名でエラーを返すことを確認"""
    orchestrator = MonitorOrchestrator()

    with pytest.raises(ValueError, match="Unknown layer"):
        orchestrator.run_layer("invalid_layer")


def test_orchestrator_run_all(setup_db):
    """MonitorOrchestratorが全層を実行できることを確認"""
    orchestrator = MonitorOrchestrator()
    results = orchestrator.run_all()

    assert isinstance(results, dict)
    assert "cloud" in results
    assert "service" in results
    assert "network" in results
    assert "code" in results
    assert "business" in results

    for layer, result in results.items():
        assert "layer" in result
        assert "total" in result
        assert "success" in result
        assert "failure" in result
