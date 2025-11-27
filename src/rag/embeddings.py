import os
from typing import List
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


class EmbeddingGenerator:
    """テキストのベクトル埋め込みを生成"""

    def __init__(self, model: str = "text-embedding-3-small"):
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not set")

        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.dimension = 1536

    def generate_embedding(self, text: str) -> List[float]:
        """単一テキストの埋め込みを生成"""
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.model,
            )
            return response.data[0].embedding

        except Exception as e:
            raise RuntimeError(f"Embedding generation failed: {str(e)}")

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """複数テキストの埋め込みを一括生成"""
        try:
            response = self.client.embeddings.create(
                input=texts,
                model=self.model,
            )
            return [item.embedding for item in response.data]

        except Exception as e:
            raise RuntimeError(f"Batch embedding generation failed: {str(e)}")
