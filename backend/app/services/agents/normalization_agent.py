import json

from app.core.logging import get_logger
from app.models.schemas import (
    ExtractionAgentOutput,
    NormalizationAgentOutput,
    NormalizedFeatureGroup,
)
from app.services.agents.prompts_extra import (
    NORMALIZATION_SYSTEM_PROMPT,
    NORMALIZATION_USER_TEMPLATE,
)
from app.services.llm.base import BaseLLMProvider

logger = get_logger(__name__)


class FeatureNormalizationAgent:
    def __init__(self, llm: BaseLLMProvider):
        self.llm = llm

    async def normalize(
        self, extraction: ExtractionAgentOutput
    ) -> NormalizationAgentOutput:
        features_data = []
        for vendor_result in extraction.vendors:
            for feature in vendor_result.features:
                features_data.append(
                    {
                        "vendor": vendor_result.vendor_name,
                        "vendor_id": vendor_result.vendor_id,
                        "feature_name": feature.feature_name,
                        "category": feature.category,
                        "description": feature.description,
                        "evidence": feature.evidence.model_dump(),
                    }
                )

        if not features_data:
            return NormalizationAgentOutput(
                normalized_features=[],
                unmerged_features=[],
                conflicts_detected=[],
            )

        features_json = json.dumps(features_data, indent=2)
        system = NORMALIZATION_SYSTEM_PROMPT
        user = NORMALIZATION_USER_TEMPLATE.format(features_json=features_json)

        result = await self.llm.generate_structured(
            system, user, NormalizationAgentOutput, temperature=0.0
        )
        validated = self._validate_normalization(result, extraction)
        logger.info(
            "Normalized %d feature groups from %d raw features",
            len(validated.normalized_features),
            extraction.total_features,
        )
        return validated

    def _validate_normalization(
        self,
        result: NormalizationAgentOutput,
        extraction: ExtractionAgentOutput,
    ) -> NormalizationAgentOutput:
        known_features = set()
        for vr in extraction.vendors:
            for f in vr.features:
                known_features.add(f.feature_name.lower().strip())

        valid_groups: list[NormalizedFeatureGroup] = []
        for group in result.normalized_features:
            if group.merge_confidence < 0.85 and len(group.aliases) > 0:
                logger.debug(
                    "Low merge confidence for %s: %.2f",
                    group.canonical_name,
                    group.merge_confidence,
                )

            all_names = [group.canonical_name.lower()] + [
                a.lower() for a in group.aliases
            ]
            has_known = any(
                any(kn in name or name in kn for kn in known_features)
                for name in all_names
            )
            if has_known or group.canonical_name:
                valid_groups.append(group)

        return NormalizationAgentOutput(
            normalized_features=valid_groups,
            unmerged_features=result.unmerged_features,
            conflicts_detected=result.conflicts_detected,
        )
