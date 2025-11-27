import os
import pickle
from pathlib import Path
from typing import List, Dict, Any, Tuple
import numpy as np
import faiss


class VectorStore:
    """FAISSを使用したベクトル検索"""

    def __init__(self, dimension: int = 1536, index_path: str = "data/faiss_index"):
        self.dimension = dimension
        self.index_path = Path(index_path)
        self.index_path.mkdir(parents=True, exist_ok=True)

        self.index_file = self.index_path / "index.faiss"
        self.metadata_file = self.index_path / "metadata.pkl"

        # インデックスの初期化または読み込み
        if self.index_file.exists():
            self.index = faiss.read_index(str(self.index_file))
            with open(self.metadata_file, "rb") as f:
                self.metadata = pickle.load(f)
        else:
            self.index = faiss.IndexFlatL2(dimension)
            self.metadata = []

    def add_vectors(self, vectors: List[List[float]], metadata_list: List[Dict[str, Any]]):
        """ベクトルとメタデータを追加"""
        vectors_np = np.array(vectors, dtype=np.float32)
        self.index.add(vectors_np)
        self.metadata.extend(metadata_list)

        # 永続化
        self.save()

    def search(self, query_vector: List[float], k: int = 5) -> List[Dict[str, Any]]:
        """
        類似ベクトルを検索

        Returns:
            List of dicts containing:
                - distance: float
                - metadata: Dict
        """
        query_np = np.array([query_vector], dtype=np.float32)
        distances, indices = self.index.search(query_np, k)

        results = []
        for i, idx in enumerate(indices[0]):
            if idx != -1 and idx < len(self.metadata):
                results.append({
                    "distance": float(distances[0][i]),
                    "metadata": self.metadata[idx],
                })

        return results

    def save(self):
        """インデックスとメタデータを保存"""
        faiss.write_index(self.index, str(self.index_file))
        with open(self.metadata_file, "wb") as f:
            pickle.dump(self.metadata, f)

    def clear(self):
        """インデックスをクリア"""
        self.index = faiss.IndexFlatL2(self.dimension)
        self.metadata = []
        self.save()
