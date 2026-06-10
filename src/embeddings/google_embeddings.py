"""
Google AI Studio embeddings integration for LlamaIndex.
=========================================================
Uses the **latest** ``google-genai`` SDK (``google.genai``) for embedding
generation.  Supports:

* **Batch embedding** — sends multiple texts in a single API call.
* **Configurable rate limiting** — throttles RPM to stay within free-tier
  quotas (optional, can be disabled for paid tiers).
* **Exponential back-off** — gracefully handles 429 / quota errors.

Free-tier reference (check AI Studio dashboard for live values):
    ~15 RPM  ·  dynamic TPM  ·  quotas per-project
"""

import logging
import os
import time
from typing import List, Optional

from llama_index.core.embeddings import BaseEmbedding

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Default rate-limit settings (safe for free tier)
# ---------------------------------------------------------------------------
_DEFAULT_BATCH_SIZE = 5        # texts per embed_content call
_DEFAULT_RPM_LIMIT = 14        # stay under the ~15 RPM free-tier cap
_DEFAULT_MAX_RETRIES = 3       # retries on 429 errors
_DEFAULT_RETRY_BASE_WAIT = 60  # seconds for first back-off wait


class GoogleAIEmbeddings:
    """Wrapper around the ``google.genai`` SDK for generating embeddings.

    Parameters
    ----------
    api_key : str, optional
        Google API key.  Falls back to ``GOOGLE_GENAI_API_KEY`` env var.
    model : str
        Embedding model name (default: ``gemini-embedding-001``).
    batch_size : int
        Number of texts per API call (default: 5).
    rpm_limit : int
        Max requests per minute.  Set to ``0`` to disable throttling
        (useful when using paid tiers).
    max_retries : int
        Number of retry attempts on 429 / quota errors.
    """

    def __init__(
        self,
        api_keys: Optional[List[str]] = None,
        model: str = "gemini-embedding-001",
        batch_size: int = _DEFAULT_BATCH_SIZE,
        rpm_limit: int = _DEFAULT_RPM_LIMIT,
        max_retries: int = _DEFAULT_MAX_RETRIES,
    ):
        self._api_keys = api_keys or []
        if not self._api_keys:
            single_key = os.getenv("GOOGLE_GENAI_API_KEY")
            if single_key:
                single_key = single_key.strip("[]")
                self._api_keys = [k.strip(' "\'') for k in single_key.split(",") if k.strip(' "\'')]
        if not self._api_keys:
            raise ValueError(
                "Google API keys not found. Pass them or set GOOGLE_GENAI_API_KEY env var."
            )

        self._current_key_idx = 0

        self.model = model
        self.batch_size = max(batch_size, 1)
        self.rpm_limit = rpm_limit
        self.max_retries = max_retries

        # Compute inter-request delay from RPM limit (0 = no throttling)
        self._delay = (60.0 / self.rpm_limit) if self.rpm_limit > 0 else 0.0

        try:
            from google import genai
            from google.genai import types  # noqa: F401 — used at call sites

            self._types = types
            self._init_client()
            logger.info(
                "✓ Google GenAI client ready (model=%s, batch=%d, rpm=%s)",
                self.model,
                self.batch_size,
                self.rpm_limit or "unlimited",
            )
        except ImportError:
            raise ImportError(
                "google-genai not installed. Run: pip install google-genai"
            )

    def _init_client(self):
        """Initializes the genai client with the current active API key."""
        from google import genai
        current_key = self._api_keys[self._current_key_idx]
        self.client = genai.Client(api_key=current_key)

    # ------------------------------------------------------------------
    # Single text
    # ------------------------------------------------------------------

    def get_text_embedding(self, text: str) -> List[float]:
        """Generate an embedding for a single text (document context)."""
        return self._embed_single(text, task_type="RETRIEVAL_DOCUMENT")

    def get_query_embedding(self, query: str) -> List[float]:
        """Generate an embedding for a search query."""
        return self._embed_single(query, task_type="RETRIEVAL_QUERY")

    # ------------------------------------------------------------------
    # Batch — the main throughput optimisation
    # ------------------------------------------------------------------

    def get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts using batched API calls.

        Texts are grouped into batches of ``self.batch_size`` and sent via
        the native list-based ``embed_content`` call.  A throttle delay is
        inserted between batches when ``rpm_limit > 0``.
        """
        if not texts:
            return []

        all_embeddings: List[List[float]] = []
        total_batches = (len(texts) + self.batch_size - 1) // self.batch_size

        for batch_idx in range(total_batches):
            start = batch_idx * self.batch_size
            end = start + self.batch_size
            batch = texts[start:end]

            logger.info(
                "Embedding batch %d/%d (%d texts)…",
                batch_idx + 1,
                total_batches,
                len(batch),
            )

            embeddings = self._embed_batch(batch, task_type="RETRIEVAL_DOCUMENT")
            all_embeddings.extend(embeddings)

            # Throttle between batches (skip delay after last batch)
            if self._delay > 0 and batch_idx < total_batches - 1:
                logger.debug("Rate-limit pause: %.1fs", self._delay)
                time.sleep(self._delay)

        logger.info(
            "✓ Embedded %d text(s) in %d batch(es).",
            len(all_embeddings),
            total_batches,
        )
        return all_embeddings

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _embed_single(self, text: str, task_type: str) -> List[float]:
        """Embed a single text with retry logic."""
        return self._call_with_retry(
            contents=text,
            task_type=task_type,
            is_batch=False,
        )

    def _embed_batch(
        self, texts: List[str], task_type: str
    ) -> List[List[float]]:
        """Embed a batch of texts with retry logic."""
        return self._call_with_retry(
            contents=texts,
            task_type=task_type,
            is_batch=True,
        )

    def _call_with_retry(self, *, contents, task_type: str, is_batch: bool):
        """Call ``embed_content`` with exponential back-off on 429 errors."""
        last_exc: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.client.models.embed_content(
                    model=self.model,
                    contents=contents,
                    config=self._types.EmbedContentConfig(
                        task_type=task_type,
                    ),
                )

                if is_batch:
                    return [emb.values for emb in response.embeddings]
                else:
                    return response.embeddings[0].values

            except Exception as e:
                last_exc = e
                error_str = str(e).lower()
                is_quota = any(
                    k in error_str
                    for k in ("429", "quota", "resource exhausted", "rate", "401", "unauthenticated")
                )

                if is_quota:
                    # Check if we have more keys in the pool to rotate
                    if self._current_key_idx < len(self._api_keys) - 1:
                        self._current_key_idx += 1
                        logger.warning(
                            "Google AI Quota Exceeded on key %d. Rotating to key %d/%d and retrying instantly...",
                            self._current_key_idx, self._current_key_idx + 1, len(self._api_keys)
                        )
                        self._init_client()
                        continue
                    
                    if attempt < self.max_retries:
                        wait = _DEFAULT_RETRY_BASE_WAIT * (2 ** (attempt - 1))
                        logger.warning(
                            "Quota/rate-limit hit (attempt %d/%d). "
                            "Waiting %ds before retry…",
                            attempt,
                            self.max_retries,
                            wait,
                        )
                        time.sleep(wait)
                        continue

                # Non-quota error or final attempt — raise
                if is_quota:
                    raise RuntimeError(
                        "Google AI Quota Exceeded after all retries. "
                        "Check your free-tier limits in AI Studio or set "
                        "rpm_limit=0 if using a paid tier. "
                        f"Underlying error: {e}"
                    ) from e
                raise

        # Should not reach here, but safety net
        raise RuntimeError(f"Embedding failed after {self.max_retries} retries.") from last_exc

    @property
    def embed_dim(self) -> int:
        """Dimension of the embedding vectors (gemini-embedding-001 = 3072)."""
        return 3072


# ======================================================================
# LlamaIndex adapter
# ======================================================================

from llama_index.core.bridge.pydantic import PrivateAttr
import asyncio

class GoogleAIEmbedModel(BaseEmbedding):
    """LlamaIndex-compatible embedding model backed by Google GenAI.

    Passes batch/rate-limit settings through to ``GoogleAIEmbeddings``.
    """

    model_name: str = "gemini-embedding-001"
    _embeddings: GoogleAIEmbeddings = PrivateAttr()

    def __init__(
        self,
        api_keys: Optional[List[str]] = None,
        model: str = "gemini-embedding-001",
        batch_size: int = _DEFAULT_BATCH_SIZE,
        rpm_limit: int = _DEFAULT_RPM_LIMIT,
        max_retries: int = _DEFAULT_MAX_RETRIES,
    ):
        super().__init__()
        self._embeddings = GoogleAIEmbeddings(
            api_keys=api_keys,
            model=model,
            batch_size=batch_size,
            rpm_limit=rpm_limit,
            max_retries=max_retries,
        )
        self.model_name = model

    # --- Required overrides from BaseEmbedding ---

    def _get_text_embedding(self, text: str) -> List[float]:
        return self._embeddings.get_text_embedding(text)

    def _get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Override batch path so LlamaIndex uses our optimised batching."""
        return self._embeddings.get_text_embeddings(texts)

    def _get_query_embedding(self, query: str) -> List[float]:
        return self._embeddings.get_query_embedding(query)

    async def _aget_text_embedding(self, text: str) -> List[float]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_text_embedding, text)

    async def _aget_query_embedding(self, query: str) -> List[float]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_query_embedding, query)

    @property
    def embed_dim(self) -> int:
        return self._embeddings.embed_dim
