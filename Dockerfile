# Gradio on port 7860 (Hugging Face Spaces, Cloud Run, local)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY meridian/ meridian/

EXPOSE 7860
ENV PORT=7860
ENV HOST=0.0.0.0

CMD ["python", "app.py"]
