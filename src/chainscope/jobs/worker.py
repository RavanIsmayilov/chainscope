import asyncio
import uuid
from datetime import timedelta

import structlog

from chainscope.common.enums import JobState, JobType
from chainscope.common.types import utc_now
from chainscope.config import Settings
from chainscope.database import Database
from chainscope.jobs.handlers import (
    handle_address_aggregate_update,
    handle_alert_delivery,
    handle_graph_pattern_analysis,
    handle_historical_recalculation,
    handle_risk_evaluation,
)
from chainscope.models.job import Job
from chainscope.repositories.job import JobRepository

logger = structlog.get_logger(__name__)


class JobWorker:
    def __init__(self, database: Database, settings: Settings, worker_id: str | None = None) -> None:
        self._database = database
        self._settings = settings
        self._worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self._stop_event = asyncio.Event()
        self._semaphore = asyncio.Semaphore(settings.worker_concurrency)

    def request_shutdown(self) -> None:
        self._stop_event.set()

    async def _dispatch(self, job: Job) -> None:
        async with self._database.session_scope() as session:
            try:
                if job.job_type == JobType.ADDRESS_AGGREGATE_UPDATE:
                    await handle_address_aggregate_update(session, job.payload)
                elif job.job_type == JobType.RISK_EVALUATION:
                    await handle_risk_evaluation(session, self._settings, job.payload)
                elif job.job_type == JobType.GRAPH_PATTERN_ANALYSIS:
                    await handle_graph_pattern_analysis(session, self._settings, job.payload)
                elif job.job_type == JobType.ALERT_DELIVERY:
                    await handle_alert_delivery(session, self._settings, job.payload)
                elif job.job_type == JobType.HISTORICAL_RECALCULATION:
                    await handle_historical_recalculation(session, job.payload)
                else:
                    logger.warning("no_handler_for_job_type", job_type=job.job_type.value)

                repository = JobRepository(session)
                await repository.complete(job.id, job.fencing_token)
            except Exception as exc:
                logger.error("job_failed", job_id=str(job.id), error=str(exc))
                async with self._database.session_scope() as fail_session:
                    repository = JobRepository(fail_session)
                    await repository.fail(job.id, job.fencing_token, str(exc))

    async def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            async with self._semaphore:
                async with self._database.session_scope() as session:
                    repository = JobRepository(session)
                    job = await repository.claim_next(self._worker_id, self._settings.job_lease_seconds)
                if job is None:
                    await asyncio.sleep(self._settings.worker_poll_interval_seconds)
                    continue
                await self._dispatch(job)

    async def run(self) -> None:
        logger.info("worker_starting", worker_id=self._worker_id)
        await self._worker_loop()

    async def recover_stale_leases(self) -> int:
        async with self._database.session_scope() as session:
            repository = JobRepository(session)
            stale_before = utc_now() - timedelta(seconds=1)
            return await repository.recover_stale_leases(stale_before)
