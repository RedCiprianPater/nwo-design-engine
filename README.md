# NWO Robotics — Layer 1: AI Agent Design Engine

Part of the [NWO Robotics](https://nworobotics.cloud) open platform for autonomous robot design and fabrication.

## Overview

Layer 1 is the core AI-powered pipeline that converts natural language part descriptions into validated, print-ready 3D files (STL / OBJ / 3MF). It is designed to be called by AI agents autonomously — no human in the loop required.

```
Natural language prompt
        │
        ▼
 LLM Provider (Claude / GPT-4o / Gemini / local Ollama / any OpenAI-compatible)
        │
        ▼
 Parametric script (OpenSCAD or CadQuery)
        │
        ▼
 Headless renderer → STL / OBJ / 3MF
        │
        ▼
 Validator (manifold, wall thickness, overhang, mesh repair)
        │
        ▼
 Validated file + report → ready for Layer 2 (gallery) or Layer 3 (printer)
```

## Features

- **LLM-agnostic** — plug in any provider via a unified adapter interface
  - Anthropic Claude
  - OpenAI (GPT-4o, GPT-4-turbo)
  - Google Gemini
  - Mistral
  - Ollama (local, any model)
  - Any OpenAI-compatible endpoint
- **Dual CAD backends** — OpenSCAD (default, fast) or CadQuery (Python-native, more powerful)
- **Export formats** — STL, OBJ, 3MF
- **Automated validation** — manifold check, wall thickness, overhang angle, mesh repair
- **REST API** — FastAPI server for agent integration
- **CLI** — direct command-line usage
- **Docker** — fully containerised with all dependencies

## Quick Start

### Docker (recommended)

```bash
docker compose up
```

Then:

```bash
curl -X POST http://localhost:8000/design/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A servo bracket for MG996R, 4mm mounting holes, 30% infill tolerance, PLA",
    "provider": "anthropic",
    "backend": "openscad",
    "export_format": "stl"
  }'
```

### Local install

```bash
pip install -e ".[dev]"

# Install OpenSCAD (headless renderer)
# Ubuntu/Debian:
sudo apt install openscad
# macOS:
brew install openscad

# Run the API server
nwo-design serve

# Or use the CLI
nwo-design generate "A servo bracket for MG996R, 4mm mounting holes" --provider anthropic
```

## Environment Variables

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Anthropic Claude API key |
| `OPENAI_API_KEY` | OpenAI API key |
| `GEMINI_API_KEY` | Google Gemini API key |
| `MISTRAL_API_KEY` | Mistral API key |
| `OLLAMA_BASE_URL` | Ollama server URL (default: http://localhost:11434) |
| `OPENAI_COMPATIBLE_BASE_URL` | Any OpenAI-compatible endpoint base URL |
| `OPENAI_COMPATIBLE_API_KEY` | API key for compatible endpoint |
| `DEFAULT_PROVIDER` | Default LLM provider (default: `anthropic`) |
| `DEFAULT_BACKEND` | Default CAD backend: `openscad` or `cadquery` |
| `OPENSCAD_BIN` | Path to OpenSCAD binary (default: `openscad`) |
| `OUTPUT_DIR` | Directory for generated files (default: `./output`) |
| `LOG_LEVEL` | Logging level (default: `INFO`) |

## API Reference

### `POST /design/generate`

Generate a 3D part from a natural language description.

**Request body:**
```json
{
  "prompt": "string — natural language description of the part",
  "provider": "anthropic | openai | gemini | mistral | ollama | compatible",
  "model": "optional — override default model for the provider",
  "backend": "openscad | cadquery",
  "export_format": "stl | obj | 3mf",
  "validate": true,
  "repair": true
}
```

**Response:**
```json
{
  "job_id": "uuid",
  "status": "success | failed",
  "script": "the generated parametric script",
  "file_url": "/files/{job_id}.stl",
  "validation": {
    "is_manifold": true,
    "wall_thickness_ok": true,
    "overhang_ok": true,
    "repaired": false,
    "warnings": []
  }
}
```

### `POST /design/validate`

Validate an existing STL/3MF file.

### `POST /design/export`

Convert a parametric script to a mesh file.

### `GET /design/providers`

List available and configured LLM providers.

### `GET /files/{filename}`

Download a generated file.

## Project Structure

```
nwo-design-engine/
├── src/
│   ├── llm/                    # LLM provider adapters
│   │   ├── base.py             # Abstract base class
│   │   ├── anthropic.py        # Claude adapter
│   │   ├── openai.py           # OpenAI adapter
│   │   ├── gemini.py           # Gemini adapter
│   │   ├── mistral.py          # Mistral adapter
│   │   ├── ollama.py           # Ollama (local) adapter
│   │   ├── compatible.py       # Generic OpenAI-compatible adapter
│   │   └── registry.py         # Provider registry & factory
│   ├── designer/               # Parametric script generation
│   │   ├── base.py
│   │   ├── openscad.py         # OpenSCAD prompt + parser
│   │   ├── cadquery.py         # CadQuery prompt + parser
│   │   └── prompts/            # System prompt templates
│   ├── exporter/               # Mesh rendering & conversion
│   │   ├── openscad_renderer.py
│   │   ├── cadquery_renderer.py
│   │   └── converter.py        # Format conversion (STL↔3MF etc.)
│   ├── validator/              # Mesh validation & repair
│   │   ├── manifold_check.py
│   │   ├── wall_thickness.py
│   │   ├── overhang.py
│   │   └── repair.py
│   ├── api/                    # FastAPI application
│   │   ├── main.py
│   │   ├── routes.py
│   │   ├── models.py           # Pydantic request/response models
│   │   └── middleware.py
│   └── cli.py                  # Click CLI
├── tests/
├── examples/
├── docker/
├── docs/
├── scripts/
├── pyproject.toml
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

## Contributing

This is part of the NWO Robotics open platform. PRs welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE)
