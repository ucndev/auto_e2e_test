from typing import List, Dict, Any
from src.llm.client import LLMClient
from src.rag.incident_search import IncidentSearchEngine


class IncidentMessageGenerator:
    """RAGを使用したインシデント通知メッセージ生成"""

    def __init__(self):
        self.llm_client = LLMClient()
        self.search_engine = IncidentSearchEngine()

    def generate_notification_message(
        self,
        current_incident: Dict[str, Any],
        include_similar: bool = True,
        top_k: int = 3,
    ) -> str:
        """
        インシデント通知メッセージを生成

        Args:
            current_incident: 現在のインシデント情報
                - title: str
                - description: str
                - layer: str
                - error_message: str
            include_similar: 類似インシデントを含めるか
            top_k: 類似インシデント検索数

        Returns:
            生成された通知メッセージ
        """
        # 類似インシデント検索
        similar_incidents = []
        if include_similar:
            query_text = f"{current_incident['title']}\n{current_incident['description']}"
            similar_incidents = self.search_engine.search_similar_incidents(
                query_text=query_text,
                top_k=top_k,
                layer_filter=current_incident.get("layer"),
            )

        # プロンプト生成
        prompt = self._create_prompt(current_incident, similar_incidents)

        # LLMで通知メッセージ生成
        system_message = """あなたはインシデント対応の専門家です。
以下の情報を基に、簡潔で分かりやすいインシデント通知メッセージを生成してください。

通知メッセージの要件:
1. 何が起きたのかを明確に記載
2. 影響範囲を記載
3. 過去の類似事例があれば言及
4. 推奨される対応アクションを記載
5. 重要度レベルを明記
6. 簡潔に（300文字程度）まとめる

フォーマット:
---
インシデント: [タイトル]
重要度: [high/medium/low]
影響: [影響範囲]
状況: [詳細説明]
過去事例: [類似事例があれば]
推奨対応: [対応アクション]
---
"""

        message = self.llm_client.generate_completion(
            prompt=prompt,
            system_message=system_message,
            temperature=0.5,
            max_tokens=800,
        )

        return message

    def _create_prompt(
        self,
        current_incident: Dict[str, Any],
        similar_incidents: List[Dict[str, Any]],
    ) -> str:
        """通知メッセージ生成用のプロンプトを作成"""

        prompt = f"""現在のインシデント情報:
タイトル: {current_incident['title']}
説明: {current_incident['description']}
監視層: {current_incident.get('layer', 'unknown')}
エラーメッセージ: {current_incident.get('error_message', 'N/A')}
"""

        if similar_incidents:
            prompt += "\n過去の類似インシデント:\n"
            for i, incident in enumerate(similar_incidents, 1):
                metadata = incident["metadata"]
                prompt += f"""
{i}. {metadata['title']}
   - 説明: {metadata['description']}
   - 重要度: {metadata['severity']}
   - 根本原因: {metadata.get('root_cause', '不明')}
   - 解決方法: {metadata.get('resolution', '未解決')}
"""

        prompt += "\n上記の情報を基に、インシデント通知メッセージを生成してください。"

        return prompt
