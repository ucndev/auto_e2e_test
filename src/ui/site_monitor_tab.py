"""
Site Monitor Tab - サイト監視の統合UIタブ
browser-useを使用したLLM駆動の自律的サイト監視
"""
import gradio as gr
import json
import asyncio
from datetime import datetime
from typing import Optional, Tuple, Generator
from pathlib import Path

from src.browser_agent.site_config import SiteConfigManager, AuthType
from src.browser_agent.agent import SiteMonitorAgent, SiteMonitorManager, TaskType, AgentResult


class SiteMonitorTab:
    """サイト監視タブ"""

    def __init__(self):
        self.site_config = SiteConfigManager()
        self.manager = SiteMonitorManager()

    # =====================
    # サイト管理
    # =====================
    def get_sites_list(self) -> str:
        """登録サイト一覧を取得"""
        sites = self.site_config.list_sites()

        if not sites:
            return "## 登録サイトなし\n\nサイトを追加してください"

        output = f"## 登録サイト（{len(sites)}件）\n\n"
        output += "| ID | 名前 | URL | 認証 | 有効 | 最終テスト |\n"
        output += "|---|---|---|---|---|---|\n"

        for site in sites:
            auth_badge = "認証あり" if site.auth_type != "none" else "-"
            enabled_badge = "有効" if site.enabled else "無効"
            last_tested = site.last_tested[:10] if site.last_tested else "-"
            output += f"| {site.id[:8]}... | {site.name} | {site.url[:40]}... | {auth_badge} | {enabled_badge} | {last_tested} |\n"

        return output

    def get_sites_dropdown(self) -> list:
        """サイトドロップダウン用リストを取得"""
        sites = self.site_config.list_sites()
        return [(f"{s.name} ({s.url[:30]}...)", s.id) for s in sites]

    def add_site(
        self,
        name: str,
        url: str,
        auth_type: str,
        username: str,
        password: str,
        login_url: str,
        username_selector: str,
        password_selector: str,
        submit_selector: str,
        test_hints: str,
    ) -> Tuple[str, list]:
        """サイトを追加"""
        if not name or not url:
            return "名前とURLは必須です", self.get_sites_dropdown()

        try:
            # 認証情報
            credential = None
            if auth_type != "none":
                credential = {
                    "auth_type": auth_type,
                    "username": username,
                    "password": password,
                    "login_url": login_url or url,
                    "username_selector": username_selector,
                    "password_selector": password_selector,
                    "submit_selector": submit_selector,
                }

            site = self.site_config.add_site(
                name=name,
                url=url,
                auth_type=auth_type,
                credential=credential,
                test_hints=test_hints or None,
            )

            return f"サイト「{name}」を追加しました（ID: {site.id}）", self.get_sites_dropdown()

        except ValueError as e:
            return f"エラー: {str(e)}", self.get_sites_dropdown()

    def delete_site(self, site_id: str) -> Tuple[str, list]:
        """サイトを削除"""
        if not site_id:
            return "サイトを選択してください", self.get_sites_dropdown()

        site = self.site_config.get_site(site_id)
        if not site:
            return "サイトが見つかりません", self.get_sites_dropdown()

        self.site_config.delete_site(site_id)
        return f"サイト「{site.name}」を削除しました", self.get_sites_dropdown()

    def toggle_site(self, site_id: str) -> Tuple[str, list]:
        """サイトの有効/無効を切り替え"""
        if not site_id:
            return "サイトを選択してください", self.get_sites_dropdown()

        site = self.site_config.get_site(site_id)
        if not site:
            return "サイトが見つかりません", self.get_sites_dropdown()

        new_enabled = not site.enabled
        self.site_config.update_site(site_id, enabled=new_enabled)

        status = "有効" if new_enabled else "無効"
        return f"サイト「{site.name}」を{status}にしました", self.get_sites_dropdown()

    # =====================
    # タスク実行
    # =====================
    def run_task_streaming(
        self,
        site_id: str,
        task_type: str,
        custom_instructions: str,
        headless: bool,
        use_vision: bool,
        max_steps: int,
    ) -> Generator[str, None, None]:
        """タスクを実行（ストリーミング）"""
        if not site_id:
            yield "## エラー\n\nサイトを選択してください"
            return

        site = self.site_config.get_site(site_id)
        if not site:
            yield "## エラー\n\nサイトが見つかりません"
            return

        yield f"## 実行中...\n\n**サイト**: {site.name}\n**URL**: {site.url}\n**タスク**: {task_type}\n**最大ステップ数**: {int(max_steps)}\n\n処理中です。しばらくお待ちください..."

        try:
            # エージェント設定（ステップ数を制限）
            agent = SiteMonitorAgent(
                headless=headless,
                use_vision=use_vision,
                max_steps=int(max_steps),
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

            # タスクタイプ変換
            task_type_enum = TaskType(task_type)

            # 実行
            result = agent.run_sync(
                url=site.url,
                site_name=site.name,
                task_type=task_type_enum,
                site_id=site_id,
                custom_instructions=custom_instructions or site.test_hints,
                login_info=login_info,
            )

            # 最終テスト日時を更新
            self.site_config.update_last_tested(site_id)

            # 結果表示
            yield self._format_result(result)

        except Exception as e:
            yield f"## エラー\n\n```\n{str(e)}\n```"

    def _format_result(self, result: AgentResult) -> str:
        """結果をMarkdown形式にフォーマット"""
        status_emoji = "SUCCESS" if result.success else "FAILED"
        status_color = "green" if result.success else "red"

        output = f"## 実行結果: {status_emoji}\n\n"
        output += f"**サイト**: {result.site_name}\n"
        output += f"**URL**: {result.site_url}\n"
        output += f"**タスク**: {result.task_type}\n"
        output += f"**所要時間**: {result.duration_seconds:.1f}秒\n"
        output += f"**ステップ数**: {result.steps_count}\n\n"

        # 最終結果
        if result.final_result:
            output += "### 最終結果\n\n"
            output += f"{result.final_result}\n\n"

        # 訪問URL
        if result.visited_urls:
            output += "### 訪問したURL\n\n"
            for url in result.visited_urls[:10]:
                output += f"- {url}\n"
            if len(result.visited_urls) > 10:
                output += f"- ... 他 {len(result.visited_urls) - 10} 件\n"
            output += "\n"

        # エラー
        if result.errors:
            output += "### エラー\n\n"
            for error in result.errors:
                output += f"- {error}\n"
            output += "\n"

        # 抽出コンテンツ
        if result.extracted_content:
            output += "### 抽出されたコンテンツ\n\n"
            for content in result.extracted_content[:5]:
                if content:
                    output += f"- {content[:200]}...\n" if len(content) > 200 else f"- {content}\n"
            output += "\n"

        return output

    # =====================
    # 結果・履歴
    # =====================
    def get_recent_results(self, site_id: Optional[str] = None) -> str:
        """最近の結果を取得"""
        results = self.manager.get_recent_results(site_id, limit=20)

        if not results:
            return "## 実行履歴なし\n\nまだテストが実行されていません"

        output = "## 最近の実行結果\n\n"
        output += "| 日時 | サイト | タスク | 結果 | 所要時間 |\n"
        output += "|---|---|---|---|---|\n"

        for r in results:
            timestamp = r.get("timestamp", "")[:16].replace("T", " ")
            site_name = r.get("site_name", "-")[:20]
            task_type = r.get("task_type", "-")
            success = "SUCCESS" if r.get("success") else "FAILED"
            duration = f"{r.get('duration_seconds', 0):.1f}s"
            output += f"| {timestamp} | {site_name} | {task_type} | {success} | {duration} |\n"

        return output

    # =====================
    # スケジュール管理
    # =====================
    def get_schedules_list(self) -> str:
        """スケジュール一覧を取得"""
        schedules = self.manager.get_schedules()

        if not schedules:
            return "## スケジュールなし\n\n定期実行を追加してください"

        output = f"## 定期実行スケジュール（{len(schedules)}件）\n\n"
        output += "| ID | サイト | タスク | 間隔 | 有効 | 最終実行 |\n"
        output += "|---|---|---|---|---|---|\n"

        for s in schedules:
            site = self.site_config.get_site(s.get("site_id", ""))
            site_name = site.name if site else "-"
            interval = f"{s.get('interval_minutes', 0)}分"
            enabled = "有効" if s.get("enabled") else "無効"
            last_run = s.get("last_run", "-")
            if last_run and last_run != "-":
                last_run = last_run[:16].replace("T", " ")

            output += f"| {s.get('id', '-')[:12]} | {site_name} | {s.get('task_type', '-')} | {interval} | {enabled} | {last_run} |\n"

        return output

    def add_schedule(
        self,
        site_id: str,
        task_type: str,
        interval_type: str,
        custom_minutes: int,
        custom_instructions: str,
    ) -> Tuple[str, str]:
        """スケジュールを追加"""
        if not site_id:
            return "サイトを選択してください", self.get_schedules_list()

        # 間隔を分に変換
        interval_map = {
            "hourly": 60,
            "daily": 60 * 24,
            "weekly": 60 * 24 * 7,
            "custom": custom_minutes,
        }
        interval_minutes = interval_map.get(interval_type, 60)

        schedule = self.manager.add_schedule(
            site_id=site_id,
            task_type=TaskType(task_type),
            interval_minutes=interval_minutes,
            custom_instructions=custom_instructions or None,
        )

        return f"スケジュール「{schedule['id']}」を追加しました", self.get_schedules_list()

    def delete_schedule(self, schedule_id: str) -> Tuple[str, str]:
        """スケジュールを削除"""
        if not schedule_id:
            return "スケジュールIDを入力してください", self.get_schedules_list()

        if self.manager.delete_schedule(schedule_id):
            return f"スケジュール「{schedule_id}」を削除しました", self.get_schedules_list()
        else:
            return "スケジュールが見つかりません", self.get_schedules_list()

    # =====================
    # UIタブ作成
    # =====================
    def create_tab(self) -> gr.Tab:
        """タブを作成"""
        with gr.Tab("サイト監視") as tab:
            gr.Markdown("## LLM駆動サイト監視")
            gr.Markdown("browser-useを使用した自律的なサイト探索・監視・テスト")

            with gr.Tabs():
                # サブタブ1: タスク実行
                with gr.Tab("タスク実行"):
                    with gr.Row():
                        with gr.Column(scale=1):
                            site_selector = gr.Dropdown(
                                choices=self.get_sites_dropdown(),
                                label="サイトを選択",
                                interactive=True,
                            )
                            task_type_selector = gr.Dropdown(
                                choices=[
                                    ("監視チェック", "monitor"),
                                    ("サイト探索", "explore"),
                                    ("機能テスト", "test"),
                                    ("ログイン確認", "login_check"),
                                ],
                                label="タスクタイプ",
                                value="monitor",
                            )
                            custom_instructions = gr.Textbox(
                                label="追加指示（オプション）",
                                placeholder="特定の機能をテストしてください...",
                                lines=3,
                            )

                            max_steps_slider = gr.Slider(
                                minimum=1,
                                maximum=10,
                                value=3,
                                step=1,
                                label="最大ステップ数",
                                info="デフォルト3、最大10（多いとタイムアウトリスク増）",
                            )

                            with gr.Row():
                                headless_checkbox = gr.Checkbox(
                                    label="ヘッドレスモード",
                                    value=False,
                                    info="ブラウザを非表示で実行",
                                )
                                vision_checkbox = gr.Checkbox(
                                    label="Vision使用",
                                    value=True,
                                    info="スクリーンショットベースの判断",
                                )

                            run_btn = gr.Button("実行", variant="primary", size="lg")

                        with gr.Column(scale=2):
                            result_output = gr.Markdown(
                                value="サイトを選択して「実行」をクリックしてください",
                                label="実行結果",
                            )

                    run_btn.click(
                        fn=self.run_task_streaming,
                        inputs=[
                            site_selector,
                            task_type_selector,
                            custom_instructions,
                            headless_checkbox,
                            vision_checkbox,
                            max_steps_slider,
                        ],
                        outputs=result_output,
                        show_progress="full",
                    )

                # サブタブ2: サイト管理
                with gr.Tab("サイト管理"):
                    sites_list_output = gr.Markdown(value=self.get_sites_list())
                    refresh_sites_btn = gr.Button("一覧を更新", variant="secondary")
                    refresh_sites_btn.click(
                        fn=self.get_sites_list,
                        outputs=sites_list_output,
                    )

                    gr.Markdown("---")

                    with gr.Accordion("新しいサイトを追加", open=True):
                        with gr.Row():
                            with gr.Column():
                                new_name = gr.Textbox(label="サイト名", placeholder="My Website")
                                new_url = gr.Textbox(label="URL", placeholder="https://example.com")
                                new_auth_type = gr.Dropdown(
                                    choices=[
                                        ("認証なし", "none"),
                                        ("フォームログイン", "form_login"),
                                        ("Basic認証", "basic"),
                                        ("Bearer Token", "bearer"),
                                    ],
                                    label="認証タイプ",
                                    value="none",
                                )
                                new_test_hints = gr.Textbox(
                                    label="テスト観点（オプション）",
                                    placeholder="ログイン後にダッシュボードを確認...",
                                    lines=2,
                                )

                            with gr.Column():
                                new_username = gr.Textbox(label="ユーザー名", visible=True)
                                new_password = gr.Textbox(label="パスワード", type="password", visible=True)
                                new_login_url = gr.Textbox(label="ログインURL（オプション）", placeholder="https://example.com/login")
                                new_username_selector = gr.Textbox(label="ユーザー名セレクタ", placeholder="#username")
                                new_password_selector = gr.Textbox(label="パスワードセレクタ", placeholder="#password")
                                new_submit_selector = gr.Textbox(label="送信ボタンセレクタ", placeholder="button[type='submit']")

                        add_site_btn = gr.Button("サイトを追加", variant="primary")
                        add_site_output = gr.Markdown()

                        add_site_btn.click(
                            fn=self.add_site,
                            inputs=[
                                new_name, new_url, new_auth_type,
                                new_username, new_password, new_login_url,
                                new_username_selector, new_password_selector, new_submit_selector,
                                new_test_hints,
                            ],
                            outputs=[add_site_output, site_selector],
                        )

                    gr.Markdown("---")

                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("### サイト操作")
                            manage_site_selector = gr.Dropdown(
                                choices=self.get_sites_dropdown(),
                                label="サイトを選択",
                            )
                            with gr.Row():
                                toggle_btn = gr.Button("有効/無効切替")
                                delete_btn = gr.Button("削除", variant="stop")
                            manage_output = gr.Markdown()

                            toggle_btn.click(
                                fn=self.toggle_site,
                                inputs=[manage_site_selector],
                                outputs=[manage_output, site_selector],
                            )
                            delete_btn.click(
                                fn=self.delete_site,
                                inputs=[manage_site_selector],
                                outputs=[manage_output, site_selector],
                            )

                # サブタブ3: 実行履歴
                with gr.Tab("実行履歴"):
                    history_output = gr.Markdown(value=self.get_recent_results())
                    refresh_history_btn = gr.Button("履歴を更新", variant="secondary")
                    refresh_history_btn.click(
                        fn=self.get_recent_results,
                        outputs=history_output,
                    )

                # サブタブ4: 定期実行
                with gr.Tab("定期実行"):
                    schedules_output = gr.Markdown(value=self.get_schedules_list())
                    refresh_schedules_btn = gr.Button("一覧を更新", variant="secondary")
                    refresh_schedules_btn.click(
                        fn=self.get_schedules_list,
                        outputs=schedules_output,
                    )

                    gr.Markdown("---")

                    with gr.Accordion("新しいスケジュールを追加", open=True):
                        with gr.Row():
                            sched_site_selector = gr.Dropdown(
                                choices=self.get_sites_dropdown(),
                                label="サイト",
                            )
                            sched_task_type = gr.Dropdown(
                                choices=[
                                    ("監視チェック", "monitor"),
                                    ("サイト探索", "explore"),
                                    ("機能テスト", "test"),
                                ],
                                label="タスク",
                                value="monitor",
                            )
                            sched_interval = gr.Dropdown(
                                choices=[
                                    ("1時間ごと", "hourly"),
                                    ("1日ごと", "daily"),
                                    ("1週間ごと", "weekly"),
                                    ("カスタム", "custom"),
                                ],
                                label="実行間隔",
                                value="daily",
                            )
                            sched_custom_minutes = gr.Number(
                                label="カスタム間隔（分）",
                                value=60,
                                visible=True,
                            )

                        sched_instructions = gr.Textbox(
                            label="追加指示（オプション）",
                            lines=2,
                        )

                        add_sched_btn = gr.Button("スケジュールを追加", variant="primary")
                        add_sched_output = gr.Markdown()

                        add_sched_btn.click(
                            fn=self.add_schedule,
                            inputs=[
                                sched_site_selector,
                                sched_task_type,
                                sched_interval,
                                sched_custom_minutes,
                                sched_instructions,
                            ],
                            outputs=[add_sched_output, schedules_output],
                        )

                    gr.Markdown("---")

                    with gr.Row():
                        delete_sched_id = gr.Textbox(label="削除するスケジュールID")
                        delete_sched_btn = gr.Button("削除", variant="stop")
                        delete_sched_output = gr.Markdown()

                        delete_sched_btn.click(
                            fn=self.delete_schedule,
                            inputs=[delete_sched_id],
                            outputs=[delete_sched_output, schedules_output],
                        )

        return tab
