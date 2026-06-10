"""
Example: Using LlamaParse + Google AI embeddings with RAG System
Demonstrates the complete free-tier workflow.
"""

import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def example_basic_ingestion():
    """Example 1: Basic ingestion with default LlamaParse + Google AI."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 1: Basic Ingestion with Defaults")
    logger.info("="*60)
    
    from src.ingestion import build_ingestion_pipeline
    
    # This automatically uses:
    # - LlamaParse for layout-aware PDF parsing
    # - Google AI embeddings (gemini-embedding-001)
    # - Pinecone Serverless for vector storage
    
    logger.info("Building ingestion pipeline with LlamaParse + Google AI...")
    index = build_ingestion_pipeline(data_dir="./data")
    
    logger.info(f"✓ Ingestion complete!")
    return index


def example_custom_config():
    """Example 2: Using custom configuration."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 2: Custom Configuration")
    logger.info("="*60)
    
    from src.ingestion import build_ingestion_pipeline
    from src.config import RAGConfig, ParserType, EmbeddingProvider
    
    # Create custom config (e.g., use SimpleDirectoryReader with OpenAI embeddings)
    config = RAGConfig(
        parser=ParserType.SIMPLE_DIRECTORY,
        embeddings=EmbeddingProvider.OPENAI
    )
    
    logger.info(f"Building with Parser={config.parser.value}, Embeddings={config.embeddings.value}")
    index = build_ingestion_pipeline(data_dir="./data", config=config)
    
    return index


def example_query_engine():
    """Example 3: Using the built index for queries."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 3: Query Engine")
    logger.info("="*60)
    
    from src.ingestion import build_ingestion_pipeline
    
    index = build_ingestion_pipeline(data_dir="./data")
    
    # Create a query engine
    query_engine = index.as_query_engine()
    
    # Example queries
    queries = [
        "What are the key compliance requirements?",
        "Summarize the risk assessment findings",
        "List all regulatory deadlines mentioned"
    ]
    
    for query in queries:
        logger.info(f"\nQuery: {query}")
        try:
            response = query_engine.query(query)
            logger.info(f"Response: {response}")
        except Exception as e:
            logger.error(f"Error: {e}")


def example_check_embeddings():
    """Example 4: Direct embedding generation."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 4: Check Embeddings")
    logger.info("="*60)
    
    from src.embeddings.google_embeddings import GoogleAIEmbedModel
    
    embed_model = GoogleAIEmbedModel()
    
    test_texts = [
        "SEC regulation 10-K filing requirements",
        "Data breach notification compliance",
        "GDPR privacy policy standards"
    ]
    
    logger.info(f"Embedding dimension: {embed_model.embed_dim}")
    
    embeddings = embed_model.get_text_embeddings(test_texts)
    
    logger.info(f"Generated {len(embeddings)} embeddings")
    logger.info(f"First embedding shape: {len(embeddings[0])} dimensions")


def example_llamaparse_direct():
    """Example 5: Direct LlamaParse usage."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 5: Direct LlamaParse Usage")
    logger.info("="*60)
    
    from src.parsers.llamaparse_loader import LlamaParseDocumentLoader
    from pathlib import Path
    
    loader = LlamaParseDocumentLoader()
    
    # Load all PDFs from data directory
    documents = loader.load_data(data_dir="./data")
    
    logger.info(f"Loaded {len(documents)} documents/sections")
    
    if documents:
        logger.info(f"\nFirst document sample:")
        logger.info(f"  Title: {documents[0].metadata.get('file_name', 'N/A')}")
        logger.info(f"  Content length: {len(documents[0].get_content())} chars")


def example_groq_router():
    """Example 6: Run the LangGraph router backed by Groq for intent & guardrails."""
    logger.info("\n" + "="*60)
    logger.info("EXAMPLE 6: Groq-backed Router")
    logger.info("="*60)

    from src.routing import build_router

    # Build the router (uses GROQ_API_KEY from .env)
    app = build_router()

    # Minimal AgentState with a single message-like object
    class Msg:
        def __init__(self, content):
            self.content = content

    state = {
        "messages": [Msg("Please summarize the latest regulatory changes and list deadlines.")],
        "intent": "",
        "is_safe": False,
    }

    result = app.run(state)
    logger.info(f"Router result: {result}")


def main():
    """Run examples (choose which to run)."""
    
    logger.info("\n" + "█"*60)
    logger.info("█" + " "*58 + "█")
    logger.info("█" + " RAG System: LlamaParse + Google AI Examples ".center(58) + "█")
    logger.info("█" + " "*58 + "█")
    logger.info("█"*60)
    
    # Choose which examples to run:
    
    # Example 1: Basic ingestion
    try:
        index = example_basic_ingestion()
    except Exception as e:
        logger.error(f"Example 1 failed: {e}")
    
    # Example 2: Custom config
    # try:
    #     index = example_custom_config()
    # except Exception as e:
    #     logger.error(f"Example 2 failed: {e}")
    
    # Example 3: Query engine
    # try:
    #     example_query_engine()
    # except Exception as e:
    #     logger.error(f"Example 3 failed: {e}")
    
    # Example 4: Check embeddings
    try:
        example_check_embeddings()
    except Exception as e:
        logger.error(f"Example 4 failed: {e}")
    
    # Example 5: Direct LlamaParse
    # try:
    #     example_llamaparse_direct()
    # except Exception as e:
    #     logger.error(f"Example 5 failed: {e}")
    
    logger.info("\n" + "█"*60)
    logger.info("█" + " Examples Complete ".center(58) + "█")
    logger.info("█"*60)


if __name__ == "__main__":
    main()
