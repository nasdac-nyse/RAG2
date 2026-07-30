from app.core.logging import get_logger
from app.models.schemas import (
    ExtractedFeature,
    ExtractionAgentOutput,
    FeatureEvidence,
    VendorExtractionResult,
)
from app.services.agents.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    EXTRACTION_USER_TEMPLATE,
)
from app.services.rag import RAGService
from app.services.llm.base import BaseLLMProvider

logger = get_logger(__name__)

EXTRACTION_QUERIES = [
    "security features detection monitoring capabilities",
    "authentication RBAC access control permissions",
    "API SDK CLI integration deployment",
    "compliance audit logging reporting dashboards",
    "threat intelligence scanning vulnerability assessment",
    "automation workflow notifications alerting",
    "asset discovery ASM attack surface management",
    "dark web monitoring credential brand protection takedown",
    "cloud support deployment architecture",
    "administration policy management user management",
    "export search filtering data management",
    "risk scoring analytics",
]


class FeatureExtractionAgent:
    def __init__(self, rag: RAGService, llm: BaseLLMProvider):
        self.rag = rag
        self.llm = llm

    async def extract_vendor_features(
        self,
        project_id: int,
        vendor_id: int,
        vendor_name: str,
        doc_count: int,
    ) -> VendorExtractionResult:
        all_chunks: list[dict] = []
        seen_chunk_ids: set[str] = set()

        for query in EXTRACTION_QUERIES:
            _, chunks = await self.rag.retrieve_and_format(
                project_id, query, vendor_id=vendor_id, top_k=8
            )
            for chunk in chunks:
                cid = chunk.get("chunk_id", "")
                if cid and cid not in seen_chunk_ids:
                    seen_chunk_ids.add(cid)
                    all_chunks.append(chunk)

        full_context, full_chunks = await self.rag.retrieve_vendor_full_context(
            project_id, vendor_id, limit=300
        )
        for chunk in full_chunks:
            cid = chunk.get("chunk_id", "")
            if cid and cid not in seen_chunk_ids:
                seen_chunk_ids.add(cid)
                all_chunks.append(chunk)

        context = self.rag.format_context(all_chunks)
        if not all_chunks:
            logger.warning("No chunks found for vendor %s", vendor_name)
            return VendorExtractionResult(
                vendor_id=vendor_id,
                vendor_name=vendor_name,
                features=[],
                total_documents_processed=doc_count,
                extraction_notes="No document chunks available for extraction.",
            )

        system = EXTRACTION_SYSTEM_PROMPT + self.rag.NO_CONTEXT_SYSTEM_SUFFIX
        user = EXTRACTION_USER_TEMPLATE.format(
            vendor_name=vendor_name,
            vendor_id=vendor_id,
            doc_count=doc_count,
            context=context,
        )

        result = await self.llm.generate_structured(
            system, user, VendorExtractionResult, temperature=0.0
        )
        validated = self._validate_features(result, vendor_name)
        validated.total_documents_processed = doc_count
        logger.info(
            "Extracted %d features for vendor %s",
            len(validated.features),
            vendor_name,
        )
        return validated

    def _validate_features(
        self, result: VendorExtractionResult, vendor_name: str
    ) -> VendorExtractionResult:
        valid_features: list[ExtractedFeature] = []
        for feature in result.features:
            if not feature.evidence or not feature.evidence.supporting_quote.strip():
                logger.debug("Rejected feature without evidence: %s", feature.feature_name)
                continue
            if feature.evidence.confidence < 0.7:
                logger.debug(
                    "Rejected low-confidence feature: %s (%.2f)",
                    feature.feature_name,
                    feature.evidence.confidence,
                )
                continue
            feature.evidence.vendor = vendor_name
            valid_features.append(feature)

        return VendorExtractionResult(
            vendor_id=result.vendor_id,
            vendor_name=vendor_name,
            features=valid_features,
            total_documents_processed=result.total_documents_processed,
            extraction_notes=result.extraction_notes,
        )

    async def extract_all_vendors(
        self,
        project_id: int,
        vendors: list[dict],
    ) -> ExtractionAgentOutput:
        results: list[VendorExtractionResult] = []
        all_feature_names: dict[str, list[str]] = {}

        for vendor in vendors:
            result = await self.extract_vendor_features(
                project_id=project_id,
                vendor_id=vendor["id"],
                vendor_name=vendor["name"],
                doc_count=vendor.get("doc_count", 0),
            )
            results.append(result)
            for f in result.features:
                key = f.feature_name.lower().strip()
                all_feature_names.setdefault(key, []).append(vendor["name"])

        duplicates = [
            name for name, vendors_list in all_feature_names.items() if len(vendors_list) > 1
        ]
        total = sum(len(r.features) for r in results)

        return ExtractionAgentOutput(
            vendors=results,
            total_features=total,
            duplicates_detected=duplicates,
        )
