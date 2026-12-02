# NetPulse Capstone Phase 4

This workspace implements Hands-on 8 as a cumulative final deliverable for the NetPulse scenario while keeping it independent from the earlier FastAPI/React sources and databases.

## PDF coverage

- Hands-on 1: network-monitoring architecture and scenario requirements
- Hands-on 2: Python backend fundamentals
- Hands-on 3: database integration and Python runtime behavior
- Hands-on 4: JSON logging and request tracing
- Hands-on 5: backend/frontend integration
- Hands-on 6: backend/frontend integration and API workflow
- Hands-on 7: advanced SQLite behavior
- Hands-on 8: Django model-template-view implementation, ORM, migrations, Admin, templates, seed data, and tests

## Final implementation

- Django project: `netpulse_django`
- Django app: `devices`
- Database: `db.sqlite3`, created independently in this workspace
- Dashboard: `/`
- Inventory: `/devices/`
- Django Admin: `/admin/`

## Seed evidence

The fresh database was seeded once and then seeded again:

- First run: 15 created, 0 existing, 15 total
- Second run: 0 created, 15 existing, 15 total
- Dashboard counts: 15 devices, 11 online, 4 offline, 5 locations

## Verification

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py test
.venv/bin/python manage.py seed_devices
.venv/bin/python manage.py seed_devices
```

All 11 Django tests pass.

## Admin credentials

Create your own superuser interactively:

```bash
.venv/bin/python manage.py createsuperuser
```

Do not commit or share credentials.

## Run

```bash
.venv/bin/python manage.py runserver 127.0.0.1:8087
```

Open <http://127.0.0.1:8087/>, <http://127.0.0.1:8087/devices/>, and <http://127.0.0.1:8087/admin/>.
