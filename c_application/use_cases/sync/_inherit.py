"""An edit made on one device while another one closed the task.

An edit goes on to the next occurrences: the one made when the task closes
copies it. A device that closed the task without knowing of the edit made the
next one as the task was before it — so, once both are known, the next one
takes it, and so on along the series.

Every device works it out from the same history and gives the same values.
They are not changes of this device: nothing is sent, and an edit of the next
one itself, whenever it arrives, wins over them.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping
from typing import Any

from b_domain.entities import Task
from b_domain.ports.repositories.filters import TaskFilter
from b_domain.ports.unit_of_work import UnitOfWork
from b_domain.services.sync_merge import MergePlan, RowChange
from b_domain.value_objects.enums import TaskStatus
from b_domain.value_objects.identifiers import TaskId, UserId
from b_domain.value_objects.sync import SyncEntity
from b_domain.value_objects.task_history import TaskAction, TaskHistoryEntry

_FIELDS: dict[str, tuple[str, str]] = {
    "title": ("title", "title"),
    "description": ("description", "description"),
    "priority": ("priority", "priority"),
    "energy": ("energy", "required_energy_level"),
    "context": ("context_id", "context_id"),
    "estimate": ("estimate", "estimated_duration_minutes"),
    "strict": ("strict", "strict_due"),
    "tags": ("tags", "tags"),
}
"""What goes on to the next occurrence as it is: the name of an edit's change
→ its key in ``Task.snapshot`` and the field as it syncs. The due date and the
rule are not here: the next one's come from them, they are not copies."""


async def hand_on_edits(
    uow: UnitOfWork, touched: Collection[TaskId], user_id: UserId
) -> int:
    """Give next occurrences the edits their previous ones had.

    Args:
        uow (UnitOfWork): Where they are, with no change of its own waiting:
            what is written here is not this device's change.
        touched (Collection[TaskId]): The tasks the sync brought news of.
        user_id (UserId): The account.

    Returns:
        int: How many occurrences changed.
    """
    every: dict[TaskId, Task] = {
        t.id: t
        for t in await uow.tasks.list(
            TaskFilter(user_id=user_id, in_series=True, deleted=None, limit=1_000_000)
        )
        if t.parent_id is None
    }
    touched_series: set[TaskId | None] = {
        every[task_id].series_id for task_id in touched if task_id in every
    }
    tasks: dict[TaskId, Task] = {
        task_id: task
        for task_id, task in every.items()
        if task.series_id in touched_series
    }
    following: dict[TaskId, Task] = {
        task_id: tasks[task.next_occurrence_id()]
        for task_id, task in tasks.items()
        if task.next_occurrence_id() in tasks
    }
    if not following:
        return 0

    edits: dict[TaskId, list[TaskHistoryEntry]] = defaultdict(list)
    for entry in await uow.task_history.list_for_tasks(list(tasks), user_id):
        if entry.action == TaskAction.EDITED and entry.previous is not None:
            edits[entry.task_id].append(entry)

    rows: list[RowChange] = []
    # From the first of each series on: what one takes, it hands on
    later: set[TaskId] = {t.id for t in following.values()}
    for first in [t for t in following if t not in later]:
        handed: dict[str, Any] = {}
        task: Task | None = tasks[first]
        while task is not None:
            handed = _handed_on(task, edits[task.id], handed)
            task = following.get(task.id)
            if task is None or task.deleted_at is not None:
                break
            own: set[str] = _edited(edits[task.id])
            now: dict[str, Any] = task.snapshot()
            changed: dict[str, Any] = {
                name: value
                for name, value in handed.items()
                if name not in own and now[_FIELDS[name][0]] != value
            }
            if changed:
                rows.append(
                    RowChange(
                        entity=SyncEntity.TASK,
                        entity_id=task.id.value,
                        fields={
                            _FIELDS[name][1]: _as_synced(name, value)
                            for name, value in changed.items()
                        },
                    )
                )
    if rows:
        await uow.sync.apply(MergePlan(rows=rows))
    return len(rows)


def _handed_on(
    task: Task, edits: list[TaskHistoryEntry], taken: Mapping[str, Any]
) -> dict[str, Any]:
    """The fields a task's next occurrence takes from it: the ones edited
    while it was open and repeated, and the ones it took itself.

    An edit made after it closed is of that occurrence alone: the field goes
    on as it was before the first of those.
    """
    going: set[str] = set()
    alone: dict[str, Any] = {}
    for entry in sorted(edits, key=lambda e: (e.occurred_at, e.entry_id)):
        before: Mapping[str, Any] = entry.previous or {}
        open_and_repeats: bool = (
            not TaskStatus(before["status"]).is_closed
            and before["recurrence"] is not None
        )
        for name in _edited([entry]):
            key: str = _FIELDS[name][0]
            if open_and_repeats:
                going.add(name)
            elif key in before:
                alone.setdefault(name, before[key])
    now: dict[str, Any] = task.snapshot()
    handed: dict[str, Any] = dict(taken) | {
        name: alone.get(name, now[_FIELDS[name][0]]) for name in going
    }
    if task.average_duration_minutes:
        # The measured average takes the estimate's place
        handed.pop("estimate", None)
    return handed


def _edited(edits: list[TaskHistoryEntry]) -> set[str]:
    """What the edits changed, of what goes on."""
    return {c.field for e in edits for c in e.changes if c.field in _FIELDS}


def _as_synced(name: str, value: Any) -> Any:
    """A snapshot's value as the field travels."""
    if name == "tags":
        return f" {' '.join(value)} " if value else ""
    return value
