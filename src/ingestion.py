"""
Layer 3 – Data Engine & Ingestion (LlamaCloud Managed Pipeline)
============================================================
Ingests documents directly into LlamaCloud's managed SaaS platform.
This removes the need for Pinecone and local chunking logic, offloading
everything to LlamaIndex's official managed platform.

Key features:
    * **LlamaCloud Managed Indexes**: Fully hosted RAG pipeline.
    * **Google Embeddings**: Using Gemini models via LlamaIndex.
    * **MCP Ready**: Directly compatible with @llamaindex/mcp-server-llamacloud.
"""

import logging
from llama_index.core import Settings, SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_cloud_services import LlamaCloudIndex
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec
from llama_index.llms.groq import Groq
from dotenv import load_dotenv

from src.config import RAGConfig, ParserType, EmbeddingProvider, VectorStoreProvider, Layer3Config
from src.parsers.llamaparse_loader import LlamaParseDocumentLoader
from src.embeddings.google_embeddings import GoogleAIEmbedModel

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Embedding model helper
# ---------------------------------------------------------------------------
def _resolve_embed_model(config: RAGConfig):
    """Return the configured embedding model instance."""
    if config.embeddings == EmbeddingProvider.GOOGLE_AI:
        logger.info(
            "✓ Using Google AI embeddings (batch=%d, rpm=%s, retries=%d)",
            config.embedding_batch_size,
            config.embedding_rpm_limit or "unlimited",
            config.embedding_max_retries,
        )
        return GoogleAIEmbedModel(
            api_keys=config.google_api_keys,
            batch_size=config.embedding_batch_size,
            rpm_limit=config.embedding_rpm_limit,
            max_retries=config.embedding_max_retries,
        )
    elif config.embeddings == EmbeddingProvider.OLLAMA:
        logger.info("Using Ollama embeddings (model=%s)", config.ollama_model)
        return OllamaEmbedding(model_name=config.ollama_model)
    else:
        logger.info("Using OpenAI embeddings (requires paid API)")
        return OpenAIEmbedding(api_key=config.openai_api_key)


def _resolve_llm(config: RAGConfig):
    """Return the configured LLM instance."""
    from src.config import LLMProvider
    if config.llm_provider == LLMProvider.NVIDIA:
        from llama_index.llms.openai_like import OpenAILike
        return OpenAILike(
            model=config.llm_model,
            api_key=config.nvidia_api_key,
            api_base="https://integrate.api.nvidia.com/v1",
            is_chat_model=True
        )
    elif config.llm_provider == LLMProvider.GOOGLE_AI:
        from llama_index.llms.openai_like import OpenAILike
        # Google AI Studio supports OpenAI compatible REST API
        return OpenAILike(
            model=config.llm_model.replace("models/", ""), # Strip if present
            api_key=config.google_api_keys[0] if config.google_api_keys else None,
            api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
            is_chat_model=True
        )
    else:
        from llama_index.llms.groq import Groq
        return Groq(model=config.llm_model, api_key=config.groq_api_key)


# ---------------------------------------------------------------------------
# Ingestion pipeline (build index from documents)
# ---------------------------------------------------------------------------
def build_ingestion_pipeline(data_dir: str = None, config: RAGConfig = None):
    """
    Ingest documents into the selected Layer 3 Data Engine pipeline.

    Args:
        data_dir: Directory containing document files.
        config:   ``RAGConfig`` instance.

    Returns:
        The ``VectorStoreIndex`` or ``LlamaCloudIndex``.
    """
    if config is None:
        config = RAGConfig.from_env()
    config.validate()

    resolved_data_dir = data_dir if data_dir is not None else config.data_dir

    logger.info("RAG Config: Layer3=%s, Pipeline=%s", config.layer3_config.value, config.llamacloud_pipeline_name)

    # Resolve LLM
    Settings.llm = _resolve_llm(config)

    if config.layer3_config == Layer3Config.CONFIG_A:
        # Config A: LlamaCloud completely handles data engine
        logger.info("Using CONFIG_A: LlamaCloud Native Data Engine")
        # For LlamaCloud, we can use simple directory reader for raw file upload
        raw_documents = SimpleDirectoryReader(
            resolved_data_dir, 
            required_exts=[".pdf", ".docx", ".csv", ".txt", ".md"]
        ).load_data()
        
        # Group by file_path so a multi-page PDF becomes one single CloudDocument
        doc_map = {}
        for doc in raw_documents:
            fp = doc.metadata.get("file_path", doc.id_)
            if fp not in doc_map:
                doc_map[fp] = {
                    "text": doc.text or "",
                    "metadata": doc.metadata,
                    "excluded_embed_metadata_keys": doc.excluded_embed_metadata_keys,
                    "excluded_llm_metadata_keys": doc.excluded_llm_metadata_keys,
                    "id_": doc.id_
                }
            else:
                doc_map[fp]["text"] += "\n" + (doc.text or "")

        # Explicitly remove local embed model injection to rely on LlamaCloud server-side processing
        # Settings.embed_model is not needed here

        try:
            # Initialize connection to LlamaCloud Index
            index = LlamaCloudIndex(
                name=config.llamacloud_pipeline_name,
                project_name=config.llamacloud_project_name,
                project_id=config.llamacloud_project_id,
                api_key=config.llamaindex_api_key,
            )
            
            from llama_cloud import CloudDocumentCreate
            
            # Find existing files so we don't re-ingest them
            try:
                existing_docs_resp = index._client.pipelines.list_pipeline_documents(pipeline_id=index.pipeline.id)
                existing_docs = getattr(existing_docs_resp, 'data', existing_docs_resp) if hasattr(existing_docs_resp, 'data') else existing_docs_resp
                existing_names = set()
                for pf in existing_docs:
                    name = getattr(pf, 'name', None)
                    if not name:
                        meta = getattr(pf, 'metadata', {})
                        name = meta.get('file_name') if isinstance(meta, dict) else None
                    if name:
                        existing_names.add(name)
            except Exception as e:
                logger.warning(f"Could not fetch existing documents for deduplication: {e}")
                existing_names = set()
                
            requests = [
                CloudDocumentCreate(
                    text=d["text"],
                    metadata=d["metadata"],
                    excluded_embed_metadata_keys=d["excluded_embed_metadata_keys"],
                    excluded_llm_metadata_keys=d["excluded_llm_metadata_keys"],
                    id=d["id_"],
                )
                for d in doc_map.values()
                if d["metadata"].get("file_name") not in existing_names
            ]
            
            if requests:
                logger.info(f"Ingesting {len(requests)} new document(s) into LlamaCloud...")
                # Upsert documents directly to the correct pipeline ID (non-blocking)
                index._client.pipelines.upsert_batch_pipeline_documents(
                    pipeline_id=index.pipeline.id,
                    request=requests
                )
            else:
                logger.info("No new documents to ingest. All files are already in LlamaCloud.")
        except Exception as e:
            if "Unknown index name" in str(e) or "404" in str(e) or "not found" in str(e).lower():
                logger.info(f"Index '{config.llamacloud_pipeline_name}' not found. Creating it automatically...")
                index = LlamaCloudIndex.from_documents(
                    documents,
                    name=config.llamacloud_pipeline_name,
                    project_name=config.llamacloud_project_name,
                    project_id=config.llamacloud_project_id,
                    api_key=config.llamaindex_api_key,
                )
            else:
                logger.error(f"Failed to connect or ingest into LlamaCloud Index: {e}")
                raise RuntimeError(f"Ingestion failed: {e}")
            
        logger.info("✓ LlamaCloud ingestion pipeline complete!")
        return index

    elif config.layer3_config in (Layer3Config.CONFIG_B, Layer3Config.CONFIG_C):
        # Both B and C use LlamaParse + Pinecone
        logger.info(f"Using {config.layer3_config.name}: LlamaParse + Pinecone Vector Store")
        
        if config.layer3_config == Layer3Config.CONFIG_B:
            # CONFIG B: Gemini Embeddings
            config.embeddings = EmbeddingProvider.GOOGLE_AI
        else:
            # CONFIG C: Ollama Embeddings
            config.embeddings = EmbeddingProvider.OLLAMA
            
        embed_model = _resolve_embed_model(config)
        Settings.embed_model = embed_model
        
        logger.info("Parsing documents using LlamaParse...")
        loader = LlamaParseDocumentLoader(
            api_key=config.llamaindex_api_key,
            tier=config.parse_tier.value,
            language=config.parse_language,
            inter_file_delay=config.parse_inter_file_delay,
            num_workers=config.parse_num_workers,
        )
        documents = loader.load_data(resolved_data_dir)
        
        if not documents:
            logger.warning("No documents loaded. Aborting ingestion.")
            return None

        logger.info("Initializing Pinecone vector store...")
        pc = Pinecone(api_key=config.pinecone_api_key)
        
        # Check if index exists, create if not
        if config.pinecone_index_name not in pc.list_indexes().names():
            logger.info("Pinecone index '%s' not found. Creating automatically...", config.pinecone_index_name)
            try:
                # Do a dummy embed to get dimension
                dummy_embed = embed_model.get_text_embedding("test")
                dim = len(dummy_embed)
                logger.info("Detected embedding dimension: %d", dim)
            except Exception as e:
                logger.error("Could not determine embedding dimension: %s", e)
                raise

            pc.create_index(
                name=config.pinecone_index_name,
                dimension=dim,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )
            import time
            logger.info("Waiting for Pinecone index to initialize...")
            time.sleep(10)  # Wait for index to be ready
            
        pinecone_index = pc.Index(config.pinecone_index_name)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)
        
        logger.info("Ingesting %d document(s) locally to Pinecone...", len(documents))
        index = VectorStoreIndex.from_documents(
            documents, storage_context=storage_context, show_progress=True
        )
        logger.info("✓ Pinecone ingestion complete!")
        return index


# ---------------------------------------------------------------------------
# Query engine from existing index (no ingestion required)
# ---------------------------------------------------------------------------
def get_query_engine(pipeline_name: str = None, config: RAGConfig = None, similarity_top_k: int = 2):
    """
    Connect to an **existing** index and return a LlamaIndex query engine.
    """
    if config is None:
        config = RAGConfig.from_env()

    config.validate()
    
    # Ensure LLM is set for the engine
    Settings.llm = _resolve_llm(config)

    if config.layer3_config == Layer3Config.CONFIG_A:
        resolved_pipeline = pipeline_name or config.llamacloud_pipeline_name
        # Connect to existing LlamaCloud Managed Index
        index = LlamaCloudIndex(
            name=resolved_pipeline,
            project_name=config.llamacloud_project_name,
            project_id=config.llamacloud_project_id,
            api_key=config.llamaindex_api_key,
        )
        query_engine = index.as_query_engine(
            llm=Settings.llm,
            dense_similarity_top_k=similarity_top_k,
            sparse_similarity_top_k=similarity_top_k,
            alpha=0.7,
            enable_reranking=True,
            rerank_top_n=similarity_top_k,
        )
        logger.info(
            "✓ LlamaCloud Query engine ready: pipeline='%s', top_k=%d",
            resolved_pipeline,
            similarity_top_k,
        )
        return query_engine
    else:
        if config.layer3_config == Layer3Config.CONFIG_B:
            config.embeddings = EmbeddingProvider.GOOGLE_AI
        elif config.layer3_config == Layer3Config.CONFIG_C:
            config.embeddings = EmbeddingProvider.OLLAMA
            
        embed_model = _resolve_embed_model(config)
        Settings.embed_model = embed_model
        
        pc = Pinecone(api_key=config.pinecone_api_key)
        pinecone_index = pc.Index(config.pinecone_index_name)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        index = VectorStoreIndex.from_vector_store(vector_store)
        query_engine = index.as_query_engine(similarity_top_k=similarity_top_k)
        logger.info(
            "✓ Pinecone Query engine ready: index='%s', top_k=%d",
            config.pinecone_index_name,
            similarity_top_k,
        )
        return query_engine


