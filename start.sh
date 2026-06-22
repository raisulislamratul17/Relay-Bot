#!/usr/bin/env bash
# relay — Render entrypoint
set -e

echo "================================================"
echo "  relay — starting bot worker"
echo "================================================"

# Run the bot
exec python main.py
