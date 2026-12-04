# TicketHub — Ticket Sales and Event Booking System

A multi-role ticket sales, event booking, point-of-sale, QR check-in, and organizer payout platform built with **Django 5.1**, **Django REST Framework**, **PostgreSQL 16**, **React 18 + TypeScript + Tailwind CSS**, and **Docker Compose**.

---

## Table of Contents

1. [Technology Stack](#technology-stack)
2. [Architecture & Repository Layout](#architecture--repository-layout)
3. [Database Design & ERD](#database-design--erd)
4. [Concurrency Control & Safety Nets](#concurrency-control--safety-nets)
5. [Online vs Point-of-Sale (POS) Sales](#online-vs-point-of-sale-sales)
6. [Ledger & Balance Formula](#ledger--balance-formula)
7. [Getting Started (Docker Compose)](#getting-started-docker-compose)
8. [Demo Credentials](#demo-credentials)
9. [API Overview](#api-overview)
10. [Assumptions, Incomplete Features & Known Limitations](#assumptions-incomplete-features--known-limitations)
11. [Optional Features Not Implemented](#optional-features-not-implemented)

---

## Technology Stack

- **Language & Runtime:** Python 3.12 (Backend), TypeScript 5.6 / Node 20 (Frontend)
- **Backend Framework:** Django 5.1.4, Django REST Framework 3.15.2
- **Frontend Stack:** React 18, React Router 6, Tailwind CSS 3, Vite 6 (Nginx in production)
- **Authentication:** `djangorestframework-simplejwt` 5.4.0 (JWT Bearer + refresh rotation + token blacklist)
- **Filtering & Docs:** `django-filter` 24.3, `drf-spectacular` 0.28.0 (OpenAPI 3 + Swagger UI)
- **Database:** PostgreSQL 16 (`psycopg[binary]` 3.2.3)
- **Media, QR & PDF:** `Pillow` 11.0.0, `qrcode` 8.0, `reportlab` 4.2.5
- **Testing:** `pytest` 8.3.4, `pytest-django` 4.9.0, `pytest-cov` 6.0.0 (Backend); `vitest`, `@testing-library/react`, `@testing-library/user-event` (Frontend)
- **Infrastructure:** Docker, Docker Compose, Gunicorn 23.0.0, Nginx 1.27

---

## Architecture & Repository Layout

```text
.
├── docker-compose.yml              # PostgreSQL 16, Django backend, React/Nginx frontend
├── .env.example                    # Environment variable template (no secrets committed)
├── .gitattributes                  # Forces LF line endings on *.sh for Linux containers
├── .gitignore
├── README.md
├── frontend/                       # React 18 + strict TypeScript + Tailwind CSS client
│   ├── Dockerfile                  # Multi-stage Node 20 build -> Nginx 1.27 (port 5173)
│   ├── nginx.conf                  # SPA fallback routing & static asset caching
│   ├── tailwind.config.ts          # Stitch design tokens (colors, spacing, fonts)
│   └── src/
│       ├── lib/                    # Fetch API client with JWT refresh & formatting
│       ├── contexts/               # AuthContext + role routing
│       ├── components/             # AppShell sidebar, TicketCard, UI primitives
│       ├── pages/                  # Public, Attendee, Organizer, Admin, POS, Scanner
│       └── test/                   # Vitest + React Testing Library automated suite
└── backend/
    ├── Dockerfile                  # python:3.12-slim running as non-root appuser
    ├── entrypoint.sh               # DB wait loop -> migrate -> collectstatic -> gunicorn
    ├── requirements.txt            # Pinned dependencies
    ├── pytest.ini
    ├── manage.py
    ├── config/
    │   ├── settings.py             # Env-driven Django/DRF/JWT/CORS/OpenAPI settings
    │   ├── urls.py                 # Root URL routing (/admin/, /api/, /api/schema/, /api/docs/)
    │   ├── wsgi.py
    │   └── asgi.py
    ├── apps/
    │   ├── common/                 # Exception envelope, Decimal money helpers, pagination, RBAC permissions, /api/health/, seed_demo_data
    │   ├── accounts/               # Custom email User, OrganizerProfile, auth/login/logout/refresh, admin approval
    │   ├── events/                 # Event & TicketType models, availability annotations, publish/cancel lifecycle
    │   ├── bookings/               # Booking, BookingItem, Payment, inventory locking, simulated payment, expiry command
    │   ├── tickets/                # Electronic Ticket, CheckIn, QR PNG & PDF generation, atomic validation
    │   ├── staff/                  # POSAccount, ScannerAccount, assignments, POS cash sales, organizer event stats
    │   ├── finance/                # PlatformSettings, PayoutAccount, PayoutRequest, append-only FinancialTransaction ledger
    │   └── dashboard/              # Role-specific SQL-aggregated /api/dashboard/ queries
    └── tests/                      # Unit, integration, N+1 query, and PostgreSQL concurrency test suites
```

**Design Principles:**
- **Thin Views, Service Layer:** Business logic, `transaction.atomic()` boundaries, and `select_for_update()` row locks live in `apps/*/services.py`.
- **Server-Side Authority:** Totals, fees, availability, payment statuses, and balances are always computed on the backend from stored database records using `Decimal` (`ROUND_HALF_UP`).
- **Strict Scoping & Consistent Errors:** Querysets are scoped by user role/ownership (returning `404` for out-of-scope IDs and `403` for role violations). All errors use:
  ```json
  {
    "error": {
      "code": "STRING_CODE",
      "message": "Human readable message",
      "details": {}
    }
  }
  ```

---

## Database Design & ERD

### Core Entities
- `User` (`accounts_user`): Email-authenticated user with role (`ADMIN`, `ORGANIZER`, `ATTENDEE`, `POS`, `SCANNER`).
- `OrganizerProfile` (`accounts_organizer_profile`): `1:1` with `User`; tracks admin approval (`PENDING`, `APPROVED`, `REJECTED`).
- `Event` (`events_event`): Owned by `OrganizerProfile` (`PROTECT`); lifecycle `DRAFT` -> `PUBLISHED` -> `CANCELLED`.
- `TicketType` (`events_ticket_type`): Ticket tiers per `Event` (`price`, `total_quantity`, `sold_quantity`, `sale_start`, `sale_end`, `max_per_purchase`).
- `Booking` (`bookings_booking`): Order header (`ONLINE` or `POS`, `PENDING`/`CONFIRMED`/`FAILED`/`CANCELLED`, `total_amount`).
- `BookingItem` (`bookings_booking_item`): Line items snapshotting `unit_price` at purchase time (`PROTECT` on `TicketType`).
- `Payment` (`bookings_payment`): `SIMULATED_ONLINE` or `CASH` payment attempts (`INITIATED`, `SUCCESS`, `FAILED`).
- `Ticket` (`tickets_ticket`): Issued per ticket unit upon confirmation (`ticket_number`, random `qr_token`, `VALID`/`USED`/`CANCELLED`).
- `CheckIn` (`tickets_check_in`): `1:1` with `Ticket` (`PROTECT`), recording `scanner` and `checked_in_at`.
- `POSAccount` / `ScannerAccount` (`staff_pos_account`, `staff_scanner_account`) & `POSAssignment` / `ScannerAssignment`: Organizer staff accounts and per-event assignments.
- `PlatformSettings` (`finance_platform_settings`): Singleton (`id=1`) holding `fee_percent`.
- `PayoutAccount` (`finance_payout_account`): Organizer bank or mobile-money destination.
- `PayoutRequest` (`finance_payout_request`): Payout withdrawal requests (`PENDING`, `APPROVED`, `REJECTED`).
- `FinancialTransaction` (`finance_financial_transaction`): Append-only financial ledger (`SALE`, `PLATFORM_FEE`, `PAYOUT`).

### Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o| OrganizerProfile : "has profile"
    User ||--o| POSAccount : "is POS staff"
    User ||--o| ScannerAccount : "is scanner staff"
    OrganizerProfile ||--o{ Event : "owns"
    OrganizerProfile ||--o{ POSAccount : "manages"
    OrganizerProfile ||--o{ ScannerAccount : "manages"
    OrganizerProfile ||--o{ PayoutAccount : "registers"
    OrganizerProfile ||--o{ PayoutRequest : "submits"
    OrganizerProfile ||--o{ FinancialTransaction : "ledger"

    Event ||--o{ TicketType : "offers"
    Event ||--o{ Booking : "receives"
    Event ||--o{ Ticket : "denormalized"
    Event ||--o{ CheckIn : "tracks"
    Event ||--o{ POSAssignment : "assigned POS"
    Event ||--o{ ScannerAssignment : "assigned scanners"

    POSAccount ||--o{ POSAssignment : "has"
    ScannerAccount ||--o{ ScannerAssignment : "has"

    User ||--o{ Booking : "places (attendee or pos_user)"
    Booking ||--o{ BookingItem : "contains"
    TicketType ||--o{ BookingItem : "booked as"
    Booking ||--o{ Payment : "paid via"
    BookingItem ||--o{ Ticket : "issues"
    Ticket ||--o| CheckIn : "checked in once"

    PayoutAccount ||--o{ PayoutRequest : "receives"
    PayoutRequest ||--o{ FinancialTransaction : "payout entry"
    Booking ||--o{ FinancialTransaction : "sale/fee entries"
```

### Key Database Constraints & Indexes
- **Integrity Constraints:**
  - `TicketType`: `price >= 0`, `total_quantity > 0`, `0 <= sold_quantity <= total_quantity`, `sale_end > sale_start`, `1 <= max_per_purchase <= total_quantity`, unique `(event, name)`.
  - `Booking`: `ONLINE` requires `attendee` and `pos_user IS NULL`; `POS` requires `pos_user IS NOT NULL`.
  - `Payment`: Partial `UniqueConstraint` allowing at most **one `SUCCESS`** payment and at most **one `INITIATED`** payment per booking.
  - `CheckIn`: `OneToOneField` on `Ticket` guarantees at most one check-in per ticket at the DB level.
  - `FinancialTransaction`: Partial `UniqueConstraint`s allowing at most one `SALE` per booking, one `PLATFORM_FEE` per booking, and one `PAYOUT` per `payout_request`; `save()`/`delete()` overrides block updates and deletions.
  - `PlatformSettings`: `CheckConstraint(id=1)` enforces singleton row; `0 <= fee_percent <= 100`.
- **Performance Indexes:**
  - `Event(status, starts_at)`, `Event(category)`, `Event(organizer)`, `Event(title)`
  - `Booking(attendee, created_at)`, `Booking(event, channel)`, `Booking(status)`
  - `Ticket(qr_token)`, `Ticket(ticket_number)`, `Ticket(event, status)`
  - `CheckIn(event, checked_in_at)`
  - `PayoutRequest(organizer, status)`, `PayoutRequest(status, requested_at)`
  - `FinancialTransaction(organizer, type)`, `FinancialTransaction(organizer, created_at)`, `FinancialTransaction(event)`

---

## Concurrency Control & Safety Nets

Every critical state mutation runs inside `transaction.atomic()` using PostgreSQL row-level locks (`SELECT ... FOR UPDATE`), backed by database constraints:

1. **Ticket Inventory (Online + POS Shared):**
   - `reserve_inventory_and_prepare_items` locks involved `TicketType` rows in **ascending `id` order** (`select_for_update().order_by("id")`) to prevent deadlocks across multi-tier orders and simultaneous online/POS purchases.
   - `sold_quantity <= total_quantity` `CheckConstraint` acts as a DB-level safety net.
2. **Idempotent Payment Processing:**
   - `simulate_payment` locks both `Payment` and `Booking` with `select_for_update()`. Already `SUCCESS` or `FAILED` payments return idempotently (`code: PAYMENT_ALREADY_PROCESSED`) without duplicating tickets, releasing inventory twice, or rewriting ledger rows.
   - Partial `UniqueConstraint` on `Payment(booking)` where `status="SUCCESS"` prevents duplicate confirmations.
3. **Single Ticket Check-In:**
   - `validate_and_checkin_ticket` locks the `Ticket` row with `select_for_update()`, checks `status != USED`, creates `CheckIn`, and handles `IntegrityError` defensively on `CheckIn.ticket` (`OneToOneField`) by returning `409 ALREADY_USED`.
4. **Payout Submissions & Approvals:**
   - `submit_payout_request` locks `OrganizerProfile` (`select_for_update()`) to serialize balance checks across concurrent payout submissions by the same organizer.
   - `approve_payout_request` and `reject_payout_request` lock `OrganizerProfile` **first** and then `PayoutRequest` (consistent lock ordering avoids deadlocks), verify `status == PENDING` (`409 ALREADY_PROCESSED` otherwise), and partial `UniqueConstraint` on `FinancialTransaction(payout_request)` where `type="PAYOUT"` prevents duplicate payouts.

---

## Online vs Point-of-Sale (POS) Sales

| Aspect | Online Sale | Point-of-Sale (POS) Sale |
|---|---|---|
| Endpoint | `POST /api/bookings/` -> `/payments/` -> `/simulate/` | `POST /api/pos/sales/` |
| Actor & Auth | `ATTENDEE` (`booking.attendee`) | Active `POS` user assigned via `POSAssignment` (`booking.pos_user`) |
| `Booking.channel` | `ONLINE` | `POS` |
| `Payment.method` | `SIMULATED_ONLINE` | `CASH` |
| Lifecycle | `PENDING` -> `CONFIRMED` or `FAILED` | Immediate `CONFIRMED` + `SUCCESS` |
| Ledger `channel` | `ONLINE` | `POS` |

Cash sales are never recorded as online payments.

---

## Ledger & Balance Formula

Financial totals and balances are **never** stored as mutable balance columns. They are aggregated dynamically from the append-only `FinancialTransaction` ledger and `PayoutRequest` table:

$$\text{gross\_revenue} = \sum \text{FinancialTransaction.amount} \quad (\text{type} = \text{SALE})$$
$$\text{platform\_fees} = \sum \text{FinancialTransaction.amount} \quad (\text{type} = \text{PLATFORM\_FEE})$$
$$\text{net\_income} = \text{gross\_revenue} - \text{platform\_fees}$$
$$\text{approved\_payouts} = \sum \text{FinancialTransaction.amount} \quad (\text{type} = \text{PAYOUT})$$
$$\text{pending\_payouts} = \sum \text{PayoutRequest.amount} \quad (\text{status} = \text{PENDING})$$
$$\text{available\_balance} = \text{net\_income} - \text{approved\_payouts} - \text{pending\_payouts}$$

- **Pending requests** reserve funds via `pending_payouts` without writing a ledger row.
- **Approved requests** transition to `APPROVED` and append one `PAYOUT` ledger row.
- **Rejected requests** transition to `REJECTED`, automatically freeing `pending_payouts` without altering the ledger.
- **Platform fee updates** (`PATCH /api/admin/platform-settings/`) apply to **future sales only**; historical `PLATFORM_FEE` rows remain immutable.

---

## Getting Started (Docker Compose)

### 1. Clone the repository
```bash
git clone https://github.com/Dejen4971/TicketHub.git
cd TicketHub
```

### 2. Configure environment variables
```bash
cp .env.example .env
```
Update `SECRET_KEY` and `POSTGRES_PASSWORD` in `.env` before running in production.

### 3. Start the application with Docker Compose
```bash
docker compose up --build -d
```

### 4. Database migrations
Migrations run automatically on container startup in `backend/entrypoint.sh` (`python manage.py migrate --noinput`).  
To run migrations manually:
```bash
docker compose exec backend python manage.py migrate
```

### 5. Create an administrator account
`createsuperuser` automatically assigns `role=ADMIN`:
```bash
docker compose exec backend python manage.py createsuperuser
```

### 6. Load sample demo data (idempotent)
```bash
docker compose exec backend python manage.py seed_demo_data
```

### 7. Run automated tests

**Backend (against PostgreSQL):**
```bash
docker compose run --rm backend pytest -q
```
With coverage report:
```bash
docker compose run --rm backend pytest --cov=apps --cov-report=term-missing -q
```

**Frontend (Vitest + TypeScript check):**
```bash
cd frontend
npm test
npm run lint
npm run build
```

### 8. Access the application, API documentation, and services
- **Frontend Web App:** `http://localhost:5173/`
- **Health check:** `http://localhost:8000/api/health/`
- **Swagger UI:** `http://localhost:8000/api/docs/`
- **OpenAPI Schema:** `http://localhost:8000/api/schema/`
- **Django Admin:** `http://localhost:8000/admin/`

---

## Demo Credentials

Seeded by `python manage.py seed_demo_data` (password for **all** demo accounts: `DemoPass123!`):

| Role | Email | Notes |
|---|---|---|
| Admin | `admin@tickethub.test` | Full platform administration |
| Organizer (Approved) | `organizer1@tickethub.test` | Addis Live Events (published + cancelled events, payouts) |
| Organizer (Approved) | `organizer2@tickethub.test` | Ethio Tech & Culture (published + draft events) |
| Organizer (Pending) | `organizer.pending@tickethub.test` | Horizon Festivals (awaiting approval; blocked with `403 ORGANIZER_NOT_APPROVED`) |
| Attendee | `attendee1@tickethub.test` | Confirmed bookings & electronic tickets |
| Attendee | `attendee2@tickethub.test` | Confirmed & failed bookings |
| Attendee | `attendee3@tickethub.test` | Confirmed & pending bookings |
| Point of Sale (POS) | `pos1@tickethub.test` | Assigned to Organizer 1 events |
| Point of Sale (POS) | `pos2@tickethub.test` | Assigned to Organizer 2 event |
| Scanner | `scanner1@tickethub.test` | Assigned to Organizer 1 events |
| Scanner | `scanner2@tickethub.test` | Assigned to Organizer 2 event |

---

## API Overview

### Required Endpoints (Specification Section 5)

| Method | Endpoint | Access / Role | Purpose |
|---|---|---|---|
| `POST` | `/api/auth/register/` | Public (throttled) | Register an attendee (`role=ATTENDEE` forced) |
| `POST` | `/api/auth/login/` | Public (throttled) | Authenticate and obtain JWT access/refresh + user |
| `GET` | `/api/auth/me/` | Authenticated | Retrieve current user profile |
| `GET` | `/api/events/` | Public / Scoped | List published events (or `?scope=mine` for organizer, all for admin) |
| `POST` | `/api/events/` | Approved Organizer | Create draft event |
| `GET` | `/api/events/{id}/` | Public (Published) / Owner / Admin | Retrieve event details & ticket types |
| `PATCH` | `/api/events/{id}/` | Owning Approved Organizer | Update event |
| `POST` | `/api/events/{id}/publish/` | Owning Approved Organizer | Publish draft event (requires >= 1 ticket type) |
| `POST` | `/api/events/{id}/cancel/` | Owning Approved Organizer | Cancel event |
| `GET` | `/api/events/{id}/ticket-types/` | Public (Published) / Owner / Admin | List ticket types with sold/remaining/sale status |
| `POST` | `/api/bookings/` | Attendee | Create `PENDING` online booking & reserve inventory |
| `GET` | `/api/bookings/` | Attendee / Organizer / Admin | List scoped bookings |
| `GET` | `/api/bookings/{id}/` | Attendee (own) / Organizer (own events) / Admin | Retrieve booking details, payments, and tickets |
| `POST` | `/api/bookings/{id}/payments/` | Owning Attendee | Initiate simulated online payment |
| `POST` | `/api/payments/{id}/simulate/` | Owning Attendee | Simulate `"success"` or `"failure"` (idempotent) |
| `POST` | `/api/pos/sales/` | Assigned Active POS | Record POS cash sale & issue tickets immediately |
| `GET` | `/api/pos/sales/` | POS (own) / Organizer (own events) / Admin | List scoped POS sales |
| `GET` | `/api/tickets/` | Attendee / POS / Organizer / Admin | List scoped electronic tickets |
| `POST` | `/api/tickets/validate/` | Assigned Active Scanner | Validate QR token / ticket number & record check-in |
| `GET` | `/api/organizer/balance/` | Approved Organizer | Retrieve ledger-computed balance summary |
| `GET` | `/api/organizer/payouts/` | Approved Organizer | List own payout requests |
| `POST` | `/api/organizer/payouts/` | Approved Organizer | Submit payout request |
| `GET` | `/api/admin/payouts/` | Admin | List and filter all payout requests |
| `POST` | `/api/admin/payouts/{id}/approve/` | Admin | Approve payout & append `PAYOUT` ledger row |
| `POST` | `/api/admin/payouts/{id}/reject/` | Admin | Reject payout (frees pending amount) |
| `GET` | `/api/dashboard/` | Authenticated (Approved Org if Organizer) | Retrieve role-specific aggregated dashboard |

### Additional Endpoints

| Method | Endpoint | Access / Role | Purpose |
|---|---|---|---|
| `GET` | `/api/health/` | Public | Health check (verifies PostgreSQL connectivity) |
| `GET` | `/api/schema/` | Public | OpenAPI 3.0 JSON/YAML schema |
| `GET` | `/api/docs/` | Public | Swagger UI documentation |
| `POST` | `/api/auth/organizer/register/` | Public (throttled) | Register organizer (`PENDING` approval) |
| `POST` | `/api/auth/logout/` | Authenticated | Blacklist JWT refresh token |
| `POST` | `/api/auth/token/refresh/` | Public | Refresh access token |
| `PATCH` | `/api/auth/me/` | Authenticated | Update `full_name` and `phone` |
| `POST` | `/api/auth/change-password/` | Authenticated | Change password (requires current password) |
| `GET`, `PATCH` | `/api/organizer/profile/` | Approved Organizer | View/update organizer business profile |
| `GET` | `/api/organizer/events/` | Approved Organizer | List all own events (all statuses) |
| `GET` | `/api/organizer/events/{id}/stats/` | Owning Approved Organizer | Channel sales & check-in stats |
| `POST` | `/api/events/{id}/ticket-types/` | Owning Approved Organizer | Create ticket type |
| `PATCH`, `DELETE` | `/api/events/{id}/ticket-types/{ticket_type_id}/` | Owning Approved Organizer | Update ticket type or delete if 0 sold |
| `GET`, `POST` | `/api/organizer/pos-accounts/` | Approved Organizer | List/create POS staff accounts |
| `GET`, `PATCH` | `/api/organizer/pos-accounts/{id}/` | Owning Approved Organizer | View/update/deactivate POS account |
| `PUT` | `/api/organizer/pos-accounts/{id}/events/` | Owning Approved Organizer | Assign events to POS account |
| `GET`, `POST` | `/api/organizer/scanner-accounts/` | Approved Organizer | List/create scanner staff accounts |
| `GET`, `PATCH` | `/api/organizer/scanner-accounts/{id}/` | Owning Approved Organizer | View/update/deactivate scanner account |
| `PUT` | `/api/organizer/scanner-accounts/{id}/events/` | Owning Approved Organizer | Assign events to scanner account |
| `GET`, `POST` | `/api/organizer/payout-accounts/` | Approved Organizer | List/create payout accounts |
| `GET`, `PATCH`, `DELETE` | `/api/organizer/payout-accounts/{id}/` | Owning Approved Organizer | Manage unused payout account |
| `GET` | `/api/organizer/transactions/` | Approved Organizer | List own append-only ledger rows |
| `GET` | `/api/pos/events/` | Active POS | List assigned published events with prices |
| `GET` | `/api/tickets/{id}/` | Scoped Owner / Organizer / Admin | Retrieve single ticket |
| `GET` | `/api/tickets/{id}/qr/` | Scoped Owner / Organizer / Admin | Download PNG QR code (encodes `qr_token` only) |
| `GET` | `/api/tickets/{id}/download/` | Scoped Owner / Organizer / Admin | Download electronic ticket PDF |
| `GET` | `/api/scanner/events/` | Active Scanner | List assigned events (no financial data) |
| `GET` | `/api/scanner/events/{id}/attendance/` | Assigned Scanner / Owner / Admin | View check-in records & attendance counts |
| `GET` | `/api/admin/organizers/` | Admin | List/filter organizer profiles |
| `POST` | `/api/admin/organizers/{id}/approve/` | Admin | Approve organizer |
| `POST` | `/api/admin/organizers/{id}/reject/` | Admin | Reject organizer with optional note |
| `GET` | `/api/admin/users/` | Admin | List/filter platform users |
| `PATCH` | `/api/admin/users/{id}/` | Admin | Activate/deactivate user account |
| `GET` | `/api/admin/events/` | Admin | List all events across platform |
| `GET` | `/api/admin/transactions/` | Admin | List all ledger transactions |
| `GET` | `/api/admin/organizers/{id}/balance/` | Admin | View balance for any organizer |
| `GET`, `PATCH` | `/api/admin/platform-settings/` | Admin | View/update global `fee_percent` |

---

## Frontend Architecture & Requirement Audit

### Data Flow, Authority & Security Decisions
- **HTTP Client & Single-Flight Refresh (`frontend/src/lib/apiClient.ts`):** All calls attach `Authorization: Bearer <access>` via `apiRequest<T>` (and `apiFetchBlob` for authenticated QR PNG / PDF binary downloads). A `401 Unauthorized` triggers a single shared `POST /api/auth/token/refresh/` request (`refreshPromise`) so concurrent calls do not trigger duplicate token rotations; failed refreshes clear stored tokens cleanly.
- **Error Envelope Normalization (`ApiClientError`, `extractFieldErrors`):** Server responses shaped as `{"error": {"code", "message", "details"}}` are parsed into typed `ApiClientError` instances and surfaced consistently across forms, modals, and `ErrorBoundary` / `ForbiddenPage` (403) / `NotFoundPage` (404).
- **Server-Side Authority:** Pre-checkout UI summaries (`EventDetailPage`, `POSSellPage`) compute **integer-cent (`bigint`) estimates** via `toCents`/`formatCents` (`frontend/src/lib/format.ts`, zero floating-point arithmetic) labeled `"Estimated"`. Bookings (`POST /api/bookings/`) and POS sales (`POST /api/pos/sales/`) transmit only `event_id` and `{ ticket_type_id, quantity }`—never totals or unit prices. Availability, fees, organizer balances, and scan results are always read from the backend.
- **Role Guards vs. Backend Enforcement:** `ProtectedRoute` and `RoleRoute` (`frontend/src/App.tsx`) control client navigation (`403 — Access Forbidden` on role mismatch); Django enforces all object-level and role permissions server-side.
- **Token Storage Trade-Off:** JWT `access` and `refresh` tokens are stored in `localStorage` (`tickethub_access_token`, `tickethub_refresh_token`) so sessions survive page reloads across routes/tabs. Trade-off: `localStorage` is readable by injected scripts if an XSS vulnerability occurred, so no user passwords or secrets are ever logged, and `logout` blacklists the refresh token via `POST /api/auth/logout/`.
- **Build-Time Environment (`VITE_API_URL`):** Vite bakes `VITE_API_URL` (default `http://localhost:8000/api`) into the Nginx static bundle at image build time (`docker-compose.yml` build arg), because the browser communicates directly with the host-mapped backend port.

### Requirement & Route Audit Matrix (PDF Sections 2–6)

| Requirement / Screen | Route(s) | Implementation File |
|---|---|---|
| Public Event Discovery & Search | `/events`, `/events/:id` | `frontend/src/pages/public/{EventsListPage,EventDetailPage}.tsx` |
| Auth, Registration & Profile (incl. Organizer Profile) | `/login`, `/register`, `/register-organizer`, `/profile` | `frontend/src/pages/auth/*.tsx` |
| Online Booking, Simulated Payment, QR & PDF Tickets | `/attendee/dashboard`, `/attendee/bookings`, `/attendee/bookings/:id`, `/attendee/tickets` | `frontend/src/pages/attendee/*.tsx`, `frontend/src/components/tickets/TicketCard.tsx` |
| Organizer Dashboard & Approval Status Gate | `/organizer/dashboard` | `frontend/src/pages/organizer/OrganizerDashboardPage.tsx` |
| Organizer Events, Tiers, Publish/Cancel, Stats & Attendance | `/organizer/events`, `/organizer/events/:id` | `frontend/src/pages/organizer/{OrganizerEventsPage,OrganizerEventManagePage}.tsx` |
| Organizer POS & Scanner Staff Assignment | `/organizer/pos-accounts`, `/organizer/scanner-accounts` | `frontend/src/pages/organizer/OrganizerStaffPage.tsx` |
| Organizer Balance, Payout Accounts, Payouts & Ledger | `/organizer/payouts` | `frontend/src/pages/organizer/OrganizerPayoutsPage.tsx` |
| Point of Sale (POS) Terminal & Sales History | `/pos/dashboard`, `/pos/sell`, `/pos/sales` | `frontend/src/pages/pos/*.tsx` |
| Gate Ticket Validation & Attendance Log | `/scanner/dashboard`, `/scanner/validate`, `/scanner/attendance` | `frontend/src/pages/scanner/*.tsx` |
| Admin Dashboard, Organizers, Users, Events, Payouts, Ledger, Fee | `/admin/dashboard`, `/admin/organizers`, `/admin/users`, `/admin/events`, `/admin/payouts`, `/admin/transactions`, `/admin/settings` | `frontend/src/pages/admin/*.tsx` |
| Frontend Vitest Requirements (6 PDF Areas + Guards) | `npm --prefix frontend test` / `docker build --target test` | `frontend/src/test/{apiClient.test.ts,bookingFlow.test.tsx,posAndScanner.test.tsx,organizerPayouts.test.tsx,adminAndGuards.test.tsx}` |

---

## Assumptions, Incomplete Features & Known Limitations

- **Simulated Payments Only:** Online payments are simulated via `POST /api/payments/{id}/simulate/`; no external payment gateway (Stripe, Chapa, Telebirr, etc.) or bank transfer API is integrated.
- **Pending Booking Reservation Expiry:** `POST /api/bookings/` reserves `TicketType.sold_quantity` immediately so concurrent buyers cannot oversell. Automatic background expiry is not scheduled (Celery/Redis is out of scope); instead, `python manage.py release_expired_bookings --minutes 30` is provided to release stale `PENDING` bookings.
- **Event Cancellation Behavior:** Cancelling an event prevents new bookings/POS sales and causes ticket validation to reject scans with `409 EVENT_CANCELLED`. Existing tickets and financial ledger rows remain preserved; automated refunds are out of scope.
- **Out-of-Scope Resource Responses:** Per security scoping rules, accessing another user's or organizer's resource returns `404 Not Found` (preventing ID enumeration), whereas role or organizer-approval violations return `403 Forbidden`.
- **Manual QR Token / Ticket Number Entry:** The Scanner web UI accepts manual entry or USB/keyboard-wedge barcode input (`ticket_identifier`); native browser webcam QR scanning is out of scope per Section 9.
- **Production Hardening Overlay & HTTPS Flags:** Local `docker-compose.yml` publishes Postgres port `5432`, enables `DEBUG=True`, and targets the `test` backend image stage (which includes `requirements-dev.txt`). For production deployment behind TLS, use `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d` (which isolates PostgreSQL on an internal Docker network, drops host `5432`, omits source bind mounts, uses the lean `runtime` image without test dependencies) with `USE_HTTPS=True` and `DEBUG=False` in `.env`.
- **`react-router-dom@^6.28.0` Advisory Triage (`npm audit --omit=dev`):** `npm audit` reports open-redirect/SSR/ReDoS advisories in `react-router` 6.x whose automated fix requires breaking upgrade to `v7`. As a client-side SPA without SSR hydration using strictly static internal route literals in `<Link>` and `navigate()`, these advisories are mitigated by architecture and accepted for assessment stability.

---

## Optional Features Not Implemented (PDF Section 9)

- Real-time WebSocket ticket availability updates
- Automated background temporary ticket reservation expiration (manual management command provided instead)
- Email notifications
- Refund simulation
- Mobile camera QR scanner UI
- Sales reports with CSV export
- Redis caching or Celery background workers
- Multi-currency support
- Offline ticket validation with synchronization
