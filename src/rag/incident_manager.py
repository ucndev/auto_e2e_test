from typing import Dict, Any
from src.storage.db import get_db_session
from src.storage.repositories import IncidentRepository
from src.storage.models import Incident
from src.rag.incident_search import IncidentSearchEngine
from src.rag.incident_message_generator import IncidentMessageGenerator


class IncidentManager:
    """インシデントの作成、検索、通知を統合管理"""

    def __init__(self):
        self.search_engine = IncidentSearchEngine()
        self.message_generator = IncidentMessageGenerator()

    def create_incident_with_notification(
        self,
        title: str,
        description: str,
        layer: str,
        severity: str,
        error_message: str = None,
        monitor_result_id: int = None,
    ) -> Dict[str, Any]:
        """
        インシデントを作成し、通知メッセージを生成

        Returns:
            Dict containing:
                - incident_id: int
                - notification_message: str
                - similar_incidents: List[Dict]
        """
        # データベースにインシデントを保存
        with get_db_session() as session:
            incident = IncidentRepository.create(
                session=session,
                title=title,
                description=description,
                layer=layer,
                severity=severity,
                monitor_result_id=monitor_result_id,
            )

            incident_id = incident.id

        # インデックスに追加
        with get_db_session() as session:
            incident = session.query(Incident).filter(Incident.id == incident_id).first()
            self.search_engine.index_incident(incident)

        # 類似インシデント検索
        similar_incidents = self.search_engine.search_similar_incidents(
            query_text=f"{title}\n{description}",
            top_k=3,
            layer_filter=layer,
        )

        # 通知メッセージ生成
        current_incident_info = {
            "title": title,
            "description": description,
            "layer": layer,
            "error_message": error_message or "N/A",
        }

        notification_message = self.message_generator.generate_notification_message(
            current_incident=current_incident_info,
            include_similar=True,
            top_k=3,
        )

        return {
            "incident_id": incident_id,
            "notification_message": notification_message,
            "similar_incidents": similar_incidents,
        }

    def rebuild_index(self):
        """インデックスを再構築"""
        print("インデックスを再構築中...")
        self.search_engine.vector_store.clear()
        self.search_engine.index_all_incidents()
        print("インデックスの再構築が完了しました")
