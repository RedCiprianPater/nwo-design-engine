FROM python:3.11-slim

# Install OpenSCAD and system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    openscad \
    libgl1-mesa-glx \
    libglu1-mesa \
    xvfb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e ".[dev]"

# Copy source
COPY src/ ./src/
COPY .env.example .env.example

# Output directory
RUN mkdir -p /app/output /app/tmp

# OpenSCAD needs a virtual display for headless rendering on some platforms
ENV DISPLAY=:99

# Wrap entrypoint with Xvfb for headless OpenSCAD support
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
CMD ["nwo-design", "serve"]
