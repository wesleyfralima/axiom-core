"""Domain events → task history entries (the unit of work records them)."""

from a_core import DomainEvent
from b_domain.events.task_events import (
    TaskArchivedEvent,
    TaskCancelledEvent,
    TaskCompletedEvent,
    TaskCreatedEvent,
    TaskDeletedEvent,
    TaskEditedEvent,
    TaskPausedEvent,
    TaskReopenedEvent,
    TaskRestoredEvent,
    TaskSnoozedEvent,
    TaskStartedEvent,
    TaskUndoneEvent,
)
from b_domain.value_objects.task_history import (
    SERIES_ENDS,
    FieldChange,
    TaskAction,
    TaskHistoryEntry,
)

_ACTIONS: dict[type[DomainEvent], TaskAction] = {
    TaskCreatedEvent: TaskAction.CREATED,
    TaskEditedEvent: TaskAction.EDITED,
    TaskCompletedEvent: TaskAction.COMPLETED,
    TaskCancelledEvent: TaskAction.CANCELLED,
    TaskReopenedEvent: TaskAction.REOPENED,
    TaskArchivedEvent: TaskAction.ARCHIVED,
    TaskDeletedEvent: TaskAction.DELETED,
    TaskRestoredEvent: TaskAction.RESTORED,
    TaskUndoneEvent: TaskAction.UNDONE,
    TaskStartedEvent: TaskAction.STARTED,
    TaskPausedEvent: TaskAction.PAUSED,
    TaskSnoozedEvent: TaskAction.SNOOZED,
}


def history_entry(event: DomainEvent) -> TaskHistoryEntry | None:
    """The history entry an event means, or None for events of other kinds.

    Args:
        event (DomainEvent): Any event a tracked entity recorded.

    Returns:
        TaskHistoryEntry | None: The entry, when the event is about a task
        and says whose it is.
    """
    action: TaskAction | None = _ACTIONS.get(type(event))
    task_id = getattr(event, "task_id", None)
    user_id = getattr(event, "user_id", None)
    if action is None or task_id is None or user_id is None:
        return None

    changes: tuple[FieldChange, ...] = ()
    if isinstance(event, TaskEditedEvent | TaskSnoozedEvent):
        changes = tuple(
            FieldChange(field=name, before=values[0], after=values[1])
            for name, values in event.changes.items()
        )
    note: str | None = None
    if isinstance(event, TaskCancelledEvent) and event.end_series:
        note = SERIES_ENDS
    if isinstance(event, TaskDeletedEvent):
        note = event.title
    if isinstance(event, TaskUndoneEvent):
        note = event.action
    if isinstance(event, TaskPausedEvent):
        note = (
            f"Timer discarded: {event.minutes} min not counted."
            if event.discarded
            else f"{event.minutes} min"
        )
    if isinstance(event, TaskSnoozedEvent) and event.keeps_both:
        note = "Both kept: it left its series, which moved on."

    caused_by = getattr(event, "caused_by", None)
    undoes = getattr(event, "undoes", None)

    return TaskHistoryEntry(
        task_id=task_id,
        user_id=user_id,
        occurred_at=event.occurred_at,
        action=action,
        changes=changes,
        note=note,
        entry_id=event.id.value,
        previous=getattr(event, "previous", None),
        caused_by=caused_by.value if caused_by is not None else None,
        undoes=undoes.value if undoes is not None else None,
    )
