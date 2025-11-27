"""
Scenario Monitor - メインのシナリオベース監視クラス
探索 -> 実行 -> レポート -> 保存提案の全体フローを管理
"""

import os
import asyncio
from datetime import datetime
from typing import Optional, Dict, List, Any, Callable

from dotenv import load_dotenv

load_dotenv()

# Note: Browser is managed within ScenarioRunner, not here

from src.llm.client import LLMProvider, get_provider_from_model, get_available_models, DEFAULT_OPENAI_MODEL
from src.scenario_monitor.models import (
    Granularity,
    ExecutionMode,
    Scenario,
    SiteScenarioConfig,
    MonitorReport,
    ScenarioResult,
    LoginConfig,
    LastRunInfo,
)
from src.scenario_monitor.scenario_store import ScenarioStore
from src.scenario_monitor.scenario_runner import ScenarioRunner
from src.storage.db import get_db_session
from src.storage.repositories import (
    ScenarioMonitorRunRepository,
    ScenarioExecutionResultRepository,
)


class ScenarioMonitor:
    """シナリオベース監視のメインクラス"""

    def __init__(
        self,
        model: str = None,
        headless: bool = True,
        storage_dir: str = "storage/site_scenarios",
    ):
        self.model = model or os.getenv("LLM_MODEL", os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL))
        self.provider = get_provider_from_model(self.model)
        self.headless = headless
        self.store = ScenarioStore(storage_dir=storage_dir)
        self.runner = ScenarioRunner(model=self.model, headless=headless)

    @staticmethod
    def get_available_models() -> Dict[str, List[str]]:
        """利用可能なモデル一覧を取得"""
        return get_available_models()

    def set_model(self, model: str) -> None:
        """使用するモデルを変更"""
        self.model = model
        self.provider = get_provider_from_model(model)
        self.runner = ScenarioRunner(model=model, headless=self.headless)

    async def run(
        self,
        site_url: str,
        site_name: Optional[str] = None,
        mode: ExecutionMode = ExecutionMode.HYBRID,
        granularity: Granularity = Granularity.DETAILED,
        credentials: Optional[Dict[str, str]] = None,
        login_config: Optional[LoginConfig] = None,
        on_progress: Optional[Callable[[str, Any], None]] = None,
    ) -> MonitorReport:
        """監視を実行

        Args:
            site_url: 監視対象サイトURL
            site_name: サイト名（省略時はURLから自動生成）
            mode: 実行モード（explore/defined/hybrid）
            granularity: 監視の粒度（quick/detailed）
            credentials: ログイン認証情報（username, password）
            login_config: ログイン設定（新規サイトの場合）
            on_progress: 進捗コールバック

        Returns:
            MonitorReport: 監視レポート
        """
        started_at = datetime.now()

        # 進捗通知ヘルパー
        def notify(event: str, data: Any = None):
            if on_progress:
                on_progress(event, data)

        notify("start", {"url": site_url, "mode": mode.value})

        # 1. 既存設定読み込み or 新規作成
        notify("loading_config", None)
        site_config = self.store.load_or_create(
            url=site_url,
            name=site_name,
            login_config=login_config,
        )

        # credentials が渡された場合、LoginConfigに設定
        if credentials:
            site_config.login.required = True
            site_config.login.username = credentials.get("username")
            site_config.login.password = credentials.get("password")

        # レポート初期化
        report = MonitorReport(
            site_id=site_config.site_id,
            site_url=site_config.url,
            site_name=site_config.name,
            execution_mode=mode,
            granularity=granularity,
            started_at=started_at.isoformat(),
            completed_at="",
            total_duration_seconds=0,
            llm_model=self.model,
        )

        try:
            # 2. ログイン処理（各Agent実行が独自のブラウザセッションを持つ）
            # 注意: 現在の実装ではログインはシナリオ内で処理
            # 将来的にはセッション共有の仕組みを検討
            if site_config.login.required:
                notify("login_start", None)
                # ログインは最初のシナリオ実行時に処理される
                # または専用のログインシナリオを追加
                report.login_success = True  # 初期値（シナリオ内で更新される可能性あり）
                notify("login_complete", {"skipped": True, "message": "ログインはシナリオ内で処理"})

            # 3. 実行するシナリオを決定
            scenarios_to_run: List[Scenario] = []
            new_scenarios: List[Scenario] = []

            if mode in [ExecutionMode.DEFINED, ExecutionMode.HYBRID]:
                # 定義済みシナリオを取得
                enabled_scenarios = site_config.get_enabled_scenarios()
                # 粒度でフィルタ（quickモードの場合はquickのみ）
                if granularity == Granularity.QUICK:
                    enabled_scenarios = [
                        s for s in enabled_scenarios
                        if s.granularity == Granularity.QUICK
                    ] or enabled_scenarios[:site_config.monitoring_options.max_scenarios_per_run]
                scenarios_to_run.extend(enabled_scenarios)
                notify("defined_scenarios_loaded", {"count": len(enabled_scenarios)})

            if mode in [ExecutionMode.EXPLORE, ExecutionMode.HYBRID]:
                # 探索モード
                if mode == ExecutionMode.EXPLORE or site_config.monitoring_options.exploration_enabled:
                    notify("exploration_start", None)
                    existing_names = [s.name for s in scenarios_to_run]
                    max_explore = site_config.monitoring_options.max_exploration_scenarios

                    explored = await self.runner.explore_and_generate_scenarios(
                        None,  # ブラウザは各Agent内で作成
                        site_config.url,
                        site_config.name,
                        granularity,
                        max_scenarios=max_explore,
                        existing_scenario_names=existing_names,
                    )
                    new_scenarios.extend(explored)
                    scenarios_to_run.extend(explored)
                    notify("exploration_complete", {"discovered": len(explored)})

            # シナリオ数を制限
            max_run = site_config.monitoring_options.max_scenarios_per_run
            if len(scenarios_to_run) > max_run:
                scenarios_to_run = scenarios_to_run[:max_run]

            # 4. シナリオ実行
            notify("scenarios_start", {"total": len(scenarios_to_run)})

            for i, scenario in enumerate(scenarios_to_run):
                notify("scenario_start", {"index": i, "name": scenario.name})

                result = await self.runner.execute_scenario(
                    None,  # ブラウザは各Agent内で作成
                    scenario,
                    site_config.url,
                    granularity,
                )

                # 新規発見フラグ
                result.is_new_discovery = scenario in new_scenarios
                report.scenario_results.append(result)

                # YAML上のシナリオの最終実行を更新
                if scenario.id and not result.is_new_discovery:
                    self.store.update_last_run(
                        site_config.site_id,
                        scenario.id,
                        result.success,
                        result.total_duration_seconds,
                        result.error_summary,
                    )

                notify("scenario_complete", {
                    "index": i,
                    "name": scenario.name,
                    "success": result.success,
                })

            # 6. 新規シナリオを保存提案としてレポートに追加
            if new_scenarios:
                # 成功したシナリオのみ提案
                successful_new = [
                    s for s in new_scenarios
                    if any(r.scenario_id == s.id and r.success for r in report.scenario_results)
                ]
                report.proposed_scenarios = successful_new

            # 7. レポート完成
            report.completed_at = datetime.now().isoformat()
            report.total_duration_seconds = (datetime.now() - started_at).total_seconds()
            report.summary = report.generate_summary()

            # 分析完了をマーク
            self.store.mark_analyzed(site_config.site_id)

            # DBに保存
            self._save_report_to_db(report)

            notify("complete", {"success": report.overall_success})

            return report

        except Exception as e:
            report.completed_at = datetime.now().isoformat()
            report.total_duration_seconds = (datetime.now() - started_at).total_seconds()
            report.summary = f"監視エラー: {str(e)}"
            self._save_report_to_db(report)
            notify("error", {"message": str(e)})
            raise

    def run_sync(
        self,
        site_url: str,
        site_name: Optional[str] = None,
        mode: ExecutionMode = ExecutionMode.HYBRID,
        granularity: Granularity = Granularity.DETAILED,
        credentials: Optional[Dict[str, str]] = None,
        login_config: Optional[LoginConfig] = None,
    ) -> MonitorReport:
        """同期版の監視実行"""
        return asyncio.run(
            self.run(
                site_url=site_url,
                site_name=site_name,
                mode=mode,
                granularity=granularity,
                credentials=credentials,
                login_config=login_config,
            )
        )

    def _save_report_to_db(self, report: MonitorReport) -> Optional[int]:
        """レポートをDBに保存"""
        try:
            with get_db_session() as session:
                # メイン実行レコード
                run = ScenarioMonitorRunRepository.create(
                    session=session,
                    site_id=report.site_id,
                    site_url=report.site_url,
                    site_name=report.site_name,
                    execution_mode=report.execution_mode.value,
                    granularity=report.granularity.value,
                    llm_model=report.llm_model,
                    login_attempted=report.login_success is not None,
                    login_success=report.login_success,
                    login_error=report.login_error,
                    total_scenarios=report.total_scenarios,
                    passed_scenarios=report.passed_scenarios,
                    failed_scenarios=report.failed_scenarios,
                    total_duration_seconds=int(report.total_duration_seconds),
                    summary=report.summary,
                    report_json=report.to_dict(),
                )

                # シナリオ個別結果
                for result in report.scenario_results:
                    ScenarioExecutionResultRepository.create(
                        session=session,
                        run_id=run.id,
                        scenario_id=result.scenario_id,
                        scenario_name=result.scenario_name,
                        success=result.success,
                        total_steps=len(result.steps),
                        passed_steps=result.passed_steps,
                        failed_steps=result.failed_steps,
                        duration_seconds=int(result.total_duration_seconds),
                        error_summary=result.error_summary,
                        is_new_discovery=result.is_new_discovery,
                        steps_json=[s.to_dict() for s in result.steps],
                    )

                return run.id

        except Exception as e:
            print(f"DB保存エラー: {e}")
            return None

    def approve_scenarios(
        self,
        site_id: str,
        scenario_ids: List[str],
        proposed_scenarios: List[Scenario],
        granularity_override: Optional[Granularity] = None,
    ) -> int:
        """提案されたシナリオを承認して保存

        Args:
            site_id: サイトID
            scenario_ids: 承認するシナリオIDのリスト
            proposed_scenarios: 提案されたシナリオのリスト
            granularity_override: 粒度を上書き（オプション）

        Returns:
            保存されたシナリオ数
        """
        scenarios_to_save = [
            s for s in proposed_scenarios
            if s.id in scenario_ids
        ]

        return self.store.approve_proposed_scenarios(
            site_id,
            scenarios_to_save,
            granularity_override,
        )

    def get_site_config(self, site_url: str) -> Optional[SiteScenarioConfig]:
        """サイト設定を取得"""
        site_id = self.store._url_to_site_id(site_url)
        return self.store.load(site_id)

    def list_sites(self) -> List[Dict[str, Any]]:
        """登録済みサイト一覧を取得"""
        return self.store.list_sites()

    def get_recent_runs(
        self,
        site_id: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """最近の実行履歴を取得"""
        try:
            with get_db_session() as session:
                if site_id:
                    runs = ScenarioMonitorRunRepository.get_recent_by_site(
                        session, site_id, limit
                    )
                else:
                    runs = ScenarioMonitorRunRepository.get_recent(session, limit)

                return [
                    {
                        "id": run.id,
                        "site_id": run.site_id,
                        "site_name": run.site_name,
                        "execution_mode": run.execution_mode,
                        "granularity": run.granularity,
                        "llm_model": run.llm_model,
                        "total_scenarios": run.total_scenarios,
                        "passed_scenarios": run.passed_scenarios,
                        "failed_scenarios": run.failed_scenarios,
                        "total_duration_seconds": run.total_duration_seconds,
                        "created_at": run.created_at.isoformat() if run.created_at else None,
                    }
                    for run in runs
                ]
        except Exception as e:
            print(f"履歴取得エラー: {e}")
            return []
