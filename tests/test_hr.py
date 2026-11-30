"""Tests for the job ads (HR) feature mounted under /hr on the main server."""

import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.hr.backend as hr
from backend import accounts
from backend.hr.agent import CandidateEvaluation, RankingReport
from backend.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Use a temporary database and upload folder, so tests never touch real job data."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    hr.Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def test_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    hr.app.dependency_overrides[hr.get_db] = test_db
    monkeypatch.setattr(hr, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(accounts, "DB_PATH", tmp_path / "accounts.db")
    test_client = TestClient(app)
    # Creating and managing jobs needs a company login.
    assert test_client.post("/auth/signup", json={
        "name": "TechCorp", "email": "hr@techcorp.example", "password": "secret-pass-1"}).status_code == 200
    yield test_client
    hr.app.dependency_overrides.clear()


def docx_bytes(text):
    doc = Document()
    doc.add_paragraph(text)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def create_job(client):
    response = client.post("/hr/jobs/", json={
        "title": "Backend Developer",
        "company": "TechCorp",
        "description": "Python, FastAPI, SQL",
    })
    assert response.status_code == 200
    return response.json()["id"]


def apply(client, job_id, name="Sara Ali", email="sara@example.com"):
    return client.post(
        f"/hr/jobs/{job_id}/apply",
        data={"applicant_name": name, "applicant_email": email},
        files={"cv_file": ("cv.docx", docx_bytes("Python developer with FastAPI"),
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )


def test_jobs_page_is_served():
    response = TestClient(app).get("/jobs")
    assert response.status_code == 200
    assert "jobs-list" in response.text


def test_company_page_is_served():
    response = TestClient(app).get("/company")
    assert response.status_code == 200
    assert "add-job-form" in response.text


def test_create_list_and_apply(client):
    job_id = create_job(client)
    assert [j["id"] for j in client.get("/hr/jobs/").json()] == [job_id]

    response = apply(client, job_id)
    assert response.status_code == 200
    applications = client.get(f"/hr/jobs/{job_id}/applications").json()
    assert len(applications) == 1 and applications[0]["applicant_name"] == "Sara Ali"


def test_apply_rejects_bad_email_and_file_type(client):
    job_id = create_job(client)
    assert apply(client, job_id, email="not-an-email").status_code == 422
    response = client.post(
        f"/hr/jobs/{job_id}/apply",
        data={"applicant_name": "Sara", "applicant_email": "sara@example.com"},
        files={"cv_file": ("cv.txt", b"text", "text/plain")},
    )
    assert response.status_code == 400


def test_apply_rejects_renamed_file(client):
    job_id = create_job(client)
    response = client.post(
        f"/hr/jobs/{job_id}/apply",
        data={"applicant_name": "Sara", "applicant_email": "sara@example.com"},
        files={"cv_file": ("cv.pdf", b"MZ this is not a pdf", "application/pdf")},
    )
    assert response.status_code == 400
    assert client.get(f"/hr/jobs/{job_id}/applications").json() == []


def test_delete_job_removes_it(client):
    job_id = create_job(client)
    apply(client, job_id)
    assert client.delete(f"/hr/jobs/{job_id}").status_code == 200
    assert client.get("/hr/jobs/").json() == []


def test_rank_uses_the_agent(client, monkeypatch):
    job_id = create_job(client)
    app_id = apply(client, job_id).json()["id"]

    def fake_rank(job_title, job_description, applications):
        return RankingReport(
            ranked_candidates=[CandidateEvaluation(
                application_id=app_id, applicant_name="Sara Ali", match_score=80,
                strengths=["Python"], missing_skills=["Docker"], summary="Good fit.",
            )],
            top_recommendation="Sara Ali.",
        )

    monkeypatch.setattr(hr, "rank_applicants_for_job", fake_rank)
    response = client.post(f"/hr/jobs/{job_id}/rank")
    assert response.status_code == 200
    assert response.json()["ranked_candidates"][0]["match_score"] == 80


def test_rank_without_applicants_returns_400(client):
    job_id = create_job(client)
    assert client.post(f"/hr/jobs/{job_id}/rank").status_code == 400
