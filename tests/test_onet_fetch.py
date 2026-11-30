"""fetch_onet reads every page of an O*NET answer and keeps each tool's demand data (no network)."""
import backend.role_sources.fetch_onet as fetch


def fake_get(path, params=None, use_cache=True):
    start = params["start"]
    if start == 1:
        return {"start": 1, "end": 20, "total": 21, "next": "page-2", "category": [
            {"title": "Data base management system software",
             "example": [{"title": "MongoDB", "hot_technology": True, "in_demand": True, "percentage": 5}],
             "example_more": [{"title": "Apache Hadoop", "hot_technology": True, "in_demand": True, "percentage": 8},
                              {"title": "ADO.NET"}]}]}
    return {"start": 21, "end": 21, "total": 21, "category": [
        {"title": "Backup or archival software", "example": [{"title": "Veeam Backup", "hot_technology": True}]}]}


def test_reads_all_pages_and_sorts_by_demand(monkeypatch):
    monkeypatch.setattr(fetch, "get", fake_get)
    tools = fetch.technology_skills("15-1242.00")
    assert [t["title"] for t in tools] == ["Apache Hadoop", "MongoDB", "Veeam Backup", "ADO.NET"]
    assert tools[0] == {"title": "Apache Hadoop", "category": "Data base management system software",
                        "hot_technology": True, "in_demand": True, "percentage": 8}
    assert tools[-1]["percentage"] == 0 and tools[-1]["hot_technology"] is False


def test_every_role_has_a_code():
    assert len(fetch.ROLE_CODES) == 14
    assert all(code.count("-") == 1 and code.endswith(("0", "1", "8")) for code, _ in fetch.ROLE_CODES.values())
