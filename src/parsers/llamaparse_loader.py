"""
LlamaParse-based document loader for layout-aware document parsing.
====================================================================
Integrates with LlamaIndex to handle complex PDFs, DOCX, and CSV files.

Supports:
* **Parsing quality tiers** — ``cost_effective``, ``agentic``, ``agentic_plus``
* **Multi-format** — PDF, DOCX, CSV (and all LlamaParse-supported types)
* **Recursive scanning** — discovers files in subdirectories
* **Filtered loading** — accepts a pre-filtered list of paths (for dedup)
* **Rate-aware delays** — pauses between files to respect concurrency limits

Free-tier reference:
    10,000 credits/month  ·  ~1,000 pages  ·  5 concurrent jobs
"""

import os
import time
from pathlib import Path
from typing import List, Optional, Set

from llama_index.core.schema import Document
import logging

logger = logging.getLogger(__name__)

# Supported file extensions for document loading
DEFAULT_EXTENSIONS: Set[str] = {".pdf", ".docx", ".csv"}


class LlamaParseDocumentLoader:
    """Load and parse documents using LlamaParse API.

    Parameters
    ----------
    api_key : str, optional
        LlamaParse API key.  Falls back to ``LLAMAINDEX_API_KEY`` env var.
    tier : str
        Parsing quality tier.  One of:
        - ``"cost_effective"`` — fastest / cheapest (default)
        - ``"agentic"`` — best for complex layouts, tables
        - ``"agentic_plus"`` — highest fidelity
    language : str
        Document language hint (default ``"es"`` for Spanish).
    result_type : str
        Output format: ``"markdown"`` (default) or ``"text"``.
    inter_file_delay : float
        Seconds to wait between parsing consecutive files (default 2.0).
        Helps respect the free-tier 5-concurrent-job limit.
    num_workers : int
        Number of concurrent upload workers (default 2, capped at 5 for
        free tier).
    """

    # Valid quality tiers
    VALID_TIERS = {"cost_effective", "agentic", "agentic_plus"}

    def __init__(
        self,
        api_key: Optional[str] = None,
        tier: str = "cost_effective",
        language: str = "es",
        result_type: str = "text",
        inter_file_delay: float = 2.0,
        num_workers: int = 2,
    ):
        self.api_key = api_key or os.getenv("LLAMAINDEX_API_KEY")
        if not self.api_key:
            raise ValueError(
                "LlamaParse API key not found. Set LLAMAINDEX_API_KEY env var."
            )

        if tier not in self.VALID_TIERS:
            raise ValueError(
                f"Invalid tier '{tier}'. Must be one of: {self.VALID_TIERS}"
            )

        self.tier = tier
        self.language = language
        self.result_type = result_type
        self.inter_file_delay = inter_file_delay
        self.num_workers = min(num_workers, 5)  # free tier = 5 max

        try:
            from llama_cloud.client import LlamaCloud

            self.client = LlamaCloud(
                token=self.api_key
            )
            logger.info(
                "✓ LlamaCloud ready (tier=%s, lang=%s)",
                self.tier,
                self.language,
            )
        except ImportError:
            raise ImportError(
                "llama-cloud not installed. Run: pip install llama-cloud"
            )

    # ------------------------------------------------------------------
    # Primary loading methods
    # ------------------------------------------------------------------

    def load_data(
        self,
        data_dir: str = "./data",
        extensions: Optional[Set[str]] = None,
    ) -> List[Document]:
        """Recursively load and parse all supported files from a directory.

        Args:
            data_dir: Root directory to scan (recursively).
            extensions: File extensions to include.  Defaults to
                ``{".pdf", ".docx", ".csv"}``.

        Returns:
            List of LlamaIndex ``Document`` objects.
        """
        data_path = Path(data_dir)
        if not data_path.exists():
            logger.warning("Data directory %s does not exist.", data_dir)
            return []

        exts = extensions or DEFAULT_EXTENSIONS
        files = self._discover_files(data_path, exts)

        if not files:
            logger.warning("No supported files found in %s", data_dir)
            return []

        return self._parse_files(files)

    def load_data_filtered(self, file_paths: List[Path]) -> List[Document]:
        """Parse a pre-filtered list of files (e.g. from ``DocumentTracker``).

        This avoids re-scanning the directory and is the recommended entry
        point when deduplication is active.

        Args:
            file_paths: List of absolute ``Path`` objects to parse.

        Returns:
            List of LlamaIndex ``Document`` objects.
        """
        if not file_paths:
            logger.info("No files to parse (empty list).")
            return []

        # Validate all files exist
        valid = [p for p in file_paths if p.exists()]
        missing = len(file_paths) - len(valid)
        if missing:
            logger.warning("%d file(s) not found — skipping.", missing)

        return self._parse_files(valid)

    def load_file(self, file_path: str) -> List[Document]:
        """Load and parse a single file.

        Args:
            file_path: Path to the document.

        Returns:
            List of LlamaIndex ``Document`` objects.
        """
        fpath = Path(file_path)
        if not fpath.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        return self._parse_files([fpath])

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _discover_files(
        self, root: Path, extensions: Set[str]
    ) -> List[Path]:
        """Recursively find files matching the given extensions."""
        files: List[Path] = []
        for ext in extensions:
            files.extend(root.rglob(f"*{ext}"))
        files.sort()
        logger.info("Discovered %d file(s) in %s", len(files), root)
        return files

    def _parse_files(self, files: List[Path]) -> List[Document]:
        """Parse a list of files with inter-file delay and error handling."""
        documents: List[Document] = []
        total = len(files)

        logger.info(
            "Starting LlamaParse (%s tier) for %d file(s)…", self.tier, total
        )

        for idx, fpath in enumerate(files, 1):
            try:
                # 1. Check for a manual pre-parsed markdown file in the same directory
                manual_md_file = fpath.with_suffix(".md")
                # 2. Check for an automatic cache file
                cache_dir = fpath.parent / ".llamaparse_cache"
                cache_file = cache_dir / f"{fpath.name}.md"

                if manual_md_file.exists():
                    logger.info("[%d/%d] Skipping API: Found pre-parsed manual file: %s", idx, total, manual_md_file.name)
                    with open(manual_md_file, "r", encoding="utf-8") as f:
                        content = f.read()
                    documents.extend([Document(text=content, metadata={"file_name": fpath.name, "source": "manual_cache"})])
                    continue
                elif cache_file.exists():
                    logger.info("[%d/%d] Skipping API: Found cached LlamaParse result: %s", idx, total, cache_file.name)
                    with open(cache_file, "r", encoding="utf-8") as f:
                        content = f.read()
                    documents.extend([Document(text=content, metadata={"file_name": fpath.name, "source": "llamaparse_cache"})])
                    continue

                logger.info(
                    "[%d/%d] Uploading and Parsing via API (tier=%s): %s", idx, total, self.tier, fpath.name
                )
                
                from llama_parse import LlamaParse
                
                parser = LlamaParse(
                    api_key=self.api_key,
                    result_type=self.result_type,
                    language=self.language,
                )
                
                try:
                    loaded_docs = parser.load_data(str(fpath))
                except Exception as e:
                    logger.error("✗ LlamaParse error for %s: %s", fpath.name, e)
                    raise
                
                if not loaded_docs:
                    error_msg = f"LlamaCloud API returned an empty result for {fpath.name}. " \
                                f"This usually means the file was rejected by the API (e.g. timeout, file size limit, or unsupported formatting). " \
                                f"Please try parsing it via the LlamaCloud UI directly."
                    logger.error("✗ %s", error_msg)
                    raise RuntimeError(error_msg)

                # Assemble markdown pages
                full_text = "\n\n".join(page.text for page in loaded_docs if page.text)
                
                doc = Document(
                    text=full_text,
                    metadata={
                        "file_name": fpath.name,
                        "source": "llamacloud_api",
                        "llamacloud_job_id": "llama_parse_job",
                    }
                )
                parsed_docs = [doc]

                # Save the successfully parsed documents into the cache directory
                cache_dir.mkdir(parents=True, exist_ok=True)
                with open(cache_file, "w", encoding="utf-8") as f:
                    f.write(full_text)
                logger.debug("Saved parsed result to local cache: %s", cache_file)

                documents.extend(parsed_docs)
                logger.info(
                    "✓ Parsed %s → %d document(s)", fpath.name, len(parsed_docs)
                )
            except Exception as e:
                import traceback
                error_details = traceback.format_exc()
                if self._is_quota_error(e):
                    error_msg = (
                        "LlamaParse Quota Reached: You may have exceeded "
                        "your 10,000 free credits/month or the concurrent "
                        "processing limit."
                    )
                    logger.error("✗ %s\nDetails: %s", error_msg, e)
                    raise RuntimeError(
                        f"{error_msg} Underlying error: {e}"
                    ) from e
                logger.error("✗ Error parsing %s: %s\nTraceback:\n%s", fpath.name, e, error_details)
                # Re-raise to ensure the ingestion pipeline catches it and marks the file as failed
                raise RuntimeError(f"Failed to parse {fpath.name}: {e}") from e

            # Delay between files (skip after last file)
            if self.inter_file_delay > 0 and idx < total:
                logger.debug(
                    "Inter-file delay: %.1fs", self.inter_file_delay
                )
                time.sleep(self.inter_file_delay)

        logger.info(
            "✓ LlamaParse complete. %d document section(s) from %d file(s).",
            len(documents),
            total,
        )
        return documents

    @staticmethod
    def _is_quota_error(exc: Exception) -> bool:
        """Check if an exception indicates a quota / rate-limit error."""
        error_str = str(exc).lower()
        return any(
            k in error_str
            for k in ("429", "rate limit", "quota", "resource exhausted")
        )
