# AETHER — The Open Research Commons

AETHER is an interdisciplinary research commons: a place to publish observations, open investigations, discuss ideas, and attach supporting or counter-evidence.

## Included in this build
- Responsive, animated dark observatory interface with orbital motion, luminous accents, reduced-motion support, and mobile layouts.
- Researcher registration and sign-in.
- Public discovery with text search and discipline filters.
- Investigations, observations, evidence/counter-evidence, and discussion.
- A protected administrator control room for investigation visibility and deletion, researcher suspension/restoration, role assignment, reports, and an audit trail.
- CSRF protection, password hashing, secure session cookie settings, security headers, and a health endpoint.

## Run locally
1. Install Python 3.11 or newer.
2. Create a virtual environment and install requirements:
   `python -m venv .venv`
   `# Windows: .venv\\Scripts\\activate`
   `# macOS/Linux: source .venv/bin/activate`
   `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`. Export the variables in your terminal (Flask does not load .env automatically in this minimal deployment).
4. Run `python app.py`; open http://127.0.0.1:5000.

For local bootstrap, set ADMIN_USERNAME, ADMIN_EMAIL and ADMIN_PASSWORD before first start. The password must be at least 16 characters. If these variables are omitted, no administrator is created.

## Deploy
The repository includes a Render blueprint. Create a PostgreSQL database (for example a managed PostgreSQL provider), then set DATABASE_URL, SECRET_KEY, ADMIN_USERNAME, ADMIN_EMAIL and ADMIN_PASSWORD in the hosting dashboard. Set COOKIE_SECURE=true for HTTPS. Do not commit real credentials or .env files.

The initial root administrator is created once at database initialization from environment variables. The bootstrap is idempotent: an existing configured root account is not overwritten. If the configured username/email already belongs to a non-root account, startup stops rather than silently elevating it.

## Administrator safeguards
- The root Super Administrator cannot be suspended or demoted from the dashboard.
- Only the Super Administrator can grant or revoke administrator roles.
- Administrative actions are recorded in the audit trail.
- Destructive investigation deletion requires a browser confirmation.
- No public administrator registration exists.

## Important scope note
This is a working first release foundation, not a claim of peer review, institutional verification, or a finished scientific publishing workflow. Before opening the platform to a large public audience, add email verification, password reset, rate limiting, stronger abuse moderation, automated backups, database migrations, and independent security testing. Keep a tested backup before any destructive action.
