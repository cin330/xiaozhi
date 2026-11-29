"""bge 向量 + Chroma。需要装可选依赖：pip install -e '.[rag]'。"""

from __future__ import annotations

from pathlib import Path

COLLECTION = "knowledge"


class VectorStore:
    def __init__(self, persist_dir: Path, embed_model: str):
        import chromadb
        from sentence_transformers import SentenceTransformer

        persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(persist_dir))
        self._model = SentenceTransformer(embed_model)
        self.collection = self._client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()

    def reset(self) -> None:
        self._client.delete_collection(COLLECTION)
        self.collection = self._client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
