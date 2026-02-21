"""
deploy/gunicorn.conf.py
------------------------
Gunicorn + Uvicorn worker configuration for production.
Run with: gunicorn -c deploy/gunicorn.conf.py app.main:app
"""
import multiprocessing
import os

# ----- Worker config -----
# Formula: 2 * CPU cores + 1
# Adjust DOWN if you have limited RAM (each worker ~100MB)
workers = int(os.getenv("WORKERS", multiprocessing.cpu_count() * 2 + 1))
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 1000             # Recycle workers to prevent memory leaks
max_requests_jitter = 50        # Prevents all workers recycling simultaneously
timeout = 120                   # Kill worker if it hangs for 2 minutes
graceful_timeout = 30           # Time for in-flight requests on shutdown
keepalive = 5

# ----- Binding -----
# Unix socket is faster than TCP for same-machine Nginx
bind = "unix:/run/elearn/gunicorn.sock"
# Or TCP: bind = "0.0.0.0:8000"

# ----- Process naming -----
proc_name = "elearn"

# ----- Logging -----
accesslog = "/var/log/elearn/gunicorn-access.log"
errorlog = "/var/log/elearn/gunicorn-error.log"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# ----- Security -----
# Run as non-root user
user = "elearn"
group = "elearn"

# Ensure socket directory exists and is writable
def on_starting(server):
    import os
    os.makedirs("/run/elearn", exist_ok=True)
    os.makedirs("/var/log/elearn", exist_ok=True)