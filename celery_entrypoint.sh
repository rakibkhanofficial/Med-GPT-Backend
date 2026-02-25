#!/bin/bash
# Celery entrypoint script

set -e

echo "Starting Celery Worker..."

# Determine environment
ENVIRONMENT=${ENVIRONMENT:-development}

# Set concurrency based on environment
if [ "$ENVIRONMENT" = "production" ]; then
    CONCURRENCY=8
    QUEUES="email,image,maintenance,billing,webhook,analytics"
else
    CONCURRENCY=2
    QUEUES="email,image,maintenance"
fi

# Start Celery worker
exec celery -A app.workers.celery_app worker \
    --loglevel=info \
    --concurrency=$CONCURRENCY \
    --queues=$QUEUES \
    --hostname=medgpt-worker@%h \
    --max-tasks-per-child=1000 \
    --time-limit=600 \
    --soft-time-limit=300