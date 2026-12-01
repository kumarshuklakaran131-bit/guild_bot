import os
import sqlite3
from functools import wraps
from flask import (
    Blueprint,
    request,
    redirect,
    url_for,
    session,
    render_template_string,
    flash,
)
from werkzeug.security import generate_password_hash, check_password_hash

admin_bp = Blueprint("admin_bp", __name__, url_prefix="/admin-panel")

ADMIN_DB = os.environ.get("ADMIN_DB_PATH", "admin_control.db")
ADMIN_USER = os.environ.get("ADMIN_USER", "karan")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "karan@16")


def _db():
    conn = sqlite3.connect(ADMIN_DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_admin_db():
    with _db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 0.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS support_config (
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admin_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        defaults = {
            "telegram_support": "https://t.me/your_support",
            "whatsapp_support": "https://wa.me/919999999999",
            "notice": "Admin support active.",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO support_config (k, v) VALUES (?, ?)", (k, v))

        # Ensure default admin account exists in a separate auth check
        conn.commit()


def _log(action: str, detail: str):
    with _db() as conn:
        conn.execute("INSERT INTO admin_logs (action, detail) VALUES (?, ?)", (action, detail))
        conn.commit()


def _is_admin():
    return session.get("is_panel_admin") is True


def admin_auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not _is_admin():
            flash("Admin login zaroori hai.", "err")
            return redirect(url_for("admin_bp.login"))
        return fn(*args, **kwargs)

    return wrapper


STYLE = """
<style>
  body { font-family: Arial, sans-serif; background:#0b0f19; color:#f1f5f9; margin:0; padding:20px; }
  .box { max-width:920px; margin:0 auto; }
  .card { background:#131b2e; border:1px solid #25324d; border-radius:12px; padding:18px; margin-bottom:16px; }
  h2, h3 { margin-top:0; color:#38bdf8; }
  input, select { width:100%; padding:10px; margin:6px 0 12px; border-radius:8px; border:1px solid #334155; background:#0a101d; color:#fff; box-sizing:border-box; }
  button, a.btn { background:#2563eb; color:#fff; border:none; padding:10px 14px; border-radius:8px; text-decoration:none; font-weight:bold; cursor:pointer; display:inline-block; }
  .green { background:#16a34a; }
  .red { background:#dc2626; }
  table { width:100%; border-collapse:collapse; }
  th, td { padding:9px; border-bottom:1px solid #25324d; text-align:left; font-size:14px; }
  .msg { padding:10px; border-radius:8px; margin-bottom:12px; background:#172554; border-left:4px solid #38bdf8; }
  .msg.err { background:#450a0a; border-left-color:#ef4444; }
  .row { display:grid; grid-template-columns:repeat(auto-fit, minmax(270px, 1fr)); gap:14px; }
</style>
"""

LOGIN_HTML = STYLE + """
<div class="box" style="max-width:420px;">
  <div class="card">
    <h2>Admin Control Login</h2>
    {% for cat, m in get_flashed_messages(with_categories=true) %}
      <div class="msg {{ cat }}">{{ m }}</div>
    {% endfor %}
    <form method="POST">
      <label>Admin Username</label>
      <input type="text" name="username" required>
      <label>Admin Password</label>
      <input type="password" name="password" required>
      <button type="submit" style="width:100%;">Login</button>
    </form>
  </div>
</div>
"""

PANEL_HTML = STYLE + """
<div class="box">
  <div class="card" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
    <h2>Admin Control Center</h2>
    <a href="{{ url_for('admin_bp.logout') }}" class="btn red">Logout</a>
  </div>

  {% for cat, m in get_flashed_messages(with_categories=true) %}
    <div class="msg {{ cat }}">{{ m }}</div>
  {% endfor %}

  <div class="row">
    <div class="card">
      <h3>Create User</h3>
      <form method="POST" action="{{ url_for('admin_bp.create_user') }}">
        <label>Username</label>
        <input type="text" name="username" required placeholder="e.g. player1">
        <label>Initial Balance</label>
        <input type="number" step="0.01" name="balance" value="0" required>
        <button type="submit" class="green" style="width:100%;">Add User</button>
      </form>
    </div>

    <div class="card">
      <h3>Add / Deduct Balance</h3>
      <form method="POST" action="{{ url_for('admin_bp.update_balance') }}">
        <label>User</label>
        <select name="username" required>
          {% for u in users %}
            <option value="{{ u['username'] }}">{{ u['username'] }} (Bal: {{ u['balance'] }})</option>
          {% endfor %}
        </select>
        <label>Amount (+ add / - deduct)</label>
        <input type="number" step="0.01" name="amount" required placeholder="e.g. 50 or -20">
        <label>Note</label>
        <input type="text" name="note" value="Manual adjustment" required>
        <button type="submit" style="width:100%;">Update Balance</button>
      </form>
    </div>
  </div>

  <div class="card">
    <h3>Telegram & WhatsApp Support Settings</h3>
    <form method="POST" action="{{ url_for('admin_bp.update_support') }}">
      <label>Telegram Support Link</label>
      <input type="text" name="telegram_support" value="{{ cfg.get('telegram_support', '') }}" required>
      <label>WhatsApp Support Link</label>
      <input type="text" name="whatsapp_support" value="{{ cfg.get('whatsapp_support', '') }}" required>
      <label>Notice Banner</label>
      <input type="text" name="notice" value="{{ cfg.get('notice', '') }}" required>
      <button type="submit" class="green" style="width:100%;">Save Support Settings</button>
    </form>
  </div>

  <div class="card">
    <h3>Users</h3>
    <table>
      <tr><th>ID</th><th>Username</th><th>Balance</th></tr>
      {% for u in users %}
        <tr><td>{{ u['id'] }}</td><td>{{ u['username'] }}</td><td>{{ u['balance'] }}</td></tr>
      {% else %}
        <tr><td colspan="3">Abhi koi user nahi hai.</td></tr>
      {% endfor %}
    </table>
  </div>

  <div class="card">
    <h3>Recent Admin Logs</h3>
    <table>
      <tr><th>Action</th><th>Detail</th><th>Time</th></tr>
      {% for l in logs %}
        <tr><td>{{ l['action'] }}</td><td>{{ l['detail'] }}</td><td>{{ l['created_at'] }}</td></tr>
      {% else %}
        <tr><td colspan="3">Koi log nahi hai.</td></tr>
      {% endfor %}
    </table>
  </div>
</div>
"""


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    init_admin_db()
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "")
        # Verify against configured admin credentials
        valid_user = (u == ADMIN_USER)
        valid_pass = (p == ADMIN_PASS)
        if valid_user and valid_pass:
            session["is_panel_admin"] = True
            session["admin_name"] = u
            _log("LOGIN", f"Admin '{u}' logged in")
            return redirect(url_for("admin_bp.dashboard"))
        flash("Invalid admin credentials.", "err")
    return render_template_string(LOGIN_HTML)


@admin_bp.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("admin_bp.login"))


@admin_bp.route("/")
@admin_auth_required
def dashboard():
    init_admin_db()
    with _db() as conn:
        users = conn.execute("SELECT id, username, balance FROM admin_users ORDER BY id DESC").fetchall()
        logs = conn.execute("SELECT action, detail, created_at FROM admin_logs ORDER BY id DESC LIMIT 25").fetchall()
        cfg = {r["k"]: r["v"] for r in conn.execute("SELECT k, v FROM support_config").fetchall()}
    return render_template_string(PANEL_HTML, users=users, logs=logs, cfg=cfg)


@admin_bp.route("/create-user", methods=["POST"])
@admin_auth_required
def create_user():
    init_admin_db()
    username = request.form.get("username", "").strip()
    try:
        balance = float(request.form.get("balance", "0"))
    except ValueError:
        flash("Valid balance daalo.", "err")
        return redirect(url_for("admin_bp.dashboard"))

    if not username:
        flash("Username empty nahi ho sakta.", "err")
        return redirect(url_for("admin_bp.dashboard"))

    try:
        with _db() as conn:
            conn.execute(
                "INSERT INTO admin_users (username, password_hash, balance) VALUES (?, ?, ?)",
                (username, generate_password_hash("default-user-pass"), balance),
            )
            conn.commit()
        _log("CREATE_USER", f"User '{username}' created with balance {balance}")
        flash(f"User '{username}' add ho gaya.", "info")
    except sqlite3.IntegrityError:
        flash("Yeh username pehle se maujood hai.", "err")

    return redirect(url_for("admin_bp.dashboard"))


@admin_bp.route("/update-balance", methods=["POST"])
@admin_auth_required
def update_balance():
    init_admin_db()
    username = request.form.get("username", "").strip()
    note = request.form.get("note", "Manual adjustment").strip()
    try:
        amount = float(request.form.get("amount", "0"))
    except ValueError:
        flash("Valid amount daalo.", "err")
        return redirect(url_for("admin_bp.dashboard"))

    with _db() as conn:
        cur = conn.execute(
            "UPDATE admin_users SET balance = balance + ? WHERE username = ?",
            (amount, username),
        )
        conn.commit()
        if cur.rowcount == 0:
            flash("User nahi mila.", "err")
            return redirect(url_for("admin_bp.dashboard"))

    _log("BALANCE", f"{username}: {amount:+} ({note})")
    flash(f"{username} ka balance {amount:+} se update ho gaya.", "info")
    return redirect(url_for("admin_bp.dashboard"))


@admin_bp.route("/update-support", methods=["POST"])
@admin_auth_required
def update_support():
    init_admin_db()
    tg = request.form.get("telegram_support", "").strip()
    wa = request.form.get("whatsapp_support", "").strip()
    notice = request.form.get("notice", "").strip()

    with _db() as conn:
        for k, v in [("telegram_support", tg), ("whatsapp_support", wa), ("notice", notice)]:
            conn.execute("INSERT OR REPLACE INTO support_config (k, v) VALUES (?, ?)", (k, v))
        conn.commit()

    _log("SUPPORT", f"TG={tg} | WA={wa}")
    flash("Telegram & WhatsApp support links save ho gaye.", "info")
    return redirect(url_for("admin_bp.dashboard"))


def get_support_links():
    init_admin_db()
    with _db() as conn:
        return {r["k"]: r["v"] for r in conn.execute("SELECT k, v FROM support_config").fetchall()}
