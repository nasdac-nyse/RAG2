import hashlib
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class DocumentChunk:
    chunk_id: str
    text: str
    vendor_id: int
    vendor_name: str
    document_id: int
    document_name: str
    page_number: int | None = None
    heading: str | None = None
    section: str | None = None
    url: str | None = None
    metadata: dict = field(default_factory=dict)


class DocumentProcessor:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.chunk_size = settings.chunk_size
        self.chunk_overlap = settings.chunk_overlap

    async def process_file(
        self,
        file_path: str,
        doc_type: str,
        vendor_id: int,
        vendor_name: str,
        document_id: int,
        document_name: str,
        source_url: str | None = None,
    ) -> list[DocumentChunk]:
        path = Path(file_path)
        ext = doc_type.lower()

        if ext == "pdf":
            pages = self._extract_pdf(path)
        elif ext == "docx":
            pages = self._extract_docx(path)
        elif ext == "pptx":
            pages = self._extract_pptx(path)
        elif ext in ("txt", "markdown", "pasted_text"):
            pages = self._extract_text_file(path)
        elif ext == "html":
            pages = self._extract_html_file(path)
        else:
            pages = self._extract_text_file(path)

        chunks: list[DocumentChunk] = []
        for page_num, page_content in pages:
            page_chunks = self._chunk_text(page_content)
            for chunk_text in page_chunks:
                chunks.append(
                    DocumentChunk(
                        chunk_id=str(uuid.uuid4()),
                        text=chunk_text,
                        vendor_id=vendor_id,
                        vendor_name=vendor_name,
                        document_id=document_id,
                        document_name=document_name,
                        page_number=page_num,
                        url=source_url,
                        metadata={"doc_type": ext},
                    )
                )
        logger.info(
            "Processed %s: %d pages -> %d chunks",
            document_name,
            len(pages),
            len(chunks),
        )
        return chunks

    async def process_url_content(
        self,
        html_content: str,
        vendor_id: int,
        vendor_name: str,
        document_id: int,
        document_name: str,
        url: str,
    ) -> list[DocumentChunk]:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html_content, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)
        headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])]

        chunks: list[DocumentChunk] = []
        for chunk_text in self._chunk_text(text):
            heading = headings[0] if headings else None
            chunks.append(
                DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    text=chunk_text,
                    vendor_id=vendor_id,
                    vendor_name=vendor_name,
                    document_id=document_id,
                    document_name=document_name,
                    heading=heading,
                    url=url,
                    metadata={"doc_type": "url"},
                )
            )
        return chunks

    async def process_pasted_text(
        self,
        content: str,
        vendor_id: int,
        vendor_name: str,
        document_id: int,
        document_name: str,
    ) -> list[DocumentChunk]:
        chunks: list[DocumentChunk] = []
        for chunk_text in self._chunk_text(content):
            chunks.append(
                DocumentChunk(
                    chunk_id=str(uuid.uuid4()),
                    text=chunk_text,
                    vendor_id=vendor_id,
                    vendor_name=vendor_name,
                    document_id=document_id,
                    document_name=document_name,
                    metadata={"doc_type": "pasted_text"},
                )
            )
        return chunks

    def _extract_pdf(self, path: Path) -> list[tuple[int | None, str]]:
        from pypdf import PdfReader

        pages: list[tuple[int | None, str]] = []
        reader = PdfReader(str(path))
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if not text.strip():
                text = self._ocr_pdf_page(path, i)
            if text.strip():
                pages.append((i, text))
        return pages

    def _ocr_pdf_page(self, path: Path, page_num: int) -> str:
        try:
            from pdf2image import convert_from_path
            import pytesseract

            if self.settings.tesseract_cmd:
                pytesseract.pytesseract.tesseract_cmd = self.settings.tesseract_cmd

            images = convert_from_path(str(path), first_page=page_num, last_page=page_num)
            if images:
                return pytesseract.image_to_string(images[0])
        except Exception as e:
            logger.warning("OCR failed for page %d of %s: %s", page_num, path, e)
        return ""

    def _extract_docx(self, path: Path) -> list[tuple[int | None, str]]:
        from docx import Document as DocxDocument

        doc = DocxDocument(str(path))
        sections: list[str] = []
        current: list[str] = []
        current_heading: str | None = None

        for para in doc.paragraphs:
            if para.style and para.style.name.startswith("Heading"):
                if current:
                    sections.append((current_heading, "\n".join(current)))
                current_heading = para.text
                current = [para.text]
            elif para.text.strip():
                current.append(para.text)

        if current:
            sections.append((current_heading, "\n".join(current)))

        if not sections:
            full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            return [(None, full_text)] if full_text else []

        return [(i + 1, text) for i, (_, text) in enumerate(sections)]

    def _extract_pptx(self, path: Path) -> list[tuple[int | None, str]]:
        from pptx import Presentation

        prs = Presentation(str(path))
        pages: list[tuple[int | None, str]] = []
        for i, slide in enumerate(prs.slides, start=1):
            texts: list[str] = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    texts.append(shape.text)
            if texts:
                pages.append((i, "\n".join(texts)))
        return pages

    def _extract_text_file(self, path: Path) -> list[tuple[int | None, str]]:
        text = path.read_text(encoding="utf-8", errors="ignore")
        return [(None, text)] if text.strip() else []

    def _extract_html_file(self, path: Path) -> list[tuple[int | None, str]]:
        from bs4 import BeautifulSoup

        html = path.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(separator="\n", strip=True)
        return [(None, text)] if text.strip() else []

    def _chunk_text(self, text: str) -> list[str]:
        text = re.sub(r"\n{3,}", "\n\n", text.strip())
        if not text:
            return []

        if len(text) <= self.chunk_size:
            return [text]

        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = start + self.chunk_size
            if end >= len(text):
                chunks.append(text[start:].strip())
                break

            break_point = text.rfind("\n\n", start, end)
            if break_point == -1:
                break_point = text.rfind(". ", start, end)
            if break_point == -1 or break_point <= start:
                break_point = end

            chunk = text[start:break_point].strip()
            if chunk:
                chunks.append(chunk)
            start = max(break_point - self.chunk_overlap, start + 1)

        return chunks

    @staticmethod
    def compute_hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()
