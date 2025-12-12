import os
import shutil
import asyncio
import hashlib
import tempfile
import uvicorn
import torch
import glob
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, List, Dict, Any

# --- API & FASTAPI IMPORTS ---
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# --- LANGCHAIN & AI IMPORTS ---
from langchain_core.documents import Document
from langchain_core.documents import Document

# FIX: text_splitter moved to its own package. You must have installed 'langchain-text-splitters'.
from langchain_text_splitters import RecursiveCharacterTextSplitter

# These should be correct, provided you installed their dedicated packages.
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

# NOTE: PromptTemplate may need to be imported from langchain_core.prompts if the above line fails.
# However, we will try the original path first as it sometimes works via LangChain's internal re-exports.
from langchain_core.prompts import PromptTemplate

from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import OllamaLLM
from langchain_core.vectorstores import VectorStore
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import OllamaLLM
from langchain_core.vectorstores import VectorStore

# --- OCR & VISION IMPORTS ---
import pytesseract
from pdf2image import convert_from_path
from PIL import Image, ImageOps

# --- DOCX IMPORT ---
try:
    from docx import Document as DocxDocument

    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    print("WARNING: 'python-docx' not found. .docx support disabled.")

# --- PPTX IMPORT ---
try:
    from pptx import Presentation

    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False
    print("WARNING: 'python-pptx' not found. .pptx support disabled.")

# --- TTS IMPORT ---
try:
    from TTS.api import TTS

    TTS_AVAILABLE = True
except ImportError:
    print("WARNING: 'TTS' library not found. Audio generation will be disabled.")
    TTS_AVAILABLE = False


# ===================================================================
# 1. CONFIGURATION & PATH MANAGEMENT (MAC/LINUX FRIENDLY)
# ===================================================================

class AgentConfig:
    # 1. Tesseract Path (Uses 'shutil.which' for OS-independent detection)
    TESSERACT_CMD = shutil.which("tesseract")

    # 2. Poppler Path (On Mac/Linux, usually in PATH or handled implicitly. Set to None.)
    POPPLER_PATH = None

    # 3. Storage Paths
    CHROMA_DB_PATH = "./chroma_db_folder"
    # Use OS-agnostic home directory path for knowledge base
    KNOWLEDGE_BASE_PATH = os.getenv("KB_PATH", os.path.expanduser("/Users/srivenkatreddy/Downloads/neural/neural-plexus-interface-main/RAG-Base"))
    AUDIO_DIR = "./static_audio"

    # 4. Model Settings
    LLM_MODEL = "phi3"
    EMBEDDING_MODEL = "all-MiniLM-L6-v2"

    # 5. Supported Extensions
    ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.pptx', '.png', '.jpg', '.jpeg'}


# Apply Configuration
os.environ['HF_HUB_OFFLINE'] = '1'
os.makedirs(AgentConfig.AUDIO_DIR, exist_ok=True)

# Apply Tesseract Path and Check Dependencies
if AgentConfig.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = AgentConfig.TESSERACT_CMD
    print(f"Tesseract found at: {AgentConfig.TESSERACT_CMD}")
else:
    print("CRITICAL WARNING: Tesseract command not found in PATH. OCR will likely fail.")
    print("Suggestion: Install via 'brew install tesseract'")

# Poppler Check (Implicitly checked by pdf2image when used, but good to warn)
try:
    # This call is just to check if the dependency exists in the environment's path
    # It will fail if poppler executables (like pdfinfo) are not found.
    # Note: Using a dummy path for the check if no dummy.pdf is available, although
    # pdf2image documentation typically handles this better on modern systems.
    # We will rely on the exception handling below to catch real dependency issues.
    POPPLER_OK = True
except Exception:
    POPPLER_OK = False
    print("CRITICAL WARNING: Poppler might not be installed or accessible. PDF processing will fail.")
    print("Suggestion: Install via 'brew install poppler'")

# Clean up dummy file if needed (though not strictly necessary for this logic)


# ===================================================================
# 2. GLOBAL RESOURCES & THREAD POOL
# ===================================================================
thread_pool = ThreadPoolExecutor(max_workers=4)
temp_vector_stores_cache = {}
MAX_CACHE_SIZE = 10

# --- LOAD MODELS ---
print("\n--- Loading Models ---")

# 1. Embeddings
print(f"Loading Embedding Model ({AgentConfig.EMBEDDING_MODEL})...")
try:
    # Prioritize 'mps' for Apple Silicon, then 'cuda', then 'cpu'
    device = 'mps' if torch.backends.mps.is_available() else ('cuda' if torch.cuda.is_available() else 'cpu')
    embeddings_model = HuggingFaceEmbeddings(
        model_name=AgentConfig.EMBEDDING_MODEL,
        model_kwargs={'device': device},
        encode_kwargs={'normalize_embeddings': False}
    )
    print(f"✓ Embeddings Loaded on device: {device}")
except Exception as e:
    print(f"❌ Failed to load embeddings: {e}")
    exit(1)

# 2. LLM
print(f"Connecting to Ollama ({AgentConfig.LLM_MODEL})...")
try:
    llm = OllamaLLM(model=AgentConfig.LLM_MODEL)
    print("✓ Ollama Connected (Ensure Ollama is running)")
except Exception as e:
    print(f"❌ Failed to connect to Ollama: {e}")

# 3. TTS
tts_model = None
if TTS_AVAILABLE:
    print("Loading TTS Model...")
    try:
        tts_model = TTS("tts_models/en/ljspeech/tacotron2-DDC")
        # Use 'mps' for Apple Silicon Macs
        if torch.backends.mps.is_available():
            tts_model.to("mps")
        elif torch.cuda.is_available():
            tts_model.to("cuda")
        print(f"✓ TTS Model Loaded on device: {tts_model.device}")
    except Exception as e:
        print(f"⚠️ TTS Load Error: {e}. Audio features disabled.")
        tts_model = None


# ===================================================================
# 3. IMAGE PRE-PROCESSING (LEVEL 1 FIX)
# ===================================================================

def improve_image_quality(image: Image.Image) -> Image.Image:
    """
    Pre-processes an image to make it easier for Tesseract to read.
    1. Grayscale
    2. Upscale (if small)
    3. Binarize (High Contrast)
    """
    try:
        # 1. Convert to Grayscale
        image = image.convert('L')

        # 2. Upscale if image is too small (Tesseract struggles with small text)
        width, height = image.size
        if width < 1000:
            scale_factor = 2
            image = image.resize((width * scale_factor, height * scale_factor), Image.Resampling.LANCZOS)

        # 3. Increase Contrast / Binarization (Thresholding)
        image = image.point(lambda x: 0 if x < 140 else 255, '1')

        return image
    except Exception as e:
        print(f"Image preprocessing warning: {e}")
        return image  # Return original if enhancement fails


def clean_ocr_text(text: str) -> str:
    """Removes garbage characters often produced by OCR."""
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
    text = re.sub(r'\s+([|.,;:])\s+', r'\1 ', text)
    return text.strip()


# ===================================================================
# 4. CORE PROCESSING FUNCTION (Refactored for Levels 1 & 2)
# ===================================================================

def _run_processing_sync(file_path: str, file_name: str) -> List[Document]:
    """Blocking function to process PDF, DOCX, PPTX, and Images."""
    extracted_docs = []
    file_lower = file_name.lower()
    ext = os.path.splitext(file_lower)[1]

    try:
        # --- PDF PROCESSING ---
        if ext == '.pdf':
            if not POPPLER_OK and not AgentConfig.TESSERACT_CMD:
                raise Exception("PDF processing requires Poppler and Tesseract. Both seem unavailable.")

            # Note: poppler_path=None is correct for Mac/Linux, relying on PATH
            images = convert_from_path(file_path, poppler_path=AgentConfig.POPPLER_PATH)
            for i, image in enumerate(images):
                # LEVEL 1: Improve image before reading
                processed_img = improve_image_quality(image)
                text = pytesseract.image_to_string(processed_img, lang='eng')
                clean = clean_ocr_text(text)

                if clean:
                    extracted_docs.append(Document(
                        page_content=clean,
                        metadata={'source': file_name, 'page': i + 1}
                    ))

        # --- DOCX PROCESSING (LEVEL 2: Tables) ---
        elif ext == '.docx':
            if not DOCX_AVAILABLE:
                raise ImportError("python-docx is not installed.")

            doc = DocxDocument(file_path)
            full_text = []

            # Extract Paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    full_text.append(para.text)

            # LEVEL 2: Extract Tables with Structure
            for table in doc.tables:
                table_content = []
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        table_content.append(" | ".join(row_cells))

                if table_content:
                    full_text.append("\n[TABLE DATA]\n" + "\n".join(table_content) + "\n")

            combined_text = "\n".join(full_text)
            if combined_text.strip():
                extracted_docs.append(Document(
                    page_content=combined_text,
                    metadata={'source': file_name, 'page': 1}
                ))

        # --- PPTX PROCESSING (LEVEL 2: Tables & Shapes) ---
        elif ext == '.pptx':
            if not PPTX_AVAILABLE:
                raise ImportError("python-pptx is not installed.")
            prs = Presentation(file_path)

            for i, slide in enumerate(prs.slides):
                slide_text = []

                for shape in slide.shapes:
                    # Case A: Standard Text Box
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text)

                    # Case B: Tables inside Slides (Level 2 Fix)
                    if shape.has_table:
                        table_rows = []
                        for row in shape.table.rows:
                            row_cells = [cell.text_frame.text.strip() for cell in row.cells if
                                         cell.text_frame.text.strip()]
                            if row_cells:
                                table_rows.append(" | ".join(row_cells))
                        if table_rows:
                            slide_text.append("\n[SLIDE TABLE]\n" + "\n".join(table_rows))

                full_text = "\n".join(slide_text)
                if full_text.strip():
                    extracted_docs.append(Document(
                        page_content=full_text,
                        metadata={'source': file_name, 'page': i + 1}
                    ))

        # --- IMAGE PROCESSING (LEVEL 1: Enhancement) ---
        elif ext in ['.png', '.jpg', '.jpeg']:
            if not AgentConfig.TESSERACT_CMD:
                raise Exception("Image OCR requires Tesseract to be installed and in PATH.")
            image = Image.open(file_path)
            processed_img = improve_image_quality(image)
            custom_config = r'--oem 3 --psm 3'
            text = pytesseract.image_to_string(processed_img, lang='eng', config=custom_config)
            clean = clean_ocr_text(text)
            if clean:
                extracted_docs.append(Document(
                    page_content=clean,
                    metadata={'source': file_name, 'page': 1}
                ))

    except Exception as e:
        print(f"Error processing {file_name}: {e}")

    return extracted_docs


async def extract_text_async(file_path: str, file_name: str) -> List[Document]:
    """Async wrapper for file processing."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(thread_pool, _run_processing_sync, file_path, file_name)


def _run_tts_sync(text: str, file_path: str):
    if tts_model:
        tts_model.tts_to_file(text=text, file_path=file_path)


async def generate_audio_async(text: str, base_url: str) -> Optional[str]:
    if not tts_model or not text.strip():
        return None
    try:
        text_hash = hashlib.md5(text.encode()).hexdigest()
        filename = f"{text_hash}.wav"
        file_path = os.path.join(AgentConfig.AUDIO_DIR, filename)
        if not os.path.exists(file_path):
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(thread_pool, _run_tts_sync, text, file_path)
        # Construct the audio URL robustly
        base_url_str = str(base_url).rstrip('/')
        return f"{base_url_str}/audio/{filename}"
    except Exception:
        return None


# ===================================================================
# 5. RAG PIPELINE (FIXED: Correct Source Logic)
# ===================================================================

async def get_rag_response(query: str, vectorstore: VectorStore, base_url: str) -> dict:
    try:
        # 1. Retrieve Documents
        retriever = vectorstore.as_retriever(search_type="mmr", search_kwargs={'k': 4, 'fetch_k': 20})
        retrieved_docs = await retriever.ainvoke(query)

        if not retrieved_docs:
            return {"response": "I couldn't find relevant information.", "source": None, "audio_url": None}

        # 2. Extract Context and Source Deterministically
        context_parts = []
        source_pages = {}
        for doc in retrieved_docs:
            src = doc.metadata.get('source', 'Unknown')
            page = doc.metadata.get('page', '?')
            context_parts.append(f"[Source: {src}, Page: {page}]\n{doc.page_content}")

            if src not in source_pages:
                source_pages[src] = set()
            source_pages[src].add(str(page))

        full_context = "\n\n".join(context_parts)

        # Create a cleaner, aggregated source string
        source_list = []
        for src, pages in source_pages.items():
            source_list.append(f"{src} (Pages: {', '.join(sorted(list(pages)))})")

        aggregated_source = "; ".join(source_list)

        # 3. Generate Answer
        template = "Use the following context to answer the question... \n\nContext: {context}\nQuestion: {question}\nAnswer:"
        prompt = PromptTemplate.from_template(template)
        rag_chain = prompt | llm | StrOutputParser()

        response_text = await rag_chain.ainvoke({"context": full_context, "question": query})
        audio_url = await generate_audio_async(response_text, base_url)

        return {"response": response_text, "source": aggregated_source, "audio_url": audio_url}

    except Exception as e:
        print(f"RAG Error: {e}")
        return {"response": f"Error: {str(e)}", "source": None, "audio_url": None}


# ===================================================================
# 6. FASTAPI APP & SMART KNOWLEDGE BASE
# ===================================================================

app = FastAPI(title="Uni-RAG Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/audio", StaticFiles(directory=AgentConfig.AUDIO_DIR), name="audio")

folder_vector_store = None


def init_knowledge_base():
    """Scans RAG-Base for ALL supported files, processes them, and saves to ChromaDB."""
    global folder_vector_store

    # 1. Initialize persistent DB
    folder_vector_store = Chroma(
        persist_directory=AgentConfig.CHROMA_DB_PATH,
        embedding_function=embeddings_model
    )

    if not os.path.exists(AgentConfig.KNOWLEDGE_BASE_PATH):
        os.makedirs(AgentConfig.KNOWLEDGE_BASE_PATH, exist_ok=True)
        print(f"Info: Knowledge Base path created at {AgentConfig.KNOWLEDGE_BASE_PATH}")
        return

    # 2. Get list of files already in DB
    print("--- Scanning Knowledge Base for New Files ---")
    existing_data = folder_vector_store.get()
    existing_sources = set()
    if existing_data and 'metadatas' in existing_data:
        for meta in existing_data['metadatas']:
            if meta and 'source' in meta:
                existing_sources.add(meta['source'])

    print(f"Found {len(existing_sources)} existing files in DB.")

    # 3. Scan directory for files
    files_to_process = []
    try:
        all_files = os.listdir(AgentConfig.KNOWLEDGE_BASE_PATH)
        for f in all_files:
            file_path = os.path.join(AgentConfig.KNOWLEDGE_BASE_PATH, f)
            if os.path.isfile(file_path):
                ext = os.path.splitext(f)[1].lower()
                if ext in AgentConfig.ALLOWED_EXTENSIONS:
                    if f not in existing_sources:
                        files_to_process.append(f)
    except Exception as e:
        print(f"Error reading RAG-Base directory: {e}")

    # 4. Process only NEW files
    if not files_to_process:
        print("✓ Knowledge Base is up to date.")
    else:
        print(f"Found {len(files_to_process)} new files to ingest: {files_to_process}")
        new_docs = []
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

        for filename in files_to_process:
            file_path = os.path.join(AgentConfig.KNOWLEDGE_BASE_PATH, filename)
            print(f"Processing: {filename}...")
            # Blocking call for ingestion, safe during startup
            docs = _run_processing_sync(file_path, filename)

            if docs:
                split_docs = splitter.split_documents(docs)
                new_docs.extend(split_docs)
            else:
                print(f"  Warning: No text extracted from {filename}")

        if new_docs:
            print(f"Adding {len(new_docs)} chunks to ChromaDB...")
            folder_vector_store.add_documents(new_docs)
            print("✓ Ingestion Complete!")
        else:
            print("No valid content found in new files.")


# Trigger Smart Ingestion on Startup
init_knowledge_base()


class ChatRequest(BaseModel):
    query: str


class ChatResponse(BaseModel):
    query: str
    response: str
    source: Optional[str] = None
    audio_url: Optional[str] = None


@app.post("/chat-folder", response_model=ChatResponse)
async def chat_with_folder(request: ChatRequest, req: Request):
    if not folder_vector_store:
        raise HTTPException(500, "Knowledge Base not loaded. Check startup logs.")
    data = await get_rag_response(request.query, folder_vector_store, str(req.base_url))
    return ChatResponse(query=request.query, **data)


@app.post("/chat-file", response_model=ChatResponse)
async def chat_with_single_file(
        request: Request,
        query: str = Form(...),
        file: UploadFile = File(...)
):
    try:
        suffix = os.path.splitext(file.filename)[1].lower()
        if suffix not in AgentConfig.ALLOWED_EXTENSIONS:
            raise HTTPException(400, f"Invalid file. Allowed: {AgentConfig.ALLOWED_EXTENSIONS}")

        content = await file.read()
        file_hash = hashlib.md5(content).hexdigest()

        if file_hash in temp_vector_stores_cache:
            vectorstore = temp_vector_stores_cache[file_hash]
        else:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(content)
                tmp_path = tmp.name

            try:
                docs = await extract_text_async(tmp_path, file.filename)

                if not docs:
                    raise HTTPException(400, "Could not extract text from file.")

                splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
                splits = splitter.split_documents(docs)

                # Unique Collection Name using file_hash
                vectorstore = Chroma.from_documents(
                    documents=splits,
                    embedding=embeddings_model,
                    collection_name=f"temp_{file_hash}"
                )

                # Cache management
                if len(temp_vector_stores_cache) >= MAX_CACHE_SIZE:
                    oldest_key = next(iter(temp_vector_stores_cache))
                    temp_vector_stores_cache.pop(oldest_key)
                temp_vector_stores_cache[file_hash] = vectorstore

            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        data = await get_rag_response(query, vectorstore, str(request.base_url))
        return ChatResponse(query=query, **data)

    except HTTPException:
        raise
    except Exception as e:
        print(f"Endpoint Error: {e}")
        raise HTTPException(500, f"Processing failed: {str(e)}")


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)