import os
import uuid
import shutil
from pathlib import Path
from typing import List
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, APIRouter
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from pydantic import BaseModel, Field, EmailStr, ValidationError, field_validator
from backend.hr.agent import rank_applicants_for_job, RankingReport

UPLOAD_DIR = "uploads/cvs"
os.makedirs(UPLOAD_DIR, exist_ok=True)

SQLALCHEMY_DATABASE_URL = "sqlite:///./jobs.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    company = Column(String)
    description = Column(Text)
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")

class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    applicant_name = Column(String)
    applicant_email = Column(String)
    cv_path = Column(String)  
    job = relationship("Job", back_populates="applications")

Base.metadata.create_all(bind=engine)

class JobCreate(BaseModel):
    title: str = Field(..., example="Software Engineer", description="The title of the job position.", min_length=3, max_length=100)
    company: str = Field(..., example="TechCorp", description="The name of the company offering the job.", min_length=2, max_length=100)
    description: str = Field(..., example="We are looking for a skilled software engineer to join our team.", description="A brief description of the job position.")

class JobOut(JobCreate):
    id: int
    class Config:
        from_attributes = True

class ApplicationCreate(BaseModel):
    applicant_name: str = Field(min_length=1, max_length=150)
    applicant_email: EmailStr

    @field_validator("applicant_name", mode="before")
    @classmethod
    def strip_applicant_name(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

class ApplicationOut(BaseModel):
    id: int
    job_id: int
    applicant_name: str
    applicant_email: str
    cv_path: str
    class Config:
        from_attributes = True



app = APIRouter()

# app = FastAPI(title="Job Board API with File Upload")

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/jobs/", response_model=JobOut)
def create_job(job: JobCreate, db: Session = Depends(get_db)):
    db_job = Job(**job.model_dump())
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job


@app.get("/jobs/", response_model=List[JobOut])
def read_jobs(db: Session = Depends(get_db)):
    return db.query(Job).all()


@app.delete("/jobs/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    for application in job.applications:
        if application.cv_path and os.path.exists(application.cv_path):
            try:
                os.remove(application.cv_path)
            except OSError:
                pass

    db.delete(job)
    db.commit()
    return {"message": "The job and all associated CV files were deleted successfully"}


@app.post("/jobs/{job_id}/apply", response_model=ApplicationOut)
def apply_for_job(
    job_id: int,
    applicant_name: str = Form(...),
    applicant_email: str = Form(...),
    cv_file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    try:
        applicant = ApplicationCreate.model_validate({
            "applicant_name": applicant_name,
            "applicant_email": applicant_email,
        })
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(include_input=False),
        ) from exc

    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    allowed_extensions = {".pdf", ".doc", ".docx"}
    if not cv_file.filename:
        raise HTTPException(status_code=400, detail="A CV file is required")
    file_ext = Path(cv_file.filename).suffix.lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail="Only PDF or Word files are allowed")
    signatures = {".pdf": b"%PDF-", ".docx": b"PK\x03\x04", ".doc": b"\xd0\xcf\x11\xe0"}
    if not cv_file.file.read(8).startswith(signatures[file_ext]):  # real file, not just a renamed one
        raise HTTPException(status_code=400, detail="The file is not a real PDF or Word file")
    cv_file.file.seek(0)

    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    file_path = Path(UPLOAD_DIR) / unique_filename
    with file_path.open("wb") as buffer:
        shutil.copyfileobj(cv_file.file, buffer)

    db_app = Application(
        job_id=job_id,
        applicant_name=applicant.applicant_name,
        applicant_email=str(applicant.applicant_email),
        cv_path=file_path.as_posix(),
    )
    db.add(db_app)
    db.commit()
    db.refresh(db_app)
    return db_app


@app.get("/jobs/{job_id}/applications", response_model=List[ApplicationOut])
def get_job_applications(job_id: int, db: Session = Depends(get_db)):
    return db.query(Application).filter(Application.job_id == job_id).all()

# 6. Run the AI agent to compare and rank applicants for a job.
@app.post("/jobs/{job_id}/rank", response_model=RankingReport)
def rank_job_applicants(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if not job.applications:
        raise HTTPException(
            status_code=400,
            detail="There are no applicants to compare for this job.",
        )

    try:
        report = rank_applicants_for_job(
            job_title=job.title,
            job_description=job.description,
            applications=job.applications
        )
        return report
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while analyzing the CVs: {str(e)}",
        )