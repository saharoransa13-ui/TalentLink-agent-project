import json
from pathlib import Path
from typing import List
from backend.rag.recommendation_index import entry_key, item_type_for, region_label
from backend.schemas import Recommendation, RoadmapItem, SkillGap

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog.json"
MAX_PER_SKILL = 3


def load_catalog():
    with CATALOG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def aliases_by_skill_from_role(role) -> dict:
    """Map skill_id to its display name and aliases, taken from roles.json."""
    return {s.skill_id: [s.name, *s.aliases] for s in role.skills}


def _rag_recommendations(gap: SkillGap, index, aliases, exclude) -> List[Recommendation]:
    try:
        entries = index.search(gap.skill_name, aliases, top_k=MAX_PER_SKILL, exclude=exclude)
    except Exception as exc:
        # If the index or the embedding model fails, use catalog.json instead of failing the analysis.
        print(f"Recommendation index search failed: {type(exc).__name__}: {exc}")
        return []
    recs = []
    for entry in entries:
        recs.append(Recommendation(
            item_id=entry_key(entry),
            title=entry["title"],
            item_type=item_type_for(entry.get("type", "")),
            provider=entry.get("provider", ""),
            url=entry["source"],
            skill_ids=[gap.skill_id],
            level=entry.get("level", "all"),
            duration="",
            cost=entry.get("cost", ""),
            region=region_label(entry.get("region", "")),
            origin="rag",
            reason=f"Targets the {gap.skill_name} gap (priority {gap.priority:.2f}) and is listed in the curated knowledge base.",
        ))
    return recs


def _catalog_recommendations(gap: SkillGap, catalog, exclude) -> List[Recommendation]:
    candidates = [
        item for item in catalog
        if gap.skill_id in item.get("skill_ids", []) and item["item_id"] not in exclude
    ]
    return [Recommendation(
        item_id=item["item_id"], title=item["title"], item_type=item["item_type"],
        provider=item["provider"], url=item["url"], skill_ids=item["skill_ids"],
        level=item.get("level", "all"), duration=item.get("duration", ""),
        origin="catalog",
        reason=f"Targets the {gap.skill_name} gap (priority {gap.priority:.2f}) and is present in the curated catalog.",
    ) for item in candidates[:MAX_PER_SKILL]]


def recommend(gaps: List[SkillGap], index=None, aliases_by_skill=None):
    catalog = load_catalog()
    aliases_by_skill = aliases_by_skill or {}
    seen = set()
    per_gap = []   # (gap, its recommendations)

    # Most important gaps first.
    for gap in sorted(gaps, key=lambda g: g.priority, reverse=True):
        if gap.score >= 1:
            continue
        aliases = aliases_by_skill.get(gap.skill_id, [])
        # Curated knowledge base first; catalog.json only when it finds nothing for this gap.
        candidates = _rag_recommendations(gap, index, aliases, seen) if index is not None else []
        if not candidates:
            candidates = _catalog_recommendations(gap, catalog, seen)
        picked = []
        for rec in candidates:
            if rec.item_id in seen:
                continue
            seen.add(rec.item_id)
            picked.append(rec)
        if picked:
            per_gap.append((gap, picked))

    # Every gap keeps all its recommendations (up to 3).
    recs = [rec for _, picked in per_gap for rec in picked]

    # Learning plan: one step per gap (its best resource), up to 6 gaps.
    roadmap = []
    for i, (gap, picked) in enumerate(per_gap[:6]):
        phase = "Week 1–2" if i < 2 else ("Week 3–4" if i < 4 else "Week 5–6")
        roadmap.append(RoadmapItem(
            phase=phase, skill_id=gap.skill_id, skill_name=gap.skill_name,
            recommendation=picked[0], reason=picked[0].reason,
        ))
    return recs, roadmap