# LearnSpace LMS — Production deployment

LearnSpace LMS is a multi-school learning management system built with Vue 3, Flask and PostgreSQL.

## Public links
- **Live frontend:** https://learnspace-lms-frontend.onrender.com
- **Backend health endpoint:** https://learnspace-lms.onrender.com/api/health
- **Source code:** https://github.com/nasralfaqih77ye-netizen/learnspace-lms

> Deployment status: the Vue frontend is deployed. The production Flask backend, PostgreSQL and Redis still require provisioning and configuration. The backend health URL is a target URL, not a claim that production readiness has been verified.

## Technology stack
- Frontend: Vue 3, Vue Router, Vite
- Backend: Python, Flask, REST API, Gunicorn
- Database: PostgreSQL
- Security: role-based access, password hashing, CSRF protection, CORS, rate limiting
- Roles: Super Admin, School Admin, Instructor, Student

## Features
- Multi-school administration with school-level data isolation
- Course creation, instructor assignment and student enrollment
- Course sections, lessons and progress tracking
- Assignments, private submissions, grading and feedback
- Quizzes and timed exams with automatic grading
- Gradebook, notifications and analytics
- CSV/XLSX/PDF reporting
- PDF certificates with public verification

## Repository layout
- `frontend/`: Vue 3 single-page application
- `backend/`: Flask API, database logic, migrations and tests
- `backend/migrations/`: ordered SQL migrations
- `render.yaml`: Render frontend static-site Blueprint
- `render-backend.yaml`: Render backend web-service Blueprint

## Deployment notes
1. Deploy the frontend Blueprint using `render.yaml`.
2. Provision managed PostgreSQL and Redis before deploying the backend.
3. Deploy backend Blueprint using `render-backend.yaml`.
4. Set the production secret, database connection, Redis URL, and exact `FRONTEND_ORIGIN` in Render's environment settings.
5. Apply migrations `001_multi_school.sql` through `007_private_assignment_files.sql` in order using a controlled migration process.
6. Verify `/api/health`, credentialed CORS, CSRF, login, role access and persistence before sharing the system for real use.

Do not commit secrets, .env files, local database files, private uploads or student records. Use a persistent private storage solution for assignment attachments. In production, use authenticated TLS-protected PostgreSQL and Redis connections.

## Local development
See [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md), [DEPLOYMENT.md](DEPLOYMENT.md), and [PRODUCTION_SECURITY.md](PRODUCTION_SECURITY.md).

### Backend
From `backend/`:
```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
python app.py
```

### Frontend
From `frontend/`:
```bash
npm ci
npm run dev
```
Set `VITE_API_URL` in an untracked local environment file to the backend origin.

## Academic demonstration checklist
Before presenting with real user data, verify the frontend and API are reachable, login works for each role, school boundaries hold, course/lesson workflows work, assignment uploads are stored durably, quizzes and grading persist, and certificates can be downloaded and verified.
