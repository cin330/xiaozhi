"""把 knowledge/ 里的 .md / .txt 切块写进向量库。

用法（在 robot-server/ 目录下）：python -m rag.ingest
每次都会清空重建，知识库文件改了就重跑一遍。
"""

from __future__ import annotations

import logging
import re

from config import load_config

from .store import VectorStore

log = logging.getLogger(__name__)


def split_text(text: str, size: int = 400, overlap: int = 50) -> list[str]:
    """先按空行分段，段太长再按长度切，相邻块留一点重叠。"""
    chunks: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        if chunks and len(chunks[-1]) + len(para) + 1 <= size:
            chunks[-1] = chunks[-1] + "\n" + para
            continue
        start = 0
        while start < len(para):
            chunks.append(para[start : start + size])
            if start + size >= len(para):
                break
            start += size - overlap
    return chunks


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config()
    knowledge_dir = config.path(config.rag.knowledge_dir)
    store = VectorStore(config.path(config.rag.persist_dir), config.rag.embed_model)
    store.reset()

    ids, docs, metas = [], [], []
    for path in sorted(knowledge_dir.rglob("*")):
        if path.suffix.lower() not in (".md", ".txt") or not path.is_file():
            continue
        for i, chunk in enumerate(split_text(path.read_text(encoding="utf-8"))):
            ids.append(f"{path.relative_to(knowledge_dir)}#{i}")
            docs.append(chunk)
            metas.append({"source": str(path.relative_to(knowledge_dir))})
    if not docs:
        log.warning("%s 里没有 .md 或 .txt 文件", knowledge_dir)
        return
    store.collection.add(ids=ids, documents=docs, metadatas=metas, embeddings=store.embed(docs))
    log.info("写入 %d 块，来自 %d 个文件", len(docs), len({m["source"] for m in metas}))


if __name__ == "__main__":
    main()
