from __future__ import annotations

from app.models import Delivery, Report, ResearchJob


def _make_completed_job(db_session) -> ResearchJob:
    job = ResearchJob(
        target_name="Acme Inc",
        topic_focus="pricing",
        request_hash="test-hash-delivery",
        status="completed",
        confidence=0.8,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    report = Report(
        job_id=job.id,
        title="Acme Report",
        summary="Summary",
        sections=[{"heading": "Overview", "body": "Body", "citation_urls": []}],
        citations=[],
        markdown="# Acme Report\n\nBody",
    )
    db_session.add(report)
    db_session.commit()
    return job


def test_deliver_email_fails_cleanly_without_smtp_configured(client, db_session):
    job = _make_completed_job(db_session)

    resp = client.post(f"/research/{job.id}/deliver/email", json={"to_email": "test@example.com"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert body["channel"] == "email"
    assert "SMTP_HOST" in body["error_message"]

    logged = db_session.query(Delivery).filter_by(job_id=job.id).all()
    assert len(logged) == 1


def test_deliver_notion_fails_cleanly_without_api_key(client, db_session):
    job = _make_completed_job(db_session)

    resp = client.post(f"/research/{job.id}/deliver/notion", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "failed"
    assert body["channel"] == "notion"


def test_deliver_requires_existing_report(client, db_session):
    job = ResearchJob(target_name="No Report Co", topic_focus="x", request_hash="no-report-hash", status="pending")
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    resp = client.post(f"/research/{job.id}/deliver/email", json={"to_email": "test@example.com"})
    assert resp.status_code == 409


def test_get_report_markdown(client, db_session):
    job = _make_completed_job(db_session)
    resp = client.get(f"/research/{job.id}/report/markdown")
    assert resp.status_code == 200
    assert "Acme Report" in resp.json()["markdown"]
