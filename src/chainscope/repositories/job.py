import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, update

from chainscope.common.enums import JobState, JobType
from chainscope.common.types import utc_now
from chainscope.models.job import Job
from chainscope.repositories.base import BaseRepository


class JobRepository(BaseRepository):
    async def enqueue(
        self,
        job_type: JobType,
        payload: dict,
        idempotency_key: str,
        priority: int = 100,
        available_at: datetime | None = None,
        max_attempts: int = 8,
    ) -> Job | None:
        existing = await self._session.execute(
            select(Job).where(Job.idempotency_key == idempotency_key)
        )
        if existing.scalar_one_or_none() is not None:
            return None
        job = Job(
            job_type=job_type,
            payload=payload,
            idempotency_key=idempotency_key,
            priority=priority,
            available_at=available_at or utc_now(),
            max_attempts=max_attempts,
        )
        self._session.add(job)
        await self._session.flush()
        return job

    async def claim_next(self, worker_id: str, lease_seconds: int) -> Job | None:
        now = utc_now()
        result = await self._session.execute(
            select(Job)
            .where(
                Job.state == JobState.PENDING,
                Job.available_at <= now,
            )
            .order_by(Job.priority.asc(), Job.available_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = result.scalar_one_or_none()
        if job is None:
            return None
        job.state = JobState.LEASED
        job.worker_id = worker_id
        job.lease_expires_at = now + timedelta(seconds=lease_seconds)
        job.fencing_token += 1
        job.attempt_count += 1
        job.last_heartbeat_at = now
        await self._session.flush()
        return job

    async def heartbeat(self, job_id: uuid.UUID, fencing_token: int, lease_seconds: int) -> bool:
        now = utc_now()
        result = await self._session.execute(
            update(Job)
            .where(Job.id == job_id, Job.fencing_token == fencing_token)
            .values(
                last_heartbeat_at=now,
                lease_expires_at=now + timedelta(seconds=lease_seconds),
                state=JobState.PROCESSING,
            )
        )
        await self._session.flush()
        return result.rowcount > 0

    async def complete(self, job_id: uuid.UUID, fencing_token: int) -> bool:
        result = await self._session.execute(
            update(Job)
            .where(Job.id == job_id, Job.fencing_token == fencing_token)
            .values(state=JobState.COMPLETED, completed_at=utc_now())
        )
        await self._session.flush()
        return result.rowcount > 0

    async def fail(self, job_id: uuid.UUID, fencing_token: int, error: str) -> bool:
        job = await self._session.get(Job, job_id)
        if job is None or job.fencing_token != fencing_token:
            return False
        if job.attempt_count >= job.max_attempts:
            job.state = JobState.DEAD_LETTERED
        else:
            job.state = JobState.PENDING
            delay = min(2 ** job.attempt_count, 300)
            job.available_at = utc_now() + timedelta(seconds=delay)
        job.last_error = error
        await self._session.flush()
        return True

    async def recover_stale_leases(self, stale_before: datetime) -> int:
        result = await self._session.execute(
            update(Job)
            .where(
                Job.state.in_([JobState.LEASED, JobState.PROCESSING]),
                Job.lease_expires_at < stale_before,
            )
            .values(state=JobState.PENDING, worker_id=None, lease_expires_at=None)
        )
        await self._session.flush()
        return result.rowcount

    async def retry_dead_letters(self, job_type: JobType | None = None) -> int:
        conditions = [Job.state == JobState.DEAD_LETTERED]
        if job_type is not None:
            conditions.append(Job.job_type == job_type)
        result = await self._session.execute(
            update(Job)
            .where(*conditions)
            .values(state=JobState.PENDING, attempt_count=0, available_at=utc_now())
        )
        await self._session.flush()
        return result.rowcount

    async def get(self, job_id: uuid.UUID) -> Job | None:
        return await self._session.get(Job, job_id)

    async def status_counts(self) -> dict[str, int]:
        result = await self._session.execute(select(Job.state, Job.id))
        counts: dict[str, int] = {}
        for state, _ in result.all():
            counts[state.value] = counts.get(state.value, 0) + 1
        return counts
