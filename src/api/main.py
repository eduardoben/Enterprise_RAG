import os
import json
import uuid
import nest_asyncio
nest_asyncio.apply()
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import shutil
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from src.api.auth import get_api_key
from src.api.models import ChatRequest, ChatResponse
from src.api.state import get_db, get_session_history, update_session_history
from src.gateway import run_pipeline_stream

app = FastAPI(
    title="RAG Pipeline API",
    description="Enterprise Multi-Agent RAG API (Single-Tenant)",
    version="1.0.0"
)

# CORS Middleware for existing apps
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for the lightweight UI
if os.path.exists("src/api/static"):
    app.mount("/ui", StaticFiles(directory="src/api/static", html=True), name="static")


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}

@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat_sync(
    request: ChatRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key)
):
    """
    Synchronous endpoint for a chat interaction.
    Waits for the entire multi-agent pipeline to finish before responding.
    """
    session_id = request.session_id or str(uuid.uuid4())
    
    history = get_session_history(db, session_id)
    if request.history:
        history.extend([m.model_dump() for m in request.history])
    
    full_query = request.message
    if history:
        history_context = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
        full_query = f"Previous Conversation:\n{history_context}\n\nUser Query: {request.message}"

    final_report = ""
    async for event_str in run_pipeline_stream(full_query, scenario=request.scenario, language=request.language):
        event = json.loads(event_str)
        if event.get("event") == "final":
            final_report = event.get("data")
        elif event.get("event") == "error":
            raise HTTPException(status_code=400, detail=event.get("data"))
            
    if not final_report:
        raise HTTPException(status_code=500, detail="Pipeline failed to generate a final report.")
        
    update_session_history(db, session_id, [
        {"role": "user", "content": request.message},
        {"role": "assistant", "content": final_report}
    ])
        
    return ChatResponse(session_id=session_id, response=final_report)

@app.post("/chat/stream", tags=["Chat"])
async def chat_stream(
    request: ChatRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key)
):
    """
    Streaming endpoint using Server-Sent Events (SSE).
    """
    session_id = request.session_id or str(uuid.uuid4())
    
    history = get_session_history(db, session_id)
    if request.history:
        history.extend([m.model_dump() for m in request.history])
        
    full_query = request.message
    if history:
        history_context = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
        full_query = f"Previous Conversation:\n{history_context}\n\nUser Query: {request.message}"

    async def event_generator():
        final_report = ""
        try:
            async for event_str in run_pipeline_stream(full_query, scenario=request.scenario, language=request.language):
                event = json.loads(event_str)
                if event.get("event") == "final":
                    final_report = event.get("data")
                yield {
                    "event": "message",
                    "data": event_str
                }
                
            if final_report:
                update_session_history(db, session_id, [
                    {"role": "user", "content": request.message},
                    {"role": "assistant", "content": final_report}
                ])
                
        except Exception as e:
            yield {
                "event": "error",
                "data": json.dumps({"event": "error", "data": str(e)})
            }
            
    return EventSourceResponse(event_generator())

@app.post("/api/parse_document", tags=["Documents"])
async def parse_document(file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    """
    Ephemerally parse a document using LlamaParse and return the raw text.
    Used by the frontend to feed documents into the auditor scenario without indexing them.
    """
    import os
    import nest_asyncio
    from llama_parse import LlamaParse
    
    # Save file temporarily
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    temp_path = os.path.join(temp_dir, file.filename)
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        parser = LlamaParse(
            api_key=os.getenv("LLAMAINDEX_API_KEY"),
            result_type="markdown",
            verbose=True
        )
        
        # Parse it
        documents = await parser.aload_data(temp_path)
        text = "\n\n".join([doc.text for doc in documents])
        return {"filename": file.filename, "text": text}
        
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.get("/api/documents", tags=["Documents"])
def list_documents(api_key: str = Depends(get_api_key)):
    from src.config import RAGConfig, Layer3Config
    from llama_cloud.client import LlamaCloud
    
    config = RAGConfig.from_env()
    data_dir = config.data_dir
    if not os.path.exists(data_dir):
        os.makedirs(data_dir, exist_ok=True)
        
    local_files = {}
    allowed_extensions = {".pdf", ".txt", ".md", ".csv", ".docx"}
    for filename in os.listdir(data_dir):
        filepath = os.path.join(data_dir, filename)
        _, ext = os.path.splitext(filename)
        if os.path.isfile(filepath) and not filename.startswith(".") and ext.lower() in allowed_extensions:
            local_files[filename] = os.path.getsize(filepath)

    cloud_docs = []
    
    if config.layer3_config in (Layer3Config.CONFIG_B, Layer3Config.CONFIG_C):
        try:
            from pinecone import Pinecone
            pc = Pinecone(api_key=config.pinecone_api_key)
            pinecone_index = pc.Index(config.pinecone_index_name)
            index_stats = pinecone_index.describe_index_stats()
            dim = index_stats.get("dimension", 768)
            dummy_vector = [0.0] * dim
        except Exception as e:
            print(f"Warning: could not connect to Pinecone: {e}")
            pinecone_index = None

        for filename, size in local_files.items():
            ingested = False
            if pinecone_index:
                try:
                    res = pinecone_index.query(
                        vector=dummy_vector,
                        top_k=1,
                        filter={"file_name": {"$eq": filename}}
                    )
                    ingested = len(res.get("matches", [])) > 0
                except Exception:
                    pass
            
            cloud_docs.append({
                "filename": filename,
                "size": size,
                "ingested": ingested,
                "status": "SUCCESS" if ingested else "PENDING"
            })
        return {"documents": cloud_docs}
        
    # LlamaCloud mode
    try:
        client = LlamaCloud(token=config.llamaindex_api_key)
        pipelines_resp = client.pipelines.search_pipelines(project_name=config.llamacloud_project_name)
        pipelines = getattr(pipelines_resp, 'data', pipelines_resp) if hasattr(pipelines_resp, 'data') else pipelines_resp
        
        target_pipeline = next((p for p in pipelines if p.name == config.llamacloud_pipeline_name), None)
        if target_pipeline:
            try:
                files_resp = client.pipelines.list_pipeline_documents(pipeline_id=target_pipeline.id)
                p_files = getattr(files_resp, 'data', files_resp) if hasattr(files_resp, 'data') else files_resp
                
                seen_filenames = set()
                for pf in p_files:
                    name = getattr(pf, 'name', None)
                    if not name:
                        metadata = getattr(pf, 'metadata', {})
                        if isinstance(metadata, dict):
                            name = metadata.get('file_name', getattr(pf, 'id', 'Unknown'))
                        else:
                            name = getattr(pf, 'id', 'Unknown')
                    
                    if name in seen_filenames:
                        continue
                    seen_filenames.add(name)
                    
                    try:
                        status_resp = client.pipelines.get_pipeline_document_status(document_id=pf.id, pipeline_id=target_pipeline.id)
                        status = getattr(status_resp, 'status', 'SUCCESS')
                    except Exception:
                        status = 'SUCCESS'
                    
                    # Extract string value from Enum if present, e.g. ManagedIngestionStatus.SUCCESS -> SUCCESS
                    status_str = str(getattr(status, 'value', status)).upper().split('.')[-1]
                    
                    cloud_docs.append({
                        "filename": name,
                        "size": 0,
                        "ingested": status_str == 'SUCCESS',
                        "status": status_str
                    })
            except Exception as e:
                print(f"Warning: could not fetch pipeline documents: {e}")
    except Exception as e:
        print(f"Warning: could not connect to LlamaCloud for documents: {e}")

    cloud_filenames = {d["filename"] for d in cloud_docs}
    
    final_docs = list(cloud_docs)
    for filename, size in local_files.items():
        if filename not in cloud_filenames:
            final_docs.append({
                "filename": filename,
                "size": size,
                "ingested": False,
                "status": "PENDING_UPLOAD"
            })
            
    return {"documents": final_docs}

@app.post("/api/documents/upload", tags=["Documents"])
async def upload_document(file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    data_dir = os.environ.get("RAG_DATA_DIR", "./data")
    if not os.path.exists(data_dir):
        os.makedirs(data_dir, exist_ok=True)
        
    filepath = os.path.join(data_dir, file.filename)
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"message": "File uploaded successfully", "filename": file.filename}

@app.post("/api/documents/ingest", tags=["Documents"])
def ingest_documents(api_key: str = Depends(get_api_key)):
    try:
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        from src.ingestion import build_ingestion_pipeline
        build_ingestion_pipeline()
        return {"message": "Ingestion completed successfully"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/documents/{filename}", tags=["Documents"])
def delete_document(filename: str, api_key: str = Depends(get_api_key)):
    data_dir = os.environ.get("RAG_DATA_DIR", "./data")
    filepath = os.path.join(data_dir, filename)
    
    deleted = False
    if os.path.exists(filepath):
        os.remove(filepath)
        deleted = True

    from src.config import RAGConfig, Layer3Config
    config = RAGConfig.from_env()
    
    if config.layer3_config == Layer3Config.CONFIG_A:
        try:
            from llama_cloud.client import LlamaCloud
            client = LlamaCloud(token=config.llamaindex_api_key)
            pipelines_resp = client.pipelines.search_pipelines(project_name=config.llamacloud_project_name)
            pipelines = getattr(pipelines_resp, 'data', pipelines_resp) if hasattr(pipelines_resp, 'data') else pipelines_resp
            target_pipeline = next((p for p in pipelines if p.name == config.llamacloud_pipeline_name), None)
            
            if target_pipeline:
                files_resp = client.pipelines.list_pipeline_documents(pipeline_id=target_pipeline.id)
                p_files = getattr(files_resp, 'data', files_resp) if hasattr(files_resp, 'data') else files_resp
                for pf in p_files:
                    name = getattr(pf, 'name', None)
                    if not name:
                        metadata = getattr(pf, 'metadata', {})
                        if isinstance(metadata, dict):
                            name = metadata.get('file_name', getattr(pf, 'id', 'Unknown'))
                        else:
                            name = getattr(pf, 'id', 'Unknown')
                    
                    if name == filename:
                        try:
                            # Positional arguments just to be safe
                            client.pipelines.delete_pipeline_document(pf.id, target_pipeline.id)
                            deleted = True
                        except Exception as e:
                            print(f"Warning: could not delete document {pf.id} from LlamaCloud: {e}")
                            # If it fails, we still want to indicate we tried
                            pass
        except Exception as e:
            print(f"Warning: could not connect to LlamaCloud: {e}")
            
    if deleted:
        return {"message": "File deleted successfully"}
        
    raise HTTPException(status_code=404, detail="File not found or LlamaCloud deletion failed")
