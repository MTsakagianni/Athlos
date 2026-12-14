# ATHLOS

ATHLOS is a Django web application for a fictional sports nutrition and
training equipment retailer. It includes a searchable catalogue, product
variants, reviews, a simulated checkout and order history. My ATHLOS adds
training challenges, coach recommendations, private conversations and proof
video submissions.

[Live demonstration](https://athlos-ltbb.onrender.com/)

## Run locally

Open a PowerShell terminal in a fresh copy of the project, in the directory
containing `manage.py`. The commands below create a local SQLite database.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

$env:DJANGO_SECRET_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))")
$env:DJANGO_DEBUG = "0"
$env:DJANGO_SETTINGS_MODULE = "config.settings"
$env:DJANGO_ALLOWED_HOSTS = "127.0.0.1,localhost"
$env:ATHLOS_COACH_USERNAME = "athlos_coach"
Remove-Item Env:DATABASE_URL, Env:RENDER_EXTERNAL_HOSTNAME -ErrorAction SilentlyContinue

.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py loaddata athlos_demo
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

Load `athlos_demo` into a fresh database. It includes 52 active products,
seven demo accounts, ten orders, four reviews, three coaching submissions
and one demo proof video. The project reads environment variables directly.
See [`.env.example`](.env.example) for the configuration.

## Local demo accounts

The fixture creates the accounts and assigns their roles. Set a local
password for each account you want to use. The submission links file lists
the demo usernames and credentials. Use the corresponding demo password
when Django prompts for it.

```powershell
.\.venv\Scripts\python.exe manage.py changepassword athlos_owner
```

Repeat the command with any other demo username you want to use. The live
demo accounts are already configured.

## Start the application

In the same terminal, run:

```powershell
.\.venv\Scripts\python.exe -c "from django.conf import settings; settings.STORAGES['default'] = {'BACKEND':'shop.uploaded_images.CatalogueImageStorage'}; from django.core.management import execute_from_command_line; execute_from_command_line(['manage.py','runserver','127.0.0.1:8012','--noreload'])"
```

Open [ATHLOS locally](http://127.0.0.1:8012/). This command enables the storage
backend used by catalogue images saved in the database.

- Storefront login: `/accounts/login/`
- In-site administration: `/accounts/administration/`
- Coach Workspace: `/accounts/coach/`
- Django Technical Admin: `/technical-admin/`, for the Developer account

## Project structure

| App | Responsibility |
| --- | --- |
| `home` | Home, About, Contact, challenges and coaching submissions |
| `shop` | Catalogue, search, filters, favourites, reviews and recommendations |
| `cart` | Shopping cart, simulated checkout and order history |
| `accounts` | Registration, profiles, roles, administration and analytics |

## Tests

With the local environment variables set, run the tests from the project
directory in another terminal with the same configuration, or stop the local
server first.

```powershell
.\.venv\Scripts\python.exe manage.py test
```

## Deployment

The live application runs on Render with PostgreSQL and `DEBUG=False`. The
build installs requirements, applies migrations, collects static files and
runs `python manage.py check --deploy`. Production secrets and the database
connection are configured through environment variables.