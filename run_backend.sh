#!/usr/bin/env bash
set -e

cd "$(dirname "$0")/python_backend"

if [ ! -d "venv" ] || ! ./venv/bin/pip --version >/dev/null 2>&1; then
    if [ -d "venv" ]; then
        echo "[BarBar] Existing venv is broken (likely moved directory). Recreating python_backend/venv..."
        rm -rf venv
    else
        echo "[BarBar] Creating Python virtual environment in python_backend/venv..."
    fi
    python3.13 -m venv venv || python3.11 -m venv venv || python3 -m venv venv
fi

if ! ./venv/bin/python3 -c "import torch, transformers, sentencepiece, huggingface_hub" >/dev/null 2>&1; then
    echo "[BarBar] Installing SeamlessM4T v2 & backend requirements..."
    ./venv/bin/python3 -m pip install -r requirements.txt
fi

echo "=========================================================="
echo "          BarBar Armenian Speech-to-Text Microservice     "
echo "=========================================================="

# Check FFmpeg
if command -v ffmpeg >/dev/null 2>&1; then
    echo "✓ FFmpeg found: $(which ffmpeg)"
else
    echo "⚠️  WARNING: FFmpeg not found in PATH! Audio/Video extraction may fail."
fi

# Pre-download facebook/seamless-m4t-v2-large model with interactive progress bar (%)
./venv/bin/python3 download_model.py ${ASR_MODEL:+"$ASR_MODEL"}

echo "=========================================================="
echo "Starting Uvicorn server on http://127.0.0.1:8000 ..."
echo "Neural ASR (facebook/seamless-m4t-v2-large): ACTIVE (Press Ctrl+C to stop)"
echo "=========================================================="

./venv/bin/python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --log-level info
