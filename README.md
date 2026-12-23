# Sphnix

Sphnix: a simple CRUD app (items, behind sign-in). FastAPI backend (`src/backend`), mobile app `sphnix-mobile` (separate),
web frontend planned (`src/frontend`).

## Stack

FastAPI 0.165 · Pydantic v2 · Tortoise ORM 1.1 + Aerich migrations · MySQL 8 (shared `mysql`
container, database `sphnix`, user `sphnix`) · Redis 8 (own container) · Python 3.13.

## Run

```bash
cp src/backend/.env.example src/backend/.env   # set DB_PASSWORD
docker compose up -d --build
docker exec sphnix-api aerich upgrade           # apply migrations
```

Through Traefik (`~/projects/traefik` must be running): http://127.0.0.1/sphnix-app opens the
API docs; the API is under `http://127.0.0.1/sphnix-app/api/`.

Direct: http://127.0.0.1:9300/api/docs (Android emulator: `http://10.0.2.2:9300`).

## Admin (`manage.py`, like `php artisan`)

```bash
docker exec -it sphnix-api python manage.py create-user --username juan --email juan@example.com --first Juan --last Cruz
docker exec -it sphnix-api python manage.py list-users
docker exec -it sphnix-api python manage.py --help
```

## Migrations (Aerich, like `php artisan migrate`)

Change a model in `src/backend/models/`, then:

```bash
docker exec sphnix-api aerich migrate --name add_something   # writes migrations/models/N_*.py
docker exec sphnix-api aerich upgrade                        # applies it
```

## Layout

| Folder | Laravel equivalent |
|---|---|
| `src/backend/routes/` | routes + controllers |
| `src/backend/services/` | service classes / actions |
| `src/backend/models/` | `app/Models` (Eloquent) |
| `src/backend/schemas/` | form requests + API resources (Pydantic request/response models) |
| `src/backend/tests/` | `tests/Feature` (pytest + httpx) |
| `src/backend/migrations/` | `database/migrations` |
| `src/backend/core/` | config, middleware-like helpers (auth, throttling, mail) |
| `src/backend/manage.py` | `artisan` commands |

## Tests

```bash
docker exec sphnix-api pytest
```

They use an in-memory SQLite database and Redis database 15 (wiped around each test), so
they never touch real data and can run while the API is up.

## CI

`.github/workflows/ci.yml` runs on every pull request and every push to `main`: lint (ruff),
tests (with a throwaway Redis) and a dependency vulnerability scan (pip-audit). If those pass,
it builds the production image (`Dockerfile`) and checks it against a real, empty MySQL: every
model change has a migration, the migrations apply, and the API is healthy.

On `main` only, the checked image is then published as `ghcr.io/jeremias24/sphnix-app`, tagged
`latest` and with the commit SHA. Nothing is deployed. To run the image checks by hand:

```bash
docker build -t sphnix-app:check . && scripts/check-image.sh sphnix-app:check
```

## Auth

- Passwords: argon2id (`pwdlib`) in `users.password_hash`.
- Sign-in (`POST /api/activate`) by username/email + password, or by a 6-digit code
  emailed via `POST /api/activate/send-code`.
- Each phone gets its own 90-day bearer token, stored hashed in Redis and extended by
  `POST /api/refresh`. Each user can have at most 2 devices.
- Throttling: an account locks for 15 minutes after 5 wrong passwords or codes. Each email
  address can be sent one email per minute.
- `POST /api/password/forgot` emails a reset code. `POST /api/password/reset`
  sets the new password. Both reset and change sign out every device.
- Without `SMTP_HOST`, emails are printed to `docker logs sphnix-api` (dev).

## Items (simple CRUD)

All bearer-protected; each user sees only their own items (`user_items` table).

| Method | Path | |
|---|---|---|
| GET | `/api/items` | `{ data: Item[] }`, newest change first |
| GET | `/api/items/{id}` | `Item` |
| POST | `/api/items` | `{ title, description? }` → `Item` (201) |
| PUT | `/api/items/{id}` | `{ title, description? }` → `Item` |
| DELETE | `/api/items/{id}` | 204 |

### Trying the API in Swagger (http://127.0.0.1:9300/api/docs)

- **With a token:** call `POST /api/activate` (`{"method":"password","username":…,"password":…,"deviceId":"swagger"}`),
  copy `session.token`, click **Authorize** and paste it.
- **Without a token (dev only):** set `DEV_AUTH_USER=<username>` in `src/backend/.env` and run
  `docker compose up -d api`. Item requests with no `Authorization` header then act as that user.
  A wrong or expired token is still a 401. It is ignored while `DOCS_ENABLED=0`, and the API logs
  a warning at startup while it is on. Leave it empty on any server others can reach.

The canteen features (balance ledger, menu, advance orders) were removed in migration
`2_*_drop_canteen`.
