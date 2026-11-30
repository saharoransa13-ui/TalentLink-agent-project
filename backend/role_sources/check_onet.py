"""Check the O*NET key and look up our 14 roles.

Run from the project folder:
    .\\.venv\\Scripts\\python.exe -m backend.role_sources.check_onet

It prints the closest O*NET occupations for each role (the key itself is never
printed) and saves the results in data/role_sources/onet_search.json, plus a
sample of one occupation's data in data/role_sources/onet_sample.json.
"""
import json
import sys

from backend.role_sources.onet import ROOT, OnetError, get, search

ROLE_QUERIES = {
    "network_engineer": "network engineer",
    "sysadmin": "systems administrator",
    "dba": "database administrator",
    "ai_ml": "machine learning engineer",
    "cybersecurity": "information security analyst",
    "devops_cloud": "devops engineer",
    "data_analyst": "data analyst",
    "backend_developer": "back end developer",
    "data_scientist": "data scientist",
    "data_engineer": "data engineer",
    "frontend_developer": "front end developer",
    "mobile_developer": "mobile app developer",
    "software_tester": "software quality assurance tester",
    "ui_ux_designer": "user experience designer",
}

SAMPLE_CODE = "15-1242.00"   # Database Administrators, to see the shape of the data
SAMPLE_PATHS = [
    "/online/occupations/{code}/summary/technology_skills",
    "/online/occupations/{code}/details/technology_skills",
    "/online/occupations/{code}/summary/skills",
]


def main() -> int:
    out_dir = ROOT / "data" / "role_sources"
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        first = search("database administrator", limit=1)
    except OnetError as exc:
        print(f"FAILED: {exc}")
        return 1
    print(f"Key OK - O*NET answered ({first[0]['code']} {first[0]['title']}).\n")

    results = {}
    for role_id, keyword in ROLE_QUERIES.items():
        try:
            matches = search(keyword, limit=5)
        except OnetError as exc:
            print(f"{role_id}: FAILED: {exc}")
            continue
        results[role_id] = {"keyword": keyword, "matches": matches}
        print(f"{role_id}  ({keyword})")
        for i, m in enumerate(matches, 1):
            print(f"   {i}. {m['code']}  {m['title']}")
    (out_dir / "onet_search.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

    sample = {}
    for template in SAMPLE_PATHS:
        path = template.format(code=SAMPLE_CODE)
        try:
            sample[path] = get(path)
            status = "OK"
        except OnetError as exc:
            sample[path] = {"error": str(exc)}
            status = str(exc)
        print(f"\nSample {path}: {status}")
    (out_dir / "onet_sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\nSaved data/role_sources/onet_search.json and onet_sample.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
