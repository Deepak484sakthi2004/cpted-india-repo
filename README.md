# E-Learning Platform — Production Backend

A production-grade, async FastAPI backend with PostgreSQL, JWT auth, and pluggable payment gateways.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                         Internet                             │
└──────────────────────┬───────────────────────────────────────┘
                       │ HTTPS
                       ▼
┌──────────────────────────────────────────────────────────────┐
│                   Nginx (Reverse Proxy)                      │
│  - SSL termination        - Rate limiting (slowapi + nginx)  │
│  - Gzip compression       - Security headers                 │
└──────────────────────┬───────────────────────────────────────┘
                       │ Unix socket
                       ▼
┌──────────────────────────────────────────────────────────────┐
│         Gunicorn (Process Manager)                           │
│    UvicornWorker × N   (N = 2*CPU+1)                        │
└──────────────────────┬───────────────────────────────────────┘
                       │ async
                       ▼
┌──────────────────────────────────────────────────────────────┐
│                   FastAPI Application                        │
│                                                              │
│  Middleware Stack (applied in order):                        │
│    RequestLogging → CORS → TrustedHost → RateLimiter        │
│                                                              │
│  API Layer  /api/v1/                                        │
│    /auth        (signup, login, refresh, me)                │
│    /courses     (list, detail — public)                     │
│    /payments    (initiate, webhook)                         │
│    /student     (my courses, progress, mark complete)       │
│                                                              │
│  Service Layer                                               │
│    AuthService  CourseService  PaymentService               │
│                                                              │
│  Repository Layer                                            │
│    UserRepo  CourseRepo  PaymentRepo  ProgressRepo          │
│                                                              │
│  Payment Adapters (pluggable)                               │
│    RazorpayAdapter | StripeAdapter | (add more)             │
└──────────────────────┬───────────────────────────────────────┘
                       │ asyncpg
                       ▼
┌──────────────────────────────────────────────────────────────┐
│                   PostgreSQL 15                              │
│    Connection Pool: size=10, max_overflow=20                 │
│    Tables: users, courses, sections, lessons,               │
│            payments, purchases, progress (×2)               │
└──────────────────────────────────────────────────────────────┘
```

### User Flow

```
1. Visitor → GET /api/v1/courses          (browse courses, public)
2. Visitor → GET /api/v1/courses/{slug}   (course detail, public)
3. Visitor → POST /api/v1/payments/initiate → gets gateway order
4. Visitor completes payment in frontend SDK
5. Gateway → POST /api/v1/payments/webhook (signature verified)
   └─ Creates stub User (signup_allowed=True)
   └─ Creates Purchase record
   └─ Initialises UserCourseProgress
6. User → POST /api/v1/auth/signup        (completes registration)
7. User → POST /api/v1/auth/login         (gets JWT tokens)
8. User → GET  /api/v1/student/courses    (sees purchased courses)
9. User → GET  /api/v1/student/courses/{id}/progress
10. User → POST /api/v1/student/courses/{id}/lessons/complete
```

---

## Project Structure

```
elearning/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── auth.py           # /auth/* — signup, login, refresh
│   │       │   ├── courses_public.py # /courses/* — public browsing
│   │       │   ├── payments.py       # /payments/* — initiate + webhook
│   │       │   └── student.py        # /student/* — authenticated
│   │       └── router.py             # Aggregates all routers
│   ├── core/
│   │   ├── config.py     # Pydantic Settings — all env vars typed
│   │   ├── logging.py    # Structlog setup — JSON in prod
│   │   ├── security.py   # JWT encode/decode, bcrypt
│   │   └── exceptions.py # AppError hierarchy
│   ├── db/
│   │   ├── base.py       # DeclarativeBase
│   │   └── session.py    # Async engine, session factory, get_db()
│   ├── models/
│   │   └── all_models.py # All SQLAlchemy ORM models
│   ├── schemas/
│   │   └── schemas.py    # Pydantic v2 request/response schemas
│   ├── repositories/     # Data access — SQL lives here only
│   │   ├── base.py
│   │   ├── user_repository.py
│   │   ├── course_repository.py
│   │   ├── payment_repository.py
│   │   └── progress_repository.py
│   ├── services/         # Business logic — no SQL here
│   │   ├── auth_service.py
│   │   ├── course_service.py
│   │   ├── payment_service.py
│   │   └── payment/
│   │       └── base.py   # PaymentGateway ABC + Razorpay/Stripe adapters
│   ├── middleware/
│   │   ├── exception_handler.py  # Maps AppError → JSON
│   │   └── logging_middleware.py # Structured request logs
│   └── main.py           # App factory, lifespan, middleware registration
├── alembic/
│   ├── env.py            # Async Alembic config
│   └── versions/
│       └── 001_initial_schema.py
├── deploy/
│   ├── gunicorn.conf.py  # Gunicorn production config
│   ├── nginx/elearn.conf # Nginx reverse proxy config
│   ├── systemd/elearn.service
│   └── setup.sh          # Full server provisioning script
├── tests/
├── alembic.ini
├── requirements.txt
└── .env.example
```

---

## Local Development Setup

### 1. Prerequisites

```bash
# Ubuntu/Debian
sudo apt-get install python3.11 python3.11-venv postgresql postgresql-client

# macOS (Homebrew)
brew install python@3.11 postgresql@15
```

### 2. Clone and create virtualenv

```bash
git clone https://github.com/yourorg/elearning.git
cd elearning
python3.11 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. PostgreSQL setup

```bash
# Start PostgreSQL
sudo systemctl start postgresql   # Linux
brew services start postgresql@15 # macOS

# Create database and user
sudo -u postgres psql <<SQL
CREATE USER elearn_user WITH PASSWORD 'localdevpass';
CREATE DATABASE elearn_db OWNER elearn_user;
GRANT ALL PRIVILEGES ON DATABASE elearn_db TO elearn_user;
SQL
```

### 4. Configure environment

```bash
cp .env.example .env
# Edit .env — minimum required changes:
```

```ini
# .env (development)
APP_ENV=development
DEBUG=true
DATABASE_URL=postgresql+asyncpg://elearn_user:localdevpass@localhost:5432/elearn_db
JWT_ACCESS_SECRET=dev_secret_change_in_production_minimum_32_chars!!
JWT_REFRESH_SECRET=dev_refresh_secret_change_in_production_32chars!
PAYMENT_PROVIDER=razorpay
PAYMENT_KEY_ID=rzp_test_YOUR_KEY_ID
PAYMENT_KEY_SECRET=YOUR_TEST_SECRET
PAYMENT_WEBHOOK_SECRET=YOUR_WEBHOOK_SECRET
```

### 5. Run migrations

```bash
# Apply all migrations
alembic upgrade head

# Check current revision
alembic current

# Generate new migration after model changes
alembic revision --autogenerate -m "add_field_to_users"
```

### 6. Start the server

```bash
# Development (auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or production-like (multiple workers)
gunicorn -c deploy/gunicorn.conf.py app.main:app
```

### 7. Verify

```bash
curl http://localhost:8000/health
# {"status":"ok","version":"1.0.0","env":"development"}

# API docs (development only)
open http://localhost:8000/docs
```

---

## API Reference

### Auth

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/auth/signup` | None | Complete registration (requires prior purchase) |
| POST | `/api/v1/auth/login` | None | Get JWT tokens |
| POST | `/api/v1/auth/refresh` | None | Refresh access token |
| GET | `/api/v1/auth/me` | Bearer | Current user profile |

### Public

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/v1/courses` | None | List published courses |
| GET | `/api/v1/courses/{slug}` | Optional | Course detail + sections |

### Payments

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/payments/initiate` | None | Create payment order |
| POST | `/api/v1/payments/webhook` | Signature | Gateway webhook |

### Student (all require Bearer token)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/student/courses` | Purchased courses + progress |
| GET | `/api/v1/student/courses/{id}/progress` | Detailed lesson progress |
| POST | `/api/v1/student/courses/{id}/lessons/complete` | Mark lesson complete |

---

## Database Design Decisions

### UUID vs INT

| Table | PK Type | Reason |
|-------|---------|--------|
| users, courses | UUID | Exposed in URLs; prevents enumeration attacks |
| payments, purchases | UUID | External references (gateway IDs, webhooks) |
| user_lesson_progress | INT | High-volume junction; never exposed in URLs |
| user_course_progress | INT | Same as above |

### Progress Query Strategy

The naive approach (count lessons on every dashboard load) causes N+1 queries.

Our approach:
1. `user_course_progress` stores **denormalised** `completion_pct` and `completed_lessons`
2. Dashboard queries: `O(1)` — just read the aggregate row
3. After `mark_lesson_complete`: one SQL `COUNT` updates the aggregate
4. Course detail view: 3 total queries (course+sections, all lesson progress, aggregate)

```sql
-- Dashboard: single query, no joins needed
SELECT * FROM user_course_progress WHERE user_id = $1;

-- Progress detail: 3 queries via SQLAlchemy selectinload
-- Query 1: course + sections + lessons (selectinload = 2 queries)
-- Query 2: all lesson progress for this course
-- Zero Python-side counting — DB does the COUNT
```

---

## Authentication Flow

```
POST /auth/signup
  └─ Check stub user exists (created by webhook)
  └─ Check signup_allowed = True
  └─ Set password, clear signup_allowed flag
  └─ Return access + refresh tokens

POST /auth/login
  └─ Load user by email
  └─ Verify bcrypt password
  └─ Return access (1hr) + refresh (30d) tokens

POST /auth/refresh
  └─ Decode refresh token (separate secret)
  └─ Load user, verify active
  └─ Issue new token pair

Protected endpoints:
  Authorization: Bearer <access_token>
  └─ HTTPBearer extracts token
  └─ decode_access_token() verifies signature + expiry
  └─ Load user from DB on every request (cached via selectinload)
```

**Why two secrets?** If the access secret leaks, refresh tokens are still safe. Attacker can't create long-lived sessions.

---

## Payment Integration

### Adding a New Provider

1. Implement `PaymentGateway` abstract class in `app/services/payment/base.py`
2. Register in `_ADAPTERS` dict
3. Set `PAYMENT_PROVIDER=yourprovider` in `.env`

```python
class MyGatewayAdapter(PaymentGateway):
    async def create_order(self, amount, currency, receipt, notes) -> GatewayOrderResult: ...
    def verify_webhook(self, raw_body, headers) -> WebhookResult: ...
    def get_public_key(self) -> str: ...

_ADAPTERS["mygateway"] = MyGatewayAdapter
```

### Webhook Idempotency

```
Webhook arrives
  ├─ Verify signature → reject if invalid
  ├─ Parse gateway_payment_id
  ├─ SELECT payment WHERE gateway_payment_id = $1
  │     ├─ Found + status=success → return "already_processed" (idempotent)
  │     └─ Not found → process
  │           ├─ UPDATE payment SET status='success'
  │           ├─ INSERT user (if not exists)
  │           ├─ INSERT purchase (unique constraint prevents duplicates)
  │           └─ INSERT user_course_progress
  └─ Always return 200 (prevents gateway retry storm)
```

---

## Production Deployment

### Single Server (Linux)

```bash
# 1. Provision server (Ubuntu 22.04 recommended)
# Set DOMAIN and DB_PASS environment variables
export DOMAIN=yourdomain.com
export DB_PASS=your_secure_password

# 2. Run setup script as root
scp -r . root@your-server:/tmp/elearn
ssh root@your-server "cd /tmp/elearn && bash deploy/setup.sh"

# 3. Update payment keys in /opt/elearn/.env
# 4. Reload app: systemctl reload elearn
```

### Operations

```bash
# View live logs
journalctl -u elearn -f

# Reload without downtime (Gunicorn handles SIGHUP)
systemctl reload elearn

# Full restart
systemctl restart elearn

# Database migration (zero-downtime for additive changes)
cd /opt/elearn
source venv/bin/activate
alembic upgrade head
systemctl reload elearn

# Check status
systemctl status elearn nginx postgresql
```

---

## Scaling Path

### Phase 1 (current): Single server
- PostgreSQL on same machine
- Gunicorn + Uvicorn workers
- Nginx reverse proxy
- Handles ~500 concurrent users

### Phase 2: Vertical scale
- Move PostgreSQL to dedicated server (change `DATABASE_URL`)
- Increase `WORKERS` and `DATABASE_POOL_SIZE`
- Add PostgreSQL read replica for progress queries

### Phase 3: Add caching
- Redis for JWT blacklist (token revocation)
- Redis for course listing cache (invalidate on publish)
- slowapi Redis backend for distributed rate limiting

### Phase 4: Horizontal scale
- Multiple app servers behind load balancer
- All state in PostgreSQL (stateless app servers)
- Session-less auth (JWT) makes this trivial

### Phase 5: Async workers
- Payment webhook processing → Celery/ARQ worker
- Email notifications (purchase confirmation, progress milestones)
- Progress recalculation → async task

### Phase 6: CDN for video
- Upload videos to S3/Cloudflare R2
- Generate signed URLs per user/lesson (expire in 2 hours)
- CloudFront/BunnyCDN for global delivery
- Update `content_url` to use S3 key, generate signed URL at serve time

### Phase 7: Microservices (if needed)
- Split only if team/scale requires it
- Natural boundaries: Auth, Catalog, Payments, Progress
- Each service owns its tables
- gRPC or event bus (Kafka) for cross-service communication