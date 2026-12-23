# Contributing to CryptoEdge

Thanks for helping! CryptoEdge is open source (Apache-2.0). Anyone can fork it, open issues
and send pull requests. **Only the maintainer (@AxatSachani) can approve and merge into
`main`.**

## Project rules

These apply to every change, whoever writes it:

1. **A calculator, not a broker.** CryptoEdge never places orders, never asks for private
   exchange API keys and never gives trading advice. Market data comes from public endpoints.
2. **Numbers you can check.** Every formula (fees, funding, P&L, R:R, break-even, position
   size, liquidation estimate) has a test with values worked out by hand or taken from an
   exchange's own calculator. Estimates are labelled as estimates.
3. **Every user's data is theirs alone.** Every query on trades is scoped by the signed-in
   user's id, and another user's trade answers 404, never 403.
4. **Migrations are append-only.** Never edit an applied Alembic revision; add the next one
   (`alembic revision -m "..."`) and test the upgrade from the previous revision.
5. **No secrets or personal data** in code, fixtures, logs, screenshots or commits. Use
   `example.com` / `example.test` addresses in tests.

## How a change gets in

1. **Open or pick an issue first** for anything bigger than a typo, so we agree on the
   approach before you write code. Comment that you're taking it.
2. **Fork** the repository and create a branch from `main`:
   `feat/short-name`, `fix/short-name`, `docs/short-name` or `chore/short-name`.
3. **Make one focused change.** Keep unrelated formatting or refactors out of it.
4. **Run the checks locally** (below). CI runs the same ones.
5. **Open a pull request** against `main` and fill in the template. Link the issue
   (`Closes #123`). Add before/after screenshots for anything visual.
6. **Review:** the maintainer reviews every PR (CODEOWNERS). Push follow-up commits to the
   same branch and resolve every review thread.
7. **Merge:** when the checks are green and the review is approved, the maintainer
   squash-merges. Nobody else can merge, push to `main`, force-push or delete it.

### Commit messages

Short, imperative summary (≤ 72 characters), then a blank line and the *why* if it isn't
obvious. The PR is squash-merged, so its title becomes the commit on `main`: make the title a
good summary.

## Local setup and checks

Needs Python 3.12 and Node 26 (or just Docker).

```sh
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 5172      # API + Swagger at /docs

cd frontend && npm ci && npm run dev                   # http://localhost:5173
```

Before you push:

```sh
pytest -q                                   # backend tests
ruff check . && ruff format --check .       # lint and formatting (ruff format . fixes it)
cd frontend
npm run format:check                        # Prettier (npm run format fixes it)
npm run typecheck && npm run build
```

CI on every PR runs the backend tests and Alembic upgrade, `ruff`, `pip-audit`, Prettier, the
type check, `npm audit` and the production build, a compose check, both Docker image builds
and a secret scan (gitleaks). All of them must pass.

### Code style

- **Python:** type hints where they help, `ruff` settings in `pyproject.toml` (line length 110).
- **TypeScript:** strict mode, Prettier settings in `frontend/.prettierrc.json`.
- **Formatting:** follow `.editorconfig` (4 spaces in Python, 2 elsewhere).
- **Dependencies:** a new dependency needs a reason in the PR description. Production Python
  dependencies are pinned in `backend/requirements-prod.txt`.
- **API changes:** update the Pydantic schema, the frontend types and the README's API list
  in the same PR.

## Security

Never report security problems in public issues. See [SECURITY.md](SECURITY.md).

## Code of conduct

Be kind. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

By contributing you agree that your contribution is licensed under the project's
[Apache License 2.0](LICENSE).
