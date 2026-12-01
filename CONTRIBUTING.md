# Contributing to BlueprintAudit

Thank you for helping build open-source construction QA/QC tooling!

## Development Setup

1. Fork and clone the repository.
2. Create and activate a Python 3.10+ virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux:        source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` if you want to customize local settings.
4. Run the test suite before making changes:
   ```bash
   python -m pytest -v tests/
   ```

## Adding a New Deterministic QA/QC Rule

1. Define any new entity or category in `src/models/audit.py` (`AuditCategory`) or `src/models/drawing.py`.
2. Update `src/parser/spatial_engine.py` or `src/parser/table_engine.py` if new CAD entities are extracted.
3. Implement the deterministic rule in `src/audit/rules.py` and invoke it from `AuditEngine.run_audit()` in `src/audit/engine.py`.
4. Add unit tests in `tests/test_audit.py` and verify all tests pass with `python -m pytest -v tests/`.

## Security & Privacy Rules

- **Never commit `.env` files, API keys, or proprietary client PDF drawings.**
- Ensure new API endpoints validate inputs, enforce upload limits, and do not expose local filesystem paths.
- Keep all core QA/QC features functional without requiring an external LLM API key.

## Pull Request Checklist

- [ ] `python -m pytest -v tests/` passes cleanly.
- [ ] No secrets, tokens, or sample client PDFs added.
- [ ] Documentation (`README.md` / `architecture.md`) updated if public APIs or env vars changed.
