# Doxxa Backend

A FastAPI backend for the Doxxa platform.

## Requirements

- Python 3.10+
- [Pipenv](https://pipenv.pypa.io/)

## Setup

```bash
# Install dependencies (including dev packages for testing)
pipenv install --dev

# Activate the virtual environment
pipenv shell
```

## Running the Server

```bash
fastapi dev
```

The app entrypoint is configured in `pyproject.toml` as `app.main:app`.

## Running Tests

### Unit Tests (pytest)

```bash
pipenv run python -m pytest tests/ -v
```

### BDD Tests (behave)

```bash
pipenv run python -m behave features/
```

### Run Both

```bash
pipenv run python -m pytest tests/ -v && pipenv run python -m behave features/
```

## Project Structure

```
doxxa_new_backend/
├── app/
│   ├── main.py                  # FastAPI app & lifespan
│   ├── config.py                # Settings from env vars
│   ├── util.py                  # Password hashing (bcrypt)
│   ├── dependencies/
│   │   └── db.py                # DB engine & session dependency
│   ├── models/
│   │   ├── auth/
│   │   │   └── token.py         # Token model (OTP, opaque tokens)
│   │   └── user/
│   │       └── user.py          # User & UserFlags models
│   └── routers/
│       └── auth/
│           └── auth.py          # /auth/register endpoint
├── tests/
│   ├── conftest.py              # pytest fixtures (in-memory DB, TestClient)
│   ├── test_auth.py             # Registration endpoint tests
│   ├── test_models.py           # Model unit tests
│   └── test_util.py             # Password hashing tests
├── features/
│   ├── auth.feature             # BDD scenarios for registration
│   ├── environment.py           # behave hooks
│   └── steps/
│       └── auth_steps.py        # Step definitions
├── Pipfile
└── pyproject.toml
```
