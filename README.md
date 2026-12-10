# HarmonyClass

HarmonyClass is a Django learning platform for solfège and singing. Teachers
organise classes, share resources, create exercises and review student
recordings. Students practise assigned work, record or upload audio, see
automated pitch-practice notes and receive teacher feedback.

## Features

- Teacher and student registration, sign-in and role-specific dashboards.
- Teacher-managed classes and student enrolment.
- Teachers can register a student account directly into a class or enrol an
  existing student account.
- Class-scoped sheet music, audio demonstrations and learning resources.
- Solfège and singing exercises with optional expected notes, rhythm intervals
  and reference audio.
- Student exercise assignments, browser microphone recording and audio uploads.
- PYIN-based pitch estimates, expected-note and octave matching, pitch
  stability, optional rhythm-pattern matching and additional practice
  recommendations. Students can revisit submissions and feedback.
- Teacher review and written feedback. Automated analysis is a practice aid,
  not a substitute for professional assessment of voice, diction or expression.
- Authenticated audio delivery for learning materials, exercise examples and
  student submissions.
- Django admin, health endpoint, Prometheus application metrics, cAdvisor
  container metrics and a Prometheus-connected Grafana instance.
- Jenkins checks and tests before Docker image build/deployment, followed by a
  deployment health check.

## Run locally

Python 3.12 is the Docker runtime. A compatible Python environment can run the
development server with SQLite:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Teachers and students can register from the
signup page. Administrator accounts are created with `createsuperuser` or
managed through Django admin. Uploaded recordings are stored under `media/`.

## Run the full stack

Install Docker Compose, then run:

```sh
docker compose up --build
```

The app is at `http://localhost:8011/` by default (override with
`HARMONY_PORT`); Prometheus is at
`http://localhost:9090/`; Grafana is at `http://localhost:3000/` (defaults to
`admin` / `admin` for local development). cAdvisor is exposed at port 8081.
The first application container start applies database migrations and collects
static files. PostgreSQL, uploads, Prometheus and Grafana data use named
volumes.

Create the first administrator with
`docker compose exec web python manage.py createsuperuser`.

For any shared or production deployment, set unique values for
`DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD`,
`DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`; do not use the local
Compose defaults. Configure HTTPS and protected backups for uploaded recordings
and database volumes.

## Checks and CI/CD

Run application checks and tests with:

```sh
python manage.py check
python manage.py test
```

The Jenkins pipeline installs requirements, runs those checks and tests, then
builds and deploys with Docker Compose only if they pass. It checks `/health/`
after deployment on `HARMONY_PORT`. Jenkins needs Python, Docker Engine, the Compose plugin and
permission to access the Docker daemon. Configure the Jenkins job to build this
repository's `Jenkinsfile`.

The application metrics endpoint is `/metrics/`. Prometheus scrapes it and
cAdvisor; Grafana is provisioned with Prometheus as its default data source.
