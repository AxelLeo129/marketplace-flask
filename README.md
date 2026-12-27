## SIT Marketplace API

### Colaboradores
<table>
  <tr>
    <td align="center"><a style="color: black" href=""><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/6061da2200b79f0070ac9506/fbbbe30d-d168-46ec-844b-82adc38065f2/128" width="100" height="100" alt="Bryan Cruz"><br>Josue OTB</a></td>
    <td align="center"><a style="color: black" href="https://github.com/AxelLeo129"><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/712020:94df7b42-2a6b-40ac-ba0f-be8da19aaa92/7e46fdd0-8d69-487a-92f8-37bbe273e4ff/128" width="100" height="100" alt="Axel Leonardo"><br>Axel Leonardo</a></td>
    <td align="center"><a style="color: black" href=""><img src="https://avatar-management--avatars.us-west-2.prod.public.atl-paas.net/6061da230a6b3f006962dfc2/81abdea6-2c08-4c7d-85a6-07ca3b2d06e4/128" width="100" height="100" alt="Pablo Garcia"><br>Pablo García</a></td>
  </tr>
</table>

This is the API for the Contabot project.

### Setup and Installation

To set up and run this project locally, follow these steps:

Requirements: **Python 3.15** and **Poetry 2.x**.

1. **Install Python 3.15 and Poetry**: see [python.org](https://www.python.org/downloads/) and the [Poetry website](https://python-poetry.org/docs/).

2. **Configure environment**: copy `.env.example` to `.env`. As it is, it runs 100 % locally: MongoDB in Docker, emails in Mailpit (bundled with Laragon, http://localhost:8025) and images in `app/static/uploads`. Firebase is optional: put the service account JSON at `serviceAccountKey.json` to enable push notifications (both files are git-ignored).

   Start MongoDB and load demo data (the seed **erases** the local database and refuses to run against Atlas):
   ```bash
   docker compose up -d
   poetry run python -m app.seed
   ```
   Demo users (password `Demo1234!`): `demo.dev-admin@example.com`, `demo.stores-admin@example.com`, `demo.store-admin@example.com`, `demo.customer@example.com` and `demo.customer2@example.com`. Coupon: `BIENVENIDA10`. It also creates sample orders and ratings so the admin home dashboard has data.

3. **Install Dependencies** (creates a Python 3.15 virtual environment in `.venv/` inside the project, configured by `poetry.toml`; VS Code detects it automatically):
   ```bash
   poetry env use 3.15
   poetry install
   ```

4. **Run the Application** on http://127.0.0.1:8000 (`poetry shell` was removed in Poetry 2, use `poetry run`). The app and port come from `.flaskenv`, so the same command works in Git Bash and PowerShell:
   ```bash
   poetry run flask run
   ```

   `DEBUG` is off by default. For local development add `DEBUG=True` to your `.env` to see error details in responses.

### Tests

The tests use an in-memory MongoDB (mongomock) and fake Firebase/SendGrid, so they need no internet or credentials:
```bash
poetry run pytest
```

- `tests/test_app.py`: the app starts and schemas validate correctly.
- `tests/test_auth.py`: login, verification code (expiry, attempts, lockout) and password recovery.
- `tests/test_permissions.py`: users can only access their own orders, stores, profile, devices and images.
- `tests/test_local_dev.py`: seed safety guard, Mailpit emails and local image storage.
- `tests/test_dashboard.py`: admin home summary (counts, sales, 7-day window) and per-store access.

### Endpoints

The full, up-to-date list is in Swagger: http://127.0.0.1:8000/docs (`/openapi.json`).

- `/dashboard/summary` - GET - Summary for the admin home page: today's and last 7 days' orders by status, sales (completed orders) and average ticket, pending orders, ratings and, for `dev-admin`, system data. Optional `store_id` filter; `store-admin` only sees their own stores and customers get 403.
