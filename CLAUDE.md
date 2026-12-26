# CLAUDE.md — axiom-core

> Business rules and use cases of Axiom Pro. **Public repository**
> (github.com/wesleyfralima/axiom-core) and the author's technical showcase.
> The ecosystem map (enterprise, CLI, web) is in the parent folder's
> `CLAUDE.md` (`../CLAUDE.md`), which lives in a private documentation
> repository. If anything here disagrees with the code, the code wins — and
> the line here gets fixed in the same piece of work.

## Non-negotiable rules

1. **Zero runtime dependencies.** `[tool.poetry.dependencies]` only has
   `python`. Anything that is a framework, database, network or third-party
   library lives in axiom-enterprise, behind a **port** in `b_domain/ports/`.
2. **Nothing from the business plan goes in here** (pricing, paid plan,
   strategy, secrets). The repo is public.
3. **Self-contained.** Do not depend on `base-python-project`; copying and
   adapting from it is fine.
4. **Time is injected.** Domain methods receive `now: datetime`; use cases
   use `self.clock.now()` (`ClockProvider`). Never `datetime.now()` in a
   business rule (legacy exceptions: `Entity`/`DomainEvent` defaults).
5. **Side effects become events.** The use case changes the entity; the
   entity records the `DomainEvent`; the `UnitOfWork` writes it to the Outbox;
   a handler (`c_application/handlers/`) reacts. E.g. completing a task →
   free its dependents and create the next occurrence.
6. **An API change used by enterprise/CLI only closes once they are adapted.**
7. **Everything in English** — code, names, comments, docstrings, messages,
   tests, docs and commit messages. Multi-language support is a future
   feature (see the CLI's Backlog 02); until then, the only non-English text
   allowed is language data meant to understand user input (e.g. the `pt`
   sections of `task_language_engine.toml`).

## Layers

The letter in the name makes the dependency order visible in `ls`. A layer
only imports from the ones before it.

| Folder | Role |
| --- | --- |
| `a_core/` | Generic base, nothing Axiom-specific: `ddd/` (`Entity`, `ValueObject`, `SimpleValueObject`, `TextValueObject`, `UniqueId`, `IdPrefix`, `DomainEvent`), `persistence/` (`BaseRepository`, `@tracks_entity`), `application/` (`DTO`, `InputDTO`, `OutputDTO`, `PaginatedResponse`), `exceptions.py`, `text.py` (ordinals, English lists) |
| `b_domain/` | `entities/` (Task, User, Context, TimeEntry, OutboxEvent), `value_objects/` (dates, enums, recurrences, texts, ids, flow state, behavior profile/metrics, reward), `events/`, `exceptions/`, `ports/`, `services/`, `engines/` |
| `c_application/` | `use_cases/` (auth, task, user, contexts), `handlers/` + `wiring.py`, `dtos/`, `mappers/` (entity → OutputDTO), `utils/` |

Outside the package, **local and gitignored**: `diretrizes.md` (the Axiom
Flow vision), `todo.md` (the "master" backlog from March 2026) and
`d_fake_infra/` (in-memory repositories + an interactive FlowEngine
simulator: `python -m d_fake_infra`).

## Where to look for things

- **Use case contract:** `b_domain/ports/use_case.py` — `UseCase[TReq, TResp]`
  receives `uow_factory` and `clock`; each `async with self.uow as uow:` opens
  a new transaction; `execute` is `async`.
- **Transaction + outbox:** `b_domain/ports/unit_of_work.py`. Concrete
  repositories inherit `BaseRepository` and decorate with `@tracks_entity`
  every method that returns an entity — that is how the UoW finds the events.
  `__init_subclass__` enforces it when the class is defined.
- **Handler registration:** `c_application/handlers/wiring.py` —
  `register_essential_handlers` (dependency unblocking, recurrence) and
  `register_optional_handlers` (metrics + learning; receives `None` and
  registers nothing when the product does not turn them on).
- **Dates:** `b_domain/value_objects/dates.py`. `AxiomDate.fixed` = an instant
  (aware, UTC); `AxiomDate.floating` = wall-clock time + source timezone
  (naive). A floating task requires a floating recurrence, and vice versa.
  **When a task is late:** `deadline_of` (same module) — the due date is
  when it starts and it lasts its estimate (late after due + estimate,
  never past the due date's day), or, with `Task.strict_due`, a hard
  deadline. `Task.deadline`/`is_overdue` (a subtask due with its parent
  shares its deadline), the report's on time / late and the next
  occurrence of a series that catches up (the first still on time) all
  use it. **Instants are UTC**: a time the user types is a wall-clock time
  in their zone, made an instant by `local_instant` (UTC, as the clock's)
  — never an aware datetime in another offset (SQLite keeps no offset).
  **The command's zone:** `UnitOfWork.timezone` — where the user is now:
  the interface hands it (the CLI: `--tz`, else the preference) — over
  the preference; use cases read the preferences through
  `prefs_of(uow, user)` (`c_application/utils/prefs.py`), and only what
  changes them reads `user.preferences`. **A floating date is wall-clock
  time where the user is** (06:00 is 06:00 in São Paulo or in Lisbon):
  while a unit of work is open its zone is `wall_clock_zone()`
  (`dates.py`, a context variable), and `AxiomDate.materialize`,
  `reading_zone` and everything built on them (late, the deadline, the
  first still on time, the projection, the report) read floating dates
  there; the zone stored with one only says where it was set (and is the
  fallback with no zone). A fixed date is an instant, the same anywhere.
- **Recurrences:** `b_domain/value_objects/recurrences/` — one class per rule,
  `_base.py` with the contract, `_factory.py` builds from the
  `RecurrenceInputDTO`. Each rule describes itself (`describe_pattern()`); a
  new rule must implement that method.
- **Level input from the user:** `Priority`, `EnergyLevel` and
  `TaskComplexity` inherit `LevelEnum`; convert text/numbers with
  `.parse(...)` (fails with `InvalidValueError`), never with `Priority(text)`.
- **Engines (no use case yet):** `b_domain/engines/flow_engine.py`
  (`FlowEngine.get_next_action` → `FlowDecision`) and
  `b_domain/engines/task_language_engine.py`
  (`build_language_engine(config, contexts_map)` →
  `TaskLanguageEngine.infer(text, now, lang)`). The latter's default
  configuration is `b_domain/engines/task_language_engine.toml`, packaged;
  the caller reads it (`importlib.resources` + `tomllib`), never the core.
- **Short IDs:** dashes and case never matter — compare with
  `IdPrefix.matches(id)` / `IdPrefix.hex`, never `str(id).startswith`.
  Task use cases receive a UUID **prefix** (`IdPrefix`) and
  resolve it with `c_application/utils/task_utils.find_task` (scoped by
  user; older use cases still go through
  `TaskRepository.task_ids_from_id_prefixes`); ambiguity is an error.
- **Dates the user types:** `c_application/utils/date_input.py` —
  every use case that takes a date from the user takes a `DateInput` and
  resolves it there against the user's today (`local_today(clock.now(),
  tz)`); a date alone gets `default_due_time` (due dates) or midnight (list
  filters). New expressions go there, not in the use cases.
- **Projection:** `Task.upcoming_occurrences(now, until)` (not hourly);
  `ListTasksUseCase` fills `projected` and `GetTaskUseCase`
  `next_occurrences` up to `ahead` or the `days_ahead` preference.
- **Positions (`set_pos`):** weekly alone = the Nth day of the week (from
  the user's `week_start`); monthly alone = the Nth day of the month;
  monthly with weekdays = the Nth of each. Any other combination is refused
  by `RecurrenceFactory` — never ignored.
- **Missed occurrences kept, or caught up:** `RecurrenceRule.catch_up` —
  False, the default, keeps each one, late or not, the next counted from
  where this one was due before a snooze (each is there to be recorded:
  done `--at`, or skipped); True skips them to the first still on time.
  One command decides for itself: `catch_up` on `TaskByUserRequest` and
  `CancelTaskInputDTO`, carried by the events to the handler
  (`Task.create_next_occurrence(now, catch_up)`; None: the rule's). Rules
  stored before 0.39.0 say `keep_missed`, ignored: all of them keep.
- **The next occurrence's ID:** `occurrence_id(previous_id, series_id)`
  (`Task.next_occurrence_id()`) — from the occurrence before it, never
  from its date (0.46.0): two devices that close the same one offline make
  one row. A task that left its series and repeats again starts another
  (`Task.leave_series`), or its next one would be the old series'.
- **The radar:** `c_application/use_cases/task/radar.py` — put off
  (`SNOOZED`, or an `EDITED` due moved later, not `caused_by`, not undone)
  or missed in a row (the series' closed occurrences, the gaps a habit
  skipped, the open one's days gone); flags at `RADAR_AFTER`; off with
  `postpone_warnings`. Used by `today` and `wrap`.
- **Timers:** `c_application/use_cases/task/timer.py` — **one at a time,
  enforced** (`TimerRunningError`: a start is refused while any timer
  runs; it is never paused on its own); `TimerRequest.at` (never in the
  future, `past_moment`): a start may be before the task's creation,
  never inside another session; a pause never before its start;
  `discard` keeps the session marked (`TimeEntry.discarded`), counted
  nowhere (`counted_minutes`). **Done with a timer**
  (`CompleteTaskUseCase._close_active_timers`): `--took` stops a running
  one where the sessions add up to it (`TookPastTimerError` past the
  completion or in the future); a stopped one stays as it is. **A
  forgotten timer** (`running_timer`): past the end of the productive day
  it started in — warned in `today`, `wrap` and a refused start, with the
  user's last change that day as the moment to suggest; never cut.
- **The report:** `c_application/use_cases/task/report.py` — **each task
  once, by how it ended** (`_last_closings`: its last completion or cancel,
  not undone, not followed by a reopen; a deleted one never); **a series
  by its slots** (`series_slots.py`: each occurrence fills its own —
  `snoozed_from`, else the due date it closed with — and the slots between
  one and the next follow the earlier one's rule; one outcome per slot,
  the best: on time, late, skipped, missed, pending today); hourly series
  apart (`HourlySeriesDTO`, done of the day's slots due). `hourly_apart`
  leaves the hourly occurrences out of the totals, as the review does.
- **The commitment limit:** `c_application/use_cases/task/capacity.py` —
  a day's capacity is the productive day (`day_start`–`day_end`) minus
  `day_margin`; today, the clock. **A subtask counts on its own day; its
  parent, only its own part** (`own_minutes`: its estimate minus every
  subtask's — open, done or cancelled — never below zero; every subtask
  cancelled, the one cancelled last when nothing is left of its own),
  worked out each time, never stored; shown as `TaskOutputDTO.own_minutes`
  (`own_part`, `with_parts` for `today`/`wrap`). `full_day_of` after a change (its
  own transaction, so it reads what was saved), on the days the task and
  `also` are on; off with `full_day_warnings`.
- **The days ahead:** `c_application/use_cases/task/agenda.py` — from today
  on, each day's tasks, the occurrences to come (projected, counted in its
  load) and its days off by name; `plan_rest.py` proposes where each task
  left at the end of the day goes, `even_out.py` what moves from a full day
  to a lighter one, `fit_in.py` the first free time today for one with none.
  They only propose: the interface does it with the use cases there are.
- **What to tell with the app closed:** `notices.py`, for whoever sends
  notices (axiom-web): asked between two moments, it says whose came — each
  with a key (`b_domain/value_objects/notices.py`), to be told once — and,
  of those told, which are not so any more. The words are the interface's.
- **The review:** `review.py`, on the report — the last whole week (hourly
  occurrences not counted as tasks done), the one before, the habits (what
  repeats at least weekly; a skip does not break "in a row"), and what is
  worth a minute.
- **Recurrence edit:** `UpdateTaskUseCase._repeat_by` — the due date stays,
  the rule starts at it (`build_recurrence`, shared with create), the next
  occurrences follow it. `count` = occurrences left, this one included.
- **History:** a change to a task raises an event; the UoW turns task
  events into `TaskHistoryEntry` (`b_domain/events/history.py`) and writes
  them with the outbox, same transaction. A new kind of change needs its
  event (with `task_id` and `user_id`) and a line in `_ACTIONS`. New events
  of any kind are picked up by `b_domain/events/registry.py` on their own.
- **Undo and tombstones:** `c_application/use_cases/task/undo.py`. A change's
  event carries `previous=task.snapshot()`; undo restores it with
  `Task.revert_to` (no state machine). **One undo per command typed:**
  the interface gives the unit of work a `command_id` (one per command),
  written on every history entry; undo takes back every change of the
  newest command (`of_command`), newest first. A delete is a tombstone
  (`deleted_at`): searches see only live tasks unless asked for deleted
  ones; `get_by_id` sees both; `purge_deleted` is final.
- **Snooze:** `c_application/use_cases/task/snooze.py` — only an open task
  due today or late, only later; a recurring one is refused onto its next
  occurrence's day (`SnoozeRefusedError.reason`) unless `keep_both`, which
  makes the next occurrence now and leaves the snoozed one as a one-off.
  `Task.snoozed_from` keeps the due date before the first snooze.
- **Task lifecycle:** the state machine is `TaskStatus._get_transitions`
  (`b_domain/value_objects/enums.py`). Closed = done, cancelled, archived;
  only done/cancelled can be reopened or archived; archived is terminal and
  leaves even the full list. Closing a recurring occurrence (done, or
  cancelled without `end_series`) creates the next one through the event;
  a reopened occurrence becomes a one-off.
- **Business days:** `b_domain/value_objects/work_calendar.py`
  (`WorkCalendar`: the `work_days` preference, then the `holiday_region`'s
  holidays through the `HolidayProvider` port — `uow.holidays` — then the
  user's own days, `CalendarDay`, in `uow.calendar_days`; each wins over the
  one before). A rule that counts business days does not store them: code
  that computes occurrences calls
  `c_application/utils/work_calendar.use_work_calendar` first (create, edit,
  list, show, the next occurrence, the calendar export do). Use cases in
  `c_application/use_cases/work_calendar/` (the regions to choose from:
  `ListHolidayRegionsUseCase`, search in `utils/holiday_regions.py`). A
  region's holiday can be skipped every year by name (`skipped_holidays`,
  `SkipHolidayUseCase`).
- **Tags and the inbox:** `Task.tags` (normalized by
  `b_domain/value_objects/texts.normalize_tags`); the inbox is not a field
  but a view — open tasks with no due date and no context
  (`ListTasksRequest.inbox`); `use_active_context=False` on create sends a
  task there.
- **Sync between devices:** `b_domain/value_objects/sync.py` (`Hlc`,
  `SyncOperation`, `FieldKey`) and `b_domain/services/sync_merge.py`
  (`plan_merge`: last writer per field, final deletions; a task's edits
  win over its creation elsewhere). **How a task stands is one value**
  (`sync_status.py`, `SyncStatus`: every closing by its clock, what took
  it back): done wins over cancelled, a closing over an open state that
  did not know of it. After a pull, `sync/_mend.py` brings back a next
  occurrence one device undid while another's closing stands, and a task
  closed elsewhere while it was undone here. **What no rule settles is
  told** (`sync/_unsettled.py`, `UnsettledDTO`, in `RunSyncUseCase` and
  `TodayUseCase`): what a merge did not keep of this device's is noted as
  it happens (`SyncState.notes`, for a day); two open occurrences of a
  series are seen in the data. `sync/_inherit.py` hands an edit on to the
  next occurrences another device made without it — worked out from the
  history, written with no clock and no operation, so any edit of theirs
  wins: a new field a next occurrence copies goes in its `_FIELDS`.
  `sync/_behind.py`: a failed or old sync, for `today`. Sync carries
  results, not commands: a device applies the plan straight to its data —
  no use case, no event, no history entry. The device's side is the
  `SyncStore` port (`uow.sync`), which records every change as operations
  on its own once the device joined; the server is the `SyncTransport`
  port; the use cases are in `c_application/use_cases/sync/` (join, run,
  status, devices). `undo` skips the changes of other devices
  (`TaskHistoryEntry.device_id`) and refuses a command when another device
  changed a task it touched since (`_changed_elsewhere`). The design is in the product backlog
  (`../docs/backlog/todo/backlog-01.md`, Part 5).
- **The sync server:** `b_domain/ports/sync_server_store.py`
  (`SyncServerStore`) and `c_application/use_cases/sync_server/` (invite,
  account, device, push, pull, devices). They take the store and the clock
  (`SyncServerUseCase`), not a unit of work: the server has no task schema.
  **Every device of an account runs the same `major.minor`** (`AppVersion`;
  fixes may differ): push, pull and joining refuse a device behind the
  newest (`UpdateRequiredError`). **A browser of the web app is a
  `SyncDevice` with `web=True`** (`web_session.py`): it never pushes or
  pulls, and ends after 30 days unused. Whoever takes a password goes
  through `PasswordUseCase` (`_password.py`), which limits the wrong ones.
  **Who lost a password** gets a one-time one, made by who runs the server
  (`lost_password.py`): it only opens a browser, together with the next one.
- **Relations:** `c_application/use_cases/task/relations.py` — no loops
  (`check_parent`, `check_dependency`), what `show` tells (`relations_of`).
  Dependencies are kept once done: a task waits (`TaskStatus.BLOCKED`)
  while one is open; `FollowBlockersHandler` keeps that true. **A
  dependency stays within a family** (`check_family`,
  `check_family_links`): two tasks depend on each other only with the same
  parent, or none — a subtask only with its siblings.
- **Subtasks** (a parent's checklist, as tasks; same module): one level,
  never repeating on their own, never bigger than the parent — due no
  later, priority no higher (`fit_under`: refused when asked, brought
  within when moved under), the parent's estimate covers their sum
  (`cover_subtasks`). The parent rules: its edit pulls its open subtasks
  along (`pull_subtasks`). Added by `AddSubtasksUseCase`
  (`task/add_subtasks.py`, several at once) or `CreateTaskInputDTO.parent_id`
  (`make_task` in `task/create.py`, shared). Completing, cancelling,
  archiving, deleting a parent takes them along; reopening one reopens its
  parent. A recurring parent's next occurrence brings copies
  (`CreateRecurringTaskHandler`, `Task.copy_under`, `subtask_copy_id`,
  `shifted_due`). **Whatever a change does to another task is linked by
  `caused_by`** (the event's), so undo takes it back with that change. The
  last open subtask done tells its parent is ready
  (`CompleteTaskOutputDTO.parent_ready`): the interface asks.
  **A dependency is never ignored:** completing a task that waits, or a
  parent whose open subtask waits, is refused (`refuse_while_waiting`).
  Reopening a parent brings back the subtasks it closed along with it
  (`closed_along`; the others stay closed).
- **Saved views:** `b_domain/value_objects/task_view.py` (`TaskView`,
  `ViewScope`), port `TaskViewRepository` (`uow.task_views`), use cases in
  `c_application/use_cases/task_view/`. A view keeps the task list's
  filters as data (`ListTasksRequest`'s fields; `list_request` builds the
  request back, with overrides); this device's (never synced) or every
  device's (`TASK_VIEW`, synced); this device's own wins over every
  device's of the same name.
- **Contexts:** `b_domain/entities/context.py`, port
  `ContextRepository`, use cases in `c_application/use_cases/context/`. A
  context is named by its name (ignoring case) or ID prefix —
  `c_application/utils/context_utils.py:find_context`, also used by the
  task use cases. The active one lives in `UserPrefs.active_context_id` and
  only changes through `User.switch_context` (which emits
  `ContextSwitchedEvent`).

The full inventory (what exists, what is missing, what is broken) is in
`../docs/inventory.md`.

## Code conventions

- Python 3.12, modern syntax: `X | None`, PEP 695 generics
  (`class UseCase[TReq, TResp]`), `StrEnum`/`IntEnum`, `datetime.UTC`.
- Entities: `@dataclass(kw_only=True, eq=False)` + a `create(...)` factory.
  Value objects: `@dataclass(frozen=True)`; methods that "change" return a
  copy.
- Google-style docstrings (Args / Returns / Raises).
- Business exceptions inherit `DomainException` (`a_core/exceptions.py`) and
  live in `b_domain/exceptions/` by subject.
- ruff for formatting and linting (`E, F, I, UP, B, RUF`), line length 88;
  strict mypy (`disallow_untyped_defs`) on `a_core`, `b_domain`,
  `c_application` and `tests` — it is at zero; commits no longer use
  `SKIP=mypy`.

## Commands

The pre-commit hooks (`.pre-commit-config.yaml`) call the tools from the
repo's own `.venv`, so they never disagree with `make check`. Do not use
`poetry run` in the hooks: with another venv active in the terminal (VSCode
activates one on its own), Poetry uses the wrong venv.

```bash
make check      # ruff format --check, ruff, mypy, pytest with the coverage floor (CI runs this)
make test       # pytest only
make coverage   # report in htmlcov/
make lint-fix   # ruff --fix
make format     # ruff format
```

Tests live in `tests/a_unit` (marker `unit`), `tests/b_integration` and
`tests/c_system` (empty). The repository, UoW and clock fakes are in
`tests/conftest.py` (`fake_uow_factory`, `fake_clock`, `use_case_context`).

## Workflow

1. One branch per piece of work: `feat/backlogNN-partN-short-name` (or
   `fix/…`, `chore/…`, `docs/…`).
2. Commit on the branch; `merge --no-ff` into `master`. Push only when the
   owner asks.
3. In the same commit as the work: bump `version` in `pyproject.toml`
   (feature → `0.x.0`; fix → `0.x.y`) and write the `CHANGELOG.md` entry.
4. `make check` green before merging. The coverage floor (`fail_under` in
   `pyproject.toml`) is the real coverage: whoever adds tests raises the floor
   in the same commit.

### docs/backlog/todo/ and docs/backlog/done/

Pending work and history live in **one file per goal**, and each folder has a
`README.md` that is only the index. A file only moves to `done/` when it is
100% done, whole, with "resolved on …" on every item; while any item is open
it stays in `todo/` (`[x]` items included). `done/` is not edited
retroactively. If a piece of work closes an item in another file, close it
there too.

## Current state (2026-12-24)

- Version `0.45.0`: WIP consolidated (Backlog 01, Part 1), `make check` green
  and CI (Part 2), survey bugs (Part 3), contexts (Part 4), license (Part 5,
  1st item), what the CLI asked for daily use (list only open tasks, edit due
  date, validate preferences), and the whole repo in English with ruff as the
  formatter; the active context can limit the task list (0.5.0); reopen,
  archive and cancel a task (0.6.0, Backlog 02, Part 1); dates as typed,
  `default_due_time` and the projection of recurring tasks (0.7.0); an
  edit changes context and energy and can remove the due date or context
  (0.8.0); recurrence edit and `count` fixed (0.9.0); weekly `set_pos`
  (0.10.0); time entries tracked by the UoW (0.11.0); the task history
  (0.12.0); undo and tombstones (0.13.0); reports and series (0.14.0);
  timers and estimates (0.15.0); business days: work days, a region's
  holidays and the user's own days (0.16.0); the regions to choose from
  (0.17.0); tags, the inbox, skipping a holiday by name (0.18.0); the
  sync rule: clock, operation, merge (0.19.0); the sync ports and use
  cases (0.20.0); the sync server's side (0.21.0); the device list as a DTO (0.22.0);
  the next occurrence's ID known ahead (0.22.1); annotations for the native
  build (0.22.2); a task's relations: parent and subtasks, dependencies kept
  once done, edited, cascades (0.23.0); subtasks as a checklist, within
  their parent, brought along by a recurring one (0.24.0); only the
  device's account syncs it (0.24.2); the tasks due on one day (0.25.0);
  one undo per command, dependencies within a family, a parent ready once
  its last subtask is done (0.26.0, product Backlog 02); every device of
  an account on the same version (0.27.0); saved views, this device's or
  every device's (0.28.0, product Backlog 03, Part 2); a waiting task
  is never done around its dependency, reopening a parent brings its
  subtasks, undo refused after another device's change (0.29.0); the
  report's series timeline, short weekday rules, the period's rate
  (0.30.x); a task done at the moment it was (0.31.0); the due date as a
  block, `strict_due` (0.32.0, product Backlog 04); the day at a glance,
  `TodayUseCase` (0.33.0, product Backlog 01, Part 8); the snooze,
  `snoozed_from` (0.34.0); the end of the day, `WrapUseCase` (0.35.0);
  a habit or a bill, `RecurrenceRule.keep_missed` (0.36.0); the
  procrastination radar (0.37.0); the commitment limit — the
  productive day, a full day warned, `took_minutes` (0.38.0); missed
  occurrences kept by default, `catch_up` on the rule or on one
  command, the next occurrence's ID from the one before, instants in
  UTC, the command's zone (0.39.0, product Backlog 05); a floating date
  read where the user is (0.39.1); a subtask counted on its own day, its
  parent only its own part (0.40.0, product Backlog 06, Part 1); the own
  part in the output, `own_minutes` (0.41.0, Part 2); the report counts
  each task once and judges a series by its slots, hourly ones apart
  (0.42.0, product Backlog 08, Part 1); timers that tell the truth —
  one at a time enforced, `--at`, `discard` (0.43.0, product Backlog 09,
  Part 1); `--took` with a running timer (0.44.0, Part 2); the forgotten
  timer, `wrap`'s pause and discard (0.45.0, Part 3); offline devices
  converge — one next occurrence per closed one, a closing merged whole
  (0.46.0, product Backlog 07, Part 1); what they left unsettled, told
  (0.47.0, Part 2); edits handed on, a failed or old sync told (0.48.0,
  Part 3); a transport that keeps its connection, events relayed with no
  unit of work open (0.49.0, Part 4); the days ahead, the plan for what is
  left at the end of the day and a week evened out (0.51.0, product
  Backlog 10); the review of a week, where a task fits, a new task with the
  ID it is given, what is paused, when a context was created
  (0.52.0–0.56.0, the same backlog); saved views follow a context's new name
  (0.57.0); everything a user has, as plain data (`ExportUseCase`, 0.58.0),
  and an account deleted for good (`DeleteAccountUseCase`, 0.59.0); its
  password changed (0.60.0); the days ahead in whole weeks (0.61.0); a hard
  deadline before its time on the clock, a streak one skip does not break
  (0.62.0); what is worth telling with the app closed (`NoticesUseCase`,
  0.63.0, product Backlog 11).
  Backlog 01 only lacks the rest of Part 5 (showcase).
- 1132 tests passing; **`make check` green**: mypy at zero (packages and
  tests), ruff with `B`/`RUF`, coverage 90.3% over an 88.5% floor.
- CI (`.github/workflows/ci.yml`) runs `make check` on `master` and on PRs;
  the repository is on GitHub since 2026-09-26.
