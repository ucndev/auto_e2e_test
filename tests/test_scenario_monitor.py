"""
Scenario Monitor Tests
シナリオベース監視のテスト
"""

import pytest
import os
import shutil
from pathlib import Path

from src.scenario_monitor.models import (
    Granularity,
    ExecutionMode,
    ScenarioStep,
    Scenario,
    LoginConfig,
    SiteScenarioConfig,
    ScenarioResult,
    StepResult,
    MonitorReport,
    ScenarioPriority,
    ScenarioSource,
)
from src.scenario_monitor.scenario_store import ScenarioStore
from src.scenario_monitor.scenario_monitor import ScenarioMonitor
from src.llm.client import LLMProvider, get_provider_from_model
from src.storage.db import init_db


# テスト用ストレージディレクトリ
TEST_STORAGE_DIR = "storage/test_scenarios"


@pytest.fixture(scope="module")
def setup_test_env():
    """テスト環境のセットアップ"""
    init_db()
    # テスト用ディレクトリを作成
    Path(TEST_STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    yield
    # テスト後にクリーンアップ
    if Path(TEST_STORAGE_DIR).exists():
        shutil.rmtree(TEST_STORAGE_DIR)


@pytest.fixture
def scenario_store(setup_test_env):
    """テスト用ScenarioStore"""
    return ScenarioStore(storage_dir=TEST_STORAGE_DIR)


class TestModels:
    """データモデルのテスト"""

    def test_scenario_step_creation(self):
        """ScenarioStepの作成"""
        step = ScenarioStep(
            action="検索ボックスにテストと入力",
            expected="検索結果が表示される",
        )
        assert step.action == "検索ボックスにテストと入力"
        assert step.expected == "検索結果が表示される"

    def test_scenario_step_to_dict(self):
        """ScenarioStepのdict変換"""
        step = ScenarioStep(
            action="ボタンをクリック",
            expected="次のページに遷移",
            selector_hint="#submit-btn",
        )
        d = step.to_dict()
        assert d["action"] == "ボタンをクリック"
        assert d["expected"] == "次のページに遷移"
        assert d["selector_hint"] == "#submit-btn"

    def test_scenario_creation(self):
        """Scenarioの作成"""
        steps = [
            ScenarioStep(action="トップページにアクセス", expected="ページが表示される"),
            ScenarioStep(action="ログインリンクをクリック", expected="ログインフォームが表示される"),
        ]
        scenario = Scenario(
            id=Scenario.generate_id(),
            name="ログインページ確認",
            description="ログインページへのアクセスを確認",
            steps=steps,
            granularity=Granularity.QUICK,
        )
        assert scenario.name == "ログインページ確認"
        assert len(scenario.steps) == 2
        assert scenario.granularity == Granularity.QUICK

    def test_scenario_to_dict_and_from_dict(self):
        """Scenarioのdict変換と復元"""
        original = Scenario(
            id="test_scenario_001",
            name="テストシナリオ",
            description="テスト用",
            steps=[
                ScenarioStep(action="アクション1", expected="結果1"),
            ],
            granularity=Granularity.DETAILED,
            priority=ScenarioPriority.HIGH,
        )
        d = original.to_dict()
        restored = Scenario.from_dict(d)

        assert restored.id == original.id
        assert restored.name == original.name
        assert restored.granularity == original.granularity
        assert len(restored.steps) == len(original.steps)

    def test_site_scenario_config(self):
        """SiteScenarioConfigの作成"""
        config = SiteScenarioConfig(
            site_id="example_com",
            url="https://example.com",
            name="Example Site",
        )
        assert config.site_id == "example_com"
        assert config.url == "https://example.com"
        assert len(config.scenarios) == 0

    def test_monitor_report_summary(self):
        """MonitorReportのサマリー生成"""
        report = MonitorReport(
            site_id="test",
            site_url="https://test.com",
            site_name="Test Site",
            execution_mode=ExecutionMode.HYBRID,
            granularity=Granularity.DETAILED,
            started_at="2025-01-01T00:00:00",
            completed_at="2025-01-01T00:01:00",
            total_duration_seconds=60,
            login_success=True,
            scenario_results=[
                ScenarioResult(
                    scenario_id="s1",
                    scenario_name="シナリオ1",
                    success=True,
                    steps=[],
                    total_duration_seconds=30,
                    started_at="",
                    completed_at="",
                ),
                ScenarioResult(
                    scenario_id="s2",
                    scenario_name="シナリオ2",
                    success=False,
                    steps=[],
                    total_duration_seconds=30,
                    started_at="",
                    completed_at="",
                    error_summary="エラー発生",
                ),
            ],
        )
        assert report.total_scenarios == 2
        assert report.passed_scenarios == 1
        assert report.failed_scenarios == 1
        assert not report.overall_success

        summary = report.generate_summary()
        assert "失敗" in summary
        assert "シナリオ2" in summary


class TestScenarioStore:
    """ScenarioStoreのテスト"""

    def test_url_to_site_id(self, scenario_store):
        """URLからサイトIDへの変換"""
        site_id = scenario_store._url_to_site_id("https://example.com")
        assert site_id == "example_com"

        site_id = scenario_store._url_to_site_id("https://www.google.com/search")
        assert site_id == "www_google_com"

    def test_load_or_create_new_site(self, scenario_store):
        """新規サイト設定の作成"""
        config = scenario_store.load_or_create(
            url="https://newsite.example.com",
            name="New Test Site",
        )
        assert config.site_id == "newsite_example_com"
        assert config.name == "New Test Site"
        assert config.url == "https://newsite.example.com"

    def test_add_scenario(self, scenario_store):
        """シナリオの追加"""
        # サイト作成
        config = scenario_store.load_or_create(
            url="https://test-add.example.com",
        )

        # シナリオ追加
        scenario = Scenario(
            id=Scenario.generate_id(),
            name="追加テストシナリオ",
            description="テスト用シナリオ",
            steps=[
                ScenarioStep(action="テストアクション", expected="テスト結果"),
            ],
        )
        result = scenario_store.add_scenario(config.site_id, scenario)
        assert result is True

        # 確認
        reloaded = scenario_store.load(config.site_id)
        assert len(reloaded.scenarios) == 1
        assert reloaded.scenarios[0].name == "追加テストシナリオ"

    def test_update_last_run(self, scenario_store):
        """最終実行情報の更新"""
        # サイトとシナリオ作成
        config = scenario_store.load_or_create(
            url="https://test-lastrun.example.com",
        )
        scenario = Scenario(
            id="test_lastrun_001",
            name="最終実行テスト",
            description="",
            steps=[ScenarioStep(action="a", expected="b")],
        )
        scenario_store.add_scenario(config.site_id, scenario)

        # 最終実行を更新
        scenario_store.update_last_run(
            config.site_id,
            "test_lastrun_001",
            success=True,
            duration_seconds=10.5,
        )

        # 確認
        reloaded = scenario_store.load(config.site_id)
        assert reloaded.scenarios[0].last_run is not None
        assert reloaded.scenarios[0].last_run.success is True

    def test_list_sites(self, scenario_store):
        """サイト一覧の取得"""
        # 複数サイト作成
        scenario_store.load_or_create(url="https://site1.test.com", name="Site 1")
        scenario_store.load_or_create(url="https://site2.test.com", name="Site 2")

        sites = scenario_store.list_sites()
        assert len(sites) >= 2

        site_names = [s["name"] for s in sites]
        assert "Site 1" in site_names
        assert "Site 2" in site_names


class TestScenarioMonitor:
    """ScenarioMonitorのテスト（モック/軽量テスト）"""

    def test_monitor_initialization(self):
        """ScenarioMonitorの初期化"""
        monitor = ScenarioMonitor(
            model="gpt-5.1",
            headless=True,
            storage_dir=TEST_STORAGE_DIR,
        )
        assert monitor.model == "gpt-5.1"
        assert monitor.provider == LLMProvider.OPENAI

    def test_monitor_with_gemini(self):
        """Geminiモデルでの初期化"""
        monitor = ScenarioMonitor(
            model="gemini-2.5-flash",
            headless=True,
            storage_dir=TEST_STORAGE_DIR,
        )
        assert monitor.model == "gemini-2.5-flash"
        assert monitor.provider == LLMProvider.GEMINI

    def test_get_available_models(self):
        """利用可能なモデル一覧"""
        models = ScenarioMonitor.get_available_models()
        assert "openai" in models
        assert "gemini" in models
        assert "gpt-5.1" in models["openai"]
        assert "gemini-3-pro-preview" in models["gemini"]

    def test_set_model(self, setup_test_env):
        """モデルの切り替え"""
        monitor = ScenarioMonitor(
            model="gpt-5.1",
            storage_dir=TEST_STORAGE_DIR,
        )
        assert monitor.provider == LLMProvider.OPENAI

        monitor.set_model("gemini-2.5-flash")
        assert monitor.model == "gemini-2.5-flash"
        assert monitor.provider == LLMProvider.GEMINI

    def test_get_site_config_nonexistent(self, setup_test_env):
        """存在しないサイト設定の取得"""
        monitor = ScenarioMonitor(storage_dir=TEST_STORAGE_DIR)
        config = monitor.get_site_config("https://nonexistent.example.com")
        assert config is None


@pytest.fixture(scope="module")
def setup_openai_env():
    """OpenAI環境のセットアップ"""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    init_db()
    yield


@pytest.fixture(scope="module")
def setup_gemini_env():
    """Gemini環境のセットアップ"""
    if not os.getenv("GOOGLE_API_KEY"):
        pytest.skip("GOOGLE_API_KEY not set")
    init_db()
    yield


class TestScenarioMonitorIntegrationOpenAI:
    """OpenAIを使用した統合テスト"""

    @pytest.mark.slow
    def test_run_explore_mode_openai(self, setup_openai_env):
        """OpenAIでの探索モード実行テスト"""
        monitor = ScenarioMonitor(
            model="gpt-4o-mini",  # コスト削減のためmini使用
            headless=True,
            storage_dir=TEST_STORAGE_DIR,
        )

        # シンプルなサイトで探索テスト
        report = monitor.run_sync(
            site_url="https://example.com",
            site_name="Example Test",
            mode=ExecutionMode.EXPLORE,
            granularity=Granularity.QUICK,
        )

        print(f"\n=== OpenAI探索テスト結果 ===")
        print(f"成功: {report.overall_success}")
        print(f"シナリオ数: {report.total_scenarios}")
        print(f"実行時間: {report.total_duration_seconds:.1f}秒")
        print(f"サマリー:\n{report.summary}")

        assert report.site_url == "https://example.com"
        assert report.execution_mode == ExecutionMode.EXPLORE
        assert report.llm_model == "gpt-4o-mini"


class TestScenarioMonitorIntegrationGemini:
    """Geminiを使用した統合テスト"""

    @pytest.mark.slow
    def test_run_explore_mode_gemini(self, setup_gemini_env):
        """Geminiでの探索モード実行テスト"""
        monitor = ScenarioMonitor(
            model="gemini-2.5-flash",  # コスト削減のためflash使用
            headless=True,
            storage_dir=TEST_STORAGE_DIR,
        )

        report = monitor.run_sync(
            site_url="https://example.com",
            site_name="Example Test Gemini",
            mode=ExecutionMode.EXPLORE,
            granularity=Granularity.QUICK,
        )

        print(f"\n=== Gemini探索テスト結果 ===")
        print(f"成功: {report.overall_success}")
        print(f"シナリオ数: {report.total_scenarios}")
        print(f"実行時間: {report.total_duration_seconds:.1f}秒")
        print(f"サマリー:\n{report.summary}")

        assert report.site_url == "https://example.com"
        assert report.execution_mode == ExecutionMode.EXPLORE
        assert report.llm_model == "gemini-2.5-flash"
