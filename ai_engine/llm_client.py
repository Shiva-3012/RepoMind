"""AI Engine - LLM Client (Ollama local default + optional OpenAI/Anthropic)."""
import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMClientError(Exception):
    """Raised when LLM API calls fail."""


class LLMClient:
    """Async client for local Ollama (default) and optional cloud LLM providers."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = (provider or self.settings.llm_provider).strip().lower()
        cfg = self.settings.get_llm_config(self.provider)
        self.api_key = api_key if api_key is not None else cfg.get("api_key", "")
        self.model = (model or cfg.get("model") or self.settings.ollama_model).strip()
        self.base_url = (base_url or cfg.get("base_url") or self.settings.ollama_base_url).rstrip("/")

    @staticmethod
    async def check_ollama_health(
        base_url: Optional[str] = None,
        expected_model: Optional[str] = None,
        timeout: float = 5.0,
    ) -> Dict[str, Any]:
        """Verify Ollama server reachability and whether the configured model is installed."""
        settings = get_settings()
        url = (base_url or settings.ollama_base_url).rstrip("/")
        model = (expected_model or settings.ollama_model).strip()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(f"{url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            model_available = any(m == model or m.startswith(f"{model}:") for m in models)
            return {
                "reachable": True,
                "base_url": url,
                "expected_model": model,
                "model_available": model_available,
                "installed_models": models,
                "error": None if model_available else f"Model '{model}' not found locally. Run: ollama pull {model}",
            }
        except httpx.ConnectError:
            return {
                "reachable": False,
                "base_url": url,
                "expected_model": model,
                "model_available": False,
                "installed_models": [],
                "error": f"Cannot connect to Ollama at {url}. Start Ollama and try again.",
            }
        except httpx.TimeoutException:
            return {
                "reachable": False,
                "base_url": url,
                "expected_model": model,
                "model_available": False,
                "installed_models": [],
                "error": f"Timed out connecting to Ollama at {url}.",
            }
        except Exception as e:
            return {
                "reachable": False,
                "base_url": url,
                "expected_model": model,
                "model_available": False,
                "installed_models": [],
                "error": f"Ollama check failed: {e}",
            }

    async def generate_chat_completion(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: str = "auto",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate a chat completion from the active provider."""
        if self.provider == "anthropic":
            return await self._call_anthropic(messages, tools, temperature, max_tokens)
        if self.provider in ("openai", "custom"):
            return await self._call_openai(messages, tools, tool_choice, temperature, max_tokens)
        return await self._call_ollama(messages, tools, temperature, max_tokens)

    async def _call_ollama(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Call local Ollama /api/chat endpoint."""
        if not self.model:
            raise LLMClientError("Ollama model is not configured (set OLLAMA_MODEL=qwen2.5:3b).")

        options: Dict[str, Any] = {
            "temperature": self.settings.temperature if temperature is None else float(temperature),
            "num_predict": int(self.settings.max_tokens if max_tokens is None else max_tokens),
        }
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=10.0)) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    headers={"Content-Type": "application/json"},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                message = data.get("message", {}) or {}
                content = message.get("content") or ""
                return {
                    "role": message.get("role", "assistant"),
                    "content": content,
                    "tool_calls": message.get("tool_calls") or None,
                    "finish_reason": data.get("done_reason", "stop"),
                    "model": data.get("model", self.model),
                    "provider": "ollama",
                }
            except httpx.ConnectError as e:
                raise LLMClientError(
                    f"Ollama is unavailable at {self.base_url}. Ensure Ollama is running ('ollama serve')."
                ) from e
            except httpx.TimeoutException as e:
                raise LLMClientError(
                    f"Ollama request timed out waiting for model '{self.model}'. Try a shorter prompt or check system load."
                ) from e
            except httpx.HTTPStatusError as e:
                detail = ""
                try:
                    detail = e.response.json().get("error", "")
                except Exception:
                    detail = e.response.text[:300]
                if e.response.status_code == 404:
                    raise LLMClientError(
                        f"Model '{self.model}' was not found in Ollama. Install it with: ollama pull {self.model}"
                    ) from e
                raise LLMClientError(f"Ollama API error ({e.response.status_code}): {detail}") from e
            except LLMClientError:
                raise
            except Exception as e:
                logger.error("Unexpected Ollama error: %s", e)
                raise LLMClientError(f"Error calling Ollama: {e}") from e

    async def _call_openai(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: str = "auto",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Call OpenAI-compatible chat completions API."""
        if self.provider == "openai" and not self.api_key:
            raise LLMClientError("OpenAI API key is missing. Switch to Ollama (local) or configure OPENAI_API_KEY.")

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.settings.temperature if temperature is None else float(temperature),
            "max_tokens": int(self.settings.max_tokens if max_tokens is None else max_tokens),
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice

        async with httpx.AsyncClient(timeout=90.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                choice = data["choices"][0]
                message = choice["message"]
                return {
                    "role": message.get("role", "assistant"),
                    "content": message.get("content") or "",
                    "tool_calls": message.get("tool_calls") or None,
                    "finish_reason": choice.get("finish_reason", "stop"),
                    "model": data.get("model", self.model),
                    "provider": self.provider,
                    "usage": data.get("usage"),
                }
            except httpx.HTTPStatusError as e:
                raise LLMClientError(f"LLM API error ({e.response.status_code}). Check provider settings.") from e
            except Exception as e:
                raise LLMClientError(f"Error calling {self.provider}: {e}") from e

    async def _call_anthropic(
        self,
        messages: List[Dict[str, str]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Call Anthropic Messages API."""
        if not self.api_key:
            raise LLMClientError("Anthropic API key is missing. Switch to Ollama (local) or configure ANTHROPIC_API_KEY.")

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        system_prompt = ""
        anthropic_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = f"{system_prompt}\n{msg['content']}".strip()
            else:
                anthropic_messages.append({"role": msg["role"], "content": msg["content"]})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": anthropic_messages,
            "max_tokens": int(self.settings.max_tokens if max_tokens is None else max_tokens),
            "temperature": self.settings.temperature if temperature is None else float(temperature),
        }
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            anthropic_tools = []
            for tool in tools:
                if "function" in tool:
                    func = tool["function"]
                    anthropic_tools.append(
                        {
                            "name": func["name"],
                            "description": func.get("description", ""),
                            "input_schema": func.get("parameters", {}),
                        }
                    )
            if anthropic_tools:
                payload["tools"] = anthropic_tools

        async with httpx.AsyncClient(timeout=90.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/messages",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                content_text = ""
                tool_calls = []
                for block in data.get("content", []):
                    if block.get("type") == "text":
                        content_text += block.get("text", "")
                    elif block.get("type") == "tool_use":
                        tool_calls.append(
                            {
                                "id": block.get("id"),
                                "type": "function",
                                "function": {
                                    "name": block.get("name"),
                                    "arguments": json.dumps(block.get("input", {})),
                                },
                            }
                        )
                return {
                    "role": "assistant",
                    "content": content_text,
                    "tool_calls": tool_calls or None,
                    "finish_reason": data.get("stop_reason", "stop"),
                    "model": data.get("model", self.model),
                    "provider": "anthropic",
                    "usage": data.get("usage"),
                }
            except httpx.HTTPStatusError as e:
                raise LLMClientError(f"Anthropic API error ({e.response.status_code}). Check API key and model.") from e
            except Exception as e:
                raise LLMClientError(f"Error calling Anthropic: {e}") from e
