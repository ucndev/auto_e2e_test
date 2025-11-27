from typing import Dict, Any


class PromptTemplates:
    """LLMプロンプトテンプレート集"""

    @staticmethod
    def generate_playwright_test(
        target_url: str,
        error_message: str,
        layer: str,
        additional_context: Dict[str, Any] = None,
    ) -> str:
        """Playwrightテスト生成プロンプト"""

        context_str = ""
        if additional_context:
            context_str = f"\n追加情報:\n{additional_context}\n"

        prompt = f"""以下の異常を調査するためのPlaywrightテストコードを生成してください。

監視層: {layer}
対象URL: {target_url}
エラー内容: {error_message}
{context_str}

要件:
1. pytest形式でテストを作成
2. sync_playwrightを使用（asyncは使わない）
3. Chromiumブラウザを使用
4. wait_for_selector()を使用して要素の表示を待機
5. エラー時にスクリーンショットを保存（./screenshots/ディレクトリ）
6. 重要なユーザーフロー（ログイン→操作→結果確認）を検証
7. 明確なアサーションを含める
8. テスト関数名は test_generated_{{target}}_{{timestamp}} の形式

出力形式:
- Pythonコードのみを出力
- コードブロック（```python）は使用しない
- 実行可能な完全なコードを提供
- 必要なimport文を含める

例:
from playwright.sync_api import sync_playwright
import pytest

def test_generated_login_verification():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()

        try:
            page.goto("{target_url}")
            page.wait_for_selector("#login-button", timeout=10000)
            page.click("#login-button")
            page.wait_for_selector("#username")
            page.fill("#username", "test@example.com")
            page.fill("#password", "password123")
            page.click("#submit")
            page.wait_for_selector("#dashboard", timeout=15000)

            assert page.is_visible("#dashboard"), "Dashboard not visible after login"

        except Exception as e:
            page.screenshot(path="./screenshots/error_login.png")
            raise e
        finally:
            browser.close()

上記の形式でテストコードを生成してください。
"""
        return prompt

    @staticmethod
    def generate_system_message() -> str:
        """Playwrightテスト生成用のシステムメッセージ"""
        return """あなたはPlaywrightを使用したE2Eテストの専門家です。
以下のルールに従ってテストコードを生成してください:

1. sync_playwright（同期API）のみを使用
2. 明確で読みやすいコードを書く
3. エラーハンドリングを含める
4. wait_for_selectorで要素の表示を待機
5. スクリーンショットをエラー時に保存
6. 実行可能なコードのみを出力（説明文は不要）
7. pytest形式でテストを作成"""
