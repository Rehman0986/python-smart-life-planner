#!/usr/bin/env bash
# Production startup script for Smart Life Planner
# Usage: ./start_production.sh

set -euo pipefail

# Configuration - adjust these for your deployment
export SMART_PLANNER_SECRET="${SMART_PLANNER_SECRET:-$(openssl rand -hex 32)}"
export SMART_PLANNER_HTTPS="${SMART_PLANNER_HTTPS:-1}"
export SMART_PLANNER_INSTANCE="${SMART_PLANNER_INSTANCE:-/var/lib/smart-life-planner/instance}"

# Create instance directory with proper permissions
mkdir -p "$SMART_PLANNER_INSTANCE/users"
chmod 700 "$SMART_PLANNER_INSTANCE"
chmod 700 "$SMART_PLANNER_INSTANCE/users"

# Generate secret key if not exists
if [[ ! -f "$SMART_PLANNER_INSTANCE/secret_key" ]]; then
    echo "$SMART_PLANNER_SECRET" > "$SMART_PLANNER_INSTANCE/secret_key"
    chmod 600 "$SMART_PLANNER_INSTANCE/secret_key"
fi

# Run with gunicorn
exec gunicorn \
    --workers 4 \
    --worker-class sync \
    --bind 0.0.0.0:8080 \
    --timeout 120 \
    --keep-alive 5 \
    --max-requests 1000 \
    --max-requests-jitter 100 \
    --access-logfile - \
    --error-logfile - \
    --log-level info \
    "web.app:create_app()"