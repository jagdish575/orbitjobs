"""Public job search. Only jobs in PUBLIC_STATUSES are ever listed."""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from sqlalchemy import Select, desc, func, literal, literal_column, or_, select
from sqlalchemy.orm import Session

from app.core.text import host_encodes, skill_key
from app.models import (
    PUBLIC_STATUSES,
    VISIBLE_DETAIL_STATUSES,
    Company,
    Job,
    JobCategory,
    JobSkill,
    Skill,
    VerificationStatus,
)
from app.schemas.job import (
    CategoryOut,
    CompanyCard,
    CompanyRef,
    JobCard,
    JobDetail,
    JobPage,
    JobSearchParams,
    Salary,
    StatsOut,
)
from app.services.uploads import media_url


def _opt(value: object) -> str | None:
    return None if value is None else str(value)


_FRESHNESS = func.coalesce(Job.posted_at, Job.first_discovered_at)
_SIMPLE = literal_column("'simple'::regconfig")


def safe_external_url(url: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not host or not host_encodes(host):
        return None
    return url


def _host(url: str | None) -> str | None:
    safe = safe_external_url(url)
    return urlsplit(safe).hostname if safe else None


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _contains(column, value: str):
    return column.ilike(f"%{_escape_like(value)}%", escape="\\")


def _apply_filters(stmt: Select, p: JobSearchParams) -> Select:
    stmt = stmt.where(Job.status.in_(PUBLIC_STATUSES))
    if p.q:
        q = p.q.strip()
        tsq = func.websearch_to_tsquery(_SIMPLE, q)
        stmt = stmt.where(
            or_(
                Job.search_vector.op("@@")(tsq),
                literal(q).op("<%")(Job.title),
                _contains(Job.title, q),
                _contains(Company.name, q),
            )
        )
    if p.location:
        stmt = stmt.where(
            or_(_contains(Job.location_text, p.location), _contains(Job.city, p.location))
        )
    if p.country:
        stmt = stmt.where(Job.country == p.country)
    if p.company:
        stmt = stmt.where(
            or_(Company.slug == p.company.lower(), _contains(Company.name, p.company))
        )
    if p.skill:
        stmt = stmt.where(
            Job.id.in_(select(JobSkill.job_id).join(Skill).where(Skill.slug == skill_key(p.skill)))
        )
    if p.workplace:
        stmt = stmt.where(Job.workplace_type == p.workplace)
    if p.employment:
        stmt = stmt.where(Job.employment_type == p.employment)
    if p.exp_max is not None:
        stmt = stmt.where(or_(Job.experience_min.is_(None), Job.experience_min <= p.exp_max))
    if p.exp_min is not None:
        stmt = stmt.where(or_(Job.experience_max.is_(None), Job.experience_max >= p.exp_min))
    if p.salary_min is not None:
        stmt = stmt.where(
            Job.salary_currency == p.salary_currency,
            func.coalesce(Job.salary_max, Job.salary_min) >= p.salary_min,
        )
    if p.posted_within:
        stmt = stmt.where(_FRESHNESS >= datetime.now(UTC) - timedelta(days=p.posted_within))
    if p.category:
        stmt = stmt.where(
            Job.category_id.in_(select(JobCategory.id).where(JobCategory.slug == p.category))
        )
    return stmt


def _order(stmt: Select, p: JobSearchParams) -> Select:
    if p.sort == "salary":
        return stmt.order_by(
            desc(func.coalesce(Job.salary_max, Job.salary_min)).nulls_last(),
            desc(_FRESHNESS),
            Job.id,
        )
    if p.sort == "relevance" and p.q:
        rank = func.ts_rank(
            Job.search_vector, func.websearch_to_tsquery(_SIMPLE, p.q)
        ) + func.word_similarity(p.q, Job.title)
        return stmt.order_by(desc(rank), desc(_FRESHNESS), Job.id)
    return stmt.order_by(desc(_FRESHNESS), Job.id)


def card(job: Job) -> JobCard:
    salary = None
    if job.salary_min is not None or job.salary_max is not None:
        salary = Salary(
            min=job.salary_min,
            max=job.salary_max,
            currency=job.salary_currency,
            period=_opt(job.salary_period),
        )
    return JobCard(
        slug=job.slug,
        title=job.title,
        company=CompanyRef(
            name=job.company.name, slug=job.company.slug, logo_url=media_url(job.company.logo_key)
        ),
        location_text=job.location_text,
        country=job.country,
        workplace_type=_opt(job.workplace_type),
        employment_type=_opt(job.employment_type),
        salary=salary,
        posted_at=job.posted_at,
        skills=[js.skill.name for js in job.skills],
    )


def search(db: Session, p: JobSearchParams) -> JobPage:
    base = _apply_filters(select(Job).join(Company, Job.company_id == Company.id), p)
    total = db.scalar(select(func.count()).select_from(base.with_only_columns(Job.id).subquery()))
    rows = db.scalars(_order(base, p).offset((p.page - 1) * p.page_size).limit(p.page_size))
    return JobPage(
        items=[card(j) for j in rows.unique()], total=total or 0, page=p.page, page_size=p.page_size
    )


def get_detail(db: Session, slug: str) -> Job | None:
    return db.scalar(select(Job).where(Job.slug == slug, Job.status.in_(VISIBLE_DETAIL_STATUSES)))


def applicable_url(job: Job) -> str | None:
    """Where Apply goes: only for currently public jobs with a safe original URL."""
    if job.status not in PUBLIC_STATUSES:
        return None
    return safe_external_url(job.application_url)


def detail(job: Job) -> JobDetail:
    return JobDetail(
        **card(job).model_dump(),
        id=job.id,
        description=job.description,
        description_lang=job.description_lang,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        seniority=job.seniority,
        category=job.category.slug if job.category else None,
        source_domain=_host(job.source_url),
        application_domain=_host(applicable_url(job)),
        first_discovered_at=job.first_discovered_at,
        last_verified_at=job.last_verified_at,
        status=str(job.status),
    )


# ---- companies ---------------------------------------------------------------------------

_active_count = (
    select(func.count(Job.id))
    .where(Job.company_id == Company.id, Job.status.in_(PUBLIC_STATUSES))
    .correlate(Company)
    .scalar_subquery()
)
_listed = or_(_active_count > 0, Company.verification_status == VerificationStatus.verified)


def company_card(company: Company, active_jobs: int) -> CompanyCard:
    return CompanyCard(
        name=company.name,
        slug=company.slug,
        logo_url=media_url(company.logo_key),
        industry=company.industry,
        country=company.country,
        city=company.city,
        verification_status=str(company.verification_status),
        active_jobs=active_jobs,
    )


def list_companies(db: Session, q: str | None, page: int, page_size: int):
    stmt = select(Company, _active_count.label("n")).where(_listed)
    if q:
        stmt = stmt.where(_contains(Company.name, q.strip()))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(desc("n"), Company.name).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return [company_card(c, n) for c, n in rows], total


def get_company(db: Session, slug: str):
    row = db.execute(
        select(Company, _active_count.label("n")).where(Company.slug == slug, _listed)
    ).first()
    if row is None:
        return None
    company, n = row
    jobs = (
        db.scalars(
            select(Job)
            .where(Job.company_id == company.id, Job.status.in_(PUBLIC_STATUSES))
            .order_by(desc(_FRESHNESS))
            .limit(100)
        )
        .unique()
        .all()
    )
    return company, n, [card(j) for j in jobs]


# ---- categories and stats ----------------------------------------------------------------


def categories(db: Session) -> list[CategoryOut]:
    count = (
        select(func.count(Job.id))
        .where(Job.category_id == JobCategory.id, Job.status.in_(PUBLIC_STATUSES))
        .correlate(JobCategory)
        .scalar_subquery()
    )
    rows = db.execute(select(JobCategory, count.label("n")).order_by(desc("n"), JobCategory.slug))
    return [CategoryOut(slug=c.slug, name_key=c.name_key, active_jobs=n) for c, n in rows]


def stats(db: Session) -> StatsOut:
    public = Job.status.in_(PUBLIC_STATUSES)
    week_ago = datetime.now(UTC) - timedelta(days=7)
    row = db.execute(
        select(
            func.count(Job.id),
            func.count(func.distinct(Job.company_id)),
            func.count(func.distinct(Job.country)),
            func.count(Job.id).filter(Job.first_discovered_at >= week_ago),
        ).where(public)
    ).one()
    return StatsOut(active_jobs=row[0], companies=row[1], countries=row[2], jobs_added_7d=row[3])
