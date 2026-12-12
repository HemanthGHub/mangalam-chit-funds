# Modules

The app is split into five modules, each in its own file under `modules/`.

| #   | Module                            | File                                                | What it does                                                      | Owner            |
| --- | --------------------------------- | --------------------------------------------------- | ----------------------------------------------------------------- | ---------------- |
| 1   | Public site                       | `modules/public.py`                                 | Home page, chit plans, seat availability                          | _to be assigned_ |
| 2   | Registration and validation       | `modules/registration.py`                           | 7-section registration form and all server-side validation rules  | **Hemanth J**    |
| 3   | Admin authentication and security | `modules/auth.py`                                   | Admin login, lockout after 5 failures, CSRF, security headers     | _to be assigned_ |
| 4   | Admin dashboard                   | `modules/admin.py`                                  | Member list, search and filters, KYC verify or reject, audit view | _to be assigned_ |
| 5   | Database and deployment           | `modules/database.py`, `schema*.sql`, `render.yaml` | SQLite/Postgres layer, schema, demo data, deployment              | _to be assigned_ |

`app.py` creates the Flask app and registers the modules.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

Module 2 has 13 unit tests covering every registration validation rule. `tests/test_app.py` has smoke tests for the whole app.
