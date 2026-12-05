# TalentLink — AI Career Coaching and Recruitment

TalentLink analyses an English CV against a target job, shows the skill gaps, recommends
courses and certifications (with a focus on free programmes in Egypt), builds a personal
6-week learning plan with an AI agent, and answers career questions with a secured AI
assistant. Companies can also post job ads and rank applicants with AI.

The website is bilingual (Arabic by default, English toggle) and is served by the same
FastAPI backend.

## Features

- **CV analysis** — PDF, DOCX or TXT (English, up to 10 MB). Skills are found by keyword
  rules, an optional LLM extractor and optional semantic matching.
- **14 job roles built from real data** — skills and weights come from
  [O\*NET](https://services.onetcenter.org/) (how often job postings ask for each tool) and
  [ESCO](https://esco.ec.europa.eu/) (essential / optional skills), limited to skills that
  have courses in the knowledge base.
- **Courses and certificates in the CV count as evidence** — a course line is matched to a
  programme in the knowledge base and the skills it teaches get partial credit
  (finished 0.5, in progress 0.25). A course the knowledge base does not know is looked up
  on the web (Groq `browser_search`, at most 3 new searches per CV, each course searched once
  and saved in `data/web_courses.json`); its skills get the same partial credit, marked
  "found by web search, not verified".
- **Recommendations** — from a curated knowledge base of ~900 courses, certifications and
  programmes (DEPI, NTI, ITI, Mahara-Tech, AWS, Cisco, Microsoft, Google, Coursera...), with
  cost, region and "free" badges.
- **Learning-plan agent** — turns the analysis into a personal 6-week plan (continue a course
  in progress, a course, a certification or a hands-on project), each step with its reason.
- **Career assistant agent** — answers career-development questions only (about any job, tool
  or certification, not only the analysed role), from the knowledge base first and a
  restricted web search second, knows the user's analysis and keeps a short conversation
  history. It gives a skill status only when the user's analysis lists that skill.
- **Job ads and company accounts** — a first-visit screen asks "trainee or company?".
  Trainees use the site without an account. Companies sign up / log in, post jobs under
  their own name, and see, rank (with AI) and download the CVs of applicants **to their own
  jobs only** (job-ads feature by the team in `backend/hr`).
- **Applicant-ranking agent** — scores each applicant to a company's job out of 100, with
  strengths, missing skills and a top recommendation.

## Quick start (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env      # then put your keys in .env
python -m uvicorn backend.main:app --reload
```

Open http://127.0.0.1:8000/ . The first start takes a few minutes (the multilingual
embedding model is downloaded and the recommendation index is built).

macOS / Linux: the same steps with `python3.12 -m venv .venv`, `source .venv/bin/activate`
and `cp .env.example .env`.

### Knowledge base (not in this repository)

`data/knowledge_base/` (the curated course files) is kept out of Git. Copy it into
`data/knowledge_base/` and index it once:
open http://127.0.0.1:8000/docs → `POST /rag/ingest` → *Try it out* → *Execute*.
Without it the analysis still works, but recommendations fall back to `data/catalog.json`
and the assistant has nothing to search.

### Settings (`.env`)

| Setting | Needed for |
|---|---|
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | LLM features (we use Groq, `openai/gpt-oss-120b`) |
| `ONET_API_KEY` | only to refresh the job roles (`update_roles.bat`) |
| `ASSISTANT_AGENT`, `PLAN_AGENT` | `off` disables an agent (the rule-based versions are used) |
| `ASSISTANT_WEB_SEARCH` | `off` = the assistant never searches the web |
| `COURSE_WEB_LOOKUP` | `off` = courses in a CV that the knowledge base does not know are not searched on the web |
| `ASSISTANT_QUESTIONS_PER_MINUTE`, `PLANS_PER_MINUTE` | rate limits per user |
| `GUARD_MODEL`, `WEB_SEARCH_MODEL` | small scope-check model / model with web search |
| `AGENT_REASONING` | how long the agents think: `low` (default, fastest) / `medium` / `high` |
| `ADMIN_PASSWORD` | protects `/docs` and `/rag/ingest` (the browser asks for it); **set it before going online** |
| `COOKIE_SECURE` | `on` when the site runs on https (login cookie sent over https only) |

Never commit `.env`; it is in `.gitignore`.

## Run it online with GitHub Codespaces

The repository opens in a GitHub Codespace ready to run (`.devcontainer/devcontainer.json`
installs Python 3.12, CPU-only PyTorch and `requirements.txt`). Personal GitHub accounts
get free Codespaces hours every month; the link works only while the Codespace is running
(it stops after about 30 minutes without use).

1. On GitHub: **Settings → Codespaces → Secrets**, add `OPENAI_API_KEY` (your Groq key) and
   `ADMIN_PASSWORD`, and give them access to this repository. Never put the key in the code.
2. On your PC, stop the server and double-click `make_codespace_data.bat`. It packs
   `data/knowledge_base`, `data/chroma_db` and `data/recommendation_index.npz` (not in Git)
   into `codespace_data.zip`.
3. On the repository page: **Code → Codespaces → Create codespace on main**, and wait for
   the setup to finish.
4. Drag `codespace_data.zip` into the project folder in the Codespace's file list.
5. In the terminal: `bash start_codespace.sh`. It unpacks the zip, makes port 8000 public
   and prints the website link (`https://<codespace>-8000.app.github.dev/`).

Accounts, job ads and uploaded CVs in the Codespace are separate from your PC's. Every
visitor uses your Groq key, so the free daily limit is shared.

## How it works

```
CV upload → text (PDF/DOCX/TXT checks) → skills found (rules + LLM + embeddings)
          → course/certificate lines matched to the knowledge base (unknown ones: web search)
          → gaps vs. the chosen role (data/roles.json)  → match score
          → recommendations (knowledge-base index, catalog.json fallback)
          → rule-based plan shown at once
          → POST /plan: learning-plan agent replaces it with a personal plan
Question  → POST /rag/ask: career assistant agent (falls back to the plain RAG answer)
```

### The three agents

All models run online on Groq (OpenAI-compatible API), not locally.

| Agent | Files | Model |
|---|---|---|
| Learning-plan agent | `backend/agents/planner.py` | `openai/gpt-oss-120b` |
| Career assistant | `backend/agents/assistant.py` | `openai/gpt-oss-20b` (scope check) + `openai/gpt-oss-120b` |
| Applicant-ranking agent | `backend/hr/agent.py` (LangChain, structured output `RankingReport`) | `openai/gpt-oss-20b` |

The plan agent and the assistant share `backend/agents/tools.py` and `backend/agents/guard.py`
and use function calling with read-only tools:
`get_my_analysis`, `search_courses`, `search_knowledge_base`, `lookup_certification`, and
for the assistant only `search_web_career`.

| | Learning-plan agent (`planner.py`) | Career assistant (`assistant.py`) |
|---|---|---|
| Runs | after each analysis | when the user asks |
| Output | ≤ 6 plan steps, handed in with `submit_plan` | an answer with source ids `[S1]` |
| Web search | never | only after the knowledge base found nothing, career topics only, max 2 |
| Checked by code | every step: real gap, course id returned by a search, "continue" only for a course in progress, ≤ 2 steps per phase | answer: leaks, links not from tools |
| On failure | the rule-based plan stays | the old RAG answer (same checks) |

The applicant-ranking agent reads the uploaded PDF / Word CVs of one job and returns a
score out of 100, strengths, missing skills and a top recommendation for each applicant. Only
the company that owns the job can run it; a person makes the hiring decision.

### Company accounts and access (`backend/accounts.py`, `backend/gate.py`)

- Accounts live in `data/accounts.db` (not in Git). Passwords are hashed with scrypt; the
  login cookie is HttpOnly and SameSite=Lax and holds only a random token (stored hashed).
- A gate in front of `/hr` decides who may call what, without changing the team's code:
  anyone may list jobs and apply (a real PDF or Word CV, up to 10 MB); creating a job needs a login and the job
  is saved under the company's registered name; applicants, ranking, deleting and CV
  downloads are allowed only for the company that owns the job. `/hr/docs` is hidden.
- Login and sign-up are limited to 10 attempts a minute.
- Jobs created before accounts existed have no owner; any logged-in company can manage
  those (old local test data).
- To start again with no accounts, stop the server and delete `data/accounts.db`.

### Safety (`backend/agents/guard.py`)

- **Input:** hidden/control characters removed, 1000-character limit, rate limits, known
  prompt-injection phrases (English and Arabic) refused, e-mails / phone numbers / national
  IDs removed before text reaches the LLM, a small model checks the question is about
  career development, CV / knowledge-base / web text is passed as marked *data*.
- **Output:** an answer containing an API key, a setting name, a file path or the prompt's
  hidden canary is replaced; links that no tool returned are removed; plan steps are
  validated.
- **Other:** the browser sends only ids — the analysis and the conversation history are kept
  on the server; uploaded files must match their extension; CDN scripts carry integrity
  hashes.

### Agent log

Each agent run adds one line to `data/logs/agents.log` (tools used, time, and the reason
when an agent falls back, e.g. a Groq error). It holds no CV text and no questions.
Groq sometimes rejects a badly written tool call (HTTP 400); the agents retry once.
On the free tier Groq allows about 8,000 tokens a minute; when that limit is reached
(HTTP 429) the agents wait the time Groq asks for (at most 20 seconds) and try again, so a
personal plan can take up to about 1.5 minutes. When the daily limit (about 200,000 tokens)
is used up, the assistant falls back to the plain RAG answer and the plan stays rule-based.

## Updating the job roles

```powershell
.\update_roles.bat
```

It runs `fetch_onet` → `fetch_esco` → `build_roles`, opens
`data/role_sources/roles_diff.md` (old vs. new weights and their sources) and replaces
`data/roles.json` only if you answer `y` (the old file is backed up in `data/roles_history/`).
Downloads are cached for 3 months.

## Testing

```powershell
python -m pytest -q
```

141 tests pass (one is skipped because it needs a live connection). Agent tests use a
scripted fake model, so they never call Groq. Coverage test of the
knowledge base (slower, loads the embedding model):

```powershell
$env:RUN_INDEX_TEST="1"; python -m pytest -q; Remove-Item Env:RUN_INDEX_TEST
```

## Project structure

```
backend/
  main.py                 FastAPI app: pages, /analyze, /plan, /rag/ask, /rag/ingest, /auth, /hr
  accounts.py, gate.py    company accounts and the access gate for /hr and admin pages
  cv_parser.py            file checks and text extraction
  extractor.py, llm_extractor.py, embedding_matcher.py   skill detection
  certifications.py       course/certificate lines → knowledge-base programmes (web lookup for unknown ones)
  skill_engine.py         gap scoring
  recommender.py          recommendations and rule-based plan
  agents/                 guard.py, tools.py, assistant.py, planner.py
  rag/                    ChromaDB pipeline and the recommendation index
  role_sources/           O*NET / ESCO download and roles builder
  hr/                     job ads and applicant ranking (team feature)
web/                      index.html, jobs.html, company.html, app.js, jobs.js, style.css,
                          logo.png (current logo; logo.svg is the previous one)
data/roles.json           the 14 job roles
tests/                    pytest suite
update_roles.bat          refresh the job roles
```

## Known limitations and next steps

- **Before putting the site online:** set `ADMIN_PASSWORD` (and `COOKIE_SECURE=on` with
  https). Company accounts have no e-mail confirmation or "forgot password" yet.
- Analyses and conversations are kept in server memory for 2 hours and are lost on restart.
- English CVs only.
- Groq free tier: about 8,000 tokens a minute and 200,000 a day.
- Planned: hybrid retrieval (embeddings + BM25 keyword search), "which job fits me?",
  a Generative AI Engineer role, separating C/C++ from C#/.NET, progress tracking, and free
  hosting.

## Data sources and credits

- This site incorporates information from
  [O\*NET Web Services](https://services.onetcenter.org/) by the U.S. Department of Labor,
  Employment and Training Administration (USDOL/ETA). O\*NET® is a trademark of USDOL/ETA.
- This service uses the [ESCO classification](https://esco.ec.europa.eu/) of the European
  Commission.
- Course and programme information comes from each provider's official pages, linked in the
  knowledge base entries.
- Markdown rendering: [marked](https://marked.js.org/) and
  [DOMPurify](https://github.com/cure53/DOMPurify).
