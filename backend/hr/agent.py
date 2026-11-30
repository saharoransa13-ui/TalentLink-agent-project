import os
from typing import List
from pypdf import PdfReader
from docx import Document
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv

# تأكد من وضع مفتاح الـ API في البيئة:
_ = load_dotenv()  # تحميل متغيرات البيئة من ملف .env

class CandidateEvaluation(BaseModel):
    application_id: int = Field(description="Application ID")
    applicant_name: str = Field(description="Applicant name")
    match_score: int = Field(
        ge=0,
        le=100,
        description="Match score from 0 to 100 based on the job requirements",
    )
    strengths: List[str] = Field(
        description="The applicant's 2-3 strongest qualifications for the job",
    )
    missing_skills: List[str] = Field(
        description="Skills or experience not evidenced compared with the job description",
    )
    summary: str = Field(
        description="A concise, two-sentence assessment summary in English",
    )

class RankingReport(BaseModel):
    ranked_candidates: List[CandidateEvaluation] = Field(
        description="Applicants ordered from the highest score to the lowest",
    )
    top_recommendation: str = Field(
        description="The AI's final recommendation identifying the strongest applicant and why",
    )


# --- 2. Extract text from CV files ---
def extract_text_from_cv(file_path: str) -> str:
    if not os.path.exists(file_path):
        return "File not found."
    
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    try:
        if ext == ".pdf":
            reader = PdfReader(file_path)
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
        elif ext in [".docx", ".doc"]:
            doc = Document(file_path)
            for para in doc.paragraphs:
                text += para.text + "\n"
    except Exception as e:
        return f"Error reading file: {str(e)}"
    
    return text.strip() if text.strip() else "No readable text was found in the file."

# --- 3. Run the AI agent to compare and rank applicants ---
def rank_applicants_for_job(job_title: str, job_description: str, applications: list) -> RankingReport:
    # Initialize the model and require output to match the RankingReport schema.
    llm = ChatGroq(
        # Use the project's key (OPENAI_API_KEY in .env holds the Groq key); GROQ_API_KEY still works if set.
        api_key=os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY"),
        model="openai/gpt-oss-20b",
        temperature=0,
        reasoning_effort="low",
        model_kwargs={"max_completion_tokens": 8192},
    )
    structured_llm = llm.with_structured_output(
        RankingReport,
        method="json_schema",
        strict=True,
    )

    # Combine applicant details with their CV text.
    candidates_context = ""
    for app in applications:
        cv_text = extract_text_from_cv(app.cv_path)
        # Truncate long text to avoid exceeding the token limit.
        cv_text_truncated = cv_text[:4000]
        candidates_context += f"""
        ---
        Application ID: {app.id}
        Applicant Name: {app.applicant_name}
        Email: {app.applicant_email}
        CV Content:
        {cv_text_truncated}
        ---
        """

    prompt = ChatPromptTemplate.from_messages([
    ("system", """You are an expert Senior Technical Recruiter and Hiring Manager.
Your task is to objectively evaluate and rank candidates by comparing their resumes against the provided job description.

### Evaluation & Scoring Rubric (0–100)
Calculate `match_score` strictly based on concrete evidence in the resume:
- **Required Technical Skills (45%):** Direct alignment with core tools, languages, and frameworks listed in the job description.
- **Relevant Experience & Projects (35%):** Practical application of required skills in production environments, internships, or hands-on projects.
- **Bonus / Preferred Qualifications (15%):** Presence of nice-to-have skills, cloud deployment, or domain-specific expertise.
- **Resume Clarity & Completeness (5%):** Measurable impact and clear technical descriptions.

### Strict Rules
1. **No Assumptions:** Do not infer or credit skills that are not explicitly mentioned or demonstrated in the CV.
2. **Exact ID Mapping:** Preserve each candidate's exact `application_id` and `applicant_name` from the input.
3. **Concise Feedback:** Return no more than 3 concise `strengths` and 5 `missing_skills` per candidate.
4. **Language:** Write all summaries, strengths, missing skills, and the final `top_recommendation` in clear, professional English.
5. **Summary:** Keep each candidate summary to at most 2 concise sentences.
6. **Recommendation:** Keep `top_recommendation` to at most 2 concise sentences.
7. **Sorting:** Return `ranked_candidates` strictly sorted in descending order by `match_score` (highest to lowest)."""),
    ("human", """### Target Role
**Job Title:** {job_title}

**Job Description & Requirements:**
{job_description}

---

### Candidates to Evaluate
{candidates_context}""")
])

    chain = prompt | structured_llm
    result = chain.invoke({
        "job_title": job_title,
        "job_description": job_description,
        "candidates_context": candidates_context
    })
    
    # Ensure applicants are sorted in descending order as a final check.
    result.ranked_candidates.sort(key=lambda x: x.match_score, reverse=True)
    return result