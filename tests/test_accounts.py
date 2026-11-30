"""Company accounts and the access gate in front of the job-ads API."""
import base64
import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.hr.backend as hr
import backend.main as m
from backend import accounts


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    hr.Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    def test_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()
    hr.app.dependency_overrides[hr.get_db] = test_db
    monkeypatch.setattr(hr, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(accounts, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(m, "_login_limiter", m.RateLimiter(limit=100, window=60))
    yield lambda: TestClient(m.app)
    hr.app.dependency_overrides.clear()


def signup(client, name, email, password="long-password-1"):
    return client.post("/auth/signup", json={"name": name, "email": email, "password": password})


def post_job(client, title="Backend Developer", company="Someone Else Inc"):
    return client.post("/hr/jobs/", json={"title": title, "company": company, "description": "Python"})


def cv():
    doc = Document()
    doc.add_paragraph("Python developer")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def apply(client, job_id):
    return client.post(f"/hr/jobs/{job_id}/apply",
                       data={"applicant_name": "Sara", "applicant_email": "sara@example.com"},
                       files={"cv_file": ("cv.docx", cv(), "application/octet-stream")})


def test_password_hash_and_check():
    stored = accounts.hash_password("long-password-1")
    assert stored.startswith("scrypt$") and "long-password-1" not in stored
    assert accounts.check_password("long-password-1", stored)
    assert not accounts.check_password("wrong-password", stored)


def test_signup_login_logout(make_client):
    c = make_client()
    assert c.get("/auth/me").status_code == 401
    assert signup(c, "TechCorp", "HR@TechCorp.example").json()["company"]["name"] == "TechCorp"
    assert c.get("/auth/me").json()["company"]["email"] == "hr@techcorp.example"
    assert signup(make_client(), "Copy", "hr@techcorp.example").status_code == 409       # e-mail taken
    assert signup(make_client(), "Weak", "weak@x.example", "short").status_code == 400  # weak password
    c.post("/auth/logout")
    assert c.get("/auth/me").status_code == 401
    bad = c.post("/auth/login", json={"email": "hr@techcorp.example", "password": "nope-nope"})
    assert bad.status_code == 401 and bad.json()["detail"]["code"] == "bad_login"
    assert c.post("/auth/login", json={"email": "hr@techcorp.example",
                                       "password": "long-password-1"}).status_code == 200


def test_session_cookie_is_http_only(make_client):
    r = signup(make_client(), "TechCorp", "hr@techcorp.example")
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "long-password-1" not in cookie


def test_visitors_can_list_and_apply_but_not_manage(make_client):
    company = make_client()
    signup(company, "TechCorp", "hr@techcorp.example")
    job_id = post_job(company).json()["id"]

    visitor = make_client()
    assert [j["id"] for j in visitor.get("/hr/jobs/").json()] == [job_id]
    assert apply(visitor, job_id).status_code == 200
    assert post_job(visitor).status_code == 401
    assert visitor.get(f"/hr/jobs/{job_id}/applications").status_code == 401
    assert visitor.post(f"/hr/jobs/{job_id}/rank").status_code == 401
    assert visitor.delete(f"/hr/jobs/{job_id}").status_code == 401
    assert visitor.get("/hr/jobs/?mine=1").status_code == 401


def test_company_sees_only_its_own_jobs_and_applicants(make_client):
    a, b = make_client(), make_client()
    signup(a, "TechCorp", "hr@techcorp.example")
    signup(b, "OtherCo", "hr@otherco.example")
    job_a = post_job(a).json()
    job_b = post_job(b, "Data Analyst").json()
    assert job_a["company"] == "TechCorp"                       # posted under its own name
    application = apply(make_client(), job_a["id"]).json()

    assert [j["id"] for j in a.get("/hr/jobs/?mine=1").json()] == [job_a["id"]]
    assert [j["id"] for j in b.get("/hr/jobs/?mine=1").json()] == [job_b["id"]]
    assert b.get(f"/hr/jobs/{job_a['id']}/applications").status_code == 403
    assert b.post(f"/hr/jobs/{job_a['id']}/rank").status_code == 403
    assert b.delete(f"/hr/jobs/{job_a['id']}").status_code == 403
    file_name = application["cv_path"].replace("\\", "/").rsplit("/", 1)[-1]
    assert b.get(f"/hr/uploads/cvs/{file_name}").status_code == 403
    assert make_client().get(f"/hr/uploads/cvs/{file_name}").status_code == 401
    assert a.get(f"/hr/jobs/{job_a['id']}/applications").status_code == 200


def test_too_large_cv_and_hidden_hr_docs(make_client):
    c = make_client()
    big = c.post("/hr/jobs/1/apply", content=b"x", headers={"content-length": str(20 * 1024 * 1024),
                                                             "content-type": "multipart/form-data; boundary=x"})
    assert big.status_code == 413
    assert c.get("/hr/docs").status_code == 404 and c.get("/hr/openapi.json").status_code == 404


def test_admin_pages_need_the_admin_password(make_client, monkeypatch):
    c = make_client()
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert c.get("/openapi.json").status_code == 200                  # not set: open (local use)
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret")
    assert c.get("/docs").status_code == 401
    assert c.post("/rag/ingest").status_code == 401
    good = base64.b64encode(b"admin:admin-secret").decode()
    bad = base64.b64encode(b"admin:wrong").decode()
    assert c.get("/openapi.json", headers={"Authorization": f"Basic {bad}"}).status_code == 401
    assert c.get("/openapi.json", headers={"Authorization": f"Basic {good}"}).status_code == 200
