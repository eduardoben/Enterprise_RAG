"""Groq adapter: LangChain-compatible LLM wrapper using Groq Cloud.

This module provides a minimal ``GroqLLM`` class that implements
the ``langchain.llms.base.LLM`` interface so it can be plugged into
LangChain / LangGraph flows or used directly by the router.

The Groq Python SDK exposes a single call pattern::

    client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama3-8b-8192",
    )
"""

from typing import Any, List, Mapping, Optional
import os

try:
    import groq
    from groq import Groq
except ImportError:  # pragma: no cover
    Groq = None  # type: ignore[assignment, misc]

from langchain_core.language_models.llms import LLM


class GroqLLM(LLM):
    """Minimal LangChain LLM wrapper around Groq Cloud.

    Usage::

        llm = GroqLLM(api_key=os.getenv('GROQ_API_KEY'), model='llama3-8b-8192')
        output = llm.invoke('Translate to Spanish: Hello')
    """

    # ── Pydantic model fields ────────────────────────────────────────
    model: str = "llama-3.1-8b-instant"
    temperature: float = 0.0
    groq_api_key: str = ""

    # ── Internal state (excluded from Pydantic schema) ───────────────
    _client: Any = None  # groq.Groq instance

    def __init__(
        self,
        api_key: Optional[str] = None,
        model="llama-3.1-8b-instant",
        temperature=0.0,
        **kwargs: Any,
    ):
        if Groq is None:
            raise ImportError(
                "groq package is required for GroqLLM. "
                "Install with `pip install groq`."
            )

        resolved_key = api_key or os.getenv("GROQ_API_KEY", "")
        if not resolved_key:
            raise ValueError("GROQ_API_KEY not set")

        # Pass Pydantic fields to LangChain's LLM base (which is a Pydantic model)
        super().__init__(
            model=model,
            temperature=temperature,
            groq_api_key=resolved_key,
            **kwargs,
        )

        # Instantiate the Groq SDK client
        self._client = Groq(api_key=self.groq_api_key)

    # ── Required by LangChain's LLM base class ──────────────────────
    @property
    def _llm_type(self) -> str:
        return "groq"

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {"model": self.model, "temperature": self.temperature}

    # ── Core call ────────────────────────────────────────────────────
    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> str:
        """Call Groq Cloud and return the generated text.

        Uses the only valid SDK pattern:
        ``client.chat.completions.create(messages=[...])``
        """
        try:
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.temperature,
                stop=stop,
            )
            return resp.choices[0].message.content or ""
        except groq.RateLimitError as e:
            error_msg = (
                "Groq API Rate Limit Exceeded: You have hit the 30 RPM "
                "(Requests Per Minute) free-tier limit for the model. "
                "Please wait a minute and try again."
            )
            raise RuntimeError(f"{error_msg} Underlying error: {e}") from e
