#!/usr/bin/env bash
# Install the slot machine backend as a systemd service.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_FILE="$ROOT/slot-backend.service"
if [ ! -f "$SERVICE_FILE" ]; then
    echo "Service file $SERVICE_FILE not found"
    exit 1
fi
sudo cp "$SERVICE_FILE" /etc/systemd/system/slot-backend.service
echo "Service installed at /etc/systemd/system/slot-backend.service"