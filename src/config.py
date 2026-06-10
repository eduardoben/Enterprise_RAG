"""
Configuration management for RAG system components.
Centralizes settings for parsers, embeddings, storage, and batch processing.
"""

import os
from enum import Enum
from typing import Optional, Dict, Any
import yaml


class ParserType(Enum):
    """Available parser types."""
    LLAMAPARSE = "llamaparse"
    SIMPLE_DIRECTORY = "simple_directory"


class VectorStoreProvider(Enum):
    """Available vector store providers."""
    PINECONE = "pinecone"
    LLAMACLOUD = "llamacloud"


class LLMProvider(str, Enum):
    """Available LLM providers."""
    GROQ = "GROQ"
    NVIDIA = "NVIDIA"
    GOOGLE_AI = "GOOGLE_AI"


class EmbeddingProvider(Enum):
    """Available embedding providers."""
    GOOGLE_AI = "google_ai"
    OPENAI = "openai"
    OLLAMA = "ollama"


class LlamaParseTier(Enum):
    """LlamaParse parsing quality tiers.

    * ``COST_EFFECTIVE`` — fastest, lowest credit cost (default).
    * ``AGENTIC`` — best for complex layouts, tables, charts.
    * ``AGENTIC_PLUS`` — highest fidelity, most credits per page.
    """
    COST_EFFECTIVE = "cost_effective"
    AGENTIC = "agentic"
    AGENTIC_PLUS = "agentic_plus"


class Layer3Config(Enum):
    """
    Layer 3 Data Engine Configuration Pipelines.
    - CONFIG_A: Full LlamaCloud manages parsing, vectorization, embeddings, and storage natively.
    - CONFIG_B: LlamaParse + Google Cloud Embedding (gemini-embedding-001) + Pinecone + Groq.
    - CONFIG_C: LlamaParse + Local Embedding (Ollama) + Pinecone + Groq.
    """
    CONFIG_A = "A"
    CONFIG_B = "B"
    CONFIG_C = "C"


class RAGConfig:
    """Configuration for RAG system.

    Centralises all tunables: API keys, parser/embedding choices,
    batch-processing settings, and rate-limit parameters.
    """
    
    def __init__(
        self,
        parser: ParserType = ParserType.LLAMAPARSE,
        embeddings: EmbeddingProvider = EmbeddingProvider.GOOGLE_AI,
        llamacloud_pipeline_name: str = "enterprise-pipeline",
        llamacloud_project_name: str = "Default",
        llamacloud_project_id: Optional[str] = None,
        data_dir: str = "./data",
        # --- Batch & rate-limit settings ---
        embedding_batch_size: int = 5,
        embedding_rpm_limit: int = 14,
        embedding_max_retries: int = 3,
        parse_tier: LlamaParseTier = LlamaParseTier.COST_EFFECTIVE,
        parse_language: str = "es",
        parse_inter_file_delay: float = 2.0,
        parse_num_workers: int = 2,
        enable_deduplication: bool = True,
        manifest_path: Optional[str] = None,
        # --- Vector Store & Emdeddings Settings ---
        vector_store: VectorStoreProvider = VectorStoreProvider.PINECONE,
        ollama_model: str = "nomic-embed-text",
        pinecone_index_name: str = "enterprise-index",
        layer3_config: Layer3Config = Layer3Config.CONFIG_A,
        # --- LLM settings ---
        llm_provider: LLMProvider = LLMProvider.GROQ,
        llm_model: Optional[str] = None,
        # --- Free-tier throttling toggle ---
        free_tier_mode: bool = True,
    ):
        """
        Initialize RAG configuration.
        
        Args:
            parser: Document parser type (default: LlamaParse).
            embeddings: Embedding provider (default: Google AI).
            llamacloud_pipeline_name: Name of the LlamaCloud managed pipeline/index.
            llamacloud_project_name: Name of the LlamaCloud project.
            data_dir: Directory containing data files.
            embedding_batch_size: Number of texts per embed_content API call.
            embedding_rpm_limit: Max requests per minute for embeddings.
                Set to 0 to disable throttling (paid tiers).
            embedding_max_retries: Retry attempts on quota errors.
            parse_tier: LlamaParse quality tier.
            parse_language: Document language hint (default: "es").
            parse_inter_file_delay: Seconds between LlamaParse file calls.
            parse_num_workers: Concurrent LlamaParse upload workers (max 5
                on free tier).
            enable_deduplication: If True, skip already-processed documents.
            manifest_path: Path to the deduplication manifest JSON.
                Defaults to ``<data_dir>/.rag_manifest.json``.
            free_tier_mode: If True (default), applies conservative rate
                limits.  Set to False when using paid API tiers to
                remove throttling.
        """
        self.parser = parser
        self.embeddings = embeddings
        self.llamacloud_pipeline_name = llamacloud_pipeline_name
        self.llamacloud_project_name = llamacloud_project_name
        self.llamacloud_project_id = llamacloud_project_id
        self.data_dir = data_dir
        self.client_config = {}

        # Batch & rate-limit settings
        self.embedding_batch_size = embedding_batch_size
        self.embedding_max_retries = embedding_max_retries
        self.parse_tier = parse_tier
        self.parse_language = parse_language
        self.parse_inter_file_delay = parse_inter_file_delay
        self.parse_num_workers = parse_num_workers
        self.enable_deduplication = enable_deduplication
        self.manifest_path = manifest_path
        self.vector_store = vector_store
        self.ollama_model = ollama_model
        self.pinecone_index_name = pinecone_index_name
        self.layer3_config = layer3_config
        self.llm_provider = llm_provider
        
        if not llm_model:
            # Set sensible defaults based on provider
            if llm_provider == LLMProvider.GROQ:
                self.llm_model = "llama-3.3-70b-versatile"
            elif llm_provider == LLMProvider.NVIDIA:
                self.llm_model = "nvidia/nemotron-3-ultra-550b-a55b"#"meta/llama-3.1-70b-instruct"
            else:
                self.llm_model = "models/gemma-4-31b-it"
        else:
            self.llm_model = llm_model
            
        self.free_tier_mode = free_tier_mode

        # Apply free-tier vs paid-tier defaults
        if free_tier_mode:
            self.embedding_rpm_limit = embedding_rpm_limit  # throttled
        else:
            # Paid tier: remove throttling
            self.embedding_rpm_limit = 0  # unlimited
            self.parse_num_workers = min(parse_num_workers, 10)
            self.parse_inter_file_delay = 0.5  # minimal delay

        # API Keys
        self.llamaindex_api_key = os.getenv("LLAMAINDEX_API_KEY")
        
        # Load multiple Google keys if provided
        google_keys_str = os.getenv("GOOGLE_GENAI_API_KEYS", "")
        google_keys_str = google_keys_str.strip("[]")
        self.google_api_keys = [k.strip(' "\'') for k in google_keys_str.split(",") if k.strip(' "\'')]
        single_google_key = os.getenv("GOOGLE_GENAI_API_KEY", "")
        if not self.google_api_keys and single_google_key:
            # In case the user put the comma-separated list in the old variable name
            single_google_key = single_google_key.strip("[]")
            self.google_api_keys = [k.strip(' "\'') for k in single_google_key.split(",") if k.strip(' "\'')]
            
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.nvidia_api_key = os.getenv("NVIDIA_API_KEY")
    
    @classmethod
    def from_env(cls, scenario: str = None) -> "RAGConfig":
        """Create config from environment variables."""
        from dotenv import load_dotenv
        load_dotenv(override=True)  # Force reload to pick up live .env edits
        
        parser = ParserType(os.getenv("RAG_PARSER", "llamaparse"))
        embeddings = EmbeddingProvider(os.getenv("RAG_EMBEDDINGS", "google_ai"))
        vector_store = VectorStoreProvider(os.getenv("RAG_VECTOR_STORE", "pinecone"))
        ollama_model = os.getenv("OLLAMA_MODEL", "nomic-embed-text")
        pinecone_index = os.getenv("PINECONE_INDEX_NAME", "enterprise-index")
        llamacloud_pipeline = os.getenv("LLAMA_CLOUD_PIPELINE_NAME", os.getenv("LLAMACLOUD_PIPELINE_NAME", "enterprise-pipeline"))
        llamacloud_project = os.getenv("LLAMA_CLOUD_PROJECT_NAME", os.getenv("LLAMACLOUD_PROJECT_NAME", "Test"))
        llamacloud_project_id = os.getenv("LLAMA_CLOUD_PROJECT_ID", os.getenv("LLAMACLOUD_PROJECT_ID"))
        data_dir = os.getenv("RAG_DATA_DIR", "./data")

        # Batch settings from env (with safe defaults)
        embedding_batch_size = int(os.getenv("EMBEDDING_BATCH_SIZE", "5"))
        embedding_rpm_limit = int(os.getenv("EMBEDDING_RPM_LIMIT", "14"))
        embedding_max_retries = int(os.getenv("EMBEDDING_MAX_RETRIES", "3"))

        # LlamaParse settings
        parse_tier = LlamaParseTier(os.getenv("LLAMAPARSE_TIER", "cost_effective"))
        parse_language = os.getenv("LLAMAPARSE_LANGUAGE", "es")
        parse_inter_file_delay = float(os.getenv("LLAMAPARSE_FILE_DELAY", "2.0"))
        parse_num_workers = int(os.getenv("LLAMAPARSE_NUM_WORKERS", "2"))

        # Deduplication
        enable_dedup = os.getenv("RAG_ENABLE_DEDUP", "true").lower() in (
            "true", "1", "yes"
        )
        manifest_path = os.getenv("RAG_MANIFEST_PATH")

        # Free tier mode toggle
        free_tier = os.getenv("RAG_FREE_TIER_MODE", "true").lower() in (
            "true", "1", "yes"
        )

        # Layer 3 Pipeline configuration toggle
        layer3_val = os.getenv("LAYER3_CONFIG", "A").upper()
        layer3_config = Layer3Config(layer3_val)

        # LLM Provider
        llm_provider_val = os.getenv("LLM_PROVIDER", "GROQ").upper()
        try:
            llm_provider = LLMProvider(llm_provider_val)
        except ValueError:
            llm_provider = LLMProvider.GROQ
        llm_model = os.getenv("LLM_MODEL")

        # Client config YAML
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if scenario:
            client_config_path = os.path.join(base_dir, "configs", f"{scenario}.yaml")
        else:
            env_path = os.getenv("CLIENT_CONFIG_PATH", "configs/conversational_rag.yaml")
            client_config_path = env_path if os.path.isabs(env_path) else os.path.join(base_dir, env_path)
            
        client_config = {}
        if os.path.exists(client_config_path):
            with open(client_config_path, "r", encoding="utf-8") as f:
                client_config = yaml.safe_load(f) or {}
        else:
            raise FileNotFoundError(f"Configuration file not found: {client_config_path}")

        config = cls(
            parser=parser,
            embeddings=embeddings,
            llamacloud_pipeline_name=llamacloud_pipeline,
            llamacloud_project_name=llamacloud_project,
            llamacloud_project_id=llamacloud_project_id,
            data_dir=data_dir,
            embedding_batch_size=embedding_batch_size,
            embedding_rpm_limit=embedding_rpm_limit,
            embedding_max_retries=embedding_max_retries,
            parse_tier=parse_tier,
            parse_language=parse_language,
            parse_inter_file_delay=parse_inter_file_delay,
            parse_num_workers=parse_num_workers,
            enable_deduplication=enable_dedup,
            manifest_path=manifest_path,
            vector_store=vector_store,
            ollama_model=ollama_model,
            pinecone_index_name=pinecone_index,
            layer3_config=layer3_config,
            llm_provider=llm_provider,
            llm_model=llm_model,
            free_tier_mode=free_tier,
        )
        config.client_config = client_config
        return config
    
    def validate(self) -> bool:
        """
        Validate configuration has required API keys.
        
        Returns:
            True if valid, raises exception otherwise.
        """
        if self.parser == ParserType.LLAMAPARSE and not self.llamaindex_api_key:
            raise ValueError("LlamaParse selected but LLAMAINDEX_API_KEY not found.")
        
        if self.embeddings == EmbeddingProvider.GOOGLE_AI and not self.google_api_keys:
            raise ValueError("Google AI selected but GOOGLE_GENAI_API_KEYS or GOOGLE_GENAI_API_KEY not found.")
        
        if self.embeddings == EmbeddingProvider.OPENAI and not self.openai_api_key:
            raise ValueError("OpenAI selected but OPENAI_API_KEY not found.")
            
        if self.llm_provider == LLMProvider.GROQ and not self.groq_api_key:
            raise ValueError("Groq provider selected but GROQ_API_KEY not found.")
            
        if self.llm_provider == LLMProvider.NVIDIA and not self.nvidia_api_key:
            raise ValueError("NVIDIA provider selected but NVIDIA_API_KEY not found.")
            
        if self.llm_provider == LLMProvider.GOOGLE_AI and not self.google_api_keys:
            raise ValueError("Google AI provider selected but GOOGLE_GENAI_API_KEY not found.")
        
        return True
