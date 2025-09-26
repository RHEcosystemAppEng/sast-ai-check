#!/bin/bash
set -e

# Function to handle SIGTERM and SIGINT
cleanup() {
    echo "Shutting down OpenScanHub scan event watcher..."
    exit 0
}

# Trap signals
trap cleanup SIGTERM SIGINT

echo "Starting OpenScanHub Scan Event Watcher..."
echo "Configuration:"
echo "  OSH_HUB_URL: ${OSH_HUB_URL:-https://cov01.lab.eng.brq2.redhat.com/osh/xmlrpc}"
echo "  BATCH_SIZE: ${BATCH_SIZE:-10}"
echo "  MINIMUM_SCAN_ID: ${MINIMUM_SCAN_ID:-0}"
echo "  LOG_LEVEL: ${LOG_LEVEL:-INFO}"
echo "  POLL_INTERVAL: ${POLL_INTERVAL:-60}"
echo ""

# Run database migrations (in case of updates)
echo "Running database migrations..."
python manage.py migrate --noinput

echo "Starting scan event watcher..."

# Execute the main command
exec "$@"