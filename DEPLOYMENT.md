# LearnSpace - Production Deployment Readiness

## Architecture
- Frontend: Vue 3 + Vite static build
- Backend: Flask WSGI app (Gunicorn)
- Database: PostgreSQL
- Session authentication: signed cookies, HttpOnly, Secure in production
- Tenant data boundaries: school_id and composite database constraints

## Local startup
1. Start PostgreSQL and confirm database learnspace_lms is available.
2. Copy backend/.env.example to backend/.env and replace all placeholders.
3. Install backend requirements: backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
4. Apply migrations in order:
   - 001_multi_school.sql
   - 002_school_user_management.sql
   - 003_course_management.sql
   - 004_learning_content.sql
   - 005_academic_workflows.sql
   - 006_exam_timers.sql
   - 007_private_assignment_files.sql
5. Start API from backend: .venv/Scripts/python.exe app.py
6. Start frontend: cd frontend; npm.cmd install; npm.cmd run dev
7. Open http://localhost:5173; API health is http://127.0.0.1:5000/api/health

## Production service
Install backend/requirements.txt and run with a WSGI server:
gunicorn --workers 2 --bind 0.0.0.0:$PORT wsgi:app

Deploy frontend/dist to static hosting with SPA fallback to index.html.
Set FRONTEND_ORIGIN to the exact HTTPS frontend origin.
The database must not be exposed publicly; allow inbound PostgreSQL only from the backend service.
Use a unique FLASK_SECRET_KEY and database credentials from the hosting provider's secret manager.

## Security controls
- Flask session cookie is HttpOnly and Secure in production.
- SameSite is configurable; Lax is the default. Use None only when cross-site cookie deployment genuinely requires it, alongside HTTPS and a reviewed CSRF strategy.
- Unsafe authenticated API calls require an X-CSRF-Token matching the readable learnspace_csrf cookie.
- Mutating API requests carrying an Origin header are checked against FRONTEND_ORIGIN.
- Session lifetime defaults to 8 hours and is configurable.
- Request bodies are capped at 12 MiB; individual attachments are capped at 10 MiB. Allowed extensions are PDF, common images, text, Office documents and ZIP. Files are stored outside the public web root, keyed independently from external file URLs, and downloads are ownership-checked. Local disk storage is suitable only for a single backend instance with a persistent volume; for multiple instances use private object storage and authenticated downloads.
- Role and school ownership checks remain enforced by API routes and database keys.
- Do not deploy Flask's development server or debug mode publicly.

## Reports
School administrators can export CSV reports for course performance, student activity, grade records and assessment activity:
GET /api/school-admin/analytics/report?type=courses|students|grades|assessments
The endpoint requires an authenticated school_admin session and CSRF does not apply to GET requests. The analytics payload also includes per-course enrollment and average-grade series for the Vue dashboard charts.

## Email notifications
In-app notifications are always persisted. SMTP delivery is optional and best-effort; configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, SMTP_USE_TLS and PUBLIC_APP_URL. Missing SMTP settings disable email without interrupting core workflows. Use a transactional email provider and verify sender-domain authentication before launch.

## Frontend environment
Set VITE_API_URL at frontend build time to the public HTTPS API origin. See frontend/.env.production.example. Keep credentials enabled and configure the backend FRONTEND_ORIGIN to the exact frontend origin.

## Automated checks
Run from backend:
.venv/Scripts/python.exe -m py_compile app.py certificate_pdf.py
.venv/Scripts/python.exe test_academic_workflows.py
.venv/Scripts/python.exe test_release_readiness.py
.venv/Scripts/python.exe test_phase10_11.py
.venv/Scripts/python.exe -m unittest -v test_phase_completion
.venv/Scripts/python.exe test_course_management.py
.venv/Scripts/python.exe test_school_user_management.py

Run frontend production validation:
cd frontend; npm.cmd run build

## Pre-launch checklist
- [ ] Select a hosting provider and create backend/frontend services.
- [ ] Provision managed PostgreSQL with restricted network access, automated backups and restore test.
- [ ] Set production secrets and exact FRONTEND_ORIGIN.
- [ ] Add production database migration runner / migration ledger.
- [ ] Confirm first Super Admin and school admin access through secure account creation.
- [ ] Test all roles, tenant isolation and CSRF across the actual deployed domain.
- [ ] Configure domain DNS and TLS.
- [ ] Configure monitoring, log retention, uptime checks and alerting.
- [ ] Conduct accessibility, load and external security tests.
- [ ] Test backup recovery and a rollback plan.
- [ ] Obtain approval before importing production student data or enabling email/SMS providers.

## Not yet deployed
The application is prepared for deployment but has not been uploaded to a cloud provider. No hosting account, production database, domain, DNS, TLS certificate or paid resource has been provisioned. Live deployment requires selecting the destination provider, connecting the owner's account, supplying production secrets securely, and explicit approval before any paid provisioning.
