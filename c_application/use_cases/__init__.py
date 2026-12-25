from .auth.login import LoginUseCase
from .auth.register import RegisterUserUseCase
from .context import (
    CreateContextUseCase,
    DeleteContextUseCase,
    ListContextsUseCase,
    SwitchContextUseCase,
    UpdateContextUseCase,
)
from .task.add_subtasks import AddSubtasksUseCase
from .task.agenda import AgendaUseCase
from .task.archive import ArchiveTaskUseCase
from .task.cancel import CancelTaskUseCase
from .task.complete import CompleteTaskUseCase
from .task.create import CreateTaskUseCase
from .task.delete import DeleteTaskUseCase
from .task.even_out import EvenOutUseCase
from .task.fit_in import FitInUseCase
from .task.get import GetTaskUseCase
from .task.history import GetTaskHistoryUseCase
from .task.list import ListTasksUseCase
from .task.notices import NoticesUseCase
from .task.plan_rest import PlanRestUseCase
from .task.reopen import ReopenTaskUseCase
from .task.report import ReportUseCase
from .task.restore import RestoreTaskUseCase
from .task.review import ReviewUseCase
from .task.snooze import SnoozeTaskUseCase
from .task.timer import PauseTaskUseCase, StartTaskUseCase
from .task.today import TodayUseCase
from .task.undo import UndoPreviewUseCase, UndoUseCase
from .task.update import UpdateTaskUseCase
from .task.wrap import WrapUseCase
from .user.get_current import GetCurrentUserUseCase
from .user.update_prefs import UpdateUserPreferencesUseCase

__all__ = [
    "AddSubtasksUseCase",
    "AgendaUseCase",
    "ArchiveTaskUseCase",
    "CancelTaskUseCase",
    "CompleteTaskUseCase",
    "CreateContextUseCase",
    "CreateTaskUseCase",
    "DeleteContextUseCase",
    "DeleteTaskUseCase",
    "EvenOutUseCase",
    "FitInUseCase",
    "GetCurrentUserUseCase",
    "GetTaskHistoryUseCase",
    "GetTaskUseCase",
    "ListContextsUseCase",
    "ListTasksUseCase",
    "LoginUseCase",
    "NoticesUseCase",
    "PauseTaskUseCase",
    "PlanRestUseCase",
    "RegisterUserUseCase",
    "ReopenTaskUseCase",
    "ReportUseCase",
    "RestoreTaskUseCase",
    "ReviewUseCase",
    "SnoozeTaskUseCase",
    "StartTaskUseCase",
    "SwitchContextUseCase",
    "TodayUseCase",
    "UndoPreviewUseCase",
    "UndoUseCase",
    "UpdateContextUseCase",
    "UpdateTaskUseCase",
    "UpdateUserPreferencesUseCase",
    "WrapUseCase",
]
