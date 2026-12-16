# FastAPI Secrets API

I first built this project with Express.js and recreated it with FastAPI to learn
Python API development and concepts such as routing, dependency injection,
database sessions, authentication, and OAuth.

The app is a small secrets API built with FastAPI, SQLModel, and PostgreSQL. It
includes email-and-password registration and login, JWT-protected secret
creation and editing, and Google OAuth sign-in.

## Run locally

Requirements: Python 3.13+ and [uv](https://docs.astral.sh/uv/).

1. Create a PostgreSQL database for the app.
2. Create a `.env` file in the project root:

   ```env
   DATABASE_ORM_URL=postgresql://<user>:<password>@localhost:5432/<database>
   SECRET_KEY=<a-long-random-secret>
   ALGORITHM=HS256
   GOOGLE_CLIENT_ID=<your-google-client-id>
   GOOGLE_CLIENT_SECRET=<your-google-client-secret>
   ```

   Google OAuth credentials are only needed to use the Google sign-in routes.
3. Set `DATABASE_URL` in `database.py` to the same PostgreSQL database. The app
   currently reads its database URL from both this file and `DATABASE_ORM_URL`.
4. Install dependencies and start the development server:

   ```bash
   uv sync
   uv run uvicorn main:app --reload
   ```

The API is available at <http://127.0.0.1:8000>. Interactive API docs are at
<http://127.0.0.1:8000/docs>.

## Main endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/register` | Register with an email and password |
| `POST` | `/login` | Log in and receive a bearer token |
| `GET` | `/secrets` | List secrets |
| `GET` | `/secrets/{id}` | Get a secret |
| `POST` | `/secrets` | Create a secret (requires a bearer token) |
| `PUT` | `/secrets/{id}` | Update your secret (requires a bearer token) |
| `DELETE` | `/secrets/{id}` | Delete your secret (requires a bearer token) |
| `GET` | `/auth/google` | Start Google sign-in |

Use the returned access token as `Authorization: Bearer <token>` for protected
routes. The Google OAuth callback is `/auth/google/callback`.
