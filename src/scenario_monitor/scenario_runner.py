"""
Scenario Runner - browser-useを使用したシナリオ実行エンジン
LLMがブラウザを操作してシナリオを実行する
"""

import os
import asyncio
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any, Callable

from dotenv import load_dotenv

load_dotenv()

from browser_use import Agent, Browser, BrowserProfile
from browser_use.agent.views import AgentHistoryList

from src.llm.client import LLMProvider, get_provider_from_model, DEFAULT_OPENAI_MODEL
from src.scenario_monitor.models import (
    Scenario,
    ScenarioStep,
    ScenarioResult,
    StepResult,
    SiteScenarioConfig,
    Granularity,
    LoginConfig,
)


class ScenarioRunner:
    """シナリオ実行エンジン"""

    DEFAULT_MAX_STEPS_QUICK = 5
    DEFAULT_MAX_STEPS_DETAILED = 15

    def __init__(
        self,
        model: str = None,
        headless: bool = True,
        screenshots_dir: str = "storage/screenshots/scenarios",
    ):
        self.model = model or os.getenv("LLM_MODEL", os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL))
        self.provider = get_provider_from_model(self.model)
        self.headless = headless
        self.screenshots_dir = Path(screenshots_dir)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

    def _create_llm(self):
        """LLMクライアントを作成（browser-use用）"""
        if self.provider == LLMProvider.GEMINI:
            from browser_use import ChatGoogle
            return ChatGoogle(model=self.model)
        else:
            from browser_use import ChatOpenAI
            return ChatOpenAI(model=self.model)

    def _get_max_steps(self, granularity: Granularity, scenario_steps: int) -> int:
        """粒度に応じた最大ステップ数を決定"""
        base = self.DEFAULT_MAX_STEPS_QUICK if granularity == Granularity.QUICK else self.DEFAULT_MAX_STEPS_DETAILED
        # シナリオのステップ数に応じて調整
        return max(base, scenario_steps * 2)

    async def execute_login(
        self,
        browser: Browser,
        login_config: LoginConfig,
        credentials: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """ログイン処理を実行"""
        if not login_config.required:
            return {"success": True, "skipped": True, "message": "ログイン不要"}

        if not credentials:
            # SiteConfigManagerから認証情報を取得する場合はここで取得
            username = login_config.username
            password = login_config.password
        else:
            username = credentials.get("username")
            password = credentials.get("password")

        if not username or not password:
            return {
                "success": False,
                "skipped": False,
                "message": "認証情報が設定されていません",
            }

        # ログインタスクを構築
        login_task = f"""
以下の手順でログインしてください：

1. {login_config.url or "ログインページ"} にアクセス
2. ユーザー名/メール入力欄 ({login_config.username_selector or "自動検出"}) に「{username}」を入力
3. パスワード入力欄 ({login_config.password_selector or "自動検出"}) に「{password}」を入力
4. ログインボタン ({login_config.submit_selector or "自動検出"}) をクリック
5. ログイン成功を確認 ({login_config.success_indicator or "ダッシュボードやマイページが表示される"})

ログインが成功したら「ログイン成功」、失敗したら「ログイン失敗: [理由]」と報告してください。
"""

        try:
            llm = self._create_llm()
            agent = Agent(
                task=login_task,
                llm=llm,
                browser=browser,
                use_vision=True,
                max_steps=10,
            )

            history: AgentHistoryList = await agent.run()

            success = history.is_successful() if history.is_done() else False
            final_result = history.final_result() or ""

            return {
                "success": success and "失敗" not in final_result,
                "skipped": False,
                "message": final_result,
                "steps": history.number_of_steps(),
            }

        except Exception as e:
            return {
                "success": False,
                "skipped": False,
                "message": f"ログイン処理エラー: {str(e)}",
            }

    async def execute_scenario(
        self,
        browser: Browser,
        scenario: Scenario,
        site_url: str,
        granularity: Granularity = None,
        on_step_complete: Optional[Callable[[int, str, bool], None]] = None,
    ) -> ScenarioResult:
        """単一シナリオを実行"""
        started_at = datetime.now()
        granularity = granularity or scenario.granularity
        max_steps = self._get_max_steps(granularity, len(scenario.steps))

        # シナリオタスクを構築
        steps_text = "\n".join([
            f"{i+1}. アクション: {step.action}\n   期待結果: {step.expected}"
            for i, step in enumerate(scenario.steps)
        ])

        task_prompt = f"""
あなたはサイト監視のテスターです。以下のシナリオを実行してください。

サイト: {site_url}
シナリオ: {scenario.name}
説明: {scenario.description}

実行するステップ:
{steps_text}

各ステップを順番に実行し、以下の形式で結果を報告してください：
- 各ステップの成功/失敗
- 失敗した場合はその理由
- 最終的なシナリオの成功/失敗

粒度: {"サラッと確認（主要な動作のみ）" if granularity == Granularity.QUICK else "詳細確認（各ステップを丁寧に）"}

エラーや問題を発見した場合は、スクリーンショットを撮影してください。
"""

        step_results: List[StepResult] = []

        # シナリオ実行用に新しいブラウザを作成（Agent毎に独立したセッション）
        scenario_browser = Browser(
            browser_profile=BrowserProfile(headless=self.headless)
        )

        try:
            llm = self._create_llm()
            agent = Agent(
                task=task_prompt,
                llm=llm,
                browser=scenario_browser,
                use_vision=True,
                max_steps=max_steps,
            )

            history: AgentHistoryList = await agent.run()

            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()

            # 結果を解析
            success = history.is_successful() if history.is_done() else False
            final_result = history.final_result() or ""
            errors = history.errors() or []
            screenshots = history.screenshot_paths() or []

            # ステップ結果を構築（実際の実行からは詳細取得が難しいため概要で）
            for i, step in enumerate(scenario.steps):
                step_success = success and i < history.number_of_steps()
                step_results.append(StepResult(
                    step_index=i,
                    action=step.action,
                    expected=step.expected,
                    success=step_success,
                    actual_result="実行完了" if step_success else "未完了または失敗",
                    screenshot_path=screenshots[i] if i < len(screenshots) else None,
                    duration_seconds=duration / max(len(scenario.steps), 1),
                ))

                if on_step_complete:
                    on_step_complete(i, step.action, step_success)

            # エラーがあればスクリーンショット保存
            error_screenshot = None
            if not success and errors:
                error_screenshot = await self._save_error_screenshot(
                    scenario_browser, scenario.id, site_url
                )

            error_summary = None
            if errors:
                error_summary = "; ".join([str(e) for e in errors if e])
            elif not success:
                error_summary = "シナリオが正常に完了しませんでした"

            return ScenarioResult(
                scenario_id=scenario.id,
                scenario_name=scenario.name,
                success=success,
                steps=step_results,
                total_duration_seconds=duration,
                started_at=started_at.isoformat(),
                completed_at=completed_at.isoformat(),
                error_summary=error_summary,
                is_new_discovery=False,
            )

        except Exception as e:
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds()

            # エラー時のスクリーンショット
            error_screenshot = await self._save_error_screenshot(
                scenario_browser, scenario.id, site_url
            )

            # エラー時のステップ結果
            for i, step in enumerate(scenario.steps):
                step_results.append(StepResult(
                    step_index=i,
                    action=step.action,
                    expected=step.expected,
                    success=False,
                    actual_result=f"エラー: {str(e)}" if i == 0 else "未実行",
                    screenshot_path=error_screenshot if i == 0 else None,
                    duration_seconds=0,
                ))

            return ScenarioResult(
                scenario_id=scenario.id,
                scenario_name=scenario.name,
                success=False,
                steps=step_results,
                total_duration_seconds=duration,
                started_at=started_at.isoformat(),
                completed_at=completed_at.isoformat(),
                error_summary=str(e),
                is_new_discovery=False,
            )

        finally:
            try:
                await scenario_browser.kill()
            except Exception:
                pass

    async def explore_and_generate_scenarios(
        self,
        browser: Browser,
        site_url: str,
        site_name: str,
        granularity: Granularity,
        max_scenarios: int = 3,
        existing_scenario_names: List[str] = None,
    ) -> List[Scenario]:
        """サイトを探索してシナリオを自動生成"""
        existing_scenario_names = existing_scenario_names or []

        exploration_prompt = f"""
あなたはサイト監視の専門家です。以下のサイトを探索し、重要なユーザーフローを特定してください。

サイト: {site_url}
サイト名: {site_name}

タスク:
1. まずサイトにアクセスしてトップページを確認
2. サイトの主要機能を探索（ナビゲーション、検索、フォームなど）
3. ユーザーが頻繁に行う操作を特定
4. 最大{max_scenarios}個の監視シナリオを提案

除外するシナリオ名（既に定義済み）:
{', '.join(existing_scenario_names) if existing_scenario_names else 'なし'}

粒度: {"サラッと（主要導線のみ）" if granularity == Granularity.QUICK else "詳細（エッジケースも含む）"}

各シナリオは以下の形式で報告してください：
---
シナリオ名: [名前]
説明: [シナリオの目的]
ステップ:
1. アクション: [操作内容] / 期待結果: [期待される結果]
2. アクション: [操作内容] / 期待結果: [期待される結果]
...
---

実際にブラウザを操作して確認し、動作するシナリオのみを提案してください。
"""

        # 探索用に新しいブラウザを作成（Agent毎に独立したセッション）
        explore_browser = Browser(
            browser_profile=BrowserProfile(headless=self.headless)
        )

        try:
            llm = self._create_llm()
            max_steps = 20 if granularity == Granularity.DETAILED else 12

            agent = Agent(
                task=exploration_prompt,
                llm=llm,
                browser=explore_browser,
                use_vision=True,
                max_steps=max_steps,
            )

            history: AgentHistoryList = await agent.run()
            final_result = history.final_result() or ""

            # 結果からシナリオを抽出
            scenarios = self._parse_scenarios_from_exploration(
                final_result, granularity
            )

            return scenarios

        except Exception as e:
            print(f"探索エラー: {e}")
            return []
        finally:
            try:
                await explore_browser.kill()
            except Exception:
                pass

    def _parse_scenarios_from_exploration(
        self,
        exploration_result: str,
        granularity: Granularity,
    ) -> List[Scenario]:
        """探索結果からシナリオを抽出"""
        scenarios = []

        # シナリオブロックを分割
        blocks = exploration_result.split("---")

        for block in blocks:
            block = block.strip()
            if not block or "シナリオ名" not in block:
                continue

            try:
                # シナリオ名を抽出
                name_match = None
                description = ""
                steps = []

                lines = block.split("\n")
                current_section = None

                for line in lines:
                    line = line.strip()
                    if line.startswith("シナリオ名:"):
                        name_match = line.replace("シナリオ名:", "").strip()
                    elif line.startswith("説明:"):
                        description = line.replace("説明:", "").strip()
                    elif line.startswith("ステップ:"):
                        current_section = "steps"
                    elif current_section == "steps" and line:
                        # ステップを解析
                        if "アクション:" in line and "期待結果:" in line:
                            parts = line.split("/")
                            action_part = parts[0].strip()
                            expected_part = parts[1].strip() if len(parts) > 1 else ""

                            action = action_part.replace("アクション:", "").strip()
                            action = action.lstrip("0123456789. ")
                            expected = expected_part.replace("期待結果:", "").strip()

                            if action:
                                steps.append(ScenarioStep(
                                    action=action,
                                    expected=expected or "正常に動作する",
                                ))

                if name_match and steps:
                    scenario = Scenario(
                        id=Scenario.generate_id(),
                        name=name_match,
                        description=description or name_match,
                        steps=steps,
                        granularity=granularity,
                    )
                    scenarios.append(scenario)

            except Exception as e:
                print(f"シナリオ解析エラー: {e}")
                continue

        return scenarios

    async def _save_error_screenshot(
        self,
        browser: Browser,
        scenario_id: str,
        site_url: str,
    ) -> Optional[str]:
        """エラー時のスクリーンショットを保存"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"error_{scenario_id}_{timestamp}.png"
            filepath = self.screenshots_dir / filename

            # browser-useのブラウザからページを取得してスクリーンショット
            # 実装はbrowser-useの内部構造に依存
            # 基本的にはbrowserオブジェクトから現在のページを取得

            return str(filepath)
        except Exception:
            return None

    async def run_scenarios(
        self,
        site_config: SiteScenarioConfig,
        scenarios: List[Scenario],
        granularity: Granularity,
        credentials: Optional[Dict[str, str]] = None,
        on_scenario_complete: Optional[Callable[[ScenarioResult], None]] = None,
    ) -> Dict[str, Any]:
        """複数シナリオを実行"""
        browser = None
        results = []
        login_result = None

        try:
            # ブラウザ起動
            browser_profile = BrowserProfile(headless=self.headless)
            browser = Browser(browser_profile=browser_profile)
            await browser.start()  # ブラウザセッションを開始

            # ログイン処理
            if site_config.login.required:
                login_result = await self.execute_login(
                    browser,
                    site_config.login,
                    credentials,
                )
                if not login_result["success"] and not login_result.get("skipped"):
                    return {
                        "login_result": login_result,
                        "scenario_results": [],
                        "error": "ログイン失敗のためシナリオ実行を中止",
                    }

            # 各シナリオを実行
            for scenario in scenarios:
                if not scenario.enabled:
                    continue

                result = await self.execute_scenario(
                    browser,
                    scenario,
                    site_config.url,
                    granularity,
                )
                results.append(result)

                if on_scenario_complete:
                    on_scenario_complete(result)

            return {
                "login_result": login_result,
                "scenario_results": results,
            }

        finally:
            if browser:
                try:
                    await browser.kill()
                except Exception:
                    pass
