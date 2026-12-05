# TachyCam backend API. Works on Hugging Face Spaces (Docker SDK: port 7860, user 1000),
# Render, Railway, Fly.io or any Docker host.
FROM python:3.14-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 app
USER app
WORKDIR /home/app/tachycam
ENV PATH="/home/app/.local/bin:${PATH}" PYTHONUNBUFFERED=1

COPY --chown=app requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=app tachycam ./tachycam
COPY --chown=app configs ./configs
COPY --chown=app frontend ./frontend

EXPOSE 7860
CMD ["uvicorn", "tachycam.api:app", "--host", "0.0.0.0", "--port", "7860", "--limit-concurrency", "16"]
