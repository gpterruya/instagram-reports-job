FROM python:3.11-slim

# Tesseract lê o @ do parceiro no rodapé das artes
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Logs aparecem na hora no Cloud Logging; o Tesseract usa 1 thread por imagem,
# porque o job já lê várias imagens em paralelo
ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    OMP_THREAD_LIMIT=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py"]
