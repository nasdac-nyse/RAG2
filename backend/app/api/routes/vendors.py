from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.database import Vendor
from app.models.schemas import VendorCreate, VendorResponse

router = APIRouter(prefix="/projects/{project_id}/vendors", tags=["vendors"])


@router.get("", response_model=list[VendorResponse])
async def list_vendors(project_id: int, db: AsyncSession = Depends(get_db)):
    from app.models.database import Document

    result = await db.execute(
        select(Vendor).where(Vendor.project_id == project_id).order_by(Vendor.name)
    )
    vendors = result.scalars().all()
    responses = []
    for v in vendors:
        doc_count = await db.scalar(
            select(func.count(Document.id)).where(Document.vendor_id == v.id)
        )
        responses.append(
            VendorResponse(
                id=v.id,
                project_id=v.project_id,
                name=v.name,
                created_at=v.created_at,
                document_count=doc_count or 0,
            )
        )
    return responses


@router.post("", response_model=VendorResponse, status_code=201)
async def create_vendor(
    project_id: int, data: VendorCreate, db: AsyncSession = Depends(get_db)
):
    vendor = Vendor(project_id=project_id, name=data.name)
    db.add(vendor)
    await db.flush()
    await db.refresh(vendor)
    return VendorResponse(
        id=vendor.id,
        project_id=vendor.project_id,
        name=vendor.name,
        created_at=vendor.created_at,
        document_count=0,
    )


@router.delete("/{vendor_id}", status_code=204)
async def delete_vendor(
    project_id: int, vendor_id: int, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Vendor).where(Vendor.id == vendor_id, Vendor.project_id == project_id)
    )
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise HTTPException(404, "Vendor not found")
    await db.delete(vendor)
