"""Vector store for image embeddings.

Uses ChromaDB when it works. If ChromaDB is missing or fails to start, falls back to a
simple in-memory cosine search so the rest of the app keeps working.
"""
import logging
import numpy as np
from app.config import settings

logger = logging.getLogger(__name__)


class TransitVectorStore:
    def __init__(self):
        self._collection = None
        self._memory = {}  # fallback: ref_code -> np.ndarray
        self._init_tried = False

    def _ensure(self):
        if self._init_tried:
            return
        self._init_tried = True
        try:
            import chromadb
            client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
            self._collection = client.get_or_create_collection(
                name="transit_items_cnn",
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("ChromaDB unavailable (%s). Using in-memory vector search.", exc)
            self._collection = None

    def upsert_item_embedding(self, ref_code: str, embedding: list, metadata: dict):
        self._ensure()
        if self._collection is not None:
            try:
                self._collection.upsert(ids=[ref_code], embeddings=[embedding], metadatas=[metadata])
                return
            except Exception as exc:
                logger.warning("Chroma upsert failed (%s). Using in-memory store.", exc)
                self._collection = None
        self._memory[ref_code] = np.asarray(embedding, dtype=np.float32)

    def search_similar_images(self, query_embedding: list, n_results: int = 15) -> dict:
        self._ensure()
        scores = {}
        if self._collection is not None:
            try:
                count = self._collection.count()
                if count == 0:
                    return {}
                results = self._collection.query(
                    query_embeddings=[query_embedding], n_results=min(n_results, count)
                )
                ids = results.get("ids", [[]])[0]
                distances = results.get("distances", [[]])[0]
                for ref_code, dist in zip(ids, distances):
                    scores[ref_code] = max(0.0, min(1.0, 1.0 - float(dist)))
                return scores
            except Exception as exc:
                logger.warning("Chroma query failed (%s).", exc)
                return {}
        q = np.asarray(query_embedding, dtype=np.float32)
        qn = np.linalg.norm(q)
        if qn == 0:
            return {}
        for ref_code, vec in self._memory.items():
            if vec.shape != q.shape:
                continue
            vn = np.linalg.norm(vec)
            if vn == 0:
                continue
            scores[ref_code] = float(max(0.0, min(1.0, np.dot(q, vec) / (qn * vn))))
        return scores


vector_store = TransitVectorStore()
