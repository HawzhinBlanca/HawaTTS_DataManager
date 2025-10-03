#!/bin/bash

# HawaTTS Dataset Builder Web UI Launcher

echo "🚀 Starting HawaTTS Dataset Builder Web UI..."
echo ""

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "⚠️  Virtual environment not found. Creating..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install/update dependencies
echo "📦 Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo ""
echo "✅ Setup complete!"
echo ""
echo "🌐 Starting web server..."
echo "📍 Access the UI at: http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

# Run the FastAPI server (127.0.0.1 for single-user security)
python3 -m uvicorn app.web_api:app --host 127.0.0.1 --port 8000 --reload
