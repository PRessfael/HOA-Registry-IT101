
# HOA Management System

A Django-based backend for a Homeowners Association Management System.

This project is a school/team prototype intended for authorized HOA officers.

## Accounts

Username: president
Password: HOA12345

Username: test_officer
Password: officer123

Username: admin
Password: 12345

## Technology

- Python 3.14
- Django 6.1.3
- Django REST Framework 3.18.3
- SQLite (development database)
- XlsxWriter
- ReportLab

## Project Applications

| Application | Responsibility |
|---|---|
| accounts | User authentication and officer roles |
| members | Member and awardee records |
| properties | Properties, occupants, assignments, succession |
| assessments | Registration fees and monthly dues |
| payments | Cash payments and financial ledger |
| receipts | Internal HOA payment receipts |
| reports | Reports, verification, and document exports |

## Requirements

- Python 3.14.x
- pip
- Windows PowerShell (instructions below)

## Installation

### 1. Clone the repository

```powershell
git clone <TEAM_REPOSITORY_URL>
cd <PROJECT_FOLDER>
```

### 2. Create a virtual environment

```powershell
py -3.14 -m venv .venv
```

### 3. Activate the virtual environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then activate again.

### 4. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Generate a unique secret key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Put the generated value into `.env` as DJANGO_SECRET_KEY.

Do not commit `.env` to GitHub.

### 6. Create the database

```powershell
python manage.py migrate
```

The development database uses SQLite and is created locally.

### 7. Create an administrator account

```powershell
python manage.py createsuperuser
```

After creating the account, set its HOA role to PRESIDENT.

This can be done through Django Admin or through the Django shell.

A superuser account is not automatically an HOA President.

### 8. Run the application

```powershell
python manage.py runserver
```

Open:

- Login: http://127.0.0.1:8000/
- Dashboard: http://127.0.0.1:8000/dashboard/
- Django Admin: http://127.0.0.1:8000/admin/

## Useful Commands

Check Django configuration:

```powershell
python manage.py check
```

Check migration consistency:

```powershell
python manage.py makemigrations --check --dry-run
```

Apply database migrations:

```powershell
python manage.py migrate
```

Run all automated tests:

```powershell
python manage.py test
```

## API Notes

The backend uses Django REST Framework with session authentication.

Authenticated POST, PUT, PATCH, and DELETE requests must include the appropriate CSRF token.

The default API permissions require staff access. Certain financial operations are restricted to the HOA President.

## Database Notes

The SQLite database file is not included in the repository.

Each developer creates their own local database using the committed migration files.

Do not delete or modify migration files to resolve database errors without coordinating with the backend developer.

## Development Notes

- Use synthetic data for testing.
- Do not upload real homeowner records or financial information to the repository.
- Do not commit passwords, secret keys, or `.env` files.
- Do not manually edit financial ledger entries.
- Do not run historical ledger backfill without authorization and a reviewed audit.
- PDF/Excel layout completion and PostgreSQL integration are later project tasks.

## Project Status

This is a development prototype. It has not yet completed final client acceptance or production security review.
