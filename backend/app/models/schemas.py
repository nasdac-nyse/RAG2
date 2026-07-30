from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    PROCESSING = "processing"
    EXTRACTING = "extracting"
    NORMALIZING = "normalizing"
    COMPARING = "comparing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    PPTX = "pptx"
    TXT = "txt"
    MARKDOWN = "markdown"
    HTML = "html"
    URL = "url"
    PASTED_TEXT = "pasted_text"


class FeaturePresence(str, Enum):
    SUPPORTED = "supported"
    NOT_FOUND = "not_found"


# --- Request/Response Schemas ---


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str | None
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    vendor_count: int = 0
    document_count: int = 0

    model_config = {"from_attributes": True}


class VendorCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class VendorResponse(BaseModel):
    id: int
    project_id: int
    name: str
    created_at: datetime
    document_count: int = 0

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: int
    vendor_id: int
    name: str
    doc_type: DocumentType
    source_url: str | None
    page_count: int
    chunk_count: int
    processed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PasteTextRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=512)
    content: str = Field(..., min_length=10)


class UrlRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=512)
    url: str = Field(..., min_length=5)


class AnalysisRunRequest(BaseModel):
    skip_ingestion: bool = False
    skip_extraction: bool = False
    rerun_normalization_only: bool = False


class AnalysisLogResponse(BaseModel):
    id: int
    level: str
    message: str
    details: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AnalysisRunResponse(BaseModel):
    id: int
    project_id: int
    stage: str
    status: str
    progress: int
    message: str | None
    error: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RevisionResponse(BaseModel):
    id: int
    project_id: int
    version: int
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Agent Output Schemas ---


class FeatureEvidence(BaseModel):
    vendor: str
    feature_name: str
    description: str
    supporting_quote: str = Field(..., min_length=1)
    source_document: str
    page_number: int | None = None
    section: str | None = None
    url: str | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    chunk_id: str | None = None

    @field_validator("supporting_quote")
    @classmethod
    def quote_must_not_be_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Supporting quote cannot be empty")
        return v.strip()


class ExtractedFeature(BaseModel):
    feature_name: str
    category: str | None = None
    description: str
    evidence: FeatureEvidence


class VendorExtractionResult(BaseModel):
    vendor_id: int
    vendor_name: str
    features: list[ExtractedFeature]
    total_documents_processed: int
    extraction_notes: str | None = None


class ExtractionAgentOutput(BaseModel):
    vendors: list[VendorExtractionResult]
    total_features: int
    duplicates_detected: list[str] = Field(default_factory=list)


class NormalizedFeatureGroup(BaseModel):
    canonical_name: str
    category: str | None = None
    description: str
    aliases: list[str] = Field(default_factory=list)
    vendor_mappings: dict[str, list[str]] = Field(default_factory=dict)
    merge_confidence: float = Field(..., ge=0.0, le=1.0)
    merge_rationale: str | None = None


class NormalizationAgentOutput(BaseModel):
    normalized_features: list[NormalizedFeatureGroup]
    unmerged_features: list[str] = Field(default_factory=list)
    conflicts_detected: list[dict[str, Any]] = Field(default_factory=list)


class FeatureComparisonRow(BaseModel):
    feature: str
    category: str | None = None
    vendor_presence: dict[str, FeaturePresence]
    vendor_evidence: dict[str, FeatureEvidence | None] = Field(default_factory=dict)


class VendorSummary(BaseModel):
    vendor_name: str
    total_features_found: int
    unique_features: list[str]
    categories: dict[str, int] = Field(default_factory=dict)


class ComparisonStatistics(BaseModel):
    total_features: int
    unique_features: dict[str, int]
    common_features: list[str]
    missing_features: dict[str, list[str]]
    vendor_coverage: dict[str, float]


class ComparisonAgentOutput(BaseModel):
    executive_summary: str
    comparison_table: list[FeatureComparisonRow]
    vendor_summaries: list[VendorSummary]
    evidence_table: list[FeatureEvidence]
    unique_features: dict[str, list[str]]
    common_features: list[str]
    missing_features: dict[str, list[str]]
    statistics: ComparisonStatistics
    quality_checks: dict[str, bool] = Field(default_factory=dict)


class FullAnalysisResult(BaseModel):
    extraction: ExtractionAgentOutput | None = None
    normalization: NormalizationAgentOutput | None = None
    comparison: ComparisonAgentOutput | None = None


class ExportFormat(str, Enum):
    CSV = "csv"
    EXCEL = "excel"
    MARKDOWN = "markdown"
    PDF = "pdf"


class LLMConfigResponse(BaseModel):
    provider: str
    model: str
    embedding_model: str
