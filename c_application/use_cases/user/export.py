from typing import Any

from b_domain.entities import User
from b_domain.exceptions.user import UserNotFoundError
from b_domain.ports.repositories.sync_store import Row
from b_domain.ports.use_case import UseCase
from b_domain.value_objects.identifiers import UserId
from b_domain.value_objects.sync import SyncEntity
from c_application.dtos.user_dtos import ExportInputDTO, ExportOutputDTO

_PREFERENCE: str = "pref_"
_CONTEXT: str = "context_id"
_TASK: str = "task_id"


class ExportUseCase(UseCase[ExportInputDTO, ExportOutputDTO]):
    """Everything the user has, as data to take away.

    The rows are the ones that sync, so a field a later version adds is in
    the export without anybody having to remember it. Next to the IDs that
    join them go the names a person reads: a task's context, a timer's task.
    """

    async def execute(self, request: ExportInputDTO) -> ExportOutputDTO:
        """Read it all.

        Raises:
            UserNotFoundError: If the user does not exist.
        """
        user_id: UserId = UserId.from_string(request.user_id)
        async with self.uow as uow:
            user: User | None = await uow.users.get_by_id(user_id)
            if user is None:
                raise UserNotFoundError(request.user_id)
            kinds: dict[SyncEntity, list[Row]] = await uow.sync.everything(user_id)

        contexts: dict[str, Any] = _names(kinds, SyncEntity.CONTEXT, "name")
        titles: dict[str, Any] = _names(kinds, SyncEntity.TASK, "title")
        account: dict[str, Any] = _account(kinds.get(SyncEntity.USER, []))
        return ExportOutputDTO(
            exported_at=self.clock.now().isoformat(),
            account={"username": user.username, "email": user.email, **account},
            contexts=_rows(kinds, SyncEntity.CONTEXT),
            days=_rows(kinds, SyncEntity.CALENDAR_DAY),
            tasks=[
                _beside(row, _CONTEXT, "context", contexts)
                for row in _rows(kinds, SyncEntity.TASK)
            ],
            timers=[
                _beside(row, _TASK, "task", titles)
                for row in _rows(kinds, SyncEntity.TIME_ENTRY)
            ],
            history=[
                _beside(row, _TASK, "task", titles)
                for row in _rows(kinds, SyncEntity.TASK_HISTORY)
            ],
            views=_rows(kinds, SyncEntity.TASK_VIEW),
        )


def _rows(kinds: dict[SyncEntity, list[Row]], entity: SyncEntity) -> list[Any]:
    """The rows of a kind, each with its ID first; whose they are is on the
    account."""
    return [
        {"id": str(row_id)} | {k: v for k, v in fields.items() if k != "user_id"}
        for row_id, fields in kinds.get(entity, [])
    ]


def _names(
    kinds: dict[SyncEntity, list[Row]], entity: SyncEntity, field: str
) -> dict[str, Any]:
    return {str(row_id): fields.get(field) for row_id, fields in kinds.get(entity, [])}


def _beside(
    row: dict[str, Any], of: str, name: str, names: dict[str, Any]
) -> dict[str, Any]:
    """The row with the name of what it points to right after the ID."""
    named: dict[str, Any] = {}
    for key, value in row.items():
        named[key] = value
        if key == of:
            named[name] = names.get(str(value)) if value else None
    return named


def _account(rows: list[Row]) -> dict[str, Any]:
    """The account's own fields, its preferences together."""
    account: dict[str, Any] = {}
    preferences: dict[str, Any] = {}
    for _, fields in rows:
        for key, value in fields.items():
            if key.startswith(_PREFERENCE):
                preferences[key.removeprefix(_PREFERENCE)] = value
            else:
                account[key] = value
    return account | {"preferences": preferences}
