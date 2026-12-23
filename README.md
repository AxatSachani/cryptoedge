<p align="center">
  <img src="docs/images/logo.svg" width="72" height="72" alt="CryptoEdge logo">
</p>

<h1 align="center">CryptoEdge</h1>

<p align="center">
  <b>Self-hosted crypto futures calculator, position size calculator and trading journal.</b><br>
  Know your margin, fees, funding, break-even, liquidation and risk-reward <i>before</i> you
  enter a leveraged trade, and keep a private journal of every trade you take.
</p>

<p align="center">
  <a href="https://github.com/AxatSachani/cryptoedge/actions/workflows/ci.yml"><img src="https://github.com/AxatSachani/cryptoedge/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776ab" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-SQLite-009688" alt="FastAPI and SQLite">
  <img src="https://img.shields.io/badge/React_19-Vite_7-61dafb" alt="React 19 and Vite 7">
  <img src="https://img.shields.io/badge/self--hosted-Docker-2496ed" alt="Self-hosted with Docker">
</p>

<p align="center">
  <img src="docs/images/calculator.png" alt="CryptoEdge futures calculator: margin, notional, entry fee, funding, risk, break-even, estimated liquidation and a scenario table for each stop-loss and take-profit" width="900">
</p>

CryptoEdge is a free, open-source **crypto futures trading calculator** you run yourself. Enter a
perpetual futures trade (long or short, leverage, quantity, entry, several stop-losses and
take-profit targets) and it shows the margin, notional, trading fees, funding cost, net P&L,
ROI, risk-reward ratio (R:R), break-even price and an estimated liquidation price for every
scenario. A **risk-based position size calculator** turns "I'll risk 50 USDT" and a stop into a
quantity. Every trade can be saved to a **private, per-user trade journal** with its result.

It **never places orders and never asks for exchange API keys**: it is a calculator and a
journal, not a trading bot. Live prices and funding rates come from Binance's public market
data, and amounts can also be shown in your local currency (INR, EUR, USD and so on) using a
cached USDT exchange rate.

## Features

| | |
| --- | --- |
| **Futures P&L calculator** | Gross and net P&L, P&L %, ROI on margin and R:R for each stop-loss and target, long or short. |
| **Fees and funding** | Entry and exit commission %, funding rate × number of funding periods; each can be switched off. |
| **Break-even and liquidation** | Break-even price after fees and funding; a simple liquidation estimate (clearly labelled: it ignores maintenance margin and risk tiers). |
| **Position size calculator** | Quantity, notional and margin from your risk amount, entry, stop and leverage. |
| **Trade journal** | Save, edit and close trades with the exit price and realised P&L. Each account only ever sees its own trades. |
| **Live market data** | Last price, mark price and funding rate from Binance's public futures API, one click from the calculator. |
| **Local currency** | Every USDT amount also in your currency (`FX_PROVIDER_CURRENCY`), from a cached CoinGecko rate; each saved trade keeps the rate of its day. |
| **Self-hosted and private** | Your trades stay in a SQLite file on your own machine or server. No tracking, no third-party accounts. |

<table>
  <tr>
    <td width="50%"><img src="docs/images/journal.png" alt="Trade journal with saved long and short trades, their status and realised P&L"></td>
    <td width="50%"><img src="docs/images/sign-in.png" alt="CryptoEdge sign-in page"></td>
  </tr>
  <tr>
    <td align="center">Trade journal</td>
    <td align="center">Private accounts</td>
  </tr>
</table>

## Quick start

### With Docker (easiest)

```bash
git clone https://github.com/AxatSachani/cryptoedge.git
cd cryptoedge
docker compose up --build
```

Open <http://localhost:5173>, create an account and start a trade. The API and its Swagger UI are
at <http://localhost:5172> and <http://localhost:5172/docs>. Stop it with `docker compose down`
(`docker compose down -v` also deletes the local database).

### Without Docker

Needs Python 3.12 and Node.js 22.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 5172
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, proxies /api to port 5172
```

The local database is `./data/cryptoedge.db` (set `DATABASE_URL` to change it). Settings are
read from environment variables or `backend/.env`; copy `backend/.env.example` to start.

### Production

`docker-compose.prod.yml` runs the published images behind Nginx. See
**[docs/deployment.md](docs/deployment.md)** for the environment variables, building and
publishing images, deploying to a VPS, rollback and SQLite backup and restore.

## Configuration

| Variable | Default | What it does |
| --- | --- | --- |
| `AUTH_SECRET` | dev placeholder | HMAC key that signs sign-in tokens. **Required in production** (32+ random characters). |
| `CORS_ORIGINS` | localhost | Allowed browser origins. **Required in production.** |
| `DATABASE_URL` | `sqlite:///./data/cryptoedge.db` | Where trades are stored. |
| `REGISTRATION_OPEN` | `true` | Set to `false` after creating your own account so nobody else can sign up. |
| `ACCESS_TOKEN_HOURS` | `24` | How long a sign-in lasts. |
| `LOGIN_MAX_FAILURES` / `LOGIN_WINDOW_MINUTES` | `10` / `15` | Sign-in for an address is refused for a while after this many failures. |
| `FX_PROVIDER_CURRENCY` | `inr` | Your local currency, as a CoinGecko `vs_currency` (`eur`, `usd`, `gbp`, ...). |
| `FX_REFRESH_HOURS` | `6` | How often the exchange rate is refreshed. |

With `ENVIRONMENT=production` the API refuses to start with the placeholder secret or without
explicit CORS origins.

## How the numbers are calculated

For quantity *q*, entry *E*, exit *X*, leverage *L*, commission *c* % and funding *f* % over *n*
periods:

- **Notional** = *E* × *q*; **margin** = notional / *L*
- **Fees** = *E* × *q* × *c* (entry) + *X* × *q* × *c* (exit)
- **Funding** = notional × *f* × *n*
- **Net P&L** = (*X* − *E*) × *q* (long, or *E* − *X* for short) − fees − funding; **ROI** = net / margin
- **R:R** for a target = its net P&L / the largest loss among the stops
- **Break-even** is the exit price at which net P&L is zero after both fees and funding
- **Position size** = risk amount / |entry − stop|
- **Estimated liquidation** = *E* × (1 − 1/*L*) for longs, *E* × (1 + 1/*L*) for shorts. This
  ignores maintenance margin, risk tiers and mark-price rules, so the exchange will liquidate
  **earlier** than this. Always check your exchange's own liquidation price.

The formulas live in [`backend/app/calculator.py`](backend/app/calculator.py) and
[`backend/app/risk.py`](backend/app/risk.py), with tests in `tests/`.

## API

Interactive docs at `/docs` (Swagger) when the API is running. Routes marked 🔒 need
`Authorization: Bearer <token>` from register or login.

| Method | Path | |
| --- | --- | --- |
| `GET` | `/api/health` | API and database status |
| `POST` | `/api/auth/register`, `/api/auth/login` | Create an account / sign in; returns a token |
| `GET` | `/api/fx/latest`, `/api/fx/history` | Latest and recent USDT → local currency rates |
| `POST` | `/api/fx/refresh` 🔒 | Fetch a fresh rate (at most once a minute) |
| `GET` `POST` | `/api/trades` 🔒 | List / create your trades |
| `GET` `PUT` `DELETE` | `/api/trades/{id}` 🔒 | Read / update / delete one of your trades |
| `GET` | `/api/trades/{id}/analysis` 🔒 | Fees, P&L, R:R, break-even and liquidation for a saved trade |
| `GET` | `/api/dashboard` 🔒 | Trade counts (total, long, short) and the latest rate |
| `POST` | `/api/risk/position-size` | Position size from risk, entry, stop and leverage |
| `GET` | `/api/market/binance/{symbol}` 🔒 | Last price, mark price and funding rate |

## Tests and checks

```bash
pytest -q                                  # backend: calculator, risk, API, auth, migrations
ruff check . && ruff format --check .      # lint and formatting
cd frontend && npm run format:check && npm run typecheck && npm run build
```

GitHub Actions runs all of these on every pull request, plus `pip-audit`, `npm audit`, the
Alembic upgrade, a compose check, both Docker image builds and a gitleaks secret scan.

## Project structure

```text
backend/app/     FastAPI app: routes (main.py), calculator.py, risk.py, auth.py, fx.py, exchanges.py
alembic/         database migrations (applied automatically when the API container starts)
tests/           pytest suite
frontend/src/    React app (main.tsx, styles.css), served by Nginx in production
docs/            deployment guide and README images
```

## Tech stack

FastAPI · SQLAlchemy 2 · Alembic · SQLite · Pydantic 2 · React 19 · TypeScript · Vite 7 ·
Nginx · Docker · GitHub Actions · GHCR

## Contributing

Contributions are welcome: bug reports, wrong-number reports, new exchanges, tests and UI
improvements. Read **[CONTRIBUTING.md](CONTRIBUTING.md)** for the project rules and how to run
the checks, and look for issues labelled
[`good first issue`](https://github.com/AxatSachani/cryptoedge/labels/good%20first%20issue).
Every pull request is reviewed and merged by the maintainer. Security problems go through
[SECURITY.md](SECURITY.md), not public issues.

## Disclaimer

CryptoEdge is a calculator and a journal for educational and planning use. It is not financial
advice and not affiliated with any exchange. Leveraged futures trading carries a high risk of
loss; real fees, funding and liquidation prices depend on your exchange, so check them there
before you trade.

## License

[Apache License 2.0](LICENSE)
