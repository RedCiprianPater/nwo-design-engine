#!/bin/bash
set -e

# Start virtual framebuffer for OpenSCAD headless rendering
Xvfb :99 -screen 0 1024x768x24 &
export DISPLAY=:99

# Wait briefly for Xvfb to be ready
sleep 1

exec "$@"
