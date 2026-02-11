"""Test document loaders to verify PDF and Word support."""

import os
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_imports():
    """Test if all required document loaders can be imported."""
    print("Testing document loader imports...")
    
    try:
        from langchain_community.document_loaders import (
            PyPDFLoader,
            TextLoader,
            Docx2txtLoader,
            UnstructuredMarkdownLoader,
            UnstructuredPowerPointLoader,
            UnstructuredExcelLoader
        )
        print("✓ All document loaders imported successfully")
        return True
    except ImportError as e:
        print(f"✗ Failed to import document loaders: {e}")
        return False

def test_text_splitter():
    """Test if text splitters can be imported."""
    print("\nTesting text splitter imports...")
    
    try:
        try:
            from langchain.text_splitters import RecursiveCharacterTextSplitter
            print("✓ Text splitters imported from langchain.text_splitters")
        except Exception:
            try:
                from langchain_text_splitters import RecursiveCharacterTextSplitter
                print("✓ Text splitters imported from langchain_text_splitters")
            except Exception:
                from langchain.text_splitter import RecursiveCharacterTextSplitter
                print("✓ Text splitters imported from langchain.text_splitter")
        return True
    except Exception as e:
        print(f"✗ Failed to import text splitters: {e}")
        return False

def test_embedding_factory():
    """Test if embedding factory works."""
    print("\nTesting embedding factory...")
    
    try:
        from open_agent.services.embedding_factory import EmbeddingFactory
        embeddings = EmbeddingFactory.create_embeddings()
        print(f"✓ Embedding factory created: {type(embeddings).__name__}")
        return True
    except Exception as e:
        print(f"✗ Failed to create embeddings: {e}")
        return False

def test_document_processor():
    """Test document processor initialization."""
    print("\nTesting document processor...")
    
    try:
        from open_agent.services.document_processor import DocumentProcessor
        processor = DocumentProcessor(chunk_size=1000, chunk_overlap=200)
        print(f"✓ Document processor initialized")
        print(f"  - chunk_size: {processor.chunk_size}")
        print(f"  - chunk_overlap: {processor.chunk_overlap}")
        print(f"  - vector_db_type: {getattr(processor, 'vector_db_type', 'not set')}")
        return True
    except Exception as e:
        print(f"✗ Failed to initialize document processor: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("Document Loaders Test Suite")
    print("=" * 60)
    
    results = []
    results.append(("Imports", test_imports()))
    results.append(("Text Splitters", test_text_splitter()))
    results.append(("Embedding Factory", test_embedding_factory()))
    results.append(("Document Processor", test_document_processor()))
    
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(r for _, r in results)
    print("\nOverall: " + ("✓ All tests passed" if all_passed else "✗ Some tests failed"))
    sys.exit(0 if all_passed else 1)
