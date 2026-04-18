# Contributing to NWO Design Engine

Thanks for contributing. This is Layer 1 of the NWO Robotics open platform.

## Development setup

```bash
git clone https://github.com/nworobotics/nwo-design-engine
cd nwo-design-engine

python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
cp .env.example .env        # Add your API keys
```

Install OpenSCAD (needed for rendering tests):
```bash
# Ubuntu / Debian
sudo apt install openscad

# macOS
brew install openscad

# Windows — download from https://openscad.org/downloads.html
```

## Running tests

```bash
pytest tests/ -v
```

## Adding a new LLM provider

1. Create `src/llm/<provider_name>.py` — implement `BaseLLMAdapter`
2. Register it in `src/llm/registry.py` — add to `_REGISTRY`
3. Add tests in `tests/test_registry.py`
4. Document environment variables in `.env.example` and `README.md`

See `src/llm/ollama.py` as the simplest example.

## Adding a new CAD backend

1. Create `src/designer/<backend>.py` — implement `generate()` and `validate_syntax()`
2. Create `src/exporter/<backend>_renderer.py` — implement `render()`
3. Add system prompt in `src/designer/prompts/<backend>_system.txt`
4. Wire it into `src/api/routes.py` and `src/cli.py`

## Code style

We use `ruff` for linting:
```bash
ruff check src/ tests/
ruff format src/ tests/
```

## Pull request guidelines

- One feature / fix per PR
- Include tests for new functionality
- Update `.env.example` if adding new config variables
- Update `README.md` if adding a new provider or backend
