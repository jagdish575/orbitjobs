from dataclasses import replace

from app.services.matching import NOT_A_PREDICTION, ProfileView, score_job
from tests.factories import make_job
from tests.helpers import verified_user

JOB_SKILLS = ["Python", "SQL", "Docker", "Kubernetes", "FastAPI", "Redis", "Go", "Terraform"]
BASE = ProfileView(
    skills=frozenset({"python", "sql", "docker", "kubernetes", "fastapi", "redis"}),
    titles=("Python Developer",),
    years=5,
    country="DE",
    city="Berlin",
    preferred_countries=(),
    workplace_types=(),
    employment_types=(),
    salary_min=None,
    salary_currency=None,
    salary_period=None,
)


def job(db, **kw):
    defaults = dict(
        title="Python Developer",
        skills=JOB_SKILLS,
        experience_min=3,
        experience_max=6,
        workplace_type="remote",
        country="DE",
        city=None,
    )
    defaults.update(kw)
    return make_job(db, **defaults)


def factor(result, name):
    return next(f for f in result.factors if f.name == name)


def test_weighted_score_with_explanations(db):
    result = score_job(BASE, job(db))
    # skills 6/8 × 40 + title 20 + experience 15 + location 15 = 80 of 90 → 89%
    assert result.percent == 89
    assert {f.name for f in result.factors} == {"skills", "title", "experience", "location"}
    assert factor(result, "skills").score == 0.75
    assert set(result.missing_skills) == {"Go", "Terraform"}
    assert "Python" in result.matching_skills


def test_empty_profile_and_single_factor_give_no_score(db):
    empty = ProfileView.empty()
    assert score_job(empty, job(db)) is None
    title_only = replace(empty, titles=("Python Developer",))
    assert score_job(title_only, job(db)) is None


def test_location_rules(db):
    remote_anywhere = score_job(BASE, job(db, country=None))
    assert factor(remote_anywhere, "location").score == 1
    onsite_abroad = score_job(BASE, job(db, workplace_type="onsite", country="US", city="Austin"))
    assert factor(onsite_abroad, "location").score == 0
    same_city = score_job(BASE, job(db, workplace_type="onsite", city="Berlin"))
    assert factor(same_city, "location").score == 1
    same_country = score_job(BASE, job(db, workplace_type="hybrid", city="Munich"))
    assert factor(same_country, "location").score == 0.75
    remote_elsewhere = score_job(BASE, job(db, country="US"))
    assert factor(remote_elsewhere, "location").score == 0.25
    preferred = replace(BASE, preferred_countries=("US",))
    assert factor(score_job(preferred, job(db, country="US")), "location").score == 1


def test_workplace_mismatch_halves_location(db):
    wants_onsite = replace(BASE, workplace_types=("onsite",))
    assert factor(score_job(wants_onsite, job(db)), "location").score == 0.5


def test_employment_and_salary_only_with_data(db):
    assert "employment" not in {f.name for f in score_job(BASE, job(db)).factors}
    wants_contract = replace(BASE, employment_types=("contract",))
    assert (
        factor(score_job(wants_contract, job(db, employment_type="full_time")), "employment").score
        == 0
    )
    paid = replace(BASE, salary_min=60000, salary_currency="EUR", salary_period="year")
    ok = score_job(
        paid,
        job(db, salary_min=55000, salary_max=70000, salary_currency="EUR", salary_period="year"),
    )
    assert factor(ok, "salary").score == 1
    other_currency = score_job(
        paid,
        job(db, salary_min=55000, salary_max=70000, salary_currency="USD", salary_period="year"),
    )
    assert "salary" not in {f.name for f in other_currency.factors}


def test_experience_falls_off_by_year(db):
    junior = replace(BASE, years=1)
    assert factor(score_job(junior, job(db)), "experience").score == 0.5
    veteran = replace(BASE, years=12)
    assert factor(score_job(veteran, job(db)), "experience").score == 0


def test_missing_skills_capped_at_eight(db):
    many = [f"Skill{i}" for i in range(12)]
    result = score_job(
        replace(BASE, skills=frozenset({"python"})), job(db, skills=["Python", *many])
    )
    assert len(result.missing_skills) == 8


def test_candidate_aliases_match_curated_job_skills(db):
    view = replace(BASE, skills=frozenset(ProfileView.skill_slugs(["React.js", "Golang"])))
    result = score_job(view, job(db, skills=["React", "Go"]))
    assert factor(result, "skills").score == 1


def test_copy_is_exact():
    assert NOT_A_PREDICTION == (
        "This compares your profile with the job's text; it is not a prediction of being hired."
    )


# -- API ------------------------------------------------------------------------------------


def profile(client, **fields):
    body = {
        "current_title": "Python Developer",
        "skills": ["Python", "SQL"],
        "years_experience": 4,
        "country": "DE",
    }
    body.update(fields)
    assert client.put("/api/candidate/profile", json=body).status_code == 200


def test_match_endpoint(client, outbox, db):
    j = job(db)
    verified_user(client, outbox)
    empty = client.get(f"/api/jobs/{j.slug}/match").json()
    assert empty == {"available": False, "hint": "add_skills_title"}
    profile(client)
    body = client.get(f"/api/jobs/{j.slug}/match").json()
    assert body["available"] is True and 0 < body["percent"] <= 100
    assert body["note"] == NOT_A_PREDICTION
    assert "Go" in body["missing_skills"]


def test_match_requires_candidate(client, outbox, db):
    j = job(db)
    assert client.get(f"/api/jobs/{j.slug}/match").status_code == 401
    verified_user(client, outbox, email="boss@example.com", role="employer")
    assert client.get(f"/api/jobs/{j.slug}/match").status_code == 403


def test_batch_matches(client, outbox, db):
    a, b = (
        job(db),
        job(db, title="Nurse", skills=["Nursing"], experience_min=None, experience_max=None),
    )
    verified_user(client, outbox)
    profile(client)
    got = client.post("/api/candidate/matches", json={"slugs": [a.slug, b.slug, "missing"]}).json()
    assert isinstance(got[a.slug], int) and got["missing"] is None
    too_many = client.post("/api/candidate/matches", json={"slugs": [f"s{i}" for i in range(51)]})
    assert too_many.status_code == 422


def test_recommended_lists_good_open_recent_matches(client, outbox, db):
    good = job(db)
    job(db, status="expired")
    job(db, title="Nurse", skills=["Nursing"], workplace_type="onsite", country="US", city="Austin")
    job(db, days_ago=45)
    verified_user(client, outbox)
    profile(client, skills=JOB_SKILLS)
    body = client.get("/api/candidate/recommended").json()
    assert [i["slug"] for i in body["items"]] == [good.slug]
    assert body["items"][0]["match_percent"] >= 50


def test_no_score_without_skills_or_a_title(db):
    light = replace(
        ProfileView.empty(),
        employment_types=("full_time",),
        salary_min=50000,
        salary_currency="EUR",
        salary_period="year",
        country="DE",
        years=4,
    )
    j = job(db, salary_min=60000, salary_max=70000, salary_currency="EUR", salary_period="year")
    assert score_job(light, j) is None  # would otherwise read "100% match" from minor factors
    assert score_job(replace(light, titles=("Python Developer",)), j) is not None
