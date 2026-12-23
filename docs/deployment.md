# Deploying CryptoEdge

Production runs as two containers from `docker-compose.prod.yml`: the API (FastAPI + SQLite)
and the web app (static React build behind unprivileged Nginx, which proxies `/api`). Only
Nginx publishes a port. Images are built by the release workflow and published to GHCR.

## Architecture

- FastAPI owns authentication, trade ownership, calculations, public market data, and cached FX history.
- SQLite is stored at `/app/data/cryptoedge.db` in the persistent `cryptoedge_data` volume.
- Alembic applies schema upgrades when the single API container starts, before Uvicorn starts. The startup runner recognizes exact schemas from old `create_all` releases, stamps only known revisions, and stops without altering an unrecognized database.
- The React app is compiled into static files and served by an unprivileged Nginx container. Nginx proxies `/api` over a dedicated Docker network.
- Development uses the Vite dev server and a separate API container; Vite proxies API requests to the API service.
- Git tag releases publish the API and web images to GHCR. CI tests code and builds images; release does not deploy to a server.

SQLite fits personal, single-server, low-concurrency use. It is not intended for multiple API replicas, many concurrent writers, or a high-traffic hosted service. A future PostgreSQL migration should retain SQLAlchemy models and Alembic history, add a migration/copy step for existing SQLite data, and then change `DATABASE_URL` after verifying the copied records and ownership.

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
| `FX_PROVIDER_CURRENCY` | Local currency USDT amounts are shown in (any CoinGecko `vs_currency`); defaults to `inr` |
| `REGISTRATION_OPEN` | Set to `false` after creating your own account so nobody else can sign up; defaults to `true` |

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
