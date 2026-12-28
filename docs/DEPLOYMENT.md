# MEDth Deployment & Production Security Checklist

## Staging / Production Rollout (Stage C)
1. **Transport & Encryption:** Enforce TLS 1.3 at reverse proxy/load balancer; enable managed AES-256 SSE-KMS on S3 bucket and PostgreSQL disk encryption; rotate `SECRET_KEY`, `FILE_SIGNING_SECRET`, and `FIELD_ENCRYPTION_KEY` via a secrets manager.
2. **Database & RLS:** Run Alembic migrations on PostgreSQL 16 and apply `infra/postgres/001_rls_init.sql` + `002_rls_policies.sql`. Use a non-superuser application DB role so RLS is strictly enforced.
3. **Privileged Admin / Developer Ops Surface:**
   - Host `/ops/admin` on a private subdomain behind a WireGuard/VPN or SSH tunnel.
   - Enable mTLS client certificate validation (`ADMIN_MTLS_REQUIRED=true`).
   - Require WebAuthn / hardware MFA and short-lived sessions (`ADMIN_SESSION_EXPIRE_MINUTES=15`).
4. **Workers & Async Notifications:** Start Redis + Celery worker + Celery Beat for scheduled 24h unreceived-medicine and dose adherence reminders.
5. **External Credentials:** Populate payment gateway, SMS/SMTP, TURN/SFU WebRTC, and ABDM sandbox/production environment variables from `.env.example` (never commit `.env`).
