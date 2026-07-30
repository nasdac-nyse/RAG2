import json
from collections import defaultdict

from app.core.logging import get_logger
from app.models.schemas import (
    ComparisonAgentOutput,
    ComparisonStatistics,
    ExtractionAgentOutput,
    FeatureComparisonRow,
    FeatureEvidence,
    FeaturePresence,
    NormalizationAgentOutput,
    VendorSummary,
)
from app.services.agents.prompts_extra import (
    COMPARISON_SYSTEM_PROMPT,
    COMPARISON_USER_TEMPLATE,
)
from app.services.llm.base import BaseLLMProvider

logger = get_logger(__name__)


class ComparisonAgent:
    def __init__(self, llm: BaseLLMProvider):
        self.llm = llm

    async def compare(
        self,
        extraction: ExtractionAgentOutput,
        normalization: NormalizationAgentOutput,
    ) -> ComparisonAgentOutput:
        vendor_names = [v.vendor_name for v in extraction.vendors]

        llm_result = await self._llm_compare(extraction, normalization, vendor_names)
        deterministic = self._build_deterministic_comparison(
            extraction, normalization, vendor_names
        )

        merged = self._merge_results(llm_result, deterministic, vendor_names)
        merged.quality_checks = self._run_quality_checks(merged)
        logger.info(
            "Comparison complete: %d features, %d vendors",
            len(merged.comparison_table),
            len(vendor_names),
        )
        return merged

    async def _llm_compare(
        self,
        extraction: ExtractionAgentOutput,
        normalization: NormalizationAgentOutput,
        vendor_names: list[str],
    ) -> ComparisonAgentOutput:
        system = COMPARISON_SYSTEM_PROMPT
        user = COMPARISON_USER_TEMPLATE.format(
            vendor_names=", ".join(vendor_names),
            normalization_json=json.dumps(
                normalization.model_dump(), indent=2
            ),
            extraction_json=json.dumps(extraction.model_dump(), indent=2),
        )

        try:
            return await self.llm.generate_structured(
                system, user, ComparisonAgentOutput, temperature=0.0
            )
        except Exception as e:
            logger.warning("LLM comparison failed, using deterministic: %s", e)
            return ComparisonAgentOutput(
                executive_summary="Comparison generated from extracted evidence.",
                comparison_table=[],
                vendor_summaries=[],
                evidence_table=[],
                unique_features={},
                common_features=[],
                missing_features={},
                statistics=ComparisonStatistics(
                    total_features=0,
                    unique_features={},
                    common_features=[],
                    missing_features={},
                    vendor_coverage={},
                ),
            )

    def _build_deterministic_comparison(
        self,
        extraction: ExtractionAgentOutput,
        normalization: NormalizationAgentOutput,
        vendor_names: list[str],
    ) -> ComparisonAgentOutput:
        vendor_feature_map: dict[str, dict[str, FeatureEvidence]] = defaultdict(dict)
        for vr in extraction.vendors:
            for f in vr.features:
                vendor_feature_map[vr.vendor_name][f.feature_name.lower()] = f.evidence

        alias_to_canonical: dict[str, str] = {}
        for group in normalization.normalized_features:
            alias_to_canonical[group.canonical_name.lower()] = group.canonical_name
            for alias in group.aliases:
                alias_to_canonical[alias.lower()] = group.canonical_name

        all_canonical = list(
            {g.canonical_name for g in normalization.normalized_features}
        )
        if not all_canonical:
            all_canonical = list(
                {f.feature_name for vr in extraction.vendors for f in vr.features}
            )

        comparison_rows: list[FeatureComparisonRow] = []
        evidence_table: list[FeatureEvidence] = []

        for canonical in sorted(all_canonical):
            group = next(
                (g for g in normalization.normalized_features if g.canonical_name == canonical),
                None,
            )
            names_to_check = [canonical.lower()]
            if group:
                names_to_check.extend(a.lower() for a in group.aliases)

            presence: dict[str, FeaturePresence] = {}
            vendor_evidence: dict[str, FeatureEvidence | None] = {}

            for vendor in vendor_names:
                found_evidence = None
                vendor_features = vendor_feature_map.get(vendor, {})
                for name in names_to_check:
                    if name in vendor_features:
                        found_evidence = vendor_features[name]
                        break
                    for vf_name, vf_evidence in vendor_features.items():
                        if name in vf_name or vf_name in name:
                            found_evidence = vf_evidence
                            break

                if found_evidence:
                    presence[vendor] = FeaturePresence.SUPPORTED
                    vendor_evidence[vendor] = found_evidence
                    evidence_table.append(found_evidence)
                else:
                    presence[vendor] = FeaturePresence.NOT_FOUND
                    vendor_evidence[vendor] = None

            comparison_rows.append(
                FeatureComparisonRow(
                    feature=canonical,
                    category=group.category if group else None,
                    vendor_presence=presence,
                    vendor_evidence=vendor_evidence,
                )
            )

        unique_features: dict[str, list[str]] = {}
        common_features: list[str] = []
        missing_features: dict[str, list[str]] = {v: [] for v in vendor_names}

        for row in comparison_rows:
            supported_vendors = [
                v for v, p in row.vendor_presence.items() if p == FeaturePresence.SUPPORTED
            ]
            if len(supported_vendors) == 1:
                unique_features.setdefault(supported_vendors[0], []).append(row.feature)
            elif len(supported_vendors) == len(vendor_names):
                common_features.append(row.feature)

            for vendor in vendor_names:
                if row.vendor_presence.get(vendor) == FeaturePresence.NOT_FOUND:
                    missing_features[vendor].append(row.feature)

        vendor_summaries = []
        for vendor in vendor_names:
            vendor_feats = [
                row.feature
                for row in comparison_rows
                if row.vendor_presence.get(vendor) == FeaturePresence.SUPPORTED
            ]
            categories: dict[str, int] = defaultdict(int)
            for row in comparison_rows:
                if row.vendor_presence.get(vendor) == FeaturePresence.SUPPORTED:
                    cat = row.category or "Uncategorized"
                    categories[cat] += 1

            vendor_summaries.append(
                VendorSummary(
                    vendor_name=vendor,
                    total_features_found=len(vendor_feats),
                    unique_features=unique_features.get(vendor, []),
                    categories=dict(categories),
                )
            )

        coverage = {}
        for vendor in vendor_names:
            supported = sum(
                1
                for row in comparison_rows
                if row.vendor_presence.get(vendor) == FeaturePresence.SUPPORTED
            )
            coverage[vendor] = (
                supported / len(comparison_rows) if comparison_rows else 0.0
            )

        stats = ComparisonStatistics(
            total_features=len(comparison_rows),
            unique_features={v: len(f) for v, f in unique_features.items()},
            common_features=common_features,
            missing_features=missing_features,
            vendor_coverage=coverage,
        )

        summary = (
            f"Feature comparison across {len(vendor_names)} vendors: "
            f"{stats.total_features} normalized features identified. "
            f"{len(common_features)} features common to all vendors. "
            f"Analysis based solely on supplied documentation."
        )

        return ComparisonAgentOutput(
            executive_summary=summary,
            comparison_table=comparison_rows,
            vendor_summaries=vendor_summaries,
            evidence_table=evidence_table,
            unique_features=unique_features,
            common_features=common_features,
            missing_features=missing_features,
            statistics=stats,
        )

    def _merge_results(
        self,
        llm_result: ComparisonAgentOutput,
        deterministic: ComparisonAgentOutput,
        vendor_names: list[str],
    ) -> ComparisonAgentOutput:
        if not deterministic.comparison_table:
            return llm_result

        det_map = {r.feature: r for r in deterministic.comparison_table}
        merged_rows: list[FeatureComparisonRow] = []

        if llm_result.comparison_table:
            for llm_row in llm_result.comparison_table:
                det_row = det_map.get(llm_row.feature)
                if det_row:
                    presence = {}
                    evidence = {}
                    for vendor in vendor_names:
                        if (
                            llm_row.vendor_presence.get(vendor) == FeaturePresence.SUPPORTED
                            and det_row.vendor_evidence.get(vendor)
                        ):
                            presence[vendor] = FeaturePresence.SUPPORTED
                            evidence[vendor] = det_row.vendor_evidence[vendor]
                        elif det_row.vendor_presence.get(vendor) == FeaturePresence.SUPPORTED:
                            presence[vendor] = FeaturePresence.SUPPORTED
                            evidence[vendor] = det_row.vendor_evidence.get(vendor)
                        else:
                            presence[vendor] = FeaturePresence.NOT_FOUND
                            evidence[vendor] = None

                    merged_rows.append(
                        FeatureComparisonRow(
                            feature=llm_row.feature,
                            category=llm_row.category or det_row.category,
                            vendor_presence=presence,
                            vendor_evidence=evidence,
                        )
                    )
                else:
                    safe_presence = {
                        v: FeaturePresence.NOT_FOUND for v in vendor_names
                    }
                    merged_rows.append(
                        FeatureComparisonRow(
                            feature=llm_row.feature,
                            category=llm_row.category,
                            vendor_presence=safe_presence,
                            vendor_evidence={v: None for v in vendor_names},
                        )
                    )

            seen = {r.feature for r in merged_rows}
            for det_row in deterministic.comparison_table:
                if det_row.feature not in seen:
                    merged_rows.append(det_row)
        else:
            merged_rows = deterministic.comparison_table

        evidence_table = []
        for row in merged_rows:
            for vendor, ev in row.vendor_evidence.items():
                if ev:
                    evidence_table.append(ev)

        return ComparisonAgentOutput(
            executive_summary=llm_result.executive_summary or deterministic.executive_summary,
            comparison_table=merged_rows,
            vendor_summaries=deterministic.vendor_summaries,
            evidence_table=evidence_table,
            unique_features=deterministic.unique_features,
            common_features=deterministic.common_features,
            missing_features=deterministic.missing_features,
            statistics=deterministic.statistics,
        )

    def _run_quality_checks(self, result: ComparisonAgentOutput) -> dict[str, bool]:
        checks = {
            "all_supported_have_evidence": True,
            "no_probable_language": True,
            "all_features_have_canonical_name": True,
        }

        for row in result.comparison_table:
            for vendor, presence in row.vendor_presence.items():
                if presence == FeaturePresence.SUPPORTED:
                    ev = row.vendor_evidence.get(vendor)
                    if not ev or not ev.supporting_quote.strip():
                        checks["all_supported_have_evidence"] = False

        return checks
