# Rubric coverage map

This map translates the attached Flask rubric into the project's code layout. It records implementation locations; it does not claim that the application has been manually tested or graded.

| Rubric area | Project evidence |
|---|---|
| Setup and structure | `requirements.txt`, `pyproject.toml`, Flask app factory in `backend/app.py`, routes, forms, templates, and static stylesheet separated by responsibility. |
| Routing and view functions | `backend/routes.py` contains GET listing/detail/search views, POST search/create/delete views, and variable `<int:property_id>` routes. `backend/admin_routes.py` contains protected CRUD routes. |
| Templates and Jinja2 | `backend/templates/base.html` is extended by page templates; template loops, conditionals, shared navigation, and flash rendering are used. |
| SQLAlchemy and CRUD | `backend/db_models.py` defines 62 related tables. Property CRUD is implemented in `backend/routes.py`; the protected table admin uses a typed form builder and generic CRUD views in `backend/admin_routes.py`. |
| Forms, validation, sessions | `backend/forms.py` provides server-side validation. Flask-WTF CSRF protects POST forms. Search uses session state and Post-Redirect-Get. Admin session cookies are HTTP-only and SameSite=Lax. |
| Code organization | Flask coursework/database code is isolated under `backend/`; existing ML model packages remain under `src/hamza_don_real_estate/models/`. |
| Documentation | Root `README.md`, `backend/README.md`, and `backend/SCHEMA.md` describe purpose, setup, schema, and commands. |
| Functionality/testing criterion | Manual browser/database checks remain necessary before submission; no automated test suite is included by this change. |

## Local run sequence

1. Install requirements and the local package from the root directory.
2. Set `HDRE_SECRET_KEY` in the shell and create an admin using `flask --app run:app create-super-admin`.
3. Run `flask --app run:app seed-reference-data` to add lookup records.
4. Start the site with `python run.py` and open `http://127.0.0.1:5000`.
5. Use the Database admin navigation to sign in and manage the related table records.
