# Collab Space

A real-time team project management tool built with Django and PostgreSQL (Supabase).

## Setup

1. Create and activate a virtual environment, then install the packages:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your own `SECRET_KEY`, `DEBUG` and `DATABASE_URL`.
3. Apply the migrations and start the server:
   ```
   python manage.py migrate
   python manage.py runserver 8080
   ```

## Running the tests

```
python manage.py test
```

This runs the 14 automated tests in `projects/tests.py`. They cover valid input, invalid input, login required, role checks, access to other users' records, delete confirmation and the custom 404 page. Django creates a temporary test database and deletes it when the tests finish.