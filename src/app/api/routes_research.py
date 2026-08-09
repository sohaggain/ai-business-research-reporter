"""Research job endpoints."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.security import require_api_key
from app.database import get_db
from app.models import Delivery, DeliveryChannel, DeliveryStatus, JobStatus, Report, ResearchJob
from app.schemas import (
    DeliverEmailRequest,
    DeliverNotionRequest,
    DeliveryOut,
    JobDetailOut,
    JobOut,
    ResearchRequest,
)
from app.services.delivery_email import EmailDeliveryError, EmailDeliveryService
from app.services.delivery_notion import NotionDeliveryError, NotionDeliveryService
from app.services.orchestrator import compute_request_hash, run_research_job

logger = get_logger(__name__)

router = APIRouter(prefix="/research", tags=["research"], dependencies=[Depends(require_api_key)])


@router.post("", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
async def create_research_job(
    payload: ResearchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResearchJob:
    max_queries = payload.max_queries or settings.max_queries_per_job
    request_hash = compute_request_hash(payload.target_name, payload.topic_focus, max_queries)

    existing = db.query(ResearchJob).filter_by(request_hash=request_hash).first()
    if existing is not None:
        logger.info("Idempotent hit for request_hash=%s -> job %s", request_hash, existing.id)
        return existing

    job = ResearchJob(
        target_name=payload.target_name,
        topic_focus=payload.topic_focus,
        request_hash=request_hash,
        status=JobStatus.PENDING,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(_run_job_in_background, job.id)
    return job


def _run_job_in_background(job_id: str) -> None:
    """Background-task entrypoint: opens its own DB session since the
    request-scoped session is closed by the time this runs."""
    import asyncio

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        asyncio.run(run_research_job(job_id, db, get_settings()))
    finally:
        db.close()


@router.get("/{job_id}", response_model=JobDetailOut)
def get_research_job(job_id: str, db: Session = Depends(get_db)) -> ResearchJob:
    job = db.get(ResearchJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    return job


@router.get("", response_model=list[JobOut])
def list_research_jobs(db: Session = Depends(get_db), limit: int = 50) -> list[ResearchJob]:
    return db.query(ResearchJob).order_by(ResearchJob.created_at.desc()).limit(min(limit, 200)).all()


@router.post("/{job_id}/deliver/email", response_model=DeliveryOut)
def deliver_via_email(
    job_id: str,
    payload: DeliverEmailRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Delivery:
    job = db.get(ResearchJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    if job.report is None:
        raise HTTPException(status_code=409, detail="Job has no completed report yet")

    delivery = Delivery(job_id=job.id, channel=DeliveryChannel.EMAIL, target=payload.to_email)
    try:
        service = EmailDeliveryService(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
            from_email=settings.report_from_email,
        )
        service.send_report(
            to_email=payload.to_email,
            subject=f"Research Report: {job.target_name}",
            markdown_body=job.report.markdown,
        )
        delivery.status = DeliveryStatus.SENT
    except EmailDeliveryError as exc:
        delivery.status = DeliveryStatus.FAILED
        delivery.error_message = str(exc)[:1000]

    db.add(delivery)
    db.commit()
    db.refresh(delivery)
    return delivery


@router.post("/{job_id}/deliver/notion", response_model=DeliveryOut)
def deliver_via_notion(
    job_id: str,
    payload: DeliverNotionRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Delivery:
    job = db.get(ResearchJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    if job.report is None:
        raise HTTPException(status_code=409, detail="Job has no completed report yet")

    database_id = payload.parent_database_id or settings.notion_database_id
    delivery = Delivery(job_id=job.id, channel=DeliveryChannel.NOTION, target=database_id or "unset")
    try:
        service = NotionDeliveryService(api_key=settings.notion_api_key)
        page_id = service.create_report_page(
            database_id=database_id, title=job.report.title, markdown=job.report.markdown
        )
        delivery.status = DeliveryStatus.SENT
        delivery.external_reference = page_id
    except NotionDeliveryError as exc:
        delivery.status = DeliveryStatus.FAILED
        delivery.error_message = str(exc)[:1000]

    db.add(delivery)
    db.commit()
    db.refresh(delivery)
    return delivery


@router.get("/{job_id}/report/markdown")
def get_report_markdown(job_id: str, db: Session = Depends(get_db)) -> dict:
    report = db.query(Report).filter_by(job_id=job_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found for this job")
    return {"job_id": job_id, "title": report.title, "markdown": report.markdown}
