import uuid

import pytest

from judolint.config import Settings
from judolint.constants import JobState
from judolint.jobs import worker as worker_module
from judolint.jobs.worker import JobWorker
from judolint.models import DiscoveryJob


class FakePipeline:
    behaviour = "complete"

    def __init__(self, services, session):
        self.session = session

    def run(self, job, control, progress):
        if self.behaviour == "complete":
            job.stats = {"unique_candidates": 3}
            return
        if self.behaviour == "pause":
            job.requested_state = JobState.PAUSED
            self.session.commit()
            control()
        if self.behaviour == "cancel":
            job.requested_state = JobState.CANCELLED
            self.session.commit()
            control()
        if self.behaviour == "fail":
            raise RuntimeError("boom")


@pytest.fixture
def worker(monkeypatch):
    settings = Settings(
        database_url="sqlite:///:memory:",
        worker_enabled=False,
        recover_interrupted_jobs=True,
    )

    class FakeServices:
        def __init__(self):
            self.settings = settings

        def close(self):
            pass

    monkeypatch.setattr(worker_module, "DiscoveryPipeline", FakePipeline)
    return JobWorker(FakeServices(), settings)


def add_job(session, state=JobState.QUEUED, requested=JobState.RUNNING):
    job = DiscoveryJob(
        id=str(uuid.uuid4()),
        state=state,
        requested_state=requested,
        providers=["tavily"],
        options={},
        stats={},
    )
    session.add(job)
    session.commit()
    return job


def test_claim_next_marks_running(session, worker):
    job = add_job(session)
    claimed = worker._claim_next()
    assert claimed == job.id
    session.expire_all()
    refreshed = session.get(DiscoveryJob, job.id)
    assert refreshed.state == JobState.RUNNING


def test_claim_next_returns_none_when_empty(worker):
    assert worker._claim_next() is None


def test_execute_completes(session, worker):
    FakePipeline.behaviour = "complete"
    job = add_job(session)
    worker._execute(job.id)
    session.expire_all()
    assert session.get(DiscoveryJob, job.id).state == JobState.COMPLETED


def test_execute_pause(session, worker):
    FakePipeline.behaviour = "pause"
    job = add_job(session)
    worker._execute(job.id)
    session.expire_all()
    assert session.get(DiscoveryJob, job.id).state == JobState.PAUSED


def test_execute_cancel(session, worker):
    FakePipeline.behaviour = "cancel"
    job = add_job(session)
    worker._execute(job.id)
    session.expire_all()
    assert session.get(DiscoveryJob, job.id).state == JobState.CANCELLED


def test_execute_failure_persists_error(session, worker):
    FakePipeline.behaviour = "fail"
    job = add_job(session)
    worker._execute(job.id)
    session.expire_all()
    refreshed = session.get(DiscoveryJob, job.id)
    assert refreshed.state == JobState.FAILED
    assert "boom" in refreshed.error


def test_recovery_requeues_running(session, worker):
    job = add_job(session, state=JobState.RUNNING, requested=JobState.RUNNING)
    recovered = worker.recover_interrupted()
    assert recovered == 1
    session.expire_all()
    assert session.get(DiscoveryJob, job.id).state == JobState.QUEUED


def test_recovery_respects_paused(session, worker):
    job = add_job(session, state=JobState.RUNNING, requested=JobState.PAUSED)
    worker.recover_interrupted()
    session.expire_all()
    assert session.get(DiscoveryJob, job.id).state == JobState.PAUSED
