# LearnSpace LMS
A multi-school Learning Management System built with Vue 3, Flask REST API, and PostgreSQL.

## Architecture
- **Frontend:** Vue 3, Vue Router, Vite
- **Backend:** Python, Flask, REST API, psycopg
- **Database:** PostgreSQL
- **Authentication & security:** role-based access, CSRF protection, password hashing, rate limiting
- **Roles:** Super Admin, School Admin, Instructor, Student

## Core capabilities
- Multi-school administration and school-scoped data
- Course creation, instructor assignment, and student enrollment
- Sections, lessons, and learning progress tracking
- Assignments, private submissions, grading, quizzes, and timed attempts
- Gradebook, notifications, analytics, and report exports
- PDF certificates with public verification

## Local development
See [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md) for setup instructions and [PRODUCTION_SECURITY.md](PRODUCTION_SECURITY.md) for production security and deployment preparation.

### Backend
1. Create and activate a Python virtual environment in `backend`.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env` and configure local PostgreSQL credentials and a strong Flask secret.
4. Start the API with `python app.py` (default local configuration may be documented in the local development guide).

### Frontend
1. Install dependencies: `npm install` inside `frontend`.
2. Configure the API URL in a local environment file (do not commit local environment files).
3. Start Vite with `npm run dev`.

## Security notes
- Never commit `.env`, `.env.local`, credentials, private uploads, local databases, or generated secrets.
- Use a managed PostgreSQL database and shared Redis-backed rate limiting in multi-worker production.
- Configure HTTPS, trusted proxy handling, backups, and production secrets before public deployment.

## Project status
The application has been developed and locally tested. Cloud hosting, production database, Redis, domain, and TLS provisioning are separate deployment steps and are not included in this repository publication.
