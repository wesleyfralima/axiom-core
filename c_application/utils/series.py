"""The open occurrences of recurring series."""

from collections import defaultdict
from datetime import UTC, datetime

from b_domain.entities import Task
from b_domain.ports.repositories.filters import TaskFilter
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.value_objects import TaskId, TaskStatus, UserId


async def open_occurrences(
    uow: UnitOfWork, user_id: UserId, series_id: TaskId | None = None
) -> dict[TaskId, list[Task]]:
    """Each series' open occurrences that repeat, by due date — one, normally
    (a reopened one is a one-off, and a subtask goes with its parent).

    Args:
        uow (UnitOfWork): Where they are.
        user_id (UserId): Whose.
        series_id (TaskId | None): Only this series.
    """
    found: dict[TaskId, list[Task]] = defaultdict(list)
    for task in await uow.tasks.list(
        TaskFilter(
            user_id=user_id,
            exclude_statuses=TaskStatus.closed(),
            in_series=True,
            series_id=series_id,
            limit=10_000,
        )
    ):
        if (
            task.series_id is not None
            and task.recurrence is not None
            and task.parent_id is None
        ):
            found[task.series_id].append(task)
    for tasks in found.values():
        tasks.sort(key=lambda t: (moment(t), str(t.id)))
    return dict(found)


async def goes_on_without(uow: UnitOfWork, task: Task, user_id: UserId) -> bool:
    """Whether another occurrence of a repeating task's series is open."""
    if task.recurrence is None or task.series_id is None:
        return False
    series = await open_occurrences(uow, user_id, task.series_id)
    return any(t.id != task.id for t in series.get(task.series_id, []))


def moment(task: Task) -> datetime:
    """The slot an occurrence is for — its due date before any snooze — to
    compare it with others of its series (a floating one, by its wall-clock
    time)."""
    due = task.snoozed_from or task.due_date
    if due is None:
        return datetime.min.replace(tzinfo=UTC)
    return (
        due.value.astimezone(UTC) if due.value.tzinfo else due.value.replace(tzinfo=UTC)
    )
