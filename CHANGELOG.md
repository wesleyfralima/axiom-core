# Changelog — axiom-core

Format inspired by [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [SemVer](https://semver.org/). The current version is the
`version` field of `pyproject.toml`.

## [Unreleased]

## [0.69.0] — 2026-12-26

### Added

- **A one-time password, for who lost theirs**: who runs the server finds the
  account by its e-mail (`FindAccountsUseCase`) and makes one
  (`MakePasswordUseCase`), with their own password typed again and only if the
  account has that e-mail. It works for two days, once: `LogInUseCase` takes it
  together with the password the account will have (`NewPasswordNeededError`
  asks for that one). Until then the one the account has goes on working. A
  device cannot join with it.

### Changed

- **One address creates two accounts in a day**, not twenty, unless the server
  says (`an_address`), and who is refused is told that another network can
  (`TooManyAccountsError.here`). Only accounts created count now: a username
  already taken does not spend one. Twenty tries is still the most from one
  address.

## [0.68.0] — 2026-12-25

### Added

- **An account with no invite**: `SignUpUseCase` creates it and logs its browser
  in. How many are made is limited: 20 tries in a day from one address, and so
  many in all as the server says (`TooManyAccountsError`). `SyncAccount.terms`:
  which terms of use were agreed to; `AgreeToTermsUseCase`, when they change.

## [0.67.0] — 2026-12-25

### Added

- **How long before a task it is told, more than once if wanted**: the
  `notice_before` preference, in minutes (`"1440,10"`: a day before and ten
  minutes before; up to five, up to a week; 0 is at its time), ten minutes
  unless told otherwise. `NoticeKey.before` tells one from the other, and
  `shown_as` what they are shown as: the last in the place of the others. One
  that repeats is not told further ahead than it comes again (every day: not a
  day before). `TaskNoticeDTO.days_ahead`: how many days until it starts.

### Removed

- `TASK_NOTICE`, the ten minutes that were everyone's.

## [0.66.0] — 2026-12-25

### Added

- `UpdateTaskInputDTO.is_floating` alone: the due date a task has keeps its
  hour and is read the other way — the same hour wherever the user is, or one
  instant in every time zone. `TaskOutputDTO.is_fixed` says which it is.
- `TaskHistoryEntryDTO.due_date`: when the occurrence an entry is about is due,
  to tell them apart in a series' history.

### Fixed

- A recurring task made fixed by an edit (or floating again) kept its rule as
  it was: the occurrence right after it was missed when both fell on the same
  UTC day. The rule now follows its due date, and so do the steps due with it.

## [0.65.0] — 2026-12-25

### Added

- `TaskOutputDTO.here_minutes`: how long the place of a parent on the calendar
  is — its own part and the subtasks due with it; those on other days take
  theirs there.

### Fixed

- Fitting a task into today counted a parent whole, with the subtasks it has on
  other days: it could find no room for one that had it, and none beside one.

## [0.64.0] — 2026-12-25

### Added

- `ReportRequest.hourly_apart`: the report's totals without the occurrences of
  the hourly series, which stay in their own part, as the review counts them.

## [0.63.0] — 2026-12-25

Product Backlog 11.

### Added

- `NoticesUseCase`: what one user is to be told with the app closed, between
  two moments — a task with a time, ten minutes before it starts (a hard
  deadline, before its estimate); a timer left running past its day; the
  morning; the end of the day — and which of those told are not so any more.
- The preferences `notices` (which of them), `notice_shows` (`title`, `time`
  or `nothing`) and `notice_delay` (15 minutes): the web app's, as
  `whole_weeks`.

## [0.62.0] — 2026-12-25

Product Backlog 10, the owner's second round of answers.

### Added

- `start_of`, `Task.begins`: when a task takes its place on the clock — a hard
  deadline (`strict_due`), its estimate before it. Fitting a task in and the
  plan for what a day left count that time as taken, not the time after it.

### Changed

- A streak (`streak_of`) is not broken by one skipped alone, nor does it count
  it; two skipped in a row do break it. The report and the review have the same
  number now: `SeriesReportDTO.in_a_row` is gone, `streak` says it.

## [0.61.0] — 2026-12-25

Product Backlog 10.

### Added

- The days ahead in whole weeks, for who sees them so (`UserPrefs.whole_weeks`,
  each device its own): `AgendaRequest(as_chosen=True)` gives this week and the
  next, from `week_start`, and what was done on each of this one's days already
  gone (`gone`, `next_week`).
- `EvenOutRequest.start`: only the days asked for are evened out.

## [0.60.0] — 2026-12-24

Product Backlog 10.

### Added

- `ChangePasswordUseCase`: the account's password changed from a browser
  logged in to it, with the one it has typed again (guesses limited as at the
  login). Every other browser is logged out; the devices that sync go on.
  `SyncServerStore.change_password`.

## [0.59.2] — 2026-12-24

### Fixed

- The event relay's log never has the words of a refusal, which may name a
  task: only its kind (the outbox entry keeps the words).

## [0.59.1] — 2026-12-24

### Fixed

- A refused change of status says what to do ("The task is cancelled: reopen
  it first.") instead of naming two states.

## [0.59.0] — 2026-12-24

Product Backlog 10, the user's rights.

### Added
- `DeleteAccountUseCase`: the account deleted for good from a browser logged
  in to it, with its password typed again (guesses limited as at the login).
  `SyncServerStore.delete_account`.

## [0.58.0] — 2026-12-24

Product Backlog 10, the user's rights. Nothing new is stored nor synced.

### Added
- `ExportUseCase`: everything a user has, as plain data to take away — the
  account and its preferences, contexts, days, tasks (the deleted ones too),
  timers, history and views. The rows are the ones that sync
  (`SyncStore.everything`), so a field added later is there without anybody
  having to remember it; beside the IDs go the names a person reads.

## [0.57.0] — 2026-12-24

### Fixed
- A context's new name reaches the saved views limited to it: they kept the
  old one, and then found no such context.

## [0.56.0] — 2026-12-24

Product Backlog 10: the web app's contexts. Nothing new is stored nor synced.

### Added
- `ContextOutputDTO.created_at`: an order of the contexts that a new one, or
  a new name, does not change (the web app gives their colors by it).

## [0.55.0] — 2026-12-24

Product Backlog 10: what the web app's wide Today screen says beside the day.
Nothing new is stored nor synced.

### Added
- `TodayOutputDTO.paused`: with no timer running, the day's open task whose
  timer was the last to stop today, with its time so far. A discarded session
  is not a pause.
- `TodayOutputDTO.undated_count`: how many open tasks have no date.

## [0.54.0] — 2026-12-24

Product Backlog 10: what the web app needs to work with no connection.
Nothing new is stored nor synced.

### Added
- `CreateTaskInputDTO.task_id`: the ID the new task will have, made by who
  asks — a phone with no connection already changes the task before the server
  knows it. Refused when a task has it.

## [0.53.0] — 2026-12-24

Product Backlog 10: the web app's "Fit in". Nothing new is stored nor synced.

### Added
- `FitInUseCase`: the first free time today for a task with none — from now
  on, at a quarter of an hour, within the productive day.

## [0.52.0] — 2026-12-24

Product Backlog 10: what the web app's Review screen says. Nothing new is
stored nor synced.

### Added
- `ReviewUseCase`: the last whole week, day by day, against the one before;
  the habits (what repeats at least every week), the best kept first; and
  what is worth a minute — how much longer than planned the tasks of the last
  four weeks took, the task put off the most, the next day with too much.
- In the report, `SeriesReportDTO.in_a_row` (as `streak`, but a skipped one
  does not break it) and `DayDTO.hourly`, `hourly_late` (of those done, the
  ones of an hourly series).

## [0.51.0] — 2026-12-24

Product Backlog 10: what the web app's Close and Week screens decide.
Nothing new is stored nor synced.

### Added
- `AgendaUseCase`: the days ahead, from today — each one's tasks, the
  occurrences to come, its load against its time and the days off by name —
  and the open tasks with no date.
- `PlanRestUseCase`: where each task left at the end of the day goes,
  proposed — the next working day, at a time that is free there; what was
  put off again and again, first thing; another day when that one is full.
- `EvenOutUseCase`: what would move from the full days of a week to the
  lighter ones.

- The report's days say how many were done late (`DayDTO.late`).

### Changed
- `wrap`'s `actions_of` and `fits_on` are public; `planned_by_day` is
  `day_load` for several days at once.

## [0.50.0] — 2026-12-23

Product Backlog 10, Part 2: the web app's way in (axiom-enterprise 0.39.0,
axiom-web 0.7.0). Nothing that syncs changes: a device on 0.49.0 and a
server on this one understand each other.

### Added
- **A browser's session** (`sync_server/web_session.py`): `LogInUseCase`,
  `WebSessionUseCase` (whose a request is), `WebAccountUseCase` (the account
  and where it is open) and `LogOutUseCase`. It is kept among the account's
  devices (`SyncDevice.web`), so it is listed and revoked like one, but it
  neither pushes nor pulls. It ends after 30 days without being used
  (`WEB_SESSION`, `SessionEndedError`).
- **A limit on wrong passwords** (`sync_server/_password.py`,
  `TooManyAttemptsError`), for browsers and for devices joining: in 15
  minutes, 5 for a username from an address, 20 from an address, 30 for a
  username. An unknown username takes as long as a wrong password.
- `SyncServerStore`: `account`, `add_login_attempt`, `login_attempts` and
  `drop_login_attempts`.

## [0.49.0] — 2026-12-22

Product Backlog 07, Part 4 (axiom-enterprise 0.37.0, axiom-cli 0.53.0).

### Added
- `SyncTransport.close()` (nothing by default): `RunSyncUseCase` calls it
  once the sync is over, so a transport may keep one connection for it.

### Changed
- **`OutboxRelayService` takes a `uow_factory`**, not the repository: the
  events are read in one unit of work and marked in another, with none open
  while they are published — each handler opens its own, and a unit of work
  may hold the database until it ends.

### Fixed
- A timer started after the productive day ended (at 23:35, with the day
  over at 23:00) was "forgotten" at once: it now has until the next day's
  end.

## [0.48.0] — 2026-12-22

Product Backlog 07: the last item of Part 2, and Part 3 (axiom-cli 0.52.0).

### Added
- **`TodayOutputDTO.sync_behind`** (`SyncBehindDTO`, `sync/_behind.py`):
  the last sync failed with changes waiting, or the last one that went
  through is 24 hours old. A failure with nothing to send is not told.

### Fixed
- **An edit made on one device while another closed the task goes on to the
  next occurrences** (`sync/_inherit.py`), as it does on one device: title,
  description, priority, energy, context, estimate, tags and the strict due
  date. The next one's own edits win; an edit of a closed occurrence is its
  own. Every device works it out from the history: nothing more is sent.
  Not the due date nor the rule, which the next one does not copy.

## [0.47.0] — 2026-12-22

Product Backlog 07, Part 2: what a sync could not settle, told
(axiom-enterprise 0.36.0, axiom-cli 0.51.0).

### Added
- **What the devices left for the user to look at** (`UnsettledDTO`, in
  `RunSyncOutputDTO.unsettled` and `TodayOutputDTO.unsettled`), each with
  what is needed to settle it:
  - `overruled`: a cancel, an archive or a reopening of this device that
    lost to what another one did without knowing of it — told only on the
    device that made it, for a day, while it is still so;
  - `series_goes_on`: a series ended here that another device went on with;
  - `open_twice`: more than one open occurrence of a series, until one is
    settled (`followed`: closing it makes no other; else it is a copy);
  - `same_day`: two occurrences on the same slot in the last 7 days, made
    apart (one moved there by the user is not).
- `SyncStatus.overruled`, `MergePlan.overruled` and `SyncNote`, kept in
  `SyncState.notes` (this device's only).
- `TaskOutputDTO.series_goes_on` (from `GetTaskUseCase`) and
  `utils/series.py` (`open_occurrences`, `goes_on_without`).

### Changed
- What a sync makes this device change (a mended task, a renamed context)
  goes up in the same sync, not in the next one.
- Deleting an occurrence says its series ended only when no other one of
  it is open.

### Fixed
- **A task done on one device while another one undid what made it is no
  longer lost**: the next occurrence, or a task whose creation was undone,
  comes back when a closing of it stands.

## [0.46.0] — 2026-12-22

Product Backlog 07, Part 1: offline devices converge (axiom-enterprise
0.35.0, axiom-cli 0.50.0).

### Added
- **How a task stands is merged as a whole** (`SyncStatus`,
  `b_domain/value_objects/sync_status.py`): the status, `completed_at` and
  `took_minutes` are one value, never one device's status with another's
  date. It keeps every closing by its clock and what took each one back,
  so devices end the same in whatever order the changes arrive:
  - **done wins over cancelled**, whichever came later;
  - a closing wins over an open state made without knowing of it;
  - a reopen or an undo takes back only the closings its device knew.
  Changes waiting from an older version, sent in parts, still count.
- `SyncStore.statuses`: what the device knows of how each task stands.
- **A next occurrence one device undid and another made too comes back**
  after a sync (`sync/_mend.py`), unless the user deleted it: undoing a
  cancel on one device no longer ends the series the other completed.
- `Task.next_occurrence_id`, `Task.leave_series`.

### Changed
- **The next occurrence's ID comes only from the one before it and its
  series**, no longer from its date (`occurrence_id(previous_id,
  series_id)`): two devices that close the same occurrence offline make
  one row, whatever date each gave it.
- A task reopened and made to repeat again, when its old series went on
  without it, starts a series of its own.
- A task's edits win over its creation by another device: a next
  occurrence made later elsewhere erases nothing written on it.

### Fixed
- The report counts a task completed on one device and cancelled on
  another as done.
- Subtasks closed with their parent are found by the closing that stands.

## [0.45.0] — 2026-10-18

Product Backlog 09, Part 3: the forgotten timer (axiom-cli 0.49.0).

### Added
- **A forgotten timer**: `running_timer` (`timer.py`) — the user's running
  timer as a `RunningTimerDTO` (task, since, minutes), `forgotten` when it
  runs past the end of the productive day it started in (`day_start` plus
  the day's length: past midnight when `day_end` is), and the user's
  `last_change` in the history between its start and that day's end — a
  hint of when they stopped. Warned, never cut. In `TodayOutputDTO.timer`
  and `WrapOutputDTO.timer`; `TimerRunningError` carries `forgotten` and
  `last_change`.
- **`wrap` with a timer**: `WrapAction.PAUSE_TIMER` and `DISCARD_TIMER` on
  the task whose timer runs.

## [0.44.0] — 2026-10-18

Product Backlog 09, Part 2: done with a timer (axiom-cli 0.48.0).

### Changed
- **`--took` with a running timer stops it where the time told puts it**:
  so the task's sessions add up to it (2h before, started at 10:00,
  `took` 3h: it stops at 11:00; the sessions before already past it: at
  its start, 0 min). That moment after the task was done (`--at`) or in
  the future is refused — `TookPastTimerError` (the task), saying it
  started later than the work did. A timer stopped before, or none: the
  sessions stay as they are; only the time told counts.
- A start inside a discarded session is no longer refused: it counts
  nowhere, so nothing counts twice.

## [0.43.0] — 2026-10-18

Product Backlog 09, Part 1: timer moments (axiom-enterprise 0.33.0,
axiom-cli 0.47.0).

### Changed
- **One timer at a time, enforced**: `StartTaskUseCase` is refused while
  any timer runs — another task's or the same one's — with
  `TimerRunningError` (the task, its title, since when); it no longer
  pauses the other on its own (`TaskTimerOutputDTO.paused_other` gone).
- `StartTaskUseCase` and `PauseTaskUseCase` take a `TimerRequest`
  (`task_id_prefix`, `user_id`, `at`, `discard`) instead of
  `TaskByUserRequest`. Pausing with no timer running says so ("has no
  timer running").

### Added
- **When it really started or stopped**: `TimerRequest.at` — a time as
  typed, wall-clock time where the user is, a time alone today, **never in
  the future** (`date_input.past_moment`, shared with `done --at`). A
  start may be before the task was created; never inside another session
  of any task — a session ending after it is named, so no time counts
  twice. A pause never before its session's start. The output says when:
  `started_at`, `stopped_at`.
- **A discarded timer**: `TimerRequest.discard` stops the session and
  marks it (`TimeEntry.discarded`, `discard()`, `counted_minutes()`):
  kept, counted nowhere — the task's time, the report's time and
  accuracy, the learnt average. The pause's history entry says "Timer
  discarded: 12 min not counted." (`TaskPausedEvent.discarded`). Undoing
  it runs the session again, counting.

## [0.42.0] — 2026-10-18

Product Backlog 08, Part 1: the report counts each occurrence once
(axiom-cli 0.46.0).

### Changed
- **The totals count each task once, by how it ended**: its last closing
  in the history — done or cancelled, not undone, not followed by a
  reopen — when it falls in the period. A task cancelled, reopened and
  done counts as done (at its last completion); done twice, once;
  reopened and still open, not at all; a deleted one (the sync's copies)
  never. Done, cancelled, created, on time × late, by day, context and
  priority, the estimates' accuracy and the best hours all follow. The
  owner's "6 done · 5 skipped" for a week of one task a day.
- **A series is judged by its slots** (`series_slots.py`): the moments its
  rule says should have had an occurrence — each occurrence fills its own
  (snoozed: its first day, `snoozed_from`; moved by an edit: the day it
  was moved to), the slots between one and the next follow the earlier
  one's rule (a rule changed over time gives each stretch its own), the
  series goes on past the latest only while it is open. A slot has one
  outcome, the best of its occurrences: on time, late, skipped, **missed**
  (nothing recorded and its day gone: the app not opened, a catch-up
  series' skipped days, an old occurrence still open) or **pending**
  (today). A snoozed occurrence is late against its first day's deadline.
- `SeriesReportDTO`: `skipped` (was `missed`), `missed` (nothing
  recorded), `pending`; `rate` = done ÷ (done + skipped + missed); the
  streak counts done slots in a row (today's, pending, does not break
  it); the timeline's days: `none` (no slot), `on_time`, `late`,
  `skipped`, `missed`, `pending`. Listed when it has a slot in the period;
  `quiet_series`: still going with none.

### Added
- **Hourly series apart**: `ReportOutputDTO.hourly`, `HourlySeriesDTO`
  (done of the slots due, per day — `HourlyDayDTO` — and in the period;
  today only the slots already due). They are no longer in `series`.

## [0.41.0] — 2026-10-18

Product Backlog 06, Part 2: a parent's own part, shown (axiom-cli 0.45.0).

### Added
- `TaskOutputDTO.own_minutes`: a parent's own part of its estimate (its
  subtasks count on their own days); None for a task with no subtasks or
  a subtask — all of it is its own. Filled where a task is shown on its
  own (`relations_of`: show, edit, create) and in `today` and `wrap`
  (`capacity.with_parts`, `Day.shown`), which also count a parent's
  subtasks there (`open_subtasks`, `all_subtasks`): those lists draw no
  tree.
- `capacity.own_part(uow, task, subs=None)`: the part, or None;
  `own_minutes` builds on it.

## [0.40.0] — 2026-10-17

Product Backlog 06, Part 1: subtasks on their own days.

### Changed
- **A subtask counts on the day it is due** (a late one: today), like any
  task, not on its parent's day: `capacity.counts` no longer leaves
  subtasks out, and `day_load` lists them (no `only_roots`). The trip due
  in two months whose hotel is booked in three days puts that hour on
  that day.
- **A parent counts only its own part** (`capacity.own_minutes`): its
  estimate minus every subtask's — open, done or cancelled — never below
  zero. A done subtask was spent on its day; a cancelled one is gone, on
  no day. The parent's estimate stays the plan (never lowered, as
  before); the part is worked out each time the load is, never stored. A
  parent with no subtasks (or only deleted ones) counts its whole
  estimate, as before.
- **Every subtask cancelled** (none open, none done): the parent counts
  its own part when it planned more than its subtasks; at zero, the
  estimate of the subtask cancelled last (its latest cancel in the
  history, not undone; several in one command: the last one written) —
  the last step left became the parent's. With any subtask done, it is
  the own part (owner's decision, 2026-10-17). A subtask reopened or
  restored brings the plain rule back.
- **The full-day warning is on the days the change fills**:
  `full_day_of(uow, user_id, task, now, also=())` — the first full day
  among those the task and `also` are on. A subtask's is its own day (no
  longer its parent's); an edit of a subtask's estimate also looks at its
  parent's day, and a subtask moved out (or under another parent) at the
  day of the parent it left, whose part takes its time back;
  `AddSubtasksUseCase` warns on the new subtasks' days.

### Added
- `TaskStatusChangedOutputDTO.full_day`: cancelling a subtask warns on
  its parent's day when the parent took its time (every subtask
  cancelled) and the day is full.

## [0.39.1] — 2026-10-17

Product Backlog 05 (axiom-enterprise 0.30.1, axiom-cli 0.44.1).

### Fixed
- **A floating date is wall-clock time where the user is**, not where it
  was set: a habit at 08:00 set in São Paulo was late at 08:00 in São
  Paulo — 12:00 in Lisbon — wherever the user was. While a unit of work is
  open, floating dates are read in its zone (`UnitOfWork.timezone`, where
  the user is now): `wall_clock_zone()`, `set_wall_clock_zone` and
  `reset_wall_clock_zone` (`b_domain/value_objects/dates.py`, a context
  variable), `AxiomDate.reading_zone`, used by `materialize` — so late
  (`Task.is_overdue`, `deadline`), the first occurrence still on time, the
  projection, the report's on time × late and the radar read 08:00 where
  the user is. A snooze by time and a subtask moved with its parent turn
  an instant back into wall-clock time there too. The zone stored with a
  floating date says where it was set, the fallback with no zone given.
  Fixed dates are instants, as before: a call at 08:00 in São Paulo is
  at 12:00 in Lisbon.
- A subclass of `UnitOfWork` that enters on its own calls
  `super().__aenter__()` (it sets the zone; `__aexit__` puts it back).

## [0.39.0] — 2026-10-17

Product Backlog 05: what the owner's gym showed (axiom-enterprise 0.30.0,
axiom-cli 0.44.0).

### Changed
- **A series keeps its missed occurrences by default**:
  `RecurrenceRule.keep_missed` (False by default, a habit) becomes
  `RecurrenceRule.catch_up` (False by default: each occurrence comes after
  the one before, late or not, to be recorded — done at the moment it was,
  or skipped — so the report counts every one). `catch_up=True` skips them
  to the first still on time. A rule stored with `keep_missed` reads as
  `catch_up=False`, whatever it said: every series keeps its missed ones.
  The same rename in `RecurrenceFactory.create_from_input`,
  `RecurrenceInputDTO`, `RecurrenceOutputDTO` and `UpdateTaskInputDTO`;
  the rule's sentence says "skipping the missed ones" when it catches up.
  A snooze is refused onto the next one's day only in a series that
  catches up; `wrap` offers tomorrow to the others.
- **The next occurrence's ID comes from the occurrence before it**
  (`occurrence_id(previous_id, due)`), not from the series: still the same
  on every device. Found on the owner's data: an occurrence made for
  Saturday, moved back to Friday and done, had Saturday's next as its own
  ID — `add_occurrence` found the row there and the series stopped.
- **`local_instant` returns UTC**, as the clock does: `task done --at
  08:45` was an instant at -03:00, and SQLite, which keeps no offset,
  stored 08:45 — read back as UTC, it showed 05:45.

### Added
- **One command catches up, or not, for itself**: `catch_up` on
  `TaskByUserRequest` (done) and `CancelTaskInputDTO` (skip), carried by
  `TaskCompletedEvent`/`TaskCancelledEvent` to the recurrence handler;
  `Task.create_next_occurrence(now, catch_up=None)` — None is the rule's.
- **The command's zone**: `UnitOfWork.timezone` (an interface's `--tz`)
  wins over the user's preference, never saved — where a typed time is
  and what "today" is. `prefs_of(uow, user)` reads the preferences with it
  (every task use case, the recurrence handler, the work calendar).

## [0.38.0] — 2026-10-08

Product Backlog 01, Part 8: the commitment limit (axiom-enterprise 0.29.0,
axiom-cli 0.43.0) — the end of Part 8.

### Added
- **The productive day** (`UserPrefs.day_start`, `day_end` — HH:MM, the end
  may be past midnight — and `day_margin`, 5 to 25%, default 10%):
  `day_minutes`, `day_capacity_minutes`. `working_hours_*` stay, for Flow.
- **The day's load** (`c_application/use_cases/task/capacity.py`,
  `DayLoadDTO`): the open tasks' estimates (a parent only, never an hourly
  series; the late ones count today) against the time there is — today,
  the clock (from now, or the day's start, to its end, minus the margin);
  another day, all of it.
- **A full day warns, never refuses** (`full_day_warnings`, default on):
  `full_day` on the task created or edited (moved, grown, re-parented),
  the subtasks added (the parent's day) and the task snoozed;
  `TodayOutputDTO.load` (and `warn_full`).
- **`Task.took_minutes`**: the time it really took, as the user tells it —
  on completion (`TaskByUserRequest.took_minutes`, it wins over the timer
  for the series' learned estimate) or after (`UpdateTaskInputDTO`, a done
  task only; "took" in the history). The report's estimate accuracy uses it.
- **An hourly series never lasts longer than its interval**
  (`Task.check_fits_its_interval`, on create and edit).
- Coverage floor 87.7%.

## [0.37.0] — 2026-10-08

Product Backlog 01, Part 8: the procrastination radar (axiom-enterprise
0.28.0, axiom-cli 0.42.0).

### Added
- **The radar** (`c_application/use_cases/task/radar.py`, `RADAR_AFTER` =
  3): a task put off three times — snoozed, or its due date moved later by
  an edit; the user's own changes, not undone; per occurrence for a
  recurring one — or a series missed three in a row — skipped, never made
  (a habit done late skips them), or still open past their day — is
  flagged (`RadarDTO`: `postponed`, `missed_in_row`). Nothing new is
  collected: the history and the series say it all.
- `TodayOutputDTO.radar` (the late and today's ones) and
  `WrapItemDTO.radar`; a flagged task left at the end of the day can be
  split into subtasks (`WrapAction.SPLIT`, not a subtask).
- **`UserPrefs.postpone_warnings`** (default on): the user can turn the
  warnings off.
- Coverage floor 87.6%.

## [0.36.0] — 2026-10-08

Product Backlog 01, Part 8: a habit or a bill (axiom-enterprise 0.27.0,
axiom-cli 0.41.0).

### Added
- **`RecurrenceRule.keep_missed`** (default False: a habit, as before):
  the series keeps its missed occurrences, one after another — the next
  one is the one after this, late or not — instead of skipping them to the
  first still on time. Counted from where the occurrence was due before
  any snooze (`snoozed_from`), so putting one off does not eat the ones
  after it. In the rule's data (undo, sync), `RecurrenceInputDTO` and
  `RecurrenceOutputDTO` (`catch_up`, never used, is gone), the factory
  (`keep_missed=`), and its description ("…, keeping the missed ones.").
- `UpdateTaskInputDTO.keep_missed`: switch a series either way; a new rule
  keeps the series' choice unless told; refused for a task that does not
  repeat.

### Changed
- A series that keeps its missed ones is snoozed anywhere later — landing
  on its next one's day is what it means — and `wrap` offers it tomorrow.
- Coverage floor 87.5%.

## [0.35.0] — 2026-10-08

Product Backlog 01, Part 8: the end of the day (axiom-enterprise 0.26.0,
axiom-cli 0.40.0).

### Added
- **`WrapUseCase`** (`c_application/use_cases/task/wrap.py`): what was done
  today, what is left (open, due today or late) and, for each, what fits
  it (`WrapAction`): tomorrow and the next business day (when the snooze
  takes it there — not onto a recurring one's next occurrence, not past a
  subtask's parent), a date, remove the date (not a recurring task or a
  subtask), skip (a recurring one) or cancel, done (not a waiting one),
  keep. A subtask due with its parent is left to it. Nothing is kept
  between runs. When nothing is left, `ahead`: open tasks due within
  `days_ahead` that can be done now, the shortest estimate first
  (`ahead_count`, 5).

### Changed
- `today.collect_day` and `Day`: the day as tasks (late, due today, later,
  done today), shared by `TodayUseCase` and `WrapUseCase`.
- Coverage floor 87.4%.

## [0.34.0] — 2026-10-08

Product Backlog 01, Part 8: the snooze (axiom-enterprise 0.25.0, axiom-cli
0.39.0).

### Added
- **`SnoozeTaskUseCase`** (`c_application/use_cases/task/snooze.py`): put
  off an open task due today, or late — to the next day at the same time
  (default), the next business day (`business_day`), some `minutes` from
  the later of now and its due date, or a moment typed (`to`: a time alone
  is today, a day keeps the time). Only later. A parent's subtasks follow
  it; a subtask stays within its parent.
- **A recurring occurrence is refused when it lands on its next one's day
  or later** (by time for an hourly rule); `keep_both` keeps both: the
  series moves on at once (the next occurrence is made, its subtasks
  brought) and the snoozed one leaves it as a one-off.
- `SnoozeRefusedError` with a `reason` (`SnoozeRefusal`: closed, no due
  date, not due yet, not later, lands on the next) and the next
  occurrence's `next_due`, so an interface says what to do instead.
- **`Task.snoozed_from`**: the due date before the first snooze (in the
  snapshot, so undo brings it back; never carried to the next occurrence);
  `TaskOutputDTO.snoozed_from`. `Task.snooze()` and `TaskSnoozedEvent`: a
  "snoozed" entry in the history (the due date before → after; the rule,
  when both are kept).

### Changed
- The recurring handler's "keep the next occurrence" and "bring the
  subtasks" are `add_occurrence` and `bring_subtasks` in
  `use_cases/task/relations.py`, shared with the snooze.
- Coverage floor 87.3%.

## [0.33.0] — 2026-10-08

Product Backlog 01, Part 8: `axpro today` (axiom-enterprise 0.24.0,
axiom-cli 0.38.0).

### Added
- **`TodayUseCase`** (`c_application/use_cases/task/today.py`): the day at
  a glance in four lists — `overdue` (open and past their deadline, oldest
  first), `today` (due today, not late yet), `done` (completed today, by
  `completed_at`: one done "yesterday 21:00" this morning is yesterday's)
  and `next` (the first open ones after today, `next_count`, 3 by
  default; a subtask due with its parent is left to it). Every context
  unless `context_id` (a name or ID prefix) is given; the day is the
  user's, in their time zone; nothing is projected.
- Coverage floor 87.0%.

## [0.32.0] — 2026-10-06

Product Backlog 04, Part 3: the due date as a block (axiom-enterprise
0.23.0, axiom-cli 0.37.0).

### Added
- **A task is late only after its block**: the due date is when it starts,
  and it lasts its estimate — `deadline_of` (`b_domain/value_objects/dates`):
  due + estimate, never past the end of the due date's day. Due at 08:00,
  lasting 2 hours, done at 09:45: on time.
- **`Task.strict_due`**: the due date is a hard deadline — late right after
  it (the estimate says when to start). In `CreateTaskInputDTO`,
  `UpdateTaskInputDTO` (an edit recorded as `strict`), the snapshot (undo),
  and carried to the next occurrence and to a subtask's copy.
- `Task.deadline()` / `Task.is_overdue()`: a subtask due with its parent
  shares its parent's deadline; one with an earlier due date of its own
  keeps its own. `TaskOutputDTO.deadline` and `strict_due`;
  `TaskMapper.to_output(parent=…)` (the list and `show` pass it).

### Changed
- **Late is past the deadline everywhere**: `is_overdue`, and the report's
  on time / late (from the snapshot's estimate and `strict`).
- **The next occurrence is the first still on time**: a skipped or
  completed occurrence made the next one whose due date was ahead, so a
  daily 08:00 task skipped at 09:00 jumped to tomorrow and today's
  vanished; now today's comes while its block lasts.
- Coverage floor 86.9%.

## [0.31.0] — 2026-10-06

Product Backlog 04, Part 2: done and forgotten (axiom-cli 0.36.0).

### Added
- **A task done at the moment it was**: `TaskByUserRequest.completed_at` is
  a `DateInput` ("yesterday 21:00", a wall-clock time where the user is)
  resolved by `CompleteTaskUseCase` — it already took an instant, which no
  interface passed. The completion, its history entry, the timers it stops
  and the next occurrence all follow that moment, so the report counts it
  on its own day. Refused: a moment with no time of day, one in the
  future, one before a running timer started.
- **A time alone is today's**: `resolve_date_input("21:00")` is today at
  21:00, in every date the user types. `local_instant` puts a wall-clock
  time where the user is.

### Changed
- Coverage floor 86.8%.

## [0.30.1] — 2026-10-06

Product Backlog 04, Part 1.

### Fixed
- **A series' timeline puts each occurrence on its own day**: a completion
  or a skip goes on the day the occurrence was due (its history entry's
  snapshot), not on the day it was typed. Yesterday's occurrence skipped
  today read "today skipped" — and, with today's done too, the worst of the
  two hid the completion; now yesterday reads skipped and today on time.

## [0.30.0] — 2026-10-02

The report's redesign (axiom-cli 0.35.0).

### Added
- **A series' timeline in the report**: `SeriesReportDTO.timeline`, one
  entry per day of the period — `none`, `on_time`, `late` or `skipped` (the
  worst when a day has several).

### Changed
- **A weekly rule names three or more days in short**: "Every week on
  Mon-Sat", "Every week on Mon, Tue, Thu, Sat" (runs of three or more days
  collapse); one or two days stay as before ("Every week on Mondays and
  Fridays"). Shown wherever the rule is.
- **A series' `rate` is the period's** (completed ÷ completed + skipped),
  not its whole life's. `streak` stays the current streak (documented).
- **A report never goes past today**: an end date in the future is today,
  a start in the future is refused.

### Fixed
- **The report's `period` came back as a context name** ("none", "Estudo")
  when some task had an estimate and measured time: a loop variable
  shadowed the period's label. It is "this week", "this month",
  "last 7 days" or "custom" again.

## [0.29.0] — 2026-10-02

Product Backlog 02, owner's decisions of 2026-10-02.

### Changed
- **A dependency the user set is never ignored** (S2): completing a task
  that waits on another open task is refused saying what it waits on
  (`'Paint' is waiting on 'Get the keys': finish that first, or remove the
  dependency…`), and so is completing a parent whose open subtask waits —
  it names the subtask and what holds it; done or cancelled first, removed,
  or the subtask deleted, and the parent goes. Before, completing the
  parent took a waiting subtask along. `Task.mark_as_done` no longer
  takes a blocked task out of its wait.
- **Reopening a parent brings back the subtasks it closed along with it**
  (S5; `closed_along`, found by the history's `caused_by`): a subtask done
  or cancelled before, or by itself, stays closed. One undo takes them all
  back. `TaskOutputDTO.reopens_with` (the card says how many),
  `TaskStatusChangedOutputDTO.subtasks_reopened`.
- **A deleted task no longer shows in "Waits on" or "Blocks"** (D1); it is
  back when it is restored or the delete is undone.

### Fixed
- **An undo could take away what another device did since** (G2/G3, tried
  with two devices and a server): it restores the task's whole snapshot, so
  a title or date the other device changed after the command went back too,
  on every device — and the edits of a next occurrence the other device had
  changed went into its tombstone. Undo is now refused (the preview's
  `blocked`) when a task the command changed, made or closed along was
  changed by another device after it.

## [0.28.0] — 2026-10-02

### Added
- **Saved views** (product Backlog 03, Part 2; owner's decisions of
  2026-10-02): the task list's filters under a name, as data — the fields
  of `ListTasksRequest` (its owner aside), dates as typed, a context by its
  name — so any interface runs them (`list_request(user_id, filters,
  **overrides)`). This device's by default, or every device's
  (`everywhere`: it syncs, `SyncEntity.TASK_VIEW`); this device's own hides
  every device's of the same name, there. `TaskView`, `ViewScope`, the
  `TaskViewRepository` port (`uow.task_views`), `SaveTaskViewUseCase`,
  `ListTaskViewsUseCase`, `GetTaskViewUseCase`, `RemoveTaskViewUseCase`,
  `TaskViewNotFound`.

## [0.27.0] — 2026-10-02

### Added
- **Every device of an account runs the same version** (owner's decision,
  2026-10-02; product Backlog 02, G1): the same `major.minor`, fixes may
  differ. `AppVersion` (`b_domain/value_objects/app_version.py`); the
  server keeps the version each device syncs with
  (`SyncDevice.app_version`, `SyncServerStore.seen(…, app_version)`) and
  refuses push, pull and joining to a device behind the account's newest
  (`UpdateRequiredError`, a `SyncRefusedError` with `newest` and `this`).
  A device that says no version is older than any that does; a revoked
  one holds nobody back. `PushInputDTO`, `PullInputDTO` and
  `RegisterSyncDeviceInputDTO` take `app_version`; `DeviceInfo`,
  `ServerDeviceOutputDTO` and `SyncDeviceOutputDTO` show it.

## [0.26.0] — 2026-10-02

What acts on several tasks at once (product Backlog 02, owner's decisions
of 2026-10-02).

### Added
- **One undo takes back the whole command typed** (`task done a b c`: the
  three). `TaskHistoryEntry.command_id`; `UnitOfWork(command_id=…)` writes
  it on every entry (the interface makes one per command);
  `TaskHistoryRepository.of_command`. `undo` takes back every change of the
  newest command, newest first, in one transaction, or none (a purged task
  refuses the whole command); the preview lists them (`more`), and so does
  the result. Changes from before commands were recorded go back one at a
  time, as before.
- `DeleteTaskOutputDTO.series_ended`: the deleted task repeated, so no
  next occurrence comes (to skip one occurrence, cancel it).
- **A parent ready once its last subtask is done:**
  `CompleteTaskOutputDTO.parent_ready` (the parent, still open, when none
  of its subtasks is) — the interface asks whether it is done too.

### Changed
- **A dependency stays within a family** (`check_family`,
  `check_family_links`): a subtask waits only on its siblings and only its
  siblings wait on it; a task of its own waits only on tasks of their own.
  Moving a task under a parent (or out of one) while a dependency links it
  outside its new family is refused — "remove the dependency first"
  (removing it in the same edit is enough). A parent no longer waits on its
  own subtask. Existing links are not touched.

## [0.25.0] — 2026-09-28

### Added
- **The tasks due on one day** (`ListTasksRequest.due_on`, asked by the
  owner): "today", "2026-09-28" — from the day's first minute to its last
  (a time given is ignored); the projected occurrences too. Not with
  `due_before`/`due_after`. The fake repository now filters by due date as
  the database does.

## [0.24.2] — 2026-09-28

### Fixed
- **Anyone at the device could sync it, list its account's devices or
  revoke one** — the device's token was enough, with nobody logged in
  (found by the owner). `RunSyncInputDTO`, `SyncTokenInputDTO` and
  `RevokeSyncDeviceInputDTO` take the `user_id` of who asks; the use cases
  refuse anyone but the account the device syncs (`NotThisAccountError`,
  checked by `joined_state`). Enterprise's, the CLI's and axiom-web's
  tests adapted in the same piece of work.

## [0.24.1] — 2026-09-27

### Fixed
- A subtask's notes and errors read as people say them: a parent's
  estimate in hours ("now takes 2h50", `minutes_text`), not "170 min"; the
  parent's due date as typed ("is due 2026-12-10 18:00"), without
  "(Local)".

## [0.24.0] — 2026-09-27

Subtasks are a parent's checklist, as tasks (owner's decisions,
2026-09-27): one level, never repeating on their own, never "bigger" than
their parent. The parent rules, and says what it changed.

### Added
- **`AddSubtasksUseCase`** (`AddSubtasksInputDTO` →
  `SubtasksAddedOutputDTO`): one subtask per title under a task, in one
  change — one undo takes them all back, with what they changed on the
  parent. A subtask takes from its parent what it is not given (due date,
  priority, context).
- **A subtask is never bigger than its parent**
  (`c_application/use_cases/task/relations.py`): due no later (no date is
  the latest of all), priority no higher — what is asked beyond it is
  refused, on create and on edit. A task moved under a parent
  (`parent_id`) is brought within it instead, and told so.
- **The parent's estimate covers its subtasks'** (cancelled ones left
  out): when they take longer together, it grows to their sum; it cannot be
  edited below it; removing a subtask leaves it.
- **The parent rules:** moving its due date takes along the open subtasks
  due with it (the date they inherited), wherever it goes — away too; the
  ones that would be later come to it; the earlier ones stay. Lowering its
  priority lowers the higher ones. Each such change is an edit of the
  subtask, linked to the parent's.
- **A recurring parent brings its subtasks** to its next occurrence, open
  again: the ones it has then (added ones in, deleted ones out), each as
  far before the parent's due date as it was (`shifted_due`). Their IDs are
  known ahead (`subtask_copy_id`), one row on every device; a dependency
  between siblings points to the sibling's copy. The next occurrence's
  estimate covers them.
- `TaskOutputDTO.notes`: what a change did on its own, to tell the user.
  `TaskStatusChangedOutputDTO.subtasks_along` and `parent_reopened`.
- `TaskEditedEvent`, `TaskCancelledEvent`, `TaskArchivedEvent` and
  `TaskReopenedEvent` carry `caused_by`; undo brings back whatever a change
  changed along, of any of these kinds.

### Changed
- **One level of subtasks:** a subtask takes no subtasks; a task with
  subtasks, or a recurring one, does not become a subtask; a closed or
  deleted task takes none.
- **Completing a parent completes its open subtasks, always**, at the same
  time — one waiting on another task too. `CompleteTaskRequest` and its
  `with_subtasks` are gone (`TaskByUserRequest`), and so is
  `subtasks_waiting`.
- **Cancelling a parent cancels its open subtasks; archiving it archives
  its closed ones; reopening a subtask of a closed parent reopens the
  parent** (refused under an archived one). Undo takes each back together.
- A subtask never repeats on its own: one that did (from before) makes no
  next occurrence.

### Fixed
- The fake repository's `get_subtasks` returned deleted subtasks (the
  database does not), oldest first as the database.

## [0.23.0] — 2026-09-27

A task's relations, seen and edited (owner's decisions, 2026-09-27):
parents and subtasks at any depth, and dependencies kept once done.

### Added
- **Editing the parent and the dependencies** (`UpdateTaskInputDTO`):
  `parent_id` / `remove_parent`, `add_dependencies` / `remove_dependencies`
  (ID prefixes). Never a loop: a task under its own subtask, or two tasks
  waiting on each other however indirectly, is refused
  (`c_application/use_cases/task/relations.py`). The history records the
  parent and the dependencies by title; undo brings them back (they are in
  `Task.snapshot`).
- **Relations in `TaskOutputDTO`**, where a task is shown on its own (get,
  create, update): `parent`, `subtasks` (direct), `open_subtasks` and
  `all_subtasks` (any depth), `waits_on` (done ones kept) and `blocks`, as
  `TaskLinkDTO`; lists carry `parent_title`.
- **Completing a parent with its subtasks**: `CompleteTaskRequest.with_subtasks`
  closes its open subtasks at any depth (one waiting on another task stays:
  `subtasks_waiting`), linked to its completion — one undo takes them all
  back, a recurring subtask's next occurrence included.
- **Deleting a parent takes its subtasks along** (`subtasks_deleted`);
  `task restore` and undo bring them back with it.

### Changed
- **Dependencies are kept once done.** `depends_on` holds every task a task
  depends on; it waits (blocked) while one of them is open, and waits again
  if one is reopened, restored or its change undone. `FollowBlockersHandler`
  (was `UnlockTaskDependenciesHandler`) looks again on completed, cancelled,
  deleted, reopened, restored and undone. `Task.is_blocked` is the status;
  `add_dependency`/`remove_dependency` gave way to `set_dependencies`,
  `follow_blockers` and `move_under`. A task started or paused is never
  put back to waiting.
- `TaskCompletedEvent`, `TaskDeletedEvent`, `TaskRestoredEvent` carry
  `caused_by` (a parent's change made them); undo reverts what a change made
  along, recursively. The undo preview tells them apart: `also` (tasks the
  change made, taken away) and `along` (tasks it closed or deleted with it,
  back as they were).

## [0.22.2] — 2026-09-27

### Fixed
- **A native build (Nuitka) failed on start** with `NameError` on a type
  parameter: on Python 3.12 and 3.13, Nuitka 4.2 evaluates the annotations
  of a function nested in a PEP 695 generic (`class Registry[K, T]`,
  `def tracks_entity[**P, R]`) outside the type parameters' scope. The
  modules with PEP 695 generics now start with
  `from __future__ import annotations` (annotations are not evaluated):
  `a_core/persistence/repository.py`, `b_domain/ports/use_case.py`,
  `c_application/use_cases/sync/devices.py`,
  `c_application/use_cases/sync_server/_common.py`. Nothing changes when running from the code.

## [0.22.1] — 2026-09-26

### Fixed
- **The same occurrence completed on two devices made two next ones.** The
  next occurrence's ID is now known ahead — `occurrence_id(series_id, due)`,
  a UUID5 of the series and the due date (`b_domain/entities/task.py`) — so
  both devices make the same row and sync merges it. `Task.create` takes a
  `task_id` for it.
- **Reopening and completing again made a second next occurrence.** The
  handler (`CreateRecurringTaskHandler`) skips an occurrence that is already
  there, and brings back one an undo took away (`Task.come_back_as`: the
  tombstoned row takes the new one's fields and its creation, so a second
  undo takes it away again).
## [0.22.0] — 2026-09-26

### Changed
- **`ListSyncDevicesUseCase` returns `SyncDevicesOutputDTO`** (its
  `devices`), not a bare list: an interface presents a DTO by its type (the
  CLI's registry). axiom-web's tests adapted in the same piece of work.

## [0.21.0] — 2026-09-26

The sync server's side (Part 5 of the product backlog): the server keeps the
log and nothing else — it never applies an operation, never needs the task
schema and never knows the merge rule. Enterprise 0.16.0 stores it; axiom-web
serves it.

### Added
- **`SyncServerStore`** (`b_domain/ports/sync_server_store.py`): invites,
  accounts, devices and the log (one increasing sequence for the server; an
  account's cursor is the last sequence it pulled).
- `SyncAccount`, `SyncDevice`, `new_secret`, `secret_hash`
  (`b_domain/value_objects/sync_server.py`): a device's token and an invite
  code are shown once and kept only as a SHA-256 hash.
- **Use cases** (`c_application/use_cases/sync_server/`): `CreateInvite`,
  `CreateSyncAccount` (uses the invite up; username of 3 to 32 letters,
  digits, `._-`; password of 8 or more), `RegisterSyncDevice` (a token of
  its own), `AcceptPush` (up to 1000 operations, each from the device that
  pushes, with a clock at most a day ahead of the server's; the ones it
  already has are ignored), `ServePull` (pages of up to 1000),
  `ListServerDevices`, `RevokeServerDevice`.
- `DeviceNotAllowedError`, `WrongCredentialsError`, `SyncConflictError`
  (all `SyncRefusedError`), so an interface can answer each its own way.
- A test joins and syncs two devices through the server's use cases in the
  same process.

## [0.20.0] — 2026-09-26

Sync reaches the application (Part 5 of the product backlog): the ports a
device and the server's client implement, and the use cases the CLI will
call. Enterprise 0.15.0 implements `SyncStore`; the server's side and the
HTTP client come with axiom-web.

### Added
- **`SyncStore`** (`b_domain/ports/repositories/sync_store.py`), now
  `uow.sync`: the device's state (`SyncState`: server, account, device,
  clock, cursor, last sync and error), the operations waiting to be pushed,
  the clocks it keeps, `apply` (another device's changes, straight to the
  data), `snapshot` (every row as a new one, for the first push) and
  `adopt_account` (a device joining an existing account becomes it).
- **`SyncTransport`** (`b_domain/ports/sync_transport.py`): create an
  account from an invite, register a device (a token of its own), push,
  pull a page after a cursor, list and revoke devices.
  `SyncUnavailableError` / `SyncRefusedError` (and `NotJoinedError`,
  `AlreadyJoinedError`) in `b_domain/exceptions/sync.py`.
- **Use cases** (`c_application/use_cases/sync/`): `JoinSyncUseCase` (the
  first device creates the account with its own user ID; the next ones
  become it; the password typed becomes the local one), `RunSyncUseCase`
  (push in batches, then pull pages, each applied with its cursor in one
  transaction; a failure is kept in the state), `GetSyncStatusUseCase`,
  `ListSyncDevicesUseCase`, `RevokeSyncDeviceUseCase` (by name or ID
  prefix; not this device). Tests run two devices against a fake server.
- `TaskHistoryEntry.device_id`: the device that made the change.

### Changed
- **`undo` only takes back changes made on this device**: once the device
  syncs, a change another device made (and sync brought) is skipped.

## [0.19.0] — 2026-09-26

The first piece of sync between devices (Part 5 of the product backlog):
the rule every device follows, pure and with no I/O. Nothing uses it yet —
enterprise's change capture and the server come next — so enterprise and
the CLI need no change.

### Added
- **`Hlc`** (`b_domain/value_objects/sync.py`), a hybrid logical clock:
  milliseconds, a counter and the device, compared in that order (the
  device breaks ties). `tick(now)` for a local change never goes back, even
  when the device's time does; `receive(remote, now)` moves past a clock
  from another device; `is_ahead_of(now, tolerance)` spots a device whose
  time runs ahead. As text (`str`/`parse`) it sorts like the clock.
- **`SyncOperation`**: one changed field of one row (`SyncEntity`: user,
  context, calendar day, task, time entry, history), with `CREATED` (a new
  row, every field in its value) and `DELETED` (final); `to_payload` /
  `from_payload` for the wire. `FieldKey` names a field of a row.
- **`plan_merge(incoming, known)`** (`b_domain/services/sync_merge.py`):
  what a batch of operations changes on a device — the last writer wins,
  field by field; a deletion is final; a row created on two devices merges
  field by field and keeps the earliest creation; the same operation twice
  changes nothing. It returns the rows to create, change or delete (a row
  after the rows it points to), the clocks to keep, what was dropped and
  the latest clock. A test replays random edits in random orders and
  batches on four devices and checks they end the same.

## [0.18.1] — 2026-09-26

### Fixed
- **A new task's dependencies and parent took only a full UUID**
  (`'depends_on' parameter contains invalid UUIDs` for `071d7f23`): they
  are found by ID or ID prefix among the user's own tasks, like every other
  task reference (`find_task`). A dependency that does not exist is now
  refused — a full UUID of nothing was accepted, and blocked the task
  forever. `task ls --parent` takes a prefix too (it listed nothing).

## [0.18.0] — 2026-09-26

Quick wins (Part 7 of the product backlog). Enterprise 0.14.0 and CLI
0.21.0 pick it up.

### Added
- **Tags** on tasks: `Task.tags` (lower case, no `#`; letters, digits,
  `-`, `_`, up to 30), `Task.set_tags`, `normalize_tag(s)` (a text may hold
  several: "home, urgent"). `tags` on create; on edit `tags` (replace),
  `add_tags`, `remove_tags`; `TaskOutputDTO.tags`. In the edit history
  ("#home → #home #urgent"), the undo snapshot, and the next occurrence of
  a recurring task. Listing by `tags` asks for every one of them.
- **The inbox**: `CreateTaskInputDTO.use_active_context=False` leaves a new
  task without a context even with one active; `ListTasksRequest.inbox`
  lists the open tasks with no due date and no context, in any context.
  `TaskFilter.has_context` / `has_due_date`.
- **Skipping a region's holiday every year, by its name**:
  `SkipHolidayUseCase` (a name or part of one, among the next year's
  holidays; `skip=False` counts it again) and the `skipped_holidays`
  preference ("Corpus Christi; Carnival"). `WorkCalendar.skipped`,
  `is_skipped`, `counts_as_holiday`; a skipped holiday is a business day
  (own days still win). The calendar marks it (`skipped`) and lists them.
- `a_core.text.fold` (lower case, no accents, single spaces).

### Changed
- Coverage floor 82.6% → 83% (587 tests).

## [0.17.0] — 2026-09-26

Choosing the holiday region (Part 6 of the product backlog). Enterprise
0.13.0 and CLI 0.19.0 pick it up.

### Added
- **`ListHolidayRegionsUseCase`**: every country, a country's subdivisions
  (the query is its code: `BR`), or a search by code or name (`bra`,
  `Brasil`, `br-paulo`) — case and accents never matter, and when nothing
  contains the text, a name a typo away from it or from its start (`bras`;
  one letter up to five, two beyond) is found. Names are the provider's
  (English for countries). Marks the user's region.
- `HolidayRegion` (code and name); `HolidayProvider.regions(country)`.
- `c_application/utils/holiday_regions.find_regions`.
- **`UnknownHolidayRegionError`**: an unknown region — or one that is not
  even shaped like a code, such as "Brazil" — now says which ones are
  close ("Did you mean BR (Brazil)?").

### Changed
- Coverage floor 82.3% → 82.6% (565 tests).

## [0.16.0] — 2026-09-26

Business days (Part 6 of the product backlog): what a business day is now
belongs to the user. Enterprise 0.12.0 and CLI 0.18.0 pick it up.

### Added
- **`WorkCalendar`** (`b_domain/value_objects/work_calendar.py`): work
  days of the week, a region's holidays, and the user's own days, each
  above the one before. `CalendarDay` (a day off or a working day, **once
  or every year**; a one-off wins over a yearly one on the same date) and
  `CalendarDayKind`.
- **Preferences `work_days`** (`mon,tue,wed,thu,fri` by default; names or
  ranges such as `sun-thu`, stored in canonical form) and
  **`holiday_region`** (`BR`, `BR-SP`, `US-CA`…; empty: no holidays).
  `UserPrefs.work_weekdays`.
- **Ports**: `HolidayProvider` (a region's holidays, whether it is known,
  the country of a time zone) and `CalendarDayRepository`; the unit of work
  exposes `calendar_days` and `holidays`.
- **Use cases** `ShowWorkCalendarUseCase` (work days, region, and the
  holidays and own days from today up to a year ahead, or `ahead`; with no
  region, the one the time zone suggests), `SetCalendarDayUseCase` (adds or
  replaces; says when it changes nothing) and `RemoveCalendarDayUseCase`.
- `PrepareUserPreferencesUseCase` suggests a holiday region from the time
  zone (`timezone` in, `suggested_holiday_region` out); updating the
  preferences refuses a region whose holidays are not known.
- **Dates as `MM-DD`**: the next one, today included (`12-25`, `02-29` on
  the next leap year), with an optional `HH:MM` — in every date the user
  types.
- `RecurrenceRule.uses_business_days` / `with_business_days`,
  `Task.use_business_days` and `c_application/utils/work_calendar.py`
  (`load_work_calendar`, `use_work_calendar`: loaded only when a task
  needs it).

### Changed
- **"The Nth business day" counts the user's business days** — work days,
  their region's holidays, their own days — on create, edit, list, show,
  the next occurrence and the calendar export. It was Monday to Friday,
  hard-coded in three places (`# TODO: holidays`).
- `BusinessDayRule.is_business_day` defaults to Monday to Friday (it is
  the user's calendar, not data: nothing rebuilds it on the way back from
  storage any more); `RecurrenceFactory` no longer requires it.
- Coverage floor 80.2% → 82.3% (553 tests).

### Removed
- **The `skip_weekends` preference**, which nothing read: `work_days`
  replaces it (enterprise converts what is stored).

## [0.15.0] — 2026-09-26

Timers and estimates (Part 4 of the product backlog). Enterprise 0.11.0
and CLI 0.17.0 pick it up.

### Added
- **`StartTaskUseCase` / `PauseTaskUseCase`** (`TaskTimerOutputDTO`): a
  `TimeEntry` opens and closes; **one thing at a time** — starting a task
  pauses the one that was running (its pause is `caused_by` the start, so
  undoing the start resumes it). `Task.start` (→ in progress; a blocked or
  closed task cannot start) and `Task.pause`; `TaskPausedEvent`;
  `TaskStartedEvent` no longer needs a context or Flow's momentum.
  History actions `started` and `paused`.
- **Undo of timers**: undoing a start throws its session away; undoing a
  pause runs the same session again. Any other undo brings "in progress"
  back as paused (undo never starts a timer).
- **Estimates**: `estimated_minutes` on create (default: the
  `default_task_duration_minutes` preference, which did nothing) and edit
  (`Task.update_estimate`); in the snapshot and the edit history.
- **Estimates that learn**: a completion with measured time updates the
  task's running average (`Task.record_duration`), which becomes the next
  occurrence's estimate — the handler already used it; nothing computed it.
- `TaskOutputDTO.estimated_minutes`, `time_spent_minutes`, `running_since`
  (on show and on the timers' answers); `timer.time_of`.
- **Report**: time measured inside the period (the part of each session in
  it), in all and by context; estimated vs. actual of what was done with
  measured time, in all and by context; the best hours (when completions
  happen most, from 5 on).
- `Entity.peek_events()`; `TimeEntry.resume()`; `TimeEntryRepository.delete`.

### Fixed
- **A completion counted only the running session** (`actual_minutes`):
  every session of the task counts now, the paused ones too.

### Changed
- Coverage floor 79.2% → 80.2% (494 tests).

## [0.14.0] — 2026-09-26

Reports and series (Part 3 of the product backlog). Enterprise 0.10.0
stores the series; the CLI 0.16.0 has `axpro report` and `task log --series`.

### Added
- **`ReportUseCase`** (`ReportRequest`: the last 7 days by default, `week`
  from the user's `week_start`, `month`, or `start`/`end` as typed) →
  `ReportOutputDTO`: done, created, cancelled; done on time, late or
  without a due date — **against the due date the task had when it was
  completed** (its history snapshot); per day, by context and by priority;
  the series with something done or missed in the period (done, missed,
  current streak, completion rate), and how many others are going with
  nothing in it. An undone change does not count.
- **Series**: `Task.series_id` — set when a task gets a rule (the first
  occurrence's ID), carried to each next occurrence, kept in the snapshot
  (undo) and when the task stops repeating.
- `GetTaskHistoryUseCase` takes a `TaskHistoryRequest` (was
  `TaskByUserRequest`) with `series`: the whole series' history;
  `TaskHistoryOutputDTO.series_size`; each entry says its `task_id`.
- History port: `between(user, start, end)` and `list_for_tasks`.
  `TaskFilter.deleted` is `bool | None` (None: both); `series_id` and
  `in_series`. `TaskOutputDTO.series_id`.

### Changed
- Coverage floor 78.5% → 79.2% (488 tests).

## [0.13.0] — 2026-09-26

Undo and deleted tasks as tombstones (Part 2 of the product backlog).
Enterprise 0.9.0 stores them; the CLI 0.15.0 has `undo` and `task restore`.

### Added
- **Undo**: `UndoPreviewUseCase` (what would be undone, whether it can be,
  what goes with it) and `UndoUseCase` (it refuses if the last change is no
  longer the one the preview showed). It walks back in time: each run
  takes back the newest change of the user not undone yet, so a snapshot is
  never restored over a later change. What a change made on its own goes
  with it (the next occurrence of a completed recurring task:
  `TaskCreatedEvent.caused_by`, passed by `create_next_occurrence`).
- **Snapshots**: `Task.snapshot()` (status, dates, title, description,
  priority, energy, context, due date, the whole rule) travels as
  `previous` in the events of every change and is kept in the history;
  `Task.revert_to(now, snapshot, undoes, action)` — undo is not a
  transition, the state machine does not apply. Rules to and from plain
  data: `recurrences/_serial.py` (every rule class, round-trip tested).
- **Tombstones**: `Task.deleted_at`; `mark_deleted` no longer removes the
  task (the use case updates it), `Task.restore` and `RestoreTaskUseCase`
  bring it back. Searches see only live tasks — `find_by_id_prefix(…,
  deleted=True)` and `TaskFilter.deleted` / `ListTasksRequest.deleted` see
  only the deleted ones; `get_by_id` sees both. `purge_deleted(user,
  before)` removes them for good; the delete use case runs it with the new
  preference **`keep_deleted_days`** (30; 0: deleted for good at once).
  `DeleteTaskOutputDTO.kept_days`.
- History: `TaskAction.RESTORED` and `UNDONE`; entries carry `entry_id`
  (their event's id), `previous`, `caused_by` and `undoes`;
  `TaskHistoryRepository.recent` and `caused_by`. Events
  `TaskRestoredEvent`, `TaskUndoneEvent`.

### Fixed
- **Deleting a task its dependents waited on left them blocked forever**:
  `UnlockTaskDependenciesHandler` also reacts to `TaskDeletedEvent`.

### Changed
- `c_application/mappers/history_mapper.py` (entry → DTO), shared.
- Coverage floor 76.8% → 78.5% (480 tests).

## [0.12.0] — 2026-09-26

The task history (Part 1 of the product backlog). Enterprise 0.8.0 stores
it; the CLI 0.14.0 shows it (`axpro task log`).

### Added
- **Every change to a task is an event**: `TaskEditedEvent` (with the
  changed fields, before → after, as text) is now raised — once per edit,
  from a snapshot the use case takes before and after — and so are
  `TaskReopenedEvent`, `TaskArchivedEvent` and `TaskDeletedEvent` (the last
  two existed and were never raised). `TaskCreatedEvent` carries `user_id`.
- **The unit of work writes the history** (`TaskHistoryEntry`: action,
  when, changes, note) in the same transaction as the change and the
  outbox, through the new port `TaskHistoryRepository`
  (`uow.task_history`); `b_domain/events/history.history_entry` maps
  events to entries. The history of a deleted task stays.
- `GetTaskHistoryUseCase` → `TaskHistoryOutputDTO` (oldest first).
- `Task.completed_at` (set on done, cleared on reopen) and
  `TaskOutputDTO.completed_at`.
- **`b_domain/events/registry.EVENT_REGISTRY`**: every event by name, for
  the outbox relay — interfaces use it instead of their own list (an event
  missing from theirs failed on every relay, forever).

### Fixed
- **Rebuilding an event from the outbox turned a `dict`/`list` field into
  text** (`DomainEvent._deserialize_value` fell back to `str`): containers
  now come back as they were.
- The test fakes behave like the real unit of work: the repositories track
  into the UoW's set, and there is an in-memory outbox — events recorded in
  use case tests used to go nowhere.

### Changed
- Coverage floor 75.5% → 76.8% (457 tests; coverage 76.9%).

## [0.11.1] — 2026-09-26

### Fixed
- **An ID prefix with a dash, or longer than the short ID, found nothing**
  (on SQLite, which stores UUIDs without dashes): `45e45de9-55` or the full
  UUID from a card's footer. `IdPrefix` now compares by `hex` (lowercase,
  no dashes) with `matches(id)`; it takes up to 36 characters (a full UUID)
  and only hex digits and dashes (a clearer error than "not found").
  `find_context` and the test fakes use the same rule; enterprise 0.7.2
  does it in SQL.

## [0.11.0] — 2026-09-26

Closes, with enterprise 0.7.1, the item "time entries, behavior metrics and
profiles are created without `_seen_entities`" (enterprise Backlog 01,
Part 5).

### Changed
- **`TimeEntryRepository` is a `BaseRepository`** (like the task, user and
  context ports): the entries it hands out are tracked by the unit of work,
  so an event a `TimeEntry` records reaches the outbox — ready for the
  timers of the product backlog. Implementations take `seen_entities` and
  decorate `add`, `get_*`, `find_by_user` and `search` with
  `@tracks_entity` (the base class refuses them otherwise). Breaks
  implementers: enterprise adapts in 0.7.1.
- Behavior metrics and profiles are not tracked: they are value objects,
  which record no events.

## [0.10.0] — 2026-09-26

`set_pos` works with weekly rules too, and is never silently dropped
(owner's request, 2026-09-26: "the second or the last day of the month or
of the week").

### Added
- **`WeeklyPositionalRule`**: the Nth day of the week — `set_pos` 1 to 7
  from the week's first day, -1 to -7 from its end ("Every week on the last
  day (Sunday)"). The week starts on the user's `week_start` preference
  (`week_start` on the rule: 0 = Monday, 6 = Sunday), passed by create and
  edit (`build_recurrence(…, week_start=)`, `WEEK_STARTS`). RRULE:
  `BYDAY=MO,…,SU;BYSETPOS=n;WKST=…`.
- `BySetPosRequiresWeeklyOrMonthly` (replaces
  `BySetPosRequiresMonthlyFrequency`) and `BySetPosWithWeekdaysInAWeek`.

### Fixed
- **A position was silently ignored** with a weekly rule, with days of the
  month, and with daily/yearly/hourly rules: the task repeated as if it had
  not been given. The factory now builds the weekly rule, or refuses the
  combination saying why (`BySetPosWithMonthDays` has a clearer message).
  Monthly positions are unchanged: alone, the Nth day of the month; with
  weekdays, the Nth of each of them ("the second Friday").

### Changed
- Coverage floor 75.1% → 75.5% (439 tests).

## [0.9.0] — 2026-09-25

Editing a task's recurrence (owner's decision, 2026-09-25: the current
occurrence keeps its due date; the ones after it follow the new rule).

### Added
- `UpdateTaskInputDTO.recurrence` **is applied** (it was ignored) and
  `remove_recurrence` stops repeating. The new rule starts at the task's
  due date — so it keeps its time of day — or at `recurrence.start_date`;
  a task without a due date gets the rule's first occurrence as one.
- `Task.change_recurrence(now, rule | None)`; the rule and the due date must
  share their kind (fixed/floating).
- `c_application/utils/recurrence_input.build_recurrence`: create and edit
  build rules the same way (an end date alone covers that whole day).
- `TaskOutputDTO.recurrence` (`RecurrenceOutputDTO`): the rule as the fields
  it is created from (`RecurrenceMapper`), so an interface can edit it.
- **The update's result previews what comes next**: `next_occurrences` up to
  `days_ahead`, but at least the next one and at most ten
  (`UpdateTaskUseCase.PREVIEW_MAX`), hourly rules included.
  `Task.upcoming_occurrences(…, include_sub_daily=, at_least=)`;
  `TaskMapper.to_output(…, occurrences=)`.

### Fixed
- **`count` never ended a series**: every occurrence carried the full count
  and it was never checked. Now `count` is how many are left, the current
  one included: each new occurrence carries one fewer, the one with 1 is the
  last, and the projection stops there too.

### Changed
- Coverage floor 74.6% → 75.1% (423 tests).

## [0.8.0] — 2026-09-25

What an edit can change, for the CLI's editor mode.

### Added
- `UpdateTaskInputDTO.remove_due_date` and `remove_context`; asking to set
  and to remove the same thing is refused.
- `Task.move_to_context` and `Task.update_energy`.

### Changed
- Coverage floor 74.4% → 74.6% (415 tests).

### Fixed
- `UpdateTaskUseCase` **ignored `context_id` and `energy_level`**: they
  were in the DTO and never applied. The context is found by name or ID
  prefix (`find_context`); the energy takes a name or a number
  (`energy_level: str | int`).

## [0.7.0] — 2026-09-25

Due dates as people type them, a default due time and the projection of
recurring tasks (owner's requests, 2026-09-25). Enterprise and the CLI pick
it up in 0.6.0 and 0.10.0.

### Added
- **`c_application/utils/date_input.py`**: `DateInput` (a datetime, a date
  without time, or a text) and `resolve_date_input(value, today=…)`, which
  takes `2026-10-01`, `2026-10-01 14:00`, `today`, `tomorrow`, `yesterday`
  (optionally followed by `HH:MM`) relative to the user's today. New
  expressions go in its `_DAY_OFFSETS` (or next to it): the use cases do not
  change. Also `local_today`, `at_time`, `end_of_day`, `resolve_horizon`
  (a number of days or a date).
- **Preference `default_due_time`** (`"23:59"`, validated and normalized to
  `HH:MM`; `UserPrefs.default_due_clock`): a due date typed without a time
  gets it — on create, on edit and for a recurrence's first date. A
  recurrence with no first date starts today at that time (before: the
  creation instant). A recurrence's end date typed without a time covers
  that whole day.
- **Preference `days_ahead`** (7, 0 to 366) replaces
  `recurring_tasks_visible_ahead_days` (14, never used; the stored key is
  now ignored, so every account gets 7).
- **Projection of recurring tasks**: `Task.upcoming_occurrences(now, until)`
  — the occurrences after the current one, still ahead, up to `until`;
  hourly rules are not projected. `ListTasksRequest.ahead` (days or a date;
  default `days_ahead`) fills `TaskListOutputDTO.projected` with copies of
  the open recurring tasks at each future date (`TaskOutputDTO.is_projected`,
  the current occurrence's `id`), sorted by date and inside the due filters.
  `GetTaskRequest.ahead` does the same for `next_occurrences`; create and
  update project with `days_ahead`. `RecurrenceRule.is_sub_daily`.

### Changed
- `CreateTaskInputDTO.due_date`, `UpdateTaskInputDTO.due_date`,
  `RecurrenceInputDTO.start_date`/`end_date` and `ListTasksRequest.due_before`
  /`due_after` are `DateInput`; `RecurrenceInputDTO.start_date` is optional.
  In the list filters a date alone means its midnight.
- `TaskOutputDTO.next_occurrences` only has the occurrences after the due
  date, up to the horizon (before: the next five from now, the current one
  included). `TaskMapper.to_output(…, occurrences_until=…)` replaces
  `occurrences_count`; **`GetTaskRequest.n_occurrences` is gone** (`ahead`).
- `ListTasksUseCase` always reads the user (preferences for the time zone
  and the horizon).
- Coverage floor 73.8% → 74.4% (412 tests); coverage reports one decimal.

## [0.6.0] — 2026-09-25

Reopen, archive and cancel a task (Backlog 02, Part 1, last item). For a
recurring task, cancelling skips one occurrence and the series goes on,
unless the cancel ends the series (owner's decision, 2026-09-25).
Enterprise and the CLI pick it up in 0.5.0 and 0.9.0.

### Added
- Use cases `ReopenTaskUseCase`, `ArchiveTaskUseCase` (both take
  `TaskByUserRequest`) and `CancelTaskUseCase` (`CancelTaskInputDTO`, with
  `end_series`); they return a `TaskStatusChangedOutputDTO(task,
  series_ended)`, so an interface can present the change apart from the
  task's detail. Cancelling stops the task's running timers.
- `TaskCancelledEvent(task_id, user_id, end_series)`, raised by
  `Task.mark_as_cancelled`. `CreateRecurringTaskHandler` reacts to it (the
  next occurrence, unless `end_series`) and so does
  `UnlockTaskDependenciesHandler` (a cancelled blocker will never be done,
  so it no longer holds its dependents back). Interfaces that rehydrate
  events from the outbox must add it to their registry.
- `NotRecurringTaskError`: `end_series` on a task that does not repeat.
- `c_application/utils/task_utils.find_task(uow, ref, user_id)`: one of the
  user's tasks by ID prefix (`EntityNotFound`, `AmbiguousIdentifierError`).

### Changed
- **Archiving is only for a closed task** (done or cancelled); open ones
  are done or cancelled first. `ARCHIVED` is no longer reachable from
  `SOMEDAY`, `PENDING`, `SKIPPED` or `ABANDONED`.
- **The full list hides archived tasks**: `include_closed=True` brings back
  done and cancelled ones; archived tasks only show when asked for with
  `status="archived"`.
- `Task.reopen` only accepts a done or cancelled task and turns a recurring
  occurrence into a one-off task (its series already moved on when it
  closed), so completing it again does not start a second copy of the
  series. `Task.archive` and `Task.mark_as_cancelled` explain what is wrong
  when the task is in the wrong state.
- `REOPENED` and `PAUSED` can go to `CANCELLED`.
- The fake `TaskRepository.find_by_id_prefix` in the tests is scoped by
  user, like the real one.
- Coverage floor 73% → 73.8% (368 tests).

## [0.5.0] — 2026-09-25

The active context can limit the task list (owner's decision: with a
context active, `task ls` shows only its tasks).

### Added
- `ListTasksRequest.use_active_context` (default `False`, the previous
  behavior): without a `context_id`, the list is limited to the user's
  active context, when there is one. An explicit `context_id` still wins.
- `TaskListOutputDTO.context`: the context the list was limited to
  (requested or active, with `is_active`), or `None` when it spans every
  context — so the interface can say which one it is showing.

## [0.4.0] — 2026-09-25

Closes Backlog 01, Part 4: contexts, from the entity to the use case.
Requires axiom-enterprise 0.4.0 (it implements the new port).

### Added
- **Context use cases** (`c_application/use_cases/context/`):
  `CreateContextUseCase`, `ListContextsUseCase`, `UpdateContextUseCase`
  (name, icon, description), `DeleteContextUseCase` and
  `SwitchContextUseCase` (the active context, or none). A context is found
  by **name** (ignoring case) or by **ID prefix** (`find_context`); names are
  unique per user, ignoring case (`ContextNameTakenError`).
- `ContextRepository` port (`add`, `update`, `delete`, `get_by_id`,
  `list_by_user`). Its `delete` must detach the context's tasks.
- `User.switch_context(now, context_id | None)`: writes
  `UserPrefs.active_context_id` and emits `ContextSwitchedEvent` when the
  active context really changes.
- `Context.create(now, …)` validates name (1–100 characters) and icon
  (1–20); `Context.update(now, …)` changes only what it is given;
  `Context.matches_name`.
- `TaskOutputDTO.context_id`; `context_name` and `context_icon` are filled
  in by every task use case (they were always `None`).

### Changed
- **Breaking:** `UnitOfWork` has a `contexts: ContextRepository` attribute —
  implementations must provide it.
- **Breaking:** `Context.id` is a `ContextId` (was a plain `UniqueId`), and
  `Context.create` takes `now` (time is injected, like everywhere else).
- **Breaking:** `ContextSwitchedEvent.new_context_id` accepts `None` (the
  filter turned off). The unused `SwitchContextRequest` DTO is gone.
- `CreateTaskInputDTO.context_id` and `ListTasksRequest.context_id` accept a
  context **name** or ID prefix, and fail with `EntityNotFound` when it does
  not exist — the CLI's `task add --context work` used to fail with "Invalid
  context ID." A new task inherits the active context only if it still
  exists.
- Coverage floor 68% → 73% (335 tests).

## [0.3.11] — 2026-09-25

### Changed
- **ruff replaces black as the formatter** (`ruff format`), in `make format`,
  `make check` and the pre-commit hooks; black left the dev dependencies.
  The reformatting touched 17 files, with no code change.
- **The whole repository is in English**: comments, docstrings, test data,
  `README`, `CLAUDE.md`, backlogs and this changelog (earlier entries
  translated). The only Portuguese left is language data for understanding
  user input (`pt` sections of `task_language_engine.toml` and the tests that
  exercise them).

### Fixed
- `.gitignore`: `.DS_Store (para macOS)` was read as a literal pattern, so
  `.DS_Store` was never ignored.

## [0.3.10] — 2026-09-25

### Changed
- **`make check` green** for the first time: the coverage floor went from the
  95% inherited from base-python-project to the real value (**68%**, measured
  68.7%), in `[tool.coverage.report] fail_under` — `make check` and the CI
  read the same number. The floor goes up with every piece of work that adds
  tests.
- **A real CI**: it triggers on `master` (was `main`/`develop`) and runs
  `make check` itself, instead of copied commands that pointed at
  `src/arch_pat_with_python`.
- ruff with `B` (bugbear) and `RUF`, as in base-python-project. What changed
  in the code: exceptions translated inside `except` now chain the original
  (`raise … from e`), which keeps the cause in the traceback; `__all__`
  sorted; typographic quotes and dashes (’ – ‑) replaced by ASCII in
  docstrings and comments; two tests that expected a generic `Exception` now
  expect `FrozenInstanceError`. `Description("")` as a default in
  `Task.create` is allowed in the config (a frozen value object).

## [0.3.9] — 2026-09-24

### Fixed
- **A floating task became "overdue" hours early**: `DueDate.is_overdue`
  read the wall-clock time in the timezone of `now` (UTC, the application
  clock) instead of the date's own timezone. In São Paulo, a 23:59 due date
  became overdue at 20:59. Found while building the CLI demo script.

## [0.3.8] — 2026-09-24

### Fixed
- **"Every N hours" recurrence never advanced** (hourly
  `SimpleIntervalRule`): it added the hours and then reapplied the start
  time, so every occurrence was the start itself. Completing such a task left
  `create_next_occurrence` (habit mode) in an infinite loop. Found while
  showing the next occurrences in `axpro task show`.

## [0.3.7] — 2026-09-24

### Fixed
- **`CreateTaskUseCase` dropped the time window** (`window_start`/
  `window_end`): "every 2 h between 08:00 and 20:00" became "every 2 h" all
  day long, silently. Found by the CLI's mypy.

## [0.3.6] — 2026-09-24

### Fixed
- `py.typed` markers (PEP 561) in `a_core`, `b_domain` and `c_application`:
  without them, the mypy of the core's users (enterprise, CLI) ignored every
  type from here (`import-untyped`) — 110 of enterprise's 153 errors were
  this.

## [0.3.5] — 2026-09-24

Found by enterprise's first integration tests (real database + outbox
relay).

### Fixed
- **Task events were stamped with the real clock**, not the `now` received:
  `TaskCreatedEvent` and `TaskCompletedEvent` now carry `occurred_at=now`.
  `CreateRecurringTaskHandler` computes the next occurrence from that instant
  — with a backdated completion (`completed_at`), it came out wrong.
- `TaskOutputDTO.is_blocked` was always `False`: `TaskMapper` did not fill it
  in. A task with a pending dependency now comes out `is_blocked=True`.

## [0.3.4] — 2026-09-24

mypy at zero (Backlog 01, Part 2, the mypy item) — packages **and tests**.

### Fixed
- **`MonthlyAllWeekdaysRule` broke when the month turned** when it had no
  `end_date` (`base_dt` was only computed with an end date): "every Monday of
  the month" raised `AttributeError` from the second occurrence on. Found by
  one of the mypy errors.
- Ports `UserBehaviorMetricsRepository` and `UserBehaviorProfileRepository`:
  `save` returns `None` and `get_by_user_id` returns `X | None` — as
  enterprise implements them and as the handler already used them.
- `TaskFilter.ids` accepts `Sequence[UniqueId]` (a list of `TaskId` did not
  type-check).
- `ExportTaskToCalendarHandler`: checks for a task that vanished between the
  two transactions and for a missing due date (before,
  `task.due_date.value` with a `None` due date).
- Test fakes follow the ports: `update`/`update_many` return the task;
  `get_by_id` with `user_id` does not break when nothing is found; the
  `FakeUnitOfWork` had `user_behavior_profiles` with the name glued to the
  type (the attribute did not exist).

### Removed
- The `ActivateContextUseCase` and `SwitchContextUseCase` sketches
  (`c_application/use_cases/contexts/`): they did not work and nobody
  imported them. The real context use cases are Backlog 01, Part 4.

### Changed
- mypy covers `a_core`, `b_domain`, `c_application` **and `tests`**
  (`[tool.mypy] files`); `make typecheck`, `make check` and the pre-commit
  hook run `mypy` with no arguments. `d_fake_infra/` (local) stays out.

## [0.3.3] — 2026-09-24

### Fixed
- `BusinessDayRule` did not define `_freq`: comparing two business-day rules
  (which enterprise does when updating a task) raised `AttributeError`. Found
  by the recurrence round-trip test through the database.

## [0.3.2] — 2026-09-24

Before `axpro config set` (CLI, Backlog 01, Part 4).

### Fixed
- `UserPrefs.update` validates the closed-value preferences: `timezone` (an
  IANA zone that exists), `week_start` (`monday`/`sunday`), `theme`
  (`light`/`dark`/`system`) and `working_hours_start/end` (0–23), with
  `InvalidValueError`. It used to accept anything — and a stored invalid
  timezone broke task creation later.

## [0.3.1] — 2026-09-24

Found while writing `task edit` and `task done` in the CLI (its Backlog 01,
Part 4).

### Fixed
- **Editing the due date** (`UpdateTaskUseCase`) made every task floating and
  broke (`AttributeError`) when the task had no due date yet. Now the task
  keeps its kind (fixed/floating) unless asked otherwise; a floating date
  keeps its timezone; the rest (a task without a due date, a fixed date typed
  as local time) is read in the user's timezone. `Task.update_due_date` now
  builds the due date like `create` does (`DueDate.from_params`).
- `CompleteTaskUseCase` tells "prefix not found" apart from "ambiguous
  prefix" (before, "Ambiguous IDs found" for both). The tests' fake
  repository now gives the same messages as the real one.

## [0.3.0] — 2026-09-24

Requested by the CLI (its Backlog 01, Part 4): `task ls` hiding what is
already out of the way.

### Added
- `TaskStatus.is_closed` and `TaskStatus.closed()`: `done`, `cancelled` and
  `archived` are the statuses that take a task out of the day-to-day lists.
- `TaskFilter.exclude_statuses` (empty = excludes nothing) and
  `ListTasksRequest.include_closed` (default `True`, the previous behavior).
  With `False`, the listing hides closed tasks — unless the request carries an
  explicit `status`, which wins.

## [0.2.2] — 2026-09-24

Closes Backlog 01, Part 3: the bugs the survey found by running the CLI.

### Fixed
- **Recurrence shown as "-"** for every rule that was not a simple interval:
  `format_task_recurrence` looked for attributes from before the March 2026
  refactor. Now each rule describes itself (`describe_pattern()`, abstract on
  `RecurrenceRule`) and the formatter only adds the end (`for N occurrences`
  / `until YYYY-MM-DD`).
- **Priority, complexity and energy typed as text** (`"high"`) broke
  `ListTasksUseCase` and `UpdateTaskUseCase`; the update failed even without a
  priority in the request (`Priority(None)`). New `LevelEnum.parse`: accepts a
  name (any case, `-`/space instead of `_`) or a number and **fails** with
  `InvalidValueError` listing the options.
- **The next occurrence of a recurring task lost attributes**: context,
  energy, complexity, dependencies and estimated duration carry over;
  `CreateRecurringTaskHandler` only swaps the estimate for the measured
  average when there is an average (it used to store 0).
- `GetCurrentUserUseCase` without a token raises `NotAuthenticatedError`
  (before, "invalid token").
- `ordinal_phrase`: "21st"/"22nd"/"23rd" (before "21th"), and positions from
  the end as "third to last"/"4th to last".

### Changed
- **Breaking:** `Priority.from_string` removed (it returned `MEDIUM` for any
  text); use `Priority.parse`. `Priority`, `EnergyLevel` and `TaskComplexity`
  inherit from `LevelEnum`; `str()` now gives "Very low" instead of
  "Very_low".
- `CreateTaskInputDTO.priority` is now `None` by default, and then
  `UserPrefs.default_task_priority` applies — before, the DTO default
  (`MEDIUM`) always beat the preference. `UserPrefs.update` validates and
  normalizes that preference.
- `LogoutUseCase` owns what it does: with no server session, logout is the
  client discarding the token; the output says so (`token_revoked=False`).
  Without a token, `NotAuthenticatedError`. `LogoutInputDTO.access_token` and
  `GetCurrentUserInputDTO.token` accept `None`.
- Text helpers (`ordinal`, `ordinal_phrase`, `join_naturally`) move from
  `c_application/utils/string_utils.py` to `a_core/text.py`, because the
  domain started using them.

## [0.2.1] — 2026-09-24

### Added
- `LICENSE`: Axiom Core License 1.0 — free use, modification and
  redistribution, including to build commercial applications, with credit to
  the origin and the authors; selling the core itself as-is or with minor
  changes is forbidden. Summary in the README.

### Fixed
- README: Python 3.12+ (it said 3.10+) and a code block that did not close.

## [0.2.0] — 2026-09-24

Consolidates the June 2026 work, which was uncommitted, and closes Backlog
01, Part 1.

### Added
- `SimpleValueObject`: base for value objects with a single `value`, with
  equality against `str` and a readable `repr`. `UniqueId` and
  `TextValueObject` now inherit from it.
- `InputDTO` and `OutputDTO` as DTO bases.
- `Makefile` (`format`, `lint`, `lint-fix`, `typecheck`, `test`, `coverage`,
  `check`), `.pre-commit-config.yaml`, `.github/` (CI and Dependabot).
- black, ruff, mypy, pytest and coverage configuration in `pyproject.toml`
  (replaces `pytest.ini`).
- Default `TaskLanguageEngine` configuration versioned and packaged in
  `b_domain/engines/task_language_engine.toml`, with tests.
- `CLAUDE.md`, `CHANGELOG.md` and `docs/backlog/` (restart).

### Changed
- **Breaking:** `b_domain/ports/unity_of_work.py` renamed to
  `unit_of_work.py`.
- **Breaking:** `PaginatedResponse` is now generic over `OutputDTO`, with
  `total_items`, `per_page`, `total_pages` and `current_page` (before
  `total`, `page`, `size`). Nobody uses it yet.
- **Breaking:** `load_language_engine_factory(path)` becomes
  `build_language_engine(config, contexts_map)`: it receives the
  already-read configuration (the core does not read files) and the caller's
  context map.
- The sample `TASKS` list and the `__main__` leave `task_language_engine.py`.
- Pre-commit hooks now use the project's own tools.
- Code modernized for Python 3.12 (`X | None`, `datetime.UTC`, sorted
  imports, black formatting across the repo).
- Event deserialization rebuilds `SimpleValueObject` through `value=`.

## History before the changelog (2026-03-08 – 2026-04-04)

Rebuilt from `git log` at the restart; the version stayed at `0.1.0` and was
never published.

- **Flow engine (Mar 08–09):** stateless `FlowEngine`, driven by
  `UserBehaviorProfile`; `UserBehaviorLearner` and behavior metrics.
- **Events and outbox (Mar 13–16):** `DomainEvent` with typed serialization,
  `IdPrefix`, `BaseRepository` with entity tracking, `EventBus`, a
  `UnitOfWork` that writes to the Outbox, `OutboxEvent`,
  `OutboxRelayService`, handlers and the rule of moving
  `CompleteTaskUseCase`'s side effects into them.
- **Calendar and user (Mar 16–20):** external calendar fields on `Task`,
  `ExportTaskToCalendarHandler`, `AbstractEmailService`, `User` with e-mail
  and preferences, `PasswordHasher` as an ABC, repository filters.
- **UoW factory and wiring (Mar 20–22):** use cases receive `uow_factory`;
  `register_essential_handlers`/`register_optional_handlers`;
  `trigger_relay` to avoid an infinite loop; dependencies between tasks
  (`depends_on`), resolution by id prefix.
- **Recurrence and dates (Mar 28–30):** recurrences rewritten on top of
  `AxiomDate` (fixed × floating), `normalize_comparison_date`, enums as
  `StrEnum`, `can_transition_to(allow_same)`, `AxiomDate.from_params`.
- **Authentication and preferences (Apr 01–04):** `LoginUseCase`,
  `RegisterUserUseCase`, `LogoutUseCase`, `GetCurrentUserUseCase`,
  `UpdateUserPreferencesUseCase` (returning what changed),
  `PrepareUserPreferencesUseCase`, `GetUserPreferencesUseCase`, theme in the
  preferences, security and user exceptions, async `execute`.
