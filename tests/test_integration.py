"""
Test script to validate LlamaParse and Google AI embeddings integration.
"""

import logging
import sys
import tempfile
import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Add project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def test_imports():
    """Test that all required modules can be imported."""
    logger.info("Testing imports...")
    
    try:
        import llama_parse
        logger.info("✓ llama_parse imported successfully")
    except ImportError as e:
        logger.error(f"✗ Failed to import llama_parse: {e}")
        return False
    
    try:
        import google.generativeai
        logger.info("✓ google.generativeai imported successfully")
    except ImportError as e:
        logger.error(f"✗ Failed to import google.generativeai: {e}")
        return False
    
    try:
        from src.parsers.llamaparse_loader import LlamaParseDocumentLoader
        logger.info("✓ LlamaParseDocumentLoader imported successfully")
    except ImportError as e:
        logger.error(f"✗ Failed to import LlamaParseDocumentLoader: {e}")
        return False
    
    try:
        from src.embeddings.google_embeddings import GoogleAIEmbeddings, GoogleAIEmbedModel
        logger.info("✓ GoogleAI embeddings imported successfully")
    except ImportError as e:
        logger.error(f"✗ Failed to import Google embeddings: {e}")
        return False
    
    try:
        from src.config import RAGConfig, ParserType, EmbeddingProvider
        logger.info("✓ Config module imported successfully")
    except ImportError as e:
        logger.error(f"✗ Failed to import config: {e}")
        return False
        

    
    return True


def test_config():
    """Test configuration loading."""
    logger.info("\nTesting configuration...")
    
    try:
        from src.config import RAGConfig
        config = RAGConfig.from_env()
        logger.info(f"✓ Config loaded: Parser={config.parser.value}, Embeddings={config.embeddings.value}")
        config.validate()
        logger.info("✓ Configuration validated")
        return True
    except Exception as e:
        logger.error(f"✗ Configuration test failed: {e}")
        return False


def test_google_embeddings():
    """Test Google AI embeddings."""
    logger.info("\nTesting Google AI embeddings...")
    
    try:
        from src.embeddings.google_embeddings import GoogleAIEmbeddings
        embedder = GoogleAIEmbeddings(batch_size=2)
        
        # Test single embedding
        test_text = "This is a test sentence for embeddings."
        embedding = embedder.get_text_embedding(test_text)
        
        logger.info(f"✓ Generated embedding with dimension: {len(embedding)}")
        
        if len(embedding) == 3072:
            logger.info("✓ Embedding dimension is correct (3072)")
        else:
            logger.warning(f"⚠ Unexpected embedding dimension: {len(embedding)}")
            
        # Test batch embeddings
        test_texts = ["Batch sentence 1.", "Batch sentence 2.", "Batch sentence 3."]
        batch_embeddings = embedder.get_text_embeddings(test_texts)
        logger.info(f"✓ Generated {len(batch_embeddings)} batch embeddings")
        
        if len(batch_embeddings) == 3 and len(batch_embeddings[0]) == 3072:
            logger.info("✓ Batch embeddings work correctly")
            return True
        else:
            logger.warning(f"⚠ Unexpected batch embedding results")
            return False
            
    except Exception as e:
        logger.error(f"✗ Google embeddings test failed: {e}")
        return False





def test_llamaparse_loader():
    """Test LlamaParse loader initialization."""
    logger.info("\nTesting LlamaParse loader...")
    
    try:
        from src.parsers.llamaparse_loader import LlamaParseDocumentLoader
        loader = LlamaParseDocumentLoader()
        logger.info("✓ LlamaParse loader initialized successfully")
        
        # Check if data directory exists
        data_dir = Path("./data")
        if not data_dir.exists():
            logger.warning(f"⚠ Data directory doesn't exist: {data_dir}")
            logger.info("  To test full pipeline, create ./data and add PDF files")
        
        return True
    except Exception as e:
        logger.error(f"✗ LlamaParse loader test failed: {e}")
        return False


def test_full_pipeline():
    """Test full ingestion pipeline."""
    logger.info("\nTesting full ingestion pipeline...")
    
    try:
        from src.ingestion import build_ingestion_pipeline
        from src.config import RAGConfig
        
        logger.info("Testing with empty data directory...")
        config = RAGConfig(data_dir="./test_empty")
        
        # This should not fail even with no documents
        index = build_ingestion_pipeline(data_dir="./test_empty", config=config)
        logger.info("✓ Ingestion pipeline initialized successfully")
        
        return True
    except Exception as e:
        logger.error(f"✗ Ingestion pipeline test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_api_upload_and_processing():
    """Test the scenario to upload a file and verify successful processing."""
    logger.info("\nTesting file upload and processing scenario...")
    
    try:
        from fastapi import UploadFile
        import io
        import asyncio
        from src.api.main import upload_document, list_documents, ingest_documents
        
        test_file_path = Path("tests/test_upload_doc.txt")
        if not test_file_path.exists():
            test_file_path.write_text("This is a small test document to verify the upload and ingestion process.")
            
        with open(test_file_path, "rb") as f:
            content = f.read()
            
        # Create mock UploadFile
        upload_file = UploadFile(filename=test_file_path.name, file=io.BytesIO(content))
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        # 1. Upload
        logger.info("Uploading test document...")
        upload_result = loop.run_until_complete(upload_document(file=upload_file, api_key="test_key"))
        if upload_result.get("message") != "File uploaded successfully":
            logger.error(f"✗ File upload failed: {upload_result}")
            return False
        logger.info("✓ File uploaded successfully")
        
        # 2. Verify it is in the list
        logger.info("Verifying document is in the list...")
        list_result = list_documents(api_key="test_key")
        docs = list_result.get("documents", [])
        doc_info = next((d for d in docs if d.get("filename") == test_file_path.name), None)
        
        if not doc_info:
            logger.error("✗ Uploaded file not found in documents list")
            return False
            
        logger.info(f"✓ File found with status: {doc_info.get('status')}")
        
        # 3. Trigger ingestion (processing)
        logger.info("Triggering ingestion process...")
        ingest_result = ingest_documents(api_key="test_key")
        
        if ingest_result.get("message") == "Ingestion completed successfully":
            logger.info("✓ Ingestion completed successfully")
            return True
        else:
            logger.error(f"✗ Ingestion failed: {ingest_result}")
            return False
            
    except Exception as e:
        logger.error(f"✗ File upload and processing test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("RAG System Integration Tests")
    logger.info("=" * 60)
    
    results = {
        "Imports": test_imports(),
        "Configuration": test_config(),
        "Google Embeddings": test_google_embeddings(),
        "LlamaParse Loader": test_llamaparse_loader(),
        "Full Pipeline": test_full_pipeline(),
        "Upload and Processing": test_api_upload_and_processing(),
    }
    
    logger.info("\n" + "=" * 60)
    logger.info("Test Summary")
    logger.info("=" * 60)
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        logger.info(f"{status}: {test_name}")
    
    all_passed = all(results.values())
    
    if all_passed:
        logger.info("\n✓ All tests passed!")
        return 0
    else:
        logger.error("\n✗ Some tests failed. Check configuration and API keys.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
