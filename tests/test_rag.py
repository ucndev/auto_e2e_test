import pytest
import os
from src.rag.embeddings import EmbeddingGenerator
from src.rag.vector_store import VectorStore
from src.rag.incident_search import IncidentSearchEngine
from src.storage.db import init_db, get_db_session
from src.storage.repositories import IncidentRepository


@pytest.fixture(scope="module")
def setup_env():
    """環境セットアップ"""
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    init_db()
    yield


def test_embedding_generation(setup_env):
    """埋め込み生成のテスト"""
    generator = EmbeddingGenerator()
    embedding = generator.generate_embedding("これはテストテキストです")

    assert isinstance(embedding, list)
    assert len(embedding) == 1536
    print(f"\n埋め込みベクトルの次元数: {len(embedding)}")


def test_vector_store_add_and_search(setup_env):
    """ベクトルストアの追加と検索のテスト"""
    store = VectorStore(dimension=1536, index_path="data/test_faiss_index")
    store.clear()

    generator = EmbeddingGenerator()

    # テストデータ
    texts = [
        "データベース接続エラーが発生しました",
        "ログインページが表示されません",
        "API応答タイムアウトが発生",
    ]

    embeddings = generator.generate_embeddings_batch(texts)
    metadata_list = [{"text": text, "id": i} for i, text in enumerate(texts)]

    # 追加
    store.add_vectors(embeddings, metadata_list)

    # 検索
    query_embedding = generator.generate_embedding("データベースに接続できない")
    results = store.search(query_embedding, k=2)

    assert len(results) > 0
    print(f"\n検索結果: {len(results)}件")
    for result in results:
        print(f"  - {result['metadata']['text']} (distance: {result['distance']:.4f})")


def test_incident_search_engine(setup_env):
    """インシデント検索エンジンのテスト"""
    # テストインシデントを作成
    with get_db_session() as session:
        IncidentRepository.create(
            session=session,
            title="データベース接続エラー",
            description="本番環境でデータベース接続が切断されました",
            layer="service",
            severity="high",
        )

    # インデックス化
    search_engine = IncidentSearchEngine()
    search_engine.index_all_incidents()

    # 検索
    results = search_engine.search_similar_incidents(
        query_text="データベースに接続できない問題",
        top_k=3,
    )

    assert len(results) > 0
    print(f"\n類似インシデント: {len(results)}件")
    for result in results:
        print(f"  - {result['metadata']['title']}")
