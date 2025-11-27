import gradio as gr
from datetime import datetime
from src.storage.db import get_db_session, init_db
from src.storage.models import Incident, GeneratedTest
from src.storage.repositories import (
    MonitorResultRepository,
    IncidentRepository,
    TestRunRepository,
    GeneratedTestRepository,
)
from src.monitor.orchestrator import MonitorOrchestrator
from src.rag.incident_manager import IncidentManager
from src.llm.anomaly_handler import AnomalyHandler
from src.ui.target_management_tab import TargetManagementTab
from src.ui.site_monitor_tab import SiteMonitorTab
from src.ui.scenario_monitor_tab import ScenarioMonitorTab


# カスタムCSS: ボタンのローディング状態を視覚化
CUSTOM_CSS = """
/* ボタンのローディング状態 */
.loading-button {
    position: relative;
    pointer-events: none;
    opacity: 0.7;
}

.loading-button::after {
    content: "";
    position: absolute;
    width: 16px;
    height: 16px;
    top: 50%;
    left: 50%;
    margin-left: -8px;
    margin-top: -8px;
    border: 2px solid #ffffff;
    border-radius: 50%;
    border-top-color: transparent;
    animation: spin 1s linear infinite;
}

@keyframes spin {
    to {
        transform: rotate(360deg);
    }
}

/* 実行中のステータス表示 */
.status-running {
    color: #3b82f6;
    font-weight: bold;
}

.status-completed {
    color: #10b981;
    font-weight: bold;
}

.status-failed {
    color: #ef4444;
    font-weight: bold;
}

/* プログレスインジケータ */
.progress-indicator {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 12px;
    background: #f0f9ff;
    border-radius: 6px;
    margin-bottom: 12px;
}

.progress-spinner {
    width: 20px;
    height: 20px;
    border: 2px solid #3b82f6;
    border-top-color: transparent;
    border-radius: 50%;
    animation: spin 1s linear infinite;
}
"""


class MonitoringUI:
    """監視システムのGradio UI"""

    def __init__(self):
        init_db()
        self.orchestrator = MonitorOrchestrator()
        self.incident_manager = IncidentManager()
        self.anomaly_handler = AnomalyHandler()

    def get_monitoring_status(self):
        """監視ステータスの取得"""
        with get_db_session() as session:
            recent_results = MonitorResultRepository.get_recent(session, limit=100)

            stats = {
                "cloud": {"success": 0, "failure": 0},
                "service": {"success": 0, "failure": 0},
                "network": {"success": 0, "failure": 0},
                "code": {"success": 0, "failure": 0},
                "business": {"success": 0, "failure": 0},
            }

            for result in recent_results:
                if result.layer in stats:
                    if result.status == "success":
                        stats[result.layer]["success"] += 1
                    else:
                        stats[result.layer]["failure"] += 1

            # Markdown形式で整形
            status_md = "# 監視ステータス\n\n"
            status_md += "| 層 | 成功 | 失敗 | 成功率 |\n"
            status_md += "|---|---|---|---|\n"

            for layer, counts in stats.items():
                total = counts["success"] + counts["failure"]
                success_rate = (
                    (counts["success"] / total * 100) if total > 0 else 0
                )
                status_md += f"| {layer} | {counts['success']} | {counts['failure']} | {success_rate:.1f}% |\n"

            return status_md

    def get_recent_incidents(self):
        """最近のインシデント一覧を取得"""
        with get_db_session() as session:
            incidents = (
                session.query(Incident)
                .order_by(Incident.created_at.desc())
                .limit(10)
                .all()
            )

            if not incidents:
                return "インシデントはありません"

            incidents_md = "# 最近のインシデント\n\n"
            for inc in incidents:
                incidents_md += f"### [{inc.severity}] {inc.title}\n"
                incidents_md += f"- 層: {inc.layer}\n"
                incidents_md += f"- 説明: {inc.description}\n"
                incidents_md += f"- 作成日時: {inc.created_at}\n\n"

            return incidents_md

    def run_monitoring(self, layer_name):
        """指定層の監視を実行"""
        try:
            result = self.orchestrator.run_layer(layer_name)

            output = f"# {layer_name}層の監視結果\n\n"
            output += f"- 総数: {result['total']}\n"
            output += f"- 成功: {result['success']}\n"
            output += f"- 失敗: {result['failure']}\n\n"

            if result['failures']:
                output += "## 失敗詳細\n"
                for failure in result['failures']:
                    output += f"- {failure['target']}: {failure['error']}\n"

            return output
        except Exception as e:
            return f"エラーが発生しました: {str(e)}"

    def create_incident_from_ui(self, title, description, layer, severity):
        """UIからインシデントを作成"""
        try:
            result = self.incident_manager.create_incident_with_notification(
                title=title,
                description=description,
                layer=layer,
                severity=severity,
            )

            output = f"# インシデント作成完了\n\n"
            output += f"インシデントID: {result['incident_id']}\n\n"
            output += "## 通知メッセージ\n\n"
            output += result['notification_message']

            return output
        except Exception as e:
            return f"エラーが発生しました: {str(e)}"

    def get_generated_tests(self):
        """生成されたテスト一覧を取得"""
        with get_db_session() as session:
            tests = (
                session.query(GeneratedTest)
                .order_by(GeneratedTest.created_at.desc())
                .limit(10)
                .all()
            )

            if not tests:
                return "生成されたテストはありません", ""

            tests_md = "# 生成されたテスト\n\n"
            test_codes = []

            for test in tests:
                tests_md += f"### {test.test_name}\n"
                tests_md += f"- モデル: {test.llm_model}\n"
                tests_md += f"- 作成日時: {test.created_at}\n\n"
                test_codes.append(f"# {test.test_name}\n{test.test_code}\n\n{'='*60}\n")

            return tests_md, "\n".join(test_codes)

    def create_gradio_interface(self):
        """Gradio UIの構築"""
        with gr.Blocks(title="Local Service Guardian", theme=gr.themes.Soft(), css=CUSTOM_CSS) as app:
            gr.Markdown("# Local Service Guardian")
            gr.Markdown("LLM駆動の多層監視システム")

            with gr.Tabs():
                # タブ1: ダッシュボード
                with gr.Tab("ダッシュボード"):
                    gr.Markdown("## 現在の監視ステータス")
                    status_output = gr.Markdown()
                    with gr.Row():
                        status_btn = gr.Button("ステータス更新", variant="secondary")
                        status_indicator = gr.Markdown(visible=False)

                    # ローディング状態を表示するラッパー関数
                    def get_status_with_loading():
                        return self.get_monitoring_status()

                    status_btn.click(
                        fn=get_status_with_loading,
                        inputs=[],
                        outputs=status_output,
                        show_progress="full",
                    )

                    gr.Markdown("## 最近のインシデント")
                    incidents_output = gr.Markdown()
                    incidents_btn = gr.Button("インシデント一覧を更新", variant="secondary")
                    incidents_btn.click(
                        fn=self.get_recent_incidents,
                        inputs=[],
                        outputs=incidents_output,
                        show_progress="full",
                    )

                # タブ2: 監視実行
                with gr.Tab("監視実行"):
                    gr.Markdown("## 手動監視実行")
                    layer_dropdown = gr.Dropdown(
                        choices=["cloud", "service", "network", "code", "business"],
                        label="監視層を選択",
                        value="network",
                    )
                    run_btn = gr.Button("監視を実行", variant="primary")
                    run_output = gr.Markdown()

                    run_btn.click(
                        fn=self.run_monitoring,
                        inputs=[layer_dropdown],
                        outputs=run_output,
                        show_progress="full",
                    )

                # タブ3: インシデント作成
                with gr.Tab("インシデント作成"):
                    gr.Markdown("## 新しいインシデントを作成")
                    inc_title = gr.Textbox(label="タイトル", placeholder="インシデントのタイトル")
                    inc_desc = gr.Textbox(
                        label="説明",
                        placeholder="詳細な説明",
                        lines=3,
                    )
                    inc_layer = gr.Dropdown(
                        choices=["cloud", "service", "network", "code", "business"],
                        label="層",
                        value="network",
                    )
                    inc_severity = gr.Dropdown(
                        choices=["low", "medium", "high", "critical"],
                        label="重要度",
                        value="high",
                    )
                    create_inc_btn = gr.Button("インシデントを作成", variant="primary")
                    inc_output = gr.Markdown()

                    create_inc_btn.click(
                        fn=self.create_incident_from_ui,
                        inputs=[inc_title, inc_desc, inc_layer, inc_severity],
                        outputs=inc_output,
                        show_progress="full",
                    )

                # タブ4: 生成されたテスト
                with gr.Tab("生成されたテスト"):
                    gr.Markdown("## LLMで生成されたPlaywrightテスト")
                    view_tests_btn = gr.Button("テスト一覧を表示", variant="secondary")
                    tests_list = gr.Markdown()
                    tests_code = gr.Code(language="python", label="テストコード")

                    view_tests_btn.click(
                        fn=self.get_generated_tests,
                        inputs=[],
                        outputs=[tests_list, tests_code],
                        show_progress="full",
                    )

                # タブ5: 監視対象管理
                target_tab = TargetManagementTab()
                target_tab.create_tab()

                # タブ6: サイト監視（browser-use）
                site_monitor_tab = SiteMonitorTab()
                site_monitor_tab.create_tab()

                # タブ7: シナリオ監視
                scenario_monitor_tab = ScenarioMonitorTab()
                scenario_monitor_tab.create_tab()

            # 初期表示
            app.load(
                fn=self.get_monitoring_status,
                inputs=[],
                outputs=status_output,
            )
            app.load(
                fn=self.get_recent_incidents,
                inputs=[],
                outputs=incidents_output,
            )

        return app


def launch_ui():
    """UIを起動"""
    ui = MonitoringUI()
    app = ui.create_gradio_interface()
    app.launch(server_name="0.0.0.0", server_port=7860, share=False)


if __name__ == "__main__":
    launch_ui()
