from dataclasses import dataclass, field
from datetime import date, datetime

from a_core import DTO
from b_domain.value_objects.enums import EnergyLevel
from c_application.dtos.context_dtos import ContextOutputDTO
from c_application.dtos.recurrence_dtos import RecurrenceInputDTO, RecurrenceOutputDTO
from c_application.utils.date_input import DateInput


@dataclass(frozen=True, kw_only=True)
class CreateTaskInputDTO(DTO):
    """Data Transfer Object for creating a new Task.

    This DTO is used when a new task is being created. It contains
    all the necessary information to initialize a task entity.
    """

    # Core identifiers
    user_id: str
    title: str
    description: str = ""

    # Priority and energy requirements (no priority: the user's default)
    priority: int | None = None
    required_energy_level: int = EnergyLevel.BALANCED.value

    # GTD context: its name or ID prefix (none: the user's active context)
    context_id: str | None = None

    # How long it is expected to take (None: the default)
    estimated_minutes: int | None = None

    # Tags ("#" optional; a text may hold several: "home, urgent")
    tags: list[str] = field(default_factory=list)
    # With no context_id: False leaves the task without one even when the
    # user has an active context (quick capture to the inbox)
    use_active_context: bool = True

    # Due date: a datetime, a date (gets the user's default due time) or an
    # expression such as "tomorrow 14:00" (see c_application/utils/date_input)
    due_date: DateInput | None = None
    is_floating: bool = True
    timezone: str | None = None
    # The due date is a hard deadline (late right after it); otherwise it is
    # when the task starts, late only after its estimate
    strict_due: bool = False

    # Hierarchy and dependencies (a subtask: see AddSubtasksInputDTO)
    parent_id: str | None = None
    depends_on: set[str] = field(default_factory=set)

    # Recurrence configuration
    recurrence: RecurrenceInputDTO | None = None

    # The ID it will have, a UUID of whoever asks: a phone with no connection
    # makes the task before anybody knows, and changes it (None: a new one)
    task_id: str | None = None


@dataclass(frozen=True, kw_only=True)
class AddSubtasksInputDTO(DTO):
    """Add subtasks to a task: its checklist, one task per title.

    What is not given comes from the parent (due date, priority, context);
    what is given is refused beyond it (due later, priority higher).
    """

    user_id: str
    # The parent: its ID or ID prefix
    parent_id: str
    titles: list[str]
    description: str = ""
    priority: int | None = None
    required_energy_level: int = EnergyLevel.BALANCED.value
    # How long each is expected to take (None: the default)
    estimated_minutes: int | None = None
    tags: list[str] = field(default_factory=list)
    due_date: DateInput | None = None


@dataclass(frozen=True, kw_only=True)
class UpdateTaskInputDTO(DTO):
    """Data Transfer Object for updating an existing Task.

    This DTO is used when updating an existing task. It allows
    partial updates, meaning only the provided fields will be changed.
    """

    # Core identifiers
    task_id_prefix: str
    user_id: str

    # Editable fields (optional for partial updates)
    title: str | None = None
    description: str | None = None
    priority: str | None = None

    # Context: its name or ID prefix; remove_context takes it out of any
    context_id: str | None = None
    remove_context: bool = False
    # Energy: a level name or number ("high", 4)
    energy_level: str | int | None = None

    # How long it is expected to take
    estimated_minutes: int | None = None

    # Tags: replace them all (tags), or add and remove some
    tags: list[str] | None = None
    add_tags: list[str] = field(default_factory=list)
    remove_tags: list[str] = field(default_factory=list)

    # Due date: as in CreateTaskInputDTO; remove_due_date clears it
    due_date: DateInput | None = None
    remove_due_date: bool = False
    # Floating (the same hour wherever the user is) or fixed (an instant);
    # alone, the due date it has keeps its hour and is read the other way
    is_floating: bool | None = None
    timezone: str | None = None
    # Whether the due date is a hard deadline (None: as it is)
    strict_due: bool | None = None
    # A recurring task: skip its missed occurrences to the first still on
    # time, or keep them (the default); None leaves it as it is
    catch_up: bool | None = None
    # A done task: the time it really took (statistics only)
    took_minutes: int | None = None

    # Recurrence: a new rule (its start_date defaults to the task's due date,
    # which stays — the occurrences after it follow the new rule), or
    # remove_recurrence to stop repeating
    recurrence: RecurrenceInputDTO | None = None
    remove_recurrence: bool = False

    # Parent: another task's ID prefix (it becomes a subtask of it, brought
    # within it), or remove_parent to make it a task on its own
    parent_id: str | None = None
    remove_parent: bool = False
    # Dependencies (ID prefixes): tasks it waits on, added or removed
    add_dependencies: list[str] = field(default_factory=list)
    remove_dependencies: list[str] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class TaskLinkDTO(DTO):
    """A related task — a parent, a subtask, a dependency — in a few words."""

    id: str
    title: str
    status: str
    due_date: datetime | None = None
    deleted: bool = False


@dataclass(frozen=True, kw_only=True)
class DayLoadDTO(DTO):
    """How full a day is: its open tasks' estimates against the time it has.

    Today, the time left: from now (or the day's start) to the day's end;
    another day, its whole productive day — both minus the user's margin.
    """

    day: date
    # The open tasks' estimates (the late ones too, for today)
    planned_minutes: int
    # The time there is for them
    available_minutes: int
    is_today: bool = False

    @property
    def is_full(self) -> bool:
        """More planned than there is time for."""
        return self.planned_minutes > self.available_minutes


@dataclass(frozen=True, kw_only=True)
class TaskOutputDTO(DTO):
    """Data Transfer Object for returning Task information.

    This DTO is used when returning task details to the client
    or presenter layer. It contains all relevant information
    about a task, including metadata, deadlines, and recurrence display.
    """

    # Core identifiers and metadata
    id: str
    title: str
    description: str | None = None
    status: str
    priority: str

    # Contextual information (the task's GTD context)
    context_id: str | None = None
    context_name: str | None = None
    context_icon: str | None = None
    tags: list[str] = field(default_factory=list)
    required_energy_level: int | None = None
    is_blocked: bool = False

    # Audit timestamps
    created_at: datetime
    updated_at: datetime

    # Hierarchy and deadlines
    parent_id: str | None = None
    # The parent's title (lists show it when the parent is not listed)
    parent_title: str | None = None
    # Relations, filled where a task is shown on its own (show, edit):
    # the parent, the direct subtasks, how many subtasks at any depth are
    # open and exist, what it waits on (done ones kept) and what waits on it
    parent: TaskLinkDTO | None = None
    subtasks: list[TaskLinkDTO] = field(default_factory=list)
    open_subtasks: int = 0
    all_subtasks: int = 0
    waits_on: list[TaskLinkDTO] = field(default_factory=list)
    blocks: list[TaskLinkDTO] = field(default_factory=list)
    # A closed parent: how many subtasks come back with it when reopened
    reopens_with: int = 0
    # A parent with subtasks: the part of its estimate that is its own (on
    # its day; its subtasks count on theirs). None: all of it is its own
    own_minutes: int | None = None
    # The same with the subtasks due with it: how long its place on the
    # calendar is
    here_minutes: int | None = None
    due_date: datetime | None = None
    # The due date is an instant, the same one in every time zone (else the
    # same hour, wherever the user is)
    is_fixed: bool = False
    is_overdue: bool = False

    # Recurrence and scheduling
    recurrence_display: str | None = None
    # The rule as editable fields (None: does not repeat)
    recurrence: RecurrenceOutputDTO | None = None
    next_occurrences: list[datetime] = field(default_factory=list)

    # Focus state (e.g., currently active or highlighted)
    is_in_focus: bool = False

    # A future occurrence of a recurring task, projected: it does not exist
    # yet (``id`` is the current occurrence's)
    is_projected: bool = False

    # When it was completed (None while open, and again after a reopen)
    completed_at: datetime | None = None

    # The series of a recurring task (the first occurrence's ID)
    series_id: str | None = None

    # Time: the estimate, what was measured (timers) and a running timer
    estimated_minutes: int = 30
    # The due date is a hard deadline; ``deadline`` is when the task becomes
    # late (due + estimate, or the due date when strict; a subtask due with
    # its parent: its parent's)
    strict_due: bool = False
    deadline: datetime | None = None
    # The due date it had before it was first snoozed (None: never snoozed)
    snoozed_from: datetime | None = None
    time_spent_minutes: int = 0
    running_since: datetime | None = None

    # What the change did on its own, to tell the user (a subtask brought
    # within its parent, the parent's estimate raised…)
    notes: list[str] = field(default_factory=list)
    # The time it really took, as the user told it (statistics only)
    took_minutes: int | None = None
    # The day the change put it on is full (the user's warnings on)
    full_day: DayLoadDTO | None = None
    # Another occurrence of its series is open and repeats: without this one
    # the series goes on (only when one task is read, ``GetTaskUseCase``)
    series_goes_on: bool = False


@dataclass(frozen=True, kw_only=True)
class SubtasksAddedOutputDTO(DTO):
    """The subtasks just added, and their parent as it is now."""

    parent: TaskOutputDTO
    subtasks: list[TaskOutputDTO]
    notes: list[str] = field(default_factory=list)
    # The parent's day is full (its estimate grew)
    full_day: DayLoadDTO | None = None


@dataclass(frozen=True, kw_only=True)
class CreateTaskOutputDTO(TaskOutputDTO):
    """Output DTO for task creation.

    Represents the result of creating a new task.
    Inherits all fields from TaskOutputDTO.
    """


@dataclass(frozen=True)
class TaskByUserRequest(DTO):
    """Request DTO for fetching a task by user.

    This DTO is used when requesting a specific task associated
    with a given user. It provides the identifiers needed for lookup
    and optionally includes completion metadata.
    """

    # Identifiers
    task_id_prefix: str
    user_id: str

    # Completion metadata: when it was done, as typed ("yesterday 21:00", a
    # wall-clock time where the user is) or an instant; None is now
    completed_at: DateInput | None = None
    # Done: the time it really took, as the user tells it (statistics only)
    took_minutes: int | None = None
    # A recurring task's next occurrence skips the missed ones (True) or
    # keeps them (False) this time; None: as its rule says
    catch_up: bool | None = None


@dataclass(frozen=True, kw_only=True)
class CancelTaskInputDTO(DTO):
    """Request DTO for cancelling one of the user's tasks.

    Attributes:
        task_id_prefix (str): The task's ID or ID prefix.
        user_id (str): The user who owns the task.
        end_series (bool): For a recurring task, end the whole series instead
            of skipping only this occurrence.
        catch_up (bool | None): A recurring task's next occurrence skips the
            missed ones (True) or keeps them (False) this time; None: as its
            rule says.
    """

    task_id_prefix: str
    user_id: str
    end_series: bool = False
    catch_up: bool | None = None


@dataclass(frozen=True, kw_only=True)
class TaskStatusChangedOutputDTO(DTO):
    """The result of reopening, archiving or cancelling a task.

    Attributes:
        task (TaskOutputDTO): The task, already in its new status.
        series_ended (bool): A recurring task was cancelled with
            ``end_series``: no next occurrence comes.
        subtasks_along (int): Its subtasks cancelled or archived with it.
        parent_reopened (str | None): A subtask reopened: its parent's
            title, when the parent was closed and opened along.
        subtasks_reopened (int): A parent reopened: the subtasks it closed
            along with it, opened again with it.
        full_day (DayLoadDTO | None): A subtask cancelled: its parent's
            day, when the parent took its time (every subtask cancelled)
            and the day is full (the user's warnings on).
    """

    task: TaskOutputDTO
    series_ended: bool = False
    subtasks_along: int = 0
    parent_reopened: str | None = None
    subtasks_reopened: int = 0
    full_day: DayLoadDTO | None = None


@dataclass(frozen=True, kw_only=True)
class CompleteTaskOutputDTO(DTO):
    """Composite DTO for the result of completing a task.

    This DTO encapsulates both the completed task and, if applicable,
    the next occurrence generated by recurrence rules.
    """

    # The task that has just been completed
    completed_task: TaskOutputDTO

    # The next occurrence of the task, if recurrence rules apply
    next_occurrence: TaskOutputDTO | None = None

    # Its open subtasks, done along with it
    subtasks_done: int = 0

    # A subtask: its parent, still open, now that none of its subtasks is
    # (the interface asks whether the parent is done too)
    parent_ready: TaskLinkDTO | None = None


@dataclass(frozen=True, kw_only=True)
class GetTaskRequest(DTO):
    """Request DTO for retrieving a specific task.

    This DTO is used when fetching details of a task associated
    with a given user. It supports retrieving multiple upcoming
    occurrences if the task is recurrent.
    """

    # Identifiers
    task_id_prefix: str
    user_id: str

    # How far to project a recurring task's next occurrences: a number of
    # days or a date (None: the user's days_ahead preference)
    ahead: int | DateInput | None = None


@dataclass(frozen=True, kw_only=True)
class ListTasksRequest(DTO):
    """Request DTO for listing tasks with comprehensive filtering and pagination.

    This DTO mirrors the TaskFilter but uses primitive types to decouple
    the Application layer from Domain Value Objects. It allows flexible
    filtering, sorting, and pagination when retrieving tasks.
    """

    # Identifiers
    ids: list[str] | None = None
    user_id: str
    parent_id: str | None = None

    # Status & Priority
    status: str | None = None
    # False hides done/cancelled; archived ones only show when asked by status
    include_closed: bool = True
    priority: str | None = None

    # GTD & Organization (context: its name or ID prefix)
    context_id: str | None = None
    # Without context_id, limit the list to the user's active context (if any)
    use_active_context: bool = False
    max_energy: int | None = None
    complexity: str | None = None
    # Only tasks with every one of these tags
    tags: list[str] = field(default_factory=list)
    # The inbox instead: open tasks with no due date and no context, in any
    # context (the active one does not limit it)
    inbox: bool = False

    # Behavior Flags
    include_blocked: bool = True  # Maps to is_blocked in TaskFilter
    is_recurring: bool | None = None
    only_roots: bool = False

    # Temporal Filters (Task Specific); a date alone means its midnight
    due_before: DateInput | None = None
    due_after: DateInput | None = None
    # Due on that day, from its first minute to its last ("today",
    # "2026-09-28"); not with due_before/due_after
    due_on: DateInput | None = None

    # Project recurring tasks' future occurrences up to a number of days or a
    # date (None: the user's days_ahead preference; 0: only today)
    ahead: int | DateInput | None = None

    # The deleted tasks instead (restorable until purged); nothing projected
    deleted: bool = False

    # Pagination (from BaseFilter)
    limit: int = 100
    offset: int = 0

    # Auditing Filters (from BaseFilter)
    created_after: datetime | None = None
    created_before: datetime | None = None
    updated_after: datetime | None = None
    updated_before: datetime | None = None


@dataclass(frozen=True)
class TaskListOutputDTO(DTO):
    """Output DTO representing a list of tasks.

    This DTO is used when returning a collection of tasks to the client
    or presenter layer. It encapsulates multiple task details in a single
    response, typically after applying filters or pagination.
    """

    # Collection of task output DTOs
    tasks: list[TaskOutputDTO]

    # The context the list is limited to (requested, or the active one);
    # None when the list spans every context
    context: ContextOutputDTO | None = None

    # Future occurrences of the listed recurring tasks, not created yet
    # (``is_projected``), up to the horizon; sorted by due date
    projected: list[TaskOutputDTO] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class FieldChangeDTO(DTO):
    """One field of an edit: before and after, as text (dates in ISO 8601)."""

    field: str
    before: str | None
    after: str | None


@dataclass(frozen=True, kw_only=True)
class TaskHistoryEntryDTO(DTO):
    """One change to a task.

    Attributes:
        occurred_at (datetime): When it happened.
        action (str): created, edited, completed, cancelled, reopened,
            archived or deleted.
        changes (list[FieldChangeDTO]): For an edit, what changed.
        note (str | None): Anything else worth saying.
        task_id (str | None): The task it happened to: in a series' history,
            one of its occurrences.
        due_date (datetime | None): When that one is due now.
    """

    occurred_at: datetime
    action: str
    changes: list[FieldChangeDTO] = field(default_factory=list)
    note: str | None = None
    task_id: str | None = None
    due_date: datetime | None = None


@dataclass(frozen=True, kw_only=True)
class TaskHistoryRequest(DTO):
    """Whose history: a task, or (``series``) its whole series."""

    task_id_prefix: str
    user_id: str
    series: bool = False


@dataclass(frozen=True, kw_only=True)
class TaskHistoryOutputDTO(DTO):
    """A task's history — or its series' — oldest first.

    ``series_size`` is how many occurrences the history spans (1 for a
    task alone).
    """

    task_id: str
    title: str
    entries: list[TaskHistoryEntryDTO] = field(default_factory=list)
    series_size: int = 1
