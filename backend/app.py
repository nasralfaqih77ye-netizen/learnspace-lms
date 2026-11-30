
from functools import wraps
from datetime import datetime, timezone
import json
import uuid
import os

import psycopg
from psycopg.errors import UniqueViolation
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session
from flask_bcrypt import Bcrypt
from flask_cors import CORS
from certificate_pdf import build_certificate_pdf
from flask import Response, send_from_directory
from werkzeug.utils import secure_filename
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

load_dotenv()

app = Flask(__name__)
bcrypt = Bcrypt(app)
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[os.getenv("API_DEFAULT_RATE_LIMIT", "300 per hour")],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    strategy="fixed-window",
    headers_enabled=True,
    retry_after="http-date",
)

app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "development-only-change-this-secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
app.config["SESSION_COOKIE_NAME"] = os.getenv("SESSION_COOKIE_NAME", "learnspace_session")
app.config["SESSION_COOKIE_PATH"] = "/"
app.config["SESSION_COOKIE_DOMAIN"] = os.getenv("SESSION_COOKIE_DOMAIN") or None
app.config["SESSION_COOKIE_SECURE"] = os.getenv("FLASK_ENV", "development").lower() == "production"
app.config["PERMANENT_SESSION_LIFETIME"] = int(os.getenv("SESSION_LIFETIME_SECONDS", "28800"))
app.config["SESSION_REFRESH_EACH_REQUEST"] = True
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_CONTENT_LENGTH", str(12 * 1024 * 1024)))
app.config["MAX_FILE_SIZE"] = int(os.getenv("MAX_FILE_SIZE", str(10 * 1024 * 1024)))
app.config["UPLOAD_FOLDER"] = os.getenv("UPLOAD_FOLDER", str(Path(__file__).resolve().parent / "private_uploads"))
app.config["PREFERRED_URL_SCHEME"] = "https" if app.config["SESSION_COOKIE_SECURE"] else "http"
if app.config["SECRET_KEY"] == "development-only-change-this-secret" and os.getenv("FLASK_ENV", "development").lower() == "production":
    raise RuntimeError("FLASK_SECRET_KEY must be set to a unique secret in production.")

CORS(
    app,
    resources={r"/api/*": {"origins": [os.getenv("FRONTEND_ORIGIN", "http://localhost:5174")]}},
    supports_credentials=True,
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "learnspace_lms"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD"),
}

ALLOWED_CATEGORIES = {
    "Development",
    "Programming",
    "AI & ML",
}

ALLOWED_LEVELS = {
    "Beginner",
    "Intermediate",
    "Advanced",
}


# -------------------- DATABASE VALIDATION --------------------

def validate_course_data(title, category, duration, level):
    if not all([title, category, duration, level]):
        return "All fields are required."

    if category not in ALLOWED_CATEGORIES:
        return "Invalid course category."

    if level not in ALLOWED_LEVELS:
        return "Invalid course level."

    if len(title) > 200 or len(duration) > 50:
        return "One or more fields exceed the allowed length."

    return None


# -------------------- AUTHENTICATION PROTECTION --------------------

def login_required_response():
    if session.get("user_id") is None:
        return jsonify({
            "error": "Authentication required. Please log in."
        }), 401

    return None


def role_required(*allowed_roles):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            if user_id is None:
                return jsonify({"error": "Authentication required."}), 401
            try:
                with psycopg.connect(**DB_CONFIG) as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT role, is_active FROM users WHERE id=%s", (user_id,))
                        account = cur.fetchone()
                if not account or not account[1]:
                    session.clear()
                    return jsonify({"error": "Account is disabled or unavailable."}), 401
                if account[0] not in allowed_roles:
                    return jsonify({"error": "You do not have permission to perform this action."}), 403
                session["user_role"] = account[0]
                session.permanent = True
                return view_function(*args, **kwargs)
            except Exception:
                app.logger.exception("Role authorization failed")
                return jsonify({"error": "Unable to verify account permissions."}), 500
        return wrapped
    return decorator


# -------------------- REGISTER --------------------

@app.route("/api/register", methods=["POST"])
@limiter.limit("5 per hour")
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not all(
        isinstance(value, str)
        for value in [name, email, password]
    ):
        return jsonify({
            "error": "Name, email, and password are required."
        }), 400

    name = name.strip()
    email = email.strip().lower()

    if not name or not email or not password:
        return jsonify({"error": "All fields are required."}), 400

    if len(name) > 100 or len(email) > 255:
        return jsonify({
            "error": "Name or email is too long."
        }), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters."
        }), 400

    password_hash = bcrypt.generate_password_hash(
        password
    ).decode("utf-8")

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role)
                    VALUES (%s, %s, %s, 'student')
                    RETURNING id, name, email, role
                    """,
                    (name, email, password_hash),
                )
                user = cur.fetchone()

        return jsonify({
            "message": "Account created successfully.",
            "user": {
                "id": user[0],
                "name": user[1],
                "email": user[2],
                "role": user[3],
            },
        }), 201

    except UniqueViolation:
        return jsonify({
            "error": "This email is already registered."
        }), 409

    except Exception:
        app.logger.exception("Failed to register user")
        return jsonify({
            "error": "Unable to create account."
        }), 500


# -------------------- LOGIN --------------------

@app.route("/api/login", methods=["POST"])
@limiter.limit("5 per minute; 20 per hour")
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({
            "error": "Email and password are required."
        }), 400

    email = email.strip().lower()

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, name, email, password_hash, role, is_active
                    FROM users
                    WHERE email = %s
                    """,
                    (email,),
                )
                user = cur.fetchone()

        if not user or not bcrypt.check_password_hash(
            user[3], password
        ):
            return jsonify({
                "error": "Invalid email or password."
            }), 401

        if not user[5]:
            return jsonify({"error": "This account is disabled. Contact your school administrator."}), 403

        session.clear()
        session["user_id"] = user[0]
        session["user_name"] = user[1]
        session["user_role"] = user[4]
        session.permanent = True

        return jsonify({
            "message": "Login successful.",
            "user": {
                "id": user[0],
                "name": user[1],
                "email": user[2],
                "role": user[4],
            },
        }), 200

    except Exception:
        app.logger.exception("Failed to log in")
        return jsonify({
            "error": "Unable to log in at this time."
        }), 500


# -------------------- CURRENT USER --------------------

@app.route("/api/me", methods=["GET"])
def current_user():
    user_id = session.get("user_id")

    if user_id is None:
        return jsonify({"error": "Not logged in."}), 401

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, name, email, role, is_active
                    FROM users
                    WHERE id = %s
                    """,
                    (user_id,),
                )
                user = cur.fetchone()

        if not user or not user[4]:
            session.clear()
            return jsonify({"error": "User not found or account disabled."}), 401

        return jsonify({
            "user": {
                "id": user[0],
                "name": user[1],
                "email": user[2],
                "role": user[3],
            },
        }), 200

    except Exception:
        app.logger.exception("Failed to retrieve current user")
        return jsonify({
            "error": "Unable to retrieve user information."
        }), 500


# -------------------- LOGOUT --------------------

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "message": "Logged out successfully."
    }), 200


# -------------------- HOME --------------------

@app.route("/")
def home():
    return jsonify({
        "message": "Welcome to LearnSpace LMS Backend!",
        "status": "running",
    })


# -------------------- GET ALL COURSES (PUBLIC) --------------------

@app.route("/api/courses", methods=["GET"])
def get_courses():
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, title, category, duration, level
                    FROM courses
                    WHERE school_id IS NULL
                    ORDER BY id;
                    """
                )
                rows = cur.fetchall()

        courses = [
            {
                "id": row[0],
                "title": row[1],
                "category": row[2],
                "duration": row[3],
                "level": row[4],
            }
            for row in rows
        ]

        return jsonify(courses), 200

    except Exception:
        app.logger.exception("Failed to retrieve courses")
        return jsonify({
            "error": "Unable to retrieve courses from the database."
        }), 500


# -------------------- CREATE COURSE (LOGIN REQUIRED) --------------------

@app.route("/api/courses", methods=["POST"])
@role_required("admin")
def create_course():
    auth_error = login_required_response()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True) or {}

    title = data.get("title", "")
    category = data.get("category", "")
    duration = data.get("duration", "")
    level = data.get("level", "")

    if not all(
        isinstance(value, str)
        for value in [title, category, duration, level]
    ):
        return jsonify({"error": "All fields must be text."}), 400

    title = title.strip()
    category = category.strip()
    duration = duration.strip()
    level = level.strip()

    validation_error = validate_course_data(
        title, category, duration, level
    )

    if validation_error:
        return jsonify({"error": validation_error}), 400

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO courses (title, category, duration, level)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, title, category, duration, level;
                    """,
                    (title, category, duration, level),
                )
                row = cur.fetchone()

        return jsonify({
            "id": row[0],
            "title": row[1],
            "category": row[2],
            "duration": row[3],
            "level": row[4],
        }), 201

    except Exception:
        app.logger.exception("Failed to create course")
        return jsonify({
            "error": "Unable to create course."
        }), 500


def role_required(*allowed_roles):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            if user_id is None:
                return jsonify({"error": "Authentication required."}), 401
            try:
                with psycopg.connect(**DB_CONFIG) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT role, is_active FROM users WHERE id=%s",
                            (user_id,),
                        )
                        account = cur.fetchone()
                if not account or not account[1]:
                    session.clear()
                    return jsonify({"error": "Account is disabled or unavailable."}), 401
                if account[0] not in allowed_roles:
                    return jsonify({"error": "You do not have permission to perform this action."}), 403
                session["user_role"] = account[0]
                return view_function(*args, **kwargs)
            except Exception:
                app.logger.exception("Role authorization failed")
                return jsonify({"error": "Unable to verify account permissions."}), 500
        return wrapped
    return decorator


# -------------------- UPDATE COURSE (LOGIN REQUIRED) --------------------

@app.route("/api/courses/<int:course_id>", methods=["PUT"])
@role_required("admin")
def update_course(course_id):
    auth_error = login_required_response()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True) or {}

    title = data.get("title", "")
    category = data.get("category", "")
    duration = data.get("duration", "")
    level = data.get("level", "")

    if not all(
        isinstance(value, str)
        for value in [title, category, duration, level]
    ):
        return jsonify({"error": "All fields must be text."}), 400

    title = title.strip()
    category = category.strip()
    duration = duration.strip()
    level = level.strip()

    validation_error = validate_course_data(
        title, category, duration, level
    )

    if validation_error:
        return jsonify({"error": validation_error}), 400

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE courses
                    SET title = %s,
                        category = %s,
                        duration = %s,
                        level = %s
                    WHERE id = %s AND school_id IS NULL
                    RETURNING id, title, category, duration, level;
                    """,
                    (title, category, duration, level, course_id),
                )
                row = cur.fetchone()

        if row is None:
            return jsonify({"error": "Course not found."}), 404

        return jsonify({
            "id": row[0],
            "title": row[1],
            "category": row[2],
            "duration": row[3],
            "level": row[4],
        }), 200

    except Exception:
        app.logger.exception("Failed to update course")
        return jsonify({
            "error": "Unable to update course."
        }), 500


# -------------------- DELETE COURSE (LOGIN REQUIRED) --------------------

@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
@role_required("admin")
def delete_course(course_id):
    auth_error = login_required_response()
    if auth_error:
        return auth_error

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM courses
                    WHERE id = %s AND school_id IS NULL
                    RETURNING id;
                    """,
                    (course_id,),
                )
                deleted_course = cur.fetchone()

        if deleted_course is None:
            return jsonify({"error": "Course not found."}), 404

        return jsonify({
            "message": "Course deleted successfully.",
            "id": deleted_course[0],
        }), 200

    except Exception:
        app.logger.exception("Failed to delete course")
        return jsonify({
            "error": "Unable to delete course."
        }), 500



# -------------------- SUPER ADMIN: SCHOOL MANAGEMENT --------------------

def super_admin_required(view_function):
    return role_required("super_admin")(view_function)


@app.route("/api/admin/schools", methods=["GET"])
@super_admin_required
def admin_get_schools():
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT s.id, s.name, s.slug, s.email, s.status, s.created_at,
                           (SELECT COUNT(*) FROM users u WHERE u.school_id=s.id),
                           (SELECT COUNT(*) FROM courses c WHERE c.school_id=s.id)
                    FROM schools s ORDER BY s.created_at DESC, s.id DESC
                """)
                rows = cur.fetchall()
        return jsonify([{
            "id": r[0], "name": r[1], "slug": r[2], "email": r[3],
            "status": r[4], "created_at": r[5].isoformat(),
            "user_count": r[6], "course_count": r[7]
        } for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to list schools")
        return jsonify({"error": "Unable to retrieve schools."}), 500


@app.route("/api/admin/schools", methods=["POST"])
@super_admin_required
def admin_create_school():
    data = request.get_json(silent=True) or {}
    name, email, slug = data.get("name"), data.get("email"), data.get("slug")
    if not all(isinstance(v, str) for v in (name, email, slug)):
        return jsonify({"error": "School name, email and slug are required."}), 400
    name, email, slug = name.strip(), email.strip().lower(), slug.strip().lower()
    if not name or not email or not slug or len(name) > 150 or len(email) > 255:
        return jsonify({"error": "Please provide valid school details."}), 400
    if len(slug) > 180 or not all(ch.isalnum() or ch == "-" for ch in slug):
        return jsonify({"error": "Slug may contain only letters, numbers and hyphens."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO schools (name, slug, email, status)
                    VALUES (%s, %s, %s, 'active')
                    RETURNING id, name, slug, email, status, created_at
                """, (name, slug, email))
                r = cur.fetchone()
        return jsonify({
            "id": r[0], "name": r[1], "slug": r[2], "email": r[3],
            "status": r[4], "created_at": r[5].isoformat(),
            "user_count": 0, "course_count": 0
        }), 201
    except UniqueViolation:
        return jsonify({"error": "A school with this slug already exists."}), 409
    except Exception:
        app.logger.exception("Failed to create school")
        return jsonify({"error": "Unable to create school."}), 500


@app.route("/api/admin/schools/<int:school_id>/status", methods=["PATCH"])
@super_admin_required
def admin_update_school_status(school_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in {"active", "rejected", "suspended"}:
        return jsonify({"error": "Invalid school status."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE schools SET status=%s WHERE id=%s
                    RETURNING id, name, status
                """, (status, school_id))
                row = cur.fetchone()
        if row is None:
            return jsonify({"error": "School not found."}), 404
        return jsonify({"id": row[0], "name": row[1], "status": row[2]}), 200
    except Exception:
        app.logger.exception("Failed to update school status")
        return jsonify({"error": "Unable to update school status."}), 500


# -------------------- SUPER ADMIN: SCHOOL ADMIN ACCOUNTS --------------------

@app.route("/api/admin/schools/<int:school_id>/admins", methods=["POST"])
@super_admin_required
def admin_create_school_admin(school_id):
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not all(isinstance(v, str) for v in (name, email, password)):
        return jsonify({"error": "Name, email and password are required."}), 400

    name = name.strip()
    email = email.strip().lower()
    if not name or not email or len(name) > 100 or len(email) > 255:
        return jsonify({"error": "Please provide a valid name and email."}), 400
    if len(password) < 12:
        return jsonify({"error": "Password must be at least 12 characters."}), 400

    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM schools WHERE id=%s AND status='active'",
                    (school_id,),
                )
                if cur.fetchone() is None:
                    return jsonify({"error": "Active school not found."}), 404

                password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
                cur.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role, school_id)
                    VALUES (%s, %s, %s, 'school_admin', %s)
                    RETURNING id, name, email, role, school_id
                    """,
                    (name, email, password_hash, school_id),
                )
                user = cur.fetchone()

        return jsonify({
            "message": "School administrator created successfully.",
            "user": {
                "id": user[0], "name": user[1], "email": user[2],
                "role": user[3], "school_id": user[4],
            },
        }), 201
    except UniqueViolation:
        return jsonify({"error": "This email is already registered."}), 409
    except Exception:
        app.logger.exception("Failed to create school administrator")
        return jsonify({"error": "Unable to create school administrator."}), 500


# -------------------- SCHOOL ADMIN: USER MANAGEMENT --------------------

def school_admin_api_required(view_function):
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"error": "Authentication required."}), 401
        try:
            with psycopg.connect(**DB_CONFIG) as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT u.school_id, u.role, u.is_active, s.status
                        FROM users u
                        LEFT JOIN schools s ON s.id = u.school_id
                        WHERE u.id = %s
                    """, (user_id,))
                    row = cur.fetchone()
            if not row or row[1] != "school_admin" or not row[2]:
                session.clear()
                return jsonify({"error": "Active school administrator access required."}), 403
            if row[0] is None or row[3] != "active":
                return jsonify({"error": "Your school is not active or is not assigned."}), 403
            return view_function(row[0], *args, **kwargs)
        except Exception:
            app.logger.exception("School admin authorization failed")
            return jsonify({"error": "Unable to verify school administrator access."}), 500
    return wrapped


@app.route("/api/school-admin/users", methods=["GET"])
@school_admin_api_required
def school_admin_list_users(school_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, name, email, role, is_active, created_at
                    FROM users
                    WHERE school_id = %s
                    ORDER BY CASE role WHEN 'school_admin' THEN 0 WHEN 'instructor' THEN 1 ELSE 2 END,
                             name, id
                """, (school_id,))
                rows = cur.fetchall()
        return jsonify([{
            "id": r[0], "name": r[1], "email": r[2], "role": r[3],
            "is_active": r[4], "created_at": r[5].isoformat()
        } for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to list school users")
        return jsonify({"error": "Unable to retrieve school users."}), 500


@app.route("/api/school-admin/users", methods=["POST"])
@school_admin_api_required
def school_admin_create_user(school_id):
    data = request.get_json(silent=True) or {}
    name, email, password, role = (
        data.get("name"), data.get("email"), data.get("password"), data.get("role")
    )
    if not all(isinstance(v, str) for v in (name, email, password, role)):
        return jsonify({"error": "Name, email, password and role are required."}), 400
    name, email, role = name.strip(), email.strip().lower(), role.strip()
    if not name or len(name) > 100 or not email or len(email) > 255:
        return jsonify({"error": "Please provide a valid name and email."}), 400
    if role not in {"student", "instructor"}:
        return jsonify({"error": "School Admins can create student or instructor accounts only."}), 400
    if len(password) < 12:
        return jsonify({"error": "Password must be at least 12 characters."}), 400
    try:
        password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (name, email, password_hash, role, school_id, is_active)
                    VALUES (%s, %s, %s, %s, %s, TRUE)
                    RETURNING id, name, email, role, is_active, created_at
                """, (name, email, password_hash, role, school_id))
                r = cur.fetchone()
        return jsonify({
            "message": "User created successfully.",
            "user": {
                "id": r[0], "name": r[1], "email": r[2], "role": r[3],
                "is_active": r[4], "created_at": r[5].isoformat()
            }
        }), 201
    except UniqueViolation:
        return jsonify({"error": "This email is already registered."}), 409
    except Exception:
        app.logger.exception("Failed to create school user")
        return jsonify({"error": "Unable to create user."}), 500


@app.route("/api/school-admin/users/<int:target_user_id>", methods=["PUT"])
@school_admin_api_required
def school_admin_update_user(school_id, target_user_id):
    data = request.get_json(silent=True) or {}
    name, email, role = data.get("name"), data.get("email"), data.get("role")
    if not all(isinstance(v, str) for v in (name, email, role)):
        return jsonify({"error": "Name, email and role are required."}), 400
    name, email, role = name.strip(), email.strip().lower(), role.strip()
    if not name or len(name) > 100 or not email or len(email) > 255:
        return jsonify({"error": "Please provide a valid name and email."}), 400
    if role not in {"student", "instructor"}:
        return jsonify({"error": "Only student and instructor roles can be assigned here."}), 400
    if target_user_id == session.get("user_id"):
        return jsonify({"error": "You cannot change your own administrator account here."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users
                    SET name=%s, email=%s, role=%s
                    WHERE id=%s AND school_id=%s AND role IN ('student','instructor')
                    RETURNING id, name, email, role, is_active
                """, (name, email, role, target_user_id, school_id))
                r = cur.fetchone()
        if r is None:
            return jsonify({"error": "User not found in your school or cannot be edited."}), 404
        return jsonify({
            "message": "User updated successfully.",
            "user": {"id": r[0], "name": r[1], "email": r[2], "role": r[3], "is_active": r[4]}
        }), 200
    except UniqueViolation:
        return jsonify({"error": "This email is already registered."}), 409
    except Exception:
        app.logger.exception("Failed to update school user")
        return jsonify({"error": "Unable to update user."}), 500


@app.route("/api/school-admin/users/<int:target_user_id>/status", methods=["PATCH"])
@school_admin_api_required
def school_admin_set_user_status(school_id, target_user_id):
    data = request.get_json(silent=True) or {}
    is_active = data.get("is_active")
    if not isinstance(is_active, bool):
        return jsonify({"error": "is_active must be true or false."}), 400
    if target_user_id == session.get("user_id"):
        return jsonify({"error": "You cannot deactivate your own administrator account."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users SET is_active=%s
                    WHERE id=%s AND school_id=%s AND role IN ('student','instructor')
                    RETURNING id, name, is_active
                """, (is_active, target_user_id, school_id))
                r = cur.fetchone()
        if r is None:
            return jsonify({"error": "User not found in your school or cannot be managed."}), 404
        return jsonify({
            "message": "User status updated successfully.",
            "user": {"id": r[0], "name": r[1], "is_active": r[2]}
        }), 200
    except Exception:
        app.logger.exception("Failed to change school user status")
        return jsonify({"error": "Unable to update user status."}), 500


# -------------------- SCHOOL ADMIN: COURSE MANAGEMENT --------------------

def serialize_course(row):
    return {
        "id": row[0], "title": row[1], "category": row[2],
        "duration": row[3], "level": row[4], "description": row[5],
        "status": row[6], "created_at": row[7].isoformat(),
        "updated_at": row[8].isoformat(),
        "instructors": row[9] or [], "enrollment_count": row[10] or 0,
    }


COURSE_SELECT = """
    SELECT c.id, c.title, c.category, c.duration, c.level,
           c.description, c.status, c.created_at, c.updated_at,
           COALESCE((
               SELECT json_agg(json_build_object(
                   'id', u.id, 'name', u.name, 'email', u.email
               ) ORDER BY u.name)
               FROM course_instructors ci
               JOIN users u ON u.id = ci.instructor_id
               WHERE ci.course_id = c.id AND ci.school_id = c.school_id
           ), '[]'::json),
           (SELECT COUNT(*) FROM enrollments e
            WHERE e.course_id = c.id AND e.school_id = c.school_id
              AND e.status = 'enrolled')
    FROM courses c
"""


@app.route("/api/school-admin/courses", methods=["GET"])
@school_admin_api_required
def school_admin_list_courses(school_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    COURSE_SELECT + " WHERE c.school_id=%s ORDER BY c.created_at DESC, c.id DESC",
                    (school_id,),
                )
                rows = cur.fetchall()
        return jsonify([serialize_course(row) for row in rows]), 200
    except Exception:
        app.logger.exception("Failed to list school courses")
        return jsonify({"error": "Unable to retrieve courses."}), 500


@app.route("/api/school-admin/courses", methods=["POST"])
@school_admin_api_required
def school_admin_create_course(school_id):
    data = request.get_json(silent=True) or {}
    fields = {key: data.get(key, "") for key in ("title", "category", "duration", "level", "description", "status")}
    if not all(isinstance(value, str) for value in fields.values()):
        return jsonify({"error": "All course fields must be text."}), 400
    for key in fields:
        fields[key] = fields[key].strip()
    title, category, duration, level = (fields[k] for k in ("title", "category", "duration", "level"))
    if not title or not category or not duration or not level:
        return jsonify({"error": "Title, category, duration and level are required."}), 400
    if len(title) > 200 or len(category) > 80 or len(duration) > 50 or len(level) > 30:
        return jsonify({"error": "One or more course fields exceed the allowed length."}), 400
    if category not in ALLOWED_CATEGORIES or level not in ALLOWED_LEVELS:
        return jsonify({"error": "Invalid course category or level."}), 400
    if fields["status"] not in {"draft", "published", "archived"}:
        return jsonify({"error": "Invalid course status."}), 400
    if len(fields["description"]) > 10000:
        return jsonify({"error": "Description is too long."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO courses
                        (title, category, duration, level, description, status, school_id, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                """, (title, category, duration, level, fields["description"],
                      fields["status"] or "draft", school_id, session["user_id"]))
                course_id = cur.fetchone()[0]
                cur.execute(COURSE_SELECT + " WHERE c.id=%s AND c.school_id=%s", (course_id, school_id))
                row = cur.fetchone()
        return jsonify({"message": "Course created successfully.", "course": serialize_course(row)}), 201
    except Exception:
        app.logger.exception("Failed to create school course")
        return jsonify({"error": "Unable to create course."}), 500


@app.route("/api/school-admin/courses/<int:course_id>", methods=["PUT"])
@school_admin_api_required
def school_admin_update_course(school_id, course_id):
    data = request.get_json(silent=True) or {}
    fields = {key: data.get(key, "") for key in ("title", "category", "duration", "level", "description", "status")}
    if not all(isinstance(value, str) for value in fields.values()):
        return jsonify({"error": "All course fields must be text."}), 400
    for key in fields:
        fields[key] = fields[key].strip()
    if not all(fields[k] for k in ("title", "category", "duration", "level")):
        return jsonify({"error": "Title, category, duration and level are required."}), 400
    if len(fields["title"]) > 200 or len(fields["category"]) > 80 or len(fields["duration"]) > 50 or len(fields["level"]) > 30 or len(fields["description"]) > 10000:
        return jsonify({"error": "One or more course fields exceed the allowed length."}), 400
    if fields["category"] not in ALLOWED_CATEGORIES or fields["level"] not in ALLOWED_LEVELS or fields["status"] not in {"draft", "published", "archived"}:
        return jsonify({"error": "Invalid category, level or status."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE courses
                    SET title=%s, category=%s, duration=%s, level=%s,
                        description=%s, status=%s, updated_at=CURRENT_TIMESTAMP
                    WHERE id=%s AND school_id=%s
                    RETURNING id
                """, (fields["title"], fields["category"], fields["duration"], fields["level"],
                      fields["description"], fields["status"], course_id, school_id))
                updated = cur.fetchone()
                if not updated:
                    return jsonify({"error": "Course not found in your school."}), 404
                cur.execute(COURSE_SELECT + " WHERE c.id=%s AND c.school_id=%s", (course_id, school_id))
                row = cur.fetchone()
        return jsonify({"message": "Course updated successfully.", "course": serialize_course(row)}), 200
    except Exception:
        app.logger.exception("Failed to update school course")
        return jsonify({"error": "Unable to update course."}), 500


@app.route("/api/school-admin/courses/<int:course_id>", methods=["DELETE"])
@school_admin_api_required
def school_admin_archive_course(school_id, course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE courses SET status='archived', updated_at=CURRENT_TIMESTAMP
                    WHERE id=%s AND school_id=%s AND status <> 'archived'
                    RETURNING id, title
                """, (course_id, school_id))
                row = cur.fetchone()
        if not row:
            return jsonify({"error": "Course not found or already archived."}), 404
        return jsonify({"message": "Course archived. Enrollment history has been preserved.", "id": row[0]}), 200
    except Exception:
        app.logger.exception("Failed to archive school course")
        return jsonify({"error": "Unable to archive course."}), 500


# -------------------- SCHOOL ADMIN: INSTRUCTOR ASSIGNMENTS --------------------

@app.route("/api/school-admin/courses/<int:course_id>/instructors", methods=["GET"])
@school_admin_api_required
def school_admin_course_instructors(school_id, course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM courses WHERE id=%s AND school_id=%s", (course_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Course not found in your school."}), 404
                cur.execute("""
                    SELECT u.id, u.name, u.email, ci.assigned_at
                    FROM course_instructors ci JOIN users u ON u.id=ci.instructor_id
                    WHERE ci.course_id=%s AND ci.school_id=%s ORDER BY u.name
                """, (course_id, school_id))
                rows = cur.fetchall()
        return jsonify([{"id": r[0], "name": r[1], "email": r[2], "assigned_at": r[3].isoformat()} for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to list course instructors")
        return jsonify({"error": "Unable to retrieve course instructors."}), 500


@app.route("/api/school-admin/courses/<int:course_id>/instructors", methods=["POST"])
@school_admin_api_required
def school_admin_assign_instructor(school_id, course_id):
    data = request.get_json(silent=True) or {}
    instructor_id = data.get("instructor_id")
    if not isinstance(instructor_id, int) or isinstance(instructor_id, bool):
        return jsonify({"error": "A valid instructor_id is required."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM courses WHERE id=%s AND school_id=%s AND status <> 'archived'", (course_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Course not found or archived."}), 404
                cur.execute("""
                    SELECT id FROM users
                    WHERE id=%s AND school_id=%s AND role='instructor' AND is_active=TRUE
                """, (instructor_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Active instructor not found in your school."}), 404
                cur.execute("""
                    INSERT INTO course_instructors (school_id, course_id, instructor_id, assigned_by)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (course_id, instructor_id) DO NOTHING
                    RETURNING id
                """, (school_id, course_id, instructor_id, session["user_id"]))
                inserted = cur.fetchone()
        return jsonify({"message": "Instructor assigned successfully." if inserted else "Instructor is already assigned."}), 201
    except Exception:
        app.logger.exception("Failed to assign instructor")
        return jsonify({"error": "Unable to assign instructor."}), 500


@app.route("/api/school-admin/courses/<int:course_id>/instructors/<int:instructor_id>", methods=["DELETE"])
@school_admin_api_required
def school_admin_remove_instructor(school_id, course_id, instructor_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM course_instructors
                    WHERE school_id=%s AND course_id=%s AND instructor_id=%s
                    RETURNING id
                """, (school_id, course_id, instructor_id))
                row = cur.fetchone()
        if not row:
            return jsonify({"error": "Assignment not found."}), 404
        return jsonify({"message": "Instructor assignment removed."}), 200
    except Exception:
        app.logger.exception("Failed to remove instructor assignment")
        return jsonify({"error": "Unable to remove instructor assignment."}), 500


# -------------------- SCHOOL ADMIN: STUDENT ENROLLMENTS --------------------

@app.route("/api/school-admin/courses/<int:course_id>/enrollments", methods=["GET"])
@school_admin_api_required
def school_admin_course_enrollments(school_id, course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM courses WHERE id=%s AND school_id=%s", (course_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Course not found in your school."}), 404
                cur.execute("""
                    SELECT e.id, u.id, u.name, u.email, e.status, e.enrolled_at
                    FROM enrollments e JOIN users u ON u.id=e.student_id
                    WHERE e.course_id=%s AND e.school_id=%s ORDER BY e.enrolled_at DESC
                """, (course_id, school_id))
                rows = cur.fetchall()
        return jsonify([{"id": r[0], "student_id": r[1], "name": r[2], "email": r[3], "status": r[4], "enrolled_at": r[5].isoformat()} for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to list course enrollments")
        return jsonify({"error": "Unable to retrieve enrollments."}), 500


@app.route("/api/school-admin/courses/<int:course_id>/enrollments", methods=["POST"])
@school_admin_api_required
def school_admin_enroll_student(school_id, course_id):
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    if not isinstance(student_id, int) or isinstance(student_id, bool):
        return jsonify({"error": "A valid student_id is required."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM courses WHERE id=%s AND school_id=%s AND status <> 'archived'", (course_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Course not found or archived."}), 404
                cur.execute("""
                    SELECT id FROM users
                    WHERE id=%s AND school_id=%s AND role='student' AND is_active=TRUE
                """, (student_id, school_id))
                if not cur.fetchone():
                    return jsonify({"error": "Active student not found in your school."}), 404
                cur.execute("""
                    INSERT INTO enrollments (school_id, course_id, student_id, enrolled_by)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (course_id, student_id) DO NOTHING
                    RETURNING id
                """, (school_id, course_id, student_id, session["user_id"]))
                inserted = cur.fetchone()
        return jsonify({"message": "Student enrolled successfully." if inserted else "Student is already enrolled."}), 201
    except Exception:
        app.logger.exception("Failed to enroll student")
        return jsonify({"error": "Unable to enroll student."}), 500


@app.route("/api/school-admin/enrollments/<int:enrollment_id>", methods=["PATCH"])
@school_admin_api_required
def school_admin_update_enrollment(school_id, enrollment_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in {"enrolled", "completed", "withdrawn"}:
        return jsonify({"error": "Invalid enrollment status."}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE enrollments SET status=%s, updated_at=CURRENT_TIMESTAMP
                    WHERE id=%s AND school_id=%s RETURNING id, status
                """, (status, enrollment_id, school_id))
                row = cur.fetchone()
        if not row:
            return jsonify({"error": "Enrollment not found in your school."}), 404
        return jsonify({"id": row[0], "status": row[1]}), 200
    except Exception:
        app.logger.exception("Failed to update enrollment")
        return jsonify({"error": "Unable to update enrollment."}), 500


# -------------------- INSTRUCTOR & STUDENT COURSE VIEWS --------------------

@app.route("/api/instructor/courses", methods=["GET"])
@role_required("instructor")
def instructor_courses():
    user_id = session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT c.id, c.title, c.category, c.duration, c.level,
                           c.description, c.status, s.name
                    FROM course_instructors ci
                    JOIN courses c ON c.id=ci.course_id AND c.school_id=ci.school_id
                    JOIN schools s ON s.id=ci.school_id
                    WHERE ci.instructor_id=%s AND c.status <> 'archived'
                    ORDER BY c.title
                """, (user_id,))
                rows = cur.fetchall()
        return jsonify([{"id": r[0], "title": r[1], "category": r[2], "duration": r[3],
                         "level": r[4], "description": r[5], "status": r[6], "school": r[7]} for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to retrieve instructor courses")
        return jsonify({"error": "Unable to retrieve instructor courses."}), 500


@app.route("/api/student/courses", methods=["GET"])
@role_required("student")
def student_courses():
    user_id = session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT c.id, c.title, c.category, c.duration, c.level, c.description,
                           e.status, s.name
                    FROM enrollments e
                    JOIN courses c ON c.id=e.course_id AND c.school_id=e.school_id
                    JOIN schools s ON s.id=e.school_id
                    WHERE e.student_id=%s AND e.status <> 'withdrawn'
                    ORDER BY e.enrolled_at DESC
                """, (user_id,))
                rows = cur.fetchall()
        return jsonify([{"id": r[0], "title": r[1], "category": r[2], "duration": r[3],
                         "level": r[4], "description": r[5], "enrollment_status": r[6],
                         "school": r[7]} for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to retrieve student courses")
        return jsonify({"error": "Unable to retrieve student courses."}), 500


@app.route("/api/student/enrollments", methods=["POST"])
@role_required("student")
def student_self_enroll():
    user_id = session["user_id"]
    try:
        data = request.get_json(silent=True) or {}
        course_id = data.get("course_id")
        if not isinstance(course_id, int) or isinstance(course_id, bool):
            return jsonify({"error": "A valid course_id is required."}), 400
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT u.school_id, u.role, u.is_active, s.status
                    FROM users u LEFT JOIN schools s ON s.id=u.school_id
                    WHERE u.id=%s
                """, (user_id,))
                student = cur.fetchone()
                if not student or student[1] != "student" or not student[2]:
                    return jsonify({"error": "Active student account required."}), 403
                if student[0] is None or student[3] != "active":
                    return jsonify({"error": "Your account is not assigned to an active school."}), 403
                cur.execute("""
                    SELECT id FROM courses
                    WHERE id=%s AND school_id=%s AND status='published'
                """, (course_id, student[0]))
                if not cur.fetchone():
                    return jsonify({"error": "Published course not found in your school."}), 404
                cur.execute("""
                    INSERT INTO enrollments (school_id, course_id, student_id)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (course_id, student_id) DO NOTHING
                    RETURNING id
                """, (student[0], course_id, user_id))
                enrollment = cur.fetchone()
        if not enrollment:
            return jsonify({"error": "You are already enrolled in this course."}), 409
        return jsonify({"message": "Enrollment successful.", "enrollment_id": enrollment[0]}), 201
    except Exception:
        app.logger.exception("Student self-enrollment failed")
        return jsonify({"error": "Unable to enroll in this course."}), 500


@app.route("/api/student/catalog", methods=["GET"])
@role_required("student")
def student_course_catalog():
    user_id = session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT school_id FROM users
                    WHERE id=%s AND role='student' AND is_active=TRUE
                """, (user_id,))
                student = cur.fetchone()
                if not student or student[0] is None:
                    return jsonify({"error": "Your student account is not assigned to a school."}), 403
                school_id = student[0]
                cur.execute("""
                    SELECT c.id, c.title, c.category, c.duration, c.level, c.description,
                           EXISTS(SELECT 1 FROM enrollments e
                                  WHERE e.course_id=c.id AND e.student_id=%s
                                    AND e.status <> 'withdrawn') AS is_enrolled
                    FROM courses c
                    WHERE c.school_id=%s AND c.status='published'
                    ORDER BY c.title
                """, (user_id, school_id))
                rows = cur.fetchall()
        return jsonify([{"id": r[0], "title": r[1], "category": r[2],
                         "duration": r[3], "level": r[4], "description": r[5],
                         "is_enrolled": r[6]} for r in rows]), 200
    except Exception:
        app.logger.exception("Failed to load student course catalog")
        return jsonify({"error": "Unable to load course catalog."}), 500


# -------------------- SCHOOL ADMIN: OWN SCHOOL OVERVIEW --------------------

@app.route("/api/school-admin/overview", methods=["GET"])
@role_required("school_admin")
def school_admin_overview():
    user_id = session.get("user_id")
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT s.id, s.name, s.slug, s.email, s.status
                    FROM users u
                    JOIN schools s ON s.id = u.school_id
                    WHERE u.id = %s AND u.role = 'school_admin'
                    """,
                    (user_id,),
                )
                school = cur.fetchone()

                if school is None:
                    return jsonify({"error": "No school is assigned to this account."}), 403
                if school[4] != "active":
                    return jsonify({"error": "This school account is not currently active."}), 403

                cur.execute(
                    """
                    SELECT id, name, email, role, created_at
                    FROM users
                    WHERE school_id = %s
                    ORDER BY created_at DESC, id DESC
                    """,
                    (school[0],),
                )
                users = cur.fetchall()

                cur.execute(
                    """
                    SELECT id, title, category, duration, level
                    FROM courses
                    WHERE school_id = %s
                    ORDER BY id DESC
                    """,
                    (school[0],),
                )
                courses = cur.fetchall()

        return jsonify({
            "school": {
                "id": school[0], "name": school[1], "slug": school[2],
                "email": school[3], "status": school[4],
            },
            "users": [{
                "id": u[0], "name": u[1], "email": u[2],
                "role": u[3], "created_at": u[4].isoformat(),
            } for u in users],
            "courses": [{
                "id": c[0], "title": c[1], "category": c[2],
                "duration": c[3], "level": c[4],
            } for c in courses],
        }), 200
    except Exception:
        app.logger.exception("Failed to load school admin overview")
        return jsonify({"error": "Unable to load school dashboard."}), 500


# Application startup is defined at the end of this file.


# -------------------- PHASE 4: LEARNING CONTENT & LESSONS --------------------

def content_manager_required(view_function):
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"error": "Authentication required."}), 401
        try:
            with psycopg.connect(**DB_CONFIG) as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT u.school_id, u.role, u.is_active, s.status
                        FROM users u LEFT JOIN schools s ON s.id=u.school_id
                        WHERE u.id=%s
                    """, (user_id,))
                    account = cur.fetchone()
            if not account or not account[2] or account[1] not in {"school_admin", "instructor"}:
                return jsonify({"error": "Active school administrator or assigned instructor access required."}), 403
            if account[0] is None or account[3] != "active":
                return jsonify({"error": "Your school is not active."}), 403
            return view_function(account[0], user_id, account[1], *args, **kwargs)
        except Exception:
            app.logger.exception("Content manager authorization failed")
            return jsonify({"error": "Unable to verify content permissions."}), 500
    return wrapped


def manager_can_access_course(cur, school_id, user_id, role, course_id):
    if role == "school_admin":
        cur.execute("SELECT id, title, status FROM courses WHERE id=%s AND school_id=%s",
                    (course_id, school_id))
    else:
        cur.execute("""
            SELECT c.id, c.title, c.status
            FROM courses c
            JOIN course_instructors ci ON ci.course_id=c.id AND ci.school_id=c.school_id
            WHERE c.id=%s AND c.school_id=%s AND ci.instructor_id=%s
        """, (course_id, school_id, user_id))
    return cur.fetchone()


def content_outline(cur, school_id, course_id, include_drafts=True, student_id=None):
    cur.execute("""
        SELECT id, title, description, sort_order, is_published
        FROM course_sections
        WHERE school_id=%s AND course_id=%s
          AND (%s OR is_published=TRUE)
        ORDER BY sort_order, id
    """, (school_id, course_id, include_drafts))
    sections = cur.fetchall()
    output = []
    for section in sections:
        cur.execute("""
            SELECT l.id, l.title, l.lesson_type, l.content, l.video_url,
                   l.resource_url, l.duration_minutes, l.sort_order, l.status,
                   CASE WHEN %s::INTEGER IS NULL THEN FALSE ELSE EXISTS(
                       SELECT 1 FROM lesson_progress lp
                       WHERE lp.lesson_id=l.id AND lp.student_id=%s
                         AND lp.school_id=l.school_id
                   ) END AS is_completed
            FROM lessons l
            WHERE l.section_id=%s AND l.school_id=%s AND l.course_id=%s
              AND (%s OR l.status='published')
            ORDER BY l.sort_order, l.id
        """, (student_id, student_id, section[0], school_id, course_id, include_drafts))
        lesson_rows = cur.fetchall()
        output.append({
            "id": section[0], "title": section[1], "description": section[2],
            "sort_order": section[3], "is_published": section[4],
            "lessons": [{
                "id": l[0], "title": l[1], "lesson_type": l[2], "content": l[3],
                "video_url": l[4], "resource_url": l[5], "duration_minutes": l[6],
                "sort_order": l[7], "status": l[8], "is_completed": l[9]
            } for l in lesson_rows]
        })
    return output


def validate_section_payload(data):
    title = data.get("title")
    description = data.get("description", "")
    sort_order = data.get("sort_order", 0)
    is_published = data.get("is_published", False)
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 180:
        return None, "Section title is required and must be 180 characters or fewer."
    if not isinstance(description, str) or len(description) > 10000:
        return None, "Section description must be text up to 10,000 characters."
    if not isinstance(sort_order, int) or isinstance(sort_order, bool) or sort_order < 0:
        return None, "sort_order must be a non-negative integer."
    if not isinstance(is_published, bool):
        return None, "is_published must be true or false."
    return (title.strip(), description.strip(), sort_order, is_published), None


def validate_lesson_payload(data):
    title = data.get("title")
    lesson_type = data.get("lesson_type", "text")
    content = data.get("content", "")
    video_url = data.get("video_url", "")
    resource_url = data.get("resource_url", "")
    duration = data.get("duration_minutes", 0)
    sort_order = data.get("sort_order", 0)
    status = data.get("status", "draft")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
        return None, "Lesson title is required and must be 200 characters or fewer."
    if lesson_type not in {"text", "video", "resource", "mixed"}:
        return None, "Invalid lesson type."
    if not all(isinstance(v, str) for v in (content, video_url, resource_url)):
        return None, "Lesson content and URLs must be text."
    if len(content) > 200000 or len(video_url) > 2048 or len(resource_url) > 2048:
        return None, "Lesson content or URL exceeds the allowed size."
    for value, label in ((video_url, "Video"), (resource_url, "Resource")):
        if value and not value.lower().startswith(("https://", "http://")):
            return None, f"{label} URL must begin with http:// or https://."
    if not isinstance(duration, int) or isinstance(duration, bool) or not 0 <= duration <= 1440:
        return None, "Duration must be between 0 and 1440 minutes."
    if not isinstance(sort_order, int) or isinstance(sort_order, bool) or sort_order < 0:
        return None, "sort_order must be a non-negative integer."
    if status not in {"draft", "published"}:
        return None, "Lesson status must be draft or published."
    if lesson_type == "video" and not video_url:
        return None, "A video URL is required for video lessons."
    if lesson_type == "resource" and not resource_url:
        return None, "A resource URL is required for resource lessons."
    return (title.strip(), lesson_type, content, video_url, resource_url,
            duration, sort_order, status), None


@app.route("/api/content/courses/<int:course_id>/outline", methods=["GET"])
@content_manager_required
def content_manager_get_outline(school_id, user_id, role, course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                course = manager_can_access_course(cur, school_id, user_id, role, course_id)
                if not course:
                    return jsonify({"error": "Course not found or you are not assigned to it."}), 404
                sections = content_outline(cur, school_id, course_id, True)
        return jsonify({"course": {"id": course[0], "title": course[1], "status": course[2]},
                        "sections": sections}), 200
    except Exception:
        app.logger.exception("Failed to load course outline")
        return jsonify({"error": "Unable to load course content."}), 500


@app.route("/api/content/courses/<int:course_id>/sections", methods=["POST"])
@content_manager_required
def content_manager_create_section(school_id, user_id, role, course_id):
    data = request.get_json(silent=True) or {}
    fields, error = validate_section_payload(data)
    if error:
        return jsonify({"error": error}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                if not manager_can_access_course(cur, school_id, user_id, role, course_id):
                    return jsonify({"error": "Course not found or you are not assigned to it."}), 404
                cur.execute("""
                    INSERT INTO course_sections (school_id, course_id, title, description, sort_order, is_published)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    RETURNING id, title, description, sort_order, is_published
                """, (school_id, course_id, *fields))
                r = cur.fetchone()
        return jsonify({"id": r[0], "title": r[1], "description": r[2],
                        "sort_order": r[3], "is_published": r[4]}), 201
    except Exception:
        app.logger.exception("Failed to create course section")
        return jsonify({"error": "Unable to create section."}), 500


@app.route("/api/content/sections/<int:section_id>", methods=["PUT", "DELETE"])
@content_manager_required
def content_manager_section(school_id, user_id, role, section_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT course_id FROM course_sections WHERE id=%s AND school_id=%s",
                            (section_id, school_id))
                row = cur.fetchone()
                if not row or not manager_can_access_course(cur, school_id, user_id, role, row[0]):
                    return jsonify({"error": "Section not found or access denied."}), 404
                if request.method == "DELETE":
                    cur.execute("DELETE FROM course_sections WHERE id=%s AND school_id=%s RETURNING id",
                                (section_id, school_id))
                    return jsonify({"message": "Section and its lessons deleted.", "id": section_id}), 200
                fields, error = validate_section_payload(request.get_json(silent=True) or {})
                if error:
                    return jsonify({"error": error}), 400
                cur.execute("""
                    UPDATE course_sections SET title=%s, description=%s, sort_order=%s,
                           is_published=%s, updated_at=NOW()
                    WHERE id=%s AND school_id=%s
                    RETURNING id, title, description, sort_order, is_published
                """, (*fields, section_id, school_id))
                r = cur.fetchone()
        return jsonify({"id": r[0], "title": r[1], "description": r[2],
                        "sort_order": r[3], "is_published": r[4]}), 200
    except Exception:
        app.logger.exception("Failed to update course section")
        return jsonify({"error": "Unable to update section."}), 500


@app.route("/api/content/sections/<int:section_id>/lessons", methods=["POST"])
@content_manager_required
def content_manager_create_lesson(school_id, user_id, role, section_id):
    data = request.get_json(silent=True) or {}
    fields, error = validate_lesson_payload(data)
    if error:
        return jsonify({"error": error}), 400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT course_id FROM course_sections WHERE id=%s AND school_id=%s",
                            (section_id, school_id))
                section = cur.fetchone()
                if not section or not manager_can_access_course(cur, school_id, user_id, role, section[0]):
                    return jsonify({"error": "Section not found or access denied."}), 404
                cur.execute("""
                    INSERT INTO lessons (school_id, course_id, section_id, title, lesson_type,
                      content, video_url, resource_url, duration_minutes, sort_order, status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING id, title, lesson_type, content, video_url, resource_url,
                              duration_minutes, sort_order, status
                """, (school_id, section[0], section_id, *fields))
                r = cur.fetchone()
        return jsonify({"id": r[0], "title": r[1], "lesson_type": r[2], "content": r[3],
                        "video_url": r[4], "resource_url": r[5], "duration_minutes": r[6],
                        "sort_order": r[7], "status": r[8]}), 201
    except Exception:
        app.logger.exception("Failed to create lesson")
        return jsonify({"error": "Unable to create lesson."}), 500


@app.route("/api/content/lessons/<int:lesson_id>", methods=["PUT", "DELETE"])
@content_manager_required
def content_manager_lesson(school_id, user_id, role, lesson_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT course_id FROM lessons WHERE id=%s AND school_id=%s",
                            (lesson_id, school_id))
                row = cur.fetchone()
                if not row or not manager_can_access_course(cur, school_id, user_id, role, row[0]):
                    return jsonify({"error": "Lesson not found or access denied."}), 404
                if request.method == "DELETE":
                    cur.execute("DELETE FROM lessons WHERE id=%s AND school_id=%s RETURNING id",
                                (lesson_id, school_id))
                    return jsonify({"message": "Lesson deleted.", "id": lesson_id}), 200
                fields, error = validate_lesson_payload(request.get_json(silent=True) or {})
                if error:
                    return jsonify({"error": error}), 400
                cur.execute("""
                    UPDATE lessons SET title=%s, lesson_type=%s, content=%s, video_url=%s,
                      resource_url=%s, duration_minutes=%s, sort_order=%s, status=%s, updated_at=NOW()
                    WHERE id=%s AND school_id=%s
                    RETURNING id, title, lesson_type, content, video_url, resource_url,
                              duration_minutes, sort_order, status
                """, (*fields, lesson_id, school_id))
                r = cur.fetchone()
        return jsonify({"id": r[0], "title": r[1], "lesson_type": r[2], "content": r[3],
                        "video_url": r[4], "resource_url": r[5], "duration_minutes": r[6],
                        "sort_order": r[7], "status": r[8]}), 200
    except Exception:
        app.logger.exception("Failed to update lesson")
        return jsonify({"error": "Unable to update lesson."}), 500


@app.route("/api/student/courses/<int:course_id>/content", methods=["GET"])
@role_required("student")
def student_course_content(course_id):
    user_id = session.get("user_id")
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT u.school_id, u.is_active, s.status, c.title, c.status, e.status
                    FROM users u JOIN schools s ON s.id=u.school_id
                    JOIN courses c ON c.school_id=u.school_id
                    JOIN enrollments e ON e.course_id=c.id AND e.school_id=c.school_id
                    WHERE u.id=%s AND c.id=%s AND e.student_id=u.id
                """, (user_id, course_id))
                access = cur.fetchone()
                if not access or not access[1] or access[2] != "active" or access[4] != "published" or access[5] not in {"enrolled", "completed"}:
                    return jsonify({"error": "You must be actively enrolled in this published course to view its lessons."}), 403
                school_id = access[0]
                sections = content_outline(cur, school_id, course_id, False, user_id)
                cur.execute("""
                    SELECT COUNT(*) FILTER (WHERE l.status='published' AND s.is_published),
                           COUNT(lp.id)
                    FROM lessons l JOIN course_sections s ON s.id=l.section_id
                    LEFT JOIN lesson_progress lp ON lp.lesson_id=l.id AND lp.student_id=%s
                    WHERE l.school_id=%s AND l.course_id=%s
                      AND l.status='published' AND s.is_published=TRUE
                """, (user_id, school_id, course_id))
                totals = cur.fetchone()
        return jsonify({"course": {"id": course_id, "title": access[3]},
                        "sections": sections,
                        "progress": {"total_lessons": totals[0] or 0,
                                     "completed_lessons": totals[1] or 0}}), 200
    except Exception:
        app.logger.exception("Failed to load student lessons")
        return jsonify({"error": "Unable to load course lessons."}), 500


@app.route("/api/student/lessons/<int:lesson_id>/complete", methods=["POST"])
@role_required("student")
def student_complete_lesson(lesson_id):
    user_id = session.get("user_id")
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT l.school_id, l.course_id
                    FROM lessons l
                    JOIN course_sections s ON s.id=l.section_id AND s.school_id=l.school_id
                    JOIN courses c ON c.id=l.course_id AND c.school_id=l.school_id
                    JOIN enrollments e ON e.course_id=c.id AND e.school_id=c.school_id
                    JOIN users u ON u.id=e.student_id AND u.school_id=e.school_id
                    JOIN schools sc ON sc.id=u.school_id
                    WHERE l.id=%s AND e.student_id=%s AND e.status IN ('enrolled','completed')
                      AND l.status='published' AND s.is_published=TRUE
                      AND c.status='published' AND u.is_active=TRUE AND sc.status='active'
                """, (lesson_id, user_id))
                lesson = cur.fetchone()
                if not lesson:
                    return jsonify({"error": "Published lesson not found or you are not enrolled."}), 404
                cur.execute("""
                    INSERT INTO lesson_progress (school_id, course_id, lesson_id, student_id)
                    VALUES (%s,%s,%s,%s)
                    ON CONFLICT (lesson_id, student_id)
                    DO UPDATE SET completed_at=NOW(), updated_at=NOW()
                    RETURNING completed_at
                """, (lesson[0], lesson[1], lesson_id, user_id))
                completed_at = cur.fetchone()[0]
        return jsonify({"message": "Lesson marked as completed.",
                        "lesson_id": lesson_id, "completed_at": completed_at.isoformat()}), 200
    except Exception:
        app.logger.exception("Failed to record lesson progress")
        return jsonify({"error": "Unable to save lesson progress."}), 500


# Startup is registered at end of module after all route declarations.


# -------------------- PHASES 5-10: ACADEMIC WORKFLOWS --------------------

def send_notification_email(recipient, title, message, link=""):
    """Deliver email only when SMTP environment settings are configured."""
    host=os.getenv("SMTP_HOST")
    sender=os.getenv("SMTP_FROM")
    if not host or not sender or not recipient:
        return False
    try:
        msg=EmailMessage()
        msg["Subject"]=title
        msg["From"]=sender
        msg["To"]=recipient
        base=os.getenv("PUBLIC_APP_URL", "")
        body=message
        if base and link:
            body += "\n\nOpen LearnSpace: " + base.rstrip("/") + link
        msg.set_content(body)
        with smtplib.SMTP(host,int(os.getenv("SMTP_PORT", "587")),timeout=8) as server:
            if os.getenv("SMTP_USE_TLS", "true").lower() == "true": server.starttls()
            if os.getenv("SMTP_USER"): server.login(os.getenv("SMTP_USER"),os.getenv("SMTP_PASSWORD", ""))
            server.send_message(msg)
        return True
    except Exception:
        app.logger.exception("Notification email delivery failed")
        return False


def workflow_notify(cur, school_id, user_id, title, message, link=""):
    cur.execute("""
        INSERT INTO notifications (school_id,user_id,title,message,link)
        VALUES (%s,%s,%s,%s,%s)
    """, (school_id,user_id,title,message,link))
    cur.execute("SELECT email FROM users WHERE id=%s AND school_id=%s AND is_active=TRUE",(user_id,school_id))
    recipient=cur.fetchone()
    if recipient: send_notification_email(recipient[0],title,message,link)


def workflow_audit(cur, school_id, actor_id, action, entity_type, entity_id=None, details=None):
    cur.execute("""
        INSERT INTO audit_logs (school_id,actor_id,action,entity_type,entity_id,details,ip_address)
        VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s)
    """, (school_id,actor_id,action,entity_type,str(entity_id) if entity_id is not None else None,
          json.dumps(details or {}), request.remote_addr))


def workflow_course_access(cur, school_id, user_id, role, course_id):
    return manager_can_access_course(cur,school_id,user_id,role,course_id)


def workflow_student_school(cur,user_id):
    cur.execute("""
        SELECT u.school_id,u.is_active,s.status
        FROM users u JOIN schools s ON s.id=u.school_id
        WHERE u.id=%s AND u.role='student'
    """,(user_id,))
    row=cur.fetchone()
    if not row or not row[1] or row[2] != "active":
        return None
    return row[0]


@app.route("/api/workflow/courses/<int:course_id>/assignments",methods=["GET","POST"])
@content_manager_required
def workflow_assignments(school_id,user_id,role,course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                if not workflow_course_access(cur,school_id,user_id,role,course_id):
                    return jsonify({"error":"Course not found or access denied."}),404
                if request.method=="GET":
                    cur.execute("""
                        SELECT a.id,a.title,a.instructions,a.due_at,a.max_score,a.status,a.created_at,
                          (SELECT COUNT(*) FROM assignment_submissions x WHERE x.assignment_id=a.id)
                        FROM assignments a WHERE a.school_id=%s AND a.course_id=%s
                        ORDER BY a.created_at DESC
                    """,(school_id,course_id))
                    rows=cur.fetchall()
                    return jsonify([{"id":r[0],"title":r[1],"instructions":r[2],
                      "due_at":r[3].isoformat() if r[3] else None,"max_score":float(r[4]),
                      "status":r[5],"created_at":r[6].isoformat(),"submission_count":r[7]} for r in rows]),200
                data=request.get_json(silent=True) or {}
                title=data.get("title"); instructions=data.get("instructions","")
                due_at=data.get("due_at") or None; max_score=data.get("max_score",100)
                status=data.get("status","published")
                if not isinstance(title,str) or not title.strip() or len(title)>200 or not isinstance(instructions,str) or len(instructions)>50000:
                    return jsonify({"error":"Valid assignment title and instructions are required."}),400
                if not isinstance(max_score,(int,float)) or isinstance(max_score,bool) or not 0 < max_score <= 100000:
                    return jsonify({"error":"max_score must be greater than zero and at most 100000."}),400
                if status not in {"draft","published"}:
                    return jsonify({"error":"Invalid assignment status."}),400
                cur.execute("""
                    INSERT INTO assignments(school_id,course_id,created_by,title,instructions,due_at,max_score,status)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
                """,(school_id,course_id,user_id,title.strip(),instructions,due_at,max_score,status))
                assignment_id=cur.fetchone()[0]
                cur.execute("SELECT student_id FROM enrollments WHERE school_id=%s AND course_id=%s AND status='enrolled'",(school_id,course_id))
                for row in cur.fetchall():
                    workflow_notify(cur,school_id,row[0],"New assignment",title.strip(),f"/student/courses/{course_id}/assignments")
                workflow_audit(cur,school_id,user_id,"assignment.created","assignment",assignment_id,{"course_id":course_id})
        return jsonify({"id":assignment_id,"message":"Assignment created."}),201
    except Exception:
        app.logger.exception("Assignment workflow failed")
        return jsonify({"error":"Unable to process assignments."}),500


@app.route("/api/workflow/assignments/<int:assignment_id>/submissions",methods=["GET","POST"])
@role_required("student","school_admin","instructor")
def workflow_submissions(assignment_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id,course_id,title,instructions,due_at,max_score,status FROM assignments WHERE id=%s",(assignment_id,))
                assignment=cur.fetchone()
                if not assignment:return jsonify({"error":"Assignment not found."}),404
                school_id,course_id=assignment[0],assignment[1]
                cur.execute("SELECT role,school_id,is_active FROM users WHERE id=%s",(user_id,))
                actor=cur.fetchone()
                if not actor or not actor[2] or actor[1]!=school_id:return jsonify({"error":"Access denied."}),403
                if actor[0]=="student":
                    if request.method=="GET":
                        cur.execute("""SELECT id,submission_text,file_url,file_key,submitted_at,score,feedback,status
                            FROM assignment_submissions WHERE assignment_id=%s AND student_id=%s""",(assignment_id,user_id))
                        r=cur.fetchone()
                        return jsonify(None if not r else {"id":r[0],"submission_text":r[1],"file_url":r[2],
                          "download_url":f"/api/workflow/assignments/{assignment_id}/files/{r[3]}" if r[3] else None,
                          "submitted_at":r[4].isoformat(),"score":float(r[5]) if r[5] is not None else None,
                          "feedback":r[6],"status":r[7]}),200
                    if assignment[6]!="published":return jsonify({"error":"This assignment is not accepting submissions."}),403
                    cur.execute("SELECT status FROM enrollments WHERE school_id=%s AND course_id=%s AND student_id=%s",(school_id,course_id,user_id))
                    enrollment=cur.fetchone()
                    if not enrollment or enrollment[0]!="enrolled":return jsonify({"error":"Active enrollment required."}),403
                    data=request.get_json(silent=True) or {}
                    body=data.get("submission_text",""); file_url=data.get("file_url","")
                    if not isinstance(body,str) or len(body)>200000 or not isinstance(file_url,str) or len(file_url)>2048:
                        return jsonify({"error":"Submission content is invalid or too large."}),400
                    if file_url and not file_url.lower().startswith(("https://","http://")):
                        return jsonify({"error":"File URL must use HTTP or HTTPS."}),400
                    if not body.strip() and not file_url:return jsonify({"error":"Provide text or a file link."}),400
                    late=bool(assignment[4] and datetime.now(timezone.utc)>assignment[4])
                    cur.execute("""
                        INSERT INTO assignment_submissions(school_id,course_id,assignment_id,student_id,submission_text,file_url,status)
                        VALUES(%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT(assignment_id,student_id) DO UPDATE SET
                          submission_text=EXCLUDED.submission_text,file_url=EXCLUDED.file_url,
                          submitted_at=NOW(),status=EXCLUDED.status,score=NULL,feedback='',graded_by=NULL,graded_at=NULL
                        RETURNING id,submitted_at,status
                    """,(school_id,course_id,assignment_id,user_id,body,file_url,"late" if late else "submitted"))
                    r=cur.fetchone()
                    cur.execute("SELECT id FROM users WHERE school_id=%s AND role IN ('school_admin','instructor') AND is_active=TRUE",(school_id,))
                    for target in cur.fetchall():
                        if target[0]==user_id:continue
                        workflow_notify(cur,school_id,target[0],"Assignment submitted",f"A student submitted {assignment[2]}.",f"/school-admin/courses/{course_id}/assignments")
                    workflow_audit(cur,school_id,user_id,"assignment.submitted","submission",r[0],{"assignment_id":assignment_id})
                    return jsonify({"id":r[0],"submitted_at":r[1].isoformat(),"status":r[2]}),201
                if request.method=="POST":return jsonify({"error":"Only students can submit assignments."}),403
                if not workflow_course_access(cur,school_id,user_id,actor[0],course_id):return jsonify({"error":"Course access denied."}),403
                cur.execute("""
                    SELECT s.id,s.student_id,u.name,u.email,s.submission_text,s.file_url,s.file_key,s.submitted_at,
                           s.score,s.feedback,s.status
                    FROM assignment_submissions s JOIN users u ON u.id=s.student_id
                    WHERE s.assignment_id=%s ORDER BY s.submitted_at DESC
                """,(assignment_id,))
                rows=cur.fetchall()
        return jsonify([{"id":r[0],"student_id":r[1],"student_name":r[2],"email":r[3],
          "submission_text":r[4],"file_url":r[5],
          "download_url":f"/api/workflow/assignments/{assignment_id}/files/{r[6]}" if r[6] else None,
          "submitted_at":r[7].isoformat(),"score":float(r[8]) if r[8] is not None else None,
          "feedback":r[9],"status":r[10]} for r in rows]),200
    except Exception:
        app.logger.exception("Submission workflow failed")
        return jsonify({"error":"Unable to process submissions."}),500


@app.route("/api/workflow/submissions/<int:submission_id>/grade",methods=["PATCH"])
@content_manager_required
def workflow_grade_submission(school_id,user_id,role,submission_id):
    data=request.get_json(silent=True) or {}
    score=data.get("score"); feedback=data.get("feedback","")
    if not isinstance(score,(int,float)) or isinstance(score,bool) or not isinstance(feedback,str) or len(feedback)>20000:
        return jsonify({"error":"A valid score and feedback are required."}),400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT s.assignment_id,s.student_id,s.course_id,a.max_score,a.title
                    FROM assignment_submissions s JOIN assignments a ON a.id=s.assignment_id
                    WHERE s.id=%s AND s.school_id=%s
                """,(submission_id,school_id))
                row=cur.fetchone()
                if not row or not workflow_course_access(cur,school_id,user_id,role,row[2]):return jsonify({"error":"Submission not found or access denied."}),404
                if score<0 or score>float(row[3]):return jsonify({"error":"Score must be within the assignment maximum."}),400
                cur.execute("""UPDATE assignment_submissions SET score=%s,feedback=%s,status='graded',
                    graded_by=%s,graded_at=NOW() WHERE id=%s""",(score,feedback,user_id,submission_id))
                cur.execute("""INSERT INTO grades(school_id,course_id,student_id,source_type,source_id,title,score,max_score,feedback,graded_by)
                    VALUES(%s,%s,%s,'assignment',%s,%s,%s,%s,%s,%s)""",
                    (school_id,row[2],row[1],submission_id,row[4],score,row[3],feedback,user_id))
                workflow_notify(cur,school_id,row[1],"Assignment graded",f"{row[4]} has been graded.",f"/student/courses/{row[2]}/grades")
                workflow_audit(cur,school_id,user_id,"assignment.graded","submission",submission_id,{"score":score})
        return jsonify({"message":"Submission graded."}),200
    except Exception:
        app.logger.exception("Submission grading failed")
        return jsonify({"error":"Unable to grade submission."}),500


@app.route("/api/workflow/courses/<int:course_id>/quizzes",methods=["GET","POST"])
@content_manager_required
def workflow_quizzes(school_id,user_id,role,course_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                if not workflow_course_access(cur,school_id,user_id,role,course_id):return jsonify({"error":"Course access denied."}),404
                if request.method=="GET":
                    cur.execute("""SELECT id,title,description,time_limit_minutes,max_attempts,pass_score,status
                        FROM quizzes WHERE school_id=%s AND course_id=%s ORDER BY created_at DESC""",(school_id,course_id))
                    rows=cur.fetchall()
                    return jsonify([{"id":r[0],"title":r[1],"description":r[2],"time_limit_minutes":r[3],
                      "max_attempts":r[4],"pass_score":float(r[5]),"status":r[6]} for r in rows]),200
                data=request.get_json(silent=True) or {}
                title=data.get("title"); description=data.get("description",""); questions=data.get("questions")
                limit=data.get("time_limit_minutes",30); attempts=data.get("max_attempts",1); pass_score=data.get("pass_score",50); status=data.get("status","draft")
                if not isinstance(title,str) or not title.strip() or not isinstance(description,str) or not isinstance(questions,list) or not questions or len(questions)>100:
                    return jsonify({"error":"Quiz title, description and 1-100 questions are required."}),400
                total=0
                for q in questions:
                    if not isinstance(q,dict) or not isinstance(q.get("prompt"),str) or not q["prompt"].strip() or q.get("type") not in {"mcq","true_false"}:
                        return jsonify({"error":"Each question needs a prompt and supported type."}),400
                    opts=q.get("options",[])
                    if not isinstance(opts,list) or len(opts)!=(2 if q["type"]=="true_false" else 4) or not all(isinstance(o,dict) and isinstance(o.get("id"),str) and isinstance(o.get("text"),str) for o in opts):
                        return jsonify({"error":"MCQ questions need four options; true/false needs two."}),400
                    if q.get("correct_option_id") not in [o["id"] for o in opts]:
                        return jsonify({"error":"Each question needs a valid correct option."}),400
                    pts=q.get("points",1)
                    if not isinstance(pts,(int,float)) or isinstance(pts,bool) or pts<=0:return jsonify({"error":"Question points must be positive."}),400
                    total+=pts
                if not isinstance(limit,int) or isinstance(limit,bool) or not 1<=limit<=600 or not isinstance(attempts,int) or isinstance(attempts,bool) or not 1<=attempts<=20 or not isinstance(pass_score,(int,float)) or not 0<=pass_score<=100 or status not in {"draft","published"}:
                    return jsonify({"error":"Invalid quiz settings."}),400
                cur.execute("""INSERT INTO quizzes(school_id,course_id,created_by,title,description,questions,time_limit_minutes,max_attempts,pass_score,status)
                    VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s) RETURNING id""",
                    (school_id,course_id,user_id,title.strip(),description,json.dumps(questions),limit,attempts,pass_score,status))
                quiz_id=cur.fetchone()[0]
                workflow_audit(cur,school_id,user_id,"quiz.created","quiz",quiz_id,{"course_id":course_id})
        return jsonify({"id":quiz_id,"message":"Quiz created."}),201
    except Exception:
        app.logger.exception("Quiz creation failed")
        return jsonify({"error":"Unable to process quizzes."}),500


@app.route("/api/workflow/quizzes/<int:quiz_id>/attempts/<int:attempt_id>/answers",methods=["PUT"])
@role_required("student")
def workflow_save_quiz_answers(quiz_id,attempt_id):
    user_id=session["user_id"]
    data=request.get_json(silent=True) or {}
    answers=data.get("answers")
    if not isinstance(answers,dict):
        return jsonify({"error":"Answers must be an object keyed by question ID."}),400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT q.questions,a.expires_at,a.status
                    FROM quiz_attempts a JOIN quizzes q ON q.id=a.quiz_id AND q.school_id=a.school_id
                    JOIN enrollments e ON e.school_id=a.school_id AND e.course_id=a.course_id AND e.student_id=a.student_id
                    JOIN users u ON u.id=a.student_id AND u.is_active=TRUE
                    JOIN schools s ON s.id=a.school_id AND s.status='active'
                    WHERE a.id=%s AND a.quiz_id=%s AND a.student_id=%s
                    AND e.status IN ('enrolled','completed')""",(attempt_id,quiz_id,user_id))
                row=cur.fetchone()
                if not row:
                    return jsonify({"error":"Attempt not found or access denied."}),404
                if row[2]!="in_progress" or not row[1] or datetime.now(timezone.utc)>=row[1]:
                    return jsonify({"error":"This attempt is closed; answers can no longer be saved."}),409
                questions=row[0] if isinstance(row[0],list) else json.loads(row[0])
                by_id={str(q.get("id")):q for q in questions}
                for qid,option_id in answers.items():
                    question=by_id.get(str(qid))
                    if not question:
                        return jsonify({"error":"Unknown question ID in answers."}),400
                    valid_options={str(option.get("id")) for option in question.get("options",[])}
                    if option_id is not None and str(option_id) not in valid_options:
                        return jsonify({"error":"Invalid option for question "+str(qid)+"."}),400
                cur.execute("""UPDATE quiz_attempts SET answers=%s::jsonb
                    WHERE id=%s AND quiz_id=%s AND student_id=%s AND status='in_progress'
                    AND expires_at>NOW() RETURNING id""",(json.dumps(answers),attempt_id,quiz_id,user_id))
                if not cur.fetchone():
                    return jsonify({"error":"Attempt expired or already closed."}),409
        return jsonify({"saved":True,"attempt_id":attempt_id}),200
    except Exception:
        app.logger.exception("Quiz answer autosave failed")
        return jsonify({"error":"Unable to save quiz answers."}),500


@app.route("/api/workflow/quizzes/<int:quiz_id>/attempts",methods=["GET","POST"])
@role_required("student")
def workflow_quiz_attempts(quiz_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT q.school_id,q.course_id,q.title,q.questions,q.time_limit_minutes,q.max_attempts,q.pass_score,q.status,
                    e.status,u.is_active,s.status,q.available_from,q.available_until
                    FROM quizzes q JOIN enrollments e ON e.school_id=q.school_id AND e.course_id=q.course_id AND e.student_id=%s
                    JOIN users u ON u.id=%s JOIN schools s ON s.id=q.school_id WHERE q.id=%s""",(user_id,user_id,quiz_id))
                quiz=cur.fetchone()
                if not quiz or not quiz[9] or quiz[10]!="active" or quiz[8] not in {"enrolled","completed"} or quiz[7]!="published":
                    return jsonify({"error":"Published quiz and active course enrollment required."}),403
                now=datetime.now(timezone.utc)
                if quiz[11] and now < quiz[11]: return jsonify({"error":"This quiz is not available yet."}),403
                if quiz[12] and now > quiz[12]: return jsonify({"error":"The quiz availability window has ended."}),403
                questions=quiz[3] if isinstance(quiz[3],list) else json.loads(quiz[3])
                if request.method=="GET":
                    cur.execute("""SELECT id,score,status,started_at,submitted_at,expires_at,answers FROM quiz_attempts
                        WHERE quiz_id=%s AND student_id=%s ORDER BY started_at DESC""",(quiz_id,user_id))
                    attempts=cur.fetchall()
                    active=next((a for a in attempts if a[2]=="in_progress" and a[5] and a[5]>datetime.now(timezone.utc)),None)
                    # Expire any server-timed attempts whose deadline has passed.
                    cur.execute("""UPDATE quiz_attempts SET status='expired',submitted_at=NOW()
                        WHERE quiz_id=%s AND student_id=%s AND status='in_progress'
                        AND expires_at IS NOT NULL AND expires_at<=NOW()""",(quiz_id,user_id))
                    cur.execute("SELECT id,score,status,started_at,submitted_at,expires_at,answers FROM quiz_attempts WHERE quiz_id=%s AND student_id=%s ORDER BY started_at DESC",(quiz_id,user_id))
                    attempts=cur.fetchall()
                    public=[{k:v for k,v in q.items() if k!="correct_option_id"} for q in questions]
                    if not active:
                        cur.execute("SELECT COUNT(*) FROM quiz_attempts WHERE quiz_id=%s AND student_id=%s",(quiz_id,user_id))
                        if cur.fetchone()[0]>=quiz[5]:
                            return jsonify({"error":"Maximum attempts reached.","attempts":[{"id":a[0],"score":float(a[1]) if a[1] is not None else None,"status":a[2]} for a in attempts]}),409
                        cur.execute("""INSERT INTO quiz_attempts(school_id,course_id,quiz_id,student_id,started_at,expires_at,status)
                            VALUES(%s,%s,%s,%s,NOW(),NOW()+(%s * INTERVAL '1 minute'),'in_progress')
                            RETURNING id,started_at,expires_at""",
                            (quiz[0],quiz[1],quiz_id,user_id,quiz[4]))
                        a=cur.fetchone()
                        active={"id":a[0],"started_at":a[1],"expires_at":a[2],"answers":{}}
                    else:
                        active={"id":active[0],"started_at":active[3],"expires_at":active[5],"answers":active[6] or {}}
                    return jsonify({"quiz":{"id":quiz_id,"title":quiz[2],"questions":public,
                        "time_limit_minutes":quiz[4],"max_attempts":quiz[5]},
                        "attempt":{"id":active["id"],"started_at":active["started_at"].isoformat(),
                        "expires_at":active["expires_at"].isoformat(),"answers":active["answers"]},
                        "attempts":[{"id":a[0],"score":float(a[1]) if a[1] is not None else None,"status":a[2],
                        "started_at":a[3].isoformat(),"submitted_at":a[4].isoformat() if a[4] else None,
                        "expires_at":a[5].isoformat() if a[5] else None} for a in attempts]}),200

                answers=request.get_json(silent=True) or {}
                if not isinstance(answers,dict):
                    return jsonify({"error":"Answers must be an object keyed by question ID."}),400
                cur.execute("""SELECT id,started_at,expires_at FROM quiz_attempts
                    WHERE quiz_id=%s AND student_id=%s AND status='in_progress'
                    ORDER BY started_at DESC LIMIT 1 FOR UPDATE""",(quiz_id,user_id))
                attempt=cur.fetchone()
                if not attempt:
                    return jsonify({"error":"No active attempt. Start the quiz first."}),409
                if not attempt[2] or datetime.now(timezone.utc)>attempt[2]:
                    cur.execute("UPDATE quiz_attempts SET status='expired',submitted_at=NOW() WHERE id=%s",(attempt[0],))
                    return jsonify({"error":"Time limit expired. This attempt is closed."}),409
                by_id={str(q.get("id")):q for q in questions}
                if any(k not in by_id for k in answers):
                    return jsonify({"error":"Unknown question ID in answers."}),400
                earned=0; possible=0
                for qid,q in by_id.items():
                    pts=float(q.get("points",1)); possible+=pts
                    if answers.get(qid)==q.get("correct_option_id"):earned+=pts
                score=round(earned/possible*100,2) if possible else 0
                cur.execute("""UPDATE quiz_attempts SET answers=%s::jsonb,score=%s,submitted_at=NOW(),status='graded'
                    WHERE id=%s RETURNING id""",(json.dumps(answers),score,attempt[0]))
                cur.execute("""INSERT INTO grades(school_id,course_id,student_id,source_type,source_id,title,score,max_score,feedback)
                    VALUES(%s,%s,%s,'quiz',%s,%s,%s,100,%s)""",
                    (quiz[0],quiz[1],user_id,attempt[0],quiz[2],score,"Passed" if score>=float(quiz[6]) else "Not passed"))
                workflow_notify(cur,quiz[0],user_id,"Quiz result",f"{quiz[2]}: {score:.2f}%.",f"/student/courses/{quiz[1]}/grades")
                workflow_audit(cur,quiz[0],user_id,"quiz.submitted","quiz_attempt",attempt[0],{"score":score})
        return jsonify({"attempt_id":attempt[0],"score":score,"passed":score>=float(quiz[6]),"message":"Quiz submitted and graded."}),201
    except Exception:
        app.logger.exception("Quiz attempt failed")
        return jsonify({"error":"Unable to submit quiz."}),500

@app.route("/api/workflow/courses/<int:course_id>/grades",methods=["GET","POST"])
@role_required("school_admin","instructor","student")
def workflow_course_grades(course_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id,role,is_active FROM users WHERE id=%s",(user_id,)); actor=cur.fetchone()
                if not actor or not actor[2] or actor[0] is None:return jsonify({"error":"Active school account required."}),403
                school_id,role=actor[0],actor[1]
                if role=="student":
                    cur.execute("SELECT status FROM enrollments WHERE school_id=%s AND course_id=%s AND student_id=%s",(school_id,course_id,user_id))
                    if not cur.fetchone():return jsonify({"error":"Course enrollment required."}),403
                    student_id=user_id
                else:
                    if not workflow_course_access(cur,school_id,user_id,role,course_id):return jsonify({"error":"Course access denied."}),404
                    if request.method=="POST":
                        data=request.get_json(silent=True) or {}; student_id=data.get("student_id"); title=data.get("title"); score=data.get("score"); maximum=data.get("max_score",100); feedback=data.get("feedback","")
                        if not isinstance(student_id,int) or not isinstance(title,str) or not title.strip() or not isinstance(score,(int,float)) or isinstance(score,bool) or not isinstance(maximum,(int,float)) or maximum<=0 or score<0 or score>maximum or not isinstance(feedback,str):
                            return jsonify({"error":"Valid student, title and score are required."}),400
                        cur.execute("SELECT 1 FROM enrollments WHERE school_id=%s AND course_id=%s AND student_id=%s AND status IN ('enrolled','completed')",(school_id,course_id,student_id))
                        if not cur.fetchone():return jsonify({"error":"Student is not enrolled in this course."}),404
                        cur.execute("""INSERT INTO grades(school_id,course_id,student_id,source_type,title,score,max_score,feedback,graded_by)
                            VALUES(%s,%s,%s,'manual',%s,%s,%s,%s,%s) RETURNING id""",
                            (school_id,course_id,student_id,title.strip(),score,maximum,feedback,user_id))
                        grade_id=cur.fetchone()[0]
                        workflow_notify(cur,school_id,student_id,"New grade",f"{title}: {score}/{maximum}.",f"/student/courses/{course_id}/grades")
                        workflow_audit(cur,school_id,user_id,"grade.created","grade",grade_id)
                        return jsonify({"id":grade_id,"message":"Grade saved."}),201
                    student_id=request.args.get("student_id",type=int)
                if role=="student":
                    student_id=user_id
                else:
                    student_id=request.args.get("student_id",type=int)
                    instructor_assigned=(role=="instructor")
                    if instructor_assigned:
                        cur.execute("""SELECT 1 FROM course_instructors
                            WHERE school_id=%s AND course_id=%s AND instructor_id=%s""",(school_id,course_id,user_id))
                        if not cur.fetchone():return jsonify({"error":"Course access denied."}),404
                params=[school_id,course_id]
                sql="""SELECT g.id,g.student_id,u.name,g.source_type,g.title,g.score,g.max_score,g.feedback,g.graded_at
                    FROM grades g JOIN users u ON u.id=g.student_id AND u.school_id=g.school_id
                    WHERE g.school_id=%s AND g.course_id=%s"""
                if role=="student" or student_id is not None:
                    sql+=" AND g.student_id=%s";params.append(student_id)
                sql+=" ORDER BY g.graded_at DESC,g.id DESC"
                cur.execute(sql,params); rows=cur.fetchall()
                if role=="student" or student_id is not None:
                    cur.execute("""SELECT
                        (SELECT COUNT(*) FROM lessons l JOIN course_sections s
                         ON s.id=l.section_id AND s.school_id=l.school_id
                         WHERE l.school_id=%s AND s.course_id=%s AND l.status='published' AND s.is_published=TRUE),
                        (SELECT COUNT(DISTINCT lp.lesson_id) FROM lesson_progress lp
                         JOIN lessons l ON l.id=lp.lesson_id AND l.school_id=lp.school_id
                         JOIN course_sections s ON s.id=l.section_id AND s.school_id=l.school_id
                         WHERE lp.school_id=%s AND lp.student_id=%s AND s.course_id=%s
                           AND l.status='published' AND s.is_published=TRUE AND lp.completed_at IS NOT NULL)
                        """,(school_id,course_id,school_id,student_id,course_id))
                    progress_row=cur.fetchone()
                    cur.execute("""SELECT COALESCE(SUM(score),0),COALESCE(SUM(max_score),0),COUNT(*)
                        FROM grades WHERE school_id=%s AND course_id=%s AND student_id=%s
                        AND max_score>0""",(school_id,course_id,student_id))
                    totals=cur.fetchone()
                    denominator=float(totals[1] or 0)
                    summary={"earned":float(totals[0] or 0),"possible":denominator,
                      "average_percentage":round(float(totals[0] or 0)*100/denominator,2) if denominator else 0,
                      "graded_items":totals[2],"total_lessons":progress_row[0] or 0,
                      "completed_lessons":progress_row[1] or 0,
                      "progress_percentage":round((progress_row[1] or 0)*100/(progress_row[0] or 1),2) if progress_row[0] else 0}
                else:
                    summary={"graded_items":len(rows),"students":len({r[1] for r in rows}),
                      "average_percentage":round(sum(float(r[5])*100/float(r[6]) for r in rows if r[6]) / max(1,sum(1 for r in rows if r[6])),2)}
        result={"grades":[{"id":r[0],"student_id":r[1],"student_name":r[2],"source_type":r[3],"title":r[4],
          "score":float(r[5]),"max_score":float(r[6]),"percentage":round(float(r[5])*100/float(r[6]),2) if r[6] else 0,"feedback":r[7],"graded_at":r[8].isoformat()} for r in rows],
          "summary":summary}
        return jsonify(result),200
    except Exception:
        app.logger.exception("Gradebook request failed")
        return jsonify({"error":"Unable to retrieve or save grades."}),500


@app.route("/api/workflow/courses/<int:course_id>/gradebook",methods=["GET"])
@role_required("instructor","school_admin")
def workflow_course_gradebook_report(course_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id,role,is_active FROM users WHERE id=%s",(user_id,))
                actor=cur.fetchone()
                if not actor or not actor[2] or actor[0] is None:
                    return jsonify({"error":"Active school account required."}),403
                school_id,role=actor[0],actor[1]
                if not workflow_course_access(cur,school_id,user_id,role,course_id):
                    return jsonify({"error":"Course access denied."}),404
                cur.execute("""SELECT c.id,c.title FROM courses c
                    WHERE c.id=%s AND c.school_id=%s""",(course_id,school_id))
                course=cur.fetchone()
                if not course:return jsonify({"error":"Course not found."}),404
                cur.execute("""SELECT u.id,u.name,u.email,
                    (SELECT COUNT(*) FROM grades g WHERE g.school_id=e.school_id
                     AND g.course_id=e.course_id AND g.student_id=e.student_id) graded_items,
                    COALESCE((SELECT SUM(g.score) FROM grades g WHERE g.school_id=e.school_id
                     AND g.course_id=e.course_id AND g.student_id=e.student_id),0) earned,
                    COALESCE((SELECT SUM(g.max_score) FROM grades g WHERE g.school_id=e.school_id
                     AND g.course_id=e.course_id AND g.student_id=e.student_id),0) possible,
                    COALESCE((SELECT AVG(g.score/g.max_score*100) FROM grades g
                     WHERE g.school_id=e.school_id AND g.course_id=e.course_id
                     AND g.student_id=e.student_id AND g.max_score>0),0) average_percentage,
                    (SELECT COUNT(*) FROM lessons l JOIN course_sections s
                     ON s.id=l.section_id AND s.school_id=l.school_id
                     WHERE s.course_id=e.course_id AND s.school_id=e.school_id
                     AND s.is_published=TRUE AND l.status='published') total_lessons,
                    (SELECT COUNT(DISTINCT lp.lesson_id) FROM lesson_progress lp
                     JOIN lessons l ON l.id=lp.lesson_id AND l.school_id=lp.school_id
                     JOIN course_sections s ON s.id=l.section_id AND s.school_id=l.school_id
                     WHERE lp.student_id=u.id AND lp.school_id=u.school_id AND s.course_id=e.course_id
                     AND s.is_published=TRUE AND l.status='published' AND lp.completed_at IS NOT NULL) completed_lessons
                    FROM enrollments e JOIN users u ON u.id=e.student_id AND u.school_id=e.school_id
                    WHERE e.school_id=%s AND e.course_id=%s AND e.status IN ('enrolled','completed')
                      AND u.role='student' AND u.is_active=TRUE
                    ORDER BY u.name,u.id""",
                    (school_id,course_id))
                roster=cur.fetchall()
                cur.execute("""SELECT g.id,g.student_id,u.name,g.source_type,g.title,g.score,g.max_score,
                    g.feedback,g.graded_at
                    FROM grades g JOIN users u ON u.id=g.student_id AND u.school_id=g.school_id
                    WHERE g.school_id=%s AND g.course_id=%s
                    ORDER BY u.name,g.graded_at DESC,g.id DESC""",(school_id,course_id))
                grades=cur.fetchall()
        learners=[{"student_id":r[0],"student_name":r[1],"email":r[2],"graded_items":r[3],
            "earned":float(r[4]),"possible":float(r[5]),
            "average_percentage":round(float(r[6]),2),
            "total_lessons":r[7] or 0,"completed_lessons":r[8] or 0,
            "progress_percentage":round(r[8]*100/r[7],2) if r[7] else 0} for r in roster]
        all_percentages=[float(g[5])*100/float(g[6]) for g in grades if g[6] and float(g[6])>0]
        return jsonify({"course":{"id":course[0],"title":course[1]},
            "summary":{"students":len(learners),"grade_records":len(grades),
              "average_grade":round(sum(all_percentages)/len(all_percentages),2) if all_percentages else 0,
              "average_progress":round(sum(x["progress_percentage"] for x in learners)/len(learners),2) if learners else 0},
            "students":learners,
            "grades":[{"id":r[0],"student_id":r[1],"student_name":r[2],"source_type":r[3],
              "title":r[4],"score":float(r[5]),"max_score":float(r[6]),
              "percentage":round(float(r[5])*100/float(r[6]),2) if r[6] else 0,
              "feedback":r[7],"graded_at":r[8].isoformat()} for r in grades]}),200
    except Exception:
        app.logger.exception("Course gradebook report failed")
        return jsonify({"error":"Unable to retrieve course gradebook."}),500


@app.route("/api/student/certificates",methods=["GET","POST"])
@role_required("student")
def workflow_certificates():
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                school_id=workflow_student_school(cur,user_id)
                if not school_id:return jsonify({"error":"Active student school account required."}),403
                if request.method=="GET":
                    cur.execute("""SELECT ce.id,ce.certificate_code,ce.issued_at,c.id,c.title,s.name,u.name
                        FROM certificates ce JOIN courses c ON c.id=ce.course_id AND c.school_id=ce.school_id
                        JOIN schools s ON s.id=ce.school_id JOIN users u ON u.id=ce.student_id
                        WHERE ce.student_id=%s AND ce.revoked_at IS NULL ORDER BY ce.issued_at DESC""",(user_id,))
                    rows=cur.fetchall()
                    return jsonify([{"id":r[0],"certificate_code":r[1],"issued_at":r[2].isoformat(),
                      "course_id":r[3],"course_title":r[4],"school":r[5],"student_name":r[6],
                      "download_url":f"/api/student/certificates/{r[0]}/pdf",
                      "verify_url":f"/api/certificates/verify/{r[1]}"} for r in rows]),200
                data=request.get_json(silent=True) or {}; course_id=data.get("course_id")
                if not isinstance(course_id,int):return jsonify({"error":"course_id is required."}),400
                cur.execute("""SELECT c.title FROM courses c JOIN enrollments e ON e.course_id=c.id AND e.school_id=c.school_id
                    WHERE c.id=%s AND c.school_id=%s AND e.student_id=%s AND e.status IN ('enrolled','completed') AND c.status='published'""",
                    (course_id,school_id,user_id))
                course=cur.fetchone()
                if not course:return jsonify({"error":"Course enrollment required."}),403
                cur.execute("""SELECT COUNT(*) FROM lessons l JOIN course_sections s ON s.id=l.section_id
                    WHERE l.school_id=%s AND l.course_id=%s AND l.status='published' AND s.is_published=TRUE""",(school_id,course_id))
                total=cur.fetchone()[0]
                cur.execute("""SELECT COUNT(*) FROM lesson_progress WHERE school_id=%s AND course_id=%s AND student_id=%s""",(school_id,course_id,user_id))
                done=cur.fetchone()[0]
                if total==0 or done<total:return jsonify({"error":"Complete all published lessons before requesting a certificate.","completed":done,"total":total}),409
                cur.execute("""SELECT id,certificate_code,issued_at FROM certificates
                    WHERE course_id=%s AND school_id=%s AND student_id=%s AND revoked_at IS NULL""",(course_id,school_id,user_id))
                cert=cur.fetchone()
                if not cert:
                    code=f"LS-{school_id}-{course_id}-{user_id}-{uuid.uuid4().hex[:10].upper()}"
                    cur.execute("""INSERT INTO certificates(school_id,course_id,student_id,certificate_code)
                        VALUES(%s,%s,%s,%s) RETURNING id,certificate_code,issued_at""",(school_id,course_id,user_id,code))
                    cert=cur.fetchone()
                    workflow_audit(cur,school_id,user_id,"certificate.issued","certificate",cert[0])
                cur.execute("SELECT name FROM users WHERE id=%s",(user_id,))
                student_name=cur.fetchone()[0]
                cur.execute("SELECT name FROM schools WHERE id=%s",(school_id,))
                school_name=cur.fetchone()[0]
        return jsonify({"id":cert[0],"certificate_code":cert[1],"issued_at":cert[2].isoformat(),
            "course_title":course[0],"download_url":f"/api/student/certificates/{cert[0]}/pdf"}),200
    except Exception:
        app.logger.exception("Certificate request failed")
        return jsonify({"error":"Unable to issue certificate."}),500


@app.route("/api/student/certificates/<int:certificate_id>/pdf",methods=["GET"])
@role_required("student")
def workflow_download_certificate_pdf(certificate_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT ce.certificate_code,ce.issued_at,c.title,s.name,u.name
                    FROM certificates ce JOIN courses c ON c.id=ce.course_id AND c.school_id=ce.school_id
                    JOIN schools s ON s.id=ce.school_id JOIN users u ON u.id=ce.student_id
                    WHERE ce.id=%s AND ce.student_id=%s AND ce.revoked_at IS NULL""",
                    (certificate_id,session["user_id"]))
                row=cur.fetchone()
        if not row:return jsonify({"error":"Certificate not found or revoked."}),404
        pdf=build_certificate_pdf(row[4],row[2],row[3],row[0],row[1].strftime("%d %B %Y"))
        response=Response(pdf,mimetype="application/pdf")
        response.headers["Content-Disposition"]=f'attachment; filename="LearnSpace-{row[0]}.pdf"'
        response.headers["Cache-Control"]="no-store"
        return response
    except Exception:
        app.logger.exception("Certificate PDF generation failed")
        return jsonify({"error":"Unable to generate certificate PDF."}),500


ALLOWED_UPLOAD_EXTENSIONS={"pdf","png","jpg","jpeg","gif","webp","txt","doc","docx","xls","xlsx","ppt","pptx","zip"}


@app.route("/api/workflow/assignments/<int:assignment_id>/upload",methods=["POST"])
@limiter.limit("10 per hour")
@role_required("student")
def workflow_upload_assignment_file(assignment_id):
    user_id=session["user_id"]
    uploaded=request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error":"Choose a file to upload."}),400
    original=secure_filename(uploaded.filename)
    ext=original.rsplit(".",1)[-1].lower() if "." in original else ""
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        return jsonify({"error":"This file type is not allowed."}),415
    uploaded.stream.seek(0,os.SEEK_END)
    size=uploaded.stream.tell()
    uploaded.stream.seek(0)
    if size<=0 or size>app.config["MAX_FILE_SIZE"]:
        return jsonify({"error":"File is empty or exceeds the 10 MB upload limit."}),413
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT a.school_id,a.course_id,a.status,e.status,u.is_active,s.status
                    FROM assignments a JOIN enrollments e ON e.school_id=a.school_id AND e.course_id=a.course_id AND e.student_id=%s
                    JOIN users u ON u.id=%s JOIN schools s ON s.id=a.school_id WHERE a.id=%s""",(user_id,user_id,assignment_id))
                row=cur.fetchone()
                if not row or not row[4] or row[5]!="active" or row[2]!="published" or row[3]!="enrolled":
                    return jsonify({"error":"Active enrollment and a published assignment are required."}),403
                school_id,course_id=row[0],row[1]
                storage=Path(app.config["UPLOAD_FOLDER"])/str(school_id)/str(assignment_id)
                storage.mkdir(parents=True,exist_ok=True)
                stored=f"{uuid.uuid4().hex}.{ext}"
                uploaded.save(storage/stored)
                cur.execute("""INSERT INTO assignment_submissions(school_id,course_id,assignment_id,student_id,submission_text,file_key,status)
                    VALUES(%s,%s,%s,%s,'',%s,'submitted')
                    ON CONFLICT(assignment_id,student_id) DO UPDATE SET file_key=EXCLUDED.file_key,submitted_at=NOW(),status='submitted',score=NULL,feedback='',graded_by=NULL,graded_at=NULL
                    RETURNING id""",(school_id,course_id,assignment_id,user_id,stored))
                submission_id=cur.fetchone()[0]
                workflow_audit(cur,school_id,user_id,"assignment.file_uploaded","submission",submission_id,{"filename":original,"size":size})
        return jsonify({"submission_id":submission_id,"filename":original,"size":size,"message":"File uploaded successfully."}),201
    except Exception:
        app.logger.exception("Assignment file upload failed")
        return jsonify({"error":"Unable to upload the attachment."}),500


@app.route("/api/workflow/assignments/<int:assignment_id>/files/<string:stored_name>",methods=["GET"])
@role_required("student","school_admin","instructor")
def workflow_download_assignment_file(assignment_id,stored_name):
    user_id=session["user_id"]
    if not re.fullmatch(r"[a-f0-9]{32}\.[a-z0-9]{1,8}",stored_name):
        return jsonify({"error":"File not found."}),404
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT a.school_id,a.course_id,s.student_id FROM assignments a
                    JOIN assignment_submissions s ON s.assignment_id=a.id AND s.school_id=a.school_id
                    WHERE a.id=%s AND s.file_key=%s""",(assignment_id,stored_name))
                row=cur.fetchone()
                if not row:return jsonify({"error":"File not found."}),404
                school_id,course_id,student_id=row
                cur.execute("SELECT role,school_id FROM users WHERE id=%s AND is_active=TRUE",(user_id,))
                actor=cur.fetchone()
                if not actor or actor[1]!=school_id:return jsonify({"error":"Access denied."}),403
                if actor[0]=="student" and student_id!=user_id:return jsonify({"error":"Access denied."}),403
                if actor[0] in {"instructor","school_admin"} and not workflow_course_access(cur,school_id,user_id,actor[0],course_id):return jsonify({"error":"Access denied."}),403
        folder=Path(app.config["UPLOAD_FOLDER"])/str(school_id)/str(assignment_id)
        return send_from_directory(folder,stored_name,as_attachment=True,download_name=stored_name,conditional=True)
    except Exception:
        app.logger.exception("Assignment file download failed")
        return jsonify({"error":"Unable to download the attachment."}),500


@app.route("/api/notifications",methods=["GET"])
@role_required("student","instructor","school_admin","super_admin","admin")
def workflow_notifications():
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""SELECT id,title,message,link,created_at,read_at FROM notifications
                    WHERE user_id=%s ORDER BY created_at DESC LIMIT 100""",(user_id,))
                rows=cur.fetchall()
        return jsonify([{"id":r[0],"title":r[1],"message":r[2],"link":r[3],
          "created_at":r[4].isoformat(),"read_at":r[5].isoformat() if r[5] else None} for r in rows]),200
    except Exception:
        app.logger.exception("Notifications retrieval failed")
        return jsonify({"error":"Unable to retrieve notifications."}),500


@app.route("/api/notifications/<int:notification_id>/read",methods=["PATCH"])
@role_required("student","instructor","school_admin","super_admin","admin")
def workflow_mark_notification_read(notification_id):
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE notifications SET read_at=NOW() WHERE id=%s AND user_id=%s RETURNING id",(notification_id,session["user_id"]))
                if not cur.fetchone():return jsonify({"error":"Notification not found."}),404
        return jsonify({"message":"Notification marked as read."}),200
    except Exception:
        app.logger.exception("Notification update failed")
        return jsonify({"error":"Unable to update notification."}),500


@app.route("/api/school-admin/analytics",methods=["GET"])
@role_required("school_admin")
def workflow_school_analytics():
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id FROM users WHERE id=%s AND role='school_admin' AND is_active=TRUE",(user_id,))
                row=cur.fetchone()
                if not row or row[0] is None:return jsonify({"error":"School administrator access required."}),403
                school_id=row[0]
                cur.execute("""SELECT
                    (SELECT COUNT(*) FROM users WHERE school_id=%s AND role='student' AND is_active),
                    (SELECT COUNT(*) FROM users WHERE school_id=%s AND role='instructor' AND is_active),
                    (SELECT COUNT(*) FROM courses WHERE school_id=%s AND status='published'),
                    (SELECT COUNT(*) FROM enrollments WHERE school_id=%s AND status='enrolled'),
                    (SELECT COUNT(*) FROM assignments WHERE school_id=%s),
                    (SELECT COUNT(*) FROM assignment_submissions WHERE school_id=%s),
                    (SELECT COUNT(*) FROM grades WHERE school_id=%s),
                    (SELECT COUNT(*) FROM certificates WHERE school_id=%s AND revoked_at IS NULL)
                """,(school_id,)*8)
                counts=cur.fetchone()
                cur.execute("""SELECT c.id,c.title,
                    (SELECT COUNT(DISTINCT e.student_id) FROM enrollments e
                     WHERE e.course_id=c.id AND e.school_id=c.school_id AND e.status IN ('enrolled','completed')),
                    (SELECT COUNT(*) FROM grades g WHERE g.course_id=c.id AND g.school_id=c.school_id),
                    COALESCE((SELECT AVG(g.score/g.max_score*100) FROM grades g
                     WHERE g.course_id=c.id AND g.school_id=c.school_id AND g.max_score>0),0)
                    FROM courses c WHERE c.school_id=%s ORDER BY c.title""",(school_id,))
                courses=cur.fetchall()
        return jsonify({"summary":{"students":counts[0],"instructors":counts[1],"published_courses":counts[2],
          "active_enrollments":counts[3],"assignments":counts[4],"submissions":counts[5],"grades":counts[6],"certificates":counts[7]},
          "courses":[{"id":r[0],"title":r[1],"enrollments":r[2],"grade_records":r[3],"average_percentage":round(float(r[4]),2)} for r in courses],
          "charts":{"enrollments_by_course":[{"label":r[1],"value":r[2]} for r in courses],
                    "average_grade_by_course":[{"label":r[1],"value":round(float(r[4]),2)} for r in courses]}}),200
    except Exception:
        app.logger.exception("Analytics request failed")
        return jsonify({"error":"Unable to load school analytics."}),500


@app.route("/api/school-admin/analytics/report",methods=["GET"])
@role_required("school_admin")
def workflow_school_analytics_report():
    user_id=session["user_id"]
    report_type=request.args.get("type","courses")
    if report_type not in {"courses","students","grades","assessments"}:
        return jsonify({"error":"Unsupported report type."}),400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id FROM users WHERE id=%s AND role='school_admin' AND is_active=TRUE",(user_id,))
                actor=cur.fetchone()
                if not actor or actor[0] is None:return jsonify({"error":"School administrator access required."}),403
                school_id=actor[0]
                if report_type=="courses":
                    cur.execute("""SELECT c.id,c.title,c.status,COUNT(DISTINCT e.student_id),
                        COUNT(DISTINCT g.id),COALESCE(ROUND(AVG(g.score/g.max_score*100)::numeric,2),0)
                        FROM courses c LEFT JOIN enrollments e ON e.school_id=c.school_id AND e.course_id=c.id AND e.status IN ('enrolled','completed')
                        LEFT JOIN grades g ON g.school_id=c.school_id AND g.course_id=c.id
                        WHERE c.school_id=%s GROUP BY c.id,c.title,c.status ORDER BY c.title""",(school_id,))
                    headers=["course_id","course","status","learners","grade_records","average_grade_percent"]
                    rows=cur.fetchall()
                elif report_type=="students":
                    cur.execute("""SELECT u.id,u.name,u.email,COUNT(DISTINCT e.course_id),
                        COUNT(DISTINCT g.id),COALESCE(ROUND(AVG(g.score/g.max_score*100)::numeric,2),0)
                        FROM users u LEFT JOIN enrollments e ON e.student_id=u.id AND e.school_id=u.school_id AND e.status IN ('enrolled','completed')
                        LEFT JOIN grades g ON g.student_id=u.id AND g.school_id=u.school_id
                        WHERE u.school_id=%s AND u.role='student' AND u.is_active=TRUE
                        GROUP BY u.id,u.name,u.email ORDER BY u.name""",(school_id,))
                    headers=["student_id","student_name","email","courses","grade_records","average_grade_percent"]
                    rows=cur.fetchall()
                elif report_type=="grades":
                    cur.execute("""SELECT g.id,u.name,c.title,g.source_type,g.title,g.score,g.max_score,
                        ROUND((g.score/g.max_score*100)::numeric,2),g.graded_at
                        FROM grades g JOIN users u ON u.id=g.student_id AND u.school_id=g.school_id
                        JOIN courses c ON c.id=g.course_id AND c.school_id=g.school_id
                        WHERE g.school_id=%s ORDER BY g.graded_at DESC""",(school_id,))
                    headers=["grade_id","student","course","source","item","score","max_score","percentage","graded_at"]
                    rows=cur.fetchall()
                else:
                    cur.execute("""SELECT c.title,
                        (SELECT COUNT(*) FROM assignments a WHERE a.school_id=c.school_id AND a.course_id=c.id),
                        (SELECT COUNT(*) FROM assignment_submissions s WHERE s.school_id=c.school_id AND s.course_id=c.id),
                        (SELECT COUNT(*) FROM quizzes q WHERE q.school_id=c.school_id AND q.course_id=c.id),
                        (SELECT COUNT(*) FROM quiz_attempts qa WHERE qa.school_id=c.school_id AND qa.course_id=c.id),
                        (SELECT COUNT(*) FROM quiz_attempts qa WHERE qa.school_id=c.school_id AND qa.course_id=c.id AND qa.status='graded')
                        FROM courses c WHERE c.school_id=%s ORDER BY c.title""",(school_id,))
                    headers=["course","assignments","submissions","quizzes","quiz_attempts","graded_attempts"]
                    rows=cur.fetchall()
        from flask import Response
        import csv, io
        output=io.StringIO()
        writer=csv.writer(output)
        writer.writerow(headers)
        writer.writerows([[v.isoformat() if hasattr(v,"isoformat") else v for v in row] for row in rows])
        export_format=(request.args.get("format","csv") or "csv").lower()
        filename=f"learnspace-{report_type}-report"
        if export_format=="csv":
            response=Response("\ufeff"+output.getvalue(),mimetype="text/csv; charset=utf-8")
            response.headers["Content-Disposition"]=f'attachment; filename="{filename}.csv"'
        elif export_format=="xlsx":
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font, PatternFill, Alignment
                from openpyxl.utils import get_column_letter
            except ImportError:
                return jsonify({"error":"Excel export dependency is unavailable. Install openpyxl."}),503
            workbook=Workbook()
            sheet=workbook.active
            sheet.title=report_type.title()[:31]
            sheet.append(headers)
            for row in rows:
                sheet.append([v.isoformat() if hasattr(v,"isoformat") else v for v in row])
            for cell in sheet[1]:
                cell.font=Font(bold=True,color="FFFFFF")
                cell.fill=PatternFill("solid",fgColor="4055D7")
                cell.alignment=Alignment(horizontal="center")
            sheet.freeze_panes="A2"
            sheet.auto_filter.ref=sheet.dimensions
            for column in sheet.columns:
                letter=get_column_letter(column[0].column)
                width=min(max(max(len(str(cell.value or "")) for cell in column)+2,12),42)
                sheet.column_dimensions[letter].width=width
            buffer=io.BytesIO()
            workbook.save(buffer)
            response=Response(buffer.getvalue(),mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            response.headers["Content-Disposition"]=f'attachment; filename="{filename}.xlsx"'
        elif export_format=="pdf":
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import landscape, A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import mm
            from xml.sax.saxutils import escape
            buffer=io.BytesIO()
            doc=SimpleDocTemplate(buffer,pagesize=landscape(A4),rightMargin=12*mm,leftMargin=12*mm,topMargin=12*mm,bottomMargin=12*mm)
            styles=getSampleStyleSheet()
            story=[Paragraph("LearnSpace — "+escape(report_type.title())+" Report",styles["Title"]),Spacer(1,8)]
            table_data=[[Paragraph("<b>"+escape(str(h))+"</b>",styles["BodyText"]) for h in headers]]
            for row in rows:
                table_data.append([Paragraph(escape(v.isoformat() if hasattr(v,"isoformat") else str(v if v is not None else "")),styles["BodyText"]) for v in row])
            table=Table(table_data,repeatRows=1)
            table.setStyle(TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#4055D7")),
                ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#D9DEEA")),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F4F6FB")]),
                ("FONTSIZE",(0,0),(-1,-1),7),
                ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]))
            story.append(table)
            doc.build(story)
            response=Response(buffer.getvalue(),mimetype="application/pdf")
            response.headers["Content-Disposition"]=f'attachment; filename="{filename}.pdf"'
        else:
            return jsonify({"error":"Unsupported export format. Use csv, xlsx, or pdf."}),400
        response.headers["Cache-Control"]="no-store"
        return response
    except Exception:
        app.logger.exception("School analytics report export failed")
        return jsonify({"error":"Unable to export report."}),500


@app.route("/api/school-admin/audit-logs",methods=["GET"])
@role_required("school_admin")
def workflow_audit_logs():
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id FROM users WHERE id=%s AND role='school_admin' AND is_active=TRUE",(user_id,))
                row=cur.fetchone()
                if not row or row[0] is None:return jsonify({"error":"Access denied."}),403
                cur.execute("""SELECT a.id,a.actor_id,u.name,a.action,a.entity_type,a.entity_id,a.details,a.ip_address,a.created_at
                    FROM audit_logs a LEFT JOIN users u ON u.id=a.actor_id
                    WHERE a.school_id=%s ORDER BY a.created_at DESC LIMIT 200""",(row[0],))
                logs=cur.fetchall()
        return jsonify([{"id":r[0],"actor_id":r[1],"actor_name":r[2],"action":r[3],"entity_type":r[4],
          "entity_id":r[5],"details":r[6],"ip_address":str(r[7]) if r[7] else None,"created_at":r[8].isoformat()} for r in logs]),200
    except Exception:
        app.logger.exception("Audit log request failed")
        return jsonify({"error":"Unable to load audit logs."}),500


@app.before_request
def workflow_csrf_protection():
    if request.method in {"POST","PUT","PATCH","DELETE"} and request.path.startswith("/api/"):
        if request.headers.get("Origin"):
            allowed=os.getenv("FRONTEND_ORIGIN","http://localhost:5173").rstrip("/")
            if request.headers.get("Origin").rstrip("/")!=allowed:
                return jsonify({"error":"Untrusted request origin."}),403
    if request.method in {"POST","PUT","PATCH","DELETE"} and request.path.startswith("/api/"):
        if session.get("user_id") is not None:
            expected=request.cookies.get("learnspace_csrf")
            supplied=request.headers.get("X-CSRF-Token")
            if not expected or not supplied or not __import__("hmac").compare_digest(expected,supplied):
                return jsonify({"error":"CSRF validation failed. Refresh and retry."}),403


@app.route("/api/csrf-token",methods=["GET"])
@limiter.limit("60 per minute")
def workflow_csrf_token():
    import secrets
    token=request.cookies.get("learnspace_csrf") or secrets.token_urlsafe(32)
    response=jsonify({"csrf_token":token})
    response.set_cookie("learnspace_csrf",token,httponly=False,secure=app.config["SESSION_COOKIE_SECURE"],
        samesite=app.config["SESSION_COOKIE_SAMESITE"],path="/",max_age=app.config["PERMANENT_SESSION_LIFETIME"])
    response.headers["Cache-Control"]="no-store"
    response.headers["Pragma"]="no-cache"
    return response


@app.after_request
def workflow_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options","nosniff")
    response.headers.setdefault("X-Frame-Options","DENY")
    response.headers.setdefault("Referrer-Policy","strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy","camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Cache-Control","no-store" if request.path.startswith("/api/") else "no-cache")
    return response

@app.route("/api/student/courses/<int:course_id>/assignments",methods=["GET"])
@role_required("student")
def workflow_student_assignments(course_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                school_id=workflow_student_school(cur,user_id)
                if not school_id:return jsonify({"error":"Active student account required."}),403
                cur.execute("""SELECT a.id,a.title,a.instructions,a.due_at,a.max_score,a.status,
                    s.id,s.score,s.feedback,s.status,s.submitted_at
                    FROM assignments a JOIN enrollments e ON e.course_id=a.course_id AND e.school_id=a.school_id
                    LEFT JOIN assignment_submissions s ON s.assignment_id=a.id AND s.student_id=e.student_id
                    WHERE a.school_id=%s AND a.course_id=%s AND e.student_id=%s
                      AND e.status='enrolled' AND a.status='published'
                    ORDER BY a.due_at NULLS LAST,a.id""",(school_id,course_id,user_id))
                rows=cur.fetchall()
        return jsonify([{"id":r[0],"title":r[1],"instructions":r[2],"due_at":r[3].isoformat() if r[3] else None,
          "max_score":float(r[4]),"status":r[5],"submission_id":r[6],
          "score":float(r[7]) if r[7] is not None else None,"feedback":r[8],
          "submission_status":r[9],"submitted_at":r[10].isoformat() if r[10] else None} for r in rows]),200
    except Exception:
        app.logger.exception("Student assignments retrieval failed")
        return jsonify({"error":"Unable to retrieve assignments."}),500


@app.route("/api/student/courses/<int:course_id>/quizzes",methods=["GET"])
@role_required("student")
def workflow_student_quizzes(course_id):
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                school_id=workflow_student_school(cur,user_id)
                if not school_id:return jsonify({"error":"Active student account required."}),403
                cur.execute("""SELECT q.id,q.title,q.description,q.time_limit_minutes,q.max_attempts,q.pass_score,
                    (SELECT COUNT(*) FROM quiz_attempts qa WHERE qa.quiz_id=q.id AND qa.student_id=%s) attempts_used
                    FROM quizzes q JOIN enrollments e ON e.course_id=q.course_id AND e.school_id=q.school_id
                    WHERE q.school_id=%s AND q.course_id=%s AND e.student_id=%s
                      AND e.status IN ('enrolled','completed') AND q.status='published'
                    ORDER BY q.created_at DESC""",(user_id,school_id,course_id,user_id))
                rows=cur.fetchall()
        return jsonify([{"id":r[0],"title":r[1],"description":r[2],"time_limit_minutes":r[3],
          "max_attempts":r[4],"pass_score":float(r[5]),"attempts_used":r[6]} for r in rows]),200
    except Exception:
        app.logger.exception("Student quizzes retrieval failed")
        return jsonify({"error":"Unable to retrieve quizzes."}),500

@app.route("/api/student/progress",methods=["GET"])
@role_required("student")
def workflow_student_progress():
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                school_id=workflow_student_school(cur,user_id)
                if not school_id:return jsonify({"error":"Active student account required."}),403
                cur.execute("""
                    SELECT c.id,c.title,
                      (SELECT COUNT(*) FROM lessons l
                       JOIN course_sections s ON s.id=l.section_id AND s.school_id=l.school_id
                       WHERE l.school_id=c.school_id AND s.course_id=c.id
                         AND l.status='published' AND s.is_published=TRUE) total_lessons,
                      (SELECT COUNT(DISTINCT lp.lesson_id) FROM lesson_progress lp
                       JOIN lessons l ON l.id=lp.lesson_id AND l.school_id=lp.school_id
                       JOIN course_sections s ON s.id=l.section_id AND s.school_id=l.school_id
                       WHERE lp.school_id=c.school_id AND lp.student_id=e.student_id
                         AND s.course_id=c.id AND l.status='published' AND s.is_published=TRUE
                         AND lp.completed_at IS NOT NULL) completed_lessons,
                      COALESCE((SELECT AVG(g.score/g.max_score*100) FROM grades g
                       WHERE g.school_id=c.school_id AND g.course_id=c.id
                         AND g.student_id=e.student_id AND g.max_score>0),0) average_grade
                    FROM enrollments e JOIN courses c ON c.id=e.course_id AND c.school_id=e.school_id
                    WHERE e.student_id=%s AND e.school_id=%s AND e.status IN ('enrolled','completed')
                    ORDER BY c.title
                """,(user_id,school_id))
                rows=cur.fetchall()
        return jsonify([{"course_id":r[0],"course_title":r[1],"total_lessons":r[2] or 0,
          "completed_lessons":r[3] or 0,"progress_percent":round((r[3] or 0)*100/(r[2] or 1),2) if r[2] else 0,
          "average_grade":round(float(r[4]),2)} for r in rows]),200
    except Exception:
        app.logger.exception("Student progress request failed")
        return jsonify({"error":"Unable to retrieve learning progress."}),500


@app.route("/api/workflow/courses/<int:course_id>/performance",methods=["GET"])
@role_required("instructor","school_admin")
def workflow_course_performance(course_id):
    """Course-scoped student comparison and recent grade trend."""
    user_id=session["user_id"]
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT school_id,role,is_active FROM users WHERE id=%s",(user_id,))
                actor=cur.fetchone()
                if not actor or not actor[2] or actor[0] is None:
                    return jsonify({"error":"Active school account required."}),403
                school_id,role=actor[0],actor[1]
                if not workflow_course_access(cur,school_id,user_id,role,course_id):
                    return jsonify({"error":"Course access denied."}),404
                cur.execute("""SELECT u.id,u.name,
                    COALESCE((SELECT SUM(g.score)*100/NULLIF(SUM(g.max_score),0)
                      FROM grades g WHERE g.school_id=e.school_id AND g.course_id=e.course_id
                      AND g.student_id=e.student_id AND g.max_score>0),0) weighted_score,
                    (SELECT COUNT(*) FROM lessons l JOIN course_sections cs
                      ON cs.id=l.section_id AND cs.school_id=l.school_id
                      WHERE cs.course_id=e.course_id AND cs.school_id=e.school_id
                      AND cs.is_published=TRUE AND l.status='published') total_lessons,
                    (SELECT COUNT(DISTINCT lp.lesson_id) FROM lesson_progress lp
                      JOIN lessons l ON l.id=lp.lesson_id AND l.school_id=lp.school_id
                      JOIN course_sections cs ON cs.id=l.section_id AND cs.school_id=l.school_id
                      WHERE lp.school_id=e.school_id AND lp.student_id=e.student_id
                      AND cs.course_id=e.course_id AND cs.is_published=TRUE
                      AND l.status='published' AND lp.completed_at IS NOT NULL) completed_lessons
                    FROM enrollments e JOIN users u ON u.id=e.student_id AND u.school_id=e.school_id
                    WHERE e.school_id=%s AND e.course_id=%s AND e.status IN ('enrolled','completed')
                    AND u.role='student' AND u.is_active=TRUE ORDER BY u.name,u.id""",(school_id,course_id))
                rows=cur.fetchall()
                cur.execute("""SELECT DATE_TRUNC('week',g.graded_at)::date,
                    ROUND(AVG(g.score/NULLIF(g.max_score,0)*100)::numeric,2),COUNT(*)
                    FROM grades g WHERE g.school_id=%s AND g.course_id=%s AND g.max_score>0
                    GROUP BY 1 ORDER BY 1""",(school_id,course_id))
                trend=cur.fetchall()
        students=[]
        for row in rows:
            score=round(float(row[2] or 0),2)
            total=row[3] or 0; completed=row[4] or 0
            progress=round(completed*100/total,2) if total else 0
            students.append({"student_id":row[0],"student_name":row[1],
                "weighted_score":score,"total_lessons":total,"completed_lessons":completed,
                "progress_percentage":progress,
                "at_risk":bool((score<50) or (progress<30 and total>0))})
        return jsonify({"students":students,
            "trend":[{"week":r[0].isoformat(),"average_percentage":float(r[1] or 0),"grade_records":r[2]} for r in trend],
            "risk_count":sum(1 for x in students if x["at_risk"]),
            "comparison_method":"weighted points = total earned / total possible; risk threshold = score below 50% or lesson progress below 30%"}),200
    except Exception:
        app.logger.exception("Course performance report failed")
        return jsonify({"error":"Unable to retrieve course performance report."}),500


@app.route("/api/certificates/verify/<string:certificate_code>",methods=["GET"])
def workflow_verify_certificate(certificate_code):
    if len(certificate_code) > 80:
        return jsonify({"valid":False,"message":"Invalid certificate code."}),400
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT ce.certificate_code,ce.issued_at,ce.revoked_at,c.title,s.name,u.name
                    FROM certificates ce JOIN courses c ON c.id=ce.course_id AND c.school_id=ce.school_id
                    JOIN schools s ON s.id=ce.school_id JOIN users u ON u.id=ce.student_id
                    WHERE ce.certificate_code=%s
                """,(certificate_code,))
                r=cur.fetchone()
        if not r:return jsonify({"valid":False,"message":"Certificate not found."}),404
        return jsonify({"valid":r[2] is None,"certificate_code":r[0],"issued_at":r[1].isoformat(),
          "course_title":r[3],"school":r[4],"student":r[5],
          "message":"Certificate is valid." if r[2] is None else "Certificate has been revoked."}),200
    except Exception:
        app.logger.exception("Certificate verification failed")
        return jsonify({"error":"Unable to verify certificate."}),500


@app.route("/api/health",methods=["GET"])
def workflow_health():
    try:
        with psycopg.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:cur.execute("SELECT 1")
        return jsonify({"status":"ok","service":"LearnSpace API","database":"connected"}),200
    except Exception:
        app.logger.exception("Health check failed")
        return jsonify({"status":"error","service":"LearnSpace API","database":"unavailable"}),503

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true", port=int(os.getenv("PORT", "5000")))




