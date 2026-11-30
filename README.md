# Choco Craft

A Flask storefront for an artisanal luxury chocolate collection, with persistent inventory, smooth view transitions, session bag and reservation checkout, customer order confirmation, newsletter capture, and a protected owner console.

## Local setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app app init-db
$env:ADMIN_EMAIL = "aslam@gmail.com"
$env:ADMIN_PASSWORD = "aslam@2005"
flask --app app create-admin
flask --app app run --debug
```

Visit `http://127.0.0.1:5000`; owner sign-in is at `/owner/login`.

For local development, if no owner exists, `/owner/login` includes a **Create the owner account** link. It creates the first account and then disables itself. In production, set `OWNER_SETUP_KEY` before using this screen, or create the owner with `create-admin`.

## Features

- Product collection, product details, session bag, quantity controls, stock-aware checkout and order confirmation.
- SQLite transactions prevent selling stock that has already been reserved.
- Owner login, product creation/editing/publishing, inventory visibility and order-status workflow.
- CSRF protection on state-changing shopper and owner forms; hashed owner passwords and secure-cookie configuration for production.
- JSON product catalog at `/api/products` and deployment health check at `/health`.

## Deployment

Run behind HTTPS and set a strong, random `SECRET_KEY`. Do not enable Flask debug mode in production. Use a managed persistent volume for `instance/choco_craft.db`, or replace SQLite with a managed relational database before scaling to multiple application instances.

```powershell
$env:FLASK_ENV = "production"
$env:SECRET_KEY = "a-long-random-secret"
$env:OWNER_SETUP_KEY = "a-one-time-owner-setup-key"
waitress-serve --listen=0.0.0.0:8000 app:app
```

The checkout intentionally reserves orders and defers payment to the concierge. Integrate a PCI-compliant hosted payment provider such as Stripe Checkout before collecting card payments.

## Validation

```powershell
python -m unittest discover -s tests -v
```
