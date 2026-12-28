# MEDth — Unified, Privacy-First, Multilingual Healthcare Ecosystem

> **"One Connected Healthcare Ecosystem. Complete Control Over Your Health Data."**  
> Built from **MEDth Unified Product Blueprint v2.2**.

MEDth connects **Hospitals** (strictly tenant-isolated), **Doctors** (verified presence & diagnostic workspace), **Patients** (central custodian-owned Health Vault & granular consent ledger), and **Pharmacies** (`My Store` with privacy-preserving routing & backend Rx verification) inside a single modular monolithic architecture.

---

## Tech Stack
- **Frontend:** React 18 · TypeScript · Vite · Tailwind CSS · TanStack Query · React Router · Recharts · Lucide Icons · EN/HI/BN i18n (Inter + Noto Sans Devanagari + Noto Sans Bengali)
- **Backend:** Python · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · PyJWT · Cryptography (Fernet dev envelope / AES-256 KMS-ready) · Alembic
- **Database:** PostgreSQL 16 with **Row-Level Security (RLS)** (`infra/postgres/001_rls_init.sql` & `002_rls_policies.sql`) + zero-Docker **SQLite local dev mode**
- **Supporting:** Redis · Celery · S3/MinIO-compatible encrypted object storage · Docker Compose · Nginx

---

## Quick Start

### Option 1: Docker Compose (Full Stack: PostgreSQL + RLS + Redis + MinIO + FastAPI + React)
```bash
docker compose up --build
```
- **Frontend:** `http://localhost:8080`
- **Backend API & Swagger Docs:** `http://localhost:8000/docs`
- **MinIO Console:** `http://localhost:9001`

### Option 2: Local Development (Zero-Docker SQLite Backend)
```bash
cd backend
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Run the automated backend QA test suite:
```bash
cd backend
.\.venv\Scripts\pytest.exe -v tests/test_medth.py
```
Frontend (requires Node.js 20+):
```bash
cd frontend
npm install
npm run dev
```

---

## Synthetic Demo Accounts (Local Development Only)

| Portal | Route | Username | Password | Scope |
|---|---|---|---|---|
| **Hospital A Admin** | `/auth/hospital` | `hospital.a` | `Medth@123` | Apollo East Multispeciality (Tenant A) |
| **Hospital B Admin** | `/auth/hospital` | `hospital.b` | `Medth@123` | Beacon Heart & Neuro (Tenant B — isolated) |
| **Doctor** | `/auth/doctor` | `dr.arjun` | `Medth@123` | Cardiology (`MED-DR-A104C`) |
| **Doctor** | `/auth/doctor` | `dr.meera` | `Medth@123` | Neurology (`MED-DR-B209F`) |
| **Patient** | `/auth/patient` | `patient.demo` | `Medth@123` | Riya Dasgupta (`MED-PT-908412`) |
| **Pharmacist** | `/auth/pharmacy` | `pharmacy.demo` | `Medth@123` | MEDth Care Pharmacy — Salt Lake |
| **Platform Admin** *(hidden)* | `/auth/admin` | `platform.admin` | `Admin@Medth2026` | Verification & onboarding |
| **Developer Ops** *(hidden)* | `/auth/admin` | `dev.ops` | `DevOps@Medth2026` | Infrastructure & audit inspection |

---

## Key Documentation
- [`DEVELOPMENT_STATUS.md`](./DEVELOPMENT_STATUS.md) — Completed features, mock adapters, known limitations & testing status
- [`docs/API.md`](./docs/API.md) — REST API modules & endpoints
- [`docs/DATABASE.md`](./docs/DATABASE.md) — 38-entity relational schema & PostgreSQL RLS policy matrix
- [`docs/DEPLOYMENT.md`](./docs/DEPLOYMENT.md) — Production security, TLS 1.3, VPN/mTLS & ABDM roadmap guide
