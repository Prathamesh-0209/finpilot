# FinanceFlow: Finance + Time Manager

A beginner-friendly Flask web application for tracking finances, setting a monthly budget, and managing tasks.

## Features

- Secure registration and login using hashed passwords
- Income and expense CRUD (create, read, update, delete)
- Monthly overall budget
- Task list with priority, due dates, delete, and JavaScript status toggle
- Dashboard with balances, recent transactions, pending tasks, and spending categories

## Setup

1. Install PostgreSQL and create the database:

```sql
CREATE DATABASE finance_time_manager;
```

2. In Command Prompt, create a virtual environment and install packages:

```bat
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` with your actual PostgreSQL password.

4. Create the database tables and run the application:

```bat
.\.venv\Scripts\python.exe -m flask --app app db init
.\.venv\Scripts\python.exe -m flask --app app db migrate -m "Create initial tables"
.\.venv\Scripts\python.exe -m flask --app app db upgrade
.\.venv\Scripts\python.exe -m flask --app app run
```

Open `http://127.0.0.1:5000` in your browser.

## Deployment: Render + Neon

1. Push this project to a GitHub repository. Do not commit `.env`.
2. Create a PostgreSQL project in Neon and copy its connection string.
3. In Render, create a new **Blueprint** from the GitHub repository. Render reads `render.yaml`.
4. When prompted, set `DATABASE_URL` to the Neon connection string. Replace its initial `postgresql://` with `postgresql+psycopg://` before saving it.
5. Render installs the dependencies, applies Flask-Migrate migrations, and starts the app with Gunicorn.

Render supplies a public URL. Every future GitHub push triggers a new deployment.

## Interview notes

- **SQLAlchemy ORM** maps Python classes in `models.py` to PostgreSQL tables.
- The `user_id` foreign key makes each transaction, task, and budget belong to exactly one user.
- `login_required` is a decorator that protects routes from unauthenticated users.
- Passwords are never saved as plain text: Werkzeug stores a secure hash instead.
- The task toggle uses `fetch()` to send a background POST request, then updates the page without a reload.
