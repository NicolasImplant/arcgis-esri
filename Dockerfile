# ---------------------------------------------------------------
# update-image-services
# Base: Python 3.11-slim
#
# Note: arcpy requires ArcGIS Pro and is NOT installable via pip.
# For production use, this image must be built FROM a base that
# already has ArcGIS Pro / arcpy available (internal corporate image).
# For local dev/testing use GIS_PROVIDER=mock in your .env.
# ---------------------------------------------------------------

FROM python:3.11-slim AS base

WORKDIR /app

# System dependencies for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY src/ ./src/
COPY .env.example .env.example

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "update_image_services.main"]
