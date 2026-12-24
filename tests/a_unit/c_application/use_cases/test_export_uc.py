"""Everything a user has, to take away (product Backlog 10, Part 2)."""

from uuid import uuid4

import pytest

from b_domain.entities import User
from b_domain.exceptions.user import UserNotFoundError
from b_domain.value_objects.sync import SyncEntity
from c_application.dtos.user_dtos import ExportInputDTO
from c_application.use_cases.user.export import ExportUseCase
from tests.conftest import FakeSyncStore, FakeUowFactory, UseCaseDeps

pytestmark = [pytest.mark.asyncio, pytest.mark.uc]


@pytest.fixture
async def user(fake_uow_factory: FakeUowFactory) -> User:
    created = User.create(username="ana", email="ana@test.com")
    await fake_uow_factory().users.add(created)
    return created


async def test_all_that_syncs_is_there_with_the_names_a_person_reads(
    use_case_context: UseCaseDeps, fake_uow_factory: FakeUowFactory, user: User
) -> None:
    work, report, loose, timer, entry, day, view = (uuid4() for _ in range(7))
    mine = {"user_id": str(user.id)}
    store = fake_uow_factory().sync
    assert isinstance(store, FakeSyncStore)
    store.rows = {
        (SyncEntity.USER, user.id.value): {
            "created_at": "2026-01-01T00:00:00+00:00",
            "pref_theme": "dark",
        },
        (SyncEntity.CONTEXT, work): {"name": "Work", **mine},
        (SyncEntity.CALENDAR_DAY, day): {"day": "2026-12-25", **mine},
        (SyncEntity.TASK, report): {
            "title": "Report",
            "context_id": str(work),
            "status": "completed",
            **mine,
        },
        (SyncEntity.TASK, loose): {"title": "Rest", "context_id": None, **mine},
        (SyncEntity.TIME_ENTRY, timer): {"task_id": str(report), "minutes": 5, **mine},
        (SyncEntity.TASK_HISTORY, entry): {"task_id": str(uuid4()), **mine},
        (SyncEntity.TASK_VIEW, view): {"name": "urgent", **mine},
    }

    export = await ExportUseCase(**use_case_context).execute(
        ExportInputDTO(user_id=str(user.id))
    )

    assert export.account == {
        "username": "ana",
        "email": "ana@test.com",
        "created_at": "2026-01-01T00:00:00+00:00",
        "preferences": {"theme": "dark"},
    }
    assert export.contexts == [{"id": str(work), "name": "Work"}]
    assert export.days == [{"id": str(day), "day": "2026-12-25"}]
    assert export.tasks == [
        {
            "id": str(report),
            "title": "Report",
            "context_id": str(work),
            "context": "Work",
            "status": "completed",
        },
        {"id": str(loose), "title": "Rest", "context_id": None, "context": None},
    ]
    assert export.timers == [
        {"id": str(timer), "task_id": str(report), "task": "Report", "minutes": 5}
    ]
    # A purged task's history has no title to go by
    assert [entry["task"] for entry in export.history] == [None]
    assert export.views == [{"id": str(view), "name": "urgent"}]


async def test_nobody_has_nothing_to_export(use_case_context: UseCaseDeps) -> None:
    with pytest.raises(UserNotFoundError):
        await ExportUseCase(**use_case_context).execute(
            ExportInputDTO(user_id=str(uuid4()))
        )
