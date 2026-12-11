"""Language model providers.

OOP notes:
- LLMClient is an abstract base class (Abstraction).
- GeminiClient and GroqClient inherit from it (Inheritance).
- generate() behaves differently for each provider, but the calling agent
  never knows which one it is talking to (Polymorphism).
- The provider SDK object (which holds the API key) is private (Encapsulation).
"""

from __future__ import annotations

import logging
import os
import re
import time
from abc import ABC, abstractmethod


class LLMError(Exception):
    """Raised when a language model call fails."""


class ConfigError(Exception):
    """Raised when .env settings are missing or invalid."""


class LLMClient(ABC):
    """Common contract for every language model provider."""

    MAX_RETRIES = 4
    TIMEOUT_SECONDS = 90   # a call that takes longer fails instead of hanging the program

    def __init__(self, model: str):
        if not model:
            raise ConfigError(f"No model name set for {self.provider_name} (check your .env file).")
        self.__model = model

    @property
    def model(self) -> str:
        return self.__model

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider name (for logs and the report)."""

    @property
    def label(self) -> str:
        return f"{self.provider_name} / {self.model}"

    def generate(self, system_prompt: str, user_content: str,
                 json_mode: bool = True, temperature: float = 0.4) -> str:
        """Shared call flow: waits and retries on temporary errors (Template Method)."""
        last_error: Exception | None = None
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                text = self._call(system_prompt, user_content, json_mode, temperature)
                if not text or not text.strip():
                    raise LLMError("The model returned an empty response.")
                return text
            except Exception as exc:  # provider-specific errors are collected here
                last_error = exc
                if not self._is_retryable(exc) or attempt == self.MAX_RETRIES:
                    break
                wait = self._suggested_wait(exc) or 5 * attempt
                logging.getLogger("arcana").info(
                    "     \033[33m⏳ %s rate limit / temporary error: waiting %.0f s before retrying (attempt %d/%d)\033[0m",
                    self.provider_name, wait, attempt + 1, self.MAX_RETRIES)
                time.sleep(wait)
        raise LLMError(f"{self.label} call failed: {last_error}") from last_error

    @abstractmethod
    def _call(self, system_prompt: str, user_content: str,
              json_mode: bool, temperature: float) -> str:
        """The actual provider-specific API call (implemented by subclasses)."""

    @staticmethod
    def _suggested_wait(exc: Exception) -> float | None:
        """If the provider suggests a wait such as 'try again in 11.1s', use it (+1 s margin)."""
        match = re.search(r"try again in ([0-9.]+)\s*s", str(exc), re.IGNORECASE)
        return float(match.group(1)) + 1 if match else None

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        text = str(exc).lower()
        return any(k in text for k in ("429", "rate", "quota", "503", "500", "timeout",
                                        "overloaded", "empty response"))


class GeminiClient(LLMClient):
    """Google Gemini API client."""

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ConfigError("GEMINI_API_KEY not found. Add your key to the .env file.")
        super().__init__(model)
        from google import genai  # imported only when needed
        from google.genai import types
        self.__sdk = genai.Client(api_key=api_key,
                                  http_options=types.HttpOptions(timeout=self.TIMEOUT_SECONDS * 1000))

    @property
    def provider_name(self) -> str:
        return "Google Gemini"

    def _call(self, system_prompt, user_content, json_mode, temperature) -> str:
        from google.genai import types
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else "text/plain",
        )
        response = self.__sdk.models.generate_content(
            model=self.model, contents=user_content, config=config
        )
        return response.text or ""


class GroqClient(LLMClient):
    """Groq API client (open-weight models, e.g. gpt-oss)."""

    MAX_OUTPUT_TOKENS = 2000

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ConfigError("GROQ_API_KEY not found. Add your key to the .env file.")
        super().__init__(model)
        from groq import Groq
        self.__sdk = Groq(api_key=api_key, timeout=self.TIMEOUT_SECONDS, max_retries=0)

    @property
    def provider_name(self) -> str:
        return "Groq"

    def _call(self, system_prompt, user_content, json_mode, temperature) -> str:
        kwargs = {"max_completion_tokens": self.MAX_OUTPUT_TOKENS}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if "gpt-oss" in self.model:
            # gpt-oss is a reasoning model; low reasoning effort is enough for short,
            # structured tasks and saves tokens on the free tier's per-minute quota.
            kwargs["reasoning_effort"] = "low"
        completion = self.__sdk.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            temperature=temperature,
            **kwargs,
        )
        return completion.choices[0].message.content or ""


def clients_from_env() -> tuple[GeminiClient, GroqClient]:
    """Builds one client per provider from the .env file."""
    gemini = GeminiClient(os.getenv("GEMINI_API_KEY", ""), os.getenv("GEMINI_MODEL", ""))
    groq = GroqClient(os.getenv("GROQ_API_KEY", ""), os.getenv("GROQ_MODEL", ""))
    return gemini, groq
