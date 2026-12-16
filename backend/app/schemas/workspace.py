from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class WorkspaceRoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    topic: str = Field(default="", max_length=500)
    member_agent_ids: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Room name cannot be blank.")
        return value

    @field_validator("topic")
    @classmethod
    def trim_topic(cls, value: str) -> str:
        return value.strip()


class WorkspaceRoomOut(BaseModel):
    room_id: str
    name: str
    topic: str
    member_agent_ids: list[str]
    created_at: datetime
    updated_at: datetime
