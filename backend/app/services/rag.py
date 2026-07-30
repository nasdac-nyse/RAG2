from typing import Any

from app.config import Settings
from app.core.logging import get_logger
from app.services.llm.base import BaseLLMProvider
from app.services.vector_store import VectorStoreService

logger = get_logger(__name__)


class RAGService:
    def __init__(
        self,
        vector_store: VectorStoreService,
        llm_provider: BaseLLMProvider,
        settings: Settings,
    ):
        self.vector_store = vector_store
        self.llm = llm_provider
        self.settings = settings

    async def retrieve_context(
        self,
        project_id: int,
        query: str,
        vendor_id: int | None = None,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        return await self.vector_store.query(
            project_id=project_id,
            query_text=query,
            top_k=top_k or self.settings.top_k_retrieval,
            vendor_id=vendor_id,
        )

    def format_context(self, chunks: list[dict[str, Any]]) -> str:
        if not chunks:
            return "NO RETRIEVED CONTEXT AVAILABLE."

        parts: list[str] = []
        for i, chunk in enumerate(chunks, 1):
            meta = chunk.get("metadata", {})
            page = meta.get("page_number", -1)
            page_str = str(page) if page and page > 0 else "N/A"
            parts.append(
                f"--- CHUNK {i} ---\n"
                f"Chunk ID: {chunk.get('chunk_id', 'unknown')}\n"
                f"Document: {meta.get('document_name', 'unknown')}\n"
                f"Page: {page_str}\n"
                f"Section: {meta.get('section') or meta.get('heading') or 'N/A'}\n"
                f"URL: {meta.get('url') or 'N/A'}\n"
                f"Vendor: {meta.get('vendor_name', 'unknown')}\n"
                f"Content:\n{chunk.get('text', '')}\n"
            )
        return "\n".join(parts)

    async def retrieve_and_format(
        self,
        project_id: int,
        query: str,
        vendor_id: int | None = None,
        top_k: int | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        chunks = await self.retrieve_context(project_id, query, vendor_id, top_k)
        return self.format_context(chunks), chunks

    async def retrieve_vendor_full_context(
        self, project_id: int, vendor_id: int, limit: int = 500
    ) -> tuple[str, list[dict[str, Any]]]:
        chunks = await self.vector_store.get_all_vendor_chunks(
            project_id, vendor_id, limit=limit
        )
        return self.format_context(chunks), chunks

    NO_CONTEXT_SYSTEM_SUFFIX = (
        "\n\nCRITICAL RULES:\n"
        "- You MUST ONLY use information from the RETRIEVED CONTEXT below.\n"
        "- Do NOT use any prior knowledge, training data, or assumptions.\n"
        "- If the context does not contain evidence for a feature, do NOT include it.\n"
        "- Every feature MUST have a direct supporting quote from the context.\n"
        "- No evidence = No feature.\n"
        "- Prefer 'not_found' over guessing.\n"
    )
