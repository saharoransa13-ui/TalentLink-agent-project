"""Recommendations taken from the curated knowledge base (kept separate from chat answers)."""
import json
import os
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CURATED_DIR = ROOT / "data" / "knowledge_base" / "curated"
CACHE_PATH = ROOT / "data" / "recommendation_index.npz"

MIN_SCORE = 0.35     # below this an entry is not a match (tune after testing)
SKILL_BONUS = 0.10   # added when the skill or an alias is listed under "Skills taught"

LINE = re.compile(r"^- ([^:]+): (.*)$")


def parse_entries(md_text: str, source: str) -> list[dict]:
    """Split a curated Markdown file into one dict per '## ' entry (entries without a source link are skipped)."""
    blocks = []
    current = None
    for raw in md_text.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            if current is not None:
                blocks.append(current)
            current = {"title": line[3:].strip(), "source_file": source}
            continue
        if current is None:
            continue
        m = LINE.match(line)
        if m:
            current[m.group(1).strip().lower()] = m.group(2).strip()
    if current is not None:
        blocks.append(current)

    entries = []
    for entry in blocks:
        url = re.match(r"\S+", entry.get("source", ""))
        if not url:
            continue                       # no official link: not used for recommendations
        entry["source"] = url.group(0)     # drop the "(checked ...)" note
        entries.append(entry)
    return entries


def item_type_for(type_text: str) -> str:
    t = type_text.lower()
    if "certif" in t:
        return "certification"
    if "programme" in t or "program" in t or "bootcamp" in t:
        return "program"
    if "tutorial" in t or "documentation" in t or "guide" in t:
        return "tutorial"
    return "course"


def region_label(region_text: str) -> str:
    return "Egypt" if "egypt" in region_text.lower() else "Global"


def entry_key(entry: dict) -> str:
    return f"{entry['source_file']}|{entry['title']}"


def _embedding_text(entry: dict) -> str:
    return f"{entry['title']}. Skills: {entry.get('skills taught', '')}. Covers: {entry.get('what it covers', '')}"


def _normalize(matrix):
    matrix = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


class RecommendationIndex:
    def __init__(self, entries: list[dict], vectors, embedder):
        self.entries = entries
        self.vectors = vectors          # normalized, one row per entry
        self.embedder = embedder

    def search(self, skill_name: str, aliases: list[str], top_k: int = 3, exclude=()) -> list[dict]:
        if not self.entries:
            return []
        names = [n.lower().strip() for n in [skill_name, *aliases] if n and n.strip()]
        query = f"Course or certification to learn {skill_name}: {', '.join(aliases)}"
        query_vec = _normalize(self.embedder.encode([query]))[0]
        scores = self.vectors @ query_vec          # cosine similarity
        for i, entry in enumerate(self.entries):
            taught = entry.get("skills taught", "").lower()
            if any(re.search(rf"\b{re.escape(n)}\b", taught) for n in names):
                scores[i] += SKILL_BONUS
        picks = []
        for i in np.argsort(-scores):
            if scores[i] < MIN_SCORE:
                break
            entry = self.entries[i]
            if entry_key(entry) in exclude:
                continue
            picks.append(entry)
            if len(picks) == top_k:
                break
        return picks


def _load_entries() -> list[dict]:
    entries = []
    for path in sorted(CURATED_DIR.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        entries.extend(parse_entries(text, str(path.relative_to(ROOT))))
    return entries


def _fingerprint() -> dict:
    files = sorted(CURATED_DIR.rglob("*.md"))
    return {
        "files": len(files),
        "latest_mtime": max((f.stat().st_mtime for f in files), default=0),
        "model": os.getenv("EMBEDDING_MODEL", ""),
    }


def load_or_build_index(embedder) -> RecommendationIndex:
    """Load the cached index; rebuild only when curated files or the embedding model change."""
    fingerprint = _fingerprint()
    if CACHE_PATH.exists():
        data = np.load(CACHE_PATH)
        if json.loads(str(data["fingerprint"])) == fingerprint:
            entries = json.loads(str(data["entries"]))
            return RecommendationIndex(entries, data["vectors"], embedder)

    entries = _load_entries()
    if entries:
        vectors = _normalize(embedder.encode([_embedding_text(e) for e in entries]))
    else:
        vectors = np.zeros((0, 1), dtype=np.float32)

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        CACHE_PATH,
        vectors=vectors,
        entries=np.array(json.dumps(entries, ensure_ascii=False)),
        fingerprint=np.array(json.dumps(fingerprint)),
    )
    return RecommendationIndex(entries, vectors, embedder)