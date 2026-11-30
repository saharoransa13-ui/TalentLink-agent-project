"""Company accounts for the job-ads feature: sign up, log in, sessions, job ownership.

Stored in data/accounts.db (SQLite, standard library only):
  companies  id, name, email, password_hash, created_at
  sessions   token_hash, company_id, expires_at      (the browser keeps only the token)
  job_owner  job_id -> company_id                     (jobs live in the team's jobs.db)
  cv_files   file name -> job_id                      (who may download an applicant's CV)

Passwords are hashed with scrypt and a random salt; session tokens are random and
stored only as SHA-256 hashes, so a copied database gives no working logins.
"""
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("ACCOUNTS_DB", ROOT / "data" / "accounts.db"))
SESSION_SECONDS = 8 * 3600
MIN_PASSWORD = 8


class AccountError(ValueError):
    """code: email_taken / bad_login / weak_password / bad_input."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, created_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, company_id INTEGER NOT NULL,
            expires_at REAL NOT NULL,
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS job_owner (
            job_id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS cv_files (
            file_name TEXT PRIMARY KEY, job_id INTEGER NOT NULL);
    """)
    return con


# ------------------------------------------------------------- passwords ----

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                                n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


# -------------------------------------------------------------- accounts ----

def sign_up(name: str, email: str, password: str) -> dict:
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not 2 <= len(name) <= 100 or "@" not in email or len(email) > 200:
        raise AccountError("bad_input", "Enter the company name and a valid e-mail.")
    if not MIN_PASSWORD <= len(password or "") <= 128:
        raise AccountError("weak_password", f"The password must be at least {MIN_PASSWORD} characters.")
    with _db() as con:
        try:
            cur = con.execute(
                "INSERT INTO companies (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, hash_password(password), time.time()))
        except sqlite3.IntegrityError:
            raise AccountError("email_taken", "An account with this e-mail already exists.") from None
        return {"id": cur.lastrowid, "name": name, "email": email}


def log_in(email: str, password: str) -> dict:
    with _db() as con:
        row = con.execute("SELECT id, name, email, password_hash FROM companies WHERE email = ?",
                          ((email or "").strip().lower(),)).fetchone()
    # Same answer for a wrong e-mail and a wrong password.
    if not row or not check_password(password or "", row[3]):
        raise AccountError("bad_login", "Wrong e-mail or password.")
    return {"id": row[0], "name": row[1], "email": row[2]}


# -------------------------------------------------------------- sessions ----

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(company_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with _db() as con:
        con.execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
        con.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                    (_token_hash(token), company_id, time.time() + SESSION_SECONDS))
    return token


def session_company(token: str | None) -> dict | None:
    if not token or len(token) > 100:
        return None
    with _db() as con:
        row = con.execute(
            "SELECT c.id, c.name, c.email FROM sessions s JOIN companies c ON c.id = s.company_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?", (_token_hash(token), time.time())).fetchone()
    return {"id": row[0], "name": row[1], "email": row[2]} if row else None


def end_session(token: str | None) -> None:
    if token:
        with _db() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


# ------------------------------------------------------------- ownership ----

def set_job_owner(job_id: int, company_id: int) -> None:
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO job_owner VALUES (?, ?)", (job_id, company_id))


def job_owner(job_id: int) -> int | None:
    with _db() as con:
        row = con.execute("SELECT company_id FROM job_owner WHERE job_id = ?", (job_id,)).fetchone()
    return row[0] if row else None


def can_manage_job(job_id: int, company_id: int) -> bool:
    """The owner may manage a job. Jobs made before accounts existed have no owner:
    any logged-in company may manage those (local test data)."""
    owner = job_owner(job_id)
    return owner is None or owner == company_id


def owned_job_ids(company_id: int) -> set[int]:
    with _db() as con:
        return {r[0] for r in con.execute("SELECT job_id FROM job_owner WHERE company_id = ?", (company_id,))}


def all_owned_job_ids() -> set[int]:
    with _db() as con:
        return {r[0] for r in con.execute("SELECT job_id FROM job_owner")}


def record_cv(file_name: str, job_id: int) -> None:
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO cv_files VALUES (?, ?)", (file_name, job_id))


def cv_job(file_name: str) -> int | None:
    with _db() as con:
        row = con.execute("SELECT job_id FROM cv_files WHERE file_name = ?", (file_name,)).fetchone()
    return row[0] if row else None
