from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analysis, documents, exports, projects_router, vendors
from app.config import get_settings
from app.core.database import Base, engine
from app.core.logging import setup_logging
from app.models.schemas import LLMConfigResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.debug)

    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
    Path("./data").mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="Evidence-Based Product Feature Intelligence Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(projects_router.router, prefix="/api")
    app.include_router(vendors.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(analysis.router, prefix="/api")
    app.include_router(exports.router, prefix="/api")

    @app.get("/api/health")
    async def health():
        return {"status": "healthy", "app": settings.app_name}

    @app.get("/api/config/llm", response_model=LLMConfigResponse)
    async def llm_config():
        return LLMConfigResponse(
            provider=settings.llm_provider,
            model=settings.llm_model,
            embedding_model=settings.embedding_model,
        )

    return app


app = create_app()
