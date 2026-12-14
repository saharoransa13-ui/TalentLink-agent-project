// Shared script for two pages: /jobs (applicants browse jobs and apply)
// and /company (HR adds jobs, sees applicants and ranks them with AI).
// Talks to the team's HR API, which is mounted on the same server under /hr.

const API = "/hr";

// ================= Translations =================
const TEXTS = {
  ar: {
    role_trainee: "متدرّب ⇄",
    role_company: "شركة ⇄",
    role_switch_hint: "تغيير نوع الاستخدام (متدرّب / شركة)",
    auth_title: "دخول الشركات",
    auth_text: "سجّل الدخول لإدارة وظائف شركتك ومتقدميها، أو أنشئ حسابًا جديدًا.",
    tab_login: "تسجيل الدخول",
    tab_signup: "إنشاء حساب",
    company_name_label: "اسم الشركة",
    email_label: "البريد الإلكتروني",
    password_label: "كلمة المرور",
    password_hint: "8 أحرف على الأقل",
    login_btn: "دخول",
    signup_btn: "إنشاء الحساب",
    logged_in_as: "مسجّل الدخول باسم: {name}",
    logout: "تسجيل الخروج",
    company_name_note: "تُنشر الوظائف باسم شركتك المسجّل.",
    err_bad_login: "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
    err_email_taken: "يوجد حساب بهذا البريد الإلكتروني بالفعل.",
    err_weak_password: "يجب ألا تقل كلمة المرور عن 8 أحرف.",
    err_bad_input: "أدخل اسم الشركة وبريدًا إلكترونيًا صحيحًا.",
    err_too_many: "محاولات كثيرة. انتظر دقيقة ثم حاول مرة أخرى.",
    session_expired: "انتهت جلستك. سجّل الدخول مرة أخرى.",
    nav_how: "كيف يعمل",
    nav_analyze: "حلّل سيرتك",
    nav_assistant: "اسأل المساعد",
    nav_coaching: "التوجيه المهني",
    nav_jobs: "إعلانات الوظائف",
    nav_company: "لوحة الشركات",
    switch_to: "English",
    footer_text: "TalentLink — مشروع تحليل فجوات المهارات",
    jobs_title: "إعلانات التوظيف",
    jobs_text: "تصفّح الوظائف المتاحة وقدّم سيرتك الذاتية.",
    company_title: "لوحة الشركات",
    company_text: "أضف وظيفة، واطّلع على المتقدمين، ورتّبهم بالذكاء الاصطناعي.",
    loading: "جارٍ التحميل...",
    no_jobs: "لا توجد وظائف متاحة حاليًا.",
    load_failed: "تعذّر تحميل الوظائف. تأكّد من تشغيل الخادم ثم أعد تحميل الصفحة.",
    connection_failed: "تعذّر الاتصال بالخادم. حاول مرة أخرى.",
    job_description: "وصف الوظيفة:",
    apply_title: "التقديم على هذه الوظيفة",
    full_name: "الاسم الكامل",
    email: "البريد الإلكتروني",
    cv_file: "السيرة الذاتية (PDF أو Word)",
    submit_application: "إرسال الطلب",
    fill_all: "يُرجى ملء جميع الحقول ورفع سيرتك الذاتية.",
    bad_file_type: "صيغة الملف غير مدعومة. يُرجى رفع ملف PDF أو Word.",
    sending: "جارٍ إرسال الطلب...",
    apply_success: "تم رفع سيرتك الذاتية وإرسال طلبك بنجاح!",
    apply_failed: "حدث خطأ أثناء الإرسال: {reason}",
    invalid_input: "بعض البيانات غير صحيحة. تأكّد من الاسم والبريد الإلكتروني.",
    add_job_title: "إضافة وظيفة جديدة",
    job_title_label: "المسمّى الوظيفي",
    job_company_label: "اسم الشركة",
    job_description_label: "وصف الوظيفة ومتطلباتها",
    publish_job: "نشر الوظيفة",
    enter_all_job: "يُرجى إدخال جميع بيانات الوظيفة.",
    job_added: "تمت إضافة الوظيفة بنجاح!",
    job_add_failed: "تعذّر نشر الوظيفة: {reason}",
    manage_title: "إدارة الوظائف والمتقدمين",
    select_job: "اختر وظيفة",
    no_jobs_added: "لم تُضَف أي وظائف بعد.",
    refresh: "🔄 تحديث البيانات",
    delete_job: "🗑️ حذف الوظيفة وكل الطلبات",
    confirm_delete: "هل تريد حذف هذه الوظيفة وكل طلبات التقديم وملفات السير الذاتية المرتبطة بها؟ لا يمكن التراجع عن ذلك.",
    job_deleted: "تم حذف الوظيفة وملفات المتقدمين بنجاح!",
    delete_failed: "حدث خطأ أثناء الحذف: {reason}",
    applicants_title: "المتقدمون",
    applicants_count: "عدد المتقدمين: {count}",
    no_applicants: "لا يوجد متقدمون لهذه الوظيفة حتى الآن.",
    applicants_failed: "تعذّر جلب المتقدمين: {reason}",
    name_label: "الاسم:",
    email_label: "البريد:",
    view_cv: "عرض / تنزيل السيرة الذاتية",
    rank_title: "🤖 تقييم المتقدمين وترتيبهم بالذكاء الاصطناعي",
    rank_button: "✨ حلّل وقارن المتقدمين",
    ranking: "يراجع الذكاء الاصطناعي السير الذاتية ويقارنها بمتطلبات الوظيفة...",
    rank_failed: "فشل تحليل المتقدمين: {reason}",
    rank_timeout: "استغرق التحليل وقتًا أطول من المتوقع. حاول مرة أخرى.",
    recommendation: "🏆 توصية الذكاء الاصطناعي:",
    match_score: "نسبة التطابق",
    summary: "الملخص:",
    strengths: "✅ نقاط القوة:",
    missing_skills: "⚠️ المهارات الناقصة:",
    no_missing: "لم تُحدَّد مهارات ناقصة.",
    no_strengths: "لم تُحدَّد نقاط قوة مرتبطة بالوظيفة.",
    ai_english_note: "نتائج التقييم مكتوبة باللغة الإنجليزية.",
  },
  en: {
    role_trainee: "Trainee ⇄",
    role_company: "Company ⇄",
    role_switch_hint: "Change how you use the site (trainee / company)",
    auth_title: "Company sign in",
    auth_text: "Log in to manage your company's jobs and applicants, or create an account.",
    tab_login: "Log in",
    tab_signup: "Create account",
    company_name_label: "Company name",
    email_label: "E-mail",
    password_label: "Password",
    password_hint: "At least 8 characters",
    login_btn: "Log in",
    signup_btn: "Create account",
    logged_in_as: "Signed in as: {name}",
    logout: "Log out",
    company_name_note: "Jobs are published under your registered company name.",
    err_bad_login: "Wrong e-mail or password.",
    err_email_taken: "An account with this e-mail already exists.",
    err_weak_password: "The password must be at least 8 characters.",
    err_bad_input: "Enter the company name and a valid e-mail.",
    err_too_many: "Too many attempts. Wait a minute and try again.",
    session_expired: "Your session ended. Please log in again.",
    nav_how: "How it works",
    nav_analyze: "Analyze your CV",
    nav_assistant: "Ask the assistant",
    nav_coaching: "Career Coaching",
    nav_jobs: "Job Ads",
    nav_company: "Company dashboard",
    switch_to: "العربية",
    footer_text: "TalentLink — Skill gap analysis project",
    jobs_title: "Job ads",
    jobs_text: "Browse open jobs and apply with your CV.",
    company_title: "Company dashboard",
    company_text: "Add a job, see who applied, and rank applicants with AI.",
    loading: "Loading...",
    no_jobs: "No jobs are currently available.",
    load_failed: "Couldn't load the jobs. Make sure the server is running and refresh the page.",
    connection_failed: "Couldn't connect to the server. Try again.",
    job_description: "Job description:",
    apply_title: "Apply for this job",
    full_name: "Full name",
    email: "Email address",
    cv_file: "CV (PDF or Word)",
    submit_application: "Submit application",
    fill_all: "Please fill in all fields and upload your CV.",
    bad_file_type: "Unsupported file type. Please upload a PDF or Word file.",
    sending: "Sending your application...",
    apply_success: "Your CV was uploaded and your application was submitted successfully!",
    apply_failed: "An error occurred during submission: {reason}",
    invalid_input: "Some details are not valid. Check the name and email address.",
    add_job_title: "Add a new job",
    job_title_label: "Job title",
    job_company_label: "Company name",
    job_description_label: "Job description and requirements",
    publish_job: "Publish job",
    enter_all_job: "Please enter all job details.",
    job_added: "The job was added successfully!",
    job_add_failed: "The job could not be published: {reason}",
    manage_title: "Manage jobs and applicants",
    select_job: "Select a job",
    no_jobs_added: "No jobs have been added yet.",
    refresh: "🔄 Refresh data",
    delete_job: "🗑️ Delete this job and all applications",
    confirm_delete: "Delete this job and all its applications and CV files? This can't be undone.",
    job_deleted: "The job and applicant files were deleted successfully!",
    delete_failed: "An error occurred while deleting: {reason}",
    applicants_title: "Applicants",
    applicants_count: "Number of applicants: {count}",
    no_applicants: "There are no applicants for this job yet.",
    applicants_failed: "Failed to retrieve applicants: {reason}",
    name_label: "Name:",
    email_label: "Email:",
    view_cv: "View / download CV",
    rank_title: "🤖 Intelligent applicant evaluation and ranking (AI agent)",
    rank_button: "✨ Analyze and compare applicants with AI",
    ranking: "The AI agent is reviewing CVs against the job requirements...",
    rank_failed: "Applicant analysis failed: {reason}",
    rank_timeout: "The analysis took too long. Try again.",
    recommendation: "🏆 AI recommendation:",
    match_score: "Match score",
    summary: "Summary:",
    strengths: "✅ Strengths:",
    missing_skills: "⚠️ Missing skills:",
    no_missing: "No missing skills identified.",
    no_strengths: "No strengths related to this job were identified.",
    ai_english_note: "",
  },
};

// ================= Language (shared with the main page) =================
let currentLang = "ar";
try {
  currentLang = localStorage.getItem("lang") || "ar";
} catch (e) {}

function t(key, vars = {}) {
  let text = TEXTS[currentLang][key] ?? TEXTS.en[key] ?? key;
  for (const [name, value] of Object.entries(vars)) {
    text = text.replace(`{${name}}`, value);
  }
  return text;
}

function applyLanguage() {
  document.documentElement.lang = currentLang;
  document.documentElement.dir = currentLang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.getElementById("lang-toggle").textContent = t("switch_to");
  if (typeof applyRole === "function") applyRole();
  renderJobs();
  renderApplicants();
  if (IS_COMPANY_PAGE && lastRanking) renderRanking(lastRanking);
  if (IS_COMPANY_PAGE && currentCompany) {
    document.getElementById("account-name").textContent = t("logged_in_as", { name: currentCompany.name });
  }
}

document.getElementById("lang-toggle").addEventListener("click", () => {
  currentLang = currentLang === "ar" ? "en" : "ar";
  try {
    localStorage.setItem("lang", currentLang);
  } catch (e) {}
  applyLanguage();
});

// ================= Helpers =================
function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function setStatus(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
}

// The API returns `detail` as text, or as a list of validation errors (HTTP 422).
async function errorReason(response) {
  const data = await response.json().catch(() => ({}));
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) return t("invalid_input");
  return String(response.status);
}

// Link to a stored CV. cv_path looks like "uploads/cvs/<file>.pdf".
function cvUrl(cvPath) {
  return `${API}/` + String(cvPath).split("/").map(encodeURIComponent).join("/");
}

const ALLOWED_CV = [".pdf", ".doc", ".docx"];

// Which page is open: the jobs list (/jobs) or the company dashboard (/company).
const IS_JOBS_PAGE = Boolean(document.getElementById("jobs-list"));
const IS_COMPANY_PAGE = Boolean(document.getElementById("hr"));

// ================= Jobs =================
let jobs = [];
let jobsError = false;

async function loadJobs() {
  const status = document.getElementById("jobs-status") || document.getElementById("manage-status");
  try {
    const response = await fetch(IS_COMPANY_PAGE ? `${API}/jobs/?mine=1` : `${API}/jobs/`);
    if (IS_COMPANY_PAGE && response.status === 401) return showAuth(t("session_expired"));
    if (!response.ok) throw new Error(response.status);
    jobs = await response.json();
    jobsError = false;
    setStatus(status, "");
  } catch (error) {
    jobs = [];
    jobsError = true;
    setStatus(status, t("load_failed"), true);
  }
  renderJobs();
  renderJobSelect();
}

function renderJobs() {
  if (!IS_JOBS_PAGE) return;
  const list = document.getElementById("jobs-list");
  if (jobsError) {
    list.innerHTML = "";
    return;
  }
  if (!jobs.length) {
    list.innerHTML = `<p class="muted center">${t("no_jobs")}</p>`;
    return;
  }
  list.innerHTML = jobs.map((job) => `
    <details class="card job-card">
      <summary>📌 <strong>${escapeHtml(job.title)}</strong> — ${escapeHtml(job.company)}</summary>
      <p><strong>${t("job_description")}</strong></p>
      <p class="job-description" dir="auto">${escapeHtml(job.description)}</p>
      <hr>
      <h3>${t("apply_title")}</h3>
      <form class="apply-form" data-job-id="${job.id}">
        <label class="field-label">${t("full_name")}
          <input type="text" name="applicant_name" maxlength="150" required>
        </label>
        <label class="field-label">${t("email")}
          <input type="email" name="applicant_email" required>
        </label>
        <label class="field-label">${t("cv_file")}
          <input type="file" name="cv_file" accept=".pdf,.doc,.docx" required>
        </label>
        <button type="submit" class="btn btn-primary">${t("submit_application")}</button>
        <p class="status" role="status"></p>
      </form>
    </details>`).join("");

  list.querySelectorAll(".apply-form").forEach((form) => {
    form.addEventListener("submit", submitApplication);
  });
}

async function submitApplication(event) {
  event.preventDefault();
  const form = event.target;
  const status = form.querySelector(".status");
  const button = form.querySelector("button");
  const field = (name) => form.querySelector(`[name="${name}"]`);
  const name = field("applicant_name").value.trim();
  const email = field("applicant_email").value.trim();
  const file = field("cv_file").files[0];

  if (!name || !email || !file) {
    setStatus(status, t("fill_all"), true);
    return;
  }
  const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ALLOWED_CV.includes(extension)) {
    setStatus(status, t("bad_file_type"), true);
    return;
  }

  const data = new FormData();
  data.append("applicant_name", name);
  data.append("applicant_email", email);
  data.append("cv_file", file);

  button.disabled = true;
  setStatus(status, t("sending"));
  try {
    const response = await fetch(`${API}/jobs/${form.dataset.jobId}/apply`, { method: "POST", body: data });
    if (!response.ok) {
      setStatus(status, t("apply_failed", { reason: await errorReason(response) }), true);
      return;
    }
    form.reset();
    setStatus(status, t("apply_success"));
  } catch (error) {
    setStatus(status, t("connection_failed"), true);
  } finally {
    button.disabled = false;
  }
}

// ================= HR: add a job =================
if (IS_COMPANY_PAGE) document.getElementById("add-job-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = document.getElementById("add-job-status");
  const button = event.target.querySelector("button");
  const payload = {
    title: document.getElementById("job-title").value.trim(),
    company: document.getElementById("job-company").value.trim(),
    description: document.getElementById("job-description").value.trim(),
  };
  if (!payload.title || !payload.company || !payload.description) {
    setStatus(status, t("enter_all_job"), true);
    return;
  }

  button.disabled = true;
  try {
    const response = await fetch(`${API}/jobs/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (response.status === 401) return showAuth(t("session_expired"));
    if (!response.ok) {
      setStatus(status, t("job_add_failed", { reason: await errorReason(response) }), true);
      return;
    }
    const job = await response.json();
    event.target.reset();
    document.getElementById("job-company").value = currentCompany.name;
    setStatus(status, t("job_added"));
    selectedJobId = job.id;
    await loadJobs();
  } catch (error) {
    setStatus(status, t("connection_failed"), true);
  } finally {
    button.disabled = false;
  }
});

// ================= HR: manage jobs and applicants =================
let selectedJobId = null;
let applicants = [];
let applicantsError = "";
let lastRanking = null;

const jobSelect = document.getElementById("hr-job-select");

function renderJobSelect() {
  if (!IS_COMPANY_PAGE) return;
  const manageStatus = document.getElementById("manage-status");
  if (!jobs.length) {
    jobSelect.innerHTML = "";
    jobSelect.disabled = true;
    document.getElementById("delete-job-btn").disabled = true;
    selectedJobId = null;
    applicants = [];
    setStatus(manageStatus, jobsError ? t("load_failed") : t("no_jobs_added"), jobsError);
    renderApplicants();
    return;
  }
  jobSelect.disabled = false;
  document.getElementById("delete-job-btn").disabled = false;
  setStatus(manageStatus, "");
  if (!jobs.some((job) => job.id === selectedJobId)) selectedJobId = jobs[0].id;
  jobSelect.innerHTML = jobs.map((job) => `
    <option value="${job.id}" ${job.id === selectedJobId ? "selected" : ""}>
      #${job.id} - ${escapeHtml(job.title)} (${escapeHtml(job.company)})
    </option>`).join("");
  loadApplicants();
}

if (IS_COMPANY_PAGE) jobSelect.addEventListener("change", () => {
  selectedJobId = Number(jobSelect.value);
  lastRanking = null;
  document.getElementById("rank-results").innerHTML = "";
  setStatus(document.getElementById("rank-status"), "");
  loadApplicants();
});

if (IS_COMPANY_PAGE) document.getElementById("refresh-btn").addEventListener("click", loadJobs);

if (IS_COMPANY_PAGE) document.getElementById("delete-job-btn").addEventListener("click", async () => {
  if (selectedJobId === null) return;
  if (!window.confirm(t("confirm_delete"))) return;
  const status = document.getElementById("manage-status");
  try {
    const response = await fetch(`${API}/jobs/${selectedJobId}`, { method: "DELETE" });
    if (response.status === 401) return showAuth(t("session_expired"));
    if (!response.ok) {
      setStatus(status, t("delete_failed", { reason: await errorReason(response) }), true);
      return;
    }
    selectedJobId = null;
    lastRanking = null;
    document.getElementById("rank-results").innerHTML = "";
    await loadJobs();
    setStatus(status, t("job_deleted"));
  } catch (error) {
    setStatus(status, t("connection_failed"), true);
  }
});

async function loadApplicants() {
  if (selectedJobId === null) return;
  try {
    const response = await fetch(`${API}/jobs/${selectedJobId}/applications`);
    if (response.status === 401) return showAuth(t("session_expired"));
    if (!response.ok) {
      applicants = [];
      applicantsError = t("applicants_failed", { reason: await errorReason(response) });
    } else {
      applicants = await response.json();
      applicantsError = "";
    }
  } catch (error) {
    applicants = [];
    applicantsError = t("connection_failed");
  }
  renderApplicants();
}

function renderApplicants() {
  if (!IS_COMPANY_PAGE) return;
  const box = document.getElementById("applicants");
  const rankArea = document.getElementById("rank-area");
  if (selectedJobId === null) {
    box.innerHTML = "";
    rankArea.hidden = true;
    return;
  }
  if (applicantsError) {
    box.innerHTML = `<p class="status error">${escapeHtml(applicantsError)}</p>`;
    rankArea.hidden = true;
    return;
  }
  const list = applicants.map((app) => `
    <div class="applicant">
      <p>👤 <strong>${t("name_label")}</strong> ${escapeHtml(app.applicant_name)}</p>
      <p>📧 <strong>${t("email_label")}</strong> ${escapeHtml(app.applicant_email)}</p>
      <p>📄 <a href="${cvUrl(app.cv_path)}" target="_blank" rel="noopener">${t("view_cv")}</a></p>
    </div>`).join("");
  box.innerHTML = `
    <h3>${t("applicants_title")}</h3>
    <p><strong>${t("applicants_count", { count: applicants.length })}</strong></p>
    ${applicants.length ? list : `<p class="notice">${t("no_applicants")}</p>`}`;
  rankArea.hidden = applicants.length === 0;
}

// ================= HR: AI ranking =================
if (IS_COMPANY_PAGE) document.getElementById("rank-btn").addEventListener("click", async () => {
  if (selectedJobId === null) return;
  const status = document.getElementById("rank-status");
  const button = document.getElementById("rank-btn");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 180000);

  button.disabled = true;
  setStatus(status, t("ranking"));
  document.getElementById("rank-results").innerHTML = "";
  try {
    const response = await fetch(`${API}/jobs/${selectedJobId}/rank`, {
      method: "POST",
      signal: controller.signal,
    });
    if (response.status === 401) return showAuth(t("session_expired"));
    if (!response.ok) {
      setStatus(status, t("rank_failed", { reason: await errorReason(response) }), true);
      return;
    }
    lastRanking = await response.json();
    setStatus(status, "");
    renderRanking(lastRanking);
  } catch (error) {
    setStatus(status, error.name === "AbortError" ? t("rank_timeout") : t("connection_failed"), true);
  } finally {
    clearTimeout(timer);
    button.disabled = false;
  }
});

function renderRanking(report) {
  const items = (report.ranked_candidates || []).map((candidate, index) => {
    const app = applicants.find((a) => a.id === candidate.application_id);
    const missing = candidate.missing_skills || [];
    const strengths = candidate.strengths || [];
    return `
      <div class="card candidate">
        <div class="candidate-head">
          <div>
            <h3>#${index + 1} - ${escapeHtml(candidate.applicant_name)}</h3>
            ${app ? `<p>📧 ${escapeHtml(app.applicant_email)}</p>
                     <p>📄 <a href="${cvUrl(app.cv_path)}" target="_blank" rel="noopener">${t("view_cv")}</a></p>` : ""}
          </div>
          <div class="score-ring" style="--score: ${Number(candidate.match_score) || 0}">
            <span>${Number(candidate.match_score) || 0}%</span>
          </div>
        </div>
        <p dir="ltr"><strong>${t("summary")}</strong> ${escapeHtml(candidate.summary)}</p>
        <div class="candidate-cols">
          <div>
            <p><strong>${t("strengths")}</strong></p>
            ${strengths.length
              ? `<ul dir="ltr">${strengths.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
              : `<p class="muted">${t("no_strengths")}</p>`}
          </div>
          <div>
            <p><strong>${t("missing_skills")}</strong></p>
            ${missing.length
              ? `<ul dir="ltr">${missing.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>`
              : `<p class="muted">${t("no_missing")}</p>`}
          </div>
        </div>
      </div>`;
  }).join("");

  const note = t("ai_english_note");
  document.getElementById("rank-results").innerHTML = `
    <p class="recommendation"><strong>${t("recommendation")}</strong> <span dir="ltr">${escapeHtml(report.top_recommendation)}</span></p>
    ${note ? `<p class="muted">${note}</p>` : ""}
    ${items}`;
}

// ================= Company login =================
let currentCompany = null;

function showAuth(message = "") {
  currentCompany = null;
  document.getElementById("hr").hidden = true;
  document.getElementById("auth").hidden = false;
  setStatus(document.getElementById("auth-status"), message, Boolean(message));
  applyRole();
}

function showDashboard(company) {
  currentCompany = company;
  document.getElementById("auth").hidden = true;
  document.getElementById("hr").hidden = false;
  document.getElementById("account-name").textContent = t("logged_in_as", { name: company.name });
  document.getElementById("job-company").value = company.name;
  applyRole();
  loadJobs();
}

async function authRequest(url, payload) {
  const status = document.getElementById("auth-status");
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const code = data.detail && data.detail.code;
      setStatus(status, code && TEXTS[currentLang]["err_" + code] ? t("err_" + code) : t("err_bad_input"), true);
      return;
    }
    setStatus(status, "");
    showDashboard(data.company);
  } catch (error) {
    setStatus(status, t("connection_failed"), true);
  }
}

if (IS_COMPANY_PAGE) {
  document.querySelectorAll(".auth-tab").forEach((tab) => tab.addEventListener("click", () => {
    document.querySelectorAll(".auth-tab").forEach((other) => other.classList.toggle("active", other === tab));
    document.getElementById("login-form").hidden = tab.dataset.tab !== "login";
    document.getElementById("signup-form").hidden = tab.dataset.tab !== "signup";
    setStatus(document.getElementById("auth-status"), "");
  }));

  document.getElementById("login-form").addEventListener("submit", (event) => {
    event.preventDefault();
    authRequest("/auth/login", {
      email: document.getElementById("login-email").value.trim(),
      password: document.getElementById("login-password").value,
    });
  });

  document.getElementById("signup-form").addEventListener("submit", (event) => {
    event.preventDefault();
    authRequest("/auth/signup", {
      name: document.getElementById("signup-name").value.trim(),
      email: document.getElementById("signup-email").value.trim(),
      password: document.getElementById("signup-password").value,
    });
  });

  document.getElementById("logout-btn").addEventListener("click", async () => {
    await fetch("/auth/logout", { method: "POST" }).catch(() => {});
    jobs = [];
    applicants = [];
    showAuth();
  });
}

async function checkLogin() {
  try {
    const response = await fetch("/auth/me");
    if (response.ok) return showDashboard((await response.json()).company);
  } catch (error) {}
  showAuth();
}


// ================= Trainee / company view =================
// The menu shows what each kind of user needs; the header button changes the choice.
function applyRole() {
  let role = null;
  try { role = localStorage.getItem("role"); } catch (e) {}
  const hide = {
    trainee: ['a[href="/company"]'],
    company: ['a[href="/#how"]', 'a[href="#how"]', 'a[href="/#assistant"]', 'a[href="#assistant"]',
              'a[href="/jobs"]', 'a[href="/company"]'],    // one screen: no menu needed
  }[role] || [];
  document.querySelectorAll(".nav a").forEach((a) => { a.hidden = false; });
  hide.forEach((selector) => document.querySelectorAll(".nav " + selector).forEach((a) => { a.hidden = true; }));
  const button = document.getElementById("role-switch");
  if (!button) return;
  button.hidden = !role;
  button.textContent = role ? t(role === "company" ? "role_company" : "role_trainee") : "";
  button.title = t("role_switch_hint");
  // A logged-in company has "Log out" instead.
  if (IS_COMPANY_PAGE && currentCompany) button.hidden = true;
}

const roleSwitch = document.getElementById("role-switch");
if (roleSwitch) roleSwitch.addEventListener("click", () => {
  try { localStorage.removeItem("role"); } catch (e) {}
  window.location.href = "/";          // the home page asks again
});

// ================= Start =================
applyLanguage();
applyRole();
if (IS_COMPANY_PAGE) checkLogin();
else loadJobs();
