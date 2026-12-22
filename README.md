## Contabot API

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

2. **Install Dependencies** (creates a Python 3.15 virtual environment):
   ```bash
   poetry env use 3.15
   poetry install
   ```

3. **Run the Application** on port 8000 (`poetry shell` was removed in Poetry 2, use `poetry run`):
   ```bash
   FLASK_APP=app FLASK_RUN_PORT=8000 poetry run flask run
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

### Endpoints

- `/api/example` - GET - Returns a simple example message
