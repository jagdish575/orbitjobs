from sqlalchemy import select

from app.models import Job, JobSkill, Skill
from app.resume.skills import SKILLS_VERSION, canonical_slug, skills_for_text, tag_job
from tests.factories import make_job
from tests.test_pipeline import Feed, greenhouse_payload, run


def tags(text, title=""):
    return set(skills_for_text(title, text))


def test_finds_common_stack():
    assert tags("Senior Python engineer with Django, PostgreSQL and Kubernetes") >= {
        "python",
        "django",
        "postgresql",
        "kubernetes",
    }


def test_ambiguous_names_need_unambiguous_forms():
    assert "go" not in tags("Let's go to the office and Go over the plan")
    assert "go" in tags("Golang developer")
    assert "r" not in tags("R&D team in room R")
    assert "r" in tags("R programming for statistics")
    assert {"c", "c++"} <= tags("C/C++ firmware, C language experience")
    assert "spring" not in tags("Start in spring")
    assert "spring" in tags("Java with Spring Boot")


def test_case_sensitive_entries_skip_ordinary_words():
    assert "react" not in tags("You react quickly to incidents")
    assert "react" in tags("We use React and Node.js")
    assert "node.js" in tags("We use React and Node.js")
    assert "microsoft-excel" not in tags("You excel at communication")
    assert "microsoft-excel" in tags("Advanced Excel and Power BI")


def test_word_boundaries():
    assert "java" not in tags("JavaScript only")
    assert "javascript" in tags("JavaScript only")
    assert "c#" in tags("Experience with C# and .NET")
    assert ".net" in tags("Experience with C# and .NET")


def test_canonical_slug_maps_aliases():
    assert canonical_slug("React.js") == "react"
    assert canonical_slug("python") == "python"
    assert canonical_slug("Golang") == "go"
    assert canonical_slug("Excelente actitud") is None


def test_tag_job_uses_curated_list_only(db):
    db.add(Skill(name="Excelente actitud", slug="excelente-actitud"))
    db.flush()
    job = make_job(db, title="Backend Engineer", description="Python, FastAPI. Excelente actitud.")
    tag_job(db, job)
    db.flush()
    slugs = set(
        db.scalars(
            select(Skill.slug)
            .join(JobSkill, JobSkill.skill_id == Skill.id)
            .where(JobSkill.job_id == job.id)
        )
    )
    assert slugs == {"python", "fastapi"}
    assert job.skills_version == SKILLS_VERSION


def test_pipeline_tags_new_jobs(db):
    from app.models import JobSource

    db.add(
        JobSource(kind="greenhouse", identifier="skills", company_name="Pipeline Co", enabled=True)
    )
    db.flush()
    payload = greenhouse_payload(1)
    payload["jobs"][0]["content"] += " Requirements: TypeScript and GraphQL."
    run(db, Feed(payload))
    job = db.scalar(select(Job))
    names = {js.skill.slug for js in job.skills}
    assert {"typescript", "graphql"} <= names and job.skills_version == SKILLS_VERSION


def test_backfill_retags_old_version(db):
    from workers import tasks
    from workers.celery_app import celery_app

    job = make_job(db, description="Rust and WebAssembly", skills_version=0)
    celery_app.conf.task_always_eager = True
    try:
        from contextlib import contextmanager

        from workers import runtime

        @contextmanager
        def session():
            yield db

        original = runtime.get_session
        runtime.get_session = session
        try:
            assert tasks.tag_job_skills_task.delay().get() >= 1
        finally:
            runtime.get_session = original
    finally:
        celery_app.conf.task_always_eager = False
    db.refresh(job)
    assert job.skills_version == SKILLS_VERSION
    assert {js.skill.slug for js in job.skills} >= {"rust", "webassembly"}


def test_no_single_letter_aliases():
    from app.resume.skills import curated

    assert not [(e["name"], a) for e in curated() for a in e["aliases"] if len(a) < 2]
    assert "blender" not in tags("Read about our recent Series C Fundraise")


def test_company_boilerplate_is_not_a_requirement(db):
    from app.resume.skills import retag_stale
    from tests.factories import make_company

    acme = make_company(db, name="Boiler Co")
    footer = (
        "We use AI to support our recruiting efforts. "
        "We sit at the intersection of robotics, machine learning, and design."
    )
    jobs = [
        make_job(
            db,
            acme,
            title="Backend Engineer",
            description=f"You will write Go services in Golang. {footer}",
        ),
        make_job(
            db, acme, title="Data Analyst", description=f"You will use SQL and Tableau. {footer}"
        ),
        make_job(db, acme, title="Designer", description=f"You will work in Figma. {footer}"),
    ]
    assert retag_stale(db) == 3
    got = {j.title: {js.skill.slug for js in j.skills} for j in jobs}
    assert got["Backend Engineer"] == {"go"}
    assert got["Data Analyst"] == {"sql", "tableau"}
    assert got["Designer"] == {"figma"}


def test_lone_job_keeps_all_its_text(db):
    from app.resume.skills import retag_stale

    job = make_job(db, title="ML Engineer", description="Machine learning with PyTorch.")
    retag_stale(db)
    assert {js.skill.slug for js in job.skills} == {"machine-learning", "pytorch"}


def test_bulleted_boilerplate_is_recognised(db):
    from app.resume.skills import retag_stale
    from tests.factories import make_company

    acme = make_company(db, name="Bullet Co")
    legal = "• Compliance with all applicable laws and company policies"
    jobs = [
        make_job(db, acme, title=t, description=f"• Uses {s} daily {legal}")
        for t, s in (("A", "Python"), ("B", "Kotlin"), ("C", "Figma"))
    ]
    retag_stale(db)
    assert all("compliance" not in {js.skill.slug for js in j.skills} for j in jobs)


def test_long_text_is_fast():
    import time

    text = ("Senior engineer with Python, Kubernetes and PostgreSQL experience. " * 3000)[:200_000]
    started = time.perf_counter()
    found = skills_for_text("", text)
    assert time.perf_counter() - started < 0.8
    assert {"python", "kubernetes", "postgresql"} <= set(found)
