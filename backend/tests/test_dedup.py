from agents.dedup import CandidateJob, find_duplicate
from agents.normalize import canonical_url, content_hash
from tests.factories import make_company, make_job

DESC = (
    "We are looking for a backend engineer to design, build and operate our payment APIs in "
    "Python and PostgreSQL. You will work with product and infrastructure teams, own services "
    "end to end, and mentor other engineers. Experience with distributed systems is a plus."
)


def candidate(**kw):
    defaults = dict(
        title="Backend Engineer",
        location_text="Berlin, Germany",
        country="DE",
        description_text=DESC,
        apply_url="https://jobs.acme.io/1",
        source_url=None,
    )
    defaults.update(kw)
    return CandidateJob(**defaults)


def existing(db, company, **kw):
    apply = kw.pop("application_url", "https://jobs.acme.io/1")
    defaults = dict(
        title="Backend Engineer", location_text="Berlin, Germany", country="DE", description=DESC
    )
    defaults.update(kw)
    return make_job(
        db,
        company,
        application_url=apply,
        canonical_url=canonical_url(apply),
        content_hash=content_hash(
            company.name, defaults["title"], defaults["location_text"], defaults["description"]
        ),
        **defaults,
    )


def test_url_with_tracking_params_matches(db):
    acme = make_company(db, name="Acme")
    job = existing(db, acme)
    match = find_duplicate(
        db, candidate(apply_url="https://www.jobs.acme.io/1/?utm_source=x"), acme
    )
    assert match.job_id == job.id and match.layer == "url"


def test_same_content_different_url_matches_hash(db):
    acme = make_company(db, name="Acme")
    job = existing(db, acme)
    match = find_duplicate(db, candidate(apply_url="https://boards.example.com/acme/99"), acme)
    assert match.job_id == job.id and match.layer == "hash"


def test_reworded_copy_matches_fuzzy(db):
    acme = make_company(db, name="Acme")
    job = existing(db, acme)
    reworded = DESC.replace("We are looking for", "We are hiring").replace("a plus", "nice to have")
    match = find_duplicate(
        db,
        candidate(
            apply_url="https://other.example/x",
            description_text=reworded,
            title="Backend Engineer (Payments)",
        ),
        acme,
    )
    assert match.job_id == job.id and match.layer == "fuzzy" and not match.needs_review


def test_same_title_other_city_is_not_duplicate(db):
    acme = make_company(db, name="Acme")
    existing(db, acme)
    cand = candidate(
        apply_url="https://jobs.acme.io/2", location_text="Austin, TX, United States", country="US"
    )
    assert find_duplicate(db, cand, acme) is None


def test_same_job_other_company_is_not_duplicate(db):
    acme, other = make_company(db, name="Acme"), make_company(db, name="Other")
    existing(db, acme)
    assert find_duplicate(db, candidate(apply_url="https://other.example/1"), other) is None


def test_borderline_flags_review(db):
    acme = make_company(db, name="Acme")
    existing(db, acme)
    partly = (
        DESC[:150]
        + " Different second half about frontend React work, design systems and accessibility."
    )
    match = find_duplicate(
        db, candidate(apply_url="https://other.example/y", description_text=partly), acme
    )
    assert match is not None and match.needs_review


def test_rejected_jobs_are_ignored(db):
    acme = make_company(db, name="Acme")
    existing(db, acme, status="rejected")
    assert find_duplicate(db, candidate(apply_url="https://other.example/z"), acme) is None


class EmbedProvider:
    def __init__(self, vectors):
        self.vectors = vectors

    def embed(self, texts):
        return self.vectors[: len(texts)]


def test_semantic_layer_used_when_embeddings_available(db):
    acme = make_company(db, name="Acme")
    job = existing(db, acme)
    rewritten = "Join our payments team as a server-side engineer shipping APIs with Python. " * 3
    cand = candidate(apply_url="https://other.example/s", description_text=rewritten)
    assert find_duplicate(db, cand, acme) is None or find_duplicate(db, cand, acme).needs_review
    match = find_duplicate(db, cand, acme, provider=EmbedProvider([[1.0, 0.0], [0.99, 0.05]]))
    assert match.job_id == job.id and match.layer == "semantic"
