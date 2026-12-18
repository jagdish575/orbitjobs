"""Admin control of the discovery engine. Every route requires an admin role and is audited."""

import uuid
from datetime import UTC, date, datetime
from typing import Literal

import redis
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agents.report import agent_health, daily_report
from app.api.deps import client_ip, require_permission
from app.core.config import get_settings
from app.core.db import get_db
from app.core.redis import get_redis
from app.models import (
    AgentConfiguration,
    AgentLog,
    AgentRun,
    AgentState,
    AiUsage,
    JobProcessingLog,
    JobSource,
    JobSourceRecord,
    RecordStatus,
    SourceKind,
    User,
    VerificationStatus,
)
from app.schemas.admin import (
    AgentConfigOut,
    AgentSettingsIn,
    RecordOut,
    ReprocessIn,
    RunIn,
    RunOut,
    SourceIn,
    SourceOut,
    SourcePatch,
)
from app.services.audit import audit
from app.services.employer_jobs import get_apply_fetch, set_company_status

router = APIRouter(prefix="/admin", tags=["admin"])
# The discovery agent, its sources, runs and records are super-admin only (agent.control).
agent_control = require_permission("agent.control")
CANCEL_KEY = "agent:cancel"


def enqueue(name: str, **kwargs) -> None:
    from workers.celery_app import celery_app

    celery_app.send_task(name, kwargs=kwargs)


def _config(db: Session) -> AgentConfiguration:
    return db.get(AgentConfiguration, 1)


def _agent_view(db: Session, r: redis.Redis) -> dict:
    return {
        "config": AgentConfigOut.model_validate(_config(db), from_attributes=True).model_dump(
            mode="json"
        ),
        "health": agent_health(db, r),
    }


# -- agent control --------------------------------------------------------------------------------


@router.get("/agent")
def get_agent(
    _: User = Depends(agent_control),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
):
    return _agent_view(db, r)


_TRANSITIONS = {
    "start": AgentState.running,
    "resume": AgentState.running,
    "pause": AgentState.paused,
    "stop": AgentState.stopped,
}


def _transition(action: str, request: Request, user: User, db: Session, r: redis.Redis) -> dict:
    config = _config(db)
    config.state = _TRANSITIONS[action]
    config.updated_by = user.id
    if action == "stop":
        r.set(CANCEL_KEY, 1, ex=3600)  # running work stops at the next record boundary
    elif action in ("start", "resume"):
        r.delete(CANCEL_KEY)
    audit(db, f"agent.{action}", actor_id=user.id, ip=client_ip(request))
    db.commit()
    return _agent_view(db, r)


def _control_route(action: str):
    def endpoint(
        request: Request,
        user: User = Depends(agent_control),
        db: Session = Depends(get_db),
        r: redis.Redis = Depends(get_redis),
    ):
        return _transition(action, request, user, db, r)

    endpoint.__name__ = f"agent_{action}"
    router.add_api_route(f"/agent/{action}", endpoint, methods=["POST"], name=f"agent_{action}")


for _action in _TRANSITIONS:
    _control_route(_action)


@router.patch("/agent")
def update_agent(
    body: AgentSettingsIn,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
):
    config = _config(db)
    changes = body.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(config, key, value)
    config.updated_by = user.id
    audit(db, "agent.settings", actor_id=user.id, ip=client_ip(request), **changes)
    db.commit()
    db.refresh(config)
    return _agent_view(db, r)


def _queue(db: Session, user: User, request: Request, action: str, task: str, **kwargs) -> dict:
    enqueue(task, **kwargs)
    audit(
        db,
        f"agent.{action}",
        actor_id=user.id,
        ip=client_ip(request),
        **{k: str(v) for k, v in kwargs.items()},
    )
    db.commit()
    return {"status": "queued", "task": task}


@router.post("/agent/run", status_code=202)
def run_now(
    body: RunIn,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    _require_running(db)
    kwargs = {"trigger": "manual"}
    if body.source_id:
        kwargs.update(trigger="single_source", source_id=str(body.source_id), force=True)
    return _queue(db, user, request, "run", "workers.tasks.run_discovery_task", **kwargs)


@router.post("/agent/retry-failed", status_code=202)
def retry_failed(
    request: Request, user: User = Depends(agent_control), db: Session = Depends(get_db)
):
    return _queue(db, user, request, "retry_failed", "workers.tasks.retry_failed_task")


@router.post("/agent/verify", status_code=202)
def verify_now(
    request: Request, user: User = Depends(agent_control), db: Session = Depends(get_db)
):
    return _queue(db, user, request, "verify", "workers.tasks.verify_task")


@router.post("/agent/dedup", status_code=202)
def dedup_now(request: Request, user: User = Depends(agent_control), db: Session = Depends(get_db)):
    return _queue(db, user, request, "dedup", "workers.tasks.dedup_review_task")


@router.post("/agent/reprocess", status_code=202)
def reprocess(
    body: ReprocessIn,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    kwargs = (
        {"record_ids": [str(i) for i in body.record_ids]}
        if body.record_ids
        else {"status": body.status or "rejected"}
    )
    return _queue(db, user, request, "reprocess", "workers.tasks.reprocess_task", **kwargs)


# -- sources --------------------------------------------------------------------------------------


def _page(page: int, page_size: int):
    return (page - 1) * page_size, page_size


@router.get("/sources")
def list_sources(
    enabled: bool | None = None,
    kind: SourceKind | None = None,
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    query = select(JobSource)
    if enabled is not None:
        query = query.where(JobSource.enabled.is_(enabled))
    if kind:
        query = query.where(JobSource.kind == kind)
    if q:
        query = query.where(
            JobSource.company_name.ilike(f"%{q.replace('%', '').replace('_', '')}%")
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    offset, limit = _page(page, page_size)
    rows = db.scalars(
        query.order_by(JobSource.priority, JobSource.company_name).offset(offset).limit(limit)
    ).all()
    return {
        "items": [SourceOut.model_validate(s).model_dump(mode="json") for s in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/sources", status_code=201, response_model=SourceOut)
def create_source(
    body: SourceIn,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    source = JobSource(
        **body.model_dump(),
        enabled=False,
        attribution_required=body.kind == "remoteok",
        attribution_text="Remote OK" if body.kind == "remoteok" else None,
    )
    db.add(source)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, detail={"code": "source_exists", "message": "That source already exists."}
        ) from None
    audit(
        db,
        "source.create",
        actor_id=user.id,
        target_type="job_source",
        target_id=str(source.id),
        ip=client_ip(request),
        kind=body.kind,
        identifier=body.identifier,
    )
    db.commit()
    return source


def _require_running(db: Session) -> None:
    """A run checks the agent state before every record, so queueing one while the agent is
    paused or stopped would do nothing. Say so instead of answering "queued"."""
    state = str(_config(db).state)
    if state != "running":
        raise HTTPException(
            409,
            detail={
                "code": "agent_not_running",
                "message": f"The agent is {state}. Resume or start it to run discovery.",
            },
        )


def _refuse_unattributed(source: JobSource) -> None:
    """RemoteOK's terms require a followed "Remote OK" link on every listing. Job pages do not
    render source attribution yet, so such a source may not run."""
    if source.attribution_required:
        raise HTTPException(
            409,
            detail={
                "code": "attribution_unsupported",
                "message": "This source requires attribution on every listing, "
                "which job pages do not show yet.",
            },
        )


def _source_or_404(db: Session, source_id: uuid.UUID) -> JobSource:
    source = db.get(JobSource, source_id)
    if source is None:
        raise HTTPException(404)
    return source


@router.patch("/sources/{source_id}", response_model=SourceOut)
def update_source(
    source_id: uuid.UUID,
    body: SourcePatch,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    source = _source_or_404(db, source_id)
    changes = body.model_dump(exclude_none=True)
    if changes.get("enabled"):
        _refuse_unattributed(source)
    for key, value in changes.items():
        setattr(source, key, value)
    audit(
        db,
        "source.update",
        actor_id=user.id,
        target_type="job_source",
        target_id=str(source.id),
        ip=client_ip(request),
        **changes,
    )
    db.commit()
    return source


@router.post("/sources/{source_id}/run", status_code=202)
def run_source(
    source_id: uuid.UUID,
    request: Request,
    user: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    _refuse_unattributed(_source_or_404(db, source_id))
    _require_running(db)
    return _queue(
        db,
        user,
        request,
        "run_source",
        "workers.tasks.run_discovery_task",
        trigger="single_source",
        source_id=str(source_id),
        force=True,
    )


# -- runs, records, AI, reports -------------------------------------------------------------------


@router.get("/runs")
def list_runs(
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(25, ge=1, le=100),
    _: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count()).select_from(AgentRun)) or 0
    offset, limit = _page(page, page_size)
    rows = db.scalars(
        select(AgentRun).order_by(AgentRun.started_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [RunOut.model_validate(r).model_dump(mode="json") for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/runs/{run_id}")
def get_run(run_id: uuid.UUID, _: User = Depends(agent_control), db: Session = Depends(get_db)):
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(404)
    logs = db.scalars(
        select(AgentLog).where(AgentLog.run_id == run.id).order_by(AgentLog.created_at).limit(500)
    ).all()
    processing = db.scalars(
        select(JobProcessingLog)
        .where(JobProcessingLog.run_id == run.id)
        .order_by(JobProcessingLog.created_at)
        .limit(500)
    ).all()
    return {
        "run": RunOut.model_validate(run).model_dump(mode="json"),
        "logs": [
            {
                "level": entry.level,
                "message": entry.message,
                "context": entry.context,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in logs
        ],
        "processing": [
            {
                "step": p.step,
                "status": p.status,
                "message": p.message,
                "record_id": str(p.record_id) if p.record_id else None,
                "created_at": p.created_at.isoformat(),
            }
            for p in processing
        ],
    }


@router.get("/records")
def list_records(
    status: RecordStatus | None = None,
    source_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(50, ge=1, le=200),
    _: User = Depends(agent_control),
    db: Session = Depends(get_db),
):
    query = select(JobSourceRecord)
    if status:
        query = query.where(JobSourceRecord.status == status)
    if source_id:
        query = query.where(JobSourceRecord.source_id == source_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    offset, limit = _page(page, page_size)
    rows = db.scalars(
        query.order_by(JobSourceRecord.last_seen_at.desc()).offset(offset).limit(limit)
    ).all()
    items = []
    for row in rows:
        item = RecordOut.model_validate(row).model_dump(mode="json")
        item["title"] = (row.raw or {}).get("title")
        items.append(item)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/ai")
def ai_status(
    _: User = Depends(require_permission("ai.view")),
    db: Session = Depends(get_db),
    r: redis.Redis = Depends(get_redis),
):
    settings = get_settings()
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    today = select(AiUsage).where(AiUsage.created_at >= start)
    rows = db.scalars(today.order_by(AiUsage.created_at)).all()
    latencies = sorted(u.latency_ms for u in rows if u.status == "ok")

    def pct(p: float) -> int | None:
        return latencies[min(len(latencies) - 1, int(p * len(latencies)))] if latencies else None

    last = db.scalar(select(AiUsage.status).order_by(AiUsage.created_at.desc()).limit(1))
    quota = bool(r.exists(f"ai:euri:quota:{datetime.now(UTC):%Y-%m-%d}"))
    if not settings.EURI_API_KEY:
        status = "not_configured"
    elif last == "disabled":
        status = "auth_failed"  # 401 on real calls; /models can still answer 200 for a revoked key
    elif quota or last == "quota":
        status = "quota_exhausted"
    elif last in (None, "budget"):
        status = "idle" if last is None else "budget_reached"
    else:
        status = "ok" if last == "ok" else "degraded"
    budget = _config(db).ai_daily_token_budget
    tokens = sum(u.prompt_tokens + u.completion_tokens for u in rows)
    return {
        "provider": "euri",
        "status": status,
        "api_key": "set" if settings.EURI_API_KEY else "not set",
        "base_url": settings.EURI_BASE_URL,
        "model": settings.EURI_MODEL,
        "embed_model": settings.EURI_EMBED_MODEL,
        "today": {
            "requests": len(rows),
            "tokens": tokens,
            "token_budget": budget,
            "cost_usd": float(sum(u.cost_usd for u in rows)),
            "errors": sum(1 for u in rows if u.status not in ("ok", "budget")),
            "rate_limited": sum(1 for u in rows if u.status == "rate_limited"),
            "latency_p50_ms": pct(0.5),
            "latency_p95_ms": pct(0.95),
        },
        "by_status": {s: sum(1 for u in rows if u.status == s) for s in {u.status for u in rows}},
    }


@router.get("/reports/daily")
def report(
    day: date | None = Query(None, alias="date"),
    _: User = Depends(require_permission("overview.view")),
    db: Session = Depends(get_db),
):
    data = daily_report(db, day or datetime.now(UTC).date())
    out = data.__dict__.copy()
    out["day"] = data.day.isoformat()
    out["ai_cost_usd"] = float(data.ai_cost_usd)
    return out


# -- company verification (pulled forward from Phase 4 so its email is real) --------------------


class CompanyVerificationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["verified", "rejected"]
    note: str | None = Field(default=None, max_length=500)


@router.patch("/companies/{company_id}/verification")
def verify_company(
    company_id: uuid.UUID,
    body: CompanyVerificationIn,
    request: Request,
    user: User = Depends(require_permission("companies.manage")),
    db: Session = Depends(get_db),
    fetch=Depends(get_apply_fetch),
):
    from app.core.config import get_settings
    from app.models import Company, EmployerProfile
    from app.notifications.queue import enqueue

    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(404)
    set_company_status(db, company, VerificationStatus(body.status), fetch=fetch)
    changed_at = datetime.now(UTC).isoformat(timespec="seconds")
    origin = get_settings().FRONTEND_ORIGIN
    employers = db.scalars(
        select(User)
        .join(EmployerProfile, EmployerProfile.user_id == User.id)
        .where(EmployerProfile.company_id == company.id)
    ).all()
    for employer in employers:
        locale = employer.preferred_locale or "en"
        link = (
            f"{origin}/{locale}/companies/{company.slug}"
            if body.status == "verified"
            else f"{origin}/{locale}/employer/company"
        )
        enqueue(
            db,
            user=employer,
            kind=f"company_{body.status}",
            context={"company": company.name, "note": body.note or "", "link": link},
            dedupe_key=f"company:{company.id}:{body.status}:{changed_at}:{employer.id}",
        )
    audit(
        db,
        "company.verification",
        actor_id=user.id,
        target_type="company",
        target_id=str(company.id),
        ip=client_ip(request),
        status=body.status,
    )
    db.commit()
    return {"id": str(company.id), "verification_status": body.status, "notified": len(employers)}
