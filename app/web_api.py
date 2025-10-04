from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, BackgroundTasks, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from pathlib import Path
import shutil
import uuid
import asyncio
import json
from typing import Dict, List
from datetime import datetime
import logging

from .config import load_config
from .pipeline import process
from .__version__ import __version__

app = FastAPI(title="HawaTTS Dataset Builder", version=__version__)

# CORS middleware - SECURITY: Restrict to specific origins in production
import os
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # Whitelist only - no wildcards in production
    allow_credentials=True,
    allow_methods=["GET", "POST"],  # Only needed methods
    allow_headers=["Content-Type", "Authorization"],  # Only needed headers
)

# Security headers middleware
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Content Security Policy - Restrict resource loading
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "  # Allow inline scripts for our UI
            "style-src 'self' 'unsafe-inline'; "   # Allow inline styles for glassmorphism
            "img-src 'self' data:; "
            "font-src 'self'; "
            "connect-src 'self' ws://localhost:* ws://127.0.0.1:*; "  # WebSocket
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Control referrer information
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # XSS protection (legacy, but still useful)
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Permissions Policy - Disable unnecessary features
        response.headers["Permissions-Policy"] = (
            "geolocation=(), "
            "microphone=(), "
            "camera=(), "
            "payment=(), "
            "usb=()"
        )

        return response

app.add_middleware(SecurityHeadersMiddleware)

# Global state
active_jobs: Dict[str, dict] = {}
websocket_connections: Dict[str, WebSocket] = {}

# Directories
UPLOAD_DIR = Path("./uploads")
OUTPUT_DIR = Path("./outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

class ProgressLogger(logging.Handler):
    """Custom logging handler to capture progress"""
    def __init__(self, job_id: str):
        super().__init__()
        self.job_id = job_id
        self.messages = []

    def emit(self, record):
        msg = self.format(record)
        self.messages.append({
            "timestamp": datetime.now().isoformat(),
            "level": record.levelname,
            "message": msg
        })

        # Send to WebSocket if connected
        if self.job_id in websocket_connections:
            asyncio.create_task(
                websocket_connections[self.job_id].send_json({
                    "type": "log",
                    "data": {
                        "level": record.levelname,
                        "message": msg
                    }
                })
            )

async def process_audio_task(job_id: str, input_path: str, config_path: str):
    """Background task to process audio"""
    try:
        active_jobs[job_id]["status"] = "processing"
        active_jobs[job_id]["start_time"] = datetime.now().isoformat()

        # Send start notification
        if job_id in websocket_connections:
            await websocket_connections[job_id].send_json({
                "type": "status",
                "data": {"status": "processing", "message": "Pipeline started"}
            })

        # Load config
        cfg = load_config(config_path)

        # Setup output directory
        output_path = OUTPUT_DIR / job_id

        # Run pipeline
        process(input_path, str(output_path), cfg)

        # Mark as complete
        active_jobs[job_id]["status"] = "completed"
        active_jobs[job_id]["end_time"] = datetime.now().isoformat()
        active_jobs[job_id]["output_path"] = str(output_path)

        # Send completion notification
        if job_id in websocket_connections:
            await websocket_connections[job_id].send_json({
                "type": "status",
                "data": {
                    "status": "completed",
                    "message": "Pipeline completed successfully",
                    "output_path": str(output_path)
                }
            })

    except Exception as e:
        active_jobs[job_id]["status"] = "failed"
        active_jobs[job_id]["error"] = str(e)

        if job_id in websocket_connections:
            await websocket_connections[job_id].send_json({
                "type": "error",
                "data": {"message": str(e)}
            })

@app.get("/")
async def root():
    """Serve the main UI"""
    return FileResponse("web/index.html")

@app.get("/api/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "version": __version__}

@app.post("/api/upload")
async def upload_audio(file: UploadFile = File(...)):
    """Upload audio file with security validation"""
    import os
    import re

    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # SECURITY: Sanitize filename to prevent path traversal
    # Remove directory components and dangerous characters
    safe_filename = os.path.basename(file.filename)
    safe_filename = re.sub(r'[^a-zA-Z0-9._-]', '_', safe_filename)

    # Validate file extension
    ALLOWED_EXTENSIONS = {'.wav', '.mp3', '.m4a', '.flac', '.ogg'}
    file_ext = os.path.splitext(safe_filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        return JSONResponse(
            {"error": f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"},
            status_code=400
        )

    # Validate file size (max 500MB)
    MAX_SIZE = 500 * 1024 * 1024
    file_size = 0
    file_content = bytearray()

    while chunk := await file.read(8192):
        file_size += len(chunk)
        if file_size > MAX_SIZE:
            return JSONResponse(
                {"error": f"File too large. Maximum size: 500MB"},
                status_code=413
            )
        file_content.extend(chunk)

    # Save uploaded file with sanitized name
    file_path = UPLOAD_DIR / f"{job_id}_{safe_filename}"

    # SECURITY: Verify path is within UPLOAD_DIR (prevent traversal)
    if not file_path.resolve().is_relative_to(UPLOAD_DIR.resolve()):
        return JSONResponse(
            {"error": "Invalid file path"},
            status_code=400
        )

    with open(file_path, "wb") as buffer:
        buffer.write(file_content)

    # Create job record
    active_jobs[job_id] = {
        "id": job_id,
        "filename": safe_filename,
        "file_path": str(file_path),
        "status": "uploaded",
        "created_at": datetime.now().isoformat()
    }

    return {"job_id": job_id, "filename": safe_filename}

@app.post("/api/jobs/{job_id}/start")
async def start_job(job_id: str, background_tasks: BackgroundTasks):
    """Start processing a job"""
    if job_id not in active_jobs:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    job = active_jobs[job_id]

    if job["status"] != "uploaded":
        return JSONResponse({"error": "Job already started"}, status_code=400)

    # Use default config
    config_path = "config.yaml"

    # Start background task
    background_tasks.add_task(
        process_audio_task,
        job_id,
        job["file_path"],
        config_path
    )

    return {"status": "started", "job_id": job_id}

@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Get job status"""
    if job_id not in active_jobs:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    return active_jobs[job_id]

@app.get("/api/jobs")
async def list_jobs():
    """List all jobs"""
    return {"jobs": list(active_jobs.values())}

@app.get("/api/jobs/{job_id}/download")
async def download_results(job_id: str):
    """Download job results as zip"""
    if job_id not in active_jobs:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    job = active_jobs[job_id]

    if job["status"] != "completed":
        return JSONResponse({"error": "Job not completed"}, status_code=400)

    output_path = Path(job["output_path"])

    # Create zip archive
    zip_path = OUTPUT_DIR / f"{job_id}.zip"
    shutil.make_archive(str(zip_path.with_suffix("")), 'zip', output_path)

    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"dataset_{job_id}.zip"
    )

@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    """WebSocket endpoint for real-time updates"""
    await websocket.accept()
    websocket_connections[job_id] = websocket

    try:
        while True:
            # Keep connection alive
            data = await websocket.receive_text()

            # Echo back for heartbeat
            await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        if job_id in websocket_connections:
            del websocket_connections[job_id]

# Mount static files
app.mount("/static", StaticFiles(directory="web/static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
