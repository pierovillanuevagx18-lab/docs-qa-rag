FROM python:3.13-slim
WORKDIR /srv
RUN useradd --create-home app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
USER app
# Download the embedding model now, so the container starts fast and works offline.
ENV FASTEMBED_CACHE_PATH=/home/app/models
RUN python -c "from app.embeddings import FastEmbedder; FastEmbedder()"
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
