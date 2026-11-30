"""Download the technology requirements of our 14 roles from O*NET.

Run from the project folder:
    .\\.venv\\Scripts\\python.exe -m backend.role_sources.fetch_onet

For each role it requests the occupation's technology skills (all pages),
keeps every tool with its category, "hot technology" flag and the share of
job postings that ask for it, and writes one file:
    data/role_sources/onet_roles.json
Nothing in the website or data/roles.json changes. Responses are cached for
three months (see onet.py), so running it again does not call O*NET again.
"""
import json
import sys

from backend.role_sources.onet import ROOT, OnetError, get

# Our role -> the O*NET occupation chosen for it (see the table agreed in chat).
ROLE_CODES = {
    "network_engineer": ("15-1241.00", "Computer Network Architects"),
    "sysadmin": ("15-1244.00", "Network and Computer Systems Administrators"),
    "dba": ("15-1242.00", "Database Administrators"),
    "ai_ml": ("15-1221.00", "Computer and Information Research Scientists"),
    "cybersecurity": ("15-1212.00", "Information Security Analysts"),
    "devops_cloud": ("15-1299.08", "Computer Systems Engineers/Architects"),
    "data_analyst": ("15-2051.01", "Business Intelligence Analysts"),
    "backend_developer": ("15-1252.00", "Software Developers"),
    "data_scientist": ("15-2051.00", "Data Scientists"),
    "data_engineer": ("15-1243.00", "Database Architects"),
    "frontend_developer": ("15-1254.00", "Web Developers"),
    "mobile_developer": ("15-1252.00", "Software Developers"),
    "software_tester": ("15-1253.00", "Software Quality Assurance Analysts and Testers"),
    "ui_ux_designer": ("15-1255.00", "Web and Digital Interface Designers"),
}

PAGE_SIZE = 20
OUTPUT = ROOT / "data" / "role_sources" / "onet_roles.json"


def technology_skills(code: str) -> list[dict]:
    """Every tool listed for an occupation, across all pages of the O*NET answer."""
    path = f"/online/occupations/{code}/details/technology_skills"
    tools = []
    start = 1
    while True:
        body = get(path, {"start": start, "end": start + PAGE_SIZE - 1})
        for category in body.get("category", []):
            for item in category.get("example", []) + category.get("example_more", []):
                tools.append({
                    "title": item["title"],
                    "category": category.get("title", ""),
                    "hot_technology": bool(item.get("hot_technology")),
                    "in_demand": bool(item.get("in_demand")),
                    "percentage": item.get("percentage", 0),
                })
        end = body.get("end", 0)
        if not body.get("next") or end >= body.get("total", 0):
            break
        start = end + 1
    # Most requested tools first (share of job postings, then hot technology).
    tools.sort(key=lambda t: (t["percentage"], t["hot_technology"]), reverse=True)
    return tools


def main() -> int:
    results = {}
    by_code = {}          # Backend and Mobile share one code: request it once.
    for role_id, (code, title) in ROLE_CODES.items():
        try:
            if code not in by_code:
                by_code[code] = technology_skills(code)
        except OnetError as exc:
            print(f"{role_id}: FAILED: {exc}")
            return 1
        tools = by_code[code]
        results[role_id] = {"onet_code": code, "onet_title": title, "technologies": tools}

        in_demand = [t for t in tools if t["in_demand"]]
        top = ", ".join(f"{t['title']} {t['percentage']}%" for t in in_demand[:6])
        print(f"{role_id:<20} {code}  {len(tools):>3} tools, {len(in_demand):>3} in demand")
        print(f"{'':<20} top: {top or '-'}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSaved {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
