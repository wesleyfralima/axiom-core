"""What the devices' changes, put together, leave broken — and only then."""

from collections.abc import Collection
from uuid import UUID

from b_domain.entities import Task
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.value_objects.identifiers import TaskId, UserId
from b_domain.value_objects.sync import SyncEntity
from b_domain.value_objects.task_history import TaskAction, TaskHistoryEntry


def tasks_of(change_entity: SyncEntity, entity_id: UUID, create: object) -> set[TaskId]:
    """The task a row change is about: itself, or the one of a history entry."""
    if change_entity is SyncEntity.TASK:
        return {TaskId(entity_id)}
    if change_entity is SyncEntity.TASK_HISTORY and isinstance(create, dict):
        task_id: object = create.get("task_id")
        if isinstance(task_id, str):
            return {TaskId.from_string(task_id)}
    return set()


async def bring_back_undone(
    uow: UnitOfWork, touched: Collection[TaskId], user_id: UserId
) -> int:
    """Bring back the tasks one device undid and another one made too.

    Two devices close the same occurrence, so both make the next one — one
    row. One of them undoes its closing, and the next occurrence goes with
    it; the other's closing stands, and its series would end there without
    anybody asking. The row comes back. One the user deleted stays deleted.

    It is this device's change, so it syncs; every device decides the same.

    Args:
        uow (UnitOfWork): Where they are.
        touched (Collection[TaskId]): The tasks the sync brought news of.
        user_id (UserId): The account.

    Returns:
        int: How many came back.
    """
    count: int = 0
    for task_id in touched:
        task: Task | None = await uow.tasks.get_by_id(task_id, user_id)
        if task is None or task.deleted_at is None:
            continue
        history: list[TaskHistoryEntry] = await uow.task_history.list_for_task(
            task_id, user_id
        )
        undone: set[UUID | None] = {
            e.undoes for e in history if e.action == TaskAction.UNDONE
        }
        if any(
            e.action == TaskAction.DELETED and e.entry_id not in undone for e in history
        ):
            continue
        if any(
            e.action == TaskAction.CREATED
            and e.caused_by is not None
            and e.caused_by not in undone
            for e in history
        ):
            task.deleted_at = None
            await uow.tasks.update(task)
            count += 1
    return count
