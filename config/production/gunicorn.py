"""
Gunicorn configuration for production
"""
import multiprocessing
import os
from pathlib import Path

# Server socket
bind = "0.0.0.0:7000"
backlog = 2048

# Worker processes
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 50
timeout = 120
graceful_timeout = 30
keepalive = 5

# Process naming
proc_name = "medgpt_api"

# Logging
loglevel = "info"
accesslog = "/var/log/medgpt/access.log"
errorlog = "/var/log/medgpt/error.log"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# SSL (if using)
# keyfile = "/etc/ssl/medgpt/private.key"
# certfile = "/etc/ssl/medgpt/certificate.crt"

# Server mechanics
daemon = False
pidfile = "/var/run/medgpt/gunicorn.pid"
umask = 0o022
user = "medgpt"
group = "medgpt"
tmp_upload_dir = "/tmp/medgpt-uploads"

# Preload application
preload_app = True

# Server hooks
def on_starting(server):
    """Log when server starts"""
    server.log.info("Starting MedGPT API server")
    
    # Ensure directories exist
    Path("/var/log/medgpt").mkdir(parents=True, exist_ok=True)
    Path("/var/run/medgpt").mkdir(parents=True, exist_ok=True)
    Path("/tmp/medgpt-uploads").mkdir(parents=True, exist_ok=True)

def on_exit(server):
    """Log when server exits"""
    server.log.info("Stopping MedGPT API server")

def worker_int(worker):
    """Log worker interrupt"""
    worker.log.info("Worker received INT signal")

def worker_abort(worker):
    """Log worker abort"""
    worker.log.info("Worker received ABORT signal")