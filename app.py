"""Choco Craft storefront, customer accounts, and owner console."""
from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
SHOWCASE_PAGE = BASE_DIR / "velour_cacao_haute_chocolaterie_paris" / "code.html"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DEFAULT_PRODUCT_IMAGE = "https://images.unsplash.com/photo-1549007994-cb92caebd54b?auto=format&fit=crop&w=900&q=80"
DATABASE = BASE_DIR / "instance" / "choco_craft.db"
if not DATABASE.exists() and (BASE_DIR / "instance" / "velour_cacao.db").exists():
    DATABASE = BASE_DIR / "instance" / "velour_cacao.db"
STATUSES = ("new", "paid", "preparing", "shipped", "delivered", "cancelled")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-only-change-me"),
    DATABASE=str(DATABASE),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
)
if os.environ.get("FLASK_ENV") == "production" and app.config["SECRET_KEY"] == "local-development-only-change-me":
    raise RuntimeError("Set a unique SECRET_KEY before running in production.")


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_inr(paise: int | float | None) -> str:
    """Format integer paise as Indian Rupees with Indian digit grouping (e.g. ₹3,200.00)."""
    amount = int(paise or 0)
    negative = amount < 0
    amount = abs(amount)
    rupees, rem = divmod(amount, 100)
    s = str(rupees)
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        s = ",".join(reversed(groups)) + "," + last3
    return f"{'-' if negative else ''}₹{s}.{rem:02d}"


app.jinja_env.filters["money"] = format_inr


def is_ajax_request() -> bool:
    return request.headers.get("X-Requested-With") == "XMLHttpRequest" or "application/json" in request.headers.get("Accept", "")


def safe_next_url(target: str | None, fallback: str) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_: BaseException | None = None) -> None:
    db = g.pop("db", None)
    if db:
        db.close()


def init_db() -> None:
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT,
        address TEXT,
        city TEXT,
        postal_code TEXT,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        origin TEXT NOT NULL,
        cacao_percent INTEGER NOT NULL CHECK(cacao_percent BETWEEN 1 AND 100),
        price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
        stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
        image_url TEXT,
        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY,
        reference TEXT NOT NULL UNIQUE,
        user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        customer_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        postal_code TEXT NOT NULL,
        notes TEXT,
        total_cents INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'new',
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        product_id INTEGER,
        product_name TEXT NOT NULL,
        unit_price_cents INTEGER NOT NULL,
        quantity INTEGER NOT NULL CHECK(quantity > 0)
    );
    CREATE TABLE IF NOT EXISTS wishlists (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        UNIQUE(user_id, product_id)
    );
    CREATE TABLE IF NOT EXISTS subscribers (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    );
    """)
    # Safe migration for existing databases missing orders.user_id
    order_cols = {row["name"] for row in db.execute("PRAGMA table_info(orders)").fetchall()}
    if "user_id" not in order_cols:
        db.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")

    if not db.execute("SELECT COUNT(*) FROM products").fetchone()[0]:
        created = now()
        db.executemany(
            "INSERT INTO products (slug,name,description,origin,cacao_percent,price_cents,stock,image_url,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            [
                ("grand-cru-nacional", "65% Grand Cru Nacional", "Floral Ecuadorian cacao with white jasmine, citrus blossom and crisp macadamia.", "Guayas River Delta, Ecuador", 65, 320000, 18, "https://images.unsplash.com/photo-1549007994-cb92caebd54b?auto=format&fit=crop&w=900&q=80", created),
                ("sambirano-reserve", "74% Madagascar Sambirano", "A bright, fruit-led grand cru of red currant, dried fig and cedar smoke.", "Sambirano Valley, Madagascar", 74, 355000, 14, "https://images.unsplash.com/photo-1606312619070-d48b4c652a52?auto=format&fit=crop&w=900&q=80", created),
                ("wild-criollo", "85% Wild Amazonian Criollo", "Dark molasses and roasted espresso unfold into velvet tannins.", "Peruvian Amazon", 85, 390000, 9, "https://images.unsplash.com/photo-1575377427642-087cf684f29d?auto=format&fit=crop&w=900&q=80", created),
                ("obsidian-vault", "Obsidian Truffle Vault", "A twelve-piece presentation of our darkest ganaches and burnt honey salted caramels.", "Choco Craft Atelier", 72, 580000, 7, "https://images.unsplash.com/photo-1575377427642-087cf684f29d?auto=format&fit=crop&w=900&q=80", created),
                ("grand-ecrin-bonbonniere", "The Grand Écrin Bonbonnière", "Twenty-four hand-embossed bonbons with 24K gold leaf ganaches, Tahitian vanilla bean, and fleur de sel caramel.", "Choco Craft Atelier", 70, 795000, 10, "https://images.unsplash.com/photo-1548907040-4baa42d10919?auto=format&fit=crop&w=900&q=80", created),
                ("single-estate-tablets", "Single-Estate Tablets Flight", "Four geometric break-bars spanning Madagascar, Vietnam Ba Ria, Colombia Sierra Nevada, and volcanic estates.", "Global Single-Estate Flight", 75, 395000, 15, "https://images.unsplash.com/photo-1623660053975-cf75a8be0908?auto=format&fit=crop&w=900&q=80", created),
            ],
        )
    db.commit()


@app.before_request
def prepare_request() -> None:
    init_db()
    session.setdefault("csrf_token", secrets.token_urlsafe(32))


def cart() -> dict[str, int]:
    return {str(k): int(v) for k, v in session.get("cart", {}).items() if int(v) > 0}


def cart_count() -> int:
    return sum(cart().values())


def current_user() -> sqlite3.Row | None:
    uid = session.get("user_id")
    if not uid:
        return None
    user = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        session.pop("user_id", None)
        session.pop("user_name", None)
    return user


def current_admin() -> sqlite3.Row | None:
    aid = session.get("admin_id")
    if not aid:
        return None
    admin = get_db().execute("SELECT * FROM admins WHERE id=?", (aid,)).fetchone()
    if not admin:
        session.pop("admin_id", None)
    return admin


def get_wishlist_ids() -> list[int]:
    user = current_user()
    if user:
        rows = get_db().execute(
            "SELECT w.product_id FROM wishlists w JOIN products p ON p.id=w.product_id WHERE w.user_id=? AND p.active=1 ORDER BY w.created_at DESC",
            (user["id"],),
        ).fetchall()
        return [int(r["product_id"]) for r in rows]
    raw = session.get("wishlist", [])
    return [int(pid) for pid in raw if str(pid).isdigit()]


def sync_guest_wishlist_to_user(user_id: int) -> None:
    guest_ids = [int(pid) for pid in session.pop("wishlist", []) if str(pid).isdigit()]
    if not guest_ids:
        return
    db = get_db()
    ts = now()
    for pid in guest_ids:
        if db.execute("SELECT 1 FROM products WHERE id=? AND active=1", (pid,)).fetchone():
            db.execute("INSERT OR IGNORE INTO wishlists (user_id, product_id, created_at) VALUES (?, ?, ?)", (user_id, pid, ts))
    db.commit()


@app.context_processor
def shared_template_data() -> dict[str, Any]:
    user = current_user()
    admin = current_admin()
    wl_ids = get_wishlist_ids()
    return {
        "cart_count": cart_count(),
        "wishlist_count": len(wl_ids),
        "wishlist_ids": wl_ids,
        "csrf_token": session["csrf_token"],
        "statuses": STATUSES,
        "current_user": user,
        "is_admin": bool(admin),
        "current_admin": admin,
    }


def csrf() -> None:
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
        abort(400, "Invalid form token.")


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not current_user():
            flash("Please sign in to access your Choco Craft account.", "error")
            return redirect(url_for("user_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not current_admin():
            flash("Please sign in to access the owner console.", "error")
            return redirect(url_for("owner_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def cart_items() -> tuple[list[dict[str, Any]], int]:
    basket = cart()
    if not basket:
        return [], 0
    ids = [int(key) for key in basket if str(key).isdigit()]
    if not ids:
        return [], 0
    rows = get_db().execute(f"SELECT * FROM products WHERE id IN ({','.join('?' for _ in ids)})", ids).fetchall()
    products = {str(row["id"]): row for row in rows}
    items: list[dict[str, Any]] = []
    total = 0
    for product_id, quantity in basket.items():
        product = products.get(product_id)
        if not product or not product["active"] or not product["stock"]:
            continue
        quantity = min(quantity, product["stock"])
        subtotal = product["price_cents"] * quantity
        total += subtotal
        items.append({"product": product, "quantity": quantity, "subtotal": subtotal})
    return items, total


def unique_slug(name: str, excluded_id: int | None = None) -> str:
    base = "-".join("".join(c.lower() if c.isalnum() else " " for c in name).split()) or "chocolate"
    slug = base
    index = 2
    while True:
        found = get_db().execute("SELECT id FROM products WHERE slug=?", (slug,)).fetchone()
        if not found or found["id"] == excluded_id:
            return slug
        slug = f"{base}-{index}"
        index += 1


# =============================================================================
# STOREFRONT ROUTES
# =============================================================================

@app.get("/")
def home() -> Any:
    html = SHOWCASE_PAGE.read_text(encoding="utf-8")
    user = current_user()
    admin = current_admin()
    wl_ids = get_wishlist_ids()
    state_json = jsonify({
        "cart_count": cart_count(),
        "wishlist_count": len(wl_ids),
        "wishlist_ids": wl_ids,
        "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"]} if user else None,
        "is_admin": bool(admin),
    }).get_data(as_text=True)
    inject = f'''<meta name="csrf-token" content="{session["csrf_token"]}">
    <script>window.__CHOCO_STATE__ = {state_json};</script>
    <link rel="stylesheet" href="/static/site.css">
    <script src="/static/transitions.js" defer></script>
    <script src="/static/home.js" defer></script>'''
    return html.replace("</head>", inject + "</head>")


@app.get("/shop")
def shop() -> Any:
    query = request.args.get("q", "").strip()
    if query:
        products = get_db().execute(
            "SELECT * FROM products WHERE active=1 AND (name LIKE ? OR origin LIKE ? OR description LIKE ?) ORDER BY cacao_percent, name",
            (f"%{query}%", f"%{query}%", f"%{query}%"),
        ).fetchall()
    else:
        products = get_db().execute("SELECT * FROM products WHERE active=1 ORDER BY cacao_percent, name").fetchall()
    return render_template("shop.html", products=products, query=query)


@app.get("/product/<slug>")
def product_detail(slug: str) -> Any:
    product = get_db().execute("SELECT * FROM products WHERE slug=? AND active=1", (slug,)).fetchone()
    if not product:
        abort(404)
    related = get_db().execute(
        "SELECT * FROM products WHERE active=1 AND id != ? ORDER BY RANDOM() LIMIT 3",
        (product["id"],),
    ).fetchall()
    return render_template("product.html", product=product, related=related)


@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id: int) -> Any:
    csrf()
    product = get_db().execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not product or not product["active"]:
        if is_ajax_request():
            return jsonify({"ok": False, "error": "Product not found."}), 404
        abort(404)
    if not product["stock"]:
        msg = f"{product['name']} is currently sold out."
        if is_ajax_request():
            return jsonify({"ok": False, "error": msg, "count": cart_count()}), 400
        flash(msg, "error")
    else:
        basket = cart()
        qty = max(1, min(request.form.get("quantity", 1, type=int), product["stock"]))
        basket[str(product_id)] = min(basket.get(str(product_id), 0) + qty, product["stock"])
        session["cart"] = basket
        msg = f"{product['name']} added to your tasting bag."
        if is_ajax_request():
            return jsonify({"ok": True, "message": msg, "count": cart_count()})
        flash(msg, "success")
    return redirect(request.referrer or url_for("cart_page"))


@app.get("/cart")
def cart_page() -> Any:
    items, total = cart_items()
    return render_template("cart.html", items=items, total=total)


@app.post("/cart/update")
def update_cart() -> Any:
    csrf()
    basket = cart()
    for product_id in list(basket):
        qty = request.form.get(f"quantity_{product_id}", type=int)
        stock_row = get_db().execute("SELECT stock FROM products WHERE id=? AND active=1", (product_id,)).fetchone()
        if not qty or qty < 1 or not stock_row:
            basket.pop(product_id, None)
        else:
            basket[product_id] = min(qty, stock_row["stock"])
    session["cart"] = basket
    flash("Your tasting bag has been updated.", "success")
    return redirect(url_for("cart_page"))


@app.post("/cart/remove/<int:product_id>")
def remove_from_cart(product_id: int) -> Any:
    csrf()
    basket = cart()
    basket.pop(str(product_id), None)
    session["cart"] = basket
    if is_ajax_request():
        _, total = cart_items()
        return jsonify({"ok": True, "count": cart_count(), "total_formatted": format_inr(total)})
    flash("Item removed from your tasting bag.", "success")
    return redirect(url_for("cart_page"))


@app.get("/wishlist")
def wishlist_page() -> Any:
    wl_ids = get_wishlist_ids()
    products: list[sqlite3.Row] = []
    if wl_ids:
        placeholders = ",".join("?" for _ in wl_ids)
        products = get_db().execute(
            f"SELECT * FROM products WHERE active=1 AND id IN ({placeholders}) ORDER BY cacao_percent, name",
            wl_ids,
        ).fetchall()
    return render_template("wishlist.html", products=products)


@app.post("/wishlist/toggle/<int:product_id>")
def toggle_wishlist(product_id: int) -> Any:
    csrf()
    product = get_db().execute("SELECT * FROM products WHERE id=? AND active=1", (product_id,)).fetchone()
    if not product:
        if is_ajax_request():
            return jsonify({"ok": False, "error": "Product not found."}), 404
        abort(404)
    user = current_user()
    if user:
        db = get_db()
        existing = db.execute("SELECT id FROM wishlists WHERE user_id=? AND product_id=?", (user["id"], product_id)).fetchone()
        if existing:
            db.execute("DELETE FROM wishlists WHERE id=?", (existing["id"],))
            saved = False
        else:
            db.execute("INSERT INTO wishlists (user_id, product_id, created_at) VALUES (?, ?, ?)", (user["id"], product_id, now()))
            saved = True
        db.commit()
    else:
        wl = get_wishlist_ids()
        if product_id in wl:
            wl = [pid for pid in wl if pid != product_id]
            saved = False
        else:
            wl.append(product_id)
            saved = True
        session["wishlist"] = wl

    wl_ids = get_wishlist_ids()
    msg = f"{product['name']} {'saved to' if saved else 'removed from'} your wishlist."
    if is_ajax_request():
        return jsonify({"ok": True, "saved": saved, "count": len(wl_ids), "wishlist_ids": wl_ids, "message": msg})
    flash(msg, "success")
    return redirect(request.referrer or url_for("wishlist_page"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout() -> Any:
    items, total = cart_items()
    if not items:
        flash("Your tasting bag is empty.", "error")
        return redirect(url_for("shop"))
    user = current_user()
    if request.method == "GET":
        prefill = {
            "customer_name": user["full_name"] if user else "",
            "email": user["email"] if user else "",
            "phone": user["phone"] or "" if user else "",
            "address": user["address"] or "" if user else "",
            "city": user["city"] or "" if user else "",
            "postal_code": user["postal_code"] or "" if user else "",
            "notes": "",
        }
        return render_template("checkout.html", items=items, total=total, form=prefill)

    csrf()
    fields = {k: request.form.get(k, "").strip() for k in ("customer_name", "email", "phone", "address", "city", "postal_code", "notes")}
    required = ("customer_name", "email", "phone", "address", "city", "postal_code")
    if any(not fields[key] for key in required) or "@" not in fields["email"]:
        flash("Please complete every delivery field with a valid email.", "error")
        return render_template("checkout.html", items=items, total=total, form=fields), 400

    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        for item in items:
            fresh = db.execute("SELECT stock,active FROM products WHERE id=?", (item["product"]["id"],)).fetchone()
            if not fresh or not fresh["active"] or fresh["stock"] < item["quantity"]:
                raise ValueError(f"{item['product']['name']} no longer has enough stock.")
        reference = f"CC-{datetime.now(UTC):%Y%m%d}-{secrets.token_hex(3).upper()}"
        user_id = user["id"] if user else None
        cursor = db.execute(
            "INSERT INTO orders (reference,user_id,customer_name,email,phone,address,city,postal_code,notes,total_cents,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,'new',?)",
            (reference, user_id, fields["customer_name"], fields["email"].lower(), fields["phone"], fields["address"], fields["city"], fields["postal_code"], fields["notes"], total, now()),
        )
        for item in items:
            p = item["product"]
            db.execute("UPDATE products SET stock=stock-? WHERE id=?", (item["quantity"], p["id"]))
            db.execute(
                "INSERT INTO order_items (order_id,product_id,product_name,unit_price_cents,quantity) VALUES (?,?,?,?,?)",
                (cursor.lastrowid, p["id"], p["name"], p["price_cents"], item["quantity"]),
            )
        if user:
            db.execute(
                "UPDATE users SET phone=COALESCE(NULLIF(phone,''), ?), address=COALESCE(NULLIF(address,''), ?), city=COALESCE(NULLIF(city,''), ?), postal_code=COALESCE(NULLIF(postal_code,''), ?) WHERE id=?",
                (fields["phone"], fields["address"], fields["city"], fields["postal_code"], user["id"]),
            )
        db.commit()
    except ValueError as error:
        db.rollback()
        flash(str(error), "error")
        return redirect(url_for("cart_page"))
    except sqlite3.Error:
        db.rollback()
        raise
    session.pop("cart", None)
    return redirect(url_for("order_confirmation", reference=reference))


@app.get("/order/<reference>")
def order_confirmation(reference: str) -> Any:
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE reference=?", (reference,)).fetchone()
    if not order:
        abort(404)
    return render_template(
        "confirmation.html",
        order=order,
        items=db.execute("SELECT * FROM order_items WHERE order_id=?", (order["id"],)).fetchall(),
    )


@app.post("/subscribe")
def subscribe() -> Any:
    email = request.form.get("email", "").strip().lower()
    if "@" not in email or len(email) > 254:
        flash("Please enter a valid email.", "error")
    else:
        try:
            get_db().execute("INSERT INTO subscribers (email,created_at) VALUES (?,?)", (email, now()))
            get_db().commit()
            flash("Welcome to the Private Tasting Club.", "success")
        except sqlite3.IntegrityError:
            flash("That address is already on the tasting list.", "success")
    return redirect(request.referrer or url_for("home"))


# =============================================================================
# CUSTOMER AUTHENTICATION & ACCOUNT ROUTES
# =============================================================================

@app.route("/login", methods=["GET", "POST"])
def user_login() -> Any:
    if current_user():
        return redirect(url_for("user_account"))
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"), url_for("user_account"))
    if request.method == "GET":
        return render_template("login.html", next_url=next_url)
    csrf()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        flash("Invalid email or password.", "error")
        return render_template("login.html", email=email, next_url=next_url), 401
    session["user_id"] = user["id"]
    session["user_name"] = user["full_name"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    sync_guest_wishlist_to_user(user["id"])
    flash(f"Welcome back, {user['full_name']}.", "success")
    return redirect(next_url)


@app.route("/register", methods=["GET", "POST"])
def user_register() -> Any:
    if current_user():
        return redirect(url_for("user_account"))
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"), url_for("user_account"))
    if request.method == "GET":
        return render_template("register.html", next_url=next_url, form={})
    csrf()
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")
    form_data = {"full_name": full_name, "email": email, "phone": phone}

    if not full_name or "@" not in email or len(password) < 8 or password != confirm:
        flash("Please provide your name, a valid email, and matching passwords of at least 8 characters.", "error")
        return render_template("register.html", next_url=next_url, form=form_data), 400

    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        flash("An account with this email already exists. Please sign in.", "error")
        return render_template("register.html", next_url=next_url, form=form_data), 409

    cursor = db.execute(
        "INSERT INTO users (full_name, email, phone, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        (full_name, email, phone, generate_password_hash(password), now()),
    )
    # Link any previous guest orders placed with this email to the new account
    db.execute("UPDATE orders SET user_id=? WHERE LOWER(email)=? AND user_id IS NULL", (cursor.lastrowid, email))
    db.commit()

    session["user_id"] = cursor.lastrowid
    session["user_name"] = full_name
    session["csrf_token"] = secrets.token_urlsafe(32)
    sync_guest_wishlist_to_user(cursor.lastrowid)
    flash(f"Welcome to Choco Craft, {full_name}.", "success")
    return redirect(next_url)


@app.post("/logout")
def user_logout() -> Any:
    csrf()
    session.pop("user_id", None)
    session.pop("user_name", None)
    session["csrf_token"] = secrets.token_urlsafe(32)
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


@app.route("/account", methods=["GET", "POST"])
@login_required
def user_account() -> Any:
    user = current_user()
    assert user is not None
    db = get_db()
    if request.method == "POST":
        csrf()
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        postal_code = request.form.get("postal_code", "").strip()
        if not full_name:
            flash("Full name cannot be empty.", "error")
        else:
            db.execute(
                "UPDATE users SET full_name=?, phone=?, address=?, city=?, postal_code=? WHERE id=?",
                (full_name, phone, address, city, postal_code, user["id"]),
            )
            db.commit()
            session["user_name"] = full_name
            flash("Your profile and delivery details have been updated.", "success")
            return redirect(url_for("user_account"))

    orders = db.execute(
        "SELECT * FROM orders WHERE user_id=? OR LOWER(email)=? ORDER BY created_at DESC",
        (user["id"], user["email"].lower()),
    ).fetchall()
    wl_ids = get_wishlist_ids()
    wishlist_products: list[sqlite3.Row] = []
    if wl_ids:
        placeholders = ",".join("?" for _ in wl_ids)
        wishlist_products = db.execute(
            f"SELECT * FROM products WHERE active=1 AND id IN ({placeholders})",
            wl_ids,
        ).fetchall()
    return render_template("account.html", user=user, orders=orders, wishlist_products=wishlist_products)


# =============================================================================
# API & HEALTH ROUTES
# =============================================================================

@app.get("/api/products")
def api_products() -> Any:
    rows = get_db().execute(
        "SELECT id,slug,name,description,origin,cacao_percent,price_cents,stock,image_url,created_at FROM products WHERE active=1 ORDER BY id DESC"
    ).fetchall()
    data = []
    for row in rows:
        item = dict(row)
        item["price_formatted"] = format_inr(row["price_cents"])
        data.append(item)
    return jsonify(data)


@app.get("/api/cart")
def api_cart() -> Any:
    return {"count": cart_count()}


@app.get("/api/session")
def api_session() -> Any:
    user = current_user()
    admin = current_admin()
    wl_ids = get_wishlist_ids()
    return jsonify({
        "cart_count": cart_count(),
        "wishlist_count": len(wl_ids),
        "wishlist_ids": wl_ids,
        "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"]} if user else None,
        "is_admin": bool(admin),
    })


@app.get("/health")
def health() -> Any:
    get_db().execute("SELECT 1").fetchone()
    return {"status": "ok", "service": "choco-craft"}


# =============================================================================
# OWNER / ADMIN CONSOLE ROUTES
# =============================================================================

@app.route("/owner/login", methods=["GET", "POST"])
def owner_login() -> Any:
    if current_admin():
        return redirect(url_for("owner_dashboard"))
    has_owner = bool(get_db().execute("SELECT 1 FROM admins LIMIT 1").fetchone())
    setup_key_available = bool(os.environ.get("OWNER_SETUP_KEY"))
    can_setup = not has_owner and (os.environ.get("FLASK_ENV") != "production" or setup_key_available)
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"), url_for("owner_dashboard"))

    if request.method == "GET":
        return render_template("owner_login.html", can_setup=can_setup, next_url=next_url)

    csrf()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    admin = get_db().execute("SELECT * FROM admins WHERE email=?", (email,)).fetchone()
    if not admin or not check_password_hash(admin["password_hash"], password):
        flash("Invalid owner credentials.", "error")
        return render_template("owner_login.html", can_setup=can_setup, next_url=next_url, email=email), 401

    session["admin_id"] = admin["id"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    flash("Signed in to Choco Craft Atelier Console.", "success")
    return redirect(next_url)


@app.route("/owner/setup", methods=["GET", "POST"])
def owner_setup() -> Any:
    """Create the very first owner without requiring a shell command."""
    if get_db().execute("SELECT 1 FROM admins LIMIT 1").fetchone():
        flash("An owner account already exists. Please sign in.", "error")
        return redirect(url_for("owner_login"))
    setup_key = os.environ.get("OWNER_SETUP_KEY")
    if os.environ.get("FLASK_ENV") == "production" and not setup_key:
        abort(403, "Set OWNER_SETUP_KEY or use the create-admin command to create the first owner.")
    if request.method == "GET":
        return render_template("owner_setup.html", requires_setup_key=bool(setup_key))
    csrf()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirmation = request.form.get("confirm_password", "")
    submitted_key = request.form.get("setup_key", "")
    if not email or "@" not in email or len(password) < 8 or password != confirmation:
        flash("Use a valid email and matching password of at least 8 characters.", "error")
        return render_template("owner_setup.html", requires_setup_key=bool(setup_key)), 400
    if setup_key and not secrets.compare_digest(submitted_key, setup_key):
        flash("The owner setup key is incorrect.", "error")
        return render_template("owner_setup.html", requires_setup_key=True), 403
    db = get_db()
    db.execute("INSERT INTO admins (email, password_hash, created_at) VALUES (?, ?, ?)", (email, generate_password_hash(password), now()))
    db.commit()
    session["admin_id"] = db.execute("SELECT id FROM admins WHERE email=?", (email,)).fetchone()[0]
    session["csrf_token"] = secrets.token_urlsafe(32)
    flash("Owner access is ready.", "success")
    return redirect(url_for("owner_dashboard"))


@app.post("/owner/logout")
@admin_required
def owner_logout() -> Any:
    csrf()
    session.pop("admin_id", None)
    session["csrf_token"] = secrets.token_urlsafe(32)
    flash("Signed out of Atelier Console.", "success")
    return redirect(url_for("home"))


@app.get("/owner")
@admin_required
def owner_dashboard() -> Any:
    db = get_db()
    metrics = {
        "orders": db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "revenue": db.execute("SELECT COALESCE(SUM(total_cents),0) FROM orders WHERE status!='cancelled'").fetchone()[0],
        "low_stock": db.execute("SELECT COUNT(*) FROM products WHERE stock<=5 AND active=1").fetchone()[0],
        "customers": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "subscribers": db.execute("SELECT COUNT(*) FROM subscribers").fetchone()[0],
    }
    return render_template(
        "owner_dashboard.html",
        metrics=metrics,
        orders=db.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 8").fetchall(),
    )


@app.get("/owner/products")
@admin_required
def owner_products() -> Any:
    return render_template("owner_products.html", products=get_db().execute("SELECT * FROM products ORDER BY active DESC, created_at DESC").fetchall())


def save_uploaded_product_image() -> tuple[str | None, str | None]:
    """Save an uploaded product photo to static/uploads and return (public_url, error_message)."""
    file = request.files.get("image_file")
    if not file or not file.filename:
        return None, None
    safe = secure_filename(file.filename)
    ext = Path(safe).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Image must be JPG, PNG, WebP, or GIF."
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_hex(6)}_{safe}"
    file.save(UPLOAD_FOLDER / filename)
    return f"/static/uploads/{filename}", None


def parse_product_form() -> tuple[dict[str, Any] | None, dict[str, Any], list[str]]:
    name = request.form.get("name", "").strip()
    desc = request.form.get("description", "").strip()
    origin = request.form.get("origin", "").strip()
    cacao_raw = request.form.get("cacao_percent", "").strip()
    price_raw = request.form.get("price", "").strip()
    stock_raw = request.form.get("stock", "").strip()
    image_url = request.form.get("image_url", "").strip()

    errors: list[str] = []
    cacao = None
    price = None
    stock = None

    try:
        cacao = int(cacao_raw)
        if not 1 <= cacao <= 100:
            errors.append("Cacao percentage must be between 1 and 100.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid cacao percentage (1–100).")

    try:
        price = float(price_raw)
        if price < 0:
            errors.append("Price cannot be negative.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid price in INR.")

    try:
        stock = int(stock_raw)
        if stock < 0:
            errors.append("Stock cannot be negative.")
    except (ValueError, TypeError):
        errors.append("Please enter a valid stock count.")

    if not name:
        errors.append("Product name is required.")
    if not origin:
        errors.append("Origin terroir is required.")
    if not desc:
        errors.append("Tasting description is required.")

    uploaded_url, upload_err = save_uploaded_product_image()
    if upload_err:
        errors.append(upload_err)

    final_image = uploaded_url or image_url or DEFAULT_PRODUCT_IMAGE

    form_state = {
        "name": name,
        "description": desc,
        "origin": origin,
        "cacao_percent": cacao_raw,
        "price_cents": round(price * 100) if price is not None and price >= 0 else 0,
        "price_raw": price_raw,
        "stock": stock_raw,
        "image_url": final_image,
    }

    if errors:
        return None, form_state, errors

    assert cacao is not None and price is not None and stock is not None
    return {
        "name": name,
        "description": desc,
        "origin": origin,
        "cacao_percent": cacao,
        "price_cents": round(price * 100),
        "stock": stock,
        "image_url": final_image,
    }, form_state, []


@app.route("/owner/products/new", methods=["GET", "POST"])
@admin_required
def owner_new_product() -> Any:
    if request.method == "GET":
        return render_template("owner_product_form.html", product=None)
    csrf()
    data, form_state, errors = parse_product_form()
    if errors or not data:
        for err in errors:
            flash(err, "error")
        return render_template("owner_product_form.html", product=None, form=form_state), 400
    data["slug"] = unique_slug(data["name"])
    get_db().execute(
        "INSERT INTO products (slug,name,description,origin,cacao_percent,price_cents,stock,image_url,created_at) VALUES (:slug,:name,:description,:origin,:cacao_percent,:price_cents,:stock,:image_url,:created_at)",
        {**data, "created_at": now()},
    )
    get_db().commit()
    flash(f"{data['name']} has been published to the storefront.", "success")
    return redirect(url_for("owner_products"))


@app.route("/owner/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def owner_edit_product(product_id: int) -> Any:
    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        abort(404)
    if request.method == "GET":
        return render_template("owner_product_form.html", product=product)
    csrf()
    data, form_state, errors = parse_product_form()
    if errors or not data:
        for err in errors:
            flash(err, "error")
        return render_template("owner_product_form.html", product=product, form=form_state), 400
    data["slug"] = unique_slug(data["name"], product_id)
    db.execute(
        "UPDATE products SET slug=:slug,name=:name,description=:description,origin=:origin,cacao_percent=:cacao_percent,price_cents=:price_cents,stock=:stock,image_url=:image_url WHERE id=:id",
        {**data, "id": product_id},
    )
    db.commit()
    flash(f"{data['name']} has been updated.", "success")
    return redirect(url_for("owner_products"))


@app.post("/owner/products/<int:product_id>/toggle")
@admin_required
def owner_toggle_product(product_id: int) -> Any:
    csrf()
    get_db().execute("UPDATE products SET active=1-active WHERE id=?", (product_id,))
    get_db().commit()
    flash("Product visibility updated.", "success")
    return redirect(url_for("owner_products"))


@app.post("/owner/products/<int:product_id>/delete")
@admin_required
def owner_delete_product(product_id: int) -> Any:
    csrf()
    db = get_db()
    product = db.execute("SELECT name FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        abort(404)
    db.execute("DELETE FROM products WHERE id=?", (product_id,))
    db.commit()
    flash(f"{product['name']} was removed from the collection.", "success")
    return redirect(url_for("owner_products"))


@app.get("/owner/orders")
@admin_required
def owner_orders() -> Any:
    status_filter = request.args.get("status", "").strip()
    db = get_db()
    if status_filter and status_filter in STATUSES:
        orders = db.execute("SELECT * FROM orders WHERE status=? ORDER BY created_at DESC", (status_filter,)).fetchall()
    else:
        status_filter = ""
        orders = db.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
    return render_template("owner_orders.html", orders=orders, status_filter=status_filter)


@app.get("/owner/orders/<int:order_id>")
@admin_required
def owner_order_detail(order_id: int) -> Any:
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        abort(404)
    return render_template(
        "owner_order_detail.html",
        order=order,
        items=db.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall(),
    )


@app.post("/owner/orders/<int:order_id>/status")
@admin_required
def owner_update_status(order_id: int) -> Any:
    csrf()
    status = request.form.get("status")
    if status not in STATUSES:
        abort(400, "Unknown order status.")
    if not get_db().execute("SELECT id FROM orders WHERE id=?", (order_id,)).fetchone():
        abort(404)
    get_db().execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
    get_db().commit()
    flash("Order status updated.", "success")
    return redirect(url_for("owner_order_detail", order_id=order_id))


# =============================================================================
# ERROR HANDLERS & CLI
# =============================================================================

@app.errorhandler(404)
def not_found(_: BaseException) -> Any:
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return render_template("error.html", code=404, title="Page Not Found", message="The allocation or page you requested could not be found in our atelier."), 404


@app.errorhandler(500)
def server_error(_: BaseException) -> Any:
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return render_template("error.html", code=500, title="Atelier Unavailable", message="An unexpected issue occurred. Please refresh or return to the salon."), 500


@app.cli.command("init-db")
def init_db_command() -> None:
    init_db()
    print("Database initialized.")


@app.cli.command("create-admin")
def create_admin_command() -> None:
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or len(password) < 8:
        raise RuntimeError("Set ADMIN_EMAIL and an ADMIN_PASSWORD with at least 8 characters.")
    db = get_db()
    db.execute(
        "INSERT INTO admins (email,password_hash,created_at) VALUES (?,?,?) ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash",
        (email, generate_password_hash(password), now()),
    )
    db.commit()
    print(f"Owner account ready for {email}.")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
