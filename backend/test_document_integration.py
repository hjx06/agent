"""Integration test for document processing with database status updates."""

import os
import sys
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'open_agent'))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_document_upload_and_process():
    """Test document upload and processing with database status updates."""
    try:
        from sqlalchemy.orm import Session
        from open_agent.db.database import get_db, engine, Base
        from open_agent.models.knowledge_base import KnowledgeBase, Document
        from open_agent.services.knowledge_base import KnowledgeBaseService
        from open_agent.services.document import DocumentService
        from fastapi import UploadFile
        import asyncio
        from io import BytesIO
        
        # Initialize database
        logger.info("Initializing database...")
        Base.metadata.create_all(bind=engine)
        
        # Create test data
        logger.info("Creating test knowledge base...")
        db = next(get_db())
        
        # Create or get test KB
        kb_service = KnowledgeBaseService(db)
        kb = kb_service.get_knowledge_bases(limit=1)
        if kb:
            kb = kb[0]
            logger.info(f"Using existing KB: {kb.name} (ID: {kb.id})")
        else:
            kb_data = {
                "name": "Test KB for Document Processing",
                "description": "Test knowledge base",
                "embedding_model": "embedding-3",
                "chunk_size": 1000,
                "chunk_overlap": 200
            }
            kb = kb_service.create_knowledge_base(kb_data)
            logger.info(f"Created test KB: {kb.name} (ID: {kb.id})")
        
        # Create test file
        with TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test_status.txt")
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write("""文档状态测试

这是一个用来测试文档处理状态更新的测试文件。

该文件的目的是验证：
1. 文档上传后创建数据库记录
2. 文档处理后is_processed标志被正确设置
3. chunk_count被正确记录
4. 处理错误被捕获和记录

测试内容段落1：
这是第一个测试段落，包含一些文本内容。

测试内容段落2：
这是第二个测试段落，用来测试分块功能。

测试内容段落3：
这是最后一个测试段落。
""")
            
            # Simulate file upload
            logger.info(f"Uploading test file: {test_file}")
            
            # Create a mock UploadFile
            class MockUploadFile:
                def __init__(self, path):
                    self.filename = Path(path).name
                    self.size = os.path.getsize(path)
                    self._path = path
                
                async def read(self):
                    with open(self._path, 'rb') as f:
                        return f.read()
            
            file = MockUploadFile(test_file)
            
            # Upload document
            doc_service = DocumentService(db)
            
            async def upload_and_process():
                document = await doc_service.upload_document(file, kb.id)
                logger.info(f"✓ Document uploaded: {document.filename} (ID: {document.id})")
                logger.info(f"  - is_processed: {document.is_processed}")
                logger.info(f"  - chunk_count: {document.chunk_count}")
                
                # Process document
                result = await doc_service.process_document(document.id, kb.id)
                logger.info(f"✓ Document processing result: {result['status']}")
                
                # Refresh from database to verify status was persisted
                db.refresh(document)
                logger.info(f"✓ Database verification:")
                logger.info(f"  - is_processed: {document.is_processed} (expected: True)")
                logger.info(f"  - chunk_count: {document.chunk_count} (expected: > 0)")
                logger.info(f"  - processing_error: {document.processing_error}")
                
                # Verify status
                if document.is_processed and document.chunk_count > 0:
                    logger.info("✓ Document status correctly updated in database!")
                    return True
                else:
                    logger.error("✗ Document status NOT correctly updated")
                    return False
            
            success = asyncio.run(upload_and_process())
            db.close()
            return success
            
    except Exception as e:
        logger.error(f"✗ Test failed: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    print("\n" + "="*60)
    print("Document Processing Integration Test")
    print("="*60)
    
    success = test_document_upload_and_process()
    
    print("\n" + "="*60)
    print("Test Result")
    print("="*60)
    
    if success:
        print("✓ PASS: Document status correctly updated in database")
    else:
        print("✗ FAIL: Document status update issue detected")
    
    sys.exit(0 if success else 1)
