import json
import os
from pathlib import Path

import pytest

from backend.rag.recommendation_index import parse_entries
from backend.recommender import aliases_by_skill_from_role, recommend
from backend.schemas import JobProfile, SkillGap

SAMPLE = """# Learning Resources

## FastAPI – Tutorial - User Guide
- Type: official documentation / tutorial
- Provider: FastAPI project
- Cost: Free
- Skills taught: python, fastapi, rest api
- Source: https://fastapi.tiangolo.com/tutorial/ (checked 2026-11-10)

## Entry without a link
- Provider: Someone
"""


def test_parse_entries_reads_fields_and_skips_entries_without_link():
    entries = parse_entries(SAMPLE, "x.md")
    assert len(entries) == 1
    e = entries[0]
    assert e["title"].startswith("FastAPI")
    assert e["cost"] == "Free"
    assert e["skills taught"] == "python, fastapi, rest api"
    assert e["source"] == "https://fastapi.tiangolo.com/tutorial/"


@pytest.mark.skipif(os.getenv("RUN_INDEX_TEST") != "1", reason="loads the embedding model; set RUN_INDEX_TEST=1")
def test_every_role_skill_has_at_least_one_recommendation(tmp_path):
    from backend.rag.pipeline import RAGPipeline
    from backend.rag.recommendation_index import load_or_build_index

    roles = json.loads(Path("data/roles.json").read_text(encoding="utf-8"))
    pipeline = RAGPipeline(persist_directory=tmp_path, collection_name="index_test")
    index = load_or_build_index(pipeline.embedder)

    for raw in roles:
        role = JobProfile.model_validate(raw)
        aliases = aliases_by_skill_from_role(role)
        for skill in role.skills:
            gap = SkillGap(skill_id=skill.skill_id, skill_name=skill.name, weight=skill.weight,
                           status="missing", score=0, priority=skill.weight)
            recs, _ = recommend([gap], index=index, aliases_by_skill=aliases)
            assert recs, f"{role.role_id}: no recommendation for {skill.skill_id}"