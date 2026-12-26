"""The sync server's side: accounts (with an invite or none), devices, push
and pull, and the web app's sessions.

These use cases only keep the log: they never apply an operation nor know
the merge rule. What the web app works on is a copy of the account made from
it, one more device (axiom-enterprise's ``AccountCopies``).
"""

from ._common import MAX_BATCH, MAX_CLOCK_AHEAD, SyncServerUseCase
from .account import CreateSyncAccountUseCase
from .device import RegisterSyncDeviceUseCase
from .devices import ListServerDevicesUseCase, RevokeServerDeviceUseCase
from .invite import CreateInviteUseCase
from .lost_password import FindAccountsUseCase, MakePasswordUseCase
from .pull import ServePullUseCase
from .push import AcceptPushUseCase
from .sign_up import AgreeToTermsUseCase, SignUpUseCase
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
    "AgreeToTermsUseCase",
    "ChangePasswordUseCase",
    "CreateInviteUseCase",
    "CreateSyncAccountUseCase",
    "DeleteAccountUseCase",
    "FindAccountsUseCase",
    "ListServerDevicesUseCase",
    "LogInUseCase",
    "LogOutUseCase",
    "MakePasswordUseCase",
    "RegisterSyncDeviceUseCase",
    "RevokeServerDeviceUseCase",
    "ServePullUseCase",
    "SignUpUseCase",
    "SyncServerUseCase",
    "WebAccountUseCase",
    "WebSessionUseCase",
]
