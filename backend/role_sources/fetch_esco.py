"""Download ESCO skills for the 14 roles and save data/role_sources/esco_roles.json.

For every role we read one or more ESCO occupations and keep:
  essential - skills ESCO says are usually required in the occupation
  optional  - skills that depend on the employer, the work or the country
Each skill has its English and Arabic name.

Run:  python -m backend.role_sources.fetch_esco
"""
import json

from backend.role_sources.esco import ROOT, EscoError, occupation

OCC = "http://data.europa.eu/esco/occupation/"

# ESCO occupations chosen for each role. ESCO has no "DevOps engineer",
# "machine learning engineer" or "data engineer", so the closest ones are used.
ROLE_OCCUPATIONS = {
    "network_engineer": ["cf2b03cd-feb7-4f47-90f6-ff1ed6016d3d"],    # ICT network engineer
    "sysadmin": ["9e2e6e1e-363b-4e1b-a673-7bc0f7343300"],            # ICT system administrator
    "dba": ["8c57af09-719c-42b3-be40-6ed4946236cc"],                 # database administrator
    "ai_ml": ["35553663-deab-4d9a-bf22-15c1625d28e8"],               # ICT intelligent systems designer
    "cybersecurity": ["0464b062-cea6-4164-b10d-956c61956ae7"],       # ICT security administrator
    "devops_cloud": ["e1c72b5f-4c5c-487c-a6df-e84b64a51dae",         # ICT system architect
                     "9e2e6e1e-363b-4e1b-a673-7bc0f7343300"],        # ICT system administrator
    "data_analyst": ["d3edb8f8-3a06-47a0-8fb9-9b212c006aa2"],        # data analyst
    "backend_developer": ["f2b15a0e-e65a-438a-affb-29b9d50b77d1"],   # software developer
    "data_scientist": ["258e46f9-0075-4a2e-adae-1ff0477e0f30"],      # data scientist
    "data_engineer": ["1562c7a3-c7d9-419d-b9b6-db26610bcf84"],       # data warehouse designer
    "frontend_developer": ["866c7813-2c03-47d7-9bdc-192cfbace57c"],  # user interface developer
    "mobile_developer": ["2ed56c3f-61d6-4f7e-9ef8-8849eb102e4c"],    # mobile application developer
    "software_tester": ["106f79e4-6264-45f1-9e7a-297435cd684b"],     # software tester
    "ui_ux_designer": ["96e20037-0a25-4bf6-a25e-808d1605d890",       # user interface designer
                       "faed411a-f920-4100-86a8-b877928b429c"],      # user experience analyst
}

OUTPUT = ROOT / "data" / "role_sources" / "esco_roles.json"


def skills_of(body_en: dict, body_ar: dict, relation: str) -> list[dict]:
    """Skills of one relation (hasEssentialSkill / hasOptionalSkill) in English and Arabic."""
    arabic = {s["uri"]: s.get("title", "") for s in body_ar.get("_links", {}).get(relation, [])}
    return [
        {
            "uri": s["uri"],
            "title": s.get("title", ""),
            "title_ar": arabic.get(s["uri"], ""),
            "type": s.get("skillType", "").rsplit("/", 1)[-1],   # skill or knowledge
        }
        for s in body_en.get("_links", {}).get(relation, [])
    ]


def fetch_role(ids: list[str]) -> dict:
    """Merge the skills of the role's ESCO occupations.

    A skill that is essential in any of the occupations counts as essential.
    """
    occupations, essential, optional = [], {}, {}
    for occ_id in ids:
        uri = OCC + occ_id
        en, ar = occupation(uri, "en"), occupation(uri, "ar")
        occupations.append({
            "uri": uri,
            "code": en.get("code", ""),
            "title": en.get("title", ""),
            "title_ar": ar.get("title", ""),
        })
        for s in skills_of(en, ar, "hasEssentialSkill"):
            essential[s["uri"]] = s
        for s in skills_of(en, ar, "hasOptionalSkill"):
            optional.setdefault(s["uri"], s)
    optional = {u: s for u, s in optional.items() if u not in essential}
    return {
        "occupations": occupations,
        "essential": list(essential.values()),
        "optional": list(optional.values()),
    }


def main() -> int:
    result = {}
    for role_id, ids in ROLE_OCCUPATIONS.items():
        try:
            data = fetch_role(ids)
        except EscoError as exc:
            print(f"{role_id}: FAILED: {exc}")
            return 1
        result[role_id] = data
        names = " + ".join(o["title"] for o in data["occupations"])
        print(f"{role_id:20} {names}")
        print(f"{'':20} {len(data['essential'])} essential, {len(data['optional'])} optional; "
              f"e.g. {', '.join(s['title'] for s in data['essential'][:5])}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
