"""The sync server's side: invites, accounts, devices, push and pull, and
the web app's sessions.

These use cases only keep the log: they never apply an operation nor know
the merge rule. What the web app works on is a copy of the account made from
it, one more device (axiom-enterprise's ``AccountCopies``).
"""

from ._common import MAX_BATCH, MAX_CLOCK_AHEAD, SyncServerUseCase
from .account import CreateSyncAccountUseCase
from .device import RegisterSyncDeviceUseCase
from .devices import ListServerDevicesUseCase, RevokeServerDeviceUseCase
from .invite import CreateInviteUseCase
from .pull import ServePullUseCase
from .push import AcceptPushUseCase
from .web_session import (
    ChangePasswordUseCase,
    DeleteAccountUseCase,
    LogInUseCase,
    LogOutUseCase,
    WebAccountUseCase,
    WebSessionUseCase,
)

__all__ = [
    "MAX_BATCH",
    "MAX_CLOCK_AHEAD",
    "AcceptPushUseCase",
    "ChangePasswordUseCase",
    "CreateInviteUseCase",
    "CreateSyncAccountUseCase",
    "DeleteAccountUseCase",
    "ListServerDevicesUseCase",
    "LogInUseCase",
    "LogOutUseCase",
    "RegisterSyncDeviceUseCase",
    "RevokeServerDeviceUseCase",
    "ServePullUseCase",
    "SyncServerUseCase",
    "WebAccountUseCase",
    "WebSessionUseCase",
]
