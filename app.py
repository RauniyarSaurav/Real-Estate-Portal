"""EstateHub - Real Estate Portal (Flask + SQLite).

Features: property listings, search & filters, contact owner, favourites,
user accounts and an admin panel (properties / inquiries / users).
"""
import math
import os
import re
import secrets
import sqlite3
from functools import wraps

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import db

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB uploads
UPLOAD_DIR = os.path.join(db.BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}


def _load_secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(db.BASE_DIR, ".secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app.secret_key = _load_secret_key()

PROPERTY_TYPES = ["apartment", "house", "villa", "plot", "commercial"]
LISTING_TYPES = ["sale", "rent"]
FURNISHING = ["unfurnished", "semi-furnished", "furnished"]
PER_PAGE = 9
SORTS = {
    "newest": "id DESC",
    "price_low": "price ASC",
    "price_high": "price DESC",
    "area": "area_sqft DESC",
}


# --------------------------------------------------------------------------- helpers
def get_db():
    if "db" not in g:
        g.db = db.connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, params=(), one=False):
    cur = get_db().execute(sql, params)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def to_int(value, default=None):
    try:
        return int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def safe_next(target):
    """Only allow redirects to local paths (prevents open redirects)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("index")


@app.template_filter("inr")
def inr(value):
    value = int(value or 0)
    def trim(x):
        return ("%.2f" % x).rstrip("0").rstrip(".")
    if value >= 10_000_000:
        return "₹{} Cr".format(trim(value / 10_000_000))
    if value >= 100_000:
        return "₹{} L".format(trim(value / 100_000))
    return "₹{:,}".format(value)


@app.template_filter("datefmt")
def datefmt(value):
    return (value or "")[:10]


@app.template_global()
def prop_img(p):
    img = p["image"]
    if img:
        return img if img.startswith("http") else url_for("static", filename="uploads/" + img)
    return url_for("static", filename="img/{}-{}.svg".format(p["property_type"], p["id"] % 3))


@app.template_global()
def url_with(**changes):
    """Current URL with some query args changed (used for pagination)."""
    args = request.args.to_dict()
    args.update({k: v for k, v in changes.items()})
    args = {k: v for k, v in args.items() if v not in (None, "")}
    return url_for(request.endpoint, **request.view_args, **args)


# --------------------------------------------------------------------------- session / csrf
@app.before_request
def load_user_and_check_csrf():
    g.user = None
    uid = session.get("user_id")
    if uid:
        g.user = query("SELECT * FROM users WHERE id = ?", (uid,), one=True)
        if g.user is None:
            session.pop("user_id", None)
    if request.method == "POST":
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not sent or sent != session.get("csrf"):
            abort(400, "Invalid or missing CSRF token. Please go back, refresh and try again.")


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.context_processor
def inject_globals():
    fav_ids, fav_count = set(), 0
    if g.get("user"):
        rows = query("SELECT property_id FROM favourites WHERE user_id = ?", (g.user["id"],))
        fav_ids = {r["property_id"] for r in rows}
        fav_count = len(fav_ids)
    return {
        "csrf_token": csrf_token,
        "current_user": g.get("user"),
        "fav_ids": fav_ids,
        "fav_count": fav_count,
        "PROPERTY_TYPES": PROPERTY_TYPES,
        "LISTING_TYPES": LISTING_TYPES,
        "FURNISHING": FURNISHING,
    }


def login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if not g.user:
            flash("Please log in to continue.", "info")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*a, **kw)
    return wrapper


def admin_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if not g.user:
            flash("Please log in as admin.", "info")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        if not g.user["is_admin"]:
            abort(403)
        return view(*a, **kw)
    return wrapper


# --------------------------------------------------------------------------- public pages
@app.route("/")
def index():
    featured = query("SELECT * FROM properties WHERE status='active' AND featured=1 ORDER BY id DESC LIMIT 6")
    latest = query("SELECT * FROM properties WHERE status='active' ORDER BY id DESC LIMIT 6")
    cities = query("SELECT city, COUNT(*) AS n FROM properties WHERE status='active' "
                   "GROUP BY city ORDER BY n DESC, city LIMIT 6")
    stats = {
        "properties": query("SELECT COUNT(*) c FROM properties WHERE status='active'", one=True)["c"],
        "cities": query("SELECT COUNT(DISTINCT city) c FROM properties WHERE status='active'", one=True)["c"],
        "users": query("SELECT COUNT(*) c FROM users WHERE is_admin=0", one=True)["c"],
    }
    return render_template("index.html", featured=featured, latest=latest, cities=cities, stats=stats)


def build_filters(args):
    where, params = ["status = 'active'"], []
    q = args.get("q", "").strip()
    if q:
        where.append("(title LIKE ? OR city LIKE ? OR locality LIKE ? OR address LIKE ?)")
        params += ["%" + q + "%"] * 4
    city = args.get("city", "").strip()
    if city:
        where.append("city = ? COLLATE NOCASE")
        params.append(city)
    if args.get("listing_type") in LISTING_TYPES:
        where.append("listing_type = ?")
        params.append(args["listing_type"])
    if args.get("property_type") in PROPERTY_TYPES:
        where.append("property_type = ?")
        params.append(args["property_type"])
    if args.get("furnishing") in FURNISHING:
        where.append("furnishing = ?")
        params.append(args["furnishing"])
    min_price, max_price = to_int(args.get("min_price")), to_int(args.get("max_price"))
    if min_price is not None:
        where.append("price >= ?")
        params.append(min_price)
    if max_price is not None:
        where.append("price <= ?")
        params.append(max_price)
    beds = to_int(args.get("bedrooms"))
    if beds:
        where.append("bedrooms >= ?")
        params.append(beds)
    return " AND ".join(where), params


@app.route("/properties")
def properties():
    where, params = build_filters(request.args)
    order = SORTS.get(request.args.get("sort"), SORTS["newest"])
    page = max(to_int(request.args.get("page"), 1), 1)
    total = query("SELECT COUNT(*) c FROM properties WHERE " + where, params, one=True)["c"]
    pages = max(math.ceil(total / PER_PAGE), 1)
    page = min(page, pages)
    items = query("SELECT * FROM properties WHERE {} ORDER BY {} LIMIT ? OFFSET ?".format(where, order),
                  params + [PER_PAGE, (page - 1) * PER_PAGE])
    cities = [r["city"] for r in query("SELECT DISTINCT city FROM properties WHERE status='active' ORDER BY city")]
    return render_template("properties.html", items=items, total=total, page=page, pages=pages,
                           cities=cities, f=request.args)


@app.route("/property/<int:pid>")
def property_detail(pid):
    p = query("SELECT * FROM properties WHERE id = ?", (pid,), one=True)
    if p is None or (p["status"] != "active" and not (g.user and g.user["is_admin"])):
        abort(404)
    similar = query("SELECT * FROM properties WHERE status='active' AND id != ? AND "
                    "(city = ? OR property_type = ?) AND listing_type = ? ORDER BY (city = ?) DESC, id DESC LIMIT 3",
                    (pid, p["city"], p["property_type"], p["listing_type"], p["city"]))
    return render_template("property.html", p=p, similar=similar, form={})


@app.route("/property/<int:pid>/contact", methods=["POST"])
def contact_owner(pid):
    p = query("SELECT * FROM properties WHERE id = ? AND status='active'", (pid,), one=True)
    if p is None:
        abort(404)
    form = {k: request.form.get(k, "").strip() for k in ("name", "email", "phone", "message")}
    errors = []
    if len(form["name"]) < 2:
        errors.append("Please enter your name.")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", form["email"]):
        errors.append("Please enter a valid email address.")
    if len(re.sub(r"\D", "", form["phone"])) < 10:
        errors.append("Please enter a valid 10-digit phone number.")
    if len(form["message"]) < 5:
        errors.append("Message is too short.")
    if errors:
        for e in errors:
            flash(e, "error")
        similar = []
        return render_template("property.html", p=p, similar=similar, form=form), 400
    get_db().execute(
        "INSERT INTO inquiries (property_id, user_id, name, email, phone, message) VALUES (?,?,?,?,?,?)",
        (pid, g.user["id"] if g.user else None, form["name"], form["email"], form["phone"], form["message"]))
    get_db().commit()
    flash("Your message has been sent to {}. They will contact you soon.".format(p["owner_name"]), "success")
    return redirect(url_for("property_detail", pid=pid) + "#contact")


# --------------------------------------------------------------------------- auth
@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    form = {}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("name", "email", "phone")}
        password = request.form.get("password", "")
        errors = []
        if len(form["name"]) < 2:
            errors.append("Please enter your name.")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", form["email"]):
            errors.append("Please enter a valid email address.")
        if form["phone"] and len(re.sub(r"\D", "", form["phone"])) < 10:
            errors.append("Phone number must have at least 10 digits.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if not errors and query("SELECT 1 FROM users WHERE email = ?", (form["email"].lower(),), one=True):
            errors.append("An account with this email already exists.")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            cur = get_db().execute("INSERT INTO users (name, email, phone, password_hash) VALUES (?,?,?,?)",
                                   (form["name"], form["email"].lower(), form["phone"], generate_password_hash(password)))
            get_db().commit()
            session.clear()
            session["user_id"] = cur.lastrowid
            flash("Welcome to EstateHub, {}!".format(form["name"]), "success")
            return redirect(url_for("index"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    nxt = request.values.get("next", "")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = query("SELECT * FROM users WHERE email = ?", (email,), one=True)
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back, {}!".format(user["name"]), "success")
            if user["is_admin"] and not nxt:
                return redirect(url_for("admin_dashboard"))
            return redirect(safe_next(nxt))
        flash("Invalid email or password.", "error")
    return render_template("login.html", next=nxt)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------- favourites
@app.route("/favourites")
@login_required
def favourites():
    items = query("SELECT p.* FROM properties p JOIN favourites f ON f.property_id = p.id "
                  "WHERE f.user_id = ? ORDER BY f.created_at DESC, p.id DESC", (g.user["id"],))
    return render_template("favourites.html", items=items)


@app.route("/favourite/<int:pid>", methods=["POST"])
def toggle_favourite(pid):
    if not g.user:
        return jsonify(error="login required", login_url=url_for("login")), 401
    if query("SELECT 1 FROM properties WHERE id = ?", (pid,), one=True) is None:
        abort(404)
    conn = get_db()
    exists = query("SELECT 1 FROM favourites WHERE user_id = ? AND property_id = ?", (g.user["id"], pid), one=True)
    if exists:
        conn.execute("DELETE FROM favourites WHERE user_id = ? AND property_id = ?", (g.user["id"], pid))
    else:
        conn.execute("INSERT INTO favourites (user_id, property_id) VALUES (?,?)", (g.user["id"], pid))
    conn.commit()
    count = query("SELECT COUNT(*) c FROM favourites WHERE user_id = ?", (g.user["id"],), one=True)["c"]
    return jsonify(favourited=not exists, count=count)


# --------------------------------------------------------------------------- admin
@app.route("/admin")
@admin_required
def admin_dashboard():
    c = lambda sql: query(sql, one=True)["c"]
    stats = {
        "properties": c("SELECT COUNT(*) c FROM properties"),
        "active": c("SELECT COUNT(*) c FROM properties WHERE status='active'"),
        "users": c("SELECT COUNT(*) c FROM users WHERE is_admin=0"),
        "inquiries": c("SELECT COUNT(*) c FROM inquiries"),
        "new_inquiries": c("SELECT COUNT(*) c FROM inquiries WHERE status='new'"),
        "favourites": c("SELECT COUNT(*) c FROM favourites"),
    }
    recent = query("SELECT i.*, p.title FROM inquiries i JOIN properties p ON p.id = i.property_id "
                   "ORDER BY i.id DESC LIMIT 5")
    top_fav = query("SELECT p.id, p.title, p.city, COUNT(f.user_id) n FROM properties p "
                    "JOIN favourites f ON f.property_id = p.id GROUP BY p.id ORDER BY n DESC LIMIT 5")
    by_city = query("SELECT city, COUNT(*) n FROM properties GROUP BY city ORDER BY n DESC LIMIT 6")
    return render_template("admin/dashboard.html", stats=stats, recent=recent, top_fav=top_fav, by_city=by_city)


@app.route("/admin/properties")
@admin_required
def admin_properties():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    where, params = ["1=1"], []
    if q:
        where.append("(title LIKE ? OR city LIKE ? OR owner_name LIKE ?)")
        params += ["%" + q + "%"] * 3
    if status in ("active", "closed"):
        where.append("status = ?")
        params.append(status)
    items = query("SELECT * FROM properties WHERE {} ORDER BY id DESC".format(" AND ".join(where)), params)
    return render_template("admin/properties.html", items=items, q=q, status=status)


def save_image(file_storage):
    """Validate and store an uploaded image. Returns filename or None."""
    if not file_storage or not file_storage.filename:
        return None
    name = secure_filename(file_storage.filename)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXT:
        raise ValueError("Image must be a PNG, JPG or WEBP file.")
    head = file_storage.stream.read(12)
    file_storage.stream.seek(0)
    is_png = head.startswith(b"\x89PNG")
    is_jpg = head.startswith(b"\xff\xd8")
    is_webp = head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if not (is_png or is_jpg or is_webp):
        raise ValueError("That file does not look like a valid image.")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = "{}.{}".format(secrets.token_hex(8), ext)
    file_storage.save(os.path.join(UPLOAD_DIR, filename))
    return filename


def delete_image(filename):
    if filename and not filename.startswith("http"):
        path = os.path.join(UPLOAD_DIR, os.path.basename(filename))
        if os.path.isfile(path):
            os.remove(path)


def parse_property_form(form):
    data = {
        "title": form.get("title", "").strip(),
        "description": form.get("description", "").strip(),
        "listing_type": form.get("listing_type", ""),
        "property_type": form.get("property_type", ""),
        "price": to_int(form.get("price")),
        "city": form.get("city", "").strip().title(),
        "locality": form.get("locality", "").strip(),
        "address": form.get("address", "").strip(),
        "bedrooms": to_int(form.get("bedrooms"), 0),
        "bathrooms": to_int(form.get("bathrooms"), 0),
        "area_sqft": to_int(form.get("area_sqft"), 0),
        "furnishing": form.get("furnishing", "unfurnished"),
        "owner_name": form.get("owner_name", "").strip(),
        "owner_phone": form.get("owner_phone", "").strip(),
        "owner_email": form.get("owner_email", "").strip(),
        "featured": 1 if form.get("featured") else 0,
        "status": form.get("status", "active"),
    }
    errors = []
    if len(data["title"]) < 5:
        errors.append("Title must be at least 5 characters.")
    if data["listing_type"] not in LISTING_TYPES:
        errors.append("Choose Sale or Rent.")
    if data["property_type"] not in PROPERTY_TYPES:
        errors.append("Choose a property type.")
    if not data["price"] or data["price"] <= 0:
        errors.append("Enter a valid price.")
    if not data["city"]:
        errors.append("City is required.")
    if min(data["bedrooms"], data["bathrooms"], data["area_sqft"]) < 0:
        errors.append("Bedrooms, bathrooms and area cannot be negative.")
    if data["furnishing"] not in FURNISHING:
        data["furnishing"] = "unfurnished"
    if data["status"] not in ("active", "closed"):
        data["status"] = "active"
    if not data["owner_name"] or len(re.sub(r"\D", "", data["owner_phone"])) < 10:
        errors.append("Owner name and a valid 10-digit phone are required.")
    if data["owner_email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", data["owner_email"]):
        errors.append("Owner email is not valid.")
    image_url = form.get("image_url", "").strip()
    if image_url and not re.match(r"^https?://", image_url):
        errors.append("Image URL must start with http:// or https://")
    return data, image_url, errors


@app.route("/admin/properties/new", methods=["GET", "POST"])
@app.route("/admin/properties/<int:pid>/edit", methods=["GET", "POST"])
@admin_required
def admin_property_form(pid=None):
    p = query("SELECT * FROM properties WHERE id = ?", (pid,), one=True) if pid else None
    if pid and p is None:
        abort(404)
    if request.method == "POST":
        data, image_url, errors = parse_property_form(request.form)
        new_image = None
        if not errors:
            try:
                new_image = save_image(request.files.get("image"))
            except ValueError as e:
                errors.append(str(e))
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("admin/property_form.html", p=data | {"id": pid, "image": p["image"] if p else None},
                                   editing=bool(pid)), 400
        image = new_image or image_url or (p["image"] if p else None)
        cols = list(data.keys()) + ["image"]
        vals = list(data.values()) + [image]
        conn = get_db()
        if p:
            conn.execute("UPDATE properties SET {} WHERE id = ?".format(", ".join(c + " = ?" for c in cols)),
                         vals + [pid])
            if (new_image or image_url) and p["image"] and p["image"] != image:
                delete_image(p["image"])
            flash("Property updated.", "success")
        else:
            conn.execute("INSERT INTO properties ({}) VALUES ({})".format(", ".join(cols), ", ".join("?" * len(cols))), vals)
            flash("Property added.", "success")
        conn.commit()
        return redirect(url_for("admin_properties"))
    return render_template("admin/property_form.html", p=p or {}, editing=bool(pid))


@app.route("/admin/properties/<int:pid>/delete", methods=["POST"])
@admin_required
def admin_property_delete(pid):
    p = query("SELECT * FROM properties WHERE id = ?", (pid,), one=True)
    if p is None:
        abort(404)
    get_db().execute("DELETE FROM properties WHERE id = ?", (pid,))
    get_db().commit()
    delete_image(p["image"])
    flash("Property deleted.", "success")
    return redirect(url_for("admin_properties"))


@app.route("/admin/properties/<int:pid>/toggle-featured", methods=["POST"])
@admin_required
def admin_toggle_featured(pid):
    get_db().execute("UPDATE properties SET featured = 1 - featured WHERE id = ?", (pid,))
    get_db().commit()
    return redirect(request.referrer or url_for("admin_properties"))


@app.route("/admin/inquiries")
@admin_required
def admin_inquiries():
    status = request.args.get("status", "")
    sql = ("SELECT i.*, p.title, p.owner_name FROM inquiries i JOIN properties p ON p.id = i.property_id")
    params = []
    if status in ("new", "read"):
        sql += " WHERE i.status = ?"
        params.append(status)
    items = query(sql + " ORDER BY i.id DESC", params)
    return render_template("admin/inquiries.html", items=items, status=status)


@app.route("/admin/inquiries/<int:iid>/read", methods=["POST"])
@admin_required
def admin_inquiry_read(iid):
    get_db().execute("UPDATE inquiries SET status = 'read' WHERE id = ?", (iid,))
    get_db().commit()
    return redirect(request.referrer or url_for("admin_inquiries"))


@app.route("/admin/inquiries/<int:iid>/delete", methods=["POST"])
@admin_required
def admin_inquiry_delete(iid):
    get_db().execute("DELETE FROM inquiries WHERE id = ?", (iid,))
    get_db().commit()
    flash("Inquiry deleted.", "success")
    return redirect(request.referrer or url_for("admin_inquiries"))


@app.route("/admin/users")
@admin_required
def admin_users():
    items = query("SELECT u.*, (SELECT COUNT(*) FROM favourites f WHERE f.user_id = u.id) AS favs, "
                  "(SELECT COUNT(*) FROM inquiries i WHERE i.user_id = u.id) AS inqs "
                  "FROM users u ORDER BY u.is_admin DESC, u.id")
    return render_template("admin/users.html", items=items)


@app.route("/admin/users/<int:uid>/delete", methods=["POST"])
@admin_required
def admin_user_delete(uid):
    if uid == g.user["id"]:
        flash("You cannot delete your own account.", "error")
    else:
        get_db().execute("DELETE FROM users WHERE id = ?", (uid,))
        get_db().commit()
        flash("User deleted.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:uid>/toggle-admin", methods=["POST"])
@admin_required
def admin_user_toggle(uid):
    if uid == g.user["id"]:
        flash("You cannot change your own admin role.", "error")
    else:
        get_db().execute("UPDATE users SET is_admin = 1 - is_admin WHERE id = ?", (uid,))
        get_db().commit()
        flash("User role updated.", "success")
    return redirect(url_for("admin_users"))


# --------------------------------------------------------------------------- errors
@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def http_error(e):
    titles = {400: "Bad request", 403: "Access denied", 404: "Page not found", 413: "File too large (max 5 MB)"}
    return render_template("error.html", code=e.code, title=titles.get(e.code, "Error"),
                           detail=e.description if e.code == 400 else ""), e.code


db.init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
