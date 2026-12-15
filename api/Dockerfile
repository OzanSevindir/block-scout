# The live API: FastAPI on uvicorn, one worker process per run. Build from the repository root:
#   docker build -f api/Dockerfile -t block-scout-api .
#   docker run --rm -p 10000:10000 -e BLOCKSCOUT_SITE_ORIGINS=https://your-site.example block-scout-api
# The image holds no key and reads none from its environment: every run brings the visitor's own, in headers.
# .dockerignore lets in only the engine's Python files, data/, prompts/ and api/ (never .env, runs/ or cache/).
#
# On Render (render.yaml at the repo root is the Blueprint): a Docker web service on the free plan, built from
# this file with the repo root as its context. Render tells the service its port in PORT (10000 unless set
# otherwise) and expects it on 0.0.0.0, which the command below does. Health check path: /api/health.
# Environment: BLOCKSCOUT_SITE_ORIGINS, the site's address (the Vercel domain), comma-separated if more than
# one; never a key. The free machine has 512 MB and 0.1 CPU, so BLOCKSCOUT_MAX_RUNS stays at its default, 1:
# one run at a time. It sleeps after 15 minutes without a request and takes about a minute to wake, which the
# site's progress story says ("Waking the server, about a minute"). Its disk is wiped on every restart; a run
# keeps its files in the system temp folder only while it runs.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=10000

WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install -r api/requirements.txt

COPY *.py ./
COPY data/ data/
COPY prompts/ prompts/
COPY api/ api/
# a report's view is built from the run in sample form (viewmodel.as_sample): the two files that make it
COPY tools/make_sample.py tools/sample_safety.py tools/

# The engine's bytecode, written once here: a run's worker is a new process and the app user cannot write to
# /app, so without this every run would compile every engine file again (about 6 s on the 0.1 CPU free machine).
RUN python -m compileall -q /app

# an unprivileged user; the runs write only to the system temp folder
RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn --factory api.app:create_app --host 0.0.0.0 --port ${PORT} --no-access-log --proxy-headers --forwarded-allow-ips='*'"]
