"""DeepSeekModelClient: a drop-in replacement for OpenAIChatCompletionClient.

Wraps the raw ``openai.AsyncOpenAI`` SDK directly, bypassing AutoGen's
``OpenAIChatCompletionClient`` (which can produce ``APIConnectionError``
with non-OpenAI providers such as DeepSeek).

Implements all the methods that ``AssistantAgent`` calls on ``model_client``,
so it can be used as a direct substitution in the ``AssistantAgent(...,
model_client=...)`` constructor.
"""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator, Dict, List, Optional, Sequence, Union

from autogen_core import FunctionCall
from autogen_core.models import (
    AssistantMessage,
    CreateResult,
    FunctionExecutionResultMessage,
    LLMMessage,
    RequestUsage,
    SystemMessage,
    UserMessage,
)
from autogen_core.tools import Tool, ToolSchema
from autogen_agentchat.messages import TextMessage
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

_FINISH_REASON_MAP: Dict[str, str] = {
    "stop": "stop",
    "length": "length",
    "content_filter": "content_filter",
    "tool_calls": "function_calls",
}


def _normalize_stop_reason(stop_reason: str | None) -> str:
    """Map OpenAI finish reasons to ``autogen_core.models.FinishReasons``."""
    if stop_reason is None:
        return "unknown"
    return _FINISH_REASON_MAP.get(stop_reason.lower(), "unknown")


def _add_usage(a: RequestUsage, b: RequestUsage) -> RequestUsage:
    return RequestUsage(
        prompt_tokens=a.prompt_tokens + b.prompt_tokens,
        completion_tokens=a.completion_tokens + b.completion_tokens,
    )


class DeepSeekModelClient:
    """Model client that uses the raw ``openai.AsyncOpenAI`` SDK directly.

    Avoids ``autogen_ext.models.openai.OpenAIChatCompletionClient`` which has
    known ``APIConnectionError`` issues with DeepSeek and similar API
    providers.  Implements the ``ChatCompletionClient`` interface (duck-typed)
    so it can be passed as ``model_client`` to ``AssistantAgent``.

    Parameters
    ----------
    model : str
        The model identifier (e.g. ``"deepseek-chat"``).
    api_key : str or None
        API key.  Falls back to ``OPENAI_API_KEY`` if omitted.
    base_url : str or None
        Base URL for the API (e.g. ``"https://api.deepseek.com/v1"``).
    temperature : float
        Sampling temperature.
    model_info : dict or None
        Capability dictionary.  Defaults to a safe set for DeepSeek models.
    **kwargs
        Any extra keyword arguments are forwarded to ``chat.completions.create``
        (e.g. ``max_tokens``, ``top_p``, ``stop``).
    """

    def __init__(
        self,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        temperature: float = 0.7,
        model_info: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        # Build the raw AsyncOpenAI client with only valid init kwargs.
        client_kwargs: dict[str, Any] = {}
        if api_key is not None:
            client_kwargs["api_key"] = api_key
        if base_url is not None:
            client_kwargs["base_url"] = base_url
        self._client = AsyncOpenAI(max_retries=0, **client_kwargs)

        self._model = model
        self._temperature = temperature

        # Sensible defaults for DeepSeek models.
        self._model_info: dict[str, Any] = (
            model_info
            if model_info is not None
            else {
                "vision": False,
                "function_calling": True,
                "json_output": False,
                "structured_output": False,
                "family": "unknown",
                "multiple_system_messages": False,
            }
        )

        # Remaining kwargs are treated as extra create arguments (e.g.
        # max_tokens, top_p, stop, presence_penalty, frequency_penalty).
        self._extra_create_kwargs: dict[str, Any] = kwargs

        # Token usage accumulators (matching the ChatCompletionClient contract).
        self._total_usage = RequestUsage(prompt_tokens=0, completion_tokens=0)
        self._actual_usage = RequestUsage(prompt_tokens=0, completion_tokens=0)

    # ── properties ──────────────────────────────────────────────────────

    @property
    def model_info(self) -> dict[str, Any]:
        return self._model_info

    @property
    def capabilities(self) -> dict[str, Any]:
        return self._model_info

    # ── public methods called by AssistantAgent ──────────────────────────

    async def create(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Tool | ToolSchema] = (),
        tool_choice: Any = "auto",
        json_output: Any = None,
        extra_create_args: dict[str, Any] = {},
        cancellation_token: Any = None,
    ) -> CreateResult:
        """Call the DeepSeek (or any OpenAI-compatible) API and return a
        ``CreateResult``."""
        oai_messages = self._to_openai_messages(messages)

        # Merge create-time arguments.
        create_kwargs: dict[str, Any] = {
            "model": self._model,
            "temperature": self._temperature,
            **self._extra_create_kwargs,
            **extra_create_args,
        }
        create_kwargs.pop("stream", None)  # not a streaming call

        # Convert tools if any were supplied.
        if tools:
            create_kwargs["tools"] = self._to_openai_tools(tools)

        response = await self._client.chat.completions.create(
            messages=oai_messages,
            **create_kwargs,
        )
        return self._response_to_create_result(response)

    async def create_stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Tool | ToolSchema] = (),
        tool_choice: Any = "auto",
        json_output: Any = None,
        extra_create_args: dict[str, Any] = {},
        cancellation_token: Any = None,
    ) -> AsyncGenerator[Union[str, CreateResult], None]:
        """Streamed version of ``create``.

        Yields ``str`` chunks followed by a final ``CreateResult``, matching
        the protocol that ``AssistantAgent`` expects.
        """
        oai_messages = self._to_openai_messages(messages)

        create_kwargs: dict[str, Any] = {
            "model": self._model,
            "temperature": self._temperature,
            "stream": True,
            **self._extra_create_kwargs,
            **extra_create_args,
        }
        if tools:
            create_kwargs["tools"] = self._to_openai_tools(tools)

        stream = await self._client.chat.completions.create(
            messages=oai_messages,
            **create_kwargs,
        )

        content_deltas: list[str] = []
        async for chunk in stream:
            if chunk.choices and len(chunk.choices) > 0:
                delta = chunk.choices[0].delta
                if delta.content:
                    content_deltas.append(delta.content)
                    yield delta.content

        final_text = "".join(content_deltas)
        yield CreateResult(
            finish_reason="stop",
            content=final_text,
            usage=RequestUsage(prompt_tokens=0, completion_tokens=0),
            cached=False,
        )

    async def close(self) -> None:
        """Close the underlying HTTP client session."""
        await self._client.close()

    def actual_usage(self) -> RequestUsage:
        return self._actual_usage

    def total_usage(self) -> RequestUsage:
        return self._total_usage

    def count_tokens(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Tool | ToolSchema] = (),
    ) -> int:
        """Rough token estimate (4 chars per token)."""
        total_chars = 0
        for msg in messages:
            if isinstance(msg.content, str):
                total_chars += len(msg.content)
            elif isinstance(msg.content, list):
                for item in msg.content:
                    if isinstance(item, str):
                        total_chars += len(item)
        return total_chars // 4 if total_chars > 0 else 0

    def remaining_tokens(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Tool | ToolSchema] = (),
    ) -> int:
        return 128_000 - self.count_tokens(messages, tools=tools)

    # ── internal helpers ────────────────────────────────────────────────

    def _to_openai_messages(self, messages: Sequence[LLMMessage]) -> list[dict[str, Any]]:
        """Convert a sequence of AutoGen ``LLMMessage`` objects to the OpenAI
        chat-completion message format."""
        result: list[dict[str, Any]] = []

        # Merge all system messages into one (DeepSeek only supports single system message)
        system_contents = [msg.content for msg in messages if isinstance(msg, SystemMessage)]
        if system_contents:
            result.append({"role": "system", "content": "\n\n".join(system_contents)})

        for msg in messages:
            if isinstance(msg, SystemMessage):
                continue  # already handled above

            elif isinstance(msg, UserMessage):
                if isinstance(msg.content, str):
                    content: str | list[Any] = msg.content
                else:
                    # Mixed text/image list --- extract text parts.
                    text_parts = [p for p in msg.content if isinstance(p, str)]
                    content = " ".join(text_parts) if text_parts else str(msg.content)
                entry: dict[str, Any] = {"role": "user", "content": content}
                if msg.source:
                    entry["name"] = msg.source
                result.append(entry)

            elif isinstance(msg, AssistantMessage):
                if isinstance(msg.content, str):
                    result.append({"role": "assistant", "content": msg.content})
                else:
                    # List of FunctionCall objects.
                    tool_calls = [
                        {
                            "id": fc.id,
                            "type": "function",
                            "function": {"name": fc.name, "arguments": fc.arguments},
                        }
                        for fc in msg.content
                    ]
                    result.append(
                        {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": tool_calls,
                        }
                    )

            elif isinstance(msg, FunctionExecutionResultMessage):
                for fer in msg.content:
                    result.append(
                        {
                            "role": "tool",
                            "content": fer.content,
                            "tool_call_id": fer.call_id,
                            "name": fer.name,
                        }
                    )

            elif isinstance(msg, TextMessage):
                role = 'user' if msg.source == 'user' else 'assistant'
                result.append({'role': role, 'content': msg.content})

            else:
                logger.warning("Skipping unknown message type: %s", type(msg).__name__)

        return result

    def _to_openai_tools(self, tools: Sequence[Tool | ToolSchema]) -> list[dict[str, Any]]:
        """Convert AutoGen tools to the OpenAI tool-call format."""
        result: list[dict[str, Any]] = []
        for tool in tools:
            schema = tool.schema if isinstance(tool, Tool) else tool
            result.append(
                {
                    "type": "function",
                    "function": {
                        "name": schema["name"],
                        "description": schema.get("description", ""),
                        "parameters": schema.get("parameters", {}),
                    },
                }
            )
        return result

    def _response_to_create_result(self, response: Any) -> CreateResult:
        """Convert an OpenAI ``ChatCompletion`` object to ``CreateResult``."""
        choice = response.choices[0]
        finish_reason = _normalize_stop_reason(choice.finish_reason)

        response_content: str | list[FunctionCall]
        thought: str | None = None

        if choice.message.tool_calls:
            response_content = [
                FunctionCall(id=tc.id, arguments=tc.function.arguments, name=tc.function.name)
                for tc in choice.message.tool_calls
            ]
            if choice.message.content:
                thought = choice.message.content
        else:
            response_content = choice.message.content or ""

        usage = RequestUsage(
            prompt_tokens=getattr(response.usage, "prompt_tokens", 0) if response.usage is not None else 0,
            completion_tokens=getattr(response.usage, "completion_tokens", 0) if response.usage is not None else 0,
        )

        result = CreateResult(
            finish_reason=finish_reason,
            content=response_content,
            usage=usage,
            cached=False,
            logprobs=None,
            thought=thought,
        )

        self._total_usage = _add_usage(self._total_usage, usage)
        self._actual_usage = _add_usage(self._actual_usage, usage)

        return result
