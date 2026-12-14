import os, sqlite3, uuid
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "medicare.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT, price REAL NOT NULL, stock INTEGER NOT NULL DEFAULT 0,
            category_id INTEGER, requires_prescription INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(category_id) REFERENCES categories(id)
        );
        CREATE TABLE IF NOT EXISTS addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            address TEXT NOT NULL, phone TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS prescriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            filename TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Pending',
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            total REAL NOT NULL, status TEXT NOT NULL DEFAULT 'Placed',
            payment_method TEXT NOT NULL, payment_status TEXT NOT NULL DEFAULT 'Pending',
            address TEXT NOT NULL, phone TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY(order_id) REFERENCES orders(id),
            FOREIGN KEY(medicine_id) REFERENCES medicines(id)
        );
        """)
        columns = [row["name"] for row in con.execute(
            "PRAGMA table_info(medicines)"
)]

        if "image" not in columns:
            con.execute("ALTER TABLE medicines ADD COLUMN image TEXT")

        
    if not con.execute("SELECT id FROM users WHERE email=?", ("admin@medicare.com",)).fetchone():
        con.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                        ("Administrator", "admin@medicare.com", generate_password_hash("Admin@123"), "admin", datetime.now().isoformat(timespec="seconds")))
    if con.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
        con.executemany("INSERT INTO categories(name) VALUES(?)", [("Pain Relief",), ("Vitamins",), ("Personal Care",), ("Prescription Medicines",)])
    if con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0] == 0:
            cats = {r["name"]: r["id"] for r in con.execute("SELECT * FROM categories")}
            sample = [
                ("Paracetamol 500mg", "For relief of mild to moderate pain and fever. Use as directed.", 25, 100, cats["Pain Relief"], 0),
                ("Vitamin C Tablets", "Vitamin C supplement.", 120, 50, cats["Vitamins"], 0),
                ("Antiseptic Liquid", "Antiseptic for external use.", 85, 40, cats["Personal Care"], 0),
                ("Amoxicillin 500mg", "Prescription-only medicine. Pharmacist verification required.", 95, 25, cats["Prescription Medicines"], 1),
            ]
            con.executemany("INSERT INTO medicines(name,description,price,stock,category_id,requires_prescription) VALUES(?,?,?,?,?,?)", sample)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id") or session.get("role") != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    if not session.get("user_id"):
        return None
    with db() as con:
        return con.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

@app.route("/")
def index():
    with db() as con:
        medicines = con.execute("""SELECT m.*, c.name category FROM medicines m
            LEFT JOIN categories c ON c.id=m.category_id ORDER BY m.id DESC LIMIT 8""").fetchall()
    return render_template("index.html", page="home", medicines=medicines)

@app.route("/medicines")
def medicines():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    with db() as con:
        categories = con.execute("SELECT * FROM categories ORDER BY name").fetchall()
        sql = """SELECT m.*, c.name category FROM medicines m LEFT JOIN categories c
                 ON c.id=m.category_id WHERE m.name LIKE ?"""
        args = [f"%{q}%"]
        if category.isdigit():
            sql += " AND m.category_id=?"
            args.append(int(category))
        sql += " ORDER BY m.name"
        rows = con.execute(sql, args).fetchall()
    return render_template("index.html", page="medicines", medicines=rows, categories=categories, q=q, selected_category=category)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email, password = request.form["name"].strip(), request.form["email"].strip().lower(), request.form["password"]
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                                (name, email, generate_password_hash(password), "customer", datetime.now().isoformat(timespec="seconds")))
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email address is already registered.", "danger")
    return render_template("index.html", page="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email, password = request.form["email"].strip().lower(), request.form["password"]
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"], session["role"], session["name"] = user["id"], user["role"], user["name"]
            return redirect(url_for("admin_dashboard" if user["role"] == "admin" else "index"))
        flash("Invalid email or password.", "danger")
    return render_template("index.html", page="login")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    # If already logged in as admin
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with db() as con:
            user = con.execute(
                "SELECT * FROM users WHERE email=?",
                (email,)
            ).fetchone()

        if user and check_password_hash(
            user["password_hash"], password
        ) and user["role"] == "admin":

            session.clear()
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            session["name"] = user["name"]

            flash("Admin login successful.", "success")
            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin email or password.", "danger")

    return render_template("admin/admin_login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/add-to-cart/<int:medicine_id>", methods=["POST"])
@login_required
def add_to_cart(medicine_id):
    quantity = max(1, min(int(request.form.get("quantity", 1)), 20))
    with db() as con:
        med = con.execute("SELECT * FROM medicines WHERE id=?", (medicine_id,)).fetchone()
    if not med or med["stock"] < quantity:
        flash("Medicine is unavailable or stock is insufficient.", "danger")
    else:
        cart = session.get("cart", {})
        key = str(medicine_id)
        cart[key] = min(20, int(cart.get(key, 0)) + quantity)
        session["cart"] = cart
        flash("Added to cart.", "success")
    return redirect(request.referrer or url_for("medicines"))

@app.route("/cart")
@login_required
def cart():
    cart_data, total = [], 0
    with db() as con:
        for mid, qty in session.get("cart", {}).items():
            med = con.execute("SELECT * FROM medicines WHERE id=?", (int(mid),)).fetchone()
            if med:
                line = med["price"] * qty
                cart_data.append({"medicine": med, "quantity": qty, "line_total": line})
                total += line
    return render_template("index.html", page="cart", items=cart_data, total=total)

@app.route("/cart/update", methods=["POST"])
@login_required
def update_cart():
    cart = session.get("cart", {})
    for mid in list(cart):
        try:
            qty = int(request.form.get(f"qty_{mid}", 0))
        except ValueError:
            qty = 0
        if qty <= 0:
            cart.pop(mid, None)
        else:
            cart[mid] = min(qty, 20)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/prescription", methods=["GET", "POST"])
@login_required
def prescription():
    if request.method == "POST":
        file = request.files.get("prescription")
        if not file or not file.filename:
            flash("Choose a prescription file.", "danger")
        elif "." not in file.filename or file.filename.rsplit(".", 1)[1].lower() not in ALLOWED_EXTENSIONS:
            flash("Allowed formats: PDF, PNG, JPG, JPEG.", "danger")
        else:
            ext = file.filename.rsplit(".", 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(UPLOAD_DIR, filename))
            with db() as con:
                con.execute("INSERT INTO prescriptions(user_id,filename,status,uploaded_at) VALUES(?,?,?,?)",
                            (session["user_id"], filename, "Pending", datetime.now().isoformat(timespec="seconds")))
            flash("Prescription uploaded for pharmacist review.", "success")
            return redirect(url_for("prescription"))
    with db() as con:
        rows = con.execute("SELECT * FROM prescriptions WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
    return render_template("index.html", page="prescription", prescriptions=rows)

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart_items, total, needs_rx = [], 0, False
    with db() as con:
        for mid, qty in session.get("cart", {}).items():
            med = con.execute("SELECT * FROM medicines WHERE id=?", (int(mid),)).fetchone()
            if med:
                if med["stock"] < qty:
                    flash(f"Insufficient stock for {med['name']}.", "danger")
                    return redirect(url_for("cart"))
                cart_items.append((med, qty))
                total += med["price"] * qty
                needs_rx = needs_rx or bool(med["requires_prescription"])
    if not cart_items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("medicines"))
    if request.method == "POST":
        address, phone = request.form["address"].strip(), request.form["phone"].strip()
        method = request.form["payment_method"]
        if method not in ("COD", "Demo Online Payment") or not address or not phone:
            flash("Enter a valid delivery address, phone number and payment method.", "danger")
        elif needs_rx:
            with db() as con:
                approved = con.execute("SELECT id FROM prescriptions WHERE user_id=? AND status='Approved' LIMIT 1", (session["user_id"],)).fetchone()
            if not approved:
                flash("This cart contains prescription medicine. Upload a prescription and wait for pharmacist approval.", "danger")
                return redirect(url_for("prescription"))
            else:
                return place_order(cart_items, total, address, phone, method)
        else:
            return place_order(cart_items, total, address, phone, method)
    return render_template("index.html", page="checkout", items=cart_items, total=total, needs_rx=needs_rx)

def place_order(items, total, address, phone, method):
    with db() as con:
        cur = con.execute("""INSERT INTO orders(user_id,total,status,payment_method,payment_status,address,phone,created_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (session["user_id"], total, "Placed", method, "Pending" if method == "COD" else "Demo Paid", address, phone, datetime.now().isoformat(timespec="seconds")))
        order_id = cur.lastrowid
        for med, qty in items:
            con.execute("INSERT INTO order_items(order_id,medicine_id,quantity,unit_price) VALUES(?,?,?,?)",
                        (order_id, med["id"], qty, med["price"]))
            con.execute("UPDATE medicines SET stock=stock-? WHERE id=?", (qty, med["id"]))
    session["cart"] = {}
    flash(f"Order #{order_id} placed successfully.", "success")
    return redirect(url_for("my_orders"))

@app.route("/orders")
@login_required
def my_orders():
    with db() as con:
        orders = con.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
        items = {}
        for order in orders:
            items[order["id"]] = con.execute("""SELECT oi.*, m.name FROM order_items oi
                JOIN medicines m ON m.id=oi.medicine_id WHERE oi.order_id=?""", (order["id"],)).fetchall()
    return render_template("index.html", page="orders", orders=orders, items=items)

@app.route("/admin")
@admin_required
def admin_dashboard():
    with db() as con:
        stats = {
            "medicines": con.execute("SELECT COUNT(*) FROM medicines").fetchone()[0],
            "orders": con.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "pending_rx": con.execute("SELECT COUNT(*) FROM prescriptions WHERE status='Pending'").fetchone()[0],
            "sales": con.execute("SELECT COALESCE(SUM(total),0) FROM orders").fetchone()[0]
        }
        recent = con.execute("""SELECT o.*,u.name customer FROM orders o JOIN users u ON u.id=o.user_id
                                ORDER BY o.id DESC LIMIT 8""").fetchall()
    return render_template("index.html", page="admin_dashboard", stats=stats, orders=recent)

@app.route("/admin/medicines", methods=["GET", "POST"])
@admin_required
def admin_medicines():
    with db() as con:
        if request.method == "POST":
            name = request.form["name"].strip()
            description = request.form.get("description", "").strip()
            try:
                price, stock, cat = float(request.form["price"]), int(request.form["stock"]), int(request.form["category_id"])
                if price < 0 or stock < 0: raise ValueError()
                con.execute("""INSERT INTO medicines(name,description,price,stock,category_id,requires_prescription)
                    VALUES(?,?,?,?,?,?)""", (name, description, price, stock, cat, int("requires_prescription" in request.form)))
                flash("Medicine added.", "success")
            except (ValueError, sqlite3.IntegrityError):
                flash("Please check the medicine details.", "danger")
            return redirect(url_for("admin_medicines"))
        meds = con.execute("SELECT m.*,c.name category FROM medicines m LEFT JOIN categories c ON c.id=m.category_id ORDER BY m.id DESC").fetchall()
        cats = con.execute("SELECT * FROM categories ORDER BY name").fetchall()
    return render_template("index.html", page="admin_medicines", medicines=meds, categories=cats)


@app.route("/admin/medicines/<int:mid>/edit", methods=["POST"])
@admin_required
def edit_medicine(mid):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    try:
        price = float(request.form["price"])
        category_id = int(request.form["category_id"])

        if not name or price < 0:
            raise ValueError()

        with db() as con:
            con.execute("""
                UPDATE medicines
                SET name=?, description=?, price=?,
                    category_id=?, requires_prescription=?
                WHERE id=?
            """, (
                name,
                description,
                price,
                category_id,
                int("requires_prescription" in request.form),
                mid
            ))

        flash("Medicine updated successfully.", "success")

    except (ValueError, KeyError):
        flash("Please enter valid medicine details.", "danger")

    return redirect(url_for("admin_medicines"))


@app.route("/admin/medicines/<int:mid>/delete", methods=["POST"])
@admin_required
def delete_medicine(mid):
    try:
        with db() as con:
            con.execute("DELETE FROM medicines WHERE id=?", (mid,))

        flash("Medicine deleted successfully.", "success")

    except sqlite3.IntegrityError:
        flash(
            "Cannot delete this medicine because it is linked to an existing order.",
            "danger"
        )

    return redirect(url_for("admin_medicines"))


@app.route("/admin/medicines/<int:mid>/stock", methods=["POST"])
@admin_required
def update_stock(mid):
    try:
        stock = max(0, int(request.form["stock"]))
        with db() as con:
            con.execute("UPDATE medicines SET stock=? WHERE id=?", (stock, mid))
        flash("Stock updated.", "success")
    except ValueError:
        flash("Invalid stock value.", "danger")
    return redirect(url_for("admin_medicines"))

@app.route("/admin/prescriptions")
@admin_required
def admin_prescriptions():
    with db() as con:
        rows = con.execute("""SELECT p.*,u.name customer,u.email FROM prescriptions p
            JOIN users u ON u.id=p.user_id ORDER BY p.id DESC""").fetchall()
    return render_template("index.html", page="admin_prescriptions", prescriptions=rows)

@app.route("/admin/prescriptions/<int:pid>/<action>", methods=["POST"])
@admin_required
def review_prescription(pid, action):
    status = {"approve": "Approved", "reject": "Rejected"}.get(action)
    if not status: abort(404)
    with db() as con:
        con.execute("UPDATE prescriptions SET status=? WHERE id=?", (status, pid))
    flash(f"Prescription marked {status.lower()}.", "success")
    return redirect(url_for("admin_prescriptions"))

@app.route("/admin/uploads/<path:filename>")
@admin_required
def admin_upload(filename):
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=False)

@app.route("/admin/orders")
@admin_required
def admin_orders():
    with db() as con:
        orders = con.execute("""SELECT o.*,u.name customer FROM orders o JOIN users u ON u.id=o.user_id
                                ORDER BY o.id DESC""").fetchall()
    return render_template("index.html", page="admin_orders", orders=orders)

@app.route("/admin/orders/<int:oid>/status", methods=["POST"])
@admin_required
def update_order_status(oid):
    status = request.form.get("status")
    allowed = {"Placed", "Confirmed", "Packed", "Shipped", "Delivered", "Cancelled"}
    if status not in allowed: abort(400)
    with db() as con:
        con.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
    flash("Order status updated.", "success")
    return redirect(url_for("admin_orders"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("index.html", page="error403"), 403

@app.errorhandler(413)
def too_large(_):
    flash("File too large. Maximum upload size is 8 MB.", "danger")
    return redirect(url_for("prescription"))

init_db()

if __name__ == "__main__":
    app.run(debug=True)
