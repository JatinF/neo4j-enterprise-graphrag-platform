# Contributing

## Checks

CI runs these commands, among others. Run them before you open a pull request:

```bash
pip install -e ".[dev]" langchain-core langgraph llama-index-core
ruff check src tests scripts
pytest tests/unit -q --cov=graphrag_platform --cov-report=term
ruff check business-value deploy
pip install -e ".[dev]"
pytest tests/integration -q
npm run build
```

## Changes

- Keep a pull request to one change, and add a test for new behavior.
- Report only results you ran. Say which command produced a number, and mark anything that was not run.
- Do not commit secrets, customer data or real personal data.
