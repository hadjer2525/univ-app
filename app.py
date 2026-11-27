import os
import time
from functools import wraps
import psycopg2
from flask import Flask, render_template, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")
DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


def get_conn():
    return psycopg2.connect(DATABASE_URL)


def query(sql, params=(), fetch=True):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall() if fetch else None
    conn.commit()
    cur.close()
    conn.close()
    return rows


def init_db():
    for _ in range(30):
        try:
            conn = get_conn()
            break
        except psycopg2.OperationalError:
            time.sleep(2)
    else:
        raise RuntimeError("Database not reachable")
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS departments (id SERIAL PRIMARY KEY, name TEXT NOT NULL, description TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS announcements (id SERIAL PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT NOW())")
    cur.execute("SELECT COUNT(*) FROM departments")
    if cur.fetchone()[0] == 0:
        cur.executemany("INSERT INTO departments (name, description) VALUES (%s, %s)",
                        [("Informatique", "Algorithmique, reseaux et cloud computing."),
                         ("Mathematiques", "Analyse, algebre et statistiques."),
                         ("Physique", "Physique generale et appliquee.")])
    cur.execute("SELECT COUNT(*) FROM announcements")
    if cur.fetchone()[0] == 0:
        cur.execute("INSERT INTO announcements (title, content) VALUES (%s, %s)",
                    ("Rentree universitaire", "La rentree aura lieu le 15 septembre."))
    conn.commit()
    cur.close()
    conn.close()


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    news = query("SELECT title, content, created_at FROM announcements ORDER BY created_at DESC LIMIT 3")
    return render_template("home.html", news=news)


@app.route("/departments")
def departments():
    deps = query("SELECT name, description FROM departments ORDER BY id")
    return render_template("departments.html", deps=deps)


@app.route("/news")
def news():
    items = query("SELECT title, content, created_at FROM announcements ORDER BY created_at DESC")
    return render_template("news.html", items=items)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if request.form["username"] == ADMIN_USER and request.form["password"] == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        error = "Identifiants incorrects"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin")
@login_required
def admin():
    items = query("SELECT id, title, content FROM announcements ORDER BY id DESC")
    return render_template("admin.html", items=items)


@app.route("/admin/add", methods=["POST"])
@login_required
def add():
    query("INSERT INTO announcements (title, content) VALUES (%s, %s)",
          (request.form["title"], request.form["content"]), fetch=False)
    return redirect(url_for("admin"))


@app.route("/admin/edit/<int:id>", methods=["POST"])
@login_required
def edit(id):
    query("UPDATE announcements SET title=%s, content=%s WHERE id=%s",
          (request.form["title"], request.form["content"], id), fetch=False)
    return redirect(url_for("admin"))


@app.route("/admin/delete/<int:id>", methods=["POST"])
@login_required
def delete(id):
    query("DELETE FROM announcements WHERE id=%s", (id,), fetch=False)
    return redirect(url_for("admin"))


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)