from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

import json
import time
import uuid
import os
from collections import OrderedDict
import requests
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from backend.cv_parser import CVUploadError, extract_text
from backend.llm_extractor import extract_candidate_profile_smart
from backend.embedding_matcher import semantic_skill_evidence
from backend.certifications import course_matches as find_course_matches, record_unknown
from backend.live_sources import search_jobs, search_courses
from backend.skill_engine import calculate_gaps
from backend.recommender import recommend, aliases_by_skill_from_role
from backend.schemas import JobProfile, GapReport, RoadmapItem
from backend.storage import init_db, log_request
from pydantic import BaseModel, Field
from backend.rag.pipeline import RAGPipeline
from backend.rag.answerer import answer_question
from backend.rag.recommendation_index import load_or_build_index
from backend.hr.backend import app as hr_app  # team's job ads / HR feature
from backend.agents.assistant import REFUSED, SAFE_FALLBACK, ask as agent_ask
from backend.agents.guard import RateLimiter, clean_text, find_leaks, looks_like_attack, redact_pii
from backend.agents.tools import AgentContext, groq_web_search
from backend.agents.planner import make_plan
from backend import accounts
from backend.gate import AccessGate, SESSION_COOKIE, session_token


ROOT = Path(__file__).resolve().parents[1]
ROLES_PATH = ROOT / "data" / "roles.json"

app = FastAPI(title="CV Gap Analysis & Recommendation API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"]
)

def load_roles():
    with ROLES_PATH.open("r", encoding="utf-8") as f:
        return {r["role_id"]: JobProfile.model_validate(r) for r in json.load(f)}

@app.on_event("startup")
def startup():
    init_db()
    # Load the embedding model now, so the first assistant question is fast.
    try:
        get_rag_pipeline().embedder.encode(["warm up"])
    except Exception as exc:
        print(f"RAG warm-up skipped: {type(exc).__name__}: {exc}")
    # Build (or load the cached) recommendation index once, at startup.
    get_recommendation_index()

@app.get("/health")
def health():
    return {"status": "ok", "service": "cv-gap-analysis"}

@app.get("/debug/roles")
def debug_roles():
    """Show configured role skills and their aliases for troubleshooting."""
    return [
        {
            "role_id": role.role_id,
            "title": role.title,
            "skills": [
                {
                    "skill_id": skill.skill_id,
                    "name": skill.name,
                    "aliases": skill.aliases,
                    "weight": skill.weight,
                }
                for skill in role.skills
            ],
        }
        for role in load_roles().values()
    ]


@app.get("/roles")
def roles():
    return [{"role_id": r.role_id, "title": r.title, "description": r.description} for r in load_roles().values()]

@app.get("/discover/jobs")
def discover_jobs(query: str, where: str = "Egypt", page: int = 1, limit: int = 10):
    try:
        return search_jobs(query=query, where=where, page=page, results_per_page=limit)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Job source request failed: {exc}")
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=502, detail=f"Invalid job source response: {exc}")


@app.get("/discover/courses")
def discover_courses(query: str, limit: int = 10):
    try:
        return search_courses(query=query, limit=limit)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Course source request failed: {exc}")
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=502, detail=f"Invalid course source response: {exc}")


@app.post("/analyze", response_model=GapReport)
async def analyze(file: UploadFile = File(...), role_id: str = Form(...)):
    all_roles = load_roles()
    role = all_roles.get(role_id)
    if not role:
        raise HTTPException(status_code=400, detail=f"Unknown role_id '{role_id}'. See GET /roles.")
    content = await file.read()
    try:
        text = extract_text(file.filename or "cv.txt", content)
    except CVUploadError as exc:
        raise HTTPException(status_code=400, detail={"code": exc.code, "message": str(exc)})
    profile, extraction_method, extraction_warning = extract_candidate_profile_smart(text, file.filename or "")
    semantic_matches, embedding_warning = semantic_skill_evidence(text, role)
    try:
        courses = find_course_matches(text)
        record_unknown(courses)
    except Exception as exc:  # never fail an analysis because of course matching
        print(f"Course matching failed: {type(exc).__name__}: {exc}")
        courses = []
    score, gaps = calculate_gaps(
        profile, role, semantic_matches=semantic_matches, course_matches=courses
    )
    recommendations, roadmap = recommend(
        gaps,
        index=get_recommendation_index(),
        aliases_by_skill=aliases_by_skill_from_role(role),
    )
    request_id = str(uuid.uuid4())
    log_request(request_id, role_id, score)
    warnings: list[str] = []
    warning_codes: list[str] = []

    def add_warning(code: str, message: str) -> None:
        warnings.append(message)
        warning_codes.append(code)

    if extraction_warning:
        add_warning("llm_failed", extraction_warning)
    if embedding_warning:
        add_warning("semantic_unavailable", embedding_warning)
    warnings.append(f"Skill extraction method: {extraction_method}.")  # technical info, no code
    if extraction_method.startswith("llm"):
        add_warning("llm_privacy", "LLM extraction is enabled: CV text was sent to the configured external provider. Use only with candidate consent and an appropriate privacy notice.")
    if not profile.skills:
        add_warning("no_skills", "No known skills were detected. Try a text-based CV or extend the alias map.")
    if (file.filename or "").lower().endswith(".pdf") and len(text) < 100:
        add_warning("little_pdf_text", "Very little PDF text was extracted; this may be a scanned PDF.")
    report = GapReport(
        request_id=request_id, role_id=role.role_id, role_title=role.title,
        match_score=score, candidate_profile=profile, gaps=gaps,
        recommendations=recommendations, roadmap=roadmap, warnings=warnings,
        warning_codes=warning_codes,
    )
    remember_analysis(report)
    return report


# Agent log: one JSON line per agent run (mode, tools used, time). No CV text and
# no questions, so it holds no personal data. Kept small (about 1 MB).
AGENT_LOG = ROOT / "data" / "logs" / "agents.log"


def log_agent(event: dict) -> None:
    try:
        AGENT_LOG.parent.mkdir(parents=True, exist_ok=True)
        if AGENT_LOG.exists() and AGENT_LOG.stat().st_size > 1_000_000:
            AGENT_LOG.replace(AGENT_LOG.with_suffix(".old.log"))
        with AGENT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), **event}, ensure_ascii=False) + "\n")
    except OSError:
        pass


# Recent analyses kept on the server, so the assistant reads the real result by its
# request id instead of trusting a summary sent by the browser.
ANALYSIS_TTL = 2 * 3600
MAX_ANALYSES = 300
_analyses: "OrderedDict[str, tuple[float, dict]]" = OrderedDict()


def remember_analysis(report: GapReport) -> None:
    _analyses[report.request_id] = (time.time(), report.model_dump(exclude={"candidate_profile"}))
    while len(_analyses) > MAX_ANALYSES:
        _analyses.popitem(last=False)


def get_analysis(request_id: str | None) -> dict | None:
    item = _analyses.get(request_id or "")
    if not item or time.time() - item[0] > ANALYSIS_TTL:
        return None
    return item[1]

# --- RAG API: document ingestion, grounded answers, and knowledge-base stats ---

RAG_DOCUMENTS_DIR = Path(
    os.getenv("RAG_DOCUMENTS_DIR", str(ROOT / "data" / "knowledge_base"))
)
if not RAG_DOCUMENTS_DIR.is_absolute():
    RAG_DOCUMENTS_DIR = ROOT / RAG_DOCUMENTS_DIR

RAG_STORE_DIR = ROOT / "data" / "chroma_db"
_rag_pipeline = None
_rec_index = None


UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


class RAGQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    analysis_id: str | None = Field(default=None, pattern=UUID_PATTERN)
    conversation_id: str | None = Field(default=None, pattern=UUID_PATTERN)
    lang: str = Field(default="en", pattern="^(ar|en)$")
    top_k: int = Field(default=4, ge=1, le=10)


# Conversation history kept on the server (the browser only sends an id, so it
# cannot inject fake earlier answers): last 4 question/answer pairs, 2 hours.
MAX_TURNS = 4
_conversations: "OrderedDict[str, tuple[float, list]]" = OrderedDict()


def get_history(conversation_id: str | None) -> list:
    item = _conversations.get(conversation_id or "")
    if not item or time.time() - item[0] > ANALYSIS_TTL:
        return []
    return item[1]


def add_to_history(conversation_id: str | None, question: str, answer: str) -> None:
    if not conversation_id:
        return
    turns = (get_history(conversation_id) + [[question, answer]])[-MAX_TURNS:]
    _conversations[conversation_id] = (time.time(), turns)
    _conversations.move_to_end(conversation_id)
    while len(_conversations) > MAX_ANALYSES:
        _conversations.popitem(last=False)


ASSISTANT_ENABLED = os.getenv("ASSISTANT_AGENT", "on").lower() != "off"
WEB_SEARCH_ENABLED = os.getenv("ASSISTANT_WEB_SEARCH", "on").lower() != "off"
_ask_limiter = RateLimiter(limit=int(os.getenv("ASSISTANT_QUESTIONS_PER_MINUTE", "10")), window=60)
RATE_LIMITED = {
    "ar": "أرسلت أسئلة كثيرة في وقت قصير. انتظر دقيقة ثم حاول مرة أخرى.",
    "en": "Too many questions in a short time. Please wait a minute and try again.",
}


def _fallback_context(analysis: dict | None, lang: str) -> str:
    """Short summary of the stored analysis for the old (non-agent) RAG answer."""
    parts = []
    if lang == "ar":
        parts.append("Write the answer in Modern Standard Arabic (فصحى). Keep course names, "
                     "certifications and technical terms in English. Write citations exactly like [S1].")
    if analysis:
        gaps = [g for g in analysis.get("gaps", []) if g["status"] != "matched"]
        parts.append(f"Candidate target role: {analysis.get('role_title')}.")
        parts.append(f"Match score: {round(analysis.get('match_score', 0))}%.")
        if gaps:
            parts.append("Skill gaps: " + ", ".join(f"{g['skill_name']} ({g['status']})" for g in gaps) + ".")
    return "\n".join(parts)[:3000]


def get_rag_pipeline():
    """Initialize the persistent RAG pipeline only when first needed."""
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline(
            persist_directory=RAG_STORE_DIR,
            collection_name="cv_knowledge",
        )
    return _rag_pipeline


def get_recommendation_index():
    """Build the recommendation index once (or load its cache) from the curated knowledge base."""
    global _rec_index
    if _rec_index is None:
        try:
            _rec_index = load_or_build_index(get_rag_pipeline().embedder)
        except Exception as exc:
            print(f"Recommendation index skipped: {type(exc).__name__}: {exc}")
            return None
    return _rec_index


@app.post("/rag/ask")
def rag_ask(request: RAGQuestion, http: Request):
    """Career assistant: the agent (with input/output checks) answers; the old RAG answer is the fallback."""
    client = http.client.host if http.client else "unknown"
    if not _ask_limiter.allow(client):
        return {"question": request.question, "answer": RATE_LIMITED[request.lang],
                "citations": [], "llm_status": "rate_limited", "mode": "rate_limited"}

    analysis = get_analysis(request.analysis_id)
    if ASSISTANT_ENABLED:
        try:
            pipeline = get_rag_pipeline()
        except Exception as exc:
            print(f"RAG pipeline unavailable: {type(exc).__name__}")
            pipeline = None
        ctx = AgentContext(
            analysis=analysis,
            pipeline=pipeline,
            rec_index=get_recommendation_index(),
            web_search=groq_web_search if WEB_SEARCH_ENABLED else None,
        )
        history = get_history(request.conversation_id)
        started = time.monotonic()
        result = agent_ask(request.question, ctx, lang=request.lang, history=history)
        log_agent({"agent": "assistant", "mode": result["mode"] if result else "unavailable",
                   "seconds": round(time.monotonic() - started, 1), "analysis": bool(analysis),
                   "history": len(history), "trace": ctx.trace})
        print(f"Assistant: mode={result['mode'] if result else 'unavailable'} "
              f"analysis={'yes' if analysis else 'no'} history={len(history)} "
              f"tools={ctx.trace}")                                     # no question text: privacy
        if result is not None:
            if result["mode"] == "agent":
                add_to_history(request.conversation_id,
                               redact_pii(clean_text(request.question)), result["answer"])
            return {"question": request.question, "answer": result["answer"],
                    "citations": result["citations"], "llm_status": "ok",
                    "mode": result["mode"], "used_web": result["used_web"]}

    # Fallback: the old RAG answer, with the same input and output checks.
    if looks_like_attack(request.question):
        return {"question": request.question, "answer": REFUSED[request.lang], "citations": [],
                "llm_status": "refused", "mode": "refused"}
    try:
        answer = answer_question(
            get_rag_pipeline(),
            request.question,
            top_k=request.top_k,
            context=_fallback_context(analysis, request.lang),
        )
        if find_leaks(answer.get("answer", "")):
            answer["answer"], answer["citations"] = SAFE_FALLBACK[request.lang], []
        answer["mode"] = "fallback"
        return answer
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"RAG request failed: {type(exc).__name__}",
        )


class PlanRequest(BaseModel):
    analysis_id: str = Field(pattern=UUID_PATTERN)
    lang: str = Field(default="en", pattern="^(ar|en)$")


PLANNER_ENABLED = os.getenv("PLAN_AGENT", "on").lower() != "off"
_plan_limiter = RateLimiter(limit=int(os.getenv("PLANS_PER_MINUTE", "5")), window=60)


@app.post("/plan")
def personal_plan(request: PlanRequest, http: Request):
    """Plan agent: a personal learning plan for a stored analysis.

    Returns {"source": "agent", "roadmap": [...]} or {"source": "rules", "roadmap": null}
    (the page then keeps the rule-based plan it already shows).
    """
    keep = {"source": "rules", "roadmap": None}
    client = http.client.host if http.client else "unknown"
    analysis = get_analysis(request.analysis_id)
    if not PLANNER_ENABLED or analysis is None or not _plan_limiter.allow(client):
        return keep
    try:
        pipeline = get_rag_pipeline()
    except Exception:
        pipeline = None
    ctx = AgentContext(analysis=analysis, pipeline=pipeline, rec_index=get_recommendation_index())
    started = time.monotonic()
    items = make_plan(analysis, ctx, lang=request.lang)
    log_agent({"agent": "plan", "result": "agent" if items else "rules",
               "seconds": round(time.monotonic() - started, 1), "trace": ctx.trace})
    if not items:
        print(f"Plan agent kept the rule-based plan. Trace: {ctx.trace}")
        return keep
    try:
        roadmap = [RoadmapItem.model_validate(item) for item in items]
    except Exception as exc:
        print(f"Plan agent output rejected: {type(exc).__name__}")
        return keep
    analysis["roadmap"] = [r.model_dump() for r in roadmap]   # the assistant sees the same plan
    return {"source": "agent", "roadmap": roadmap}


@app.post("/rag/ingest")
def rag_ingest():
    """Index supported documents from the configured knowledge-base directory."""
    try:
        RAG_DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
        result = get_rag_pipeline().ingest_directory(RAG_DOCUMENTS_DIR)
        return {
            **result,
            "knowledge_base_directory": str(RAG_DOCUMENTS_DIR),
            "stats": get_rag_pipeline().stats(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Document ingestion failed: {type(exc).__name__}",
        )


@app.get("/rag/stats")
def rag_stats():
    """Return persistent vector-store statistics."""
    try:
        return {
            **get_rag_pipeline().stats(),
            "knowledge_base_directory": str(RAG_DOCUMENTS_DIR),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read RAG stats: {type(exc).__name__}",
        )



# --- Web UI: serve the HTML/JS frontend from the same server ---

WEB_DIR = ROOT / "web"


# Pages are re-checked on every visit, so a changed page (menu text, script
# version) shows without Ctrl+F5. Scripts and styles keep their ?v= numbers.
NO_CACHE = {"Cache-Control": "no-cache"}


@app.get("/", include_in_schema=False)
def home():
    """Serve the main web page."""
    return FileResponse(WEB_DIR / "index.html", headers=NO_CACHE)


@app.get("/jobs", include_in_schema=False)
def jobs_page():
    """Serve the job ads page."""
    return FileResponse(WEB_DIR / "jobs.html", headers=NO_CACHE)


@app.get("/company", include_in_schema=False)
def company_page():
    """Serve the company (HR) dashboard page."""
    return FileResponse(WEB_DIR / "company.html", headers=NO_CACHE)


# Job ads API (team's HR feature), served on the same server under /hr.
# --- Company accounts (job ads): sign up, log in, log out ---

class SignUp(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=128)


class LogIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=128)


_login_limiter = RateLimiter(limit=10, window=60)
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "off").lower() == "on"   # "on" when the site uses https


def _start_session(response: Response, company: dict) -> dict:
    response.set_cookie(SESSION_COOKIE, accounts.new_session(company["id"]),
                        max_age=accounts.SESSION_SECONDS, httponly=True,
                        samesite="lax", secure=COOKIE_SECURE, path="/")
    return {"company": {"name": company["name"], "email": company["email"]}}


def _check_login_rate(http: Request) -> None:
    if not _login_limiter.allow(http.client.host if http.client else "unknown"):
        raise HTTPException(status_code=429, detail={"code": "too_many", "message": "Too many attempts. Wait a minute."})


@app.post("/auth/signup")
def auth_signup(data: SignUp, response: Response, http: Request):
    _check_login_rate(http)
    try:
        company = accounts.sign_up(data.name, data.email, data.password)
    except accounts.AccountError as exc:
        raise HTTPException(status_code=409 if exc.code == "email_taken" else 400,
                            detail={"code": exc.code, "message": str(exc)})
    return _start_session(response, company)


@app.post("/auth/login")
def auth_login(data: LogIn, response: Response, http: Request):
    _check_login_rate(http)
    try:
        company = accounts.log_in(data.email, data.password)
    except accounts.AccountError as exc:
        raise HTTPException(status_code=401, detail={"code": exc.code, "message": str(exc)})
    return _start_session(response, company)


@app.post("/auth/logout")
def auth_logout(response: Response, http: Request):
    accounts.end_session(session_token(http.scope))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/auth/me")
def auth_me(http: Request):
    company = accounts.session_company(session_token(http.scope))
    if not company:
        raise HTTPException(status_code=401, detail={"code": "login_required", "message": "Not logged in."})
    return {"company": {"name": company["name"], "email": company["email"]}}


app.mount("/hr", hr_app)
# Who may call which /hr address, and the admin password for /docs and /rag/ingest.
app.add_middleware(AccessGate)
if not os.getenv("ADMIN_PASSWORD"):
    print("Note: ADMIN_PASSWORD is not set, so /docs and /rag/ingest are open (fine on your own PC only).")


app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")