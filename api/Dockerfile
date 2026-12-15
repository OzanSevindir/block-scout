# The live API (R6): FastAPI on uvicorn, one worker process per run. Build from the repository root:
#   docker build -f api/Dockerfile -t block-scout-api .
#   docker run --rm -p 7860:7860 -e BLOCKSCOUT_SITE_ORIGINS=https://your-site.example block-scout-api
# The image holds no key and reads none from its environment: every run brings the visitor's own, in headers.
# .dockerignore lets in only the engine's Python files, data/, prompts/ and api/ (never .env, runs/ or cache/).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=7860

WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install -r api/requirements.txt

COPY *.py ./
COPY data/ data/
COPY prompts/ prompts/
COPY api/ api/

# Hugging Face Spaces run containers as user 1000; the runs write only to the system temp folder
RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn --factory api.app:create_app --host 0.0.0.0 --port ${PORT} --no-access-log --proxy-headers --forwarded-allow-ips='*'"]
