# 작업자 : 최현준
# 작업일 : 2026-12-29

from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends
from backend.support_db import admin_user, data_rows, list_rows, single_result
from backend.support_schemas import TicketUpdate

router = APIRouter(prefix="/api/bug_reports", tags=["bug_reports"])


@router.get("")
def records(user=Depends(admin_user)):
    return list_rows("bug_reports", user=user)


@router.patch("/{record_id}")
def update(record_id: UUID, body: TicketUpdate, user=Depends(admin_user)):
    payload = {**body.model_dump(), "processed_at": datetime.now(timezone.utc).isoformat()}
    return single_result(data_rows("bug_reports", user=user, method="PATCH",
                                   query={"id": "eq." + str(record_id)}, payload=payload))
