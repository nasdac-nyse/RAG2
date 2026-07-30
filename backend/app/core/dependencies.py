from functools import lru_cache

from app.config import Settings, get_settings
from app.services.llm.factory import LLMFactory
from app.services.llm.base import BaseLLMProvider
from app.services.rag import RAGService
from app.services.vector_store import VectorStoreService


@lru_cache
def get_llm_provider() -> BaseLLMProvider:
    settings = get_settings()
    return LLMFactory.create(settings)


@lru_cache
def get_vector_store() -> VectorStoreService:
    settings = get_settings()
    return VectorStoreService(settings)


def get_rag_service() -> RAGService:
    return RAGService(
        vector_store=get_vector_store(),
        llm_provider=get_llm_provider(),
        settings=get_settings(),
    )


def get_app_settings() -> Settings:
    return get_settings()
