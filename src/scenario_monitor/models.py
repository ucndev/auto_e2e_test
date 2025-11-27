"""
Scenario Monitor Data Models
シナリオベース監視のデータモデル定義
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid


class Granularity(str, Enum):
    """監視の粒度"""
    QUICK = "quick"      # サラッと確認（主要導線のみ）
    DETAILED = "detailed"  # 詳細確認（エッジケースも含む）


class ExecutionMode(str, Enum):
    """実行モード"""
    EXPLORE = "explore"   # LLM任せで自由に探索
    DEFINED = "defined"   # YAML定義済みシナリオのみ
    HYBRID = "hybrid"     # 定義済み + 探索


class ScenarioPriority(str, Enum):
    """シナリオの優先度"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ScenarioSource(str, Enum):
    """シナリオの追加元"""
    AUTO = "auto"      # LLMが自動生成
    USER = "user"      # ユーザーが手動追加
    APPROVED = "approved"  # LLM提案をユーザーが承認


@dataclass
class ScenarioStep:
    """シナリオの1ステップ"""
    action: str           # 実行するアクションの説明
    expected: str         # 期待される結果
    selector_hint: Optional[str] = None  # 操作対象のセレクタヒント（オプション）

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "action": self.action,
            "expected": self.expected,
        }
        if self.selector_hint:
            result["selector_hint"] = self.selector_hint
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScenarioStep":
        return cls(
            action=data["action"],
            expected=data["expected"],
            selector_hint=data.get("selector_hint"),
        )


@dataclass
class LastRunInfo:
    """最終実行情報"""
    timestamp: str
    success: bool
    duration_seconds: float
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "timestamp": self.timestamp,
            "success": self.success,
            "duration_seconds": self.duration_seconds,
        }
        if self.error_message:
            result["error_message"] = self.error_message
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LastRunInfo":
        return cls(
            timestamp=data["timestamp"],
            success=data["success"],
            duration_seconds=data["duration_seconds"],
            error_message=data.get("error_message"),
        )


@dataclass
class Scenario:
    """監視シナリオ"""
    id: str
    name: str
    description: str
    steps: List[ScenarioStep]
    granularity: Granularity = Granularity.DETAILED
    priority: ScenarioPriority = ScenarioPriority.MEDIUM
    added_at: str = field(default_factory=lambda: datetime.now().isoformat())
    added_by: ScenarioSource = ScenarioSource.AUTO
    enabled: bool = True
    last_run: Optional[LastRunInfo] = None
    tags: List[str] = field(default_factory=list)

    @staticmethod
    def generate_id() -> str:
        """ユニークなシナリオIDを生成"""
        return f"scenario_{uuid.uuid4().hex[:8]}"

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "steps": [step.to_dict() for step in self.steps],
            "granularity": self.granularity.value,
            "priority": self.priority.value,
            "added_at": self.added_at,
            "added_by": self.added_by.value,
            "enabled": self.enabled,
        }
        if self.last_run:
            result["last_run"] = self.last_run.to_dict()
        if self.tags:
            result["tags"] = self.tags
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Scenario":
        last_run = None
        if "last_run" in data and data["last_run"]:
            last_run = LastRunInfo.from_dict(data["last_run"])

        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            steps=[ScenarioStep.from_dict(s) for s in data["steps"]],
            granularity=Granularity(data.get("granularity", "detailed")),
            priority=ScenarioPriority(data.get("priority", "medium")),
            added_at=data.get("added_at", datetime.now().isoformat()),
            added_by=ScenarioSource(data.get("added_by", "auto")),
            enabled=data.get("enabled", True),
            last_run=last_run,
            tags=data.get("tags", []),
        )


@dataclass
class LoginConfig:
    """ログイン設定"""
    required: bool = False
    url: Optional[str] = None
    username_selector: Optional[str] = None
    password_selector: Optional[str] = None
    submit_selector: Optional[str] = None
    success_indicator: Optional[str] = None  # ログイン成功を示す要素
    username: Optional[str] = None  # 実際の認証情報は別管理推奨
    password: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {"required": self.required}
        if self.url:
            result["url"] = self.url
        if self.username_selector:
            result["username_selector"] = self.username_selector
        if self.password_selector:
            result["password_selector"] = self.password_selector
        if self.submit_selector:
            result["submit_selector"] = self.submit_selector
        if self.success_indicator:
            result["success_indicator"] = self.success_indicator
        # 認証情報はYAMLに保存しない（SiteConfigManagerから取得）
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LoginConfig":
        return cls(
            required=data.get("required", False),
            url=data.get("url"),
            username_selector=data.get("username_selector"),
            password_selector=data.get("password_selector"),
            submit_selector=data.get("submit_selector"),
            success_indicator=data.get("success_indicator"),
        )


@dataclass
class MonitoringOptions:
    """監視オプション"""
    default_granularity: Granularity = Granularity.DETAILED
    max_scenarios_per_run: int = 5
    exploration_enabled: bool = True
    max_exploration_scenarios: int = 3
    screenshot_on_error: bool = True
    timeout_seconds: int = 60

    def to_dict(self) -> Dict[str, Any]:
        return {
            "default_granularity": self.default_granularity.value,
            "max_scenarios_per_run": self.max_scenarios_per_run,
            "exploration_enabled": self.exploration_enabled,
            "max_exploration_scenarios": self.max_exploration_scenarios,
            "screenshot_on_error": self.screenshot_on_error,
            "timeout_seconds": self.timeout_seconds,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MonitoringOptions":
        return cls(
            default_granularity=Granularity(data.get("default_granularity", "detailed")),
            max_scenarios_per_run=data.get("max_scenarios_per_run", 5),
            exploration_enabled=data.get("exploration_enabled", True),
            max_exploration_scenarios=data.get("max_exploration_scenarios", 3),
            screenshot_on_error=data.get("screenshot_on_error", True),
            timeout_seconds=data.get("timeout_seconds", 60),
        )


@dataclass
class SiteScenarioConfig:
    """サイトのシナリオ設定（YAMLに保存される内容）"""
    site_id: str
    url: str
    name: str
    login: LoginConfig = field(default_factory=LoginConfig)
    scenarios: List[Scenario] = field(default_factory=list)
    monitoring_options: MonitoringOptions = field(default_factory=MonitoringOptions)
    last_analyzed: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "site": {
                "id": self.site_id,
                "url": self.url,
                "name": self.name,
                "last_analyzed": self.last_analyzed,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
            },
            "login": self.login.to_dict(),
            "scenarios": [s.to_dict() for s in self.scenarios],
            "monitoring_options": self.monitoring_options.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SiteScenarioConfig":
        site_data = data.get("site", {})
        return cls(
            site_id=site_data.get("id", ""),
            url=site_data.get("url", ""),
            name=site_data.get("name", ""),
            login=LoginConfig.from_dict(data.get("login", {})),
            scenarios=[Scenario.from_dict(s) for s in data.get("scenarios", [])],
            monitoring_options=MonitoringOptions.from_dict(data.get("monitoring_options", {})),
            last_analyzed=site_data.get("last_analyzed"),
            created_at=site_data.get("created_at", datetime.now().isoformat()),
            updated_at=site_data.get("updated_at", datetime.now().isoformat()),
        )

    def get_enabled_scenarios(self, granularity: Optional[Granularity] = None) -> List[Scenario]:
        """有効なシナリオを取得"""
        scenarios = [s for s in self.scenarios if s.enabled]
        if granularity:
            scenarios = [s for s in scenarios if s.granularity == granularity]
        return scenarios

    def add_scenario(self, scenario: Scenario) -> None:
        """シナリオを追加"""
        self.scenarios.append(scenario)
        self.updated_at = datetime.now().isoformat()

    def update_scenario_last_run(self, scenario_id: str, last_run: LastRunInfo) -> None:
        """シナリオの最終実行情報を更新"""
        for scenario in self.scenarios:
            if scenario.id == scenario_id:
                scenario.last_run = last_run
                self.updated_at = datetime.now().isoformat()
                break


# --- 実行結果モデル ---

@dataclass
class StepResult:
    """ステップの実行結果"""
    step_index: int
    action: str
    expected: str
    success: bool
    actual_result: str
    screenshot_path: Optional[str] = None
    error_message: Optional[str] = None
    duration_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "step_index": self.step_index,
            "action": self.action,
            "expected": self.expected,
            "success": self.success,
            "actual_result": self.actual_result,
            "duration_seconds": self.duration_seconds,
        }
        if self.screenshot_path:
            result["screenshot_path"] = self.screenshot_path
        if self.error_message:
            result["error_message"] = self.error_message
        return result


@dataclass
class ScenarioResult:
    """シナリオの実行結果"""
    scenario_id: str
    scenario_name: str
    success: bool
    steps: List[StepResult]
    total_duration_seconds: float
    started_at: str
    completed_at: str
    error_summary: Optional[str] = None
    is_new_discovery: bool = False  # 探索で新しく発見されたシナリオか

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "scenario_name": self.scenario_name,
            "success": self.success,
            "steps": [s.to_dict() for s in self.steps],
            "total_duration_seconds": self.total_duration_seconds,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error_summary": self.error_summary,
            "is_new_discovery": self.is_new_discovery,
        }

    @property
    def passed_steps(self) -> int:
        return sum(1 for s in self.steps if s.success)

    @property
    def failed_steps(self) -> int:
        return sum(1 for s in self.steps if not s.success)


@dataclass
class MonitorReport:
    """監視レポート"""
    site_id: str
    site_url: str
    site_name: str
    execution_mode: ExecutionMode
    granularity: Granularity
    started_at: str
    completed_at: str
    total_duration_seconds: float
    login_success: Optional[bool] = None
    login_error: Optional[str] = None
    scenario_results: List[ScenarioResult] = field(default_factory=list)
    proposed_scenarios: List[Scenario] = field(default_factory=list)  # 保存提案用
    llm_model: str = ""
    summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "site_id": self.site_id,
            "site_url": self.site_url,
            "site_name": self.site_name,
            "execution_mode": self.execution_mode.value,
            "granularity": self.granularity.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_duration_seconds": self.total_duration_seconds,
            "login_success": self.login_success,
            "login_error": self.login_error,
            "scenario_results": [r.to_dict() for r in self.scenario_results],
            "proposed_scenarios": [s.to_dict() for s in self.proposed_scenarios],
            "llm_model": self.llm_model,
            "summary": self.summary,
        }

    @property
    def total_scenarios(self) -> int:
        return len(self.scenario_results)

    @property
    def passed_scenarios(self) -> int:
        return sum(1 for r in self.scenario_results if r.success)

    @property
    def failed_scenarios(self) -> int:
        return sum(1 for r in self.scenario_results if not r.success)

    @property
    def overall_success(self) -> bool:
        """全体の成功判定（ログイン失敗 or いずれかのシナリオ失敗で失敗）"""
        if self.login_success is False:
            return False
        return all(r.success for r in self.scenario_results)

    def generate_summary(self) -> str:
        """サマリー文を生成"""
        status = "成功" if self.overall_success else "失敗"
        lines = [
            f"監視結果: {status}",
            f"サイト: {self.site_name} ({self.site_url})",
            f"実行モード: {self.execution_mode.value}",
            f"粒度: {self.granularity.value}",
            f"実行時間: {self.total_duration_seconds:.1f}秒",
            f"シナリオ: {self.passed_scenarios}/{self.total_scenarios} 成功",
        ]

        if self.login_success is not None:
            login_status = "成功" if self.login_success else f"失敗 ({self.login_error})"
            lines.append(f"ログイン: {login_status}")

        if self.failed_scenarios > 0:
            lines.append("\n失敗したシナリオ:")
            for r in self.scenario_results:
                if not r.success:
                    lines.append(f"  - {r.scenario_name}: {r.error_summary}")

        if self.proposed_scenarios:
            lines.append(f"\n新規発見シナリオ: {len(self.proposed_scenarios)}件（保存を提案）")

        return "\n".join(lines)
