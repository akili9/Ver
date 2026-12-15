"""Account sign-up, login and session tokens for the Neuro API.

Standard library only:
- Users and sessions live in SQLite (``data/auth.db`` by default; ``/data/`` is git-ignored).
  Override the location with the ``NEURO_AUTH_DB`` environment variable.
- Passwords are hashed with PBKDF2-HMAC-SHA256 (600k iterations, 16-byte per-user salt).
- Session tokens are 32 random bytes; only their SHA-256 digest is stored, so a leaked
  database cannot be replayed as live sessions.
- Login failures are rate-limited per email and never reveal whether an account exists.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from neuro.config import project_root

PBKDF2_ITERATIONS = 600_000
SESSION_TTL_SHORT = 12 * 60 * 60  # 12 hours
SESSION_TTL_REMEMBER = 30 * 24 * 60 * 60  # 30 days
MAX_FAILED_LOGINS = 5
LOCKOUT_WINDOW = 10 * 60  # seconds

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
ROLES = ("Radiologist", "Clinical reviewer", "Researcher", "Workspace admin")


def db_path() -> Path:
    return Path(os.environ.get("NEURO_AUTH_DB") or project_root() / "data" / "auth.db")


_init_lock = threading.Lock()
_initialized: set[str] = set()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    key = str(path)
    if key not in _initialized:
        with _init_lock:
            if key not in _initialized:
                path.parent.mkdir(parents=True, exist_ok=True)
                with sqlite3.connect(path) as conn:
                    conn.executescript(
                        """
                        CREATE TABLE IF NOT EXISTS users (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            email TEXT NOT NULL UNIQUE,
                            name TEXT NOT NULL,
                            organization TEXT NOT NULL DEFAULT '',
                            role TEXT NOT NULL DEFAULT 'Radiologist',
                            password_hash TEXT NOT NULL,
                            created_at TEXT NOT NULL
                        );
                        CREATE TABLE IF NOT EXISTS sessions (
                            token_hash TEXT PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            expires_at REAL NOT NULL,
                            created_at TEXT NOT NULL
                        );
                        CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
                        """
                    )
                _initialized.add(key)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---- passwords & tokens ---------------------------------------------------------


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


# Computed once so unknown-email logins cost the same as real ones (no timing oracle).
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_session(conn: sqlite3.Connection, user_id: int, remember: bool) -> str:
    token = secrets.token_urlsafe(32)
    ttl = SESSION_TTL_REMEMBER if remember else SESSION_TTL_SHORT
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (_token_digest(token), user_id, time.time() + ttl, _now_iso()),
    )
    return token


# ---- rate limiting (in-memory, per email) ---------------------------------------

_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()


def _recent_failures(email: str) -> list[float]:
    cutoff = time.time() - LOCKOUT_WINDOW
    with _failures_lock:
        hits = [t for t in _failures.get(email, []) if t > cutoff]
        _failures[email] = hits
        return hits


def _record_failure(email: str) -> None:
    with _failures_lock:
        _failures.setdefault(email, []).append(time.time())


def _clear_failures(email: str) -> None:
    with _failures_lock:
        _failures.pop(email, None)


# ---- schemas ----------------------------------------------------------------------


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    organization: str
    role: str
    created_at: str


class AuthResponse(BaseModel):
    token: str
    user: UserOut


def _clean_email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 254:
        raise ValueError("Enter a valid email address.")
    return v


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=10, max_length=256)
    organization: str = Field(default="", max_length=160)
    role: str = "Radiologist"
    accept_terms: bool = False

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return _clean_email(v)

    @field_validator("name", "organization")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("password")
    @classmethod
    def _strong(cls, v: str) -> str:
        if not (re.search(r"[a-z]", v) and re.search(r"[A-Z]", v)):
            raise ValueError("Use both upper and lower case letters.")
        if not re.search(r"[\d\W_]", v):
            raise ValueError("Include a number or symbol.")
        return v

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if v not in ROLES:
            raise ValueError(f"Role must be one of: {', '.join(ROLES)}.")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=256)
    remember: bool = False

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


def _user_out(row: sqlite3.Row) -> UserOut:
    return UserOut(
        id=row["id"],
        email=row["email"],
        name=row["name"],
        organization=row["organization"],
        role=row["role"],
        created_at=row["created_at"],
    )


# ---- dependency ------------------------------------------------------------------


def _bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


def current_user(authorization: str | None = Header(default=None)) -> UserOut:
    """FastAPI dependency: the signed-in user, or 401."""
    token = _bearer(authorization)
    if token:
        with connect() as conn:
            row = conn.execute(
                """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
                   WHERE s.token_hash = ? AND s.expires_at > ?""",
                (_token_digest(token), time.time()),
            ).fetchone()
        if row:
            return _user_out(row)
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer"},
    )


# ---- routes ----------------------------------------------------------------------

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest) -> AuthResponse:
    if not body.accept_terms:
        raise HTTPException(status_code=400, detail="Please accept the terms to create an account.")
    with connect() as conn:
        try:
            cur = conn.execute(
                """INSERT INTO users (email, name, organization, role, password_hash, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (body.email, body.name, body.organization, body.role, hash_password(body.password), _now_iso()),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409, detail="An account with this email already exists. Sign in instead."
            ) from exc
        user_id = int(cur.lastrowid or 0)
        token = create_session(conn, user_id, remember=True)
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return AuthResponse(token=token, user=_user_out(row))


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest) -> AuthResponse:
    if len(_recent_failures(body.email)) >= MAX_FAILED_LOGINS:
        raise HTTPException(
            status_code=429, detail="Too many sign-in attempts. Wait 10 minutes and try again."
        )
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
        ok = verify_password(body.password, row["password_hash"] if row else _DUMMY_HASH)
        if not row or not ok:
            _record_failure(body.email)
            raise HTTPException(status_code=401, detail="That email and password don’t match an account.")
        _clear_failures(body.email)
        token = create_session(conn, row["id"], remember=body.remember)
    return AuthResponse(token=token, user=_user_out(row))


@router.get("/me", response_model=UserOut)
def me(user: UserOut = Depends(current_user)) -> UserOut:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(authorization: str | None = Header(default=None)) -> None:
    token = _bearer(authorization)
    if token:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_digest(token),))
