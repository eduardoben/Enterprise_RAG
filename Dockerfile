# Use the official Python 3.12 slim image
FROM python:3.12-slim

# Set the working directory
WORKDIR /app

# Install system dependencies (build-essential needed for some py packages)
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir pinecone-client llama-parse autogen-agentchat~=0.4 autogen-ext[openai]~=0.4 crewai[tools] langgraph pyyaml

# Copy the application code
COPY src/ ./src/
COPY configs/ ./configs/
COPY data/ ./data/

# Set Python path to find the src module
ENV PYTHONPATH=/app

# Create a non-root user and switch to it for security
RUN useradd -m appuser && chown -R appuser /app
USER appuser

# Expose port for FastAPI
EXPOSE 8000

# Run the API via Uvicorn by default
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
