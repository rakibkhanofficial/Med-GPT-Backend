#!/bin/bash
# Gunicorn entrypoint script

set -e

echo "Starting Gunicorn server..."

# Determine environment
ENVIRONMENT=${ENVIRONMENT:-development}

# Create necessary directories
mkdir -p /tmp/medgpt-uploads
mkdir -p /var/log/medgpt 2>/dev/null || true  # Ignore if can't create

# Set log level based on environment
if [ "$ENVIRONMENT" = "production" ]; then
    LOG_LEVEL=info
else
    LOG_LEVEL=debug
fi

# Start Gunicorn with appropriate config
if [ "$ENVIRONMENT" = "production" ]; then
    # Production: use config file
    exec gunicorn -c config/production/gunicorn.py app.main:app
else
    # Development: use command line args
    exec gunicorn app.main:app \
        --bind 0.0.0.0:7000 \
        --workers 4 \
        --worker-class uvicorn.workers.UvicornWorker \
        --log-level $LOG_LEVEL \
        --reload
fi