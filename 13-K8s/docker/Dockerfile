FROM python:3.12-slim

WORKDIR /app

# CPU-only PyTorch: our cluster node has no GPU, and this wheel is a fraction of the CUDA one
RUN pip install --no-cache-dir "torch==2.15.*" --index-url https://download.pytorch.org/whl/cpu

# Copy requirements first, so code changes don't reinstall the libraries
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py 2015-summary.csv ./

# Model weights download here when the job starts
ENV HF_HOME=/app/.cache/huggingface

CMD ["python", "app.py"]
