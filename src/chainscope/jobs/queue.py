from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import JobType
from chainscope.models.job import Job
from chainscope.repositories.job import JobRepository


class JobQueue:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = JobRepository(session)

    async def enqueue(
        self,
        job_type: JobType,
        payload: dict,
        idempotency_key: str,
        priority: int = 100,
        max_attempts: int = 8,
    ) -> Job | None:
        return await self._repository.enqueue(
            job_type, payload, idempotency_key, priority, max_attempts=max_attempts
        )
