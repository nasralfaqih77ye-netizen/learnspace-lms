# Security Hardening & Deployment Status
Date: 30 November 2026

## Implemented
- Flask-Limiter 4.x installed in the backend virtual environment and declared in requirements.txt.
- Default API limit: 300/hour per remote address.
- Login limit: 5/minute and 20/hour.
- Registration limit: 5/hour.
- CSRF token issue limit: 60/minute.
- Private assignment upload limit: 10/hour.
- Rate-limit response headers enabled and exposed through CORS.
- CSRF checks remain active for authenticated unsafe methods.
- Mutating request Origin is checked against FRONTEND_ORIGIN when present.
- CSRF token endpoint now emits no-store/no-cache.
- CORS remains restricted to configured frontend origin with credentials.
- Cookie options are explicit: HttpOnly, Secure in production, configurable SameSite, name and path.
- Security response headers remain enabled.
- Local production runbook: PRODUCTION_SECURITY.md.

## Automated verification (30 November 2026)
- test_security_hardening + test_dashboard_routes + test_phase_completion: 18/18 passed.
- End-to-end school admin -> instructor -> student journey: passed.
- Verified course creation, teacher assignment, enrollment, content publication, assignment upload/submission/grading, timed quiz, autosave/resume, auto-grading, student-specific grades, 100% progress, PDF certificate issuance/download and public verification.
- Private file anonymous access denied.
- Python compilation passed.
- Frontend Vite production build passed (55 modules).

## Important production constraints
- Local limiter storage defaults to memory://. Do not deploy multi-worker/multi-instance production with memory storage; configure private Redis using RATELIMIT_STORAGE_URI.
- Configure trusted proxy handling only after identifying exact proxy hop count and ensuring forwarded headers are sanitized by the proxy. Current limiter key uses Flask remote_addr.
- No Redis service has been provisioned.
- No managed PostgreSQL production instance, cloud compute/static hosting, domain, DNS or TLS certificate has been provisioned.
- Deployment guide and .env.example contain placeholders only; no production secrets created.
- Do not import real student data until backup/restore, privacy, access and retention controls are approved.
- No external penetration test or load test performed.

## Next prerequisites requiring owner choice/approval
1. Cloud provider and region.
2. Monthly budget / spending ceiling.
3. Domain name or approval to register one.
4. Managed PostgreSQL and Redis options.
5. Frontend/backend hosting layout.
6. Explicit approval before any paid provisioning or production data transfer.
