"""Build a candidate roles.json from O*NET technology skills.

Reads data/role_sources/onet_roles.json (made by fetch_onet.py), groups the
O*NET tools into skills, weights each skill by how many job postings ask for
it, keeps only skills that have at least one course in the knowledge base,
and writes:

    data/roles_candidate.json        same format as data/roles.json
    data/role_sources/roles_diff.md  old roles.json vs the candidate

data/roles.json itself is never changed by this script.

Run:  python -m backend.role_sources.build_roles
"""

import json
import re
from pathlib import Path

from backend.rag.recommendation_index import CURATED_DIR, parse_entries

ROOT = Path(__file__).resolve().parents[2]
ONET_FILE = ROOT / "data" / "role_sources" / "onet_roles.json"
ROLES_FILE = ROOT / "data" / "roles.json"
OUTPUT = ROOT / "data" / "roles_candidate.json"
DIFF_FILE = ROOT / "data" / "role_sources" / "roles_diff.md"
ESCO_FILE = ROOT / "data" / "role_sources" / "esco_roles.json"

MIN_SHARE = 0.08      # a skill must appear in at least 8% of job postings
MAX_SKILLS = 8        # skills kept per role
MIN_WEIGHT = 0.3      # weight of the least important skill kept
MIN_ESCO = 2          # essential ESCO skills needed to add a skill O*NET did not find
FULL_ESCO = 6         # essential ESCO skills that count as the strongest evidence
CONCEPT_FACTOR = 1.5  # ESCO part multiplier for skills O*NET cannot measure

# Each skill: display name, the O*NET tool titles that belong to it, and the
# aliases used to find the skill in a CV and in the course entries.
# Short aliases such as "c", "r" or "go" are avoided because they match
# ordinary words in a CV.
SKILLS = {
    "python": {
        "name": "Python",
        "tools": ["Python"],
        "aliases": ["python"],
    },
    "java": {
        "name": "Java",
        "tools": ["Oracle Java"],
        "aliases": ["java", "java se", "jdk"],
    },
    "cpp_csharp": {
        "name": "C, C++ & C#",
        "tools": ["C", "C++", "C#"],
        "aliases": ["c++", "c#", "c programming", ".net", "asp.net"],
    },
    "javascript": {
        "name": "JavaScript & TypeScript",
        "tools": ["JavaScript", "TypeScript", "jQuery",
                  "JavaScript Object Notation JSON"],
        "aliases": ["javascript", "typescript", "es6", "jquery", "json"],
    },
    "html_css": {
        "name": "HTML & CSS",
        "tools": ["Hypertext markup language HTML", "Cascading style sheets CSS",
                  "Web application software", "WordPress"],
        "aliases": ["html", "html5", "css", "css3", "responsive design",
                    "bootstrap", "tailwind", "wordpress"],
    },
    "frontend_development": {
        "name": "Frontend Frameworks",
        "tools": ["React", "Google Angular", "Vue.js",
                  "JavaScript framework software"],
        "aliases": ["react", "react.js", "angular", "vue", "vue.js", "next.js",
                    "redux"],
    },
    "backend_development": {
        "name": "Backend & REST APIs",
        "tools": ["RESTful API", "Node.js", "Spring Boot", "Spring Framework",
                  "GraphQL", "PHP"],
        "aliases": ["rest api", "rest apis", "restful", "web api", "fastapi",
                    "django", "flask", "node.js", "express.js", "spring boot",
                    "graphql", "php", "laravel", "microservices"],
    },
    "sql": {
        "name": "SQL",
        "tools": ["Structured query language SQL", "Transact-SQL", "Oracle PL/SQL"],
        "aliases": ["sql", "t-sql", "transact-sql", "pl/sql"],
    },
    "databases": {
        "name": "Databases",
        "tools": ["MySQL", "PostgreSQL", "Microsoft SQL Server", "Oracle Database",
                  "MongoDB", "NoSQL", "Microsoft Access",
                  "Relational database management system software"],
        "aliases": ["mysql", "postgresql", "sql server", "oracle database",
                    "mongodb", "nosql", "database administration", "dba",
                    "rdbms"],
    },
    "data_engineering": {
        "name": "Data Engineering & Big Data",
        "tools": ["Apache Spark", "PySpark", "Apache Hadoop", "Apache Kafka",
                  "Apache Airflow", "Snowflake", "Amazon Redshift",
                  "Microsoft SQL Server Integration Services SSIS",
                  "Microsoft Azure Data Factory", "Informatica software"],
        "aliases": ["etl", "data pipeline", "spark", "pyspark", "hadoop", "kafka",
                    "airflow", "snowflake", "redshift", "ssis",
                    "azure data factory", "data warehouse", "databricks"],
    },
    "data_analysis": {
        "name": "Data Analysis & Visualization",
        "tools": ["Microsoft Power BI", "Tableau", "Microsoft Excel", "pandas",
                  "NumPy"],
        "aliases": ["power bi", "tableau", "excel", "pandas", "numpy",
                    "data analysis", "data visualization", "dashboards"],
    },
    "statistics": {
        "name": "Statistics & R",
        "tools": ["R", "SAS", "The MathWorks MATLAB"],
        "aliases": ["statistics", "r programming", "rstudio", "sas", "matlab",
                    "hypothesis testing", "regression", "probability"],
    },
    "machine_learning": {
        "name": "Machine Learning",
        "tools": ["PyTorch", "TensorFlow", "Scikit-learn",
                  "Amazon Web Services AWS SageMaker"],
        "aliases": ["machine learning", "deep learning", "pytorch", "tensorflow",
                    "keras", "scikit-learn", "sagemaker"],
    },
    "generative_ai": {
        "name": "Generative AI & LLMs",
        "tools": ["LangChain", "Hugging Face", "Vector database software"],
        "aliases": ["generative ai", "llm", "rag", "langchain", "hugging face",
                    "vector database", "prompt engineering", "transformers"],
    },
    "cloud": {
        "name": "Cloud Platforms",
        "tools": ["Amazon Web Services AWS software", "Microsoft Azure software",
                  "Amazon Web Services AWS CloudFormation"],
        "aliases": ["aws", "amazon web services", "azure", "microsoft azure", "gcp",
                    "google cloud", "cloudformation", "cloud computing"],
    },
    "devops": {
        "name": "DevOps, Containers & Automation",
        "tools": ["Docker", "Kubernetes", "IBM Terraform", "Ansible software",
                  "Jenkins CI", "Microsoft Azure DevOps Services", "Prometheus",
                  "Grafana Labs Grafana Cloud"],
        "aliases": ["docker", "kubernetes", "terraform", "ansible", "jenkins",
                    "ci/cd", "azure devops", "prometheus", "grafana", "devops"],
    },
    "version_control": {
        "name": "Git & Version Control",
        "tools": ["Git", "GitHub"],
        "aliases": ["git", "github", "gitlab", "version control"],
    },
    "linux": {
        "name": "Linux & Shell Scripting",
        "tools": ["Linux", "Red Hat Enterprise Linux", "UNIX", "Bash",
                  "Shell script"],
        "aliases": ["linux", "red hat", "rhel", "ubuntu", "unix", "bash",
                    "shell scripting"],
    },
    "windows_server": {
        "name": "Windows Server & Active Directory",
        "tools": ["Microsoft Active Directory", "Microsoft Windows Server",
                  "Microsoft PowerShell"],
        "aliases": ["windows server", "active directory", "powershell",
                    "group policy"],
    },
    "networking": {
        "name": "Networking & Routing",
        "tools": ["Border Gateway Protocol BGP"],
        "aliases": ["networking", "tcp/ip", "routing", "switching", "vlan", "ospf",
                    "bgp", "subnetting", "ccna"],
    },
    "cybersecurity": {
        "name": "Security Operations",
        "tools": ["Firewall software", "Splunk Enterprise", "Tenable Nessus",
                  "MITRE ATT&CK software"],
        "aliases": ["firewall", "siem", "soc", "splunk", "nessus",
                    "vulnerability management", "mitre att&ck", "ids/ips", "vpn",
                    "penetration testing", "network security"],
    },
    "software_testing": {
        "name": "Software Testing & Automation",
        "tools": ["Selenium", "Apache JMeter", "Postman", "Appium",
                  "Microsoft Playwright", "REST Assured", "TestNG"],
        "aliases": ["software testing", "test automation", "selenium", "jmeter",
                    "postman", "appium", "playwright", "rest assured", "testng",
                    "manual testing", "istqb"],
    },
    "agile_tools": {
        "name": "Agile & Jira",
        "tools": ["Atlassian JIRA"],
        "aliases": ["jira", "agile", "scrum"],
    },
    "ui_design": {
        "name": "UI Design Tools",
        "tools": ["Figma", "Adobe XD", "Adobe Photoshop", "Adobe Illustrator",
                  "Adobe Creative Cloud software"],
        "aliases": ["figma", "adobe xd", "photoshop", "illustrator", "sketch",
                    "ui design"],
    },
    # Skills below have no O*NET tools; the evidence for them comes from ESCO.
    "backup": {
        "name": "Backup & Recovery",
        "tools": [],
        "aliases": ["backup", "disaster recovery", "data protection", "veeam",
                    "commvault", "restore"],
    },
    "virtualization": {
        "name": "Virtualization",
        "tools": [],
        "aliases": ["virtualization", "virtualisation", "vmware", "vsphere", "esxi",
                    "hyper-v", "nutanix"],
    },
    "system_administration": {
        "name": "System Administration & Troubleshooting",
        "tools": [],
        "aliases": ["system administration", "systems administration",
                    "system administrator", "systems administrator", "sysadmin",
                    "it administration", "troubleshooting", "it support",
                    "system monitoring", "hardware"],
    },
    "software_engineering": {
        "name": "Software Design & Debugging",
        "tools": [],
        "aliases": ["object-oriented programming", "oop", "design patterns",
                    "debugging", "software design", "data structures",
                    "software engineering"],
    },
    "mobile_development": {
        "name": "Mobile Development",
        "tools": [],
        "aliases": ["android", "ios", "kotlin", "swift", "flutter", "dart",
                    "react native", "xcode", "android studio"],
    },
    "ux_design": {
        "name": "UX Design",
        "tools": [],
        "aliases": ["ux design", "user research", "wireframing", "prototyping",
                    "usability testing", "user experience", "design thinking"],
    },
}

# ESCO skill -> our skill. ESCO skills not listed here are too general to
# use (for example "apply company policies" or "interpret technical texts").
ESCO_MAP = {
    # networking
    "ICT network routing": "networking", "design computer network": "networking",
    "implement ICT network diagnostic tools": "networking",
    "forecast future ICT network needs": "networking",
    "network management system tools": "networking",
    # security
    "cyber attack counter-measures": "cybersecurity", "ICT network security risks": "cybersecurity",
    "identify ICT system weaknesses": "cybersecurity", "manage IT security compliances": "cybersecurity",
    "maintain ICT identity management": "cybersecurity", "information security strategy": "cybersecurity",
    "apply information security policies": "cybersecurity", "manage system security": "cybersecurity",
    "cyber security": "cybersecurity", "ICT encryption": "cybersecurity",
    "ICT security standards": "cybersecurity", "web application security threats": "cybersecurity",
    "use access control software": "cybersecurity", "computer forensics": "cybersecurity",
    # backup / virtualization / system administration
    "perform backups": "backup", "system backup best practice": "backup",
    "design database backup specifications": "backup", "implement ICT recovery system": "backup",
    "ICT recovery techniques": "backup", "lead disaster recovery exercises": "backup",
    "manage ICT virtualisation machines": "virtualization", "Vagrant": "virtualization",
    "administer ICT system": "system_administration", "maintain ICT system": "system_administration",
    "monitor system performance": "system_administration", "ICT infrastructure": "system_administration",
    "hardware components": "system_administration", "perform ICT troubleshooting": "system_administration",
    "solve ICT system problems": "system_administration", "support ICT system users": "system_administration",
    "provide ICT support": "system_administration",
    # cloud / devops
    "cloud technologies": "cloud", "DevOps": "devops", "Ansible": "devops", "Puppet (tools for software configuration management)": "devops",
    "Jenkins (tools for software configuration management)": "devops",
    "Salt (tools for software configuration management)": "devops",
    "tools for software configuration management": "version_control",
    # databases / sql / data
    "manage database": "databases", "database management systems": "databases",
    "design database scheme": "databases", "operate relational database management system": "databases",
    "database": "databases", "maintain database performance": "databases",
    "maintain database security": "databases", "define database physical structure": "databases",
    "balance database resources": "databases", "database development tools": "databases",
    "create database diagrams": "databases", "write database documentation": "databases",
    "MySQL": "databases", "PostgreSQL": "databases", "SQL Server": "databases",
    "Oracle Relational Database": "databases", "DB2": "databases", "Microsoft Access": "databases",
    "query languages": "sql",
    "data warehouse": "data_engineering", "analyse big data": "data_engineering",
    "distributed computing": "data_engineering", "develop data processing applications": "data_engineering",
    "establish data processes": "data_engineering", "integrate ICT data": "data_engineering",
    "online analytical processing": "data_engineering", "unstructured data": "data_engineering",
    "create data sets": "data_engineering", "manage data collection systems": "data_engineering",
    "deliver visual presentation of data": "data_analysis", "visual presentation techniques": "data_analysis",
    "interpret current data": "data_analysis", "report analysis results": "data_analysis",
    "business intelligence": "data_analysis", "perform data cleansing": "data_analysis",
    "normalise data": "data_analysis", "perform data analysis": "data_analysis",
    "implement data quality processes": "data_analysis", "data quality assessment": "data_analysis",
    "statistics": "statistics", "apply statistical analysis techniques": "statistics",
        "execute analytical mathematical calculations": "statistics", "R": "statistics",
    "SAS language": "statistics", "MATLAB": "statistics",
    "build recommender systems": "machine_learning", "data mining": "machine_learning",
    "perform data mining": "machine_learning", "principles of artificial intelligence": "machine_learning",
    "utilise machine learning": "machine_learning", "natural language processing": "machine_learning",
    # programming
    "Python (computer programming)": "python", "Java (computer programming)": "java",
    "C#": "cpp_csharp", "C++": "cpp_csharp", "Microsoft Visual C++": "cpp_csharp",
    "ASP.NET": "cpp_csharp", "Visual Studio .NET": "cpp_csharp",
    "JavaScript": "javascript", "TypeScript": "javascript", "AJAX": "javascript",
    "CoffeeScript": "javascript",
    "style sheet languages": "html_css", "CSS": "html_css", "Sass": "html_css", "LESS": "html_css",
    "World Wide Web Consortium standards": "html_css", "use markup languages": "html_css",
    "PHP": "backend_development", "web programming": "backend_development",
    "design application interfaces": "backend_development",
    "use software design patterns": "software_engineering", "debug software": "software_engineering",
    "use software libraries": "software_engineering", "create software design": "software_engineering",
    "software architecture models": "software_engineering", "ICT debugging tools": "software_engineering",
    "use object-oriented programming": "software_engineering",
    "conduct ICT code review": "software_engineering",
    "integrated development environment software": "software_engineering",
    # testing / agile
    "execute software tests": "software_testing", "perform software unit testing": "software_testing",
    "levels of software testing": "software_testing", "software anomalies": "software_testing",
    "report test findings": "software_testing", "provide software testing documentation": "software_testing",
    "replicate customer software issues": "software_testing", "tools for ICT test automation": "software_testing",
    "develop automated software tests": "software_testing", "execute integration testing": "software_testing",
    "plan software testing": "software_testing", "develop ICT test suite": "software_testing",
    "quality assurance methodologies": "software_testing",
    "Agile development": "agile_tools", "Agile project management": "agile_tools",
    # mobile
    "mobile operating systems": "mobile_development", "Android (mobile operating systems)": "mobile_development",
    "iOS": "mobile_development", "Swift (computer programming)": "mobile_development",
    "Objective-C": "mobile_development", "Xcode": "mobile_development",
    "mobile device software frameworks": "mobile_development",
    # UX / UI
    "human-computer interaction": "ux_design", "create website wireframe": "ux_design",
    "create prototype of user experience solutions": "ux_design",
    "utilise methodologies for user centered design": "ux_design", "use experience map": "ux_design",
    "conduct research interview": "ux_design", "measure software usability": "ux_design",
    "application usability": "ux_design", "assess users' interaction with ICT applications": "ux_design",
    "execute ICT user research activities": "ux_design", "conduct qualitative research": "ux_design",
    "software interaction design": "ux_design", "ICT accessibility standards": "ux_design",
    "test system accessibility for users with special needs": "ux_design",
    "information architecture": "ux_design",
    "design user interface": "ui_design", "software UI design patterns": "ui_design",
    "graphics editor software": "ui_design", "design graphics": "ui_design",
    "translate requirement concepts into visual design": "ui_design", "draw design sketches": "ui_design",
    "Adobe Illustrator": "ui_design", "Adobe Photoshop": "ui_design",
}

# ESCO has no exact occupation for these roles (we used the closest one), so
# ESCO may support skills that O*NET already found but may not add new ones.
ESCO_WEAK = {"ai_ml", "devops_cloud", "data_engineer"}

# Hand-added core skills, only where the data cannot weigh the skill.
MANUAL_CORE = {
    # ESCO confirms it ("mobile operating systems" essential; Android, iOS,
    # Swift, Xcode optional) but neither source can give it a market weight.
    "mobile_developer": ["mobile_development"],
}

# Skills that O*NET gives a role only because it shares data with another role.
EXCLUDE = {
    "backend_developer": ["html_css", "frontend_development", "ui_design"],
    "mobile_developer": ["html_css", "frontend_development", "ui_design"],
}

NEW_ROLES = {
    "data_scientist": ("Data Scientist",
                       "Python, statistics, machine learning, and data analysis."),
    "data_engineer": ("Data Engineer",
                      "SQL, data pipelines, big data tools, and cloud data platforms."),
    "frontend_developer": ("Frontend Developer",
                           "HTML, CSS, JavaScript, and modern frontend frameworks."),
    "mobile_developer": ("Mobile Developer",
                         "Android and iOS app development, APIs, and version control."),
    "software_tester": ("Software Tester",
                        "Manual and automated testing, test tools, and bug tracking."),
    "ui_ux_designer": ("UI/UX Designer",
                       "User experience design, prototyping, and UI design tools."),
}


def tool_to_skill() -> dict:
    """Map each O*NET tool title to the skill it belongs to."""
    mapping = {}
    for skill_id, skill in SKILLS.items():
        for tool in skill["tools"]:
            mapping[tool] = skill_id
    return mapping


def course_texts() -> list[str]:
    """Lower-case text of every course entry, used to check course coverage."""
    texts = []
    for path in sorted(CURATED_DIR.rglob("*.md")):
        for entry in parse_entries(path.read_text(encoding="utf-8"), str(path)):
            fields = ("title", "also known as", "what it covers", "skills taught")
            texts.append(" ".join(str(entry.get(f, "")) for f in fields).lower())
    return texts


def course_count(aliases: list[str], texts: list[str]) -> int:
    """Number of course entries that mention at least one alias."""
    patterns = [
        re.compile(r"(?<![a-z0-9])" + re.escape(a.lower()) + r"(?![a-z0-9])")
        for a in aliases
    ]
    return sum(1 for text in texts if any(p.search(text) for p in patterns))


def skill_shares(technologies: list[dict]) -> dict:
    """Share of job postings asking for each skill (at least one of its tools).

    share = 1 - (1 - p1) * (1 - p2) * ...   for the tool percentages p.
    """
    mapping = tool_to_skill()
    missing = {}
    tools = {}
    for tech in technologies:
        skill_id = mapping.get(tech["title"])
        if not skill_id or tech["percentage"] <= 0:
            continue
        missing[skill_id] = missing.get(skill_id, 1.0) * (1 - tech["percentage"] / 100)
        tools.setdefault(skill_id, []).append(f'{tech["title"]} {tech["percentage"]}%')
    return {sid: (round(1 - m, 3), tools[sid]) for sid, m in missing.items()}


def esco_strength(esco_role: dict | None) -> dict:
    """ESCO evidence per skill: {skill_id: (essential count, optional count, names)}."""
    result = {}
    if not esco_role:
        return result
    for kind in ("essential", "optional"):
        for s in esco_role.get(kind, []):
            skill_id = ESCO_MAP.get(s["title"])
            if not skill_id:
                continue
            ess, opt, names = result.get(skill_id, (0, 0, []))
            if kind == "essential":
                result[skill_id] = (ess + 1, opt, names + [s["title"]])
            else:
                result[skill_id] = (ess, opt + 1, names + [s["title"] + " (optional)"])
    return result


def build_role(role_id: str, technologies: list[dict], texts: list[str],
               esco_role: dict | None = None) -> tuple:
    """Return (skills list for roles.json, notes).

    Kept when:  O*NET share >= MIN_SHARE,  or 2+ essential ESCO skills map to it.
    Score:      O*NET part (0.3-1.0, relative to the role's top share)
              + ESCO part  (0.3-1.0; 6 or more essential ESCO skills = 1.0).
                A skill both sources agree on scores higher.
                Skills O*NET cannot measure (no tools, e.g. backup, UX design)
                score ESCO part * CONCEPT_FACTOR instead.
    Weight:     score scaled to 0.3-1.0. The two highest are core skills.
    ESCO is recorded as evidence only (no score change) for ESCO_WEAK roles
    and when just one essential ESCO skill maps to the skill.
    """
    notes = []
    shares = skill_shares(technologies)
    esco = esco_strength(esco_role)
    excluded = set(EXCLUDE.get(role_id, []))
    weak = role_id in ESCO_WEAK

    candidates = {}
    for skill_id in set(shares) | set(esco):
        if skill_id in excluded:
            continue
        share, tools = shares.get(skill_id, (0.0, []))
        ess, opt, esco_names = esco.get(skill_id, (0, 0, []))
        from_onet = share >= MIN_SHARE
        from_esco = ess >= MIN_ESCO and not weak
        if not (from_onet or from_esco):
            continue
        if course_count(SKILLS[skill_id]["aliases"], texts) == 0:
            notes.append(f"dropped {skill_id}: no course found")
            continue
        # One essential ESCO skill alone is recorded but does not change the score.
        used_ess = ess if (ess >= MIN_ESCO and not weak) else 0
        candidates[skill_id] = (share if from_onet else 0.0, tools, used_ess, ess, esco_names)

    top_share = max((c[0] for c in candidates.values()), default=0) or 1.0

    def score(skill_id, share, ess):
        part_onet = MIN_WEIGHT + (1 - MIN_WEIGHT) * share / top_share if share else 0
        part_esco = MIN_WEIGHT + (1 - MIN_WEIGHT) * min(ess, FULL_ESCO) / FULL_ESCO if ess else 0
        if not SKILLS[skill_id]["tools"]:
            # O*NET only counts software, so it cannot measure concept skills
            # such as backup or UX design: their ESCO part counts 1.5 times.
            return part_esco * CONCEPT_FACTOR
        return part_onet + part_esco

    scores = {sid: score(sid, c[0], c[2]) for sid, c in candidates.items()}
    top_score = max(scores.values(), default=0) or 1.0

    manual = MANUAL_CORE.get(role_id, [])
    ranked = sorted(candidates, key=lambda sid: (-scores[sid], -candidates[sid][0], sid))
    ranked = [sid for sid in ranked if sid not in manual][: MAX_SKILLS - len(manual)]

    skills = []
    for sid in manual:
        ess, _, esco_names = esco.get(sid, (0, 0, []))
        skills.append(_skill(sid, 1.0, True, ["manual"], None, [], ess, esco_names))
    core_left = 2 - len(manual)
    for i, sid in enumerate(ranked):
        share, tools, used_ess, ess, esco_names = candidates[sid]
        sources = (["onet"] if share else []) + (["esco"] if used_ess else [])
        if ess and not used_ess:
            sources.append("esco (evidence only)")
        weight = round(MIN_WEIGHT + (1 - MIN_WEIGHT) * scores[sid] / top_score, 2)
        skills.append(_skill(sid, weight, i < core_left, sources, share or None,
                             tools, ess, esco_names))

    kept = {s["skill_id"] for s in skills}
    for sid, (ess, opt, names) in esco.items():
        if sid not in kept and sid not in excluded and ess:
            notes.append(f"ESCO weak evidence for {sid} ({ess} essential, {opt} optional): "
                         + ", ".join(names[:3]))
    return skills, notes


def _skill(skill_id, weight, prerequisite, sources, share, tools, strength, esco_names) -> dict:
    skill = SKILLS[skill_id]
    return {
        "skill_id": skill_id,
        "name": skill["name"],
        "weight": weight,
        "aliases": skill["aliases"],
        "prerequisite": prerequisite,
        "sources": sources,
        "job_posting_share": share,
        "onet_tools": tools,
        "esco_strength": strength,
        "esco_skills": esco_names,
    }


def write_diff(old_roles: dict, new_roles: list[dict], notes: dict) -> str:
    lines = ["# roles.json vs roles_candidate.json", "",
             "Market share = O*NET job postings asking for the skill. "
             "ESCO = number of essential ESCO skills mapped to it.", ""]
    for role in new_roles:
        rid = role["role_id"]
        old = {s["skill_id"]: s for s in old_roles.get(rid, {}).get("skills", [])}
        new = {s["skill_id"]: s for s in role["skills"]}
        status = "existing role" if rid in old_roles else "NEW role"
        esco_names = ", ".join(role.get("esco_occupations", [])) or "-"
        lines += [f"## {role['title']} ({rid}) - {status}",
                  f"O*NET {role['onet_code']} | ESCO: {esco_names}", "",
                  "| Skill | Old weight | New weight | Market share | ESCO | Sources |",
                  "|---|---|---|---|---|---|"]
        for sid in list(new) + [s for s in old if s not in new]:
            o, n = old.get(sid), new.get(sid)
            name = (n or o)["name"]
            ow = f'{o["weight"]}' if o else "-"
            nw = f'{n["weight"]}' + (" (core)" if n["prerequisite"] else "") if n else "removed"
            share = f'{n["job_posting_share"]:.0%}' if n and n["job_posting_share"] else "-"
            esco = f'{n["esco_strength"]}' if n and n["esco_strength"] else "-"
            sources = " + ".join(n["sources"]) if n else "old only"
            lines.append(f"| {name} | {ow} | {nw} | {share} | {esco} | {sources} |")
        for note in notes.get(rid, []):
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    onet = json.loads(ONET_FILE.read_text(encoding="utf-8"))
    esco = json.loads(ESCO_FILE.read_text(encoding="utf-8")) if ESCO_FILE.exists() else {}
    if not esco:
        print("esco_roles.json not found: building from O*NET only.")
    old_roles = {r["role_id"]: r for r in json.loads(ROLES_FILE.read_text(encoding="utf-8"))}
    texts = course_texts()

    roles, all_notes = [], {}
    for role_id, data in onet.items():
        esco_role = esco.get(role_id)
        skills, notes = build_role(role_id, data["technologies"], texts, esco_role)
        old = old_roles.get(role_id)
        title, description = (
            (old["title"], old["description"]) if old else NEW_ROLES[role_id]
        )
        roles.append({
            "role_id": role_id,
            "title": title,
            "description": description,
            "onet_code": data["onet_code"],
            "esco_occupations": [o["title"] for o in (esco_role or {}).get("occupations", [])],
            "skills": skills,
        })
        all_notes[role_id] = notes
        print(f"{role_id:20} " + ", ".join(
            f'{s["skill_id"]} {s["weight"]}{"*" if s["prerequisite"] else ""}' for s in skills))

    OUTPUT.write_text(json.dumps(roles, ensure_ascii=False, indent=2), encoding="utf-8")
    DIFF_FILE.write_text(write_diff(old_roles, roles, all_notes), encoding="utf-8")
    print("\n* = core skill (prerequisite)")
    print(f"Saved {OUTPUT.relative_to(ROOT)} and {DIFF_FILE.relative_to(ROOT)}")
    print("data/roles.json was not changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
