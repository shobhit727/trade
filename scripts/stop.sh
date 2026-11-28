#!/usr/bin/env bash
# Stop all kestrel services
# Usage: ./scripts/stop.sh

set -euo pipefail

echo "Stopping kestrel services..."
docker compose down