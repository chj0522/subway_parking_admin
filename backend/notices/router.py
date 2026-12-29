# 작업자 : 최현준
# 작업일 : 2026-12-29

from fastapi import APIRouter, Depends
from backend.support_db import admin_user, data_rows, list_rows, single_result
from backend.support_schemas import NoticeCreate

router = APIRouter(prefix="/api/notices", tags=["공지사항"])


@router.get("")
def records(user=Depends(admin_user)):
    return list_rows("notices", user=user)


@router.post("", status_code=201)
def create(body: NoticeCreate, user=Depends(admin_user)):
    return single_result(data_rows("notices", user=user, method="POST",
                                   payload={**body.model_dump(), "author_id": user["id"]}))
