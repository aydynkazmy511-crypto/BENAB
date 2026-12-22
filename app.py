import os
import re
import sqlite3
import secrets
from functools import wraps
from flask import Flask, request, redirect, url_for, session, render_template_string, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
    PERMANENT_SESSION_LIFETIME=604800,
)

DB_PATH = os.environ.get("DB_PATH", "/tmp/benab.sqlite3")

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

with connect() as con:
    con.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

def token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]

def valid_post():
    saved = session.get("_csrf", "")
    sent = request.form.get("_csrf", "")
    return bool(saved) and secrets.compare_digest(saved, sent)

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

PAGE = """
<!doctype html><html lang="fa" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BENAB</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#090812;color:#f5efff;font-family:Tahoma,Arial}
header{padding:18px 22px;border-bottom:1px solid #302442;display:flex;justify-content:space-between}
a{color:#d2aaff;text-decoration:none}.logo{font-size:25px;font-weight:bold}
nav a{margin-right:14px;font-size:14px}
main{width:min(440px,92%);margin:45px auto;background:#151020;border:1px solid #352746;border-radius:18px;padding:25px}
h1{color:#c99aff;font-size:24px}p{line-height:1.9;color:#c9bdd9}
label{font-size:14px}input{width:100%;padding:14px;margin:8px 0 16px;border:1px solid #49385d;border-radius:10px;background:#0b0912;color:white}
button{width:100%;padding:14px;background:#9c65e5;color:white;border:0;border-radius:10px;font-size:16px}
.note{background:#281d38;padding:10px;border-radius:9px;margin:12px auto;width:min(440px,92%)}
.small{font-size:13px}
</style></head><body>
<header><a class="logo" href="/">BENAB</a><nav>
{% if username %}<a href="/profile">پروفایل</a><a href="/logout">خروج</a>
{% else %}<a href="/login">ورود</a><a href="/register">ثبت‌نام</a>{% endif %}
</nav></header>
{% with msgs=get_flashed_messages() %}{% for m in msgs %}<div class="note">{{m}}</div>{% endfor %}{% endwith %}
{{ content|safe }}</body></html>
"""

def page(content):
    return render_template_string(PAGE, content=content, username=session.get("username"))

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("profile"))
    return page("""
    <main><h1>به دنیای بناب خوش آمدید</h1>
    <p>شبکه اجتماعی بناب در حال راه‌اندازی است.</p>
    <p><a href="/register">ساخت حساب کاربری</a></p>
    <p class="small">حساب داری؟ <a href="/login">وارد شو</a></p></main>
    """)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not valid_post():
            flash("درخواست معتبر نیست؛ صفحه را تازه‌سازی کن.")
            return redirect(url_for("register"))
        username = request.form.get("username", "").strip().lower()
        display = request.form.get("display_name", "").strip()
        password = request.form.get("password", "")
        if not re.fullmatch(r"[a-z0-9_]{3,20}", username):
            flash("نام کاربری باید ۳ تا ۲۰ حرف انگلیسی، عدد یا زیرخط باشد.")
        elif not display or len(display) > 40:
            flash("نام نمایشی را وارد کن؛ حداکثر ۴۰ نویسه.")
        elif len(password) < 8:
            flash("رمز عبور باید حداقل ۸ نویسه باشد.")
        else:
            try:
                with connect() as con:
                    cur = con.execute(
                        "INSERT INTO users(username,display_name,password_hash) VALUES(?,?,?)",
                        (username, display, generate_password_hash(password))
                    )
                    session.clear()
                    session["user_id"] = cur.lastrowid
                    session["username"] = username
                    session.permanent = True
                return redirect(url_for("profile"))
            except sqlite3.IntegrityError:
                flash("این نام کاربری قبلاً گرفته شده است.")
    return page("""
    <main><h1>ثبت‌نام در بناب</h1><form method="post">
    <input type="hidden" name="_csrf" value="{{ token }}">
    <label>نام نمایشی</label><input name="display_name" maxlength="40" required>
    <label>نام کاربری انگلیسی</label><input name="username" minlength="3" maxlength="20" pattern="[A-Za-z0-9_]+" required>
    <label>رمز عبور (حداقل ۸ نویسه)</label><input type="password" name="password" minlength="8" required>
    <button>ساخت حساب</button></form>
    <p class="small">حساب داری؟ <a href="/login">ورود</a></p></main>
    """.replace('value="{{ token }}"', 'value="' + token() + '"'))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not valid_post():
            flash("درخواست معتبر نیست؛ صفحه را تازه‌سازی کن.")
            return redirect(url_for("login"))
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        with connect() as con:
            user = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session.permanent = True
            return redirect(url_for("profile"))
        flash("نام کاربری یا رمز عبور اشتباه است.")
    return page("""
    <main><h1>ورود به بناب</h1><form method="post">
    <input type="hidden" name="_csrf" value="{{ token }}">
    <label>نام کاربری</label><input name="username" required>
    <label>رمز عبور</label><input type="password" name="password" required>
    <button>ورود</button></form>
    <p class="small">حساب نداری؟ <a href="/register">ثبت‌نام</a></p></main>
    """.replace('value="{{ token }}"', 'value="' + token() + '"'))

@app.route("/profile")
@login_required
def profile():
    with connect() as con:
        user = con.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if not user:
        session.clear()
        return redirect(url_for("login"))
    content = render_template_string("""
    <main><h1>پروفایل من</h1><p>خوش آمدی، {{ user["display_name"] }}!</p>
    <p>نام کاربری: @{{ user["username"] }}</p>
    <p class="small">عضویت: {{ user["created_at"] }}</p>
    <p>حساب تو ساخته شد. امکانات بعدی بناب در حال توسعه‌اند.</p></main>
    """, user=user)
    return page(content)

@app.route("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/healthz")
def health():
    return "OK"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
