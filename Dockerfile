# Smart Life Planner - Production Dockerfile
FROM python:3.12-slim

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r smartplanner && useradd -r -g smartplanner smartplanner

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create instance directory with proper ownership
RUN mkdir -p /var/lib/smart-life-planner/instance/users \
    && chown -R smartplanner:smartplanner /var/lib/smart-life-planner \
    && chmod 700 /var/lib/smart-life-planner/instance \
    && chmod 700 /var/lib/smart-life-planner/instance/users

# Switch to non-root user
USER smartplanner

# Environment variables (override at runtime)
ENV SMART_PLANNER_SECRET=""
ENV SMART_PLANNER_HTTPS=1
ENV SMART_PLANNER_INSTANCE=/var/lib/smart-life-planner/instance
ENV PYTHONUNBUFFERED=1

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/')" || exit 1

# Run with gunicorn
CMD ["gunicorn", \
     "--workers", "4", \
     "--worker-class", "sync", \
     "--bind", "0.0.0.0:8080", \
     "--timeout", "120", \
     "--keep-alive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "--log-level", "info", \
     "web.app:create_app()"]