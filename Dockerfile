FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch first to avoid downloading multi-GB CUDA wheels, then app & ML deps
COPY requirements.txt requirements-ml.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r requirements-ml.txt

# Copy application source code
COPY . .

# Pre-generate graph embeddings, OpenCypher exports, and warm the local BGE Hugging Face cache
RUN python src/ingest_metadata.py && python src/export_opencypher.py

EXPOSE 5000

ENV PORT=5000
ENV PYTHONUNBUFFERED=1
ENV HF_HUB_DISABLE_TELEMETRY=1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "120", "app:app"]
