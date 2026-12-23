# Security policy

## Reporting a vulnerability

**Please don't open a public issue.** Report privately through GitHub:
**Security → Report a vulnerability** on this repository
(<https://github.com/AxatSachani/cryptoedge/security/advisories/new>).

Include what you found, how to reproduce it, and what an attacker could do with it. You'll
get an acknowledgement within 7 days. Please give us a reasonable time to fix it before
disclosing publicly; we'll credit you in the advisory unless you'd rather not.

## Scope

In scope: the API (`backend/`), the web app (`frontend/`, including `nginx.conf`) and the
deployment files (`docker-compose*.yml`, the Dockerfiles). Problems in someone's self-hosted
copy that come from this code are in scope.

Especially interesting:
- reading, changing or deleting another user's trades;
- forging or reusing a bearer token, or signing in without the password;
- getting around the sign-in attempt limit, or telling registered emails apart from
  unregistered ones;
- making the server send requests somewhere other than the configured public market-data
  and exchange-rate providers;
- SQL injection, or input that crashes the API or corrupts stored trades;
- anything that makes a calculation silently wrong.

Out of scope: denial of service by sheer traffic volume, reports from automated scanners
without a working proof, and missing headers that don't lead to an attack.

## What we store (so you know what's sensitive)

- **Accounts:** email address and an scrypt hash of the password. No names, no IP addresses.
- **Trades:** what users type into the calculator and journal (symbol, prices, size, notes,
  results), each tied to its owner's account.
- **Exchange rates:** the public USDT rate history.

Sign-in tokens are HMAC-signed and kept in the browser's `localStorage`; they expire after
`ACCESS_TOKEN_HOURS`. CryptoEdge never holds exchange API keys and never places orders.
