# MegaParse - Agent Guidelines

> Document parsing library for PDFs, Word docs, PowerPoints, and more. Python 3.11+ monorepo using Rye, Hatchling, and pytest.

## Repository Structure

```
MegaParse/
├── libs/
│   ├── megaparse/           # Core parsing library
│   │   ├── src/megaparse/   # Main source code
│   │   └── tests/           # Tests for megaparse
│   └── megaparse_sdk/       # SDK for megaparse
│       ├── megaparse_sdk/   # SDK source code
│       └── tests/           # Tests for SDK
├── pyproject.toml           # Root monorepo config (Rye workspace)
├── Makefile                 # Docker-based dev commands
└── .pre-commit-config.yaml  # Pre-commit hooks
```

## Build & Development Commands

### Package Manager: Rye

```bash
# Install dependencies
rye sync

# Add a dependency
rye add <package>

# Add dev dependency
rye add --dev <package>
```

### Docker Development (recommended)

```bash
# Start development environment (builds and runs)
make dev

# Build without cache, then start
make dev-build

# Start production environment
make prod
```

### API Server

```bash
# Run the FastAPI server locally
uvicorn megaparse.api.app:app --host 0.0.0.0 --port 8000

# Access API docs at http://localhost:8000/docs
```

## Lint Commands

### Ruff (primary linter + formatter)

```bash
# Check for lint errors
ruff check .

# Auto-fix lint errors
ruff check . --fix

# Format code
ruff format .
```

### Pre-commit (runs all hooks)

```bash
# Run all pre-commit hooks
pre-commit run --all-files

# Install pre-commit hooks
pre-commit install
```

### Type Checking

```bash
# Run mypy
mypy .
```

## Test Commands

### Framework: pytest

```bash
# Run all tests
pytest

# Run all tests with verbose output (default via pyproject.toml)
pytest --tb=short -ra -v

# Run a single test file
pytest libs/megaparse/tests/test_parsers.py

# Run a single test function
pytest libs/megaparse/tests/test_parsers.py::test_sync_parser

# Run a single test with specific parameters
pytest libs/megaparse/tests/test_parsers.py::test_sync_parser -k "UnstructuredParser"

# Run tests in parallel (pytest-xdist)
pytest -n auto

# Run with coverage
pytest --cov=megaparse --cov-report=html

# Skip slow tests
pytest -m "not slow"

# Run only base/tika/unstructured marked tests
pytest -m base
pytest -m tika
pytest -m unstructured
```

### Test Markers (defined in pyproject.toml)

- `slow` - marks tests as slow (deselect with `-m "not slow"`)
- `base` - tests requiring quivr-core with `base` extra
- `tika` - tests requiring a running Tika server
- `unstructured` - tests requiring `unstructured` dependency

## Code Style Guidelines

### Python Version

- **Minimum**: Python 3.11
- Use modern Python features (PEP 604 union `|`, `Self` type, etc.)

### Imports

Order (enforced by Ruff isort):
1. Future imports
2. Standard library
3. Third-party packages
4. First-party (megaparse, megaparse_sdk)
5. Local folder

```python
# Standard library
import os
from pathlib import Path
from typing import IO, Optional

# Third-party
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# First-party
from megaparse_sdk.schema.document import Document
from megaparse_sdk.schema.extensions import FileExtension

# Local
from megaparse.parser.base import BaseParser
```

### Line Length

- **Max**: 88 characters (Ruff default, aligned with Black)
- Flake8 configured for 100 but defers to Ruff

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `BaseParser`, `MegaParseVision` |
| Functions/Methods | snake_case | `check_supported_extension`, `aconvert` |
| Variables | snake_case | `file_path`, `parser_config` |
| Constants | UPPER_SNAKE_CASE | `PARSER_LIST` |
| Files/Modules | snake_case | `base.py`, `unstructured_parser.py` |

### Type Annotations

**Required** on all public APIs:

```python
# Use PEP 604 union syntax
def convert(
    self,
    file_path: str | Path | None = None,
    file: IO[bytes] | None = None,
    file_extension: FileExtension | None = None,
    **kwargs,
) -> Document:
```

- Use `Optional[T]` or `T | None` for nullable types
- Use `Self` for methods returning the class instance
- Annotate return types explicitly

### Docstrings

Use docstrings for public classes and methods:

```python
class BaseParser(ABC):
    """Mother Class for all the parsers [Unstructured, LlamaParse, MegaParseVision]"""

    def check_supported_extension(
        self, file_extension: FileExtension | None, file_path: str | Path | None = None
    ):
        """Validate that the file extension is supported by this parser.

        Args:
            file_extension: The file extension enum value
            file_path: Optional path to infer extension from

        Raises:
            ValueError: If extension is not supported
        """
```

### Error Handling

**API Layer** (FastAPI):
- Use `HTTPException` for HTTP errors
- Map domain exceptions to appropriate HTTP status codes
- Custom exceptions in `megaparse.api.exceptions`

```python
try:
    result = await parser.aconvert(file=file_stream, file_extension=extension)
except ParsingException as e:
    raise HTTPParsingException(file.filename)
except ValueError as e:
    raise HTTPException(status_code=400, detail=str(e))
except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))
```

**Core Layer**:
- Use `ValueError` for invalid inputs
- Use custom exceptions for domain-specific errors

### Async Patterns

- Parsers implement both `convert()` (sync) and `aconvert()` (async)
- API endpoints are async by default
- Use `pytest-asyncio` for async tests

### Pydantic Models

- Use Pydantic v2 for data models
- Models in `megaparse_sdk.schema`
- Use `Field()` for defaults and validation

```python
class Document(BaseModel):
    file_name: str | None = None
    content: list[Block] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
```

## Pre-commit Hooks

Configured hooks (run via `pre-commit run --all-files`):

1. **pre-commit-hooks**: check-added-large-files (5MB max), check-toml, check-yaml, end-of-file-fixer, trailing-whitespace, check-merge-conflict, detect-private-key, check-case-conflict
2. **ruff**: lint with `--fix`, format
3. **mypy**: type checking with `types-aiofiles` dependency

## Ruff Configuration

Key settings from `pyproject.toml`:

```toml
[tool.ruff]
line-length = 88

[tool.ruff.lint]
select = ["E", "W", "F", "I", "C", "B"]  # pycodestyle, pyflakes, isort, flake8-comprehensions, flake8-bugbear
ignore = ["B904", "B006", "E501", "B008", "C901"]
```

## Testing Patterns

### Fixtures

- Use `pytest_asyncio.fixture` for async fixtures
- Use dependency injection overrides for FastAPI testing
- Conftest files in test directories

### Parametrized Tests

```python
@pytest.mark.parametrize("parser", PARSER_LIST)
@pytest.mark.parametrize("extension", list(FileExtension))
def test_sync_parser(parser, extension):
    # Test implementation
```

### Async Testing

```python
@pytest_asyncio.fixture(scope="function")
async def test_client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
```

## Key Files Reference

| File | Purpose |
|------|---------|
| `pyproject.toml` | Root monorepo config, Ruff settings, pytest config |
| `libs/megaparse/pyproject.toml` | Core library dependencies |
| `libs/megaparse_sdk/pyproject.toml` | SDK dependencies |
| `.pre-commit-config.yaml` | Pre-commit hooks |
| `.flake8` | Flake8 config (supplementary to Ruff) |
| `Makefile` | Docker dev commands |
| `libs/megaparse/src/megaparse/parser/base.py` | Base parser interface |
| `libs/megaparse/src/megaparse/api/app.py` | FastAPI application |
