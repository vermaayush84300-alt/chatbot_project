from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatMessageInput(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=10000)

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank.")
        return cleaned


class AgentChatRequest(BaseModel):
    messages: list[ChatMessageInput] = Field(min_length=1, max_length=12)
    conversation_id: str | None = Field(default=None, max_length=64)

    @field_validator("messages")
    @classmethod
    def conversation_must_end_with_user(cls, value: list[ChatMessageInput]) -> list[ChatMessageInput]:
        if value[-1].role != "user":
            raise ValueError("The latest chat message must come from the user.")
        return value


class AgentChatResponse(BaseModel):
    content: str
    agent_id: str
    agent_name: str
    provider: str
    model: str
    request_id: str
    latency_ms: int
    usage: dict = Field(default_factory=dict)
    conversation_id: str | None = None


class ChatConversationCreate(BaseModel):
    agent_id: str = Field(min_length=1, max_length=64)
    title: str = Field(default="New conversation", max_length=200)


class ChatConversationOut(BaseModel):
    conversation_id: str
    agent_id: str
    title: str
    created_at: str
    updated_at: str


class ChatMessageOut(BaseModel):
    message_id: str
    role: str
    content: str
    provider: str | None = None
    model: str | None = None
    created_at: str
