"""
Browser Agent - browser-useを使用したサイト監視エージェント
"""
import asyncio
import os
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum

from dotenv import load_dotenv

load_dotenv()

# browser-use imports
from browser_use import Agent, Browser, BrowserProfile
from browser_use.agent.views import AgentHistoryList

# LLMプロバイダー対応
from src.llm.client import LLMProvider, get_provider_from_model, AVAILABLE_MODELS


class TaskType(str, Enum):
    """タスクタイプ"""
    EXPLORE = "explore"  # サイト探索
    MONITOR = "monitor"  # 監視チェック
    TEST = "test"  # 機能テスト
    LOGIN_CHECK = "login_check"  # ログイン確認


@dataclass
class AgentResult:
    """エージェント実行結果"""
    success: bool
    task_type: str
    site_url: str
    site_name: str
    duration_seconds: float
    steps_count: int
    final_result: Optional[str] = None
    visited_urls: List[str] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    extracted_content: List[str] = field(default_factory=list)
    action_history: List[Dict] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class SiteMonitorAgent:
    """サイト監視エージェント"""

    # ステップ数の制限
    DEFAULT_MAX_STEPS = 3
    MAX_ALLOWED_STEPS = 10

    def __init__(
        self,
        model: str = None,
        headless: bool = False,
        use_vision: bool = True,
        max_steps: int = None,
        screenshots_dir: str = "storage/screenshots",
    ):
        self.model = model or os.getenv("LLM_MODEL", os.getenv("OPENAI_MODEL", "gpt-4o"))
        self.provider = get_provider_from_model(self.model)
        self.headless = headless
        self.use_vision = use_vision
        # ステップ数を制限（デフォルト3、最大10）
        if max_steps is None:
            max_steps = self.DEFAULT_MAX_STEPS
        self.max_steps = min(max_steps, self.MAX_ALLOWED_STEPS)
        self.screenshots_dir = Path(screenshots_dir)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

        # ブラウザセッションディレクトリ
        self.sessions_dir = Path("storage/browser_sessions")
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

        # 結果保存ディレクトリ
        self.results_dir = Path("storage/agent_results")
        self.results_dir.mkdir(parents=True, exist_ok=True)

    def _create_llm(self):
        """LLMクライアントを作成（プロバイダーに応じて切り替え）"""
        if self.provider == LLMProvider.GEMINI:
            # langchain-google-genaiのChatGoogleGenerativeAIを使用
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(
                model=self.model,
                google_api_key=os.getenv("GOOGLE_API_KEY"),
            )
        else:
            # OpenAIの場合はlangchain-openaiを使用
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=self.model,
                api_key=os.getenv("OPENAI_API_KEY"),
            )

    @staticmethod
    def get_available_models() -> Dict[str, List[str]]:
        """利用可能なモデル一覧を取得"""
        return {provider.value: models for provider, models in AVAILABLE_MODELS.items()}

    def _create_browser_profile(
        self,
        site_id: Optional[str] = None,
        keep_alive: bool = False,
    ) -> BrowserProfile:
        """ブラウザプロファイルを作成"""
        profile_config = {
            "headless": self.headless,
            "keep_alive": keep_alive,
        }

        # サイト固有のセッションがある場合
        if site_id:
            session_dir = self.sessions_dir / site_id
            session_dir.mkdir(parents=True, exist_ok=True)
            profile_config["user_data_dir"] = str(session_dir)

        return BrowserProfile(**profile_config)

    def _build_task_prompt(
        self,
        task_type: TaskType,
        url: str,
        site_name: str,
        custom_instructions: Optional[str] = None,
        login_info: Optional[Dict] = None,
    ) -> str:
        """タスクプロンプトを構築（簡潔なプロンプトでタイムアウト回避）"""
        # 簡潔なプロンプト（タイムアウト防止）
        base_prompts = {
            TaskType.EXPLORE: f"""
{url} を探索。
1. トップページにアクセス
2. 主要リンクを1-2個クリックして確認
3. サイトの概要と主要機能を短く報告
""",
            TaskType.MONITOR: f"""
{url} の状態確認。
1. ページにアクセス
2. 正常に表示されるか確認
3. エラーがあれば報告
""",
            TaskType.TEST: f"""
{url} のテスト。
{custom_instructions or "主要機能を確認。"}
結果を短く報告。
""",
            TaskType.LOGIN_CHECK: f"""
{url} のログイン確認。
1. ログインページへ移動
2. 認証情報を入力してログイン
3. 成功/失敗を報告
""",
        }

        prompt = base_prompts.get(task_type, base_prompts[TaskType.MONITOR])

        # ログイン情報がある場合
        if login_info and task_type == TaskType.LOGIN_CHECK:
            login_url = login_info.get("login_url", url)
            username = login_info.get("username", "")
            password = login_info.get("password", "")
            username_selector = login_info.get("username_selector", "")
            password_selector = login_info.get("password_selector", "")
            submit_selector = login_info.get("submit_selector", "")

            prompt += f"""

ログイン情報:
- ログインURL: {login_url}
- ユーザー名: {username}
- パスワード: {password}
"""
            if username_selector:
                prompt += f"- ユーザー名フィールド: {username_selector}\n"
            if password_selector:
                prompt += f"- パスワードフィールド: {password_selector}\n"
            if submit_selector:
                prompt += f"- 送信ボタン: {submit_selector}\n"

        # カスタム指示
        if custom_instructions and task_type != TaskType.TEST:
            prompt += f"\n\n追加指示:\n{custom_instructions}"

        return prompt

    async def run_task(
        self,
        url: str,
        site_name: str,
        task_type: TaskType = TaskType.MONITOR,
        site_id: Optional[str] = None,
        custom_instructions: Optional[str] = None,
        login_info: Optional[Dict] = None,
        on_step: Optional[Callable[[int, str], None]] = None,
    ) -> AgentResult:
        """タスクを実行"""
        browser = None
        start_time = datetime.now()

        try:
            # ブラウザ設定
            browser_profile = self._create_browser_profile(site_id)
            browser = Browser(browser_profile=browser_profile)

            # LLM設定
            llm = self._create_llm()

            # タスクプロンプト構築
            task_prompt = self._build_task_prompt(
                task_type=task_type,
                url=url,
                site_name=site_name,
                custom_instructions=custom_instructions,
                login_info=login_info,
            )

            # エージェント作成
            agent = Agent(
                task=task_prompt,
                llm=llm,
                browser=browser,
                use_vision=self.use_vision,
                max_steps=self.max_steps,
            )

            # 実行
            history: AgentHistoryList = await agent.run()

            # 結果を構築
            duration = (datetime.now() - start_time).total_seconds()

            result = AgentResult(
                success=history.is_successful() if history.is_done() else False,
                task_type=task_type.value,
                site_url=url,
                site_name=site_name,
                duration_seconds=duration,
                steps_count=history.number_of_steps(),
                final_result=history.final_result(),
                visited_urls=history.urls() or [],
                screenshots=history.screenshot_paths() or [],
                errors=[e for e in (history.errors() or []) if e],
                extracted_content=history.extracted_content() or [],
                action_history=[
                    {
                        "action": a.get("action") if isinstance(a, dict) else str(a),
                    }
                    for a in (history.action_history() or [])
                ],
            )

            # 結果を保存
            self._save_result(result, site_id or "unknown")

            return result

        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            return AgentResult(
                success=False,
                task_type=task_type.value,
                site_url=url,
                site_name=site_name,
                duration_seconds=duration,
                steps_count=0,
                errors=[str(e)],
            )

        finally:
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass

    def _save_result(self, result: AgentResult, site_id: str) -> None:
        """結果を保存"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{site_id}_{result.task_type}_{timestamp}.json"
        filepath = self.results_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(asdict(result), f, ensure_ascii=False, indent=2)

    def run_sync(
        self,
        url: str,
        site_name: str,
        task_type: TaskType = TaskType.MONITOR,
        site_id: Optional[str] = None,
        custom_instructions: Optional[str] = None,
        login_info: Optional[Dict] = None,
    ) -> AgentResult:
        """同期的にタスクを実行"""
        return asyncio.run(
            self.run_task(
                url=url,
                site_name=site_name,
                task_type=task_type,
                site_id=site_id,
                custom_instructions=custom_instructions,
                login_info=login_info,
            )
        )


class SiteMonitorManager:
    """サイト監視マネージャー - サイト設定と連携"""

    def __init__(self):
        from src.browser_agent.site_config import SiteConfigManager

        self.site_config = SiteConfigManager()
        self.agent = SiteMonitorAgent()

        # スケジュール管理
        self.schedules_file = Path("storage/browser_agent/schedules.json")
        self.schedules_file.parent.mkdir(parents=True, exist_ok=True)

    def _load_schedules(self) -> Dict:
        """スケジュールを読み込み"""
        if not self.schedules_file.exists():
            return {}
        with open(self.schedules_file, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save_schedules(self, schedules: Dict) -> None:
        """スケジュールを保存"""
        with open(self.schedules_file, "w", encoding="utf-8") as f:
            json.dump(schedules, f, ensure_ascii=False, indent=2)

    def run_site_check(
        self,
        site_id: str,
        task_type: TaskType = TaskType.MONITOR,
        custom_instructions: Optional[str] = None,
    ) -> AgentResult:
        """サイトチェックを実行"""
        # サイト情報取得
        site = self.site_config.get_site(site_id)
        if not site:
            return AgentResult(
                success=False,
                task_type=task_type.value,
                site_url="",
                site_name="",
                duration_seconds=0,
                steps_count=0,
                errors=[f"Site {site_id} not found"],
            )

        # 認証情報取得
        login_info = None
        if site.auth_type != "none":
            credential = self.site_config.get_credential(site_id)
            if credential:
                login_info = {
                    "login_url": credential.login_url or site.url,
                    "username": credential.username,
                    "password": credential.password,
                    "username_selector": credential.username_selector,
                    "password_selector": credential.password_selector,
                    "submit_selector": credential.submit_selector,
                }

        # カスタム指示（サイトのtest_hintsを使用）
        instructions = custom_instructions or site.test_hints

        # 実行
        result = self.agent.run_sync(
            url=site.url,
            site_name=site.name,
            task_type=task_type,
            site_id=site_id,
            custom_instructions=instructions,
            login_info=login_info,
        )

        # 最終テスト日時を更新
        self.site_config.update_last_tested(site_id)

        return result

    def run_all_enabled_sites(
        self,
        task_type: TaskType = TaskType.MONITOR,
    ) -> List[AgentResult]:
        """有効な全サイトをチェック"""
        sites = self.site_config.list_sites(enabled_only=True)
        results = []

        for site in sites:
            result = self.run_site_check(site.id, task_type)
            results.append(result)

        return results

    def add_schedule(
        self,
        site_id: str,
        task_type: TaskType,
        interval_minutes: int,
        custom_instructions: Optional[str] = None,
    ) -> Dict:
        """スケジュールを追加"""
        schedules = self._load_schedules()

        schedule_id = f"sched_{site_id}_{len(schedules) + 1:03d}"
        schedule = {
            "id": schedule_id,
            "site_id": site_id,
            "task_type": task_type.value,
            "interval_minutes": interval_minutes,
            "custom_instructions": custom_instructions,
            "enabled": True,
            "last_run": None,
            "next_run": datetime.now().isoformat(),
            "created_at": datetime.now().isoformat(),
        }

        schedules[schedule_id] = schedule
        self._save_schedules(schedules)

        return schedule

    def get_schedules(self, site_id: Optional[str] = None) -> List[Dict]:
        """スケジュール一覧を取得"""
        schedules = self._load_schedules()
        result = []

        for schedule in schedules.values():
            if site_id and schedule.get("site_id") != site_id:
                continue
            result.append(schedule)

        return result

    def delete_schedule(self, schedule_id: str) -> bool:
        """スケジュールを削除"""
        schedules = self._load_schedules()
        if schedule_id in schedules:
            del schedules[schedule_id]
            self._save_schedules(schedules)
            return True
        return False

    def get_recent_results(self, site_id: Optional[str] = None, limit: int = 10) -> List[Dict]:
        """最近の結果を取得"""
        results_dir = Path("storage/agent_results")
        if not results_dir.exists():
            return []

        files = sorted(results_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)

        results = []
        for f in files[:limit * 3]:  # 余分に読み込んでフィルタ
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                    if site_id and not f.name.startswith(site_id):
                        continue
                    results.append(data)
                    if len(results) >= limit:
                        break
            except Exception:
                continue

        return results
