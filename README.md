# Caleido

**A Calendly-style scheduling API built with Django REST Framework.** Hosts define event types and weekly availability, and invitees book open slots through a public endpoint.

The project focuses on the parts that are hard to get right: preventing double bookings, timezone-correct slot generation, idempotent writes, and keeping cached slot data honest.

![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django)
![DRF](https://img.shields.io/badge/DRF-3.x-red)
![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python)
![Celery](https://img.shields.io/badge/Celery-async-37814A?logo=celery)
![Redis](https://img.shields.io/badge/Redis-cache%2Fbroker-DC382D?logo=redis)
![CI](https://github.com/Harbdulmarleyk03/Caleido/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Links

| Resource | Link |
|---|---|
| **Live API** | https://caleido.onrender.com |
| **Swagger UI (start here)** | https://caleido.onrender.com/api/docs/ |
| ReDoc | https://caleido.onrender.com/api/redoc/ |
| Health check | https://caleido.onrender.com/api/v1/health/ |
| **Demo video (about 14 minutes)** | https://drive.google.com/file/d/13zJ6HgBBBwLALdHLSfMAHDDw3YC1cRHM/view?usp=drive_link |
| Source code | https://github.com/Harbdulmarleyk03/Caleido |

> The live API runs on Render's free tier. If it has been idle, the first request can take about a minute. Open the health check link first to wake it up.

---

## Demo account

Use this account on the live site. It's a normal user, not an admin.

- **Email:** `demo@example.com`
- **Password:** `Demo@1990`

You can register your own account too, but emails on the live site are sent through Resend, which only delivers to verified addresses until a sending domain is set up. A new account may never receive its verification email. The demo account is already verified.

---

## Test the live API in 10 minutes

Do these steps in order on https://caleido.onrender.com/api/docs/. Each step uses a result from the step before it.

**Before you start:** each booking needs a new `idempotency_key`. Reusing a key returns the old booking instead of creating a new one. The examples use a Friday, `2027-01-08`. If that date is in the past when you test, use the next Friday and change the date in the examples.

1. **Log in.** Open `POST /api/v1/auth/login/`, click **Try it out**, and send:
   ```json
   { "email": "demo@example.com", "password": "Demo@1990" }
   ```
   Expect `200` with `access` and `refresh` values.

2. **Authorize.** Click **Authorize** at the top of the page. Paste only the `access` value, click **Authorize**, then **Close**. Protected endpoints now show a closed padlock.

3. **Create an event type.** Open `POST /api/v1/events/event-types/`:
   ```json
   {
     "title": "Intro call",
     "duration_minutes": 30,
     "location_type": "zoom",
     "min_notice_hours": 1,
     "max_future_days": 60
   }
   ```
   Expect `201`. Copy the `id` from the response.

4. **Add availability.** Open `POST /api/v1/events/event-types/{id}/availability/`, replace `{id}` with your event type's `id`, and send:
   ```json
   { "day_of_week": 4, "start_time": "09:00:00", "end_time": "16:00:00" }
   ```
   Expect `201`. `day_of_week` runs from `0` (Monday) to `6` (Sunday), so `4` is Friday.

5. **Check slots.** Open `GET /api/v1/events/event-types/{id}/slots/`, set `date` to `2027-01-08` and `timezone` to `Africa/Lagos`. Expect `200` with a `slots` list.

6. **Book a slot.** Open `POST /api/v1/bookings/`:
   ```json
   {
     "event_type": "<event type id>",
     "start_time": "2027-01-08T09:00:00Z",
     "invitee_name": "Ada Example",
     "invitee_email": "ada@example.com",
     "invitee_timezone": "Africa/Lagos",
     "invitee_notes": "",
     "idempotency_key": "test-001"
   }
   ```
   Expect `201` with an `id`. Copy the booking `id`. `09:00Z` is 10:00 in Lagos.

7. **Check idempotency.** Send the same request again without changes. Expect `200` with the same `id`. No second booking is created.

8. **Check conflicts.** Change `start_time` to `2027-01-08T09:15:00Z` and `idempotency_key` to `test-002`. Expect `409` with "The slot is already taken."

9. **Check availability.** Change `start_time` to `2027-01-08T06:00:00Z` and `idempotency_key` to `test-003`. Expect `400` with "This time is outside the available hours."

10. **Reschedule.** Open `PATCH /api/v1/bookings/{id}/reschedule/` with your booking `id` and send:
    ```json
    { "start_time": "2027-01-15T10:00:00Z" }
    ```
    Expect `200` with `{"status": "Rescheduled"}`.

11. **Cancel.** Open `PATCH /api/v1/bookings/{id}/cancel/`. Expect `200` with `{"status": "Cancelled"}`.

12. **Log out.** Open `POST /api/v1/auth/logout/` and send `{"refresh": "<refresh value from step 1>"}`. Expect success. Send the same request again. It should be rejected, because the refresh token is now blacklisted.

---

## Booking rules

These are enforced on both booking creation and rescheduling.

| Rule | Behaviour |
|---|---|
| Timezones | Availability is set in the **event owner's** timezone. The `timezone` parameter on slots only changes how times are displayed. |
| Weekly rules | A booking must fit inside one of the owner's windows for that weekday, and must end on the same local day. |
| Date overrides | One override per date. `is_unavailable: true` blocks the whole day (send `custom_start` and `custom_end` as `null`). Otherwise the override sets custom hours for that date and replaces the weekly rule for that day. |
| Minimum notice | A booking can't start sooner than `min_notice_hours` from now. |
| Maximum future | A booking can't start later than `max_future_days` from now. |
| Conflicts | An overlap with a confirmed booking on the same event type returns `409`. Cancelled bookings don't block a slot. |
| Idempotency | Sending the same `idempotency_key` returns the original booking with `200`. Use a new key for each new booking. |
| Ownership | Other users' event types and bookings return `404`. |
| Slot cache | Slot lists are cached for 60 seconds. A new booking can take up to a minute to disappear from the list. |

---

## Endpoints

Everything under `/api/v1/events/` and `/api/v1/bookings/`, except booking creation, requires a token. Swagger groups the endpoints by Auth, Users, Event Types, and Bookings.

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/auth/register/` | No | Creates an unverified account |
| GET | `/api/v1/auth/verify-email/?token=` | No | Verifies an email token |
| POST | `/api/v1/auth/verify-email/resend/` | No | Rate-limited per email |
| POST | `/api/v1/auth/login/` | No | Returns `access` and `refresh` |
| POST | `/api/v1/auth/logout/` | Yes | Body: `{"refresh": "..."}` |
| POST | `/api/v1/events/event-types/` | Yes | Creates an event type |
| GET | `/api/v1/events/event-types/` | Yes | Your event types (`?is_active=true` filters) |
| GET, PATCH, DELETE | `/api/v1/events/event-types/{id}/` | Yes | Owner only |
| GET, POST | `/api/v1/events/event-types/{id}/availability/` | Yes | Weekly rules |
| GET, DELETE | `/api/v1/events/event-types/{id}/availability/{pk}/` | Yes | One rule |
| GET, POST | `/api/v1/events/event-types/{id}/date-override/` | Yes | Date overrides |
| GET, DELETE | `/api/v1/events/event-types/{id}/date-override/{pk}/` | Yes | One override |
| GET | `/api/v1/events/event-types/{id}/slots/?date=&timezone=` | No | Available slots for one day |
| POST | `/api/v1/bookings/` | No | Creates a booking. Send `Idempotency-Key` as a header or in the body. |
| GET | `/api/v1/bookings/` | Yes | Your bookings. Filters: `status`, `event_type_id`, `start_time_after`, `start_time_before` |
| GET | `/api/v1/bookings/{id}/` | Yes | Owner only |
| PATCH | `/api/v1/bookings/{id}/reschedule/` | Yes | Body: `{"start_time": "..."}` |
| PATCH | `/api/v1/bookings/{id}/cancel/` | Yes | Cancels the booking |
| GET | `/api/v1/health/` | No | Health check |

Password reset, token refresh, change password, `/me/`, and Google sign-in are in the Auth and Users groups of Swagger.

---

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| `401` "Authentication credentials were not provided" | No token on a protected endpoint | Log in, then **Authorize** with the `access` value |
| `401` "Given token not valid for any token type" | Access token expired (about 15 minutes) | Log in again and re-authorize |
| `401` on a public endpoint | An old token is still being sent | **Authorize** → **Logout**, then retry |
| `404` on event type endpoints | Wrong path | Event type routes start with `/api/v1/events/`. Use the path Swagger shows. |
| `404` on a record you just created | Logged in as a different account | Log in as the owner |
| `400` "not a valid timezone" with `New York/America` | Timezones use `Region/City` order | Use `America/New_York` |
| `400` "Time has wrong format" on `custom_start` or `custom_end` | Text or an empty string was sent | Send `null` for unavailable overrides |
| `400` JSON parse error | Stray characters in the request body | Retype the body as plain JSON |
| `400` "An override already exists for this date." | One override per date | Choose another date or delete the existing override |
| Slots return `[]` | No rule for that weekday, or a cached empty result | Check `day_of_week` (0 is Monday). Wait 60 seconds. |
| "This time is outside the available hours." | The time is outside the owner's window, in the owner's timezone | Convert to the owner's timezone (Lagos is UTC+1) |
| "This date is unavailable." | An unavailable override exists for that date | Choose another date |
| "beyond the allowed booking window." | Start is later than `max_future_days` | Choose an earlier date |
| "inside the minimum notice period." | Start is sooner than `min_notice_hours` | Choose a later time |
| Booking returns an old `id` | The same `idempotency_key` was reused | Use a new key |
| A booked slot still appears in `/slots/` | 60-second cache | Wait a minute |
| "Failed to fetch" in Swagger on a local server | The docs page isn't served from the same address as the API | Open the docs by typing the address in the browser |
| Live site takes about a minute to respond | Free hosting wakes up after inactivity | Wait, then retry |
| `429 Too Many Requests` | Rate limit reached | Wait a minute |

---

## Run it locally

Local setup is optional. The live API is enough to test everything above.

**Prerequisites:** Python 3.13 and Git. Redis is needed for background tasks.

```bash
git clone https://github.com/Harbdulmarleyk03/Caleido.git
cd Caleido

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate              # Git Bash on Windows: source venv/Scripts/activate
# PowerShell on Windows: .\venv\Scripts\Activate.ps1

python -m pip install -r requirements/development.txt
cp .env.example .env                  # Windows: copy .env.example .env
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/api/docs/ by typing the address into your browser. Don't open a saved HTML file, because the docs must load from the same server as the API.

**Email locally:** development uses the console backend, so verification links and notifications print in the terminal instead of being sent.

**Background tasks locally (optional):** booking confirmations and reminders are sent by a Celery worker. Start Redis, then run this in a second terminal with the virtual environment active:

```bash
celery -A config worker -l info
```

**Tests:**

```bash
python -m pytest -q
```

The concurrency test needs PostgreSQL, so it's skipped on SQLite and runs in CI.

---

## Screenshots

Swagger UI documentation:

![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20001.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20002.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20003.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20004.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20005.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20006.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20007.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20008.png)
![Swagger UI](https://github.com/Harbdulmarleyk03/Caleido/blob/main/display/display%20009.png)

---

## Architecture

```mermaid
flowchart TD
    Client["Client / Browser"] -->|HTTPS| API["Django API (DRF)"]
    API --> DB[("PostgreSQL<br/>primary data")]
    API --> Cache[("Redis<br/>cache and idempotency")]
    API -->|enqueue| Broker[("Redis<br/>Celery broker")]
    Broker --> Worker["Celery worker<br/>emails and reminders"]
```

**Booking creation:** the request is checked against availability, notice, and window rules. Then, inside a database transaction with `select_for_update`, the conflict check runs and the booking is saved. Email and reminder tasks are queued only after the transaction commits.

---

## Design decisions

- **UUID primary keys.** IDs don't reveal booking volume, and they're safe to put in links.
- **JWT authentication.** Access tokens are short-lived. Refresh tokens rotate and are blacklisted on logout.
- **Pure-Python slot engine.** Slot generation takes rules, overrides, and bookings as inputs and returns windows. It makes no database calls, so it's easy to test.
- **Concurrency control.** Conflict checks run inside a transaction with a row lock, so two requests can't both book the same time.
- **Idempotency keys.** Retried booking requests return the original booking instead of creating a duplicate.
- **Ownership at the query level.** Querysets filter by the logged-in owner, and nested resources look up the parent under that owner. A user can't reach another user's data by guessing an ID.
- **Cached slot lists.** Slots are cached for 60 seconds, so the response can lag a new booking by up to a minute.

---

## Testing

```bash
python -m pytest -q
```

The suite covers authentication, event types, availability and date overrides, slot generation, booking validation, conflicts, idempotency, cancellation, and rescheduling. Continuous integration runs the same checks on every pull request.

---

## Known limitations

- **Background tasks on the live site.** The free hosting plan doesn't run a Celery worker, so confirmation emails and reminders are not active on the live site. The health check reports Redis and Celery as errors for that reason. Booking, rescheduling, and cancelling still work.
- **Email on the live site.** Emails go through Resend. Until a sending domain is verified, only the account owner's address receives messages.
- **Google sign-in.** The flow is implemented, but it needs a Google Cloud OAuth client ID and secret, and its callback needs a browser redirect. It can't be fully tested in Swagger.
- **Teams.** Team membership isn't validated yet.
- **Payments.** Not implemented.
- **Recurring events and multi-host scheduling.** Not implemented.
- **Slot freshness.** Slot lists can be up to 60 seconds behind a new booking.

---

## Tech stack

Python 3.13 · Django 5.2 · Django REST Framework · Simple JWT · PostgreSQL · Redis · Celery · drf-spectacular (OpenAPI) · pytest · ruff · black

## Project layout

```
config/            settings (base, development, production, testing), URLs, Celery app
apps/users/        authentication, profile, email verification, password reset
apps/events/       event types, availability, date overrides, slot engine
apps/bookings/     booking lifecycle, validation, reminders, tokens
apps/health/       health check
apps/analytics/    analytics endpoints
common/            shared exceptions, pagination, permissions, throttles
requirements/      base, development, and production dependencies
```

## License

MIT. See [LICENSE](./LICENSE).

**Author:** Harbdulmarleyk03 · [GitHub](https://github.com/Harbdulmarleyk03) · [LinkedIn](https://www.linkedin.com/in/abdulmalik-adebayo-54a55323a/)
