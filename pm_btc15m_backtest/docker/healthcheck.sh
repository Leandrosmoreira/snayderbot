#!/bin/bash
# Generic health check script for all services

set -e

# Check if service-specific health endpoint exists
if [ -n "$HEALTH_CHECK_URL" ]; then
    curl -f "$HEALTH_CHECK_URL" || exit 1
else
    # Default health check on port 8080
    curl -f http://localhost:8080/health || exit 1
fi

exit 0
