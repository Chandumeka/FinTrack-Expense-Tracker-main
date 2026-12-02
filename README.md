# 💰 Personal Expense Tracker (Django Edition)

A Django + SQLite personal expense tracker with a refreshed responsive finance dashboard, transaction management, profile photo uploads, and configurable transaction pagination.

## What's new vs. the Flask version

- 🔍 **Search** transactions by note or category text
- ↕️ **Sortable columns** — click Date, Category, or Amount to sort
- 📄 **Pagination** with 10, 20, or 50 rows per page; search, filters, and sorting are preserved while paging
- 📤 **CSV export** — download your current filtered view as a .csv file
- 📈 **Monthly trend chart** — income vs. expense over the last 6 months, next to the existing category breakdown chart
- 👤 **Profile photo** upload (JPG, PNG, WEBP; 2 MB limit), shown in the navigation and profile page
- 🎨 **Responsive FinTrack interface** with a compact sidebar, account menu, dashboard cards, and light/dark appearance toggle
- 🔐 Auth, dashboard, transaction CRUD, and profile editing — all carried over
- 🛠️ Django admin panel included (`/admin/`) for direct data management

## Upgrade log

### Phase 1 - Backend improvements (done)

- **Django Forms everywhere**: `accounts/forms.py` (signup, login, profile, password change) and
  `expenses/forms.py` (one `TransactionForm` for add + edit, `TransactionFilterForm` for the list page).
- **Strong passwords**: every validator in `AUTH_PASSWORD_VALIDATORS` is now actually enforced.
- **Validation**: email, amount (> 0, upper limit), date (not in the future), category (must match the type), type.
- **Secure logout** (POST only), safe redirects (no open redirect), CSV formula-injection protection.
- **Profile**: name/email/photo form plus a separate password-change form; email change needs the current password.
- **Profile picture**: stored under `media/profile_pictures/`; a migration adds the optional image field to the custom user model.
- **Pagination**: selectable 10/20/50 rows per page, with filter/search/sort parameters retained.
- **Invalid URLs no longer crash** the transactions page (bad dates, sort, page numbers).
- **Tests**: 62 tests (`python manage.py test`) including user-isolation checks.
- **Settings**: `SECRET_KEY` / `DEBUG` / `ALLOWED_HOSTS` can come from environment variables;
  `TIME_ZONE` is `Asia/Kolkata`; `.gitignore` added.
- **Dependencies**: Pillow is included for Django image upload handling.


## Project Structure

```
expense_tracker_django/
├── manage.py
├── requirements.txt
├── config/                  # Project settings, root URLs
│   ├── settings.py
│   └── urls.py
├── accounts/                 # Custom email-based User model + auth views
│   ├── models.py
│   ├── views.py              # signup, login, logout, profile
│   └── urls.py
├── expenses/                  # Transaction model + all expense-tracking views
│   ├── models.py
│   ├── views.py               # dashboard, list/search/sort/paginate, CSV export, CRUD
│   ├── urls.py
│   └── migrations/
│       └── 0002_seed_demo_data.py   # auto-seeds a demo account on first migrate
├── templates/
│   ├── base.html
│   ├── accounts/ (login, signup, profile)
│   └── expenses/ (dashboard, transactions, edit_transaction)
└── static/css + static/js
```

## Setup & Run

```bash
python -m venv venv
source venv/bin/activate      # Windows PowerShell: venv\Scripts\Activate.ps1

pip install -r requirements.txt

python manage.py migrate      # creates tables AND seeds the demo account
python manage.py runserver

python manage.py test         # run the automated tests
```

Open `http://127.0.0.1:8000` in your browser.

## Demo Login

```
Email:    demo@example.com
Password: password123
```

The demo account is seeded automatically the first time you run `migrate`
(via a data migration), the same way the Flask version auto-seeded on
first run — no extra command needed.

## Profile pictures

Open **My Profile**, choose a JPG, PNG, or WEBP image (maximum 2 MB), and save. Django stores uploaded files in the local `media/profile_pictures/` folder during development. The included migration adds the `profile_picture` field; run `python manage.py migrate` after updating.

## Using the new features

- **Search + sort + filter** live together on the Transactions page — they
  combine, so you can search "lunch" within the Food category sorted by
  amount, for example. Sorting is done by clicking the column headers.
- **CSV export** downloads exactly what's currently filtered/searched, not
  just the current page — useful for pulling a specific month or category
  out to a spreadsheet.
- **Monthly trend chart** on the dashboard shows the last 6 months side by
  side; it's separate from the category breakdown chart so you can see both
  "where money goes" and "how it's trending over time" at once.

## Admin panel

Django ships with a built-in admin site at `/admin/`. To use it, create a
superuser account:

```bash
python manage.py createsuperuser
```

Then log in at `http://127.0.0.1:8000/admin/` to browse and edit any
user's data directly (handy for support/debugging, not meant for end users).

## Switching to MySQL (optional)

SQLite is the default for zero-setup simplicity. To use MySQL instead:

```bash
pip install mysqlclient
```

Then in `config/settings.py`, replace the `DATABASES` block with the
MySQL block that's already commented out just below it (with your own
database name, user, and password), and run `python manage.py migrate`
again against the new database.

## Notes on security

- Passwords are hashed with Django's default password hasher (PBKDF2 +
  SHA256, hashlib-based) — never stored in plain text.
- Sessions are Django's built-in signed-cookie sessions.
- Changing your password on the Profile page uses
  `update_session_auth_hash` so you stay logged in afterward instead of
  being kicked out — verified this works correctly during testing.
- Every transaction query is scoped to `request.user`, and edit/delete
  views use `get_object_or_404(..., user=request.user)` so one user can
  never view or modify another user's data, even by guessing a URL.
- All forms are protected by Django's built-in CSRF protection.

## Tech Stack

| Layer      | Technology                       |
|------------|-----------------------------------|
| Frontend   | HTML, CSS, Bootstrap 5, Chart.js  |
| Backend    | Python, Django 6                  |
| Database   | SQLite (MySQL-ready, see above)   |
| Auth       | Django's built-in auth system, custom email-based User model |

Enjoy the upgrade! 🎉
