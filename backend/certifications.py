"""Courses and certifications in a CV used as evidence for skills.

Step 1 (this file): find course / certificate lines in the CV, match each line
to programmes in the curated knowledge base (the same entries used for
recommendations) and take the skills that programme teaches.

    finished course      -> 0.5 (partial: trained, not yet shown in practice)
    course in progress   -> 0.25

A line that matches several programmes equally well (for example "HCIA"
without its track) only gives the skills that ALL of them teach, so an
unclear line gives little or nothing instead of a guess.

Lines that match nothing are counted in data/unknown_courses.json so they can
be added to the knowledge base later. (A web search fallback is planned.)
"""
import json
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from backend.rag.recommendation_index import CURATED_DIR, ROOT, parse_entries

FINISHED_SCORE = 0.5
IN_PROGRESS_SCORE = 0.25
MIN_COVERAGE = 0.6     # share of a programme name's words that must be in the CV line
MIN_WORDS = 2          # and at least this many of its words
MIN_MATCH = 0.5        # minimum match score (see _match_score)
TIE_MARGIN = 0.1       # programmes this close to the best match count as equally likely
UNKNOWN_FILE = ROOT / "data" / "unknown_courses.json"

COURSE_LINE = re.compile(
    r"\b(course|courses|certified|certification|certificate|training|diploma|"
    r"bootcamp|nanodegree|scholarship|track|programme|program|initiative|"
    r"hcia|hcip|hcie|ccna|ccnp|ccst|comptia|aws certified|azure|istqb|depi|"
    r"\bnti\b|\biti\b|udacity|coursera)\b",
    re.IGNORECASE,
)
IN_PROGRESS = re.compile(
    r"\b(in progress|ongoing|on-going|present|current|currently|till now|"
    r"to date|expected|still studying|not completed)\b",
    re.IGNORECASE,
)
SECTION_OR_ITEM = re.compile(r"^\s*(\d+[-.)]|[-*•▪●])\s*")

# Words that say nothing about which programme it is.
STOP_WORDS = {
    "a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "the", "to",
    "with", "course", "courses", "training", "program", "programme", "track",
    "diploma", "bootcamp", "scholarship", "progress", "present", "started",
    "duration", "round", "level", "version", "online", "egypt", "mcit",
}
# Abbreviations written out in CVs.
EXPANSIONS = {
    "mcit": "ministry communications information technology",
    "depi": "digital egypt pioneers initiative",
    "nti": "national telecommunication institute",
    "iti": "information technology institute",
}


SUFFIXES = ("ification", "ified", "tist", "ment", "tion", "ing", "ers", "er", "ce", "s")


def _stem(word: str) -> str:
    """Strip common endings: science/scientist -> scien, certified/certification -> cert,
    engineer/engineering -> engine, designer/design -> design."""
    changed = True
    while changed and len(word) > 4:
        changed = False
        for suffix in SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                changed = True
                break
    return word


def words(text: str) -> set[str]:
    raw = re.findall(r"[a-z0-9+#]+", text.lower())
    expanded = []
    for w in raw:
        expanded.append(w)
        expanded.extend(EXPANSIONS.get(w, "").split())
    return {_stem(w) for w in expanded if w not in STOP_WORDS and not w.isdigit()}


@dataclass
class CourseLine:
    text: str
    in_progress: bool


@dataclass
class CourseMatch:
    line: CourseLine
    programmes: list[str] = field(default_factory=list)   # titles of the matched entries
    skills: list[str] = field(default_factory=list)       # skills taught by all of them

    @property
    def score(self) -> float:
        return IN_PROGRESS_SCORE if self.line.in_progress else FINISHED_SCORE


def find_course_lines(text: str) -> list[CourseLine]:
    """Course / certificate lines of a CV, joined with a wrapped second line."""
    lines = [l.strip() for l in text.splitlines()]
    found = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line or not COURSE_LINE.search(line):
            i += 1
            continue
        block = [line]
        j = i + 1
        # Keep reading the item's next lines (wrapped title, dates) until the next item.
        while j < len(lines) and len(block) < 3:
            nxt = lines[j]
            if not nxt or SECTION_OR_ITEM.match(nxt) or COURSE_LINE.search(nxt):
                break
            block.append(nxt)
            j += 1
        name = SECTION_OR_ITEM.sub("", line)
        if len(words(name)) < 2 and not re.search(r"[A-Z]{3,}", name):
            i = j            # a heading such as "Training" or "Courses"
            continue
        # A wrapped title continues with a lower-case word or a short phrase without dates.
        if len(block) > 1 and not re.search(r"\d|:", block[1]) and len(block[1]) <= 60:
            name = f"{name} {block[1]}"
        found.append(CourseLine(text=name.strip(), in_progress=bool(IN_PROGRESS.search(" ".join(block)))))
        i = j
    return found


@lru_cache(maxsize=1)
def _catalog() -> tuple:
    """(entry, list of name word-sets) for every curated entry."""
    items = []
    for path in sorted(CURATED_DIR.rglob("*.md")):
        for entry in parse_entries(path.read_text(encoding="utf-8"), str(path)):
            names = [entry["title"]] + [
                a.strip() for a in entry.get("also known as", "").split(";") if a.strip()
            ]
            name_words = [w for w in (words(n) for n in names) if w]
            items.append((entry, name_words))
    return tuple(items)


# Words that name who gives a programme, not what it teaches. A line that shares
# only these with a programme name (e.g. "ICDL - Ministry of Communications" and
# "GRC - MCIT") is not a match.
PROVIDER_WORDS = words(
    "ministry communications information technology egypt egyptian digital pioneers "
    "initiative national telecommunication institute itida mahara tech academy "
    "university huawei microsoft amazon google ibm cisco coursera udacity edx"
)


def _match_score(line_words: set[str], name_words: set[str]) -> float:
    """How well a programme name matches a CV line (0-1).

    recall    = share of the name's words found in the line (must be >= MIN_COVERAGE)
    precision = share of the line's words explained by the name
    score     = F2, which weighs recall more, because CV lines also hold
                dates, places and providers.
    """
    common = line_words & name_words
    if not common or len(common) < min(MIN_WORDS, len(name_words)):
        return 0.0
    if not common - PROVIDER_WORDS:
        return 0.0              # only the provider's name is shared
    recall = len(common) / len(name_words)
    if recall < MIN_COVERAGE:
        return 0.0
    precision = len(common) / len(line_words)
    return 5 * precision * recall / (4 * precision + recall)


def match_line(line: CourseLine, catalog=None) -> CourseMatch:
    catalog = catalog if catalog is not None else _catalog()
    line_words = words(line.text)
    scored = []
    for entry, name_sets in catalog:
        best = max((_match_score(line_words, n) for n in name_sets), default=0.0)
        if best >= MIN_MATCH:
            scored.append((best, entry))
    if not scored:
        return CourseMatch(line=line)

    top = max(s for s, _ in scored)
    tied = [e for s, e in scored if s >= top - TIE_MARGIN]
    taught = [
        {t.strip().lower() for t in e.get("skills taught", "").split(",") if t.strip()}
        for e in tied
    ]
    common = set.intersection(*taught) if taught else set()
    return CourseMatch(
        line=line,
        programmes=sorted({e["title"] for e in tied}),
        skills=sorted(common),
    )


def course_matches(text: str, catalog=None) -> list[CourseMatch]:
    return [match_line(line, catalog) for line in find_course_lines(text)]


def record_unknown(matches: list[CourseMatch]) -> None:
    """Count course lines that matched no programme, to add them to the knowledge base."""
    unknown = [m.line.text for m in matches if not m.programmes]
    if not unknown or "PYTEST_CURRENT_TEST" in os.environ:   # tests must not fill the log
        return
    try:
        counts = json.loads(UNKNOWN_FILE.read_text(encoding="utf-8")) if UNKNOWN_FILE.exists() else {}
        for name in unknown:
            counts[name] = counts.get(name, 0) + 1
        UNKNOWN_FILE.write_text(json.dumps(counts, ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        pass   # never break an analysis because of this log
