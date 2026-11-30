from backend.role_sources import build_roles as br


def tech(title, pct):
    return {"title": title, "percentage": pct}


def test_share_combines_tools_of_one_skill():
    shares = br.skill_shares([tech("MySQL", 10), tech("PostgreSQL", 20), tech("Python", 0)])
    share, tools = shares["databases"]
    # 1 - (0.9 * 0.8) = 0.28
    assert share == 0.28
    assert tools == ["MySQL 10%", "PostgreSQL 20%"]
    assert "python" not in shares  # 0% is ignored


def test_build_role_weights_core_and_filters():
    texts = ["python course", "sql databases course", "kubernetes docker course"]
    skills, notes = br.build_role(
        "data_analyst",
        [tech("Python", 40), tech("Structured query language SQL", 20),
         tech("Docker", 3), tech("Figma", 30)],
        texts,
    )
    ids = [s["skill_id"] for s in skills]
    assert ids == ["python", "sql"]            # Docker 3% is below MIN_SHARE
    assert skills[0]["weight"] == 1.0
    # score: python 1.0, sql 0.3 + 0.7 * 0.2 / 0.4 = 0.65 -> weight 0.3 + 0.7 * 0.65
    assert abs(skills[1]["weight"] - (0.3 + 0.7 * 0.65)) <= 0.006
    assert [s["prerequisite"] for s in skills] == [True, True]
    assert any("ui_design" in n and "no course" in n for n in notes)


def test_manual_core_and_exclude():
    texts = ["android kotlin course", "react course", "python course"]
    skills, _ = br.build_role(
        "mobile_developer", [tech("Python", 30), tech("React", 50)], texts
    )
    assert skills[0]["skill_id"] == "mobile_development"
    assert skills[0]["sources"] == ["manual"] and skills[0]["weight"] == 1.0
    assert "frontend_development" not in [s["skill_id"] for s in skills]


def test_every_tool_belongs_to_one_skill():
    seen = {}
    for skill_id, skill in br.SKILLS.items():
        for tool in skill["tools"]:
            assert tool not in seen, f"{tool} in {seen.get(tool)} and {skill_id}"
            seen[tool] = skill_id
    for role_id, core in br.MANUAL_CORE.items():
        assert all(c in br.SKILLS for c in core)


def esco(essential=(), optional=()):
    return {"essential": [{"title": t} for t in essential],
            "optional": [{"title": t} for t in optional]}


def test_esco_adds_concept_skill_and_agreement_ranks_first():
    texts = ["backup and disaster recovery course", "linux course", "sql course"]
    skills, notes = br.build_role(
        "sysadmin",
        [tech("Linux", 30), tech("Structured query language SQL", 30)],
        texts,
        esco(essential=["perform backups", "implement ICT recovery system",
                        "query languages", "statistics"]),
    )
    by_id = {s["skill_id"]: s for s in skills}
    assert "backup" in by_id and by_id["backup"]["sources"] == ["esco"]
    # SQL: O*NET and only one ESCO skill -> ESCO is evidence only
    assert by_id["sql"]["sources"] == ["onet", "esco (evidence only)"]
    assert by_id["sql"]["weight"] == by_id["linux"]["weight"]
    # one essential ESCO skill alone does not add a skill
    assert "statistics" not in by_id
    assert any("statistics" in n for n in notes)


def test_weak_esco_role_never_adds_skills():
    texts = ["python course", "database course mysql"]
    skills, _ = br.build_role(
        "ai_ml", [tech("Python", 50)], texts,
        esco(essential=["manage database", "database", "design database scheme"]),
    )
    assert [s["skill_id"] for s in skills] == ["python"]


def test_esco_map_points_to_known_skills():
    assert set(br.ESCO_MAP.values()) <= set(br.SKILLS)
