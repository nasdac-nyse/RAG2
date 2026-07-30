from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.database import AnalysisRun
from app.models.schemas import ComparisonAgentOutput, ExportFormat
from app.services.export_service import ExportService

router = APIRouter(prefix="/projects/{project_id}/export", tags=["export"])


@router.get("/{format}")
async def export_comparison(
    project_id: int,
    format: ExportFormat,
    db: AsyncSession = Depends(get_db),
):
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
    if not run or not run.comparison_result:
        raise HTTPException(404, "No comparison results to export")

    comparison = ComparisonAgentOutput.model_validate(run.comparison_result)
    exporter = ExportService()

    if format == ExportFormat.CSV:
        content = exporter.export_csv(comparison)
        return Response(
            content=content,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=battle_card.csv"},
        )
    elif format == ExportFormat.EXCEL:
        content = exporter.export_excel(comparison)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=battle_card.xlsx"},
        )
    elif format == ExportFormat.MARKDOWN:
        content = exporter.export_markdown(comparison)
        return Response(
            content=content,
            media_type="text/markdown",
            headers={"Content-Disposition": "attachment; filename=battle_card.md"},
        )
    elif format == ExportFormat.PDF:
        content = exporter.export_pdf(comparison)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=battle_card.pdf"},
        )

    raise HTTPException(400, "Unsupported format")
