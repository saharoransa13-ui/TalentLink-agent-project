"""Access gate in front of the team's job-ads API (/hr) and the admin pages.

The HR code itself is not changed; this middleware decides who may call what.

/hr (job ads)
  GET  /hr/jobs/                 public (?mine=1: the logged-in company's jobs only)
  POST /hr/jobs/{id}/apply       public; CV at most 10 MB; the CV file is linked to the job
  POST /hr/jobs/                 company login; the job is saved under the company's own
                                 name and linked to the company
  DELETE /hr/jobs/{id}           company login + owner of the job
  GET  /hr/jobs/{id}/applications, POST /hr/jobs/{id}/rank      same
  GET  /hr/uploads/...           company login + owner of the job the CV was sent to
  /hr/docs, /hr/redoc, /hr/openapi.json                         blocked

Admin pages (/docs, /redoc, /openapi.json, /rag/ingest)
  When ADMIN_PASSWORD is set in .env the browser asks for it (HTTP Basic, any user
  name). When it is not set they stay open, for local development only.
"""
import base64
import hmac
import json
import os
import re
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

from backend import accounts

SESSION_COOKIE = "tl_session"
MAX_CV_BYTES = 10 * 1024 * 1024 + 64 * 1024     # 10 MB file + form fields
ADMIN_PATHS = ("/docs", "/redoc", "/openapi.json", "/rag/ingest")
HR_HIDDEN = ("/hr/docs", "/hr/redoc", "/hr/openapi.json")

JOB_ACTION = re.compile(r"^/hr/jobs/(\d+)(?:/(applications|rank))?/?$")
APPLY = re.compile(r"^/hr/jobs/(\d+)/apply/?$")


def session_token(scope) -> str | None:
    for name, value in scope.get("headers", []):
        if name == b"cookie":
            cookie = SimpleCookie()
            try:
                cookie.load(value.decode("latin-1"))
            except Exception:
                return None
            morsel = cookie.get(SESSION_COOKIE)
            return morsel.value if morsel else None
    return None


def _header(scope, key: bytes) -> str:
    for name, value in scope.get("headers", []):
        if name == key:
            return value.decode("latin-1")
    return ""


async def _reply(send, status: int, body: dict, headers: list | None = None):
    data = json.dumps(body).encode()
    await send({"type": "http.response.start", "status": status, "headers": [
        (b"content-type", b"application/json"), (b"content-length", str(len(data)).encode()),
        *(headers or [])]})
    await send({"type": "http.response.body", "body": data})


async def _read_body(receive) -> bytes:
    body, more = b"", True
    while more:
        message = await receive()
        body += message.get("body", b"")
        more = message.get("more_body", False)
    return body


def _replay(body: bytes):
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}
    return receive


class AccessGate:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path, method = scope["path"], scope["method"]

        if path.startswith(ADMIN_PATHS):
            if not self._admin_ok(scope):
                return await _reply(send, 401, {"detail": "Admin password required."},
                                    [(b"www-authenticate", b'Basic realm="TalentLink admin"')])
            return await self.app(scope, receive, send)

        if not path.startswith("/hr"):
            return await self.app(scope, receive, send)
        if path.startswith(HR_HIDDEN):
            return await _reply(send, 404, {"detail": "Not Found"})

        company = accounts.session_company(session_token(scope))
        need_login = lambda: _reply(send, 401, {"detail": "Company login required.", "code": "login_required"})
        not_yours = lambda: _reply(send, 403, {"detail": "This job belongs to another company.", "code": "not_owner"})

        # Public: list of jobs (optionally only mine) and applying.
        if path.rstrip("/") == "/hr/jobs" and method == "GET":
            mine = parse_qs(scope.get("query_string", b"").decode()).get("mine") == ["1"]
            if not mine:
                return await self.app(scope, receive, send)
            if not company:
                return await need_login()
            return await self._filter_mine(scope, receive, send, company)

        if APPLY.match(path) and method == "POST":
            length = _header(scope, b"content-length")
            if length.isdigit() and int(length) > MAX_CV_BYTES:
                return await _reply(send, 413, {"detail": "The CV file is too large (10 MB maximum)."})
            return await self._capture(scope, receive, send, self._remember_cv)

        # Company only from here on.
        if path.rstrip("/") == "/hr/jobs" and method == "POST":
            if not company:
                return await need_login()
            body = await _read_body(receive)
            try:
                job = json.loads(body or b"{}")
                job["company"] = company["name"]        # a company posts under its own name
                body = json.dumps(job).encode()
            except (json.JSONDecodeError, TypeError):
                pass                                    # the HR app returns the validation error
            scope = dict(scope, headers=[(k, v) for k, v in scope["headers"] if k != b"content-length"]
                         + [(b"content-length", str(len(body)).encode())])
            return await self._capture(scope, _replay(body), send,
                                       lambda data: accounts.set_job_owner(int(data["id"]), company["id"]))

        match = JOB_ACTION.match(path)
        if match:
            if not company:
                return await need_login()
            if not accounts.can_manage_job(int(match.group(1)), company["id"]):
                return await not_yours()
            return await self.app(scope, receive, send)

        if path.startswith("/hr/uploads/"):
            if not company:
                return await need_login()
            job_id = accounts.cv_job(path.rsplit("/", 1)[-1])
            if job_id is not None and not accounts.can_manage_job(job_id, company["id"]):
                return await not_yours()
            return await self.app(scope, receive, send)

        return await self.app(scope, receive, send)

    # ------------------------------------------------------------ helpers ----

    @staticmethod
    def _admin_ok(scope) -> bool:
        password = os.getenv("ADMIN_PASSWORD", "")
        if not password:
            return True
        auth = _header(scope, b"authorization")
        if not auth.lower().startswith("basic "):
            return False
        try:
            _, _, given = base64.b64decode(auth[6:]).decode().partition(":")
        except Exception:
            return False
        return hmac.compare_digest(given.encode(), password.encode())

    @staticmethod
    def _remember_cv(data: dict) -> None:
        name = str(data.get("cv_path", "")).replace("\\", "/").rsplit("/", 1)[-1]
        if name and data.get("job_id") is not None:
            accounts.record_cv(name, int(data["job_id"]))

    async def _capture(self, scope, receive, send, on_success):
        """Run the request, and on a 200 JSON answer call on_success(data)."""
        start, chunks = None, []

        async def keep(message):
            nonlocal start
            if message["type"] == "http.response.start":
                start = message
            else:
                chunks.append(message.get("body", b""))

        await self.app(scope, receive, keep)
        body = b"".join(chunks)
        if start and start["status"] == 200:
            try:
                on_success(json.loads(body))
            except (ValueError, KeyError, TypeError):
                pass
        await send(start)
        await send({"type": "http.response.body", "body": body})

    async def _filter_mine(self, scope, receive, send, company):
        start, chunks = None, []

        async def keep(message):
            nonlocal start
            if message["type"] == "http.response.start":
                start = message
            else:
                chunks.append(message.get("body", b""))

        await self.app(scope, receive, keep)
        body = b"".join(chunks)
        if start and start["status"] == 200:
            mine = accounts.owned_job_ids(company["id"])
            owned = accounts.all_owned_job_ids()
            jobs = [j for j in json.loads(body) if j["id"] in mine or j["id"] not in owned]
            body = json.dumps(jobs).encode()
            start = dict(start, headers=[(k, v) for k, v in start["headers"] if k != b"content-length"]
                         + [(b"content-length", str(len(body)).encode())])
        await send(start)
        await send({"type": "http.response.body", "body": body})
