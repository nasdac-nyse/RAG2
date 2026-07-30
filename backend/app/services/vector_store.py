from typing import Any, TYPE_CHECKING

from app.config import Settings
from app.core.logging import get_logger
from app.services.document_processor import DocumentChunk

if TYPE_CHECKING:
    import chromadb

logger = get_logger(__name__)


class VectorStoreService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = None
        self._embedding_fn = None

    def _get_client(self):
        if self._client is None:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            self._client = chromadb.PersistentClient(
                path=self.settings.chroma_persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        return self._client

    def _get_embedding_fn(self):
        if self._embedding_fn is None:
            from chromadb.utils import embedding_functions

            self._embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name=self.settings.embedding_model
            )
        return self._embedding_fn

    def _collection_name(self, project_id: int) -> str:
        return f"project_{project_id}"

    def get_or_create_collection(self, project_id: int):
        return self._get_client().get_or_create_collection(
            name=self._collection_name(project_id),
            embedding_function=self._get_embedding_fn(),
            metadata={"hnsw:space": "cosine"},
        )

    def delete_collection(self, project_id: int) -> None:
        name = self._collection_name(project_id)
        try:
            self._get_client().delete_collection(name)
        except Exception:
            pass

    async def add_chunks(self, project_id: int, chunks: list[DocumentChunk]) -> int:
        if not chunks:
            return 0

        collection = self.get_or_create_collection(project_id)
        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [
            {
                "vendor_id": c.vendor_id,
                "vendor_name": c.vendor_name,
                "document_id": c.document_id,
                "document_name": c.document_name,
                "page_number": c.page_number or -1,
                "heading": c.heading or "",
                "section": c.section or "",
                "url": c.url or "",
            }
            for c in chunks
        ]

        batch_size = 100
        for i in range(0, len(chunks), batch_size):
            collection.add(
                ids=ids[i : i + batch_size],
                documents=documents[i : i + batch_size],
                metadatas=metadatas[i : i + batch_size],
            )

        logger.info("Added %d chunks to project %d vector store", len(chunks), project_id)
        return len(chunks)

    async def query(
        self,
        project_id: int,
        query_text: str,
        top_k: int | None = None,
        vendor_id: int | None = None,
        document_id: int | None = None,
    ) -> list[dict[str, Any]]:
        collection = self.get_or_create_collection(project_id)
        k = top_k or self.settings.top_k_retrieval

        where: dict[str, Any] | None = None
        if vendor_id is not None:
            where = {"vendor_id": vendor_id}
        if document_id is not None:
            where = {"document_id": document_id}

        results = collection.query(
            query_texts=[query_text],
            n_results=k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        items: list[dict[str, Any]] = []
        if not results["ids"] or not results["ids"][0]:
            return items

        for i, chunk_id in enumerate(results["ids"][0]):
            meta = results["metadatas"][0][i] if results["metadatas"] else {}
            distance = results["distances"][0][i] if results["distances"] else 1.0
            items.append(
                {
                    "chunk_id": chunk_id,
                    "text": results["documents"][0][i] if results["documents"] else "",
                    "metadata": meta,
                    "score": 1.0 - distance,
                }
            )
        return items

    async def get_all_vendor_chunks(
        self, project_id: int, vendor_id: int, limit: int = 500
    ) -> list[dict[str, Any]]:
        collection = self.get_or_create_collection(project_id)
        try:
            results = collection.get(
                where={"vendor_id": vendor_id},
                include=["documents", "metadatas"],
                limit=limit,
            )
        except Exception as e:
            logger.warning("Failed to get vendor chunks: %s", e)
            return []

        items: list[dict[str, Any]] = []
        if not results["ids"]:
            return items

        for i, chunk_id in enumerate(results["ids"]):
            items.append(
                {
                    "chunk_id": chunk_id,
                    "text": results["documents"][i] if results["documents"] else "",
                    "metadata": results["metadatas"][i] if results["metadatas"] else {},
                    "score": 1.0,
                }
            )
        return items
