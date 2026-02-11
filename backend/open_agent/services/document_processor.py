"""Document processor for knowledge base."""

import os
import logging
import json
from typing import List, Dict, Any, Optional
from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    Docx2txtLoader,
    UnstructuredMarkdownLoader,
    UnstructuredPowerPointLoader,
    UnstructuredExcelLoader
)
try:
    # Newer langchain versions use text_splitters
    from langchain.text_splitters import (
        RecursiveCharacterTextSplitter,
        CharacterTextSplitter,
        TokenTextSplitter
    )
except Exception:
    try:
        # Fallback for older langchain packaging
        from langchain.text_splitter import (
            RecursiveCharacterTextSplitter,
            CharacterTextSplitter,
            TokenTextSplitter
        )
    except Exception:
        try:
            # Some distributions install splitters as a separate top-level package
            from langchain_text_splitters import (
                RecursiveCharacterTextSplitter,
                CharacterTextSplitter,
                TokenTextSplitter
            )
        except Exception as e:
            raise ImportError(
                "langchain text splitter module not found. Install either 'langchain' with compatible version or 'langchain-text-splitters' package. Example: `pip install langchain==1.2.7 langchain-text-splitters==1.1.0`"
            ) from e
from langchain_core.documents import Document as LangChainDocument
from .embedding_factory import EmbeddingFactory
from ..core.config import settings

logger = logging.getLogger(__name__)

class DocumentProcessor:
    """Processes documents for knowledge base ingestion with multiple strategies."""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        # In-memory chunk store for simple implementations / testing.
        # Keyed by (knowledge_base_id, document_id) -> list of chunk dicts
        self._chunk_store: Dict[str, List[Dict[str, Any]]] = {}
        # Optionally a vector store client can be attached here
        self.vector_store = None

        # Populate vector DB connection hints from global settings when available
        try:
            from ..core.config import settings
            self.vector_db_type = getattr(settings.vector_db, 'type', 'pgvector')

            if self.vector_db_type == 'pgvector':
                host = settings.vector_db.pgvector_host
                port = settings.vector_db.pgvector_port
                user = settings.vector_db.pgvector_user
                password = settings.vector_db.pgvector_password
                database = settings.vector_db.pgvector_database
                # Build a standard postgresql connection string; PGVector client expects this format
                self.connection_string = f"postgresql://{user}:{password}@{host}:{port}/{database}"
            else:
                # For filesystem-backed stores like Chroma
                self.vector_db_path = getattr(settings.vector_db, 'persist_directory', './data/chroma')

            logger.debug(f"DocumentProcessor initialized with vector_db_type={self.vector_db_type}")
        except Exception:
            # Be tolerant if settings cannot be loaded (e.g., import cycles during startup)
            logger.debug("DocumentProcessor could not load settings for vector DB; leaving vector attributes unset")

    def load_document(self, file_path: str) -> List[LangChainDocument]:
        """Load document based on file extension."""
        ext = os.path.splitext(file_path)[1].lower()
        
        try:
            if ext == '.pdf':
                logger.info(f"Loading PDF document: {file_path}")
                loader = PyPDFLoader(file_path)
            elif ext == '.docx':
                logger.info(f"Loading Word document: {file_path}")
                try:
                    loader = Docx2txtLoader(file_path)
                except Exception as e:
                    # Fallback: if docx2txt is not installed, use python-docx to extract text
                    logger.warning(f"Docx2txtLoader unavailable ({e}), falling back to python-docx extraction")
                    try:
                        from docx import Document as DocxDoc
                        # Read paragraphs and build a temp text file
                        doc = DocxDoc(file_path)
                        paragraphs = [p.text for p in doc.paragraphs if p.text]
                        temp_txt_path = f"{file_path}.extracted.txt"
                        with open(temp_txt_path, 'w', encoding='utf-8') as tf:
                            tf.write('\n\n'.join(paragraphs))
                        loader = TextLoader(temp_txt_path, encoding='utf-8')
                    except Exception as e2:
                        logger.error(f"Fallback docx extraction failed: {e2}")
                        raise
            elif ext == '.md':
                logger.info(f"Loading Markdown document: {file_path}")
                loader = UnstructuredMarkdownLoader(file_path)
            elif ext in ['.ppt', '.pptx']:
                logger.info(f"Loading PowerPoint document: {file_path}")
                loader = UnstructuredPowerPointLoader(file_path)
            elif ext in ['.xls', '.xlsx']:
                logger.info(f"Loading Excel document: {file_path}")
                loader = UnstructuredExcelLoader(file_path)
            elif ext in ['.txt', '.csv']:
                logger.info(f"Loading text/CSV document: {file_path}")
                loader = TextLoader(file_path, encoding='utf-8')
            else:
                logger.info(f"File type {ext} not explicitly recognized, attempting as text: {file_path}")
                loader = TextLoader(file_path, encoding='utf-8')
            
            logger.debug(f"Using loader: {type(loader).__name__}")
            documents = loader.load()
            logger.info(f"Successfully loaded {len(documents)} document(s) from {file_path}")
            return documents
        except Exception as e:
            logger.error(f"Error loading document {file_path} (ext: {ext}): {str(e)}", exc_info=True)
            raise

    def split_documents(self, documents: List[LangChainDocument], strategy: str = "recursive") -> List[LangChainDocument]:
        """Split documents into chunks using specified strategy."""
        if strategy == "recursive":
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                separators=["\n\n", "\n", " ", ""]
            )
        elif strategy == "character":
            splitter = CharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                separator="\n"
            )
        elif strategy == "token":
            splitter = TokenTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap
            )
        else:
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap
            )
        
        return splitter.split_documents(documents)

    def process_document(self, document_id: int, file_path: str, knowledge_base_id: int, strategy: str = "recursive") -> Dict[str, Any]:
        """Load, split and store document chunks in-memory (and optionally push to vector store).

        Returns a dict with status and chunk counts.
        """
        try:
            # Load document(s)
            documents = self.load_document(file_path)

            # Split into chunks
            chunks = self.split_documents(documents, strategy=strategy)

            store_key = f"kb_{knowledge_base_id}_doc_{document_id}"
            created_chunks: List[Dict[str, Any]] = []

            for idx, doc in enumerate(chunks):
                content = getattr(doc, 'page_content', '') or getattr(doc, 'content', '')
                metadata = getattr(doc, 'metadata', {}) or {}

                chunk_item = {
                    "id": f"{store_key}_{idx}",
                    "content": content,
                    "metadata": metadata,
                    "page_number": metadata.get('page') or metadata.get('page_number'),
                    "chunk_index": idx,
                    "start_char": metadata.get('start_char'),
                    "end_char": metadata.get('end_char')
                }
                created_chunks.append(chunk_item)

            # Persist in in-memory store
            self._chunk_store[store_key] = created_chunks

            # Also persist chunks to a JSON file next to the source file so
            # Also persist chunks to JSON files so they survive process restarts.
            # Write two files (best-effort):
            # 1) <original_file_path>.chunks.json to keep compatibility with older behavior
            # 2) <uploads_dir>/<store_key>.chunks.json so that get_document_chunks can discover
            #    chunks by the store_key naming convention across restarts.
            try:
                # Write file next to original file
                chunk_file = f"{file_path}.chunks.json"
                with open(chunk_file, 'w', encoding='utf-8') as cf:
                    json.dump(created_chunks, cf, ensure_ascii=False)
                logger.debug(f"Wrote {len(created_chunks)} chunks to {chunk_file}")
            except Exception as e:
                logger.warning(f"Failed to write chunk file next to source for document {document_id}: {e}")

            try:
                # Also write a store_key-based file in the uploads directory so
                # DocumentProcessor.get_document_chunks can find it by prefix.
                uploads_root = getattr(settings.file, 'uploads_path', None) or './data/uploads'
                # Attempt to place file under the knowledge-base uploads directory if possible
                kb_dir = os.path.join(uploads_root, f"kb_{knowledge_base_id}")
                os.makedirs(kb_dir, exist_ok=True)
                store_chunk_file = os.path.join(kb_dir, f"{store_key}.chunks.json")
                with open(store_chunk_file, 'w', encoding='utf-8') as scf:
                    json.dump(created_chunks, scf, ensure_ascii=False)
                logger.debug(f"Wrote {len(created_chunks)} chunks to {store_chunk_file}")
            except Exception as e:
                logger.warning(f"Failed to write store-key chunk file for document {document_id}: {e}")

            logger.info(f"Processed document {document_id} for KB {knowledge_base_id}: created {len(created_chunks)} chunks")

            # Optionally push to vector store (best-effort)
            pushed_to_vector = False
            # If a vector_db type is configured, attempt to initialize and push
            if getattr(self, 'vector_db_type', None) == 'pgvector' and hasattr(self, 'connection_string'):
                try:
                    from langchain_postgres import PGVector
                    embeddings = EmbeddingFactory.create_embeddings()
                    collection_name = f"{getattr(settings.vector_db, 'pgvector_table_name', 'embeddings')}_kb_{knowledge_base_id}"

                    vector_store = PGVector(
                        connection=self.connection_string,
                        embeddings=embeddings,
                        collection_name=collection_name,
                        use_jsonb=True
                    )

                    # Prepare LangChain documents for insertion
                    docs_to_add = [LangChainDocument(page_content=c['content'], metadata={**(c.get('metadata') or {}), 'document_id': document_id, 'chunk_id': c['id']}) for c in created_chunks]
                    try:
                        if hasattr(vector_store, 'add_documents'):
                            vector_store.add_documents(docs_to_add)
                        elif hasattr(vector_store, 'add_texts'):
                            vector_store.add_texts([d.page_content for d in docs_to_add], metadatas=[d.metadata for d in docs_to_add])
                        elif hasattr(vector_store, 'add'):
                            # Fallback to generic add
                            vector_store.add([{'id': c['id'], 'content': c['content'], 'metadata': c['metadata']} for c in created_chunks])
                        pushed_to_vector = True
                        self.vector_store = vector_store
                        logger.info(f"Pushed {len(created_chunks)} chunks to PGVector collection {collection_name}")
                    except Exception as e:
                        logger.warning(f"Failed to add documents to PGVector: {e}")
                except Exception as e:
                    logger.warning(f"Failed to initialize PGVector client: {e}")

            # If a vector client was explicitly attached earlier, attempt to use it
            if not pushed_to_vector and self.vector_store is not None:
                try:
                    # Expecting an 'add' or similar API on client
                    if hasattr(self.vector_store, 'add'):
                        try:
                            # Many clients expect list of embeddings/metadata; here we only send metadata placeholder
                            self.vector_store.add(items=[{
                                'id': c['id'],
                                'content': c['content'],
                                'metadata': c['metadata']
                            } for c in created_chunks])
                        except TypeError:
                            # Fallback to calling without kwargs
                            self.vector_store.add([{
                                'id': c['id'],
                                'content': c['content'],
                                'metadata': c['metadata']
                            } for c in created_chunks])
                except Exception as e:
                    logger.warning(f"Failed to push chunks to vector store: {e}")

            else:
                # If no vector client attached, try to log hints about configured vector DB
                try:
                    if hasattr(self, 'connection_string'):
                        logger.debug(f"No vector_store client attached; settings suggest pgvector at {self.connection_string}")
                    elif hasattr(self, 'vector_db_path'):
                        logger.debug(f"No vector_store client attached; settings suggest local vector path {self.vector_db_path}")
                except Exception:
                    pass

            return {
                "status": "success",
                "chunks_count": len(created_chunks),
                "chunks_created": len(created_chunks)
            }
        except Exception as e:
            logger.error(f"Error processing document {document_id}: {e}")
            return {
                "status": "failed",
                "error": str(e),
            }

    def get_document_chunks(self, knowledge_base_id: int, document_id: int) -> List[Dict[str, Any]]:
        """Return stored chunks for a given document from the in-memory store."""
        store_key = f"kb_{knowledge_base_id}_doc_{document_id}"
        chunks = self._chunk_store.get(store_key)
        if chunks:
            return chunks

        # If not present in-memory, try to load from a persisted chunk file
        # located next to the original uploaded file. We don't have the
        # original file path here, so attempt to search common locations:
        # - <uploads_path>/<kb_{id}>/<filename>.chunks.json
        # - direct file_path.chunks.json if caller passed absolute path earlier
        try:
            # Try to find a chunk file by scanning known uploads directory from settings
            uploads_root = getattr(settings.file, 'uploads_path', None) or './data/uploads'
            possible_prefix = f"kb_{knowledge_base_id}_doc_{document_id}"

            # Look for any file ending with .chunks.json under uploads_root
            for root, _, files in os.walk(uploads_root):
                for fname in files:
                    if fname.startswith(possible_prefix) and fname.endswith('.chunks.json'):
                        candidate = os.path.join(root, fname)
                        try:
                            with open(candidate, 'r', encoding='utf-8') as cf:
                                chunks = json.load(cf)
                                # Cache into in-memory store for faster subsequent access
                                self._chunk_store[store_key] = chunks
                                logger.debug(f"Loaded {len(chunks)} chunks from {candidate} into memory")
                                return chunks
                        except Exception:
                            continue
        except Exception:
            pass

        return []

    async def delete_document_from_vector_store(self, knowledge_base_id: int, document_id: int) -> bool:
        """Delete document embeddings/entries from the configured vector store.

        This is a safe no-op when no vector store is configured. Implementations
        integrated with a real vector DB should override or extend this.
        """
        try:
            # If a vector store client is attached to the processor, attempt deletion.
            # Expectation: vector entries may be keyed by a composite id or metadata.
            if hasattr(self, "vector_store") and self.vector_store is not None:
                # Common client APIs differ; attempt several common delete patterns
                try:
                    # e.g. Chroma-like: delete(ids=[...])
                    if hasattr(self.vector_store, "delete"):
                        key = f"kb_{knowledge_base_id}_doc_{document_id}"
                        try:
                            # Some delete methods are async, some sync
                            import inspect
                            method = getattr(self.vector_store, "delete")
                            if inspect.iscoroutinefunction(method):
                                await method(ids=[key])
                            else:
                                method(ids=[key])
                        except TypeError:
                            # fallback to calling without kwargs
                            method([key])
                    else:
                        logger.info("Vector store attached but no 'delete' method found")
                except Exception as e:
                    logger.warning(f"Vector store deletion attempt failed: {e}")
                    return False
            else:
                logger.info("No vector store configured; skipping vector deletion")

            return True
        except Exception as e:
            logger.error(f"Error deleting from vector store: {e}")
            return False

def get_document_processor(chunk_size: int = 1000, chunk_overlap: int = 200):
    # Return a singleton DocumentProcessor so in-memory chunk store persists
    # across calls within the same process. This avoids losing chunks when
    # different parts of the code create new instances.
    global _DOCUMENT_PROCESSOR_SINGLETON
    try:
        _DOCUMENT_PROCESSOR_SINGLETON
    except NameError:
        _DOCUMENT_PROCESSOR_SINGLETON = None

    if _DOCUMENT_PROCESSOR_SINGLETON is None:
        _DOCUMENT_PROCESSOR_SINGLETON = DocumentProcessor(chunk_size, chunk_overlap)

    return _DOCUMENT_PROCESSOR_SINGLETON
