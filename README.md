# NetPulse Django

An independent Django implementation of the NetPulse device-monitoring scenario. It uses Django's built-in ORM, a local SQLite database, Django Admin, and server-rendered templates. It does not use or import the earlier FastAPI/React project or its database.

## Setup

Python 3.10 or later is recommended. From the workspace root:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell activation:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The project is `netpulse_django` (settings, root URL configuration, and deployment entry points); `devices` is a Django app containing the device-specific model, admin, views, templates, and command. One project can contain multiple apps. Django creates an independent `db.sqlite3` in this workspace.

## Database and Admin

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

Create your own admin account interactively; never commit credentials. Open <http://127.0.0.1:8085/admin/> and sign in to create, inspect, edit, or delete devices using Django Admin. The admin list supports search by device ID, name, and IP, filters by type and status, and sorting by device ID.

## Dashboard and Seed Data

Open <http://127.0.0.1:8085/> for the overview or <http://127.0.0.1:8085/devices/> for searchable, filterable inventory. Dashboard totals are computed from the current database. The Add device action links to Django Admin's device form.

Seed practice inventory with:

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The command uses `get_or_create` with unique device IDs. It adds missing predefined devices and never updates or deletes existing records. On an otherwise empty database the first run creates 15 devices (5 routers, 5 switches, 5 servers), with 11 online, 4 offline, and 5 locations. The second run creates 0; if you added learner records, dashboard totals reflect those records too.

## ORM and MTV

Try these read-only ORM examples:

```bash
python manage.py shell
```

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Online")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="server")
```

QuerySets describe database queries: `all()` selects rows, `count()` counts them, and `filter()` adds conditions. Django translates these ORM operations into SQL executed against SQLite.

The MTV request flow is: browser -> URL route -> view -> model/ORM -> SQLite -> template -> browser. URLs select a view; the view asks the model for data; Django renders that data into a template response.

## Tests and Evidence Checklist

```bash
python manage.py check
python manage.py test
```

Capture evidence of: the Admin Devices list and CRUD controls; dashboard totals on a fresh seeded database (15 / 11 / 4 / 5); inventory search and type/status filters; the working Add device link; first and second seed outputs; and passing test results. A manually added record will change the dashboard totals.