"""Whether a device is behind the others, to tell where the user looks."""

from datetime import datetime, timedelta

from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.value_objects.identifiers import UserId
from b_domain.value_objects.sync import SyncState
from c_application.dtos.sync_dtos import SyncBehindDTO

OLD_AFTER = timedelta(hours=24)
"""A sync older than this is told (owner, 2026-12-22)."""


async def sync_behind(
    uow: UnitOfWork, user_id: UserId, now: datetime
) -> SyncBehindDTO | None:
    """What to tell of the sync, if anything: it failed with changes still
    waiting, or the last one that went through is old. A failure with nothing
    to send is not told — the next one is as good — until it is old too."""
    state: SyncState | None = await uow.sync.state()
    if state is None or state.account_id != user_id.value:
        return None
    pending: int = await uow.sync.count_pending()
    old: bool = state.last_sync_at is None or now - state.last_sync_at >= OLD_AFTER
    if not old and not (state.last_error and pending):
        return None
    return SyncBehindDTO(
        last_sync_at=state.last_sync_at,
        old=old,
        pending=pending,
        error=state.last_error,
    )
