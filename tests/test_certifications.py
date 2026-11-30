from backend import certifications as c
from backend.schemas import CandidateProfile, JobProfile, RoleSkill
from backend.skill_engine import calculate_gaps


def entry(title, aka, taught):
    return {"title": title, "also known as": aka, "skills taught": taught}


def catalog(*entries):
    items = []
    for e in entries:
        names = [e["title"]] + [a.strip() for a in e["also known as"].split(";") if a.strip()]
        items.append((e, [c.words(n) for n in names]))
    return items


CATALOG = catalog(
    entry("Data Scientist", "DEPI Data Scientist; Data Scientist - MCIT", "python, sql, machine learning"),
    entry("Microsoft Data Engineer", "Microsoft Data Engineer - MCIT", "sql, etl, azure"),
    entry("HCIA-AI", "Huawei Certified ICT Associate-AI", "machine learning, deep learning"),
    entry("HCIA-Datacom", "Huawei Certified ICT Associate-Datacom", "networking, routing switching"),
    entry("Datacamp", "DataCamp", "python"),
)

CV = """Courses
6- Data Science & AI Course (In Progress) – Ministry of Communications and
Information Technology
Duration: [01/07/2025] – Present
7- Huawei Certified ICT Associate (HCIA) – Huawei & Ministry of
Communications
Started on: [5/08/2025] – [23/8/2025]
8- HCIA-Datacom - Huawei
"""


def test_finds_course_lines_status_and_wrapped_title():
    lines = c.find_course_lines(CV)
    assert [l.in_progress for l in lines] == [True, False, False]   # heading skipped
    assert lines[0].text.endswith("Information Technology")


def test_matches_programme_and_its_skills():
    m = c.match_line(c.find_course_lines(CV)[0], CATALOG)
    assert m.programmes == ["Data Scientist"]
    assert "machine learning" in m.skills
    assert m.score == c.IN_PROGRESS_SCORE


def test_unclear_line_gives_only_shared_skills():
    m = c.match_line(c.find_course_lines(CV)[1], CATALOG)     # HCIA without its track
    assert m.programmes == ["HCIA-AI", "HCIA-Datacom"]
    assert m.skills == []


def test_exact_track_and_no_false_stem_match():
    m = c.match_line(c.find_course_lines(CV)[2], CATALOG)     # HCIA-Datacom, not Datacamp
    assert m.programmes == ["HCIA-Datacom"]
    assert m.score == c.FINISHED_SCORE


def test_course_raises_missing_skill_to_partial():
    role = JobProfile(role_id="r", title="R", skills=[
        RoleSkill(skill_id="machine_learning", name="Machine Learning", weight=1.0,
                  aliases=["machine learning"], prerequisite=True),
        RoleSkill(skill_id="statistics", name="Statistics", weight=0.5, aliases=["statistics"]),
    ])
    matches = c.course_matches(CV, CATALOG)
    score, gaps = calculate_gaps(CandidateProfile(), role, course_matches=matches)
    ml = next(g for g in gaps if g.skill_id == "machine_learning")
    assert ml.status == "partial" and ml.score == c.IN_PROGRESS_SCORE
    assert ml.evidence[0].startswith("From course (in progress): Data Science & AI Course")
    stats = next(g for g in gaps if g.skill_id == "statistics")
    assert stats.status == "missing"


def test_provider_name_alone_is_not_a_match():
    cat = catalog(entry("Governance and Risk Management", "GRC - MCIT", "risk management"))
    line = c.CourseLine("ICDL Certification - Ministry of Communications and Information Technology", False)
    assert c.match_line(line, cat).programmes == []
