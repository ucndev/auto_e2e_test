"""
Scenario Store - YAML読み書き管理
シナリオ設定の永続化を担当
"""

import os
import re
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse

from src.scenario_monitor.models import (
    SiteScenarioConfig,
    Scenario,
    LoginConfig,
    MonitoringOptions,
    LastRunInfo,
    Granularity,
    ScenarioSource,
)


class ScenarioStore:
    """シナリオ設定のYAML永続化"""

    def __init__(self, storage_dir: str = "storage/site_scenarios"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def _url_to_site_id(self, url: str) -> str:
        """URLからサイトIDを生成"""
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path
        # 特殊文字を置換
        site_id = re.sub(r"[^a-zA-Z0-9]", "_", domain)
        return site_id.lower().strip("_")

    def _get_config_path(self, site_id: str) -> Path:
        """設定ファイルのパスを取得"""
        return self.storage_dir / f"{site_id}.yaml"

    def exists(self, site_id: str) -> bool:
        """設定ファイルが存在するか"""
        return self._get_config_path(site_id).exists()

    def load(self, site_id: str) -> Optional[SiteScenarioConfig]:
        """設定を読み込み"""
        config_path = self._get_config_path(site_id)
        if not config_path.exists():
            return None

        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if not data:
            return None

        return SiteScenarioConfig.from_dict(data)

    def save(self, config: SiteScenarioConfig) -> None:
        """設定を保存"""
        config.updated_at = datetime.now().isoformat()
        config_path = self._get_config_path(config.site_id)

        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(
                config.to_dict(),
                f,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            )

    def load_or_create(
        self,
        url: str,
        name: Optional[str] = None,
        login_config: Optional[LoginConfig] = None,
    ) -> SiteScenarioConfig:
        """設定を読み込み、なければ新規作成"""
        site_id = self._url_to_site_id(url)
        config = self.load(site_id)

        if config:
            return config

        # 新規作成
        parsed = urlparse(url)
        site_name = name or parsed.netloc or "Unknown Site"

        config = SiteScenarioConfig(
            site_id=site_id,
            url=url,
            name=site_name,
            login=login_config or LoginConfig(),
            scenarios=[],
            monitoring_options=MonitoringOptions(),
        )
        self.save(config)
        return config

    def add_scenario(
        self,
        site_id: str,
        scenario: Scenario,
    ) -> bool:
        """シナリオを追加"""
        config = self.load(site_id)
        if not config:
            return False

        # 同名シナリオの重複チェック
        existing_names = [s.name for s in config.scenarios]
        if scenario.name in existing_names:
            # 名前を変更して追加
            scenario.name = f"{scenario.name} ({len(existing_names) + 1})"

        config.add_scenario(scenario)
        self.save(config)
        return True

    def update_scenario(
        self,
        site_id: str,
        scenario_id: str,
        updates: Dict[str, Any],
    ) -> bool:
        """シナリオを更新"""
        config = self.load(site_id)
        if not config:
            return False

        for scenario in config.scenarios:
            if scenario.id == scenario_id:
                if "name" in updates:
                    scenario.name = updates["name"]
                if "description" in updates:
                    scenario.description = updates["description"]
                if "granularity" in updates:
                    scenario.granularity = Granularity(updates["granularity"])
                if "enabled" in updates:
                    scenario.enabled = updates["enabled"]
                if "priority" in updates:
                    from src.scenario_monitor.models import ScenarioPriority
                    scenario.priority = ScenarioPriority(updates["priority"])

                self.save(config)
                return True

        return False

    def remove_scenario(self, site_id: str, scenario_id: str) -> bool:
        """シナリオを削除"""
        config = self.load(site_id)
        if not config:
            return False

        original_count = len(config.scenarios)
        config.scenarios = [s for s in config.scenarios if s.id != scenario_id]

        if len(config.scenarios) < original_count:
            self.save(config)
            return True

        return False

    def update_last_run(
        self,
        site_id: str,
        scenario_id: str,
        success: bool,
        duration_seconds: float,
        error_message: Optional[str] = None,
    ) -> bool:
        """シナリオの最終実行情報を更新"""
        config = self.load(site_id)
        if not config:
            return False

        last_run = LastRunInfo(
            timestamp=datetime.now().isoformat(),
            success=success,
            duration_seconds=duration_seconds,
            error_message=error_message,
        )
        config.update_scenario_last_run(scenario_id, last_run)
        self.save(config)
        return True

    def update_login_config(
        self,
        site_id: str,
        login_config: LoginConfig,
    ) -> bool:
        """ログイン設定を更新"""
        config = self.load(site_id)
        if not config:
            return False

        config.login = login_config
        self.save(config)
        return True

    def update_monitoring_options(
        self,
        site_id: str,
        options: MonitoringOptions,
    ) -> bool:
        """監視オプションを更新"""
        config = self.load(site_id)
        if not config:
            return False

        config.monitoring_options = options
        self.save(config)
        return True

    def mark_analyzed(self, site_id: str) -> bool:
        """分析完了をマーク"""
        config = self.load(site_id)
        if not config:
            return False

        config.last_analyzed = datetime.now().isoformat()
        self.save(config)
        return True

    def list_sites(self) -> List[Dict[str, Any]]:
        """全サイトの概要を取得"""
        sites = []
        for config_path in self.storage_dir.glob("*.yaml"):
            try:
                config = self.load(config_path.stem)
                if config:
                    sites.append({
                        "site_id": config.site_id,
                        "url": config.url,
                        "name": config.name,
                        "scenario_count": len(config.scenarios),
                        "last_analyzed": config.last_analyzed,
                        "updated_at": config.updated_at,
                    })
            except Exception:
                continue

        return sorted(sites, key=lambda x: x.get("updated_at", ""), reverse=True)

    def delete_site(self, site_id: str) -> bool:
        """サイト設定を削除"""
        config_path = self._get_config_path(site_id)
        if config_path.exists():
            config_path.unlink()
            return True
        return False

    def approve_proposed_scenarios(
        self,
        site_id: str,
        scenarios: List[Scenario],
        granularity_override: Optional[Granularity] = None,
    ) -> int:
        """提案されたシナリオを承認して保存"""
        config = self.load(site_id)
        if not config:
            return 0

        added_count = 0
        for scenario in scenarios:
            scenario.added_by = ScenarioSource.APPROVED
            scenario.added_at = datetime.now().isoformat()
            if granularity_override:
                scenario.granularity = granularity_override
            config.add_scenario(scenario)
            added_count += 1

        if added_count > 0:
            self.save(config)

        return added_count

    def get_scenario_by_id(self, site_id: str, scenario_id: str) -> Optional[Scenario]:
        """特定のシナリオを取得"""
        config = self.load(site_id)
        if not config:
            return None

        for scenario in config.scenarios:
            if scenario.id == scenario_id:
                return scenario
        return None


# LLMツール用のラッパー関数
def create_scenario_tools(store: ScenarioStore) -> List[Dict[str, Any]]:
    """LLMが使用するツール定義を生成"""
    return [
        {
            "type": "function",
            "function": {
                "name": "read_site_scenarios",
                "description": "サイトの定義済みシナリオを読み込む",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "site_id": {
                            "type": "string",
                            "description": "サイトID",
                        },
                    },
                    "required": ["site_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "save_new_scenario",
                "description": "発見した有用なシナリオをYAMLに保存する",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "site_id": {
                            "type": "string",
                            "description": "サイトID",
                        },
                        "name": {
                            "type": "string",
                            "description": "シナリオ名",
                        },
                        "description": {
                            "type": "string",
                            "description": "シナリオの説明",
                        },
                        "steps": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "action": {"type": "string"},
                                    "expected": {"type": "string"},
                                },
                                "required": ["action", "expected"],
                            },
                            "description": "実行ステップのリスト",
                        },
                        "granularity": {
                            "type": "string",
                            "enum": ["quick", "detailed"],
                            "description": "監視の粒度",
                        },
                    },
                    "required": ["site_id", "name", "description", "steps"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "update_login_config",
                "description": "サイトのログイン設定を更新する",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "site_id": {
                            "type": "string",
                            "description": "サイトID",
                        },
                        "required": {
                            "type": "boolean",
                            "description": "ログインが必要かどうか",
                        },
                        "login_url": {
                            "type": "string",
                            "description": "ログインページのURL",
                        },
                        "username_selector": {
                            "type": "string",
                            "description": "ユーザー名入力欄のセレクタ",
                        },
                        "password_selector": {
                            "type": "string",
                            "description": "パスワード入力欄のセレクタ",
                        },
                        "submit_selector": {
                            "type": "string",
                            "description": "送信ボタンのセレクタ",
                        },
                        "success_indicator": {
                            "type": "string",
                            "description": "ログイン成功を示す要素のセレクタ",
                        },
                    },
                    "required": ["site_id"],
                },
            },
        },
    ]
