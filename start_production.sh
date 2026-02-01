#!/bin/bash
# Production startup script for deployment platforms

# Get port from environment variable or default to 8000
PORT=${PORT:-8000}

# Start the application
exec uvicorn src.api.main:app --host 0.0.0.0 --port $PORT --workers 1

