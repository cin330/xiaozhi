from __future__ import annotations

import logging

from config import Config

from .store import VectorStore

log = logging.getLogger(__name__)


class Retriever:
    def __init__(self, config: Config):
        self._store = VectorStore(config.path(config.rag.persist_dir), config.rag.embed_model)
        self._top_k = config.rag.top_k
        self._min_score = config.rag.min_score

    def search(self, query: str) -> list[str]:
        if not query.strip() or self._store.collection.count() == 0:
            return []
        result = self._store.collection.query(
            query_embeddings=self._store.embed([query]), n_results=self._top_k
        )
        chunks = []
        for doc, distance in zip(result["documents"][0], result["distances"][0]):
            score = 1 - distance  # cosine 距离 → 相似度
            if score >= self._min_score:
                chunks.append(doc)
        log.debug("RAG %r → %d chunks", query, len(chunks))
        return chunks
