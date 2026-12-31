from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.text import slugify
from app.models import Company, EmployerProfile, User, VerificationStatus
from app.schemas.company import CompanyOut, EmployerProfileIn, EmployerProfileOut
from app.services.uploads import media_url


def _bare_host(host: str) -> str:
    host = host.lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def email_domain_matches(email: str, website: str | None) -> bool:
    if not website or "@" not in email:
        return False
    site = _bare_host(urlsplit(website).hostname or "")
    domain = _bare_host(email.rsplit("@", 1)[1])
    return bool(site) and (domain == site or domain.endswith("." + site))


def unique_company_slug(db: Session, name: str) -> str:
    base = slugify(name, max_length=200)
    taken = set(
        db.scalars(
            select(Company.slug).where((Company.slug == base) | Company.slug.like(f"{base}-%"))
        )
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def upsert_employer_profile(db: Session, user: User, data: EmployerProfileIn) -> EmployerProfile:
    profile = db.get(EmployerProfile, user.id)
    company_fields = {
        "name": data.company_name,
        "website": data.company_website,
        "industry": data.industry,
        "country": data.country,
        "city": data.city,
        "description": data.description,
    }
    if profile is None:
        company = Company(
            slug=unique_company_slug(db, data.company_name),
            created_by=user.id,
            verification_status=VerificationStatus.pending,
            **company_fields,
        )
        db.add(company)
        db.flush()
        profile = EmployerProfile(
            user_id=user.id,
            company_id=company.id,
            recruiter_name=data.recruiter_name,
            company_email=data.company_email,
            job_title=data.recruiter_title,
            is_owner=True,  # whoever sets up the company owns it
        )
        db.add(profile)
    else:
        company = db.get(Company, profile.company_id)
        renamed = company.name != data.company_name or (company.website or None) != (
            data.company_website or None
        )
        if renamed and company.verification_status == VerificationStatus.verified:
            # Verification vouched for this name and website; a change needs a new check.
            from app.services.employer_jobs import set_company_status

            set_company_status(db, company, VerificationStatus.pending)
        for key, value in company_fields.items():
            setattr(company, key, value)
        profile.recruiter_name = data.recruiter_name
        profile.company_email = data.company_email
        profile.job_title = data.recruiter_title
    db.flush()
    return profile


def company_out(company: Company) -> CompanyOut:
    return CompanyOut(
        name=company.name,
        slug=company.slug,
        website=company.website,
        industry=company.industry,
        country=company.country,
        city=company.city,
        description=company.description,
        logo_url=media_url(company.logo_key),
        verification_status=str(company.verification_status),
    )


def employer_out(db: Session, profile: EmployerProfile) -> EmployerProfileOut:
    company = db.get(Company, profile.company_id)
    return EmployerProfileOut(
        recruiter_name=profile.recruiter_name,
        recruiter_title=profile.job_title,
        company_email=profile.company_email,
        email_domain_matches=email_domain_matches(profile.company_email, company.website),
        company=company_out(company),
    )
