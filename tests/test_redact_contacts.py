from backend.agents.guard import redact_contacts


def test_contacts_are_removed():
    cv = "Mariam Adel | mariam.adel@example.com | +20 100 000 0001 | 01012345678 | ID 29901011234567"
    out = redact_contacts(cv)
    assert "example.com" not in out and "0001" not in out and "01012345678" not in out
    assert "29901011234567" not in out
    assert out.count("[phone]") == 2 and "[email]" in out and "[id-number]" in out
    assert "Mariam Adel" in out


def test_dates_and_course_codes_stay():
    cv = "ITI 9-month 2023-2024, 120 hours | Jul 2025 - Dec 2025 | PL-300 | 7,000 records | Cairo University, 2024"
    assert redact_contacts(cv) == cv
