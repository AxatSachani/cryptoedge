## What and why

<!-- One focused change per PR. Link the issue: "Closes #123". -->

## How I checked it

- [ ] `pytest -q` passes
- [ ] `ruff check . && ruff format --check .` passes
- [ ] `cd frontend && npm run format:check && npm run typecheck && npm run build` passes
- [ ] Ran it locally and looked at the change in the browser
- [ ] Screenshots for UI changes (before / after)

## Project rules (CONTRIBUTING.md): tick what applies

- [ ] Calculator only: no order placement, no private exchange keys, no trading advice wording
- [ ] A changed formula has a test with numbers worked out by hand (or from an exchange's own calculator)
- [ ] Per-user data is scoped by the signed-in user's id
- [ ] Schema change: a new Alembic revision (applied revisions are never edited)
- [ ] API changed: backend schema, frontend types and the README API list updated together
- [ ] No secrets, tokens or personal data in code, fixtures, logs or screenshots
