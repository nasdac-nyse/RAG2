import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.database import get_db
from app.models.database import Document, DocumentType, Vendor
from app.models.schemas import DocumentResponse, PasteTextRequest, UrlRequest
from app.services.document_processor import DocumentProcessor

router = APIRouter(
    prefix="/projects/{project_id}/vendors/{vendor_id}/documents",
    tags=["documents"],
)

DOC_TYPE_MAP = {
    ".pdf": DocumentType.PDF,
    ".docx": DocumentType.DOCX,
    ".pptx": DocumentType.PPTX,
    ".txt": DocumentType.TXT,
    ".md": DocumentType.MARKDOWN,
    ".html": DocumentType.HTML,
    ".htm": DocumentType.HTML,
}


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    project_id: int, vendor_id: int, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Document)
        .where(Document.vendor_id == vendor_id)
        .order_by(Document.created_at.desc())
    )
    docs = result.scalars().all()
    return [
        DocumentResponse(
            id=d.id,
            vendor_id=d.vendor_id,
            name=d.name,
            doc_type=d.doc_type.value,
            source_url=d.source_url,
            page_count=d.page_count,
            chunk_count=d.chunk_count,
            processed=d.processed,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.post("/upload", response_model=DocumentResponse, status_code=201)
async def upload_document(
    project_id: int,
    vendor_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    await _verify_vendor(db, project_id, vendor_id)

    ext = Path(file.filename or "unknown").suffix.lower()
    doc_type = DOC_TYPE_MAP.get(ext)
    if not doc_type:
        raise HTTPException(400, f"Unsupported file type: {ext}")

    upload_dir = Path(settings.upload_dir) / str(project_id) / str(vendor_id)
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    file_path = upload_dir / filename

    content = await file.read()
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(content)

    processor = DocumentProcessor(settings)
    content_hash = processor.compute_hash(content)

    doc = Document(
        vendor_id=vendor_id,
        name=file.filename or filename,
        doc_type=doc_type,
        file_path=str(file_path),
        content_hash=content_hash,
    )
    db.add(doc)
    await db.flush()
    await db.refresh(doc)

    return DocumentResponse(
        id=doc.id,
        vendor_id=doc.vendor_id,
        name=doc.name,
        doc_type=doc.doc_type.value,
        source_url=doc.source_url,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        processed=doc.processed,
        created_at=doc.created_at,
    )


@router.post("/paste", response_model=DocumentResponse, status_code=201)
async def paste_text(
    project_id: int,
    vendor_id: int,
    data: PasteTextRequest,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    await _verify_vendor(db, project_id, vendor_id)

    upload_dir = Path(settings.upload_dir) / str(project_id) / str(vendor_id)
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}.txt"
    file_path = upload_dir / filename
    async with aiofiles.open(file_path, "w", encoding="utf-8") as f:
        await f.write(data.content)

    doc = Document(
        vendor_id=vendor_id,
        name=data.name,
        doc_type=DocumentType.PASTED_TEXT,
        file_path=str(file_path),
    )
    db.add(doc)
    await db.flush()
    await db.refresh(doc)

    return DocumentResponse(
        id=doc.id,
        vendor_id=doc.vendor_id,
        name=doc.name,
        doc_type=doc.doc_type.value,
        source_url=doc.source_url,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        processed=doc.processed,
        created_at=doc.created_at,
    )


@router.post("/url", response_model=DocumentResponse, status_code=201)
async def add_url(
    project_id: int,
    vendor_id: int,
    data: UrlRequest,
    db: AsyncSession = Depends(get_db),
):
    await _verify_vendor(db, project_id, vendor_id)

    doc = Document(
        vendor_id=vendor_id,
        name=data.name,
        doc_type=DocumentType.URL,
        source_url=data.url,
    )
    db.add(doc)
    await db.flush()
    await db.refresh(doc)

    return DocumentResponse(
        id=doc.id,
        vendor_id=doc.vendor_id,
        name=doc.name,
        doc_type=doc.doc_type.value,
        source_url=doc.source_url,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        processed=doc.processed,
        created_at=doc.created_at,
    )


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    project_id: int,
    vendor_id: int,
    document_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id, Document.vendor_id == vendor_id
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    if doc.file_path:
        path = Path(doc.file_path)
        if path.exists():
            path.unlink()
    await db.delete(doc)


async def _verify_vendor(db: AsyncSession, project_id: int, vendor_id: int):
    result = await db.execute(
        select(Vendor).where(Vendor.id == vendor_id, Vendor.project_id == project_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(404, "Vendor not found")
