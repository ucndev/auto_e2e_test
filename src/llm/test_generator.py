import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from src.llm.client import LLMClient
from src.llm.prompts import PromptTemplates
from src.storage.db import get_db_session
from src.storage.repositories import GeneratedTestRepository


class PlaywrightTestGenerator:
    """Playwrightテストコードの生成と保存"""

    def __init__(self):
        self.llm_client = LLMClient()
        self.output_dir = Path("src/generated_tests/playwright")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_test(
        self,
        target_url: str,
        error_message: str,
        layer: str,
        monitor_result_id: Optional[int] = None,
        additional_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Playwrightテストを生成してファイルに保存

        Returns:
            Dict containing:
                - test_name: str
                - test_file_path: str
                - test_code: str
                - db_record_id: int
        """

        # プロンプト生成
        prompt = PromptTemplates.generate_playwright_test(
            target_url=target_url,
            error_message=error_message,
            layer=layer,
            additional_context=additional_context,
        )

        system_message = PromptTemplates.generate_system_message()

        # LLMでテストコード生成
        print(f"LLMでテストコードを生成中... (model: {self.llm_client.model})")
        generated_code = self.llm_client.generate_completion(
            prompt=prompt,
            system_message=system_message,
            temperature=0.3,
            max_tokens=2000,
        )

        # コードクリーニング（```python などのマークダウン記法を除去）
        cleaned_code = self._clean_generated_code(generated_code)

        # テスト名を生成
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_slug = re.sub(r"[^a-zA-Z0-9]", "_", target_url.split("//")[-1][:30])
        test_name = f"test_generated_{target_slug}_{timestamp}"

        # ファイル保存
        test_file_path = self.output_dir / f"{test_name}.py"
        with open(test_file_path, "w", encoding="utf-8") as f:
            f.write(cleaned_code)

        print(f"テストコードを保存しました: {test_file_path}")

        # データベースに保存
        with get_db_session() as session:
            db_record = GeneratedTestRepository.create(
                session=session,
                test_name=test_name,
                test_code=cleaned_code,
                prompt=prompt,
                llm_model=self.llm_client.model,
                monitor_result_id=monitor_result_id,
            )

            return {
                "test_name": test_name,
                "test_file_path": str(test_file_path),
                "test_code": cleaned_code,
                "db_record_id": db_record.id,
            }

    def _clean_generated_code(self, code: str) -> str:
        """生成されたコードからマークダウン記法などを除去"""
        # コードブロックの除去
        code = re.sub(r"^```python\s*\n", "", code, flags=re.MULTILINE)
        code = re.sub(r"^```\s*\n", "", code, flags=re.MULTILINE)
        code = re.sub(r"\n```$", "", code)

        # 前後の空白を削除
        code = code.strip()

        return code
