# Matrimonial Web App (Python Monorepo)

This repository contains a Python-first matrimonial platform scaffold with:

- FastAPI backend API in apps/api
- Streamlit web frontend in apps/web
- Shared domain models and matchmaking logic in packages/shared

## Architecture

- apps/api: Authentication, profiles, matchmaking, communication, safety, memberships, notifications, community, and admin APIs.
- apps/web: UI for onboarding, profile creation, search, recommendations, communication, and admin preview.
- packages/shared: Common Pydantic models and compatibility scoring utilities.

## Quick Start

1. Create virtual environments and install dependencies.

PowerShell (run from repository root):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r apps/api/requirements.txt
pip install -r apps/web/requirements.txt
```

2. Start MySQL and create the database.

```sql
CREATE DATABASE matrimonial_app;
```

3. Configure backend environment in apps/api/.env (or environment variables):

- DATABASE_URL=mysql+pymysql://<user>:<password>@localhost:3306/matrimonial_app
- JWT_SECRET_KEY=<strong-random-secret>
- JWT_EXPIRE_MINUTES=120

4. Run API.

```powershell
cd apps/api
uvicorn main:app --reload --port 8000
```

5. In another terminal, run web app.

```powershell
cd apps/web
streamlit run app.py --server.port 8501
```

6. Open apps:
- API docs: http://localhost:8000/docs
- Web app: http://localhost:8501

## Authentication Flow

- Sign up from the web app Authentication page using email or mobile and password.
- Click Login to receive JWT token authentication.
- Create profile from Onboarding page (protected endpoint with bearer token).
- Profile credentials and searchable profile fields are stored in MySQL.

## Feature Coverage in This Scaffold

The code includes MVP-level foundations for all major categories:

- Onboarding and registration with multiple signup methods and manager type.
- Rich profile schema (personal, family, education, lifestyle, astrology, media, preferences).
- Search and AI-style recommendation endpoint with compatibility scoring.
- Interest workflow and in-app messaging primitives.
- Trust and safety events (report/block) and verification badges.
- Membership plans and subscription endpoint.
- Notification feed and engagement events.
- Success stories and basic community content API.
- Admin dashboard with moderation and profile approval actions.

## Decisions to Finalize Early

These choices strongly affect downstream architecture and compliance:

1. Region and compliance baseline:
- GDPR, Indian DPDP, and any local KYC obligations.

2. Verification strategy:
- In-house verification vs third-party KYC vendors.

3. Matching approach:
- Rule-based weights only vs hybrid with ML personalization.

4. Monetization model:
- Subscription tiers, pay-per-contact, and assisted matchmaking workflows.

5. Safety posture:
- Moderation SLAs, abuse detection thresholds, and women-first controls.

6. Communication stack:
- Build in-app calling in-house (WebRTC) vs managed provider.

7. Data partitioning:
- Community/religion-specific filters and privacy defaults by market.

8. Admin operations:
- Manual review queues, escalation policy, and support tooling integration.

## Notes

- Current backend uses in-memory storage for fast iteration.
- Replace in-memory stores with PostgreSQL + Redis + object storage for production.
- Add JWT auth, OTP provider integration, and payment gateway before launch.
