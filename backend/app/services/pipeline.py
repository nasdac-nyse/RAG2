import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.core.logging import get_logger
from app.models.database import (
    AnalysisLog,
    AnalysisRun,
    AnalysisStage,
    Document,
    Project,
    ProjectStatus,
    Revision,
    Vendor,
)
from app.models.schemas import FullAnalysisResult
from app.services.agents.comparison_agent import ComparisonAgent
from app.services.agents.extraction_agent import FeatureExtractionAgent
from app.services.agents.normalization_agent import FeatureNormalizationAgent
from app.services.document_processor import DocumentProcessor
from app.services.llm.base import BaseLLMProvider
from app.services.rag import RAGService
from app.services.vector_store import VectorStoreService

logger = get_logger(__name__)


class AnalysisPipeline:
    def __init__(
        self,
        settings: Settings,
        rag: RAGService,
        llm: BaseLLMProvider,
        vector_store: VectorStoreService,
    ):
        self.settings = settings
        self.rag = rag
        self.llm = llm
        self.vector_store = vector_store
        self.doc_processor = DocumentProcessor(settings)
        self.extraction_agent = FeatureExtractionAgent(rag, llm)
        self.normalization_agent = FeatureNormalizationAgent(llm)
        self.comparison_agent = ComparisonAgent(llm)

    async def run(
        self,
        db: AsyncSession,
        project_id: int,
        run_id: int | None = None,
        skip_ingestion: bool = False,
        skip_extraction: bool = False,
        rerun_normalization_only: bool = False,
    ) -> FullAnalysisResult:
        project = await self._get_project(db, project_id)

        if run_id:
            run = await db.get(AnalysisRun, run_id)
            if not run or run.project_id != project_id:
                raise ValueError(f"Analysis run {run_id} not found for project {project_id}")
            run.status = "running"
            run.stage = AnalysisStage.INGESTION
            if not run.started_at:
                run.started_at = datetime.now(timezone.utc)
        else:
            run = await self._create_run(db, project_id, AnalysisStage.INGESTION)

        try:
            project.status = ProjectStatus.PROCESSING
            await db.flush()

            extraction_data = None
            normalization_data = None

            if rerun_normalization_only:
                prev_run = await self._get_latest_completed_run(db, project_id)
                if not prev_run or not prev_run.extraction_result:
                    raise ValueError(
                        "No previous extraction results found. Run full analysis first."
                    )
                from app.models.schemas import ExtractionAgentOutput

                extraction_data = ExtractionAgentOutput.model_validate(
                    prev_run.extraction_result
                )
                await self._log(db, run, "info", "Skipping ingestion and extraction (rerun normalization)")
            else:
                if not skip_ingestion:
                    await self._run_ingestion(db, project, run)
                else:
                    await self._log(db, run, "info", "Skipping document ingestion")

                if not skip_extraction:
                    extraction_data = await self._run_extraction(db, project, run)
                else:
                    prev_run = await self._get_latest_completed_run(db, project_id)
                    if prev_run and prev_run.extraction_result:
                        from app.models.schemas import ExtractionAgentOutput

                        extraction_data = ExtractionAgentOutput.model_validate(
                            prev_run.extraction_result
                        )

            if extraction_data:
                run.extraction_result = extraction_data.model_dump()
                normalization_data = await self._run_normalization(
                    db, project, run, extraction_data
                )
                run.normalization_result = normalization_data.model_dump()

            if extraction_data and normalization_data:
                comparison_data = await self._run_comparison(
                    db, project, run, extraction_data, normalization_data
                )
                run.comparison_result = comparison_data.model_dump()
            else:
                comparison_data = None

            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            run.progress = 100
            project.status = ProjectStatus.COMPLETED

            await self._save_revision(db, project_id, FullAnalysisResult(
                extraction=extraction_data,
                normalization=normalization_data,
                comparison=comparison_data,
            ))

            await db.flush()
            return FullAnalysisResult(
                extraction=extraction_data,
                normalization=normalization_data,
                comparison=comparison_data,
            )

        except Exception as e:
            logger.exception("Analysis pipeline failed for project %d", project_id)
            run.status = "failed"
            run.error = str(e)
            project.status = ProjectStatus.FAILED
            await self._log(db, run, "error", f"Pipeline failed: {e}")
            await db.flush()
            raise

    async def _run_ingestion(
        self, db: AsyncSession, project: Project, run: AnalysisRun
    ) -> None:
        run.stage = AnalysisStage.INGESTION
        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        await self._log(db, run, "info", "Starting document ingestion")

        total_docs = sum(len(v.documents) for v in project.vendors)
        processed = 0

        for vendor in project.vendors:
            for doc in vendor.documents:
                if doc.processed and doc.chunk_count > 0:
                    processed += 1
                    continue

                chunks = []
                if doc.file_path and Path(doc.file_path).exists():
                    chunks = await self.doc_processor.process_file(
                        file_path=doc.file_path,
                        doc_type=doc.doc_type.value,
                        vendor_id=vendor.id,
                        vendor_name=vendor.name,
                        document_id=doc.id,
                        document_name=doc.name,
                        source_url=doc.source_url,
                    )
                elif doc.source_url and doc.doc_type.value == "url":
                    content = await self._fetch_url(doc.source_url)
                    if content:
                        chunks = await self.doc_processor.process_url_content(
                            html_content=content,
                            vendor_id=vendor.id,
                            vendor_name=vendor.name,
                            document_id=doc.id,
                            document_name=doc.name,
                            url=doc.source_url,
                        )
                elif doc.file_path:
                    pasted = Path(doc.file_path).read_text(encoding="utf-8", errors="ignore")
                    chunks = await self.doc_processor.process_pasted_text(
                        content=pasted,
                        vendor_id=vendor.id,
                        vendor_name=vendor.name,
                        document_id=doc.id,
                        document_name=doc.name,
                    )

                if chunks:
                    count = await self.vector_store.add_chunks(project.id, chunks)
                    doc.chunk_count = count
                    doc.page_count = len({c.page_number for c in chunks if c.page_number})
                doc.processed = True
                processed += 1
                run.progress = int((processed / max(total_docs, 1)) * 30)
                await self._log(
                    db, run, "info",
                    f"Ingested {doc.name} for {vendor.name}: {doc.chunk_count} chunks",
                )
                await db.flush()

        await self._log(db, run, "info", f"Ingestion complete: {processed} documents")

    async def _run_extraction(
        self, db: AsyncSession, project: Project, run: AnalysisRun
    ):
        from app.models.schemas import ExtractionAgentOutput

        run.stage = AnalysisStage.EXTRACTION
        project.status = ProjectStatus.EXTRACTING
        await self._log(db, run, "info", "Starting feature extraction (Agent 1)")

        vendors_data = [
            {
                "id": v.id,
                "name": v.name,
                "doc_count": len(v.documents),
            }
            for v in project.vendors
        ]

        result = await self.extraction_agent.extract_all_vendors(
            project.id, vendors_data
        )
        run.progress = 60
        await self._log(
            db, run, "info",
            f"Extraction complete: {result.total_features} features from {len(vendors_data)} vendors",
        )
        await db.flush()
        return result

    async def _run_normalization(
        self, db: AsyncSession, project: Project, run: AnalysisRun, extraction_data
    ):
        run.stage = AnalysisStage.NORMALIZATION
        project.status = ProjectStatus.NORMALIZING
        await self._log(db, run, "info", "Starting feature normalization (Agent 2)")

        result = await self.normalization_agent.normalize(extraction_data)
        run.progress = 80
        await self._log(
            db, run, "info",
            f"Normalization complete: {len(result.normalized_features)} canonical features",
        )
        await db.flush()
        return result

    async def _run_comparison(
        self, db: AsyncSession, project: Project, run: AnalysisRun,
        extraction_data, normalization_data,
    ):
        run.stage = AnalysisStage.COMPARISON
        project.status = ProjectStatus.COMPARING
        await self._log(db, run, "info", "Starting comparison generation (Agent 3)")

        result = await self.comparison_agent.compare(extraction_data, normalization_data)
        run.progress = 95
        await self._log(
            db, run, "info",
            f"Comparison complete: {len(result.comparison_table)} features in matrix",
        )
        await db.flush()
        return result

    async def _fetch_url(self, url: str) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                return resp.text
        except Exception as e:
            logger.warning("Failed to fetch URL %s: %s", url, e)
            return None

    async def _get_project(self, db: AsyncSession, project_id: int) -> Project:
        result = await db.execute(
            select(Project)
            .where(Project.id == project_id)
            .options(
                selectinload(Project.vendors).selectinload(Vendor.documents)
            )
        )
        project = result.scalar_one_or_none()
        if not project:
            raise ValueError(f"Project {project_id} not found")
        if len(project.vendors) < 2:
            raise ValueError("At least 2 vendors required for comparison")
        return project

    async def _create_run(
        self, db: AsyncSession, project_id: int, stage: AnalysisStage
    ) -> AnalysisRun:
        run = AnalysisRun(
            project_id=project_id,
            stage=stage,
            status="pending",
            progress=0,
            started_at=datetime.now(timezone.utc),
        )
        db.add(run)
        await db.flush()
        return run

    async def _get_latest_completed_run(
        self, db: AsyncSession, project_id: int
    ) -> AnalysisRun | None:
        result = await db.execute(
            select(AnalysisRun)
            .where(
                AnalysisRun.project_id == project_id,
                AnalysisRun.status == "completed",
            )
            .order_by(AnalysisRun.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _log(
        self,
        db: AsyncSession,
        run: AnalysisRun,
        level: str,
        message: str,
        details: dict | None = None,
    ) -> None:
        log = AnalysisLog(
            analysis_run_id=run.id,
            level=level,
            message=message,
            details=details,
        )
        db.add(log)
        run.message = message
        logger.info("[%s] %s", level.upper(), message)

    async def _save_revision(
        self, db: AsyncSession, project_id: int, result: FullAnalysisResult
    ) -> None:
        count_result = await db.execute(
            select(Revision).where(Revision.project_id == project_id)
        )
        existing = count_result.scalars().all()
        version = len(existing) + 1

        revision = Revision(
            project_id=project_id,
            version=version,
            snapshot=result.model_dump(),
            note=f"Analysis run v{version}",
        )
        db.add(revision)
