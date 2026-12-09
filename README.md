# Collab Space

A team project management tool built with Django and PostgreSQL (Supabase). Team Leaders create projects, add members and assign tasks; Members track and update the tasks assigned to them on a To-Do / In Progress / Done board.

## Links

- **Deployment:** https://collabspace.onrender.com  <!-- replace with your actual Render URL -->
- **Repository:** https://github.com/khyllalainemenardo/CollabSpace-Menardo-KhyllaLaine-G06

> The free Render plan puts the site to sleep after 15 minutes without visitors. The first visit after that can take about a minute to load.

## Test accounts

These are test accounts with test passwords only.

| Role        | Username       | Email              | Password       |
|-------------|----------------|--------------------|----------------|
| Team Leader | `leader_test`  | leader@test.com    | `TestPass!234` |
| Member      | `member_test`  | member@test.com    | `TestPass!234` |
| Member      | `member2_test` | member2@test.com   | `TestPass!234` |

`leader_test` owns two sample projects ("Capstone Website" and "Research Paper"), and both members belong to them with tasks assigned. The accounts and sample data are created by `python manage.py seed_demo`, which runs on every deploy and never overwrites data that already exists.

## Local setup

1. Create and activate a virtual environment, then install the packages:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your own `SECRET_KEY`, `DEBUG` and `DATABASE_URL`.
3. Apply the migrations, load the test accounts and start the server:
   ```
   python manage.py migrate
   python manage.py seed_demo
   python manage.py runserver 8080
   ```

## Running the tests

```
python manage.py test
```

This runs the 14 automated tests in `projects/tests.py`. They cover valid input, invalid input, login required, role checks, access to other users' records, delete confirmation and the custom 404 page. Django creates a temporary test database and deletes it when the tests finish.

## Deployment steps

The system runs on **Render** (web service, free plan) with a **Supabase** PostgreSQL database, deployed from the `main` branch.

### 1. Production settings (branch `deploy/production-settings`)

- `DEBUG`, `SECRET_KEY` and `DATABASE_URL` are read from environment variables. Nothing secret is in the code.
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` come from environment variables, and Render's own hostname (`RENDER_EXTERNAL_HOSTNAME`) is added to both automatically.
- **WhiteNoise** serves the static files. `collectstatic` copies them into `staticfiles/` with compressed, cache-busting file names.
- **gunicorn** is the production server (`gunicorn config.wsgi:application`).
- When `DEBUG=False`, the site redirects HTTP to HTTPS, sends cookies only over HTTPS and enables HSTS.
- `build.sh` installs the packages, runs `collectstatic`, applies all migrations and loads the test accounts.
- `render.yaml` describes the web service as a Render Blueprint.

### 2. Database (Supabase)

1. Create a Supabase project and choose a database password.
2. Go to **Connect → Session pooler** and copy the connection string (`postgresql://postgres.<project-ref>:<password>@aws-...pooler.supabase.com:5432/postgres`). The session pooler works over IPv4, which Render needs.
3. Add `?sslmode=require` to the end of the string.

### 3. Web service (Render)

1. In Render, choose **New → Blueprint** and connect this GitHub repository. Render reads `render.yaml`. You can also create a **Web Service** by hand with these values:
   - Branch: `main`
   - Build command: `./build.sh`
   - Start command: `gunicorn config.wsgi:application`
2. Set the environment variables:

   | Key              | Value                                         |
   |------------------|-----------------------------------------------|
   | `DEBUG`          | `False`                                       |
   | `SECRET_KEY`     | a long random string (the Blueprint generates one) |
   | `DATABASE_URL`   | the Supabase session pooler string from step 2 |
   | `PYTHON_VERSION` | `3.12.10`                                     |

3. Deploy. The build log shows `collectstatic`, the migrations and the seed step. When it reports **Live**, open the `https://<name>.onrender.com` URL.

### 4. Checks after deploying

- The site opens over HTTPS without logging in to Render.
- An invalid URL such as `/does-not-exist/` shows the custom 404 page, not the Django debug page.
- CSS and images load.
- `leader_test` can create projects and tasks. `member_test` sees only their own projects and can update the status of their tasks.

### Known limitation

Profile photos are saved on the web server's disk. On Render's free plan that disk is erased on every redeploy or restart, so uploaded photos do not last. Moving them to Supabase Storage is future work.
