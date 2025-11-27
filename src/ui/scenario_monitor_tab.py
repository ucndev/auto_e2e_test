"""
Scenario Monitor Tab - シナリオベース監視のGradio UI
"""

import gradio as gr
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any

from src.scenario_monitor.scenario_monitor import ScenarioMonitor
from src.scenario_monitor.models import (
    Granularity,
    ExecutionMode,
    MonitorReport,
    Scenario,
)
from src.llm.client import get_available_models


class ScenarioMonitorTab:
    """シナリオベース監視タブ"""

    def __init__(self):
        self.monitor: Optional[ScenarioMonitor] = None
        self.last_report: Optional[MonitorReport] = None
        self.proposed_scenarios: List[Scenario] = []

    def _get_monitor(self, model: str, headless: bool = True) -> ScenarioMonitor:
        """モニターインスタンスを取得（モデル変更時に再作成）"""
        if self.monitor is None or self.monitor.model != model:
            self.monitor = ScenarioMonitor(model=model, headless=headless)
        return self.monitor

    def _get_model_choices(self) -> List[str]:
        """利用可能なモデルの選択肢を生成"""
        models = get_available_models()
        choices = []
        for provider, model_list in models.items():
            for model in model_list:
                choices.append(f"{model} ({provider})")
        return choices

    def _parse_model_choice(self, choice: str) -> str:
        """選択肢からモデル名を抽出"""
        if " (" in choice:
            return choice.split(" (")[0]
        return choice

    def run_scenario_monitor(
        self,
        site_url: str,
        site_name: str,
        model_choice: str,
        mode: str,
        granularity: str,
        username: str,
        password: str,
        headless: bool,
    ) -> str:
        """シナリオ監視を実行"""
        if not site_url:
            return "サイトURLを入力してください"

        model = self._parse_model_choice(model_choice)
        monitor = self._get_monitor(model, headless)

        # 認証情報
        credentials = None
        if username and password:
            credentials = {"username": username, "password": password}

        # 実行モード
        exec_mode = ExecutionMode(mode)
        gran = Granularity(granularity)

        try:
            # 同期実行
            report = monitor.run_sync(
                site_url=site_url,
                site_name=site_name if site_name else None,
                mode=exec_mode,
                granularity=gran,
                credentials=credentials,
            )

            self.last_report = report
            self.proposed_scenarios = report.proposed_scenarios

            return self._format_report(report)

        except Exception as e:
            return f"## エラー\n\n実行中にエラーが発生しました:\n```\n{str(e)}\n```"

    def _format_report(self, report: MonitorReport) -> str:
        """レポートをMarkdown形式に変換"""
        status_icon = "v" if report.overall_success else "x"
        status_text = "成功" if report.overall_success else "失敗"

        md = f"""## 監視結果: {status_text}

### 基本情報
- **サイト**: {report.site_name} ({report.site_url})
- **実行モード**: {report.execution_mode.value}
- **粒度**: {report.granularity.value}
- **使用モデル**: {report.llm_model}
- **実行時間**: {report.total_duration_seconds:.1f}秒

### 結果サマリー
- **シナリオ合計**: {report.total_scenarios}
- **成功**: {report.passed_scenarios}
- **失敗**: {report.failed_scenarios}
"""

        # ログイン結果
        if report.login_success is not None:
            login_status = "成功" if report.login_success else f"失敗 ({report.login_error})"
            md += f"- **ログイン**: {login_status}\n"

        # 各シナリオの結果
        if report.scenario_results:
            md += "\n### シナリオ詳細\n\n"
            for i, result in enumerate(report.scenario_results, 1):
                result_icon = "v" if result.success else "x"
                new_badge = " [NEW]" if result.is_new_discovery else ""
                md += f"#### {i}. {result.scenario_name}{new_badge}\n"
                md += f"- 結果: {'成功' if result.success else '失敗'}\n"
                md += f"- ステップ: {result.passed_steps}/{len(result.steps)} 成功\n"
                md += f"- 時間: {result.total_duration_seconds:.1f}秒\n"

                if result.error_summary:
                    md += f"- エラー: {result.error_summary}\n"

                # ステップ詳細
                md += "\n**実行ステップ:**\n"
                for step in result.steps:
                    step_icon = "v" if step.success else "x"
                    md += f"  - [{step_icon}] {step.action}\n"
                    if not step.success and step.error_message:
                        md += f"    - エラー: {step.error_message}\n"

                md += "\n"

        # 新規提案シナリオ
        if report.proposed_scenarios:
            md += "\n### 保存提案シナリオ\n\n"
            md += "以下のシナリオが発見されました。「シナリオを承認」ボタンで保存できます。\n\n"
            for i, scenario in enumerate(report.proposed_scenarios, 1):
                md += f"**{i}. {scenario.name}**\n"
                md += f"- 説明: {scenario.description}\n"
                md += f"- 粒度: {scenario.granularity.value}\n"
                md += "- ステップ:\n"
                for step in scenario.steps:
                    md += f"  - {step.action} -> {step.expected}\n"
                md += "\n"

        return md

    def approve_scenarios(
        self,
        site_url: str,
        model_choice: str,
        selected_indices: str,
        granularity_override: str,
    ) -> str:
        """提案シナリオを承認"""
        if not self.last_report or not self.proposed_scenarios:
            return "承認するシナリオがありません。まず監視を実行してください。"

        model = self._parse_model_choice(model_choice)
        monitor = self._get_monitor(model)

        # インデックスを解析
        try:
            if selected_indices.strip().lower() == "all":
                indices = list(range(len(self.proposed_scenarios)))
            else:
                indices = [int(i.strip()) - 1 for i in selected_indices.split(",")]
        except ValueError:
            return "インデックスの形式が不正です。カンマ区切りの数字または'all'を入力してください。"

        # 選択されたシナリオのIDを取得
        scenario_ids = []
        for i in indices:
            if 0 <= i < len(self.proposed_scenarios):
                scenario_ids.append(self.proposed_scenarios[i].id)

        if not scenario_ids:
            return "有効なシナリオが選択されていません。"

        # 粒度上書き
        gran_override = None
        if granularity_override and granularity_override != "default":
            gran_override = Granularity(granularity_override)

        # 承認
        site_id = monitor.store._url_to_site_id(site_url)
        count = monitor.approve_scenarios(
            site_id,
            scenario_ids,
            self.proposed_scenarios,
            gran_override,
        )

        # 承認済みをクリア
        self.proposed_scenarios = []

        return f"## シナリオ承認完了\n\n{count}件のシナリオをYAMLに保存しました。\n次回の監視から使用されます。"

    def get_site_info(self, site_url: str, model_choice: str) -> str:
        """サイト情報を取得"""
        if not site_url:
            return "サイトURLを入力してください"

        model = self._parse_model_choice(model_choice)
        monitor = self._get_monitor(model)

        config = monitor.get_site_config(site_url)
        if not config:
            return f"## 新規サイト\n\nこのサイト ({site_url}) は初めての監視です。\n探索モードで実行すると、自動的にシナリオが生成されます。"

        md = f"""## サイト情報

- **サイトID**: {config.site_id}
- **名前**: {config.name}
- **URL**: {config.url}
- **最終分析**: {config.last_analyzed or '未分析'}
- **登録シナリオ数**: {len(config.scenarios)}

### 登録済みシナリオ
"""

        if config.scenarios:
            for i, scenario in enumerate(config.scenarios, 1):
                status = "有効" if scenario.enabled else "無効"
                last_run = ""
                if scenario.last_run:
                    last_result = "成功" if scenario.last_run.success else "失敗"
                    last_run = f" (最終実行: {last_result})"
                md += f"{i}. **{scenario.name}** [{status}]{last_run}\n"
                md += f"   - 粒度: {scenario.granularity.value}\n"
                md += f"   - ステップ数: {len(scenario.steps)}\n"
        else:
            md += "登録済みシナリオはありません。探索モードで実行してください。\n"

        return md

    def get_recent_history(self, model_choice: str, limit: int = 10) -> str:
        """最近の実行履歴を取得"""
        model = self._parse_model_choice(model_choice)
        monitor = self._get_monitor(model)

        runs = monitor.get_recent_runs(limit=limit)

        if not runs:
            return "実行履歴がありません"

        md = "## 最近の実行履歴\n\n"
        md += "| 日時 | サイト | モード | 結果 | 時間 |\n"
        md += "|------|--------|--------|------|------|\n"

        for run in runs:
            success_rate = f"{run['passed_scenarios']}/{run['total_scenarios']}"
            status = "成功" if run['passed_scenarios'] == run['total_scenarios'] else "失敗あり"
            created = run.get('created_at', '')[:16] if run.get('created_at') else ''
            md += f"| {created} | {run['site_name']} | {run['execution_mode']} | {success_rate} ({status}) | {run['total_duration_seconds']}s |\n"

        return md

    def create_tab(self):
        """Gradio タブを作成"""
        with gr.Tab("シナリオ監視"):
            gr.Markdown("## シナリオベースのサイト監視")
            gr.Markdown("LLMがサイトを探索し、ユーザーフローを自動生成・実行します。")

            with gr.Row():
                with gr.Column(scale=2):
                    # 基本設定
                    site_url = gr.Textbox(
                        label="サイトURL",
                        placeholder="https://example.com",
                    )
                    site_name = gr.Textbox(
                        label="サイト名（省略可）",
                        placeholder="Example Site",
                    )

                    # モデル選択
                    model_choice = gr.Dropdown(
                        choices=self._get_model_choices(),
                        label="LLMモデル",
                        value=self._get_model_choices()[0] if self._get_model_choices() else "gpt-5.1 (openai)",
                    )

                    with gr.Row():
                        mode = gr.Dropdown(
                            choices=[
                                ("ハイブリッド（推奨）", "hybrid"),
                                ("探索のみ", "explore"),
                                ("定義済みのみ", "defined"),
                            ],
                            label="実行モード",
                            value="hybrid",
                        )
                        granularity = gr.Dropdown(
                            choices=[
                                ("詳細", "detailed"),
                                ("サラッと", "quick"),
                            ],
                            label="粒度",
                            value="detailed",
                        )

                with gr.Column(scale=1):
                    # 認証情報
                    gr.Markdown("### ログイン情報（任意）")
                    username = gr.Textbox(
                        label="ユーザー名/メール",
                        placeholder="user@example.com",
                    )
                    password = gr.Textbox(
                        label="パスワード",
                        type="password",
                    )
                    headless = gr.Checkbox(
                        label="ヘッドレスモード",
                        value=True,
                        info="チェックを外すとブラウザが表示されます",
                    )

            # 実行ボタン
            with gr.Row():
                check_btn = gr.Button("サイト情報を確認", variant="secondary")
                run_btn = gr.Button("監視を実行", variant="primary")

            # 出力エリア
            site_info_output = gr.Markdown()
            result_output = gr.Markdown()

            # シナリオ承認セクション
            with gr.Accordion("シナリオ承認", open=False):
                gr.Markdown("監視で発見された新しいシナリオを保存できます")
                with gr.Row():
                    approve_indices = gr.Textbox(
                        label="承認するシナリオ（番号をカンマ区切り、または'all'）",
                        placeholder="1, 2, 3 または all",
                        value="all",
                    )
                    approve_granularity = gr.Dropdown(
                        choices=[
                            ("デフォルト（変更なし）", "default"),
                            ("詳細", "detailed"),
                            ("サラッと", "quick"),
                        ],
                        label="粒度を上書き",
                        value="default",
                    )
                approve_btn = gr.Button("シナリオを承認して保存", variant="secondary")
                approve_output = gr.Markdown()

            # 履歴セクション
            with gr.Accordion("実行履歴", open=False):
                history_btn = gr.Button("履歴を表示", variant="secondary")
                history_output = gr.Markdown()

            # イベントハンドラ
            check_btn.click(
                fn=self.get_site_info,
                inputs=[site_url, model_choice],
                outputs=site_info_output,
            )

            run_btn.click(
                fn=self.run_scenario_monitor,
                inputs=[
                    site_url,
                    site_name,
                    model_choice,
                    mode,
                    granularity,
                    username,
                    password,
                    headless,
                ],
                outputs=result_output,
                show_progress="full",
            )

            approve_btn.click(
                fn=self.approve_scenarios,
                inputs=[site_url, model_choice, approve_indices, approve_granularity],
                outputs=approve_output,
            )

            history_btn.click(
                fn=self.get_recent_history,
                inputs=[model_choice],
                outputs=history_output,
            )
