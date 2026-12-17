from datetime import date

from app.resume.parse import extract_text, parse_resume
from app.schemas.profile import CandidateProfileIn

ENGLISH = """Jane Doe
Senior Python Developer
Berlin, Germany
jane.doe@example.com | +49 30 1234567 | linkedin.com/in/janedoe | github.com/janedoe
https://linkedin.com.evil.example/in/fake

Summary
Backend engineer who builds reliable APIs and data pipelines.

Experience
Senior Python Developer — Acme GmbH
Jan 2020 – Present
Built payment services in Python and PostgreSQL.
Software Engineer at Beta Ltd, 03/2016 - 12/2019
Maintained Django apps.

Education
Technical University of Berlin
MSc Computer Science, 2014 – 2016

Skills
Python, SQL, Docker; Kubernetes • FastAPI | Team leadership

Certifications
AWS Certified Solutions Architect, 2021

Projects
Orbit — open-source job search tool
"""

GERMAN = """Max Mustermann
max@example.de
+49 151 2345678
München, Deutschland

Berufserfahrung
Data Engineer bei Gamma AG
04/2018 – heute
Aufbau von ETL-Strecken mit Apache Airflow.

Ausbildung
Ludwig-Maximilians-Universität München
B.Sc. Informatik 2013 - 2017

Kenntnisse
Python, SQL, Apache Airflow
"""

TWO_COLUMN = """Ana Silva   Product Designer
ana.silva@example.com   +55 11 91234-5678
Skills: Figma, User research, Prototyping
Experience
Product Designer, Delta Inc   2019 - 2023
"""


def test_english_contact_and_links():
    r = parse_resume(ENGLISH)
    assert r.full_name == "Jane Doe"
    assert r.email == "jane.doe@example.com"
    assert r.phone == "+49301234567"
    assert r.links["linkedin"] == "https://linkedin.com/in/janedoe"
    assert r.links["github"] == "https://github.com/janedoe"
    assert r.country == "DE"
    assert r.current_title == "Senior Python Developer"
    assert r.summary.startswith("Backend engineer")


def test_english_experience_and_years():
    r = parse_resume(ENGLISH)
    assert r.experience[0] == {
        "title": "Senior Python Developer",
        "company": "Acme GmbH",
        "location": None,
        "start": "2020-01",
        "end": None,
        "current": True,
        "description": "Built payment services in Python and PostgreSQL.",
    }
    assert r.experience[1]["title"] == "Software Engineer"
    assert r.experience[1]["company"] == "Beta Ltd"
    assert (r.experience[1]["start"], r.experience[1]["end"]) == ("2016-03", "2019-12")
    assert r.years_experience == date.today().year - 2016 - (1 if date.today().month < 3 else 0)


def test_english_education_skills_certs_projects():
    r = parse_resume(ENGLISH)
    assert r.education[0]["institution"] == "Technical University of Berlin"
    assert r.education[0]["degree"] == "MSc Computer Science"
    assert (r.education[0]["start_year"], r.education[0]["end_year"]) == (2014, 2016)
    assert {"Python", "SQL", "Docker", "Kubernetes", "FastAPI", "Team leadership"} <= set(r.skills)
    assert "PostgreSQL" in r.skills  # found in the text, named as in the curated list
    assert r.certifications[0] == {
        "name": "AWS Certified Solutions Architect",
        "issuer": None,
        "year": 2021,
    }
    assert r.projects[0] == {
        "name": "Orbit",
        "description": "open-source job search tool",
        "url": None,
    }


def test_german_headings():
    r = parse_resume(GERMAN)
    assert r.full_name == "Max Mustermann" and r.country == "DE"
    assert r.experience[0]["title"] == "Data Engineer" and r.experience[0]["company"] == "Gamma AG"
    assert r.experience[0]["current"] is True and r.experience[0]["start"] == "2018-04"
    assert r.education[0]["institution"] == "Ludwig-Maximilians-Universität München"
    assert {"Python", "SQL", "Apache Airflow"} <= set(r.skills)


def test_flattened_two_column_layout():
    r = parse_resume(TWO_COLUMN)
    assert r.email == "ana.silva@example.com"
    assert r.phone == "+5511912345678"
    assert {"Figma", "User research", "Prototyping"} <= set(r.skills)
    assert r.experience[0]["company"] == "Delta Inc"
    assert (r.experience[0]["start"], r.experience[0]["end"]) == ("2019-01", "2023-01")


def test_output_fits_the_profile_schema():
    for text in (ENGLISH, GERMAN, TWO_COLUMN):
        r = parse_resume(text)
        CandidateProfileIn.model_validate(r.profile_fields())


def test_empty_and_garbage_text():
    for text in ("", "   \n\n", "x" * 10_000, "\x00\x01 ??? ###"):
        r = parse_resume(text)
        assert r.email is None and r.experience == [] and r.skills == []


def test_extract_text_from_real_files():
    from tests.test_resume_files import docx_bytes

    assert "Python developer" in extract_text(docx_bytes(), "docx")
    from io import BytesIO

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    out = BytesIO()
    writer.write(out)
    assert extract_text(out.getvalue(), "pdf") == ""


NO_HEADINGS = """Priya Raman
priya.raman@example.org
+91 98765 43210
Chennai, India
I lead data teams and like turning messy logistics data into dashboards people use.
2019 to now I am Analytics Lead at Kaveri Freight, where I built the demand forecasting models.
Tools I use daily: Python, SQL, Tableau and Apache Airflow.
"""


def test_sentences_are_not_taken_for_a_job_title():
    r = parse_resume(NO_HEADINGS)
    assert r.full_name == "Priya Raman" and r.country == "IN"
    assert r.current_title is None


def test_short_line_near_the_name_is_the_title():
    r = parse_resume("Priya Raman\nAnalytics Lead\npriya@example.org\nChennai, India\n")
    assert r.current_title == "Analytics Lead"


def test_long_unbroken_text_parses_quickly():
    import time

    for text in ("a" * 200_000, "a." * 100_000, "a@" * 100_000, ("x-" * 50_000) + "@b.c"):
        started = time.perf_counter()
        parse_resume(text)
        assert time.perf_counter() - started < 2, text[:10]
