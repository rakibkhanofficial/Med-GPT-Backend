#!/bin/bash
# Celery Beat entrypoint script

set -e

echo "Starting Celery Beat..."

# Start Celery beat
exec celery -A app.workers.celery_app beat \
    --loglevel=info