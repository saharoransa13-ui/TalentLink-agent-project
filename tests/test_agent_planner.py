import json
import time
import uuid

import pytest
from fastapi.testclient import TestClient

import backend.main as m
from backend.agents import planner as p
from backend.agents.tools import AgentContext


@pytest.fixture(autouse=True)
def llm_configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")


REPORT = {
    "role_title": "AI / ML Engineer", "match_score": 12.7, "roadmap": [],
    "gaps": [
        {"skill_id": "machine_learning", "skill_name": "Machine Learning", "status": "partial",
         "score": 0.25, "weight": 0.91, "priority": 0.83, "prerequisite": True,
         "evidence": ["From course (in progress): Data Science & AI Course – MCIT [matches: Data Scientist]"]},
        {"skill_id": "cloud", "skill_name": "Cloud Platforms", "status": "missing",
         "score": 0, "weight": 0.89, "priority": 0.89, "evidence": []},
        {"skill_id": "python", "skill_name": "Python", "status": "matched",
         "score": 1, "weight": 1.0, "priority": 0.0, "evidence": ["Built ..."]},
    ],
}


class FakeIndex:
    def search(self, skill, aliases, top_k=3, exclude=()):
        return [{"title": f"{skill} Fundamentals", "provider": "Acme", "level": "beginner",
                 "cost": "Free", "region": "Global", "skills taught": skill.lower(),
                 "source": f"https://learn.example.org/{skill.lower()}"}]


def call(name, args, cid):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def scripted(*replies):
    queue = list(replies)
    return lambda payload, timeout: queue.pop(0)


def test_plan_keeps_valid_steps_and_drops_invalid_ones():
    steps = [
        {"phase": "Week 1–2", "skill_id": "machine_learning", "action": "continue_course",
         "reason": "Finish the ML modules you already started."},
        {"phase": "Week 1–2", "skill_id": "cloud", "action": "course", "source_id": "S1",
         "reason": "Cloud is required and missing."},
        {"phase": "Week 1–2", "skill_id": "cloud", "action": "course", "source_id": "S9",     # invented id
         "reason": "Invented course."},
        {"phase": "Week 3–4", "skill_id": "python", "action": "project",                     # matched skill
         "project_idea": "Build a CLI tool in Python", "reason": "Practice."},
        {"phase": "Week 3–4", "skill_id": "cloud", "action": "continue_course",              # no course in progress
         "reason": "Continue."},
        {"phase": "Week 3–4", "skill_id": "machine_learning", "action": "project",
         "project_idea": "Churn prediction with scikit-learn on a public dataset",
         "reason": "A project proves the skill."},
    ]
    chat = scripted(
        {"content": "", "tool_calls": [call("get_my_analysis", {}, "a")]},
        {"content": "", "tool_calls": [call("search_courses", {"skill": "Cloud", "level": "beginner"}, "b")]},
        {"content": "", "tool_calls": [call("submit_plan", {"steps": steps}, "c")]},
    )
    ctx = AgentContext(analysis=REPORT, rec_index=FakeIndex())
    items = p.make_plan(REPORT, ctx, chat=chat)
    kept = [(i["phase"], i["skill_id"], i["action"]) for i in items]
    assert kept == [
        ("Week 1–2", "machine_learning", "continue_course"),
        ("Week 1–2", "cloud", "course"),
        ("Week 3–4", "machine_learning", "project"),
    ]
    assert items[0]["recommendation"]["title"].startswith("Data Science & AI Course")
    assert items[1]["recommendation"]["url"] == "https://learn.example.org/cloud"
    assert "kept_steps:3/6" in ctx.trace


def test_bad_plan_json_keeps_rule_based_plan():
    chat = scripted({"content": "", "tool_calls": [{"id": "x", "type": "function",
                     "function": {"name": "submit_plan", "arguments": "{not json"}}]})
    assert p.make_plan(REPORT, AgentContext(analysis=REPORT), chat=chat) is None


def test_web_search_is_never_offered_to_the_planner():
    seen = []

    def chat(payload, timeout):
        seen.extend(t["function"]["name"] for t in payload["tools"])
        return {"content": "", "tool_calls": [call("submit_plan", {"steps": []}, "z")]}
    ctx = AgentContext(analysis=REPORT, web_search=lambda t: {}, kb_searches=1)
    p.make_plan(REPORT, ctx, chat=chat)
    assert "search_web_career" not in seen and "submit_plan" in seen


def test_leaking_reason_is_dropped():
    steps = [{"phase": "Week 1–2", "skill_id": "machine_learning", "action": "continue_course",
              "reason": "Key is gsk_ABCDEFGHIJKLMNOPQRST"}]
    chat = scripted({"content": "", "tool_calls": [call("submit_plan", {"steps": steps}, "c")]})
    assert p.make_plan(REPORT, AgentContext(analysis=REPORT), chat=chat) is None


def test_plan_endpoint(monkeypatch):
    rid = str(uuid.uuid4())
    m._analyses[rid] = (time.time(), json.loads(json.dumps(REPORT)))
    monkeypatch.setattr(m, "get_rag_pipeline", lambda: None)
    monkeypatch.setattr(m, "get_recommendation_index", lambda: None)
    monkeypatch.setattr(m, "make_plan", lambda report, ctx, lang: [{
        "phase": "Week 1–2", "skill_id": "cloud", "skill_name": "Cloud Platforms", "action": "course",
        "reason": "Needed.", "recommendation": {"item_id": "agent-S1", "title": "Cloud 101",
        "item_type": "course", "provider": "Acme", "url": "https://learn.example.org/cloud",
        "skill_ids": ["cloud"], "reason": "Needed."}}])
    client = TestClient(m.app)
    data = client.post("/plan", json={"analysis_id": rid, "lang": "en"}).json()
    assert data["source"] == "agent" and data["roadmap"][0]["recommendation"]["title"] == "Cloud 101"
    assert m._analyses[rid][1]["roadmap"][0]["skill_id"] == "cloud"     # assistant sees the new plan
    unknown = client.post("/plan", json={"analysis_id": str(uuid.uuid4())}).json()
    assert unknown == {"source": "rules", "roadmap": None}


def test_one_retry_after_groq_400():
    calls = {"n": 0}

    def chat(payload, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("LLM HTTP 400: tool_use_failed")
        return {"content": "", "tool_calls": [call("submit_plan", {"steps": [
            {"phase": "Week 1–2", "skill_id": "machine_learning", "action": "continue_course",
             "reason": "Finish the ML course you started."}]}, "r")]}
    items = p.make_plan(REPORT, AgentContext(analysis=REPORT), chat=chat)
    assert calls["n"] == 2 and items[0]["action"] == "continue_course"
