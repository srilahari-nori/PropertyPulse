FROM python:3.12-slim

# Prevent Python from writing .pyc files and buffering stdout/stderr —
# buffered logs would otherwise get stuck in a pipe and not show up
# in `docker compose logs` until the buffer flushes.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# System packages needed to build/run the Python deps:
# - libpq-dev + gcc: compiling psycopg2 if no matching binary wheel exists
# - libmagic1: the C library python-magic binds to for real MIME-type sniffing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Copy only requirements.txt first so Docker caches this layer — it only
# re-runs pip install when dependencies change, not on every code edit.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the rest of the backend source. In dev this gets overridden by
# the bind mount in docker-compose.yml, but it's still needed so the image
# is self-contained and runnable on its own (e.g. in CI or prod).
COPY . .

# Directory uploaded lease PDFs / compliance certificates are written to.
# The named volume `media_data` from docker-compose.yml mounts on top of this.
RUN mkdir -p /app/media

EXPOSE 8000

# Default command for the backend service. celery_worker and celery_beat
# override this with their own `command:` in docker-compose.yml.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
