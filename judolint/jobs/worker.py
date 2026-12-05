"""Persistent background job worker for discovery pipelines."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

from sqlalchemy import select, update

from ..config import Settings
from ..constants import JobState
from ..db import get_session_factory
from ..models import DiscoveryJob
from ..pipeline import DiscoveryPipeline, JobCancelled, JobPaused
from ..services import Services

logger = logging.getLogger("judolint.worker")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class JobWorker:
    def __init__(self, services: Services, settings: Settings | None = None) -> None:
        self.services = services
        self.settings = settings or services.settings
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._current_job_id: str | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def current_job_id(self) -> str | None:
        return self._current_job_id

    def recover_interrupted(self) -> int:
        """Mark stale RUNNING jobs and re-queue them when recovery is enabled."""
        session = get_session_factory()()
        recovered = 0
        try:
            running = list(
                session.execute(
                    select(DiscoveryJob).where(DiscoveryJob.state == JobState.RUNNING)
                ).scalars()
            )
            for job in running:
                if job.requested_state == JobState.CANCELLED:
                    job.state = JobState.CANCELLED
                    job.finished_at = _now()
                    continue
                if job.requested_state == JobState.PAUSED:
                    job.state = JobState.PAUSED
                    continue
                job.state = JobState.INTERRUPTED
                if self.settings.recover_interrupted_jobs:
                    job.state = JobState.QUEUED
                    job.progress_message = "dipulihkan setelah restart"
                    recovered += 1
            session.commit()
        finally:
            session.close()
        return recovered

    def start(self) -> None:
        if self.running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self.run_forever, name="judolint-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def run_forever(self) -> None:
        while not self._stop_event.is_set():
            claimed = self._claim_next()
            if claimed is None:
                self._stop_event.wait(self.settings.worker_poll_seconds)
                continue
            self._execute(claimed)

    def _claim_next(self) -> str | None:
        session = get_session_factory()()
        try:
            job = session.execute(
                select(DiscoveryJob)
                .where(DiscoveryJob.state == JobState.QUEUED)
                .order_by(DiscoveryJob.created_at)
                .limit(1)
            ).scalar_one_or_none()
            if job is None:
                return None
            job_id = job.id
            result = session.execute(
                update(DiscoveryJob)
                .where(DiscoveryJob.id == job_id, DiscoveryJob.state == JobState.QUEUED)
                .values(
                    state=JobState.RUNNING,
                    requested_state=JobState.RUNNING,
                    started_at=job.started_at or _now(),
                    progress_message="dimulai",
                )
            )
            session.commit()
            if result.rowcount == 1:
                return job_id
            return None
        finally:
            session.close()

    def _execute(self, job_id: str) -> None:
        session = get_session_factory()()
        self._current_job_id = job_id
        try:
            job = session.get(DiscoveryJob, job_id)
            if job is None:
                return
            job.state = JobState.RUNNING
            session.commit()

            pipeline = DiscoveryPipeline(self.services, session)

            def control() -> None:
                session.commit()
                session.refresh(job)
                requested = job.requested_state
                if requested == JobState.CANCELLED:
                    raise JobCancelled()
                if requested == JobState.PAUSED:
                    raise JobPaused()

            def progress(message: str) -> None:
                job.progress_message = message
                session.commit()

            pipeline.run(job, control, progress)

            session.refresh(job)
            if job.requested_state == JobState.CANCELLED:
                job.state = JobState.CANCELLED
            else:
                job.state = JobState.COMPLETED
            job.finished_at = _now()
            session.commit()
        except JobPaused:
            session.rollback()
            job = session.get(DiscoveryJob, job_id)
            if job is not None:
                job.state = JobState.PAUSED
                session.commit()
        except JobCancelled:
            session.rollback()
            job = session.get(DiscoveryJob, job_id)
            if job is not None:
                job.state = JobState.CANCELLED
                job.finished_at = _now()
                session.commit()
        except Exception as exc:  # noqa: BLE001 - job errors must be persisted
            logger.exception("job %s gagal", job_id)
            session.rollback()
            job = session.get(DiscoveryJob, job_id)
            if job is not None:
                job.state = JobState.FAILED
                job.error = str(exc)[:4000]
                job.finished_at = _now()
                session.commit()
        finally:
            self._current_job_id = None
            session.close()
