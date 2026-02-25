#!/bin/bash
# Celery entrypoint script

set -e

echo "Starting Celery Worker..."

# Determine environment
ENVIRONMENT=${ENVIRONMENT:-development}

# Set concurrency based on environment
if [ "$ENVIRONMENT" = "production" ]; then
    CONCURRENCY=4
else
    CONCURRENCY=2
fi

# Start Celery worker - use the correct app path
exec celery -A app.workers.celery_app worker \
    --loglevel=info \
    --concurrency=$CONCURRENCY \
    --hostname=medgpt-worker@%h