import asyncio
import uuid
from datetime import UTC, datetime

import structlog
import typer

from chainscope.blockchain.rpc_client import JsonRpcClient
from chainscope.common.enums import JobType
from chainscope.config import get_settings
from chainscope.config.networks import load_networks
from chainscope.database import init_database
from chainscope.indexing.gap_detector import detect_gaps
from chainscope.indexing.indexer import Indexer
from chainscope.jobs.queue import JobQueue
from chainscope.jobs.worker import JobWorker
from chainscope.models.user import User
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.job import JobRepository
from chainscope.risk.evaluation_service import RiskEvaluationService
from chainscope.security.password import hash_password
from chainscope.services.address_service import AddressAggregationService

logger = structlog.get_logger(__name__)

app = typer.Typer(help="ChainScope administrative CLI")


def _load_networks() -> dict:
    settings = get_settings()
    return load_networks(settings.networks_config_path)


@app.command()
def create_user(
    email: str = typer.Option(...),
    password: str = typer.Option(..., prompt=True, hide_input=True),
    display_name: str = typer.Option(...),
    yes: bool = typer.Option(False, "--yes"),
) -> None:
    if not yes:
        typer.confirm(f"Create user {email}?", abort=True)

    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            user = User(
                email=email.lower(),
                password_hash=hash_password(password),
                display_name=display_name,
                is_active=True,
            )
            session.add(user)
        await database.dispose()
        typer.echo(f"created user {email}")

    asyncio.run(_run())


@app.command()
def seed_dev_data(yes: bool = typer.Option(False, "--yes")) -> None:
    if not yes:
        typer.confirm("Seed fictional development data?", abort=True)

    async def _run() -> None:
        from chainscope.cli.seed import seed_development_data

        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            seeded = await seed_development_data(session)
        await database.dispose()
        typer.echo("seeded fictional development data" if seeded else "data is already there")

    asyncio.run(_run())


@app.command()
def validate_network(network_id: str = typer.Option(...)) -> None:
    networks = _load_networks()
    network = networks.get(network_id)
    if network is None:
        typer.echo(f"network {network_id} not found in configuration", err=True)
        raise typer.Exit(1)
    typer.echo(f"network {network_id} configuration is valid: chain_id={network.chain_id}")


@app.command()
def check_rpc(network_id: str = typer.Option(...)) -> None:
    networks = _load_networks()
    network = networks.get(network_id)
    if network is None:
        typer.echo(f"network {network_id} not found", err=True)
        raise typer.Exit(1)

    async def _run() -> None:
        client = JsonRpcClient(network)
        try:
            await client.validate_chain_id()
            latest = await client.get_latest_block_number()
            typer.echo(f"rpc reachable, latest block={latest}")
        finally:
            await client.close()

    asyncio.run(_run())


@app.command()
def start_indexer(network_id: str = typer.Option(...)) -> None:
    networks = _load_networks()
    network = networks.get(network_id)
    if network is None:
        typer.echo(f"network {network_id} not found", err=True)
        raise typer.Exit(1)

    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        indexer = Indexer(
            database,
            network,
            settings.max_reorg_depth,
            settings.indexer_batch_size,
            settings.indexer_max_concurrency,
            settings.indexer_poll_interval_seconds,
        )
        try:
            await indexer.run()
        finally:
            await database.dispose()

    asyncio.run(_run())


@app.command()
def start_worker() -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        worker = JobWorker(database, settings)
        try:
            await worker.run()
        finally:
            await database.dispose()

    asyncio.run(_run())


@app.command()
def backfill(
    network_id: str = typer.Option(...),
    start_block: int = typer.Option(...),
    end_block: int = typer.Option(...),
    yes: bool = typer.Option(False, "--yes"),
) -> None:
    if not yes:
        typer.confirm(f"Backfill {network_id} blocks {start_block}-{end_block}?", abort=True)
    networks = _load_networks()
    network = networks.get(network_id)
    if network is None:
        typer.echo(f"network {network_id} not found", err=True)
        raise typer.Exit(1)

    async def _run() -> None:
        from chainscope.indexing.sync_service import ChainSyncService

        settings = get_settings()
        database = init_database(settings)
        client = JsonRpcClient(network)
        try:
            await client.validate_chain_id()
            async with database.session_scope() as session:
                sync_service = ChainSyncService(
                    network, client, session, settings.max_reorg_depth, settings.indexer_max_concurrency
                )
                await sync_service.sync_forward(start_block, end_block)
        finally:
            await client.close()
            await database.dispose()
        typer.echo(f"backfilled {network_id} blocks {start_block}-{end_block}")

    asyncio.run(_run())


@app.command()
def detect_gaps_cmd(
    network_id: str = typer.Option(...),
    start_block: int = typer.Option(...),
    end_block: int = typer.Option(...),
) -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            repository = BlockRepository(session)
            gaps = await detect_gaps(repository, network_id, start_block, end_block)
        await database.dispose()
        if not gaps:
            typer.echo("no gaps detected")
        for gap in gaps:
            typer.echo(f"gap: {gap.start_block}-{gap.end_block}")

    asyncio.run(_run())


@app.command()
def repair_gap(
    network_id: str = typer.Option(...),
    start_block: int = typer.Option(...),
    end_block: int = typer.Option(...),
    yes: bool = typer.Option(False, "--yes"),
) -> None:
    if not yes:
        typer.confirm(f"Repair gap {network_id} {start_block}-{end_block}?", abort=True)
    backfill(network_id=network_id, start_block=start_block, end_block=end_block, yes=True)


@app.command()
def recalculate_address(
    network_id: str = typer.Option(...), address: str = typer.Option(...)
) -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            service = AddressAggregationService(session)
            await service.recalculate(network_id, address)
        await database.dispose()
        typer.echo(f"recalculated aggregates for {address} on {network_id}")

    asyncio.run(_run())


@app.command()
def reevaluate_rule(
    workspace_id: str = typer.Option(...),
    network_id: str = typer.Option(...),
    address: str = typer.Option(...),
) -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            service = RiskEvaluationService(session)
            findings = await service.evaluate_address(uuid.UUID(workspace_id), network_id, address)
        await database.dispose()
        typer.echo(f"generated {len(findings)} findings for {address}")

    asyncio.run(_run())


@app.command()
def recover_stale_jobs() -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            repository = JobRepository(session)
            recovered = await repository.recover_stale_leases(datetime.now(UTC))
        await database.dispose()
        typer.echo(f"recovered {recovered} stale jobs")

    asyncio.run(_run())


@app.command()
def retry_dead_letters(job_type: str = typer.Option(None)) -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            repository = JobRepository(session)
            requested_type = JobType(job_type) if job_type else None
            retried = await repository.retry_dead_letters(requested_type)
        await database.dispose()
        typer.echo(f"retried {retried} dead-lettered jobs")

    asyncio.run(_run())


@app.command()
def indexer_status(network_id: str = typer.Option(...)) -> None:
    async def _run() -> None:
        settings = get_settings()
        database = init_database(settings)
        async with database.session_scope() as session:
            repository = CheckpointRepository(session)
            checkpoint = await repository.get(network_id)
        await database.dispose()
        if checkpoint is None:
            typer.echo("no checkpoint found")
            return
        typer.echo(
            f"network={network_id} latest_indexed={checkpoint.latest_indexed_block} "
            f"latest_observed={checkpoint.latest_observed_block} "
            f"canonical_epoch={checkpoint.canonical_epoch} degraded={checkpoint.degraded}"
        )

    asyncio.run(_run())


def indexer_entrypoint() -> None:
    import sys

    sys.argv = [sys.argv[0], "start-indexer", *sys.argv[1:]]
    app()


def worker_entrypoint() -> None:
    import sys

    sys.argv = [sys.argv[0], "start-worker", *sys.argv[1:]]
    app()


if __name__ == "__main__":
    app()
