# LearnSpace local development

## Start the backend
Open PowerShell:
```powershell
cd "$HOME\Downloads\Internship\Online-LMS\backend"
$env:PORT="5001"
$env:FRONTEND_ORIGIN="http://localhost:5174"
.\.venv\Scripts\python.exe app.py
```

## Start the frontend
Open a second PowerShell:
```powershell
cd "$HOME\Downloads\Internship\Online-LMS\frontend"
npm.cmd run dev -- --host 0.0.0.0
```
The frontend environment file uses `VITE_API_URL=http://localhost:5001`.

## Role dashboards
- Super Admin: http://localhost:5174/admin
- School Admin: http://localhost:5174/school-admin
- Instructor: http://localhost:5174/instructor
- Student: http://localhost:5174/student

## Main learning and administration pages
- School courses: http://localhost:5174/school-admin/courses
- Instructor courses: http://localhost:5174/instructor/courses
- Student courses: http://localhost:5174/student/courses
- Student certificates: http://localhost:5174/student/certificates
- School analytics and exports: http://localhost:5174/school-admin/analytics
- Audit logs: http://localhost:5174/school-admin/audit-logs
- Notifications: http://localhost:5174/notifications

Course-specific assignment, exam and grade pages are linked from each course card. Course IDs are dynamic; do not assume a fixed ID.

## Notes
- Local only; no public hosting or domain has been provisioned.
- Backend listens on 127.0.0.1:5001. Frontend listens on 5174 if 5173 is occupied.
- Keep backend/.env private. Never commit it.
- Private assignment uploads are stored outside the public web root.
- SMTP remains disabled until provider credentials and sender domain are configured.
