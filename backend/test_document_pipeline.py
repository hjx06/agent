"""Test complete document processing pipeline (TXT, PDF, Word)."""

import os
import sys
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_test_documents(temp_dir):
    """Create test documents of different formats."""
    test_docs = {}
    
    # Create TXT document
    txt_path = os.path.join(temp_dir, "test_document.txt")
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write("""这是一个测试文本文档。

这个文档包含多个段落，用来测试文档分块功能。

第一段内容：
- 点1：这是第一个测试点
- 点2：这是第二个测试点
- 点3：这是第三个测试点

第二段内容：
文档处理系统应该能够正确处理多种文件格式，包括TXT、PDF和Word文档。
每个文档都应该被分割成合适大小的块，然后生成向量嵌入以支持语义搜索。

第三段内容：
这是最后一个测试段落，用来确保文档处理流程正常工作。
""")
    test_docs['txt'] = txt_path
    logger.info(f"Created test TXT file: {txt_path}")
    
    # Try to create PDF document
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        pdf_path = os.path.join(temp_dir, "test_document.pdf")
        c = canvas.Canvas(pdf_path, pagesize=letter)
        c.drawString(100, 750, "Test PDF Document")
        c.drawString(100, 730, "This is a test PDF for document processing.")
        c.drawString(100, 710, "")
        c.drawString(100, 690, "The system should be able to extract text from PDF files.")
        c.drawString(100, 670, "PDF support is important for enterprise document management.")
        c.drawString(100, 650, "")
        c.drawString(100, 630, "Test content 1: First paragraph of the PDF")
        c.drawString(100, 610, "Test content 2: Second paragraph of the PDF")
        c.drawString(100, 590, "Test content 3: Third paragraph of the PDF")
        c.save()
        test_docs['pdf'] = pdf_path
        logger.info(f"Created test PDF file: {pdf_path}")
    except ImportError:
        logger.warning("reportlab not installed; skipping PDF creation")
    except Exception as e:
        logger.warning(f"Failed to create PDF: {e}")
    
    # Try to create DOCX document
    try:
        from docx import Document
        
        docx_path = os.path.join(temp_dir, "test_document.docx")
        doc = Document()
        doc.add_heading('Test Word Document', 0)
        doc.add_paragraph('This is a test Word document for document processing.')
        doc.add_paragraph('')
        doc.add_heading('Section 1: Document Processing', level=1)
        doc.add_paragraph('The system should be able to extract text from Word documents.')
        doc.add_paragraph('Word document support is important for office document management.')
        doc.add_heading('Section 2: Multiple Paragraphs', level=1)
        doc.add_paragraph('This section contains multiple test paragraphs.')
        doc.add_paragraph('Paragraph 1: First content')
        doc.add_paragraph('Paragraph 2: Second content')
        doc.add_paragraph('Paragraph 3: Third content')
        doc.save(docx_path)
        test_docs['docx'] = docx_path
        logger.info(f"Created test DOCX file: {docx_path}")
    except ImportError:
        logger.warning("python-docx not installed; skipping DOCX creation")
    except Exception as e:
        logger.warning(f"Failed to create DOCX: {e}")
    
    return test_docs

def test_document_loading(file_path):
    """Test loading a document with the DocumentProcessor."""
    try:
        from open_agent.services.document_processor import DocumentProcessor
        
        processor = DocumentProcessor(chunk_size=500, chunk_overlap=100)
        documents = processor.load_document(file_path)
        
        logger.info(f"✓ Successfully loaded {len(documents)} document(s) from {Path(file_path).name}")
        
        # Show first 100 chars of first document
        if documents:
            content = documents[0].page_content
            preview = content[:100].replace('\n', ' ')
            logger.info(f"  Content preview: {preview}...")
        
        return documents
    except Exception as e:
        logger.error(f"✗ Failed to load document {file_path}: {e}")
        return None

def test_document_splitting(documents):
    """Test splitting documents into chunks."""
    try:
        from open_agent.services.document_processor import DocumentProcessor
        
        processor = DocumentProcessor(chunk_size=500, chunk_overlap=100)
        chunks = processor.split_documents(documents)
        
        logger.info(f"✓ Successfully split into {len(chunks)} chunk(s)")
        
        # Show stats
        total_length = sum(len(chunk.page_content) for chunk in chunks)
        logger.info(f"  Total chunk content length: {total_length} characters")
        logger.info(f"  Average chunk size: {total_length // len(chunks) if chunks else 0} characters")
        
        return chunks
    except Exception as e:
        logger.error(f"✗ Failed to split documents: {e}")
        return None

def test_full_pipeline(file_path):
    """Test the full document processing pipeline."""
    logger.info(f"\n{'='*60}")
    logger.info(f"Testing: {Path(file_path).name}")
    logger.info(f"{'='*60}")
    
    # Step 1: Load document
    logger.info("\n[1/3] Loading document...")
    documents = test_document_loading(file_path)
    if not documents:
        return False
    
    # Step 2: Split documents
    logger.info("\n[2/3] Splitting document into chunks...")
    chunks = test_document_splitting(documents)
    if not chunks:
        return False
    
    # Step 3: Summary
    logger.info("\n[3/3] Pipeline summary:")
    logger.info(f"  ✓ File: {Path(file_path).name}")
    logger.info(f"  ✓ Document count: {len(documents)}")
    logger.info(f"  ✓ Chunk count: {len(chunks)}")
    
    return True

if __name__ == "__main__":
    print("\n" + "="*60)
    print("Document Processing Pipeline Test")
    print("="*60)
    
    with TemporaryDirectory() as temp_dir:
        # Create test documents
        logger.info("Creating test documents...")
        test_docs = create_test_documents(temp_dir)
        
        if not test_docs:
            logger.error("No test documents created!")
            sys.exit(1)
        
        logger.info(f"Created {len(test_docs)} test document(s)")
        
        # Test each document
        results = {}
        for doc_type, file_path in test_docs.items():
            success = test_full_pipeline(file_path)
            results[doc_type] = success
        
        # Summary
        print("\n" + "="*60)
        print("Test Summary")
        print("="*60)
        
        for doc_type, success in results.items():
            status = "✓ PASS" if success else "✗ FAIL"
            print(f"{status}: {doc_type.upper()} document processing")
        
        all_passed = all(results.values())
        print("\nOverall: " + ("✓ All tests passed" if all_passed else "✗ Some tests failed"))
        
    sys.exit(0 if all_passed else 1)
