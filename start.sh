#!/bin/bash
# Crypto Trading System - Quick Start
# Usage: ./start.sh [dev|prod]

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ "$1" = "prod" ]; then
    echo "🚀 Starting production mode (Docker)..."
    cd "$SCRIPT_DIR"
    docker-compose up -d --build
    echo "✅ System running at http://localhost:3000"
    echo "   API docs at http://localhost:8000/docs"
else
    echo "🔧 Starting development mode..."

    # Start backend
    echo "   Starting backend (FastAPI)..."
    cd "$SCRIPT_DIR/backend"
    if [ ! -d "venv" ]; then
        python3 -m venv venv
        source venv/bin/activate
        pip install -r requirements.txt
    else
        source venv/bin/activate
    fi

    uvicorn main:app --reload --host 0.0.0.0 --port 8000 &
    BACKEND_PID=$!

    # Start frontend
    echo "   Starting frontend (React)..."
    cd "$SCRIPT_DIR/frontend"
    if [ ! -d "node_modules" ]; then
        npm install
    fi
    npm run dev &
    FRONTEND_PID=$!

    echo "✅ Development servers started:"
    echo "   Frontend: http://localhost:3000"
    echo "   Backend:  http://localhost:8000"
    echo "   API Docs: http://localhost:8000/docs"
    echo ""
    echo "Press Ctrl+C to stop both servers"

    # Handle cleanup
    trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" SIGINT SIGTERM
    wait
fi
