"""Modular LLM Provider interface and Gemini implementation."""

import logging
import time
from abc import ABC, abstractmethod
from typing import List, Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

logger = logging.getLogger("traceforge.llm")

T = TypeVar("T", bound=BaseModel)

DEFAULT_FALLBACK_MODELS: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]

BACKOFF_DELAYS_SECONDS = (0.25,)


class LLMProviderError(RuntimeError):
    """Raised when the LLM provider fails or is misconfigured."""


class BaseLLMProvider(ABC):
    """Abstract base class for structured LLM investigation providers."""

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str,
    ) -> T:
        """Generate a structured Pydantic response from the LLM."""
        raise NotImplementedError


def _is_capacity_or_rate_error(exc: Exception, status_code: Optional[int], err_msg: str) -> bool:
    lower_msg = err_msg.lower()
    exc_name = type(exc).__name__.lower()
    return (
        status_code in (429, 503)
        or "503" in err_msg
        or "429" in err_msg
        or "servererror" in exc_name
        or "unavailable" in lower_msg
        or "overloaded" in lower_msg
        or "resource_exhausted" in lower_msg
    )


def _is_model_unavailable_error(status_code: Optional[int], err_msg: str) -> bool:
    lower_msg = err_msg.lower()
    return (
        status_code in (400, 404)
        or "404" in err_msg
        or "400" in err_msg
        or "not found" in lower_msg
    )


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider using the official google-genai SDK."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        discover_models: bool = True,
    ) -> None:
        cleaned_key = (api_key or "").strip().strip('"').strip("'")
        if not cleaned_key or cleaned_key == "your_gemini_api_key_here":
            raise LLMProviderError(
                "GEMINI_API_KEY is not configured. Set it in backend/.env."
            )
        self.client = genai.Client(api_key=cleaned_key)
        self._client = self.client
        self.model = model
        self.fallback_models: List[str] = self._build_candidate_models(
            discover=discover_models
        )
        self.active_model: str = self.fallback_models[0]

    def discover_available_models(self) -> List[str]:
        """Query Gemini API for active generateContent-capable models, prioritizing Flash."""
        try:
            raw_models = list(self.client.models.list())
        except Exception as exc:
            logger.warning("Failed to list Gemini models dynamically: %s", exc)
            return []

        capable: List[str] = []
        for m in raw_models:
            name = str(getattr(m, "name", "") or "")
            if name.startswith("models/"):
                name = name[len("models/"):]
            if not name or "gemini" not in name.lower():
                continue

            actions = getattr(m, "supported_actions", None) or getattr(
                m, "supported_generation_methods", None
            )
            if actions is not None:
                action_strs = [str(a) for a in actions]
                if "generateContent" not in action_strs:
                    continue

            capable.append(name)

        if not capable:
            return []

        # Prioritize known low-latency Flash models first, then other Flash models, then rest
        ordered: List[str] = []
        for preferred in [self.model, *DEFAULT_FALLBACK_MODELS]:
            if preferred in capable and preferred not in ordered:
                ordered.append(preferred)
        for name in capable:
            if "flash" in name.lower() and name not in ordered:
                ordered.append(name)
        for name in capable:
            if name not in ordered:
                ordered.append(name)
        return ordered

    def _build_candidate_models(self, discover: bool = True) -> List[str]:
        static_candidates = list(
            dict.fromkeys([self.model, *DEFAULT_FALLBACK_MODELS])
        )
        if not discover:
            return static_candidates

        discovered = self.discover_available_models()
        if not discovered:
            return static_candidates

        # Keep discovered models first (avoiding guaranteed 404s), then any remaining static fallbacks
        return list(dict.fromkeys([*discovered, *static_candidates]))

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: str,
    ) -> T:
        base_config_kwargs = {
            "system_instruction": system_instruction,
            "response_mime_type": "application/json",
            "response_json_schema": response_schema.model_json_schema(),
            "temperature": 0.1,
            "max_output_tokens": 1800,
        }
        try:
            config = types.GenerateContentConfig(
                **base_config_kwargs,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            )
            has_thinking_config = True
        except Exception:
            config = types.GenerateContentConfig(**base_config_kwargs)
            has_thinking_config = False

        response = None
        last_error: Optional[Exception] = None
        candidates = list(self.fallback_models)

        for idx, candidate_model in enumerate(candidates):
            has_next_model = idx < len(candidates) - 1
            max_attempts = len(BACKOFF_DELAYS_SECONDS) + 1
            model_config = config
            retried_without_thinking = False

            for attempt in range(max_attempts):
                try:
                    response = self.client.models.generate_content(
                        model=candidate_model,
                        contents=prompt,
                        config=model_config,
                    )
                    self.active_model = candidate_model
                    break
                except Exception as exc:
                    last_error = exc
                    status_code = getattr(exc, "code", None) or getattr(
                        exc, "status_code", None
                    )
                    err_msg = str(exc)
                    logger.error(
                        "Gemini API call failed on model=%s (attempt=%d/%d, status=%s): %s",
                        candidate_model,
                        attempt + 1,
                        max_attempts,
                        status_code,
                        err_msg,
                    )

                    if (
                        has_thinking_config
                        and not retried_without_thinking
                        and "thinking" in err_msg.lower()
                    ):
                        retried_without_thinking = True
                        model_config = types.GenerateContentConfig(**base_config_kwargs)
                        logger.warning(
                            "Retrying model=%s without thinking_config...",
                            candidate_model,
                        )
                        try:
                            response = self.client.models.generate_content(
                                model=candidate_model,
                                contents=prompt,
                                config=model_config,
                            )
                            self.active_model = candidate_model
                            break
                        except Exception as inner_exc:
                            last_error = inner_exc
                            status_code = getattr(inner_exc, "code", None) or getattr(
                                inner_exc, "status_code", None
                            )
                            err_msg = str(inner_exc)

                    is_capacity = _is_capacity_or_rate_error(
                        exc, status_code, err_msg
                    )
                    is_model_err = _is_model_unavailable_error(status_code, err_msg)

                    if is_capacity:
                        if attempt < len(BACKOFF_DELAYS_SECONDS):
                            delay = BACKOFF_DELAYS_SECONDS[attempt]
                            logger.warning(
                                "Transient Gemini capacity/rate error on model=%s; retrying in %.1fs...",
                                candidate_model,
                                delay,
                            )
                            time.sleep(delay)
                            continue
                        if has_next_model:
                            logger.warning(
                                "Exhausted retries on model=%s (%s); failing over to %s",
                                candidate_model,
                                status_code or type(exc).__name__,
                                candidates[idx + 1],
                            )
                            break

                    if is_model_err and has_next_model:
                        logger.warning(
                            "Falling back from model=%s to %s due to %s",
                            candidate_model,
                            candidates[idx + 1],
                            status_code or "model error",
                        )
                        break

                    raise LLMProviderError(
                        f"Gemini API call failed ({type(exc).__name__}, model={candidate_model}, status={status_code}): {err_msg}"
                    ) from exc

            if response is not None:
                break

        if response is None:
            raise LLMProviderError(
                f"Gemini API call failed across all fallback models: {last_error}"
            )

        if not response.text:
            raise LLMProviderError("Gemini returned an empty response.")

        try:
            return response_schema.model_validate_json(response.text)
        except Exception as exc:
            logger.error("Failed to parse structured JSON from Gemini: %s", exc)
            raise LLMProviderError(
                f"Failed to parse structured JSON from Gemini: {exc}"
            ) from exc
