from backend.role_sources import fetch_esco


def fake_occupation(uri, language="en"):
    occ = uri.rsplit("/", 1)[-1]
    ar = language == "ar"
    if occ == "a":
        ess = [{"uri": "s1", "title": "إجراء النسخ الاحتياطي" if ar else "perform backups",
                "skillType": "http://data.europa.eu/esco/skill-type/skill"}]
        opt = [{"uri": "s2", "title": "MySQL", "skillType": ".../knowledge"}]
    else:
        ess = [{"uri": "s2", "title": "MySQL", "skillType": ".../knowledge"}]
        opt = [{"uri": "s1", "title": "perform backups", "skillType": ".../skill"}]
    return {"code": occ, "title": f"occ {occ}",
            "_links": {"hasEssentialSkill": ess, "hasOptionalSkill": opt}}


def test_fetch_role_merges_occupations(monkeypatch):
    monkeypatch.setattr(fetch_esco, "occupation", fake_occupation)
    data = fetch_esco.fetch_role(["a", "b"])
    assert [o["code"] for o in data["occupations"]] == ["a", "b"]
    essential = {s["uri"]: s for s in data["essential"]}
    # essential in either occupation -> essential, and never also optional
    assert set(essential) == {"s1", "s2"}
    assert data["optional"] == []
    assert essential["s1"]["title"] == "perform backups"
    assert essential["s1"]["title_ar"] == "إجراء النسخ الاحتياطي"
    assert essential["s1"]["type"] == "skill"


def test_all_roles_have_occupations():
    assert len(fetch_esco.ROLE_OCCUPATIONS) == 14
    assert all(fetch_esco.ROLE_OCCUPATIONS.values())
