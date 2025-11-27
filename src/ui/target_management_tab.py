import gradio as gr
import json
from src.config.config_manager import ConfigManager
from src.config.template_manager import TemplateManager


class TargetManagementTab:
    """監視対象管理タブ"""

    def __init__(self):
        self.config_manager = ConfigManager()
        self.template_manager = TemplateManager()

    def get_targets_list(self, layer: str) -> str:
        """監視対象一覧を取得"""
        config = self.config_manager.load_config(layer)

        if not config.targets:
            return f"# {layer}層\n\n監視対象が登録されていません"

        output = f"# {layer}層の監視対象（{len(config.targets)}件）\n\n"

        for i, target in enumerate(config.targets):
            output += f"## {i}. "

            if layer == "network":
                output += f"{target.get('url')}\n"
                output += f"- メソッド: {target.get('method', 'GET')}\n"
                output += f"- タイムアウト: {target.get('timeout', 10)}秒\n"
                output += f"- 期待ステータス: {target.get('expected_status', 200)}\n"
                if target.get('headers'):
                    output += f"- ヘッダー: {len(target['headers'])}個\n"
                output += "\n"

            elif layer == "service":
                output += f"{target.get('type')}\n"
                output += f"- ホスト: {target.get('host')}\n"
                if target.get('port'):
                    output += f"- ポート: {target.get('port')}\n"
                if target.get('database'):
                    output += f"- データベース: {target.get('database')}\n"
                output += "\n"

            elif layer == "cloud":
                output += f"{target.get('provider')} - {target.get('service')}\n"
                if target.get('region'):
                    output += f"- リージョン: {target.get('region')}\n"
                output += "\n"

            else:
                output += f"{json.dumps(target, indent=2, ensure_ascii=False)}\n\n"

        return output

    def add_target_network(self, url: str, method: str, timeout: int, expected_status: int, headers_json: str) -> str:
        """ネットワーク監視対象を追加"""
        target = {
            "url": url,
            "method": method,
            "timeout": int(timeout),
            "expected_status": int(expected_status)
        }

        # ヘッダーがあれば追加
        if headers_json and headers_json.strip():
            try:
                headers = json.loads(headers_json)
                target["headers"] = headers
            except json.JSONDecodeError:
                return "❌ ヘッダーのJSON形式が不正です"

        try:
            if self.config_manager.add_target("network", target):
                return f"✓ 監視対象を追加しました: {url}"
            else:
                return "❌ バリデーションエラー"
        except ValueError as e:
            return f"❌ エラー: {str(e)}"

    def add_target_service(self, type: str, host: str, port: int, database: str) -> str:
        """サービス監視対象を追加"""
        target = {
            "type": type,
            "host": host
        }

        if port and port > 0:
            target["port"] = int(port)

        if database and database.strip():
            target["database"] = database

        try:
            if self.config_manager.add_target("service", target):
                return f"✓ サービス監視対象を追加しました: {type}@{host}"
            else:
                return "❌ バリデーションエラー"
        except ValueError as e:
            return f"❌ エラー: {str(e)}"

    def add_target_cloud(self, provider: str, service: str, region: str) -> str:
        """クラウド監視対象を追加"""
        target = {
            "provider": provider,
            "service": service
        }

        if region and region.strip():
            target["region"] = region

        try:
            if self.config_manager.add_target("cloud", target):
                return f"✓ クラウド監視対象を追加しました: {provider}/{service}"
            else:
                return "❌ バリデーションエラー"
        except ValueError as e:
            return f"❌ エラー: {str(e)}"

    def delete_target_by_index(self, layer: str, index: int) -> str:
        """監視対象を削除"""
        try:
            if self.config_manager.delete_target(layer, int(index)):
                return f"✓ 監視対象 #{index} を削除しました"
            else:
                return "❌ 削除に失敗しました"
        except IndexError as e:
            return f"❌ エラー: {str(e)}"
        except Exception as e:
            return f"❌ エラー: {str(e)}"

    def test_connection_ui(self, layer: str, index: int) -> str:
        """接続テスト"""
        try:
            target = self.config_manager.get_target(layer, int(index))
            result = self.config_manager.test_connection(layer, target)

            if result["success"]:
                output = f"✓ 接続成功\n\n"
                output += f"- メッセージ: {result['message']}\n"
                if "status_code" in result:
                    output += f"- ステータスコード: {result['status_code']}\n"
                if "response_time_ms" in result:
                    output += f"- レスポンスタイム: {result['response_time_ms']}ms\n"
                return output
            else:
                return f"❌ 接続失敗\n\n{result['message']}"

        except IndexError as e:
            return f"❌ エラー: {str(e)}"
        except Exception as e:
            return f"❌ エラー: {str(e)}"

    def load_template_ui(self, layer: str, template_name: str) -> str:
        """テンプレートを読み込み"""
        try:
            template_data = self.template_manager.load_template(template_name, layer)
            target = template_data.get("target", {})
            return json.dumps(target, indent=2, ensure_ascii=False)
        except FileNotFoundError:
            return f"テンプレート '{template_name}' が見つかりません"
        except Exception as e:
            return f"エラー: {str(e)}"

    def export_config_ui(self, layer: str) -> str:
        """設定をエクスポート"""
        try:
            return self.config_manager.export_config(layer, format="json")
        except Exception as e:
            return f"エラー: {str(e)}"

    def create_tab(self) -> gr.Tab:
        """タブを作成"""
        with gr.Tab("監視対象管理") as tab:
            gr.Markdown("## 監視対象の管理")
            gr.Markdown("監視対象の追加・削除・編集ができます")

            layer_selector = gr.Dropdown(
                choices=["network", "service", "cloud", "code", "business"],
                label="監視層を選択",
                value="network"
            )

            # 監視対象一覧
            with gr.Row():
                with gr.Column():
                    gr.Markdown("### 現在の監視対象")
                    # 初期値を設定
                    initial_targets = self.get_targets_list("network")
                    targets_list = gr.Markdown(value=initial_targets)
                    refresh_btn = gr.Button("一覧を更新", variant="secondary")

                    refresh_btn.click(
                        fn=self.get_targets_list,
                        inputs=[layer_selector],
                        outputs=targets_list,
                        show_progress="full",
                    )

            gr.Markdown("---")

            # 新規追加セクション
            with gr.Accordion("新しい監視対象を追加", open=True):
                with gr.Tabs():
                    # ネットワーク層
                    with gr.Tab("ネットワーク層"):
                        url_input = gr.Textbox(
                            label="URL",
                            placeholder="https://example.com",
                            value="https://example.com"
                        )
                        method_input = gr.Dropdown(
                            choices=["GET", "POST", "PUT", "DELETE", "PATCH"],
                            label="HTTPメソッド",
                            value="GET"
                        )
                        timeout_input = gr.Number(label="タイムアウト（秒）", value=10)
                        status_input = gr.Number(label="期待ステータスコード", value=200)
                        headers_input = gr.Textbox(
                            label="ヘッダー（JSON形式、オプション）",
                            placeholder='{"User-Agent": "MyApp/1.0"}',
                            lines=3
                        )

                        add_network_btn = gr.Button("ネットワーク監視対象を追加", variant="primary")
                        add_network_output = gr.Markdown()

                        add_network_btn.click(
                            fn=self.add_target_network,
                            inputs=[url_input, method_input, timeout_input, status_input, headers_input],
                            outputs=add_network_output,
                            show_progress="full",
                        )

                    # サービス層
                    with gr.Tab("サービス層"):
                        service_type_input = gr.Dropdown(
                            choices=["database", "redis", "elasticsearch", "rabbitmq", "kafka"],
                            label="サービスタイプ",
                            value="database"
                        )
                        service_host_input = gr.Textbox(label="ホスト", value="localhost")
                        service_port_input = gr.Number(label="ポート", value=5432)
                        service_db_input = gr.Textbox(
                            label="データベース名（オプション）",
                            placeholder="mydb"
                        )

                        add_service_btn = gr.Button("サービス監視対象を追加", variant="primary")
                        add_service_output = gr.Markdown()

                        add_service_btn.click(
                            fn=self.add_target_service,
                            inputs=[service_type_input, service_host_input, service_port_input, service_db_input],
                            outputs=add_service_output,
                            show_progress="full",
                        )

                    # クラウド層
                    with gr.Tab("クラウド層"):
                        cloud_provider_input = gr.Dropdown(
                            choices=["aws", "gcp", "azure"],
                            label="プロバイダー",
                            value="aws"
                        )
                        cloud_service_input = gr.Dropdown(
                            choices=["s3", "rds", "ec2", "lambda", "storage", "compute"],
                            label="サービス",
                            value="s3"
                        )
                        cloud_region_input = gr.Textbox(
                            label="リージョン（オプション）",
                            placeholder="us-east-1"
                        )

                        add_cloud_btn = gr.Button("クラウド監視対象を追加", variant="primary")
                        add_cloud_output = gr.Markdown()

                        add_cloud_btn.click(
                            fn=self.add_target_cloud,
                            inputs=[cloud_provider_input, cloud_service_input, cloud_region_input],
                            outputs=add_cloud_output,
                            show_progress="full",
                        )

            gr.Markdown("---")

            # 削除・接続テストセクション
            with gr.Row():
                with gr.Column():
                    gr.Markdown("### 監視対象の削除")
                    delete_index = gr.Number(label="削除する番号", value=0)
                    delete_btn = gr.Button("削除", variant="stop")
                    delete_output = gr.Markdown()

                    delete_btn.click(
                        fn=self.delete_target_by_index,
                        inputs=[layer_selector, delete_index],
                        outputs=delete_output,
                        show_progress="full",
                    )

                with gr.Column():
                    gr.Markdown("### 接続テスト")
                    test_index = gr.Number(label="テストする番号", value=0)
                    test_btn = gr.Button("接続テスト", variant="secondary")
                    test_output = gr.Markdown()

                    test_btn.click(
                        fn=self.test_connection_ui,
                        inputs=[layer_selector, test_index],
                        outputs=test_output,
                        show_progress="full",
                    )

            gr.Markdown("---")

            # エクスポート
            with gr.Accordion("設定のエクスポート", open=False):
                export_btn = gr.Button("JSON形式でエクスポート")
                export_output = gr.Code(language="json", label="エクスポート結果")

                export_btn.click(
                    fn=self.export_config_ui,
                    inputs=[layer_selector],
                    outputs=export_output,
                    show_progress="full",
                )

            # レイヤー変更時も更新
            layer_selector.change(
                fn=self.get_targets_list,
                inputs=[layer_selector],
                outputs=targets_list
            )

        return tab
