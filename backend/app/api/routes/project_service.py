from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import Document, Project, Vendor
from app.models.schemas import ProjectCreate, ProjectResponse, ProjectUpdate


async def list_projects(db: AsyncSession) -> list[ProjectResponse]:
    result = await db.execute(
        select(Project).order_by(Project.updated_at.desc())
    )
    projects = result.scalars().all()
    responses = []
    for p in projects:
        vendor_count = await db.scalar(
            select(func.count(Vendor.id)).where(Vendor.project_id == p.id)
        )
        doc_count = await db.scalar(
            select(func.count(Document.id))
            .join(Vendor)
            .where(Vendor.project_id == p.id)
        )
        responses.append(
            ProjectResponse(
                id=p.id,
                name=p.name,
                description=p.description,
                status=p.status.value,
                created_at=p.created_at,
                updated_at=p.updated_at,
                vendor_count=vendor_count or 0,
                document_count=doc_count or 0,
            )
        )
    return responses


async def get_project(db: AsyncSession, project_id: int) -> ProjectResponse | None:
    result = await db.execute(select(Project).where(Project.id == project_id))
    p = result.scalar_one_or_none()
    if not p:
        return None
    vendor_count = await db.scalar(
        select(func.count(Vendor.id)).where(Vendor.project_id == p.id)
    )
    doc_count = await db.scalar(
        select(func.count(Document.id)).join(Vendor).where(Vendor.project_id == p.id)
    )
    return ProjectResponse(
        id=p.id,
        name=p.name,
        description=p.description,
        status=p.status.value,
        created_at=p.created_at,
        updated_at=p.updated_at,
        vendor_count=vendor_count or 0,
        document_count=doc_count or 0,
    )


async def create_project(db: AsyncSession, data: ProjectCreate) -> Project:
    project = Project(name=data.name, description=data.description)
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return project


async def update_project(
    db: AsyncSession, project_id: int, data: ProjectUpdate
) -> Project | None:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        return None
    if data.name is not None:
        project.name = data.name
    if data.description is not None:
        project.description = data.description
    await db.flush()
    return project


async def delete_project(db: AsyncSession, project_id: int) -> bool:
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        return False
    await db.delete(project)
    return True
