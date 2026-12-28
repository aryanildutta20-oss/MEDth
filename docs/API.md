# MEDth REST API Reference (`/api/v1`)

Interactive OpenAPI documentation is served at `http://localhost:8000/docs` when running the backend.

## Modules (15 Routers)
1. **Authentication (`/auth`)** — `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `PATCH /language`, `POST /otp/request`, `POST /otp/verify`, `GET /webauthn/options`, `POST /register/patient`, `POST /register/doctor`, `GET /sessions`
2. **Hospital Portal (`/hospitals`)** — Public discovery (`/public`, `/public/{id}/departments`, `/public/{id}/doctors`) + **Tenant-Isolated**: `GET /{id}/overview`, `GET/POST /{id}/departments`, `GET /{id}/doctors`, `GET /{id}/appointments`, `GET /{id}/operations`, `GET /{id}/prescriptions`, `GET /{id}/patients?include_archived=`, `GET/PATCH /{id}/billing`, `GET /{id}/search`
3. **Doctor Portal (`/doctors`)** — `GET /me/profile`, `POST /me/presence`, `GET /me/appointments`, `PATCH /me/appointments/{id}/status`, `GET /me/patients/{id}/summary`, `POST /me/consultations`, `GET/POST /me/prescriptions`, `POST /me/prescriptions/{id}/versions`, `POST /me/prescriptions/{id}/photo`, `GET/POST/PATCH /me/operations`, `GET /me/follow-ups`
4. **Patient Portal (`/patients`)** — `GET/PATCH /me/profile`, `GET/POST /me/vitals`, `GET /me/prescriptions`, `GET /me/timeline`
5. **Central Health Vault (`/vault`)** — `GET/POST /documents`, `GET /documents/{id}/signed-url`, `GET /documents/{id}/content?uid=&exp=&sig=`
6. **Consent Management (`/consent`)** — `GET /my-consents`, `POST /grant`, `POST /{id}/revoke`, `GET /access-history`
7. **Diagnostics & Lab Viewer (`/diagnostics`)** — `GET /stages`, `GET/POST /orders`, `PATCH /orders/{id}/stage`, `GET /reports`, `POST /reports/upload`, `POST /reports/{id}/annotations`, `GET /patients/{id}/context`
8. **Appointments & Consultations (`/appointments`)** — `GET /slots`, `GET /my`, `POST /book`, `POST /{id}/cancel`, `PATCH /{id}/reschedule`, `GET /{id}/consultation-room`, `POST /{id}/chat`
9. **Hospital Referrals (`/referrals`)** — `GET /`, `POST /`, `POST /{id}/patient-consent`, `POST /{id}/receive-review`
10. **Medication Adherence (`/medications`)** — `GET /my`, `GET /alerts/24h`, `POST /{id}/mark-received`, `POST /{id}/log-dose`, `GET /follow-ups/my`, `PATCH /follow-ups/{id}/reschedule`
11. **My Store Pharmacy (`/pharmacy`)** — `GET /stores`, `GET /catalog`, `POST/PATCH /inventory`, `GET/POST /stock-enquiries`, `POST /stock-enquiries/{id}/respond`, `GET/POST/PATCH /orders`
12. **MEDth AI (`/ai`)** — `POST /navigate` (EN/HI/BN non-diagnostic navigation + ER banner)
13. **Notifications (`/notifications`)** — `GET /`, `POST /{id}/read`, `POST /read-all`
14. **Admin & Developer Ops (`/ops/admin`, private)** — `GET /overview`, `GET /doctors`, `PATCH /doctors/{id}/verify`, `POST /hospitals`, `GET /pharmacies`, `PATCH /pharmacies/{id}/verify`, `GET /audit-logs`, `GET /retention-policies`
15. **ABDM Roadmap (`/abdm`)** — `GET /status`
