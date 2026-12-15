from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Company
from app.schemas.job import CategoryOut, CompanyDetail, CompanyPage
from app.services import job_search as svc

router = APIRouter(tags=["companies"])


@router.get("/companies", response_model=CompanyPage)
def list_companies(
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=24, ge=1, le=50),
    db: Session = Depends(get_db),
):
    items, total = svc.list_companies(db, q, page, page_size)
    return CompanyPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/companies/{slug}", response_model=CompanyDetail)
def company_detail(slug: str, db: Session = Depends(get_db)):
    found = svc.get_company(db, slug)
    if found is None:
        raise HTTPException(
            404, detail={"code": "company_not_found", "message": "Company not found."}
        )
    company, n, jobs = found
    assert isinstance(company, Company)
    return CompanyDetail(
        company=svc.company_card(company, n),
        website=company.website,
        description=company.description,
        jobs=jobs,
    )


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return svc.categories(db)
