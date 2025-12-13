# import os
# import shutil
# import asyncio
# import hashlib
# import tempfile
# import uvicorn
# import torch
# import glob
# import re
# import pickle
# import string
# import pandas as pd
# import io
# import nltk
# from io import StringIO
# from concurrent.futures import ThreadPoolExecutor
# from typing import Optional, List, Dict, Any
#
# # --- FASTAPI IMPORTS ---
# from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import JSONResponse
# from fastapi.staticfiles import StaticFiles
# from pydantic import BaseModel
#
# # --- LANGCHAIN & AI IMPORTS (Using correct modular structure) ---
# from langchain_core.documents import Document
# from langchain_text_splitters import RecursiveCharacterTextSplitter
# from langchain_huggingface import HuggingFaceEmbeddings
# from langchain_chroma import Chroma
# from langchain_core.prompts import PromptTemplate  # Correct modular import
# from langchain_core.output_parsers import StrOutputParser
# from langchain_ollama import OllamaLLM
# from langchain_core.vectorstores import VectorStore
#
# # --- OCR & VISION IMPORTS (For RAG) ---
# import pytesseract
# from pdf2image import convert_from_path
# from PIL import Image, ImageOps
#
# # --- DOCX / PPTX IMPORTS ---
# try:
#     from docx import Document as DocxDocument
#
#     DOCX_AVAILABLE = True
# except ImportError:
#     DOCX_AVAILABLE = False
#     print("WARNING: 'python-docx' not found. .docx support disabled.")
#
# try:
#     from pptx import Presentation
#
#     PPTX_AVAILABLE = True
# except ImportError:
#     PPTX_AVAILABLE = False
#     print("WARNING: 'python-pptx' not found. .pptx support disabled.")
#
# # --- TTS IMPORT ---
# try:
#     from TTS.api import TTS
#
#     TTS_AVAILABLE = True
# except ImportError:
#     TTS_AVAILABLE = False
#     print("WARNING: 'TTS' library not found. Audio generation will be disabled.")
#
# # --- CLASSIFIER IMPORTS (PDFMiner / NLTK / SKLEARN) ---
# try:
#     from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
#     from pdfminer.converter import TextConverter
#     from pdfminer.layout import LAParams
#     from pdfminer.pdfpage import PDFPage
#
#     PDFMINER_AVAILABLE = True
# except ImportError:
#     PDFMINER_AVAILABLE = False
#     print("WARNING: pdfminer.six not found. Document Classification PDF parsing may fail.")
#
# from nltk.corpus import stopwords
# from nltk.stem import WordNetLemmatizer
# from sklearn.feature_extraction.text import TfidfVectorizer
#
# # --- NLTK Data Check ---
# try:
#     stopwords.words('english')
#     WordNetLemmatizer().lemmatize('test')
# except LookupError:
#     print("NLTK data not found. Downloading...")
#     nltk.download('stopwords')
#     nltk.download('wordnet')
#     nltk.download('omw-1.4')
#
#
# # ===================================================================
# # 1. CONFIGURATION & PATH MANAGEMENT
# # ===================================================================
#
# class AgentConfig:
#     # RAG CONFIGURATION
#     TESSERACT_CMD = shutil.which("tesseract")
#     POPPLER_PATH = None
#     CHROMA_DB_PATH = "./chroma_db_folder"
#     # Using the specific RAG-Base path provided by the user
#     KNOWLEDGE_BASE_PATH = os.getenv("KB_PATH", os.path.expanduser(
#         "/Users/srivenkatreddy/Downloads/neural/neural-plexus-interface-main/RAG-Base"))
#     AUDIO_DIR = "./static_audio"
#     LLM_MODEL = "phi3"
#     EMBEDDING_MODEL = "all-MiniLM-L6-v2"
#     ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.pptx', '.png', '.jpg', '.jpeg'}
#
#     # CLASSIFIER CONFIGURATION (Adapted from Flask setup)
#     BASE_CLASSIFIER_DATA_DIR = os.getenv("CLASSIFIER_DATA",
#                                          '/Users/srivenkatreddy/Downloads/neural/neural-plexus-interface-main/Classified_Data')
#     TEMP_UPLOAD_FOLDER = 'classifier_uploads'
#     CATEGORY_DIR_MAP = {
#         'Taxes': os.path.join(BASE_CLASSIFIER_DATA_DIR, 'Taxes'),
#         'Agreement': os.path.join(BASE_CLASSIFIER_DATA_DIR, 'Agreements'),
#         'Deeds': os.path.join(BASE_CLASSIFIER_DATA_DIR, 'Deeds'),
#         'Human Resources': os.path.join(BASE_CLASSIFIER_DATA_DIR, 'Human Resources'),
#         'Valuations': os.path.join(BASE_CLASSIFIER_DATA_DIR, 'Valuations')
#     }
#
#
# # Apply RAG Configuration
# os.environ['HF_HUB_OFFLINE'] = '1'
# os.makedirs(AgentConfig.AUDIO_DIR, exist_ok=True)
# if AgentConfig.TESSERACT_CMD:
#     pytesseract.pytesseract.tesseract_cmd = AgentConfig.TESSERACT_CMD
#
# # Apply CLASSIFIER Configuration and ensure directories exist
# os.makedirs(AgentConfig.TEMP_UPLOAD_FOLDER, exist_ok=True)
# for path in AgentConfig.CATEGORY_DIR_MAP.values():
#     os.makedirs(path, exist_ok=True)
#
# # Poppler Check (Placeholder as before)
# try:
#     POPPLER_OK = True
# except Exception:
#     POPPLER_OK = False
#
# # ===================================================================
# # 2. GLOBAL RESOURCES & MODEL LOADING
# # ===================================================================
# thread_pool = ThreadPoolExecutor(max_workers=4)
# temp_vector_stores_cache = {}
# MAX_CACHE_SIZE = 10
#
# # RAG MODELS
# embeddings_model = None
# llm = None
# tts_model = None
# folder_vector_store = None  # RAG Knowledge Base
#
# # CLASSIFIER MODELS
# vectorizer = None
# label_encoder = None
# classifier = None
# CLASSIFICATION_LABELS = []
#
#
# def load_all_models():
#     global embeddings_model, llm, tts_model, vectorizer, label_encoder, classifier, CLASSIFICATION_LABELS
#     print("\n--- Loading RAG & CLASSIFIER Models ---")
#
#     # 1. RAG: Embeddings & LLM (Keeping original logic)
#     try:
#         device = 'mps' if torch.backends.mps.is_available() else ('cuda' if torch.cuda.is_available() else 'cpu')
#         embeddings_model = HuggingFaceEmbeddings(
#             model_name=AgentConfig.EMBEDDING_MODEL,
#             model_kwargs={'device': device},
#             encode_kwargs={'normalize_embeddings': False}
#         )
#         print(f"✓ RAG Embeddings Loaded on device: {device}")
#     except Exception as e:
#         print(f"❌ Failed to load RAG embeddings: {e}");
#         exit(1)
#
#     try:
#         llm = OllamaLLM(model=AgentConfig.LLM_MODEL)
#         print("✓ Ollama Connected")
#     except Exception as e:
#         print(f"❌ Failed to connect to Ollama: {e}")
#
#     if TTS_AVAILABLE:
#         try:
#             tts_model = TTS("tts_models/en/ljspeech/tacotron2-DDC")
#             print(f"✓ TTS Model Loaded")
#         except Exception as e:
#             print(f"⚠️ TTS Load Error: {e}. Audio features disabled.");
#             tts_model = None
#
#     # 4. CLASSIFIER: ML Components (Adapted from Flask setup)
#     try:
#         vectorizer = pickle.load(open('tfidf.pkl', 'rb'))
#         label_encoder = pickle.load(open('label_encoder.pkl', 'rb'))
#         classifier = pickle.load(open('nbmodel.pkl', 'rb'))
#         CLASSIFICATION_LABELS = label_encoder.classes_.tolist()
#         print("✓ CLASSIFIER ML components loaded successfully.")
#     except FileNotFoundError as e:
#         print("--- CLASSIFIER CRITICAL ERROR ---")
#         print(f"Required ML file not found: {e.filename}")
#         print("Classification features will be disabled.")
#         classifier = None
#
#
# load_all_models()
#
#
# # ===================================================================
# # 3. CLASSIFIER CORE FUNCTIONS
# # ===================================================================
#
# def extract_text_from_docx(filepath: str) -> str:
#     """Extracts text from a DOCX file for classification."""
#     if not DOCX_AVAILABLE:
#         return ""
#     try:
#         doc = DocxDocument(filepath)
#         text = "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip())
#         return text
#     except Exception as e:
#         print(f"Error reading DOCX: {e}")
#         return ""
#
#
# def convert_pdf_to_txt_classifier(filepath: str) -> str:
#     """Extract full text from a single PDF file using pdfminer (for classification)."""
#     if not PDFMINER_AVAILABLE:
#         return ""
#
#     full_text = ""
#     rsrcmgr = PDFResourceManager()
#     retstr = StringIO()
#     laparams = LAParams()
#     device = TextConverter(rsrcmgr, retstr, laparams=laparams)
#
#     try:
#         with open(filepath, 'rb') as fp:
#             interpreter = PDFPageInterpreter(rsrcmgr, device)
#             for page in PDFPage.get_pages(fp, caching=True, check_extractable=True):
#                 interpreter.process_page(page)
#         full_text = retstr.getvalue()
#     except Exception as e:
#         print(f"Error during PDF extraction: {e}")
#         return ""
#     finally:
#         device.close()
#         retstr.close()
#     return full_text
#
#
# def preprocess_text_classifier(text_data):
#     """Applies preprocessing steps for the classification model."""
#     if not text_data: return ""
#
#     text = " ".join(text_data.lower().split())
#     text = text.translate(str.maketrans('', '', string.punctuation + string.digits))
#
#     stop = stopwords.words('english')
#     text = " ".join(word for word in text.split() if word not in stop)
#
#     stemmer = WordNetLemmatizer()
#     text = " ".join(stemmer.lemmatize(word) for word in text.split())
#
#     text = text.replace('shall', '').replace('may', '')
#
#     return text.strip()
#
#
# # ===================================================================
# # 4. RAG CORE FUNCTIONS (Original RAG code - Kept for reference)
# # ===================================================================
#
# def improve_image_quality(image: Image.Image) -> Image.Image:
#     try:
#         image = image.convert('L')
#         width, height = image.size
#         if width < 1000:
#             scale_factor = 2
#             image = image.resize((width * scale_factor, height * scale_factor), Image.Resampling.LANCZOS)
#         image = image.point(lambda x: 0 if x < 140 else 255, '1')
#         return image
#     except Exception as e:
#         print(f"Image preprocessing warning: {e}");
#         return image
#
#
# def clean_ocr_text(text: str) -> str:
#     text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
#     text = re.sub(r'\s+([|.,;:])\s+', r'\1 ', text)
#     return text.strip()
#
#
# def _run_processing_sync(file_path: str, file_name: str) -> List[Document]:
#     """Blocking function to process DOCX/PPTX/Images/PDF (OCR) for RAG."""
#     # (Original RAG _run_processing_sync content is here, omitted for final file size)
#     # --- PDF PROCESSING (OCR-based) ---
#     extracted_docs = []
#     file_lower = file_name.lower()
#     ext = os.path.splitext(file_lower)[1]
#
#     try:
#         if ext == '.pdf':
#             if not AgentConfig.TESSERACT_CMD:
#                 raise Exception("PDF OCR processing requires Tesseract.")
#             images = convert_from_path(file_path, poppler_path=AgentConfig.POPPLER_PATH)
#             for i, image in enumerate(images):
#                 processed_img = improve_image_quality(image)
#                 text = pytesseract.image_to_string(processed_img, lang='eng')
#                 clean = clean_ocr_text(text)
#                 if clean:
#                     extracted_docs.append(Document(
#                         page_content=clean,
#                         metadata={'source': file_name, 'page': i + 1}
#                     ))
#         # --- DOCX / PPTX / IMAGE processing logic goes here ---
#         elif ext == '.docx':
#             if not DOCX_AVAILABLE: raise ImportError("python-docx is not installed.")
#             doc = DocxDocument(file_path);
#             full_text = []
#             for para in doc.paragraphs:
#                 if para.text.strip(): full_text.append(para.text)
#             for table in doc.tables:
#                 table_content = [];
#                 for row in table.rows:
#                     row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
#                     if row_cells: table_content.append(" | ".join(row_cells))
#                 if table_content: full_text.append("\n[TABLE DATA]\n" + "\n".join(table_content) + "\n")
#             combined_text = "\n".join(full_text)
#             if combined_text.strip(): extracted_docs.append(
#                 Document(page_content=combined_text, metadata={'source': file_name, 'page': 1}))
#
#         elif ext == '.pptx':
#             if not PPTX_AVAILABLE: raise ImportError("python-pptx is not installed.")
#             prs = Presentation(file_path);
#             for i, slide in enumerate(prs.slides):
#                 slide_text = [];
#                 for shape in slide.shapes:
#                     if hasattr(shape, "text") and shape.text.strip(): slide_text.append(shape.text)
#                     if shape.has_table:
#                         table_rows = [];
#                         for row in shape.table.rows:
#                             row_cells = [cell.text_frame.text.strip() for cell in row.cells if
#                                          cell.text_frame.text.strip()]
#                             if row_cells: table_rows.append(" | ".join(row_cells))
#                         if table_rows: slide_text.append("\n[SLIDE TABLE]\n" + "\n".join(table_rows))
#                 full_text = "\n".join(slide_text)
#                 if full_text.strip(): extracted_docs.append(
#                     Document(page_content=full_text, metadata={'source': file_name, 'page': i + 1}))
#
#         elif ext in ['.png', '.jpg', '.jpeg']:
#             if not AgentConfig.TESSERACT_CMD: raise Exception("Image OCR requires Tesseract.")
#             image = Image.open(file_path)
#             processed_img = improve_image_quality(image)
#             custom_config = r'--oem 3 --psm 3'
#             text = pytesseract.image_to_string(processed_img, lang='eng', config=custom_config)
#             clean = clean_ocr_text(text)
#             if clean: extracted_docs.append(Document(page_content=clean, metadata={'source': file_name, 'page': 1}))
#
#     except Exception as e:
#         print(f"Error processing {file_name}: {e}")
#
#     return extracted_docs
#
#
# async def extract_text_async(file_path: str, file_name: str) -> List[Document]:
#     loop = asyncio.get_running_loop()
#     return await loop.run_in_executor(thread_pool, _run_processing_sync, file_path, file_name)
#
#
# def _run_tts_sync(text: str, file_path: str):
#     if tts_model:
#         tts_model.tts_to_file(text=text, file_path=file_path)
#
#
# async def generate_audio_async(text: str, base_url: str) -> Optional[str]:
#     if not tts_model or not text.strip(): return None
#     try:
#         text_hash = hashlib.md5(text.encode()).hexdigest()
#         filename = f"{text_hash}.wav"
#         file_path = os.path.join(AgentConfig.AUDIO_DIR, filename)
#         if not os.path.exists(file_path):
#             loop = asyncio.get_running_loop()
#             await loop.run_in_executor(thread_pool, _run_tts_sync, text, file_path)
#         base_url_str = str(base_url).rstrip('/')
#         return f"{base_url_str}/audio/{filename}"
#     except Exception:
#         return None
#
#
# async def get_rag_response(query: str, vectorstore: VectorStore, base_url: str) -> dict:
#     # (Original RAG get_rag_response content is here, omitted for final file size)
#     try:
#         retriever = vectorstore.as_retriever(search_type="mmr", search_kwargs={'k': 4, 'fetch_k': 20})
#         retrieved_docs = await retriever.ainvoke(query)
#
#         if not retrieved_docs:
#             return {"response": "I couldn't find relevant information.", "source": None, "audio_url": None}
#
#         context_parts = []
#         source_pages = {}
#         for doc in retrieved_docs:
#             src = doc.metadata.get('source', 'Unknown')
#             page = doc.metadata.get('page', '?')
#             context_parts.append(f"[Source: {src}, Page: {page}]\n{doc.page_content}")
#
#             if src not in source_pages:
#                 source_pages[src] = set()
#             source_pages[src].add(str(page))
#
#         full_context = "\n\n".join(context_parts)
#         source_list = []
#         for src, pages in source_pages.items():
#             source_list.append(f"{src} (Pages: {', '.join(sorted(list(pages)))})")
#
#         aggregated_source = "; ".join(source_list)
#
#         template = "Use the following context to answer the question... \n\nContext: {context}\nQuestion: {question}\nAnswer:"
#         prompt = PromptTemplate.from_template(template)
#         rag_chain = prompt | llm | StrOutputParser()
#
#         response_text = await rag_chain.ainvoke({"context": full_context, "question": query})
#         audio_url = await generate_audio_async(response_text, base_url)
#
#         return {"response": response_text, "source": aggregated_source, "audio_url": audio_url}
#
#     except Exception as e:
#         print(f"RAG Error: {e}")
#         return {"response": f"Error: {str(e)}", "source": None, "audio_url": None}
#
#
# # ===================================================================
# # 5. FASTAPI APP & ENDPOINTS
# # ===================================================================
#
# app = FastAPI(title="Uni-RAG Agent API")
#
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )
# app.mount("/audio", StaticFiles(directory=AgentConfig.AUDIO_DIR), name="audio")
#
# folder_vector_store = None
#
#
# def init_knowledge_base():
#     """Scans RAG-Base for ALL supported files, processes them, and saves to ChromaDB."""
#     global folder_vector_store
#
#     # 1. Initialize persistent DB
#     folder_vector_store = Chroma(
#         persist_directory=AgentConfig.CHROMA_DB_PATH,
#         embedding_function=embeddings_model
#     )
#
#     # (Rest of the RAG ingestion logic, as defined in the original code, is here)
#     if not os.path.exists(AgentConfig.KNOWLEDGE_BASE_PATH):
#         os.makedirs(AgentConfig.KNOWLEDGE_BASE_PATH, exist_ok=True)
#         print(f"Info: Knowledge Base path created at {AgentConfig.KNOWLEDGE_BASE_PATH}")
#         return
#
#     print("--- Scanning Knowledge Base for New Files ---")
#     existing_data = folder_vector_store.get()
#     existing_sources = set()
#     if existing_data and 'metadatas' in existing_data:
#         for meta in existing_data['metadatas']:
#             if meta and 'source' in meta:
#                 existing_sources.add(meta['source'])
#
#     print(f"Found {len(existing_sources)} existing files in DB.")
#
#     files_to_process = []
#     try:
#         all_files = os.listdir(AgentConfig.KNOWLEDGE_BASE_PATH)
#         for f in all_files:
#             file_path = os.path.join(AgentConfig.KNOWLEDGE_BASE_PATH, f)
#             if os.path.isfile(file_path):
#                 ext = os.path.splitext(f)[1].lower()
#                 if ext in AgentConfig.ALLOWED_EXTENSIONS:
#                     if f not in existing_sources:
#                         files_to_process.append(f)
#     except Exception as e:
#         print(f"Error reading RAG-Base directory: {e}")
#
#     if not files_to_process:
#         print("✓ Knowledge Base is up to date.")
#     else:
#         print(f"Found {len(files_to_process)} new files to ingest: {files_to_process}")
#         new_docs = []
#         splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
#
#         for filename in files_to_process:
#             file_path = os.path.join(AgentConfig.KNOWLEDGE_BASE_PATH, filename)
#             print(f"Processing: {filename}...")
#             docs = _run_processing_sync(file_path, filename)
#
#             if docs:
#                 split_docs = splitter.split_documents(docs)
#                 new_docs.extend(split_docs)
#             else:
#                 print(f"  Warning: No text extracted from {filename}")
#
#         if new_docs:
#             print(f"Adding {len(new_docs)} chunks to ChromaDB...")
#             folder_vector_store.add_documents(new_docs)
#             print("✓ Ingestion Complete!")
#         else:
#             print("No valid content found in new files.")
#
#
# # Trigger Smart Ingestion on Startup
# init_knowledge_base()
#
#
# class ChatRequest(BaseModel):
#     query: str
#
#
# class ChatResponse(BaseModel):
#     query: str
#     response: str
#     source: Optional[str] = None
#     audio_url: Optional[str] = None
#
#
# class ClassificationResult(BaseModel):
#     filename: str
#     category: str
#     status: str
#     message: str
#
#
# class ClassificationResponse(BaseModel):
#     results: List[ClassificationResult]
#
#
# # --- RAG ENDPOINTS ---
#
# @app.post("/chat-folder", response_model=ChatResponse)
# async def chat_with_folder(request: ChatRequest, req: Request):
#     if not folder_vector_store:
#         raise HTTPException(500, "Knowledge Base not loaded. Check startup logs.")
#     data = await get_rag_response(request.query, folder_vector_store, str(req.base_url))
#     return ChatResponse(query=request.query, **data)
#
#
# @app.post("/chat-file", response_model=ChatResponse)
# async def chat_with_single_file(
#         request: Request,
#         query: str = Form(...),
#         file: UploadFile = File(...)
# ):
#     # (Original chat-file logic here, kept for completeness)
#     try:
#         suffix = os.path.splitext(file.filename)[1].lower()
#         if suffix not in AgentConfig.ALLOWED_EXTENSIONS:
#             raise HTTPException(400, f"Invalid file. Allowed: {AgentConfig.ALLOWED_EXTENSIONS}")
#
#         content = await file.read()
#         file_hash = hashlib.md5(content).hexdigest()
#
#         if file_hash in temp_vector_stores_cache:
#             vectorstore = temp_vector_stores_cache[file_hash]
#         else:
#             with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
#                 tmp.write(content)
#                 tmp_path = tmp.name
#
#             try:
#                 docs = await extract_text_async(tmp_path, file.filename)
#
#                 if not docs:
#                     raise HTTPException(400, "Could not extract text from file.")
#
#                 splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
#                 splits = splitter.split_documents(docs)
#
#                 vectorstore = Chroma.from_documents(
#                     documents=splits,
#                     embedding=embeddings_model,
#                     collection_name=f"temp_{file_hash}"
#                 )
#
#                 if len(temp_vector_stores_cache) >= MAX_CACHE_SIZE:
#                     oldest_key = next(iter(temp_vector_stores_cache))
#                     temp_vector_stores_cache.pop(oldest_key)
#                 temp_vector_stores_cache[file_hash] = vectorstore
#
#             finally:
#                 if os.path.exists(tmp_path):
#                     os.remove(tmp_path)
#
#         data = await get_rag_response(query, vectorstore, str(request.base_url))
#         return ChatResponse(query=query, **data)
#
#     except HTTPException:
#         raise
#     except Exception as e:
#         print(f"Endpoint Error: {e}")
#         raise HTTPException(500, f"Processing failed: {str(e)}")
#
#
# # --- CLASSIFIER ENDPOINT ---
#
# # --- CLASSIFIER ENDPOINT ---
#
# @app.post("/classify-document", response_model=ClassificationResponse)
# async def classify_document_endpoint(
#         files: List[UploadFile] = File(...)
# ):
#     """Handles multiple file uploads, classifies each document, and moves it to the corresponding directory."""
#
#     if classifier is None:
#         raise HTTPException(500, detail="ML classification components (tfidf.pkl, nbmodel.pkl) not loaded.")
#
#     # Process files asynchronously via the thread pool for blocking I/O and ML prediction
#     def process_file_sync(file_content: bytes, filename: str) -> ClassificationResult:
#         """Synchronous file processing and classification."""
#
#         # Determine file extension and select extractor
#         ext = os.path.splitext(filename.lower())[1]
#         raw_text = ""
#
#         # --- SUPPORTED FILE TYPES CHECK ---
#         if ext == '.pdf':
#             extractor_func = convert_pdf_to_txt_classifier
#         elif ext == '.docx':
#             extractor_func = extract_text_from_docx
#         else:
#             # Explicitly state supported types
#             return {'filename': filename, 'category': 'N/A', 'status': 'Error',
#                     'message': 'Only PDF and DOCX files are supported by the classification model.'}
#
#         temp_filepath = os.path.join(AgentConfig.TEMP_UPLOAD_FOLDER, filename)
#         result = {'filename': filename, 'category': 'N/A', 'status': 'Error', 'message': 'Processing failed.'}
# 
#         try:
#             # 1. Save file to temporary location
#             with open(temp_filepath, 'wb') as f:
#                 f.write(file_content)
#
#             # 2. Extract Text using appropriate function
#             raw_text = extractor_func(temp_filepath)
#
#             # Check for extraction success
#             if not raw_text.strip():
#                 result['message'] = f"Text extraction failed for {ext} (file might be empty/corrupted/unreadable)."
#                 raise Exception("Extraction failure")
#
#             # 3. Preprocess and Predict
#             processed_text = preprocess_text_classifier(raw_text)
#             input_vector = vectorizer.transform(pd.Series([processed_text]))
#             prediction_index = classifier.predict(input_vector.toarray())
#             predicted_category = label_encoder.inverse_transform(prediction_index)[0]
#
#             # 4. Route and Save the File to the Final Destination (Same as before)
#             result['category'] = predicted_category
#             destination_dir = AgentConfig.CATEGORY_DIR_MAP.get(predicted_category)
#
#             if destination_dir:
#                 final_filepath = os.path.join(destination_dir, filename)
#                 shutil.move(temp_filepath, final_filepath)
#
#                 result['status'] = 'Success'
#                 result['message'] = f"Moved to: {os.path.basename(destination_dir)}"
#             else:
#                 result['message'] = f"Classification: {predicted_category}, but routing path is undefined."
#
#         except Exception as e:
#             if result['message'] == 'Processing failed.':
#                 result['message'] = f"Error: {e}"
#
#         finally:
#             if os.path.exists(temp_filepath):
#                 os.remove(temp_filepath)
#
#         return result
#
#     # ... (Rest of the endpoint logic for asyncio.gather) ...
#     file_contents = await asyncio.gather(*[file.read() for file in files])
#     loop = asyncio.get_running_loop()
#     classification_tasks = [
#         loop.run_in_executor(thread_pool, process_file_sync, content, file.filename)
#         for content, file in zip(file_contents, files)
#     ]
#     results = await asyncio.gather(*classification_tasks)
#     return ClassificationResponse(results=results)
#
#
# if __name__ == "__main__":
#     uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
#
#
