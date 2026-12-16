import json
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.chief_of_staff import verify_write_access
from app.database.db import get_db
from app.models.planning import AgentRecord
from app.models.workspaces import WorkspaceRoomRecord
from app.schemas.workspace import WorkspaceRoomCreate, WorkspaceRoomOut

router = APIRouter(prefix="/api/v1/workspaces", tags=["Workspaces"])


def to_room_out(record: WorkspaceRoomRecord) -> WorkspaceRoomOut:
    return WorkspaceRoomOut(
        room_id=record.room_id,
        name=record.name,
        topic=record.topic,
        member_agent_ids=json.loads(record.member_agent_ids_json or "[]"),
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("/rooms", response_model=list[WorkspaceRoomOut])
def list_rooms(db: Session = Depends(get_db)) -> list[WorkspaceRoomOut]:
    records = db.scalars(select(WorkspaceRoomRecord).order_by(WorkspaceRoomRecord.created_at)).all()
    return [to_room_out(record) for record in records]


@router.post(
    "/rooms",
    response_model=WorkspaceRoomOut,
    status_code=201,
    dependencies=[Depends(verify_write_access)],
)
def create_room(payload: WorkspaceRoomCreate, db: Session = Depends(get_db)) -> WorkspaceRoomOut:
    member_ids = list(dict.fromkeys(payload.member_agent_ids))
    if member_ids:
        existing_ids = set(db.scalars(select(AgentRecord.agent_id).where(AgentRecord.agent_id.in_(member_ids))).all())
        unknown_ids = sorted(set(member_ids) - existing_ids)
        if unknown_ids:
            raise HTTPException(status_code=422, detail={"message": "One or more selected agents do not exist.", "agent_ids": unknown_ids})

    record = WorkspaceRoomRecord(
        room_id=f"room_{uuid4().hex[:16]}",
        name=payload.name,
        topic=payload.topic,
        member_agent_ids_json=json.dumps(member_ids),
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A room with that name already exists.") from exc
    return to_room_out(record)
