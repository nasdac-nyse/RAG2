from app.config import Settings
from app.services.llm.base import BaseLLMProvider
from app.services.llm.providers import (
    AnthropicProvider,
    GeminiProvider,
    GroqProvider,
    MistralProvider,
    OpenAIProvider,
    OpenRouterProvider,
)


class LLMFactory:
    @staticmethod
    def create(settings: Settings) -> BaseLLMProvider:
        providers = {
            "openai": OpenAIProvider,
            "groq": GroqProvider,
            "mistral": MistralProvider,
            "openrouter": OpenRouterProvider,
            "gemini": GeminiProvider,
            "anthropic": AnthropicProvider,
        }
        provider_cls = providers.get(settings.llm_provider)
        if not provider_cls:
            raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")
        return provider_cls(settings)
