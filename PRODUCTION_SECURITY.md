# LearnSpace Production Security and Deployment

## 1. Security hardening implemented locally
- Flask-Limiter is installed and pinned in backend/requirements.txt.
- General API rate limit defaults to 300 requests/hour per client IP.
- Login: 5/minute and 20/hour per client IP.
- Registration: 5/hour per client IP.
- CSRF-token issuance: 60/minute per client IP.
- Private assignment upload: 10/hour per client IP (plus authentication and enrollment checks).
- Login rate-limit responses include HTTP 429 and rate-limit headers.
- Unsafe authenticated API requests require the readable CSRF cookie value in X-CSRF-Token.
- Mutating requests with an Origin header must match FRONTEND_ORIGIN.
- CORS uses a single configured frontend origin with credentials; rate-limit headers are exposed.
- CSRF token response is marked no-store and no-cache.
- Session cookies are HttpOnly, Secure in production, SameSite configurable, with explicit name and path.
- Existing security headers remain enabled.

## 2. Local testing
Run from backend:
```powershell
.venv\Scripts\python.exe -m py_compile app.py wsgi.py certificate_pdf.py test_security_hardening.py
.venv\Scripts\python.exe -m unittest -v test_security_hardening test_dashboard_routes test_phase_completion
```
Security test suite covers CSRF rejection, disallowed Origin, CORS credentials, security headers, CSRF cache behavior and HTTP 429 login throttling.

## 3. Production rate-limit storage
Do not use memory:// in a multi-worker production deployment. Each process would maintain independent counters.
Provision private Redis with authentication and TLS where supported, then set:
- RATELIMIT_STORAGE_URI=rediss://:<secret>@<private-redis-host>:<port>/0
- API_DEFAULT_RATE_LIMIT=300 per hour
Use Redis network restrictions and secret-manager storage. Do not commit production credentials.

## 4. Reverse proxy and trusted IP
- Put the API behind a managed HTTPS load balancer or reverse proxy.
- Configure the proxy to replace, not append untrusted client-supplied forwarding headers.
- Only enable ProxyFix / forwarded-header trust after the exact proxy hop count is known and locked down.
- Rate limiting currently keys by Flask remote_addr. In production behind a proxy, configure trusted proxy handling first; otherwise all users may be counted against the proxy address or a client may spoof forwarded IP if blindly trusted.
- Enforce request body size at the proxy as well as Flask.
- Set security headers and HTTPS redirects at the edge; retain application headers.

## 5. Production database
- Provision a managed PostgreSQL service in the chosen cloud region.
- Do not allow public inbound database connections. Permit only the backend service/network.
- Use a dedicated least-privilege application database user, not the postgres superuser.
- Enforce TLS database connections and validate the provider CA certificate.
- Apply migrations in order using a migration runner and migration ledger.
- Enable automated encrypted backups and point-in-time recovery where available.
- Perform and document a restore rehearsal before onboarding students.
- Separate production, staging and development databases.
- Never import real student data until retention, access, backup and privacy controls are approved.

## 6. Application hosting
- Build frontend with the production API origin:
  VITE_API_URL=https://api.<your-domain>
- Deploy frontend/dist to static hosting with SPA fallback to index.html.
- Deploy backend with Gunicorn; example:
  gunicorn --workers 2 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT wsgi:app
- Set FLASK_ENV=production, FLASK_DEBUG=false, a unique secret key, exact FRONTEND_ORIGIN and secure cookie options.
- Use private durable object storage for assignment files if more than one backend instance is used. Local disk uploads require a persistent volume and a single-instance design.
- Do not use Flask development server in production.

## 7. Domain and HTTPS
- Select a domain and configure DNS records to the chosen frontend/API hosts.
- Provision TLS certificates through the hosting platform or managed certificate authority.
- Redirect HTTP to HTTPS.
- Test certificate chain, expiry renewal, HSTS policy, secure cookies and cross-origin credentialed requests.
- CORS origin must be the exact frontend origin; do not use wildcard origins with credentialed sessions.

## 8. Required pre-launch checks
- [ ] Select cloud provider, region and budget.
- [ ] Create production frontend/backend services.
- [ ] Provision managed PostgreSQL and Redis.
- [ ] Store all secrets in managed secret storage.
- [ ] Configure TLS, domain and restricted database/Redis networking.
- [ ] Verify proxy/IP trust configuration and real-client rate limiting.
- [ ] Run migrations and verify backup/restore.
- [ ] Run all tests and role/tenant isolation checks on deployed environment.
- [ ] Conduct external penetration test and load test.
- [ ] Configure centralized logs, monitoring and alerts.
- [ ] Approve privacy/retention policy before importing student records.

## 9. Deployment status
Local security hardening and tests are implemented. No cloud server, production database, Redis service, domain, DNS record or TLS certificate has been provisioned. No paid resources or production data transfer have been initiated.
