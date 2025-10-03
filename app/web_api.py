from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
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

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    """Upload audio file"""
    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # Save uploaded file
    file_path = UPLOAD_DIR / f"{job_id}_{file.filename}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Create job record
    active_jobs[job_id] = {
        "id": job_id,
        "filename": file.filename,
        "file_path": str(file_path),
        "status": "uploaded",
        "created_at": datetime.now().isoformat()
    }

    return {"job_id": job_id, "filename": file.filename}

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
