import os
import re
import socket
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from functools import wraps
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = os.getenv("DB_PATH", "/var/lib/advisory/data/advisory.db")
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)

STUDENT_ACCOUNT = {
    "email": os.getenv("STUDENT_EMAIL", "student@example.test").strip().lower(),
    "password_hash": generate_password_hash(
        os.getenv("STUDENT_PASSWORD", "StudentDemo123!")
    ),
    "name": os.getenv("STUDENT_NAME", "Mahasiswa Demo"),
    "nim": os.getenv("STUDENT_NIM", "0000000000"),
    "role": "student",
}
LECTURER_ACCOUNT = {
    "email": os.getenv("LECTURER_EMAIL", "lecturer@example.test").strip().lower(),
    "password_hash": generate_password_hash(
        os.getenv("LECTURER_PASSWORD", "LecturerDemo123!")
    ),
    "name": os.getenv("LECTURER_NAME", "Dosen Demo"),
    "role": "lecturer",
}
ACCOUNTS = {
    STUDENT_ACCOUNT["email"]: STUDENT_ACCOUNT,
    LECTURER_ACCOUNT["email"]: LECTURER_ACCOUNT,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_name TEXT NOT NULL,
    student_nim TEXT NOT NULL,
    student_email TEXT NOT NULL,
    supervisor_name TEXT NOT NULL,
    chapter TEXT NOT NULL,
    requested_date TEXT NOT NULL,
    requested_time TEXT NOT NULL,
    draft_url TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','revision_requested')),
    feedback TEXT NOT NULL DEFAULT '',
    responded_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_appointments_student ON appointments(student_email, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_appointments_status ON appointments(status, created_at DESC);
CREATE TABLE IF NOT EXISTS feedback_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id) ON DELETE CASCADE,
    lecturer_email TEXT NOT NULL,
    lecturer_name TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('approved','revision_requested')),
    feedback TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def db_connection():
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def db():
    yield from db_connection()


def init_db():
    with db() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)


@app.after_request
def add_container_header(response):
    container_id = os.getenv("HOSTNAME") or socket.gethostname()
    response.headers["X-Handled-By"] = container_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = (
        "no-store"
        if request.path.startswith(("/appointments", "/login", "/me"))
        else "no-cache"
    )
    return response


def error(message, status):
    return jsonify({"error": message}), status


def current_user():
    return session.get("user")


def require_role(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return error("Autentikasi diperlukan.", 401)
            if user.get("role") not in roles:
                return error("Anda tidak memiliki hak akses untuk tindakan ini.", 403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def valid_text(value, field, max_length, required=True):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError(f"{field} harus berupa teks.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{field} wajib diisi.")
    if len(value) > max_length:
        raise ValueError(f"{field} maksimal {max_length} karakter.")
    return value


def valid_draft_url(value):
    value = valid_text(value, "Tautan draf", 2048)
    parsed = urlparse(value)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or not re.match(r"^[A-Za-z0-9.-]+(?::\d+)?$", parsed.netloc)
    ):
        raise ValueError("Tautan draf harus berupa URL HTTP atau HTTPS yang valid.")
    return value


def serialize_appointment(row, history=None):
    item = dict(row)
    item["feedback_history"] = [dict(x) for x in history] if history else []
    return item


def get_history(conn, appointment_id):
    return conn.execute(
        "SELECT lecturer_name, decision, feedback, created_at FROM feedback_history WHERE appointment_id=? ORDER BY id ASC",
        (appointment_id,),
    ).fetchall()


@app.get("/health")
def health():
    try:
        with db() as conn:
            conn.execute("SELECT 1").fetchone()
        return jsonify(
            {
                "status": "ok",
                "database": "ok",
                "container_id": os.getenv("HOSTNAME") or socket.gethostname(),
            }
        ), 200
    except sqlite3.Error:
        return error("Database tidak tersedia.", 503)


@app.post("/login")
def login():
    if not request.is_json:
        return error("Content-Type harus application/json.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Body JSON tidak valid.", 400)
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    account = ACCOUNTS.get(email)
    if (
        not account
        or not isinstance(password, str)
        or not check_password_hash(account["password_hash"], password)
    ):
        return error("Email atau kata sandi tidak sesuai.", 401)
    session.clear()
    session.permanent = True
    session["user"] = {k: account[k] for k in ("email", "name", "role")}
    if account["role"] == "student":
        session["user"]["nim"] = account["nim"]
    return jsonify({"message": "Login berhasil.", "user": session["user"]}), 200


@app.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logout berhasil."}), 200


@app.get("/me")
def me():
    user = current_user()
    if not user:
        return error("Belum login.", 401)
    return jsonify({"user": user}), 200


@app.get("/appointments")
@require_role("student", "lecturer")
def list_appointments():
    user = current_user()
    with db() as conn:
        if user["role"] == "student":
            rows = conn.execute(
                "SELECT * FROM appointments WHERE student_email=? ORDER BY created_at DESC",
                (user["email"],),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM appointments ORDER BY created_at DESC"
            ).fetchall()
        result = [
            serialize_appointment(row, get_history(conn, row["id"])) for row in rows
        ]
    return jsonify({"appointments": result, "count": len(result)}), 200


@app.post("/appointments")
@require_role("student")
def create_appointment():
    if not request.is_json:
        return error("Content-Type harus application/json.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Body JSON tidak valid.", 400)
    try:
        supervisor = valid_text(
            data.get("supervisor_name"), "Nama dosen pembimbing", 120
        )
        chapter = valid_text(data.get("chapter"), "Bab TA", 40)
        if chapter not in {f"Bab {n}" for n in range(1, 6)} | {"Proposal", "Lainnya"}:
            raise ValueError("Bab TA harus Proposal, Bab 1–5, atau Lainnya.")
        requested_date = valid_text(
            data.get("requested_date"), "Tanggal konsultasi", 10
        )
        try:
            parsed_date = date.fromisoformat(requested_date)
        except ValueError:
            raise ValueError("Tanggal harus menggunakan format YYYY-MM-DD.")
        local_today = datetime.now(
            ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Jakarta"))
        ).date()
        if parsed_date < local_today:
            raise ValueError("Tanggal konsultasi tidak boleh berada di masa lalu.")
        requested_time = valid_text(data.get("requested_time"), "Waktu konsultasi", 5)
        try:
            datetime.strptime(requested_time, "%H:%M")
        except ValueError:
            raise ValueError("Waktu harus menggunakan format HH:MM.")
        draft_url = valid_draft_url(data.get("draft_url"))
        notes = valid_text(data.get("notes", ""), "Keterangan", 1000, required=False)
    except ValueError as exc:
        return error(str(exc), 400)

    user = current_user()
    timestamp = now_iso()
    with db() as conn:
        cursor = conn.execute(
            """INSERT INTO appointments
            (student_name, student_nim, student_email, supervisor_name, chapter, requested_date, requested_time, draft_url, notes, status, feedback, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', '', ?, ?)""",
            (
                user["name"],
                user["nim"],
                user["email"],
                supervisor,
                chapter,
                requested_date,
                requested_time,
                draft_url,
                notes,
                timestamp,
                timestamp,
            ),
        )
        row = conn.execute(
            "SELECT * FROM appointments WHERE id=?", (cursor.lastrowid,)
        ).fetchone()
    return jsonify(
        {
            "message": "Pengajuan bimbingan berhasil dibuat.",
            "appointment": serialize_appointment(row),
        }
    ), 201


@app.put("/appointments/<int:appointment_id>/feedback")
@require_role("lecturer")
def update_feedback(appointment_id):
    if not request.is_json:
        return error("Content-Type harus application/json.", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Body JSON tidak valid.", 400)
    decision = data.get("decision")
    if decision not in ("approved", "revision_requested"):
        return error("decision harus approved atau revision_requested.", 400)
    try:
        feedback = valid_text(
            data.get("feedback", ""),
            "Catatan dosen",
            2000,
            required=(decision == "revision_requested"),
        )
    except ValueError as exc:
        return error(str(exc), 400)

    user = current_user()
    timestamp = now_iso()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM appointments WHERE id=?", (appointment_id,)
        ).fetchone()
        if not row:
            conn.rollback()
            return error("Pengajuan bimbingan tidak ditemukan.", 404)
        conn.execute(
            "UPDATE appointments SET status=?, feedback=?, responded_at=?, updated_at=? WHERE id=?",
            (decision, feedback, timestamp, timestamp, appointment_id),
        )
        conn.execute(
            "INSERT INTO feedback_history (appointment_id, lecturer_email, lecturer_name, decision, feedback, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                appointment_id,
                user["email"],
                user["name"],
                decision,
                feedback,
                timestamp,
            ),
        )
        updated = conn.execute(
            "SELECT * FROM appointments WHERE id=?", (appointment_id,)
        ).fetchone()
        history = get_history(conn, appointment_id)
    return jsonify(
        {
            "message": "Respons dosen berhasil disimpan.",
            "appointment": serialize_appointment(updated, history),
        }
    ), 200


@app.patch("/appointments/<int:appointment_id>/feedback")
@require_role("lecturer")
def patch_feedback(appointment_id):
    if not request.is_json:
        return error("Content-Type harus application/json.", 400)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("Body JSON tidak valid.", 400)

    if not data or not set(data).issubset({"decision", "feedback"}):
        return error("PATCH harus berisi decision dan/atau feedback yang valid.", 400)

    user = current_user()
    timestamp = now_iso()

    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute(
            "SELECT * FROM appointments WHERE id=?",
            (appointment_id,),
        ).fetchone()

        if not row:
            conn.rollback()
            return error("Pengajuan bimbingan tidak ditemukan.", 404)

        decision = row["status"]
        feedback = row["feedback"]

        if "decision" in data:
            decision = data["decision"]
            if decision not in ("approved", "revision_requested"):
                conn.rollback()
                return error(
                    "decision harus approved atau revision_requested.",
                    400,
                )

        if "feedback" in data:
            try:
                feedback = valid_text(
                    data["feedback"],
                    "Catatan dosen",
                    2000,
                    required=(decision == "revision_requested"),
                )
            except ValueError as exc:
                conn.rollback()
                return error(str(exc), 400)

        # Status pending belum boleh memiliki feedback_history.
        # Dosen harus menetapkan keputusan sebelum mengubah catatan.
        if "feedback" in data and "decision" not in data and row["status"] == "pending":
            conn.rollback()
            return error(
                "Tetapkan keputusan dosen sebelum memperbarui catatan.",
                400,
            )

        if decision == "revision_requested" and not feedback:
            conn.rollback()
            return error(
                "Catatan wajib diisi untuk permintaan revisi.",
                400,
            )

        conn.execute(
            """
            UPDATE appointments
            SET status=?, feedback=?, responded_at=?, updated_at=?
            WHERE id=?
            """,
            (
                decision,
                feedback,
                timestamp,
                timestamp,
                appointment_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO feedback_history
            (appointment_id, lecturer_email, lecturer_name,
             decision, feedback, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                appointment_id,
                user["email"],
                user["name"],
                decision,
                feedback,
                timestamp,
            ),
        )

        updated = conn.execute(
            "SELECT * FROM appointments WHERE id=?",
            (appointment_id,),
        ).fetchone()

        history = get_history(conn, appointment_id)

    return jsonify(
        {
            "message": "Respons dosen berhasil diperbarui.",
            "appointment": serialize_appointment(updated, history),
        }
    ), 200


@app.delete("/appointments/<int:appointment_id>")
@require_role("student")
def delete_appointment(appointment_id):
    user = current_user()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM appointments WHERE id=?", (appointment_id,)
        ).fetchone()
        if not row:
            conn.rollback()
            return error("Pengajuan bimbingan tidak ditemukan.", 404)
        if row["student_email"] != user["email"]:
            conn.rollback()
            return error("Anda hanya dapat menghapus pengajuan milik sendiri.", 403)
        if row["status"] != "pending":
            conn.rollback()
            return error(
                "Pengajuan yang sudah direspons dosen tidak dapat dihapus.", 409
            )
        conn.execute("DELETE FROM appointments WHERE id=?", (appointment_id,))
    return jsonify({"message": "Pengajuan berhasil dihapus."}), 200


@app.errorhandler(404)
def not_found(_):
    return error("Endpoint tidak ditemukan.", 404)


@app.errorhandler(405)
def method_not_allowed(_):
    return error("Method HTTP tidak diizinkan untuk endpoint ini.", 405)


@app.errorhandler(500)
def internal_error(_):
    return error("Terjadi kesalahan internal pada server.", 500)


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
