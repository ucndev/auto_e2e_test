from typing import List, Dict, Any
from src.rag.embeddings import EmbeddingGenerator
from src.rag.vector_store import VectorStore
from src.storage.db import get_db_session
from src.storage.models import Incident


class IncidentSearchEngine:
    """インシデントの類似検索エンジン"""

    def __init__(self):
        self.embedding_generator = EmbeddingGenerator()
        self.vector_store = VectorStore()

    def index_incident(self, incident: Incident):
        """単一のインシデントをインデックスに追加"""
        # タイトルと説明を結合してテキスト化
        text = f"{incident.title}\n{incident.description}"

        # 埋め込み生成
        embedding = self.embedding_generator.generate_embedding(text)

        # メタデータ準備
        metadata = {
            "incident_id": incident.id,
            "title": incident.title,
            "description": incident.description,
            "layer": incident.layer,
            "severity": incident.severity,
            "root_cause": incident.root_cause,
            "resolution": incident.resolution,
        }

        # ベクトルストアに追加
        self.vector_store.add_vectors([embedding], [metadata])

    def index_all_incidents(self):
        """データベース内の全インシデントをインデックス化"""
        with get_db_session() as session:
            incidents = session.query(Incident).all()

            if not incidents:
                print("インデックス化するインシデントがありません")
                return

            print(f"{len(incidents)}件のインシデントをインデックス化中...")

            # バッチ処理
            texts = []
            metadata_list = []

            for incident in incidents:
                text = f"{incident.title}\n{incident.description}"
                texts.append(text)

                metadata_list.append({
                    "incident_id": incident.id,
                    "title": incident.title,
                    "description": incident.description,
                    "layer": incident.layer,
                    "severity": incident.severity,
                    "root_cause": incident.root_cause,
                    "resolution": incident.resolution,
                })

            # 一括で埋め込み生成
            embeddings = self.embedding_generator.generate_embeddings_batch(texts)

            # ベクトルストアに追加
            self.vector_store.add_vectors(embeddings, metadata_list)

            print(f"インデックス化完了: {len(incidents)}件")

    def search_similar_incidents(
        self,
        query_text: str,
        top_k: int = 5,
        layer_filter: str = None,
    ) -> List[Dict[str, Any]]:
        """
        類似するインシデントを検索

        Args:
            query_text: 検索クエリテキスト
            top_k: 上位何件を返すか
            layer_filter: 層でフィルタリング（オプション）

        Returns:
            List of similar incidents with metadata
        """
        # クエリの埋め込み生成
        query_embedding = self.embedding_generator.generate_embedding(query_text)

        # ベクトル検索
        results = self.vector_store.search(query_embedding, k=top_k * 2)

        # 層でフィルタリング
        if layer_filter:
            results = [r for r in results if r["metadata"]["layer"] == layer_filter]

        # top_k件に絞る
        return results[:top_k]
