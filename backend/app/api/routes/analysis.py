from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.database import AsyncSessionLocal, get_db
from app.core.dependencies import get_llm_provider, get_rag_service, get_vector_store
from app.models.database import AnalysisLog, AnalysisRun, AnalysisStage, Revision
from app.models.schemas import (
    AnalysisLogResponse,
    AnalysisRunRequest,
    AnalysisRunResponse,
    FullAnalysisResult,
    RevisionResponse,
)
from app.services.pipeline import AnalysisPipeline

router = APIRouter(prefix="/projects/{project_id}/analysis", tags=["analysis"])


@router.post("/run", response_model=AnalysisRunResponse, status_code=202)
async def start_analysis(
    project_id: int,
    data: AnalysisRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    run = AnalysisRun(
        project_id=project_id,
        stage=AnalysisStage.INGESTION,
        status="queued",
        progress=0,
        message="Analysis queued",
    )
    db.add(run)
    await db.flush()
    await db.refresh(run)

    background_tasks.add_task(
        _run_analysis_background,
        project_id,
        run.id,
        data.skip_ingestion,
        data.skip_extraction,
        data.rerun_normalization_only,
    )

    return AnalysisRunResponse(
        id=run.id,
        project_id=run.project_id,
        stage=run.stage.value if hasattr(run.stage, "value") else str(run.stage),
        status=run.status,
        progress=run.progress,
        message=run.message,
        error=run.error,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
    )


async def _run_analysis_background(
    project_id: int,
    run_id: int,
    skip_ingestion: bool,
    skip_extraction: bool,
    rerun_normalization_only: bool,
):
    settings = get_settings()
    pipeline = AnalysisPipeline(
        settings=settings,
        rag=get_rag_service(),
        llm=get_llm_provider(),
        vector_store=get_vector_store(),
    )
    async with AsyncSessionLocal() as db:
        try:
            await pipeline.run(
                db,
                project_id,
                run_id=run_id,
                skip_ingestion=skip_ingestion,
                skip_extraction=skip_extraction,
                rerun_normalization_only=rerun_normalization_only,
            )
            await db.commit()
        except Exception as e:
            await db.rollback()
            run = await db.get(AnalysisRun, run_id)
            if run:
                run.status = "failed"
                run.error = str(e)
                await db.commit()


@router.get("/runs", response_model=list[AnalysisRunResponse])
async def list_runs(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AnalysisRun)
        .where(AnalysisRun.project_id == project_id)
        .order_by(AnalysisRun.created_at.desc())
    )
    runs = result.scalars().all()
    return [
        AnalysisRunResponse(
            id=r.id,
            project_id=r.project_id,
            stage=r.stage.value if hasattr(r.stage, "value") else str(r.stage),
            status=r.status,
            progress=r.progress,
            message=r.message,
            error=r.error,
            started_at=r.started_at,
            completed_at=r.completed_at,
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get("/runs/{run_id}", response_model=AnalysisRunResponse)
async def get_run(project_id: int, run_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AnalysisRun).where(
            AnalysisRun.id == run_id, AnalysisRun.project_id == project_id
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(404, "Analysis run not found")
    return AnalysisRunResponse(
        id=run.id,
        project_id=run.project_id,
        stage=run.stage.value if hasattr(run.stage, "value") else str(run.stage),
        status=run.status,
        progress=run.progress,
        message=run.message,
        error=run.error,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
    )


@router.get("/runs/{run_id}/logs", response_model=list[AnalysisLogResponse])
async def get_run_logs(
    project_id: int, run_id: int, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(AnalysisLog)
        .where(AnalysisLog.analysis_run_id == run_id)
        .order_by(AnalysisLog.created_at)
    )
    logs = result.scalars().all()
    return [
        AnalysisLogResponse(
            id=l.id,
            level=l.level,
            message=l.message,
            details=l.details,
            created_at=l.created_at,
        )
        for l in logs
    ]


@router.get("/results", response_model=FullAnalysisResult)
async def get_latest_results(project_id: int, db: AsyncSession = Depends(get_db)):
    from app.models.schemas import (
        ComparisonAgentOutput,
        ExtractionAgentOutput,
        NormalizationAgentOutput,
    )

    # Prefer the latest completed run
    result = await db.execute(
        select(AnalysisRun)
        .where(
            AnalysisRun.project_id == project_id,
            AnalysisRun.status == "completed",
        )
        .order_by(AnalysisRun.created_at.desc())
        .limit(1)
    )
    run = result.scalar_one_or_none()

    # Fallback: latest run that has any stored results (e.g. partial completion)
    if not run:
        result = await db.execute(
            select(AnalysisRun)
            .where(AnalysisRun.project_id == project_id)
            .order_by(AnalysisRun.created_at.desc())
        )
        for candidate in result.scalars().all():
            if candidate.extraction_result or candidate.comparison_result:
                run = candidate
                break

    if not run:
        # Check if a run exists but failed — give a helpful error
        latest = await db.execute(
            select(AnalysisRun)
            .where(AnalysisRun.project_id == project_id)
            .order_by(AnalysisRun.created_at.desc())
            .limit(1)
        )
        failed_run = latest.scalar_one_or_none()
        if failed_run and failed_run.status == "failed":
            raise HTTPException(
                404,
                f"Analysis failed: {failed_run.error or 'Unknown error'}",
            )
        if failed_run and failed_run.status in ("queued", "running", "pending"):
            raise HTTPException(404, "Analysis is still in progress")
        raise HTTPException(404, "No completed analysis found")

    return FullAnalysisResult(
        extraction=ExtractionAgentOutput.model_validate(run.extraction_result)
        if run.extraction_result
        else None,
        normalization=NormalizationAgentOutput.model_validate(run.normalization_result)
        if run.normalization_result
        else None,
        comparison=ComparisonAgentOutput.model_validate(run.comparison_result)
        if run.comparison_result
        else None,
    )


@router.get("/revisions", response_model=list[RevisionResponse])
async def list_revisions(project_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Revision)
        .where(Revision.project_id == project_id)
        .order_by(Revision.version.desc())
    )
    revisions = result.scalars().all()
    return [
        RevisionResponse(
            id=r.id,
            project_id=r.project_id,
            version=r.version,
            note=r.note,
            created_at=r.created_at,
        )
        for r in revisions
    ]


@router.get("/revisions/{version}", response_model=FullAnalysisResult)
async def get_revision(
    project_id: int, version: int, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Revision).where(
            Revision.project_id == project_id, Revision.version == version
        )
    )
    revision = result.scalar_one_or_none()
    if not revision:
        raise HTTPException(404, "Revision not found")
    return FullAnalysisResult.model_validate(revision.snapshot)
