import httpx

from app.config import Settings
from app.services.llm.base import BaseLLMProvider, T


class OpenAIProvider(BaseLLMProvider):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_key = settings.openai_api_key
        self.model = settings.llm_model
        self.base_url = "https://api.openai.com/v1"

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature if temperature is not None else self.settings.llm_temperature,
                    "max_tokens": max_tokens or self.settings.llm_max_tokens,
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> T:
        schema_prompt = (
            f"{system_prompt}\n\n"
            f"You MUST respond with valid JSON only, matching this schema:\n"
            f"{response_model.model_json_schema()}"
        )
        return await self.generate_structured_with_retry(
            schema_prompt, user_prompt, response_model, temperature, max_tokens
        )


class GroqProvider(OpenAIProvider):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.api_key = settings.groq_api_key
        self.base_url = "https://api.groq.com/openai/v1"


class MistralProvider(OpenAIProvider):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.api_key = settings.mistral_api_key
        self.base_url = "https://api.mistral.ai/v1"


class OpenRouterProvider(OpenAIProvider):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.api_key = settings.openrouter_api_key
        self.base_url = "https://openrouter.ai/api/v1"


class AnthropicProvider(BaseLLMProvider):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_key = settings.anthropic_api_key
        self.model = settings.llm_model

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": max_tokens or self.settings.llm_max_tokens,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                    "temperature": temperature if temperature is not None else self.settings.llm_temperature,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["content"][0]["text"]

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> T:
        schema_prompt = (
            f"{system_prompt}\n\n"
            f"Respond with valid JSON only matching:\n{response_model.model_json_schema()}"
        )
        return await self.generate_structured_with_retry(
            schema_prompt, user_prompt, response_model, temperature, max_tokens
        )


class GeminiProvider(BaseLLMProvider):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.api_key = settings.gemini_api_key
        self.model = settings.llm_model

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": temperature if temperature is not None else self.settings.llm_temperature,
                        "maxOutputTokens": max_tokens or self.settings.llm_max_tokens,
                    },
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> T:
        schema_prompt = (
            f"{system_prompt}\n\n"
            f"Return valid JSON only:\n{response_model.model_json_schema()}"
        )
        return await self.generate_structured_with_retry(
            schema_prompt, user_prompt, response_model, temperature, max_tokens
        )
