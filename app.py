import os
import sqlite3
import secrets
from functools import wraps
from flask import (
    Flask, request, session, redirect,
    url_for, render_template_string, g, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

DB = os.environ.get("DATABASE_PATH", "/tmp/benab.sqlite3")

def database():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db:
        db.close()

def init_db():
    db = database()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        bio TEXT DEFAULT '',
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS follows (
        follower INTEGER,
        following INTEGER,
        UNIQUE(follower, following)
    );

    CREATE TABLE IF NOT EXISTS likes (
        user_id INTEGER,
        post_id INTEGER,
        UNIQUE(user_id, post_id)
    );

    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        post_id INTEGER,
        content TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender INTEGER,
        receiver INTEGER,
        content TEXT NOT NULL,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        post_id INTEGER,
        reason TEXT,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    db.commit()

@app.before_request
def security():
    init_db()

    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)

    if request.method == "POST":
        token = request.form.get("csrf", "")
        if not secrets.compare_digest(token, session.get("csrf", "")):
            abort(400, "درخواست نامعتبر است.")

def csrf():
    return session.get("csrf", "")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

BASE = """
<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BENAB</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#090810;color:#eee;font-family:tahoma,Arial}
header{background:#151020;padding:17px;text-align:center;border-bottom:1px solid #392052}
header h2{color:#bd79ff;margin:0}
nav{display:flex;justify-content:center;gap:15px;flex-wrap:wrap;padding:14px}
a{color:#c48aff;text-decoration:none}
main{max-width:650px;margin:20px auto;padding:12px}
.card{background:#171321;border:1px solid #332343;border-radius:14px;padding:17px;margin-bottom:15px}
input,textarea{width:100%;padding:12px;margin:7px 0;background:#0d0b14;color:white;border:1px solid #514064;border-radius:9px}
textarea{min-height:90px;resize:vertical}
button{background:#8c42c7;color:white;border:0;padding:11px 17px;border-radius:9px;cursor:pointer}
button:hover{background:#a75ce2}
small{color:#aaa}
.muted{color:#aaa}
h3{margin-top:0}
</style>
</head>
<body>
<header><h2>BENAB</h2><small>شبکه اجتماعی شما</small></header>
<nav>
<a href="/">خانه</a>
{% if user %}
<a href="/u/{{ user.username }}">پروفایل</a>
<a href="/messages">پیام‌ها</a>
<form method="post" action="/logout" style="display:inline">
<input type="hidden" name="csrf" value="{{ csrf }}">
<button>خروج</button>
</form>
{% else %}
<a href="/login">ورود</a>
<a href="/register">ثبت‌نام</a>
{% endif %}
</nav>
<main>{{ body|safe }}</main>
</body>
</html>
"""

def page(body):
    user = None
    if session.get("user_id"):
        user = database().execute(
            "SELECT * FROM users WHERE id=?",
            (session["user_id"],)
        ).fetchone()

    return render_template_string(
        BASE,
        body=body,
        user=user,
        csrf=csrf()
    )

@app.route("/")
def home():
    db = database()
    posts = db.execute("""
        SELECT posts.*, users.username,
        (SELECT COUNT(*) FROM likes WHERE post_id=posts.id) AS likes,
        (SELECT COUNT(*) FROM comments WHERE post_id=posts.id) AS comments
        FROM posts JOIN users ON users.id=posts.user_id
        ORDER BY posts.id DESC LIMIT 50
    """).fetchall()

    html = """
    {% if user %}
    <div class="card">
    <h3>چه چیزی در ذهنته؟</h3>
    <form method="post" action="/post">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <textarea name="content" maxlength="2000" required
    placeholder="یک پست بنویس..."></textarea>
    <button>انتشار پست</button>
    </form>
    </div>
    {% endif %}

    {% for p in posts %}
    <div class="card">
    <a href="/u/{{ p.username }}"><b>{{ p.username }}</b></a>
    <p>{{ p.content }}</p>
    <small>{{ p.created }}</small>
    <p>❤️ {{ p.likes }} | 💬 {{ p.comments }}</p>
    <a href="/like/{{ p.id }}">لایک</a> |
    <a href="/post/{{ p.id }}">مشاهده و کامنت</a> |
    <a href="/report/{{ p.id }}">گزارش</a>
    </div>
    {% else %}
    <div class="card">هنوز پستی منتشر نشده است.</div>
    {% endfor %}
    """
    return render_template_string(
        BASE, body=render_template_string(
            html, posts=posts, user=session.get("user_id"),
            csrf=csrf()
        ), user=get_current_user(), csrf=csrf()
    )

def get_current_user():
    if session.get("user_id"):
        return database().execute(
            "SELECT * FROM users WHERE id=?",
            (session["user_id"],)
        ).fetchone()
    return None

@app.route("/register", methods=["GET", "POST"])
def register():
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or len(username) < 3 or len(username) > 24:
            error = "نام کاربری باید بین ۳ تا ۲۴ حرف باشد."
        elif not username.replace("_", "").isalnum():
            error = "نام کاربری فقط می‌تواند شامل حروف، عدد و _ باشد."
        elif len(password) < 8:
            error = "رمز عبور باید حداقل ۸ کاراکتر باشد."
        else:
            try:
                db = database()
                db.execute(
                    "INSERT INTO users(username,password) VALUES(?,?)",
                    (username, generate_password_hash(password))
                )
                db.commit()
                session["user_id"] = db.execute(
                    "SELECT id FROM users WHERE username=?",
                    (username,)
                ).fetchone()["id"]
                return redirect("/")
            except sqlite3.IntegrityError:
                error = "این نام کاربری قبلاً ثبت شده است."

    body = """
    <div class="card">
    <h3>ساخت حساب BENAB</h3>
    <p>{{ error }}</p>
    <form method="post">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <input name="username" placeholder="نام کاربری" required>
    <input name="password" type="password" placeholder="رمز عبور" required>
    <button>ثبت‌نام</button>
    </form>
    </div>
    """
    return page(render_template_string(body, error=error, csrf=csrf()))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = database().execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect("/")
        error = "نام کاربری یا رمز عبور اشتباه است."

    body = """
    <div class="card">
    <h3>ورود به BENAB</h3>
    <p>{{ error }}</p>
    <form method="post">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <input name="username" placeholder="نام کاربری" required>
    <input name="password" type="password" placeholder="رمز عبور" required>
    <button>ورود</button>
    </form>
    </div>
    """
    return page(render_template_string(body, error=error, csrf=csrf()))

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect("/")

@app.route("/post", methods=["POST"])
@login_required
def create_post():
    content = request.form.get("content", "").strip()
    if content and len(content) <= 2000:
        db = database()
        db.execute(
            "INSERT INTO posts(user_id,content) VALUES(?,?)",
            (session["user_id"], content)
        )
        db.commit()
    return redirect("/")

@app.route("/u/<username>")
def profile(username):
    db = database()
    person = db.execute(
        "SELECT * FROM users WHERE username=?",
        (username,)
    ).fetchone()

    if not person:
        abort(404)

    posts = db.execute(
        "SELECT * FROM posts WHERE user_id=? ORDER BY id DESC",
        (person["id"],)
    ).fetchall()

    followers = db.execute(
        "SELECT COUNT(*) AS n FROM follows WHERE following=?",
        (person["id"],)
    ).fetchone()["n"]

    following = db.execute(
        "SELECT COUNT(*) AS n FROM follows WHERE follower=?",
        (person["id"],)
    ).fetchone()["n"]

    is_following = False
    if session.get("user_id"):
        is_following = bool(db.execute(
            "SELECT 1 FROM follows WHERE follower=? AND following=?",
            (session["user_id"], person["id"])
        ).fetchone())

    body = """
    <div class="card">
    <h3>{{ person.username }}</h3>
    <p>{{ person.bio or 'هنوز توضیحی ثبت نشده است.' }}</p>
    <p>دنبال‌کننده: {{ followers }} | دنبال‌شونده: {{ following }}</p>

    {% if own %}
    <form method="post" action="/bio">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <textarea name="bio" maxlength="300" placeholder="درباره خودت بنویس"></textarea>
    <button>ویرایش معرفی</button>
    </form>
    {% elif user %}
    <form method="post" action="/follow/{{ person.id }}">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <button>{{ 'لغو دنبال‌کردن' if is_following else 'دنبال‌کردن' }}</button>
    </form>
    <a href="/message/{{ person.id }}">ارسال پیام</a>
    {% endif %}
    </div>

    {% for p in posts %}
    <div class="card">
    <p>{{ p.content }}</p>
    <small>{{ p.created }}</small><br>
    <a href="/post/{{ p.id }}">مشاهده پست و کامنت‌ها</a>
    </div>
    {% else %}
    <div class="card">هنوز پستی ندارد.</div>
    {% endfor %}
    """
    return page(render_template_string(
        body, person=person, posts=posts,
        followers=followers, following=following,
        own=session.get("user_id") == person["id"],
        user=session.get("user_id"),
        is_following=is_following, csrf=csrf()
    ))

@app.route("/bio", methods=["POST"])
@login_required
def update_bio():
    bio = request.form.get("bio", "").strip()[:300]
    db = database()
    db.execute(
        "UPDATE users SET bio=? WHERE id=?",
        (bio, session["user_id"])
    )
    db.commit()
    return redirect(url_for(
        "profile",
        username=get_current_user()["username"]
    ))

@app.route("/follow/<int:user_id>", methods=["POST"])
@login_required
def follow(user_id):
    if user_id == session["user_id"]:
        return redirect("/")

    db = database()
    exists = db.execute(
        "SELECT 1 FROM follows WHERE follower=? AND following=?",
        (session["user_id"], user_id)
    ).fetchone()

    if exists:
        db.execute(
            "DELETE FROM follows WHERE follower=? AND following=?",
            (session["user_id"], user_id)
        )
    else:
        db.execute(
            "INSERT OR IGNORE INTO follows VALUES(?,?)",
            (session["user_id"], user_id)
        )
    db.commit()

    person = db.execute(
        "SELECT username FROM users WHERE id=?",
        (user_id,)
    ).fetchone()
    return redirect(url_for("profile", username=person["username"]))

@app.route("/like/<int:post_id>")
@login_required
def like(post_id):
    db = database()
    db.execute(
        "INSERT OR IGNORE INTO likes VALUES(?,?)",
        (session["user_id"], post_id)
    )
    db.commit()
    return redirect(request.referrer or "/")

@app.route("/post/<int:post_id>", methods=["GET", "POST"])
def post_detail(post_id):
    db = database()
    post = db.execute("""
        SELECT posts.*, users.username FROM posts
        JOIN users ON users.id=posts.user_id
        WHERE posts.id=?
    """, (post_id,)).fetchone()

    if not post:
        abort(404)

    if request.method == "POST":
        if not session.get("user_id"):
            return redirect("/login")

        content = request.form.get("content", "").strip()
        if content and len(content) <= 500:
            db.execute(
                "INSERT INTO comments(user_id,post_id,content) VALUES(?,?,?)",
                (session["user_id"], post_id, content)
            )
            db.commit()
        return redirect(url_for("post_detail", post_id=post_id))

    comments = db.execute("""
        SELECT comments.*, users.username FROM comments
        JOIN users ON users.id=comments.user_id
        WHERE comments.post_id=? ORDER BY comments.id ASC
    """, (post_id,)).fetchall()

    body = """
    <div class="card">
    <a href="/u/{{ post.username }}">{{ post.username }}</a>
    <p>{{ post.content }}</p>
    <small>{{ post.created }}</small>
    </div>
    <div class="card">
    <h3>کامنت‌ها</h3>
    {% for c in comments %}
    <p><b>{{ c.username }}</b>: {{ c.content }}</p>
    {% else %}<p>هنوز کامنتی نیست.</p>{% endfor %}
    {% if user %}
    <form method="post">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <textarea name="content" maxlength="500" required placeholder="کامنت بنویس..."></textarea>
    <button>ارسال</button>
    </form>
    {% else %}
    <a href="/login">برای کامنت وارد شو</a>
    {% endif %}
    </div>
    """
    return page(render_template_string(
        body, post=post, comments=comments,
        user=session.get("user_id"), csrf=csrf()
    ))

@app.route("/search")
def search():
    q = request.args.get("q", "").strip()[:40]
    users = database().execute(
        "SELECT username FROM users WHERE username LIKE ? LIMIT 30",
        ("%" + q + "%",)
    ).fetchall()

    body = """
    <div class="card">
    <h3>جست‌وجو</h3>
    <form>
    <input name="q" value="{{ q }}" placeholder="نام کاربری">
    <button>جست‌وجو</button>
    </form>
    {% for u in users %}
    <p><a href="/u/{{ u.username }}">{{ u.username }}</a></p>
    {% endfor %}
    </div>
    """
    return page(render_template_string(body, q=q, users=users))

@app.route("/message/<int:user_id>", methods=["GET", "POST"])
@login_required
def message(user_id):
    if user_id == session["user_id"]:
        abort(400)

    db = database()
    recipient = db.execute(
        "SELECT * FROM users WHERE id=?",
        (user_id,)
    ).fetchone()

    if not recipient:
        abort(404)

    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if content and len(content) <= 1000:
            db.execute(
                "INSERT INTO messages(sender,receiver,content) VALUES(?,?,?)",
                (session["user_id"], user_id, content)
            )
            db.commit()
        return redirect(url_for("message", user_id=user_id))

    messages = db.execute("""
        SELECT messages.*, users.username FROM messages
        JOIN users ON users.id=messages.sender
        WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)
        ORDER BY messages.id ASC LIMIT 100
    """, (
        session["user_id"], user_id,
        user_id, session["user_id"]
    )).fetchall()

    body = """
    <div class="card">
    <h3>گفت‌وگو با {{ recipient.username }}</h3>
    {% for m in messages %}
    <p><b>{{ m.username }}:</b> {{ m.content }}</p>
    {% endfor %}
    <form method="post">
    <input type="hidden" name="csrf" value="{{ csrf }}">
    <textarea name="content" maxlength="1000" required placeholder="پیام..."></textarea>
    <button>ارسال پیام</button>
    </form>
    </div>
    """
    return page(render_template_string(
        body, recipient=recipient, messages=messages, csrf=csrf()
    ))

@app.route("/messages")
@login_required
def inbox():
    users = database().execute("""
        SELECT DISTINCT users.id, users.username
        FROM messages
        JOIN users ON users.id =
        CASE WHEN messages.sender=? THEN messages.receiver
             ELSE messages.sender END
        WHERE messages.sender=? OR messages.receiver=?
    """, (
        session["user_id"],
        session["user_id"],
        session["user_id"]
    )).fetchall()

    body = """
    <div class="card">
    <h3>پیام‌های خصوصی</h3>
    {% for u in users %}
    <p><a href="/message/{{ u.id }}">{{ u.username }}</a></p>
    {% else %}
    <p>هنوز گفت‌وگویی نداری.</p>
    {% endfor %}
    </div>
    """
    return page(render_template_string(body, users=users))

@app.route("/report/<int:post_id>")
@login_required
def report(post_id):
    db = database()
    db.execute(
        "INSERT INTO reports(user_id,post_id,reason) VALUES(?,?,?)",
        (session["user_id"], post_id, "گزارش کاربر")
    )
    db.commit()
    return page("<div class='card'>گزارش ثبت شد. ممنون از اطلاع‌رسانی شما.</div>")

@app.route("/healthz")
def health():
    return {"status": "ok", "app": "BENAB"}

@app.errorhandler(404)
def not_found(error):
    return page("<div class='card'>صفحه پیدا نشد.</div>"), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
