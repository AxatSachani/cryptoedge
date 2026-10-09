# CryptoEdge

CryptoEdge is a self-hosted crypto futures calculator, risk sizing tool, market-data viewer, and per-user trade journal. The app uses FastAPI, SQLite, Alembic, React, Vite, Docker, and Nginx. It does not place trades or use private exchange keys.

## Architecture

- FastAPI owns authentication, trade ownership, calculations, public market data, and cached FX history.
- SQLite is stored at `/app/data/cryptoedge.db` in the persistent `cryptoedge_data` volume.
- Alembic applies schema upgrades when the single API container starts, before Uvicorn starts. The startup runner recognizes exact schemas from old `create_all` releases, stamps only known revisions, and stops without altering an unrecognized database.
- The React app is compiled into static files and served by an unprivileged Nginx container. Nginx proxies `/api` over a dedicated Docker network.
- Development uses the Vite dev server and a separate API container; Vite proxies API requests to the API service.
- Git tag releases publish the API and web images to GHCR. CI tests code and builds images; release does not deploy to a server.

SQLite fits personal, single-server, low-concurrency use. It is not intended for multiple API replicas, many concurrent writers, or a high-traffic hosted service. A future PostgreSQL migration should retain SQLAlchemy models and Alembic history, add a migration/copy step for existing SQLite data, and then change `DATABASE_URL` after verifying the copied records and ownership.

## Local development

Use Python 3.12.11 and Node.js 22.20.0.

```bash
pyenv local 3.12.11
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The Vite proxy sends `/api` to `http://localhost:8000`. The API and Swagger UI are at <http://localhost:8000> and <http://localhost:8000/docs>. Local SQLite defaults to `./data/cryptoedge.db`; set `DATABASE_URL` to override it. `alembic upgrade head`, `alembic current`, and `alembic history` run from the repository root without setting `PYTHONPATH`.

## Docker development

From the repository root:

```bash
docker compose up --build
```

Open the frontend at <http://localhost:5173>, API at <http://localhost:8000>, and Swagger at <http://localhost:8000/docs>. Source changes are mounted for API reload and Vite hot reload. SQLite and frontend dependencies are in named volumes.

Stop the services with:

```bash
docker compose down
```

`docker compose down -v` deletes named volumes, including the local database. Do not use it casually if you need to retain local data.

## Environment configuration

Copy `.env.example` to `.env` on the production server, then replace every example value. `.env` is ignored by Git and excluded from Docker build contexts. Generate a secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Production requires a non-placeholder `AUTH_SECRET` of at least 32 characters and explicit `CORS_ORIGINS`. Keep `.env` readable only by the deployment account. Never put production secrets in GitHub workflow files or image build arguments. Compose interpolates these settings:

| Variable | Purpose |
| --- | --- |
| `GHCR_OWNER` | GitHub owner/org that owns the images |
| `CRYPTOEDGE_VERSION` | Explicit image version, such as `1.0.0` |
| `AUTH_SECRET` | HMAC signing secret for bearer tokens |
| `DATABASE_URL` | Defaults to the persistent SQLite file in the API container |
| `CORS_ORIGINS` | Comma-separated allowed browser origins; use the public app origin |
| `FX_REFRESH_HOURS` | FX cache/background refresh interval; defaults to 6 |
| `HTTP_PORT` | Host port for Nginx; defaults to 80 |

The `.env.example` contains safe placeholders, not deployable secrets. The API validates production auth secret and CORS settings at startup.

## Production images and GHCR

Build from the repository root. Substitute an explicit release version:

```bash
VERSION=1.0.0
docker build -f backend/Dockerfile -t cryptoedge-api:$VERSION .
docker build -f frontend/Dockerfile -t cryptoedge-web:$VERSION ./frontend
docker tag cryptoedge-api:$VERSION ghcr.io/<github-user>/cryptoedge-api:$VERSION
docker tag cryptoedge-web:$VERSION ghcr.io/<github-user>/cryptoedge-web:$VERSION
docker login ghcr.io
docker push ghcr.io/<github-user>/cryptoedge-api:$VERSION
docker push ghcr.io/<github-user>/cryptoedge-web:$VERSION
```

The images use pinned Python/runtime dependencies, multi-stage frontend compilation, non-root runtime users where practical, health checks, and separate build contexts. They exclude `.env`, source database files, host `node_modules`, and development/test packages from the production API image.

For GitHub releases, push a semantic version tag:

```bash
git tag v1.0.0
git push origin v1.0.0
```

The release workflow publishes versioned API and web images and `latest` to GHCR. Production Compose uses `CRYPTOEDGE_VERSION`, so set an explicit version rather than relying on `latest`. The GHCR package visibility may need to be changed to public, or the VPS must log in using a read-only GitHub token with package access.

## VPS deployment

Install Docker Engine and the Docker Compose plugin on the server. Create a deployment directory and copy `docker-compose.prod.yml` and a populated `.env.example` renamed to `.env` there. Create the backup directory and grant the API container's uid write access:

```bash
mkdir -p backups
sudo chown 10001:10001 backups
```

Set the real values in `.env`, log in to GHCR if the packages are private, and deploy:

```bash
docker login ghcr.io
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=200
curl --fail http://localhost/api/health
```

Only the Nginx web service publishes a port (80 by default). Put TLS termination and HTTPS in front of it using a host reverse proxy or managed proxy. The FastAPI port is not published to the host. The Compose network allows Nginx to reach the API by service name. The stack is intended to run one API instance so Alembic migrations cannot race.

The API container runs the migration bootstrap before Uvicorn starts. Fresh and Alembic-managed databases upgrade to head. Known legacy schemas are stamped at their exact revision and upgraded; an unknown schema fails closed for manual review. A migration failure stops API startup after five attempts and the web service waits for a healthy API. Take a database backup before releases that include migrations. Never auto-downgrade migrations during rollback; restore a tested backup or write a forward migration if a schema repair is needed.

## Rollback

Set the prior image tag, pull it, and recreate services:

```bash
export CRYPTOEDGE_VERSION=1.0.0
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d
```

Rollback preserves the named SQLite volume. Older application code may not work with a newer schema, so check release migration compatibility and backup the database first. Alembic is never automatically downgraded.

## SQLite backup and restore

The live database is `/app/data/cryptoedge.db` inside the API container and is backed by the named `cryptoedge_data` volume. Do not remove that volume during routine updates. The compose file mounts a host `backups/` directory at `/backups` for backup files.

Create an online-consistent SQLite backup using the SQLite backup API:

```bash
BACKUP_FILE="cryptoedge-$(date +%F).db"
docker compose -f docker-compose.prod.yml exec -T -e BACKUP_FILE="$BACKUP_FILE" api \
  python -c 'import os,sqlite3; source=sqlite3.connect("/app/data/cryptoedge.db"); target=sqlite3.connect("/backups/"+os.environ["BACKUP_FILE"]); source.backup(target); target.close(); source.close()'
```

Verify the backup before relying on it:

```bash
docker compose -f docker-compose.prod.yml run --rm --no-deps --entrypoint python api \
  -c 'import sqlite3; db=sqlite3.connect("/backups/cryptoedge-YYYY-MM-DD.db"); print(db.execute("PRAGMA integrity_check").fetchone()[0]); db.close()'
```

Replace the filename with the backup you created. `integrity_check` should print `ok`. Keep backups according to your own retention policy; the application does not delete them.

To restore, stop the stack, keep a copy of the current database, then use the SQLite backup API from a one-off API container. Replace the backup filename:

```bash
docker compose -f docker-compose.prod.yml stop web api
docker compose -f docker-compose.prod.yml run --rm --no-deps --entrypoint python api \
  -c 'import sqlite3; source=sqlite3.connect("/backups/cryptoedge-YYYY-MM-DD.db"); target=sqlite3.connect("/app/data/cryptoedge.db"); source.backup(target); target.close(); source.close()'
docker compose -f docker-compose.prod.yml up -d
```

## API and application behavior

- Register and login issue signed bearer tokens. Passwords are stored as scrypt hashes. Trades and dashboard data are scoped to the authenticated user.
- `/api/health` checks the API process and database connection without depending on FX or exchange providers.
- `/api/fx/latest` and `/api/fx/refresh` return cached USDT/INR data. Valid rates are recorded in SQLite, refresh is attempted about every six hours, and provider failures use the last known value when one exists.
- Binance integration uses public futures endpoints only. No private API keys or order execution are implemented.
- The displayed `Estimated Liquidation` omits maintenance margin, risk tiers, mark-price behavior, margin mode, fees, and exchange-specific rules. It is not an exchange liquidation price.

The calculator models one quantity across each stop/target scenario. Fees are percentages of entry and exit notional. Funding is modeled as a notional percentage times the configured number of periods.

## Checks

```bash
pytest -q
(cd frontend && npm ci && npm run build)
docker compose config
docker compose -f docker-compose.prod.yml config
docker compose build
docker compose -f docker-compose.prod.yml pull
```

GitHub Actions runs backend tests, Alembic commands, frontend build, Compose validation, and Docker builds. The release workflow publishes images only; it does not connect to or deploy to a VPS.
