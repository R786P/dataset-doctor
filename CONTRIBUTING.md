# Contributing

Thanks for helping improve DatasetDoctor.

## Development setup

```bash
git clone https://github.com/R786P/dataset-doctor.git
cd dataset-doctor
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest --cov=app --cov-report=term-missing
uvicorn app.main:app --reload
```

## Before opening a PR

```bash
ruff check .
ruff format --check .
pytest --cov=app
```

All three must pass. CI also runs `pip-audit`, `bandit`, CodeQL and a Docker
build on every pull request.

## Guidelines

- Keep the analyser pure: `app/analyzer/*` must not import FastAPI, read
  request state or write files. That keeps the CLI and the web app in sync.
- Every new check needs a test that proves both the positive and negative case.
- New limits must be configurable through `app/config.py` and documented in
  `README.md` and `.env.example`.
- Never log or render raw PII. Use `mask_value` before display.
- Prefer small, typed functions over clever one-liners.
- Update `CHANGELOG.md` for user-visible changes.

## Adding a check

1. Add the detection logic to the relevant module (`pii.py`, `quality.py`,
   `ml_readiness.py`).
2. Extend `ColumnProfile`, `QualitySummary` or `Recommendation` if the result
   needs to be exposed.
3. Wire it into `build_report` and the HTML template if it is user-facing.
4. Add unit tests and, where relevant, an API test.
5. Update `docs/CHECKS.md`.

## Commit style

Short imperative subjects, for example:

```text
Add Aadhaar detection with masking tests
Fix delimiter sniffing on single-column files
Document score weights
```

## Security

Do not report vulnerabilities in issues or pull requests. Follow
[`SECURITY.md`](SECURITY.md).
