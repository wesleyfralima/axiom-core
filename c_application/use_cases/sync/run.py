from dataclasses import replace
from uuid import UUID

from b_domain.exceptions.sync import SyncException
from b_domain.ports.providers import ClockProvider
from b_domain.ports.sync_transport import PullPage, SyncTransport
from b_domain.ports.use_case import UowFactoryType, UseCase
from b_domain.services.sync_merge import MergePlan, plan_merge
from b_domain.value_objects.identifiers import TaskId, UserId
from b_domain.value_objects.sync import Hlc, SyncOperation, SyncState
from c_application.dtos.sync_dtos import (
    RunSyncInputDTO,
    RunSyncOutputDTO,
    UnsettledDTO,
)
from c_application.use_cases.sync._common import joined_state
from c_application.use_cases.sync._inherit import hand_on_edits
from c_application.use_cases.sync._mend import bring_back_undone, tasks_of
from c_application.use_cases.sync._unsettled import find_unsettled, take_note


class RunSyncUseCase(UseCase[RunSyncInputDTO, RunSyncOutputDTO]):
    """Sync now: push what this device changed, then pull the others'.

    The network calls run outside any transaction; each batch pushed is
    forgotten, and each page pulled is applied with the cursor, in one
    transaction — a sync cut in half goes on where it stopped. A failure is
    kept in the state (``sync status`` shows it) and raised.
    """

    def __init__(
        self,
        uow_factory: UowFactoryType,
        clock: ClockProvider,
        transport: SyncTransport,
    ):
        super().__init__(uow_factory, clock)
        self.transport = transport

    async def execute(self, request: RunSyncInputDTO) -> RunSyncOutputDTO:
        """Push, then pull.

        Raises:
            NotJoinedError: If the device does not sync.
            NotThisAccountError: If the user is not the account it syncs.
            SyncUnavailableError: If the server cannot be reached.
            SyncRefusedError: If the server refuses the device.
        """
        async with self.uow as uow:
            state: SyncState = await joined_state(uow, request.user_id)

        try:
            pushed: int = await self._push(state.server_url, request)
            pulled, changed, dropped = await self._pull(state.server_url, request)
            # What the pull made this device change goes up now, not next time
            pushed += await self._push(state.server_url, request)
        except SyncException as e:
            async with self.uow as uow:
                failed: SyncState = await joined_state(uow)
                await uow.sync.save_state(replace(failed, last_error=str(e)))
            raise
        finally:
            await self.transport.close()

        async with self.uow as uow:
            done: SyncState = await joined_state(uow)
            await uow.sync.save_state(
                replace(done, last_sync_at=self.clock.now(), last_error=None)
            )
            pending: int = await uow.sync.count_pending()
            unsettled: list[UnsettledDTO] = await find_unsettled(
                uow, UserId(done.account_id), self.clock.now()
            )

        return RunSyncOutputDTO(
            pushed=pushed,
            pulled=pulled,
            changed=changed,
            dropped=dropped,
            pending=pending,
            unsettled=unsettled,
        )

    async def _push(self, server_url: str, request: RunSyncInputDTO) -> int:
        """Send the waiting operations, a batch at a time; how many went."""
        pushed: int = 0
        while True:
            async with self.uow as uow:
                batch: list[SyncOperation] = await uow.sync.pending(request.batch)
            if not batch:
                return pushed
            await self.transport.push(server_url, request.token, batch)
            async with self.uow as uow:
                await uow.sync.forget([op.op_id for op in batch])
            pushed += len(batch)
            if len(batch) < request.batch:
                return pushed

    async def _pull(
        self, server_url: str, request: RunSyncInputDTO
    ) -> tuple[int, int, int]:
        """Apply the other devices' operations, a page at a time; how many
        came, how many rows changed, how many were dropped.

        Once they are in (all, or the ones before the connection fell), what
        they leave broken together is mended, and what they did not keep of
        this device's is noted — never halfway through: a later page may say
        why.
        """
        touched: set[TaskId] = set()
        overruled: dict[UUID, str] = {}
        try:
            return await self._pull_pages(server_url, request, touched, overruled)
        finally:
            if touched:
                async with self.uow as uow:
                    state: SyncState = await joined_state(uow)
                    await bring_back_undone(uow, touched, UserId(state.account_id))
                async with self.uow as uow:
                    await hand_on_edits(uow, touched, UserId(state.account_id))
                async with self.uow as uow:
                    await take_note(uow, touched, overruled, self.clock.now())

    async def _pull_pages(
        self,
        server_url: str,
        request: RunSyncInputDTO,
        touched: set[TaskId],
        overruled: dict[UUID, str],
    ) -> tuple[int, int, int]:
        """The pages themselves; the tasks they bring news of go into
        ``touched``, what they did not keep into ``overruled``."""
        pulled = changed = dropped = 0
        while True:
            async with self.uow as uow:
                cursor: int = (await joined_state(uow)).cursor
            page: PullPage = await self.transport.pull(
                server_url, request.token, cursor, request.batch
            )
            async with self.uow as uow:
                state: SyncState = await joined_state(uow)
                # Our own operations come back too: they change nothing
                theirs: list[SyncOperation] = [
                    op for op in page.operations if op.device_id != state.device_id.hex
                ]
                plan: MergePlan = plan_merge(
                    theirs,
                    await uow.sync.clocks(theirs),
                    await uow.sync.statuses(theirs),
                    state.device_id,
                )
                await uow.sync.apply(plan)
                clock: Hlc = (
                    state.clock.receive(plan.latest, self.clock.now())
                    if plan.latest is not None
                    else state.clock
                )
                await uow.sync.save_state(
                    replace(state, clock=clock, cursor=page.cursor)
                )
            for row in plan.rows:
                touched |= tasks_of(row.entity, row.entity_id, row.create)
            overruled.update(plan.overruled)
            pulled += len(theirs)
            changed += len(plan.rows)
            dropped += len(plan.dropped)
            if not page.more:
                return pulled, changed, dropped
